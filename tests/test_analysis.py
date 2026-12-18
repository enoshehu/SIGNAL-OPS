import csv
import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from signalops.analysis import COLUMNS, export_hourly_csv, hourly_summary
from signalops.universal import SCHEMA


def create_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        "CREATE TABLE artifact_imports (id INTEGER PRIMARY KEY, retrieved_at TEXT NOT NULL)"
    )
    connection.executescript(SCHEMA)


class AnalysisTests(unittest.TestCase):
    def test_live_import_extends_archive_without_hiding_history(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("dwd:01303", "weather_station", "Essen-Bredeney", '{"city":"essen"}'),
                )
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [
                        (1, "2026-09-14T10:00:00+00:00"),
                        (2, "2026-09-14T11:00:00+00:00"),
                    ],
                )
                connection.executemany(
                    "INSERT INTO observations VALUES (?, ?, 'dwd:01303', ?, ?, ?, ?, ?, '{}')",
                    [
                        (
                            "archive-08",
                            "dwd_weather",
                            1,
                            "2026-09-14T08:00:00+00:00",
                            "air_temperature",
                            12.0,
                            "°C",
                        ),
                        (
                            "archive-09",
                            "dwd_weather",
                            1,
                            "2026-09-14T09:00:00+00:00",
                            "air_temperature",
                            13.0,
                            "°C",
                        ),
                        (
                            "live-09",
                            "dwd_live_observations",
                            2,
                            "2026-09-14T09:00:00+00:00",
                            "air_temperature",
                            14.0,
                            "°C",
                        ),
                        (
                            "live-10",
                            "dwd_live_observations",
                            2,
                            "2026-09-14T10:00:00+00:00",
                            "air_temperature",
                            15.0,
                            "°C",
                        ),
                        (
                            "archive-gust-10",
                            "dwd_wind_gust",
                            1,
                            "2026-09-14T10:00:00+00:00",
                            "wind_gust",
                            None,
                            "m/s",
                        ),
                        (
                            "gust-10",
                            "dwd_live_observations",
                            2,
                            "2026-09-14T10:00:00+00:00",
                            "wind_gust",
                            9.5,
                            "m/s",
                        ),
                    ],
                )

            rows = hourly_summary(database)

        self.assertEqual(
            [row["hour_utc"] for row in rows],
            [
                "2026-09-14T08:00:00+00:00",
                "2026-09-14T09:00:00+00:00",
                "2026-09-14T10:00:00+00:00",
            ],
        )
        self.assertEqual(rows[1]["air_temperature_c"], 13.0)
        self.assertEqual(rows[2]["air_temperature_c"], 15.0)
        self.assertEqual(rows[2]["wind_gust_m_s"], 9.5)

    def test_pairs_same_city_hour_and_keeps_unmatched_hours(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [
                        (1, "2026-09-14T16:00:00+00:00"),
                        (2, "2026-09-14T17:00:00+00:00"),
                        (3, "2026-09-14T18:00:00+00:00"),
                    ],
                )
                connection.executemany(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    [
                        (
                            "dwd:01303",
                            "weather_station",
                            "Essen-Bredeney",
                            json.dumps({"city": "essen"}),
                        ),
                        ("db:8000098", "rail_station", "Essen Hbf", json.dumps({"city": "essen"})),
                        (
                            "dwd:13670",
                            "weather_station",
                            "Duisburg-Baerl",
                            json.dumps({"city": "duisburg"}),
                        ),
                    ],
                )
                connection.executemany(
                    "INSERT INTO observations VALUES (?, 'dwd_weather', ?, ?, ?, ?, ?, ?, '{}')",
                    [
                        (
                            "w1",
                            "dwd:01303",
                            1,
                            "2026-09-14T17:00:00+00:00",
                            "air_temperature",
                            18.0,
                            "°C",
                        ),
                        (
                            "w2",
                            "dwd:01303",
                            1,
                            "2026-09-14T17:00:00+00:00",
                            "relative_humidity",
                            70.0,
                            "%",
                        ),
                        (
                            "w3",
                            "dwd:13670",
                            1,
                            "2026-09-14T17:00:00+00:00",
                            "air_temperature",
                            17.0,
                            "°C",
                        ),
                        (
                            "w4",
                            "dwd:01303",
                            3,
                            "2026-09-14T17:00:00+00:00",
                            "air_temperature",
                            19.0,
                            "°C",
                        ),
                        (
                            "w5",
                            "dwd:01303",
                            3,
                            "2026-09-14T17:00:00+00:00",
                            "relative_humidity",
                            69.0,
                            "%",
                        ),
                    ],
                )
                connection.execute(
                    "INSERT INTO service_events VALUES "
                    "('r1', 'db_timetables', 'db:8000098', 2, 'stop-1', 'departure', "
                    "'2026-09-14T17:20:00+00:00', NULL, 'planned', '{}')"
                )
            rows = hourly_summary(database)

        self.assertEqual(len(rows), 2)
        essen = next(row for row in rows if row["city"] == "essen")
        duisburg = next(row for row in rows if row["city"] == "duisburg")
        self.assertEqual(essen["paired"], 1)
        self.assertEqual(essen["planned_departures"], 1)
        self.assertEqual(essen["air_temperature_c"], 19.0)
        self.assertEqual(essen["temperature_station"], "Essen-Bredeney")
        self.assertEqual(essen["temperature_source"], "dwd_weather")
        self.assertEqual(duisburg["rail_available"], 0)
        self.assertIsNone(duisburg["planned_events"])

    def test_export_has_stable_columns(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            output = Path(directory) / "out" / "summary.csv"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
            self.assertEqual(export_hourly_csv(database, output), 0)
            with output.open(encoding="utf-8", newline="") as handle:
                self.assertEqual(tuple(next(csv.reader(handle))), COLUMNS)

    def test_keeps_separate_plan_hours_and_merges_only_matching_changes(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [
                        (1, "2026-09-14T16:00:00+00:00"),
                        (2, "2026-09-14T17:00:00+00:00"),
                        (3, "2026-09-14T18:00:00+00:00"),
                    ],
                )
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("db:8000098", "rail_station", "Essen Hbf", json.dumps({"city": "essen"})),
                )
                connection.executemany(
                    "INSERT INTO service_events VALUES (?, 'db_timetables', 'db:8000098', ?, ?, "
                    "'departure', ?, ?, ?, '{}')",
                    [
                        ("plan-1", 1, "stop-1", "2026-09-14T17:20:00+00:00", None, "planned"),
                        ("plan-2", 2, "stop-2", "2026-09-14T18:20:00+00:00", None, "planned"),
                        ("change-1", 3, "stop-1", None, "2026-09-14T17:30:00+00:00", "changed"),
                        ("change-2", 3, "stop-2", None, "2026-09-14T18:20:00+00:00", "cancelled"),
                        ("unmatched", 3, "stop-3", None, "2026-09-14T19:00:00+00:00", "changed"),
                    ],
                )

            rows = hourly_summary(database)

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["planned_events"], 1)
        self.assertEqual(rows[0]["matched_change_events"], 1)
        self.assertEqual(rows[0]["delayed_events"], 1)
        self.assertEqual(rows[0]["classified_change_events"], 1)
        self.assertAlmostEqual(rows[0]["positive_delay_minutes_total"], 10.0, places=5)
        self.assertEqual(rows[0]["average_delay_minutes"], 10.0)
        self.assertEqual(rows[1]["cancelled_events"], 1)

    def test_punctuality_thresholds_follow_deutsche_bahn_definition(self) -> None:
        """5 min late is on time; exactly 6 and exactly 16 count at their thresholds."""
        delays = {"s5": 5, "s6": 6, "s15": 15, "s16": 16}
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [(1, "2026-09-14T16:00:00+00:00"), (2, "2026-09-14T18:00:00+00:00")],
                )
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("db:8000098", "rail_station", "Essen Hbf", json.dumps({"city": "essen"})),
                )
                rows = []
                for stop, minutes in delays.items():
                    rows.append(
                        (f"p-{stop}", 1, stop, "2026-09-14T17:00:00+00:00", None, "planned")
                    )
                    rows.append(
                        (
                            f"c-{stop}",
                            2,
                            stop,
                            None,
                            f"2026-09-14T17:{minutes:02d}:00+00:00",
                            "changed",
                        )
                    )
                connection.executemany(
                    "INSERT INTO service_events VALUES (?, 'db_timetables', 'db:8000098', ?, ?, "
                    "'departure', ?, ?, ?, '{}')",
                    rows,
                )

            (row,) = hourly_summary(database)

        self.assertEqual(row["delayed_events"], 4)
        self.assertEqual(row["delayed_6_events"], 3)
        self.assertEqual(row["delayed_16_events"], 1)
        self.assertEqual(row["delayed_6_forecast_events"], 0)  # retrieved after the stops

    def test_delay_seen_only_before_the_stop_is_flagged_as_forecast(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [
                        (1, "2026-09-14T16:00:00+00:00"),
                        (2, "2026-09-14T16:50:00+00:00"),  # before the expected 17:10
                        (3, "2026-09-14T17:30:00+00:00"),  # after the expected 17:12
                    ],
                )
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("db:8000098", "rail_station", "Essen Hbf", json.dumps({"city": "essen"})),
                )
                connection.executemany(
                    "INSERT INTO service_events VALUES (?, 'db_timetables', 'db:8000098', ?, ?, "
                    "'departure', ?, ?, ?, '{}')",
                    [
                        ("p-a", 1, "a", "2026-09-14T17:00:00+00:00", None, "planned"),
                        ("p-b", 1, "b", "2026-09-14T17:00:00+00:00", None, "planned"),
                        ("c-a", 2, "a", None, "2026-09-14T17:10:00+00:00", "changed"),
                        ("c-b", 3, "b", None, "2026-09-14T17:12:00+00:00", "changed"),
                    ],
                )

            (row,) = hourly_summary(database)

        self.assertEqual(row["delayed_6_events"], 2)
        self.assertEqual(row["delayed_6_forecast_events"], 1)

    def test_source_retrieval_time_wins_over_replay_order(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("dwd:01303", "weather_station", "Essen-Bredeney", '{"city":"essen"}'),
                )
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [
                        (1, "2026-09-15T10:00:00+00:00"),
                        (2, "2026-09-14T10:00:00+00:00"),
                    ],
                )
                connection.executemany(
                    "INSERT INTO observations VALUES (?, 'dwd_weather', 'dwd:01303', ?, "
                    "'2026-09-14T09:00:00+00:00', 'air_temperature', ?, '°C', '{}')",
                    [("newer-source", 1, 20.0), ("older-replayed-later", 2, 10.0)],
                )

            rows = hourly_summary(database)

        self.assertEqual(rows[0]["air_temperature_c"], 20.0)

    def test_later_non_time_change_keeps_last_changed_time(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "signalops.sqlite"
            with closing(sqlite3.connect(database)) as connection, connection:
                create_schema(connection)
                connection.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("db:8000098", "rail_station", "Essen Hbf", '{"city":"essen"}'),
                )
                connection.executemany(
                    "INSERT INTO artifact_imports VALUES (?, ?)",
                    [
                        (1, "2026-09-14T16:00:00+00:00"),
                        (2, "2026-09-14T17:00:00+00:00"),
                        (3, "2026-09-14T18:00:00+00:00"),
                    ],
                )
                connection.executemany(
                    "INSERT INTO service_events VALUES (?, ?, 'db:8000098', ?, 'stop-1', "
                    "'departure', ?, ?, ?, '{}')",
                    [
                        (
                            "plan",
                            "db_timetables",
                            1,
                            "2026-09-14T17:20:00+00:00",
                            None,
                            "planned",
                        ),
                        (
                            "timed-change",
                            "db_changes",
                            2,
                            None,
                            "2026-09-14T17:30:00+00:00",
                            "changed",
                        ),
                        ("platform-change", "db_changes", 3, None, None, "changed"),
                    ],
                )

            rows = hourly_summary(database)

        self.assertEqual(rows[0]["matched_change_events"], 1)
        self.assertEqual(rows[0]["average_delay_minutes"], 10.0)
