# Changelog

## v0.1.2 - 2026-12-09

- `requires-python` is 3.10, which is what CI runs. The 3.9 claim was never tested, and the runner
  image no longer offers 3.9 to test against.
- `SECURITY.md` says how to report a vulnerability privately; GitHub private vulnerability reporting
  is enabled on the repository.
- The release workflow asks PyPI before uploading and skips a version that is already there, so a
  re-pointed tag no longer turns into a failed run.

## v0.1.1 - 2026-12-09

- `reel --version` reports the installed version.
- The package metadata links the repository, the issues and this changelog, so the PyPI page has
  somewhere to go.
- No change to the pipeline or to the config format.

## v0.1.0 - 2026-12-09

First tagged build.

- `reel build` pipeline: source resolution (file or URL via yt-dlp), cover-cropped frame extraction,
  optional per-frame person matte, composite over a plate, overlay, H.264 encode with source audio.
- Cut-out is the default mode; `--no-cutout` keeps the whole footage band.
- Matte defaults that shipped: largest-region filter, hole fill, 3-frame temporal median, 0.8px
  feather, 55px top fade, 90px bottom fade.
- Background treatments: `plate-blur` (default), `plate`, `clip`.
- Config-driven brand: plate, mark, font, band, bubble, watermark, encode settings.
- Tests for config, overlay and CLI parsing; CI on Python 3.10 and 3.12.
- Published as `reelflow` (`pip install reelflow`); the command is `reel`.
