# Roadmap

This roadmap lists what is done, what is next, and what is deliberately out of scope.

## Current state — 0.6.0

```mermaid
flowchart LR
    A[Public sources] --> B[Raw evidence]
    B --> C[SQLite model]
    C --> D[Quality rules]
    D --> E[Signals and incidents]
    C --> F[City-hour analysis]
    F --> G[GitHub Pages]
```

| Area | Status |
|---|---|
| DWD and DB ingestion | DWD backfilled for 180 days; DB collection accumulates forward |
| Replay and canonical storage | Complete |
| Data-quality rules and schema checks | Complete for version 0.6 scope |
| DB plan/change matching | Complete for the saved railway slice |
| Static dashboard and CI | Complete |
| Weather × railway comparison | Published for 62 days (no detectable rain or gust effect); storms untested |
| Container image and release pipeline | Complete (GHCR, provenance attestation) |

## Version 1.0 — finish the case study

### Data

- [ ] Collect a DWD archive covering the saved DB timetable hour.
- [ ] Rebuild the city-hour export with at least one paired hour per city.
- [x] Implement generated missingness, condition, sample-size, and selection-limit profiling.
- [x] Prevent causal claims in generated profile and dashboard copy.

### Operations

- [x] Detect delay, cancellation, stale-source, and schema-change signals.
- [x] Store duplicate-safe local incidents.
- [x] Add one controlled failure and documented recovery.
- [x] Add short runbooks for source, credential, schema, replay, and overlap failures.

### Web and automation

- [x] Publish the static dashboard with GitHub Pages.
- [x] Verify Python 3.11–3.13 in GitHub Actions.
- [x] Rebuild dashboard data from committed evidence before deployment.
- [x] Keep scheduled collection credentials in GitHub Secrets.
- [x] Verify live DWD and DB collection in GitHub Actions.
- [x] Add an end-to-end test for evidence rebuild and dashboard generation.
- [x] Add automated keyboard-structure, mobile, and reduced-motion checks plus release checklist.
- [x] Add a dashboard screenshot to the README.

### Release

- [x] Reconcile the versioned dashboard with committed evidence and each live deployment with its
  preserved rolling database.
- [x] Add repeatable secret, licence, dependency, claim, and integrity checks.
- [x] Add a concise demo script and architecture/lineage diagram.
- [ ] Tag `v1.0.0` and publish release notes.

## Later releases

All items below come from the long-term vision and remain in scope.

### 1.1 — reliability

- Durable run history beyond Actions cache retention.
- Recovery tests, actionable notifications, and reviewed correction import.
- Stronger raw-contract checks for DWD files and DB XML.
- Source/API health history with documented service targets.

### 2.0 — energy mission

- Add a verified SMARD adapter and normalized energy time series.
- Implement interval uniqueness, unit validity, and timeline continuity.
- Add price, residual-load, and forecast-deviation signals.
- Measure which existing platform components are genuinely reusable.

### 2.1 — air-quality mission

- Add a verified UBA adapter and station catalogue.
- Implement measurement, station, unit, and missing-data checks.
- Add PM10 and NO2 investigation views and signals.

### 3.0 — multi-domain operations

- Add Destatis and revision-aware public-statistics ingestion.
- Add a combined source-health and incident view.
- Add actions, decisions, ownership, and operational KPI history.
- Add a hosted query API if the static interface is no longer sufficient.
- Evaluate a numeric trust score only with documented, validated weights.
- Improve source onboarding while retaining adapter-specific code and tests.

## Supporting tools

Excel, Power BI, Jira, Confluence, and Miro remain presentation and collaboration outputs. They do
not sit in the runtime path. Version 1 requires only small, reviewable examples; fuller automation
belongs in later releases.

## Completed sprint record

| Sprint | Result | Detail |
|---:|---|---|
| 1 | Foundation | Package, configuration, ports, and tests |
| 2 | Source access | DWD and DB adapters with preserved raw files |
| 3 | Replay | Idempotent SQLite imports and lineage |
| 4 | Canonical model | Sources, entities, observations, and railway events |
| 5 | Quality | Persisted rules, affected records, and schema snapshots |
| 6 | Rhine–Ruhr | Four-city data, plan/change matching, analysis, and Pages preview |
| 7 | Overlap readiness | Implementation complete; external DWD overlap gate remains active |
| 8 | Release reconciliation | Exact dashboard-to-database checks in CI and live publishing |
| 9 | 180-day history | DWD history loaded; 180-day analytics and 30-day raw retention automated |

The numbered stages above were written as planning notes during the initial build (14–15 September
2026), not as separate time-boxed sprints. Work from December 2026 onward is tracked in GitHub
Issues, pull requests, and tagged releases.
