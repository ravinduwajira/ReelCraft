import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { z } from 'zod';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const HOME = os.homedir();
const REELCRAFT_ROOT = path.resolve(__dirname, '../../..');
const SETTINGS_FILE = path.join(REELCRAFT_ROOT, 'settings.json');
const SKILLS_DIR = path.join(HOME, 'claude-animation-skills', 'skills');
const FINISH_SCRIPT = path.join(HOME, 'claude-video-skills', 'finish', 'tools', 'finish.py');
const APP_URI = 'ui://reelcraft/app.html';
const PANE_META = {
    ui: { resourceUri: APP_URI },
    'com.google.antigravity/ui': {
        entrypoints: [
            { type: 'aux_pane', title: 'ReelCraft' },
            { type: 'global', title: 'ReelCraft' },
        ],
    },
};
const APP_ONLY_META = {
    ui: { visibility: ['app'] },
};
const QUICK_META = [
    ['graph', 'Line graph'],
    ['map-route', 'Map route'],
    ['breakdown', 'Exploded view'],
    ['minimalistic-graphics', 'Rising steps'],
    ['dan-koe', 'Branching line'],
    ['kurzgesagt', 'Flat space'],
    ['low-poly', 'Low-poly'],
    ['minecraft', 'Block build'],
];
const COMEDY_BRIEF = 'This is a COMEDY SKIT, not an explainer. Vertical 9:16 (1080x1920), 20 to 40 seconds. Open on the situation already ' +
    'happening in the first second (no title card, no intro), one clear premise, escalate in threes, hold a short silent beat, ' +
    'then land the punchline in the last 2 to 3 seconds, and if you can, end so it loops back into the start. Big readable faces ' +
    'and reactions, cartoon timing, cartoon sound effects made in code or CC0 only, and composed playful music. Captions on the ' +
    'spoken words, kept out of the app buttons (top 12%, bottom 25%, right 16%). Playful, never mean: no real people, brands or ' +
    'franchise characters. No watermark.';
