# Architecture decision records

Each record states the context, the decision and its consequence. ADR-001 to ADR-016 were
written during the initial build (September 2026); later records accompany the pull request that
implemented them.

## ADR-001 — Python 3.11 and `src` package layout

- Status: accepted.
- Decision: use Python 3.11+ with a `src/signalops` package and `pyproject.toml`.
- Why: modern standard-library TOML support, clean import boundaries, and packaging behavior that
  prevents tests from accidentally importing an uninstalled working-directory package.
- Consequence: contributors need Python 3.11 or newer.

## ADR-002 — Ports and adapters

- Status: accepted.
- Decision: define `SourceAdapter` and `RecordSink` protocols. The orchestration layer knows only
  these contracts, not HTTP libraries, database drivers, or vendor response shapes.
- Why: DWD and DB have different access patterns. Stable boundaries let us test offline and change
  a source or storage technology without rewriting orchestration.

## ADR-003 — Frozen raw record envelope

- Status: accepted.
- Decision: every parsed item enters the system as a frozen `RawRecord` envelope containing source,
  external ID, UTC retrieval time, payload, and provenance.
- Why: raw provenance is essential for replay, audit, debugging, and later quality checks.
- Consequence: normalization is a later stage and must not overwrite raw source data. Mapping
  payloads inside the envelope are treated as read-only by convention.

## ADR-004 — Configuration and secrets

- Status: accepted.
- Decision: non-secret defaults live in `config/base.toml`; runtime environment variables override
  environment name, data directory, and DB credentials. Credentials are never stored in TOML.
- Why: this keeps local, CI, and future deployed environments portable and avoids secret leakage.

## ADR-005 — Standard library at the foundation

- Status: accepted.
- Decision: production code currently has no third-party runtime dependency. HTTP transport will
  be selected after validating source behavior. Ruff is development-only; tests use
  the standard library.
- Why: keep the scaffold runnable and reduce premature decisions. Ruff is an optional development
  tool; the test suite itself uses the standard library.

## ADR-006 — No live calls in unit tests

- Status: accepted.
- Decision: tests use deterministic fake adapters and sinks. Later live-source checks will be
  separately marked integration tests.
- Why: unit tests should be fast, repeatable, credential-free, and safe for CI.

## ADR-007 — Separate plans from evidence

- Status: accepted. documentation update.
- Decision: `ROADMAP.md` owns future intent and sprint checklists; sprint records own scoped
  delivery evidence; this log owns chronological decisions and verified results.
- Why: a polished repository must make it impossible to mistake planned features for completed
  capabilities.
- Consequence: every sprint updates all three layers before handoff.

## ADR-008 — Preserve bytes before parsing

- Status: accepted.
- Decision: save each original ZIP or XML response plus a small metadata sidecar before using its
  parser.
- Why: the raw response is the replay and audit boundary; parsed rows alone cannot reproduce a
  changing upstream source.

## ADR-009 — Fixed first slice

- Status: accepted.
- Decision: start with DWD Berlin-Tempelhof `00433` hourly temperature/humidity and DB Berlin Hbf
  `8011160` planned timetable for one requested hour.
- Why: fixed stations keep the code understandable and allow the source mechanics to be verified
  before adding discovery, normalization, or scale.

## ADR-010 — Standard-library HTTP

- Status: accepted.
- Decision: use a small `urllib` wrapper with a timeout, two attempts for temporary network errors,
  a five-megabyte response limit, and explicit HTTP error messages.
- Why: this meets the first-ingestion need without adding a runtime dependency or framework.

## ADR-011 — SQLite for local staged storage

- Status: accepted.
- Decision: use one local SQLite file with `artifact_imports` and `parsed_raw_records` tables.
- Why: SQLite is included with Python, easy to inspect, transactional, and enough for
  the current single-user data volume.
- Consequence: PostgreSQL, ORMs, concurrency tuning, and migrations are deferred until evidence
  shows they are useful.

## ADR-012 — Artifact checksum is replay identity

- Status: accepted.
- Decision: `(source, SHA-256)` uniquely identifies an imported raw snapshot. The same bytes replay
  as a no-op; changed bytes create a new version even when the upstream filename is unchanged.
- Why: DWD's `_akt.zip` archive changes daily, so its URL and filename are not stable identities.

## ADR-013 — Small universal model with source-shaped payload retention

