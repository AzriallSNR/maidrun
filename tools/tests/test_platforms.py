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
#   SHOTS   960x540: a 2-step stair, a 3-step stair, one of each A1 shape (shape_up / shape_updown / shape_drop), Endless with platforms, a save point with clear space; WALLS: tiled support walls (draw calls + pixel rows) and a 3x close-up (wall_tiled_closeup.png)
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
  const P = platforms.filter(p => !p.fan).map(p => ({ x: p.x, w: p.w, h: Math.round(gy - p.top), p })).sort((a, b) => a.x - b.x);
  // v0.4.4 A1: groups re-derived from geometry. A group starts at an 80 step; it climbs (+80 up, +120 forward) to its top step, then either
  //   steps back down (-80, +120: UP-DOWN), or has one 80 landing 80-140 after the end of the top step (DROP), or neither (UP). Every
  //   platform must belong to a group reached this way: a down step or landing is only reachable from a higher step of its own group.
  const used = new Set(), groups = [], shapes = { up: 0, updown: 0, drop: 0 }, landings = [];
  const at = (h, x) => P.find(o => !used.has(o) && Math.abs(o.h - h) < 0.5 && Math.abs(o.x - x) < 0.5);
  for (const q of P) { if (q.h > 240.5) add('above240', [q.x, q.h]); if (q.h < 79.5) add('below80', [q.x, q.h]); }
  for (const q of P) {
    if (used.has(q) || Math.abs(q.h - 80) > 0.5) continue;
    const g = [q]; used.add(q); let cur = q;
    for (;;) { const up = at(cur.h + R, cur.x + DX); if (!up) break; g.push(up); used.add(up); cur = up; }
    const n = g.length; let shape = n >= 2 ? 'up' : 'single';
    if (n >= 2) {
      const down = []; let c = cur;
      for (;;) { const d = at(c.h - R, c.x + DX); if (!d) break; down.push(d); used.add(d); c = d; }
      if (down.length) {
        shape = 'updown'; g.push(...down);
        if (down.length !== n - 1 || Math.abs(c.h - 80) > 0.5) add('pyramid', [q.x, n, down.length, c.h]);   // back down the same way, to an 80 step
      } else {
        const topEnd = Math.max(...g.map(o => o.x + o.w));
        const L = P.find(o => !used.has(o) && Math.abs(o.h - 80) < 0.5 && o.x - topEnd > 79.5 && o.x - topEnd < 140.5);
        if (L) { shape = 'drop'; used.add(L); g.push(L); landings.push([L, cur]); }
      }
      shapes[shape]++;
    }
    for (let i = 1; i < g.length; i++) {             // reach: each piece is at most 80 above the piece she reaches it from; lower pieces only after higher ones
      const a = g[i - 1], b = g[i];
      if (b.h - a.h > 80.5) add('rise', [b.x, b.h - a.h]);
      if (b.h < a.h && i < n) add('downBeforeTop', [b.x, b.h]);
      if (!(landings.length && landings[landings.length - 1][0] === b) && Math.abs(b.x - a.x - DX) > 0.5) add('dx', [a.x, b.x]);
    }
    if (n > 3) add('fourSteps', [q.x, n]);
    groups.push({ g, n, shape });
  }
  for (const q of P) if (!used.has(q)) add('orphan', [q.x, q.h]);
  for (const [L, top] of landings) {
    if (top.h < 159.5) add('dropLow', [L.x, top.h]);
    for (let x = L.x; x <= L.x + L.w; x += 5) if (x < lastGenX && !plain(x)) { add('landingPit', [L.x, x]); break; }
  }
  const n = groups.map(o => o.n), stairs = n.filter(k => k >= 2).length, s3 = n.filter(k => k === 3).length;
  // groups: spacing from the end of the previous group's last piece (the whole shape), no overlap
  const spans = groups.map(o => [o.g[0].x, Math.max(...o.g.map(q => q.x + q.w))]).sort((a, b) => a[0] - b[0]);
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
  // corrupted files and clusters (v0.4.6 Pass 2: higher platforms step-2/step-3 >= 160 may host a cluster; floor clusters still keep 40 from every step)
  const cfUp = cfiles.filter(f => f.plat && (gy - f.plat.top < 160 || f.plat.virus || f.plat.port || f.plat.pickup)).length;
  const comp = fclusters.map(c => [c.files.filter(q => q.f).length, c.files.filter(q => !q.f).length]);
  const near = fclusters.filter(c => !c.plat).filter(c => { const xs = c.files.map(q => c.x + q.dx); const a = Math.min(...xs, c.x - 30) - 20, b = Math.max(...xs, c.x + 30) + 20; return platforms.some(p => p.x < b + 40 && p.x + p.w > a - 40); }).length;
  return { stats: platStats, groups: groups.length, nPlat: P.length, stairs, s3, shapes, maxH: P.length ? Math.max(...P.map(q => q.h)) : 0, bad,
           nCf: cfiles.filter(f => !f.fanExtra).length, cfUp, comp, clustersNear: near, ck: checkpoints.map(k => [k.target, Math.round(k.x)]), len: inFolders() ? curFolder().len : 0 };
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
    k2 = await pg.evaluate("[PLAT_SHAPE_UP, PLAT_SHAPE_UPDOWN, PLAT_SHAPE_DROP, PLAT_DROP_GAP_MIN, PLAT_DROP_GAP_MAX]")
    check('constants (A1): shapes UP 0.40 / UP-DOWN 0.35 / DROP 0.25, drop gap 80-140', k2 == [0.40, 0.35, 0.25, 80, 140], k2)
    tot = {'slots': 0, 'groups': 0, 'stairs': 0, 'stairs3': 0, 'up': 0, 'updown': 0, 'drop': 0, 'removed': 0, 'removedStairs': 0, 'removedStairs3': 0, 'removed_up': 0, 'removed_updown': 0, 'removed_drop': 0, 'removedFans': 0, 'removedFansStairs': 0, 'removedFansStairs3': 0, 'removedFans_up': 0, 'removedFans_updown': 0, 'removedFans_drop': 0}; wsh = {'up': 0, 'updown': 0, 'drop': 0}; wg = ws = w3 = 0; agg = {}; files_bad = []; near = 0; cfup = 0; ckbad = []; maxh = 0
    for i in range(5):
        for s in range(200):
            await pg.evaluate(SEED, 31000 + i * 1000 + s)
            await pg.evaluate(FOLDER, i)
            r = await pg.evaluate(ANALYSE)
            for kk in tot: tot[kk] += r['stats'].get(kk, 0)
            wg += r['groups']; ws += r['stairs']; w3 += r['s3']; merge(agg, r); maxh = max(maxh, r['maxH'])
            for kk in wsh: wsh[kk] += r['shapes'][kk]
            if not (3 <= r['nCf'] <= 5) or any(not (1 <= c[0] <= 2 and c[1] == 4) for c in r['comp']): files_bad.append([i, s, r['nCf'], r['comp']])
            near += r['clustersNear']; cfup += r['cfUp']
            L = r['len']
            if len(r['ck']) != 2 or any(abs(x - round(L * (j + 1) / 3)) > 600 for j, (t, x) in enumerate(sorted(r['ck'], key=lambda c: c[1]))): ckbad.append([i, s, r['ck']])
    ftot = dict(tot); fw = [wg, ws, w3]
    # Endless: 20 runs x 20,000 units
    etot = dict((kk, 0) for kk in tot); eck = []
    for s in range(20):
        await pg.evaluate(SEED, 52000 + s)
        await pg.evaluate(ENDLESS, 20000)
        r = await pg.evaluate(ANALYSE)
        for kk in tot: tot[kk] += r['stats'].get(kk, 0); etot[kk] += r['stats'].get(kk, 0)
        wg += r['groups']; ws += r['stairs']; w3 += r['s3']; merge(agg, r); maxh = max(maxh, r['maxH'])
        for kk in wsh: wsh[kk] += r['shapes'][kk]
        near += r['clustersNear']; cfup += r['cfUp']
        tg = [t for t, x in r['ck']]
        if tg[:2] != [6000, 12000] or any(abs(x - t) > 600 for t, x in r['ck']): eck.append([s, r['ck']])
    gr, sr, s3 = tot['groups'] / tot['slots'], tot['stairs'] / tot['groups'], tot['stairs3'] / tot['stairs']
    print('INFO folders', ftot, 'world', fw, '| endless', etot, '| all', tot, round(gr, 4), round(sr, 4), round(s3, 4), flush=True)
    check('rate: platform groups per slot 0.55 +- 0.03 (1000 folders + 20 x 20,000 units of Endless)', abs(gr - 0.55) <= 0.03, [round(gr, 4), tot])
    check('rate: stairs per group 0.30 +- 0.03', abs(sr - 0.30) <= 0.03, round(sr, 4))
    check('rate: 3-step stairs per stair 0.33 +- 0.05', abs(s3 - 0.33) <= 0.05, round(s3, 4))
    mix = [tot[kk] / max(1, tot['stairs']) for kk in ('up', 'updown', 'drop')]
    print('INFO shapes generator', {kk: tot[kk] for kk in ('up', 'updown', 'drop')}, [round(m, 4) for m in mix], 'world', wsh, flush=True)
    check('shape mix (A1): UP / UP-DOWN / DROP per stair within +-0.05 of 0.40 / 0.35 / 0.25', abs(mix[0] - 0.40) <= 0.05 and abs(mix[1] - 0.35) <= 0.05 and abs(mix[2] - 0.25) <= 0.05 and sum(tot[kk] for kk in ('up', 'updown', 'drop')) == tot['stairs'], [round(m, 4) for m in mix])
    check('shape mix (A1): shapes re-derived from the worlds = the generator minus groups removed for save points (exact), and Endless has all three',
          all(wsh[kk] == tot[kk] - tot['removed_' + kk] - tot['removedFans_' + kk] for kk in wsh) and all(etot[kk] > 0 for kk in ('up', 'updown', 'drop')), [wsh, {kk: etot[kk] for kk in wsh}, {kk: tot['removed_' + kk] for kk in wsh}])
    egr = etot['groups'] / max(1, etot['slots'])
    check('rate: Endless alone also has groups per slot 0.55 +- 0.03 and stairs', abs(egr - 0.55) <= 0.03 and etot['stairs'] > 0 and etot['stairs3'] > 0, [round(egr, 4), etot])
    # re-derived from the world (save points may remove a few whole groups, so the world counts may be slightly lower than the generator's)
    check('world: groups / stairs / 3-step stairs found in the generated worlds = the generator minus the whole groups removed for save points (exact)',
          wg == tot['groups'] - tot['removed'] - tot.get('removedFans', 0) and ws == tot['stairs'] - tot['removedStairs'] - tot.get('removedFansStairs', 0) and w3 == tot['stairs3'] - tot['removedStairs3'] - tot.get('removedFansStairs3', 0) and tot['removed'] <= tot['groups'] * 0.03 and tot.get('removedFans', 0) <= 1020 * 4, [wg, ws, w3, tot])
    for key, name in [('above240', 'zero platforms above 240'), ('rise', 'zero pieces more than 80 above the piece she reaches them from (UP, UP-DOWN and DROP)'), ('orphan', 'zero orphan platforms (every piece is reached from the floor via the 80-high up steps of its group)'),
                      ('fourSteps', 'never a 4th step'), ('dx', 'every step (up or down) is +120 forward of the one before it (overlapping it)'),
                      ('downBeforeTop', 'a lower piece only ever comes after the top step (down steps / landings are reached from above)'),
                      ('pyramid', 'UP-DOWN: back down the same number of steps, to an 80 step'), ('dropLow', 'DROP: the top step is 160+ above the floor'),
                      ('landingPit', 'DROP: no landing over a pit, bridge or bit rot'), ('below80', 'no platform lower than 80'),
                      ('spacing', 'groups keep 160 from the END of the last piece of the whole previous shape, never overlap'),
                      ('safeStart', 'zero platforms in the 3-segment safe start'), ('runUp', 'zero platforms in the run-up'), ('arena', 'zero platforms in boss arenas'),
                      ('save200', 'zero platforms within 200 of a save point'),
                      ('floor', 'plain floor under every step (no pit, bridge or bit rot)'), ('floorPort', 'no floor port under a step'), ('floorPickup', 'no floppy / USB on the floor under a step'),
                      ('trap', 'no trap under a step')]:
        check('shape/clear: ' + name, not agg.get(key), agg.get(key, [])[:4])
    check('heights seen: 80, 160 and 240 all occur, nothing higher', maxh == 240, maxh)
    check('files: every folder 3-5 corrupted files, every cluster 1-2 corrupted + 4 normal (1000 folders)', not files_bad, files_bad[:3])
    check('files: platform clusters only on clean step-2/step-3 (>=160) platforms; floor clusters keep 40 from every step', cfup == 0 and near == 0, [cfup, near])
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

