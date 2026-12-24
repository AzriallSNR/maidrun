# v0.4.8 targeted tests: Punch (3 pictures, fist lightning, reach 50).
# usage: test_v048_punch.py [port]
import asyncio, os, subprocess, sys
import intro_seen_shim
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8951
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
SHOTS = os.environ.get('MAIDRUN_V048_SHOTS', '/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/work/v048-shots')
os.makedirs(SHOTS, exist_ok=True)
URL = f'http://127.0.0.1:{PORT}/'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')

RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:400] if detail != '' else ''), flush=True)

async def main():
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '-d', BUILD],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errs = []
    try:
        await asyncio.sleep(0.5)
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
            ctx = await b.new_context(viewport={'width': 960, 'height': 540})
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.wait_for_timeout(800)
            await pg.evaluate("window.requestAnimationFrame = () => 0;")

            # 1. All 14 maids: timer 9-7 punchWind, 6-4 punchHit, 3-1 punchBack (ground & air), fallback to attack
            r1 = await pg.evaluate("""() => {
              const bad = [];
              for (let mi = 0; mi < MAIDS.length; mi++) {
                selectedMaid = mi;
                const id = curMaid().id;
                gameState = 'playing'; resetWorld(0); beginRun();
                for (const onG of [true, false]) {
                  player.onGround = onG; player.velY = onG ? 0 : -4;
                  for (let t = 9; t >= 1; t--) {
                    attackState.active = true; attackState.timer = t;
                    const want = t >= 7 ? 'punchWind' : t >= 4 ? 'punchHit' : 'punchBack';
                    const fn = playerFrameName();
                    const [sk, rect] = maidSprite(id, fn);
                    if (fn !== want) bad.push([id, onG, t, 'frame', fn]);
                    // Mara has the approved punch sheet (cell 0/1/2); the other 13 have none and keep the attack picture
                    if (id === 'mara') {
                      const wantX = (want === 'punchWind' ? 0 : want === 'punchHit' ? 1 : 2) * 128;
                      if (sk !== 'punch_mara' || rect[0] !== wantX || rect[2] !== 128 || rect[3] !== 256) bad.push([id, onG, t, 'punch cell', sk, rect]);
                    } else if (sk !== 'maid_' + id || rect[0] !== maidFrame('attack')[0]) bad.push([id, onG, t, 'fallback', sk, rect]);
                  }
                }
              }
              return { count: MAIDS.length, bad };
            }""")
            check('all 14 maids: timer 9-7/6-4/3-1 frames ground & air; Mara uses her punch sheet cells, the other 13 keep the attack picture', r1['count'] == 14 and len(r1['bad']) == 0, r1['bad'][:5])

            # 2. Timing: exactly 9 hit frames, 0 bits spent
            r2 = await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
              ringCount = 20;
              patrollers.length = 0; flyers.length = 0; brutes.length = 0;
              keys.attackPressed = true;
              const timers = [];
              for (let i = 0; i < 15; i++) {
                update();
                if (attackState.active) timers.push(attackState.timer);
              }
              return { timers, bitsAfter: ringCount };
            }""")
            check('punch active on exactly 9 frames (9..1) and spends 0 bits',
                  r2['timers'] == [9, 8, 7, 6, 5, 4, 3, 2, 1] and r2['bitsAfter'] == 20, r2)

            # 3. Reach: patroller 50 ahead hit, 51 ahead miss; flyer 50 hit, 51 miss; brute NOT hurt at 50; boss 50 hit (1 dmg), 51 miss
            r3 = await pg.evaluate("""() => {
              const testPat = (dist) => {
                selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0;
                player.x = 200; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true;
                attackState.cooldown = 0; attackState.active = false; patrollers.push({ x: player.x + player.width + dist - 0.5, y: world.groundY - 32, width: 32, height: 32, speed: 0, dir: 1, minX: 0, maxX: 9999 });
                keys.attackPressed = true; update();
                return patrollers.length === 0;
              };
              const testFly = (dist) => {
                selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0;
                player.x = 200; player.y = world.groundY - player.height - 60; player.facing = 1; player.onGround = false; player.velY = 0;
                attackState.cooldown = 0; attackState.active = false; flyers.push({ x: player.x + player.width + dist - 0.5, y: player.y + 20, baseY: player.y + 20, phase: 0, width: 32, height: 32, speed: 0, dir: 1, minX: 0, maxX: 9999 });
                keys.attackPressed = true; update();
                return flyers.length === 0;
              };
              const testBrute = () => {
                selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0;
                player.x = 200; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true;
                attackState.cooldown = 0; attackState.active = false; brutes.push({ x: player.x + player.width + 20, y: world.groundY - 48, width: 48, height: 48, speed: 0, dir: 1, minX: 0, maxX: 9999, boltHits: 0 });
                keys.attackPressed = true; for (let i = 0; i < 10; i++) update();
                return brutes.length === 1;
              };
              return {
                pat50: testPat(50), pat51: testPat(51.5),
                fly50: testFly(50), fly51: testFly(51.5),
                bruteSafe: testBrute(),
                range: ATTACK_RANGE
              };
            }""")
            check('reach 50 hits patroller & flyer, 51.5 misses; brute still safe from punch',
                  r3['range'] == 50 and r3['pat50'] and not r3['pat51'] and r3['fly50'] and not r3['fly51'] and r3['bruteSafe'], r3)

            # 4. Boss punch: damage 1 per swing at 50 reach
            r4 = await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun(); setupFolder(0, null);
              arenaLocked = true; arenaX = 0; spawnBoss(); attackState.cooldown = 0; attackState.active = false; boss.state = 'idle'; boss.t = 999; boss.inv = 0; boss.hp = 10; boss.y = world.groundY - boss.height; boss.punchUsed = false;
              player.x = boss.x - player.width - 42; player.y = world.groundY - player.height; player.facing = 1;
              keys.attackPressed = true;
              for (let i = 0; i < 10; i++) update();
              return { hpAfter: boss.hp, hitFlashSeen: attackState.hitFlash >= 0 };
            }""")
            check('boss punch within 50 deals exactly 1 damage per swing', r4['hpAfter'] == 9, r4)

            # 4b. Approved art: sheets load, Mara punch cells, lightning on the fist, foot offset, missing sheets fall back quietly
            r5 = await pg.evaluate("""async () => {
              const sheets = {};
              for (const k of ['punch_mara', 'worm', 'spyware', 'puCache', 'puRam']) { const im = IMG[k]; sheets[k] = im ? [im.naturalWidth, im.naturalHeight] : null; }
              const draws = [];
              const proto = CanvasRenderingContext2D.prototype, orig = proto.drawImage;
              proto.drawImage = function(...a) { if (a.length === 9) { const m = this.getTransform(); draws.push({ img: a[0], sx: a[1], sy: a[2], sw: a[3], sh: a[4], dx: m.a < 0 ? m.e / Math.abs(m.a) + camera.x - a[7] : a[5], dy: a[6], dw: a[7], dh: a[8], argdx: a[5], flip: m.a < 0, m: [m.a, m.e] }); } return orig.apply(this, a); };
              const punchDraw = (mi, facing, t) => {
                selectedMaid = mi; gameState = 'playing'; resetWorld(0); beginRun(); fadeState.active = false; folderCard = 0;
                patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                player.x = 400; player.y = world.groundY - player.height; player.facing = facing; player.onGround = true; player.velX = 0; camera.x = 200;
                attackState.active = true; attackState.timer = t; attackState.hitFlash = 0;
                draws.length = 0; draw();
                const sx = player.x + player.width / 2 - MAID_W / 2;
                const d = draws.find(q => q.img === IMG['punch_mara'] || (q.img === IMG['maid_' + curMaid().id] && q.sw === 128 && q.sh === 256));
                return d ? { punchSheet: d.img === IMG['punch_mara'], cell: d.sx / 128, dxRel: +(d.dx - sx).toFixed(2), m: d.m, argdx: d.argdx, flip: d.flip } : null;
              };
              const mara = [];
              for (const facing of [1, -1]) for (const t of [8, 5, 2]) mara.push([facing, t, punchDraw(0, facing, t)]);
              const kira = punchDraw(1, 1, 5);
              // foot alignment: bottom rows of Mara attack vs punch cells, in cell px
              const footSpan = (img, cx) => { const c = document.createElement('canvas'); c.width = 128; c.height = 256; const g = c.getContext('2d'); g.drawImage(img, cx, 0, 128, 256, 0, 0, 128, 256);
                const px = g.getImageData(0, 252, 128, 4).data; let lo = 999, hi = -1; for (let y = 0; y < 4; y++) for (let x = 0; x < 128; x++) if (px[(y * 128 + x) * 4 + 3] > 16) { lo = Math.min(lo, x); hi = Math.max(hi, x); } return [lo, hi]; };
              const feet = { attack: footSpan(IMG.maid_mara, 6 * 128), punch: [0, 1, 2].map(i => footSpan(IMG.punch_mara, i * 128)) };
              proto.drawImage = orig;
              return { sheets, mara, kira, feet, footDx: typeof PUNCH_FOOT_DX !== 'undefined' ? PUNCH_FOOT_DX : null };
            }""")
            sh = r5['sheets']
            check('approved 0.4.8 sheets loaded: Mara punch 384x256, worm 192x128, spyware 192x64, CACHE & RAM BOOST 128x128',
                  sh['punch_mara'] == [384, 256] and sh['worm'] == [192, 128] and sh['spyware'] == [192, 64] and sh['puCache'] == [128, 128] and sh['puRam'] == [128, 128], sh)
            off = 8 / 128 * 65
            mok = all(d is not None and d['punchSheet'] and d['cell'] == (0 if t >= 7 else 1 if t >= 4 else 2) and abs(d['dxRel'] - (off if f > 0 else -off)) < 0.6 and d['flip'] == (f < 0)
                      for f, t, d in r5['mara'])
            check('Mara punch drawn from her punch sheet, right cell, shifted 8 cell px toward her facing (feet match attack), mirrored facing left', mok, r5['mara'])
            ft = r5['feet']
            check('Mara punch feet are 8 cell px left of her attack feet in all 3 cells (the offset corrects it)',
                  all(abs((ft['attack'][0] - p[0]) - 8) <= 1 for p in ft['punch']), ft)
            check('a maid without a punch sheet draws the attack picture with no offset', r5['kira'] is not None and not r5['kira']['punchSheet'] and abs(r5['kira']['dxRel']) < 0.01, r5['kira'])

            # 4c. Fallback maids: lightning centre must sit on the fist of her own attack picture (derived here from the cell), within 2 game px, both directions
            r6 = await pg.evaluate("""() => {
              const proto = CanvasRenderingContext2D.prototype;
              const om = proto.moveTo, ol = proto.lineTo, os = proto.stroke;
              let cur = [], strokes = [];
              proto.moveTo = function(x, y) { cur.push([x, y]); return om.apply(this, arguments); };
              proto.lineTo = function(x, y) { cur.push([x, y]); return ol.apply(this, arguments); };
              proto.stroke = function() { if (cur.length) strokes.push(cur); cur = []; return os.apply(this, arguments); };
              const fistOf = (id) => {
                const img = IMG['maid_' + id]; const c = document.createElement('canvas'); c.width = 128; c.height = 256; const g = c.getContext('2d');
                g.drawImage(img, 6 * 128, 0, 128, 256, 0, 0, 128, 256);
                const px = g.getImageData(0, 0, 128, 256).data; let mx = -1; const pts = [];
                for (let y = 110; y <= 200; y++) for (let x = 0; x < 128; x++) if (px[(y * 128 + x) * 4 + 3] > 16) { pts.push([x, y]); if (x > mx) mx = x; }
                const near = pts.filter(([x]) => x >= mx - 10);
                return [near.reduce((s, p) => s + p[0], 0) / near.length, near.reduce((s, p) => s + p[1], 0) / near.length];
              };
              const out = [];
              for (let mi = 0; mi < MAIDS.length; mi++) {
                const id = MAIDS[mi].id;
                const usesPunch = maidSprite(id, 'punchHit')[0] === 'punch_' + id;
                if (usesPunch) continue;
                const [fx, fy] = fistOf(id);
                for (const facing of [1, -1]) for (const t of [5, 2]) {
                  selectedMaid = mi; gameState = 'playing'; resetWorld(0); beginRun(); fadeState.active = false; folderCard = 0;
                  patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                  player.x = 400; player.y = world.groundY - player.height; player.facing = facing; player.onGround = true; player.velX = 0; camera.x = 200;
                  attackState.active = true; attackState.timer = t; attackState.hitFlash = 0;
                  strokes = []; cur = []; draw();
                  const pcx = player.x + player.width / 2, pcy = player.y + player.height / 2;
                  const pts = strokes.filter(s => s.length === 5 && s.every(([x, y]) => Math.abs(x - pcx) < 90 && Math.abs(y - pcy) < 90)).flat();
                  if (!pts.length) { out.push({ id, facing, t, err: 'no lightning' }); continue; }
                  const lx = pts.reduce((s, p) => s + p[0], 0) / pts.length, ly = pts.reduce((s, p) => s + p[1], 0) / pts.length;
                  const sx = player.x + player.width / 2 - MAID_W / 2;
                  const ex = facing > 0 ? sx + fx / 128 * MAID_W : sx + MAID_W - fx / 128 * MAID_W;
                  const ey = (player.y + player.height - MAID_H) + fy / 128 * MAID_W;
                  out.push({ id, facing, t, fist: [+fx.toFixed(1), +fy.toFixed(1)], dx: +(lx - ex).toFixed(2), dy: +(ly - ey).toFixed(2), dist: +Math.hypot(lx - ex, ly - ey).toFixed(2) });
                }
              }
              proto.moveTo = om; proto.lineTo = ol; proto.stroke = os;
              return out;
            }""")
            bad6 = [o for o in r6 if 'err' in o or o['dist'] > 2]
            check('maids without a punch sheet: lightning centre within 2 game px of the fist in her attack picture, punchHit & punchBack, facing right & left',
                  len(r6) == 52 and len(bad6) == 0, {'checked': len(r6), 'bad': bad6[:8], 'maxDist': max([o.get('dist', 99) for o in r6] or [0])})

            # 5. Screenshots of punch wind-up, hit + lightning, pull-back + lightning
            for fname, tval, hf in [('punch_wind.png', 8, 0), ('punch_hit_lightning.png', 5, 5), ('punch_back_lightning.png', 2, 0)]:
                await pg.evaluate(f"""() => {{
                  selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                  player.x = 240; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true;
                  camera.x = 80;
                  attackState.active = true; attackState.timer = {tval}; attackState.hitFlash = {hf};
                  draw();
                }}""")
                await pg.screenshot(path=f'{SHOTS}/{fname}')

            await b.close()
    finally:
        srv.terminate()

    check('no page errors', len(errs) == 0, errs)
    passed = sum(1 for _, ok, _ in RES if ok)
    failed = sum(1 for _, ok, _ in RES if not ok)
    print(f'SUMMARY: pass={passed} fail={failed}', flush=True)
    sys.exit(0 if failed == 0 else 1)

asyncio.run(main())