- Status: accepted.
- Decision: use shared source, dataset, entity, observation, and service-event tables while
  retaining the parsed source payload on each canonical row.
- Why: weather measurements and railway events need common lineage without forcing their
  domain fields are identical.

## ADR-014 — Quality evidence instead of a numeric trust score

- Status: accepted.
- Decision: persist pass, warning, or failure per configured rule, together with counts, reasons,
  and affected identifiers. Do not calculate a weighted score.
- Why: there is no evidence-based weighting formula yet. Visible rule results are easier to audit
  and defend than an arbitrary 0–100 number.
- Consequence: a future summary may be added only when its calculation and decision use are
  documented.

## ADR-015 — Import-scoped checks and parsed-schema baseline

- Status: accepted.
- Decision: assess the latest artifact import and compare its parsed field profile with the first
  stored baseline. Store field names, types, nullability, and presence counts—never values.
- Why: import scope avoids treating retained versions as duplicates. The initial baseline remains
  stable, so an unaccepted change does not silently become normal on the next run.
- Consequence: this detects parser-output drift, not every possible raw ZIP header or XML change.

## ADR-016 — DB station time is converted through Europe/Berlin

- Status: accepted. pending live-contract confirmation.
- Decision: interpret compact DB planned times in `Europe/Berlin`, then store UTC.
- Why: direct UTC assignment was wrong across standard and daylight-saving time. Winter and summer
  tests now cover the conversion.
- Consequence: live DB evidence remains blocked until credentials allow the current contract and a
  real response to be verified.

## ADR-017 — Refuse to publish a database that shrank

- **Context:** the scheduled job restored the rolling database with `|| true` and uploaded the
  result with `--clobber`; a failed download would have replaced months of history.
- **Decision:** only an HTTP 404 on the release lookup counts as "first run"; any other failure
  stops the run. `signalops guard` records, before collection, the row counts of durable tables
  inside the retention window (rows retention will keep) and refuses upload if any shrinks by
  more than 10%. Counting the whole table would turn a long pause into a permanent refusal,
  because retention would legitimately delete most rows; a manual workflow input can raise the
  tolerance for a deliberate recovery.
- **Consequence:** a broken restore now fails loudly and opens the incident issue instead of
  silently losing data.

## ADR-018 — One adapter registry behind the ports

- **Context:** the ports existed but the synchronizer bypassed them, and adapter construction
  was duplicated in three places.
- **Decision:** `signalops.registry` builds adapters from an `AdapterRequest` derived either from
  configuration or from an artifact's own provenance; `IngestionPipeline` owns the
  preserve → verify → parse → store order. An AST-based test fails the build if anything else
  imports a concrete adapter.
- **Consequence:** a new source is one factory plus one normalizer; the rule is enforced, not
  just documented.

## ADR-019 — Retry with full-jitter backoff, honour Retry-After

- **Context:** one fixed 0.25 s retry, none for 429/5xx; most scheduled failures were in DB
  collection.
- **Decision:** up to four attempts for connection errors and 408/429/5xx, exponential backoff
  with full jitter capped at 30 s, `Retry-After` honoured (also capped); other 4xx fail fast.
- **Consequence:** transient API trouble no longer costs an hour of plan data; quota is not
  wasted on permanent errors.

## ADR-020 — Negative binomial with network control for the weather question

- **Context:** delay counts per city-hour are overdispersed, hours within a day are correlated,
  and network-wide disruption coincides with arbitrary weather.
- **Decision:** NB2 regression with log(matched stops) offset, ML-estimated dispersion,
  city/hour/weekday/temperature controls and day-clustered standard errors; DB's 6- and
  16-minute thresholds as outcomes. A leave-one-out network delay rate is reported as a
  conservative check only: neighbouring hubs share weather, so it can absorb the effect being
  measured. Exposure is re-tested with planned instead of matched stops.
- **Consequence:** results are rate ratios with honest intervals; the dependency on pandas and
  statsmodels is isolated in an optional extra so the pipeline stays standard-library only.

## ADR-021 — Container image as the deployable unit

- **Decision:** multi-stage build, non-root uid 10001, read-only root filesystem and dropped
  capabilities in Compose; images are published to GHCR only from version tags, with signed
  build provenance.
- **Consequence:** the same artifact runs locally, in CI smoke tests and in any scheduler.
