"""Common Pydantic v2 schema primitives and provenance markers."""

from typing import Literal

from pydantic import BaseModel, Field

ProvenanceKind = Literal[
    "verified_input",
    "derived_calculation",
    "missing_information",
    "unverified_assumption",
]


class HealthResponse(BaseModel):
    """Health check payload reporting live application and SQLite status."""

    status: Literal["healthy", "degraded"]
    app_name: str
    version: str
    environment: str
    database_connected: bool
    database_dialect: str
    schema_version: str | None = None
    active_war_id: int | None = None


class ProvenanceNote(BaseModel):
    """Structured transparency note separating facts, calculations, gaps, and assumptions."""

    category: ProvenanceKind
    label: str
    detail: str
    source: str = "deterministic_war_engine"
