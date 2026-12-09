"""The audio path: a music bed under a voice line, ducked, with a fade at each end.

The tool takes file paths and mixes them. It does not fetch music and it makes no claim
about a track's licence: that belongs to whoever hands it the file.

A reel with no music keeps the plain path it always had, so nothing about an existing
build changes when this module is not asked for anything.
"""

DEFAULTS = {
    "music_gain_db": -13.0,       # the bed sits under a voice
    "music_alone_gain_db": -3.0,  # no voice: the bed is the soundtrack
    "duck_threshold": 0.03,       # how loud the voice has to be before the bed moves
    "duck_ratio": 8.0,
    "duck_attack_ms": 5,
    "duck_release_ms": 350,
    "fade_in": 0.6,
    "fade_out": 1.2,
    "bitrate": "192k",
}

FORMAT = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"


def settings(cfg, music_gain_db=None):
    """The pack's `audio` block over the defaults, with an optional command-line gain."""
    merged = dict(DEFAULTS)
    merged.update((cfg or {}).get("audio") or {})
    if music_gain_db is not None:
        merged["music_gain_db"] = float(music_gain_db)
    return merged


def fades(opts, duration):
    """Fade lengths and the start of the fade out, kept inside a short reel."""
    total = max(0.0, float(duration or 0.0))
    room = total / 4.0 if total else 0.0
    fade_in = min(float(opts["fade_in"]), room)
    fade_out = min(float(opts["fade_out"]), room)
    return fade_in, fade_out, max(0.0, total - fade_out)


def _fade_chain(opts, duration):
    fade_in, fade_out, start = fades(opts, duration)
    chain = []
    if fade_in > 0:
        chain.append("afade=t=in:st=0:d=%.3f" % fade_in)
    if fade_out > 0:
        chain.append("afade=t=out:st=%.3f:d=%.3f" % (start, fade_out))
    return chain


def music_only_graph(music_index, duration, opts):
    """Just a bed: gain, then the fades."""
    chain = ["[%d:a]%s" % (music_index, FORMAT),
             "volume=%sdB" % opts["music_alone_gain_db"]] + _fade_chain(opts, duration)
    return ";".join(chain) + "[aout]", "[aout]"


def mix_graph(voice_index, music_index, duration, opts):
    """Voice over a ducked bed.

    The voice is split: one copy is mixed, the other keys the compressor on the music, so
    the bed moves out of the way of a real line and comes back in the gaps."""
    chain = [
        "[%d:a]%s,asplit=2[voice][key]" % (voice_index, FORMAT),
        "[%d:a]%s,volume=%sdB[music]" % (music_index, FORMAT, opts["music_gain_db"]),
        "[music][key]sidechaincompress=threshold=%s:ratio=%s:attack=%s:release=%s[bed]"
        % (opts["duck_threshold"], opts["duck_ratio"],
           opts["duck_attack_ms"], opts["duck_release_ms"]),
        "[voice][bed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mix]",
    ]
    chain += ["[mix]" + ("," .join(_fade_chain(opts, duration)) or "anull")]
    return ";".join(chain) + "[aout]", "[aout]"
