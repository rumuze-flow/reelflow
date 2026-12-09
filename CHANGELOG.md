# Changelog

## v0.9.0 - 2026-12-09

The audio path: a music bed under a voice line, ducked, with a fade at each end.

- `--music path` lays a bed under the reel. It repeats when it is shorter than the picture and
  is cut with it when it is longer, so a thirty second loop covers a fourteen second reel and a
  three minute track does not stretch it. The tool takes a file path and fetches nothing; the
  licence of a track is whoever hands it over.
- `--voice path` uses a separate voice track (a phone note, a TTS file) instead of the clip's own
  audio, so a reel can be built from a silent clip and a recorded line.
- The bed is ducked under the voice with a sidechain compressor, so it moves out of the way of a
  real line and comes back in the gaps. `--music-gain DB` overrides the level for one run, and the
  pack's `audio` block carries the defaults: gain, duck threshold and ratio, attack and release,
  fade lengths and bitrate.
- Fades are shortened on a very short reel so a one second clip does not fade for its whole length.
- A reel with no `--music` builds the same command it always did, so nothing changes for an
  existing build.

## v0.8.0 - 2026-12-09

- `--patch X:Y:W:H[:BLUR]` (repeatable) blurs a box out of the footage, and a look can carry the
  same list under `template.patch`. This is for a channel bug or a burned-in logo that the cut-out
  would otherwise carry into the reel: the box is cleaned on the source frames, so it never reaches
  the finished frame. `median` in the same box takes thin bright strokes with it where a blur alone
  would only spread them into a bright blob, and the patch is blended through a soft mask so it has
  no hard seam.

## v0.7.1 - 2026-12-09

- Fix: `reel batch` crashed on every plan because the batch defaults did not carry the 0.7.0 flags
  (`--look`, `--top`, `--contact-sheet`). A test now walks the `build` options and fails if any of
  them is missing from the batch defaults, so a new flag cannot ship a broken batch path again.
- Fix: a reel shorter than the contact sheet's ten slots crashed the sheet, because the last slot
  could seek past the final frame. The last moment now stops inside the reel and a slot with no new
  frame repeats the previous one.
- Fix: a batch row's contact sheet kept the `.part` name after the reel was renamed, so it did not
  sit beside the file it belongs to. It is renamed with the reel.

## v0.7.0 - 2026-12-09

One command, no judgement calls, and a build that survives a small machine.

- `--look meme` applies a shipped look: plate background, cut out subject, top bubble, rolling
  captions and the watermark numbers in one flag. Looks live in `reelflow/defaults/presets` and only
  carry the keys they change, so a pack keeps everything else.
- `--top "text"` puts a second line at the top for the whole reel, above the rolling layers.
- The alpha pass is chunked against a memory budget instead of loading the whole clip at once, so a
  long reel on a small box no longer dies with the process killed. `REELFLOW_MEMORY_BUDGET_MB`
  overrides the 384 MB default, and a run prints the chunk size it chose.
- Missing masks are segmented on the spot instead of refusing the build, so a resumed run finishes.
- Every build writes a contact sheet (`<out>.sheet.png`, ten evenly spaced frames) unless
  `--no-contact-sheet`, so a reviewer sees the whole reel without opening it.
- `--look` and `--top` also work as batch row keys.
- A re-run resumes where it stopped: finished frames, masks and composited chunks are reused, and a
  resumed build re-times each frame from its number so captions cannot drift. Frames are only reused
  when their size still matches the pack, and a mask set of the wrong size is rebuilt rather than used.
- Encode is `-preset veryfast` by default, and `encode` refuses a frame directory whose size does not
  match the pack instead of writing a reel at the wrong shape.

## v0.6.0 - 2026-12-09

Word-timed rolling captions: the meme-repost style, built from a word list.

- A captions document can be a word list (`{"words": [...], "chunk": 3}`) instead of finished lines.
  reelflow groups the words and builds one layer per chunk, so a single take needs timings rather
  than hand-cut layers. A batch row takes the same list inline with `words` and `chunk`.
- New `rolling` style: bold white type with a heavy black outline, bottom centre, wrapped to
  `max_width` and shrunk to fit, with an en space between words so the outlines do not fuse. It sits
  at `z` 10 by default, above the bubble and plain layers.
