# Does weather coincide with train delays at four Rhine–Ruhr hubs?

**Short answer: in 62 days of autumn 2026 data, no detectable association.** Hours with rain did
not have a measurably higher rate of stops at least 6 minutes late than dry hours, once city, time
of day, weekday and temperature are accounted for: rate ratio **1.05, 95% CI [0.96, 1.14]**. The
data rule out increases above roughly 14% for ordinary rain. They say nothing about storms, which
were too rare in the window.

Every number below is produced by the script; full tables:
[WEATHER_EFFECT_ESTIMATES.md](WEATHER_EFFECT_ESTIMATES.md).
Reproduce: `pip install -e '.[analysis]'` and
`python scripts/weather_effect.py --database <live-data signalops.sqlite>`.

## Data

| | |
|---|---|
| Window | 14 September – 14 November 2026 (scheduled collection, until GitHub disabled the schedule) |
| Unit | one city-hour at Duisburg, Essen, Düsseldorf or Köln Hbf with ≥1 planned stop matched to a change record |
| Sample | 1,776 paired city-hours (30% of the 5,952 possible); 1,630 in every model and table below, i.e. hours in which at least one other hub also had matched stops |
| Stops | 59,758 matched; 32.9% at least 6 min late, 13.9% at least 16 min late, 6.0% cancelled |
| Weather | DWD hourly observations from the nearest configured station per city (6–16 km; Duisburg wind from Xanten, 26.5 km) |

Deutsche Bahn counts a stop as on time if it is less than 6 minutes late, and publishes 16 minutes
as a second threshold; both are used. The earlier dashboard counted any positive delay, which
labelled 70.9% of stops as delayed.

## Method

Negative-binomial (NB2) regression on the count of late stops per city-hour, with log(matched
stops) as the exposure offset, so each coefficient is a **rate ratio**. Dispersion is estimated by
maximum likelihood; Poisson is clearly inadequate (Pearson χ²/df 1.6–2.7 for the delay outcomes,
2.9–4.7 for cancellations). Standard errors are clustered by local calendar day, because hours on
the same day share disruptions.

1. **Weather only:** rain (≥0.1 mm in the hour, yes/no) and peak gust (m/s).
2. **+ controls (primary):** air temperature and fixed effects for city, local hour and local
   weekday.
3. **+ network:** the same hour's late-stop rate at the *other* hubs. It absorbs network-wide
   disruption (signal faults, strikes), but the hubs lie within about 60 km of each other and
   share weather, so it can also absorb a genuine weather effect. Model 3 is therefore read as a
   conservative lower bound, not the headline.

Sensitivity: if weather changed which stops receive a change record, the matched-stop offset would
move with the treatment. Model 2 refitted with log(planned stops) as exposure gives rain
1.03 [0.95, 1.13], the same conclusion.

## Results (rate ratio, 95% CI)

| Outcome | Term | Model 1 | **Model 2** | Model 3 |
|---|---|---|---|---|
| ≥6 min late | rain | 1.07 [0.95, 1.20] | **1.05 [0.96, 1.14]** | 1.04 [0.96, 1.12] |
| ≥6 min late | gust per m/s | 1.00 [0.99, 1.02] | **1.00 [0.99, 1.01]** | 1.00 [0.99, 1.01] |
| ≥16 min late | rain | 1.09 [0.92, 1.29] | **1.08 [0.96, 1.21]** | 1.06 [0.95, 1.18] |
| Cancelled | rain | 1.20 [0.88, 1.62] | **1.08 [0.81, 1.44]** | 1.08 [0.84, 1.39] |
| Cancelled | gust per m/s | 1.04 [0.997, 1.08] | **1.015 [0.98, 1.05]** | 1.01 [0.98, 1.04] |

Every interval includes 1. Point estimates for rain are consistently above 1 and shrink as
controls are added, the pattern expected if part of the raw difference reflects which hours and
weekdays happened to be rainy. Eighteen estimates are reported without multiplicity correction.
That does not matter here because none is individually significant, but a future positive finding
would need it.

Descriptively, cancellations were more frequent in hours with ≥1 mm of rain (10.7%, 29 hours) and
gusts ≥15 m/s (15.9%, 10 hours) than overall (6.0%). The models show why that is weak evidence:
the weather-only gust estimate for cancellations (1.04 per m/s, p = 0.07) falls to 1.015 once time
of day and weekday are controlled.

## What this does not show

- **Storms.** Nine hours with ≥2.5 mm of rain and ten with gusts ≥15 m/s are far too few, and
  extreme weather is exactly where an effect is plausible.
- **Causation.** This is an association at station-hour level.
- **Upstream weather.** A train late at Essen may have met the weather 100 km earlier. Same-hour,
  same-city matching ignores that and biases estimates toward no effect.
- **Lags.** Storm damage can disrupt service for hours afterwards; lagged exposure is not modelled.
- **Forecast delays.** For 10.6% of stops counted as ≥6 min late (2,081 of 19,690), the newest
  change snapshot was retrieved before the stop's expected time, so the value is DB's forecast,
  not an observation. The hourly export now flags these (`delayed_6_forecast_events`).
- **Coverage.** Only 30% of possible city-hours were collected, because GitHub ran the schedule
  far less often than configured and plan data cannot be fetched retroactively.

## What would answer the storm question

A longer window that contains named storms: a year of collection with the repaired scheduler, or
a backfill from community archives of historical DB data (licences to be confirmed before use)
joined with DWD's multi-year hourly archives.
