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


def run_text(prompt: str, model: str | None = None, timeout: int = 120, cwd: str | Path | None = None) -> str:
    exe = agy_exe()
    if not exe:
        raise RuntimeError('Antigravity CLI (agy.exe) is not installed. Run: irm https://antigravity.google/cli/install.ps1 | iex')
    cmd = [exe, '-p', prompt, '--output-format', 'text', '--disable-slash-commands']
    if model and model not in ('flash', 'pro', 'sonnet', 'opus', 'auto'):
        cmd += ['--model', model]
    env = dict(os.environ)
    env['PYTHONUTF8'] = '1'
    if cwd:
        r = subprocess.run(
            cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NO_WINDOW,
        )
    else:
        with tempfile.TemporaryDirectory(prefix='reelcraft_agy_') as tmp:
            r = subprocess.run(
                cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NO_WINDOW,
            )
    if r.returncode != 0 and not (r.stdout or '').strip():
        raise RuntimeError(f'Antigravity CLI error: {(r.stderr or r.stdout or "")[:300]}')
    return (r.stdout or '').strip()


def run_json(prompt: str, model: str | None = None, timeout: int = 150):
    raw = run_text(prompt, model=model, timeout=timeout)
    m = re.search(r'[\[{][\s\S]*[\]}]', raw)
    if not m:
        raise ValueError('Antigravity CLI did not return JSON: ' + raw[:260])
    return json.loads(m.group(0))
