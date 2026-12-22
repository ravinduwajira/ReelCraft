# Drawing API for one shot (HTML canvas 2D, plain JavaScript)

You write the BODY of a function `(ctx, lt, t, D) => { ... }` that draws ONE frame of a shot.
- `lt` = seconds since the shot started (0 .. D), `t` = seconds since the video started, `D` = shot length.
- It is called 30 times a second, so every movement must be a function of `lt` or `t` (no state, no randomness:
  use `rng(seed)` for repeatable random numbers). No `Math.random`, no `ctx.filter`, no images, no DOM, no async.
- Frame: `W` x `H` (a reel is 1080 x 1920, a wide video 1920 x 1080), centre `CX`, `CY`, `WIDE` is true for wide.
- Use only the functions below and plain canvas calls (`ctx.beginPath`, `ctx.arc`, `ctx.fillRect`, ...).

## Every shot follows this pattern
```js
const cam = pushCam(t, lt, { y: CY, push: .035 });   // slow push-in + handheld drift (options x, y, z, push, panX, panY, shake)
applyCam(ctx, cam, .3);                               // background layer moves less (depth .2 to .4)
const fy = bgRoom(ctx, { wall: '#e6dcf5' });          // a background: returns the y where standing people's FEET go
applyCam(ctx, cam, 1);                                // everything else at depth 1
drawStick(ctx, C(HOST, { x: 320, y: fy, s: 640, face: { eyes: 'normal', mouth: 'smile', blink: blinkAt(t) } }));
label(ctx, 'developer', 760, 600, { pop: popIn(lt, .4) });
sfx('pop', .4);                                       // sound cues: ALWAYS at the top level of the body, never inside an if
```

## Stick people (the heart of every shot)
`drawStick(ctx, o)`: `(o.x, o.y)` is the point between the FEET; `o.s` is the height in pixels. Make people BIG: 580 to 760 for
the main character in a reel (420 to 560 in a wide video), 450 to 560 for a second person, 150 to 250 for small background people.
Standing people always have `y: fy` (the value the background returned) so they stand on the floor, never in mid-air.
- `cols`: `PAL.red | blue | yellow | green | navy | purple | orange | teal | pink | grey | white | black | brown | stripeRed | stripeBlue`
- looks: `hair: 'tuft' | 'short' | 'long' | 'bun' | 'curly' | 'afro' | 'grey' | 'bald'`, `hairCol`, `glasses: 'round' | 'big' | 'sun'`,
  `beard: true`, `hat: 'cap' | 'hardhat' | 'beanie' | 'crown' | 'chef' | 'captain' | 'sailor'`, `hatCol`, `coat: true` (lab coat), `tie: true`
- `face: { eyes, mouth, look: [x, y] (-1..1), blink (0..1), browAng (-.4 worried .. .4 angry), browUp (0..1), browOne (-1|1), turn (-1..1) }`
  - `eyes: 'normal' | 'wide' | 'happy' | 'squint' | 'smug' | 'half' | 'spiral' | 'x'`
  - `mouth: 'smile' | 'grin' | 'teeth' | 'flat' | 'frown' | 'o' | 'smirk'`
  - Change the face during the shot: e.g. `mouth: lt > 1.2 ? 'o' : 'smile'`. Faces are the comedy: use them.
- arms: `arms: POSE.idle.arms | POSE.point.arms | POSE.pointUp.arms | POSE.shrug.arms | POSE.think.arms | POSE.wave.arms |
  POSE.cheer.arms | POSE.facepalm.arms | POSE.hold.arms | POSE.handsUp.arms`, or reach a point with IK:
  `arms: { L: [.3, -.1], R: { ik: [dx, dy] } }` where dx, dy are in units of `s` from the feet (e.g. `[.35, -.85]` = a hand up beside the head).
- legs: `legs: walkLegs(t)` with `arms: walkArms(t)` to walk; `x: kf(lt, [[0, -200], [1.2, 400]])` to move.
- also: `flip: -1` (face left), `lean` (radians), `squash` (.8 = landing), `bob`, `headTilt`, `alpha`, `shadow: false`, `sil: '#222'` (silhouette).
- `crowd(ctx, x, y, cols, rows, s, t, { highlight: [0, 3, 7], hlCol: PAL.red })`: rows of small people (statistics: "1 in 4 people").
- Put at least one stick person in almost every shot, big and close, reacting to what is said.

