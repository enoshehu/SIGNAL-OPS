import sqlite3
import tempfile
import unittest
from pathlib import Path

from signalops.cli import main
from signalops.guard import GUARDED_TABLES, check_counts, table_counts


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
