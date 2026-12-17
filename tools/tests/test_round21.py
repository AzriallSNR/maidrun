# Round 21 tests: circuit-board floor. Green -> red board gradient towards each folder's boss (endless stays green, the next folder
# starts green again, a deleted boss fades the board back), kill pulses (burst from the kill point, stacking but capped, decaying),
# bigger bursts for boss hits and boss death, the floor code never touching Math.random, seamless tile lanes, pixel colour checks,
# and the draw cost at 1920x1080.
# usage: test_round21.py [port]
import asyncio, json, subprocess, sys, time, os
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
PORT = sys.argv[1] if len(sys.argv) > 1 else '8895'
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
URL = f'http://127.0.0.1:{PORT}/'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

async def new_page(b, mode, w=1920, h=1080):
    ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto(URL); await pg.wait_for_timeout(300)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    return ctx, pg, errs

CLEAN = "releaseAllKeys(); deathState.active=false; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
SAFE = "patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0;"
# floor colour: average of one pixel row in the gap between lanes 1 and 2 across the whole screen (mostly solder mask)
FLOOR_RGB = """() => { draw(); const w = canvas.width; let r = 0, g = 0, b = 0, n = 0, gr = 0, rd = 0;
  for (let ty = 11; ty <= 59; ty += 4) { const y = Math.round((world.groundY - PCB_TOP + ty + WORLD_OY) * RES_SY); const d = ctx.getImageData(0, y, w, 1).data;
    for (let i = 0; i < w; i++) { const k = i * 4; if (d[k] + d[k + 1] + d[k + 2] < 30) continue; r += d[k]; g += d[k + 1]; b += d[k + 2]; n++;
      if (d[k + 1] > 1.8 * d[k]) gr++; if (d[k] > 1.8 * d[k + 1]) rd++; } }
  return [Math.round(r / n), Math.round(g / n), Math.round(b / n), +(gr / n).toFixed(3), +(rd / n).toFixed(3)]; }"""

