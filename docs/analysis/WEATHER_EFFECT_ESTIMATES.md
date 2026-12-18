# Weather and train delays: association estimate

Generated 2026-12-18 15:46 UTC by `scripts/weather_effect.py`.

## Data

- Paired city-hours with matched events: 1776 across 62 local days (2026-09-14 to 2026-11-14); 30% of the 5952 possible city-hours
- Model sample (all hubs' network rate defined): **1630** city-hours; per city: duesseldorf 438, duisburg 444, essen 279, koeln 469
- Matched events: 59758; ≥6 min late: 32.9%; ≥16 min late: 13.9%; cancelled: 6.0%
- ≥6 min late stops whose newest change snapshot predates the stop (forecast, not observed): 2081 of 19690 (10.6%)
- Hours with rain ≥0.1 mm: 121; ≥1 mm: 29; ≥2.5 mm: 9; gusts ≥15 m/s: 10

## Descriptive comparison (model sample)

| Hours | City-hours | ≥6 min share | Cancelled share |
|---|---:|---:|---:|
| Rain ≥0.1 mm | 121 | 35.2% | 7.6% |
| Dry | 1509 | 32.8% | 5.9% |
| Rain ≥1 mm | 29 | 33.0% | 10.7% |
| Gust ≥15 m/s | 10 | 35.7% | 15.9% |
| All | 1630 | 32.9% | 6.0% |

## Negative-binomial rate ratios (95% CI, day-clustered)

Model 2 (`+ controls`) is the primary specification. Model 3 adds the other hubs' delay
rate; because those hubs share the weather, it is a conservative lower bound. Eighteen
estimates are shown without multiplicity correction; none is individually significant.

| Outcome | Model | Term | Rate ratio | 95% CI | p | n | α | Poisson χ²/df |
|---|---|---|---:|---|---:|---:|---:|---:|
| ≥6 min | 1 weather only | rain (yes/no) | 1.070 | [0.952, 1.204] | 0.257 | 1630 | 0.16 | 2.42 |
| ≥6 min | 1 weather only | gust (per m/s) | 1.001 | [0.987, 1.016] | 0.872 | 1630 | 0.16 | 2.42 |
| ≥6 min | 2 + controls | rain (yes/no) | 1.048 | [0.963, 1.139] | 0.278 | 1630 | 0.06 | 1.67 |
| ≥6 min | 2 + controls | gust (per m/s) | 0.998 | [0.987, 1.010] | 0.752 | 1630 | 0.06 | 1.67 |
| ≥6 min | 3 + controls + network | rain (yes/no) | 1.038 | [0.963, 1.118] | 0.331 | 1630 | 0.05 | 1.59 |
| ≥6 min | 3 + controls + network | gust (per m/s) | 0.999 | [0.990, 1.008] | 0.815 | 1630 | 0.05 | 1.59 |
| ≥16 min | 1 weather only | rain (yes/no) | 1.090 | [0.924, 1.286] | 0.308 | 1630 | 0.40 | 2.72 |
| ≥16 min | 1 weather only | gust (per m/s) | 0.997 | [0.978, 1.018] | 0.802 | 1630 | 0.40 | 2.72 |
| ≥16 min | 2 + controls | rain (yes/no) | 1.076 | [0.956, 1.210] | 0.227 | 1630 | 0.15 | 1.80 |
| ≥16 min | 2 + controls | gust (per m/s) | 0.999 | [0.980, 1.018] | 0.906 | 1630 | 0.15 | 1.80 |
| ≥16 min | 3 + controls + network | rain (yes/no) | 1.061 | [0.954, 1.179] | 0.274 | 1630 | 0.13 | 1.72 |
| ≥16 min | 3 + controls + network | gust (per m/s) | 1.000 | [0.985, 1.016] | 0.996 | 1630 | 0.13 | 1.72 |
| cancelled | 1 weather only | rain (yes/no) | 1.196 | [0.884, 1.619] | 0.246 | 1630 | 1.63 | 4.71 |
| cancelled | 1 weather only | gust (per m/s) | 1.038 | [0.997, 1.080] | 0.071 | 1630 | 1.63 | 4.71 |
| cancelled | 2 + controls | rain (yes/no) | 1.082 | [0.811, 1.443] | 0.592 | 1630 | 1.02 | 3.00 |
| cancelled | 2 + controls | gust (per m/s) | 1.015 | [0.980, 1.050] | 0.413 | 1630 | 1.02 | 3.00 |
| cancelled | 3 + controls + network | rain (yes/no) | 1.084 | [0.844, 1.391] | 0.528 | 1630 | 1.00 | 2.90 |
| cancelled | 3 + controls + network | gust (per m/s) | 1.008 | [0.978, 1.039] | 0.592 | 1630 | 1.00 | 2.90 |

## Sensitivity: exposure = planned stops

If weather changed how many stops receive a change record, the matched-stop offset
would move with the treatment. Model 2 with `log(planned events)` as exposure:

| Outcome | Model | Term | Rate ratio | 95% CI | p | n | α | Poisson χ²/df |
|---|---|---|---:|---|---:|---:|---:|---:|
| ≥6 min | 2, planned exposure | rain (yes/no) | 1.032 | [0.946, 1.125] | 0.479 | 1630 | 0.07 | 1.80 |
| ≥6 min | 2, planned exposure | gust (per m/s) | 0.994 | [0.982, 1.007] | 0.373 | 1630 | 0.07 | 1.80 |
