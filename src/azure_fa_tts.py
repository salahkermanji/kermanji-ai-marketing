"""Production Persian (fa-IR) neural narration using Azure Speech.

Requires AZURE_SPEECH_KEY and AZURE_SPEECH_REGION. Deliberately fails closed:
Persian reels must not silently fall back to a non-native/untested voice.
"""
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import wave
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VOICE = "fa-IR-FaridNeural"
DEFAULT_RATE = "+0%"
DEFAULT_PITCH = "-1Hz"
LEXICON_PATH = ROOT / "content" / "fa_pronunciation.json"


def configured() -> bool:
    return bool(os.getenv("AZURE_SPEECH_KEY", "").strip() and
                os.getenv("AZURE_SPEECH_REGION", "").strip())


def _lexicon() -> dict[str, str]:
    try:
        data = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()
                if str(k).strip() and str(v).strip()}
    except FileNotFoundError:
        return {}


def prepare_text(text: str) -> str:
    """Expand technical terms/abbreviations using reviewed Persian spoken aliases."""
    value = str(text)
    for source, spoken in sorted(_lexicon().items(), key=lambda x: len(x[0]), reverse=True):
        value = re.sub(re.escape(source), lambda _: spoken, value, flags=re.IGNORECASE)
    return value


def make_ssml(text: str, voice: str | None = None) -> str:
    voice = voice or os.getenv("AZURE_SPEECH_VOICE", DEFAULT_VOICE)
    rate = os.getenv("AZURE_SPEECH_RATE", DEFAULT_RATE)
    pitch = os.getenv("AZURE_SPEECH_PITCH", DEFAULT_PITCH)
    if voice != "fa-IR-FaridNeural" and voice != "fa-IR-DilaraNeural":
        raise ValueError("Only verified fa-IR native voices are allowed")
    spoken = escape(prepare_text(text))
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        'xml:lang="fa-IR"><voice name="' + voice + '"><prosody rate="' +
        escape(rate) + '" pitch="' + escape(pitch) + '">' + spoken +
        '</prosody></voice></speak>'
    )


def _ffmpeg() -> str:
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def synth(text: str, wav: Path, sr: int = 44100) -> float:
    key = os.getenv("AZURE_SPEECH_KEY", "").strip()
    region = os.getenv("AZURE_SPEECH_REGION", "").strip()
    if not key or not region:
        raise RuntimeError("Persian narration requires AZURE_SPEECH_KEY and AZURE_SPEECH_REGION")
    endpoint = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
    body = make_ssml(text).encode("utf-8")
    req = urllib.request.Request(endpoint, data=body, method="POST", headers={
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
        "User-Agent": "KermanjiAutoCare/1.0",
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            audio = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read(500).decode("utf-8", "replace")
        raise RuntimeError(f"Azure Speech HTTP {exc.code}: {detail}") from None
    if len(audio) < 1000 or audio[:4] != b"RIFF":
        raise RuntimeError("Azure Speech returned an invalid WAV payload")
    raw = wav.with_name(wav.stem + "_azure_raw.wav")
    raw.write_bytes(audio)
    proc = subprocess.run(
        [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
         "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(wav)],
        capture_output=True, text=True,
    )
    raw.unlink(missing_ok=True)
    if proc.returncode:
        raise RuntimeError("Could not normalize Azure narration audio: " + proc.stderr[-500:])
    with wave.open(str(wav), "rb") as f:
        duration = f.getnframes() / float(f.getframerate())
    if duration <= 0.5:
        raise RuntimeError("Azure Speech narration is unexpectedly short")
    return duration
