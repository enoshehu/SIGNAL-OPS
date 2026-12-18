"""Boundary contracts used by the core pipeline.

The pipeline, synchronizer and replay tools depend only on these protocols. Concrete adapters
(DWD, Deutsche Bahn, file system, SQLite, in-memory fakes) satisfy them structurally, and are
chosen in one place: ``signalops.registry``.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from signalops.domain import RawArtifact, RawRecord, StorageResult


class SourceAdapter(Protocol):
    """Downloads one raw response and parses it; knows nothing about storage."""

    name: str

    @property
    def url(self) -> str: ...

    @property
    def ready(self) -> bool: ...

    def download(self) -> RawArtifact: ...

    def parse(self, artifact: RawArtifact) -> Iterable[RawRecord]: ...


class RawArtifactStore(Protocol):
    """Preserves raw responses byte-for-byte and returns them verified."""

    def save(self, artifact: RawArtifact) -> Path: ...

    def load(self, path: Path) -> RawArtifact: ...


class RecordStore(Protocol):
    """Persists parsed records idempotently, keyed by artifact checksum."""

    def store(
        self, artifact: RawArtifact, artifact_path: Path, records: Iterable[RawRecord]
    ) -> StorageResult: ...
