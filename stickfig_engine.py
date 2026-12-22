"""Stick-figure explainers in the bright cartoon style: Antigravity writes the script and draws every shot in code,
the rest runs on this PC.

Pipeline (each step is cached in <out>/.work/<stem>.sf, so a stopped video carries on where it stopped):
  1. script      Antigravity: one sentence per line, a hook in the first line
  2. voice       Kokoro-82M on this PC, line by line
  3. timing      faster-whisper word times (falls back to an even spread inside each line)
  4. shots       one shot per line (long lines are split), 2 to 4 s each
  5. plan        Antigravity: the cast, what each shot shows, the thumbnail
  6. code        Antigravity: the drawing code of each shot, in batches
  7. check       headless render of 3 frames per shot: errors, blank frames, missing stick people -> one fix round,
                 then a safe fallback shot for anything still broken
  8. sound       composed underscore + cartoon SFX, ducked under the voice
  9. render      shots rendered in parallel, joined, mixed, -14 LUFS
 10. thumbnail   drawn at 1920x1080: sunburst, the host big, one prop, 2 to 4 words
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

import antigravity_backend as agy

APP = Path(__file__).resolve().parent
SF = APP / 'stickfig'
NO_WINDOW = 0x08000000 if sys.platform == 'win32' else 0

STYLES = ('stick-figure', 'funny-stick', 'stick-long')

# words of narration per length, and the longest a shot may run
BUDGETS = {
    'short_30': (70, 85), 'short_45': (105, 120), 'short_58': (135, 150),
    'long_2m': (280, 320), 'long_5m': (700, 760), 'long_8m': (1120, 1200),
}
PROPS_FOR_THUMB = ('drawPhone', 'drawLaptop', 'drawTV', 'drawReceipt', 'drawPaper', 'drawBook', 'drawBulb', 'drawCoin', 'drawMoney',
                   'drawHeart', 'drawBrain', 'drawDrop', 'drawFlame', 'drawSnowflake', 'drawBolt', 'drawMug', 'drawApple', 'drawOnion',
                   'drawPizza', 'drawBottle', 'drawPill', 'drawPlant', 'drawTree', 'drawHouse', 'drawCar', 'drawBed', 'drawGlobe',
                   'drawRocket', 'drawBattery', 'drawGerm', 'drawAtom', 'drawFlask', 'drawBigHand', 'drawBigEye', 'drawBone', 'drawLock',
                   'drawTrophy', 'drawGift', 'drawThermometer', 'drawCalendar', 'drawSpeaker', 'drawDollar')
SYNTH_SFX = ('pop', 'whoosh', 'boing', 'thud', 'clang', 'chime', 'sparkle', 'tick', 'scribble', 'riser', 'heartbeat', 'tweet')
LIB = APP / 'library'   # CC0 / public-domain sounds, licences in library/licenses.json
LIB_SFX = tuple(sorted(p.name for p in (LIB / 'sfx').iterdir() if p.is_dir())) if (LIB / 'sfx').is_dir() else ()
LIB_AMB = tuple(sorted(p.name for p in (LIB / 'ambience').iterdir() if p.is_dir())) if (LIB / 'ambience').is_dir() else ()
SFX_NAMES = tuple(sorted(set(SYNTH_SFX) | set(LIB_SFX)))


def _studio_models() -> Path:
    sep = Path.home() / '.gemini' / 'antigravity' / 'scratch' / 'yt-animation-studio'
    root = sep if (sep / 'app_server.py').is_file() else APP / 'studio'
    return root / '.models' / 'kokoro'


def _slug(s: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]+', '-', (s or 'video').strip().lower()).strip('-')[:44] or 'video'


def _check_stop(stop_event):
    if stop_event and stop_event.is_set():
        raise RuntimeError('Stopped by user.')


# ---------------- 1. script ----------------
def write_script(topic: str, target: str, wide: bool, brief: str, lang_rule: str, log) -> dict:
    lo, hi = BUDGETS.get(target, BUDGETS['short_45'])
    long = target.startswith('long')
    shape = (
        'Shape: a cold open on the strongest moment or the question, then 3 to 6 chapters, each opening on a mini question, '
        'a recurring host to follow, something new every 20 to 40 seconds, and a payoff that answers the opening question. '
        if long else
        'Shape (a viral stick-figure explainer short): line 1 is the hook: the surprising claim or question about something '
        'everyone knows, said in under 12 words. Then the common belief, a turn on "But", concrete examples with real numbers '
        'that build, one line that shows the mechanism, and a payoff line that answers the hook. '
    )
    prompt = (
        (lang_rule + '\n' if lang_rule else '')
        + f'Write the narration for a stick-figure cartoon explainer about: {topic}\n'
        + (f'Style notes: {brief}\n' if brief else '')
        + f'Length: {lo} to {hi} words in total. One idea per line, each line one short spoken sentence of 5 to 16 words. '
        + shape
        + 'Everyday, concrete and visual: every line must be something a cartoon can SHOW (a person doing something, an object, '
          'a number, a before/after). Facts must be true; hedge theories ("scientists think"). No greetings, no "like and subscribe", '
          'no em dashes, no brackets, no emojis.\n'
        + 'Output ONLY JSON: {"title":"a curiosity title under 60 characters","lines":["...","..."]'
        + (',"chapters":[{"title":"...","first_line":0}]' if long else '') + '}'
    )
    log(f'Antigravity: writing the script ({lo} to {hi} words)…')
    data = agy.run_json(prompt, timeout=300)
    lines = [re.sub(r'\s+', ' ', str(x)).strip() for x in (data.get('lines') or []) if str(x).strip()]
    lines = [re.sub(r'[\u2013\u2014]', ',', L) for L in lines]
    if len(lines) < 3:
        raise RuntimeError('Antigravity did not return a usable script.')
    return {'title': str(data.get('title') or topic)[:80], 'lines': lines, 'chapters': data.get('chapters') or []}


# ---------------- 2. voice ----------------
def make_voice(work: Path, lines: list[str], voice: str, lang: str, speed: float, log) -> list[dict]:
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro
    models = _studio_models()
    onnx, voices = models / 'kokoro-v1.0.onnx', models / 'voices-v1.0.bin'
    if not onnx.is_file():
        raise RuntimeError('The Kokoro voice model is missing. Run setup\\install.ps1 (see INSTALL.md).')
    log(f'Making the voiceover on this PC (Kokoro-82M · {voice})…')
    k = Kokoro(str(onnx), str(voices))
    out, meta, t, sr = [], [], 0.0, 24000
    for i, line in enumerate(lines):
        samples, sr = k.create(line, voice=voice, speed=speed, lang='it' if lang == 'it' else 'en-us')
        a = np.abs(samples); idx = np.where(a > .01)[0]
        if len(idx):
            samples = samples[max(0, idx[0] - int(.02 * sr)): idx[-1] + int(.05 * sr)]
        meta.append({'i': i, 'text': line, 'start': round(t, 3), 'end': round(t + len(samples) / sr, 3)})
        out.append(samples)
        gap = .12 + (.12 if i == 0 or line.rstrip().endswith(('?', '!')) else 0)
        out.append(np.zeros(int(gap * sr), dtype=samples.dtype)); t += len(samples) / sr + gap
    (work / 'audio').mkdir(exist_ok=True)
    sf.write(str(work / 'audio' / 'vo.wav'), np.concatenate(out), sr)
    return meta


# ---------------- 3. word timing ----------------
def word_times(work: Path, meta: list[dict], lang: str, log) -> list[dict]:
    """Word start/end for captions: faster-whisper, matched line by line; an even spread when it can't match."""
    asr = []
    try:
        import soundfile as sf
        from faster_whisper import WhisperModel
        log('Timing every word…')
        a, sr = sf.read(str(work / 'audio' / 'vo.wav'), dtype='float32')
        if sr != 16000:
            import numpy as np
            n = int(len(a) * 16000 / sr); a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype('float32')
        model = WhisperModel('base.en' if lang == 'en' else 'base', device='cpu', compute_type='int8')
        segs, _ = model.transcribe(a, word_timestamps=True, language=lang)
        for s in segs:
            for w in (s.words or []):
                asr.append((w.start, w.end))
    except Exception as e:  # noqa: BLE001
        log(f'Word timing fell back to an even spread ({e}).')
    words = []
    for L in meta:
        toks = L['text'].split()
        inside = [w for w in asr if L['start'] - .05 <= (w[0] + w[1]) / 2 <= L['end'] + .05]
        if len(inside) == len(toks):
            for tok, (s, e) in zip(toks, inside):
                words.append({'w': tok, 's': round(s, 3), 'e': round(e, 3), 'line': L['i']})
        else:   # spread the words over the line by their length
            total = sum(len(x) + 2 for x in toks); pos = L['start']; span = L['end'] - L['start']
            for tok in toks:
                d = span * (len(tok) + 2) / total
                words.append({'w': tok, 's': round(pos, 3), 'e': round(pos + d, 3), 'line': L['i']}); pos += d
    return words


