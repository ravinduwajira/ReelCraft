// ---------- explainer world: camera, backgrounds, labels, charts and everyday props ----------
// World units are pixels of the frame at zoom 1: a reel is 1080 x 1920 (centre 540, 960), a wide video
// 1920 x 1080 (centre 960, 540). Every prop takes (ctx, x, y, s) where s = 1 is a normal hand-held size.
function hex2rgb(h) { const n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
function mix(a, b, t) { const A = hex2rgb(a), B = hex2rgb(b); return `rgb(${A.map((v, i) => Math.round(lerp(v, B[i], t))).join(',')})`; }
const CX = W / 2, CY = H / 2;
// where people's feet go on every set, and the top of the counter / desk / table (set by the background)
const FLOOR = WIDE ? 800 : 1280, FEET = WIDE ? 900 : 1390;
let SURFACE = FLOOR;

// camera: cam = {x, y, z, r}; depth < 1 moves less (far layers)
function applyCam(ctx, cam, depth = 1) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const z = 1 + (cam.z - 1) * depth;
  ctx.translate(W / 2, H / 2); ctx.rotate((cam.r || 0) * depth); ctx.scale(z, z);
  ctx.translate(-(CX + (cam.x - CX) * depth), -(CY + (cam.y - CY) * depth));
}
const handheld = (t, a = 4) => shake(t * .35, a, 1, 2);
// the house camera: a slow push-in with a little handheld drift. cam(t, lt) -> cam object
function pushCam(t, lt, o = {}) {
  const hh = handheld(t, o.shake ?? 3);
  return { x: (o.x ?? CX) + hh[0] + (o.panX || 0) * lt, y: (o.y ?? CY) + hh[1] + (o.panY || 0) * lt, z: (o.z ?? 1) + (o.push ?? .035) * lt, r: 0 };
}
// pop-in scale for something appearing at time `at` (seconds into the shot)
const popIn = (lt, at, d = .28) => backOut(clamp((lt - at) / d));
const fadeIn = (lt, at, d = .25) => clamp((lt - at) / d);
// a blink every ~2.7 s (face.blink)
const blinkAt = (t, seed = 0) => ((t + seed) % 2.7) < .12 ? 1 : 0;
const walkLegs = (t, sp = 9, amp = .55) => ({ L: [Math.sin(t * sp) * amp + .05, -Math.max(0, Math.sin(t * sp + 1)) * .7], R: [-Math.sin(t * sp) * amp + .05, -Math.max(0, -Math.sin(t * sp + 1)) * .7] });
const walkArms = (t, sp = 9, amp = .6) => ({ L: [.3 - Math.sin(t * sp) * amp, -.3], R: [.3 + Math.sin(t * sp) * amp, -.3] });
const C = (base, extra) => Object.assign({}, base, extra);
// arm poses (angle pairs): add to POSE from chars.js
Object.assign(POSE, {
  point: { arms: { L: [.3, -.1], R: [1.75, -.15] } },          // right arm points out to the side
  pointUp: { arms: { L: [.3, -.1], R: [2.7, .1] } },
  shrug: { arms: { L: [1.2, -2.4], R: [1.2, -2.4] } },
  think: { arms: { L: [.3, -.1], R: [.5, -2.6] } },             // hand to chin
  wave: { arms: { L: [.3, -.1], R: [2.4, .6] } },
  cheer: { arms: { L: [2.6, .2], R: [2.6, .2] } },
  facepalm: { arms: { L: [.3, -.1], R: [.4, -2.9] } },
  hold: { arms: { L: [.7, -1.3], R: [.7, -1.3] } },              // both hands in front, holding something
});

