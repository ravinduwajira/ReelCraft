"""ReelCraft: channels, "Make a week" and the Antigravity upload agent.

A channel is one YouTube channel + Facebook Page that post one video type. "Make a week" plans N videos a day
(ideas + SEO for a US/Europe audience, posting times in US Eastern), then makes each video with an Antigravity
session in the background, one after another. When the week is ready (and approved, if review is on) ReelCraft
launches an Antigravity browser upload session that schedules every post in YouTube Studio and facebook.com.
"""
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import antigravity_backend as agy
import reelcraft_engine

APP = Path(__file__).resolve().parent
CHANNELS = APP / 'channels.json'
ET = ZoneInfo('America/New_York')
LK = ZoneInfo('Asia/Colombo')
IT = ZoneInfo('Europe/Rome')
NO_WINDOW = 0x08000000
UPLOAD_MAX = 9_500_000

# ---------- video types a channel can post (all vertical shorts / reels) ----------
TYPES = {
    'motivation-stickman': ('Stickman motivation', 'silhouette-motivation-cinema',
                            'A stickman/silhouette parable short, 9:16, 20 to 40 seconds, music and on-screen words, no narration.', False),
    'motivation-short': ('Motivation short', 'silhouette-motivation-cinema',
                         'A short motivation reel, 9:16, 30 to 45 seconds, deep narrated voice am_onyx, big word-by-word text with gold keywords.', True),
    'story-short': ('Short story reel', 'kinetic-story-director',
                    'A short story reel, vertical 9:16 (1080x1920), 45 to 60 seconds, painted storybook style, narrator and character voices made on this computer.', True),
    'doc-short': ('Documentary short', 'documentary-archive-wall',
                  'A documentary short, vertical 9:16 for Shorts and Reels, 45 to 60 seconds, calm narrator bm_george, public-domain pictures only, sources listed in the publish file.', True),
    'stick-figure': ('Stick-figure explainer', 'viral-short-formats', 'A stick-figure cartoon what-if explainer reel, 9:16, 30 to 45 seconds.', True),
    'zach-d-films': ('3D cartoon explainer', 'threejs-animation', 'A 3D cartoon "what if" explainer short, 9:16, 30 to 45 seconds.', True),
    'funny-stick': ('Funny: stickman comedy skit', 'viral-short-formats',
                    'A stick-figure COMEDY SKIT (not an explainer), 9:16, 20 to 40 seconds: a relatable or absurd situation shown in the first second, '
                    'a fail that escalates in threes, a silent beat, a punchline in the last 2-3 s, ideally a loop ending. Cartoon sound effects, playful composed music, voice am_adam.', True),
    'funny-3d': ('Funny: 3D "what if" chaos', 'threejs-animation',
                 'A FUNNY absurd "what if" 3D cartoon short, 9:16, 25 to 40 seconds: the silly question played straight, slow-motion slapstick, '
                 'an escalating chain reaction and a twist ending. Nobody really hurt.', True),
    'funny-pov': ('Funny: relatable POV skit', 'character-acting-2d',
                  'A relatable "POV:" / "me when…" COMEDY SKIT reel, vertical 9:16 (1080x1920), 20 to 40 seconds, cartoon characters with funny voices made on this computer, '
                  'POV line on screen in the first second, snappy lines, a silent reaction shot, a punchline. No narrator.', True),
    'funny-animals': ('Funny: talking animal comedy', 'character-acting-2d',
                      'A TALKING ANIMAL COMEDY reel, vertical 9:16 (1080x1920), 20 to 40 seconds: animals with big human opinions (dramatic cat, clueless dog, sarcastic crow), '
                      'snappy dialogue, comic timing and a punchline that makes people rewatch. No narrator, funny voices made on this computer.', True),
    'explainroo': ('Narrated explainer short', 'kinetic-story-director',
                   'A narrated explainer SHORT, vertical 9:16 for YouTube Shorts and Reels, 40 to 60 seconds, no watermark.', True),
    'style-sampling': ('Series episode short', 'multi-style-motion-gfx', 'A vertical 9:16 multi-style short episode, 40 to 60 seconds.', True),
    'hyperframes': ('Motion-graphics short', 'motion-art-direction', 'A vertical 9:16 motion-graphics short, 30 to 50 seconds, with music.', False),
    'manim-composer': ('Maths and science short', 'manim-composer',
                       'A vertical 9:16 3Blue1Brown-style short, 40 to 60 seconds: plan it, then animate it with ManimCE and render it.', True),
    'kinetic-editorial-reel': ('Kinetic caption reel', 'kinetic-typography', 'A 9:16 kinetic editorial reel, 30 to 45 seconds.', True),
    'graph': ('Line graph', 'chart-animation', 'One 9:16 line-graph reel about a real, sourced number that surprises people.', False),
    'map-route': ('Map route', 'map-animation', 'One map-route reel.', False),
    'breakdown': ('Exploded view', 'isometric-animation', 'One exploded-view reel.', False),
    'minimalistic-graphics': ('Rising steps', 'viral-short-formats', 'One rising-steps reel with a quiet two-line message.', False),
    'dan-koe': ('Branching line', 'viral-short-formats', 'One branching-line reel with a quiet two-line message.', False),
    'kurzgesagt': ('Flat space', 'viral-short-formats', 'One flat-vector space reel.', False),
    'low-poly': ('Low-poly', 'threejs-animation', 'One low-poly reel.', False),
    'minecraft': ('Block build', 'isometric-animation', 'One block-build reel.', False),
}

