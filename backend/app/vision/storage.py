"""Safe local file-storage, content validation, and OpenCV video frame extraction."""

from __future__ import annotations

import hashlib
import io
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from app.core.config import Settings, get_settings
from app.core.exceptions import DomainValidationError

ALLOWED_IMAGE_FORMATS: dict[str, tuple[str, str]] = {
    "PNG": ("image/png", ".png"),
    "JPEG": ("image/jpeg", ".jpg"),
    "WEBP": ("image/webp", ".webp"),
}

ALLOWED_VIDEO_MAGIC_SIGNATURES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
}

MIN_IMAGE_DIM = 120
MAX_IMAGE_DIM = 8192
_FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_display_filename(raw_name: str | None, fallback: str = "upload.bin") -> str:
    """Return a clean basename safe for UI display only (never used directly on filesystem)."""
    if not raw_name:
        return fallback
    base = Path(raw_name).name.strip()
    cleaned = _FILENAME_SAFE_RE.sub("_", base)
    return (cleaned[:180] or fallback)


@dataclass(frozen=True)
class StoredImageResult:
    file_uuid: str
    original_filename: str
    stored_relative_path: str
    mime_type: str
    file_size_bytes: int
    width: int
    height: int
    normalized_width: int
    normalized_height: int
    sha256_hex: str
    telemetry: dict[str, Any]


@dataclass(frozen=True)
class StoredVideoResult:
    file_uuid: str
    original_filename: str
    stored_relative_path: str
    mime_type: str
    file_size_bytes: int
    width: int
    height: int
    duration_seconds: float
    fps: float
    sha256_hex: str
    telemetry: dict[str, Any]


@dataclass(frozen=True)
class ExtractedFrameInfo:
    frame_index: int
    timestamp_seconds: float
    stored_relative_path: str
    width: int
    height: int
    dhash_hex: str
    is_duplicate: bool


def compute_dhash(bgr_image: np.ndarray, hash_size: int = 8) -> str:
    """Compute a 64-bit horizontal difference hash (dHash) for frame deduplication."""
    gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    bits = 0
    for row in diff:
        for val in row:
            bits = (bits << 1) | (1 if val else 0)
    return f"{bits:016x}"


def dhash_hamming_distance(hex_a: str, hex_b: str) -> int:
    """Return Hamming distance between two 16-char hex dHashes."""
    try:
        xor_val = int(hex_a, 16) ^ int(hex_b, 16)
        return xor_val.bit_count()
    except ValueError:
        return 64


