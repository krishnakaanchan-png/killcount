"""Assemble the walkthrough video: slides + narration -> mp4.

Audio is generated with macOS `say` as a scratch track. The per-segment layout
is preserved in video/segments.json so the same slides can be re-muxed against a
human recording without rebuilding anything.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from narration import SEGMENTS
from slides import render

HERE = Path(__file__).resolve().parent
FRAMES = HERE / "frames"
AUDIO = HERE / "audio"
CLIPS = HERE / "clips"
TAIL = 0.6  # seconds of silence after each segment so it does not feel clipped


def sh(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: {(r.stderr or r.stdout)[-500:]}")
    return r.stdout


def duration(path: Path) -> float:
    return float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "csv=p=0", str(path)]).strip())


def make_png(seg: dict) -> Path:
    """Render at exactly 1920x1080.

    qlmanage is a thumbnailer, not a renderer - it letterboxes into a square and
    the slide ends up shrunk or cropped. cairosvg honours the requested size.
    """
    import cairosvg

    svg = FRAMES / f"{seg['id']}.svg"
    svg.write_text(render(seg["slide"] | {"_i": seg["_i"], "_n": seg["_n"], "_id": seg["id"]}))
    png = FRAMES / f"{seg['id']}.png"
    cairosvg.svg2png(url=str(svg), write_to=str(png), output_width=1920, output_height=1080)
    return png


def make_audio(seg: dict, engine: str, voice: str, rate: int, style: str | None) -> Path:
    if engine == "azure":
        from azure_tts import DEFAULT_VOICE, synthesize
        out = AUDIO / f"{seg['id']}.wav"
        return synthesize(seg["text"], out, voice=voice or DEFAULT_VOICE,
                          rate=f"{rate:+d}%" if isinstance(rate, int) else rate, style=style)
    out = AUDIO / f"{seg['id']}.aiff"
    sh(["say", "-v", voice or "Rishi", "-r", str(rate if rate > 20 else 168), "-o", str(out), seg["text"]])
    return out


def make_clip(seg: dict, png: Path, aiff: Path) -> tuple[Path, float]:
    dur = duration(aiff) + TAIL
    out = CLIPS / f"{seg['id']}.mp4"
    sh(["ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-framerate", "30", "-i", str(png),
        "-i", str(aiff),
        "-af", f"apad=pad_dur={TAIL}",
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-tune", "stillimage", "-preset", "medium", "-crf", "20",
        "-vf", "scale=1920:1080,format=yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        str(out)])
    return out, dur


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tts", choices=["azure", "say"], default="azure",
                    help="azure neural voices, or the macOS say fallback")
    ap.add_argument("--voice", default="en-IN-RehaanNeural",
                    help="azure: e.g. en-IN-RehaanNeural   say: e.g. Rishi")
    ap.add_argument("--style", default=None, help="azure speaking style, if the voice supports one")
    ap.add_argument("--rate", type=int, default=7,
                    help="azure: percent adjustment (7)   say: words per minute (168)")
    ap.add_argument("--out", default="killcount_walkthrough.mp4")
    ap.add_argument("--skip-tts", action="store_true",
                    help="reuse whatever audio is already in video/audio/ (for a human recording)")
    args = ap.parse_args()

    for d in (FRAMES, AUDIO, CLIPS):
        d.mkdir(exist_ok=True)

    total = len(SEGMENTS)
    for i, seg in enumerate(SEGMENTS):
        seg["_i"], seg["_n"] = i, total
    manifest, clips, t = [], [], 0.0
    for seg in SEGMENTS:
        png = make_png(seg)
        existing = next((AUDIO / f"{seg['id']}{ext}" for ext in (".wav", ".aiff", ".m4a", ".mp3")
                         if (AUDIO / f"{seg['id']}{ext}").exists()), None)
        if args.skip_tts:
            if existing is None:
                raise SystemExit(f"--skip-tts but no recording found for {seg['id']} in {AUDIO}")
            aiff = existing
        else:
            aiff = make_audio(seg, args.tts, args.voice, args.rate, args.style)
        clip, dur = make_clip(seg, png, aiff)
        clips.append(clip)
        manifest.append({"id": seg["id"], "start": round(t, 2), "duration": round(dur, 2),
                         "words": len(seg["text"].split()), "text": seg["text"]})
        t += dur
        print(f"  {seg['id']:<16} {dur:5.1f}s   cumulative {t:5.1f}s")

    listing = CLIPS / "concat.txt"
    listing.write_text("\n".join(f"file '{c.name}'" for c in clips))
    out = HERE / args.out
    sh(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
        "-i", str(listing), "-c", "copy", str(out)])

    (HERE / "segments.json").write_text(json.dumps(manifest, indent=1))
    mins, secs = divmod(t, 60)
    print(f"\nwrote {out}  ({int(mins)}:{secs:04.1f}, {out.stat().st_size / 1e6:.1f} MB)")
    print(f"wrote {HERE / 'segments.json'}  (per-segment timings for re-recording)")


if __name__ == "__main__":
    main()
