# SIGNAL//OPS

**Does bad weather come with more cancelled or late trains?**

SIGNAL//OPS answers that question for four main stations in Germany's Rhine–Ruhr region:
Düsseldorf, Duisburg, Essen and Köln. It collects official weather data from the German Weather
Service (DWD) and live timetable data from Deutsche Bahn (DB). It pairs the two hour by hour and
publishes the answer on a live website that updates itself.

**[→ Open the live dashboard](https://enoshehu.github.io/signal-ops/)**

[![Verify](https://github.com/enoshehu/signal-ops/actions/workflows/ci.yml/badge.svg)](https://github.com/enoshehu/signal-ops/actions/workflows/ci.yml)
[![Publish dashboard](https://github.com/enoshehu/signal-ops/actions/workflows/pages.yml/badge.svg)](https://github.com/enoshehu/signal-ops/actions/workflows/pages.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/runtime%20dependencies-0-success)

![The live dashboard: the question, the answer and the key figures](docs/images/dashboard.png)

## The answer so far

**Partly.** These results cover 1,784 station-hours over 62 days (14 September – 14 November 2026):

| Weather | Cancelled stops | Trains 6+ minutes late |
|---|---|---|
| **Strong wind** (gusts ≥ 40 km/h) | **8.6% vs 4.8% normally: clearly more** | no clear difference |
| **Cold** (≤ 5 °C) | no clear difference | **40.3% vs 33.7% normally: clearly more** |
| **Rain** (≥ 0.1 mm per hour) | no clear difference | no clear difference |
| **Heat** (≥ 25 °C) | not enough data yet | not enough data yet |

"Normally" means hours without that weather, at the same station and the same time of day. The
dashboard recalculates every number from the newest data, so it may differ from this table.

**What this does not say:** it shows what happens *at the same time* as bad weather, not what
bad weather *causes*. The cold-weather hours all fall in late autumn, when other seasonal
problems also begin.

## How the answer is worked out

1. **Collect.** A GitHub Actions job runs every 15 minutes. It downloads DWD weather and DB plans
   and live changes. Each original file is stored with a SHA-256 fingerprint, so every result
   can be rebuilt offline.
2. **Pair.** An hour counts only when both weather and railway data exist for the same station
   and hour (a *station-hour*).
3. **Compare fairly.** The stations differ a lot. Essen cancels more than four times as
   often as Duisburg. So each bad-weather hour is compared only with normal hours at the *same station*
   and the *same time of day*.
4. **Check against chance.** Each comparison is repeated on 400 random resamples of the days. A
   difference is called *clear* only when the whole likely range stays above zero.
5. **Publish.** The website is rebuilt only after a fully successful run. It explains every chart
   and recalculates every number in its sentences from the new data.

The calculation lives in [`src/signalops/weather_effect.py`](src/signalops/weather_effect.py).

## Built like a production system

| What | How |
|---|---|
| **Traceable data** | Every source file is kept with its URL, download time and SHA-256 checksum. |
| **Secrets kept out of Git** | The DB API keys live only in a local `.env` or in encrypted GitHub secrets. The loader never runs them as code. |
| **Least-privilege CI** | Each workflow job declares only the permissions it needs. |
| **Data quality checks** | Every update checks for missing values, duplicates, late data and format changes. |
| **Claims checked automatically** | `scripts/release_check.py` blocks a release if the published page disagrees with the database. |
| **Failures are visible** | A failed scheduled run opens a GitHub issue. Recovery follows [written runbooks](docs/RUNBOOKS.md). |
| **Tested** | Offline tests run on Python 3.11, 3.12 and 3.13, including a [simulated source failure](docs/analysis/CONTROLLED_FAILURE_DRILL.md). |

The pipeline uses only Python's standard library and SQLite.

## Run it yourself

Requires Python 3.11 or newer.

```bash
git clone https://github.com/enoshehu/signal-ops.git
cd signal-ops
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m unittest discover -s tests          # offline, no network needed
```

Rebuild the saved evidence and open the dashboard locally:

```bash
python scripts/rebuild_evidence.py
python scripts/build_dashboard.py --database build/evidence-rebuild/signalops.sqlite
python -m http.server 8000 --directory site   # open http://localhost:8000
```

The saved evidence is a small September snapshot, so the local dashboard reports "not enough data
yet". To collect live data you need free DB API credentials: copy `.env.example` to `.env` and
fill in `DB_API_CLIENT_ID` and `DB_API_KEY`. Then run:

```bash
signalops sync                          # download everything that is due
signalops backfill-weather --days 180   # load six months of weather history
signalops status
```

## Repository map

| Folder | What is inside |
|---|---|
| `src/signalops/` | download adapters, storage, quality checks, analysis |
| `tests/` | offline tests |
| `config/` | station and dataset settings (no secrets) |
| `evidence/` | saved source files with checksums |
| `scripts/` | rebuild, release check, failure drill, dashboard build |
| `site/` | the dashboard website |
| `docs/` | method, data sources, runbooks, security review |

## Limits

- Weather comes from the nearest DWD station, not the railway station itself. Köln, for example,
  uses Köln/Bonn airport.
- GitHub's scheduler sometimes skips runs, so some hours are missing.
- Four main stations are a sample, not the whole network, and this is not a rating of DB.

More detail: [data sources and licences](docs/SOURCES.md) · [data dictionary](docs/DATA_DICTIONARY.md) ·
[security review](docs/SECURITY_AND_RELEASE_REVIEW.md) · [all documentation](docs/README.md)

Code: MIT. Data: DWD and Deutsche Bahn, CC BY 4.0.
