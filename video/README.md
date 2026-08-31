# Walkthrough video

`killcount_walkthrough.mp4` — 3:53, 1920x1080, under the five minute limit.

## Rebuilding it

```bash
./.venv/bin/pip install -r video/requirements.txt   # cairosvg
./.venv/bin/python video/build.py
```

Slides are generated as SVG at exactly 1920x1080 and rasterised with cairosvg,
then muxed one clip per segment and concatenated. Nothing is hand-placed, so
changing a number in `video/narration.py` and rebuilding keeps the slide and the
narration in step.

## Replacing the narration with a human recording

The audio track in the committed build is macOS `say`. It is a scratch track.
`video/segments.json` carries the per segment start time, duration and the exact
words, so a re-recording drops in without touching the slides:

1. Record the nine segments from `segments.json`, one audio file each, named
   `video/audio/<id>.aiff` or `.wav`.
2. Re-run `python video/build.py --skip-tts` to reuse whatever is already in
   `video/audio/` instead of regenerating it.

Timings shift to match the new audio automatically, because each clip is cut to
its own audio length rather than to a fixed grid.

## Narration engine

Azure Speech neural TTS by default, macOS `say` as a fallback:

The shipped build is `en-IN-RehaanNeural` at `rate="+7%"`, which are the
defaults, so a plain rebuild reproduces it.

```bash
./.venv/bin/python video/build.py                          # exactly what shipped
./.venv/bin/python video/build.py --voice en-IN-NeerjaNeural
./.venv/bin/python video/build.py --tts say                # no cloud call
./.venv/bin/python video/azure_tts.py voices               # list en-IN voices and styles
```

Credentials live in `.env` as `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION`.

## Disclosure

If the shipped video keeps the generated narration, say so in the submission.
The competition requires disclosing the tools used, and a synthetic voice is a
tool. The slides, script, numbers and code are the work; the voice is not.
