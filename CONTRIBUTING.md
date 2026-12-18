# Contributing

## Workflow

1. Open or pick an issue that states the problem and acceptance criteria.
2. Branch from `main` (`fix/…`, `feat/…`, `docs/…`).
3. Commit with [Conventional Commits](https://www.conventionalcommits.org/) (`fix:`, `feat:`,
   `docs:`, `ci:`, `build:`, `refactor:`, `test:`); the type drives the changelog.
4. Open a pull request using the template. `main` accepts squash merges only after the
   `Verify` and `CodeQL` checks pass.
5. Releases are tags `vX.Y.Z` matching `signalops.__version__`; the `Release` workflow builds
   the wheel, the container image on GHCR, and provenance attestations.

## Local checks

```bash
python -m pip install -e '.[dev]'
ruff check src tests scripts && ruff format --check src tests scripts
mypy
coverage run -m unittest discover -s tests && coverage report
docker build -t signalops:dev . && docker run --rm signalops:dev status
```

Tests are offline: HTTP is injected, SQLite runs in temporary directories, and raw evidence
snapshots under `evidence/` make the analytical outputs reproducible without credentials.

## Release checklist

1. Date the changelog entry for the new version and bump `__version__`.
2. Run `python scripts/rebuild_evidence.py` and `python scripts/release_check.py --database build/evidence-rebuild/signalops.sqlite`.
3. Check that published numbers still honour these claims:
   - dashboard counts come from generated canonical rows, never hand-edited values;
   - missing sources stay null and visible;
   - delay metrics use matched plan/change events only;
   - weather comparisons show paired-hour and matched-event denominators;
   - results are described as associations, not causes.
4. Tag `vX.Y.Z` and push the tag.