## Backgrounds (call after `applyCam(ctx, cam, .3)`)
The sets return the FEET y for standing people and set `SURFACE` = the y of the counter / desk / table top (put props
there: `drawMug(ctx, 700, SURFACE, .8)`). The floor line is `FLOOR`. Draw a set's people AFTER `applyCam(ctx, cam, 1)`.
`bgRoom(ctx, {wall, floor, window, night, frame: [x, y], shelf: [x, y], door: x, lamp: x})` ·
`bgShop(ctx, {counterCol})` · `bgKitchen(ctx)` · `bgOffice(ctx)` · `bgLab(ctx)` · `bgOutdoor(ctx, t, {sun, skyTop, hill, grass})` ·
no people-floor (use `y: FEET`): `bgNight(ctx, t)` · `bgSpace(ctx, t)` ·
`bgBlueprint(ctx)` (diagrams) · `bgTable(ctx, col)` (close-up surface) · `bgPlain(ctx, top, bottom)` (pastel, for explainer close-ups) ·
`sunburst(ctx, cx, cy, c0, c1, c2, t)` (big reveal). Pastel colours: '#fde9c9', '#e6dcf5', '#dff2e6', '#e3eefa', '#fbe3d0', '#fff3c4'.

## Labels, numbers and signs
`label(ctx, str, x, y, {col, size, pop})` pill tag naming a thing · `tagBox(ctx, str, x, y, {col, size, pop})` red box, white words (punchline) ·
`bigText(ctx, str, x, y, size, {col, pop})` · `counter(ctx, title, value, x, y, {pop, s})` a ticking number card:
`counter(ctx, 'YEAR', kf(lt, [[0, 1], [2.5, 48]], x => x), 760, 520)` · `arrow(ctx, x0, y0, x1, y1, {progress, col, bend})` ·
`xMark`, `checkMark`, `questionMark`, `exclaim` `(ctx, x, y, s, pop)` · `speech(ctx, str, x, y, mouthX, mouthY, {pop})` ·
`thought(ctx, x, y, r, fromX, fromY, inner(ctx, cx, cy, r), pop)` · `card(ctx, x, y, w, h, title, [lines], {pop, rot})` ·
`whiteboard(ctx, x, y, w, h, inner(ctx, x, y, w, h))` · `barChart(ctx, x, y, w, h, [{label, value, col}], {grow, title, unit})` ·
`pie(ctx, x, y, r, share, {grow, col, text})` · `progressBar(ctx, x, y, w, p, {text})` · `clock(ctx, x, y, r, t, speed)` ·
`drawCalendar(ctx, x, y, s, big, top)` · `magnifier(ctx, x, y, r, inner(ctx, x, y, r), {pop})` (zoom into tiny things: molecules, cells, fibres)

