# Tests for MAIDRUN 0.4.4 gameplay item 2 (2026-12-17): platforms (F6), SPEC-code-044-platforms.md (approved by Master 2026-12-16 21:24-21:26 London,
# build order 2026-12-17 05:19 London).
#   CONST   PLAT_CHANCE 0.55, PLAT_STAIR_CHANCE 0.30, PLAT_STAIR3_CHANCE 0.33, PLAT_RISE 80, PLAT_STAIR_DX 120, PLAT_SPACING 160, max 3 steps
#   RATES   200 seeds per folder (1000 folders) + Endless (20 runs x 20,000 units): groups / slots 0.55 +- 0.03, stairs / groups 0.30 +- 0.03,
#           3-step stairs / stairs 0.33 +- 0.05 (counted from the generator's own slot counter AND re-derived from the generated world)
#   SHAPE   zero platforms above 240, zero steps with rise > 80 from the surface below, zero orphan high steps, steps overlap the one below in x,
#           2nd / 3rd step +120 forward; spacing 160 from the END of the last step of the previous group
#   CLEAR   zero platforms in the 3-segment safe start, the run-up, boss arenas, or within 200 of a save point; floor under every step is plain
#           floor (no pit, bridge, bit rot), no floor port / floppy / USB under a step, no group overlapping another
#   FILES   corrupted files never on platforms; every folder 3-5 corrupted files, every cluster 1-2 corrupted + 4 normal; clusters 40 from steps
#   SAVES   every folder still gets its 2 save points, Endless one per 6000 (placement still finds spots)
#   REACH   real engine, every one of the 14 characters, no PING / power-up: a held jump from the floor lands on step 1, from step 1 on step 2,
#           from step 2 on step 3; never reaches 4 steps up (no 320 platform needed)
#   SHOTS   960x540: a 2-step stair, a 3-step stair, Endless with platforms, a save point with clear space around it
# usage: test_platforms.py [port]   MAIDRUN_BUILD (default this checkout's game/), MAIDRUN_V044_PLAT_SHOTS (default work/v044-platform-shots)
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8966
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.join(ROOT, 'game'))
SHOTS = os.environ.get('MAIDRUN_V044_PLAT_SHOTS', os.path.join(ROOT, 'work', 'v044-platform-shots'))
SHOTS2 = os.path.join(HERE, 'work', 'v044-platform-shots')   # the spec names tools/tests/work/v044-platform-shots: a copy goes there too
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

SEED = "(s) => { let x = s >>> 0 || 1; Math.random = () => { x ^= x << 13; x >>>= 0; x ^= x >> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; }; }"
CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
FOLDER = "(i) => { " + CLEAN + " gameMode='folders'; if (i === 0) { placePlayerAtSpawn(); resetWorld(0); beginRun(); } else freshFolderStart(i, null); " + CLEAN + " return folderIdx; }"
ENDLESS = "(n) => { " + CLEAN + " gameMode='endless'; placePlayerAtSpawn(); resetWorld(0); generateWorld(); while (lastGenX < n) { camera.x += 30; generateWorld(); } return lastGenX; }"

