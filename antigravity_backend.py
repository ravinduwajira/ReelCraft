"""ReelCraft: 100% Antigravity CLI (`agy.exe`) Headless Backend.

Uses ONLY Google Antigravity (`agy -p ... --output-format text`, NO_WINDOW, DEVNULL):
  - 100% Antigravity usage (zero Claude Code calls)
  - Zero Antigravity chat popups or console windows
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

NO_WINDOW = 0x08000000


def agy_exe() -> str | None:
    candidates = [
        shutil.which('agy'),
        Path.home() / 'AppData' / 'Local' / 'agy' / 'bin' / 'agy.exe',
        Path.home() / '.local' / 'bin' / 'agy.exe',
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    return None


def is_connected() -> bool:
    return bool(agy_exe())


def backend_status() -> dict:
    exe = agy_exe()
    return {
        'connected': bool(exe),
        'mode': 'agy_cli' if exe else 'missing',
        'binary': exe or '',
    }


# Words Antigravity uses when the account's quota is used up or requests come too fast.
QUOTA_WORDS = ('quota', 'resource_exhausted', 'resource exhausted', 'rate limit', 'rate-limit', 'ratelimit',
               'usage limit', 'limit reached', 'limit exceeded', 'too many requests', ' 429', '(429', 'exhausted')


class QuotaError(RuntimeError):
    """The signed-in Antigravity account is out of quota. resets_at: when it refills (Unix time), if known."""

    def __init__(self, message: str, resets_at: float | None = None):
        super().__init__(message)
        self.resets_at = resets_at


def is_quota_text(text: str) -> bool:
    t = ' ' + (text or '').lower()
    return any(w in t for w in QUOTA_WORDS)


def usage(timeout: int = 60) -> list[dict]:
    """`agy usage` as rows: {'family': 'Gemini Models', 'limit': 'Five Hour Limit Remaining', 'remaining': 92,
    'resets_at': 1766441842.0 or None}. Empty if agy is missing or the call fails."""
    from datetime import datetime
    exe = agy_exe()
    if not exe:
        return []
    try:
        r = subprocess.run([exe, 'usage'], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout, creationflags=NO_WINDOW)
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for line in (r.stdout or '').splitlines():
        parts = [p.strip() for p in line.split('\t') if p.strip()]
        if len(parts) < 3 or not parts[2].endswith('%'):
            continue
        try:
            remaining = float(parts[2].rstrip('%'))
        except ValueError:
            continue
        resets = None
        if len(parts) > 3:
            try:
                resets = datetime.fromisoformat(parts[3].replace('Z', '+00:00')).timestamp()
            except ValueError:
                pass
        rows.append({'family': parts[0], 'limit': parts[1], 'remaining': remaining, 'resets_at': resets})
    return rows


def quota_reset(family: str = 'Gemini') -> float | None:
    """If a quota ReelCraft uses (Gemini, Antigravity's default) is used up, when the last one of them refills."""
    rows = [r for r in usage() if family.lower() in r['family'].lower()]
    empty = [r['resets_at'] for r in rows if r['remaining'] <= 0.5 and r['resets_at']]
    return max(empty) if empty else None


def _once(cmd, cwd, env, timeout):
    if cwd:
        return subprocess.run(
            cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NO_WINDOW,
        )
    with tempfile.TemporaryDirectory(prefix='reelcraft_agy_') as tmp:
        return subprocess.run(
            cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NO_WINDOW,
        )


def run_text(prompt: str, model: str | None = None, timeout: int = 120, cwd: str | Path | None = None) -> str:
    """One headless Antigravity request. Raises QuotaError when the account's quota is used up (with the reset
    time from `agy usage`), and retries once after a short pause when Antigravity glitches."""
    import time
    exe = agy_exe()
    if not exe:
        raise RuntimeError('Antigravity CLI (agy.exe) is not installed. Run: irm https://antigravity.google/cli/install.ps1 | iex')
    cmd = [exe, '-p', prompt, '--output-format', 'text', '--disable-slash-commands']
    if model and model not in ('flash', 'pro', 'sonnet', 'opus', 'auto'):
        cmd += ['--model', model]
    env = dict(os.environ)
    env['PYTHONUTF8'] = '1'
    for attempt in (1, 2):
        r = _once(cmd, cwd, env, timeout)
        out = (r.stdout or '').strip()
        err = (r.stderr or '').strip()
        # a failed call, or a short reply that is only an error message
        failed = r.returncode != 0 or not out or (len(out) < 400 and re.match(r'\s*\[?(error|api error)', out, re.I))
        if not failed:
            return out
        detail = (err + '\n' + out).strip()
        if is_quota_text(detail):
            raise QuotaError(f'Antigravity quota used up: {detail[:200]}', quota_reset())
        if attempt == 1:
            time.sleep(20)   # a glitch: try once more
            continue
        if out and r.returncode == 0:
            return out
        raise RuntimeError(f'Antigravity CLI error: {detail[:300]}')
    return ''


def run_json(prompt: str, model: str | None = None, timeout: int = 150):
    raw = run_text(prompt, model=model, timeout=timeout)
    m = re.search(r'[\[{][\s\S]*[\]}]', raw)
    if not m:
        raise ValueError('Antigravity CLI did not return JSON: ' + raw[:260])
    return json.loads(m.group(0))