## Props `(ctx, x, y, s, ...)`, (x, y) = bottom centre, s = 1 is about 250 to 400 px tall
`drawPhone(ctx,x,y,s,screenCol,inner)` `drawLaptop` `drawTV` `drawReceipt(ctx,x,y,s,lines,fade)` `drawPaper(ctx,x,y,s,title)` `drawBook(ctx,x,y,s,col)`
`drawBulb(ctx,x,y,s,on)` `drawCoin` `drawMoney(ctx,x,y,s,n)` `drawDollar` `drawHeart(ctx,x,y,s,col)` `drawBrain` `drawDrop(ctx,x,y,s,col)`
`drawFlame(ctx,x,y,s,t)` `drawSnowflake(ctx,x,y,s,t)` `drawBolt` `drawMug(ctx,x,y,s,col,t)` `drawApple` `drawOnion` `drawPizza` `drawBottle(ctx,x,y,s,col)`
`drawPill(ctx,x,y,s,rot)` `drawPlant` `drawTree` `drawHouse(ctx,x,y,s,col)` `drawCar(ctx,x,y,s,col,t)` `drawBed` `drawTable(ctx,x,y,s,col)` `drawChair`
`drawDoor(ctx,x,y,s,open)` `drawWindow(ctx,x,y,night)` `drawGlobe(ctx,x,y,s,t)` `drawPlanet(ctx,x,y,r,col,band)` `drawRocket(ctx,x,y,s,t,fire)` `drawBattery(ctx,x,y,s,level)`
`drawGerm(ctx,x,y,s,t,col)` `drawAtom(ctx,x,y,s,t)` `drawFlask(ctx,x,y,s,col)` `drawTestTubes` `drawBigHand(ctx,x,y,s,col)` `drawBigEye(ctx,x,y,s,look,pupil)`
`drawBone(ctx,x,y,s,rot)` `drawLock(ctx,x,y,s,open)` `drawTrophy` `drawGift` `drawThermometer(ctx,x,y,s,level)` `drawSpeaker(ctx,x,y,s,t)` `drawSign(ctx,x,y,s,str,col)` `drawSun(ctx,x,y,r,t)` `drawCloud(ctx,x,y,s,seed)`
Effects: `burst(ctx,x,y,r)` impact star · `puff(ctx,x,y,r,t)` smoke · `sparkle(ctx,x,y,r,alpha)` · `sweat(ctx,x,y,s,alpha)` · `star5(ctx,x,y,r)` · `speedLines(ctx,x,y,len,n,dir)` · `flash(ctx, a)` · `darkness(ctx, a)`
Draw anything else yourself with ink outlines: `circle(ctx,x,y,r)`, `ellipse(ctx,x,y,rx,ry,rot)`, `rrect(ctx,x,y,w,h,r)`, `path(ctx,[[x,y],...])`, then
`fillStroke(ctx, fillColour, lineWidth)` (ink outline #221c22), `line(ctx,x1,y1,x2,y2,lw,col)`, `text(ctx,str,x,y,size,fill,stroke,strokeW)`.

## Animation helpers
`kf(lt, [[t0, v0], [t1, v1], ...], easing)` keyframes (numbers or arrays) · `popIn(lt, at)` 0 → 1 springy appear (use as `pop`) ·
`fadeIn(lt, at)` · `ease`, `easeOut`, `backOut`, `elastic` · `lerp(a, b, k)` · `clamp(v)` · `blinkAt(t, seed)` · `shake(t, amp)` → [dx, dy] for impacts ·
`mix(hexA, hexB, k)` colour blend.

## Sound cues
`sfx(name, at)`, at = seconds into the shot. Prefer the REAL recorded sounds when one fits what is on screen (a receipt
printing → `'receipt-printer'`, a till → `'cash-register'`, a knock → `'door-knock'`, people laughing → `'laugh'`):
`applause bell-ding boiling-water-kettle camera-shutter car-pass-by cash-register cinematic-boom click clock-ticking coin
door-creak door-knock electric-spark footsteps-grass footsteps-snow footsteps-wood gasp glass-break heartbeat impact-hit
jump laugh magic-chime metal-clank notification page-turn paper-rustle pop punch ratchet receipt-printer riser steam-hiss
swish-sword swoosh thunder typing-keyboard water-splash whoosh`.
Cartoon sounds made in code: `'boing' | 'thud' | 'clang' | 'chime' | 'sparkle' | 'tick' | 'scribble' | 'tweet'`.
Call them at the TOP LEVEL of the body (never inside `if`). 1 to 3 per shot: on pops, impacts and reveals.

## Layout rules
- Reel (1080 x 1920): the caption band is y 1250 to 1420 — keep faces and key props out of it. Keep important things inside
  x 100 to 900 (the right 16% is covered by app buttons) and y 230 to 1440. Main characters stand with feet around y 1150 to 1300.
- Wide (1920 x 1080): captions sit at the bottom 200 px; stage people across the width, feet around y 820 to 900.
- Something must move or change at least every half second: a pop-in label, a ticking counter, a face change, a walk, a push-in.
- The FIRST shot is the hook: a big stick person already in frame and reacting at lt = 0, the thing the video is about
  right next to them. Never start empty, never start with a title.
