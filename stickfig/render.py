"""Render a stick-figure project's frames with headless Chromium (Python Playwright) and pipe them to ffmpeg.

  python render.py <work dir> segments 0,4,8     shot indices -> seg/shot_XX.mp4
  python render.py <work dir> stills 1.5,4.2     -> stills/s_1.50.jpg
  python render.py <work dir> thumb              -> thumb.jpg (1920x1080 page web/thumb.html)
"""
import base64
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

NO_WINDOW = 0x08000000 if sys.platform == 'win32' else 0


def open_page(p, work, page='index.html', size=None):
    browser = p.chromium.launch(args=['--allow-file-access-from-files'])
    pg = browser.new_page(viewport={'width': (size or (1080, 1920))[0], 'height': (size or (1080, 1920))[1]})
    pg.on('pageerror', lambda e: print('[err]', e, flush=True))
    pg.goto((Path(work) / 'web' / page).as_uri())
    pg.evaluate("Promise.all([document.fonts.load('700 40px Poppins'), document.fonts.load('700 40px Lora')])")
    return browser, pg


def main():
    work, mode = Path(sys.argv[1]), sys.argv[2]
    with sync_playwright() as p:
        if mode == 'thumb':
            browser, pg = open_page(p, work, 'thumb.html', (1920, 1080))
            pg.wait_for_function('window.THUMB_DONE === true', timeout=20000)
            data = pg.evaluate("document.getElementById('c').toDataURL('image/jpeg', .92)")
            (work / 'thumb.jpg').write_bytes(base64.b64decode(data.split(',')[1]))
            browser.close(); return
        browser, pg = open_page(p, work)
        w, h = pg.evaluate('[W, H]'); pg.set_viewport_size({'width': w, 'height': h})
        total = pg.evaluate('TOTAL_FRAMES')
        if mode == 'stills':
            (work / 'stills').mkdir(exist_ok=True)
            for t in [float(x) for x in sys.argv[3].split(',')]:
                d = pg.evaluate('f => { renderFrame(f); return grab(.88); }', round(t * 30))
                (work / 'stills' / f's_{t:.2f}.jpg').write_bytes(base64.b64decode(d.split(',')[1]))
        else:
            spans = pg.evaluate('SHOT_SPANS'); (work / 'seg').mkdir(exist_ok=True)
            for sid in [int(x) for x in sys.argv[3].split(',')]:
                f0 = round(spans[sid][0] * 30); f1 = total if sid == len(spans) - 1 else round(spans[sid][1] * 30)
                tmp = work / 'seg' / f'shot_{sid:03d}.part.mp4'
                ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'mjpeg', '-i', '-',
                                       '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', '30', str(tmp)],
                                      stdin=subprocess.PIPE, creationflags=NO_WINDOW)
                for f in range(f0, f1):
                    d = pg.evaluate('f => { renderFrame(f); return grab(.93); }', f)
                    ff.stdin.write(base64.b64decode(d.split(',')[1]))
                ff.stdin.close(); ff.wait()
                if ff.returncode == 0:
                    tmp.replace(work / 'seg' / f'shot_{sid:03d}.mp4')
                print('done shot', sid, f1 - f0, 'frames', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
