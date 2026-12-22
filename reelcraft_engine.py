"""ReelCraft Silent Background Video Engine.

Runs 100% silently in the background inside ReelCraft (zero popup windows, zero new chat tabs):
  - Multi-act retention scripting (supports 15s Shorts up to 8-15 min documentaries)
  - 100% local offline Kokoro-82M neural voiceover (or user's own voiceover file)
  - Word-level Faster-Whisper timestamp sync
  - Multi-style canvas animation (Silhouette Cinema, Evidence Corkboard, Stick-Figure, Branching-Line,
    Candlestick, Vox Route Maps, 2D IK Character Acting)
  - -14 LUFS SFX mastering + H.264 MP4 + Storyboard + 1280x720 Viral Thumbnail
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

import antigravity_backend as agy

APP = Path(__file__).resolve().parent
# The YouTube Animation Studio: a separate install if there is one, else the copy bundled in ./studio
_SEPARATE_STUDIO = Path.home() / '.gemini' / 'antigravity' / 'scratch' / 'yt-animation-studio'
STUDIO_ROOT = _SEPARATE_STUDIO if (_SEPARATE_STUDIO / 'app_server.py').is_file() else APP / 'studio'
PLUGIN_ROOT = Path.home() / '.gemini' / 'config' / 'plugins' / 'antigravity-animation-skill'
DIRECTOR_SCRIPTS = PLUGIN_ROOT / 'skills' / 'kinetic-story-director' / 'scripts'
MONETIZATION_SCRIPTS = PLUGIN_ROOT / 'skills' / 'youtube-monetization-director' / 'scripts'

for p in (str(STUDIO_ROOT), str(DIRECTOR_SCRIPTS), str(MONETIZATION_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

SETUP_HINT = ('ReelCraft is not fully installed on this PC: run setup\\install.ps1 (see INSTALL.md), '
              'then open ReelCraft again.')


def _tools():
    """The voice and thumbnail tools, loaded only when a narrated video is made, so the app opens without them."""
    if not (DIRECTOR_SCRIPTS / 'voice_sync.py').is_file():
        raise RuntimeError('The Antigravity animation plugin is missing. ' + SETUP_HINT)
    try:
        import local_voice_engine  # noqa: E402
        import thumbnail_studio  # noqa: E402
    except ImportError as e:
        raise RuntimeError(f'A part of ReelCraft could not load ({e}). ' + SETUP_HINT) from e
    return local_voice_engine, thumbnail_studio

NO_WINDOW = 0x08000000

# Map each ReelCraft style ID to the best Antigravity visual template, actor rig, and thumbnail theme
STYLE_PRESETS: dict[str, dict[str, str]] = {
    'stick-figure': {'template': 'character-story', 'actor': 'pip', 'theme': 'daylight-bold', 'ratio': '9:16'},
    'zach-d-films': {'template': 'spatial-3d-explainer', 'actor': 'leo', 'theme': 'tech-glow', 'ratio': '9:16'},
    'story-short': {'template': 'character-story', 'actor': 'mira', 'theme': 'mystery-gold', 'ratio': '9:16'},
    'story-long': {'template': 'character-story', 'actor': 'mira', 'theme': 'mystery-gold', 'ratio': '16:9'},
    'doc-long': {'template': 'documentary-archive', 'actor': 'aria', 'theme': 'mystery-gold', 'ratio': '16:9'},
    'doc-short': {'template': 'documentary-archive', 'actor': 'aria', 'theme': 'mystery-gold', 'ratio': '9:16'},
    'motivation-short': {'template': 'character-story', 'actor': 'pip', 'theme': 'mystery-gold', 'ratio': '9:16'},
    'motivation-long': {'template': 'character-story', 'actor': 'pip', 'theme': 'mystery-gold', 'ratio': '16:9'},
    'motivation-stickman': {'template': 'character-story', 'actor': 'pip', 'theme': 'mystery-gold', 'ratio': '9:16'},
    'explainroo': {'template': 'editorial-explainer', 'actor': 'leo', 'theme': 'tech-glow', 'ratio': '16:9'},
    'style-sampling': {'template': 'editorial-explainer', 'actor': 'aria', 'theme': 'finance-crash', 'ratio': '16:9'},
    'hyperframes': {'template': 'editorial-explainer', 'actor': 'leo', 'theme': 'tech-glow', 'ratio': '16:9'},
    'manim-composer': {'template': 'sketch-blueprint', 'actor': 'leo', 'theme': 'tech-glow', 'ratio': '16:9'},
    'remotion-create': {'template': 'editorial-explainer', 'actor': 'leo', 'theme': 'tech-glow', 'ratio': '16:9'},
    # Stick-figure long videos
    'stick-long': {'template': 'character-story', 'actor': 'pip', 'theme': 'daylight-bold', 'ratio': '16:9'},
    # Funny videos
    'funny-stick': {'template': 'character-story', 'actor': 'pip', 'theme': 'daylight-bold', 'ratio': '9:16'},
    'funny-3d': {'template': 'spatial-3d-explainer', 'actor': 'leo', 'theme': 'daylight-bold', 'ratio': '9:16'},
    'funny-pov': {'template': 'character-story', 'actor': 'mira', 'theme': 'daylight-bold', 'ratio': '9:16'},
    'funny-animals': {'template': 'character-story', 'actor': 'mira', 'theme': 'daylight-bold', 'ratio': '9:16'},
}

# What each style's script must be, so a comedy skit is not written like an explainer.
_COMEDY = ('This is a COMEDY SKIT, not an explainer or a lesson. Open on the situation already happening in the first '
           'second (no intro, no greeting), one clear premise, escalate in threes, a short silent beat, then land the '
           'punchline in the last line. If possible, end so it loops back into the start. Short, punchy spoken lines. '
           'Playful, never mean: no real people, brands or franchise characters.')
STYLE_BRIEFS: dict[str, str] = {
    'funny-stick': _COMEDY + ' Physical stick-figure comedy: a normal situation and a fail that gets worse and worse.',
    'funny-3d': _COMEDY + ' An absurd "what if" played completely straight, then a chain reaction of slapstick and a twist ending. Nobody really hurt.',
    'funny-pov': _COMEDY + ' A relatable "POV:" / "me when..." moment everyone has lived (school, work, family, money). First line states the POV.',
    'funny-animals': _COMEDY + ' Talking animals with big human opinions (a dramatic cat, a clueless dog, a sarcastic crow), told as their snappy dialogue.',
    'stick-long': ('A long stick-figure YouTube explainer told in chapters by a friendly host: a cold open on the most '
                   'surprising fact, then chapters that each pose a question and answer it with concrete examples, '
                   'light humour, and a strong ending. Check facts; never invent numbers.'),
}


def _slug(s: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]+', '-', (s or 'video').strip().lower()).strip('-')[:44] or 'video'


def _infer_ratio(skill: str, prompt: str) -> str:
    low = (prompt or '').lower()
    if '9:16' in low or 'vertical' in low or 'shorts' in low or 'reels' in low or 'tiktok' in low:
        return '9:16'
    if '16:9' in low or 'landscape' in low or 'long documentary' in low or 'long motivation' in low or 'short film' in low:
        return '16:9'
    return STYLE_PRESETS.get(skill, {}).get('ratio', '9:16')


TARGET_MODES = ('short_30', 'short_45', 'short_58', 'long_2m', 'long_5m', 'long_8m')

NO_NARRATION_BRIEF = ('THERE IS NO NARRATOR: this video is music and big on-screen words only. Write short, punchy '
                      'lines (3 to 8 words each) that read well on screen, not spoken-style sentences.')


def _mute_voice(proj_dir: Path, log: Callable[[str], None]) -> None:
    """Music-and-words videos: keep the voice's timing (it placed every word), but mix silence instead of the
    voice, so the music and sound effects carry the video. The mix is then mastered to -14 LUFS as usual."""
    import numpy as np
    import soundfile as sf
    voice = proj_dir / 'voice.wav'
    flag = proj_dir / '.voice_muted'
    if flag.is_file() or not voice.is_file():
        return
    data, sr = sf.read(str(voice), dtype='float32')
    sf.write(str(voice), np.zeros_like(data), sr, subtype='PCM_16')
    (proj_dir / 'master_audio.wav').unlink(missing_ok=True)
    flag.write_text('ok', encoding='utf-8')
    log('No narration for this type: music, sound effects and on-screen words only.')


def _infer_target_mode(skill: str, prompt: str, ratio: str) -> str:
    low = (prompt or '').lower()
    m_min = re.search(r'(\d+)\s*minute', low)
    if m_min:
        mins = int(m_min.group(1))
        if mins >= 8:
            return 'long_8m'
        if mins >= 4:
            return 'long_5m'
        return 'long_2m'
    m_sec = re.search(r'(\d+)\s*second', low)
    if m_sec:
        secs = int(m_sec.group(1))
        if secs <= 35:
            return 'short_30'
        if secs <= 50:
            return 'short_45'
        return 'short_58'
    return 'short_45' if ratio == '9:16' else 'long_8m'


ITALIAN_VOICES = ('im_nicola', 'if_sara')

# Extra rule for every script prompt when the video is not in English.
LANG_RULES: dict[str, str] = {
    'it': ('LANGUAGE: ITALIAN. Write every word of the narration, and every thumbnail field, in natural spoken Italian '
           'for viewers in Italy (not a stiff translation from English). Use Italian examples, places, money (euro) '
           'and units where it fits. Even if the topic below is written in English, the output must be 100% Italian.'),
}


def _infer_voice(prompt: str, lang: str = 'en', default: str = '') -> str:
    if lang == 'it':   # Italian videos always use an Italian voice
        for vid in ITALIAN_VOICES:
            if vid in (prompt or ''):
                return vid
        return default if default in ITALIAN_VOICES else 'im_nicola'
    english = ('am_onyx', 'bm_george', 'am_michael', 'af_heart', 'bf_emma', 'am_adam', 'am_fenrir', 'af_bella')
    for vid in english:
        if vid in (prompt or ''):
            return 'am_fenrir' if vid == 'am_onyx' else vid
    if default in english:   # the voice a weekly type asks for
        return 'am_fenrir' if default == 'am_onyx' else default
    return 'am_michael'


def _infer_thumb_text(prompt: str, fallback: str) -> str:
    m = re.search(r'Thumbnail text:\s*([^.\n]+)', prompt or '', re.I)
    if m:
        return m.group(1).strip()[:28].upper()
    return ' '.join(fallback.split()[:3]).upper() or 'WATCH THIS'


def _badge(text: str, limit: int = 12) -> str:
    """Short thumbnail badge, cut at a word boundary (never 'DAI PARENT' for 'DAI PARENTI')."""
    s = re.sub(r'\s+', ' ', str(text or '')).strip()
    if len(s) <= limit:
        return s
    cut = s[:limit + 1].rsplit(' ', 1)[0]
    return cut if cut and len(cut) <= limit else s.split(' ')[0][:limit]


def _clean_prose(text: str) -> str:
    s = (text or '').strip()
    s = re.sub(r'```[\s\S]*?```', ' ', s)
    s = re.sub(r'(?m)^\s*(?:#+\s*|Act\s+\d+[:.\-–—].*|Chapter\s+\d+[:.\-–—].*|Part\s+\d+[:.\-–—].*)$', ' ', s, flags=re.I)
    s = re.sub(r'\[[^\]]*\]', ' ', s)
    s = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', s)
    s = s.replace('—', ', ').replace('–', ', ').replace('"', '').replace('`', '')
    return re.sub(r'\s+', ' ', s).strip()


def _generate_script_via_agy(topic: str, target_mode: str, niche: str, log_fn: Callable[[str], None],
                             brief: str = '', lang: str = 'en') -> dict[str, Any]:
    """100% Antigravity CLI (`agy.exe`) script writer — supports Shorts + 5-act 8+ min documentaries."""
    if brief:
        niche = f'{niche}. {brief}'
    lang_rule = (LANG_RULES[lang] + '\n') if lang in LANG_RULES else ''
    budgets = {
        'short_30': ('65 to 85 words (~30s punchy vertical YouTube Short)', 55, 1),
        'short_45': ('95 to 125 words (~45s high-retention vertical YouTube Short)', 85, 1),
        'short_58': ('130 to 155 words (~58s full-arc vertical YouTube Short)', 115, 1),
        'long_2m': ('290 to 360 words (~2 minute YouTube widescreen explainer)', 270, 1),
        'long_5m': ('760 to 880 words (~5 minute multi-act YouTube deep dive)', 740, 3),
        'long_8m': ('1280 to 1460 words (~8.5 to 9.5 minute mid-roll YouTube documentary)', 1260, 5),
    }
    word_budget, min_words, act_count = budgets.get(target_mode, budgets['short_45'])

    if act_count >= 3:
        per_act = max(250, int((min_words + 140) / act_count))
        log_fn(f'Antigravity: designing {act_count}-act documentary outline (~{min_words}+ words)…')
        meta = agy.run_json(
            lang_rule + f'Plan a fact-rich {act_count}-act YouTube documentary about: {topic} (Style: {niche}). '
            f'Target length: {word_budget}. Output ONLY JSON with keys: '
            '{"thumb_badge":"-$10B","thumb_headline":"2-3 WORD HOOK","thumb_theme":"finance-crash|tech-glow|mystery-gold|daylight-bold",'
            '"thumb_trend":"crash|surge","acts":[{"act":1,"title":"...","focus":"specific facts, dates, numbers, and cliffhanger"}]}',
            timeout=240,
        )
        acts = meta.get('acts') if isinstance(meta, dict) and isinstance(meta.get('acts'), list) and len(meta['acts']) >= act_count else [
            {'act': i + 1, 'title': f'Act {i + 1}', 'focus': topic} for i in range(act_count)
        ]

        def _act(idx: int, obj: dict[str, Any]) -> tuple[int, str]:
            n = idx + 1
            prompt = (
                lang_rule + f'Write Act {n} of {len(acts)} of a YouTube documentary on: {topic}.\n'
                f'Act focus: {obj.get("title", "")} — {obj.get("focus", topic)}.\n'
                f'STRICT LENGTH: {per_act} to {per_act + 55} words of plain spoken narration.\n'
                + ('Start sentence 1 with a 5-to-7-word present-tense hook. Never say hey guys or welcome back.\n' if n == 1 else 'Continue seamlessly from the previous act.\n')
                + ('End with a resonant closing image. Never say like and subscribe.\n' if n == len(acts) else 'End on a sharp cliffhanger into the next act.\n')
                + 'Output ONLY plain spoken narration paragraphs (no headings, no markdown, no brackets, no em-dashes).'
            )
            return idx, _clean_prose(agy.run_text(prompt, timeout=240))

        act_texts = [''] * len(acts)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for idx, txt in (f.result() for f in [pool.submit(_act, i, a) for i, a in enumerate(acts)]):
                act_texts[idx] = txt
                log_fn(f'Antigravity: Act {idx + 1}/{len(acts)} written ({len(txt.split())} words).')

        full = _clean_prose(' '.join(t for t in act_texts if t))
        wc = len(full.split())
        if wc < min_words:
            deficit = (min_words - wc) + 120
            log_fn(f'Antigravity: expanding depth (+{deficit} words) to clear 8+ min…')
            extra = _clean_prose(agy.run_text(
                lang_rule + f'Write one additional {max(220, deficit)}-word documentary segment about "{topic}" with concrete historical/technical detail. Plain spoken prose only.',
                timeout=240,
            ))
            if extra:
                full = _clean_prose(' '.join(act_texts[:-1] + [extra, act_texts[-1]]))
        return {
            'script': full,
            'thumb_badge': _badge(meta.get('thumb_badge') or 'DEEP DIVE') if isinstance(meta, dict) else 'DEEP DIVE',
            'thumb_headline': str(meta.get('thumb_headline') or ' '.join(topic.split()[:3]).upper())[:22] if isinstance(meta, dict) else 'WATCH THIS',
            'thumb_theme': str(meta.get('thumb_theme') or 'mystery-gold') if isinstance(meta, dict) else 'mystery-gold',
            'thumb_trend': str(meta.get('thumb_trend') or 'crash') if isinstance(meta, dict) else 'crash',
        }

    log_fn(f'Antigravity: writing high-retention script ({word_budget})…')
    parsed = agy.run_json(
        lang_rule + f'You are a world-class YouTube retention scriptwriter. Write an original spoken narration script about: {topic}\n'
        f'Style: {niche}. Target length: {word_budget}.\n'
        'Rules: Start at 0:00 with a 5-to-7-word hook (no greetings). Plain spoken narration only inside "script" (no brackets, markdown, or em-dashes).\n'
        'Output ONLY valid JSON: {"thumb_badge":"1-2 WORDS","thumb_headline":"2-3 WORD HOOK","thumb_theme":"finance-crash|tech-glow|mystery-gold|daylight-bold","thumb_trend":"crash|surge","script":"..."}',
        timeout=240,
    )
    if not isinstance(parsed, dict) or not parsed.get('script'):
        raise RuntimeError('Antigravity CLI did not return a script.')
    parsed['script'] = _clean_prose(str(parsed['script']))
    return parsed


def _run_step(cmd: list[str], cwd: Path, log_fn: Callable[[str], None], stop_event: threading.Event | None = None,
              env: dict[str, str] | None = None) -> int:
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding='utf-8',
        errors='replace',
        creationflags=NO_WINDOW,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        if stop_event and stop_event.is_set():
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except Exception:
                proc.kill()
            raise RuntimeError('Stopped by user.')
        t = line.strip()
        if t:
            log_fn(t)
    return proc.wait()


def render_antigravity_video(
    skill: str,
    prompt: str,
    out_dir: Path,
    voiceover: str = '',
    out_mp4: Path | None = None,
    out_thumb: Path | None = None,
    log_fn: Callable[[str], None] | None = None,
    stop_event: threading.Event | None = None,
    lang: str = 'en',
    voice: str = '',
    target: str = '',
    narration: bool = True,
    type_brief: str = '',
) -> dict[str, Any]:
    """Build and render a full narrated + animated MP4 silently in the background.

    target: script length ('short_30' ... 'long_8m'); empty = from the prompt and style.
    narration: False makes a music-and-words video: the voice is only used to time the words, then muted.
    type_brief: extra rules for the script (a weekly type's description).
    """
    import stickfig_engine
    if skill in stickfig_engine.STYLES and not (voiceover and voiceover.strip()):
        # Stick-figure styles: the cartoon engine, every shot drawn in code by Antigravity
        lang_sf = lang if lang in LANG_RULES else 'en'
        ratio_sf = _infer_ratio(skill, prompt)
        return stickfig_engine.make_video(
            re.sub(r'\s+', ' ', (prompt or '').strip()), Path(out_dir), skill=skill,
            target=target if target in TARGET_MODES else _infer_target_mode(skill, prompt, ratio_sf),
            voice=_infer_voice(prompt, lang_sf, voice), lang=lang_sf, lang_rule=LANG_RULES.get(lang_sf, ''),
            brief=' '.join(b for b in (STYLE_BRIEFS.get(skill, ''), type_brief) if b),
            out_mp4=out_mp4, out_thumb=out_thumb, log_fn=log_fn, stop_event=stop_event, narration=narration,
        )
    # Import shared studio builders lazily so startup stays instant
    local_voice_engine, thumbnail_studio = _tools()
    import app_server as studio_mod  # noqa: E402

    log = log_fn or (lambda _m: None)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    preset = STYLE_PRESETS.get(skill, {'template': 'auto', 'actor': 'leo', 'theme': 'tech-glow', 'ratio': '9:16'})
    ratio = _infer_ratio(skill, prompt)
    target_mode = target if target in TARGET_MODES else _infer_target_mode(skill, prompt, ratio)
    lang = lang if lang in LANG_RULES else 'en'
    voice_id = _infer_voice(prompt, lang, voice)
    # Extract core topic for clean scripting
    topic_clean = re.sub(r'\s+', ' ', (prompt or '').strip())
    slug = _slug(topic_clean[:42])
    stem = f'{slug}.{lang}.{skill}' if lang != 'en' else f'{slug}.{skill}'   # never mixes with an English take

    # Persistent checkpoint work folder so any retry automatically resumes from where it stopped
    proj_dir = out_dir / '.work' / stem
    proj_dir.mkdir(parents=True, exist_ok=True)
    script_cache = proj_dir / 'script_cache.json'

    if script_cache.is_file():
        gen = json.loads(script_cache.read_text(encoding='utf-8'))
        script = str(gen.get('script') or '').strip()
        log(f'Resuming: reusing cached script ({len(script.split())} words).')
    else:
        log(f'Writing retention script via Antigravity CLI ({target_mode}, {ratio})…')
        gen = _generate_script_via_agy(
            topic=topic_clean,
            target_mode=target_mode,
            niche=skill.replace('-', ' ').title(),
            log_fn=log,
            brief=' '.join(b for b in (STYLE_BRIEFS.get(skill, ''), type_brief, '' if narration else NO_NARRATION_BRIEF) if b),
            lang=lang,
        )
        script = str(gen.get('script') or '').strip()
        if not script:
            raise RuntimeError('Script generation returned empty text.')
        script_cache.write_text(json.dumps(gen, indent=2, ensure_ascii=False), encoding='utf-8')
        log(f'Script ready ({len(script.split())} words).')

    if (proj_dir / 'beats.json').is_file() and (proj_dir / 'scenes.js').is_file():
        log('Resuming: reusing choreographed scenes.')
    else:
        log(f'Choreographing multi-style scenes ({preset["template"]}, actor={preset["actor"]})…')
        studio_mod.build_dynamic_project(
            project_dir=proj_dir,
            title=stem,
            script=script,
            ratio=ratio,
            template_id=preset['template'],
            character_skin=preset['actor'],
            captions=True,
        )

    # Voiceover: user recording OR 100% local offline Kokoro-82M neural voice (cached on resume)
    vo_path = Path(voiceover.strip()) if voiceover and voiceover.strip() else None
    kokoro_wav = proj_dir / 'kokoro_take.wav'
    if vo_path and vo_path.is_file():
        log(f'Using your voiceover: {vo_path.name}')
        audio_in = vo_path
    elif kokoro_wav.is_file() and kokoro_wav.stat().st_size > 10_000:
        log('Resuming: reusing cached offline voiceover (Kokoro-82M).')
        audio_in = kokoro_wav
    else:
        log(f'Synthesizing local offline voiceover (Kokoro-82M · {voice_id})…')
        audio_in = local_voice_engine.synthesize_kokoro_local(
            script_text=script,
            out_wav=kokoro_wav,
            voice_id=voice_id,
            speed=1.04,
            log_fn=log,
        )

    if stop_event and stop_event.is_set():
        raise RuntimeError('Stopped by user.')

    audit_flag = proj_dir / '.audit_passed'
    if (proj_dir / 'timeline.json').is_file() and (proj_dir / 'voiceover.wav').is_file():
        log('Resuming: reusing synced word timestamps.')
    else:
        log('Syncing exact word timestamps…')
        rc = _run_step(
            [sys.executable, str(DIRECTOR_SCRIPTS / 'voice_sync.py'), str(proj_dir), '--input-audio', str(audio_in)],
            proj_dir, log, stop_event,
            env={**os.environ, 'REELCRAFT_ASR_LANG': lang},
        )
        if rc != 0:
            raise RuntimeError('Voiceover word alignment failed.')

    if audit_flag.is_file():
        log('Resuming: timeline already locked & audited.')
    else:
        log('Locking timeline & checking pacing…')
        rc = _run_step(
            [sys.executable, str(DIRECTOR_SCRIPTS / 'plan_and_audit.py'), str(proj_dir), '--auto-replan'],
            proj_dir, log, stop_event,
        )
        if rc != 0:
            raise RuntimeError('Timeline audit failed.')
        audit_flag.write_text('ok', encoding='utf-8')

    if not narration:
        _mute_voice(proj_dir, log)   # after the timing check, which reads the real voice

    if (proj_dir / 'master_audio.wav').is_file() and (proj_dir / 'master_audio.wav').stat().st_size > 10_000:
        log('Resuming: reusing mastered -14 LUFS audio.')
    else:
        log('Mixing sound effects & -14 LUFS audio…')
        rc = _run_step(
            [sys.executable, str(DIRECTOR_SCRIPTS / 'sfx_studio.py'), str(proj_dir), '--no-yt'],
            proj_dir, log, stop_event,
        )
        if rc != 0:
            raise RuntimeError('Audio mix failed.')

    if (proj_dir / 'out' / 'storyboard.jpg').is_file():
        log('Resuming: reusing storyboard contact sheet.')
    else:
        log('Capturing storyboard contact sheet…')
        _run_step(
            [sys.executable, str(DIRECTOR_SCRIPTS / 'render_video.py'), str(proj_dir), '--mode', 'stills'],
            proj_dir, log, stop_event,
        )

    log('Rendering final H.264 MP4 video…')
    rc = _run_step(
        [sys.executable, str(DIRECTOR_SCRIPTS / 'render_video.py'), str(proj_dir), '--mode', 'render'],
        proj_dir, log, stop_event,
    )
    if rc != 0:
        raise RuntimeError('MP4 video render failed.')

    proj_out = proj_dir / 'out'
    mp4s = [p for p in proj_out.glob('*.mp4') if not p.stem.endswith('_silent')]
    if not mp4s:
        raise RuntimeError('No MP4 file produced.')
    rendered_mp4 = max(mp4s, key=lambda p: p.stat().st_mtime)

    final_mp4 = Path(out_mp4) if out_mp4 else (out_dir / f'{stem}.mp4')
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(rendered_mp4, final_mp4)

    sheet_dest = final_mp4.with_suffix('.sheet.jpg')
    if (proj_out / 'storyboard.jpg').is_file():
        shutil.copy2(proj_out / 'storyboard.jpg', sheet_dest)

    # Auto-design viral thumbnail
    log('Designing viral thumbnail…')
    thumb_dest = Path(out_thumb) if out_thumb else final_mp4.with_suffix('.thumb.jpg')
    board_pngs = sorted((proj_out / 'board').glob('*.png')) if (proj_out / 'board').is_dir() else []
    hero_bg = board_pngs[0] if board_pngs else None
    headline = _infer_thumb_text(prompt, str(gen.get('thumb_headline') or slug.replace('-', ' ')))
    badge = _badge(gen.get('thumb_badge') or 'NEW')
    theme = str(gen.get('thumb_theme') or preset['theme'])
    if theme not in ('finance-crash', 'tech-glow', 'mystery-gold', 'daylight-bold'):
        theme = preset['theme']
    thumbnail_studio.generate_thumbnail(
        out_path=thumb_dest,
        headline=headline,
        badge=badge,
        theme_name=theme,
        bg_path=hero_bg,
        trend='crash' if gen.get('thumb_trend') == 'crash' else 'surge',
    )

    # Save metadata spec so clicking in Recent renders reloads cleanly
    meta_path = final_mp4.with_suffix('.json')
    meta_path.write_text(json.dumps({
        'skill': skill,
        'prompt': prompt,
        'ratio': ratio,
        'word_count': len(script.split()),
        'voice': voice_id if narration else 'none (music and words)',
        'target': target_mode,
        'thumb_headline': headline,
        'lang': lang,
    }, indent=2, ensure_ascii=False), encoding='utf-8')

    # Clean up checkpoint folder ONLY after final video & thumbnail succeed
    shutil.rmtree(proj_dir, ignore_errors=True)

    log('Done! Video and thumbnail ready.')
    return {
        'video': final_mp4.name,
        'sheet': sheet_dest.name if sheet_dest.is_file() else None,
        'thumb': thumb_dest.name if thumb_dest.is_file() else None,
        'video_path': str(final_mp4),
        'thumb_path': str(thumb_dest) if thumb_dest.is_file() else None,
    }
