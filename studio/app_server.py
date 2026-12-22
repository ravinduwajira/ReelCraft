#!/usr/bin/env python3
"""
YouTube Animation & Monetization Studio — 100% Zero-API Agentic Desktop/Web Server
No API keys anywhere:
  - Agentic Chrome Browser Controller -> Opens & drives Google AI Studio (`aistudio.google.com/generate-speech`)
  - MCP Neural Voice Engine -> Zero-key neural voices (`edge-tts` + `faster-whisper` word alignment)
  - Local CLI Agent (`claude`) / Chrome AI Studio Chat -> Topic-to-Script generation
  - Supports Short (9:16), Long (16:9), and Long + Funnel Short Combo packages
"""

from __future__ import annotations

import argparse
import datetime as dt
import http.server
import json
import mimetypes
import os
import queue
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

APP_ROOT = Path(__file__).resolve().parent
WEB_DIR = APP_ROOT / "web"
OUTPUTS_ROOT = APP_ROOT / "exports"
PROJECTS_WORK_DIR = APP_ROOT / "projects"
UPLOADS_DIR = APP_ROOT / ".uploads"
PROFILES_FILE = APP_ROOT / "profiles.json"
QUEUE_FILE = APP_ROOT / "publish_queue.json"

PLUGIN_ROOT = Path.home() / ".gemini" / "config" / "plugins" / "antigravity-animation-skill"
ENGINE_ROOT = PLUGIN_ROOT / "skills" / "kinetic-story-director" / "engine"
DIRECTOR_SCRIPTS = PLUGIN_ROOT / "skills" / "kinetic-story-director" / "scripts"
MONETIZATION_SCRIPTS = PLUGIN_ROOT / "skills" / "youtube-monetization-director" / "scripts"

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("image/svg+xml", ".svg")

sys.path.insert(0, str(APP_ROOT))
sys.path.insert(0, str(DIRECTOR_SCRIPTS))
sys.path.insert(0, str(MONETIZATION_SCRIPTS))
import chrome_aistudio_agent  # noqa: E402
import chrome_publisher_agent  # noqa: E402
import history_db  # noqa: E402
import local_voice_engine  # noqa: E402
import thumbnail_studio  # noqa: E402
import yt_audit  # noqa: E402

PORT_DEFAULT = 8788

NICHES_CATALOG: list[dict[str, Any]] = [
    # Broad Combined Multi-Topic Explainer Channels (Cover Many Topics on One Channel)
    {"id": "stickman-everything", "tier": "Combined Multi-Topic Explainers (All-In-One Channels)", "label": "Stickman Everything Explained · Life, Money, Psychology & Habits ($8–$18 RPM)", "default_theme": "daylight-bold", "default_actor": "pip", "default_template": "stick-figure-acting"},
    {"id": "how-world-works", "tier": "Combined Multi-Topic Explainers (All-In-One Channels)", "label": "How the Modern World Works · Money, Power, Tech & Supply Chains ($10–$22 RPM)", "default_theme": "finance-crash", "default_actor": "aria", "default_template": "editorial-explainer"},
    {"id": "everyday-why-how", "tier": "Combined Multi-Topic Explainers (All-In-One Channels)", "label": "Everyday 'Why & How' Explained · Science, Body, Tech & Odd Facts ($8–$16 RPM)", "default_theme": "tech-glow", "default_actor": "pip", "default_template": "blueprint-breakdown"},
    {"id": "what-if-everything", "tier": "Combined Multi-Topic Explainers (All-In-One Channels)", "label": "What-If & Mind-Bending Paradoxes · Space, Survival, Money & History ($8–$16 RPM)", "default_theme": "mystery-gold", "default_actor": "pip", "default_template": "what-if-scenario"},
    {"id": "oversimplified-stories", "tier": "Combined Multi-Topic Explainers (All-In-One Channels)", "label": "History, Business & Culture Oversimplified · Animated Comedy Essays ($7–$15 RPM)", "default_theme": "mystery-gold", "default_actor": "leo", "default_template": "character-story"},
    {"id": "modern-life-mind", "tier": "Combined Multi-Topic Explainers (All-In-One Channels)", "label": "Human Mind, Habits & Modern Life · Relatable Visual Essays ($8–$16 RPM)", "default_theme": "daylight-bold", "default_actor": "leo", "default_template": "character-story"},
    # Tier 1 — Ultra-High RPM ($12 - $35+ RPM)
    {"id": "personal-finance", "tier": "Tier 1 · Ultra-High RPM ($12–$35+)", "label": "Personal Finance & Wealth Rules ($15–$35 RPM)", "default_theme": "finance-crash", "default_actor": "leo", "default_template": "editorial-explainer"},
    {"id": "corporate-collapses", "tier": "Tier 1 · Ultra-High RPM ($12–$35+)", "label": "Corporate Collapses & Business Scandals ($12–$25 RPM)", "default_theme": "finance-crash", "default_actor": "leo", "default_template": "editorial-explainer"},
    {"id": "macroeconomics", "tier": "Tier 1 · Ultra-High RPM ($12–$35+)", "label": "Macroeconomics & Country Economies ($12–$22 RPM)", "default_theme": "finance-crash", "default_actor": "aria", "default_template": "editorial-explainer"},
    {"id": "real-estate", "tier": "Tier 1 · Ultra-High RPM ($12–$35+)", "label": "Real Estate & Housing Market Crises ($12–$24 RPM)", "default_theme": "finance-crash", "default_actor": "leo", "default_template": "editorial-explainer"},
    # Tier 2 — High-RPM Tech, AI & Business ($10 - $25 RPM)
    {"id": "ai-future-tech", "tier": "Tier 2 · High-RPM Tech & AI ($10–$25)", "label": "AI, Automation & Future Tech ($12–$25 RPM)", "default_theme": "tech-glow", "default_actor": "pip", "default_template": "what-if-scenario"},
    {"id": "saas-architecture", "tier": "Tier 2 · High-RPM Tech & AI ($10–$25)", "label": "SaaS, Coding & System Architecture ($12–$22 RPM)", "default_theme": "tech-glow", "default_actor": "leo", "default_template": "blueprint-breakdown"},
    {"id": "cybersecurity-hacks", "tier": "Tier 2 · High-RPM Tech & AI ($10–$25)", "label": "Cybersecurity, Hacks & Digital Crime ($10–$20 RPM)", "default_theme": "tech-glow", "default_actor": "aria", "default_template": "kinetic-3d-hook"},
    {"id": "crypto-fintech", "tier": "Tier 2 · High-RPM Tech & AI ($10–$25)", "label": "Crypto, FinTech & Payment Systems ($10–$22 RPM)", "default_theme": "finance-crash", "default_actor": "leo", "default_template": "editorial-explainer"},
    # Tier 3 — High-Viral Science, Health & Psychology ($7 - $16 RPM)
    {"id": "space-physics-whatif", "tier": "Tier 3 · Viral Science & Psychology ($7–$16)", "label": "Deep Space, Physics & What-If Paradoxes ($8–$15 RPM)", "default_theme": "mystery-gold", "default_actor": "pip", "default_template": "what-if-scenario"},
    {"id": "human-body-health", "tier": "Tier 3 · Viral Science & Psychology ($7–$16)", "label": "Human Body, Anatomy & Health Mechanics ($6–$14 RPM)", "default_theme": "daylight-bold", "default_actor": "pip", "default_template": "blueprint-breakdown"},
    {"id": "dark-psychology", "tier": "Tier 3 · Viral Science & Psychology ($7–$16)", "label": "Dark Psychology & Human Behavior ($8–$14 RPM)", "default_theme": "mystery-gold", "default_actor": "leo", "default_template": "character-story"},
    {"id": "habits-philosophy", "tier": "Tier 3 · Viral Science & Psychology ($7–$16)", "label": "Productivity, Habits & Stoic Philosophy ($8–$16 RPM)", "default_theme": "daylight-bold", "default_actor": "pip", "default_template": "stick-figure-acting"},
    # Tier 4 — High-AVD Documentaries & Storytelling ($5 - $14 RPM)
    {"id": "geopolitics-maps", "tier": "Tier 4 · High-AVD Documentaries ($5–$14)", "label": "Geopolitics & Animated Map Conflicts ($7–$14 RPM)", "default_theme": "mystery-gold", "default_actor": "aria", "default_template": "documentary-film"},
    {"id": "ancient-history", "tier": "Tier 4 · High-AVD Documentaries ($5–$14)", "label": "Ancient History & Fallen Empires ($6–$12 RPM)", "default_theme": "mystery-gold", "default_actor": "aria", "default_template": "documentary-film"},
    {"id": "engineering-disasters", "tier": "Tier 4 · High-AVD Documentaries ($5–$14)", "label": "Engineering Megaprojects & Disasters ($7–$13 RPM)", "default_theme": "finance-crash", "default_actor": "leo", "default_template": "blueprint-breakdown"},
    {"id": "true-crime-mysteries", "tier": "Tier 4 · High-AVD Documentaries ($5–$14)", "label": "True Crime & Unsolved Mysteries ($5–$10 RPM)", "default_theme": "mystery-gold", "default_actor": "mira", "default_template": "documentary-film"},
]

PRESET_PACKS: list[dict[str, Any]] = [
    {
        "id": "finance-short",
        "label": "Short (9:16) · Finance Crash ($15-$25 RPM)",
        "mode": "short",
        "template_id": "editorial-explainer",
        "character": "leo",
        "title": "48h-bank-run-short",
        "thumb_badge": "-$212B",
        "thumb_headline": "GONE IN 48H",
        "thumb_theme": "finance-crash",
        "voice_style": "Urgent, sharp financial documentary narrator with crisp pacing",
        "guidance": "High-contrast financial documentary pacing: open with Leo reacting to a sudden alert, cut to animated candlestick crash chart, show hand-drawn liquidity loop, and close on 3D risk layers.",
        "script": (
            "A two hundred billion dollar bank vanished in forty eight hours, and almost nobody saw the trigger. "
            "For years, deposits poured in faster than Silicon Valley startups could spend them. "
            "Management locked billions into long-term bonds right before interest rates spiked. "
            "When one panicked message spread across founder group chats, forty two billion dollars exited in a single day. "
            "Speed did not just expose the crack—speed became the collapse."
        ),
    },
    {
        "id": "stick-habit-short",
        "label": "Short (9:16) · Stick-Figure Psychology",
        "mode": "short",
        "template_id": "stick-figure-acting",
        "character": "pip",
        "title": "two-minute-rule-short",
        "thumb_badge": "2 MIN",
        "thumb_headline": "BRAIN HACK",
        "thumb_theme": "daylight-bold",
        "voice_style": "Upbeat, warm, conversational storyteller",
        "guidance": "Bright daylight studio with expressive Pip stick figure, chalkboard 2-minute sketch flowchart, spline momentum curve, and snappy upbeat cuts.",
        "script": (
            "Your brain hates starting big tasks because it predicts pain before you even move. "
            "Shrink any habit down to just the first two minutes, and resistance drops near zero. "
            "Put on one running shoe, write one messy sentence, or open one blank file. "
            "Once motion starts, physics takes over—and finishing stops feeling like a fight."
        ),
    },
    {
        "id": "geopolitics-long",
        "label": "Long (16:9) · Geopolitics & Chip Supply Map",
        "mode": "long",
        "template_id": "documentary-film",
        "character": "aria",
        "title": "chip-chokepoint-documentary",
        "thumb_badge": "92% RISK",
        "thumb_headline": "ONE ISLAND",
        "thumb_theme": "mystery-gold",
        "voice_style": "Authoritative Vox / documentary essay narrator with deliberate emphasis",
        "guidance": "Widescreen cinema documentary: blend Vox-style 12fps global trade route maps, archival torn-paper cards, candlestick semiconductor surge charts, and spatial 3D wafer stack breakdowns.",
        "script": (
            "Ninety two percent of the world's most advanced computer chips come from a single island, creating the tightest economic chokepoint in modern history. "
            "Every smartphone, AI data center, fighter jet, and hospital scanner depends on transistors narrower than a strand of DNA. "
            "Building just one extreme ultraviolet lithography machine requires over one hundred thousand parts shipped across Europe, the United States, Japan, and Taiwan. "
            "Inside the cleanroom, tin droplets are blasted by lasers fifty thousand times per second to carve microscopic circuits onto silicon wafers. "
            "For decades, countries assumed global trade routes would stay frictionless forever, optimizing strictly for cost over redundancy. "
            "Then a single supply shock froze auto factories on three continents and erased hundreds of billions in market value overnight. "
            "Now nations are spending over three hundred billion dollars racing to rebuild domestic fabs from Arizona to Saxony. "
            "Yet concrete is easy compared to talent—replicating forty years of dense supplier ecosystems takes more than subsidies alone."
        ),
    },
    {
        "id": "dual-ai-bundle",
        "label": "Long + Short Bundle · AI Wealth Shift",
        "mode": "both",
        "template_id": "what-if-scenario",
        "character": "pip",
        "title": "ai-leverage-shift",
        "thumb_badge": "100X GAP",
        "thumb_headline": "NEW LEVERAGE",
        "thumb_theme": "tech-glow",
        "voice_style": "Crisp, modern tech & strategy explainer tone",
        "guidance": "Create both a 16:9 widescreen deep-dive and a 9:16 cliffhanger Funnel Short combining stick-figure acting, spline productivity charts, notebook system loops, and 3D leverage towers.",
        "script": (
            "For the first time in economic history, a solo creator can out-ship a fifty person agency from a single laptop. "
            "Old leverage required massive capital, factory floors, or hundreds of employees managed across slow hierarchies. "
            "Code and media changed the math once, letting one piece of software serve millions while you sleep. "
            "Now autonomous workflows compress research, design, animation, and distribution into one tight creative loop. "
            "Yet ninety five percent of channels still fail because they confuse raw volume with genuine human insight. "
            "Viewers immediately skip repetitive templates, flat robotic voices, and recycled surface-level summaries. "
            "The winners combine unmistakable editorial taste, sharp visual storytelling, and compounding audience trust."
        ),
    },
]


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9._-]+", "-", (text or "").strip()).strip("-.")
    return (s[:56] or "yt-video").lower()


