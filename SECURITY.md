# Security policy

## Reporting a vulnerability

Report it privately through GitHub's private vulnerability reporting on this repository:

https://github.com/rumuze-flow/reelflow/security/advisories/new

That opens a draft advisory only you and the maintainers can see. Please do not open a public issue
for a security problem.

If GitHub is not available to you, open a normal issue that says only that you have a security report
and nothing else, and a maintainer will find a private channel.

## What to include

- the version, from `reel --version`, and how it was installed;
- the command you ran, with your own paths replaced by placeholders;
- what happened and what you expected;
- if a file triggers it, the smallest input that reproduces the problem.

## What is in scope

reelflow runs on your machine and shells out to `ffmpeg`, `ffprobe` and, for the cut-out, `rembg`. The
parts that matter most:

- a crafted media file that makes the pipeline write outside `--out` or `--work`;
- a `config.json` or an asset path that reads or writes somewhere it should not;
- a URL passed to `--in` that makes `yt-dlp` do something you did not ask for;
- a published package that does not match the source in this repository.

Out of scope: bugs in ffmpeg, rembg, Pillow, numpy or OpenCV themselves, which belong upstream, and
anything that needs an attacker who can already edit your files or run commands as you.

## What to expect

This is a small project with no security team and no bounty. Reports get read, and the goal is a fix or
a clear answer. There is no guaranteed response time, and saying that plainly is more useful than a
promise nobody keeps. Fixes ship as a patch release and are named in `CHANGELOG.md`.