# ---------------- 4. shots ----------------
def cut_shots(meta: list[dict], words: list[dict], end: float, max_len: float) -> list[dict]:
    shots = []
    for L in meta:
        ws = [w for w in words if w['line'] == L['i']]
        parts = max(1, round((L['end'] - L['start']) / max_len + .25))
        chunks = [ws]
        if parts > 1 and len(ws) >= parts * 2:   # split at the word nearest each cut point
            chunks, rest = [], ws
            for k in range(parts - 1):
                target = L['start'] + (L['end'] - L['start']) * (k + 1) / parts
                j = min(range(1, len(rest)), key=lambda q: abs(rest[q]['s'] - target))
                chunks.append(rest[:j]); rest = rest[j:]
            chunks.append(rest)
        for ci, ch in enumerate(chunks):
            if not ch:
                continue
            shots.append({'line': L['i'], 'text': ' '.join(w['w'] for w in ch), 'start': ch[0]['s'],
                          'words': [[w['w'], w['s'], w['e']] for w in ch], 'tr': 'whip' if ci == len(chunks) - 1 else 'cut'})
    # make them contiguous: each shot starts a hair before its first word and runs to the next one
    for i, s in enumerate(shots):
        s['start'] = 0.0 if i == 0 else round(max(shots[i - 1]['start'] + .5, s['start'] - .06), 3)
    for i, s in enumerate(shots):
        s['end'] = round(shots[i + 1]['start'], 3) if i + 1 < len(shots) else round(end, 3)
        s['id'] = i
        s['words'] = [[w, round(a - s['start'], 2), round(b - s['start'], 2)] for w, a, b in s['words']]
    if shots:
        shots[-1]['tr'] = 'cut'
    return shots


