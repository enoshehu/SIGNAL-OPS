import unittest
from datetime import UTC, datetime, timedelta

from signalops.weather_effect import weather_effects


def hour_row(when: datetime, *, gust: float, cancelled: int, city: str = "essen") -> dict:
    return {
        "city": city,
        "hour_utc": when.isoformat(),
        "paired": 1,
        "planned_events": 100,
        "classified_change_events": 100,
        "cancelled_events": cancelled,
        "late_events": (100 - cancelled) // 5,
        "precipitation_mm": 0.0,
        "wind_gust_m_s": gust,
        "air_temperature_c": 12.0,
    }


class WeatherEffectTests(unittest.TestCase):
    def test_strong_wind_with_double_cancellations_is_reported_as_more(self) -> None:
        start = datetime(2026, 10, 1, 8, tzinfo=UTC)
        rows = []
        for day in range(30):
            for hour in range(2):
                when = start + timedelta(days=day, hours=hour)
                windy = day % 3 == 0
                rows.append(
                    hour_row(when, gust=15.0 if windy else 4.0, cancelled=10 if windy else 5)
                )

        result = weather_effects(rows)

        wind = next(c for c in result["conditions"] if c["key"] == "wind")
        cancellations = wind["outcomes"][0]
        self.assertTrue(wind["enoughData"])
        self.assertEqual(cancellations["ratio"], 2.0)
        self.assertEqual(cancellations["verdict"], "more")
        self.assertEqual(result["answer"]["short"], "Partly.")
        self.assertIn("Windy hours had about 100% more cancellations", result["answer"]["detail"])
        rain = next(c for c in result["conditions"] if c["key"] == "rain")
        self.assertFalse(rain["enoughData"])

    def test_identical_weather_and_rail_gives_no_clear_link(self) -> None:
        start = datetime(2026, 10, 1, 8, tzinfo=UTC)
        rows = [
            hour_row(start + timedelta(days=day), gust=15.0 if day % 2 else 4.0, cancelled=5)
            for day in range(60)
        ]

        result = weather_effects(rows)

        self.assertEqual(result["answer"]["short"], "No clear link so far.")

    def test_comparison_uses_same_station_only(self) -> None:
        # Essen always has more cancellations and is the only windy city. Without
        # matching by station the wind would look harmful.
        start = datetime(2026, 10, 1, 8, tzinfo=UTC)
        rows = []
        for day in range(40):
            when = start + timedelta(days=day)
            windy = day % 2 == 0
            rows.append(hour_row(when, gust=15.0 if windy else 4.0, cancelled=20))
            rows.append(hour_row(when, gust=4.0, cancelled=2, city="koeln"))

        wind = next(c for c in weather_effects(rows)["conditions"] if c["key"] == "wind")

        self.assertEqual(wind["outcomes"][0]["ratio"], 1.0)

    def test_no_paired_rows_means_not_enough_data(self) -> None:
        self.assertEqual(weather_effects([])["answer"]["short"], "Not enough data yet.")


if __name__ == "__main__":
    unittest.main()
