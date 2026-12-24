# v0.4.8 targeted tests: WORM and SPYWARE viruses.
# usage: test_v048_viruses.py [port]
import asyncio, os, subprocess, sys
import intro_seen_shim
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8955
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
            await pg.evaluate("() => { let a = 20261223; Math.random = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }")   # seeded layout: an unseeded resetWorld could put a pit under the hand-placed maid, and the fall death then pauses the game for every later step

            # 1. WORM: punch from floor hits & splits into 2 halves, 0 score/bits on split, same swing cannot hit half,
            #    halves harmless 24 frames, next punch kills half (+50, -5% corruption), total +100 / -10%
            r1 = await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; gamePaused = false; deathState.active = false; deathState.timer = 0; hitStop = 0; resetWorld(0); beginRun(); groundSegments = [{ x: -2000, width: 200000 }]; corrupts = []; pickups = []; fans = []; if (typeof ducts !== 'undefined') ducts = [];   // flat floor, no hazards: a generated pit under the hand-placed maid would kill her
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0; rings.length = 0; platforms.length = 0;
              player.x = 200; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true; player.velX = 0;
              score = 0; corruption = 50; burstBits.length = 0;
              worms.push({ x: player.x + player.width + 20, y: world.groundY - 26, width: 40, height: 26, minX: 50, maxX: 900, speed: 0, dir: 1, half: false, splitTimer: 0, splitDir: 1, safeTimer: 0, splitSwing: false });
              attackState.cooldown = 0; attackState.active = false;
              keys.attackPressed = true;
              // run through the entire 9-frame swing
              for (let i = 0; i < 10; i++) update();
              const afterSplit = { n: worms.length, halves: worms.every(w => w.half), score, corr: corruption, bits: burstBits.length, safe0: worms[0]?.safeTimer };
              // overlap player with a safe half -> harmless!
              player.x = worms[0].x; update();
              const diedWhileSafe = deathState.active;
              // wait until attack cooldown ends and punch both halves
              for (let i = 0; i < 20; i++) update();
              player.x = worms[0].x - player.width - 10; player.facing = 1;
              keys.attackPressed = true; update();
              const after1Half = { n: worms.length, score, corr: corruption };
              for (let i = 0; i < 20; i++) update();
              player.x = worms[0].x - player.width - 10; player.facing = 1;
              keys.attackPressed = true; update();
              const after2Halves = { n: worms.length, score, corr: corruption };
              return { afterSplit, diedWhileSafe, after1Half, after2Halves };
            }""")
            check('worm punch splits into 2 halves, 0 score/bits, same swing does not kill half',
                  r1['afterSplit']['n'] == 2 and r1['afterSplit']['halves'] and r1['afterSplit']['score'] == 0 and r1['afterSplit']['bits'] == 0 and abs(r1['afterSplit']['corr'] - 50) < 0.5, r1['afterSplit'])
            check('worm halves harmless during 24-frame grace window', not r1['diedWhileSafe'])
            check('next punches kill halves (+50, -5% each; total +100, -10%)',
                  r1['after1Half']['n'] == 1 and r1['after1Half']['score'] == 50 and 44 <= r1['after1Half']['corr'] <= 45.5 and r1['after2Halves']['n'] == 0 and r1['after2Halves']['score'] == 100 and 38.5 <= r1['after2Halves']['corr'] <= 40.5, [r1['after1Half'], r1['after2Halves']])

            # 2. WORM: stomp, bolt, FIREWALL kill whole worm (no split) & half
            r2 = await pg.evaluate("""() => {
              // stomp whole worm
              gameState = 'playing'; gamePaused = false; deathState.active = false; deathState.timer = 0; hitStop = 0; resetWorld(0); beginRun(); groundSegments = [{ x: -2000, width: 200000 }]; corrupts = []; pickups = []; fans = []; if (typeof ducts !== 'undefined') ducts = [];   // flat floor, no hazards: a generated pit under the hand-placed maid would kill her
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0; rings.length = 0; platforms.length = 0;
              score = 0; attackState.active = false; attackState.timer = 0;
              worms.push({ x: 300, y: world.groundY - 26, width: 40, height: 26, minX: 50, maxX: 900, speed: 0, dir: 1, half: false, splitTimer: 0, splitDir: 1, safeTimer: 0, splitSwing: false });
              player.x = 305; player.y = world.groundY - 26 - player.height + 4; player.velY = 4; player.velX = 0; player.onGround = false;
              update();
              const stompRes = { n: worms.filter(w => w.x < 600).length, score, velY: player.velY };
              // bolt whole worm
              worms.length = 0; rings.length = 0; patrollers.length = 0; brutes.length = 0; flyers.length = 0;
              score = 0; ringCount = 50; castState.timer = 0; castState.fired = false;
              worms.push({ x: 400, y: world.groundY - 26, width: 40, height: 26, minX: 50, maxX: 900, speed: 0, dir: 1, half: false, splitTimer: 0, splitDir: 1, safeTimer: 0, splitSwing: false });
              player.x = 260; player.y = world.groundY - player.height; player.onGround = true; player.velY = 0; player.velX = 0; player.facing = 1;
              fireHomingRing();
              for (let i = 0; i < 30; i++) update();
              const boltRes = { n: worms.filter(w => w.x < 600).length, score };
              // FIREWALL whole worm
              worms.length = 0; rings.length = 0; score = 0; shieldActive = 1; player.invulnTimer = 0;
              worms.push({ x: 260, y: world.groundY - 26, width: 40, height: 26, minX: 50, maxX: 900, speed: 0, dir: 1, half: false, splitTimer: 0, splitDir: 1, safeTimer: 0, splitSwing: false });
              update();
              const fwRes = { n: worms.filter(w => w.x < 600).length, score, shieldActive };
              return { stompRes, boltRes, fwRes };
            }""")
            check('stomp, bolt, and FIREWALL kill whole worm outright with no split (+100)',
                  r2['stompRes']['n'] == 0 and r2['stompRes']['score'] == 100 and r2['stompRes']['velY'] < 0
                  and r2['boltRes']['n'] == 0 and r2['boltRes']['score'] == 100
                  and r2['fwRes']['n'] == 0 and r2['fwRes']['score'] == 100 and r2['fwRes']['shieldActive'] == 0, r2)

            # 3. SPYWARE: hidden harmless -> warn at 520 (on screen) for 30 frames -> rising 8 frames (harmless) -> risen at frame 38 -> punch/bolt/stomp kills
            r3 = await pg.evaluate("""() => {
              gameState = 'playing'; gamePaused = false; deathState.active = false; deathState.timer = 0; hitStop = 0; resetWorld(0); beginRun(); groundSegments = [{ x: -2000, width: 200000 }]; corrupts = []; pickups = []; fans = []; if (typeof ducts !== 'undefined') ducts = [];   // flat floor, no hazards: a generated pit under the hand-placed maid would kill her
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              player.x = 200; player.y = world.groundY - player.height; player.onGround = true; player.facing = 1;
              camera.x = 50;
              spywares.push({ x: player.x + player.width + 510, homeX: player.x + player.width + 510, y: world.groundY, width: 32, height: 34, minX: 100, maxX: 1200, speed: 1, dir: -1, state: 'hidden', warnT: 0, riseT: 0 });
              update();
              const st1 = spywares[0].state; // 'warn'
              let risenAt = -1;
              for (let f = 2; f <= 45; f++) {
                update();
                if (spywares[0].state === 'risen' && risenAt < 0) risenAt = f;
              }
              // Punch risen spyware from floor (low punch box!)
              rings.length = 0; score = 0;
              player.x = spywares[0].x - player.width - 20; player.facing = 1;
              attackState.cooldown = 0; attackState.active = false;
              keys.attackPressed = true; update();
              const punched = spywares.filter(s => s.x < 900).length === 0 && score === 100;
              // Never risen & passed -> 0 corruption penalty
              corruption = 0;
              spywares.push({ x: 10, homeX: 10, y: world.groundY, width: 32, height: 34, minX: 0, maxX: 100, speed: 1, dir: -1, state: 'hidden', warnT: 0, riseT: 0 });
              camera.x = 500; player.x = 700;
              update();
              const unrisenSkipCorr = corruption;
              return { st1, risenAt, punched, unrisenSkipCorr };
            }""")
            check('SPYWARE triggers within 520, fully up on frame 39 (1 trigger + 30 warn + 8 rise), killed by low punch, 0 skip penalty if unrisen',
                  r3['st1'] == 'warn' and 38 <= r3['risenAt'] <= 40 and r3['punched'] and r3['unrisenSkipCorr'] == 0, r3)

            # 4. Spawn placement: none in folder 1, replacements in folders 2-5, none in safe opening, no spyware within 200 of save gate
            r4 = await pg.evaluate("""() => {
              let f1New = 0, f25Worms = 0, f25Spy = 0, safeViol = 0, gateViol = 0;
              for (let seed = 1; seed <= 15; seed++) {
                let a = seed * 7919;
                Math.random = () => { a=(a+0x6D2B79F5)>>>0; let t=a; t=Math.imul(t^(t>>>15),t|1); t^=t+Math.imul(t^(t>>>7),t|61); return ((t^(t>>>14))>>>0)/4294967296; };
                for (let f = 0; f < 5; f++) {
                  gameState = 'playing'; gamePaused = false; deathState.active = false; deathState.timer = 0; hitStop = 0; resetWorld(0); beginRun();  setupFolder(f, null);
                  const safeEnd = ckptSafeEnd();
                  if (f === 0) f1New += worms.length + spywares.length;
                  else { f25Worms += worms.length; f25Spy += spywares.length; }
                  for (const w of worms) if (w.x < safeEnd) safeViol++;
                  for (const s of spywares) {
                    if (s.x < safeEnd) safeViol++;
                    if (checkpoints.some(k => ckptGap(k.x - 42, k.x + 42, s.x, s.x + s.width) < 200)) gateViol++;
                  }
                }
              }
              return { f1New, f25Worms, f25Spy, safeViol, gateViol };
            }""")
            check('spawn rules: 0 in folder 1, worms & spywares appear in folders 2-5, 0 in safe opening, 0 spyware within 200 of save gate',
                  r4['f1New'] == 0 and r4['f25Worms'] > 0 and r4['f25Spy'] > 0 and r4['safeViol'] == 0 and r4['gateViol'] == 0, r4)

            # 6. v0.4.8: ports keep 100 and pickups 160 from all five virus kinds (patroller, brute, flyer, worm, spyware) after the fans
            #    have moved viruses; a fan platform's own reward (fan floppy / fanExtra file) is kept, and the virus is moved instead.
            r6 = await pg.evaluate(r"""() => { const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
              const vr = (e, k) => k === 'fly' ? [Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width)] : [Math.min(e.x, e.minX != null ? e.minX : e.x), Math.max(e.x + e.width, e.maxX != null ? e.maxX + e.width : e.x + e.width)];
              const gap = (a, b, l, r) => r < a ? a - r : l > b ? l - b : 0;
              const o = { runs: 0, portHits: 0, pickHits: 0, rewardHits: 0, rewardMissing: 0, trapHits: 0, fansNot2: 0, ex: [] };
              for (let fi = 0; fi < 5; fi++) for (let seed = 1; seed <= 200; seed++) {
                Math.random = mul(seed*104729 + fi*31); folderIdx = fi; resetWorld(0); usbFound = true; bitEra = seed % 2 ? 0 : 6; trackFeaturesOn = true; lastGenX = 0; generateWorld(); o.runs++;
                const kinds = [['pat', patrollers], ['bru', brutes], ['fly', flyers], ['worm', worms], ['spy', spywares]];
                const note = (m) => { if (o.ex.length < 6) o.ex.push('f' + (fi+1) + 's' + seed + ' ' + m); };
                for (const t of terminals) for (const [k, arr] of kinds) for (const e of arr) { const [l, r] = vr(e, k); if (r > t.x - 100 && l < t.x + t.w + 100) { o.portHits++; note('port ' + Math.round(t.x) + ' near ' + k); } }
                for (const p of pickups) for (const [k, arr] of kinds) for (const e of arr) { const [l, r] = vr(e, k); if (gap(p.x, p.x, l, r) < 160) { if (p.fan) { o.rewardHits++; note('fan floppy near ' + k); } else { o.pickHits++; note('pickup ' + Math.round(p.x) + ' near ' + k); } } }
                for (const c of cfiles) if (c.fanExtra) for (const [k, arr] of kinds) for (const e of arr) { const [l, r] = vr(e, k); if (gap(c.x - 20, c.x + 20, l, r) < 160) { o.rewardHits++; note('fanExtra file near ' + k); } }
                // viruses against traps: corrupted patch within 100 (round19 sweep rule), bit rot within 40 (round19 sweep rule)
                for (const [k, arr] of kinds) for (const e of arr) { const [l, r] = vr(e, k);
                  for (const c of corrupts) if (r > c.x - 100 && l < c.x + c.w + 100) { o.trapHits++; note(k + ' near corrupt ' + Math.round(c.x)); }
                  for (const g of groundSegments) if (g.rot && r > g.x - 40 && l < g.x + g.width + 40) { o.trapHits++; note(k + ' at rot ' + Math.round(g.x)); } }
                const rewards = pickups.filter(p => p.fan).length + cfiles.filter(c => c.fanExtra).length;
                if (rewards !== fans.length) o.rewardMissing++;
                if (fans.length !== 2) o.fansNot2++;
              }
              return o; }""")
            check('ports keep 100 and pickups 160 from all five virus kinds (5 folders x 200 seeds), fan rewards kept and clear of viruses, no virus near a corrupted patch (100) or bit rot (40)',
                  r6['runs'] == 1000 and r6['portHits'] == 0 and r6['pickHits'] == 0 and r6['rewardHits'] == 0 and r6['rewardMissing'] == 0 and r6['trapHits'] == 0, r6)

            # 7. Approved art: worm & spyware sheets, cells, draw size 0.635 / 32x34, fixed hitboxes, feet on the floor, mirrored facing left
            r7 = await pg.evaluate("""() => {
              const proto = CanvasRenderingContext2D.prototype, orig = proto.drawImage; const draws = [];
              proto.drawImage = function(...a) { if (a.length === 9) { const m = this.getTransform(); draws.push({ img: a[0], sx: a[1], sy: a[2], dx: m.a < 0 ? m.e / Math.abs(m.a) + camera.x - a[7] : a[5], dy: m.a < 0 ? m.f / Math.abs(m.d) - WORLD_OY : a[6], dw: a[7], dh: a[8], flip: m.a < 0 }); } return orig.apply(this, a); };
              const setup = () => { selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun(); groundSegments = [{ x: -2000, width: 200000 }]; corrupts = []; pickups = []; fans = [];
                patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0; camera.x = 80; };
              const res = { wormLoaded: !!(IMG.worm && IMG.worm.naturalWidth === 192 && IMG.worm.naturalHeight === 128), spyLoaded: !!(IMG.spyware && IMG.spyware.naturalWidth === 192 && IMG.spyware.naturalHeight === 64), worms: [], halves: [], spy: [] };
              for (const dir of [1, -1]) {
                for (const anim of [0, 1]) {
                  setup();
                  worms.push({ x: 320, y: world.groundY - 26, width: 40, height: 26, minX: 50, maxX: 900, speed: 0, dir, half: false, splitTimer: 0, splitDir: dir, safeTimer: 0, splitSwing: false });
                  worldClockMs = anim * 180 + 10;
                  draws.length = 0; draw();
                  const d = draws.find(q => q.img === IMG.worm);
                  res.worms.push({ dir, anim, box: [worms[0].width, worms[0].height], d: d ? { cell: d.sx / 64, row: d.sy / 64, dw: +d.dw.toFixed(2), dh: +d.dh.toFixed(2), bottom: +(d.dy + d.dh).toFixed(2), flip: d.flip } : null, gy: world.groundY });
                  setup();
                  worms.push({ x: 320, y: world.groundY - 20, width: 20, height: 20, minX: 50, maxX: 900, speed: 0, dir, half: true, splitTimer: 0, splitDir: dir, safeTimer: 0, splitSwing: false });
                  worldClockMs = anim * 180 + 10;
                  draws.length = 0; draw();
                  const h = draws.find(q => q.img === IMG.worm);
                  res.halves.push({ dir, anim, box: [worms[0].width, worms[0].height], d: h ? { cell: h.sx / 64, row: h.sy / 64, dw: +h.dw.toFixed(2), dh: +h.dh.toFixed(2), bottom: +(h.dy + h.dh).toFixed(2), flip: h.flip } : null });
                }
                setup();
                spywares.push({ x: 360, homeX: 360, y: world.groundY - 34, width: 32, height: 34, minX: 200, maxX: 500, speed: 1, dir, state: 'risen', warnT: 0, riseT: 0 });
                draws.length = 0; draw();
                const s = draws.find(q => q.img === IMG.spyware);
                res.spy.push({ dir, box: [spywares[0].width, spywares[0].height], d: s ? { cell: s.sx / 64, dw: s.dw, dh: s.dh, bottom: s.dy + s.dh, flip: s.flip } : null });
              }
              proto.drawImage = orig;
              return res;
            }""")
            gy = r7['worms'][0]['gy']
            check('worm sheet loaded; whole worm draws row 0 crawl cells at 64 x 0.635, feet on the floor, mirrored facing left; hitbox stays 40x26',
                  r7['wormLoaded'] and all(w['d'] and w['d']['row'] == 0 and w['d']['cell'] == w['anim'] and abs(w['d']['dw'] - 40.64) < 0.01 and abs(w['d']['bottom'] - gy) < 0.01 and w['d']['flip'] == (w['dir'] < 0) and w['box'] == [40, 26] for w in r7['worms']), r7['worms'])
            check('worm halves draw row 1 cells at 64 x 0.635, feet on the floor, mirrored facing left; hitbox stays 20x20',
                  all(w['d'] and w['d']['row'] == 1 and w['d']['cell'] == w['anim'] and abs(w['d']['dw'] - 40.64) < 0.01 and abs(w['d']['bottom'] - gy) < 0.01 and w['d']['flip'] == (w['dir'] < 0) and w['box'] == [20, 20] for w in r7['halves']), r7['halves'])
            check('spyware sheet loaded; risen spyware draws the move cell at 32x34, feet on the floor, mirrored facing left; hitbox stays 32x34',
                  r7['spyLoaded'] and all(s['d'] and s['d']['cell'] == 2 and s['d']['dw'] == 32 and s['d']['dh'] == 34 and abs(s['d']['bottom'] - gy) < 0.01 and s['d']['flip'] == (s['dir'] < 0) and s['box'] == [32, 34] for s in r7['spy']), r7['spy'])

            # 5. Screenshots: worm whole, worm halves, spyware hidden warning, spyware risen
            await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; gamePaused = false; deathState.active = false; deathState.timer = 0; hitStop = 0; resetWorld(0); beginRun(); groundSegments = [{ x: -2000, width: 200000 }]; corrupts = []; pickups = []; fans = []; if (typeof ducts !== 'undefined') ducts = [];   // flat floor, no hazards: a generated pit under the hand-placed maid would kill her
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              player.x = 220; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true; camera.x = 80;
              worms.push({ x: 320, y: world.groundY - 26, width: 40, height: 26, minX: 50, maxX: 900, speed: 0, dir: -1, half: false, splitTimer: 0, splitDir: -1, safeTimer: 0, splitSwing: false });
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/worm_whole.png')

            await pg.evaluate("""() => {
              worms.length = 0;
              worms.push(
                { x: 295, y: world.groundY - 20, width: 20, height: 20, minX: 50, maxX: 900, speed: 0, dir: -1, half: true, splitTimer: 10, splitDir: -1, safeTimer: 18, splitSwing: false },
                { x: 365, y: world.groundY - 20, width: 20, height: 20, minX: 50, maxX: 900, speed: 0, dir: 1, half: true, splitTimer: 10, splitDir: 1, safeTimer: 18, splitSwing: false }
              );
              attackState.active = true; attackState.timer = 5;
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/worm_halves.png')

            await pg.evaluate("""() => {
              attackState.active = false; worms.length = 0; spywares.length = 0;
              spywares.push({ x: 360, homeX: 360, y: world.groundY, width: 32, height: 34, minX: 200, maxX: 500, speed: 1, dir: -1, state: 'warn', warnT: 14, riseT: 0 });
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/spyware_warning.png')

            await pg.evaluate("""() => {
              spywares[0].state = 'risen'; spywares[0].y = world.groundY - 34;
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/spyware_risen.png')

            await b.close()
    finally:
        srv.terminate()

    check('no page errors', len(errs) == 0, errs)
    passed = sum(1 for _, ok, _ in RES if ok)
    failed = sum(1 for _, ok, _ in RES if not ok)
    print(f'SUMMARY: pass={passed} fail={failed}', flush=True)
    sys.exit(0 if failed == 0 else 1)

asyncio.run(main())
