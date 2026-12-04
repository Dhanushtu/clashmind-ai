"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from typing import List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for ClashMind AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ClashMind AI"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8001
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./clashmind.db"
    cors_origins: str = "http://127.0.0.1:3000,http://localhost:3000"

    coc_min_town_hall: int = Field(default=1, ge=1)
    coc_max_town_hall: int = Field(default=19, ge=1, le=25)
    coc_max_player_attacks: int = Field(default=2, ge=1, le=5)

    optimizer_default_time_limit_seconds: float = Field(default=10.0, gt=0.0, le=120.0)

    # Module 2+ optional keys & runtime bounds (kept strictly server-side)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = Field(default=15.0, gt=0.0, le=120.0)
    attack_lab_default_max_revisions: int = Field(default=3, ge=1, le=5)
    clash_of_clans_api_token: str = ""

    # Module 2 Visual Counterfactual Attack Lab media & vision limits
    visual_media_dir: str = "data/visual_media"
    max_image_upload_bytes: int = Field(default=12 * 1024 * 1024, ge=1024)
    max_video_upload_bytes: int = Field(default=80 * 1024 * 1024, ge=1024)
    max_video_duration_seconds: float = Field(default=120.0, gt=0.0, le=600.0)
    default_video_sample_fps: float = Field(default=1.0, gt=0.0, le=10.0)
    max_video_extracted_frames: int = Field(default=24, ge=1, le=120)
    inference_max_dimension: int = Field(default=1280, ge=320, le=4096)
    coc_detector_model_path: str = ""
    coc_deploy_zone_model_path: str = ""
    coc_api_base_url: str = "https://api.clashofclans.com/v1"
    coc_api_timeout_seconds: float = Field(default=12.0, gt=1.0, le=60.0)
    coc_api_default_clan_tags: str = ""
    war_predictor_model_dir: str = "models/predictor"

    @field_validator("coc_max_town_hall")
    @classmethod
    def validate_town_hall_bounds(cls, v: int, info) -> int:
        min_th = info.data.get("coc_min_town_hall", 1)
        if v < min_th:
            raise ValueError("coc_max_town_hall must be >= coc_min_town_hall")
        return v

    @model_validator(mode="after")
    def apply_vercel_serverless_defaults(self) -> "Settings":
        """Use writable /tmp paths on Vercel serverless when explicit overrides are not set."""
        if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
            if "database_url" not in self.model_fields_set:
                self.database_url = "sqlite:////tmp/clashmind.db"
            if "visual_media_dir" not in self.model_fields_set:
                self.visual_media_dir = "/tmp/clashmind_visual_media"
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins and append active Vercel deployment hosts."""
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.environ.get(env_key, "").strip()
            if host:
                origin = host if host.startswith(("http://", "https://")) else f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