def type_settings(type_id):
    """What a weekly type asks for, as engine settings: script length, narrator voice, narration on or off,
    and the type's own description (used as a brief for the script)."""
    _, _, ask, narrated = TYPES[type_id]
    low = ask.lower()
    target = ''
    m = re.search(r'(\d+)\s*to\s*(\d+)\s*seconds', low)
    if m:
        mid = (int(m.group(1)) + int(m.group(2))) / 2
        target = 'short_30' if mid <= 35 else 'short_45' if mid <= 50 else 'short_58'
    elif not narrated:
        target = 'short_30'   # the quick visual reels: short, music and words
    v = re.search(r'\b([ab][fm]_[a-z]+)\b', ask)
    return {'target': target, 'voice': v.group(1) if v else '', 'narration': bool(narrated), 'brief': ask}


# posting times, US Eastern (hour, minute). Weekend mornings start earlier.
SLOTS = {1: [(12, 0)], 2: [(12, 0), (19, 0)], 3: [(10, 0), (13, 0), (19, 0)]}
WEEKEND = {1: [(10, 0)], 2: [(10, 0), (19, 0)], 3: [(10, 0), (14, 0), (19, 0)]}


def log(msg):
    try:
        f = APP / 'app.log'
        if f.exists() and f.stat().st_size > 2_000_000:
            f.replace(APP / 'app.old.log')
        with open(f, 'a', encoding='utf-8') as fh:
            fh.write(time.strftime('%Y-%m-%d %H:%M:%S ') + str(msg) + '\n')
    except Exception:
        pass


# ---------- channels ----------

def load_channels():
    try:
        return json.loads(CHANNELS.read_text(encoding='utf-8'))
    except Exception:
        return []


def save_channels(chs):
    CHANNELS.write_text(json.dumps(chs, indent=2, ensure_ascii=False), encoding='utf-8')


def channel(cid):
    return next((c for c in load_channels() if c['id'] == cid), None)


def save_channel(data):
    chs = load_channels()
    c = next((x for x in chs if x['id'] == data.get('id')), None)
    if not c:
        c = {'id': uuid.uuid4().hex[:8], 'history': [], 'created': time.time()}
        chs.append(c)
    for k in ('name', 'type', 'niche', 'lang', 'yt_name', 'fb_name', 'per_day', 'review', 'translate', 'youtube', 'facebook'):
        if k in data:
            c[k] = data[k]
    if c.get('type') not in TYPES:
        raise ValueError('Choose a video type.')
    if not str(c.get('name', '')).strip():
        raise ValueError('Give the channel a name.')
    c.setdefault('per_day', 2)
    c.setdefault('review', True)
    c.setdefault('translate', True)
    c.setdefault('youtube', True)
    c.setdefault('facebook', True)
    c.setdefault('lang', 'en')
    save_channels(chs)
    return c


def delete_channel(cid):
    save_channels([c for c in load_channels() if c['id'] != cid])


def slug(s):
    return re.sub(r'[^A-Za-z0-9]+', '-', str(s).lower()).strip('-')[:40] or 'channel'


# ---------- times ----------

def next_monday(today=None):
    d = today or dt.date.today()
    return d + dt.timedelta(days=(7 - d.weekday()) % 7 or 7)


