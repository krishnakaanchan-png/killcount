"""Azure Speech neural TTS via the REST API.

No SDK dependency - the REST endpoint takes SSML and returns audio, which is all
we need. Credentials come from .env (AZURE_SPEECH_KEY, AZURE_SPEECH_REGION) and
are never written into the repo or the traces.
"""
from __future__ import annotations

import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VOICE = os.environ.get("AZURE_SPEECH_VOICE", "en-IN-RehaanNeural")
FORMAT = "riff-24khz-16bit-mono-pcm"


def _load_env() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()


def _creds() -> tuple[str, str]:
    key = os.environ.get("AZURE_SPEECH_KEY", "").strip()
    region = os.environ.get("AZURE_SPEECH_REGION", "").strip()
    if not key or not region:
        raise SystemExit(
            "Azure Speech is not configured. Set these in your untracked .env:\n"
            "  AZURE_SPEECH_KEY=<your key>\n"
            "  AZURE_SPEECH_REGION=<e.g. centralindia, eastus>"
        )
    if not re.fullmatch(r"[a-z0-9-]+", region):
        raise ValueError("Azure Speech region must be a region name, not a URL")
    return key, region


def list_voices(locale_prefix: str = "en-") -> list[dict]:
    key, region = _creds()
    req = urllib.request.Request(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/voices/list",
        headers={"Ocp-Apim-Subscription-Key": key},
    )
    import json
    with urllib.request.urlopen(req, timeout=60) as r:
        voices = json.loads(r.read())
    return [v for v in voices if v.get("Locale", "").startswith(locale_prefix)]


def build_ssml(text: str, voice: str, rate: str = "-3%", pitch: str = "0%",
               style: str | None = None, break_ms: int = 260) -> str:
    """Sentence-level breaks make a long read sound paced rather than recited."""
    sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s.strip()]
    body = f'<break time="{break_ms}ms"/>'.join(escape(s) for s in sentences)
    inner = f'<prosody rate={quoteattr(rate)} pitch={quoteattr(pitch)}>{body}</prosody>'
    if style:
        inner = f'<mstts:express-as style={quoteattr(style)} styledegree="1">{inner}</mstts:express-as>'
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="en-IN">'
        f'<voice name={quoteattr(voice)}>{inner}</voice></speak>'
    )


def _post(url: str, headers: dict, body: bytes, attempts: int = 3) -> bytes:
    """Azure streams the audio back chunked, and urllib's chunked reader trips on
    it partway through. requests iterates the stream properly; a short read is
    retried rather than written out as truncated narration."""
    import requests

    last = None
    for attempt in range(attempts):
        try:
            r = requests.post(url, headers=headers, data=body, timeout=180, stream=True)
            if r.status_code != 200:
                raise SystemExit(f"Azure TTS failed ({r.status_code}): {r.text[:400]}")
            audio = b"".join(r.iter_content(chunk_size=8192))
            if len(audio) < 2000:
                raise OSError(f"suspiciously short audio: {len(audio)} bytes")
            return audio
        except (requests.exceptions.RequestException, OSError) as exc:
            last = exc
    raise SystemExit(f"Azure TTS failed after {attempts} attempts: {last}")


def synthesize(text: str, out: Path, voice: str = DEFAULT_VOICE, rate: str = "-3%",
               style: str | None = None) -> Path:
    key, region = _creds()
    ssml = build_ssml(text, voice, rate=rate, style=style)
    req = urllib.request.Request(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        data=ssml.encode("utf-8"),
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": FORMAT,
            "User-Agent": "TestGuard",
        },
    )
    audio = _post(req.full_url, dict(req.headers), ssml.encode("utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(audio)
    return out


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "voices":
        for v in sorted(list_voices("en-IN"), key=lambda v: v["ShortName"]):
            styles = ",".join(v.get("StyleList") or []) or "-"
            print(f'  {v["ShortName"]:<34} {v["Gender"]:<7} styles: {styles}')
    else:
        synthesize("Testing the killcount narration voice.", Path("/tmp/azure_probe.wav"))
        print("wrote /tmp/azure_probe.wav")
