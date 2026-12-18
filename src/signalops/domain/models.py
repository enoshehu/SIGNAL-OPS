"""Source-independent domain types."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class RawArtifact:
    """An HTTP response preserved before parsing or transformation."""

    source: str
    external_id: str
    filename: str
    retrieved_at: datetime
    content: bytes
    content_type: str
    provenance: Mapping[str, str]

    def __post_init__(self) -> None:
        if self.retrieved_at.tzinfo is None:
            raise ValueError("retrieved_at must be timezone-aware")
        if not self.source or not self.external_id or not self.filename:
            raise ValueError("source, external_id, and filename are required")


@dataclass(frozen=True, slots=True)
class RawRecord:
    source: str
    external_id: str
    retrieved_at: datetime
    payload: Mapping[str, Any]
    provenance: Mapping[str, str]

    def __post_init__(self) -> None:
        if self.retrieved_at.tzinfo is None:
            raise ValueError("retrieved_at must be timezone-aware")
        if not self.source or not self.external_id:
            raise ValueError("source and external_id are required")


@dataclass(frozen=True, slots=True)
class StorageResult:
    records_seen: int
    records_inserted: int


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Outcome of one download -> preserve -> verify -> parse -> store cycle."""

    source: str
    artifact_path: Path
    records_parsed: int
    records_inserted: int | None = None
    checksum: str | None = None