def week_slots(start, per_day, days=7, seed='', lang='en'):
    """Posting times for a week: US Eastern (Italy time for Italian channels), plus UTC and Sri Lanka time,
    with 0/5/10 min jitter."""
    zone = IT if lang == 'it' else ET
    per_day = max(1, min(3, int(per_day)))
    out = []
    for i in range(days):
        day = start + dt.timedelta(days=i)
        table = WEEKEND if day.weekday() >= 5 else SLOTS
        for n, (h, m) in enumerate(table[per_day]):
            j = int(hashlib.md5(f'{seed}{day}{n}'.encode()).hexdigest(), 16) % 3 * 5
            t = dt.datetime(day.year, day.month, day.day, h, m, tzinfo=zone) + dt.timedelta(minutes=j)
            out.append({
                'et': t.astimezone(ET).strftime('%Y-%m-%d %H:%M'),
                'et_label': (t.strftime('%a %b %d, %H:%M Italy') if lang == 'it'
                             else t.strftime('%a %b %d, %I:%M %p ET')).replace(' 0', ' '),
                'utc': t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'lk': t.astimezone(LK).strftime('%Y-%m-%d %H:%M'),
                'lk_label': t.astimezone(LK).strftime('%a %b %d, %I:%M %p').replace(' 0', ' ') + ' Sri Lanka',
            })
    return out


# ---------- planning: ideas + SEO via Antigravity ----------

def plan_prompt(ch, n):
    title, _, ask, _ = TYPES[ch['type']]
    si = ch.get('lang') == 'si'
    it = ch.get('lang') == 'it'
    avoid = '\n'.join('- ' + h for h in ch.get('history', [])[-60:]) or '- (nothing posted yet)'
    return f"""You plan a week of vertical short videos (YouTube Shorts and Facebook Reels) for one channel.
Channel: "{ch['name']}". Video type: {title} ({ask}). Topic of the channel: {ch.get('niche') or 'choose what fits the type'}.
Audience: {'Sri Lankan viewers; write the brief, titles, captions and hashtags in natural Sinhala, except tags which mix Sinhala and English' if si else 'viewers in Italy. Write EVERY field (brief, title, description, tags, hashtags, fb_caption, thumb_text) in natural, idiomatic Italian, as spoken in Italy, with Italian context where it fits. The video itself is made and voiced in Italian.' if it else 'the USA first, then the UK and Europe. American English.'}

Make {n} DIFFERENT videos. Vary the hook type (question, bold claim, "POV", number, mistake, story), the angle and the
emotion across the week, so no two feel like the same template (YouTube and Meta demote repetitive mass-produced content).
Every idea must be original: no film/TV/game franchises, no real brands as the subject, no living private people,
nothing a fact-checker would flag. Do not repeat or closely copy these earlier videos:
{avoid}

For each video give a JSON object with:
- "brief": everything the video maker needs, 2-4 sentences: the hook line shown in the first second, the content beat by beat, the ending line.
- "title": the YouTube title, at most 70 characters, hook first, the main search keyword in the first 40 characters, no clickbait lies, no ALL CAPS words except one for emphasis at most. Do not put hashtags in it.
- "description": 2-3 short lines that make the viewer want to watch to the end, then a line with a question to get comments, then the hashtags.
- "tags": 10-15 YouTube tags, the most searched first, mixing broad and specific phrases{', English and Sinhala' if si else ', in Italian' if it else ''}.
- "hashtags": 3-5 hashtags, the first one #shorts.
- "fb_caption": the Facebook Reel caption: one line hook, one line question for comments, then 3-5 hashtags. Under 220 characters.
- "thumb_text": 2-5 punchy words for the thumbnail / cover.
{'- "translations": {"de": title, "fr": title, "es": title, "pt": title} - natural titles for Germany, France, Spain/Latin America, Brazil/Portugal, same length rules.' if ch.get('translate', True) and not si and not it else ''}

Output ONLY a JSON array of {n} objects."""


def plan_items(ch, n, model='flash', avoid=()):
    c = dict(ch)
    c['history'] = list(ch.get('history', [])) + list(avoid)
    items = agy.run_json(plan_prompt(c, n), model=model, timeout=180)
    if isinstance(items, dict):
        items = items.get('videos') or items.get('items') or list(items.values())[0]
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list) or len(items) < n:
        raise ValueError(f'Antigravity planned {len(items) if isinstance(items, list) else 0} videos, {n} were needed. Try again.')
    return items[:n]