# v0.4.4 A1: UP-DOWN and DROP. She climbs as before (REACH); from the top she walks (or jumps) on: every down step / the landing is
#   reached from the higher piece before it, never needs PING, and she always ends on a piece of the shape or the floor (never stuck / hurt).
DOWNREACH = r"""(i) => {
  const gy = world.groundY, out = [];
  const settle = () => { for (let f = 0; f < 120; f++) { player.invulnTimer = 999; update(); if (player.onGround && f > 4) break; } };
  const put = (list) => { platforms.length = 0; const g = { steps: [], n: 0 }; for (const [x, w, lvl, role] of list) { const p = { x, w, top: gy - PLAT_RISE * lvl, step: lvl, role, group: g, rings: [] }; g.steps.push(p); platforms.push(p); } return g; };
  const edge = (p) => { player.x = p.x + p.w - player.width / 2 - 2; player.y = p.top - player.height; player.velX = 0; player.velY = 0; player.onGround = true; camera.x = Math.max(0, player.x - 300); settle(); };
  const stand = (p) => { player.x = p.x + 30; player.y = p.top - player.height; player.velX = 0; player.velY = 0; player.onGround = true; camera.x = Math.max(0, player.x - 300); settle(); };
  const lvl = () => Math.round((gy - (player.y + player.height)) / 80);
  // mode 'run': hold right (and jump if asked) until she has left the surface and landed again; 'step': from a standstill at the edge, hold
  //   right only until she leaves the surface (walk off the edge); 'up': a held jump straight up (no right)
  const go = (jump, mode) => {
    mode = mode || 'run'; keys.right = mode !== 'up'; if (jump) { keys.jump = true; keys.jumpPressed = true; }
    let air = false, f = 0;
    for (; f < 240; f++) { player.invulnTimer = 999; update(); keys.jumpPressed = false; if (!player.onGround) { air = true; if (mode === 'step') keys.right = false; } if (air && player.onGround) break; }
    keys.right = false; keys.jump = false;
    const res = { landed: lvl(), onGround: player.onGround, ping: pingTimer, frames: f };   // where she first lands (she may then roll on)
    for (let k = 0; k < 6; k++) { player.invulnTimer = 999; update(); }
    return res;
  };
  const DX = PLAT_STAIR_DX, W = PLAT_UP_W;
  // UP-DOWN pyramids (2 and 3 high): walk off each step to the right, one level at a time
  for (const nn of [2, 3]) {
    const list = []; for (let k = 0; k < nn; k++) list.push([600 + k * DX, k ? W : 240, k + 1, 'up']); for (let j = 1; j < nn; j++) list.push([600 + (nn - 1 + j) * DX, W, nn - j, 'down']);
    const g = put(list); const seq = [];
    // each down step from the step above it: walk off its edge from a standstill and land on the step 80 lower
    for (let j = nn - 1; j < g.steps.length; j++) { edge(g.steps[j]); const from = lvl(); const r = go(false, 'step'); seq.push([from, r.landed, r.onGround && !r.ping]); }
    // running at full speed from the first step over the whole pyramid: she always ends standing on a piece or the floor
    stand(g.steps[0]); let run = []; for (let k = 0; k < 2 * nn + 2; k++) { const r = go(false); run.push(r.landed); if (!r.onGround || r.ping) run.push('bad'); if (r.landed === 0) break; }
    out.push({ shape: 'updown' + nn, seq, run });
  }
  // DROP (2 and 3 high, gap 80 and 140): from the top step, walking off and a held jump both end on the landing (80) or the floor (0)
  for (const nn of [2, 3]) for (const gap of [80, 140]) {
    const list = []; for (let k = 0; k < nn; k++) list.push([600 + k * DX, k ? W : 240, k + 1, 'up']); const end = 600 + (nn - 1) * DX + W; list.push([end + gap, PLAT_LAND_W, 1, 'landing']);
    const g = put(list); const top = g.steps[nn - 1];
    stand(top); const walk = go(false);
    edge(top); const stepOff = go(false, 'step');
    stand(top); player.x = top.x + top.w - 60 - player.width / 2; settle(); const jump = go(true);
    // and from the floor the landing is an ordinary 80 step (held jump straight up from under it lands on it)
    player.x = end + gap + 20; player.y = gy - player.height; player.velY = 0; player.onGround = true; settle(); const floor = go(true, 'up');
    out.push({ shape: 'drop' + nn + '_' + gap, walk, stepOff, jump, floor });
  }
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
    res2 = []
    for i in range(n):
        await pg.evaluate(STAGE, i)
        res2.append(await pg.evaluate(DOWNREACH, i))
    bad_ud = [[r['maid'], o] for r in res2 for o in r['out'] if o['shape'].startswith('updown') and o['seq'] != [[k, k - 1, True] for k in range(int(o['shape'][-1]), 0, -1)]]
    check('reach (A1): UP-DOWN, all %d characters: each down step is reached from the step above it (walk off the edge: lands 80 lower), down to the floor, 2- and 3-high, no PING' % n, n == 14 and not bad_ud, bad_ud[:3] or res2[0]['out'][:2])
    bad_run = [[r['maid'], o['shape'], o['run']] for r in res2 for o in r['out'] if o['shape'].startswith('updown') and ('bad' in o['run'] or o['run'][-1] != 0)]
    check('reach (A1): UP-DOWN, running right at full speed over the pyramid always ends standing on a step or the floor (never stuck, no PING)', not bad_run, bad_run[:3] or [(o['shape'], o['run']) for o in res2[0]['out'][:2]])
    drops = [[r['maid'], o] for r in res2 for o in r['out'] if o['shape'].startswith('drop')]
    bad_dr = [d for d in drops if not all(d[1][k]['onGround'] and d[1][k]['ping'] == 0 and d[1][k]['landed'] in (0, 1) for k in ('walk', 'stepOff', 'jump')) or d[1]['floor']['landed'] != 1]
    check('reach (A1): DROP, all %d characters: walking off or jumping from the top lands on the landing or the floor (gap 80 and 140, no PING); the landing is reachable from the floor' % n, n == 14 and len(drops) == 56 and not bad_dr, bad_dr[:3] or drops[:1])
    on_land = sum(1 for d in drops if 1 in (d[1]['walk']['landed'], d[1]['stepOff']['landed'], d[1]['jump']['landed']))
    check('reach (A1): DROP, every character can land on the landing from the top (run off, step off or jump) for both gaps', on_land == len(drops), [on_land, len(drops)])
    check('no page errors (reach)', not errs, errs[:3])
    await ctx.close()

async def shot(pg, name, js):
    await pg.evaluate(js)
    os.makedirs(SHOTS, exist_ok=True); os.makedirs(SHOTS2, exist_ok=True)
    p = os.path.join(SHOTS, name); await pg.screenshot(path=p); shutil.copy(p, os.path.join(SHOTS2, name)); return p

FIND = r"""([want, shape]) => { const ok = p => p.group && p.group.steps[0] === p && p.group.n === want && (p.group.shape || 'up') === (shape || 'up'); const g = platforms.filter(p => ok(p) && !p.group.steps.some(q => q.virus) && pcbRedAt(p.x) < 0.5)[0] || platforms.filter(ok)[0]; return g ? [g.x, g.group.steps.map(q => [q.x, q.w, Math.round(world.groundY - q.top)])] : null; }"""

async def shots(b):
    ctx, pg, errs = await new_page(b, maid='suki')
    got = {}
    for want, shape, name in [(2, 'up', 'stair_2_step.png'), (3, 'up', 'stair_3_step.png'), (3, 'up', 'shape_up.png'), (3, 'updown', 'shape_updown.png'), (3, 'drop', 'shape_drop.png')]:
        found = None
        for s in range(120):
            await pg.evaluate(SEED, 61000 + s); await pg.evaluate(FOLDER, 0)
            found = await pg.evaluate(FIND, [want, shape])
            if found: break
        if found:
            x = found[0]
            got[name] = await shot(pg, name, "(x) => { player.x = x - 160; player.y = world.groundY - player.height; player.velY = 0; player.onGround = true; player.facing = 1; camera.x = x - 330; draw(); }".replace('(x)', '() ').replace('x - 160', str(x - (100 if shape == 'drop' else 160))).replace('x - 330', str(x - (190 if shape == 'drop' else 330))))   # a DROP is wider: its landing in view too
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

# v0.4.4 A1: support walls are the floor tile at native size, stacked top to bottom (never stretched)
WALLCALLS = r"""() => {
  const imgs = new Set([...PCB.wallG, ...PCB.wallR, ...PCB.green, ...PCB.red]), calls = [], orig = drawSupportBoard, od = ctx.drawImage;
  let cur = null;
  drawSupportBoard = function (p, gy) { cur = p; try { return orig(p, gy); } finally { cur = null; } };
  ctx.drawImage = function (img, ...a) { if (cur && imgs.has(img)) calls.push({ x: cur.x, top: cur.top, a: a.slice() }); return od.call(this, img, ...a); };
  try { draw(); } finally { drawSupportBoard = orig; ctx.drawImage = od; }
  const gy = world.groundY, bad = [], per = {};
  for (const c of calls) {
    if (c.a.length !== 4 || Math.abs(c.a[2] - PCB_TW) > 1e-9 || Math.abs(c.a[3] - PCB_TH) > 1e-9) bad.push(c.a);
    const y0 = c.top + PLAT_THICK, j = (c.a[1] - y0) / PCB_TH;
    if (Math.abs(j - Math.round(j)) > 1e-9 || j < -1e-9) bad.push(['grid', c.a]);
    (per[c.x] = per[c.x] || { top: c.top, ys: new Set() }).ys.add(Math.round(c.a[1] * 1000) / 1000);
  }
  const cover = [];
  for (const k in per) { const o = per[k], y0 = o.top + PLAT_THICK, need = Math.ceil((gy - y0) / PCB_TH); if (o.ys.size !== need) cover.push([+k, o.ys.size, need]); }
  return { n: calls.length, walls: Object.keys(per).length, bad: bad.slice(0, 4), nbad: bad.length, cover: cover.slice(0, 4) };
}"""
# pixel rows of the tile period: on the main canvas, rows 64 apart inside a 232-high wall match; rows 32 apart do not
WALLPIX = r"""(px) => {
  const p = platforms.find(q => q.x === px), y0 = p.top + PLAT_THICK; let T = null;
  const orig = drawSupportBoard; drawSupportBoard = function (q, gy) { if (q === p) T = ctx.getTransform(); return orig(q, gy); };
  try { draw(); } finally { drawSupportBoard = orig; }
  const c = ctx.canvas, img = ctx.getImageData(0, 0, c.width, c.height).data;
  const at = (wx, wy) => { const dx = Math.round(T.a * wx + T.c * wy + T.e), dy = Math.round(T.b * wx + T.d * wy + T.f), o = (dy * c.width + dx) * 4; return [img[o], img[o + 1], img[o + 2]]; };
  const diff = (off) => { let s = 0, n = 0; for (let y = y0 + 6; y < y0 + 6 + 56; y += 1) for (let x = p.x + 70; x < p.x + 112; x += 1) { const a = at(x, y), b = at(x, y + off); s += Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]); n++; } return s / n; };
  return { d64: diff(PCB_TH), d32: diff(32), d48: diff(48), scale: T.a };
}"""
CLEARVIEW = "() => { patrollers.length=0; brutes.length=0; flyers.length=0; rings.length=0; pickups.length=0; terminals.length=0; powerups.length=0; corrupts.length=0; cfiles.length=0; fclusters.length=0; for (const p of platforms) p.virus=false; }"

async def walls(b):
    ctx, pg, errs = await new_page(b, maid='suki')
    found = None
    for s in range(120):
        await pg.evaluate(SEED, 64000 + s); await pg.evaluate(FOLDER, 0)
        found = await pg.evaluate(FIND, [3, 'up'])
        if found: break
    tops = found[1]; p3 = tops[2]
    await pg.evaluate(CLEARVIEW)
    await pg.evaluate("() => { player.x = %s; player.y = world.groundY - player.height; player.onGround = true; player.facing = 1; camera.x = %s; draw(); }" % (found[0] - 260, found[0] - 380))
    r = await pg.evaluate(WALLCALLS)
    check('wall (A1): every support-wall tile draw is native size (PCB_TW x PCB_TH = 240 x 64), zero scaled wall textures (%d draws, %d walls)' % (r['n'], r['walls']), r['n'] > 0 and r['nbad'] == 0, r)
    check('wall (A1): copies stacked top to bottom from the slab on the 64 grid, enough to reach the floor (the last one cropped by the clip)', r['n'] > 0 and not r['cover'], r['cover'])
    px = await pg.evaluate(WALLPIX, p3[0])
    check('wall (A1): pixel rows one tile period (64) apart match inside a 232-high wall (up to resampling at the canvas scale), rows 32 / 48 apart differ 3x more', px['d64'] * 3 < min(px['d32'], px['d48']), px)
    await ctx.close()
    # close-up of the tiled 3-high wall (3x device pixels)
    ctx = await b.new_context(viewport={'width': 960, 'height': 540}, device_scale_factor=3)
    pg = await ctx.new_page(); errs2 = []; pg.on('pageerror', lambda e: errs2.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode','folders');")
    await pg.goto('http://127.0.0.1:%d/' % PORT); await pg.wait_for_timeout(400)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    await pg.evaluate(SEED, 64000 + s); await pg.evaluate(FOLDER, 0); await pg.evaluate(CLEARVIEW)
    await pg.evaluate("() => { player.x = %s; player.y = world.groundY - player.height; player.onGround = true; player.facing = 1; camera.x = %s; draw(); }" % (found[0] - 420, found[0] - 380))
    box = await pg.evaluate("""(px) => { const p = platforms.find(q => q.x === px); let T = null; const o = drawSupportBoard; drawSupportBoard = function (q, gy) { if (q === p) T = ctx.getTransform(); return o(q, gy); }; try { draw(); } finally { drawSupportBoard = o; }
        const r = ctx.canvas.getBoundingClientRect(), k = r.width / ctx.canvas.width; const X = (x) => (T.a * x + T.e) * k + r.left, Y = (y) => (T.d * y + T.f) * k + r.top;
        return { x: X(p.x - 30), y: Y(p.top - 20), width: (T.a * (p.w + 60)) * k, height: (T.d * (world.groundY - p.top + 40)) * k }; }""", p3[0])
    os.makedirs(SHOTS, exist_ok=True); os.makedirs(SHOTS2, exist_ok=True)
    out = os.path.join(SHOTS, 'wall_tiled_closeup.png'); await pg.screenshot(path=out, clip=box); shutil.copy(out, os.path.join(SHOTS2, 'wall_tiled_closeup.png'))
    check('shot: close-up of a tiled 232-high support wall (%s)' % out, os.path.getsize(out) > 10000, box)
    check('no page errors (walls)', not errs and not errs2, (errs + errs2)[:3])
    await ctx.close()

async def main():
    srv = serve(); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)
            for t in (rates, reach, shots, walls):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran without an exception', False, repr(e))
            await b.close()
    finally:
        srv.terminate()
    n_ok = sum(1 for r in RES if r[1]); print('TOTAL %d passed, %d failed' % (n_ok, len(RES) - n_ok))
    sys.exit(0 if n_ok == len(RES) else 1)
asyncio.run(main())
