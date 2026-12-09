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

`plan.json` is a two row batch plan that points at the synthetic sample clip. Build both reels with:

```
./examples/make_sample.sh /tmp/sample.mp4
cd /tmp && reel batch --plan /path/to/reelflow/examples/plan.json --out-dir /tmp/reels
```

It uses `cutout: false` because the synthetic clip has no person in it.
