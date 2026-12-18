# Weather and train delays: association estimate

Generated 2026-12-18 15:32 UTC by `scripts/weather_effect.py`.

## Data

- Paired city-hours with matched events: **1776** across 62 local days (2026-09-14 to 2026-11-14)
- Per city: duesseldorf 484, duisburg 503, essen 280, koeln 509
- Matched events: 60066; ≥6 min late: 33.0%; ≥16 min late: 14.0%
- Hours with rain ≥0.1 mm: 129; heavy rain ≥2.5 mm: 10; gusts ≥15 m/s: 10

## Descriptive comparison

| Hours | City-hours | ≥6 min share |
|---|---:|---:|
| Rain ≥0.1 mm | 129 | 35.3% |
| Dry | 1647 | 32.9% |

## Negative-binomial rate ratios (95% CI, day-clustered)

| Outcome | Model | Term | Rate ratio | 95% CI | p | n | α | Poisson χ²/df |
|---|---|---|---:|---|---:|---:|---:|---:|
| ≥6 min | weather only | rain (yes/no) | 1.070 | [0.952, 1.204] | 0.257 | 1630 | 0.16 | 2.42 |
| ≥6 min | weather only | gust (per m/s) | 1.001 | [0.987, 1.016] | 0.872 | 1630 | 0.16 | 2.42 |
| ≥6 min | + controls | rain (yes/no) | 1.048 | [0.963, 1.139] | 0.278 | 1630 | 0.06 | 1.67 |
| ≥6 min | + controls | gust (per m/s) | 0.998 | [0.987, 1.010] | 0.752 | 1630 | 0.06 | 1.67 |
| ≥6 min | + controls + network | rain (yes/no) | 1.038 | [0.963, 1.118] | 0.331 | 1630 | 0.05 | 1.59 |
| ≥6 min | + controls + network | gust (per m/s) | 0.999 | [0.990, 1.008] | 0.815 | 1630 | 0.05 | 1.59 |
| ≥16 min | weather only | rain (yes/no) | 1.090 | [0.924, 1.286] | 0.308 | 1630 | 0.40 | 2.72 |
| ≥16 min | weather only | gust (per m/s) | 0.997 | [0.978, 1.018] | 0.802 | 1630 | 0.40 | 2.72 |
| ≥16 min | + controls | rain (yes/no) | 1.076 | [0.956, 1.210] | 0.227 | 1630 | 0.15 | 1.80 |
| ≥16 min | + controls | gust (per m/s) | 0.999 | [0.980, 1.018] | 0.906 | 1630 | 0.15 | 1.80 |
| ≥16 min | + controls + network | rain (yes/no) | 1.061 | [0.954, 1.179] | 0.274 | 1630 | 0.13 | 1.72 |
| ≥16 min | + controls + network | gust (per m/s) | 1.000 | [0.985, 1.016] | 0.996 | 1630 | 0.13 | 1.72 |
| cancelled | weather only | rain (yes/no) | 1.196 | [0.884, 1.619] | 0.246 | 1630 | 1.63 | 4.71 |
| cancelled | weather only | gust (per m/s) | 1.038 | [0.997, 1.080] | 0.071 | 1630 | 1.63 | 4.71 |
| cancelled | + controls | rain (yes/no) | 1.082 | [0.811, 1.443] | 0.592 | 1630 | 1.02 | 3.00 |
| cancelled | + controls | gust (per m/s) | 1.015 | [0.980, 1.050] | 0.413 | 1630 | 1.02 | 3.00 |
| cancelled | + controls + network | rain (yes/no) | 1.084 | [0.844, 1.391] | 0.528 | 1630 | 1.00 | 2.90 |
| cancelled | + controls + network | gust (per m/s) | 1.008 | [0.978, 1.039] | 0.592 | 1630 | 1.00 | 2.90 |