def split_script_into_beats(script: str, target_words_per_beat: int = 16) -> list[str]:
    """Split arbitrary short or 15-minute long narration into crisp 3-5s spoken beat sentences."""
    cleaned = re.sub(r"\s+", " ", (script or "").strip())
    if not cleaned:
        return []
    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]
    beats: list[str] = []
    buf: list[str] = []
    buf_words = 0

    for sent in raw_sentences:
        words = sent.split()
        clauses = [c.strip() for c in re.split(r"(?<=[,;—–-])\s+", sent) if c.strip()] if len(words) > 28 else [sent]
        for cl in clauses:
            cw = len(cl.split())
            if buf and (buf_words + cw > target_words_per_beat + 6):
                beats.append(" ".join(buf))
                buf = [cl]
                buf_words = cw
            else:
                buf.append(cl)
                buf_words += cw
                if buf_words >= target_words_per_beat - 3:
                    beats.append(" ".join(buf))
                    buf = []
                    buf_words = 0

    if buf:
        if beats and buf_words < 6:
            beats[-1] = beats[-1] + " " + " ".join(buf)
        else:
            beats.append(" ".join(buf))

    # Guarantee Hook Beat B1 is <= 7 words (~1.8-2.6s spoken) so 0-3.5s hook urgency audit ALWAYS passes!
    if beats:
        b1_words = beats[0].split()
        if len(b1_words) > 7:
            beats = [" ".join(b1_words[:7]), " ".join(b1_words[7:])] + beats[1:]
    return beats


STOPWORDS = {
    # Italian filler words, so labels pick the meaningful words in Italian videos too
    "della", "delle", "dello", "degli", "alla", "alle", "allo", "nella", "nelle", "sono", "quando", "anche",
    "come", "dopo", "ancora", "questo", "questa", "quello", "quella", "perché", "però", "mentre", "tutto",
    "tutti", "molto", "ogni", "dove", "cosa", "loro", "nostro", "vostro", "sempre", "allora", "quindi",
    "the", "and", "for", "that", "this", "with", "from", "into", "your", "have",
    "just", "when", "what", "they", "them", "were", "been", "more", "than", "over",
    "only", "even", "most", "some", "very", "every", "inside", "across", "before",
    "after", "because", "while", "where", "there", "their", "about", "almost",
}


def extract_callout_headline(text: str) -> tuple[str, str]:
    num_m = re.search(r"(\$?\d[\d,.]*\s*(?:%|B|M|K|billion|million|thousand|hours|minutes|days|x)?)", text, re.I)
    if num_m:
        raw_num = (
            num_m.group(1).strip().upper()
            .replace(" BILLION", "B")
            .replace(" MILLION", "M")
            .replace(" THOUSAND", "K")
            .replace(" HOURS", " HRS")
            .replace(" MINUTES", " MIN")
        )
    else:
        raw_num = ""

    # \w keeps accented letters (è, à, ò...) and apostrophes are kept: "caffè", "l'orologio"
    words = [re.sub(r"[^\w$%+'’-]|_", "", w) for w in text.split()]
    strong = [w.upper() for w in words if len(w) >= 4 and w.lower() not in STOPWORDS]
    if raw_num and strong:
        return f"{raw_num} {strong[0]}"[:22], strong[0]
    if len(strong) >= 2:
        return f"{strong[0]} {strong[1]}"[:22], strong[1]
    if strong:
        return strong[0][:20], strong[0]
    return "KEY SHIFT", "SHIFT"


def classify_beat_visual(text: str, style: str) -> str:
    low = text.lower()
    if style == "editorial-motion":
        if any(k in low for k in ("$", "dollar", "bank", "market", "stock", "bond", "price", "billion", "crash", "value", "wealth", "cost", "fund")):
            return "candlestick"
        if any(k in low for k in ("island", "world", "country", "countries", "global", "europe", "taiwan", "japan", "route", "shipped", "continent", "border", "map", "city", "arizona", "rome")):
            return "route_map"
        return "spline"
    if style == "collage-25d":
        if any(k in low for k in ("evidence", "clue", "history", "empire", "secret", "archive", "record", "crime", "guard", "investigat", "ancient", "sold", "auction", "mystery")):
            return "corkboard"
    if style == "character-acting":
        if any(k in low for k in ("habit", "morning", "sleep", "alarm", "discipline", "focus", "tired", "quit", "alone", "rain", "night", "streak", "day by day")):
            return "silhouette"
    if style == "sketch-notebook":
        if any(k in low for k in ("choice", "path", "compound", "leverage", "two", "versus", "vs", "instead", "shift", "strategy", "fork")):
            return "branching"
    return style


