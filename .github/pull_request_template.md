## What and why

<!-- One paragraph: the problem and the chosen fix. Link the issue: "Closes #123". -->

## How it was verified

- [ ] `ruff check` and `ruff format --check` pass
- [ ] `mypy` passes
- [ ] `coverage run -m unittest discover -s tests` passes; new behaviour has a test
- [ ] Evidence rebuild and `release_check.py --database` still reconcile (if data paths changed)
- [ ] Docs and README claims updated where behaviour changed

## Risk and rollback

<!-- What could break in the scheduled pipeline, and how to revert. -->
