import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps';
import type { RecentVideo, ReelStyle, RenderJobStatus, StudioState } from '../shared/types.js';

const app = new App({ name: 'ReelCraft', version: '1.0.0' }, {});

let state: StudioState = {
  outdir: '',
  styles: [],
  recent: [],
  activeJobs: [],
};
let selectedStyleId: string | null = null;
let initialTopic = '';
let pollTimer: number | null = null;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

function showBanner(msg: string, isErr = false): void {
  const el = $('status-banner');
  if (!msg) {
    el.classList.add('hidden');
    return;
  }
  el.textContent = msg;
  el.classList.toggle('err', isErr);
  el.classList.remove('hidden');
}

function getSelectedStyle(): ReelStyle | undefined {
  return state.styles.find((s) => s.id === selectedStyleId) ?? state.styles[0];
}

function renderSidebar(): void {
  const list = $('style-list');
  list.innerHTML = '';

  const groups: Array<[string, ReelStyle['kind']]> = [
    ['Quick Render (MCP)', 'quick'],
    ['Viral Short Explainers', 'engine'],
    ['Funny Videos', 'funny'],
    ['Stick-Figure Long Videos', 'stick'],
    ['Stories & Films', 'story'],
    ['Documentaries', 'doc'],
    ['Motivation', 'motivation'],
    ['Long-Form Studios', 'long'],
  ];

  for (const [label, kind] of groups) {
    const subset = state.styles.filter((s) => s.kind === kind);
    if (!subset.length) continue;

    const g = document.createElement('div');
    g.className = 'style-group-label';
    g.textContent = label;
    list.appendChild(g);

    for (const s of subset) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'style-item' + (s.id === selectedStyleId ? ' active' : '');
      btn.innerHTML = `<span class="st-name"></span><span class="st-tag"></span>`;
      btn.querySelector('.st-name')!.textContent = s.title;
      btn.querySelector('.st-tag')!.textContent = s.kind === 'quick' ? 'Direct MCP build' : s.skill;
      btn.onclick = () => {
        selectedStyleId = s.id;
        showBanner('');
        renderSidebar();
        renderWorkspace();
      };
      list.appendChild(btn);
    }
  }
}