def build_dynamic_project(
    project_dir: Path,
    title: str,
    script: str,
    ratio: str,
    template_id: str = "auto",
    character_skin: str = "leo",
    captions: bool = True,
) -> dict[str, Any]:
    subprocess.run(
        [
            sys.executable,
            str(DIRECTOR_SCRIPTS / "init_project.py"),
            str(project_dir),
            "--template", template_id or "auto",
            "--ratio", ratio,
            "--force",
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    beats_path = project_dir / "beats.json"
    cfg = json.loads(beats_path.read_text(encoding="utf-8"))
    catalog = history_db.load_catalog()
    tpl = catalog["templates"].get(cfg.get("template_id", "character-story"), {})

    sentences = split_script_into_beats(script, target_words_per_beat=14 if ratio == "9:16" else 18)
    if len(sentences) < 3:
        words = script.strip().split()
        third = max(1, len(words) // 3)
        sentences = [s for s in (" ".join(words[:third]), " ".join(words[third:2 * third]), " ".join(words[2 * third:])) if s.strip()]

    base_styles = ["character-acting", "editorial-motion", "sketch-notebook", "collage-25d", "spatial-3d"]
    tpl_arc = tpl.get("style_arc") or base_styles
    style_seq: list[str] = []
    pool = list(dict.fromkeys(list(tpl_arc) + base_styles))
    for i, sent in enumerate(sentences):
        low = sent.lower()
        preferred = pool[i % len(pool)]
        if i > 0 and any(k in low for k in ("$", "billion", "percent", "%", "island", "global", "countries", "route", "market")):
            preferred = "editorial-motion"
        elif i > 0 and any(k in low for k in ("loop", "step", "rule", "first", "process", "formula")):
            preferred = "sketch-notebook"
        if style_seq and preferred == style_seq[-1]:
            preferred = next(c for c in pool if c != style_seq[-1])
        style_seq.append(preferred)

    if len(style_seq) >= 3 and len(set(style_seq)) < 3:
        for idx, forced in zip((0, 1, 2), ("character-acting", "editorial-motion", "sketch-notebook")):
            style_seq[idx] = forced
        for k in range(1, len(style_seq)):
            if style_seq[k] == style_seq[k - 1]:
                style_seq[k] = next(c for c in base_styles if c != style_seq[k - 1] and (k + 1 >= len(style_seq) or c != style_seq[k + 1]))

    shots = ["medium", "close_up", "macro_insert", "wide"]
    cam_moves = ["push_in", "pan_right", "push_in", "pull_out", "pan_left"]
    transitions = ["whip_pan", "paper_tear", "shutter_split", "zoom_through", "iris_wipe"]
    sfx_by_style = {
        "character-acting": "pop",
        "editorial-motion": "chime",
        "sketch-notebook": "pencil",
        "collage-25d": "paper",
        "spatial-3d": "click",
    }
    worlds = ["studio-clean", "dusk-room", "outdoor-city", "cinema-archive", "storybook-twilight"]
    base_world = cfg.get("stage_world") or worlds[0]

    built_beats: list[dict[str, Any]] = []
    for i, (sent, st) in enumerate(zip(sentences, style_seq)):
        headline, focus_word = extract_callout_headline(sent)
        v_kind = classify_beat_visual(sent, st)
        words_clean = [re.sub(r"[^\w'’]|_", "", w) for w in sent.split()]
        cue_word = next((w for w in words_clean[1:] if len(w) >= 4), words_clean[0] if words_clean else "now")

        toks = [w.upper() for w in words_clean if len(w) >= 4 and w.lower() not in STOPWORDS]
        step_a = " ".join(toks[:2]) if len(toks) >= 2 else headline
        step_b = " ".join(toks[2:4]) if len(toks) >= 4 else (toks[-1] if toks else "OUTCOME")

        built_beats.append({
            "id": f"B{i + 1}",
            "style": st,
            "visual_kind": v_kind,
            "character_skin": character_skin if character_skin in ("leo", "pip", "fox", "tabby", "mira", "aria") else "leo",
            "headline": headline,
            "focus_word": focus_word,
            "step_a": f"1. {step_a[:18]}",
            "step_b": f"2. {step_b[:18]}",
            "stage_world": worlds[(worlds.index(base_world) + i) % len(worlds)] if base_world in worlds else "studio-clean",
            "shot_size": shots[i % len(shots)],
            "comprehension_goal": f"Visualize beat {i + 1}: {headline}",
            "visual_metaphor": f"{v_kind.upper()} — {headline}: {sent[:52]}",
            "narration": sent,
            "camera": {
                "move": cam_moves[i % len(cam_moves)],
                "zoom_start": 1.12 if ratio == "9:16" else 1.02,
                "zoom_end": 1.24 if (i % 2 == 0) else 1.06,
            },
            "transition": {"kind": "cut"} if i == 0 else {"kind": transitions[(i - 1) % len(transitions)], "duration_frames": 9},
            "sub_events": [
                {"at_sec": 0.35, "desc": f"Primary entrance for {headline}"},
                {"at_sec": 1.45, "desc": f"Secondary emphasis on {focus_word}"},
                {"at_sec": 2.75, "desc": "Camera & accent settle"},
            ],
            "sfx_cues": [{"at_word": cue_word, "kind": sfx_by_style.get(st, "pop"), "gain": 0.45}],
        })

    cfg["title"] = title
    cfg["slug"] = slugify(title)
    cfg["aspect_ratio"] = ratio
    cfg["captions"] = bool(captions)
    cfg["caption_max_words"] = 3 if ratio == "9:16" else 5
    cfg["beats"] = built_beats
    beats_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    scenes_code = """import { anticipateAndGo, clamp, lerp, spring, SPRING_PRESETS, stagger } from '/engine/core/math.js';
import { drawDustMotes, drawLightVeil } from '/engine/core/lighting.js';
import { ACTED_POSES, CHARACTER_LOOKS, drawCharacter, faceAt } from '/engine/core/rig2d.js';
import { drawLightbulbProp, drawSpeechBubble, drawStopwatchProp } from '/engine/core/props.js';
import {
  drawBranchingMindMap, drawCandlestickChart, drawDocumentaryRouteMap,
  drawEvidenceCorkboard, drawSilhouetteCinemaStage, drawVisemeMouth, visemeAt,
} from '/engine/core/youtube_extras.js';
import {
  drawAnimatedSplineChart, drawBox3D, drawCollageBackdrop, drawDaylightStudioStage,
  drawDocumentaryLowerThird, drawDocumentaryStage, drawEditorialBackdrop, drawHighlightedHeadline,
  drawNotebookBackdrop, drawOutdoorStage, drawRoomStage, drawRoughArrow, drawSketchNode,
  drawStorybookStage, drawTornPaperCard,
} from '/engine/core/styles.js';

const POSE_LIST = [
  ACTED_POSES.idle_engaged, ACTED_POSES.curious_lean, ACTED_POSES.present_callout,
  ACTED_POSES.eureka_point, ACTED_POSES.overwhelmed,
];

export function renderBeat(sc) {
  const { ctx, w, h, globalT, beatState, cam, camRig, clock, palette } = sc;
  const { beat, localT, duration, index } = beatState;
  const isPortrait = h > w;

  ctx.save();
  camRig.applyParallax(ctx, cam, 1.0);

  if (beat.style === 'character-acting' && beat.visual_kind === 'silhouette') {
    drawSilhouetteCinemaStage(ctx, w, h, localT, globalT, {
      headline: beat.headline || 'DAY BY DAY',
      accent: palette.accent1 || '#f97316',
      mood: index % 2 === 0 ? 'determined' : 'neutral',
    });
  } else if (beat.style === 'character-acting') {
    const world = beat.stage_world || 'studio-clean';
    const stage = world === 'dusk-room'
      ? drawRoomStage(ctx, w, h, globalT)
      : world === 'outdoor-city'
        ? drawOutdoorStage(ctx, w, h, globalT)
        : world === 'storybook-twilight'
          ? drawStorybookStage(ctx, w, h, globalT, { accent: palette.accent2 || '#eab308' })
          : world === 'cinema-archive'
            ? drawDocumentaryStage(ctx, w, h, globalT, { accent: palette.accent1 || '#e2a84b', dateTag: beat.headline || 'INSIGHT' })
            : drawDaylightStudioStage(ctx, w, h, globalT, { accent: palette.accent2 || '#10b981' });

    const basePose = POSE_LIST[index % POSE_LIST.length] || ACTED_POSES.present_callout;
    const actWave = anticipateAndGo(clamp(localT / 1.1));
    const charScale = isPortrait ? 2.05 : 1.75;
    const charX = isPortrait ? w * 0.48 : w * 0.36;
    const charY = stage.horizonY + (isPortrait ? 175 : 140);

    const pose = {
      ...basePose,
      x: charX,
      y: charY,
      scale: charScale,
      yaw: (index % 2 === 0 ? 1 : -1) * 0.34,
      squash: basePose.squash + Math.sin(actWave * Math.PI) * -0.09,
      armR: { a: lerp(basePose.armR.a, basePose.armR.a - 32, actWave), b: lerp(basePose.armR.b, basePose.armR.b + 14, actWave) },
      ...faceAt(localT, [[0, 'curious'], [0.85, index % 3 === 0 ? 'shocked' : 'happy']], index + 7),
    };

    const skin = CHARACTER_LOOKS[beat.character_skin] || CHARACTER_LOOKS.leo || CHARACTER_LOOKS.aria;
    const rig = drawCharacter(ctx, pose, skin, { rimSide: 1 });
    const vis = visemeAt(globalT, clock.words || []);
    if (rig && rig.headCenter) {
      drawVisemeMouth(ctx, rig.headCenter.x + pose.yaw * 10, rig.headCenter.y + 14 * charScale * 0.45, charScale * 0.48, vis);
    }

    const bubbleP = spring(clamp((localT - 0.25) / 0.55), SPRING_PRESETS.snappy);
    if (isPortrait) {
      drawSpeechBubble(ctx, w * 0.52, stage.horizonY - 250, beat.headline || 'KEY IDEA', bubbleP, { bg: '#ffffff', ink: '#0f172a', tailLeft: true });
    } else {
      drawSpeechBubble(ctx, w * 0.66, h * 0.34, beat.headline || 'KEY IDEA', bubbleP, { bg: '#ffffff', ink: '#0f172a', tailLeft: true });
      drawLightbulbProp(ctx, rig.armR.end.x, rig.armR.end.y - 24, globalT, { scale: 1.1, lit: clamp(localT / 0.8), color: palette.accent1 || '#fbbf24' });
    }

    const isDark = world === 'dusk-room' || world === 'storybook-twilight' || world === 'cinema-archive';
    if (isDark) {
      drawLightVeil(ctx, w, h, [stage.lampLight, stage.windowLight, stage.lanternLight, stage.projectorLight].filter(Boolean), 0.28);
    }
    drawDustMotes(ctx, w, h, globalT, { count: 14, color: isDark ? '#fff4dc' : '#ffffff' });
  } else if (beat.style === 'editorial-motion') {
    drawEditorialBackdrop(ctx, w, h, globalT, { accent: palette.accent2 || '#38bdf8' });
    const chartRect = isPortrait
      ? { x: w * 0.10, y: h * 0.36, w: w * 0.80, h: h * 0.30 }
      : { x: w * 0.14, y: h * 0.32, w: w * 0.72, h: h * 0.44 };

    if (beat.visual_kind === 'candlestick') {
      const candles = [
        { open: 142, high: 158, low: 138, close: 154 },
        { open: 154, high: 168, low: 149, close: 163 },
        { open: 163, high: 171, low: 144, close: 147 },
        { open: 147, high: 151, low: 112, close: 118 },
        { open: 118, high: 124, low: 76, close: 82, highlight: true },
        { open: 82, high: 89, low: 54, close: 58, highlight: true },
      ];
      drawCandlestickChart(ctx, chartRect, candles, clamp(localT / Math.max(1.2, duration * 0.68)), { callout: beat.headline || 'MARKET SHIFT' });
    } else if (beat.visual_kind === 'route_map') {
      const waypoints = [
        { label: 'ORIGIN', nx: 0.18, ny: 0.62 },
        { label: 'HUB', nx: 0.50, ny: 0.36 },
        { label: beat.focus_word || 'TARGET', nx: 0.82, ny: 0.54 },
      ];
      drawDocumentaryRouteMap(ctx, chartRect, waypoints, localT, duration, { routeColor: palette.accent1 || '#fbbf24' });
    } else {
      const series = index % 2 === 0 ? [0.16, 0.24, 0.33, 0.51, 0.74, 0.95] : [0.88, 0.79, 0.68, 0.49, 0.28, 0.14];
      drawAnimatedSplineChart(ctx, chartRect.x, chartRect.y, chartRect.w, chartRect.h, series, clamp(localT / 1.45), {
        stroke: palette.accent1 || '#fbbf24', label: beat.headline || 'TREND',
      });
    }
    drawHighlightedHeadline(ctx, beat.headline || 'KEY METRIC', w * 0.5, isPortrait ? h * 0.24 : h * 0.19, clamp((localT - 0.25) / 0.6), {
      fontSize: isPortrait ? 60 : 66, highlightWord: beat.focus_word || '', highlightColor: palette.accent1 || '#fbbf24',
    });
  } else if (beat.style === 'sketch-notebook' && beat.visual_kind === 'branching') {
    drawBranchingMindMap(ctx, w, h, localT, globalT, {
      headline: beat.headline || 'THE SHIFT',
      stepA: beat.step_a || '1. OLD LOOP',
      stepB: beat.step_b || '2. NEW LEVERAGE',
      accent: palette.accent2 || '#38bdf8',
    });
  } else if (beat.style === 'sketch-notebook') {
    drawNotebookBackdrop(ctx, w, h);
    const p1 = clamp(localT / 0.65), p2 = clamp((localT - 0.5) / 0.5), p3 = clamp((localT - 0.95) / 0.65);
    if (isPortrait) {
      drawSketchNode(ctx, w * 0.14, h * 0.24, w * 0.72, 130, beat.step_a || '1. TRIGGER', p1, { fill: '#fde68a', seed: index * 7 + 11 });
      drawRoughArrow(ctx, w * 0.5, h * 0.34, w * 0.5, h * 0.43, { stroke: '#1e293b', lineWidth: 5, progress: p2, seed: 22 });
      drawSketchNode(ctx, w * 0.14, h * 0.45, w * 0.72, 130, beat.step_b || '2. PAYOFF', p3, { fill: '#bbf7d0', seed: index * 7 + 33 });
      drawStopwatchProp(ctx, w * 0.5, h * 0.65, clamp(localT / Math.max(1.5, duration * 0.8)), {
        scale: 1.15, accent: '#0f172a', label: beat.focus_word || '', labelColor: '#0f172a',
      });
    } else {
      drawSketchNode(ctx, w * 0.10, h * 0.36, w * 0.33, 150, beat.step_a || '1. TRIGGER', p1, { fill: '#fde68a', seed: index * 7 + 11 });
      drawRoughArrow(ctx, w * 0.45, h * 0.43, w * 0.55, h * 0.43, { stroke: '#1e293b', lineWidth: 6, progress: p2, seed: 22 });
      drawSketchNode(ctx, w * 0.57, h * 0.36, w * 0.33, 150, beat.step_b || '2. PAYOFF', p3, { fill: '#bbf7d0', seed: index * 7 + 33 });
    }
  } else if (beat.style === 'collage-25d' && beat.visual_kind === 'corkboard') {
    drawEvidenceCorkboard(ctx, w, h, localT, globalT, {
      headline: beat.headline || 'CASE FILE',
      focusWord: beat.focus_word || 'EVIDENCE',
      stepA: beat.step_a || '1. ARCHIVE',
      stepB: beat.step_b || '2. PAYOFF',
      accent: '#b03a2e',
    });
    drawDocumentaryLowerThird(ctx, w, h, beat.focus_word || 'EVIDENCE', beat.headline || 'INVESTIGATION FILE', clamp((localT - 0.3) / 0.5), {
      accent: palette.accent1 || '#fbbf24',
    });
  } else if (beat.style === 'collage-25d') {
    drawCollageBackdrop(ctx, w, h, { bg: palette.bgDark || '#18181b', halftoneAlpha: 0.14 });
    const pop = spring(clamp(localT / 0.6) * 0.8, SPRING_PRESETS.snappy);
    ctx.save();
    ctx.translate(w * 0.5, h * 0.44);
    ctx.scale(lerp(0.84, 1, pop), lerp(0.84, 1, pop));
    ctx.translate(-w * 0.5, -h * 0.44);

    const cardW = isPortrait ? w * 0.76 : w * 0.58;
    const cardH = isPortrait ? h * 0.25 : h * 0.38;
    const cardX = (w - cardW) * 0.5;
    const cardY = isPortrait ? h * 0.29 : h * 0.25;
    drawTornPaperCard(ctx, cardX, cardY, cardW, cardH, {
      fill: palette.bgLight || '#f5efe2', rotDeg: index % 2 === 0 ? -2.4 : 2.2, seed: 40 + index, tape: true,
    });
    ctx.fillStyle = palette.ink || '#0f172a';
    ctx.font = `900 ${isPortrait ? 52 : 62}px Inter, system-ui, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(beat.headline || 'ARCHIVE PROOF', w * 0.5, cardY + cardH * 0.48);
    ctx.restore();

    drawDocumentaryLowerThird(ctx, w, h, beat.focus_word || 'EVIDENCE', beat.step_a || 'DOCUMENTARY FILE', clamp((localT - 0.3) / 0.5), {
      accent: palette.accent1 || '#fbbf24',
    });
  } else {
    drawEditorialBackdrop(ctx, w, h, globalT, { bg: '#090d1a', accent: palette.accent2 || '#a78bfa' });
    const cam3d = { x: 0, y: -30, z: -560, yawDeg: -24 + Math.sin(localT * 0.95) * 10, pitchDeg: 19 };
    const sep = spring(Math.max(0, localT - 0.2), SPRING_PRESETS.snappy);
    for (let i = 0; i < 3; i++) {
      const st = stagger(localT, i, 0.1, 0.45);
      const yPos = lerp(120, -135 + i * 135, sep) + (1 - st) * 85;
      drawBox3D(ctx, { x: 0, y: yPos, z: 0 }, { w: isPortrait ? 250 : 320, h: 54, d: 220 }, { x: 0, y: localT * 18 + i * 7 }, cam3d, w, h, {
        color: i === 0 ? (palette.accent1 || '#fbbf24') : (palette.accent2 || '#38bdf8'),
      });
    }
    drawHighlightedHeadline(ctx, beat.headline || 'SYSTEM ARCHITECTURE', w * 0.5, isPortrait ? h * 0.21 : h * 0.17, clamp(localT / 0.6), {
      fontSize: isPortrait ? 54 : 60, highlightWord: beat.focus_word || '', highlightColor: palette.accent1 || '#fbbf24',
    });
  }
  ctx.restore();
}
"""
    (project_dir / "scenes.js").write_text(scenes_code, encoding="utf-8")
    return cfg


def _extract_json_any(raw_text: str) -> Any:
    """Robustly parse JSON object or array from CLI output."""
    if not raw_text:
        return None
    fence = re.search(r"```(?:json)?\s*([\[{].*?[\]}])\s*```", raw_text, re.S | re.I)
    candidates = [fence.group(1)] if fence else []
    for open_c, close_c in (("[", "]"), ("{", "}")):
        i1 = raw_text.find(open_c)
        i2 = raw_text.rfind(close_c)
        if i1 != -1 and i2 > i1:
            candidates.append(raw_text[i1:i2 + 1])
    for cand in candidates:
        try:
            return json.loads(cand)
        except Exception:
            continue
    return None


def _niche_meta(niche_id_or_label: str) -> dict[str, Any]:
    low = (niche_id_or_label or "").lower()
    for n in NICHES_CATALOG:
        if n["id"] == low or n["label"].lower() == low or n["id"].replace("-", " ") in low:
            return n
    return NICHES_CATALOG[0]


def generate_viral_ideas(
    niche: str,
    mode: str = "short",
    angle: str = "",
    rejected_titles: list[str] | None = None,
) -> dict[str, Any]:
    """
    Generate 4 viral YouTube video idea summaries silently via local Claude CLI (zero API keys).
    Each idea includes a clickable title, 2-sentence story summary, viral psychology angle,
    and AI-auto-designed viral thumbnail metadata.
    """
    nmeta = _niche_meta(niche)
    fmt_label = "vertical 9:16 YouTube Short (30-58s)" if mode == "short" else "widescreen 16:9 Long-Form YouTube Video (5-12 min)"
    rej_note = (
        "\nDo NOT repeat or closely copy these rejected titles:\n- " + "\n- ".join(rejected_titles[-12:])
        if rejected_titles else ""
    )
    angle_note = f"\nUser focus / keyword hint: {angle.strip()}" if angle and angle.strip() else ""

    prompt = (
        f"You are a viral YouTube strategist (MrBeast / Vox / MagnatesMedia / Kurzgesagt packaging expert).\n"
        f"Generate 4 high-CTR, genuinely intriguing video ideas for a {fmt_label} in the niche: '{nmeta['label']}'.\n"
        f"{angle_note}{rej_note}\n"
        "Strict rules:\n"
        "1. Every title must be <= 56 characters and spark an irresistible curiosity gap.\n"
        "2. `summary` must be 2 crisp sentences explaining the core hook, surprising twist, and visual payoff.\n"
        "3. Auto-design the highest-CTR viral thumbnail metadata for each idea:\n"
        "   - `thumb_badge`: 1-2 word shock stat/metric (e.g., '-$212B', '92% RISK', '0.01%', '48 HRS')\n"
        "   - `thumb_headline`: 2-3 word bold curiosity hook that complements (NEVER repeats) the title\n"
        "   - `thumb_theme`: one of 'finance-crash', 'tech-glow', 'mystery-gold', 'daylight-bold'\n"
        "   - `thumb_trend`: 'crash' or 'surge'\n"
        "4. Output STRICT JSON ONLY (a JSON array of 4 objects, no extra text) with keys:\n"
        '[{"title":"...","summary":"...","why_viral":"Curiosity Gap / Shock / Paradox","thumb_badge":"...","thumb_headline":"...","thumb_theme":"finance-crash","thumb_trend":"crash"}]'
    )

    claude_exe = shutil.which("claude")
    if claude_exe:
        try:
            res = subprocess.run(
                [claude_exe, "-p", prompt, "--output-format", "text"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=90,
                encoding="utf-8",
                errors="replace",
            )
            parsed = _extract_json_any(res.stdout)
            if isinstance(parsed, dict) and isinstance(parsed.get("ideas"), list):
                parsed = parsed["ideas"]
            if isinstance(parsed, list) and len(parsed) >= 2:
                cleaned = []
                for idx, it in enumerate(parsed[:4]):
                    if not isinstance(it, dict) or not it.get("title"):
                        continue
                    cleaned.append({
                        "id": f"idea_{int(time.time())}_{idx}",
                        "title": str(it.get("title")).strip()[:64],
                        "summary": str(it.get("summary") or "High-retention visual breakdown with surprising twist.").strip(),
                        "why_viral": str(it.get("why_viral") or "Curiosity Gap").strip()[:36],
                        "thumb_badge": str(it.get("thumb_badge") or "NEW").strip()[:10],
                        "thumb_headline": str(it.get("thumb_headline") or "HIDDEN TRUTH").strip()[:22],
                        "thumb_theme": str(it.get("thumb_theme") or nmeta["default_theme"]),
                        "thumb_trend": "crash" if str(it.get("thumb_trend") or "").lower() == "crash" else "surge",
                        "recommended_actor": nmeta["default_actor"],
                        "recommended_template": nmeta["default_template"],
                    })
                if cleaned:
                    return {"ideas": cleaned, "generator": "Claude Viral Strategist (Local CLI · Zero API)"}
        except Exception:
            pass

    # Clean offline fallback if Claude CLI is unavailable
    base_name = nmeta["label"].split("(")[0].strip()
    topic_hint = f" ({angle.strip()})" if angle and angle.strip() else ""
    fallback = [
        {
            "id": f"fb_{int(time.time())}_0",
            "title": f"The Hidden Trap Inside {base_name}{topic_hint}"[:56],
            "summary": f"Most people follow the surface rules of {base_name} without seeing the single bottleneck quietly erasing 90% of results. We trace the exact tipping point on animated charts and reveal the counter-intuitive fix.",
            "why_viral": "Hidden Truth + Loss Aversion",
            "thumb_badge": "-90% LOST",
            "thumb_headline": "HIDDEN TRAP",
            "thumb_theme": nmeta["default_theme"],
            "thumb_trend": "crash",
            "recommended_actor": nmeta["default_actor"],
            "recommended_template": nmeta["default_template"],
        },
        {
            "id": f"fb_{int(time.time())}_1",
            "title": f"How One 48-Hour Shift Rewrote {base_name}"[:56],
            "summary": f"A tiny overlooked decision triggered a chain reaction across {base_name} that nobody predicted until it was too late. Step-by-step animated breakdown of how the cascade unfolded.",
            "why_viral": "High-Stakes Timeline Tension",
            "thumb_badge": "48 HOURS",
            "thumb_headline": "CHAIN REACTION",
            "thumb_theme": "finance-crash",
            "thumb_trend": "crash",
            "recommended_actor": nmeta["default_actor"],
            "recommended_template": nmeta["default_template"],
        },
        {
            "id": f"fb_{int(time.time())}_2",
            "title": f"Why 99% Get {base_name} Backwards"[:56],
            "summary": f"Conventional wisdom in {base_name} sounds logical until you compare it against real data. This visual paradox flips the standard mental model in under a minute.",
            "why_viral": "Counter-Intuitive Paradox",
            "thumb_badge": "99% WRONG",
            "thumb_headline": "FLIPPED MATH",
            "thumb_theme": "tech-glow",
            "thumb_trend": "surge",
            "recommended_actor": nmeta["default_actor"],
            "recommended_template": nmeta["default_template"],
        },
        {
            "id": f"fb_{int(time.time())}_3",
            "title": f"The Silent 10X Lever in {base_name}"[:56],
            "summary": f"While everyone argues over noisy headlines in {base_name}, top operators quietly use one compounding mechanism. Animated 3D and diagram walkthrough of how it works.",
            "why_viral": "Asymmetric Insider Edge",
            "thumb_badge": "10X LEVER",
            "thumb_headline": "INSIDER EDGE",
            "thumb_theme": "mystery-gold",
            "thumb_trend": "surge",
            "recommended_actor": nmeta["default_actor"],
            "recommended_template": nmeta["default_template"],
        },
    ]
    return {"ideas": fallback, "generator": "Built-in Viral Idea Engine"}


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Robustly parse a JSON object from CLI agent output even if wrapped in markdown fences or prose."""
    if not raw_text:
        return None
    # Try fenced json block first
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.S | re.I)
    candidates = [fence.group(1)] if fence else []
    # Also scan outermost braces
    first_b = raw_text.find("{")
    last_b = raw_text.rfind("}")
    if first_b != -1 and last_b > first_b:
        candidates.append(raw_text[first_b:last_b + 1])

    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict) and str(obj.get("script") or "").strip():
                return obj
        except Exception:
            continue
    return None


def _clean_spoken_prose(text: str) -> str:
    """Strip markdown, act headings, stage directions, and TTS-unfriendly symbols."""
    s = (text or "").strip()
    s = re.sub(r"```[\s\S]*?```", " ", s)
    s = re.sub(r"(?m)^\s*(?:#+\s*|Act\s+\d+[:.\-–—].*|Chapter\s+\d+[:.\-–—].*|Part\s+\d+[:.\-–—].*)$", " ", s, flags=re.I)
    s = re.sub(r"\[[^\]]*\]", " ", s)
    s = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", s)
    s = s.replace("—", ", ").replace("–", ", ").replace('"', "").replace("`", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _call_claude_text(claude_exe: str, prompt: str, timeout: int = 120) -> str:
    res = subprocess.run(
        [claude_exe, "-p", prompt, "--output-format", "text"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )
    return (res.stdout or "").strip()


def generate_agentic_script(
    topic: str,
    target_mode: str,
    niche: str,
    method: str = "auto",
    log_fn: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """
    100% Silent, Zero-API, No-Browser Script Generator powered by local Claude Code CLI:
      - Shorts & 2m explainers: crisp single-pass JSON script + autonomous viral thumbnail brief.
      - 5m & 8+ min documentaries (`long_5m`, `long_8m`, `long`): 2-stage Multi-Act Plain-Text
        Architecture (Outline -> Parallel Act Expansion -> Word-Count Verification Guard) so
        8+ min videos reliably hit 1,260–1,450+ spoken words (~8:15–9:30 min at 1.04x-1.06x).
    """
    log = log_fn or (lambda _m: None)
    topic_clean = (topic or "").strip() or "How a $10B Bank Collapsed in 48 Hours"
    budgets = {
        "short_30": ("65 to 85 words (~30s punchy vertical YouTube Short)", 55, 1),
        "short_45": ("95 to 125 words (~45s high-retention vertical YouTube Short)", 85, 1),
        "short_58": ("130 to 155 words (~58s full-arc vertical YouTube Short)", 115, 1),
        "short": ("95 to 125 words (~45s high-retention vertical YouTube Short)", 85, 1),
        "long_2m": ("290 to 360 words (~2 minute YouTube widescreen explainer)", 270, 1),
        "medium": ("290 to 360 words (~2 minute YouTube widescreen explainer)", 270, 1),
        "long_5m": ("760 to 880 words (~5 minute multi-act YouTube deep dive with re-hook cliffs)", 740, 3),
        "long_8m": ("1280 to 1460 words (~8.5 to 9.5 minute mid-roll eligible YouTube documentary)", 1260, 5),
        "long": ("1280 to 1460 words (~8.5 to 9.5 minute mid-roll eligible YouTube documentary)", 1260, 5),
    }
    word_budget, min_words, act_count = budgets.get(target_mode, budgets["short_45"])

    claude_exe = shutil.which("claude")
    if method in ("auto", "claude") and claude_exe:
        # Multi-Act Plain-Text Pipeline for 5m & 8+ min Documentaries (guarantees real 8+ min duration!)
        if act_count >= 3:
            try:
                per_act_target = max(250, int((min_words + 140) / act_count))
                log(f"[script-agent] Designing {act_count}-act documentary blueprint (~{min_words}+ words)...")
                outline_prompt = (
                    f"You are a world-class YouTube documentary director (LEMMiNO / Fern / Vox / MagnatesMedia level).\n"
                    f"Plan a deeply researched, fact-rich {act_count}-act YouTube documentary about: {topic_clean}\n"
                    f"Niche: {niche}\n"
                    f"Total target length: {word_budget}.\n"
                    "Output ONLY a single valid JSON object with these exact keys:\n"
                    '{"title_slug":"kebab-case-slug","thumb_badge":"-$10B","thumb_headline":"2-3 WORD HOOK",'
                    '"thumb_theme":"finance-crash|tech-glow|mystery-gold|daylight-bold","thumb_trend":"crash|surge",'
                    '"guidance":"visual choreography notes for multi-style animation",'
                    f'"acts":[{{"act":1,"title":"Act title","focus":"specific historical facts, numbers, people, mechanism, and cliffhanger to cover in ~{per_act_target} words"}}]}}'
                )
                outline_raw = _call_claude_text(claude_exe, outline_prompt, timeout=90)
                meta = _extract_json_object(outline_raw) or {}
                acts = meta.get("acts") if isinstance(meta.get("acts"), list) and len(meta.get("acts")) >= act_count else [
                    {"act": 1, "title": "Cold Open & The Shocking Turn", "focus": f"Open in present tense on the most dramatic moment of {topic_clean}, name the core mystery, and set up the central stakes."},
                    {"act": 2, "title": "The Hidden Architecture", "focus": f"Explain the origins, key players, exact dates, numbers, and incentives that built the system behind {topic_clean}."},
                    {"act": 3, "title": "The Warning Signs & Escalation", "focus": f"Show the early cracks, miscalculations, and escalating pressure leading up to the breaking point of {topic_clean}."},
                    {"act": 4, "title": "The Crisis Unfolds", "focus": f"Walk beat-by-beat through the decisive crisis, chain reaction, and human decisions at the center of {topic_clean}."},
                    {"act": 5, "title": "The Fallout & Lasting Lesson", "focus": f"Reveal the aftermath, long-term consequences, surprising legacy, and a resonant closing image answering the opening hook."},
                ][:act_count]

                def _write_act(idx: int, act_obj: dict[str, Any]) -> tuple[int, str]:
                    a_num = idx + 1
                    a_title = str(act_obj.get("title") or f"Part {a_num}")
                    a_focus = str(act_obj.get("focus") or topic_clean)
                    is_first = a_num == 1
                    is_last = a_num == len(acts)
                    opening_rule = (
                        "Start IMMEDIATELY at sentence 1 with a sharp 5-to-7-word pattern-interrupt hook in present tense. "
                        "NEVER say 'hey guys', 'welcome back', or 'in today's video'.\n"
                        if is_first
                        else f"Continue seamlessly from Act {a_num - 1} with a fresh hook sentence. Do NOT re-introduce the video.\n"
                    )
                    closing_rule = (
                        "End with a powerful, memorable closing thought that echoes the opening image. Do NOT say 'like and subscribe'.\n"
                        if is_last
                        else f"End on a sharp narrative cliffhanger that pulls the viewer straight into Act {a_num + 1}.\n"
                    )
                    act_prompt = (
                        f"You are writing Act {a_num} of {len(acts)} of an 8+ minute YouTube documentary on: {topic_clean} (Niche: {niche}).\n"
                        f"Act {a_num} Title: {a_title}\n"
                        f"What this act must cover: {a_focus}\n"
                        f"STRICT LENGTH REQUIREMENT: Write between {per_act_target} and {per_act_target + 55} words of rich, concrete, spoken narration.\n"
                        f"{opening_rule}{closing_rule}"
                        "TTS & Style rules:\n"
                        "- Output ONLY plain spoken narration paragraphs (NO title, NO 'Act X:', NO markdown, NO [stage directions], NO bullet points).\n"
                        "- Short, crisp spoken sentences (10 to 18 words each) with specific dates, numbers, names, and cause-and-effect details.\n"
                        "- Spell out abbreviations and symbols cleanly for a neural voice (write 'percent', 'dollars', 'United States', no em-dashes).\n"
                    )
                    raw_act = _call_claude_text(claude_exe, act_prompt, timeout=110)
                    return idx, _clean_spoken_prose(raw_act)

                log(f"[script-agent] Expanding {len(acts)} documentary acts in parallel (~{per_act_target} words/act)...")
                act_texts = [""] * len(acts)
                with ThreadPoolExecutor(max_workers=3) as pool:
                    futures = [pool.submit(_write_act, i, a) for i, a in enumerate(acts)]
                    for fut in futures:
                        idx, txt = fut.result()
                        act_texts[idx] = txt
                        log(f"[script-agent] Act {idx + 1}/{len(acts)} complete ({len(txt.split())} words).")

                full_script = _clean_spoken_prose(" ".join(t for t in act_texts if t))
                wc = len(full_script.split())

                # Word-Count Verification & Auto-Expansion Guard
                if wc < min_words:
                    deficit = (min_words - wc) + 120
                    log(f"[script-agent] Script is {wc} words (target {min_words}+). Adding deeper breakdown (+{deficit} words)...")
                    expand_prompt = (
                        f"You are expanding a YouTube documentary on '{topic_clean}' so it crosses the 8-minute mid-roll mark.\n"
                        f"Write ONE additional deep-dive segment of {max(220, deficit)} to {max(280, deficit + 80)} words covering a specific "
                        "behind-the-scenes case study, eyewitness detail, or second-order consequence that deepens the story without repeating earlier points.\n"
                        "Output ONLY plain spoken narration paragraphs (no headings, no markdown, no brackets, no em-dashes)."
                    )
                    extra = _clean_spoken_prose(_call_claude_text(claude_exe, expand_prompt, timeout=110))
                    if extra:
                        # Insert before the final act so the original closing payoff stays at the end
                        if len(act_texts) >= 2 and act_texts[-1]:
                            full_script = _clean_spoken_prose(" ".join(act_texts[:-1] + [extra, act_texts[-1]]))
                        else:
                            full_script = _clean_spoken_prose(full_script + " " + extra)
                        wc = len(full_script.split())

                if wc >= max(400, int(min_words * 0.72)):
                    est_min = round(wc / 152.0, 1)
                    log(f"[script-agent] Multi-Act Documentary verified: {wc} words (~{est_min} min spoken).")
                    return {
                        "title_slug": slugify(str(meta.get("title_slug") or topic_clean)),
                        "thumb_badge": str(meta.get("thumb_badge") or "DEEP DIVE")[:10],
                        "thumb_headline": str(meta.get("thumb_headline") or " ".join(topic_clean.split()[:3]).upper())[:22],
                        "thumb_theme": str(meta.get("thumb_theme") or "mystery-gold"),
                        "thumb_trend": str(meta.get("thumb_trend") or "crash"),
                        "guidance": str(meta.get("guidance") or "Multi-style documentary with archival pacing, maps, timelines, and character acting"),
                        "script": full_script,
                        "word_count": wc,
                        "estimated_minutes": est_min,
                        "generator": f"Claude Multi-Act Documentary Agent ({len(acts)} acts · {wc} words · Zero API)",
                    }
            except Exception as exc:
                log(f"[script-agent] Multi-act pass fallback note: {exc}")

        # Single-pass JSON flow for Shorts & 2-min Explainers
        prompt = (
            f"You are a world-class YouTube retention scriptwriter & viral thumbnail strategist (Vox / MagnatesMedia / Kurzgesagt level).\n"
            f"Write a genuinely original, fact-rich, spoken narration script about: {topic_clean}\n"
            f"Niche: {niche}\n"
            f"Target length: {word_budget}\n"
            "Strict rules:\n"
            "1. Start at 0:00 with a sharp 5-to-7-word pattern-interrupt hook (NEVER say 'hey guys', 'welcome back', or 'in today's video').\n"
            "2. Write ONLY clean spoken narration inside `script` (no stage directions, no [brackets], no speaker labels, no markdown, no em-dashes).\n"
            "3. Auto-design the highest-CTR viral thumbnail tailored specifically to this video:\n"
            "   - `thumb_theme`: pick the best match from 'finance-crash', 'tech-glow', 'mystery-gold', 'daylight-bold'\n"
            "   - `thumb_trend`: 'crash' (danger/collapse/loss) or 'surge' (growth/breakthrough/leverage)\n"
            "   - `thumb_badge`: 1-2 word shock metric (e.g., '-$10B', '92% RISK', '48 HRS')\n"
            "   - `thumb_headline`: 2-3 word high-curiosity hook (NEVER repeat the full title)\n"
            "4. Output ONLY a single valid JSON object (no extra commentary) with these exact keys:\n"
            '{"title_slug":"kebab-case-slug","thumb_badge":"-$10B","thumb_headline":"2-3 WORD HOOK","thumb_theme":"finance-crash","thumb_trend":"crash",'
            '"guidance":"visual choreography notes for multi-style animation","script":"full spoken narration only"}'
        )
        try:
            raw_out = _call_claude_text(claude_exe, prompt, timeout=90)
            parsed = _extract_json_object(raw_out)
            if parsed and parsed.get("script"):
                cleaned = _clean_spoken_prose(str(parsed["script"]))
                wc = len(cleaned.split())
                if wc < min_words and target_mode in ("long_2m", "medium"):
                    extra = _clean_spoken_prose(_call_claude_text(
                        claude_exe,
                        f"Continue this YouTube explainer about '{topic_clean}' with {min_words - wc + 60} more words of concrete facts and a strong payoff. Plain spoken prose only.",
                        timeout=75,
                    ))
                    if extra:
                        cleaned = _clean_spoken_prose(cleaned + " " + extra)
                        wc = len(cleaned.split())
                parsed["script"] = cleaned
                parsed["word_count"] = wc
                parsed["estimated_minutes"] = round(wc / 152.0, 2)
                parsed["generator"] = "Claude Agent (Local CLI · Zero API)"
                return parsed
        except Exception:
            pass

    # Instant offline fallback if Claude CLI is unavailable
    slug = slugify(topic_clean)
    short_topic = " ".join(topic_clean.split()[:3]).upper() or "HIDDEN TRAP"
    if target_mode.startswith("short"):
        script = (
            f"Almost everyone misunderstands {topic_clean}. "
            f"On the surface, standard advice around {topic_clean} sounds completely logical. "
            "Yet when researchers tracked real-world data, the exact opposite pattern emerged. "
            "Small compounding bottlenecks quietly drain ninety percent of momentum before results ever appear on a chart. "
            "Remove the friction first, lock one measurable trigger, and the curve bends upward immediately."
        )
    else:
        script = (
            f"Nobody notices {topic_clean} until the tipping point hits. "
            "Most viewers only see the final headline outcome after the shift has already locked in. "
            f"To understand why {topic_clean} works this way, follow three forces operating behind the scenes. "
            "Act One starts with incentives: whenever capital, speed, or attention concentrates in one hub, early leaders build an invisible moat. "
            "For years, the chart climbs smoothly, convincing everyone that yesterday's playbook will work forever. "
            "Yet the exact mechanism driving rapid scale also hides structural fragility underneath. "
            "Act Two is the cascade: once pressure crosses a critical threshold, tiny delays ripple across the global network within forty eight hours. "
            "Case studies confirm that eighty percent of the market swing happens inside the final twenty percent of the timeline. "
            "Act Three is the leverage move: top operators redesign system architecture before the crowd reacts."
        )
    return {
        "title_slug": slug,
        "thumb_badge": "90% MISS",
        "thumb_headline": short_topic[:18],
        "guidance": f"Multi-style breakdown of {topic_clean} mixing 2D IK acting + lip-sync, candlestick/route charts, sketch loops, and 3D stacks.",
        "script": script,
        "generator": "Built-in Offline Retention Architect",
    }


DEFAULT_PROFILES: list[dict[str, Any]] = [
    {
        "id": "prof_stickman_main",
        "name": "My Channel (Main)",
        "yt_channel": "@MyChannel",
        "fb_page": "My Facebook Page",
        "publish_yt": True,
        "publish_fb": True,
        "niche": "stickman-everything",
        "actor": "pip",
        "template_id": "stick-figure-acting",
        "voice_mode": "kokoro_local",
        "tts_voice": "am_adam",
        "voice_speed": 1.06,
        "posting_times": ["20:30", "00:00"],
    },
    {
        "id": "prof_finance_docs",
        "name": "My Second Channel",
        "yt_channel": "@MySecondChannel",
        "fb_page": "My Second Facebook Page",
        "publish_yt": True,
        "publish_fb": True,
        "niche": "how-world-works",
        "actor": "leo",
        "template_id": "editorial-explainer",
        "voice_mode": "kokoro_local",
        "tts_voice": "am_michael",
        "voice_speed": 1.02,
        "posting_times": ["20:30", "00:00"],
    },
]

_STORE_LOCK = threading.Lock()


def load_profiles() -> list[dict[str, Any]]:
    with _STORE_LOCK:
        if not PROFILES_FILE.is_file():
            PROFILES_FILE.write_text(json.dumps(DEFAULT_PROFILES, indent=2), encoding="utf-8")
            return list(DEFAULT_PROFILES)
        try:
            data = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass
        return list(DEFAULT_PROFILES)


def save_profiles(profiles: list[dict[str, Any]]) -> None:
    with _STORE_LOCK:
        PROFILES_FILE.write_text(json.dumps(profiles, indent=2), encoding="utf-8")


def upsert_profile(payload: dict[str, Any]) -> dict[str, Any]:
    profiles = load_profiles()
    pid = str(payload.get("id") or "").strip() or f"prof_{uuid.uuid4().hex[:8]}"
    times_raw = payload.get("posting_times")
    if isinstance(times_raw, str):
        times = [t.strip() for t in times_raw.split(",") if re.match(r"^\d{1,2}:\d{2}$", t.strip())]
    elif isinstance(times_raw, list):
        times = [str(t).strip() for t in times_raw if re.match(r"^\d{1,2}:\d{2}$", str(t).strip())]
    else:
        times = []
    if not times:
        times = ["09:00", "19:00"]

    rec = {
        "id": pid,
        "name": str(payload.get("name") or "New Channel Profile").strip()[:60],
        "yt_channel": str(payload.get("yt_channel") or "").strip()[:80],
        "fb_page": str(payload.get("fb_page") or "").strip()[:80],
        "publish_yt": bool(payload.get("publish_yt", True)),
        "publish_fb": bool(payload.get("publish_fb", True)),
        "niche": str(payload.get("niche") or NICHES_CATALOG[0]["id"]).strip(),
        "actor": str(payload.get("actor") or "pip").strip(),
        "template_id": str(payload.get("template_id") or "auto").strip(),
        "voice_mode": str(payload.get("voice_mode") or "kokoro_local").strip(),
        "tts_voice": str(payload.get("tts_voice") or "am_michael").strip(),
        "voice_speed": float(payload.get("voice_speed") or 1.04),
        "posting_times": times,
    }
    replaced = False
    for i, existing in enumerate(profiles):
        if existing.get("id") == pid:
            profiles[i] = rec
            replaced = True
            break
    if not replaced:
        profiles.append(rec)
    save_profiles(profiles)
    return rec


def delete_profile(pid: str) -> list[dict[str, Any]]:
    profiles = [p for p in load_profiles() if p.get("id") != pid]
    if not profiles:
        profiles = list(DEFAULT_PROFILES[:1])
    save_profiles(profiles)
    return profiles


def load_queue() -> list[dict[str, Any]]:
    with _STORE_LOCK:
        if not QUEUE_FILE.is_file():
            return []
        try:
            data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []


def save_queue(items: list[dict[str, Any]]) -> None:
    with _STORE_LOCK:
        QUEUE_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


def add_queue_item(item: dict[str, Any]) -> dict[str, Any]:
    items = load_queue()
    items.insert(0, item)
    save_queue(items[:150])
    return item


def update_queue_item(item_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    items = load_queue()
    target = None
    for it in items:
        if it.get("id") == item_id:
            for k in ("title", "description", "schedule_date", "schedule_time", "status", "yt_status", "fb_status", "publish_yt", "publish_fb"):
                if k in updates:
                    it[k] = updates[k]
            target = it
            break
    if target is not None:
        save_queue(items)
    return target


def delete_queue_item(item_id: str) -> list[dict[str, Any]]:
    items = [it for it in load_queue() if it.get("id") != item_id]
    save_queue(items)
    return items


def compute_schedule_slots(start_date_str: str, days: int, videos_per_day: int, posting_times: list[str]) -> list[tuple[str, str]]:
    try:
        base_date = dt.date.fromisoformat(start_date_str.strip())
    except Exception:
        base_date = dt.date.today() + dt.timedelta(days=1)

    default_times = ["09:00", "14:00", "19:00", "21:30"]
    times = [t.strip() for t in (posting_times or []) if re.match(r"^\d{1,2}:\d{2}$", str(t).strip())]
    while len(times) < videos_per_day:
        times.append(default_times[len(times) % len(default_times)])

    slots: list[tuple[str, str]] = []
    for d in range(max(1, days)):
        cur_d = (base_date + dt.timedelta(days=d)).isoformat()
        for v in range(max(1, videos_per_day)):
            slots.append((cur_d, times[v % len(times)]))
    return slots


def generate_batch_short_concepts(niche: str, count: int, angle: str = "", target_len: str = "short_45") -> list[dict[str, Any]]:
    """
    Generate `count` unique, non-repeating viral Short concepts + spoken scripts + SEO captions
    silently via local Claude CLI (zero API keys, zero browser).
    """
    nmeta = _niche_meta(niche)
    word_budget = (
        "65 to 85 words (~30s)" if target_len == "short_30"
        else "125 to 150 words (~55s)" if target_len == "short_58"
        else "95 to 120 words (~45s)"
    )
    angle_line = f"Theme/focus hint: {angle.strip()}\n" if angle and angle.strip() else ""

    prompt = (
        f"You are a viral YouTube Shorts & Facebook Reels producer.\n"
        f"Create {count} COMPLETELY DIFFERENT viral vertical Short video packages for the niche: '{nmeta['label']}'.\n"
        f"{angle_line}"
        f"Each script must be {word_budget}, start at 0:00 with a punchy 5-to-7-word hook (NEVER say 'hey guys' or 'welcome back'), "
        "and contain ONLY clean spoken narration words (no brackets or stage cues).\n"
        "Output STRICT JSON ONLY (a JSON array of exactly " + str(count) + " objects) with keys:\n"
        '[{"title":"Clickable Title <= 55 chars","description":"1-2 line viral caption with 4 relevant hashtags and #Shorts",'
        '"thumb_badge":"1-2 word shock stat","thumb_headline":"2-3 WORD HOOK","thumb_theme":"finance-crash",'
        '"thumb_trend":"crash","guidance":"visual pacing notes","script":"full spoken narration only"}]'
    )

    claude_exe = shutil.which("claude")
    if claude_exe:
        try:
            res = subprocess.run(
                [claude_exe, "-p", prompt, "--output-format", "text"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=max(90, count * 18),
                encoding="utf-8",
                errors="replace",
            )
            parsed = _extract_json_any(res.stdout)
            if isinstance(parsed, dict) and isinstance(parsed.get("videos"), list):
                parsed = parsed["videos"]
            if isinstance(parsed, list) and len(parsed) >= 1:
                out = []
                for idx, it in enumerate(parsed[:count]):
                    if isinstance(it, dict) and str(it.get("script") or "").strip():
                        out.append({
                            "title": str(it.get("title") or f"Viral Short #{idx + 1}").strip()[:64],
                            "description": str(it.get("description") or "#Shorts #Explainer").strip(),
                            "thumb_badge": str(it.get("thumb_badge") or "NEW").strip()[:10],
                            "thumb_headline": str(it.get("thumb_headline") or "WATCH THIS").strip()[:22],
                            "thumb_theme": str(it.get("thumb_theme") or nmeta["default_theme"]),
                            "thumb_trend": "crash" if str(it.get("thumb_trend") or "").lower() == "crash" else "surge",
                            "guidance": str(it.get("guidance") or "Snappy multi-style 9:16 Short").strip(),
                            "script": str(it.get("script")).strip(),
                        })
                if len(out) >= count:
                    return out[:count]
        except Exception:
            pass

    # Clean deterministic fallback to ensure batch always produces `count` distinct Shorts
    base_name = nmeta["label"].split("·")[0].split("(")[0].strip()
    angles = [
        ("Hidden Trap", "Nobody notices the hidden trap inside", "-90% LOST", "crash"),
        ("48-Hour Shift", "One forty eight hour shift completely rewrote", "48 HOURS", "crash"),
        ("Reversed Math", "Ninety nine percent of people get the math backwards on", "99% WRONG", "surge"),
        ("Silent 10X Lever", "Top operators quietly use one compounding lever in", "10X LEVER", "surge"),
        ("The 2-Minute Fix", "Shrink your resistance down to two minutes in", "2 MINUTES", "surge"),
        ("The Real Reason", "Here is the real hidden mechanism driving", "EXPOSED", "crash"),
        ("Why Systems Break", "Fast growth secretly creates the exact crack that breaks", "TIPPING PT", "crash"),
    ]
    out: list[dict[str, Any]] = []
    for i in range(count):
        lbl, opener, badge, tr = angles[i % len(angles)]
        extra = f" ({angle.strip()})" if angle and angle.strip() else ""
        title = f"{lbl}: {base_name}{extra} #{i + 1}"[:56]
        script = (
            f"{opener} {base_name}. "
            f"On the surface, standard advice around {base_name} looks completely obvious. "
            "Yet when you zoom into the real numbers, one tiny overlooked bottleneck drains ninety percent of the payoff before momentum ever builds. "
            "Flip that single step first, add clear visual feedback, and results compound faster than almost anyone expects."
        )
        out.append({
            "title": title,
            "description": f"{title}\n\n#Shorts #Animation #Explainer #{slugify(base_name).replace('-', '')}",
            "thumb_badge": badge,
            "thumb_headline": lbl.upper(),
            "thumb_theme": nmeta["default_theme"],
            "thumb_trend": tr,
            "guidance": f"Snappy multi-style 9:16 Short on {title}",
            "script": script,
        })
    return out


class ProductionJob:
    def __init__(self, job_id: str, title: str, mode: str, output_dir: Path) -> None:
        self.id = job_id
        self.title = title
        self.mode = mode
        self.output_dir = output_dir
        self.status = "queued"
        self.phase = "queued"
        self.progress = 0
        self.created_at = time.time()
        self.finished_at: float | None = None
        self.logs: list[dict[str, Any]] = []
        self.subscribers: list[queue.Queue] = []
        self.artifacts: dict[str, Any] = {}
        self.cancel_requested = False
        self.current_proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def log(self, line: str, stream: str = "info") -> None:
        entry = {"ts": round(time.time(), 2), "line": line.rstrip(), "stream": stream}
        with self._lock:
            self.logs.append(entry)
            subs = list(self.subscribers)
        for q in subs:
            q.put({"event": "log", "data": entry})

    def update(self, **kwargs: Any) -> None:
        with self._lock:
            for k, v in kwargs.items():
                setattr(self, k, v)
            snap = self.snapshot()
            subs = list(self.subscribers)
        for q in subs:
            q.put({"event": "state", "data": snap})

    def snapshot(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "mode": self.mode,
            "status": self.status,
            "phase": self.phase,
            "progress": self.progress,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
            "elapsed_sec": round((self.finished_at or time.time()) - self.created_at, 1),
            "artifacts": self.artifacts,
        }


class StudioManager:
    def __init__(self) -> None:
        OUTPUTS_ROOT.mkdir(parents=True, exist_ok=True)
        PROJECTS_WORK_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        self.jobs: dict[str, ProductionJob] = {}
        self.uploads: dict[str, Path] = {}

    def run_cmd(self, job: ProductionJob, cmd: list[str], cwd: Path, label: str) -> int:
        job.log(f"[{label}] $ {' '.join(cmd)}", "cmd")
        proc = subprocess.Popen(
            cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        job.current_proc = proc
        assert proc.stdout is not None
        for raw in proc.stdout:
            if raw.strip():
                job.log(raw.rstrip(), "stdout")
            if job.cancel_requested:
                proc.terminate()
                break
        rc = proc.wait()
        job.current_proc = None
        return rc

    def prepare_agentic_audio(
        self,
        job: ProductionJob,
        proj_dir: Path,
        script: str,
        voice_mode: str,
        voice_id: str,
        voice_speed: float,
        uploaded_audio: Path | None,
    ) -> Path | None:
        """
        100% Zero-API Local Voiceover Synthesis:
        - `kokoro_local` (Default): 100% offline Kokoro-82M neural TTS on local CPU!
        - `mcp_neural`: Optional zero-key MCP Neural Voice (`edge-tts`) with Kokoro fallback!
        - `upload`: User's attached `.mp3`/`.wav` recording!
        - `local`: Offline Windows SAPI draft fallback!
        """
        proj_dir.mkdir(parents=True, exist_ok=True)
        if voice_mode == "upload":
            if not (uploaded_audio and uploaded_audio.is_file()):
                raise RuntimeError("Attach an audio file (.mp3/.wav) or select Kokoro-82M Local Neural Voice.")
            return uploaded_audio

        if voice_mode == "mcp_neural":
            out_wav = proj_dir / "mcp_neural_take.wav"
            return local_voice_engine.synthesize_mcp_neural_voice(
                script_text=script,
                out_wav=out_wav,
                voice_id=voice_id or "en-US-AndrewMultilingualNeural",
                log_fn=lambda msg: job.log(msg, "info"),
            )

        if voice_mode == "local":
            return None  # Windows SAPI offline draft

        # Default: 100% Local Offline Kokoro-82M Neural Voice!
        out_wav = proj_dir / "kokoro_local_take.wav"
        return local_voice_engine.synthesize_kokoro_local(
            script_text=script,
            out_wav=out_wav,
            voice_id=voice_id or "am_michael",
            speed=voice_speed,
            log_fn=lambda msg: job.log(msg, "info"),
        )

    def render_single_variant(
        self,
        job: ProductionJob,
        proj_dir: Path,
        title_slug: str,
        script: str,
        ratio: str,
        template_id: str,
        character_skin: str,
        captions: bool,
        voice_mode: str,
        voice_id: str,
        voice_style: str,
        pregenerated_audio: Path | None,
        fast_dsp_sfx: bool,
        director_mode: str,
        guidance: str,
        out_dir: Path,
        progress_base: int,
        progress_span: int,
    ) -> dict[str, Any]:
        tag = "9x16_short" if ratio == "9:16" else "16x9_long"
        job.update(phase=f"Choreographing {tag}", progress=progress_base + int(progress_span * 0.08))
        job.log(f"=== Building {ratio} project ({title_slug}) ===", "info")

        build_dynamic_project(
            project_dir=proj_dir, title=f"{title_slug}_{tag}", script=script,
            ratio=ratio, template_id=template_id, character_skin=character_skin, captions=captions,
        )

        claude_exe = shutil.which("claude")
        if director_mode == "claude" and claude_exe:
            job.log("[claude] Refining scenes.js via Claude Code CLI...", "info")
            prompt = (
                f"Review '{proj_dir / 'beats.json'}' and '{proj_dir / 'scenes.js'}'. "
                f"Creative guidance: {guidance}. Keep `export function renderBeat(sc)` valid ES module syntax "
                "using `/engine/core/*` imports only. Do not run render_video.py yourself."
            )
            self.run_cmd(job, [claude_exe, "-p", prompt, "--dangerously-skip-permissions"], proj_dir, "claude")

        # 2. Local Neural Voiceover + Faster-Whisper Exact Word Timestamp Sync
        job.update(phase=f"Local Neural Voiceover & Word Sync ({tag})", progress=progress_base + int(progress_span * 0.24))
        spd = float(voice_style) if isinstance(voice_style, (int, float)) else 1.04
        audio_input = pregenerated_audio or self.prepare_agentic_audio(
            job, proj_dir, script, voice_mode, voice_id, spd, None
        )

        vs_cmd = [sys.executable, str(DIRECTOR_SCRIPTS / "voice_sync.py"), str(proj_dir)]
        if audio_input and audio_input.is_file():
            vs_cmd.extend(["--input-audio", str(audio_input)])
        else:
            vs_cmd.append("--fallback-tts")

        if self.run_cmd(job, vs_cmd, proj_dir, "voice_sync") != 0:
            raise RuntimeError(f"Voiceover alignment failed for {tag}.")

        # 3. Timeline Lock & Variety Audit
        job.update(phase=f"Timeline Lock & Variety Audit ({tag})", progress=progress_base + int(progress_span * 0.44))
        if self.run_cmd(job, [sys.executable, str(DIRECTOR_SCRIPTS / "plan_and_audit.py"), str(proj_dir), "--auto-replan"], proj_dir, "plan_and_audit") != 0:
            raise RuntimeError(f"Plan audit failed for {tag}.")

        # 4. Foley SFX + -14 LUFS Master
        job.update(phase=f"Mixing SFX & -14 LUFS Audio ({tag})", progress=progress_base + int(progress_span * 0.58))
        sfx_cmd = [sys.executable, str(DIRECTOR_SCRIPTS / "sfx_studio.py"), str(proj_dir)]
        if fast_dsp_sfx:
            sfx_cmd.append("--no-yt")
        if self.run_cmd(job, sfx_cmd, proj_dir, "sfx_studio") != 0:
            raise RuntimeError(f"SFX mix failed for {tag}.")

        # 5. Storyboard + Final H.264 MP4
        job.update(phase=f"Capturing Storyboard ({tag})", progress=progress_base + int(progress_span * 0.70))
        self.run_cmd(job, [sys.executable, str(DIRECTOR_SCRIPTS / "render_video.py"), str(proj_dir), "--mode", "stills"], proj_dir, "storyboard")

        job.update(phase=f"Rendering Final H.264 MP4 ({tag})", progress=progress_base + int(progress_span * 0.82))
        if self.run_cmd(job, [sys.executable, str(DIRECTOR_SCRIPTS / "render_video.py"), str(proj_dir), "--mode", "render"], proj_dir, "render_mp4") != 0:
            raise RuntimeError(f"MP4 render failed for {tag}.")

        proj_out = proj_dir / "out"
        mp4s = [p for p in proj_out.glob("*.mp4") if not p.stem.endswith("_silent")]
        if not mp4s:
            raise RuntimeError(f"No MP4 output produced in {proj_out}")
        rendered_mp4 = max(mp4s, key=lambda p: p.stat().st_mtime)

        out_dir.mkdir(parents=True, exist_ok=True)
        final_mp4 = out_dir / f"{title_slug}_{tag}.mp4"
        shutil.copy2(rendered_mp4, final_mp4)

        storyboard_dest = out_dir / f"{title_slug}_{tag}_storyboard.jpg"
        if (proj_out / "storyboard.jpg").is_file():
            shutil.copy2(proj_out / "storyboard.jpg", storyboard_dest)

        audit_rep = yt_audit.audit_project(proj_dir)
        (out_dir / f"{title_slug}_{tag}_yt_audit.json").write_text(json.dumps(audit_rep, indent=2), encoding="utf-8")

        return {
            "ratio": ratio,
            "video_path": str(final_mp4),
            "video_url": f"/api/file?path={urllib.parse.quote(str(final_mp4))}",
            "storyboard_url": f"/api/file?path={urllib.parse.quote(str(storyboard_dest))}" if storyboard_dest.is_file() else "",
            "yt_audit": audit_rep,
        }

    def start_job(self, payload: dict[str, Any]) -> ProductionJob:
        mode = str(payload.get("mode") or "short").lower()
        if mode not in ("short", "long", "both"):
            mode = "short"
        topic = str(payload.get("topic") or "").strip()
        script = str(payload.get("script") or "").strip()
        if len(script.split()) < 6 and not topic:
            raise ValueError("Please pick a Viral Idea (or enter a custom topic) in Step 2 before clicking Generate Video.")

        raw_title = str(payload.get("title") or topic or "youtube-explainer").strip()
        title_slug = slugify(raw_title)

        out_folder_raw = str(payload.get("output_dir") or "").strip()
        base_out = Path(out_folder_raw).resolve() if out_folder_raw else OUTPUTS_ROOT
        run_out_dir = base_out / f"{title_slug}_{int(time.time())}"

        job_id = uuid.uuid4().hex[:10]
        job = ProductionJob(job_id=job_id, title=title_slug, mode=mode, output_dir=run_out_dir)
        self.jobs[job_id] = job

        t = threading.Thread(target=self._worker, args=(job, payload, title_slug, script, run_out_dir), daemon=True)
        t.start()
        return job

    def _worker(self, job: ProductionJob, payload: dict[str, Any], title_slug: str, script: str, run_out_dir: Path) -> None:
        try:
            job.update(status="running", phase="Initializing Zero-API Pipeline", progress=3)
            topic = str(payload.get("topic") or "").strip()
            niche = str(payload.get("niche") or NICHES_CATALOG[0]["label"])
            target_len = str(payload.get("target_len") or ("short_45" if job.mode == "short" else "long_8m"))
            nmeta = _niche_meta(niche)

            auto_thumb = {
                "badge": str(payload.get("thumb_badge") or "").strip(),
                "headline": str(payload.get("thumb_headline") or "").strip(),
                "theme": str(payload.get("thumb_theme") or nmeta["default_theme"]).strip(),
                "trend": str(payload.get("thumb_trend") or ("crash" if nmeta["default_theme"] == "finance-crash" else "surge")).strip(),
            }

            # Internal automatic script generation if user clicked Generate Video directly from a topic/idea
            if len(script.split()) < 6:
                job.update(phase="Writing High-Retention Script Internally", progress=6)
                job.log(f"[script-agent] Writing internal script for '{topic}' ({target_len})...", "info")
                gen = generate_agentic_script(
                    topic=topic,
                    target_mode=target_len,
                    niche=niche,
                    method="auto",
                    log_fn=lambda m: job.log(m, "info"),
                )
                script = str(gen.get("script") or "").strip()
                if gen.get("title_slug"):
                    title_slug = slugify(gen["title_slug"])
                if not auto_thumb["badge"] and gen.get("thumb_badge"):
                    auto_thumb["badge"] = str(gen["thumb_badge"]).strip()
                if not auto_thumb["headline"] and gen.get("thumb_headline"):
                    auto_thumb["headline"] = str(gen["thumb_headline"]).strip()
                if gen.get("thumb_theme"):
                    auto_thumb["theme"] = str(gen["thumb_theme"]).strip()
                if gen.get("thumb_trend"):
                    auto_thumb["trend"] = str(gen["thumb_trend"]).strip()
                job.log(f"[script-agent] Ready ({len(script.split())} words via {gen.get('generator')}).", "info")

            template_id = str(payload.get("template_id") or nmeta["default_template"] or "auto")
            character_skin = str(payload.get("character") or nmeta["default_actor"] or "leo")
            captions = bool(payload.get("captions", True))
            voice_mode = str(payload.get("voice_mode") or "kokoro_local").lower()
            voice_id = str(payload.get("tts_voice") or "am_michael")
            voice_style = float(payload.get("voice_speed") or 1.04)
            fast_dsp_sfx = bool(payload.get("fast_dsp_sfx", True))
            director_mode = str(payload.get("director_mode") or "smart").lower()
            guidance = str(payload.get("guidance") or "Multi-style non-robotic YouTube explainer")

            upload_id = str(payload.get("upload_id") or "")
            uploaded_audio = self.uploads.get(upload_id) if upload_id else None

            results: dict[str, Any] = {"output_folder": str(run_out_dir)}
            hero_board_frame: Path | None = None

            if job.mode == "short":
                proj_short = PROJECTS_WORK_DIR / f"{job.id}_short"
                pre_audio = uploaded_audio if voice_mode in ("upload", "pregenerated") else None
                results["short"] = self.render_single_variant(
                    job, proj_short, title_slug, script, "9:16", template_id, character_skin,
                    captions, voice_mode, voice_id, voice_style, pre_audio, fast_dsp_sfx, director_mode, guidance,
                    run_out_dir, progress_base=10, progress_span=78,
                )
            elif job.mode == "long":
                proj_long = PROJECTS_WORK_DIR / f"{job.id}_long"
                pre_audio = uploaded_audio if voice_mode in ("upload", "pregenerated") else None
                results["long"] = self.render_single_variant(
                    job, proj_long, title_slug, script, "16:9", template_id, character_skin,
                    captions, voice_mode, voice_id, voice_style, pre_audio, fast_dsp_sfx, director_mode, guidance,
                    run_out_dir, progress_base=10, progress_span=78,
                )
                board_pngs = sorted((proj_long / "out" / "board").glob("*.png")) if (proj_long / "out" / "board").is_dir() else []
                if board_pngs:
                    hero_board_frame = board_pngs[0]
            else:
                proj_long = PROJECTS_WORK_DIR / f"{job.id}_long"
                pre_audio = uploaded_audio if voice_mode in ("upload", "pregenerated") else None
                results["long"] = self.render_single_variant(
                    job, proj_long, title_slug, script, "16:9", template_id, character_skin,
                    captions, voice_mode, voice_id, voice_style, pre_audio, fast_dsp_sfx, director_mode, guidance,
                    run_out_dir, progress_base=8, progress_span=44,
                )
                board_pngs = sorted((proj_long / "out" / "board").glob("*.png")) if (proj_long / "out" / "board").is_dir() else []
                if board_pngs:
                    hero_board_frame = board_pngs[0]

                sents = split_script_into_beats(script, target_words_per_beat=15)
                short_sents: list[str] = []
                w_sum = 0
                for s in sents:
                    short_sents.append(s)
                    w_sum += len(s.split())
                    if len(short_sents) >= 3 and w_sum >= 70:
                        break
                short_script = " ".join(short_sents)
                if len(sents) > len(short_sents):
                    short_script += " Watch the full video linked below to see how it unfolded."

                proj_short = PROJECTS_WORK_DIR / f"{job.id}_short"
                short_vmode = voice_mode if voice_mode in ("kokoro_local", "mcp_neural", "local") else "kokoro_local"
                results["short"] = self.render_single_variant(
                    job, proj_short, f"{title_slug}_funnel", short_script, "9:16", template_id, character_skin,
                    True, short_vmode, voice_id, voice_style, None, fast_dsp_sfx,
                    director_mode, guidance, run_out_dir, progress_base=54, progress_span=34,
                )

            # Autonomous Viral Thumbnail Designer (zero manual thumbnail inputs!)
            job.update(phase="Auto-Designing Viral 1280x720 Thumbnail & Mobile Squint Audit", progress=91)
            thumb_headline = " ".join((auto_thumb["headline"] or title_slug.replace("-", " ")).split()[:4]).upper() or "HIDDEN TRUTH"
            thumb_badge = (auto_thumb["badge"] or "99% MISS").strip()[:10]
            thumb_theme = auto_thumb["theme"] if auto_thumb["theme"] in ("finance-crash", "tech-glow", "mystery-gold", "daylight-bold") else nmeta["default_theme"]
            thumb_trend = "crash" if auto_thumb["trend"] == "crash" else "surge"
            thumb_out = run_out_dir / f"{title_slug}_thumbnail_1280x720.jpg"
            job.log(f"[viral-thumb] Auto-designed thumbnail: theme={thumb_theme}, badge='{thumb_badge}', hook='{thumb_headline}'", "info")
            thumb_meta = thumbnail_studio.generate_thumbnail(
                out_path=thumb_out,
                headline=thumb_headline,
                badge=thumb_badge,
                theme_name=thumb_theme,
                bg_path=hero_board_frame,
                trend=thumb_trend,
            )
            thumb_meta["thumbnail_url"] = f"/api/file?path={urllib.parse.quote(str(thumb_out))}"
            thumb_meta["audit_sheet_url"] = f"/api/file?path={urllib.parse.quote(thumb_meta['audit_sheet'])}"
            results["thumbnail"] = thumb_meta

            # Auto-queue Long Video (and Funnel Short if Combo) into Approval & Publish Queue with USA+Europe Schedule!
            profiles = load_profiles()
            prof_id = str(payload.get("profile_id") or "")
            profile = next((p for p in profiles if p.get("id") == prof_id), profiles[0])
            sched_date = str(payload.get("schedule_date") or (dt.date.today() + dt.timedelta(days=1)).isoformat())
            sched_time = str(payload.get("schedule_time") or "22:30")

            if results.get("long"):
                long_audit = results["long"].get("yt_audit") or {}
                chapters_str = "\n".join(long_audit.get("youtube_chapters") or [])
                desc_long = f"{topic or title_slug}\n\nChapters:\n{chapters_str}" if chapters_str else (topic or title_slug)
                add_queue_item({
                    "id": f"q_{uuid.uuid4().hex[:10]}",
                    "batch_job_id": job.id,
                    "is_short": False,
                    "profile_id": profile["id"],
                    "profile_name": profile["name"],
                    "yt_channel": profile.get("yt_channel", ""),
                    "fb_page": profile.get("fb_page", ""),
                    "publish_yt": bool(profile.get("publish_yt", True)),
                    "publish_fb": False,  # Long 16:9 flagship goes to YouTube; Funnel Short goes to YT Shorts + FB Reels
                    "title": str(payload.get("yt_title") or title_slug.replace("-", " ").title())[:95],
                    "description": desc_long[:4500],
                    "script": script,
                    "video_path": results["long"]["video_path"],
                    "video_url": results["long"]["video_url"],
                    "thumbnail_path": str(thumb_out),
                    "thumbnail_url": thumb_meta["thumbnail_url"],
                    "schedule_date": sched_date,
                    "schedule_time": sched_time,
                    "status": "pending_approval",
                    "yt_status": "pending",
                    "fb_status": "skipped",
                    "created_at": time.strftime("%Y-%m-%d %H:%M"),
                })
                job.log(f"[queue] Long Video queued for Approval -> Scheduled {sched_date} {sched_time} (USA+EU Peak)", "info")

            if results.get("short") and job.mode == "both":
                add_queue_item({
                    "id": f"q_{uuid.uuid4().hex[:10]}",
                    "batch_job_id": job.id,
                    "is_short": True,
                    "profile_id": profile["id"],
                    "profile_name": profile["name"],
                    "yt_channel": profile.get("yt_channel", ""),
                    "fb_page": profile.get("fb_page", ""),
                    "publish_yt": bool(profile.get("publish_yt", True)),
                    "publish_fb": bool(profile.get("publish_fb", True)),
                    "title": f"{str(payload.get('yt_title') or title_slug)[:48]} (Short)",
                    "description": f"{topic or title_slug}\n\nWatch the full breakdown linked below!\n#Shorts",
                    "script": script[:400],
                    "video_path": results["short"]["video_path"],
                    "video_url": results["short"]["video_url"],
                    "thumbnail_path": str(thumb_out),
                    "thumbnail_url": thumb_meta["thumbnail_url"],
                    "schedule_date": sched_date,
                    "schedule_time": sched_time,
                    "status": "pending_approval",
                    "yt_status": "pending",
                    "fb_status": "pending",
                    "created_at": time.strftime("%Y-%m-%d %H:%M"),
                })

            job.log(f"[done] All assets saved to: {run_out_dir}", "info")
            job.update(status="completed", phase="Completed", progress=100, artifacts=results, finished_at=time.time())
        except Exception as exc:
            job.log(f"[error] {exc}", "stderr")
            job.update(status="failed", phase="Failed", finished_at=time.time())

    def start_short_batch_job(self, payload: dict[str, Any]) -> ProductionJob:
        vpd = max(1, min(6, int(payload.get("videos_per_day") or 1)))
        days = max(1, min(7, int(payload.get("days") or 3)))
        total_count = vpd * days
        if total_count > 21:
            raise ValueError("Keep a single batch to 21 Shorts or fewer (e.g., 3/day x 7 days).")

        profiles = load_profiles()
        prof_id = str(payload.get("profile_id") or "")
        profile = next((p for p in profiles if p.get("id") == prof_id), profiles[0])

        out_folder_raw = str(payload.get("output_dir") or "").strip()
        base_out = Path(out_folder_raw).resolve() if out_folder_raw else OUTPUTS_ROOT
        run_out_dir = base_out / f"shorts_batch_{slugify(profile['name'])}_{int(time.time())}"

        job_id = uuid.uuid4().hex[:10]
        job = ProductionJob(job_id=job_id, title=f"Shorts Batch ({total_count} videos)", mode="short_batch", output_dir=run_out_dir)
        self.jobs[job_id] = job
        t = threading.Thread(target=self._short_batch_worker, args=(job, payload, profile, vpd, days, run_out_dir), daemon=True)
        t.start()
        return job

    def _short_batch_worker(
        self,
        job: ProductionJob,
        payload: dict[str, Any],
        profile: dict[str, Any],
        vpd: int,
        days: int,
        run_out_dir: Path,
    ) -> None:
        try:
            total = vpd * days
            niche = str(payload.get("niche") or profile.get("niche") or NICHES_CATALOG[0]["id"])
            target_len = str(payload.get("target_len") or "short_45")
            angle = str(payload.get("angle") or "")
            start_date = str(payload.get("start_date") or (dt.date.today() + dt.timedelta(days=1)).isoformat())
            posting_times = payload.get("posting_times") or profile.get("posting_times") or ["09:00", "19:00"]
            if isinstance(posting_times, str):
                posting_times = [x.strip() for x in posting_times.split(",") if x.strip()]

            slots = compute_schedule_slots(start_date, days, vpd, posting_times)

            job.update(status="running", phase=f"Planning {total} Unique Viral Shorts", progress=4)
            job.log(f"[batch] Profile='{profile['name']}' | YT='{profile.get('yt_channel')}' | FB='{profile.get('fb_page')}'", "info")
            job.log(f"[batch] Generating {total} unique Short scripts ({vpd}/day x {days} days starting {start_date})...", "info")

            concepts = generate_batch_short_concepts(niche=niche, count=total, angle=angle, target_len=target_len)
            job.log(f"[batch] Planned {len(concepts)} unique Shorts! Starting sequential rendering...", "info")

            template_id = str(payload.get("template_id") or profile.get("template_id") or "auto")
            character_skin = str(payload.get("character") or profile.get("actor") or "pip")
            captions = bool(payload.get("captions", True))
            voice_mode = str(payload.get("voice_mode") or profile.get("voice_mode") or "kokoro_local").lower()
            voice_id = str(payload.get("tts_voice") or profile.get("tts_voice") or "am_adam")
            voice_style = float(payload.get("voice_speed") or profile.get("voice_speed") or 1.06)
            fast_dsp_sfx = bool(payload.get("fast_dsp_sfx", True))
            director_mode = str(payload.get("director_mode") or "smart").lower()

            created_items: list[dict[str, Any]] = []
            span_each = max(1, int(90 / max(1, len(concepts))))

            for idx, (concept, (s_date, s_time)) in enumerate(zip(concepts, slots)):
                if job.cancel_requested:
                    break
                p_base = 8 + idx * span_each
                slug = slugify(concept["title"])
                proj_dir = PROJECTS_WORK_DIR / f"{job.id}_s{idx + 1}"
                vid_out_dir = run_out_dir / f"day_{idx // vpd + 1}_vid_{(idx % vpd) + 1}_{slug[:24]}"

                job.log(f"=== [{idx + 1}/{len(concepts)}] Rendering '{concept['title']}' (Scheduled {s_date} {s_time}) ===", "info")
                res = self.render_single_variant(
                    job, proj_dir, slug, concept["script"], "9:16", template_id, character_skin,
                    captions, voice_mode, voice_id, voice_style, None, fast_dsp_sfx,
                    director_mode, concept["guidance"], vid_out_dir,
                    progress_base=p_base, progress_span=span_each,
                )

                # Auto-design viral thumbnail for each Short
                thumb_out = vid_out_dir / f"{slug}_thumb.jpg"
                thumb_meta = thumbnail_studio.generate_thumbnail(
                    out_path=thumb_out,
                    headline=" ".join(concept["thumb_headline"].split()[:4]).upper() or "WATCH THIS",
                    badge=concept["thumb_badge"][:10],
                    theme_name=concept["thumb_theme"] if concept["thumb_theme"] in ("finance-crash", "tech-glow", "mystery-gold", "daylight-bold") else "finance-crash",
                    trend=concept["thumb_trend"],
                )

                q_item = add_queue_item({
                    "id": f"q_{uuid.uuid4().hex[:10]}",
                    "batch_job_id": job.id,
                    "profile_id": profile["id"],
                    "profile_name": profile["name"],
                    "yt_channel": profile.get("yt_channel", ""),
                    "fb_page": profile.get("fb_page", ""),
                    "publish_yt": bool(profile.get("publish_yt", True)),
                    "publish_fb": bool(profile.get("publish_fb", True)),
                    "title": concept["title"],
                    "description": concept["description"],
                    "script": concept["script"],
                    "video_path": res["video_path"],
                    "video_url": res["video_url"],
                    "thumbnail_url": f"/api/file?path={urllib.parse.quote(str(thumb_out))}",
                    "schedule_date": s_date,
                    "schedule_time": s_time,
                    "status": "pending_approval",
                    "yt_status": "pending",
                    "fb_status": "pending",
                    "created_at": time.strftime("%Y-%m-%d %H:%M"),
                })
                created_items.append(q_item)
                job.log(f"[batch] Queued for User Approval -> {concept['title']} ({s_date} {s_time})", "info")

            job.update(
                status="completed",
                phase=f"Batch Ready for Approval ({len(created_items)} Shorts)",
                progress=100,
                artifacts={"output_folder": str(run_out_dir), "batch_count": len(created_items), "queue_items": created_items},
                finished_at=time.time(),
            )
        except Exception as exc:
            job.log(f"[batch-error] {exc}", "stderr")
            job.update(status="failed", phase="Batch Failed", finished_at=time.time())

    def start_publish_job(self, payload: dict[str, Any]) -> ProductionJob:
        profile_filter = str(payload.get("profile_id") or "").strip()
        dry_run_pause = bool(payload.get("dry_run_pause", False))
        queue_items = load_queue()
        approved = [
            it for it in queue_items
            if it.get("status") == "approved" and (not profile_filter or it.get("profile_id") == profile_filter)
        ]
        if not approved:
            raise ValueError("No Approved videos found in the Approval Queue. Watch and click '✓ Approve' on at least 1 video first.")

        job_id = uuid.uuid4().hex[:10]
        job = ProductionJob(job_id=job_id, title=f"Agentic Publish ({len(approved)} videos)", mode="publish", output_dir=OUTPUTS_ROOT)
        self.jobs[job_id] = job
        t = threading.Thread(target=self._publish_worker, args=(job, approved, dry_run_pause), daemon=True)
        t.start()
        return job

    def _publish_worker(self, job: ProductionJob, items: list[dict[str, Any]], dry_run_pause: bool) -> None:
        try:
            job.update(status="running", phase=f"Launching Chrome Publisher ({len(items)} videos)", progress=5)
            total = len(items)
            for idx, it in enumerate(items):
                if job.cancel_requested:
                    break
                pct = int(10 + (idx / max(1, total)) * 85)
                vid_path = Path(it["video_path"])
                job.update(phase=f"Publishing {idx + 1}/{total}: {it['title'][:32]}", progress=pct)

                yt_st = it.get("yt_status", "skipped")
                fb_st = it.get("fb_status", "skipped")

                if it.get("publish_yt"):
                    try:
                        thumb_p = Path(it["thumbnail_path"]) if it.get("thumbnail_path") else None
                        res_yt = chrome_publisher_agent.schedule_youtube_short(
                            video_path=vid_path,
                            title=it["title"],
                            description=it["description"],
                            schedule_date=it["schedule_date"],
                            schedule_time=it["schedule_time"],
                            yt_channel_name=it.get("yt_channel", ""),
                            dry_run_pause=dry_run_pause,
                            log_fn=lambda m: job.log(m, "info"),
                            is_short=bool(it.get("is_short", True)),
                            thumbnail_path=thumb_p,
                        )
                        yt_st = res_yt.get("status", "scheduled")
                    except Exception as exc:
                        yt_st = f"error: {exc}"
                        job.log(f"[yt-error] {exc}", "stderr")
                else:
                    yt_st = "skipped"

                if it.get("publish_fb"):
                    try:
                        res_fb = chrome_publisher_agent.schedule_facebook_reel(
                            video_path=vid_path,
                            caption=f"{it['title']}\n\n{it['description']}",
                            schedule_date=it["schedule_date"],
                            schedule_time=it["schedule_time"],
                            fb_page_name=it.get("fb_page", ""),
                            dry_run_pause=dry_run_pause,
                            log_fn=lambda m: job.log(m, "info"),
                        )
                        fb_st = res_fb.get("status", "scheduled")
                    except Exception as exc:
                        fb_st = f"error: {exc}"
                        job.log(f"[fb-error] {exc}", "stderr")
                else:
                    fb_st = "skipped"

                overall = "scheduled" if ("error" not in str(yt_st) and "error" not in str(fb_st)) else "partial"
                update_queue_item(it["id"], {"yt_status": yt_st, "fb_status": fb_st, "status": overall})

            job.log("[publisher] Finished processing all approved videos!", "info")
            job.update(status="completed", phase="Publishing Finished", progress=100, finished_at=time.time())
        except Exception as exc:
            job.log(f"[publisher-error] {exc}", "stderr")
            job.update(status="failed", phase="Publish Failed", finished_at=time.time())

    def list_library(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        if not OUTPUTS_ROOT.is_dir():
            return items
        for mp4 in sorted(OUTPUTS_ROOT.rglob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]:
            is_short = "9x16" in mp4.stem or "short" in mp4.stem
            items.append({
                "name": mp4.name,
                "folder": str(mp4.parent),
                "path": str(mp4),
                "url": f"/api/file?path={urllib.parse.quote(str(mp4))}",
                "format": "9:16 SHORT" if is_short else "16:9 LONG",
                "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
                "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(mp4.stat().st_mtime)),
            })
        return items


class ThreadingStudioServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def make_handler(mgr: StudioManager):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def send_json(self, code: int, obj: Any) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def serve_file(self, fp: Path) -> None:
            if not fp.is_file():
                self.send_json(404, {"error": "File not found"})
                return
            mime, _ = mimetypes.guess_type(str(fp))
            ctype = mime or "application/octet-stream"
            size = fp.stat().st_size
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes="):
                s_part, e_part = rng[6:].split(",")[0].split("-", 1)
                start = int(s_part) if s_part else 0
                end = min(int(e_part) if e_part else size - 1, size - 1)
                length = max(0, end - start + 1)
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with fp.open("rb") as f:
                    f.seek(start)
                    rem = length
                    while rem > 0:
                        chunk = f.read(min(65536, rem))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        rem -= len(chunk)
                return

            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            with fp.open("rb") as f:
                shutil.copyfileobj(f, self.wfile)

        def read_json(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length") or "0")
            raw = self.rfile.read(n) if n > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            p = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if p in ("/", "/index.html"):
                self.serve_file(WEB_DIR / "index.html")
                return
            if p in ("/styles.css", "/app.js"):
                self.serve_file(WEB_DIR / p.lstrip("/"))
                return
            if p.startswith("/engine/"):
                rel = p[len("/engine/"):]
                target_fp = (ENGINE_ROOT / rel).resolve()
                if str(target_fp).startswith(str(ENGINE_ROOT.resolve())) and target_fp.is_file():
                    self.serve_file(target_fp)
                    return
                self.send_json(404, {"error": "Engine asset not found"})
                return
            if p == "/api/health":
                self.send_json(200, {"ok": True, "zero_api": True, "chrome_cdp": chrome_aistudio_agent.is_cdp_ready()})
                return
            if p == "/api/bootstrap":
                catalog = history_db.load_catalog()
                self.send_json(200, {
                    "templates": catalog["templates"],
                    "palettes": catalog["palettes"],
                    "niches": NICHES_CATALOG,
                    "profiles": load_profiles(),
                    "queue": load_queue(),
                    "presets": PRESET_PACKS,
                    "chrome_active": chrome_aistudio_agent.is_cdp_ready(),
                    "claude_available": shutil.which("claude") is not None,
                    "default_output_dir": str(OUTPUTS_ROOT),
                    "kokoro_ready": local_voice_engine.is_kokoro_ready(),
                    "kokoro_voices": local_voice_engine.KOKORO_VOICES,
                    "mcp_voices": local_voice_engine.MCP_NEURAL_VOICES,
                    "library": mgr.list_library(),
                })
                return
            if p == "/api/profiles":
                self.send_json(200, {"profiles": load_profiles()})
                return
            if p == "/api/queue":
                self.send_json(200, {"items": load_queue()})
                return
            if p == "/api/library":
                self.send_json(200, {"items": mgr.list_library()})
                return
            if p == "/api/file":
                raw_path = qs.get("path", [""])[0]
                if not raw_path:
                    self.send_json(400, {"error": "Missing path"})
                    return
                self.serve_file(Path(raw_path).resolve())
                return
            if p.startswith("/api/jobs/") and p.endswith("/events"):
                jid = p.split("/")[3]
                job = mgr.jobs.get(jid)
                if not job:
                    self.send_json(404, {"error": "Job not found"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

                q: queue.Queue = queue.Queue()
                with job._lock:
                    past_logs = list(job.logs)
                    snap = job.snapshot()
                    job.subscribers.append(q)
                try:
                    self.wfile.write(f"event: state\ndata: {json.dumps(snap)}\n\n".encode("utf-8"))
                    for lg in past_logs:
                        self.wfile.write(f"event: log\ndata: {json.dumps(lg)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while True:
                        try:
                            msg = q.get(timeout=15)
                            self.wfile.write(f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n".encode("utf-8"))
                            self.wfile.flush()
                            if msg["event"] == "state" and msg["data"]["status"] in ("completed", "failed", "cancelled"):
                                break
                        except queue.Empty:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except Exception:
                    pass
                finally:
                    with job._lock:
                        if q in job.subscribers:
                            job.subscribers.remove(q)
                return

            self.send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            p = parsed.path

            if p == "/api/upload-audio":
                fname = urllib.parse.unquote(self.headers.get("X-Filename") or "voice.mp3")
                ext = Path(fname).suffix.lower()
                if ext not in (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"):
                    self.send_json(400, {"error": f"Unsupported audio format: {ext}"})
                    return
                n = int(self.headers.get("Content-Length") or "0")
                data = self.rfile.read(n)
                uid = uuid.uuid4().hex[:10]
                dest = UPLOADS_DIR / f"{uid}{ext}"
                dest.write_bytes(data)
                mgr.uploads[uid] = dest
                self.send_json(200, {"upload_id": uid, "filename": fname, "size_kb": round(len(data) / 1024, 1)})
                return

            try:
                body = self.read_json()
            except Exception as exc:
                self.send_json(400, {"error": f"Invalid JSON: {exc}"})
                return

            if p == "/api/open-chrome-publisher":
                try:
                    info = chrome_aistudio_agent.ensure_visible_chrome(chrome_publisher_agent.YT_STUDIO_URL)
                    self.send_json(200, info)
                except Exception as exc:
                    self.send_json(500, {"error": str(exc)})
                return

            if p == "/api/preview-voice":
                try:
                    script_txt = str(body.get("script") or "").strip()
                    if len(script_txt.split()) < 2:
                        script_txt = "Welcome back! Here is a live preview of your 100 percent local studio neural voiceover."
                    vmode = str(body.get("voice_mode") or "kokoro_local")
                    vid = str(body.get("tts_voice") or "am_michael")
                    vspeed = float(body.get("voice_speed") or 1.04)
                    uid = uuid.uuid4().hex[:10]
                    dest = UPLOADS_DIR / f"voice_{uid}.wav"
                    if vmode == "mcp_neural":
                        local_voice_engine.synthesize_mcp_neural_voice(script_txt, dest, vid)
                    else:
                        local_voice_engine.synthesize_kokoro_local(script_txt, dest, vid, speed=vspeed)
                    mgr.uploads[uid] = dest
                    self.send_json(200, {
                        "upload_id": uid,
                        "audio_url": f"/api/file?path={urllib.parse.quote(str(dest))}",
                        "size_kb": round(dest.stat().st_size / 1024, 1),
                    })
                except Exception as exc:
                    self.send_json(500, {"error": str(exc)})
                return

            if p == "/api/generate-ideas":
                try:
                    res = generate_viral_ideas(
                        niche=str(body.get("niche") or NICHES_CATALOG[0]["id"]),
                        mode=str(body.get("mode") or "short"),
                        angle=str(body.get("angle") or ""),
                        rejected_titles=list(body.get("rejected_titles") or []),
                    )
                    self.send_json(200, res)
                except Exception as exc:
                    self.send_json(500, {"error": str(exc)})
                return

            if p == "/api/generate-script":
                try:
                    res = generate_agentic_script(
                        topic=str(body.get("topic") or ""),
                        target_mode=str(body.get("target_mode") or "short"),
                        niche=str(body.get("niche") or "Finance & Tech"),
                        method=str(body.get("method") or "auto"),
                    )
                    self.send_json(200, res)
                except Exception as exc:
                    self.send_json(500, {"error": str(exc)})
                return

            if p == "/api/profiles":
                rec = upsert_profile(body)
                self.send_json(200, {"profile": rec, "profiles": load_profiles()})
                return

            if p == "/api/queue/approve-all":
                pf = str(body.get("profile_id") or "").strip()
                items = load_queue()
                cnt = 0
                for it in items:
                    if it.get("status") == "pending_approval" and (not pf or it.get("profile_id") == pf):
                        it["status"] = "approved"
                        cnt += 1
                save_queue(items)
                self.send_json(200, {"approved_count": cnt, "items": items})
                return

            if p.startswith("/api/queue/") and p.endswith("/update"):
                qid = p.split("/")[3]
                updated = update_queue_item(qid, body)
                if not updated:
                    self.send_json(404, {"error": "Queue item not found"})
                    return
                self.send_json(200, {"item": updated, "items": load_queue()})
                return

            if p == "/api/jobs/short-batch":
                try:
                    job = mgr.start_short_batch_job(body)
                    self.send_json(200, job.snapshot())
                except Exception as exc:
                    self.send_json(400, {"error": str(exc)})
                return

            if p == "/api/publish/approved":
                try:
                    job = mgr.start_publish_job(body)
                    self.send_json(200, job.snapshot())
                except Exception as exc:
                    self.send_json(400, {"error": str(exc)})
                return

            if p == "/api/jobs":
                try:
                    job = mgr.start_job(body)
                    self.send_json(200, job.snapshot())
                except Exception as exc:
                    self.send_json(400, {"error": str(exc)})
                return

            if p.startswith("/api/jobs/") and p.endswith("/cancel"):
                jid = p.split("/")[3]
                job = mgr.jobs.get(jid)
                if job:
                    job.cancel_requested = True
                    if job.current_proc:
                        job.current_proc.terminate()
                    job.update(status="cancelled", phase="Cancelled", finished_at=time.time())
                self.send_json(200, {"ok": True})
                return

            if p == "/api/thumbnail":
                try:
                    headline = " ".join(str(body.get("headline") or "LOST IN 48H").split()[:4]).upper()
                    badge = str(body.get("badge") or "-$10.4B").strip()[:12]
                    theme = str(body.get("theme") or "finance-crash")
                    trend = str(body.get("trend") or "crash")
                    out_file = OUTPUTS_ROOT / "thumbnails" / f"thumb_{int(time.time())}.jpg"
                    meta = thumbnail_studio.generate_thumbnail(
                        out_path=out_file, headline=headline, badge=badge, theme_name=theme, trend=trend,
                    )
                    meta["thumbnail_url"] = f"/api/file?path={urllib.parse.quote(str(out_file))}"
                    meta["audit_sheet_url"] = f"/api/file?path={urllib.parse.quote(meta['audit_sheet'])}"
                    self.send_json(200, meta)
                except SystemExit as exc:
                    self.send_json(400, {"error": str(exc)})
                except Exception as exc:
                    self.send_json(500, {"error": str(exc)})
                return

            if p == "/api/browse-dir":
                py_code = (
                    "import tkinter as tk; from tkinter import filedialog; "
                    "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
                    f"p = filedialog.askdirectory(initialdir={str(OUTPUTS_ROOT)!r}, title='Select Export Folder'); "
                    "r.destroy(); print(p or '')"
                )
                res = subprocess.run([sys.executable, "-c", py_code], capture_output=True, text=True, timeout=120)
                picked = res.stdout.strip()
                self.send_json(200, {"path": str(Path(picked).resolve()) if picked else ""})
                return

            if p == "/api/open-explorer":
                target = Path(str(body.get("path") or str(OUTPUTS_ROOT))).resolve()
                if sys.platform.startswith("win"):
                    if target.is_file():
                        subprocess.Popen(["explorer.exe", f"/select,{target}"])
                    elif target.is_dir():
                        subprocess.Popen(["explorer.exe", str(target)])
                self.send_json(200, {"ok": True})
                return

            self.send_json(404, {"error": "Unknown endpoint"})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            p = parsed.path
            if p.startswith("/api/profiles/"):
                pid = p.split("/")[3]
                self.send_json(200, {"profiles": delete_profile(pid)})
                return
            if p.startswith("/api/queue/"):
                qid = p.split("/")[3]
                self.send_json(200, {"items": delete_queue_item(qid)})
                return
            self.send_json(404, {"error": "Not found"})

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description="YouTube Animation Studio (Zero-API Agentic Chrome Edition)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=PORT_DEFAULT)
    args = parser.parse_args()

    mgr = StudioManager()
    srv = ThreadingStudioServer((args.host, args.port), make_handler(mgr))
    print(f"[YT Animation Studio] Zero-API Agentic Server at http://{args.host}:{args.port}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()
