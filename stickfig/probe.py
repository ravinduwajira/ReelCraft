"""Check every shot of a stick-figure project before the full render.

  python probe.py <work dir>   -> <work dir>/probe.json and stills/shot_NNN.jpg (the middle frame of each shot)

For each shot: a script error (it did not load), a drawing error, a blank frame, whether a stick person appears,
and the sound cues it asked for.
"""
import base64
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    work = Path(sys.argv[1]); n = int(sys.argv[2])
    out = {'script_errors': [], 'errors': {}, 'blank': [], 'nostick': [], 'cues': [], 'registered': []}
    (work / 'stills').mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--allow-file-access-from-files'])
        pg = browser.new_page(viewport={'width': 1080, 'height': 1920})
        page_errors = []
        pg.on('pageerror', lambda e: page_errors.append(str(e)))
        pg.goto((work / 'web' / 'index.html').as_uri())
        pg.evaluate("document.fonts.load('700 40px Poppins')")
        w, h = pg.evaluate('[W, H]'); pg.set_viewport_size({'width': w, 'height': h})
        out['script_errors'] = pg.evaluate('window.SCRIPT_ERR')
        out['registered'] = pg.evaluate('window.REG')
        shots = pg.evaluate('SHOTS.map(s => [s.i, s.start, s.end])')
        for i, s0, s1 in shots:
            d = s1 - s0; details = []; mid = None
            for k, tt in enumerate((s0 + min(.15, d / 4), s0 + d * .55, s1 - min(.12, d / 4))):
                data = pg.evaluate('f => { renderFrame(f); return [frameDetail(), grab(.85)]; }', round(tt * 30))
                details.append(data[0])
                if k == 1: mid = data[1]
            err = pg.evaluate(f'window.SHOT_ERR[{i}] || null')
            if err: out['errors'][str(i)] = err
            if max(details) < 6: out['blank'].append(i)
            if not pg.evaluate(f'window.STICKS[{i}] || 0'): out['nostick'].append(i)
            if mid: (work / 'stills' / f'shot_{i:03d}.jpg').write_bytes(base64.b64decode(mid.split(',')[1]))
        out['cues'] = list(pg.evaluate('Object.values(window.SFX_CUES)'))
        out['missing'] = [i for i in range(n) if i not in out['registered']]
        out['page_errors'] = page_errors[:20]
        browser.close()
    (work / 'probe.json').write_text(json.dumps(out, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
