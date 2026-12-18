# Paired weather × railway window profile

This report is generated from canonical SQLite rows. Comparisons are descriptive and do not establish that weather caused railway disruption.

## Coverage

- Paired city-hours: **1784**
- duesseldorf: **484** paired city-hours
- duisburg: **510** paired city-hours
- essen: **280** paired city-hours
- koeln: **510** paired city-hours

## Missingness within paired hours

- temperature: 0/1784 missing
- humidity: 0/1784 missing
- precipitation: 0/1784 missing
- wind speed: 7/1784 missing
- wind gust: 7/1784 missing

## Descriptive condition comparison

| Condition | City-hours | Plans | Matched | ≥6 min late | Any delay | Cancellation share |
|---|---:|---:|---:|---:|---:|---:|
| all paired hours | 1784 | 63920 | 60169 | 33.1% | 70.9% | 6.0% |
| hot (≥30 °C) | 0 | 0 | 0 | n/a | n/a | n/a |
| rain (≥1 mm/h) | 31 | 948 | 895 | 33.3% | 68.7% | 10.6% |
| strong wind (≥10 m/s) | 4 | 131 | 125 | 28.0% | 51.2% | 22.4% |
| strong gust (≥15 m/s) | 10 | 376 | 347 | 35.7% | 67.7% | 15.9% |

## Interpretation limits

- Stations are city-area proxies, not measurements at railway platforms.
- Duisburg live POI wind uses Duisburg-Baerl; historical CDC wind and gust use Xanten, approximately 26.5 km away.
- DB change feeds are snapshots; unmatched changes are not counted as delays.
- Exact UTC-hour matching reduces sample size and does not control for other causes.
- Condition thresholds are transparent descriptive bands, not causal models.
- The modelled estimate with controls and confidence intervals is in WEATHER_EFFECT.md (scripts/weather_effect.py).
