#!/usr/bin/env python3
"""
Zero-API Agentic Chrome Controller & MCP Neural Voiceover Engine.
1. Opens and controls real Google Chrome (`chrome.exe`) with a persistent Studio profile,
   navigates to Google AI Studio (`https://aistudio.google.com/generate-speech` for TTS
   and `https://aistudio.google.com/prompts/new_chat` for Script Writing), drives the UI
   visibly like a human operator, and captures the generated `.wav` audio — zero API keys!
2. Also provides the zero-API MCP Neural Voiceover engine (`edge-tts` — same neural backend
   used by `zen-story-studio` MCP `generate_scene_voiceover`).
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

from playwright.sync_api import sync_playwright

APP_ROOT = Path(__file__).resolve().parent
CHROME_PROFILE_DIR = APP_ROOT / ".chrome-aistudio-profile"
CDP_PORT = 9229
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"

AISTUDIO_SPEECH_URL = "https://aistudio.google.com/generate-speech"
AISTUDIO_CHAT_URL = "https://aistudio.google.com/prompts/new_chat"

AISTUDIO_VOICES: list[dict[str, str]] = [
    {"id": "Kore", "name": "Kore", "tone": "Firm & clear documentary"},
    {"id": "Puck", "name": "Puck", "tone": "Upbeat & energetic Shorts"},
    {"id": "Charon", "name": "Charon", "tone": "Deep & authoritative"},
    {"id": "Fenrir", "name": "Fenrir", "tone": "Warm & dynamic storyteller"},
    {"id": "Aoede", "name": "Aoede", "tone": "Breezy & conversational"},
    {"id": "Zephyr", "name": "Zephyr", "tone": "Bright & engaging"},
    {"id": "Orus", "name": "Orus", "tone": "Steady & grounded"},
    {"id": "Leda", "name": "Leda", "tone": "Crisp & articulate"},
]

MCP_NEURAL_VOICES: list[dict[str, str]] = [
    {"id": "en-US-AndrewMultilingualNeural", "name": "Andrew (MCP Studio Male)", "tone": "Warm documentary narrator"},
    {"id": "en-US-BrianMultilingualNeural", "name": "Brian (MCP Energetic Male)", "tone": "Crisp tech & finance"},
    {"id": "en-US-AvaMultilingualNeural", "name": "Ava (MCP Studio Female)", "tone": "Natural & expressive"},
    {"id": "en-US-ChristopherNeural", "name": "Christopher (MCP Deep Male)", "tone": "Cinema & history essay"},
    {"id": "en-GB-RyanNeural", "name": "Ryan (MCP British Male)", "tone": "Editorial BBC/Vox tone"},
]


def find_chrome_exe() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        shutil.which("chrome") or "",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return str(Path(c))
    raise RuntimeError("Google Chrome executable was not found on this machine.")


def is_cdp_ready() -> bool:
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False


def ensure_visible_chrome(start_url: str = AISTUDIO_SPEECH_URL, log_fn: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Launch real visible Google Chrome with persistent Studio profile if not already open."""
    CHROME_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    chrome_exe = find_chrome_exe()

    if not is_cdp_ready():
        if log_fn:
            log_fn(f"[chrome-agent] Launching visible Google Chrome ({Path(chrome_exe).name}) -> {start_url}")
        subprocess.Popen(
            [
                chrome_exe,
                f"--remote-debugging-port={CDP_PORT}",
                f"--user-data-dir={CHROME_PROFILE_DIR}",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=1360,900",
                start_url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(35):
            if is_cdp_ready():
                break
            time.sleep(0.25)

    if not is_cdp_ready():
        raise RuntimeError("Could not connect to Chrome DevTools port 9229. Close any stuck Studio Chrome window and retry.")

    return {"ok": True, "cdp_url": CDP_URL, "profile_dir": str(CHROME_PROFILE_DIR), "chrome_exe": chrome_exe}


def _wait_for_user_google_signin_if_needed(page: Any, log_fn: Callable[[str], None], timeout_sec: int = 240) -> None:
    """
    Never interact with or bypass Google login/verification screens.
    If redirected to accounts.google.com, wait politely for the user to sign in inside the visible Chrome window.
    """
    notified = False
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        url = (page.url or "").lower()
        if "accounts.google.com" in url or "signin" in url and "aistudio.google.com" not in url:
            if not notified:
                log_fn("[chrome-agent] Action needed once: Please sign into your Google account in the opened Chrome window...")
                notified = True
            time.sleep(2.0)
            continue
        if "aistudio.google.com" in url:
            if notified:
                log_fn("[chrome-agent] Google AI Studio session detected! Continuing automation...")
            return
        time.sleep(1.0)
    raise RuntimeError("Timed out waiting for Google AI Studio sign-in in Chrome.")


BLOB_HOOK_JS = """
(() => {
  if (window.__STUDIO_AUDIO_HOOKED) return;
  window.__STUDIO_AUDIO_HOOKED = true;
  window.__STUDIO_AUDIO_BLOBS = [];
  const origCreate = URL.createObjectURL.bind(URL);
  URL.createObjectURL = function(obj) {
    const u = origCreate(obj);
    try {
      if (obj && typeof obj.size === 'number' && obj.size > 4000) {
        const tp = String(obj.type || '').toLowerCase();
        if (tp.startsWith('audio/') || tp === '' || tp.includes('octet-stream') || tp.includes('wav')) {
          window.__STUDIO_AUDIO_BLOBS.push({ url: u, blob: obj, type: tp, size: obj.size, ts: Date.now() });
        }
      }
    } catch (e) {}
    return u;
  };
})();
"""


def _dismiss_harmless_banners(page: Any) -> None:
    """Dismiss AI Studio terms/cookie/welcome toast on aistudio.google.com if visible."""
    if "aistudio.google.com" not in (page.url or "").lower():
        return
    for label in ("Got it", "Dismiss", "Close", "Accept all", "I agree", "Continue"):
        try:
            btn = page.locator(f"button:has-text('{label}')").first
            if btn.is_visible(timeout=250):
                # Do not click 'Continue' if it's an external sign-in button
                txt = (btn.inner_text() or "").strip()
                if "sign in" in txt.lower():
                    continue
                btn.click(timeout=500)
                time.sleep(0.25)
        except Exception:
            pass


def _select_single_speaker_and_voice(page: Any, voice_name: str, log_fn: Callable[[str], None]) -> None:
    """Switch Google AI Studio Speech playground to Single-speaker mode and pick voice if present."""
    # 1. Click Single-speaker mode button/tab if visible
    for sel in (
        "button:has-text('Single-speaker')",
        "[role='tab']:has-text('Single-speaker')",
        "[role='button']:has-text('Single-speaker')",
        "mat-button-toggle:has-text('Single-speaker')",
    ):
        try:
            el = page.locator(sel).first
            if el.is_visible(timeout=400):
                el.click(timeout=1000)
                log_fn("[chrome-agent] Selected Single-speaker audio mode.")
                time.sleep(0.35)
                break
        except Exception:
            pass

    if not voice_name:
        return

    # 2. Try selecting the requested voice from AI Studio's voice dropdown
    try:
        already = page.locator(f"mat-select:has-text('{voice_name}'), button:has-text('{voice_name}')").first
        if already.is_visible(timeout=350):
            log_fn(f"[chrome-agent] Voice '{voice_name}' already active.")
            return
    except Exception:
        pass

    for trigger_sel in (
        "mat-select[aria-label*='Voice' i]",
        "[aria-label*='Voice' i][role='combobox']",
        "mat-form-field:has-text('Voice') mat-select",
        "button[aria-label*='Voice' i]",
    ):
        try:
            trig = page.locator(trigger_sel).first
            if trig.is_visible(timeout=400):
                trig.click(timeout=1000)
                time.sleep(0.4)
                opt = page.locator(f"mat-option:has-text('{voice_name}'), [role='option']:has-text('{voice_name}')").first
                if opt.is_visible(timeout=800):
                    opt.click(timeout=1000)
                    log_fn(f"[chrome-agent] Selected AI Studio voice: {voice_name}")
                    time.sleep(0.3)
                    return
                else:
                    page.keyboard.press("Escape")
        except Exception:
            pass


def _fill_speech_script_and_style(page: Any, script_text: str, style_text: str, log_fn: Callable[[str], None]) -> Any:
    """Locate the main script input (and optional style instructions input) on AI Studio Speech page."""
    # Wait up to 20s for at least one visible textarea or contenteditable box
    deadline = time.time() + 20
    visible_boxes: list[Any] = []
    while time.time() < deadline:
        candidates = page.locator("textarea, [contenteditable='true'][role='textbox']").all()
        visible_boxes = []
        for c in candidates:
            try:
                if c.is_visible():
                    box = c.bounding_box()
                    if box and box["width"] > 140 and box["height"] > 24:
                        visible_boxes.append((c, box))
            except Exception:
                pass
        if visible_boxes:
            break
        time.sleep(0.5)

    if not visible_boxes:
        raise RuntimeError("Could not find a visible script textbox on Google AI Studio Speech page.")

    style_box = None
    script_box = None

    for el, box in visible_boxes:
        ph = ((el.get_attribute("placeholder") or "") + " " + (el.get_attribute("aria-label") or "")).lower()
        if any(k in ph for k in ("style", "tone", "delivery", "system")):
            style_box = el
        elif any(k in ph for k in ("start writing", "enter text", "text to speak", "script", "prompt", "type something")):
            script_box = el

    # Fallback: largest area or bottom-most main editor is the script box
    if script_box is None:
        non_style = [(el, b) for el, b in visible_boxes if el != style_box]
        non_style.sort(key=lambda item: (item[1]["width"] * item[1]["height"], item[1]["y"]), reverse=True)
        script_box = non_style[0][0]

    if style_box is not None and style_text:
        try:
            style_box.click(timeout=1500)
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            style_box.fill(style_text)
            log_fn("[chrome-agent] Filled delivery style instructions.")
            time.sleep(0.25)
        except Exception:
            pass

    script_box.click(timeout=2000)
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    script_box.fill(script_text)
    log_fn(f"[chrome-agent] Entered narration script ({len(script_text.split())} words).")
    time.sleep(0.4)
    return script_box


def _trigger_run(page: Any, script_box: Any, log_fn: Callable[[str], None]) -> None:
    """Click Google AI Studio's Run / Generate button or send Ctrl+Enter."""
    for run_sel in (
        "ms-run-button button",
        "button[aria-label*='Run' i]",
        "button:has-text('Run')",
        "button:has-text('Generate')",
    ):
        try:
            btn = page.locator(run_sel).first
            if btn.is_visible(timeout=500) and btn.is_enabled():
                btn.click(timeout=1500)
                log_fn("[chrome-agent] Clicked Run in Google AI Studio.")
                return
        except Exception:
            pass

    script_box.focus()
    page.keyboard.press("Control+Enter")
    log_fn("[chrome-agent] Triggered Run via Ctrl+Enter in Google AI Studio.")


EXTRACT_LATEST_AUDIO_JS = """
async (prevBlobCount) => {
  // 1. Check hooked audio blobs created after Run
  const blobs = window.__STUDIO_AUDIO_BLOBS || [];
  if (blobs.length > prevBlobCount) {
    const latest = blobs[blobs.length - 1];
    const b64 = await new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onloadend = () => resolve(String(r.result || '').split(',')[1] || '');
      r.onerror = reject;
      r.readAsDataURL(latest.blob);
    });
    if (b64 && b64.length > 1000) {
      return { source: 'blob_hook', mime: latest.type || 'audio/wav', b64 };
    }
  }

  // 2. Traverse light DOM + open shadow roots for <audio src="...">
  function findAudios(root, out = []) {
    if (!root) return out;
    const list = root.querySelectorAll ? root.querySelectorAll('audio') : [];
    for (const a of list) out.push(a);
    const all = root.querySelectorAll ? root.querySelectorAll('*') : [];
    for (const el of all) {
      if (el.shadowRoot) findAudios(el.shadowRoot, out);
    }
    return out;
  }

  const audios = findAudios(document);
  for (let i = audios.length - 1; i >= 0; i--) {
    const a = audios[i];
    const src = a.currentSrc || a.src || '';
    if (!src) continue;
    if (src.startsWith('data:audio/')) {
      const parts = src.split(',');
      if (parts[1] && parts[1].length > 1000) {
        return { source: 'audio_data_uri', mime: parts[0], b64: parts[1] };
      }
    }
    if (src.startsWith('blob:') || src.startsWith('https://')) {
      try {
        const resp = await fetch(src);
        const blob = await resp.blob();
        if (blob.size > 4000) {
          const b64 = await new Promise((resolve, reject) => {
            const r = new FileReader();
            r.onloadend = () => resolve(String(r.result || '').split(',')[1] || '');
            r.onerror = reject;
            r.readAsDataURL(blob);
          });
          if (b64 && b64.length > 1000) {
            return { source: 'audio_tag_fetch', mime: blob.type || 'audio/wav', b64 };
          }
        }
      } catch (e) {}
    }
  }
  return null;
}
"""


def generate_voiceover_via_chrome_aistudio(
    script_text: str,
    out_wav: Path,
    voice_name: str = "Kore",
    style_prompt: str = "Clear, engaging, natural YouTube documentary narrator with crisp pacing",
    log_fn: Callable[[str], None] | None = None,
) -> Path:
    """
    Visibly open and drive Google Chrome to `https://aistudio.google.com/generate-speech`,
    generate speech for `script_text`, capture the output audio, and normalize to 48kHz WAV.
    """
    log = log_fn or (lambda msg: print(msg, flush=True))
    ensure_visible_chrome(start_url=AISTUDIO_SPEECH_URL, log_fn=log)

    raw_capture = out_wav.with_name(out_wav.stem + "_raw_capture.bin")
    downloaded_files: list[Path] = []

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        context = browser.contexts[0] if browser.contexts else browser.new_context(accept_downloads=True)

        # Reuse existing AI Studio Speech tab if open, otherwise create/navigate one
        page = None
        for pg in context.pages:
            if "aistudio.google.com" in (pg.url or "").lower():
                page = pg
                break
        if page is None:
            page = context.pages[0] if context.pages else context.new_page()

        page.bring_to_front()
        page.add_init_script(BLOB_HOOK_JS)

        if "generate-speech" not in (page.url or "").lower():
            log(f"[chrome-agent] Navigating Chrome to {AISTUDIO_SPEECH_URL} ...")
            page.goto(AISTUDIO_SPEECH_URL, wait_until="domcontentloaded", timeout=60000)

        _wait_for_user_google_signin_if_needed(page, log)

        if "generate-speech" not in (page.url or "").lower():
            page.goto(AISTUDIO_SPEECH_URL, wait_until="domcontentloaded", timeout=60000)

        time.sleep(1.5)
        page.evaluate(BLOB_HOOK_JS)
        _dismiss_harmless_banners(page)
        _select_single_speaker_and_voice(page, voice_name, log)

        # Listen for browser downloads AND inlineData network audio responses
        captured_inline_pcm: list[tuple[bytes, str]] = []

        def on_download(dl: Any) -> None:
            dest = out_wav.with_name(f"dl_{dl.suggested_filename or 'speech.wav'}")
            dl.save_as(str(dest))
            downloaded_files.append(dest)
            log(f"[chrome-agent] Captured Chrome audio download -> {dest.name}")

        def on_response(resp: Any) -> None:
            url = resp.url.lower()
            if "alkalimakersuite" in url or "generativelanguage" in url or "generatecontent" in url or " MakerSuiteService" in resp.url:
                try:
                    txt = resp.text()
                    # Look for base64 audio inlineData in RPC payload if present
                    m = re.search(r'"audio/(?:wav|pcm|L16|mpeg|mp3)[^"]*"\s*,\s*"([A-Za-z0-9+/=]{2000,})"', txt)
                    if not m:
                        m = re.search(r'"data"\s*:\s*"([A-Za-z0-9+/=]{8000,})"', txt)
                    if m:
                        raw_b = base64.b64decode(m.group(1))
                        if len(raw_b) > 6000:
                            captured_inline_pcm.append((raw_b, "rpc_inline"))
                except Exception:
                    pass

        page.on("download", on_download)
        page.on("response", on_response)

        prev_blob_count = int(page.evaluate("() => (window.__STUDIO_AUDIO_BLOBS || []).length"))
        # Clear existing <audio> src attributes so we only grab the freshly generated take
        page.evaluate("() => document.querySelectorAll('audio').forEach(a => a.removeAttribute('src'))")

        script_box = _fill_speech_script_and_style(page, script_text, style_prompt, log)
        _trigger_run(page, script_box, log)

        log("[chrome-agent] Waiting for Google AI Studio to synthesize voiceover in Chrome...")
        start_wait = time.time()
        saved_source: Path | None = None

        while time.time() - start_wait < 180:
            if downloaded_files and downloaded_files[-1].is_file():
                saved_source = downloaded_files[-1]
                break

            res = page.evaluate(EXTRACT_LATEST_AUDIO_JS, prev_blob_count)
            if res and res.get("b64"):
                raw_bytes = base64.b64decode(res["b64"])
                raw_capture.write_bytes(raw_bytes)
                log(f"[chrome-agent] Extracted generated audio directly from Chrome ({res['source']}, {len(raw_bytes)//1024} KB).")
                saved_source = raw_capture
                break

            # Also try clicking a newly appeared Download icon if generation finished
            if time.time() - start_wait > 5:
                for dl_sel in (
                    "button[aria-label*='Download' i]",
                    "a[download]",
                    "button:has(mat-icon:text-is('download'))",
                    "button:has(span:text-is('download'))",
                ):
                    try:
                        dl_btn = page.locator(dl_sel).last
                        if dl_btn.is_visible(timeout=150) and dl_btn.is_enabled():
                            dl_btn.click(timeout=800)
                            time.sleep(1.2)
                            if downloaded_files:
                                saved_source = downloaded_files[-1]
                                break
                    except Exception:
                        pass
                if saved_source:
                    break

            # Check if RPC inline PCM completed (when Run button is back from 'Stop')
            if captured_inline_pcm and time.time() - start_wait > 6:
                is_still_running = False
                try:
                    stop_btn = page.locator("button:has-text('Stop'), button[aria-label*='Stop' i]").first
                    is_still_running = stop_btn.is_visible(timeout=150)
                except Exception:
                    pass
                if not is_still_running:
                    pcm_bytes, _ = captured_inline_pcm[-1]
                    raw_capture.write_bytes(pcm_bytes)
                    saved_source = raw_capture
                    log(f"[chrome-agent] Captured generated audio stream ({len(pcm_bytes)//1024} KB).")
                    break

            time.sleep(1.2)

    if not saved_source or not saved_source.is_file():
        raise RuntimeError(
            "Google AI Studio did not finish returning an audio file within 180s. "
            "Check the opened Chrome window (make sure you are signed into AI Studio) and try again."
        )

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    # Normalize container (or raw 24kHz s16le PCM if headerless) to 48kHz mono WAV via FFmpeg
    head = saved_source.read_bytes()[:12]
    if head.startswith(b"RIFF") or head.startswith(b"OggS") or head.startswith(b"ID3") or head[:2] == b"\xff\xfb":
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(saved_source), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)]
    else:
        # Raw 24kHz 16-bit mono PCM fallback (standard Gemini TTS raw PCM format)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(saved_source), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)]
    subprocess.run(cmd, check=True)

    if raw_capture.is_file():
        raw_capture.unlink(missing_ok=True)
    log(f"[chrome-agent] Voiceover normalized -> {out_wav.name}")
    return out_wav