function renderWorkspace(): void {
  const style = getSelectedStyle();
  const header = $('style-header');
  const form = $('form-area');

  if (!style) {
    header.innerHTML = '<h2>Loading ReelCraft…</h2>';
    form.innerHTML = '';
    return;
  }

  header.innerHTML = `<h2></h2><p></p>`;
  header.querySelector('h2')!.textContent = style.title;
  header.querySelector('p')!.textContent = style.description;
  form.innerHTML = '';

  if (style.kind === 'quick') {
    const nameField = document.createElement('div');
    nameField.className = 'field';
    nameField.innerHTML = `<label for="q-name">Video Name</label><input id="q-name" type="text" value="${style.id}-reel" />`;

    const row = document.createElement('div');
    row.className = 'row';
    row.innerHTML = `
      <div class="field">
        <label for="q-plat">Finish Platform</label>
        <select id="q-plat">
          <option value="shorts" selected>YouTube Shorts</option>
          <option value="reels">Instagram / FB Reels</option>
          <option value="tiktok">TikTok</option>
          <option value="youtube">YouTube 16:9</option>
          <option value="">Raw MP4 (skip finish)</option>
        </select>
      </div>
      <div class="field">
        <label for="q-thumb">Thumbnail Text (optional)</label>
        <input id="q-thumb" type="text" placeholder="2-4 punchy words" />
      </div>
    `;

    const specField = document.createElement('div');
    specField.className = 'field';
    const exampleJson = JSON.stringify(style.example ?? {}, null, 2);
    specField.innerHTML = `<label for="q-spec">Spec JSON</label><textarea id="q-spec" class="code" rows="8"></textarea>`;
    (specField.querySelector('#q-spec') as HTMLTextAreaElement).value = exampleJson;

    const actions = document.createElement('div');
    actions.className = 'actions';
    const renderBtn = document.createElement('button');
    renderBtn.type = 'button';
    renderBtn.className = 'btn primary';
    renderBtn.textContent = 'Render directly via MCP';
    renderBtn.onclick = async () => {
      const name = ($<HTMLInputElement>('q-name').value || style.id).trim();
      const plat = $<HTMLSelectElement>('q-plat').value;
      const thumb = $<HTMLInputElement>('q-thumb').value.trim();
      let spec: Record<string, unknown>;
      try {
        spec = JSON.parse($<HTMLTextAreaElement>('q-spec').value);
      } catch (err) {
        showBanner(`Invalid Spec JSON: ${(err as Error).message}`, true);
        return;
      }
      renderBtn.disabled = true;
      showBanner(`Starting ${style.title} render inside ReelCraft MCP…`);
      try {
        const res = await app.callServerTool({
          name: 'app_start_quick_render',
          arguments: {
            skill: style.id,
            name,
            spec,
            ...(plat ? { finishFor: plat } : {}),
            ...(thumb ? { thumbText: thumb } : {}),
          },
        });
        const job = (res.structuredContent as { job?: RenderJobStatus } | undefined)?.job;
        if (job) {
          renderJob(job);
          startPolling(job.id);
        }
      } catch (err) {
        showBanner(`Render error: ${(err as Error).message}`, true);
      } finally {
        renderBtn.disabled = false;
      }
    };

    actions.appendChild(renderBtn);
    form.append(nameField, row, specField, actions);
    return;
  }

  // Narrated / Antigravity skill styles — runs directly in the current conversation via app.sendMessage!
  const topicField = document.createElement('div');
  topicField.className = 'field';
  const isFunny = style.kind === 'funny';
  topicField.innerHTML = `
    <label for="ai-topic">${isFunny ? 'The joke (the situation, how it goes wrong, the punchline)' : 'What is the video about?'}</label>
    <textarea id="ai-topic" rows="4"></textarea>
  `;
  (topicField.querySelector('#ai-topic') as HTMLTextAreaElement).placeholder = isFunny
    ? 'e.g. A guy tries to look cool leaning on a wall at a party. The wall is a door.'
    : style.kind === 'stick'
      ? 'e.g. Why did people in the Middle Ages think the Earth was flat? (They mostly didn’t.)'
      : 'e.g. Why does a US quarter have exactly 119 ridges, and how did they stop 1690s London criminals?';
  const topicArea = topicField.querySelector('#ai-topic') as HTMLTextAreaElement;
  if (initialTopic) topicArea.value = initialTopic;

  const voiceField = document.createElement('div');
  voiceField.className = 'field';
  voiceField.innerHTML = `
    <label for="ai-vo">Voiceover path (optional — leave empty for local Kokoro-82M)</label>
    <input id="ai-vo" type="text" placeholder="Leave empty for free offline Kokoro-82M voiceover" />
  `;

  const caps = app.getHostCapabilities();
  const canSendMessage = Boolean(caps?.message);

  const actions = document.createElement('div');
  actions.className = 'actions';

  const buildPrompt = () => {
    const topic = topicArea.value.trim();
    const vo = $<HTMLInputElement>('ai-vo').value.trim();
    let prompt =
      `Use the installed \`${style.skill}\` skill (and \`visual-motion-critic\` / \`youtube-monetization-director\`) to create this video:\n\n` +
      `${topic}\n\n` +
      (style.brief ? `${style.brief}\n\n` : '') +
      `Save the finished MP4, thumbnail JPG, and publish text inside: "${state.outdir}"\n` +
      `Use 100% copyright-free sound (composed music / CC0 SFX) and local offline voiceover (Kokoro-82M) if narrated.`;
    if (state.italian?.on) {
      prompt +=
        `\nLANGUAGE: ITALIAN. Every word must be in natural Italian for viewers in Italy: the script, on-screen text, captions, ` +
        `thumbnail text, title and description. Voice it with the free Kokoro Italian voice ${state.italian.voice} ` +
        `(unless I give my own recording below), and time the captions to the Italian speech.`;
    }
    if (vo) prompt += `\nUse my voiceover file: "${vo}".`;
    return prompt;
  };

  if (canSendMessage) {
    const sendBtn = document.createElement('button');
    sendBtn.type = 'button';
    sendBtn.className = 'btn primary';
    sendBtn.textContent = 'Create in this chat';
    sendBtn.onclick = async () => {
      if (!topicArea.value.trim()) {
        topicArea.focus();
        showBanner('Enter a topic or script idea first.', true);
        return;
      }
      sendBtn.disabled = true;
      try {
        await app.sendMessage({
          role: 'user',
          content: [{ type: 'text', text: buildPrompt() }],
        });
        showBanner('Sent directly to your active Antigravity conversation (no new window opened).');
      } catch (err) {
        showBanner(`Could not send message: ${(err as Error).message}`, true);
      } finally {
        sendBtn.disabled = false;
      }
    };
    actions.appendChild(sendBtn);
  } else {
    const hint = document.createElement('span');
    hint.className = 'muted';
    hint.textContent = 'Open ReelCraft in the side pane inside a conversation to send prompts directly to chat, or copy the prompt below:';
    const copyBtn = document.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'btn secondary';
    copyBtn.textContent = 'Copy Prompt';
    copyBtn.onclick = async () => {
      if (!topicArea.value.trim()) {
        topicArea.focus();
        showBanner('Enter a topic first.', true);
        return;
      }
      try {
        await navigator.clipboard.writeText(buildPrompt());
        showBanner('Prompt copied to clipboard.');
      } catch {
        showBanner(buildPrompt());
      }
    };
    actions.append(copyBtn, hint);
  }

  form.append(topicField, voiceField, actions);
}

function renderJob(job: RenderJobStatus): void {
  const panel = $('job-panel');
  panel.classList.remove('hidden');
  panel.innerHTML = `
    <div class="section-header">
      <strong>${job.name} (${job.skill})</strong>
      <span class="badge">${job.state} · ${job.seconds}s</span>
    </div>
    <pre></pre>
  `;
  panel.querySelector('pre')!.textContent = job.logTail.join('\n') || 'Working…';
}

