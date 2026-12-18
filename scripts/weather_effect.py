"""Estimate the association between hourly weather and train delays at the monitored hubs.

Model
-----
Unit: one city-hour with at least one planned event matched to a change record.
Outcome: number of matched events at least 6 minutes late (``delayed_6_events``), Deutsche
Bahn's punctuality threshold; the 16-minute threshold and cancellations are reported as
secondary outcomes.
Exposure: ``log(matched events)`` as an offset, so coefficients describe delay *rates*.
Family: negative binomial with the dispersion parameter estimated by maximum likelihood; delay
counts are overdispersed relative to Poisson (the script reports Pearson chi2/df).
Controls: city, local hour of day, local weekday, air temperature, and a leave-one-out network
delay rate (the same hour's delay share at the *other* hubs), which absorbs network-wide
disruptions that are unrelated to local weather.
Uncertainty: standard errors clustered by local calendar day, because hours on the same day
share disruptions and are not independent.

The result is an association at station-hour level, not a causal effect.

Requires the optional ``analysis`` extra: ``pip install -e '.[analysis]'``.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
except ImportError as exc:  # pragma: no cover - depends on optional extra
    raise SystemExit("Install the analysis extra: pip install -e '.[analysis]'") from exc

from signalops.analysis import hourly_summary

RAIN_MM = 0.1
HEAVY_RAIN_MM = 2.5
STRONG_GUST_M_S = 15.0
CONTROLS = "air_temperature_c + C(city) + C(hod) + C(weekday)"


@dataclass(frozen=True)
class Estimate:
    term: str
    rate_ratio: float
    low: float
    high: float
    p_value: float


def load_frame(database: Path) -> pd.DataFrame:
    frame = pd.DataFrame(hourly_summary(database))
    frame = frame[(frame["paired"] == 1) & (frame["matched_change_events"] > 0)].copy()
    numeric = [
        "matched_change_events",
        "delayed_6_events",
        "delayed_16_events",
        "cancelled_events",
        "precipitation_mm",
        "wind_gust_m_s",
        "air_temperature_c",
    ]
    frame[numeric] = frame[numeric].apply(pd.to_numeric, errors="coerce")
    frame = frame.dropna(subset=numeric)
    local = pd.to_datetime(frame["hour_utc"], utc=True).dt.tz_convert("Europe/Berlin")
    frame["hod"] = local.dt.hour
    frame["weekday"] = local.dt.day_of_week
    frame["day"] = local.dt.strftime("%Y-%m-%d")
    frame["rain"] = (frame["precipitation_mm"] >= RAIN_MM).astype(int)
    frame["log_exposure"] = np.log(frame["matched_change_events"])
    for outcome in ("delayed_6_events", "delayed_16_events", "cancelled_events"):
        hour_total = frame.groupby("hour_utc")[[outcome, "matched_change_events"]].transform("sum")
        others = hour_total["matched_change_events"] - frame["matched_change_events"]
        frame[f"network_{outcome}"] = (hour_total[outcome] - frame[outcome]) / others.where(
            others > 0
        )
    return frame


def fit(frame: pd.DataFrame, outcome: str, rhs: str) -> tuple[list[Estimate], dict[str, float]]:
    data = frame.dropna(subset=[c for c in frame.columns if c.startswith("network_")])
    model = smf.negativebinomial(
        f"{outcome} ~ {rhs}", data, offset=data["log_exposure"], loglike_method="nb2"
    )
    result = model.fit(
        disp=False,
        maxiter=500,
        cov_type="cluster",
        cov_kwds={"groups": pd.factorize(data["day"])[0]},
    )
    estimates = []
    for term in ("rain", "wind_gust_m_s"):
        beta, se = result.params[term], result.bse[term]
        estimates.append(
            Estimate(
                term,
                float(np.exp(beta)),
                float(np.exp(beta - 1.96 * se)),
                float(np.exp(beta + 1.96 * se)),
                float(result.pvalues[term]),
            )
        )
    poisson = smf.glm(
        f"{outcome} ~ {rhs}", data, family=sm.families.Poisson(), offset=data["log_exposure"]
    ).fit()
    stats = {
        "n": float(len(data)),
        "days": float(data["day"].nunique()),
        "alpha": float(result.params["alpha"]),
        "overdispersion": float(poisson.pearson_chi2 / poisson.df_resid),
    }
    return estimates, stats


def report(database: Path) -> str:
    frame = load_frame(database)
    matched = int(frame["matched_change_events"].sum())
    share6 = frame["delayed_6_events"].sum() / matched
    share16 = frame["delayed_16_events"].sum() / matched
    rain_rows = frame[frame["rain"] == 1]
    dry_rows = frame[frame["rain"] == 0]

    per_city = ", ".join(f"{city} {n}" for city, n in frame.groupby("city").size().items())
    span = f"{frame['hour_utc'].min()[:10]} to {frame['hour_utc'].max()[:10]}"
    heavy = int((frame["precipitation_mm"] >= HEAVY_RAIN_MM).sum())
    gusty = int((frame["wind_gust_m_s"] >= STRONG_GUST_M_S).sum())
    rain_share = rain_rows["delayed_6_events"].sum() / rain_rows["matched_change_events"].sum()
    dry_share = dry_rows["delayed_6_events"].sum() / dry_rows["matched_change_events"].sum()
    lines = [
        "# Weather and train delays: association estimate",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `scripts/weather_effect.py`.",
        "",
        "## Data",
        "",
        f"- Paired city-hours with matched events: **{len(frame)}** across "
        + f"{frame['day'].nunique()} local days ({span})",
        f"- Per city: {per_city}",
        f"- Matched events: {matched}; ≥6 min late: {share6:.1%}; ≥16 min late: {share16:.1%}",
        f"- Hours with rain ≥{RAIN_MM} mm: {len(rain_rows)}; heavy rain ≥{HEAVY_RAIN_MM} mm: "
        + f"{heavy}; gusts ≥{STRONG_GUST_M_S:g} m/s: {gusty}",
        "",
        "## Descriptive comparison",
        "",
        "| Hours | City-hours | ≥6 min share |",
        "|---|---:|---:|",
        f"| Rain ≥{RAIN_MM} mm | {len(rain_rows)} | {rain_share:.1%} |",
        f"| Dry | {len(dry_rows)} | {dry_share:.1%} |",
        "",
        "## Negative-binomial rate ratios (95% CI, day-clustered)",
        "",
        "| Outcome | Model | Term | Rate ratio | 95% CI | p | n | α | Poisson χ²/df |",
        "|---|---|---|---:|---|---:|---:|---:|---:|",
    ]
    specs = {
        "weather only": "rain + wind_gust_m_s",
        "+ controls": f"rain + wind_gust_m_s + {CONTROLS}",
        "+ controls + network": f"rain + wind_gust_m_s + {CONTROLS} + network_{{outcome}}",
    }
    outcomes = (
        ("delayed_6_events", "≥6 min"),
        ("delayed_16_events", "≥16 min"),
        ("cancelled_events", "cancelled"),
    )
    for outcome, label in outcomes:
        for name, rhs in specs.items():
            estimates, stats = fit(frame, outcome, rhs.format(outcome=outcome))
            for estimate in estimates:
                term = "rain (yes/no)" if estimate.term == "rain" else "gust (per m/s)"
                lines.append(
                    f"| {label} | {name} | {term} | {estimate.rate_ratio:.3f} | "
                    f"[{estimate.low:.3f}, {estimate.high:.3f}] | {estimate.p_value:.3f} | "
                    f"{int(stats['n'])} | {stats['alpha']:.2f} | {stats['overdispersion']:.2f} |"
                )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    text = report(args.database)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