# ---------------- 5. plan ----------------
def plan_shots(topic: str, script: dict, shots: list[dict], wide: bool, brief: str, lang_rule: str, log) -> dict:
    listing = '\n'.join(f'{s["id"]}. ({s["end"] - s["start"]:.1f} s) "{s["text"]}"' for s in shots)
    prompt = (
        (lang_rule + '\n' if lang_rule else '')
        + f'You are the director of a viral stick-figure cartoon explainer ({"16:9 YouTube video" if wide else "9:16 Short / Reel"}) '
        f'about: {topic}. Title: {script["title"]}.\n' + (f'Style notes: {brief}\n' if brief else '')
        + 'The look: bright pastel cartoon sets (a shop, a kitchen, a bedroom, an office, a lab, outdoors, close-ups on a table, '
          'magnifier zooms, diagrams), stick people with big round white heads, coloured shirts and expressive faces, labels that '
          'pop in naming things, ticking counters, before/after comparisons, crowds for statistics. Every shot shows exactly what '
          'its line says, literally and with a little comedy. One recurring HOST appears in most shots.\n'
        + f'Shots (one per line of narration):\n{listing}\n\n'
        + 'Output ONLY JSON:\n'
          '{"cast":{"HOST":{"cols":"green","hair":"tuft"},"OTHER_NAME":{"cols":"purple","hair":"grey","glasses":"round"}},\n'
          ' "shots":[{"id":0,"set":"shop|kitchen|room|bedroom|office|lab|outdoor|night|space|blueprint|table|plain|sunburst",'
          '"show":"what we see and what moves, in 1 or 2 sentences: who (cast names), doing what, which props, which labels pop in",'
          '"amb":"a background sound for this shot or none: ' + (' '.join(LIB_AMB) or 'none') + '"}],\n'
          ' "thumb":{"words":"2-4 WORDS","tag":"1-2 WORDS","eyes":"wide|happy|squint|smug|normal","mouth":"o|grin|teeth|frown|smirk",'
          f'"prop":"one of: {", ".join(PROPS_FOR_THUMB)}","colors":["#fff6c9","#ffc94a","#f5902e"]}}}}\n'
          'Cast: 1 to 4 people; cols one of red blue yellow green navy purple orange teal pink grey white black brown; '
          'optional hair (tuft short long bun curly afro grey bald), hairCol, glasses (round big sun), beard, '
          'hat (cap hardhat beanie crown chef), hatCol, coat (lab coat), tie. Names in CAPITALS.'
    )
    log('Antigravity: planning every shot…')
    plan = agy.run_json(prompt, timeout=300)
    if not isinstance(plan, dict) or not isinstance(plan.get('shots'), list):
        raise RuntimeError('Antigravity did not return a shot plan.')
    return plan


