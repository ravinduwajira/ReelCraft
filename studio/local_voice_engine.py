#!/usr/bin/env python3
"""
100% Local Offline Neural Voiceover Engine (Kokoro-82M ONNX) + Zero-Key MCP Neural Fallback.
- Runs completely offline on CPU via `kokoro-onnx` + `onnxruntime` (zero API keys, zero browser).
- Automatically chunks 8-15 minute long-form documentary scripts into clean sentence groups,
  stitches them with natural breath pauses, and normalizes to 48kHz mono PCM WAV.
"""

from __future__ import annotations

import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Callable

import numpy as np

APP_ROOT = Path(__file__).resolve().parent
KOKORO_DIR = APP_ROOT / ".models" / "kokoro"
KOKORO_ONNX = KOKORO_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES_BIN = KOKORO_DIR / "voices-v1.0.bin"

KOKORO_VOICES: list[dict[str, str]] = [
    {"id": "am_michael", "name": "Michael (US Male)", "tone": "Warm, clear documentary narrator", "lang": "en-us"},
    {"id": "am_adam", "name": "Adam (US Male)", "tone": "Punchy, high-retention Shorts & finance", "lang": "en-us"},
    {"id": "am_fenrir", "name": "Fenrir (US Deep Male)", "tone": "Dramatic cinema & geopolitics", "lang": "en-us"},
    {"id": "af_heart", "name": "Heart (US Female)", "tone": "Top-rated expressive storyteller", "lang": "en-us"},
    {"id": "af_bella", "name": "Bella (US Female)", "tone": "Crisp, modern explainer & psychology", "lang": "en-us"},
    {"id": "bm_george", "name": "George (UK Male)", "tone": "Authoritative British Vox / BBC essay", "lang": "en-gb"},
    {"id": "bf_emma", "name": "Emma (UK Female)", "tone": "Polished British documentary host", "lang": "en-gb"},
    {"id": "if_sara", "name": "Sara (Italian Female)", "tone": "Natural Italian narrator", "lang": "it"},
    {"id": "im_nicola", "name": "Nicola (Italian Male)", "tone": "Natural Italian narrator", "lang": "it"},
]

MCP_NEURAL_VOICES: list[dict[str, str]] = [
    {"id": "en-US-AndrewMultilingualNeural", "name": "Andrew (MCP Male)", "tone": "Warm studio narrator"},
    {"id": "en-US-BrianMultilingualNeural", "name": "Brian (MCP Male)", "tone": "Crisp tech & finance"},
    {"id": "en-US-AvaMultilingualNeural", "name": "Ava (MCP Female)", "tone": "Natural & expressive"},
    {"id": "en-US-ChristopherNeural", "name": "Christopher (MCP Deep)", "tone": "Cinema & history essay"},
    {"id": "en-GB-RyanNeural", "name": "Ryan (MCP British)", "tone": "Editorial British tone"},
]

_KOKORO_LOCK = threading.Lock()
_KOKORO_INSTANCE: Any = None


def is_kokoro_ready() -> bool:
    return KOKORO_ONNX.is_file() and KOKORO_VOICES_BIN.is_file()


def _get_kokoro() -> Any:
    global _KOKORO_INSTANCE
    if _KOKORO_INSTANCE is None:
        from kokoro_onnx import Kokoro
        if not is_kokoro_ready():
            raise RuntimeError(f"Kokoro-82M model files missing in {KOKORO_DIR}")
        _KOKORO_INSTANCE = Kokoro(str(KOKORO_ONNX), str(KOKORO_VOICES_BIN))
    return _KOKORO_INSTANCE


def _chunk_text_for_kokoro(text: str, max_chars: int = 240) -> list[str]:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]
    chunks: list[str] = []
    buf = ""
    for s in sentences:
        if len(s) > max_chars:
            sub_parts = [p.strip() for p in re.split(r"(?<=[,;—–-])\s+", s) if p.strip()]
        else:
            sub_parts = [s]
        for p in sub_parts:
            if buf and len(buf) + len(p) + 1 > max_chars:
                chunks.append(buf)
                buf = p
            else:
                buf = f"{buf} {p}".strip() if buf else p
    if buf:
        chunks.append(buf)
    return chunks


def synthesize_kokoro_local(
    script_text: str,
    out_wav: Path,
    voice_id: str = "am_michael",
    speed: float = 1.04,
    log_fn: Callable[[str], None] | None = None,
) -> Path:
    """Synthesize studio-quality narration 100% locally on CPU via Kokoro-82M ONNX."""
    import soundfile as sf

    log = log_fn or (lambda m: print(m, flush=True))
    vmeta = next((v for v in KOKORO_VOICES if v["id"] == voice_id), KOKORO_VOICES[0])
    vid = vmeta["id"]
    lang = vmeta["lang"]
    spd = max(0.75, min(1.35, float(speed or 1.04)))

    chunks = _chunk_text_for_kokoro(script_text, max_chars=240)
    if not chunks:
        raise ValueError("Cannot synthesize empty narration script.")

    log(f"[kokoro-local] Synthesizing {len(chunks)} segment(s) offline on CPU (voice={vid}, speed={spd:.2f}x)...")

    all_samples: list[np.ndarray] = []
    sample_rate = 24000

    with _KOKORO_LOCK:
        kokoro = _get_kokoro()
        for idx, ch in enumerate(chunks):
            samples, sr = kokoro.create(ch, voice=vid, speed=spd, lang=lang)
            sample_rate = sr
            all_samples.append(np.asarray(samples, dtype=np.float32))
            if idx < len(chunks) - 1:
                all_samples.append(np.zeros(int(sr * 0.11), dtype=np.float32))

    merged = np.concatenate(all_samples)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    raw_24k = out_wav.with_suffix(".kokoro24k.wav")
    sf.write(str(raw_24k), merged, sample_rate)

    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_24k), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    raw_24k.unlink(missing_ok=True)
    dur = round(len(merged) / sample_rate, 1)
    log(f"[kokoro-local] Offline voiceover ready -> {out_wav.name} ({dur}s, 48kHz WAV)")
    return out_wav


def synthesize_mcp_neural_voice(
    script_text: str,
    out_wav: Path,
    voice_id: str = "en-US-AndrewMultilingualNeural",
    log_fn: Callable[[str], None] | None = None,
) -> Path:
    """Optional zero-key MCP Neural Voiceover synthesizer via `edge-tts` with Kokoro fallback."""
    log = log_fn or (lambda m: print(m, flush=True))
    vid = voice_id if voice_id.startswith("en-") else "en-US-AndrewMultilingualNeural"
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_txt = out_wav.with_suffix(".tmp.txt")
    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    tmp_txt.write_text(script_text, encoding="utf-8")

    try:
        log(f"[mcp-voice] Synthesizing via MCP Neural Voice ({vid})...")
        res = subprocess.run(
            [sys.executable, "-m", "edge_tts", "--voice", vid, "--file", str(tmp_txt), "--write-media", str(tmp_mp3)],
            capture_output=True, text=True, timeout=120,
        )
        if res.returncode == 0 and tmp_mp3.is_file() and tmp_mp3.stat().st_size > 1000:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_mp3), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
                check=True,
            )
            return out_wav
    except Exception:
        pass
    finally:
        tmp_txt.unlink(missing_ok=True)
        tmp_mp3.unlink(missing_ok=True)

    log("[mcp-voice] Network unavailable — seamlessly switching to 100% offline Kokoro-82M local voice!")
    return synthesize_kokoro_local(script_text, out_wav, voice_id="am_michael", speed=1.04, log_fn=log)