# independent analysis of the generated world (does not use the game's own placement helpers)
ANALYSE = r"""() => {
  const gy = world.groundY, R = 80, DX = 120, bad = {};
  const add = (k, v) => { (bad[k] = bad[k] || []).push(v); };
  const gap = (a, b, l, r) => r < a ? a - r : l > b ? l - b : 0;
  const plain = x => groundSegments.some(g => !g.bridge && !g.rot && !g.arena && x >= g.x && x <= g.x + g.width);
  const segs = groundSegments.filter(g => !g.bridge && !g.arena), safeEnd = segs.length >= 3 ? segs[2].x + segs[2].width : 0;
  const P = platforms.map(p => ({ x: p.x, w: p.w, h: Math.round(gy - p.top), p }));
  // groups re-derived from geometry: a step is the base of a group when no platform 80 lower overlaps it in x
  const below = q => P.find(o => o !== q && Math.abs(o.h - (q.h - R)) < 0.5 && o.x < q.x + q.w && o.x + o.w > q.x);
  const groups = [];
  for (const q of P) {
    if (q.h > 240.5) add('above240', [q.x, q.h]);
    if (q.h < 79.5) add('below80', [q.x, q.h]);
    if (q.h > 80.5) { const b = below(q); if (!b) add('orphan', [q.x, q.h]); else { if (Math.abs(q.x - b.x - DX) > 0.5) add('dx', [q.x, b.x]); if (q.h - b.h > 80.5) add('rise', [q.x, q.h - b.h]); } }
    if (Math.abs(q.h - 80) < 0.5) { const g = [q]; let cur = q; for (;;) { const up = P.find(o => Math.abs(o.h - (cur.h + R)) < 0.5 && Math.abs(o.x - cur.x - DX) < 0.5); if (!up) break; g.push(up); cur = up; } groups.push(g); }
  }
  // shape counts
  const n = groups.map(g => g.length), stairs = n.filter(k => k >= 2).length, s3 = n.filter(k => k === 3).length, s4 = n.filter(k => k > 3).length;
  if (s4) add('fourSteps', s4);
  // groups: spacing from the end of the previous group's last step, no overlap
  const spans = groups.map(g => [g[0].x, Math.max(...g.map(q => q.x + q.w))]).sort((a, b) => a[0] - b[0]);
  for (let i = 1; i < spans.length; i++) if (spans[i][0] < spans[i - 1][1] + 160 - 0.5) add('spacing', [spans[i - 1], spans[i]]);
  for (const q of P) {
    for (let x = q.x; x <= q.x + q.w; x += 5) if (x < lastGenX && !plain(x)) { add('floor', [q.x, q.h, x]); break; }   // (Endless: the world past lastGenX is not generated yet)
    if (q.x < safeEnd) add('safeStart', [q.x, safeEnd]);
    if (inFolders()) {
      if (arenaX && q.x + q.w > arenaX - 0.5) add('arena', [q.x, arenaX]);
      if (groundSegments.some(g => !g.bridge && !g.arena && g.x < q.x + q.w && g.x + g.width > q.x && g.x + g.width + 400 > curFolder().len)) add('runUp', [q.x, q.h]);
    }
    for (const k of checkpoints) if (gap(k.x - 20, k.x + 20, q.x, q.x + q.w) < 200) add('save200', [q.x, k.x]);
    for (const t of terminals) if (!t.plat && t.x < q.x + q.w && t.x + t.w > q.x) add('floorPort', [q.x, t.x]);
    for (const c of corrupts) if (c.x < q.x + q.w && c.x + c.w > q.x) add('trap', [q.x, c.x]);
    for (const k of pickups) if (!k.plat && k.x > q.x - 20 && k.x < q.x + q.w + 20) add('floorPickup', [q.x, k.x]);
  }
  // corrupted files and clusters
  const cfUp = cfiles.filter(f => platforms.some(p => f.x > p.x && f.x < p.x + p.w && Math.abs(cfileBottom() - gy) > 0.5)).length;
  const comp = fclusters.map(c => [c.files.filter(q => q.f).length, c.files.filter(q => !q.f).length]);
  const near = fclusters.filter(c => { const xs = c.files.map(q => c.x + q.dx); const a = Math.min(...xs, c.x - 30) - 20, b = Math.max(...xs, c.x + 30) + 20; return platforms.some(p => p.x < b + 40 && p.x + p.w > a - 40); }).length;
  return { stats: platStats, groups: groups.length, nPlat: P.length, stairs, s3, maxH: P.length ? Math.max(...P.map(q => q.h)) : 0, bad,
           nCf: cfiles.length, cfUp, comp, clustersNear: near, ck: checkpoints.map(k => [k.target, Math.round(k.x)]), len: inFolders() ? curFolder().len : 0 };
}"""

def serve():
    return subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def new_page(b, mode='folders', maid='mara'):
    ctx = await b.new_context(viewport={'width': 960, 'height': 540})
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto('http://127.0.0.1:%d/' % PORT); await pg.wait_for_timeout(400)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    return ctx, pg, errs

def merge(agg, r):
    for k, v in r['bad'].items(): agg.setdefault(k, []).extend(v[:2])

