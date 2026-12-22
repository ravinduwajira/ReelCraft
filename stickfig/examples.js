### SHOT 0
// "Your receipt has no ink... and in a few years it might be blank." (3.2 s) — a shop, the host holds the receipt up, a year counter ticks, the print fades
sfx('pop', .2); sfx('pop', 1.6); sfx('tick', 1.0);
const cam = pushCam(t, lt, { y: 1000 });
applyCam(ctx, cam, .3); const fy = bgShop(ctx, {});
applyCam(ctx, cam, 1);
const shocked = lt > 1.5;
drawStick(ctx, C(HOST, { x: 300, y: fy, s: 660, face: { eyes: shocked ? 'wide' : 'normal', mouth: shocked ? 'o' : 'smile', blink: blinkAt(t), look: [.6, -.2] }, arms: { L: [.3, -.1], R: { ik: [.35, -.85] } } }));
drawReceipt(ctx, 300 + .35 * 660 + 40, fy - .85 * 660 + 220, .9, undefined, kf(lt, [[1.2, 0], [2.6, 1]]));
counter(ctx, 'YEAR', kf(lt, [[.3, 1], [2.8, 12]], x => x), 760, 560, { pop: popIn(lt, .2) });
label(ctx, 'no ink?', 740, 900, { pop: popIn(lt, 1.6) });
if (shocked) sweat(ctx, 440, fy - 600 + (lt - 1.5) * 40, 30, clamp((lt - 1.5) * 4));
### SHOT 1
// "The paper is coated with a dye and a developer that react to heat." (3.2 s) — close-up: a magnifier over the paper, a scientist points, labels pop in
sfx('whoosh', 0); sfx('pop', .6); sfx('sparkle', 1.2);
const cam = pushCam(t, lt, {});
applyCam(ctx, cam, .3); bgPlain(ctx, '#fde9c9', '#f6cfa0');
applyCam(ctx, cam, 1);
magnifier(ctx, 400, 760, 260, (c, x, y, r) => {
  c.fillStyle = '#fff8e8'; c.fillRect(x - r, y - r, r * 2, r * 2);
  const R = rng(4), heat = clamp((lt - 1) * 1.5);
  for (let i = 0; i < 26; i++) { const px = x - r + R() * r * 2, py = y - r + R() * r * 2; path(c, [[px, py - 18], [px + 16, py + 12], [px - 16, py + 12]]); fillStroke(c, i % 2 ? mix('#ffd27a', '#2b2630', heat) : '#f08a24', 4); }
}, { pop: popIn(lt, .1) });
drawStick(ctx, C(SCIENTIST, { x: 790, y: FEET, s: 560, face: { eyes: 'normal', mouth: lt > 1.2 ? 'grin' : 'smile', blink: blinkAt(t, 1) }, arms: POSE.point.arms, flip: -1 }));
label(ctx, 'developer', 760, 640, { pop: popIn(lt, .6) });
label(ctx, 'heat', 400, 400, { pop: popIn(lt, 1.2), col: '#ff9b7a' });
### SHOT 2
// "Is it proven to hurt you? No." (3.2 s) — grandpa at the table, a speech bubble, then a red NO on a burst
sfx('pop', .4); sfx('thud', 2.1); sfx('boing', 2.15);
const cam = pushCam(t, lt, { y: 960 });
const hit = shake(t, lt > 2.1 && lt < 2.4 ? 10 : 0);
applyCam(ctx, cam, .3); const fy = bgRoom(ctx, { wall: '#e6dcf5', frame: [120, 380], shelf: [640, 720] });
applyCam(ctx, { ...cam, x: cam.x + hit[0], y: cam.y + hit[1] }, 1);
drawStick(ctx, C(GRANDPA, { x: 400, y: fy, s: 680, face: { eyes: lt > 2.1 ? 'happy' : 'normal', mouth: lt > 2.1 ? 'grin' : 'flat', blink: blinkAt(t, 2) }, arms: lt > 2.1 ? POSE.cheer.arms : POSE.idle.arms }));
drawTable(ctx, 400, fy + 60, 1.2);
speech(ctx, 'proven?', 420, 440, 420, 640, { pop: popIn(lt, .4) });
if (lt > 2.1) burst(ctx, 780, 760, 150 * popIn(lt, 2.1), 11, '#ffd23a');
tagBox(ctx, 'NO.', 780, 760, { pop: popIn(lt, 2.1) });
