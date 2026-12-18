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