async def rates(b):
    ctx, pg, errs = await new_page(b)
    k = await pg.evaluate("[PLAT_CHANCE, PLAT_STAIR_CHANCE, PLAT_STAIR3_CHANCE, PLAT_RISE, PLAT_STAIR_DX, PLAT_SPACING, PLAT_MAX_STEPS, CKPT_PLAT_CLEAR]")
    check('constants: PLAT_CHANCE 0.55, stairs 0.30, 3rd step 0.33, rise 80, +120 forward, spacing 160, max 3 steps, 200 from save points', k == [0.55, 0.30, 0.33, 80, 120, 160, 3, 200], k)
    tot = {'slots': 0, 'groups': 0, 'stairs': 0, 'stairs3': 0}; wg = ws = w3 = 0; agg = {}; files_bad = []; near = 0; cfup = 0; ckbad = []; maxh = 0
    for i in range(5):
        for s in range(200):
            await pg.evaluate(SEED, 31000 + i * 1000 + s)
            await pg.evaluate(FOLDER, i)
            r = await pg.evaluate(ANALYSE)
            for kk in tot: tot[kk] += r['stats'][kk]
            wg += r['groups']; ws += r['stairs']; w3 += r['s3']; merge(agg, r); maxh = max(maxh, r['maxH'])
            if not (3 <= r['nCf'] <= 5) or any(not (1 <= c[0] <= 2 and c[1] == 4) for c in r['comp']): files_bad.append([i, s, r['nCf'], r['comp']])
            near += r['clustersNear']; cfup += r['cfUp']
            L = r['len']
            if len(r['ck']) != 2 or any(abs(x - round(L * (j + 1) / 3)) > 600 for j, (t, x) in enumerate(sorted(r['ck'], key=lambda c: c[1]))): ckbad.append([i, s, r['ck']])
    ftot = dict(tot); fw = [wg, ws, w3]
    # Endless: 20 runs x 20,000 units
    etot = {'slots': 0, 'groups': 0, 'stairs': 0, 'stairs3': 0}; eck = []
    for s in range(20):
        await pg.evaluate(SEED, 52000 + s)
        await pg.evaluate(ENDLESS, 20000)
        r = await pg.evaluate(ANALYSE)
        for kk in tot: tot[kk] += r['stats'][kk]; etot[kk] += r['stats'][kk]
        wg += r['groups']; ws += r['stairs']; w3 += r['s3']; merge(agg, r); maxh = max(maxh, r['maxH'])
        near += r['clustersNear']; cfup += r['cfUp']
        tg = [t for t, x in r['ck']]
        if tg[:2] != [6000, 12000] or any(abs(x - t) > 600 for t, x in r['ck']): eck.append([s, r['ck']])
    gr, sr, s3 = tot['groups'] / tot['slots'], tot['stairs'] / tot['groups'], tot['stairs3'] / tot['stairs']
    print('INFO folders', ftot, 'world', fw, '| endless', etot, '| all', tot, round(gr, 4), round(sr, 4), round(s3, 4), flush=True)
    check('rate: platform groups per slot 0.55 +- 0.03 (1000 folders + 20 x 20,000 units of Endless)', abs(gr - 0.55) <= 0.03, [round(gr, 4), tot])
    check('rate: stairs per group 0.30 +- 0.03', abs(sr - 0.30) <= 0.03, round(sr, 4))
    check('rate: 3-step stairs per stair 0.33 +- 0.05', abs(s3 - 0.33) <= 0.05, round(s3, 4))
    egr = etot['groups'] / max(1, etot['slots'])
    check('rate: Endless alone also has groups per slot 0.55 +- 0.03 and stairs', abs(egr - 0.55) <= 0.03 and etot['stairs'] > 0 and etot['stairs3'] > 0, [round(egr, 4), etot])
    # re-derived from the world (save points may remove a few whole groups, so the world counts may be slightly lower than the generator's)
    check('world: groups / stairs / 3-step stairs found in the generated worlds match the generator (within 2%: only groups removed for save points differ)',
          tot['groups'] * 0.98 <= wg <= tot['groups'] and tot['stairs'] * 0.98 <= ws <= tot['stairs'] and tot['stairs3'] * 0.98 <= w3 <= tot['stairs3'], [wg, ws, w3, tot])
    for key, name in [('above240', 'zero platforms above 240'), ('rise', 'zero steps more than 80 above the surface below'), ('orphan', 'zero orphan high platforms (every step above 80 has the step below it)'),
                      ('fourSteps', 'never a 4th step'), ('dx', 'every upper step is +120 forward of the step below (overlapping it)'), ('below80', 'no platform lower than 80'),
                      ('spacing', 'groups keep 160 from the END of the last step of the previous group, never overlap'),
                      ('safeStart', 'zero platforms in the 3-segment safe start'), ('runUp', 'zero platforms in the run-up'), ('arena', 'zero platforms in boss arenas'),
                      ('save200', 'zero platforms within 200 of a save point'),
                      ('floor', 'plain floor under every step (no pit, bridge or bit rot)'), ('floorPort', 'no floor port under a step'), ('floorPickup', 'no floppy / USB on the floor under a step'),
                      ('trap', 'no trap under a step')]:
        check('shape/clear: ' + name, not agg.get(key), agg.get(key, [])[:4])
    check('heights seen: 80, 160 and 240 all occur, nothing higher', maxh == 240, maxh)
    check('files: every folder 3-5 corrupted files, every cluster 1-2 corrupted + 4 normal (1000 folders)', not files_bad, files_bad[:3])
    check('files: corrupted files never on platforms; clusters keep 40 from every step', cfup == 0 and near == 0, [cfup, near])
    check('save points: every folder still gets 2, at 1/3 and 2/3 +- 600', not ckbad, ckbad[:3])
    check('save points: Endless still gets one at 6000 and 12000 (+-600) in every 20,000-unit run', not eck, eck[:3])
    check('no page errors (rates)', not errs, errs[:3])
    await ctx.close()