def cast_js(cast: dict) -> str:
    out = []
    allowed = {'cols', 'hair', 'hairCol', 'glasses', 'beard', 'hat', 'hatCol', 'coat', 'tie'}
    cast = cast if isinstance(cast, dict) and cast else {}
    cast.setdefault('HOST', {'cols': 'green', 'hair': 'tuft'})
    for name, look in list(cast.items())[:6]:
        if not re.fullmatch(r'[A-Z][A-Z0-9_]{1,15}', str(name)) or not isinstance(look, dict):
            continue
        look = {k: v for k, v in look.items() if k in allowed and isinstance(v, (str, bool))}
        col = str(look.pop('cols', 'green'))
        out.append(f'const {name} = Object.assign({json.dumps(look)}, {{ cols: PAL[{json.dumps(col)}] || PAL.green }});')
    # names the examples use, so the model may reuse them
    for extra, look in (('SCIENTIST', {'cols': 'white', 'coat': True, 'glasses': 'round', 'hair': 'short'}),
                        ('GRANDPA', {'cols': 'purple', 'hair': 'grey', 'glasses': 'round'})):
        if extra not in cast:
            col = look.pop('cols')
            out.append(f'const {extra} = Object.assign({json.dumps(look)}, {{ cols: PAL.{col} }});')
    return '\n'.join(out) + '\n'


# ---------------- 6. code ----------------
CODE_RULES = (
    'Write the drawing code for the shots below, in the style of the examples: bright, busy, funny, readable on a phone. '
    'Rules: draw a background first, then at least one stick person (big, reacting with their face), then props and labels; '
    'something new must pop in or move at least every half second; show literally what the words say; time pop-ins to the '
    'word times given (seconds from the shot start); use the cast constants by name; never draw the narration as text '
    '(captions are added automatically), only short labels of 1 to 3 words. Call sfx() 1 to 3 times at the top of each body.\n'
    'Output format, nothing else (no markdown fences):\n### SHOT <id>\n<the body of (ctx, lt, t, D) => { ... }>\n### SHOT <id>\n...'
)


def _parse_bodies(raw: str) -> dict[int, str]:
    raw = re.sub(r'```[a-zA-Z]*', '', raw or '')
    parts = re.split(r'^\s*#{2,}\s*SHOT\s+(\d+)\s*$', raw, flags=re.M)
    out = {}
    for k in range(1, len(parts) - 1, 2):
        body = parts[k + 1].strip()
        if body:
            out[int(parts[k])] = body
    return out


def _shot_spec(s: dict, plan_by_id: dict, total: int) -> str:
    p = plan_by_id.get(s['id'], {})
    words = ' '.join(f'{w}@{a:.1f}' for w, a, _ in s['words'])
    return (f'SHOT {s["id"]} of {total}, D = {s["end"] - s["start"]:.2f} s, set: {p.get("set", "plain")}\n'
            f'  narration: "{s["text"]}"\n  word times: {words}\n  show: {p.get("show", "")}')


def write_code(shots: list[dict], plan: dict, cast: str, wide: bool, log, batch: int, fix: dict | None = None) -> dict[int, str]:
    api = (SF / 'API.md').read_text(encoding='utf-8')
    examples = (SF / 'examples.js').read_text(encoding='utf-8')
    plan_by_id = {int(p.get('id', -1)): p for p in plan.get('shots', []) if isinstance(p, dict)}
    fmt = 'WIDE 16:9 video, frame 1920 x 1080' if wide else '9:16 reel, frame 1080 x 1920'
    todo = shots if not fix else [s for s in shots if s['id'] in fix]
    groups = [todo[i:i + batch] for i in range(0, len(todo), batch)]

    def one(group):
        specs = '\n\n'.join(_shot_spec(s, plan_by_id, len(shots)) for s in group)
        if fix:
            specs += '\n\nThese shots were written before but FAILED the check. Problems and the old code:\n' + '\n'.join(
                f'SHOT {s["id"]}: {fix[s["id"]][0]}\n{fix[s["id"]][1][:2500]}' for s in group)
        prompt = (f'{api}\n\n# Examples (a reel)\n{examples}\n\n# Cast constants already defined\n{cast}\n'
                  f'# This video: {fmt}\n{CODE_RULES}\n\n# Shots\n{specs}\n')
        return _parse_bodies(agy.run_text(prompt, timeout=420))

    out: dict[int, str] = {}
    log(f'Antigravity: drawing {len(todo)} shots…' if not fix else f'Antigravity: fixing {len(todo)} shots…')
    with ThreadPoolExecutor(max_workers=3) as pool:
        for res in pool.map(one, groups):
            out.update(res)
    return out