// ---------- backgrounds (draw these first, after applyCam(ctx, cam, .2 to .4) for depth) ----------
function paperGrain(ctx, x, y, w, h, a = .05, seed = 1) {
  const R = rng(seed); ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = '#000';
  for (let i = 0; i < 260; i++) ctx.fillRect(x + R() * w, y + R() * h, 3, 3);
  ctx.restore();
}
function bgPlain(ctx, top = '#fde9c9', bot = '#f7d3a6', dots = true) {
  const g = ctx.createLinearGradient(0, -400, 0, H + 400); g.addColorStop(0, top); g.addColorStop(1, bot);
  ctx.fillStyle = g; ctx.fillRect(-1500, -1500, W + 3000, H + 3000);
  if (dots) { ctx.fillStyle = 'rgba(80,50,30,.07)'; for (let y = -600; y < H + 600; y += 48) for (let x = -600; x < W + 600; x += 48) { circle(ctx, x + (y / 48 % 2) * 24, y, 3.5); ctx.fill(); } }
}
function sunburst(ctx, cx = CX, cy = CY * .8, c0 = '#fff6c9', c1 = '#ffc94a', c2 = '#f5902e', t = 0) {
  const g = ctx.createRadialGradient(cx, cy, 40, cx, cy, Math.max(W, H) * 1.1); g.addColorStop(0, c0); g.addColorStop(.45, c1); g.addColorStop(1, c2);
  ctx.fillStyle = g; ctx.fillRect(-1500, -1500, W + 3000, H + 3000);
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(t * .05);
  for (let i = 0; i < 24; i++) { ctx.rotate(TAU / 24); if (i % 2) continue; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(3000, -330); ctx.lineTo(3000, 330); ctx.closePath(); ctx.fillStyle = 'rgba(255,255,255,.14)'; ctx.fill(); }
  ctx.restore();
}
// a room: wall, skirting, floor; options window, frame, shelf, door, lamp
function bgRoom(ctx, o = {}) {
  const wall = o.wall || '#f3dcc0', floor = o.floor || '#c98f5c', fy = o.floorY ?? FLOOR; SURFACE = fy;
  ctx.fillStyle = wall; ctx.fillRect(-1500, -1500, W + 3000, fy + 1500);
  ctx.fillStyle = 'rgba(255,255,255,.18)'; for (let x = -1500; x < W + 1500; x += 90) ctx.fillRect(x, -1500, 40, fy + 1500);
  ctx.fillStyle = floor; ctx.fillRect(-1500, fy, W + 3000, 2000);
  ctx.fillStyle = 'rgba(0,0,0,.08)'; for (let x = -1500; x < W + 1500; x += 160) ctx.fillRect(x, fy, 6, 2000);
  rrect(ctx, -1500, fy - 26, W + 3000, 30, 0); fillStroke(ctx, mix(floor, '#ffffff', .25), 5);
  if (o.window !== false) drawWindow(ctx, o.windowX ?? (WIDE ? 1450 : 760), o.windowY ?? (WIDE ? 330 : 560), o.night);
  if (o.frame) { rrect(ctx, o.frame[0], o.frame[1], 170, 130, 6); fillStroke(ctx, '#fff', 6); rrect(ctx, o.frame[0] + 18, o.frame[1] + 18, 134, 94, 2); fillStroke(ctx, '#9fd3e8', 3); ctx.beginPath(); ctx.moveTo(o.frame[0] + 20, o.frame[1] + 110); ctx.lineTo(o.frame[0] + 70, o.frame[1] + 60); ctx.lineTo(o.frame[0] + 110, o.frame[1] + 95); ctx.lineTo(o.frame[0] + 150, o.frame[1] + 70); ctx.lineTo(o.frame[0] + 150, o.frame[1] + 110); ctx.closePath(); fillStroke(ctx, '#7cc36a', 0); }
  if (o.shelf) { const [sx, sy] = o.shelf; rrect(ctx, sx, sy, 300, 20, 4); fillStroke(ctx, '#a8693b', 5); drawBook(ctx, sx + 40, sy, .8, '#e0392f'); drawBook(ctx, sx + 80, sy, .9, '#2f63c9'); drawPlant(ctx, sx + 220, sy, .7); }
  if (o.door) { const dx = o.door; rrect(ctx, dx, fy - 520, 260, 520, 8); fillStroke(ctx, '#b8794a', 6); circle(ctx, dx + 220, fy - 260, 14); fillStroke(ctx, '#f2c230', 4); }
  if (o.lamp) { line(ctx, o.lamp, -400, o.lamp, 180, 5); ctx.beginPath(); ctx.moveTo(o.lamp - 90, 260); ctx.lineTo(o.lamp - 50, 170); ctx.lineTo(o.lamp + 50, 170); ctx.lineTo(o.lamp + 90, 260); ctx.closePath(); fillStroke(ctx, '#f2b52a', 6); }
  paperGrain(ctx, -200, -200, W + 400, H + 400, .04);
  return fy + (FEET - FLOOR);   // feet y
}
function drawWindow(ctx, x, y, night = false) {
  rrect(ctx, x - 150, y - 180, 300, 360, 10); fillStroke(ctx, '#ffffff', 8);
  const g = ctx.createLinearGradient(0, y - 160, 0, y + 160); g.addColorStop(0, night ? '#1d2550' : '#7cc8f2'); g.addColorStop(1, night ? '#3b3f7a' : '#d4f0ff');
  rrect(ctx, x - 130, y - 160, 260, 320, 4); ctx.fillStyle = g; ctx.fill();
  if (night) { circle(ctx, x + 60, y - 80, 34); ctx.fillStyle = '#fff6c4'; ctx.fill(); } else drawCloud(ctx, x - 30, y - 60, 60, 3);
  line(ctx, x, y - 160, x, y + 160, 8, '#ffffff'); line(ctx, x - 130, y, x + 130, y, 8, '#ffffff');
  rrect(ctx, x - 130, y - 160, 260, 320, 4); ctx.lineWidth = 6; ctx.strokeStyle = INK; ctx.stroke();
}
// shop: rows of colourful boxes on shelves, a counter in front
function bgShop(ctx, o = {}) {
  const feet = bgRoom(ctx, { wall: o.wall || '#fbe3d0', floor: o.floor || '#d9c3a5', window: false }), fy = FLOOR;
  const R = rng(o.seed || 4); const cols = ['#e0392f', '#2f63c9', '#f2b52a', '#3fa35b', '#e8649a', '#1fa59a', '#f08a24', '#7a4bc4', '#9fd3e8'];
  for (let row = 0; row < 4; row++) {
    const sy = (WIDE ? 150 : 290) + row * (WIDE ? 145 : 215);
    rrect(ctx, -800, sy, W + 1600, 18, 3); fillStroke(ctx, '#e7d3bd', 4);
    for (let x = -780; x < W + 780;) { const w = 40 + R() * 50, h = 70 + R() * (WIDE ? 50 : 110); rrect(ctx, x, sy - h, w, h, 6); fillStroke(ctx, cols[Math.floor(R() * cols.length)], 4); ctx.fillStyle = 'rgba(255,255,255,.45)'; ctx.fillRect(x + 8, sy - h * .7, w - 16, 10); x += w + 8; }
  }
  if (o.counter !== false) { const cy = fy - (WIDE ? 120 : 200); rrect(ctx, o.counterX ?? (WIDE ? 1100 : 560), cy, 900, 600, 10); fillStroke(ctx, o.counterCol || '#2f63c9', 7); rrect(ctx, (o.counterX ?? (WIDE ? 1100 : 560)) - 20, cy - 26, 940, 34, 8); fillStroke(ctx, '#e9eef6', 6); SURFACE = cy - 26; }
  return feet;
}
function bgKitchen(ctx, o = {}) {
  const feet = bgRoom(ctx, { wall: o.wall || '#e4f3ea', floor: '#d8c09a', window: o.window ?? true, windowX: WIDE ? 1500 : 820, windowY: WIDE ? 300 : 500 }), fy = FLOOR;
  ctx.save(); ctx.globalAlpha = .35; for (let y = fy - 520; y < fy - 300; y += 50) for (let x = -400; x < W + 400; x += 50) { rrect(ctx, x, y, 46, 46, 4); ctx.strokeStyle = '#9cc7b0'; ctx.lineWidth = 2; ctx.stroke(); } ctx.restore();
  const cy = fy - 260; rrect(ctx, -600, cy, W + 1200, 280, 0); fillStroke(ctx, '#f4f1ea', 6); rrect(ctx, -620, cy - 24, W + 1240, 30, 6); fillStroke(ctx, '#7d8a96', 5);
  for (let x = -500; x < W + 500; x += 260) { rrect(ctx, x, cy + 30, 230, 220, 8); fillStroke(ctx, '#ffffff', 4); line(ctx, x + 95, cy + 70, x + 135, cy + 70, 8); }
  SURFACE = cy - 24; return feet;
}
function bgOffice(ctx, o = {}) {
  const feet = bgRoom(ctx, { wall: o.wall || '#e3e9f5', floor: '#9aa6b8', window: true, windowX: WIDE ? 1550 : 850, frame: [WIDE ? 200 : 80, WIDE ? 160 : 380] }), fy = FLOOR;
  const dy = fy - 60; rrect(ctx, (WIDE ? 1080 : 420), dy - 220, 560, 26, 6); fillStroke(ctx, '#b8794a', 6);
  line(ctx, (WIDE ? 1110 : 450), dy - 194, (WIDE ? 1110 : 450), dy + 60, 10); line(ctx, (WIDE ? 1610 : 950), dy - 194, (WIDE ? 1610 : 950), dy + 60, 10);
  drawLaptop(ctx, (WIDE ? 1360 : 700), dy - 220, 1.1);
  SURFACE = dy - 220; return feet;
}
function bgLab(ctx, o = {}) {
  const feet = bgRoom(ctx, { wall: o.wall || '#e6f4f8', floor: '#b9cbd3', window: false }), fy = FLOOR;
  const ty = fy - 120; rrect(ctx, -600, ty, W + 1200, 30, 6); fillStroke(ctx, '#ffffff', 6);
  drawFlask(ctx, (WIDE ? 1300 : 760), ty, 1.1, '#3fa35b'); drawFlask(ctx, (WIDE ? 1480 : 900), ty, .8, '#e8649a'); drawTestTubes(ctx, (WIDE ? 1650 : 980), ty, .9);
  SURFACE = ty; return feet;
}
function bgOutdoor(ctx, t = 0, o = {}) {
  const hy = o.horizon ?? (FLOOR - 60);
  const g = ctx.createLinearGradient(0, -600, 0, hy); g.addColorStop(0, o.skyTop || '#55b8f0'); g.addColorStop(1, o.skyBot || '#d6f1ff');
  ctx.fillStyle = g; ctx.fillRect(-1500, -1500, W + 3000, hy + 1500);
  if (o.sun !== false) drawSun(ctx, o.sunX ?? (WIDE ? 1600 : 830), o.sunY ?? (WIDE ? 180 : 330), 80, t, .9);
  drawCloud(ctx, 160 + t * 8, WIDE ? 160 : 300, 110, 1); drawCloud(ctx, (WIDE ? 1000 : 700) + t * 5, WIDE ? 260 : 520, 80, 2);
  ctx.fillStyle = o.hill || '#8fd16f'; ctx.beginPath(); ctx.moveTo(-1500, hy); for (let x = -1500; x <= W + 1500; x += 60) ctx.lineTo(x, hy - 40 * Math.sin(x / 260) - 20); ctx.lineTo(W + 1500, H + 1500); ctx.lineTo(-1500, H + 1500); ctx.closePath(); ctx.fill();
  ctx.fillStyle = o.grass || '#6dbb52'; ctx.fillRect(-1500, hy + 60, W + 3000, 2000);
  SURFACE = hy + 60; return FEET;   // feet y
}
function drawSun(ctx, x, y, r, t, power = 1) {
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  const g = ctx.createRadialGradient(x, y, r * .2, x, y, r * 4.5); g.addColorStop(0, `rgba(255,250,210,${.9 * power})`); g.addColorStop(.25, `rgba(255,230,150,${.35 * power})`); g.addColorStop(1, 'rgba(255,220,150,0)');
  ctx.fillStyle = g; ctx.fillRect(x - r * 5, y - r * 5, r * 10, r * 10); ctx.restore();
  circle(ctx, x, y, r); ctx.fillStyle = '#fffbe6'; ctx.fill(); circle(ctx, x, y, r * .82); ctx.fillStyle = '#fff6c4'; ctx.fill();
}
function bgNight(ctx, t = 0) {
  const g = ctx.createLinearGradient(0, -600, 0, H + 600); g.addColorStop(0, '#141a3d'); g.addColorStop(1, '#3b2f6b'); ctx.fillStyle = g; ctx.fillRect(-1500, -1500, W + 3000, H + 3000);
  const R = rng(9); for (let i = 0; i < 90; i++) { const x = -300 + R() * (W + 600), y = -300 + R() * (H * .8); const tw = .5 + .5 * Math.sin(t * 3 + i); circle(ctx, x, y, 2 + R() * 3); ctx.fillStyle = `rgba(255,255,230,${.4 + .6 * tw})`; ctx.fill(); }
  circle(ctx, WIDE ? 1600 : 820, WIDE ? 200 : 340, 70); fillStroke(ctx, '#fff4c2', 0); circle(ctx, (WIDE ? 1600 : 820) + 28, (WIDE ? 200 : 340) - 14, 62); ctx.fillStyle = '#1d2450'; ctx.fill();
}
function bgSpace(ctx, t = 0) { bgNight(ctx, t); drawPlanet(ctx, WIDE ? 300 : 200, WIDE ? 850 : 1600, 260, '#4aa3e0', '#3fa35b'); }
function bgBlueprint(ctx) {
  ctx.fillStyle = '#2a5ea8'; ctx.fillRect(-1500, -1500, W + 3000, H + 3000);
  ctx.strokeStyle = 'rgba(255,255,255,.12)'; ctx.lineWidth = 2; for (let x = -1500; x < W + 1500; x += 60) { ctx.beginPath(); ctx.moveTo(x, -1500); ctx.lineTo(x, H + 1500); ctx.stroke(); } for (let y = -1500; y < H + 1500; y += 60) { ctx.beginPath(); ctx.moveTo(-1500, y); ctx.lineTo(W + 1500, y); ctx.stroke(); }
}
// a close-up surface (table top, wooden) filling the frame
function bgTable(ctx, col = '#c98f5c') { ctx.fillStyle = col; ctx.fillRect(-1500, -1500, W + 3000, H + 3000); ctx.strokeStyle = 'rgba(80,40,10,.15)'; ctx.lineWidth = 4; for (let y = -600; y < H + 600; y += 70) { ctx.beginPath(); ctx.moveTo(-600, y); for (let x = -600; x < W + 600; x += 80) ctx.lineTo(x, y + Math.sin(x / 140 + y) * 8); ctx.stroke(); } }
function darkness(ctx, a, col = '#050407') { if (a <= 0) return; ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = clamp(a); ctx.fillStyle = col; ctx.fillRect(0, 0, W, H); ctx.restore(); }
function flash(ctx, a, col = '#ffffff') { darkness(ctx, a, col); }

