/**
 * Client-side screenshot compression via Canvas (`<=1024px` max dimension, JPEG 0.8 quality).
 */

export const MAX_UPLOAD_DIMENSION = 1024;
export const JPEG_COMPRESSION_QUALITY = 0.8;

/**
 * Downscale large PNG/JPEG/WEBP files client-side via Canvas to speed uploads without blocking UI.
 * Falls back transparently to the original File when Canvas 2D is unavailable (e.g. headless DOM tests).
 */
export async function compressImageForUpload(
  file: File,
  maxDimension: number = MAX_UPLOAD_DIMENSION,
  quality: number = JPEG_COMPRESSION_QUALITY
): Promise<File> {
  if (typeof document === 'undefined' || !file.type.startsWith('image/')) {
    return file;
  }
  const objectUrl = typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function'
    ? URL.createObjectURL(file)
    : null;
  if (!objectUrl) {
    return file;
  }

  try {
    const img = await new Promise<HTMLImageElement | null>((resolve) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => resolve(null);
      el.src = objectUrl;
    });
    if (!img || img.naturalWidth <= 0 || img.naturalHeight <= 0) {
      return file;
    }

    const maxSide = Math.max(img.naturalWidth, img.naturalHeight);
    if (maxSide <= maxDimension && file.type === 'image/jpeg' && file.size <= 450_000) {
      return file;
    }

    const scale = maxSide > maxDimension ? maxDimension / maxSide : 1.0;
    const targetW = Math.max(1, Math.round(img.naturalWidth * scale));
    const targetH = Math.max(1, Math.round(img.naturalHeight * scale));

    const canvas = document.createElement('canvas');
    canvas.width = targetW;
    canvas.height = targetH;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      return file;
    }
    ctx.drawImage(img, 0, 0, targetW, targetH);

    const blob = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob((b) => resolve(b), 'image/jpeg', quality);
    });
    if (!blob || blob.size === 0 || blob.size >= file.size) {
      return file;
    }
    const baseName = file.name.replace(/\.[^.]+$/, '') || 'screenshot';
    return new File([blob], `${baseName}.jpg`, {
      type: 'image/jpeg',
      lastModified: file.lastModified,
    });
  } catch {
    return file;
  } finally {
    if (typeof URL.revokeObjectURL === 'function') {
      URL.revokeObjectURL(objectUrl);
    }
  }
}