STAGE = "(i) => { selectedMaid = i; " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; cfiles.length=0; fclusters.length=0; checkpoints.length=0; platforms.length=0; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; pingTimer=0; pingJumpUsed=false; speedBoostTimer=0; magnetTimer=0; shieldActive=0; player.velX=0; player.velY=0; player.onGround=true; player.y=world.groundY-player.height; camera.x=0; }"
REACH = r"""(i) => {
  const gy = world.groundY, out = [];
  const g = { n: 3, steps: [] };
  for (let k = 0; k < 3; k++) { const p = { x: 600 + k * PLAT_STAIR_DX, w: k ? PLAT_UP_W : 240, top: gy - PLAT_RISE * (k + 1), step: k + 1, group: g, rings: [] }; g.steps.push(p); platforms.push(p); }
  const settle = () => { for (let f = 0; f < 120; f++) { player.invulnTimer = 999; update(); if (player.onGround && f > 4) break; } };
  for (let k = 0; k < 3; k++) {
    // stand on the floor (k = 0) or on step k, under the next step, then hold jump (no PING)
    const tgt = g.steps[k], from = k ? g.steps[k - 1].top : gy;
    player.x = tgt.x + 20; player.y = from - player.height; player.velX = 0; player.velY = 0; player.onGround = true; camera.x = Math.max(0, player.x - 300);
    settle();
    const stood = Math.round(gy - (player.y + player.height));
    keys.jump = true; keys.jumpPressed = true; let peak = player.y;
    for (let f = 0; f < 150; f++) { player.invulnTimer = 999; update(); keys.jumpPressed = false; peak = Math.min(peak, player.y); if (f > 5 && player.onGround) break; }
    keys.jump = false;
    for (let f = 0; f < 20; f++) { player.invulnTimer = 999; update(); }
    out.push({ k: k + 1, stood, landed: Math.round(gy - (player.y + player.height)), onGround: player.onGround, rise: Math.round(from - (peak + player.height)), ping: pingTimer });
  }
  // a 4th surface 80 above step 3 (320) is never needed; check a held jump from the floor cannot reach step 2 directly (proves the steps are needed)
  platforms.length = 0; const p2 = { x: 600, w: 240, top: gy - 160, step: 2, group: g, rings: [] }; platforms.push(p2);
  player.x = 620; player.y = gy - player.height; player.velY = 0; player.onGround = true; settle();
  keys.jump = true; keys.jumpPressed = true; for (let f = 0; f < 150; f++) { player.invulnTimer = 999; update(); keys.jumpPressed = false; if (f > 5 && player.onGround) break; } keys.jump = false;
  out.push({ direct160: Math.round(gy - (player.y + player.height)) });
  return { maid: curMaid().id, out };
}"""

async def reach(b):
    ctx, pg, errs = await new_page(b)
    n = await pg.evaluate("MAIDS.length")
    res = []
    for i in range(n):
        await pg.evaluate(STAGE, i)
        res.append(await pg.evaluate(REACH, i))
    bad = [r for r in res if not all(o['stood'] == (o['k'] - 1) * 80 and o['landed'] == o['k'] * 80 and o['onGround'] and o['ping'] == 0 for o in r['out'][:3])]
    check('reach: for all %d characters, a held jump (no PING, no power-up) lands on step 1 from the floor, step 2 from step 1, step 3 from step 2' % n, n == 14 and not bad, bad[:2] or [r['out'][:3] for r in res[:1]])
    rises = [o['rise'] for r in res for o in r['out'][:3]]
    check('reach: the jump peak clears each 80 rise with margin (peak rise >= 100 above the surface she jumped from)', min(rises) >= 100, [min(rises), max(rises)])
    check('reach: from the floor a held jump does NOT reach a 160 platform directly (so the 80 steps are what makes 160 / 240 reachable)', all(r['out'][3]['direct160'] == 0 for r in res), [r['out'][3] for r in res][:3])
    check('no page errors (reach)', not errs, errs[:3])
    await ctx.close()