def idea_fields(ch, it):
    tags = [str(t).strip() for t in it.get('tags', []) if str(t).strip()]
    while len(', '.join(tags)) > 480:
        tags.pop()
    return {
        'brief': it.get('brief', ''),
        'title': str(it.get('title', ''))[:100],
        'description': it.get('description', ''),
        'tags': tags,
        'hashtags': it.get('hashtags', []),
        'fb_caption': it.get('fb_caption', ''),
        'thumb_text': it.get('thumb_text', ''),
        'translations': it.get('translations', {}) if ch.get('translate', True) else {},
    }


def plan_week(ch, start, per_day, model='flash'):
    slots = week_slots(start, per_day, seed=ch['id'], lang=ch.get('lang', 'en'))
    items = plan_items(ch, len(slots), model)
    return [{
        'id': f'p{i:02d}', **sl, **idea_fields(ch, it),
        'status': 'idea', 'file': None, 'upload_file': None, 'thumb': None,
        'yt': {'status': 'todo' if ch.get('youtube', True) else 'off'},
        'fb': {'status': 'todo' if ch.get('facebook', True) else 'off'},
    } for i, (sl, it) in enumerate(zip(slots, items), 1)]


# ---------- weeks on disk ----------

def weeks_root(outdir):
    return Path(outdir) / 'Weeks'


def week_dir(outdir, ch, start):
    return weeks_root(outdir) / slug(ch['name']) / str(start)


SHEET_LOCK = threading.RLock()


def _retry(fn, tries=40):
    for i in range(tries):
        try:
            return fn()
        except (PermissionError, json.JSONDecodeError):
            if i == tries - 1:
                raise
            time.sleep(0.1)


def read_sheet(path):
    with SHEET_LOCK:
        return _retry(lambda: json.loads(Path(path).read_text(encoding='utf-8')))


def write_sheet(path, sheet):
    p = Path(path)
    tmp = p.with_suffix('.tmp')
    with SHEET_LOCK:
        _retry(lambda: tmp.write_text(json.dumps(sheet, indent=2, ensure_ascii=False), encoding='utf-8'))
        _retry(lambda: tmp.replace(p))


def update_post(sheet_path, pid, **kw):
    with SHEET_LOCK:
        s = read_sheet(sheet_path)
        for p in s['posts']:
            if p['id'] == pid:
                p.update(kw)
        write_sheet(sheet_path, s)
        return s


def list_weeks(outdir, cid=None):
    out = []
    for f in sorted(weeks_root(outdir).glob('*/*/sheet.json'), reverse=True):
        try:
            s = read_sheet(f)
        except Exception:
            continue
        if cid and s['channel']['id'] != cid:
            continue
        s['path'] = str(f)
        s['rel'] = str(f.parent.relative_to(Path(outdir))).replace('\\', '/')
        out.append(s)
    return out


def create_week(outdir, cid, start, per_day, model='flash'):
    ch = channel(cid)
    if not ch:
        raise ValueError('No such channel.')
    start = dt.date.fromisoformat(start) if isinstance(start, str) and start else next_monday()
    d = week_dir(outdir, ch, start)
    if (d / 'sheet.json').exists():
        raise ValueError(f'There is already a week starting {start} for this channel. Open it below, or pick another date.')
    d.mkdir(parents=True, exist_ok=True)
    sheet = {
        'channel': {k: ch.get(k) for k in ('id', 'name', 'type', 'niche', 'lang', 'yt_name', 'fb_name', 'youtube', 'facebook')},
        'start': str(start), 'per_day': per_day, 'created': time.time(),
        'review': bool(ch.get('review', True)), 'state': 'planning', 'paused': False,
        'approved': False, 'agent_started': None, 'model': model, 'posts': [],
    }
    path = d / 'sheet.json'
    write_sheet(path, sheet)

    def run():
        try:
            posts = plan_week(ch, start, per_day, model)
            upd = {'state': 'ideas', 'posts': posts, 'planned': time.time()}
        except Exception as e:  # noqa: BLE001
            upd = {'state': 'plan_failed', 'error': str(e)}
        with SHEET_LOCK:
            if not path.exists():
                return
            s = read_sheet(path)
            s.update(upd)
            write_sheet(path, s)

    threading.Thread(target=run, daemon=True).start()
    return sheet