def fallback_body(s: dict, wide: bool) -> str:
    """A safe shot when Antigravity's code still fails: the host reacting, the key word on a label."""
    words = [re.sub(r'[^\w%$-]', '', w) for w in s['text'].split()]
    key = max(words, key=len) if words else '?'
    key = key.lower()[:16]
    cols = [('#fde9c9', '#f6cfa0'), ('#e3eefa', '#c9dbf2'), ('#dff2e6', '#bfe3cb'), ('#e6dcf5', '#cdbde9')][s['id'] % 4]
    return (f"sfx('pop', .3);\nconst cam = pushCam(t, lt, {{}});\napplyCam(ctx, cam, .3); bgPlain(ctx, '{cols[0]}', '{cols[1]}');\n"
            f"applyCam(ctx, cam, 1);\n"
            f"drawStick(ctx, C(HOST, {{ x: CX - (WIDE ? 300 : 160), y: FEET, s: WIDE ? 500 : 660, "
            f"face: {{ eyes: lt > .8 ? 'wide' : 'normal', mouth: lt > .8 ? 'o' : 'smile', blink: blinkAt(t) }}, arms: POSE.point.arms }}));\n"
            f"label(ctx, {json.dumps(key)}, CX + (WIDE ? 250 : 170), WIDE ? 380 : 640, {{ pop: popIn(lt, .3), size: 58 }});\n"
            f"if (lt > .8) exclaim(ctx, CX + (WIDE ? 250 : 170), WIDE ? 600 : 860, .8, popIn(lt, .8));\n")


# ---------------- page files ----------------
def write_page(work: Path, shots: list[dict], bodies: dict[int, str], cast: str, words: list[dict], wide: bool):
    web = work / 'web'
    if web.exists():
        for f in ('lib.js', 'chars.js', 'props.js', 'main.js', 'runtime.js', 'thumb.html'):
            shutil.copy2(SF / 'web' / f, web / f)
    else:
        shutil.copytree(SF / 'web', web)
    shots_dir = web / 'shots'
    shutil.rmtree(shots_dir, ignore_errors=True); shots_dir.mkdir()
    (web / 'format.js').write_text(f'window.FMT = {{ w: {1920 if wide else 1080}, h: {1080 if wide else 1920} }};\n', encoding='utf-8')
    (web / 'cast.js').write_text(cast, encoding='utf-8')
    (web / 'words.js').write_text('const WORDS=' + json.dumps([{'w': w['w'], 's': w['s'], 'e': w['e'], 'line': w['line']} for w in words]) + ';', encoding='utf-8')
    tags = []
    for s in shots:
        body = bodies.get(s['id']) or fallback_body(s, wide)
        (shots_dir / f'{s["id"]:03d}.js').write_text(
            f'_shot({s["id"]}, {s["start"]}, {s["end"]}, {json.dumps(s["tr"])}, (ctx, lt, t, D) => {{\n{body}\n}});\n', encoding='utf-8')
        tags.append(f'<script src="shots/{s["id"]:03d}.js"></script>')
    (web / 'index.html').write_text(
        '<!doctype html><html><head><meta charset="utf-8"><style>@font-face{font-family:Poppins;font-weight:700;src:url(fonts/Poppins-Bold.ttf)}'
        '@font-face{font-family:Lora;font-weight:400 700;src:url(fonts/Lora-Variable.ttf)}body{margin:0;background:#000}</style></head><body>'
        '<canvas id="c"></canvas>\n<script src="format.js"></script><script src="lib.js"></script><script src="chars.js"></script>'
        '<script src="props.js"></script><script src="words.js"></script><script src="runtime.js"></script><script src="cast.js"></script>\n'
        + '\n'.join(tags) + '\n<script src="main.js"></script></body></html>', encoding='utf-8')


def run_py(args, cwd, log=None, stop_event=None):
    p = subprocess.Popen([sys.executable, *map(str, args)], cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding='utf-8', errors='replace', creationflags=NO_WINDOW)
    lines = []
    for line in p.stdout:
        lines.append(line.rstrip())
        if stop_event and stop_event.is_set():
            p.kill(); raise RuntimeError('Stopped by user.')
    p.wait()
    return p.returncode, lines


