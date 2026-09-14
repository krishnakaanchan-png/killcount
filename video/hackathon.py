from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import wave
from pathlib import Path
from urllib.parse import urlsplit

from video.hackathon_narration import SEGMENTS


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "testguard"


def validate_plan(segments: list[dict]) -> None:
    if sum(segment["seconds"] for segment in segments) > 115:
        raise ValueError("Narration plan must leave at least five seconds below the two-minute limit")
    if len({segment["id"] for segment in segments}) != len(segments):
        raise ValueError("Segment IDs must be unique")
    if any(segment["seconds"] <= 0 or not segment["text"].strip() for segment in segments):
        raise ValueError("Every segment needs narration and a positive duration")


async def capture(url: str) -> None:
    from playwright.async_api import async_playwright
    if urlsplit(url).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Record a locally running TestGuard review app")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge", headless=True)
        page = await browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        await page.goto(url)
        await page.locator("#module-title").filter(has_text="pagination.py").wait_for()
        for segment in SEGMENTS:
            blocked = segment["screen"] in {"blocked", "faults", "contract"}
            name = "Curated: bug-preserving suite" if blocked else "Curated: reviewed suite"
            await page.locator(".run-item").filter(has_text=name).first.click()
            await page.locator("#run-label").filter(has_text=name).wait_for()
            view = segment["screen"] if segment["screen"] in {"suite", "scope"} else "evidence"
            await page.locator(f'[data-view="{view}"]').click()
            if segment["screen"] == "contract":
                await page.locator(".contract details summary").first.click()
            if segment["screen"] == "faults":
                await page.locator("#fault-filter").select_option("survived")
            elif view == "evidence":
                await page.locator("#fault-filter").select_option("all")
            await page.evaluate("window.scrollTo(0, 0)")
            await page.screenshot(path=str(OUTPUT / f"{segment['id']}-raw.png"))
        await browser.close()


def compose_frames() -> None:
    from PIL import Image, ImageDraw, ImageFont
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    title_font = ImageFont.truetype(str(fonts / "segoeuib.ttf"), 44)
    caption_font = ImageFont.truetype(str(fonts / "segoeui.ttf"), 24)
    for segment in SEGMENTS:
        frame = Image.open(OUTPUT / f"{segment['id']}-raw.png").convert("RGB")
        drawing = ImageDraw.Draw(frame)
        drawing.rectangle((0, 865, 1920, 1080), fill="#123d30")
        drawing.rectangle((0, 865, 1920, 871), fill="#6ac5a0")
        drawing.text((64, 903), segment["title"], font=title_font, fill="white")
        drawing.text((64, 979), segment["caption"], font=caption_font, fill="#c7e4d7")
        frame.save(OUTPUT / f"{segment['id']}.png")


def prepare(url: str) -> None:
    validate_plan(SEGMENTS)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for segment in SEGMENTS:
        (OUTPUT / f"{segment['id']}.txt").write_text(segment["text"], encoding="utf-8")
    (OUTPUT / "segments.json").write_text(json.dumps(SEGMENTS, indent=2), encoding="utf-8")
    asyncio.run(capture(url))
    compose_frames()
    print(f"Prepared {len(SEGMENTS)} frames and narration files in {OUTPUT}")


def assemble(azure: bool = False) -> Path:
    import imageio_ffmpeg
    validate_plan(SEGMENTS)
    binary = imageio_ffmpeg.get_ffmpeg_exe()
    clips = []
    for segment in SEGMENTS:
        audio = OUTPUT / f"{segment['id']}.wav"
        if azure:
            from video.azure_tts import synthesize
            synthesize(segment["text"], audio, rate="+7%")
        if not audio.exists():
            raise ValueError(f"Narration missing for {segment['id']}; run the Windows Speech builder or choose --azure")
        with wave.open(str(audio)) as stream:
            duration = stream.getnframes() / stream.getframerate()
        available = segment["seconds"] - 0.5
        tempo = max(1.0, duration / available)
        if tempo > 1.3:
            raise ValueError(f"Narration is too long for {segment['id']}; shorten it or increase the speech rate")
        clip = OUTPUT / f"{segment['id']}.mp4"
        subprocess.run([binary, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "24", "-i",
                        str(OUTPUT / f"{segment['id']}.png"), "-i", str(audio), "-af", f"atempo={tempo:.4f},apad",
                        "-t", str(segment["seconds"]), "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(clip)], check=True)
        clips.append(clip)
    listing = OUTPUT / "concat.txt"
    listing.write_text("\n".join(f"file '{clip.name}'" for clip in clips), encoding="utf-8")
    output = HERE / "testguard_hackathon.mp4"
    subprocess.run([binary, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c", "copy", "-movflags", "+faststart", str(output)], check=True)
    frames = imageio_ffmpeg.read_frames(str(output))
    metadata = next(frames)
    frames.close()
    if metadata["duration"] > 120:
        raise ValueError("Rendered video exceeds the submission limit")
    (OUTPUT / "verification.json").write_text(json.dumps({"duration_seconds": metadata["duration"], "size": metadata["size"],
                                                         "fps": metadata["fps"], "narration": "Azure Speech" if azure else "Windows Speech",
                                                         "evidence": "Curated suites, real local container execution"}, indent=2), encoding="utf-8")
    print(f"Verified {metadata['duration']:.2f}-second video: {output}")
    return output


def main():
    parser = argparse.ArgumentParser(description="Build the two-minute TestGuard submission video")
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--azure", action="store_true", help="Generate narration using your approved Azure Speech resource")
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    arguments = parser.parse_args()
    if arguments.prepare:
        prepare(arguments.url)
    else:
        assemble(arguments.azure)


if __name__ == "__main__":
    main()