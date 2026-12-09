# Examples

`make_sample.sh <out.mp4>` builds a 3 second synthetic clip with ffmpeg (a test pattern over a flat
background, plus a tone). Nothing in it comes from anyone else's footage, so there is nothing to
license.

```
./examples/make_sample.sh /tmp/sample.mp4
reel build --in /tmp/sample.mp4 --text "first build" --out /tmp/reel.mp4 --no-cutout
```

The synthetic clip has no person in it, so it exercises the band composite, the overlay and the
encode, not the matte. For the matte, use a clip of your own with a person fully inside the frame.

`captions.json` shows three timed layers: a setup line, a second line placed lower and smaller, and a
plain line without a box. Use it with:

```
reel build --in /tmp/sample.mp4 --captions examples/captions.json --no-cutout --out /tmp/reel.mp4
```

`plan.json` is a two row batch plan that points at the synthetic sample clip, and `captions-batch.json`
is the two line captions file its second row uses. Run it from this directory so `sample.mp4` resolves:

```
./examples/make_sample.sh examples/sample.mp4
reel batch --plan examples/plan.json --out-dir reels
ls reels            # reel-01.mp4 reel-02.mp4 reel-03.mp4
```

Paths inside a plan resolve against the plan file, so `sample.mp4` and `captions-batch.json` are
found next to it no matter which directory you run from.

Both rows use `cutout: false` because the synthetic clip has no person in it. CI runs exactly this
plan, so the batch path is exercised on every push rather than only described.

The third row carries its captions inline instead of pointing at a file, and uses `z` so the second
line draws over the first. That is the shape to copy when a plan and its lines should live together.

`words.json` is a word list: the words of a line with their start and end times, plus a chunk size.
reelflow groups them into layers, three words at a time, in the `rolling` style:

```
reel build --in /tmp/sample.mp4 --captions examples/words.json --no-cutout --out /tmp/reel.mp4
```

The fourth row of `plan.json` carries the same kind of word list inline, which is the shape to copy
when a plan and its transcript timings should live together.