async def shot(pg, name, js):
    await pg.evaluate(js)
    os.makedirs(SHOTS, exist_ok=True); os.makedirs(SHOTS2, exist_ok=True)
    p = os.path.join(SHOTS, name); await pg.screenshot(path=p); shutil.copy(p, os.path.join(SHOTS2, name)); return p

FIND = r"""(want) => { const g = platforms.filter(p => p.step === 1 && p.group && p.group.steps.length === want && !p.virus && pcbRedAt(p.x) < 0.5)[0] || platforms.filter(p => p.step === 1 && p.group && p.group.steps.length === want)[0]; return g ? [g.x, g.group.steps.map(q => [q.x, q.w, Math.round(world.groundY - q.top)])] : null; }"""

async def shots(b):
    ctx, pg, errs = await new_page(b, maid='suki')
    got = {}
    for want, name in [(2, 'stair_2_step.png'), (3, 'stair_3_step.png')]:
        found = None
        for s in range(60):
            await pg.evaluate(SEED, 61000 + s); await pg.evaluate(FOLDER, 0)
            found = await pg.evaluate(FIND, want)
            if found: break
        if found:
            x = found[0]
            got[name] = await shot(pg, name, "(x) => { player.x = x - 160; player.y = world.groundY - player.height; player.velY = 0; player.onGround = true; player.facing = 1; camera.x = x - 330; draw(); }".replace('(x)', '() ').replace('x - 160', str(x - 160)).replace('x - 330', str(x - 330)))
        check('shot: %s (%s)' % (name, found[1] if found else None), found is not None and os.path.getsize(got.get(name, '/dev/null') or '/dev/null') > 10000 if found else False, got.get(name))
    # Endless with platforms
    await pg.evaluate(SEED, 62000); await pg.evaluate(ENDLESS, 9000)
    ex = await pg.evaluate("() => { const p = platforms.find(q => q.step === 1 && q.group.steps.length >= 2) || platforms.find(q => q.x > 2000); return p ? p.x : null; }")
    p = await shot(pg, 'endless_with_platforms.png', "() => { const x = %s; player.x = x - 200; player.y = world.groundY - player.height; player.onGround = true; camera.x = x - 360; draw(); }" % ex)
    nvis = await pg.evaluate("platforms.filter(q => q.x < camera.x + VIEW_W && q.x + q.w > camera.x).length")
    check('shot: Endless with platforms (%d platforms in view)' % nvis, nvis >= 1 and await pg.evaluate("gameMode") == 'endless', p)
    # save point with clear space around it: the folder save point that had the most platforms nearby before placement
    best = None
    for s in range(40):
        await pg.evaluate(SEED, 63000 + s); await pg.evaluate(FOLDER, 1)
        r = await pg.evaluate("() => checkpoints.map(k => { const near = platforms.filter(p => p.x + p.w > k.x - 700 && p.x < k.x + 700); const gap = Math.min(...platforms.map(p => p.x > k.x ? p.x - (k.x + 20) : (k.x - 20) - (p.x + p.w))); return [k.x, near.length, gap]; })")
        for x, nn, gp in r:
            if best is None or nn > best[1]: best = [x, nn, gp, s]
        if best and best[1] >= 2: break
    await pg.evaluate(SEED, 63000 + best[3]); await pg.evaluate(FOLDER, 1)
    p = await shot(pg, 'save_point_clear_space.png', "() => { const k = checkpoints.find(q => q.x === %s); player.x = k.x - 330; player.y = world.groundY - player.height; player.onGround = true; camera.x = k.x - 480; draw(); }" % best[0])
    check('shot: save point with clear space (%d platforms within 700, nearest step %d away, >= 200)' % (best[1], best[2]), best[2] >= 200, p)
    check('no page errors (shots)', not errs, errs[:3])
    await ctx.close()

async def main():
    srv = serve(); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)
            for t in (rates, reach, shots):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran without an exception', False, repr(e))
            await b.close()
    finally:
        srv.terminate()
    n_ok = sum(1 for r in RES if r[1]); print('TOTAL %d passed, %d failed' % (n_ok, len(RES) - n_ok))
    sys.exit(0 if n_ok == len(RES) else 1)
asyncio.run(main())
