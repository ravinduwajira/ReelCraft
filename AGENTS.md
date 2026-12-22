# Notes for AI agents (Antigravity and others) installing ReelCraft

The user wants ReelCraft installed on this Windows PC. Follow [INSTALL.md](INSTALL.md):

1. Check Python 3.11-3.13, Git and Node.js. If one is missing, tell the user what to install and where; don't
   install system software without asking.
2. Clone this repo to `%USERPROFILE%\ReelCraft` (unless the user picked another folder) and run, from that folder:
   `powershell -ExecutionPolicy Bypass -File setup\install.ps1`
   It is idempotent; show the user its "Still to do" list at the end.
3. If `agy` is missing, show the user the install command in INSTALL.md step 2 and let them run it.

Rules:

- **Never sign in for the user.** Accounts are personal. Tell the user to run `agy login` themselves, and to sign in
  to YouTube Studio and Facebook in their own Chrome if they want uploads. Don't type passwords, codes or tokens,
  and don't copy credentials from another place.
- **Don't add keys or tokens to this repo** (no `.env`, no API keys in code). ReelCraft uses the signed-in `agy`
  account of whoever runs it.
- Don't commit or push the user's private files: `settings.json`, `channels.json`, `.agy_bridge.json`, `.window/`,
  `studio/.chrome-aistudio-profile/`, `studio/profiles.json`, `studio/publish_queue.json` (all in `.gitignore`).

## How the app is laid out

| Path | What it is |
|---|---|
| `ReelCraft.pyw` | starts the local server and opens the app window |
| `server.py` | local HTTP server: styles, renders, ideas, settings (Italiano switch) |
| `reelcraft_engine.py` | narrated videos: script by `agy`, Kokoro voice, caption timing, scenes, mix, MP4, thumbnail |
| `antigravity_backend.py` | runs `agy -p` headless (no windows) |
| `ideas.py` | "Give me an idea" (Antigravity, with an offline idea list as fallback) |
| `weeks.py` | channels, weekly planning, the make queue and the upload agent |
| `web/index.html` | the whole UI |
| `studio/` | the bundled parts of the YouTube Animation Studio the engine needs |
| `mcp-app/` | the Antigravity side panel (an MCP app; `dist/` is prebuilt) |
| `setup/` | installer, plugin patch and the side panel's plugin manifest |
