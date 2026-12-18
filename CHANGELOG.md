# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[Semantic Versioning](https://semver.org/); before 1.0, minor versions may change interfaces.

## [0.6.0] — unreleased

### Fixed
- Hourly publication could replace the live database with an empty one after a failed restore;
  restore failures (any release lookup error other than 404) now stop the run, and
  `signalops guard` refuses to publish if rows inside the retention window shrank by more than
  10%. Counting only retained rows keeps a long pause from locking publication.
- Re-normalising unchanged weather files no longer reports existing rows as new.
- The sync lock now covers retention and publishing, not only collection; it works on Windows.
- Retention runs `VACUUM` only when at least 25% of pages are free.

### Added
- Weather-effect analysis: negative-binomial model with fixed effects and day-clustered errors,
  network-control and exposure sensitivity checks, published in
  `docs/analysis/WEATHER_EFFECT.md` (`analysis` extra).
- `delayed_6_forecast_events` in the hourly export: late stops whose delay is still DB's
  forecast because no change snapshot was taken after the stop.
- Deutsche Bahn punctuality thresholds (≥6 and ≥16 minutes) in the city-hour export.
- HTTP retries with full-jitter exponential backoff that honour `Retry-After`, including read
  timeouts, dropped connections and truncated bodies.
- Rejection of DTD-bearing XML and of ZIP archives that fail size, ratio or path checks.
- Container image (non-root, read-only Compose stack), release workflow publishing to GHCR with
  build provenance, CodeQL, Dependabot, issue and PR templates, `SECURITY.md` threat model.
- mypy and branch-coverage gates in CI.

### Changed
- Every collection path (sync, ingest, replay, evidence rebuild) goes through one adapter
  registry and `IngestionPipeline`; an architecture test enforces the boundary.
- Scheduled collection runs hourly, with a keep-alive against GitHub's 60-day auto-disable.
- Architecture decisions moved to `docs/DECISIONS.md`; planning transcripts and placeholder
  integration templates were removed.

## [0.5.0] — 2026-09-15

First working version: DWD and DB adapters, checksummed raw evidence with replay, SQLite model,
quality rules, plan/change matching, city-hour analysis, static dashboard and scheduled
collection on GitHub Actions.
