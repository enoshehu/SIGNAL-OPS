"""Source-independent ingestion: download, preserve, verify, parse, and store.

Every collection path (``signalops ingest``, ``signalops sync``) runs through this class, so the
order of operations is defined once: the raw response is written and read back *verified*
before anything is parsed, and parsing always happens on the verified copy. A record store is
optional so that a download can be preserved without being loaded.
"""

from __future__ import annotations

from signalops.domain import IngestionResult
from signalops.ports import RawArtifactStore, RecordStore, SourceAdapter


class IngestionPipeline:
    def __init__(
        self, raw_store: RawArtifactStore, record_store: RecordStore | None = None
    ) -> None:
        self.raw_store = raw_store
        self.record_store = record_store

    def run(self, source: SourceAdapter) -> IngestionResult:
        artifact = source.download()
        artifact_path = self.raw_store.save(artifact)
        verified = self.raw_store.load(artifact_path)
        records = list(source.parse(verified))
        checksum = verified.provenance.get("sha256")
        if self.record_store is None:
            return IngestionResult(source.name, artifact_path, len(records), checksum=checksum)
        stored = self.record_store.store(verified, artifact_path, records)
        return IngestionResult(
            source.name,
            artifact_path,
            stored.records_seen,
            records_inserted=stored.records_inserted,
            checksum=checksum,
        )
