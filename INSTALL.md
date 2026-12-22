# Installing ReelCraft (Windows 10 / 11)

About 20 minutes, most of it downloads (around 2 GB: Python packages, Chromium and the voice model).

## 1. Things to install first

| Tool | Why | Get it |
|---|---|---|
| Python 3.11, 3.12 or 3.13 | runs the app | [python.org](https://www.python.org/downloads/), tick **Add python.exe to PATH** |
| Git | downloads the app and its libraries | [git-scm.com](https://git-scm.com/download/win) |
| Node.js LTS | the Antigravity side panel (optional) | [nodejs.org](https://nodejs.org/) |
| Microsoft Edge or Chrome | the app window | already on most PCs |

FFmpeg is installed for you by the installer (with `winget`).

## 2. The Antigravity CLI (`agy`)

ReelCraft writes every idea and script through the Antigravity CLI. If you use the Antigravity IDE you may already
have it: run `agy --help` in a terminal. If not, install it in PowerShell:

```powershell
irm https://antigravity.google/cli/install.ps1 | iex
```

## 3. Get ReelCraft and run the installer

```powershell
git clone <this repo's link> "$HOME\ReelCraft"
cd "$HOME\ReelCraft"
powershell -ExecutionPolicy Bypass -File setup\install.ps1
```

The installer only adds what is missing, so it is safe to run again. It:

1. installs the Python packages (`requirements.txt`, CPU PyTorch) and Playwright's Chromium;
2. downloads the free animation libraries:
   - `claude-animation-skills` into `%USERPROFILE%\claude-animation-skills` (the quick styles)
   - `antigravity-animation-skill` into `%USERPROFILE%\.gemini\config\plugins\` (voice timing, scenes, mixing)

   and applies a small patch so Italian captions stay in sync (`setup\patch_plugin.py`);
3. downloads the free Kokoro-82M voice model (about 330 MB) into `studio\.models\kokoro`;
4. sets up the Antigravity side panel as the `reelcraft` plugin (if Node.js is installed);
5. puts a **ReelCraft** shortcut on your Desktop.

## 4. Connect your own accounts

ReelCraft ships with **no accounts, keys or tokens**. You connect your own, on your own PC:

### Antigravity (required): ideas and scripts

```powershell
agy login
```

Sign in with **your** Google account in the browser that opens. From then on ReelCraft uses **your** Antigravity
quota. Nobody else's account is involved, and nobody else can use yours.

- **Check your quota:** `agy usage`
- **Sign out:** `agy logout` (ReelCraft then falls back to its built-in idea list, and narrated videos can't be written)
- **What uses quota:** "Give me an idea" (one small request), each narrated video's script (one request for
  shorts; a plan plus one request per chapter for long videos), and planning a week (one request).
- **What uses no quota:** the voice, animation, captions, music, sound effects, thumbnails and the 8 quick styles.
  All of these run on your PC.
- **To save quota:** in **Channels and weeks**, keep the model on **Flash**. **Pro** uses more.
- **When the quota runs out:** nothing is lost. ReelCraft reads the refill time from `agy usage`. Weekly videos
  wait in line and carry on by themselves once the quota refills. A single video waits too, if the refill is
  within 6 hours; otherwise press Make again later and it picks up where it stopped. Keep ReelCraft open while it
  waits.

### YouTube and Facebook (optional): weekly uploads

The upload agent schedules posts by working the YouTube Studio and facebook.com websites in **your own Chrome**.
It never asks for passwords. Before the first upload week:

1. Open Chrome and sign in to **YouTube Studio** with the channel you want to post to.
2. Sign in to **facebook.com** with the account that manages your Page.
3. In ReelCraft, open **Channels and weeks**, add your channel and type its exact YouTube channel and Facebook
   Page names.

## 5. Open it

Double-click **ReelCraft** on the Desktop. Videos are saved to `Videos\ReelCraft` (change it with **Change** at the top).

**Side panel:** restart the Antigravity IDE and open **ReelCraft** from the plugins / side panel. If it doesn't
show up, enable it with `agy plugin enable reelcraft`.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Give me an idea" says it used the built-in list | Run `agy login`. The first request can take about a minute. |
| A narrated video says "not fully installed" | Run `setup\install.ps1` again and read what it says is still to do. |
| "ffmpeg not found" | Close and reopen the terminal or Antigravity after the installer adds FFmpeg. |
| Italian captions are a little off | Run `python setup\patch_plugin.py`. The first Italian video downloads a 145 MB speech model once. |
| The window doesn't open | Install Microsoft Edge or Chrome, or open the address it prints in any browser. |

## Updating

```powershell
cd "$HOME\ReelCraft"
git pull
powershell -ExecutionPolicy Bypass -File setup\install.ps1
```

Your settings, channels and videos are never touched by an update.