// ---------- labels, numbers, signs (screen-space friendly; call after applyCam(ctx, cam, 1)) ----------
// pill label: label(ctx, 'developer', x, y, {col, size, pop})
function label(ctx, str, x, y, o = {}) {
  const size = o.size || 40, sc = o.pop == null ? 1 : o.pop; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.rotate(o.rot || 0);
  ctx.font = `700 ${size}px Poppins`; const w = ctx.measureText(str).width + size * 1.1;
  rrect(ctx, -w / 2, -size * .72, w, size * 1.44, size * .72); fillStroke(ctx, o.col || '#ffd27a', size * .12);
  text(ctx, str, 0, size * .04, size, o.ink || INK); ctx.restore();
}
// red tag with white words (a punchline, a warning)
function tagBox(ctx, str, x, y, o = {}) {
  const size = o.size || 64, sc = o.pop == null ? 1 : o.pop; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.rotate(o.rot ?? .03);
  ctx.font = `700 ${size}px Poppins`; const w = ctx.measureText(str).width + size * .9;
  rrect(ctx, -w / 2, -size * .72, w, size * 1.45, size * .35); fillStroke(ctx, o.col || '#e33a2f', size * .16);
  text(ctx, str, 0, size * .05, size, '#ffffff', INK, size * .14); ctx.restore();
}
// big outlined headline words
function bigText(ctx, str, x, y, size = 110, o = {}) {
  const sc = o.pop == null ? 1 : o.pop; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.rotate(o.rot || 0);
  text(ctx, str, 0, 0, size, o.col || '#ffffff', INK, size * .2); text(ctx, str, 0, 0, size, o.col || '#ffffff'); ctx.restore();
}
// a counter card: counter(ctx, 'YEAR', 48, x, y) — value can be a number (rounded) or text
function counter(ctx, title, value, x, y, o = {}) {
  const s = o.s || 1, sc = (o.pop == null ? 1 : o.pop) * s; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc);
  const v = typeof value === 'number' ? Math.round(value).toLocaleString('en-US') : String(value);
  ctx.font = '700 84px Poppins'; let w = Math.max(220, ctx.measureText(v).width + 80);
  if (title) { ctx.font = '700 36px Poppins'; w = Math.max(w, ctx.measureText(title).width + 50); }
  if (title) { rrect(ctx, -w / 2, -150, w, 62, 16); fillStroke(ctx, o.titleCol || '#2b2630', 6); text(ctx, title, 0, -118, 36, '#ffffff'); }
  rrect(ctx, -w / 2, -80, w, 130, 20); fillStroke(ctx, o.col || '#ffffff', 7); line(ctx, -w / 2 + 6, -15, w / 2 - 6, -15, 3, 'rgba(0,0,0,.15)');
  text(ctx, v, 0, -14, 84, o.ink || INK); ctx.restore();
}
function arrow(ctx, x0, y0, x1, y1, o = {}) {
  const p = o.progress == null ? 1 : clamp(o.progress); if (p <= 0) return;
  const cx = o.cx ?? (x0 + x1) / 2 + (y1 - y0) * (o.bend ?? .2), cy = o.cy ?? (y0 + y1) / 2 - (x1 - x0) * (o.bend ?? .2);
  const pt = k => [(1 - k) * (1 - k) * x0 + 2 * (1 - k) * k * cx + k * k * x1, (1 - k) * (1 - k) * y0 + 2 * (1 - k) * k * cy + k * k * y1];
  const pts = []; for (let i = 0; i <= 24; i++) pts.push(pt(i / 24 * p));
  const [ex, ey] = pts[pts.length - 1], [px, py] = pts[pts.length - 2]; const a = Math.atan2(ey - py, ex - px), hl = o.head || 46;
  const draw = (lw, col) => { ctx.beginPath(); pts.forEach((q, i) => i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1])); ctx.lineWidth = lw; ctx.strokeStyle = col; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(ex - hl * Math.cos(a - .55), ey - hl * Math.sin(a - .55)); ctx.lineTo(ex, ey); ctx.lineTo(ex - hl * Math.cos(a + .55), ey - hl * Math.sin(a + .55)); ctx.stroke(); };
  draw(o.w ? o.w + 12 : 24, INK); draw(o.w || 12, o.col || '#e33a2f');
}
function xMark(ctx, x, y, s = 1, pop = 1) { if (pop <= 0) return; ctx.save(); ctx.translate(x, y); ctx.scale(s * pop, s * pop); for (const [lw, c] of [[44, INK], [26, '#e33a2f']]) { line(ctx, -70, -70, 70, 70, lw, c); line(ctx, 70, -70, -70, 70, lw, c); } ctx.restore(); }
function checkMark(ctx, x, y, s = 1, pop = 1) { if (pop <= 0) return; ctx.save(); ctx.translate(x, y); ctx.scale(s * pop, s * pop); for (const [lw, c] of [[44, INK], [26, '#3fa35b']]) { ctx.beginPath(); ctx.moveTo(-70, 0); ctx.lineTo(-20, 50); ctx.lineTo(75, -60); ctx.lineWidth = lw; ctx.strokeStyle = c; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.stroke(); } ctx.restore(); }
function questionMark(ctx, x, y, s = 1, pop = 1) { if (pop <= 0) return; ctx.save(); ctx.translate(x, y); ctx.scale(s * pop, s * pop); text(ctx, '?', 0, 0, 150, '#ffd23a', INK, 22); ctx.restore(); }
function exclaim(ctx, x, y, s = 1, pop = 1) { if (pop <= 0) return; ctx.save(); ctx.translate(x, y); ctx.scale(s * pop, s * pop); text(ctx, '!', 0, 0, 150, '#e33a2f', INK, 22); ctx.restore(); }
// speech bubble with words; from (tx, ty) = the speaker's mouth
function speech(ctx, str, x, y, tx, ty, o = {}) {
  const size = o.size || 46, sc = o.pop == null ? 1 : o.pop; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.font = `700 ${size}px Poppins`;
  const w = ctx.measureText(str).width + size * 1.2, h = size * 1.8;
  ctx.beginPath(); ctx.roundRect(-w / 2, -h / 2, w, h, h * .45); ctx.moveTo(-w * .1, h / 2 - 4); ctx.lineTo((tx - x) / sc, (ty - y) / sc); ctx.lineTo(w * .1, h / 2 - 4);
  fillStroke(ctx, o.col || '#ffffff', size * .13); ctx.beginPath(); ctx.roundRect(-w / 2 + 5, -h / 2 + 5, w - 10, h - 10, h * .4); ctx.fillStyle = o.col || '#ffffff'; ctx.fill();
  text(ctx, str, 0, size * .05, size, INK); ctx.restore();
}
// thought bubble; inner(ctx, cx, cy, r) draws inside it
function thought(ctx, x, y, r, tx, ty, inner, pop = 1) {
  if (pop <= 0) return; ctx.save(); ctx.translate(x, y); ctx.scale(pop, pop); ctx.translate(-x, -y);
  for (let i = 1; i <= 2; i++) { const k = i / 3; circle(ctx, lerp(tx, x, k), lerp(ty, y + r * .8, k), 10 + i * 8); fillStroke(ctx, '#fff', 5); }
  cloudShape(ctx, x, y, r * .8, 2); fillStroke(ctx, '#ffffff', 7);
  if (inner) { ctx.save(); inner(ctx, x, y, r); ctx.restore(); }
  ctx.restore();
}
// paper card / sign with a title and up to 4 short lines
function card(ctx, x, y, w, h, title, lines = [], o = {}) {
  const sc = o.pop == null ? 1 : o.pop; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.rotate(o.rot || 0);
  rrect(ctx, -w / 2 + 10, -h / 2 + 14, w, h, 18); ctx.fillStyle = 'rgba(0,0,0,.15)'; ctx.fill();
  rrect(ctx, -w / 2, -h / 2, w, h, 18); fillStroke(ctx, o.col || '#fffdf6', 7);
  if (title) text(ctx, title, 0, -h / 2 + 70, o.titleSize || 54, INK);
  lines.forEach((L, i) => text(ctx, L, 0, -h / 2 + (title ? 150 : 70) + i * 70, o.size || 42, '#4a4048', INK, 0, 'Poppins', 700));
  ctx.restore();
}
// whiteboard on legs
function whiteboard(ctx, x, y, w, h, inner) {
  line(ctx, x - w * .35, y + h / 2, x - w * .42, y + h / 2 + 260, 10); line(ctx, x + w * .35, y + h / 2, x + w * .42, y + h / 2 + 260, 10);
  rrect(ctx, x - w / 2, y - h / 2, w, h, 12); fillStroke(ctx, '#ffffff', 10); rrect(ctx, x - w / 2 + 14, y - h / 2 + 14, w - 28, h - 28, 6); ctx.lineWidth = 3; ctx.strokeStyle = '#c9d6e2'; ctx.stroke();
  if (inner) { ctx.save(); inner(ctx, x, y, w, h); ctx.restore(); }
}
// bar chart: bars = [{label, value, col}], max = top value, grow 0..1
function barChart(ctx, x, y, w, h, bars, o = {}) {
  const grow = o.grow == null ? 1 : clamp(o.grow), max = o.max || Math.max(...bars.map(b => b.value)) * 1.15;
  if (o.title) text(ctx, o.title, x, y - h / 2 - 50, o.titleSize || 46, INK);
  line(ctx, x - w / 2, y + h / 2, x + w / 2, y + h / 2, 8);
  const bw = w / bars.length * .62;
  bars.forEach((b, i) => {
    const bx = x - w / 2 + (i + .5) * w / bars.length, bh = h * b.value / max * ease(clamp(grow * 1.3 - i * .15));
    rrect(ctx, bx - bw / 2, y + h / 2 - bh, bw, bh, 10); fillStroke(ctx, b.col || ['#f08a24', '#2f63c9', '#3fa35b', '#e8649a'][i % 4], 6);
    if (bh > 20) text(ctx, (b.text ?? b.value) + (o.unit || ''), bx, y + h / 2 - bh - 34, 42, INK);
    text(ctx, b.label, bx, y + h / 2 + 46, 34, INK);
  });
}
// pie: share 0..1 highlighted
function pie(ctx, x, y, r, share, o = {}) {
  const g = o.grow == null ? 1 : clamp(o.grow);
  circle(ctx, x, y, r); fillStroke(ctx, o.rest || '#e9e1d6', 7);
  ctx.beginPath(); ctx.moveTo(x, y); ctx.arc(x, y, r, -Math.PI / 2, -Math.PI / 2 + TAU * share * ease(g)); ctx.closePath(); fillStroke(ctx, o.col || '#e33a2f', 7);
  if (o.text) text(ctx, o.text, x, y + r + 60, 54, INK);
}
// progress bar 0..1
function progressBar(ctx, x, y, w, p, o = {}) { rrect(ctx, x - w / 2, y - 30, w, 60, 30); fillStroke(ctx, '#ffffff', 7); if (p > 0) { rrect(ctx, x - w / 2 + 8, y - 22, (w - 16) * clamp(p), 44, 22); fillStroke(ctx, o.col || '#3fa35b', 0); } if (o.text) text(ctx, o.text, x, y - 70, 40, INK); }
// magnifier: inner(ctx, x, y, r) draws the zoomed view inside the lens
function magnifier(ctx, x, y, r, inner, o = {}) {
  const sc = o.pop == null ? 1 : o.pop; if (sc <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.translate(-x, -y);
  ctx.save(); ctx.translate(x, y); ctx.rotate(o.ang ?? .75); rrect(ctx, r * .95, -r * .13, r * 1.05, r * .26, r * .1); fillStroke(ctx, '#9a5a2a', r * .05); ctx.restore();
  circle(ctx, x, y, r); ctx.fillStyle = o.bg || '#fdf6e6'; ctx.fill();
  if (inner) { ctx.save(); circle(ctx, x, y, r); ctx.clip(); inner(ctx, x, y, r); ctx.restore(); }
  circle(ctx, x, y, r); ctx.lineWidth = r * .09; ctx.strokeStyle = INK; ctx.stroke(); circle(ctx, x, y, r * .955); ctx.lineWidth = r * .04; ctx.strokeStyle = '#c9d6e2'; ctx.stroke();
  ctx.restore();
}
// a crowd of small stick people in rows; highlight = indices drawn in a colour, the rest grey
function crowd(ctx, x, y, cols, rows, s, t, o = {}) {
  const gap = s * .42; const R = rng(o.seed || 3); const hl = new Set(o.highlight || []);
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const i = r * cols + c; const px = x + (c - (cols - 1) / 2) * gap + (r % 2) * gap * .3, py = y + r * s * .55;
    const col = o.colors ? o.colors[i % o.colors.length] : (hl.size ? (hl.has(i) ? (o.hlCol || PAL.red) : PAL.grey) : [PAL.orange, PAL.blue, PAL.green, PAL.purple, PAL.pink][Math.floor(R() * 5)]);
    drawStick(ctx, { x: px, y: py, s, cols: col, shadow: false, bob: Math.sin(t * 4 + i) * .01, face: { eyes: o.eyes || 'normal', mouth: o.mouth || 'smile', blink: blinkAt(t, i * .7) } });
  }
}
function clock(ctx, x, y, r, t, speed = 1) {
  circle(ctx, x, y, r); fillStroke(ctx, '#ffffff', r * .08);
  for (let i = 0; i < 12; i++) { const a = i / 12 * TAU; line(ctx, x + Math.cos(a) * r * .78, y + Math.sin(a) * r * .78, x + Math.cos(a) * r * .9, y + Math.sin(a) * r * .9, r * .04); }
  const a1 = t * speed * .5 - Math.PI / 2, a2 = t * speed * 6 - Math.PI / 2;
  line(ctx, x, y, x + Math.cos(a1) * r * .5, y + Math.sin(a1) * r * .5, r * .08); line(ctx, x, y, x + Math.cos(a2) * r * .75, y + Math.sin(a2) * r * .75, r * .05, '#e33a2f');
  circle(ctx, x, y, r * .07); ctx.fillStyle = INK; ctx.fill();
}