- Each chunk shows from its first word until the next chunk starts, so the caption never blinks off
  between chunks; the last chunk ends with its last word.
- `reel captions --from-json` turns a word-level transcript into a word list. It reads whisper-style
  `segments[].words`, a flat `{word,start,end}` list, or segments carrying only text and a span. ASR
  stays outside the package: nothing is transcribed and nothing is uploaded.
- `words` together with `captions` in one document or one row is rejected, and the message names both.
- `--text`, existing caption files and 0.5.0 plans load unchanged.

## v0.5.0 - 2026-12-09

Overlapping text layers you can control, and captions that live in the plan.

- Every caption layer carries `z` (default 0). Layers composite lowest first and equal `z` keeps file
  order, so an overlap on screen is decided by the layer, not by where the line sits in the file.
- A batch row can carry its captions inline as a list instead of a file path. The plan is still the
  only thing you write, and both forms are validated by the same code before any frame renders.
- A single `--text` line is untouched, and a 0.4.2 plan file loads unchanged.

## v0.4.2 - 2026-12-09

Batch housekeeping, no new features.

- A row that succeeds now removes its `<name>.part.mp4.work` directory, so the output directory a
  user chose holds only the reels. A row that fails keeps its work directory, because that is what
  someone needs to diagnose it, and the failure message names the path.
- The per-row success line reports the finished reel and its size, not the in-flight `.part.mp4` path.
  `reel build` inside a batch no longer prints its own `done:` line, which used to name the part file.
- Tests cover both branches: the work directory is gone and the final path is printed on success, and
  kept with the path named on failure.

## v0.4.1 - 2026-12-09

Consolidation, no new features.

- README documents every flag, gives one worked example per feature (single line, timed captions,
  trim, batch, share URL), and collects the honest limits in one place: caption times are relative to
  the slice, a captions file written for a longer reel fails instead of truncating, and the matte needs
  a clip with a person in it.
- `examples/plan.json` is a runnable two row batch against the synthesised sample, with
  `examples/captions-batch.json` for its second row.
- CI gained a smoke job that builds the example plan end to end, so the batch path is exercised on
  every push rather than only described.
- Paths inside a plan (`in`, `captions`, `work`) resolve against the plan file, so a plan is
  self-contained wherever it is run from. URLs are left alone.
- Changelog entries carry dates and run newest first.

## v0.4.0 - 2026-12-09


Batch builds.

- `reel batch --plan plan.json --out-dir DIR` renders one reel per row, each row carrying any build
  option.
- The plan is validated in full before rendering: unknown keys, missing fields, bad numbers,
  `text` with `captions`, and duplicate output paths are named with their row number.
- A row that fails stops the run and names the row; the reel in flight stays as `<name>.part.mp4`
  and is never renamed, so a partial set cannot look complete.
- `--config`, `--crf`, `--preset`, `--fps` set per-run defaults that rows can override.

## v0.3.0 - 2026-12-09


Choose the moment.

- `--from`, `--to` and `--seconds` slice the source before anything else happens. The slice becomes
  the output timeline, so caption timings stay relative to the reel.
- The source is seeked rather than decoded from the top, so a short slice out of a long clip is quick.
- Bad windows (past the end, end before start, `--to` together with `--seconds`) fail with the numbers.
- Caption layers are fitted to the slice length, not the original clip length.

## v0.2.0 - 2026-12-09


Multi-layer timed captions.

- `--captions FILE` takes a list of layers, each with its own text, in and out point, vertical
  position, size, style (`bubble` or `plain`) and colour. Layers may overlap and are drawn in file
  order, so a reel can set up a line and land a punchline.
- `--text` with `--start` / `--end` times a single line without a file.
- A layer whose `out` is missing runs to the end of the reel; a layer that starts after the reel ends
  is an error, not a silent no-op.
- Fonts are chosen by script: `assets.font` for Arabic with RAQM shaping and right-to-left layout,
  `assets.font_latin` for Latin text. The shipped pack now carries DejaVu Sans Bold for Latin, and a
  pack without it warns once instead of rendering empty boxes.
- `plain` captions default to white with a soft shadow, so they stay readable on a dark plate.
- Warnings for a caption that reaches into the footage band or lands on the brand mark.
- `render.overlay_frames` composites the static furniture plus every layer active at that frame.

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
