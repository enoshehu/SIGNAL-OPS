"""Answer the project question: do bad-weather hours have more rail disruption?

The method is deliberately simple enough to explain in one paragraph:

1. Take every city-hour where both weather and railway data exist.
2. Mark an hour as "bad weather" for one condition (rain, strong wind, cold or heat).
3. For each bad-weather hour, look up how the *same station* performed at the *same time
   of day* in normal hours. That gives the number of cancellations and late trains we
   would expect if the weather made no difference.
4. Compare what actually happened with that expectation. A ratio of 1.0 means "no
   difference"; 1.5 means 50% more than expected.
5. Repeat the calculation 400 times on randomly resampled days to get a range of
   plausible values. If the whole range is above 1.0, the difference is called clear.

Everything here is association, not cause. The output feeds the public dashboard.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
BOOTSTRAP_ROUNDS = 400
BOOTSTRAP_SEED = 20260914
MIN_CONDITION_HOURS = 20
MIN_CONDITION_DAYS = 5
LATE_MINUTES = 6

TIME_BANDS = (
    (0, 6, "night"),
    (6, 10, "morning peak"),
    (10, 16, "daytime"),
    (16, 20, "evening peak"),
    (20, 24, "evening"),
)


def _number(row: Mapping[str, object], key: str) -> float | None:
    value = row.get(key)
    if value is None or value == "":
        return None
    return float(value)  # type: ignore[arg-type]


def _rain(row: Mapping[str, object]) -> bool | None:
    value = _number(row, "precipitation_mm")
    return None if value is None else value >= 0.1


def _wind(row: Mapping[str, object]) -> bool | None:
    value = _number(row, "wind_gust_m_s")
    return None if value is None else value >= 11.0


def _cold(row: Mapping[str, object]) -> bool | None:
    value = _number(row, "air_temperature_c")
    return None if value is None else value <= 5.0


def _heat(row: Mapping[str, object]) -> bool | None:
    value = _number(row, "air_temperature_c")
    return None if value is None else value >= 25.0


CONDITIONS: tuple[tuple[str, str, str, str, Callable[[Mapping[str, object]], bool | None]], ...] = (
    ("rain", "Rain", "rainy hours", "at least 0.1 mm of rain in the hour", _rain),
    ("wind", "Strong wind", "windy hours", "gusts of 11 m/s (about 40 km/h) or more", _wind),
    ("cold", "Cold", "cold hours", "air temperature of 5 °C or below", _cold),
    ("heat", "Heat", "hot hours", "air temperature of 25 °C or above", _heat),
)

OUTCOMES = (
    ("cancellations", "cancelled", "planned stops"),
    ("late", f"{LATE_MINUTES}+ minutes late", "trains that ran"),
)


def _band(hour_utc: str) -> str:
    local_hour = datetime.fromisoformat(hour_utc).astimezone(BERLIN).hour
    for start, end, name in TIME_BANDS:
        if start <= local_hour < end:
            return name
    return "evening"


def _outcome_counts(row: Mapping[str, object], outcome: str) -> tuple[float, float]:
    planned = float(row.get("planned_events") or 0)
    cancelled = float(row.get("cancelled_events") or 0)
    if outcome == "cancellations":
        return cancelled, planned
    ran = float(row.get("classified_change_events") or 0) - cancelled
    return float(row.get("late_events") or 0), max(ran, 0.0)


def _prepare(rows: Iterable[Mapping[str, object]]) -> list[dict[str, object]]:
    prepared = []
    for row in rows:
        if not int(row.get("paired") or 0):
            continue
        hour = str(row["hour_utc"])
        prepared.append(
            {
                "row": row,
                "day": hour[:10],
                "stratum": (str(row["city"]), _band(hour)),
            }
        )
    return prepared


def _ratio(
    items: list[dict[str, object]],
    flag: Callable[[Mapping[str, object]], bool | None],
    outcome: str,
) -> dict[str, float] | None:
    normal_num: dict[object, float] = defaultdict(float)
    normal_den: dict[object, float] = defaultdict(float)
    bad: list[tuple[object, float, float]] = []
    for item in items:
        row = item["row"]
        state = flag(row)  # type: ignore[arg-type]
        if state is None:
            continue
        numerator, denominator = _outcome_counts(row, outcome)  # type: ignore[arg-type]
        if denominator <= 0:
            continue
        if state:
            bad.append((item["stratum"], numerator, denominator))
        else:
            normal_num[item["stratum"]] += numerator
            normal_den[item["stratum"]] += denominator
    observed = expected = exposure = 0.0
    for stratum, numerator, denominator in bad:
        if normal_den[stratum] <= 0:
            continue
        observed += numerator
        exposure += denominator
        expected += denominator * normal_num[stratum] / normal_den[stratum]
    if exposure <= 0 or expected <= 0:
        return None
    return {
        "observed": observed,
        "expected": expected,
        "exposure": exposure,
        "ratio": observed / expected,
    }


def _verdict(low: float | None, high: float | None) -> str:
    if low is None or high is None:
        return "not enough data"
    if low > 1.0:
        return "more"
    if high < 1.0:
        return "fewer"
    return "no clear difference"


def _percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(share * (len(ordered) - 1))))
    return ordered[index]


def weather_effects(rows: Iterable[Mapping[str, object]]) -> dict[str, object]:
    """Return the published answer, one block per weather condition and outcome."""
    items = _prepare(rows)
    days = sorted({str(item["day"]) for item in items})
    by_day: dict[str, list[dict[str, object]]] = defaultdict(list)
    for item in items:
        by_day[str(item["day"])].append(item)

    rng = random.Random(BOOTSTRAP_SEED)
    samples: list[list[dict[str, object]]] = []
    if days:
        for _ in range(BOOTSTRAP_ROUNDS):
            chosen = [days[rng.randrange(len(days))] for _ in days]
            samples.append([item for day in chosen for item in by_day[day]])

    conditions = []
    for key, label, plural, definition, flag in CONDITIONS:
        flagged = [item for item in items if flag(item["row"]) is True]  # type: ignore[arg-type]
        hours = len(flagged)
        condition_days = len({item["day"] for item in flagged})
        enough = hours >= MIN_CONDITION_HOURS and condition_days >= MIN_CONDITION_DAYS
        outcomes = []
        for outcome_key, outcome_label, unit in OUTCOMES:
            point = _ratio(items, flag, outcome_key) if enough else None
            low = high = None
            if point is not None:
                ratios = [
                    result["ratio"]
                    for sample in samples
                    if (result := _ratio(sample, flag, outcome_key)) is not None
                ]
                if len(ratios) >= BOOTSTRAP_ROUNDS // 2:
                    low, high = _percentile(ratios, 0.025), _percentile(ratios, 0.975)
            outcomes.append(
                {
                    "key": outcome_key,
                    "label": outcome_label,
                    "unit": unit,
                    "observedRate": round(point["observed"] / point["exposure"], 4)
                    if point
                    else None,
                    "expectedRate": round(point["expected"] / point["exposure"], 4)
                    if point
                    else None,
                    "observed": round(point["observed"]) if point else None,
                    "expected": round(point["expected"], 1) if point else None,
                    "ratio": round(point["ratio"], 3) if point else None,
                    "low": round(low, 3) if low is not None else None,
                    "high": round(high, 3) if high is not None else None,
                    "verdict": _verdict(low, high),
                }
            )
        conditions.append(
            {
                "key": key,
                "label": label,
                "plural": plural,
                "definition": definition,
                "hours": hours,
                "days": condition_days,
                "enoughData": enough,
                "outcomes": outcomes,
            }
        )

    return {
        "question": (
            "Does bad weather come with more cancelled or late trains at Düsseldorf, "
            "Duisburg, Essen and Köln?"
        ),
        "pairedHours": len(items),
        "days": len(days),
        "window": {"start": days[0] if days else None, "end": days[-1] if days else None},
        "lateMinutes": LATE_MINUTES,
        "minimumHours": MIN_CONDITION_HOURS,
        "minimumDays": MIN_CONDITION_DAYS,
        "bootstrapRounds": BOOTSTRAP_ROUNDS,
        "conditions": conditions,
        "answer": _answer(conditions),
    }


def _answer(conditions: list[dict[str, object]]) -> dict[str, object]:
    tested = [condition for condition in conditions if condition["enoughData"]]
    findings = [
        (condition, outcome)
        for condition in tested
        for outcome in condition["outcomes"]  # type: ignore[union-attr]
        if outcome["verdict"] == "more"
    ]
    if not tested:
        return {
            "short": "Not enough data yet.",
            "detail": "No weather condition has enough paired hours to compare yet.",
            "findings": [],
        }
    if not findings:
        return {
            "short": "No clear link so far.",
            "detail": (
                "None of the tested weather conditions came with clearly more cancelled or "
                "late trains than normal hours at the same stations and times of day."
            ),
            "findings": [],
        }
    parts = []
    for condition, outcome in findings:
        extra = round((float(outcome["ratio"]) - 1) * 100)
        what = "cancellations" if outcome["key"] == "cancellations" else "late trains"
        parts.append(f"{condition['plural']} had about {extra}% more {what}")
    found = {str(condition["key"]) for condition, _ in findings}
    unclear = [
        str(condition["label"]).lower() for condition in tested if condition["key"] not in found
    ]
    detail = " and ".join(parts) + " than normal hours at the same station and time of day."
    detail = detail[0].upper() + detail[1:]
    if unclear:
        names = ", ".join(unclear[:-1]) + (" or " if len(unclear) > 1 else "") + unclear[-1]
        detail += f" We found no clear difference for {names}."
    return {
        "short": "Partly." if len(findings) < len(tested) * len(OUTCOMES) else "Yes.",
        "detail": detail,
        "findings": [
            {"condition": condition["key"], "outcome": outcome["key"]}
            for condition, outcome in findings
        ],
    }