const AGENT_STYLES = [
    {
        id: 'stick-figure',
        title: 'Stick-figure explainer',
        kind: 'engine',
        skill: 'viral-short-formats',
        description: 'Bright 9:16 cartoon/multi-style explainer reel (30-58s) with expressive 2D acting, whip transitions, and word-synced captions.',
    },
    {
        id: 'zach-d-films',
        title: '3D cartoon explainer',
        kind: 'engine',
        skill: 'threejs-animation',
        description: '3D cartoon "what if" explainer short (9:16, 30-45s) with dramatic camera moves and crisp narration.',
    },
    {
        id: 'funny-stick',
        title: 'Stickman comedy skit',
        kind: 'funny',
        skill: 'viral-short-formats',
        description: '15-45s stick-figure skit: a normal situation, a fail that gets worse and worse, and a punchline, with big cartoon faces, boings, smacks and whooshes.',
        brief: COMEDY_BRIEF + ' Stick-figure physical comedy with squash and stretch and exaggerated faces. Lively voice am_adam.',
    },
    {
        id: 'funny-3d',
        title: '3D "what if" chaos',
        kind: 'funny',
        skill: 'threejs-animation',
        description: 'An absurd "what if" with 3D cartoon people: a silly question, slow-motion slapstick, an escalating chain reaction and a twist ending.',
        brief: COMEDY_BRIEF + ' Play the silly question completely straight, then let it go wrong: slow-motion slapstick, a chain reaction that escalates, a twist ending. Nobody really hurt.',
    },
    {
        id: 'funny-pov',
        title: 'Relatable POV skit',
        kind: 'funny',
        skill: 'character-acting-2d',
        description: 'A "POV:" or "me when…" skit acted by cartoon characters: an everyday moment everyone knows, quick lines, a silent reaction beat and a punchline.',
        brief: COMEDY_BRIEF + ' A relatable "POV:" / "me when…" moment (school, work, family, money) acted by cartoon characters; put the POV line on screen in the first second. No narrator; a funny voice for each character.',
    },
    {
        id: 'funny-animals',
        title: 'Talking animal comedy',
        kind: 'funny',
        skill: 'character-acting-2d',
        description: 'Animals with big opinions: a dramatic cat, a clueless dog, a sarcastic crow. Short dialogue, comic timing and an ending people rewatch.',
        brief: COMEDY_BRIEF + ' Talking animals with big human opinions (a dramatic cat, a clueless dog, a sarcastic crow), snappy dialogue. No narrator; a funny voice for each animal.',
    },
    {
        id: 'stick-long',
        title: 'Stick-figure explainer, long',
        kind: 'stick',
        skill: 'viral-short-formats',
        description: '3-15 minute 16:9 YouTube explainer in the stick-figure cartoon style, told in chapters with a host stick figure, a cold open, captions, a composed underscore and a drawn 16:9 thumbnail.',
        brief: 'Long 16:9 YouTube explainer (1920x1080), about 8 minutes unless I say otherwise, told in chapters by a host stick figure: ' +
            'a cold open on the most surprising fact, chapters that each pose a question and answer it with concrete examples, captions, ' +
            'a composed underscore, a chapter list for the description, and a drawn 16:9 thumbnail (big host with one emotion, one hero prop, ' +
            '2 to 4 words; never a frame grab). Check facts and never invent numbers. No watermark.',
    },
    {
        id: 'story-short',
        title: 'Short story reel',
        kind: 'story',
        skill: 'character-acting-2d',
        description: '30-90s animated story for Reels, Shorts, or TikTok with expressive 2-bone IK characters, moving camera, offline voices, and music.',
    },
    {
        id: 'story-long',
        title: 'Short film',
        kind: 'story',
        skill: 'character-acting-2d',
        description: '2-15 minute animated short film for YouTube with narrator, character voices, score, and sound effects.',
    },
    {
        id: 'doc-short',
        title: 'Documentary short',
        kind: 'doc',
        skill: 'documentary-archive-wall',
        description: '45-60s vertical documentary teaser for Shorts and Reels with corkboard archive visuals, route maps, and payoff.',
    },
    {
        id: 'doc-long',
        title: 'Documentary',
        kind: 'doc',
        skill: 'documentary-archive-wall',
        description: '5-25 minute researched YouTube documentary with Evidence Corkboard Wall, public-domain archive photos, maps, and composed score.',
    },
    {
        id: 'motivation-short',
        title: 'Motivation short',
        kind: 'motivation',
        skill: 'silhouette-motivation-cinema',
        description: '15-60s silhouette motivation reel with atmospheric architectural sets, bold keywords, and warm lighting.',
    },
    {
        id: 'motivation-stickman',
        title: 'Stickman motivation',
        kind: 'motivation',
        skill: 'silhouette-motivation-cinema',
        description: '15-45s wordless or text-driven silhouette parable with time-passing props (calendar, plant, jar, phone).',
    },
    {
        id: 'explainroo',
        title: 'Narrated explainer',
        kind: 'long',
        skill: 'kinetic-story-director',
        description: 'Full multi-style explainer with offline Kokoro-82M voiceover, animated 2D IK acting & diagrams synced to word timestamps.',
    },
    {
        id: 'manim-composer',
        title: 'Maths & science',
        kind: 'long',
        skill: 'manim-composer',
        description: '3Blue1Brown-style equations, graphs, and mathematical animations rendered with ManimCE.',
    },
    {
        id: 'remotion-create',
        title: 'Remotion video',
        kind: 'long',
        skill: 'remotion-best-practices',
        description: 'Programmatic React video in Remotion with 3D terrain, maps, captions, and MP4 export.',
    },
];
const JOBS = new Map();
async function getOutdir() {
    try {
        const raw = await fs.readFile(SETTINGS_FILE, 'utf8');
        const parsed = JSON.parse(raw);
        if (parsed.outdir && parsed.outdir.trim()) {
            await fs.mkdir(parsed.outdir, { recursive: true });
            return parsed.outdir;
        }
    }
    catch {
        // use default
    }
    const def = path.join(HOME, 'Videos', 'ReelCraft');
    await fs.mkdir(def, { recursive: true });
    return def;
}
async function setOutdir(nextDir) {
    const resolved = path.resolve(nextDir.trim());
    await fs.mkdir(resolved, { recursive: true });
    let settings = {};
    try {
        settings = JSON.parse(await fs.readFile(SETTINGS_FILE, 'utf8'));
    }
    catch {
        // ignore
    }
    settings.outdir = resolved;
    await fs.writeFile(SETTINGS_FILE, JSON.stringify(settings, null, 2), 'utf8');
    return resolved;
}
function slugify(s) {
    const clean = s.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    return clean.slice(0, 48) || 'reel';
}
async function loadQuickStyles() {
    const out = [];
    for (const [id, title] of QUICK_META) {
        const skillDir = path.join(SKILLS_DIR, id);
        try {
            await fs.access(path.join(skillDir, 'build.py'));
            const md = await fs.readFile(path.join(skillDir, 'SKILL.md'), 'utf8');
            const descMatch = md.match(/^description:\s*(.+)$/m);
            const description = descMatch
                ? descMatch[1].split(/\s+Use when\b/)[0].replace(/^Makes\s+/i, '').trim()
                : `Quick ${title} motion graphic.`;
            const secMatch = md.match(/^## Spec\s*$([\s\S]*?)(?=^## |$)/m);
            const jsonMatch = secMatch ? secMatch[1].match(/```json\s*([\s\S]*?)```/) : null;
            let example;
            if (jsonMatch) {
                try {
                    example = JSON.parse(jsonMatch[1]);
                }
                catch {
                    example = undefined;
                }
            }
            out.push({ id, title, kind: 'quick', skill: id, description, example });
        }
        catch {
            // skill not installed
        }
    }
    return out;
}
async function getAllStyles() {
    const quick = await loadQuickStyles();
    return [...quick, ...AGENT_STYLES];
}
async function fileToDataUrl(filePath, maxBytes = 250_000) {
    try {
        const stat = await fs.stat(filePath);
        if (stat.size > maxBytes)
            return undefined;
        const buf = await fs.readFile(filePath);
        const ext = path.extname(filePath).toLowerCase();
        const mime = ext === '.png' ? 'image/png' : 'image/jpeg';
        return `data:${mime};base64,${buf.toString('base64')}`;
    }
    catch {
        return undefined;
    }
}
async function listRecentVideos(includeThumbData = true, maxThumbs = 4) {
    const dir = await getOutdir();
    let entries = [];
    try {
        entries = await fs.readdir(dir);
    }
    catch {
        return [];
    }
    const mp4s = entries.filter((f) => f.toLowerCase().endsWith('.mp4'));
    const items = [];
    for (const name of mp4s) {
        const full = path.join(dir, name);
        try {
            const stat = await fs.stat(full);
            const stem = name.slice(0, -4);
            const dot = stem.lastIndexOf('.');
            const baseName = dot > 0 ? stem.slice(0, dot) : stem;
            const skill = dot > 0 ? stem.slice(dot + 1) : '';
            const thumbName = `${stem}.thumb.jpg`;
            const checkName = `${stem}.check.jpg`;
            const sheetName = `${stem}.sheet.jpg`;
            const pubName = `${stem}.publish.txt`;
            const hasThumb = entries.includes(thumbName);
            const hasCheck = entries.includes(checkName);
            const hasSheet = entries.includes(sheetName);
            const hasPub = entries.includes(pubName);
            items.push({
                video: name,
                videoPath: full,
                name: baseName,
                skill,
                thumb: hasThumb ? thumbName : undefined,
                sheet: hasCheck ? checkName : hasSheet ? sheetName : undefined,
                publishFile: hasPub ? pubName : undefined,
                mtime: stat.mtimeMs / 1000,
                sizeBytes: stat.size,
            });
        }
        catch {
            // skip
        }
    }
    items.sort((a, b) => b.mtime - a.mtime);
    const top = items.slice(0, 16);
    if (includeThumbData) {
        // Keep total structuredContent comfortably under 1 MiB
        for (let i = 0; i < Math.min(top.length, maxThumbs); i++) {
            if (top[i].thumb) {
                top[i].thumbDataUrl = await fileToDataUrl(path.join(dir, top[i].thumb), 250_000);
            }
        }
    }
    return top;
}
function startQuickRenderJob(skill, spec, name, finishFor, thumbText) {
    return (async () => {
        const outdir = await getOutdir();
        const buildPy = path.join(SKILLS_DIR, skill, 'build.py');
        await fs.access(buildPy);
        const stem = `${slugify(name)}.${skill}`;
        const specPath = path.join(outdir, `${stem}.json`);
        await fs.writeFile(specPath, JSON.stringify(spec, null, 2), 'utf8');
        const id = crypto.randomBytes(5).toString('hex');
        const job = {
            id,
            skill,
            name: stem,
            state: 'running',
            seconds: 0,
            logTail: [`Starting ${skill} render -> ${stem}.mp4`],
            startedAt: Date.now(),
        };
        JOBS.set(id, job);
        const env = { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' };
        const child = spawn('python', [buildPy, specPath], {
            cwd: outdir,
            env,
            windowsHide: true,
        });
        const appendLog = (chunk) => {
            const lines = chunk.toString('utf8').split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
            if (lines.length) {
                job.logTail.push(...lines);
                if (job.logTail.length > 40)
                    job.logTail.splice(0, job.logTail.length - 40);
            }
            job.seconds = Math.round((Date.now() - job.startedAt) / 1000);
        };
        child.stdout?.on('data', appendLog);
        child.stderr?.on('data', appendLog);
        child.on('close', async (code) => {
            job.seconds = Math.round((Date.now() - job.startedAt) / 1000);
            const mp4Path = path.join(outdir, `${stem}.mp4`);
            if (code !== 0) {
                job.state = 'failed';
                job.error = `build.py exited with code ${code}`;
                return;
            }
            if (finishFor) {
                try {
                    await fs.access(FINISH_SCRIPT);
                    job.state = 'finishing';
                    job.logTail.push(`Finishing for ${finishFor} (audio, safe area, thumbnail)...`);
                    const fArgs = [FINISH_SCRIPT, mp4Path, '--for', finishFor];
                    if (thumbText && thumbText.trim()) {
                        fArgs.push('--thumb', thumbText.trim().slice(0, 60));
                    }
                    await new Promise((resolve) => {
                        const fin = spawn('python', fArgs, { cwd: outdir, env, windowsHide: true });
                        fin.stdout?.on('data', appendLog);
                        fin.stderr?.on('data', appendLog);
                        fin.on('close', () => resolve());
                    });
                }
                catch {
                    // finish script optional
                }
            }
            job.video = `${stem}.mp4`;
            job.thumbDataUrl = await fileToDataUrl(path.join(outdir, `${stem}.thumb.jpg`), 250_000);
            job.seconds = Math.round((Date.now() - job.startedAt) / 1000);
            job.state = 'done';
        });
        return publicJob(job);
    })();
}
function publicJob(j) {
    return {
        id: j.id,
        skill: j.skill,
        name: j.name,
        state: j.state,
        seconds: j.state === 'running' || j.state === 'finishing'
            ? Math.round((Date.now() - j.startedAt) / 1000)
            : j.seconds,
        logTail: j.logTail.slice(-15),
        video: j.video,
        thumbDataUrl: j.thumbDataUrl,
        error: j.error,
    };
}
async function getItalian() {
    try {
        const s = JSON.parse(await fs.readFile(SETTINGS_FILE, 'utf8'));
        return { on: Boolean(s.italian), voice: s.italian_voice === 'if_sara' ? 'if_sara' : 'im_nicola' };
    }
    catch {
        return { on: false, voice: 'im_nicola' };
    }
}
async function getStudioState() {
    const [outdir, styles, recent, italian] = await Promise.all([
        getOutdir(),
        getAllStyles(),
        listRecentVideos(true),
        getItalian(),
    ]);
    const activeJobs = Array.from(JOBS.values())
        .sort((a, b) => b.startedAt - a.startedAt)
        .slice(0, 6)
        .map(publicJob);
    return { outdir, styles, recent, activeJobs, italian };
}
async function readAppHtml() {
    const envHtml = process.env.REELCRAFT_APP_HTML;
    const candidates = [
        envHtml,
        path.resolve(__dirname, '../ui/index.html'),
        path.resolve(__dirname, '../../dist/ui/index.html'),
    ].filter(Boolean);
    for (const c of candidates) {
        try {
            const html = await fs.readFile(c, 'utf8');
            if (html.trim().length > 0)
                return html;
        }
        catch {
            // try next
        }
    }
    return '<!doctype html><html><body><h1>ReelCraft MCP App UI not built yet.</h1></body></html>';
}
const server = new McpServer({
    name: 'reelcraft',
    version: '1.0.0',
});
// 1. UI Resource for the interactive MCP App
server.registerResource('ReelCraft Studio App', APP_URI, {
    description: 'Interactive ReelCraft Studio MCP App UI',
    mimeType: 'text/html;profile=mcp-app',
    _meta: { ui: { prefersBorder: false } },
}, async () => {
    const html = await readAppHtml();
    return {
        contents: [
            {
                uri: APP_URI,
                mimeType: 'text/html;profile=mcp-app',
                text: html,
            },
        ],
    };
});
// 2. Primary Pane / Global / Inline Entrypoint Tool
server.registerTool('open_reelcraft', {
    title: 'ReelCraft',
    description: 'Open the interactive ReelCraft Studio MCP App in the side pane, sidebar, or conversation. ' +
        'Lets the user pick quick motion-graphic styles or narrated Antigravity animation styles, ' +
        'render quick reels directly via MCP, trigger narrated videos in the current conversation, ' +
        'and browse recent videos in the output folder.',
    inputSchema: {
        styleId: z.string().optional().describe('Optional initial style ID to pre-select in the UI'),
        topic: z.string().optional().describe('Optional initial topic or prompt to pre-fill'),
    },
    _meta: PANE_META,
}, async ({ styleId, topic }) => {
    const state = await getStudioState();
    return {
        content: [
            {
                type: 'text',
                text: `Opened ReelCraft Studio (${state.styles.length} styles available, ${state.recent.length} recent videos in ${state.outdir}).`,
            },
        ],
        structuredContent: {
            ...state,
            initialStyleId: styleId ?? null,
            initialTopic: topic ?? null,
        },
    };
});
// 3. Model-callable tools
server.registerTool('list_reelcraft_styles', {
    title: 'List ReelCraft Styles',
    description: 'List all installed quick-render and Antigravity narrated video styles supported by ReelCraft.',
    inputSchema: {},
}, async () => {
    const styles = await getAllStyles();
    return {
        content: [
            {
                type: 'text',
                text: styles.map((s) => `- ${s.id} (${s.kind} -> ${s.skill}): ${s.title} — ${s.description}`).join('\n'),
            },
        ],
        structuredContent: { styles },
    };
});
server.registerTool('list_reelcraft_videos', {
    title: 'List ReelCraft Videos',
    description: 'List recently rendered MP4 videos, thumbnails, and publish files in the ReelCraft output folder.',
    inputSchema: {},
}, async () => {
    const outdir = await getOutdir();
    const videos = await listRecentVideos(false);
    return {
        content: [
            {
                type: 'text',
                text: videos.length
                    ? `Output folder: ${outdir}\n` + videos.map((v) => `- ${v.video} (${Math.round(v.sizeBytes / 1024)} KB)`).join('\n')
                    : `No MP4 videos found yet in ${outdir}.`,
            },
        ],
        structuredContent: { outdir, videos },
    };
});
server.registerTool('render_quick_reel', {
    title: 'Render Quick Reel',
    description: 'Start rendering one of the 8 quick ReelCraft styles (graph, map-route, breakdown, minimalistic-graphics, dan-koe, kurzgesagt, low-poly, minecraft) directly into the ReelCraft output folder.',
    inputSchema: {
        skill: z.enum(['graph', 'map-route', 'breakdown', 'minimalistic-graphics', 'dan-koe', 'kurzgesagt', 'low-poly', 'minecraft']),
        name: z.string().min(1).describe('Short slug/name for the output video file'),
        spec: z.record(z.unknown()).describe('JSON spec matching the quick style schema'),
        finishFor: z.enum(['reels', 'shorts', 'tiktok', 'youtube']).optional().describe('Optional finishing target for loudness, safe area, and thumbnail'),
        thumbText: z.string().optional().describe('Optional 2-5 word thumbnail text when finishing'),
    },
}, async ({ skill, name, spec, finishFor, thumbText }) => {
    const job = await startQuickRenderJob(skill, spec, name, finishFor, thumbText);
    return {
        content: [
            {
                type: 'text',
                text: `Started quick render job ${job.id} (${skill} -> ${job.name}.mp4). Open ReelCraft or poll status to track completion.`,
            },
        ],
        structuredContent: { job },
    };
});
// 4. App-only tools (called by the MCP App UI via app.callServerTool)
server.registerTool('app_get_state', {
    title: 'Get ReelCraft App State',
    description: 'Fetch latest styles, output folder, recent videos, and render jobs for the ReelCraft UI.',
    inputSchema: {},
    _meta: APP_ONLY_META,
}, async () => {
    const state = await getStudioState();
    return {
        content: [{ type: 'text', text: 'ok' }],
        structuredContent: state,
    };
});
server.registerTool('app_start_quick_render', {
    title: 'Start Quick Render (App)',
    description: 'Start a quick-style render job from the ReelCraft MCP App UI.',
    inputSchema: {
        skill: z.string(),
        name: z.string(),
        spec: z.record(z.unknown()),
        finishFor: z.enum(['reels', 'shorts', 'tiktok', 'youtube']).optional(),
        thumbText: z.string().optional(),
    },
    _meta: APP_ONLY_META,
}, async ({ skill, name, spec, finishFor, thumbText }) => {
    const job = await startQuickRenderJob(skill, spec, name, finishFor, thumbText);
    return {
        content: [{ type: 'text', text: `Started job ${job.id}` }],
        structuredContent: { job },
    };
});
server.registerTool('app_poll_job', {
    title: 'Poll Render Job (App)',
    description: 'Poll live logs and completion state for a quick render job.',
    inputSchema: {
        jobId: z.string(),
    },
    _meta: APP_ONLY_META,
}, async ({ jobId }) => {
    const job = JOBS.get(jobId);
    if (!job) {
        return {
            isError: true,
            content: [{ type: 'text', text: `Unknown job: ${jobId}` }],
        };
    }
    return {
        content: [{ type: 'text', text: job.state }],
        structuredContent: { job: publicJob(job) },
    };
});
server.registerTool('app_reveal_file', {
    title: 'Reveal Video in Explorer (App)',
    description: 'Open the ReelCraft output folder or select a rendered file in Windows Explorer.',
    inputSchema: {
        fileName: z.string().optional(),
    },
    _meta: APP_ONLY_META,
}, async ({ fileName }) => {
    const outdir = await getOutdir();
    if (fileName) {
        const target = path.resolve(outdir, fileName);
        if (!target.startsWith(path.resolve(outdir))) {
            return { isError: true, content: [{ type: 'text', text: 'Path outside output directory' }] };
        }
        spawn('explorer', ['/select,', target], { detached: true, stdio: 'ignore' }).unref();
    }
    else {
        spawn('explorer', [outdir], { detached: true, stdio: 'ignore' }).unref();
    }
    return { content: [{ type: 'text', text: 'Opened in Explorer' }], structuredContent: { ok: true } };
});
server.registerTool('app_set_outdir', {
    title: 'Set Output Folder (App)',
    description: 'Update the ReelCraft output directory in settings.json.',
    inputSchema: {
        outdir: z.string().min(1),
    },
    _meta: APP_ONLY_META,
}, async ({ outdir }) => {
    const saved = await setOutdir(outdir);
    return { content: [{ type: 'text', text: saved }], structuredContent: { outdir: saved } };
});
async function main() {
    const transport = new StdioServerTransport();
    await server.connect(transport);
}
main().catch((err) => {
    console.error('[reelcraft-mcp] fatal:', err);
    process.exit(1);
});
