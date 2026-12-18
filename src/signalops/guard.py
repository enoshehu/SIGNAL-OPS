"""Publication guard for the rolling live database.

The scheduled workflow restores the previous database from a release asset, collects new data,
and uploads the result with ``--clobber``. If the restore silently fails, the job would otherwise
replace months of history with a freshly created database. This module records row counts of the
durable tables before collection and refuses publication when they shrink by more than retention
can explain.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

GUARDED_TABLES: tuple[str, ...] = ("artifact_imports", "observations", "service_events")


@dataclass(frozen=True, slots=True)
class GuardViolation:
    table: str
    baseline: int
    current: int

    def __str__(self) -> str:
        return f"{self.table}: {self.baseline} -> {self.current} rows"


def table_counts(database: Path) -> dict[str, int]:
    """Count rows in each guarded table; a missing database or table counts as zero."""
    if not database.exists():
        return dict.fromkeys(GUARDED_TABLES, 0)
    uri = f"file:{database}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        existing = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        return {
            table: (
                int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
                if table in existing
                else 0
            )
            for table in GUARDED_TABLES
        }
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


def write_snapshot(database: Path, output: Path) -> dict[str, int]:
    counts = table_counts(database)
    output.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return counts


def read_snapshot(path: Path) -> dict[str, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(key): int(value) for key, value in data.items()}
