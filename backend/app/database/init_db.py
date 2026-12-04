"""Database schema initialization and versioned Sprint 01 migration runner."""

from datetime import datetime, timezone

from sqlalchemy import Engine, text

from app.core.logging import get_logger
from app.database.session import Base
from app.models import village_progression as _village_progression_models  # noqa: F401 - register ORM metadata
from app.models import visual_lab as _visual_lab_models  # noqa: F401 - register ORM metadata
from app.models import war as _war_models  # noqa: F401 - register ORM metadata

logger = get_logger("clashmind.database")

SPRINT_01_SCHEMA_VERSION = "2026_12_04_001_sprint01_war_intelligence"
SPRINT_02_SCHEMA_VERSION = "2026_12_04_002_module02_attack_lab"
SPRINT_02_VISUAL_LAB_SCHEMA_VERSION = "2026_12_04_003_module02_visual_attack_lab"
SPRINT_02_MULTIMODAL_SCHEMA_VERSION = "2026_12_04_004_module02_multimodal_orchestration"
SPRINT_03_MODULE_3_SCHEMA_VERSION = "2026_12_05_005_module03_chief_command_progression"
SPRINT_04_EXT_INTEGRATION_SCHEMA_VERSION = "2026_12_05_006_external_integrations_war_predictor"


def _ensure_sqlite_column(
    conn,
    *,
    table_name: str,
    column_name: str,
    ddl_fragment: str,
) -> None:
    """Safely add a column on existing SQLite tables if not yet present (idempotent migration)."""
    existing_cols = {
        row[1]
        for row in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
    }
    if existing_cols and column_name not in existing_cols:
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_fragment}"))
        logger.info(
            "Added missing migration column",
            extra={"extra_fields": {"table": table_name, "column": column_name}},
        )


def init_database(target_engine: Engine) -> None:
    """Create tables and record schema migration versions idempotently."""
    Base.metadata.create_all(bind=target_engine)

    with target_engine.begin() as conn:
        if target_engine.dialect.name == "sqlite":
            _ensure_sqlite_column(
                conn,
                table_name="detection_results",
                column_name="observation_status",
                ddl_fragment="VARCHAR(24) NOT NULL DEFAULT 'UNCERTAIN'",
            )
            _ensure_sqlite_column(
                conn,
                table_name="detection_results",
                column_name="estimated_level",
                ddl_fragment="INTEGER",
            )
            _ensure_sqlite_column(
                conn,
                table_name="detection_results",
                column_name="threat_category",
                ddl_fragment="VARCHAR(48)",
            )
            _ensure_sqlite_column(
                conn,
                table_name="detection_results",
                column_name="frame_timestamp_seconds",
                ddl_fragment="FLOAT",
            )
            _ensure_sqlite_column(
                conn,
                table_name="army_configurations",
                column_name="player_town_hall",
                ddl_fragment="INTEGER",
            )
            _ensure_sqlite_column(
                conn,
                table_name="army_configurations",
                column_name="target_town_hall",
                ddl_fragment="INTEGER",
            )
            _ensure_sqlite_column(
                conn,
                table_name="army_configurations",
                column_name="attack_objective",
                ddl_fragment="VARCHAR(48) NOT NULL DEFAULT '3_star_push'",
            )

        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
        )
        for version in (
            SPRINT_01_SCHEMA_VERSION,
            SPRINT_02_SCHEMA_VERSION,
            SPRINT_02_VISUAL_LAB_SCHEMA_VERSION,
            SPRINT_02_MULTIMODAL_SCHEMA_VERSION,
            SPRINT_03_MODULE_3_SCHEMA_VERSION,
            SPRINT_04_EXT_INTEGRATION_SCHEMA_VERSION,
        ):
            existing = conn.execute(
                text("SELECT version FROM schema_migrations WHERE version = :v"),
                {"v": version},
            ).scalar()
            if existing is None:
                conn.execute(
                    text(
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (:v, :ts)"
                    ),
                    {
                        "v": version,
                        "ts": datetime.now(timezone.utc).isoformat(),
                    },
                )
                logger.info(
                    "Applied database migration",
                    extra={"extra_fields": {"version": version}},
                )