def probe(work: Path, n: int) -> dict:
    rc, out = run_py([SF / 'probe.py', work, n], work)
    if rc != 0:
        raise RuntimeError('The shot check could not run: ' + ' '.join(out[-5:])[:300])
    return json.loads((work / 'probe.json').read_text(encoding='utf-8'))


def problems(pr: dict, shots: list[dict]) -> dict[int, str]:
    bad: dict[int, str] = {}
    for fname, ln, msg in pr.get('script_errors', []):
        m = re.match(r'(\d{3})\.js', fname or '')
        if m:
            bad[int(m.group(1))] = f'it does not load: {msg} (line {max(0, (ln or 2) - 1)} of the body)'
    for i in pr.get('missing', []):
        bad.setdefault(int(i), 'it does not load (a syntax error).')
    for i, msg in pr.get('errors', {}).items():
        bad.setdefault(int(i), f'it throws while drawing: {msg}')
    for i in pr.get('blank', []):
        bad.setdefault(int(i), 'the frame is blank: draw a background, a stick person and props.')
    nostick = [i for i in pr.get('nostick', []) if i not in bad]
    if len(nostick) > max(1, len(shots) // 4):   # too many shots without a person: send the worst back
        for i in nostick:
            bad[int(i)] = 'there is no stick person in it: add the HOST or a cast member reacting, big and close.'
    return bad


# ---------------- 9. render ----------------
def render(work: Path, n: int, log, stop_event, workers: int = 4):
    seg = work / 'seg'; shutil.rmtree(seg, ignore_errors=True); seg.mkdir()
    groups = [[i for i in range(w, n, workers)] for w in range(workers)]
    groups = [g for g in groups if g]
    log(f'Rendering {n} shots with {len(groups)} workers…')
    procs = [subprocess.Popen([sys.executable, str(SF / 'render.py'), str(work), 'segments', ','.join(map(str, g))], cwd=str(work),
                              stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, creationflags=NO_WINDOW) for g in groups]
    import time
    while any(p.poll() is None for p in procs):
        if stop_event and stop_event.is_set():
            for p in procs: p.kill()
            raise RuntimeError('Stopped by user.')
        done = len(list(seg.glob('shot_???.mp4')))
        log(f'Rendering: {done} of {n} shots done…')
        time.sleep(4)
    files = sorted(seg.glob('shot_???.mp4'))
    if len(files) != n:
        raise RuntimeError(f'{n - len(files)} shots failed to render.')
    (seg / 'list.txt').write_text(''.join(f"file '{f.as_posix()}'\n" for f in files), encoding='utf-8')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(seg / 'list.txt'), '-c', 'copy',
                    str(work / 'silent.mp4')], check=True, creationflags=NO_WINDOW)