class LocalVisualStorage:
    """Safe path-isolated local storage abstraction for uploaded screenshots, videos, and frames."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        base_path = Path(self._settings.visual_media_dir)
        if not base_path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            base_path = (backend_root / base_path).resolve()
        self.root_dir = base_path
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def resolve_safe_path(self, relative_path: str) -> Path:
        """Resolve a stored relative path safely inside root_dir, blocking traversal."""
        if not relative_path or ".." in Path(relative_path).parts:
            raise DomainValidationError("Unsafe media storage path rejected.")
        candidate = (self.root_dir / relative_path).resolve()
        common = os.path.commonpath([str(self.root_dir), str(candidate)])
        if common != str(self.root_dir):
            raise DomainValidationError("Path traversal attempt rejected.")
        return candidate

    def _session_dir(self, session_id: int) -> Path:
        session_dir = self.resolve_safe_path(f"session_{int(session_id)}")
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir

    def _compute_normalized_dims(self, width: int, height: int) -> tuple[int, int]:
        max_dim = max(width, height)
        target_cap = self._settings.inference_max_dimension
        if max_dim <= target_cap:
            return width, height
        scale = float(target_cap) / float(max_dim)
        return max(1, int(round(width * scale))), max(1, int(round(height * scale)))

    @staticmethod
    def _compute_image_telemetry(bgr_image: np.ndarray) -> dict[str, Any]:
        gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        mean_brightness = float(gray.mean())
        contrast_std = float(gray.std())
        return {
            "laplacian_sharpness": round(sharpness, 2),
            "mean_brightness": round(mean_brightness, 2),
            "contrast_std": round(contrast_std, 2),
            "blur_warning": sharpness < 45.0,
            "low_contrast_warning": contrast_std < 18.0,
        }

    def save_screenshot(
        self,
        *,
        session_id: int,
        raw_bytes: bytes,
        original_filename: str | None,
    ) -> StoredImageResult:
        """Validate binary image contents via Pillow + OpenCV and store safely on disk."""
        if not raw_bytes:
            raise DomainValidationError("Uploaded image file is empty.")
        if len(raw_bytes) > self._settings.max_image_upload_bytes:
            raise DomainValidationError(
                f"Image size ({len(raw_bytes)} bytes) exceeds max limit of "
                f"{self._settings.max_image_upload_bytes} bytes."
            )

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img_format = (img.format or "").upper()
                img.verify()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise DomainValidationError(
                f"Invalid or corrupted image file content: {exc}"
            ) from exc

        if img_format not in ALLOWED_IMAGE_FORMATS:
            raise DomainValidationError(
                f"Unsupported image content format {img_format!r}. "
                "Allowed binary formats: PNG, JPEG, WEBP."
            )

        mime_type, canonical_ext = ALLOWED_IMAGE_FORMATS[img_format]

        # Re-open cleanly via OpenCV to confirm pixel decoding and compute quality metrics.
        buf = np.frombuffer(raw_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            raise DomainValidationError("OpenCV failed to decode uploaded image pixel buffer.")

        height, width = int(bgr.shape[0]), int(bgr.shape[1])
        if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
            raise DomainValidationError(
                f"Image dimensions ({width}x{height}) are too small; minimum is {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}."
            )
        if width > MAX_IMAGE_DIM or height > MAX_IMAGE_DIM:
            raise DomainValidationError(
                f"Image dimensions ({width}x{height}) exceed max {MAX_IMAGE_DIM}x{MAX_IMAGE_DIM}."
            )

        norm_w, norm_h = self._compute_normalized_dims(width, height)
        telemetry = self._compute_image_telemetry(bgr)
        telemetry["decoded_format"] = img_format

        file_uuid = uuid.uuid4().hex
        rel_path = f"session_{int(session_id)}/{file_uuid}{canonical_ext}"
        dest = self.resolve_safe_path(rel_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw_bytes)

        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        return StoredImageResult(
            file_uuid=file_uuid,
            original_filename=sanitize_display_filename(original_filename, f"screenshot{canonical_ext}"),
            stored_relative_path=rel_path,
            mime_type=mime_type,
            file_size_bytes=len(raw_bytes),
            width=width,
            height=height,
            normalized_width=norm_w,
            normalized_height=norm_h,
            sha256_hex=sha256_hex,
            telemetry=telemetry,
        )

    def transform_screenshot(
        self,
        *,
        session_id: int,
        source_relative_path: str,
        original_filename: str,
        rotate_degrees: int = 0,
        crop_x: float = 0.0,
        crop_y: float = 0.0,
        crop_w: float = 1.0,
        crop_h: float = 1.0,
    ) -> StoredImageResult:
        """Create a cropped/rotated working PNG copy while preserving the original file untouched."""
        if rotate_degrees not in {0, 90, 180, 270}:
            raise DomainValidationError("rotate_degrees must be one of 0, 90, 180, 270.")
        if crop_w <= 0.05 or crop_h <= 0.05 or crop_x < 0.0 or crop_y < 0.0:
            raise DomainValidationError("Invalid crop dimensions supplied.")
        if crop_x + crop_w > 1.001 or crop_y + crop_h > 1.001:
            raise DomainValidationError("Crop region exceeds normalized [0, 1] image boundaries.")

        bgr = self.decode_image_path(source_relative_path)
        if rotate_degrees == 90:
            bgr = cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE)
        elif rotate_degrees == 180:
            bgr = cv2.rotate(bgr, cv2.ROTATE_180)
        elif rotate_degrees == 270:
            bgr = cv2.rotate(bgr, cv2.ROTATE_90_COUNTERCLOCKWISE)

        h, w = int(bgr.shape[0]), int(bgr.shape[1])
        x0 = max(0, min(w - 1, int(round(crop_x * w))))
        y0 = max(0, min(h - 1, int(round(crop_y * h))))
        x1 = max(x0 + 1, min(w, int(round((crop_x + crop_w) * w))))
        y1 = max(y0 + 1, min(h, int(round((crop_y + crop_h) * h))))
        cropped = bgr[y0:y1, x0:x1]

        ch, cw = int(cropped.shape[0]), int(cropped.shape[1])
        if cw < MIN_IMAGE_DIM or ch < MIN_IMAGE_DIM:
            raise DomainValidationError(
                f"Cropped image ({cw}x{ch}) is smaller than minimum {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}."
            )

        ok, encoded = cv2.imencode(".png", cropped)
        if not ok:
            raise DomainValidationError("Failed to encode transformed PNG copy.")
        out_bytes = encoded.tobytes()

        norm_w, norm_h = self._compute_normalized_dims(cw, ch)
        telemetry = self._compute_image_telemetry(cropped)
        telemetry["decoded_format"] = "PNG"
        telemetry["derived_from"] = source_relative_path
        telemetry["transform"] = {
            "rotate_degrees": rotate_degrees,
            "crop": [crop_x, crop_y, crop_w, crop_h],
        }

        file_uuid = uuid.uuid4().hex
        rel_path = f"session_{int(session_id)}/{file_uuid}.png"
        dest = self.resolve_safe_path(rel_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(out_bytes)

        return StoredImageResult(
            file_uuid=file_uuid,
            original_filename=sanitize_display_filename(original_filename, "processed_base.png"),
            stored_relative_path=rel_path,
            mime_type="image/png",
            file_size_bytes=len(out_bytes),
            width=cw,
            height=ch,
            normalized_width=norm_w,
            normalized_height=norm_h,
            sha256_hex=hashlib.sha256(out_bytes).hexdigest(),
            telemetry=telemetry,
        )

    @staticmethod
    def _detect_video_container(raw_bytes: bytes) -> tuple[str, str] | None:
        """Inspect container magic headers rather than trusting client extension."""
        head = raw_bytes[:32]
        if len(head) >= 12 and head[4:8] == b"ftyp":
            return ".mp4", "video/mp4"
        if len(head) >= 4 and head[:4] == b"\x1a\x45\xdf\xa3":
            return ".webm", "video/webm"
        return None

    def save_video(
        self,
        *,
        session_id: int,
        raw_bytes: bytes,
        original_filename: str | None,
    ) -> StoredVideoResult:
        """Validate container magic bytes and OpenCV video stream before saving."""
        if not raw_bytes:
            raise DomainValidationError("Uploaded video file is empty.")
        if len(raw_bytes) > self._settings.max_video_upload_bytes:
            raise DomainValidationError(
                f"Video size ({len(raw_bytes)} bytes) exceeds max limit of "
                f"{self._settings.max_video_upload_bytes} bytes."
            )

        detected = self._detect_video_container(raw_bytes)
        if detected is None:
            raise DomainValidationError(
                "Invalid video binary header. Only MP4 (ISO ftyp) and WEBM (EBML) videos are supported."
            )
        canonical_ext, mime_type = detected

        file_uuid = uuid.uuid4().hex
        rel_path = f"session_{int(session_id)}/{file_uuid}{canonical_ext}"
        dest = self.resolve_safe_path(rel_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw_bytes)

        cap = cv2.VideoCapture(str(dest))
        try:
            if not cap.isOpened():
                dest.unlink(missing_ok=True)
                raise DomainValidationError("Uploaded video could not be decoded by OpenCV VideoCapture.")
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

            ret, first_frame = cap.read()
            if not ret or first_frame is None:
                dest.unlink(missing_ok=True)
                raise DomainValidationError("Video contains zero readable frames.")
            if width <= 0 or height <= 0:
                height, width = int(first_frame.shape[0]), int(first_frame.shape[1])

            effective_fps = fps if fps > 0.1 else 25.0
            duration_seconds = (
                float(frame_count) / effective_fps if frame_count > 0 else 0.0
            )
            if duration_seconds > self._settings.max_video_duration_seconds:
                dest.unlink(missing_ok=True)
                raise DomainValidationError(
                    f"Video duration ({duration_seconds:.1f}s) exceeds maximum allowed "
                    f"{self._settings.max_video_duration_seconds:.1f}s."
                )
        finally:
            cap.release()

        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        return StoredVideoResult(
            file_uuid=file_uuid,
            original_filename=sanitize_display_filename(original_filename, f"raid{canonical_ext}"),
            stored_relative_path=rel_path,
            mime_type=mime_type,
            file_size_bytes=len(raw_bytes),
            width=width,
            height=height,
            duration_seconds=round(duration_seconds, 2),
            fps=round(effective_fps, 2),
            sha256_hex=sha256_hex,
            telemetry={
                "frame_count": frame_count,
                "reported_fps": round(fps, 2),
            },
        )

    def extract_video_frames(
        self,
        *,
        session_id: int,
        video_relative_path: str,
        sample_fps: float = 1.0,
        max_frames: int = 12,
        dedup_hamming_threshold: int = 6,
    ) -> list[ExtractedFrameInfo]:
        """Extract sampled frames using OpenCV and deduplicate near-identical frames via dHash."""
        video_path = self.resolve_safe_path(video_relative_path)
        if not video_path.exists():
            raise DomainValidationError("Video file does not exist on storage.")

        cap = cv2.VideoCapture(str(video_path))
        extracted: list[ExtractedFrameInfo] = []
        last_kept_dhash: str | None = None
        try:
            if not cap.isOpened():
                raise DomainValidationError("Failed to open video stream for frame extraction.")
            native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
            if native_fps <= 0.1:
                native_fps = 25.0
            step_frames = max(1, int(round(native_fps / max(0.1, sample_fps))))

            frame_idx = 0
            saved_count = 0
            frames_dir = self.resolve_safe_path(f"session_{int(session_id)}/frames")
            frames_dir.mkdir(parents=True, exist_ok=True)

            while saved_count < max_frames:
                ret, frame = cap.read()
                if not ret or frame is None:
                    break

                if frame_idx % step_frames == 0:
                    dhash_hex = compute_dhash(frame)
                    is_dup = False
                    if last_kept_dhash is not None:
                        dist = dhash_hamming_distance(last_kept_dhash, dhash_hex)
                        is_dup = dist <= dedup_hamming_threshold
                    if not is_dup:
                        last_kept_dhash = dhash_hex

                    frame_h, frame_w = int(frame.shape[0]), int(frame.shape[1])
                    norm_w, norm_h = self._compute_normalized_dims(frame_w, frame_h)
                    resized = (
                        cv2.resize(frame, (norm_w, norm_h), interpolation=cv2.INTER_AREA)
                        if (norm_w, norm_h) != (frame_w, frame_h)
                        else frame
                    )
                    frame_uuid = uuid.uuid4().hex
                    rel_frame_path = f"session_{int(session_id)}/frames/{frame_uuid}.jpg"
                    dest_frame = self.resolve_safe_path(rel_frame_path)
                    ok, encoded = cv2.imencode(".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                    if ok:
                        dest_frame.write_bytes(encoded.tobytes())
                        extracted.append(
                            ExtractedFrameInfo(
                                frame_index=frame_idx,
                                timestamp_seconds=round(float(frame_idx) / native_fps, 2),
                                stored_relative_path=rel_frame_path,
                                width=norm_w,
                                height=norm_h,
                                dhash_hex=dhash_hex,
                                is_duplicate=is_dup,
                            )
                        )
                        saved_count += 1
                frame_idx += 1
        finally:
            cap.release()

        return extracted

    def decode_image_path(self, relative_path: str) -> np.ndarray:
        """Load and decode stored image safely as an OpenCV BGR array."""
        img_path = self.resolve_safe_path(relative_path)
        if not img_path.exists():
            raise DomainValidationError("Image file missing from visual storage.")
        raw = img_path.read_bytes()
        buf = np.frombuffer(raw, dtype=np.uint8)
        bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if bgr is None:
            raise DomainValidationError("Unable to decode stored image.")
        return bgr

    def decode_image_bytes(self, raw_bytes: bytes) -> tuple[np.ndarray, int, int]:
        """Decode transient frame bytes (e.g. WebSocket live share frames) without saving raw junk."""
        if not raw_bytes or len(raw_bytes) > self._settings.max_image_upload_bytes:
            raise DomainValidationError("Invalid or oversized live frame payload.")
        buf = np.frombuffer(raw_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            raise DomainValidationError("Malformed live frame image payload.")
        h, w = int(bgr.shape[0]), int(bgr.shape[1])
        if w < MIN_IMAGE_DIM or h < MIN_IMAGE_DIM:
            raise DomainValidationError("Live frame dimensions are below minimum 120x120.")
        return bgr, w, h