// ---------- everyday props: (ctx, x, y, s) with (x, y) the bottom centre unless noted ----------
function drawPhone(ctx, x, y, s = 1, screen = '#7cc8f2', inner) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -70, -260, 140, 260, 22); fillStroke(ctx, '#2b2630', 7); rrect(ctx, -58, -240, 116, 220, 10); ctx.fillStyle = screen; ctx.fill(); if (inner) { ctx.save(); rrect(ctx, -58, -240, 116, 220, 10); ctx.clip(); inner(ctx, 0, -130); ctx.restore(); } ctx.restore(); }
function drawLaptop(ctx, x, y, s = 1, screen = '#9fd3e8') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -150, -200, 300, 190, 12); fillStroke(ctx, '#3a3f4a', 7); rrect(ctx, -134, -186, 268, 162, 6); ctx.fillStyle = screen; ctx.fill(); ctx.beginPath(); ctx.moveTo(-190, 0); ctx.lineTo(190, 0); ctx.lineTo(160, -14); ctx.lineTo(-160, -14); ctx.closePath(); fillStroke(ctx, '#c9d0da', 6); ctx.restore(); }
function drawTV(ctx, x, y, s = 1, screen = '#9fd3e8') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); line(ctx, -60, 0, -20, -60, 8); line(ctx, 60, 0, 20, -60, 8); rrect(ctx, -220, -330, 440, 270, 18); fillStroke(ctx, '#2b2630', 8); rrect(ctx, -200, -310, 400, 230, 8); ctx.fillStyle = screen; ctx.fill(); ctx.restore(); }
// receipt / paper strip; fade 0..1 makes the print fade away
function drawReceipt(ctx, x, y, s = 1, lines = ['MILK  1.29', 'BREAD  2.49', 'EGGS  2.59', 'TOTAL  6.37'], fade = 0) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(-110, -420); ctx.lineTo(110, -420); for (let i = 0; i <= 10; i++) ctx.lineTo(110 - i * 22, i % 2 ? -12 : 0); ctx.closePath(); fillStroke(ctx, '#fbfaf6', 6);
  ctx.globalAlpha = 1 - clamp(fade); lines.forEach((L, i) => { ctx.font = '700 30px Poppins'; ctx.textAlign = 'left'; ctx.fillStyle = INK; ctx.fillText(L, -86, -370 + i * 56); }); ctx.restore();
}
function drawPaper(ctx, x, y, s = 1, title = '', col = '#fffdf6') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -110, -300, 220, 300, 8); fillStroke(ctx, col, 6); if (title) text(ctx, title, 0, -250, 34, INK); for (let i = 0; i < 5; i++) line(ctx, -80, -190 + i * 36, 80 - (i % 2) * 40, -190 + i * 36, 6, '#b9b0a6'); ctx.restore(); }
function drawBook(ctx, x, y, s = 1, col = '#2f63c9') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -28, -150, 56, 150, 6); fillStroke(ctx, col, 5); line(ctx, -16, -120, 16, -120, 5, '#fff'); ctx.restore(); }
function drawBulb(ctx, x, y, s = 1, on = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); if (on > 0) { const g = ctx.createRadialGradient(0, -150, 10, 0, -150, 220); g.addColorStop(0, `rgba(255,230,120,${.7 * on})`); g.addColorStop(1, 'rgba(255,230,120,0)'); ctx.fillStyle = g; ctx.fillRect(-240, -380, 480, 480); } circle(ctx, 0, -150, 90); fillStroke(ctx, on > .5 ? '#fff2a8' : '#eef2f5', 7); rrect(ctx, -45, -70, 90, 70, 10); fillStroke(ctx, '#9aa3ad', 6); line(ctx, -20, -150, 0, -110, 5); line(ctx, 20, -150, 0, -110, 5); ctx.restore(); }
function drawCoin(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ellipse(ctx, 0, -60, 60, 60); fillStroke(ctx, '#f2c230', 7); text(ctx, '$', 0, -58, 64, '#b07e10'); ctx.restore(); }
function drawMoney(ctx, x, y, s = 1, n = 3) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); for (let i = 0; i < n; i++) { rrect(ctx, -120, -70 - i * 26, 240, 110, 10); fillStroke(ctx, '#7cc36a', 6); circle(ctx, 0, -15 - i * 26, 30); fillStroke(ctx, '#a8dc8f', 4); } ctx.restore(); }
function drawHeart(ctx, x, y, s = 1, col = '#e33a2f') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(0, 0); ctx.bezierCurveTo(-140, -90, -90, -230, 0, -150); ctx.bezierCurveTo(90, -230, 140, -90, 0, 0); fillStroke(ctx, col, 8); ellipse(ctx, -50, -150, 22, 14, -.6); ctx.fillStyle = 'rgba(255,255,255,.5)'; ctx.fill(); ctx.restore(); }
function drawBrain(ctx, x, y, s = 1, col = '#f4a3b8') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); for (const [bx, by, r] of [[-60, -110, 70], [0, -150, 80], [60, -110, 70], [-30, -60, 60], [40, -60, 60]]) { circle(ctx, bx, by, r); fillStroke(ctx, col, 7); } ctx.beginPath(); ctx.moveTo(0, -220); ctx.quadraticCurveTo(-20, -120, 0, -20); ctx.lineWidth = 6; ctx.strokeStyle = INK; ctx.stroke(); ctx.restore(); }
function drawDrop(ctx, x, y, s = 1, col = '#5ab8f0') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(0, -200); ctx.quadraticCurveTo(90, -70, 70, -40); ctx.arc(0, -55, 72, .2, Math.PI - .2); ctx.quadraticCurveTo(-90, -70, 0, -200); fillStroke(ctx, col, 7); ellipse(ctx, -25, -70, 14, 24, .4); ctx.fillStyle = 'rgba(255,255,255,.6)'; ctx.fill(); ctx.restore(); }
function drawFlame(ctx, x, y, s = 1, t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s * (1 + Math.sin(t * 14) * .05)); for (const [w, h, c] of [[90, 240, '#f08a24'], [60, 170, '#ffd23a']]) { ctx.beginPath(); ctx.moveTo(0, -h); ctx.quadraticCurveTo(w * 1.2, -h * .4, w * .7, -20); ctx.quadraticCurveTo(0, 20, -w * .7, -20); ctx.quadraticCurveTo(-w * 1.2, -h * .4, 0, -h); fillStroke(ctx, c, 6); } ctx.restore(); }
function drawSnowflake(ctx, x, y, s = 1, t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(t * .5); for (let i = 0; i < 6; i++) { ctx.rotate(TAU / 6); line(ctx, 0, 0, 0, -110, 16); line(ctx, 0, -70, 30, -95, 12); line(ctx, 0, -70, -30, -95, 12); line(ctx, 0, 0, 0, -110, 8, '#bfe6ff'); } ctx.restore(); }
function drawBolt(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); path(ctx, [[20, -260], [-70, -110], [-5, -110], [-40, 0], [80, -160], [15, -160], [60, -260]]); fillStroke(ctx, '#ffd23a', 8); ctx.restore(); }
function drawMug(ctx, x, y, s = 1, col = '#e8649a', t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.arc(75, -90, 40, -1.2, 1.2); ctx.lineWidth = 16; ctx.strokeStyle = INK; ctx.stroke(); rrect(ctx, -75, -170, 150, 170, 20); fillStroke(ctx, col, 7); for (let i = 0; i < 2; i++) { ctx.beginPath(); ctx.moveTo(-20 + i * 40, -190); ctx.quadraticCurveTo(-40 + i * 40 + Math.sin(t * 3 + i) * 15, -230, -15 + i * 40, -270); ctx.lineWidth = 6; ctx.strokeStyle = 'rgba(120,120,120,.5)'; ctx.stroke(); } ctx.restore(); }
function drawApple(ctx, x, y, s = 1, col = '#e0392f') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(0, -130); ctx.bezierCurveTo(-120, -190, -130, -10, -20, 0); ctx.quadraticCurveTo(0, -8, 20, 0); ctx.bezierCurveTo(130, -10, 120, -190, 0, -130); fillStroke(ctx, col, 7); line(ctx, 0, -130, 10, -175, 8); ellipse(ctx, 40, -165, 30, 14, -.4); fillStroke(ctx, '#3fa35b', 5); ctx.restore(); }
function drawOnion(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(0, -230); ctx.quadraticCurveTo(140, -100, 0, 0); ctx.quadraticCurveTo(-140, -100, 0, -230); fillStroke(ctx, '#c98ad8', 7); for (const k of [-.5, 0, .5]) { ctx.beginPath(); ctx.moveTo(0, -225); ctx.quadraticCurveTo(k * 140, -100, 0, -5); ctx.lineWidth = 4; ctx.strokeStyle = 'rgba(80,30,90,.45)'; ctx.stroke(); } ctx.restore(); }
function drawPizza(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); path(ctx, [[0, 0], [-110, -250], [110, -250]]); fillStroke(ctx, '#ffd27a', 7); rrect(ctx, -125, -275, 250, 40, 20); fillStroke(ctx, '#d99a4e', 6); for (const [px, py] of [[-20, -190], [30, -120], [-40, -230], [40, -215]]) { circle(ctx, px, py, 18); fillStroke(ctx, '#e0392f', 4); } ctx.restore(); }
function drawBottle(ctx, x, y, s = 1, col = '#5ab8f0') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -55, -260, 110, 260, 26); fillStroke(ctx, col, 7); rrect(ctx, -25, -320, 50, 70, 8); fillStroke(ctx, '#ffffff', 6); rrect(ctx, -55, -180, 110, 70, 0); fillStroke(ctx, '#ffffff', 5); ctx.restore(); }
function drawPill(ctx, x, y, s = 1, rot = .5) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(rot); rrect(ctx, -90, -38, 180, 76, 38); fillStroke(ctx, '#ffffff', 7); ctx.save(); rrect(ctx, -90, -38, 180, 76, 38); ctx.clip(); ctx.fillStyle = '#e33a2f'; ctx.fillRect(0, -40, 100, 80); ctx.restore(); rrect(ctx, -90, -38, 180, 76, 38); fillStroke(ctx, null, 7); ctx.restore(); }
function drawPlant(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); for (const a of [-.6, -.2, .2, .6]) { ellipse(ctx, Math.sin(a) * 70, -130 - Math.cos(a) * 40, 30, 70, a); fillStroke(ctx, '#3fa35b', 5); } ctx.beginPath(); ctx.moveTo(-60, -80); ctx.lineTo(60, -80); ctx.lineTo(45, 0); ctx.lineTo(-45, 0); ctx.closePath(); fillStroke(ctx, '#d0663a', 6); ctx.restore(); }
function drawTree(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -30, -260, 60, 260, 10); fillStroke(ctx, '#8a5a36', 6); for (const [bx, by, r] of [[0, -420, 140], [-110, -320, 100], [110, -320, 100]]) { circle(ctx, bx, by, r); fillStroke(ctx, '#3fa35b', 7); } ctx.restore(); }
function drawHouse(ctx, x, y, s = 1, col = '#f2b52a') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -170, -260, 340, 260, 6); fillStroke(ctx, col, 7); path(ctx, [[-210, -250], [0, -430], [210, -250]]); fillStroke(ctx, '#e0392f', 7); rrect(ctx, -45, -150, 90, 150, 6); fillStroke(ctx, '#8a5a36', 6); rrect(ctx, 80, -200, 60, 60, 4); fillStroke(ctx, '#9fd3e8', 5); ctx.restore(); }
function drawCar(ctx, x, y, s = 1, col = '#e0392f', t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -230, -150, 460, 110, 40); fillStroke(ctx, col, 7); ctx.beginPath(); ctx.moveTo(-130, -150); ctx.lineTo(-80, -240); ctx.lineTo(90, -240); ctx.lineTo(150, -150); ctx.closePath(); fillStroke(ctx, col, 7); rrect(ctx, -70, -225, 70, 65, 6); fillStroke(ctx, '#bfe6f8', 5); rrect(ctx, 15, -225, 75, 65, 6); fillStroke(ctx, '#bfe6f8', 5); for (const wx of [-130, 130]) { ctx.save(); ctx.translate(wx, -40); ctx.rotate(t * 8); circle(ctx, 0, 0, 52); fillStroke(ctx, '#2b2630', 7); circle(ctx, 0, 0, 20); fillStroke(ctx, '#c9d0da', 5); line(ctx, 0, 0, 20, 0, 5); ctx.restore(); } ctx.restore(); }
function drawBed(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -300, -150, 600, 110, 16); fillStroke(ctx, '#9fd3e8', 7); rrect(ctx, -320, -300, 40, 300, 10); fillStroke(ctx, '#8a5a36', 6); rrect(ctx, -270, -200, 150, 60, 30); fillStroke(ctx, '#ffffff', 6); rrect(ctx, -100, -175, 380, 50, 20); fillStroke(ctx, '#e8649a', 6); ctx.restore(); }
function drawTable(ctx, x, y, s = 1, col = '#b8794a') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -260, -230, 520, 34, 8); fillStroke(ctx, col, 7); line(ctx, -220, -196, -220, 0, 14); line(ctx, 220, -196, 220, 0, 14); ctx.restore(); }
function drawChair(ctx, x, y, s = 1, col = '#e0392f') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -80, -330, 26, 330, 8); fillStroke(ctx, col, 6); rrect(ctx, -80, -170, 170, 26, 8); fillStroke(ctx, col, 6); line(ctx, 75, -144, 75, 0, 12); ctx.restore(); }
function drawDoor(ctx, x, y, s = 1, open = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -140, -520, 280, 520, 8); fillStroke(ctx, '#3b2f6b', 7); ctx.save(); ctx.transform(1 - open * .6, 0, 0, 1, -140 * open * .6, 0); rrect(ctx, -140, -520, 280, 520, 8); fillStroke(ctx, '#b8794a', 7); circle(ctx, 100, -260, 14); fillStroke(ctx, '#f2c230', 4); ctx.restore(); ctx.restore(); }
function drawGlobe(ctx, x, y, s = 1, t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); circle(ctx, 0, -150, 150); fillStroke(ctx, '#4aa3e0', 8); ctx.save(); circle(ctx, 0, -150, 150); ctx.clip(); const o = (t * 40) % 300; for (const [bx, by, r] of [[-60, -200, 60], [50, -100, 55], [-10, -60, 40], [90, -220, 35]]) for (const k of [-300, 0, 300]) { ellipse(ctx, bx + o + k, by, r, r * .7); fillStroke(ctx, '#7cc36a', 5); } ctx.restore(); circle(ctx, 0, -150, 150); fillStroke(ctx, null, 8); ctx.restore(); }
function drawPlanet(ctx, x, y, r, col = '#f08a24', band = '#ffd27a') { circle(ctx, x, y, r); fillStroke(ctx, col, 8); ctx.save(); circle(ctx, x, y, r); ctx.clip(); ctx.fillStyle = band; ctx.fillRect(x - r, y - r * .25, r * 2, r * .2); ctx.fillStyle = 'rgba(0,0,0,.15)'; ctx.beginPath(); ctx.arc(x + r * .4, y + r * .2, r, 0, TAU); ctx.fill(); ctx.restore(); }
function drawRocket(ctx, x, y, s = 1, t = 0, fire = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); if (fire > 0) drawFlame(ctx, 0, 60 + 120 * fire, -fire * .9, t); ctx.beginPath(); ctx.moveTo(0, -360); ctx.quadraticCurveTo(100, -250, 80, 0); ctx.lineTo(-80, 0); ctx.quadraticCurveTo(-100, -250, 0, -360); fillStroke(ctx, '#f4f1ea', 7); circle(ctx, 0, -200, 40); fillStroke(ctx, '#9fd3e8', 6); for (const sd of [-1, 1]) { path(ctx, [[sd * 70, -100], [sd * 150, 20], [sd * 75, 0]]); fillStroke(ctx, '#e0392f', 6); } ctx.restore(); }
function drawBattery(ctx, x, y, s = 1, level = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -70, -300, 140, 300, 18); fillStroke(ctx, '#ffffff', 8); rrect(ctx, -30, -330, 60, 30, 6); fillStroke(ctx, '#2b2630', 6); const lv = clamp(level); if (lv > 0) { rrect(ctx, -54, -16 - 268 * lv, 108, 268 * lv, 10); fillStroke(ctx, lv > .5 ? '#3fa35b' : lv > .2 ? '#f2b52a' : '#e33a2f', 0); } ctx.restore(); }
function drawGerm(ctx, x, y, s = 1, t = 0, col = '#7cc36a') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(Math.sin(t * 2) * .2); for (let i = 0; i < 10; i++) { const a = i / 10 * TAU; line(ctx, Math.cos(a) * 70, Math.sin(a) * 70 - 100, Math.cos(a) * 110, Math.sin(a) * 110 - 100, 10); circle(ctx, Math.cos(a) * 115, Math.sin(a) * 115 - 100, 14); fillStroke(ctx, col, 5); } circle(ctx, 0, -100, 80); fillStroke(ctx, col, 8); for (const sd of [-1, 1]) { circle(ctx, sd * 25, -110, 14); ctx.fillStyle = INK; ctx.fill(); } ctx.beginPath(); ctx.arc(0, -85, 22, .3, Math.PI - .3); ctx.lineWidth = 6; ctx.stroke(); ctx.restore(); }
function drawAtom(ctx, x, y, s = 1, t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); for (let i = 0; i < 3; i++) { ctx.save(); ctx.rotate(i * Math.PI / 3); ellipse(ctx, 0, 0, 170, 60); ctx.lineWidth = 7; ctx.strokeStyle = '#2f63c9'; ctx.stroke(); const a = t * 3 + i * 2; circle(ctx, Math.cos(a) * 170, Math.sin(a) * 60, 16); fillStroke(ctx, '#e33a2f', 5); ctx.restore(); } circle(ctx, 0, 0, 40); fillStroke(ctx, '#f2b52a', 7); ctx.restore(); }
function drawFlask(ctx, x, y, s = 1, col = '#3fa35b') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(-30, -260); ctx.lineTo(-30, -170); ctx.lineTo(-110, -20); ctx.quadraticCurveTo(-120, 0, -90, 0); ctx.lineTo(90, 0); ctx.quadraticCurveTo(120, 0, 110, -20); ctx.lineTo(30, -170); ctx.lineTo(30, -260); ctx.closePath(); fillStroke(ctx, '#eef8fb', 7); ctx.save(); ctx.clip(); ctx.fillStyle = col; ctx.fillRect(-130, -100, 260, 110); ctx.restore(); ctx.restore(); }
function drawTestTubes(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ['#e33a2f', '#2f63c9', '#f2b52a'].forEach((c, i) => { const tx = -60 + i * 60; rrect(ctx, tx - 20, -220, 40, 200, 20); fillStroke(ctx, '#eef8fb', 6); rrect(ctx, tx - 14, -110, 28, 84, 14); ctx.fillStyle = c; ctx.fill(); }); rrect(ctx, -110, -90, 220, 30, 6); fillStroke(ctx, '#b8794a', 6); ctx.restore(); }
function drawBigHand(ctx, x, y, s = 1, col = '#f6f2ea') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -110, -230, 220, 230, 60); fillStroke(ctx, col, 8); for (let i = 0; i < 4; i++) { rrect(ctx, -105 + i * 55, -400 + Math.abs(i - 1.5) * 30, 50, 200, 25); fillStroke(ctx, col, 7); } ctx.save(); ctx.translate(-110, -130); ctx.rotate(-.8); rrect(ctx, -25, -130, 50, 150, 25); fillStroke(ctx, col, 7); ctx.restore(); ctx.restore(); }
function drawBigEye(ctx, x, y, s = 1, look = [0, 0], pupil = .4) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ellipse(ctx, 0, 0, 200, 130); fillStroke(ctx, '#ffffff', 9); circle(ctx, look[0] * 70, look[1] * 40, 80); fillStroke(ctx, '#4a8ad0', 7); circle(ctx, look[0] * 70, look[1] * 40, 80 * pupil); ctx.fillStyle = INK; ctx.fill(); circle(ctx, look[0] * 70 - 22, look[1] * 40 - 22, 16); ctx.fillStyle = '#fff'; ctx.fill(); ctx.restore(); }
function drawBone(ctx, x, y, s = 1, rot = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(rot); rrect(ctx, -140, -24, 280, 48, 20); fillStroke(ctx, '#f6f1e3', 7); for (const sd of [-1, 1]) for (const v of [-1, 1]) { circle(ctx, sd * 150, v * 30, 36); fillStroke(ctx, '#f6f1e3', 7); } rrect(ctx, -140, -24, 280, 48, 20); ctx.fillStyle = '#f6f1e3'; ctx.fill(); ctx.restore(); }
function drawDollar(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); text(ctx, '$', 0, -120, 260, '#3fa35b', INK, 26); ctx.restore(); }
function drawLock(ctx, x, y, s = 1, open = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.arc(0, -200 - open * 50, 70, Math.PI, 0); ctx.lineWidth = 30; ctx.strokeStyle = INK; ctx.stroke(); ctx.lineWidth = 16; ctx.strokeStyle = '#c9d0da'; ctx.stroke(); rrect(ctx, -110, -200, 220, 200, 22); fillStroke(ctx, '#f2b52a', 8); circle(ctx, 0, -110, 22); ctx.fillStyle = INK; ctx.fill(); ctx.restore(); }
function drawTrophy(ctx, x, y, s = 1) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.beginPath(); ctx.moveTo(-110, -330); ctx.lineTo(110, -330); ctx.quadraticCurveTo(110, -160, 0, -140); ctx.quadraticCurveTo(-110, -160, -110, -330); fillStroke(ctx, '#f2c230', 8); rrect(ctx, -20, -145, 40, 90, 6); fillStroke(ctx, '#f2c230', 6); rrect(ctx, -90, -60, 180, 60, 10); fillStroke(ctx, '#8a5a36', 7); for (const sd of [-1, 1]) { ctx.beginPath(); ctx.arc(sd * 120, -270, 45, sd > 0 ? -1.6 : 1.6 + Math.PI * 0, sd > 0 ? 1.6 : 4.7, sd < 0); ctx.lineWidth = 14; ctx.strokeStyle = INK; ctx.stroke(); } ctx.restore(); }
function drawGift(ctx, x, y, s = 1, col = '#e8649a') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -130, -220, 260, 220, 10); fillStroke(ctx, col, 7); rrect(ctx, -150, -260, 300, 60, 8); fillStroke(ctx, col, 7); rrect(ctx, -22, -260, 44, 260, 0); fillStroke(ctx, '#ffd23a', 5); for (const sd of [-1, 1]) { ellipse(ctx, sd * 50, -290, 50, 28, sd * .4); fillStroke(ctx, '#ffd23a', 6); } ctx.restore(); }
function drawThermometer(ctx, x, y, s = 1, level = .5) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -32, -400, 64, 330, 32); fillStroke(ctx, '#ffffff', 7); circle(ctx, 0, -60, 60); fillStroke(ctx, '#e33a2f', 7); rrect(ctx, -16, -90 - 280 * clamp(level), 32, 280 * clamp(level) + 30, 16); ctx.fillStyle = '#e33a2f'; ctx.fill(); ctx.restore(); }
function drawCalendar(ctx, x, y, s = 1, big = '1', top = 'JAN') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); rrect(ctx, -140, -300, 280, 300, 20); fillStroke(ctx, '#ffffff', 8); rrect(ctx, -140, -300, 280, 80, [20, 20, 0, 0]); fillStroke(ctx, '#e33a2f', 8); text(ctx, top, 0, -260, 46, '#ffffff'); text(ctx, String(big), 0, -115, 130, INK); ctx.restore(); }
function drawSpeaker(ctx, x, y, s = 1, t = 0) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); path(ctx, [[-120, -160], [-60, -160], [20, -230], [20, -30], [-60, -100], [-120, -100]]); fillStroke(ctx, '#2b2630', 7); for (let i = 1; i <= 3; i++) { ctx.beginPath(); ctx.arc(30, -130, 40 * i + (t * 120 % 40), -.7, .7); ctx.lineWidth = 9; ctx.strokeStyle = `rgba(34,28,34,${1 - i * .25})`; ctx.stroke(); } ctx.restore(); }
function drawSign(ctx, x, y, s = 1, str = 'STOP', col = '#e33a2f') { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); line(ctx, 0, 0, 0, -300, 16, '#9aa3ad'); const pts = []; for (let i = 0; i < 8; i++) { const a = i / 8 * TAU + Math.PI / 8; pts.push([Math.cos(a) * 140, -400 + Math.sin(a) * 140]); } path(ctx, pts); fillStroke(ctx, col, 9); text(ctx, str, 0, -398, 60, '#ffffff'); ctx.restore(); }
// cartoon effects (from lib.js): burst(ctx,x,y,r) impact star, puff(ctx,x,y,r,t) smoke, sparkle(ctx,x,y,r,a), sweat(ctx,x,y,s,a), star5(ctx,x,y,r)
// motion lines behind something moving left/right
function speedLines(ctx, x, y, len = 300, n = 5, dir = -1) { for (let i = 0; i < n; i++) { const yy = y + (i - (n - 1) / 2) * 40; line(ctx, x, yy, x + dir * len * (.6 + (i % 2) * .4), yy, 8, 'rgba(34,28,34,.55)'); } }
