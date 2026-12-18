import sqlite3
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from signalops.cli import main
from signalops.guard import (
    GUARDED_TABLES,
    check_counts,
    read_snapshot,
    table_counts,
    write_snapshot,
)


def _database(path: Path, rows: int) -> None:
    with sqlite3.connect(path) as connection:
        for table in GUARDED_TABLES:
            connection.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)")
            connection.executemany(f"INSERT INTO {table} DEFAULT VALUES", [()] * rows)
    connection.close()


class GuardTests(unittest.TestCase):
    def test_missing_database_counts_as_empty(self) -> None:
        counts = table_counts(Path("/nonexistent/signalops.sqlite"))
        self.assertEqual(set(counts.values()), {0})

    def test_retention_sized_drop_is_tolerated(self) -> None:
        baseline = dict.fromkeys(GUARDED_TABLES, 1000)
        current = dict.fromkeys(GUARDED_TABLES, 950)
        self.assertEqual(check_counts(baseline, current, max_drop=0.10), [])

    def test_replaced_database_is_refused(self) -> None:
        baseline = dict.fromkeys(GUARDED_TABLES, 1000)
        current = dict.fromkeys(GUARDED_TABLES, 12)
        violations = check_counts(baseline, current, max_drop=0.10)
        self.assertEqual([v.table for v in violations], list(GUARDED_TABLES))

    def test_first_run_with_empty_baseline_passes(self) -> None:
        self.assertEqual(check_counts(dict.fromkeys(GUARDED_TABLES, 0), {}, max_drop=0.10), [])

    def test_invalid_tolerance_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            check_counts({}, {}, max_drop=1.0)

    def test_cli_round_trip_refuses_shrunken_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before, after = root / "before.sqlite", root / "after.sqlite"
            baseline = root / "baseline.json"
            _database(before, 100)
            _database(after, 3)
            self.assertEqual(
                main(["guard", "snapshot", "--database", str(before), "--baseline", str(baseline)]),
                0,
            )
            self.assertEqual(
                main(["guard", "check", "--database", str(before), "--baseline", str(baseline)]),
                0,
            )
            self.assertEqual(
                main(["guard", "check", "--database", str(after), "--baseline", str(baseline)]),
                3,
            )


if __name__ == "__main__":
    unittest.main()


def _timed_database(path: Path, timestamps: list[str]) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE artifact_imports (retrieved_at TEXT)")
        connection.execute("CREATE TABLE observations (observed_at TEXT)")
        connection.execute("CREATE TABLE service_events (planned_at TEXT, changed_at TEXT)")
        for stamp in timestamps:
            connection.execute("INSERT INTO artifact_imports VALUES (?)", (stamp,))
            connection.execute("INSERT INTO observations VALUES (?)", (stamp,))
            connection.execute("INSERT INTO service_events VALUES (?, NULL)", (stamp,))
    connection.close()


class RetainedWindowTests(unittest.TestCase):
    """After a long pause, retention may delete most rows; that must not block publication."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.since = datetime(2027, 3, 1, tzinfo=UTC)
        old = ["2026-09-15T10:00:00+00:00"] * 90
        recent = ["2027-03-10T10:00:00+00:00"] * 10
        self.before = self.root / "before.sqlite"
        _timed_database(self.before, old + recent)
        self.baseline = self.root / "baseline.json"
        write_snapshot(self.before, self.baseline, self.since)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_snapshot_counts_only_retained_rows(self) -> None:
        snapshot = read_snapshot(self.baseline)
        self.assertEqual(snapshot.since, self.since)
        self.assertEqual(set(snapshot.counts.values()), {10})

    def test_retention_of_old_rows_passes(self) -> None:
        after = self.root / "after.sqlite"
        _timed_database(after, ["2027-03-10T10:00:00+00:00"] * 10)
        baseline = read_snapshot(self.baseline)
        current = table_counts(after, baseline.since)
        self.assertEqual(check_counts(baseline.counts, current, max_drop=0.10), [])

    def test_lost_recent_rows_are_refused(self) -> None:
        after = self.root / "after.sqlite"
        _timed_database(after, [])
        baseline = read_snapshot(self.baseline)
        current = table_counts(after, baseline.since)
        self.assertEqual(len(check_counts(baseline.counts, current, max_drop=0.10)), 3)

    def test_naive_since_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            table_counts(self.before, datetime(2027, 3, 1))
