# Security

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting ("Report a vulnerability" under the
Security tab) instead of a public issue. I aim to acknowledge reports within seven days.

## Threat model

SIGNAL//OPS is a batch collector. It has no network listener, no user accounts, and processes
no personal data (see [Data protection](#data-protection)). The relevant assets are the
integrity of the published dataset, the DB API credentials, and the CI/CD pipeline that
publishes both.

| # | Threat (STRIDE) | Entry point | Mitigation | Evidence |
|---|---|---|---|---|
| T1 | Tampering: XML external entity / entity expansion | DB Timetables XML | Documents with `<!DOCTYPE`/`<!ENTITY` are rejected before parsing | `src/signalops/safeparse.py`, `tests/test_safeparse.py` |
| T2 | Denial of service: decompression bomb | DWD ZIP archives | Member count, path, per-member ratio and total size checked before inflating | same |
| T3 | Denial of service: oversized response | Any HTTP source | Reads are capped at `max_bytes + 1` and rejected beyond the limit | `src/signalops/http.py` |
| T4 | Tampering: silent corruption of stored evidence | Raw file store | SHA-256 recorded at download and verified on every replay | `src/signalops/adapters/files.py` |
| T5 | Tampering / loss: failed restore overwrites history | `pages.yml` | Any release lookup error other than 404 stops the run; `signalops guard` refuses publication if retained rows shrink >10% | `src/signalops/guard.py`, `.github/workflows/pages.yml` |
| T6 | Information disclosure: API credentials | `.env`, Actions secrets | `.env` is git-ignored and read without shell evaluation; secrets reach only the DB collection step; CI scans tracked files for credential assignments | `src/signalops/sync.py`, `scripts/release_check.py` |
| T7 | Elevation: compromised third-party action | GitHub Actions | Actions pinned to commit SHAs, updated by Dependabot; workflow default `contents: read`, per-job grants | `.github/workflows/`, `.github/dependabot.yml` |
| T8 | Elevation: vulnerable code path | Source | CodeQL on every pull request and weekly | `.github/workflows/codeql.yml` |
| T9 | Elevation: container breakout impact | Docker image | Non-root user, read-only root filesystem in Compose, no shell secrets baked into layers | `Dockerfile`, `compose.yaml` |

Out of scope: availability of DWD and Deutsche Bahn, and GitHub platform security.

## Data protection

Both sources publish operational, non-personal data: weather station measurements and
station-level train events identified by train number and stop. No natural person is identified
or identifiable, so the GDPR (DSGVO) does not apply to the dataset. Storage limitation is still
applied as good practice: analytical rows are retained for 180 days and raw responses for 30
days (`src/signalops/retention.py`).