def week_update(sheet_path, **kw):
    with SHEET_LOCK:
        s = read_sheet(sheet_path)
        s.update(kw)
        write_sheet(sheet_path, s)
        return s


def approve_ideas(sheet_path):
    with SHEET_LOCK:
        s = read_sheet(sheet_path)
        if s.get('state') != 'ideas':
            raise ValueError('These ideas are already approved.')
        for p in s['posts']:
            if p['status'] == 'idea':
                p['status'] = 'queued'
        s['state'] = 'making'
        s['paused'] = False
        s['ideas_approved'] = time.time()
        write_sheet(sheet_path, s)
    cid = s['channel']['id']
    chs = load_channels()
    for c in chs:
        if c['id'] == cid:
            c['history'] = (c.get('history', []) + [p['title'] for p in s['posts'] if p['status'] != 'skipped'])[-150:]
    save_channels(chs)
    QUEUE.kick()
    return s


def replan(sheet_path, pid=None):
    s = read_sheet(sheet_path)
    ch = channel(s['channel']['id']) or s['channel']
    if pid:
        others = [p['title'] for p in s['posts'] if p['id'] != pid]
        old = next(p for p in s['posts'] if p['id'] == pid)
        it = plan_items(ch, 1, s.get('model', 'flash'), avoid=others + [old['title']])[0]
        return update_post(sheet_path, pid, **idea_fields(ch, it), status='idea')
    week_update(sheet_path, state='planning', posts=[], error=None)
    try:
        posts = plan_week(ch, dt.date.fromisoformat(s['start']), s['per_day'], s.get('model', 'flash'))
        return week_update(sheet_path, state='ideas', posts=posts)
    except Exception as e:  # noqa: BLE001
        return week_update(sheet_path, state='plan_failed', error=str(e))


def pause_week(sheet_path, paused=True):
    s = week_update(sheet_path, paused=paused)
    if paused and QUEUE.current and Path(QUEUE.current[0]) == Path(sheet_path):
        QUEUE.stop_post(*QUEUE.current)
    if not paused:
        QUEUE.kick()
    return s


def delete_week(sheet_path):
    sheet_path = Path(sheet_path)
    week_update(sheet_path, state='deleting')
    if QUEUE.current and Path(QUEUE.current[0]) == sheet_path:
        QUEUE.stop_post(*QUEUE.current)
        time.sleep(0.5)
    for _ in range(10):
        with SHEET_LOCK:
            shutil.rmtree(sheet_path.parent, ignore_errors=True)
        if not sheet_path.parent.exists():
            break
        time.sleep(0.5)
    try:
        sheet_path.parent.parent.rmdir()
    except OSError:
        pass


# ---------- making the videos: one Antigravity session per post ----------

def make_prompt(sheet, post, folder):
    ch = sheet['channel']
    title, skill, ask, _ = TYPES[ch['type']]
    si = ch.get('lang') == 'si'
    lang = (
        ' Language: all on-screen text in natural Sinhala for Sri Lankan viewers. '
        'NO narration and no AI voice (Sinhala voices must be the owner\'s own): music, sound effects and on-screen words only.'
        if si else ' Language: American English.'
    )
    return (
        f'Use the installed `{skill}` skill (and `visual-motion-critic` / `youtube-monetization-director`) to create: '
        f'{ask}{lang}\n\n'
        f'Working folder: "{folder}"\n'
        f'Title: {post["title"]}\n'
        f'Brief: {post["brief"]}\n'
        f'Thumbnail text: {post["thumb_text"]}\n\n'
        'You are running unattended as part of a ReelCraft weekly batch: do not ask questions or wait for approval. '
        'Use 100% local offline voiceover (Kokoro-82M) if narrated, copyright-free SFX/music only, zero watermarks, '
        'and keep key text inside the phone safe zone (top 12%, bottom 25%, right 16% clear). Open on the hook at 0.0s.\n'
        f'When finished, save the final H.264 MP4 to exactly "{folder / "video.mp4"}" and the thumbnail JPG to exactly "{folder / "thumb.jpg"}". '
        f'If something cannot be done, write the reason to "{folder / "failed.txt"}" and stop.'
    )


