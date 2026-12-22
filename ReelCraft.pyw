"""Starts ReelCraft: a local server plus an app-style browser window. Run with pythonw.exe."""
import json
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP))
import server  # noqa: E402

PORT_FILE = APP / '.port'


def alive(port):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/ping', timeout=1) as r:
            return json.load(r).get('ok')
    except Exception:
        return False


def open_window(url):
    for exe in (
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
    ):
        if Path(exe).exists():
            subprocess.Popen([
                exe, f'--app={url}', f'--user-data-dir={APP / ".window"}',
                '--window-size=1440,920', '--no-first-run',
                '--no-default-browser-check', '--disable-features=Translate',
            ])
            return
    webbrowser.open(url)


def main():
    try:
        port = int(PORT_FILE.read_text())
        if alive(port):
            open_window(f'http://127.0.0.1:{port}/')
            return
    except Exception:
        pass
    srv = server.serve()
    port = srv.server_address[1]
    PORT_FILE.write_text(str(port))
    open_window(f'http://127.0.0.1:{port}/')
    server.LAST_PING[0] = time.time()
    server.watchdog(srv)
    try:
        PORT_FILE.unlink()
    except Exception:
        pass


if __name__ == '__main__':
    main()