function startPolling(jobId: string): void {
  if (pollTimer !== null) window.clearInterval(pollTimer);
  pollTimer = window.setInterval(async () => {
    try {
      const res = await app.callServerTool({
        name: 'app_poll_job',
        arguments: { jobId },
      });
      const job = (res.structuredContent as { job?: RenderJobStatus } | undefined)?.job;
      if (!job) return;
      renderJob(job);
      if (job.state === 'done' || job.state === 'failed') {
        if (pollTimer !== null) window.clearInterval(pollTimer);
        pollTimer = null;
        showBanner(
          job.state === 'done'
            ? `Rendered ${job.video ?? job.name} in ${job.seconds}s.`
            : `Render failed: ${job.error ?? 'Check logs above.'}`,
          job.state === 'failed',
        );
        await refreshState();
      }
    } catch {
      if (pollTimer !== null) window.clearInterval(pollTimer);
      pollTimer = null;
    }
  }, 1500);
}

function renderRecent(): void {
  const grid = $('recent-grid');
  const count = $('recent-count');
  $('outdir-label').textContent = state.outdir;
  count.textContent = `${state.recent.length} video${state.recent.length === 1 ? '' : 's'}`;
  grid.innerHTML = '';

  if (!state.recent.length) {
    grid.innerHTML = '<div class="muted">No rendered MP4s in the output folder yet.</div>';
    return;
  }

  for (const item of state.recent) {
    const card = document.createElement('div');
    card.className = 'video-card';

    if (item.thumbDataUrl) {
      const img = document.createElement('img');
      img.className = 'video-thumb';
      img.src = item.thumbDataUrl;
      img.alt = item.name;
      card.appendChild(img);
    } else {
      const ph = document.createElement('div');
      ph.className = 'video-thumb';
      ph.textContent = item.skill || 'MP4';
      card.appendChild(ph);
    }

    const body = document.createElement('div');
    body.className = 'video-body';
    const title = document.createElement('div');
    title.className = 'video-title';
    title.textContent = item.name;
    title.title = item.video;

    const meta = document.createElement('div');
    meta.className = 'video-meta';
    const mb = (item.sizeBytes / (1024 * 1024)).toFixed(1);
    meta.textContent = `${item.skill || 'video'} · ${mb} MB`;

    const revealBtn = document.createElement('button');
    revealBtn.type = 'button';
    revealBtn.className = 'btn secondary small';
    revealBtn.textContent = 'Show in Folder';
    revealBtn.onclick = async () => {
      await app.callServerTool({
        name: 'app_reveal_file',
        arguments: { fileName: item.video },
      });
    };

    body.append(title, meta, revealBtn);
    card.appendChild(body);
    grid.appendChild(card);
  }
}

function applyState(next: Partial<StudioState> & { initialStyleId?: string | null; initialTopic?: string | null }): void {
  if (next.outdir) state.outdir = next.outdir;
  if (Array.isArray(next.styles)) state.styles = next.styles;
  if (Array.isArray(next.recent)) state.recent = next.recent;
  if (Array.isArray(next.activeJobs)) state.activeJobs = next.activeJobs;
  if (next.italian) state.italian = next.italian;
  if (next.initialStyleId && state.styles.some((s) => s.id === next.initialStyleId)) {
    selectedStyleId = next.initialStyleId;
  } else if (!selectedStyleId && state.styles.length) {
    selectedStyleId = state.styles[0].id;
  }
  if (next.initialTopic) initialTopic = next.initialTopic;

  renderSidebar();
  renderWorkspace();
  renderRecent();
}

async function refreshState(): Promise<void> {
  try {
    const res = await app.callServerTool({ name: 'app_get_state', arguments: {} });
    if (res.structuredContent) {
      applyState(res.structuredContent as unknown as StudioState);
    }
  } catch (err) {
    showBanner(`Could not refresh state: ${(err as Error).message}`, true);
  }
}

// Register handlers BEFORE connect() per MCP Apps lifecycle rules
app.ontoolinput = ({ arguments: args }) => {
  const a = (args ?? {}) as { styleId?: string; topic?: string };
  if (a.styleId) selectedStyleId = a.styleId;
  if (a.topic) initialTopic = a.topic;
};

app.ontoolresult = (result) => {
  if (result?.structuredContent) {
    applyState(result.structuredContent as unknown as StudioState);
  }
};

app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

$('open-folder-btn').onclick = async () => {
  await app.callServerTool({ name: 'app_reveal_file', arguments: {} });
};

$('refresh-btn').onclick = async () => {
  await refreshState();
  showBanner('Refreshed output folder.');
};

async function boot(): Promise<void> {
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);

  if (!state.styles.length) {
    await refreshState();
  }
}

boot().catch((err) => {
  showBanner(`Failed to connect MCP App: ${(err as Error).message}`, true);
});
