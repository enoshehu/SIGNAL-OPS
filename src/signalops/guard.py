"""Publication guard for the rolling live database.

The scheduled workflow restores the previous database from a release asset, collects new data,
and uploads the result with ``--clobber``. If the restore silently fails, the job would otherwise
replace months of history with a freshly created database. This module records row counts of the
durable tables before collection and refuses publication when they shrink by more than a
tolerance.

Retention legitimately deletes old rows during the same run, and after a long pause it may delete
far more than any fixed tolerance. A snapshot can therefore be restricted to rows that retention
will keep: those newer than ``since``. The check counts the same window, so retention never trips
the guard while a replaced or truncated database still does.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

GUARDED_TABLES: tuple[str, ...] = ("artifact_imports", "observations", "service_events")

# The timestamp each table's retention rule compares against (see ``retention.prune_database``).
_RETENTION_COLUMNS: dict[str, str] = {
    "artifact_imports": "retrieved_at",
    "observations": "observed_at",
    "service_events": "COALESCE(changed_at, planned_at)",
}


@dataclass(frozen=True, slots=True)
class Snapshot:
    counts: dict[str, int]
    since: datetime | None = None


@dataclass(frozen=True, slots=True)
class GuardViolation:
    table: str
    baseline: int
    current: int

    def __str__(self) -> str:
        return f"{self.table}: {self.baseline} -> {self.current} rows"


def table_counts(database: Path, since: datetime | None = None) -> dict[str, int]:
    """Count rows in each guarded table; a missing database or table counts as zero.

    With ``since``, only rows at or after that instant are counted.
    """
    if since is not None and since.tzinfo is None:
        raise ValueError("since must be timezone-aware")
    if not database.exists():
        return dict.fromkeys(GUARDED_TABLES, 0)
    uri = f"file:{database}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        existing = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        counts = {}
        for table in GUARDED_TABLES:
            if table not in existing:
                counts[table] = 0
                continue
            query = f'SELECT COUNT(*) FROM "{table}"'
            parameters: tuple[str, ...] = ()
            if since is not None:
                query += f" WHERE {_RETENTION_COLUMNS[table]} >= ?"
                parameters = (since.astimezone(UTC).isoformat(),)
            counts[table] = int(connection.execute(query, parameters).fetchone()[0])
        return counts
    finally:
        connection.close()


def check_counts(
    baseline: dict[str, int], current: dict[str, int], *, max_drop: float
) -> list[GuardViolation]:
    """Return every table whose row count fell by more than ``max_drop`` (a fraction)."""
    if not 0 <= max_drop < 1:
        raise ValueError("max_drop must be in [0, 1)")
    violations = []
    for table in GUARDED_TABLES:
        before = baseline.get(table, 0)
        after = current.get(table, 0)
        if before and after < before * (1 - max_drop):
            violations.append(GuardViolation(table, before, after))
    return violations


def write_snapshot(database: Path, output: Path, since: datetime | None = None) -> Snapshot:
    snapshot = Snapshot(table_counts(database, since), since)
    payload = {
        "since": since.astimezone(UTC).isoformat() if since else None,
        "counts": snapshot.counts,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return snapshot


def read_snapshot(path: Path) -> Snapshot:
    data = json.loads(path.read_text(encoding="utf-8"))
    since = datetime.fromisoformat(data["since"]) if data.get("since") else None
    counts = {str(key): int(value) for key, value in data["counts"].items()}
    return Snapshot(counts, since)