def upload_copy(src, dst, env=None):
    src, dst = Path(src), Path(dst)
    if src.stat().st_size <= UPLOAD_MAX:
        shutil.copyfile(src, dst)
        return dst
    ffmpeg = shutil.which('ffmpeg', path=(env or {}).get('PATH')) or 'ffmpeg'
    ffprobe = shutil.which('ffprobe', path=(env or {}).get('PATH')) or 'ffprobe'
    pr = subprocess.run([ffprobe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)],
                        capture_output=True, text=True, creationflags=NO_WINDOW)
    dur = float(pr.stdout.strip() or 60)
    kbps = max(400, int(UPLOAD_MAX * 8 / dur / 1000 * 0.94) - 128)
    with tempfile.TemporaryDirectory() as tmp:
        logf = str(Path(tmp) / 'pass')
        base = [ffmpeg, '-y', '-i', str(src), '-c:v', 'libx264', '-preset', 'slow', '-b:v', f'{kbps}k',
                '-maxrate', f'{int(kbps * 1.5)}k', '-bufsize', f'{kbps * 2}k', '-pix_fmt', 'yuv420p', '-passlogfile', logf]
        subprocess.run(base + ['-pass', '1', '-an', '-f', 'mp4', 'NUL'], capture_output=True, creationflags=NO_WINDOW)
        subprocess.run(base + ['-pass', '2', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', str(dst)],
                       capture_output=True, creationflags=NO_WINDOW)
    return dst


NET_WORDS = ('enotfound', "can't reach", 'cannot reach', 'econnreset', 'econnrefused', 'etimedout',
             'network', 'getaddrinfo', 'socket hang up', 'fetch failed', 'connection error', 'eai_again',
             'unavailable', 'deadline exceeded')


def is_network_error(text):
    t = (text or '').lower()
    return any(w in t for w in NET_WORDS)


def online(host='generativelanguage.googleapis.com', port=443, timeout=5):
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_online(step=30):
    """Block until the internet is back (checks every 30 s). Then wait a little more so it settles."""
    if online():
        return
    log('offline: waiting for the internet')
    while not online():
        time.sleep(step)
    log('back online')
    time.sleep(10)


def italian_voice():
    """the Italian voice picked next to the Italiano switch (settings.json)"""
    try:
        v = json.loads((APP / 'settings.json').read_text(encoding='utf-8')).get('italian_voice')
    except Exception:  # noqa: BLE001
        v = None
    return v if v in ('im_nicola', 'if_sara') else 'im_nicola'


def limit_wait_until(outdir):
    """the latest time a queued video is waiting for (Antigravity's quota to refill), or 0"""
    t = 0
    for s in list_weeks(outdir):
        for p in s['posts']:
            if p.get('status') == 'queued' and p.get('limit_until'):
                t = max(t, p['limit_until'])
    return t


class Queue:
    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.current = None
        self.stop_event = None
        self.outdir = None
        self.env = None
        self.on_ready = None

    def busy(self):
        return bool(self.thread and self.thread.is_alive())

    def kick(self):
        with self.lock:
            if self.busy() or not self.outdir:
                return
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()

    def next_post(self):
        until = limit_wait_until(self.outdir)
        if until > time.time():
            self.current = None
            log(f'Antigravity quota used up: waiting until {dt.datetime.fromtimestamp(until):%Y-%m-%d %H:%M}')
            while time.time() < until:
                time.sleep(min(30, max(1, until - time.time())))
                until = limit_wait_until(self.outdir) or until    # a redo or a delete may change it
            log('quota wait over: carrying on')
        for s in sorted(list_weeks(self.outdir), key=lambda s: (s['start'], s['created'])):
            if s.get('paused') or s.get('state', 'making') != 'making':
                continue
            for p in s['posts']:
                if p['status'] == 'queued':
                    return s['path'], p['id']
        return None

    def run(self):
        import traceback
        while True:
            nxt = None
            try:
                nxt = self.next_post()
                if not nxt:
                    self.current = None
                    return
                if not online():
                    wait_online()
                log(f'making {nxt[1]} of {nxt[0]}')
                self.make(*nxt)
            except Exception:  # noqa: BLE001
                log('queue error: ' + traceback.format_exc())
                self.current = None
                if nxt:
                    try:
                        update_post(nxt[0], nxt[1], status='failed', error='ReelCraft hit an error before starting (see app.log).')
                    except Exception:
                        pass

    def make(self, sheet_path, pid):
        self.current = (sheet_path, pid)
        self.stop_event = threading.Event()
        sheet = update_post(sheet_path, pid, status='making', started=time.time(), waiting=None, limit_until=None)
        post = next(p for p in sheet['posts'] if p['id'] == pid)
        folder = Path(sheet_path).parent / pid
        folder.mkdir(exist_ok=True)
        for f in ('video.mp4', 'thumb.jpg', 'failed.txt'):
            (folder / f).unlink(missing_ok=True)
        model = sheet.get('model') or 'flash'
        ok = False
        status_file = folder / 'agy_status.json'
        step_counter = [0]

        def _log_step(msg: str):
            step_counter[0] += 1
            try:
                status_file.write_text(json.dumps({
                    'step': str(msg)[:120],
                    'run_state': 'RUNNING',
                    'steps': step_counter[0],
                    'updated': time.time(),
                }, indent=2), encoding='utf-8')
            except Exception:
                pass

        quota = None
        it = sheet['channel'].get('lang') == 'it'
        ts = type_settings(sheet['channel']['type'])
        try:
            _log_step('Starting silent ReelCraft render…')
            reelcraft_engine.render_antigravity_video(
                skill=sheet['channel']['type'],
                prompt=f"{post['title']}. {post['brief']} Thumbnail text: {post.get('thumb_text', '')}.",
                out_dir=folder,
                out_mp4=folder / 'video.mp4',
                out_thumb=folder / 'thumb.jpg',
                log_fn=_log_step,
                stop_event=self.stop_event,
                lang='it' if it else 'en',
                voice=italian_voice() if it else ts['voice'],
                target=ts['target'],
                narration=ts['narration'],
                type_brief=ts['brief'],
            )
            ok = (folder / 'video.mp4').exists()
        except agy.QuotaError as e:
            quota = e
            (folder / 'failed.txt').write_text(str(e), encoding='utf-8')
        except Exception as e:  # noqa: BLE001
            (folder / 'failed.txt').write_text(f'Render failed: {e}', encoding='utf-8')
        self.stop_event = None
        if not Path(sheet_path).exists():
            return
        sh = read_sheet(sheet_path)
        cur = next((p for p in sh['posts'] if p['id'] == pid), {})
        if cur.get('status') != 'making':
            return
        if sh.get('paused') and not ok:
            update_post(sheet_path, pid, status='queued')
            return
        if ok:
            up = upload_copy(folder / 'video.mp4', folder / 'upload.mp4', self.env)
            update_post(
                sheet_path, pid, status='ready', file=str(folder / 'video.mp4'), upload_file=str(up),
                thumb=str(folder / 'thumb.jpg') if (folder / 'thumb.jpg').exists() else None,
                finished=time.time(),
            )
        else:
            why = (folder / 'failed.txt').read_text(encoding='utf-8', errors='replace')[:400] if (folder / 'failed.txt').exists() else 'Antigravity finished without writing video.mp4.'
            if quota and cur.get('limit_hits', 0) < 8:
                # Antigravity's quota: not this video's fault. Put it back in line and carry on when it refills.
                # (Finished steps are cached, so the video picks up where it stopped.)
                until = max(quota.resets_at or 0, time.time() + 900) + 120
                at = dt.datetime.fromtimestamp(until).strftime('%a %I:%M %p').replace(' 0', ' ')
                log(f'{pid}: Antigravity quota used up, waiting until {at}')
                update_post(sheet_path, pid, status='queued', error=None, limit_until=until,
                            limit_hits=cur.get('limit_hits', 0) + 1, waiting=f'Antigravity quota used up: carries on {at}')
                return
            tries = cur.get('net_retries', 0)
            if (is_network_error(why) or not online()) and tries < 3:
                # the internet dropped: put it back in line and wait for the connection instead of failing
                log(f'{pid}: network down, waiting to retry')
                update_post(sheet_path, pid, status='queued', error=None, net_retries=tries + 1,
                            waiting='Waiting for the internet to come back')
                wait_online()
                update_post(sheet_path, pid, waiting=None)
                return
            update_post(sheet_path, pid, status='failed', error=why, finished=time.time())
        s = read_sheet(sheet_path)
        if not any(p['status'] in ('queued', 'making') for p in s['posts']) and self.on_ready:
            self.on_ready(sheet_path)

    def stop_post(self, sheet_path, pid):
        if self.current and Path(self.current[0]) == Path(sheet_path) and self.current[1] == pid and self.stop_event:
            self.stop_event.set()


def progress(folder):
    f = Path(folder) / 'agy_status.json'
    if not f.exists():
        return {'step': 'Starting Antigravity…', 'steps': 0}
    try:
        st = json.loads(f.read_text(encoding='utf-8'))
        return {'step': st.get('step') or 'Running in Antigravity…', 'steps': st.get('steps', 0), 'stage': st.get('run_state')}
    except Exception:
        return {'step': 'Running in Antigravity…', 'steps': 0}


QUEUE = Queue()


def resume(outdir):
    for s in list_weeks(outdir):
        if s.get('state') == 'planning':
            week_update(s['path'], state='plan_failed', error='ReelCraft was closed while the week was being planned.')
        for p in s['posts']:
            if p['status'] == 'making':
                update_post(s['path'], p['id'], status='queued')
    QUEUE.kick()


def redo_failed(sheet_path):
    n = 0
    for p in read_sheet(sheet_path)['posts']:
        if p['status'] == 'failed':
            update_post(sheet_path, p['id'], status='queued', error=None, net_retries=0, limit_hits=0)
            n += 1
    QUEUE.kick()
    return {'redone': n, 'sheet': read_sheet(sheet_path)}


def set_post(sheet_path, pid, action, fields=None):
    if action == 'redo':
        QUEUE.stop_post(sheet_path, pid)
        update_post(sheet_path, pid, status='queued', error=None, net_retries=0, limit_hits=0, limit_until=None, waiting=None)
        QUEUE.kick()
    elif action == 'skip':
        QUEUE.stop_post(sheet_path, pid)
        update_post(sheet_path, pid, status='skipped')
    elif action == 'restore':
        st = read_sheet(sheet_path)
        update_post(sheet_path, pid, status='idea' if st.get('state') == 'ideas' else 'queued')
        QUEUE.kick()
    elif action == 'edit':
        allowed = {k: v for k, v in (fields or {}).items() if k in ('title', 'description', 'fb_caption', 'tags', 'brief', 'thumb_text')}
        update_post(sheet_path, pid, **allowed)
    return read_sheet(sheet_path)


def start_agent(sheet_path, model='flash'):
    """Run the local Chrome Publisher Agent in the background (no Antigravity chat popup)."""
    import sys as _sys
    studio_dir = str(reelcraft_engine.STUDIO_ROOT)   # the separate studio install, or the bundled copy
    if studio_dir not in _sys.path:
        _sys.path.insert(0, studio_dir)
    import chrome_publisher_agent as pub

    s = read_sheet(sheet_path)
    ready = [p for p in s['posts'] if p['status'] == 'ready' and ('todo' in (p['yt']['status'], p['fb']['status']))]
    if not ready:
        raise ValueError('Nothing is ready to upload in this week.')
    with SHEET_LOCK:
        s['approved'] = True
        s['agent_started'] = time.time()
        write_sheet(sheet_path, s)

    def _run_upload():
        ch = s['channel']
        pub.ensure_chrome_running(log_fn=log)
        for p in ready:
            item = {
                'video_path': p.get('upload_file') or p.get('file') or '',
                'thumbnail_path': p.get('thumb') or '',
                'title': p.get('title') or '',
                'description': p.get('description') or '',
                'fb_caption': p.get('fb_caption') or p.get('description') or '',
                'yt_channel': ch.get('yt_name') or ch.get('name') or '',
                'fb_page': ch.get('fb_name') or ch.get('name') or '',
                'schedule_date': (p.get('lk') or p.get('et') or '').split(' ')[0],
                'schedule_time': (p.get('lk') or p.get('et') or '12:00').split(' ')[-1],
                'is_short': True,
            }
            if p.get('yt', {}).get('status') == 'todo':
                try:
                    pub.publish_to_youtube_studio(item, log_fn=log)
                    update_post(sheet_path, p['id'], yt={'status': 'scheduled'})
                except Exception as exc:  # noqa: BLE001
                    update_post(sheet_path, p['id'], yt={'status': 'failed', 'why': str(exc)[:140]})
            if p.get('fb', {}).get('status') == 'todo':
                try:
                    pub.publish_to_facebook_reels(item, log_fn=log)
                    update_post(sheet_path, p['id'], fb={'status': 'scheduled'})
                except Exception as exc:  # noqa: BLE001
                    update_post(sheet_path, p['id'], fb={'status': 'failed', 'why': str(exc)[:140]})

    threading.Thread(target=_run_upload, daemon=True).start()
    return len(ready)