async def test_gradient(b):
    ctx, pg, errs = await new_page(b, 'folders')
    r = await pg.evaluate("""() => { %s freshFolderStart(0, null); %s
        const g = folderGoalX(), at = (f) => pcbRedAt(SPAWN_X + f * (g - SPAWN_X));
        const samples = []; for (let f = 0; f <= 1.0001; f += 0.02) samples.push(+at(f).toFixed(4));
        let mono = true; for (let i = 1; i < samples.length; i++) if (samples[i] < samples[i - 1] - 1e-9) mono = false;
        return { ver: BUILD_VER, start: pcbRedAt(SPAWN_X), p30: at(0.30), p45: at(0.45), p70: at(0.70), p90: at(0.90), arena: pcbRedAt(arenaX + 100), arenaEnd: pcbRedAt(arenaX + ARENA_W), mono, samples }; }""" % (CLEAN, CLEAN))
    check('build version 20261215p2', r['ver'] == '20261215p2', r['ver'])
    check('folder start: board fully green (red 0) up to 45% of the folder', r['start'] == 0 and r['p30'] == 0 and r['p45'] == 0, [r['start'], r['p30'], r['p45']])
    check('gradient rises smoothly and never goes back (monotonic, no jumps > 0.12 per 2%)', r['mono'] and max(abs(r['samples'][i] - r['samples'][i - 1]) for i in range(1, len(r['samples']))) <= 0.12, r['samples'])
    check('approaching the boss: mid gradient at 70% (0.3..0.7), mostly red at 90%', 0.3 <= r['p70'] <= 0.7 and r['p90'] >= 0.8, [r['p70'], r['p90']])
    check('boss arena floor is fully red', r['arena'] == 1 and r['arenaEnd'] == 1, [r['arena'], r['arenaEnd']])
    hud = await pg.evaluate("() => { player.x = SPAWN_X + 0.6 * (folderGoalX() - SPAWN_X); return [folderProgAt(player.x), (player.x - SPAWN_X) / ((arenaX + VIEW_W * 0.30) - SPAWN_X)]; }")
    check('HUD progress and the board share one progress value', abs(hud[0] - hud[1]) < 1e-9 and abs(hud[0] - 0.6) < 1e-6, hud)
    # pixels: green at the start, red in the arena
    # v0.4.4 follow-up: deterministic sample, as for the Endless check. Before, the maid stood at SPAWN_X + 300 on the randomly generated
    # Desktop track; when a pit happened to be there she fell in and died (pit deaths ignore invulnerability), and the death screen glitch
    # (RGB split, driven by performance.now) tinted ~5% of the sampled floor pixels red. Now the generated floor is replaced by one continuous
    # floor across the view, so she stays on the ground and alive. Threshold unchanged.
    await pg.evaluate("() => { %s freshFolderStart(0, null); %s %s window.savedSegs = groundSegments.slice(); groundSegments.length = 0; groundSegments.push({ x: -200, width: 6000 }); platforms.length = 0; player.x = SPAWN_X + 300; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true; camera.x = 0; for (let k = 0; k < 30; k++) { player.invulnTimer = 999; update(); } PCB.busy = 0; PCB.pulses.length = 0; }" % (CLEAN, CLEAN, SAFE))
    st0 = await pg.evaluate("[player.onGround, deathState.active]")
    check('Desktop start sample: maid on the ground and alive (no pit death, no death glitch)', st0 == [True, False], st0)
    g = await pg.evaluate(FLOOR_RGB)
    check('screen pixels: Desktop start floor is mostly green (green-dominant pixels > 55%, red-dominant < 5%)', g[3] > 0.55 and g[4] < 0.05, g)
    await pg.evaluate('() => { groundSegments.length = 0; for (const s of window.savedSegs) groundSegments.push(s); }')   # put the generated Desktop track (and its arena) back for the boss check
    await pg.evaluate("""() => { %s const gy = world.groundY; %s player.x = arenaX + 320; player.y = gy - player.height; player.velX = 0; player.velY = 0; player.onGround = true;
        for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 999; } PCB.busy = 0; PCB.pulses.length = 0; }""" % (SAFE, CLEAN))
    rr = await pg.evaluate(FLOOR_RGB); locked = await pg.evaluate("[arenaLocked, boss && boss.state]")
    check('screen pixels: boss fight floor is red (red-dominant pixels > 45% and 5x the green ones; blue arena walls and LEDs aside)', locked[0] and rr[4] > 0.45 and rr[4] > 5 * rr[3], [rr, locked])
    # boss deleted -> board fades back to green; next folder starts green
    r2 = await pg.evaluate("""() => { boss.inv = 0; boss.hp = 1; damageBoss(1, 'stomp', boss.x + 40, boss.y + 20); const s0 = pcbState();
        const a0 = pcbRedAt(arenaX + 100); for (let t = 0; t < 2000; t += 16.67) pcbAdvance(16.67); const a1 = pcbRedAt(arenaX + 100);
        return { state: boss.state, a0, a1, s0 }; }""")
    check('boss death: big burst (busy 1, >= 20 burst pulses) and the arena fades back to green within 2 s', r2['s0']['busy'] == 1 and r2['s0']['kick'] >= 20 and r2['a0'] > 0.95 and r2['a1'] < 0.01, r2)
    r3 = await pg.evaluate("() => { %s freshFolderStart(1, null); %s for (let t = 0; t < 100; t += 16.67) pcbAdvance(16.67); return [folderIdx, pcbRedAt(SPAWN_X), pcbRedAt(SPAWN_X + 0.3 * (folderGoalX() - SPAWN_X)), pcbRedAt(arenaX + 100), PCB.clean]; }" % (CLEAN, CLEAN))
    check('next folder (Downloads) starts green again and is red at its own boss', r3[0] == 1 and r3[1] == 0 and r3[2] == 0 and r3[3] == 1 and r3[4] == 0, r3)
    check('no page errors (gradient)', not errs, errs[:2]); await ctx.close()

async def test_endless(b):
    ctx, pg, errs = await new_page(b, 'endless')
    r = await pg.evaluate("() => { const xs = [0, 500, 3000, 9000, 20000, 60000]; return [gameMode, xs.map(pcbRedAt)]; }")
    check('Endless: board stays green everywhere', r[0] == 'endless' and all(v == 0 for v in r[1]), r)
    # v0.4.4: deterministic sample. Before, the maid stood on the first wide segment of the randomly generated Endless track and the
    # whole screen width was sampled, so random pits / gaps in view (and where the live frames before the freeze left her) showed the
    # background instead of the green board: the green share varied from 0.33 to 0.89 between runs. Now the world is reset and replaced by
    # one continuous floor across the view, camera at 0, so only the board itself is measured. Threshold unchanged.
    st = await pg.evaluate("""() => { %s %s worldClockMs = 0; virusClockMs = 0; resetWorld(0); groundSegments.length = 0; groundSegments.push({ x: -200, width: 6000 }); platforms.length = 0;
        player.x = 300; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true; camera.x = 0; PCB.busy = 0; PCB.pulses.length = 0; return [gameState, deathState.active, groundSegments.length]; }""" % (CLEAN, SAFE))
    g = await pg.evaluate(FLOOR_RGB)
    check('screen pixels: Endless floor is mostly green', st[0] == 'playing' and not st[1] and g[3] > 0.55 and g[4] < 0.05, [st, g])
    check('no page errors (endless)', not errs, errs[:2]); await ctx.close()

