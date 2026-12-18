# SIGNAL//OPS — does bad weather delay trains in the Ruhr?

A data pipeline that collects Deutsche Bahn timetable changes and DWD weather observations for
Duisburg, Essen, Düsseldorf and Köln Hbf, keeps every raw response as checksummed evidence, and
tests whether weather and delays move together.

**Result (14 Sep – 14 Nov 2026, 1,630 modelled city-hours, 59,758 matched stops):** rainy hours
did not have a measurably higher rate of stops ≥6 minutes late — rate ratio **1.05, 95% CI
[0.96, 1.14]** — after controlling for city, hour, weekday and temperature. Increases above
about 14% are ruled out for ordinary rain; storms were too rare to test.
[Method and limitations →](docs/analysis/WEATHER_EFFECT.md)

[![Verify](https://github.com/enoshehu/SIGNAL-OPS/actions/workflows/ci.yml/badge.svg)](https://github.com/enoshehu/SIGNAL-OPS/actions/workflows/ci.yml)
[![CodeQL](https://github.com/enoshehu/SIGNAL-OPS/actions/workflows/codeql.yml/badge.svg)](https://github.com/enoshehu/SIGNAL-OPS/actions/workflows/codeql.yml)
[![Publish dashboard](https://github.com/enoshehu/SIGNAL-OPS/actions/workflows/pages.yml/badge.svg)](https://github.com/enoshehu/SIGNAL-OPS/actions/workflows/pages.yml)
![Python](https://img.shields.io/badge/python-3.11%E2%80%933.13-3776AB?logo=python&logoColor=white)

[**Live dashboard**](https://enoshehu.github.io/SIGNAL-OPS/) ·
[Decisions](docs/DECISIONS.md) ·
[Threat model](SECURITY.md) ·
[Data dictionary](docs/DATA_DICTIONARY.md)

## What it does

```text
 DWD (ZIP, hourly/daily)      DB Timetables API (XML plan + changes)
            \                         /
             SourceAdapter  (registry.py: one factory per source)
                         |
      IngestionPipeline: download → write raw file + SHA-256 → reload verified copy
                         |                                   → parse → store
            SQLite: artifact_imports · observations · service_events
                         |
     quality rules ─ plan/change matching ─ city-hour join ─ retention (180 d / 30 d raw)
                         |
        CSV/JSON → static dashboard on GitHub Pages · NB regression (optional extra)
```

- **Evidence first.** Every response is stored with its retrieval metadata and checksum before it
  is parsed; any analytical table can be rebuilt from raw files (`scripts/rebuild_evidence.py`),
  and CI does exactly that on every push.
- **Ports and adapters, enforced.** Collection, replay and the CLI go through one adapter registry;
  an AST test fails the build if any other module imports a concrete adapter.
- **Standard library at runtime.** Python 3.11+ and SQLite only. pandas and statsmodels are confined
  to the `analysis` extra.

## Engineering decisions worth discussing

| Problem | Decision | Where |
|---|---|---|
| A failed restore in the hourly job would have overwritten two months of data (`\|\| true` + `--clobber`) | Restore failure stops the run; a row-count guard refuses to publish a database that shrank >10% | [`guard.py`](src/signalops/guard.py), [`pages.yml`](.github/workflows/pages.yml) |
| GitHub silently disabled the schedule after 60 days of repository inactivity | Keep-alive job re-enables the workflow; failures open an issue | `pages.yml` |
| Overlapping runs could interleave retention and publishing | One file lock (fcntl / msvcrt) held for the whole sync, not just collection | [`sync.py`](src/signalops/sync.py) |
| DB API returns 429/5xx under load | Up to 4 attempts, exponential backoff with full jitter, `Retry-After` honoured | [`http.py`](src/signalops/http.py) |
| Untrusted XML and ZIP input | DTD/entity declarations rejected; ZIP member count, paths, ratio and size checked before inflating | [`safeparse.py`](src/signalops/safeparse.py) |
| "Delayed" meant any positive delay — 70.9% of stops | DB's published thresholds: on time below 6 min, plus 16 min | [`analysis.py`](src/signalops/analysis.py) |
| Overdispersed counts, correlated hours, confounding by time of day | Negative binomial with exposure offset, fixed effects, day-clustered SEs; network control and planned-stop exposure as robustness checks | [`weather_effect.py`](scripts/weather_effect.py) |

All 21 decisions with context and consequences: [docs/DECISIONS.md](docs/DECISIONS.md).

## What went wrong, and what I changed

The first version was built in one night in September 2026, and the hourly collector ran until
November. Reviewing it later turned up real defects:

- **Schedule drift.** GitHub ran a "15-minute" cron 6–8 times a day, so only about 30% of
  city-hours were collected. DB plans cannot be fetched retroactively, so that data is gone.
  The cadence is now hourly, matching what the platform actually delivers.
- **Silent auto-disable.** After 60 days without commits GitHub stopped the workflow. Nothing
  alerted.
- **Data-loss path.** The restore step could not fail, and the upload replaced the release asset
  unconditionally — fixed by ADR-017.
- **Wrong metric.** Any-delay counting made the network look 71% late. The DB definition gives 33%.
- **Over-counting.** Re-normalising unchanged weather reported duplicate rows as new.
- **Forecast vs. observed.** 10.6% of "late" stops were last seen before the train ran, so the
  value is DB's forecast. The hourly export now counts them separately.

## Run it

```bash
# Python
python -m pip install -e '.[dev]'
python -m unittest discover -s tests          # 127 offline tests
python scripts/rebuild_evidence.py           # rebuild SQLite from committed raw evidence
signalops status

# Docker (non-root, read-only root filesystem)
docker compose up -d                          # collector loop + dashboard on 127.0.0.1:8000

# Reproduce the weather estimate from the live archive
python -m pip install -e '.[analysis]'
python scripts/weather_effect.py --database runtime/signalops.sqlite
```

DB collection needs `DB_API_CLIENT_ID` and `DB_API_KEY` (DB API Marketplace) in `.env`
or as Actions secrets; DWD collection needs no credentials. The rolling database is published as
the [`live-data`](https://github.com/enoshehu/SIGNAL-OPS/releases/tag/live-data) release asset.

```bash
signalops sync [--dry-run | --force]          # collect everything that is due
signalops backfill-weather --days 180
signalops ingest --source db --city essen --db-feed plan
signalops quality --dataset dwd_weather --city essen
signalops guard check --database runtime/signalops.sqlite --baseline counts.json
```

## Delivery pipeline

| Workflow | What it enforces |
|---|---|
| `ci.yml` | ruff, mypy (0 errors), tests on 3.11–3.13 with branch coverage ≥75%, evidence rebuild + reconciliation, wheel build, container build + smoke test |
| `codeql.yml` | CodeQL for Python and for the workflows themselves |
| `pages.yml` | Hourly collection, guarded publication, Pages deploy, keep-alive, incident issue on failure |
| `release.yml` | On `vX.Y.Z`: tag must equal `__version__`; wheel + GHCR image with build provenance attestation; notes from `CHANGELOG.md` |

Every third-party action is pinned to a commit SHA and updated by Dependabot. Workflows default to
`contents: read` and grant write scopes per job.

## Repository

| Path | Contents |
|---|---|
| `src/signalops/` | domain, ports, adapters, registry, pipeline, quality, analysis, sync, guard |
| `tests/` | offline unit and integration tests, including architecture rules |
| `scripts/` | evidence rebuild, release check, weather model, failure drill |
| `config/` | non-secret source and dataset definitions |
| `evidence/` | raw source snapshots that make results reproducible |
| `docs/` | decisions, sources, data dictionary, runbooks, analyses |

Data: DWD and Deutsche Bahn under CC BY 4.0 ([SOURCES.md](docs/SOURCES.md)). Code: MIT.
