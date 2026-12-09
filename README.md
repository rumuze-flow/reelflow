# reelflow

[![CI](https://github.com/rumuze-flow/reelflow/actions/workflows/ci.yml/badge.svg)](https://github.com/rumuze-flow/reelflow/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/reelflow.svg)](https://pypi.org/project/reelflow/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/rumuze-flow/reelflow?display_name=tag&sort=semver)](https://github.com/rumuze-flow/reelflow/releases)

Build a branded vertical reel (1080x1920, H.264, 30fps) from any source clip with one command:

```
reel build --in clip.mp4 --text "your caption line" --out reel.mp4
```

The source clip is cut to a band, optionally segmented so only the person survives (the clip's own
background is dropped), composited onto a still plate, and finished with a caption bubble, a brand
mark above the footage and a corner watermark. Audio comes from the source clip, untouched.

Everything visual lives in `config.json` and `assets/`, so the same tool builds a different brand by
swapping the config.

## Requirements

- Python 3.10+
- `ffmpeg` and `ffprobe` on `PATH`
- `yt-dlp` on `PATH` only if you pass a URL instead of a file
- The cut-out needs `rembg` + `onnxruntime` (`pip install "reelflow[cutout]"`)

## Install

```bash
pip install reelflow                 # the tool and the `reel` command
pip install "reelflow[cutout]"       # adds rembg + onnxruntime, needed for the cut-out
```

Python 3.10 or newer, plus `ffmpeg` and `ffprobe` on `PATH`. From a checkout instead:
`git clone https://github.com/rumuze-flow/reelflow && cd reelflow && pip install -e ".[cutout]"`.

Every release is published by a tag push through PyPI Trusted Publishing, with no token stored
anywhere; `docs/releasing.md` is the checklist.

## Quickstart

```
reel build --in /path/to/clip.mp4 --text "لما المدير يقولي انت ابن الشركه" --out out/reel.mp4
```

```
[1/5] source
      1936x1078 30.0fps 5.57s audio=True
[2/5] frames 1080x602
      167 frames
[3/5] matte (167 frames)
  matte 20/167
  ...
      flicker mean 0.0097 max 0.0627
[4/5] composite
[5/5] encode
done: /path/to/out/reel.mp4 (1.01 MB, 167 frames)
```

A URL works the same way (`--in https://www.facebook.com/reel/...`); it is downloaded with yt-dlp.

## Worked examples

One line, whole clip:

```
reel build --in clip.mp4 --text "when the boss says you are family" --out reel.mp4
```

Two timed lines that build a joke, then a plain line with no box:

```
reel build --in clip.mp4 --captions examples/captions.json --out reel.mp4
```

One beat out of a longer clip, second 5 to second 8:

```
reel build --in clip.mp4 --from 5 --to 8 --text "..." --out reel.mp4
```

A whole week from one file:

```
reel batch --plan examples/plan.json --out-dir reels/
```

A clip straight off a share link, with the brand pack of your own:

```
reel build --in https://www.facebook.com/reel/... --text "..." --out reel.mp4 --config my-brand
```

## Flags

| Flag | Default | What it does |
| --- | --- | --- |
| `--in` | required | Local video file or public share URL |
| `--text` | `""` | One caption inside the bubble |
| `--captions` | none | JSON file of timed caption layers, for more than one line |
| `--start`, `--end` | whole reel | When the `--text` line appears and disappears, in seconds |
| `--out` | required | Output mp4 path |
| `--cutout` / `--no-cutout` | on | Segment the person and drop the clip's background. `--no-cutout` keeps the whole footage band |
| `--background` | `plate-blur` | `plate-blur` (plate with a soft wall blur), `plate` (plate untouched), `clip` (the clip fills the whole frame, no plate, no cut-out) |
| `--band Y:H` | `740:602` | Where the footage band sits in the 1080x1920 frame, and how tall it is |
| `--bubble-y` | `240` | Top edge of the caption bubble in px |
| `--font-size` | `56` | Maximum caption size; it shrinks to fit the bubble |
| `--watermark` / `--no-watermark` | on | Corner watermark |
| `--brand-mark` / `--no-brand-mark` | on | Brand mark drawn above the footage |
| `--no-bubble` | off | Skip the caption bubble entirely |
| `--cutout-scale` | `1.0` | Scale the cut-out subject. `1.0` = band size, `1.7` = fills the frame |
| `--cutout-anchor` | `band` | `band` aligns the subject's feet to the band bottom, `frame` to the frame bottom |
| `--model` | `u2net_human_seg` | rembg model used for the matte |
| `--matte-median` | `3` | Temporal median window in frames (kills flicker) |
| `--matte-feather` | `0.8` | Edge feather in px |
| `--matte-top-fade` | `55` | Fade the top of the subject over N px |
| `--matte-bottom-fade` | `90` | Fade the bottom of the subject over N px |
| `--no-matte-largest-region` | off | Keep every segmented blob instead of the largest |
| `--no-matte-fill-holes` | off | Do not fill holes inside the subject |
| `--from` | `0` | Start of the slice taken from the source, in seconds |
| `--to` | end of the source | End of the slice, as a time in the source |
| `--seconds` | rest of the source | Length of the slice, measured from `--from` |
| `--fps`, `--crf`, `--preset` | `30`, `18`, `medium` | Encode overrides |
| `--work` | `<out>.work` | Working directory (frames, masks, overlay) |
| `--config` | the packaged pack | Directory holding `config.json` and `assets/` |
| `--stage` | `all` | `all`, `frames`, `matte` or `rest`: run one stage and stop (see resumable builds) |
| `--matte-start`, `--matte-end` | whole clip | Frame range for `--stage matte` |
| `--frame-start`, `--frame-end` | whole clip | Frame range for the composite pass |
| `--no-encode` | off | Stop after compositing, before encoding |
| `--patch` | from the pack | `X:Y:W:H[:BLUR]`, repeatable: blur a box out of the footage (a channel bug) |
| `--music` | none | music bed file: looped or trimmed to the reel, ducked under the voice |
| `--voice` | the clip's audio | voice track to mix instead (a phone note, a TTS file) |
| `--music-gain` | from the pack | music level under the voice, in dB |

Every failure exits non-zero with the command that failed and the tool's stderr tail. Missing
assets, a missing binary and a band taller than the frame all stop the build before any encoding.

## The config

A brand pack is a directory holding `config.json` and `assets/`. One ships inside the package, so the
tool runs with nothing beside it:

```
reel init my-brand
reel build --in clip.mp4 --text "..." --out out.mp4 --config my-brand
```

The shipped pack is a placeholder on purpose: `plate.png` is a plain gradient and `mark.png` is a blank
square. Replace them with your own, or point `config.json` at files elsewhere. No real brand assets are
in this repository.

`config.json` holds three things:

- `assets`: `plate.png` (1080x1920 background), `mark.png` (square transparent brand mark, used both
  above the footage and as the watermark), and a `.ttf` with Arabic shaping (a Noto Sans Arabic Bold
  ships with the pack under the OFL; see `assets/FONT-LICENSE.txt`).
- `template`: band geometry, bubble geometry, watermark and mark placement, background mode, cut-out
  scale and anchor, and the matte defaults.
- `video`: codec, crf, preset, pix_fmt, fps, faststart.

`brand_mark` is placed by the top-left corner of the mark's visible pixels (`x`, `y`) and its rendered
height, so it can be lined up with a mark printed on the plate.

## Honest limits

These are the edges a stranger hits first, and they are deliberate rather than pending:

- **Caption times are relative to the slice, not to the source clip.** `--from 5` makes the reel start
  at zero, so a caption at `in: 1.0` appears one second into the reel, which is second 6 of the
  source. Move the in point and the captions stay where you put them.
- **A captions file written for a longer reel fails, it does not truncate.** If the slice is 2s and a
  layer starts at 2.4s, the build stops with `caption 3 starts at 2.40s but the reel is 2.00s long`.
  Silently dropping the last line of a joke would be worse than the error.
- **The matte needs a person in the clip.** It is a person-segmentation model. On a clip with no
  person, or a person smaller than the frame, the matte is garbage. `--no-cutout` is the honest choice
  for that footage.
- **A captions file, a brand pack and a plan are all validated before work starts**, but a build that
  fails on frame 900 has already spent the time. The resumable stages below exist for that.
- **Nothing here removes something baked into the footage** (an on-screen emoji, a sticker, a caption
  burned in by the source). It ships inside the cut-out.

## What the matte needs from a source clip

The cut-out runs a person-segmentation model on every frame, then keeps the largest region, fills
holes, takes a 3-frame median and feathers the edge. That is enough for a calm scene. It is not
magic, and these are the cases where it shows:

- **Wide night shots with a bright background** leave a halo or a dark fringe on the silhouette,
  because the source's edge pixels are already mixed with the background.
- **A subject touching the frame edge** (head cropped at the top, chest cropped at the bottom) cannot
  be recovered. The fades (`--matte-top-fade`, `--matte-bottom-fade`) dissolve the cut edge instead
  of leaving a hard line. A clip with the whole body inside the frame composites cleanly.
- **Similar colour between subject and background** (a dark coat on a dark wall) loses the edge.
- **Fast motion** makes the mask wobble frame to frame; the temporal median helps, but a locked-off
  or slowly moving camera is much better.
- **Anything baked into the footage** over the subject (a sticker, an on-screen emoji, a caption)
  ships inside the matte. Nothing can remove it without painting it out.

Rule of thumb: a clip where the person is fully in frame, lit from the front, against a wall that is
visibly a different brightness composites well. A wide shot of a night street does not.

## Batch: one plan, many reels

A page that posts daily should not type a command per reel. A plan is a JSON file where each row is
the options `reel build` takes:

```json
{"jobs": [
  {"in": "monday.mp4",  "text": "first line", "out": "monday.mp4", "cutout": false},
  {"in": "tuesday.mp4", "captions": "tuesday.json", "out": "tuesday.mp4", "from": 5, "to": 9}
]}
```

```
reel batch --plan plan.json --out-dir reels/
```

A row can carry its captions inline instead of pointing at a second file:

```json
{"in": "monday.mp4", "out": "monday.mp4", "seconds": 3, "captions": [
  {"text": "first line", "in": 0, "out": 1.5},
  {"text": "the punchline", "in": 1.5, "out": 3, "y": 620, "z": 10}
]}
```

Both forms are validated the same way, before anything renders.

Every row may set any build option: `in`, `out`, `text`, `captions`, `start`, `end`, `from`, `to`,
`seconds`, `cutout`, `background`, `band`, `bubble_y`, `font_size`, `watermark`, `brand_mark`,
`no_bubble`, `cutout_scale`, `cutout_anchor`, `model`, `fps`, `crf`, `preset`, `work`. `--out-dir`
decides where relative `out` paths land (default: next to the plan). `--config`, `--crf`, `--preset`
and `--fps` on the command set the default for every row; a row wins over them.

The failure mode is the important part:

- The **whole plan is checked before anything renders**. An unknown key, a missing `in` or `out`, a
  number that is not a number, `text` together with `captions`, or two rows writing the same file
  stops with the row number and the reason, while the output directory is still empty.
- **A row that fails mid-render stops the run.** The reel being written stays as `<name>.part.mp4`
  and is never renamed, so a half-finished set cannot look complete. The message names the row, the
  input, and how many reels did finish.
- Rows are rendered in order, so the reels before the failure are complete and usable; nothing after
  it is attempted.

## Choose the moment

A reel is usually one good beat from a longer clip, not the whole thing:

```
reel build --in clip.mp4 --from 5 --to 8 --text "..." --out reel.mp4
reel build --in clip.mp4 --from 12 --seconds 4 --text "..." --out reel.mp4
```

`--from` moves the in point, `--to` is an absolute end in the source, `--seconds` is a length
measured from `--from`. The slice becomes the whole output timeline, so caption `in` and `out` points
are always relative to the reel and do not shift when you change where the slice starts. The source is
seeked, not decoded from the top, so a 4 second slice out of a 10 minute clip is quick. The output is
still encoded fresh, which is what makes the plate, the cut-out and the captions composite cleanly.

A slice that starts past the end of the source, ends before it starts, or asks for both `--to` and
`--seconds` stops with a message naming the numbers.

## Timed captions

One line is fine, but a reel usually needs two: the setup and the punchline, each on screen for its
own beat. A captions file does that:

```json
{"captions": [
  {"text": "when the boss says", "in": 0.0, "out": 1.2},
  {"text": "you are family now", "in": 1.2, "out": 2.4, "y": 620, "font_size": 48},
  {"text": "but the salary says otherwise", "in": 2.4, "out": 3.0, "style": "plain"}
]}
```

```
reel build --in clip.mp4 --captions captions.json --out reel.mp4
```

Each layer takes:

| Field | Default | Meaning |
| --- | --- | --- |
| `text` | required | The line |
| `in`, `out` | `0`, end of the reel | Seconds on screen. Layers may overlap; later layers draw on top |
| `y` | `template.bubble.y` | Top edge of this layer |
| `font_size` | `template.bubble.font_size` | Maximum size; it shrinks to fit |
| `style` | `bubble` | `bubble` (white box, ink text) or `plain` (light text with a shadow, straight on the plate) |
| `color` | ink for bubble, white for plain | Text colour as `#RRGGBB` |
| `z` | `0` | Draw order when layers overlap. Lowest first; equal `z` keeps file order |

Layers may overlap in time, and they may overlap on screen: `z` decides which one wins, lowest
first, and layers with the same `z` draw in the order they appear in the file. So a second line can
land on top of the first without moving anything.

Two warnings are printed, not raised, because they are look problems rather than failures: a layer
that reaches into the footage band, and a layer that lands on the brand mark. The numbers are in the
warning so you can move the layer.

A single line keeps the short form: `--text "..."` with optional `--start` and `--end`.

### Rolling captions from a word list

Meme-repost reels reveal two or three words at a time, in sync with speech. Write the words with
their times and reelflow builds the layers itself:

```json
{"words": [
  {"word": "لما", "start": 0.0, "end": 0.3},
  {"word": "المدير", "start": 0.3, "end": 0.7},
  {"word": "يقولك", "start": 0.7, "end": 1.1}
], "chunk": 3}
```

```
reel build --in clip.mp4 --captions words.json --out reel.mp4
```

A word list is also a plan row: put `words` (and optionally `chunk`) straight into a batch row.

| Field | Default | Meaning |
| --- | --- | --- |
| `words` | required | Entries of `{"word", "start", "end"}`, times in seconds |
| `chunk` | `3` | Words per caption layer |
| `style` | `rolling` | Layer style. `rolling` is bold white type with a heavy black outline, bottom centre |
| `z` | `10` | Draw order, so rolling captions sit above bubble and plain layers |

Each chunk shows from its first word's start until the next chunk starts, so the caption does not
blink off between chunks; the last chunk ends with its last word. `words` and `captions` in the same
document, or in the same row, is an error that names both.

The style has its own block in the config:

```json
"rolling": {"y": 1450, "font_size": 88, "stroke": 9, "max_width": 960}
```

A long chunk wraps and shrinks to fit `max_width`, measured through the same shaping engine that
draws it. Words are separated by an en space so the heavy outlines do not fuse into one shape.

### From a transcript to a word list

If you already have word-level timings from an ASR, `reel captions` writes the word list. reelflow
never runs ASR itself, so there is no model to download and no audio leaves the machine:

```
reel captions --from-json transcript.json --chunk 3 --out words.json
```

It reads whisper-style `segments[].words`, a flat list of `{"word", "start", "end"}`, or segments
that carry only `text` and a span, which are split evenly across the segment. A transcript with no
readable timings stops with a message naming what it looked for.

### Fonts

The brand pack carries two fonts and the tool picks by script: `assets.font` for Arabic (it needs
shaping, so it is loaded through RAQM with right-to-left layout) and `assets.font_latin` for
everything else. A pack with only the Arabic font renders Latin captions as empty boxes, so the build
warns once when that happens. To use your own typeface, point `assets.font` / `assets.font_latin` at
it and keep the licence next to it.

## Looks: one flag instead of a dozen

A look is a shipped preset for the template, matte and video sections. It only carries the keys it
changes, so your pack keeps everything else:

```
reel build --in clip.mp4 --look meme --top "the line at the top" --captions words.json --out reel.mp4
```

`--look meme` is the talking-head look: plate background, subject cut out, a bubble at the top, the
rolling caption numbers and a small watermark. `--look` and `--top` also work as batch row keys, so a
plan can carry a whole reel per row.

Write your own look as a JSON file in `reelflow/defaults/presets/`, or copy the package and edit
`config.json` directly with `reel init DIR`. `--look no-such-name` lists the ones that exist.

`--top` is the line that stays at the top for the whole reel, above the rolling layers, whatever
their `z`.

## The contact sheet

Every build writes a contact sheet next to the reel: `<out>.sheet.png`, ten evenly spaced frames in a
five by two grid. It is the fastest way to see that the captions sit where you meant, that nothing
drifts, and that the subject is not clipped. `--no-contact-sheet` skips it, and
`--contact-sheet PATH` writes it somewhere else.

## Audio: a bed under a voice

A reel needs music, and the voice is usually the point. `--music bed.mp3` lays the bed under the
picture: it repeats when it is shorter than the reel and is cut with it when it is longer. The
bed is ducked under the voice with a sidechain compressor, so it steps back for a line and comes
up in the gaps, and both ends fade.

```
reel build --in take.mp4 --captions words.json --music bed.mp3 --out reel.mp4
reel build --in silent.mp4 --voice note.m4a --music bed.mp3 --out reel.mp4
```

The voice defaults to the clip's own audio. `--voice` swaps in a separate file, which is how a
silent clip and a phone recording become one reel. `--music-gain -18` moves the bed for a single
run; the pack's `audio` block sets the defaults for everything else. A build with no `--music`
takes the plain path it always did.

reelflow takes a path and fetches nothing: which track you may use is your call, not the tool's.

## Long clips and resumable builds

A cut-out pass costs about 1.1 s per frame on a laptop CPU, so a one minute clip is about 30 minutes of
work. The build is resumable, and each stage reuses what is already on disk. Frames already extracted
are not extracted again, and only frames with no mask go through the segmenter, so an interrupted
build picks up where it stopped instead of starting over. Finished composite chunks are kept too: a
re-run skips any chunk whose frames are all on disk, so the expensive alpha work is never repeated.

Reuse is guarded rather than blind. Frames are only taken from the work directory when their size
still matches the pack, a mask set of the wrong size is rebuilt, and `encode` refuses a frame
directory whose size differs from the pack instead of writing a reel at the wrong shape. A resumed
build re-times every frame from its number in the filename, so a partial run cannot drift a caption
onto the wrong frame.

The alpha pass is also chunked against a memory budget, because the whole clip's soft matte at
1080x1920 is about 2.7 GB for a fourteen second clip and a small machine will simply kill the process.
`REELFLOW_MEMORY_BUDGET_MB` sets the budget (384 MB by default); the build prints the chunk it chose.
You should not have to do this by hand:

```
reel build --in clip.mp4 --text "..." --out out.mp4 --stage frames
reel build --in clip.mp4 --text "..." --out out.mp4 --stage matte --matte-start 0 --matte-end 80
reel build --in clip.mp4 --text "..." --out out.mp4 --stage matte --matte-start 80 --matte-end 160
reel build --in clip.mp4 --text "..." --out out.mp4 --stage rest
```

`--stage rest` composites and encodes from the frames and masks already in `<out>.work`. For very
long clips the composite can also be split with `--frame-start` / `--frame-end` plus `--no-encode`,
then encoded with `--frame-start <last> --frame-end <last>`.

## Tests

```
pip install -e ".[dev]"
pytest -q
```

The tests cover config loading and asset resolution, overlay geometry, and argument parsing. They do
not run ffmpeg or a segmentation model, so they finish in about a second and run on any clean runner.

## Security

Report a vulnerability privately through GitHub's private vulnerability reporting; `SECURITY.md` says what is in scope and what to include.

## License

Apache-2.0. See `LICENSE`.