async def test_pulses(b):
    ctx, pg, errs = await new_page(b, 'folders')
    r = await pg.evaluate("""() => { %s freshFolderStart(0, null); %s
        PCB.busy = 0; PCB.hold = 0; PCB.pulses.length = 0; PCB.rings.length = 0;
        const x = player.x + 300, e = { x: x - 20, y: world.groundY - 40, width: 40, height: 40 };
        killEnemy('ground', e);
        const s1 = pcbState(), near = PCB.pulses.filter(p => p.kick && Math.abs(p.x - x) <= 6).length, lanes = new Set(PCB.pulses.filter(p => p.kick).map(p => p.lane)).size;
        const dirs = new Set(PCB.pulses.filter(p => p.kick).map(p => p.dir)).size, ring = PCB.rings.length;
        for (let i = 0; i < 6; i++) killEnemy('ground', { x: x + i * 30, y: world.groundY - 40, width: 40, height: 40 });
        const s2 = pcbState();
        for (let i = 0; i < 40; i++) pcbKick(x, 'kill');
        const s3 = pcbState();
        for (let t = 0; t < 3000; t += 16.67) pcbAdvance(16.67);
        const s4 = pcbState();
        return { s1, near, lanes, dirs, ring, s2, s3, s4, cap: PCB_PULSE_CAP }; }""" % (CLEAN, CLEAN))
    check('one kill: busy +0.35, 6 burst pulses starting at the kill point, on all 4 lanes, both directions, plus a spark', abs(r['s1']['busy'] - 0.35) < 1e-9 and r['s1']['kick'] == 6 and r['near'] == 6 and r['lanes'] == 4 and r['dirs'] == 2 and r['ring'] == 1, r)
    check('kills in a row stack up but busy is capped at 1', r['s2']['busy'] == 1 and r['s2']['kick'] > r['s1']['kick'], r['s2'])
    check('pulse count is capped', r['s3']['pulses'] <= r['cap'] and r['s3']['pulses'] >= r['cap'] - 1, [r['s3'], r['cap']])
    check('3 s later the burst is over: busy back to 0, no burst pulses left, ambient pulses keep running', r['s4']['busy'] == 0 and r['s4']['kick'] == 0 and r['s4']['pulses'] > 0, r['s4'])
    r = await pg.evaluate("""() => { PCB.busy = 0; PCB.hold = 0; PCB.pulses.length = 0; const b0 = pcbState(); pcbKick(player.x, 'boss'); const b1 = pcbState();
        PCB.busy = 0; for (let t = 0; t < 400; t += 16.67) pcbAdvance(16.67); const s = pcbState();
        PCB.busy = 0; PCB.pulses.length = 0; pcbKick(player.x, 'bossDead'); for (let t = 0; t < 600; t += 16.67) pcbAdvance(16.67); const d = pcbState();
        return { b1, s, d }; }""")
    check('boss hit: bigger burst (busy +0.6, 10 pulses)', abs(r['b1']['busy'] - 0.6) < 1e-9 and r['b1']['kick'] == 10, r['b1'])
    check('boss death: board held at full brightness for over a second', r['d']['busy'] == 1, r['d'])
    # OVERCLOCK slows the pulses with the world
    r = await pg.evaluate("""() => { PCB.pulses.length = 0; PCB.busy = 0; pcbAddPulse({ x: player.x, lane: 0, dir: 1, sp: 6, life: 999, max: 999, pow: 1, kick: true });
        const p = PCB.pulses[0]; const x0 = p.x; pcbAdvance(1000 / 60); const d1 = p.x - x0; speedBoostTimer = 100; const x1 = p.x; pcbAdvance(1000 / 60); const d2 = p.x - x1; speedBoostTimer = 0;
        return [d1, d2]; }""")
    check('OVERCLOCK slows the pulses with the world (half speed)', abs(r[0] - 6) < 1e-6 and abs(r[1] - 3) < 1e-6, r)
    # never touches Math.random (the round 19 autopilot seeds it)
    r = await pg.evaluate("""() => { const orig = Math.random; let n = 0; Math.random = () => { n++; return orig(); };
        for (let i = 0; i < 20; i++) { pcbKick(player.x + i * 10, i % 5 ? 'kill' : 'boss'); pcbAdvance(16.67); }
        PCB.S = 0; pcbEnsure(); drawPcbSpan(0, 2000, 3); drawPcbPulses(); pcbRedAt(5000); pcbLaneY(1234, 2); pcbHiddenAt(777, 1);
        Math.random = orig; return n; }""")
    check('floor code never calls Math.random (keeps the seeded autopilot deterministic)', r == 0, r)
    # tiles: lanes join at every tile edge, no tile next to a copy of itself, tiles at device resolution
    r = await pg.evaluate("""() => { const L = pcbLayouts(); const seam = L.every(l => l.lanes.every((ln, i) => ln[0][0] === 0 && ln[0][1] === PCB_LANES[i] && ln[ln.length - 1][0] === PCB_TW && ln[ln.length - 1][1] === PCB_LANES[i]));
        let rep = 0; for (let i = -64; i < 200; i++) if (pcbVariantAt(i) === pcbVariantAt(i + 1)) rep++;
        const parts = L.map(l => l.parts.map(p => p.t)); const kinds = new Set([].concat(...parts));
        return { seam, rep, S: PCB.S, n: L.length, canv: [PCB.green.length, PCB.red.length, PCB.glowG.length, PCB.glowR.length], w: PCB.green[0].width, kinds: [...kinds], leds: L.reduce((a, l) => a + l.leds.length, 0) }; }""")
    check('tiles: every lane enters and leaves each tile at the same height (seamless traces)', r['seam'], r)
    check('tiles: no tile sits next to a copy of itself', r['rep'] == 0, r['rep'])
    check('tiles pre-rendered at device resolution (S=2 at 1920x1080), green/red/glow layers for all variants', r['S'] == 2 and r['canv'] == [r['n']] * 4 and r['w'] == 480, r)
    check('board has chips, resistors, caps, electrolytics, SMD parts and chip LEDs', all(k in r['kinds'] for k in ['chip', 'res', 'cap', 'ecap', 'smd']) and r['leds'] >= 12, r)
    # pulses are hidden over gaps and under parts
    r = await pg.evaluate("""() => { const L = pcbLayouts(); let hid = 0, tot = 0; for (let v = 0; v < L.length; v++) for (let i = 0; i < 4; i++) tot += L[v].hidden[i].length;
        const i0 = PCB_SEQ.findIndex(v => L[v].hidden.some(h => h.length)); const v = PCB_SEQ[i0], lane = L[v].hidden.findIndex(h => h.length), h = L[v].hidden[lane][0];
        const xIn = i0 * PCB_TW + (h[0] + h[1]) / 2; PCB.spans = [[0, 100]];
        return { tot, hiddenUnderPart: pcbHiddenAt(xIn, lane), solidIn: pcbOnSolid(50), solidOut: pcbOnSolid(150) }; }""")
    check('pulses hide under components and over gaps', r['tot'] > 5 and r['hiddenUnderPart'] and r['solidIn'] and not r['solidOut'], r)
    check('no page errors (pulses)', not errs, errs[:2]); await ctx.close()

