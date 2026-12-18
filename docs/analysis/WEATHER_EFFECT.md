# Does weather coincide with train delays at four Rhine–Ruhr hubs?

**Short answer: in 62 days of autumn 2026 data, no detectable association.** Hours with rain did
not have a measurably higher rate of delays of at least 6 minutes than dry hours, once time of
day, weekday, temperature and network-wide disruption are accounted for. The data can rule out
large effects of ordinary rain; it cannot say anything about storms, because there were too few.

Full generated tables: [WEATHER_EFFECT_ESTIMATES.md](WEATHER_EFFECT_ESTIMATES.md).
Reproduce: `pip install -e '.[analysis]'` and
`python scripts/weather_effect.py --database <live-data signalops.sqlite>`.

## Data

| | |
|---|---|
| Window | 14 September – 14 November 2026 (scheduled collection, then GitHub disabled the schedule) |
| Unit | one city-hour at Duisburg, Essen, Düsseldorf or Köln Hbf with ≥1 planned event matched to a change record |
| Sample | 1,776 paired city-hours; 1,630 in the models (hours where the other hubs also had matched events, needed for the network control) |
| Events | 60,066 matched stops; 33.0% at least 6 min late, 14.0% at least 16 min late |
| Weather | DWD hourly observations from the nearest configured station per city (6–16 km; Duisburg wind from Xanten, 26.5 km) |

Deutsche Bahn counts a stop as on time if it is less than 6 minutes late, with 16 minutes as a
second published threshold; both are used here. The earlier dashboard counted any positive
delay, which labelled 70.9% of stops as delayed.

## Method

Negative-binomial regression on the count of late stops per city-hour, with log(matched stops)
as the exposure offset, so each coefficient is a **rate ratio**. The dispersion parameter is
estimated by maximum likelihood; Poisson is rejected (Pearson χ²/df 1.6–2.7). Three nested
specifications:

1. weather only: rain (≥0.1 mm in the hour, yes/no) and peak gust (m/s);
2. plus air temperature and fixed effects for city, local hour of day and local weekday;
3. plus the same hour's late-stop rate at the *other three* hubs, which absorbs network-wide
   disruption (signal faults, strikes, timetable changes) that would otherwise be confounded with
   whatever the weather happened to be.

Standard errors are clustered by local calendar day, because hours on the same day share
disruptions.

## Results (model 3, rate ratio with 95% CI)

| Outcome | Rain (yes/no) | Gust (per m/s) |
|---|---|---|
| ≥6 min late | 1.04 [0.96, 1.12] | 1.00 [0.99, 1.01] |
| ≥16 min late | 1.06 [0.95, 1.18] | 1.00 [0.99, 1.02] |
| Cancelled | 1.08 [0.84, 1.39] | 1.01 [0.98, 1.04] |

Every interval includes 1. The upper bound for rain on the ≥6-minute rate is about 1.12: an
effect larger than a 12% increase in the delay rate during rainy hours is not consistent with
this data. Gust estimates are tightly centred on no effect across the observed range.

Descriptively, cancellations were more frequent in the few rain ≥1 mm hours (10.6%) and gust
≥15 m/s hours (15.9%) than overall (6.0%). The model shows why that is weak evidence: the
weather-only gust estimate for cancellations (1.04 per m/s, p = 0.07) shrinks to 1.01 once time
of day, weekday and network disruption are controlled. Those hours were 31 and 10 city-hours.

## What this does not show

- **Storms.** Ten heavy-rain hours and ten strong-gust hours are far too few. Extreme weather is
  exactly where an effect is plausible, and this window cannot test it.
- **Causation.** This is an association at station-hour level.
- **Upstream weather.** A train delayed at Essen may have been delayed by weather 100 km away.
  Same-hour, same-city matching ignores that and biases estimates toward no effect.
- **Lags.** Damage from a storm can disrupt service for hours afterwards; lagged exposure is not
  modelled.
- **Forecast delays.** For 11.7% of stops recorded as ≥6 min late (2,354 of 20,167), the last
  change snapshot was taken before the train ran, so the recorded delay is DB's forecast, not the
  observed delay. The pipeline does not yet flag these rows.
- **Coverage.** Only about 30% of possible city-hours were collected, because GitHub ran the
  schedule 6–8 times a day instead of the configured cadence, and plan data cannot be fetched
  retroactively.

## What would answer the storm question

A longer window that contains named storms: either a year of collection with the repaired
scheduler, or a backfill from community archives of historical DB data (licences to be
confirmed before use) joined with DWD's multi-year hourly archives.
