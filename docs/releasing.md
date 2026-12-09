# Releasing

The first release is 0.1.0, published as `reelflow`. Publishing is a tag push: `.github/workflows/release.yml`
builds the sdist and the wheel, checks them with `twine check`, runs the tests and uploads to PyPI
through Trusted Publishing, so no token lives in the repository, in CI, or on anyone's machine. The
first upload works this way too, because PyPI accepts a pending publisher for a project name that does
not exist yet.

## The version lives in two places

`pyproject.toml` (`version = "0.1.2"`) and `reelflow/__init__.py` (`__version__`). Packaging metadata
cannot read a Python constant, so both exist, and a test fails when they disagree. The tag and the changelog section carry the same number, and the
workflow refuses to publish when the tag is not `v<version>`. Semantic versioning: major for a change
that breaks an existing config, minor for a new flag, a new background mode or a new stage, patch for a
fix that changes no output shape.

## Trusted Publishing on PyPI

The pending publisher registered for this project is:

| Field | Value |
| --- | --- |
| PyPI project | `reelflow` |
| Owner | `rumuze-flow` |
| Repository | `reelflow` |
| Workflow | `release.yml` |
| Environment | `pypi` |

Changing any of those, or the workflow filename, breaks publishing until the publisher is updated on
PyPI. There is no API token anywhere: do not add one.

## The checklist

1. `git status` is clean and CI passed on the commit you are about to tag.
2. Bump `version` in `pyproject.toml`, and add a dated section to `CHANGELOG.md`.
3. `python -m pip install -e ".[dev]"` and `pytest -q`.
4. `python -m build --outdir dist-build` and `python -m twine check dist-build/*`; the wheel name carries
   the version and the wheel contains `reelflow/`.
5. `git tag -a v<version> -m "reelflow <version>"`, push the commit and the tag.
6. Watch the release workflow; when it is green, `pip install reelflow==<version>` in a clean venv and
   run `reel --version`.
7. Create the GitHub release from the tag with the changelog section as the notes.