def generate_script_via_chrome_aistudio(
    topic: str,
    target_mode: str,
    niche: str,
    log_fn: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """
    Visibly open and drive Google Chrome to Google AI Studio Chat (`prompts/new_chat`),
    submit a retention-engineered script prompt, and read the JSON output from the DOM — zero API keys!
    """
    log = log_fn or (lambda msg: print(msg, flush=True))
    topic_clean = (topic or "").strip() or "How a $10B Bank Collapsed in 48 Hours"
    word_budget = (
        "95 to 125 words (~42s vertical YouTube Short)"
        if target_mode == "short"
        else "220 to 300 words (~2m YouTube explainer)"
        if target_mode == "medium"
        else "600 to 850 words (~5-6+ minute multi-act YouTube documentary with 2-minute re-hook cliffs)"
    )

    prompt_text = (
        f"Write a high-retention YouTube narration script about: {topic_clean}\n"
        f"Niche: {niche}\n"
        f"Length: {word_budget}\n"
        "Rules:\n"
        "1. Start at 0:00 with a sharp pattern-interrupt hook (no 'hey guys' or 'welcome back').\n"
        "2. Output ONLY a single valid JSON object with these exact keys:\n"
        '{"title_slug":"kebab-slug","thumb_badge":"-$10B","thumb_headline":"LOST IN 48H","guidance":"visual pacing notes","script":"full spoken narration only"}'
    )

    ensure_visible_chrome(start_url=AISTUDIO_CHAT_URL, log_fn=log)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.new_page()
        page.bring_to_front()
        page.goto(AISTUDIO_CHAT_URL, wait_until="domcontentloaded", timeout=60000)
        _wait_for_user_google_signin_if_needed(page, log)
        time.sleep(1.5)
        _dismiss_harmless_banners(page)

        box = _fill_speech_script_and_style(page, prompt_text, "", log)
        _trigger_run(page, box, log)

        deadline = time.time() + 90
        last_json: dict[str, Any] | None = None
        while time.time() < deadline:
            time.sleep(1.5)
            body_txt = page.evaluate("() => document.body.innerText || ''")
            # Search for the last JSON block containing "title_slug" and "script" that isn't our prompt placeholder
            matches = list(re.finditer(r"\{[^{}]*\"title_slug\"\s*:\s*\"([^\"]+)\"[^{}]*\"script\"\s*:\s*\"([^\"]{40,})\"[^{}]*\}", body_txt, re.S))
            for m in reversed(matches):
                if m.group(1) != "kebab-slug":
                    try:
                        cand = json.loads(m.group(0))
                        last_json = cand
                        break
                    except Exception:
                        pass
            if last_json:
                break

        try:
            page.close()
        except Exception:
            pass

    if not last_json:
        raise RuntimeError("Could not parse script JSON from Chrome AI Studio chat.")
    last_json["generator"] = "Chrome Agent -> Google AI Studio (Zero API Key)"
    return last_json


def synthesize_mcp_neural_voice(script_text: str, out_wav: Path, voice_id: str = "en-US-AndrewMultilingualNeural") -> Path:
    """
    Zero-API MCP Neural Voiceover synthesizer using `python -m edge_tts` (the neural engine
    behind `zen-story-studio` MCP `generate_scene_voiceover`), normalized to 48kHz PCM WAV,
    with automatic offline Windows System.Speech fallback if disconnected.
    """
    import sys

    vid = voice_id if voice_id.startswith("en-") else "en-US-AndrewMultilingualNeural"
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_txt = out_wav.with_suffix(".tmp.txt")
    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    tmp_txt.write_text(script_text, encoding="utf-8")

    try:
        res = subprocess.run(
            [sys.executable, "-m", "edge_tts", "--voice", vid, "--file", str(tmp_txt), "--write-media", str(tmp_mp3)],
            capture_output=True, text=True, timeout=25,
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

    # Automatic offline Windows SAPI fallback if edge_tts network endpoint is unreachable
    raw_sapi = out_wav.with_suffix(".sapi.wav")
    ps_text = script_text.replace("'", "''")
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = 1; "
        f"$s.SetOutputToWaveFile('{str(raw_sapi)}'); "
        f"$s.Speak('{ps_text}'); "
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True, capture_output=True)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_sapi), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    raw_sapi.unlink(missing_ok=True)
    return out_wav