async def test_perf(b):
    ctx, pg, errs = await new_page(b, 'folders')
    r = await pg.evaluate("""() => { %s %s for (let k = 0; k < 60; k++) { player.invulnTimer = 999; update(); }
        const B = (n, f) => { draw(); const t0 = performance.now(); for (let i = 0; i < n; i++) { f && f(i); draw(); ctx.getImageData(0, 0, 1, 1); } return +((performance.now() - t0) / n).toFixed(2); };
        const idle = B(120); const busy = B(120, (i) => { if (i %% 15 === 0) pcbKick(player.x + 200, 'kill'); });
        const sd = drawPcbSpan, sp = drawPcbPulses; window.drawPcbSpan = () => {}; window.drawPcbPulses = () => {}; const none = B(120); window.drawPcbSpan = sd; window.drawPcbPulses = sp;
        return { idle, busy, none, res: [canvas.width, canvas.height] }; }""" % (CLEAN, SAFE))
    print('PERF', json.dumps(r), flush=True)
    check('draw cost at 1920x1080 stays reasonable (busy board < 16.7 ms per frame even in software raster)', r['busy'] < 16.7 and r['idle'] < 16.7, r)
    check('no page errors (perf)', not errs, errs[:2]); await ctx.close()

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', PORT, '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            for t in (test_gradient, test_endless, test_pulses, test_perf):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran without exceptions', False, repr(e))
            await b.close()
    finally:
        srv.terminate()
    nf = sum(1 for r in RES if not r[1]); print(f'{len(RES) - nf}/{len(RES)} passed'); sys.exit(1 if nf else 0)
asyncio.run(main())
