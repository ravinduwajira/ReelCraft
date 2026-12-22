// shot registry + checks: each shot is its own script (web/shots/NNN.js), so one broken shot can't stop the others
const SHOTS = []; window.SHOT_ERR = {}; window.STICKS = {}; window.SFX_CUES = {}; window.REG = []; window.SCRIPT_ERR = []; window._cur = 0;
window.addEventListener('error', e => window.SCRIPT_ERR.push([String(e.filename || '').split('/').pop(), e.lineno, String(e.message)]));
function sfx(name, at) { const k = window._cur + '|' + name + '|' + (+at).toFixed(2); window.SFX_CUES[k] = [window._cur, name, +at]; }
function _shot(i, start, end, tr, fn) {
  window.REG.push(i);
  SHOTS.push({ i, start, end, tr, draw(ctx, lt, t) { window._cur = i; try { fn(ctx, lt, t, end - start); } catch (e) { window.SHOT_ERR[i] = String(e && e.message || e); } } });
}
const _drawStick0 = drawStick;
drawStick = function (ctx, o) { window.STICKS[window._cur] = (window.STICKS[window._cur] || 0) + 1; return _drawStick0(ctx, o); };
// how busy a frame is (0 = one flat colour): standard deviation of brightness on a small copy
window.frameDetail = () => { const c = document.createElement('canvas'); c.width = 54; c.height = 96; const g = c.getContext('2d'); g.drawImage(document.getElementById('c'), 0, 0, 54, 96); const d = g.getImageData(0, 0, 54, 96).data; let s = 0, s2 = 0, n = d.length / 4; for (let i = 0; i < d.length; i += 4) { const v = (d[i] + d[i + 1] + d[i + 2]) / 3; s += v; s2 += v * v; } return Math.sqrt(Math.max(0, s2 / n - (s / n) ** 2)); };
