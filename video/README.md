# TestGuard Submission Video

The current two-minute build is `testguard_hackathon.mp4`. The verified local build is
**112.05 seconds**, 1920x1080, 24 fps, with offline Windows Speech narration and screenshots
of actual restricted-container evaluation. It is a curated demonstration, not a live Azure
generation run or evidence of customer adoption. Disclose the synthetic narration.

Generated media is ignored by git. The source script and build tools are tracked. Start
the TestGuard review app and populate its curated demo before rebuilding:

```powershell
python -m pip install -e ".[video]"
python -m testguard demo
python -m testguard serve
```

In another VS Code terminal on Windows, with Microsoft Edge installed:

```powershell
./video/build_hackathon.ps1
```

This captures the actual review UI, uses Windows SAPI for offline narration, assembles the
H.264/AAC video, checks the decoded duration against the 120-second limit, and writes
`video/testguard/verification.json`. The Windows build uses the system Segoe UI font.

For higher-quality Azure Speech narration, configure an approved Speech resource in `.env`
and run these instead (the second command makes a cloud call):

```powershell
python -m video.hackathon --prepare
python -m video.hackathon --azure
```

The title/caption/script data is in `hackathon_narration.py`. Planned duration must remain
at most 115 seconds, leaving a margin for the submission's two-minute limit. Voice segments
that need excessive speedup are rejected, not silently cut off. The default script does not
claim Azure results or pilot outcomes that have not been measured.

## Historical Walkthrough

Everything below describes the original competition video, not the Microsoft submission.
It is preserved for provenance and exceeds the current two-minute limit.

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
