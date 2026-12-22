# ReelCraft

A Windows desktop studio for making animated videos for YouTube, Shorts, Reels and TikTok. The writing (ideas,
scripts, weekly plans) is done by **Google Antigravity** using **your own Antigravity account**. Everything else
(voice, animation, captions, sound, thumbnails) runs free on your own PC.

## What it makes

| Group | Styles |
|---|---|
| Renders in about a minute | Line graph, Map route, Exploded view, Rising steps, Branching line, Flat space, Low-poly, Block build |
| Reels | Stick-figure explainer, 3D cartoon explainer |
| Funny videos | Stickman comedy skit, 3D "what if" chaos, Relatable POV skit, Talking animal comedy |
| Stick-figure long videos | 3 to 15 minute 16:9 chapter explainer |
| Stories and films | Short story reel, Short film |
| Documentaries | Documentary, Documentary short |
| Motivation | Motivation short, Motivation long, Stickman motivation |
| Long videos | Narrated explainer, Series episode, Motion graphics, Maths and science, Remotion video |

The three stick-figure styles (explainer, comedy skit, long explainer) use their own cartoon engine in `stickfig/`: Antigravity writes the script and draws every shot in code (sets, a recurring cast with expressive faces, pop-in labels, counters), each shot is checked and fixed before rendering, and the voice, music, sound effects and render run on your PC. Sound effects and ambience are real recordings from `library/` (all CC0 or public domain, licences in `library/licenses.json`); the music is composed in code. A 45 second short takes about 15 to 25 minutes, mostly the voice on the CPU.

Also:

- **Give me an idea**: a fresh viral-style idea, sized to the length you pick.
- **Italiano switch** (top bar): every script, on-screen text, caption, thumbnail and voiceover in Italian,
  with a free Italian voice (Sara or Nicola).
- **Channels and weeks**: plans a week of shorts for a channel (titles, descriptions, tags, captions, posting
  times), makes them one by one in the background, and can schedule them in YouTube Studio and Facebook using
  your own signed-in Chrome.
- **Antigravity side panel**: open ReelCraft inside the Antigravity IDE.

Voices are made offline with Kokoro-82M. Music and sound effects are generated in code, so they are copyright-free.

## Install

**With Antigravity (easiest):** open Antigravity, paste this repo's link and say:

> Install this app on my PC by following INSTALL.md. Don't sign in to anything for me.

**By hand:** see [INSTALL.md](INSTALL.md). In short:

```powershell
git clone <this repo's link> "$HOME\ReelCraft"
cd "$HOME\ReelCraft"
powershell -ExecutionPolicy Bypass -File setup\install.ps1
agy login
```

Then open **ReelCraft** from the Desktop.

## Your account, your quota

ReelCraft contains **no account, key or token**. It uses whoever is signed in to the Antigravity CLI (`agy`) on
the PC it runs on, so every idea and script uses **that person's** Antigravity quota. Check it with `agy usage`.
See [INSTALL.md](INSTALL.md#4-connect-your-own-accounts) for the details.

## Credits

Built on these free MIT-licensed projects, which the installer downloads:
[claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills),
[antigravity-animation-skill](https://github.com/omnieditxstudio-IT/antigravity-animation-skill) and
[kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx).