# ---------------- 10. thumbnail ----------------
def thumb_js(plan: dict, fallback_words: str) -> str:
    th = plan.get('thumb') if isinstance(plan.get('thumb'), dict) else {}
    words = re.sub(r'[\u2013\u2014]', ' ', str(th.get('words') or fallback_words)).upper()[:22]
    tag = str(th.get('tag') or '').upper()[:14]
    eyes = th.get('eyes') if th.get('eyes') in ('wide', 'happy', 'squint', 'smug', 'normal') else 'wide'
    mouth = th.get('mouth') if th.get('mouth') in ('o', 'grin', 'teeth', 'frown', 'smirk', 'smile') else 'o'
    prop = th.get('prop') if th.get('prop') in PROPS_FOR_THUMB else None
    cols = [c for c in (th.get('colors') or []) if isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c)][:3]
    cols = cols if len(cols) == 3 else ['#fff6c9', '#ffc94a', '#f5902e']
    # split the words over two lines when long
    w = words.split(); l1, l2 = (' '.join(w[:(len(w) + 1) // 2]), ' '.join(w[(len(w) + 1) // 2:])) if len(words) > 11 else (words, '')
    return (
        "const ctx = document.getElementById('c').getContext('2d'); document.getElementById('c').width = 1920; document.getElementById('c').height = 1080;\n"
        f"(async () => {{ await document.fonts.load('700 40px Poppins');\n"
        f"sunburst(ctx, 900, 480, {json.dumps(cols[0])}, {json.dumps(cols[1])}, {json.dumps(cols[2])}, 0);\n"
        + (f"try {{ {prop}(ctx, 930, 900, 1.9); }} catch (e) {{ questionMark(ctx, 930, 600, 2.5, 1); }}\n" if prop else "questionMark(ctx, 930, 600, 2.6, 1);\n")
        + f"drawStick(ctx, C(HOST, {{ x: 380, y: 1560, s: 1400, shadow: false, arms: POSE.handsUp.arms, face: {{ eyes: {json.dumps(eyes)}, mouth: {json.dumps(mouth)}, browUp: 1 }} }}));\n"
        f"bigText(ctx, {json.dumps(l1)}, 1450, {300 if l2 else 360}, {120 if len(l1) < 10 else 96});\n"
        + (f"bigText(ctx, {json.dumps(l2)}, 1450, 450, {120 if len(l2) < 10 else 96});\n" if l2 else '')
        + (f"tagBox(ctx, {json.dumps(tag)}, 1450, {640 if l2 else 560}, {{ size: 96 }});\n" if tag else '')
        + "window.THUMB_DONE = true; })();\n"
    )


# ---------------- the whole video ----------------
def make_video(topic: str, out_dir: Path, *, skill: str = 'stick-figure', target: str = 'short_45', voice: str = 'am_michael',
               lang: str = 'en', lang_rule: str = '', brief: str = '', out_mp4: Path | None = None, out_thumb: Path | None = None,
               log_fn: Callable[[str], None] | None = None, stop_event: threading.Event | None = None,
               narration: bool = True) -> dict[str, Any]:
    import soundfile as sf  # noqa: F401  (fail early if missing)
    sys.path.insert(0, str(SF))
    import sound
    log = log_fn or (lambda _m: None)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    wide = skill == 'stick-long' or target.startswith('long')
    if wide and not target.startswith('long'):
        target = 'long_5m'
    stem = f'{_slug(topic[:42])}.{lang}.{skill}' if lang != 'en' else f'{_slug(topic[:42])}.{skill}'
    work = out_dir / '.work' / (stem + '.sf'); work.mkdir(parents=True, exist_ok=True)
    jf = lambda name: work / name  # noqa: E731

    def cached(name, make):
        p = jf(name)
        if p.is_file():
            return json.loads(p.read_text(encoding='utf-8'))
        v = make(); p.write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding='utf-8'); return v

    script = cached('script.json', lambda: write_script(topic, target, wide, brief, lang_rule, log))
    _check_stop(stop_event)
    meta = cached('lines.json', lambda: make_voice(work, script['lines'], voice, lang, 1.0 if wide else 1.1, log))
    import soundfile as sfi
    info = sfi.info(str(work / 'audio' / 'vo.wav')); vo_end = info.frames / info.samplerate
    words = cached('words.json', lambda: word_times(work, meta, lang, log))
    shots = cached('shots.json', lambda: cut_shots(meta, words, vo_end + .6, 5.5 if wide else 4.0))
    _check_stop(stop_event)
    plan = cached('plan.json', lambda: plan_shots(topic, script, shots, wide, brief, lang_rule, log))
    cast = cast_js(plan.get('cast'))
    _check_stop(stop_event)
    batch = 8 if wide else 4
    bodies = {int(k): v for k, v in cached('code.json', lambda: {str(k): v for k, v in write_code(shots, plan, cast, wide, log, batch).items()}).items()}
    write_page(work, shots, bodies, cast, words, wide)

    log('Checking every shot…')
    pr = probe(work, len(shots)); bad = problems(pr, shots)
    if bad and not jf('fixed.flag').is_file():
        _check_stop(stop_event)
        fixed = write_code(shots, plan, cast, wide, log, batch, fix={i: (why, bodies.get(i, '')) for i, why in bad.items()})
        bodies.update(fixed)
        jf('code.json').write_text(json.dumps({str(k): v for k, v in bodies.items()}, indent=1, ensure_ascii=False), encoding='utf-8')
        jf('fixed.flag').write_text('1', encoding='utf-8')
        write_page(work, shots, bodies, cast, words, wide)
        pr = probe(work, len(shots)); bad = problems(pr, shots)
    hard = {i: why for i, why in bad.items() if 'stick person' not in why}
    if hard:
        log(f'{len(hard)} shot(s) still failed the check: using a simple fallback for them.')
        for i in hard:
            bodies.pop(i, None)
        write_page(work, shots, bodies, cast, words, wide)
        pr = probe(work, len(shots))
    log(f'Shots ready: {len(shots)} ({len(shots) - len(pr.get("nostick", []))} with stick people).')

    # sound
    cues = []
    starts = {s['id']: s['start'] for s in shots}
    for sid, name, at in pr.get('cues', []):
        if name in SFX_NAMES and sid in starts:
            cues.append((starts[sid] + float(at), name))
    whips = [s['end'] for s in shots if s['tr'] == 'whip']
    amb, plan_by_id = [], {int(p.get('id', -1)): p for p in plan.get('shots', []) if isinstance(p, dict) and str(p.get('id', '')).lstrip('-').isdigit()}
    for s_ in shots:   # join neighbouring shots with the same background sound into one bed
        name = str(plan_by_id.get(s_['id'], {}).get('amb') or '').strip().lower()
        name = name if name in LIB_AMB else ''
        if amb and amb[-1][2] == name and abs(amb[-1][1] - s_['start']) < .01:
            amb[-1][1] = s_['end']
        else:
            amb.append([s_['start'], s_['end'], name])
    amb = [tuple(x) for x in amb if x[2]]
    log('Mixing the composed music, CC0 sound effects and ambience…')
    mood = 'bright' if skill == 'funny-stick' else 'curious'
    sound.build_mix(work / 'audio' / 'vo.wav', work / 'audio' / 'mix.wav', whips, cues, mood, voice=narration, ambience=amb)
    _check_stop(stop_event)

    render(work, len(shots), log, stop_event)
    final_mp4 = Path(out_mp4) if out_mp4 else out_dir / f'{stem}.mp4'
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(work / 'silent.mp4'), '-i', str(work / 'audio' / 'mix.wav'),
                    '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'alimiter=limit=0.8:attack=2:release=60,loudnorm=I=-14:TP=-1.5:LRA=9',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', '-movflags', '+faststart', str(final_mp4)],
                   check=True, creationflags=NO_WINDOW)

    # storyboard sheet from the check stills
    sheet = final_mp4.with_suffix('.sheet.jpg')
    stills = sorted((work / 'stills').glob('shot_*.jpg'))
    if stills:
        cols = 6 if not wide else 4
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '1', '-i', str(work / 'stills' / 'shot_%03d.jpg'),
                        '-vf', f'scale={240 if not wide else 480}:-1,tile={cols}x{(len(stills) + cols - 1) // cols}', '-frames:v', '1', str(sheet)],
                       creationflags=NO_WINDOW)

    log('Drawing the thumbnail…')
    thumb_dest = Path(out_thumb) if out_thumb else final_mp4.with_suffix('.thumb.jpg')
    (work / 'web' / 'thumb.js').write_text(thumb_js(plan, script['title']), encoding='utf-8')
    rc, _ = run_py([SF / 'render.py', work, 'thumb'], work)
    if rc == 0 and (work / 'thumb.jpg').is_file():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(work / 'thumb.jpg'), '-vf', 'scale=1280:720', '-q:v', '2', str(thumb_dest)],
                       creationflags=NO_WINDOW)

    if wide and script.get('chapters'):   # chapter list for the YouTube description
        rows = []
        for ch in script['chapters']:
            try:
                st = meta[int(ch.get('first_line', 0))]['start']
            except (ValueError, IndexError, TypeError):
                continue
            rows.append(f'{int(st // 60)}:{int(st % 60):02d} {str(ch.get("title", "")).strip()}')
        if rows:
            rows[0] = '0:00 ' + rows[0].split(' ', 1)[1]
            final_mp4.with_suffix('.chapters.txt').write_text('\n'.join(rows) + '\n', encoding='utf-8')

    final_mp4.with_suffix('.json').write_text(json.dumps({
        'skill': skill, 'prompt': topic, 'title': script['title'], 'ratio': '16:9' if wide else '9:16', 'target': target,
        'voice': voice if narration else 'none (music and words)', 'lang': lang, 'engine': 'stick-figure', 'shots': len(shots),
        'script': script['lines'],
    }, indent=2, ensure_ascii=False), encoding='utf-8')
    if os.environ.get('REELCRAFT_KEEP_WORK') != '1':
        shutil.rmtree(work, ignore_errors=True)
    log('Done! Video and thumbnail ready.')
    return {
        'video': final_mp4.name, 'sheet': sheet.name if sheet.is_file() else None,
        'thumb': thumb_dest.name if thumb_dest.is_file() else None, 'video_path': str(final_mp4),
        'thumb_path': str(thumb_dest) if thumb_dest.is_file() else None,
    }
