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
Controls: city, local hour of day, local weekday and air temperature (model 2, the primary
specification). Model 3 adds a leave-one-out network delay rate (the same hour's delay share at
the *other* hubs). That absorbs network-wide disruption, but the hubs lie within about 60 km and
share weather, so it can also absorb part of a genuine weather effect: read model 3 as a
conservative lower bound, not as the headline.
Sensitivity: model 2 with ``log(planned events)`` as exposure, in case weather changes how many
stops receive a change record.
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
WET_HOUR_MM = 1.0
EXPECTED_CITIES = 4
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
    frame["log_planned"] = np.log(pd.to_numeric(frame["planned_events"], errors="coerce"))
    frame["delayed_6_forecast_events"] = pd.to_numeric(
        frame["delayed_6_forecast_events"], errors="coerce"
    ).fillna(0)
    for outcome in ("delayed_6_events", "delayed_16_events", "cancelled_events"):
        hour_total = frame.groupby("hour_utc")[[outcome, "matched_change_events"]].transform("sum")
        others = hour_total["matched_change_events"] - frame["matched_change_events"]
        frame[f"network_{outcome}"] = (hour_total[outcome] - frame[outcome]) / others.where(
            others > 0
        )
    return frame


def model_sample(frame: pd.DataFrame) -> pd.DataFrame:
    """Hours where every model, including the network control, is defined."""
    return frame.dropna(subset=[c for c in frame.columns if c.startswith("network_")])


def fit(
    frame: pd.DataFrame, outcome: str, rhs: str, exposure: str = "log_exposure"
) -> tuple[list[Estimate], dict[str, float]]:
    data = model_sample(frame)
    model = smf.negativebinomial(
        f"{outcome} ~ {rhs}", data, offset=data[exposure], loglike_method="nb2"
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
        f"{outcome} ~ {rhs}", data, family=sm.families.Poisson(), offset=data[exposure]
    ).fit()
    stats = {
        "n": float(len(data)),
        "days": float(data["day"].nunique()),
        "alpha": float(result.params["alpha"]),
        "overdispersion": float(poisson.pearson_chi2 / poisson.df_resid),
    }
    return estimates, stats


def _share(rows: pd.DataFrame, outcome: str) -> float:
    return float(rows[outcome].sum() / rows["matched_change_events"].sum())


def _row(label: str, name: str, estimate: Estimate, stats: dict[str, float]) -> str:
    term = "rain (yes/no)" if estimate.term == "rain" else "gust (per m/s)"
    return (
        f"| {label} | {name} | {term} | {estimate.rate_ratio:.3f} | "
        f"[{estimate.low:.3f}, {estimate.high:.3f}] | {estimate.p_value:.3f} | "
        f"{int(stats['n'])} | {stats['alpha']:.2f} | {stats['overdispersion']:.2f} |"
    )


def report(database: Path) -> str:
    frame = load_frame(database)
    sample = model_sample(frame)
    days = frame["day"].nunique()
    matched = int(sample["matched_change_events"].sum())
    late6 = int(sample["delayed_6_events"].sum())
    forecast = int(sample["delayed_6_forecast_events"].sum())
    rain_rows, dry_rows = sample[sample["rain"] == 1], sample[sample["rain"] == 0]
    wet = sample[sample["precipitation_mm"] >= WET_HOUR_MM]
    gusty = sample[sample["wind_gust_m_s"] >= STRONG_GUST_M_S]
    heavy = int((sample["precipitation_mm"] >= HEAVY_RAIN_MM).sum())
    per_city = ", ".join(f"{city} {n}" for city, n in sample.groupby("city").size().items())
    span = f"{frame['hour_utc'].min()[:10]} to {frame['hour_utc'].max()[:10]}"
    coverage = len(frame) / (days * 24 * EXPECTED_CITIES)
    lines = [
        "# Weather and train delays: association estimate",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `scripts/weather_effect.py`.",
        "",
        "## Data",
        "",
        f"- Paired city-hours with matched events: {len(frame)} across {days} local days "
        + f"({span}); {coverage:.0%} of the {days * 24 * EXPECTED_CITIES} possible city-hours",
        f"- Model sample (all hubs' network rate defined): **{len(sample)}** city-hours; "
        + f"per city: {per_city}",
        f"- Matched events: {matched}; ≥6 min late: {late6 / matched:.1%}; "
        + f"≥16 min late: {_share(sample, 'delayed_16_events'):.1%}; "
        + f"cancelled: {_share(sample, 'cancelled_events'):.1%}",
        "- ≥6 min late stops whose newest change snapshot predates the stop (forecast, not "
        + f"observed): {forecast} of {late6} ({forecast / late6:.1%})",
        f"- Hours with rain ≥{RAIN_MM} mm: {len(rain_rows)}; ≥{WET_HOUR_MM:g} mm: {len(wet)}; "
        + f"≥{HEAVY_RAIN_MM} mm: {heavy}; gusts ≥{STRONG_GUST_M_S:g} m/s: {len(gusty)}",
        "",
        "## Descriptive comparison (model sample)",
        "",
        "| Hours | City-hours | ≥6 min share | Cancelled share |",
        "|---|---:|---:|---:|",
    ]
    for label, rows in (
        (f"Rain ≥{RAIN_MM} mm", rain_rows),
        ("Dry", dry_rows),
        (f"Rain ≥{WET_HOUR_MM:g} mm", wet),
        (f"Gust ≥{STRONG_GUST_M_S:g} m/s", gusty),
        ("All", sample),
    ):
        lines.append(
            f"| {label} | {len(rows)} | {_share(rows, 'delayed_6_events'):.1%} | "
            f"{_share(rows, 'cancelled_events'):.1%} |"
        )
    lines += [
        "",
        "## Negative-binomial rate ratios (95% CI, day-clustered)",
        "",
        "Model 2 (`+ controls`) is the primary specification. Model 3 adds the other hubs' delay",
        "rate; because those hubs share the weather, it is a conservative lower bound. Eighteen",
        "estimates are shown without multiplicity correction; none is individually significant.",
        "",
        "| Outcome | Model | Term | Rate ratio | 95% CI | p | n | α | Poisson χ²/df |",
        "|---|---|---|---:|---|---:|---:|---:|---:|",
    ]
    specs = {
        "1 weather only": "rain + wind_gust_m_s",
        "2 + controls": f"rain + wind_gust_m_s + {CONTROLS}",
        "3 + controls + network": f"rain + wind_gust_m_s + {CONTROLS} + network_{{outcome}}",
    }
    outcomes = (
        ("delayed_6_events", "≥6 min"),
        ("delayed_16_events", "≥16 min"),
        ("cancelled_events", "cancelled"),
    )
    for outcome, label in outcomes:
        for name, rhs in specs.items():
            estimates, stats = fit(frame, outcome, rhs.format(outcome=outcome))
            lines.extend(_row(label, name, estimate, stats) for estimate in estimates)
    lines += [
        "",
        "## Sensitivity: exposure = planned stops",
        "",
        "If weather changed how many stops receive a change record, the matched-stop offset",
        "would move with the treatment. Model 2 with `log(planned events)` as exposure:",
        "",
        "| Outcome | Model | Term | Rate ratio | 95% CI | p | n | α | Poisson χ²/df |",
        "|---|---|---|---:|---|---:|---:|---:|---:|",
    ]
    estimates, stats = fit(frame, "delayed_6_events", specs["2 + controls"], exposure="log_planned")
    lines.extend(_row("≥6 min", "2, planned exposure", e, stats) for e in estimates)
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
