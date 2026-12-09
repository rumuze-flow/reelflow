# Contributing

1. Open an issue first for anything larger than a bug fix.
2. `python -m pip install -e ".[dev,cutout]"`, then `pytest -q` must pass.
3. Keep the pipeline readable: one module per stage (`media`, `plate`, `matte`, `render`, `overlay`,
   `config`) and no giant script. New behaviour belongs in a flag plus a config default, not a
   hardcoded constant.
4. Anything visual needs a before/after frame in the pull request, checked at phone size.
5. No brand assets, no secrets, no absolute paths. Brand-specific looks go in a config, not in code.

Commit messages: a short imperative subject line, then why in the body.
