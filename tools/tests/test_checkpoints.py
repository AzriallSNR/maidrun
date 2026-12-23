# Tests for MAIDRUN 0.4.4 gameplay item 1 (2026-12-17): HDD save points / checkpoints.
# Spec: /workspace/sonic/design/v044/SPEC-code-044-checkpoints.md (approved by Master 2026-12-17 05:19 London)
#   PLACE    folders: exactly CKPT_PER_FOLDER (2) per folder at 1/3 and 2/3 of its length +-600; never in the 3-segment safe opening, the quiet run-up
#            or the boss arena; plain solid floor under the drive and the respawn spot; 160 (PICKUP_CLEAR) from traps / pits / bridges / bit rot /
#            virus ranges / terminals / pickups / corrupted files; 40 (PLAT_CLUSTER_GAP) from platforms and node clusters. Checked independently here.
#   ENDLESS  one every 6000 (targets 6000, 12000, ...), each within 600 of its target, same exclusions
#   LOOK     drawn in code (no new art): 40x28 dark grey case, light grey platter, dim red LED idle -> green active; spins 30 frames on activation
#   ACT      body overlap activates (SFX blip + SAVED popup); stays active after backtracking; touching it again does nothing
#   RETRY    death after a save: first choice RETRY FROM SAVE, focused; restores the snapshot exactly; lands 40 before the drive facing right with
#            90 invuln frames; camera snaps; world left as it was; runRetries + 1; arena fight reset if she died in it
#   RESET    Retry folder / Restart / new folder: every save point idle again
#   V043     death before any save point: death screen exactly as v0.4.3
#   SHOTS    960x540: idle HDD next to a floppy, USB and port; activated HDD; death screen with RETRY FROM SAVE focused; respawn at a save point; Endless save point
# usage: test_checkpoints.py [port]      MAIDRUN_BUILD (default: this checkout's game/), MAIDRUN_V044_CKPT_SHOTS (default work/v044-checkpoint-shots)
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8964
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.join(ROOT, 'game'))
SHOTS = os.environ.get('MAIDRUN_V044_CKPT_SHOTS', os.path.join(ROOT, 'work', 'v044-checkpoint-shots'))
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

SEED = "(s) => { let x = s >>> 0 || 1; Math.random = () => { x ^= x << 13; x >>>= 0; x ^= x >> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; }; }"
CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
FOLDER = "(i) => { " + CLEAN + " gameMode='folders'; if (i === 0) { placePlayerAtSpawn(); resetWorld(0); beginRun(); } else freshFolderStart(i, null); " + CLEAN + " return [folderIdx, checkpoints.length, arenaX]; }"
ENDLESS = "(n) => { " + CLEAN + " gameMode='endless'; placePlayerAtSpawn(); resetWorld(0); generateWorld(); for (let f = 0; f < n; f++) { camera.x += 30; generateWorld(); } camera.x = 0; return checkpoints.length; }"
# independent re-check of every placement rule for the current world (does not call the game's own ckptSpotWhy)
VALIDATE = r"""() => {
  const W = 40, pw = player.width, bad = [];
  const gap = (a, b, l, r) => r < a ? a - r : l > b ? l - b : 0;
  const plain = x => groundSegments.some(g => !g.bridge && !g.rot && !g.arena && x >= g.x && x <= g.x + g.width);
  const segs = groundSegments.filter(g => !g.bridge && !g.arena), safeEnd = segs[2].x + segs[2].width;
  const hz = [];
  for (const c of corrupts) hz.push(['trap', c.x, c.x + c.w]);
  groundSegments.forEach((s, i) => { if (s.rot) hz.push(['rot', s.x, s.x + s.width]); if (s.bridge) hz.push(['bridge', s.x, s.x + s.width]);
    const n = groundSegments[i + 1]; if (n && !n.bridge && !s.bridge && n.x > s.x + s.width + 0.01) hz.push(['pit', s.x + s.width, n.x]); });
  for (const e of patrollers.concat(brutes)) hz.push(['virus', Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width)]);
  for (const f of flyers) hz.push(['flyer', Math.min(f.x, f.minX), Math.max(f.x + f.width, f.maxX + f.width)]);
  for (const t of terminals) hz.push(['terminal', t.x, t.x + t.w]);
  for (const p of pickups) hz.push(['pickup', p.x - p.w / 2, p.x + p.w / 2]);
  for (const f of cfiles) hz.push(['file', f.x - 20, f.x + 20]);
  const near = [];
  for (const p of platforms) near.push(['platform', p.x, p.x + p.w]);
  for (const c of fclusters) { const d = c.files.map(f => f.dx); near.push(['cluster', c.x + Math.min(-30, Math.min(...d) - 20), c.x + Math.max(30, Math.max(...d) + 20)]); }
  for (const k of checkpoints) {
    const a = k.x - W / 2, b = k.x + W / 2, ra = a - 40 - pw;
    if (ra < safeEnd) bad.push([k.x, 'safe opening']);
    if (inFolders()) {
      if (!(arenaX > 0 && b < arenaX)) bad.push([k.x, 'arena']);
      if (groundSegments.some(g => !g.bridge && !g.arena && ra <= g.x + g.width && b >= g.x && g.x + g.width + 400 > curFolder().len)) bad.push([k.x, 'run-up']);
    }
    for (let x = ra; x <= b; x += 4) if (!plain(x)) { bad.push([k.x, 'floor', x]); break; }
    for (const [w, l, r] of hz) if (gap(a, b, l, r) < 160) bad.push([k.x, w, l, r]);
    for (const [w, l, r] of near) if (gap(a, b, l, r) < 40) bad.push([k.x, w, l, r]);
  }
  return bad;
}"""
STEP_DEATH = "() => { for (let i = 0; i < 400 && !gameOverChoicesOpen; i++) update(); return gameOverChoicesOpen; }"
GO = "() => ({ open: gameOverChoicesOpen, list: goChoiceList(), idx: goChoiceIndex, id: goChoiceId(), vis: [...document.querySelectorAll('#gameOverChoices .goChoice')].filter(b => b.style.display !== 'none').map(b => b.dataset.c), focus: [...document.querySelectorAll('#gameOverChoices .goChoice')].filter(b => b.style.transform === 'scale(1.05)').map(b => b.dataset.c), text: document.getElementById('goSaveBtn').innerText.split('\\n')[0], font: document.getElementById('goRestartBtn').style.fontSize, gap: document.querySelector('#gameOverChoices > div').style.gap, rows: (() => { const t = [...document.querySelectorAll('#gameOverChoices .goChoice')].filter(b => b.style.display !== 'none').map(b => b.offsetTop); return Math.max(...t) - Math.min(...t) < 10 ? 1 : 2; })(), hint: document.querySelector('#gameOverChoices > div:last-child').offsetHeight })"
SNAPKEYS = ['ringCount', 'bitsTotal', 'bitEra', 'milestoneLog', 'score', 'corruption', 'corruptDrain', 'magnetTimer', 'speedBoostTimer', 'pingTimer', 'pingJumpUsed', 'shieldActive', 'usbCount', 'usbFound', 'folderIdx']
STATE = "() => ({ " + ", ".join("%s: %s" % (k, k) for k in SNAPKEYS) + " })"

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
    await pg.evaluate("() => { window.__saves = 0; const f = SFX.save; SFX.save = () => { window.__saves++; f(); }; }")
    return ctx, pg, errs

async def shot(pg, name, js=None):
    if js: await pg.evaluate(js)
    os.makedirs(SHOTS, exist_ok=True); p = os.path.join(SHOTS, name); await pg.screenshot(path=p); return p

# ------------------------------------------------------------------ PLACE + ENDLESS
async def placement(b):
    ctx, pg, errs = await new_page(b)
    k = await pg.evaluate("[CKPT_PER_FOLDER, CKPT_ENDLESS_EVERY, CKPT_SEARCH, CKPT_W, CKPT_H, CKPT_SPIN_FRAMES, CKPT_RESPAWN_BACK, CKPT_INVULN, PICKUP_CLEAR, PLAT_CLUSTER_GAP]")
    check('constants: 2 per folder, Endless every 6000, search 600, drive 40x28, spin 30, respawn 40 back, 90 invuln, clearances 160 / 40', k == [2, 6000, 600, 40, 28, 30, 40, 90, 160, 40], k)
    per = {}
    for i in range(5):
        rows = []
        for s in range(8):
            await pg.evaluate(SEED, 7000 + i * 100 + s)
            await pg.evaluate(FOLDER, i)
            r = await pg.evaluate("() => ({ n: checkpoints.length, len: curFolder().len, xs: checkpoints.map(k => k.x), idle: checkpoints.every(k => !k.active && !k.snap) })")
            r['bad'] = await pg.evaluate(VALIDATE)
            rows.append(r)
        per[i] = rows
        check('folder %d: exactly 2 save points in each of 8 generated worlds, all idle' % i, all(r['n'] == 2 and r['idle'] for r in rows), [r['n'] for r in rows])
        offs = [abs(x - round(r['len'] * (j + 1) / 3)) for r in rows for j, x in enumerate(sorted(r['xs']))]
        check('folder %d: at 1/3 and 2/3 of the folder length, within 600 (max off %s)' % (i, max(offs) if offs else '-'), offs and max(offs) <= 600, offs)
        bads = [r['bad'] for r in rows if r['bad']]
        check('folder %d: none in the safe opening / run-up / arena, none over a gap, floor under the drive and the respawn spot, 160 from traps, pits, viruses, terminals, pickups, files, 40 from platforms / clusters' % i, not bads, bads[:3])
    # Endless
    for s in range(3):
        await pg.evaluate(SEED, 9100 + s)
        n = await pg.evaluate(ENDLESS, 4000)
        r = await pg.evaluate("() => checkpoints.map(k => [k.target, k.x])")
        bad = await pg.evaluate(VALIDATE)
        tg = [t for t, x in r]
        check('Endless run %d: one save point per 6000 (targets 6000, 12000, ... no slot skipped over 120000 units)' % s, len(r) >= 19 and tg == [6000 * (j + 1) for j in range(len(r))], tg)
        check('Endless run %d: each within 600 of its target, consecutive targets 6000 apart' % s, all(abs(x - t) <= 600 for t, x in r) and all(tg[j + 1] - tg[j] == 6000 for j in range(len(tg) - 1)), [x - t for t, x in r])
        check('Endless run %d: same exclusions (independent check)' % s, not bad, bad[:3])
    check('no page errors (placement)', not errs, errs[:3])
    await ctx.close()

# ------------------------------------------------------------------ FILES: save points never remove / convert corrupted files or change clusters
FILESIG = """() => JSON.stringify({ n: cfiles.filter(f => !f.fanExtra).length, cf: cfiles.filter(f => !f.fanExtra).map(f => Math.round(f.x * 10) / 10).sort((a, b) => a - b),
  cl: fclusters.map(c => [Math.round(c.x * 10) / 10, c.files.length, c.files.filter(n => n.f).length, c.files.filter(n => !n.f).length,
                          c.files.map(n => [n.dx, n.up, n.f ? Math.round(n.f.x * 10) / 10 : null])]),
  dangling: fclusters.some(c => c.files.some(n => n.f && !cfiles.includes(n.f))), ck: checkpoints.length })"""

async def files_kept(b):
    ctx, pg, errs = await new_page(b)
    async def gen_folder(seed, i):
        await pg.evaluate(SEED, seed)
        if i == 0: await pg.evaluate("() => { gameMode='folders'; placePlayerAtSpawn(); resetWorld(0); beginRun(); }")
        else: await pg.evaluate("(i) => { gameMode='folders'; freshFolderStart(i, null); }", i)
        return json.loads(await pg.evaluate(FILESIG))
    async def gen_endless(seed):
        await pg.evaluate(SEED, seed)
        await pg.evaluate("() => { gameMode='endless'; placePlayerAtSpawn(); resetWorld(0); generateWorld(); for (let f = 0; f < 4000; f++) { camera.x += 30; generateWorld(); } camera.x = 0; }")
        return json.loads(await pg.evaluate(FILESIG))
    bad, badcomp, total, withck = [], [], 0, 0
    rules_bad = []
    for off in (0, 1):   # with save points, then the same seeds with save point placement switched off
        pass
    for s in range(40):
        for i in range(5):
            seed = 5000 + s
            on = await gen_folder(seed, i)
            await pg.evaluate("() => { window.__pf = placeFolderCkpts; placeFolderCkpts = () => { ckptsPlaced = true; }; }")
            off = await gen_folder(seed, i)
            await pg.evaluate("() => { placeFolderCkpts = window.__pf; }")
            total += 1; withck += on['ck']
            if on['n'] != off['n'] or on['cf'] != off['cf'] or on['cl'] != off['cl'] or on['dangling']:
                bad.append([seed, i, on['n'], off['n']])
            if off['ck'] != 0: badcomp.append([seed, i, 'placement not switched off'])
            for c in on['cl']:
                if not (1 <= c[2] <= 2 and c[3] == 4): rules_bad.append([seed, i, c[:4]])
            if not (3 <= on['n'] <= 5): rules_bad.append([seed, i, 'files', on['n']])
    check('files: 200 folders (40 seeds x 5): corrupted-file positions and cluster composition identical with save points and with placement switched off', not bad and not badcomp, (bad + badcomp)[:4])
    check('files: every cluster keeps 1-2 corrupted files and 4 normal files, every folder 3-5 corrupted files, no cluster node points at a removed file', not rules_bad, rules_bad[:4])
    check('files: the 200 folders did get their save points', withck == 400, withck)
    ebad = []
    for s in range(6):
        seed = 9100 + s
        on = await gen_endless(seed)
        await pg.evaluate("() => { window.__pe = placeEndlessCkpts; placeEndlessCkpts = () => {}; }")
        off = await gen_endless(seed)
        await pg.evaluate("() => { placeEndlessCkpts = window.__pe; }")
        if on['n'] != off['n'] or on['cf'] != off['cf'] or on['cl'] != off['cl'] or on['dangling'] or off['ck'] != 0 or on['ck'] == 0:
            ebad.append([seed, on['n'], off['n'], on['ck'], off['ck']])
    check('files: Endless (6 seeds, 120000 units): corrupted files and clusters identical with save points and with placement switched off', not ebad, ebad)
    check('no page errors (files)', not errs, errs[:3])
    await ctx.close()

# ------------------------------------------------------------------ LOOK + ACT + RETRY + RESET + V043
SPYHDD = "(args) => { const log = []; const fr = ctx.fillRect; ctx.fillRect = function (x, y, w, h) { log.push([String(ctx.fillStyle), Math.round(x * 10) / 10, Math.round(y * 10) / 10, w, h]); return fr.apply(this, arguments); }; try { drawHdd(args[0], world.groundY, args[1], args[2]); } finally { ctx.fillRect = fr; } return log; }"

async def look(b):
    ctx, pg, errs = await new_page(b)
    idle = await pg.evaluate(SPYHDD, [500, False, 0]); act = await pg.evaluate(SPYHDD, [500, True, 0])
    case = [c for c in idle if c[3] == 40 and c[4] == 28]
    gy = await pg.evaluate("world.groundY")
    check('look: the drive case is one 40x28 rect, dark grey, floating above the circuit gate (~110-130 units up)', len(case) == 1 and case[0][0] == '#2f343b' and gy - 170 <= case[0][2] <= gy - 110 - 28, [case, gy])
    led_i = [c for c in idle if c[3] == 4 and c[4] == 3]; led_a = [c for c in act if c[3] == 4 and c[4] == 3]
    check('look: idle LED is red, active LED is green', led_i and led_a and led_i[0][0] == '#ff3b4e' and led_a[0][0] == '#39ff6a', [led_i, led_a])
    src = await pg.evaluate("drawHdd.toString()")
    check('look: drawn in code with a light grey platter circle (arc), no image / sprite', 'arc(' in src and '#c9ced6' in src and 'drawSprite' not in src and 'IMG' not in src, '')
    fl = await pg.evaluate("drawFloppy.toString() + drawUsb.toString() + drawTerminals.toString()")
    check('look: its case / platter colours are not used by floppies, USB sticks or ports', all(c not in fl for c in ['#2f343b', '#c9ced6']), '')
    # staged comparison shot: idle HDD next to a floppy, a USB stick and a port
    await pg.evaluate("() => { " + CLEAN + " groundSegments.length = 0; groundSegments.push({ x: -1000, width: 400000 }); lastGenX = 1e9; patrollers.length = 0; brutes.length = 0; flyers.length = 0; rings.length = 0; platforms.length = 0; corrupts.length = 0; cfiles.length = 0; fclusters.length = 0; powerups.length = 0; scorePopups.length = 0;"
                      " pickups.length = 0; terminals.length = 0; checkpoints.length = 0; ckptLast = -1; usbFound = true; usbCount = 0;"
                      " addCkpt(3420, 3420); pickups.push({ kind: 'floppy', x: 3300, y: world.groundY - 16, w: 22, h: 22, pending: false, type: 'magnet', bob: 0 }); pickups.push({ kind: 'usb', x: 3530, y: world.groundY - 32, w: 34, h: 16, pending: false, type: null, bob: 1 });"
                      " terminals.push({ x: 3620, w: 40, h: 64, used: false, plug: 0, flash: 0, deny: 0, granted: null, via: null }); player.x = 3120; player.y = world.groundY - player.height; player.facing = 1; camera.x = 3060; draw(); }")
    p1 = await shot(pg, 'hdd_idle_vs_floppy_usb_port.png')
    await pg.evaluate("() => { activateCkpt(checkpoints[0]); for (let i = 0; i < 12; i++) { checkpoints[0].spin--; scorePopups.forEach(p => { p.timer--; p.y += p.dy; }); } draw(); }")
    p2 = await shot(pg, 'hdd_activated.png')
    check('screenshots: idle HDD next to a floppy, USB and port; activated HDD (spinning, green LED, SAVED)', os.path.exists(p1) and os.path.exists(p2), [p1, p2])
    check('no page errors (look)', not errs, errs[:3])
    await ctx.close()

async def act_retry(b):
    ctx, pg, errs = await new_page(b)
    await pg.evaluate(SEED, 4242)
    await pg.evaluate(FOLDER, 1)
    ks = await pg.evaluate("checkpoints.map(k => k.x)")
    # run into save point 0 (the stretch in front of it is clear by construction)
    r = await pg.evaluate("() => { const k = checkpoints[0]; player.x = k.x - 160; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true; camera.x = player.x - 288; corruption = 0;"
                          " const out = { before: k.active, saves0: window.__saves }; keys.right = true; let f = 0; for (; f < 120 && !k.active; f++) update(); keys.right = false;"
                          " out.after = k.active; out.frames = f; out.spin = k.spin; out.saves = window.__saves - out.saves0; out.popup = scorePopups.filter(p => p.text === 'SAVED').length; out.last = ckptLast;"
                          " const hw = (typeof CKPT_OPEN !== 'undefined' ? CKPT_OPEN / 2 + CKPT_POST_W : 20); out.overlap = player.x + player.width > k.x - hw && player.x < k.x + hw; return out; }")
    check('activation: running into the drive activates it when her body overlaps it', r['before'] is False and r['after'] is True and r['overlap'] and r['last'] == 0, r)
    check('activation: SFX blip once, one "SAVED" popup, platter spin starts at 30 frames', r['saves'] == 1 and r['popup'] == 1 and 28 <= r['spin'] <= 30, r)
    sp = await pg.evaluate("() => { const k = checkpoints[0]; for (let i = 0; i < 40; i++) updateCheckpoints(); return k.spin; }")
    check('activation: the spin ends (about 30 frames)', sp == 0, sp)
    # backtrack and come back
    r = await pg.evaluate("() => { const k = checkpoints[0], o = k.order, s0 = JSON.stringify(k.snap), n0 = window.__saves; scorePopups.length = 0;"
                          " player.x = k.x - 2500; camera.x = player.x - 288; for (let i = 0; i < 30; i++) update(); const back = k.active;"
                          " player.x = k.x - 120; player.y = world.groundY - player.height; player.velX = 0; camera.x = player.x - 288; keys.right = true; for (let i = 0; i < 60; i++) update(); keys.right = false;"
                          " return { back, still: k.active, passed: player.x > k.x, sameOrder: k.order === o, sameSnap: JSON.stringify(k.snap) === s0, saves: window.__saves - n0, popups: scorePopups.filter(p => p.text === 'SAVED').length }; }")
    check('backtracking: still active after going 2500 back; touching it again does nothing (no blip, no popup, snapshot unchanged)', r['back'] and r['still'] and r['passed'] and r['sameOrder'] and r['sameSnap'] and r['saves'] == 0 and r['popups'] == 0, r)
    # save point 1 with a known state -> latest wins
    want = {'ringCount': 37, 'bitsTotal': 123, 'bitEra': 3, 'milestoneLog': [8, 16, 32], 'score': 4567, 'corruption': 55.5, 'corruptDrain': 7, 'magnetTimer': 301, 'speedBoostTimer': 202,
            'pingTimer': 403, 'pingJumpUsed': True, 'shieldActive': 1, 'usbCount': 2, 'usbFound': True, 'folderIdx': 1}
    await pg.evaluate("(w) => { for (const k in w) { if (k !== 'folderIdx') eval(k + ' = w[k]'); } const c = checkpoints[1]; player.x = c.x - 10; player.y = world.groundY - player.height; player.velX = 0; camera.x = player.x - 288; updateCheckpoints(); }", want)
    snap = await pg.evaluate("() => checkpoints[1].snap")
    check('snapshot: stored at activation with x, bits, score, corruption, power-up timers, FIREWALL, USBs + usbFound, folder index and maid', all(snap[k] == v for k, v in want.items()) and snap['maid'] == 'mara' and abs(snap['x'] - (ks[1] - 10)) < 1e-9, snap)
    check('latest active save point wins (ckptLast = 1, both active)', await pg.evaluate("[ckptLast, checkpoints[0].active, checkpoints[1].active]") == [1, True, True])
    # change everything, change the world, then die
    pre = await pg.evaluate("() => { ringCount = 5; bitsTotal = 400; bitEra = 5; milestoneLog = [8,16,32,64,128]; score = 9999; corruption = 90; magnetTimer = 0; speedBoostTimer = 0; pingTimer = 0; pingJumpUsed = false; shieldActive = 0; usbCount = 0;"
                            " const c = checkpoints[1]; const v = patrollers.filter(e => e.x > c.x + 400).slice(0, 2); for (const e of v) patrollers.splice(patrollers.indexOf(e), 1);"
                            " const rr = rings.filter(r => !r.collected && r.x > c.x + 300).slice(0, 5); rr.forEach(r => r.collected = true); const f = cfiles.find(f => f.x > c.x); if (f) f.st = 'fixed';"
                            " player.x = c.x + 900; player.y = world.groundY - player.height; camera.x = player.x - 288; player.invulnTimer = 0; runRetries = 3; cleanupWorld();"
                            " return { killed: v.length, pat: patrollers.length, bru: brutes.length, fly: flyers.length, rings: rings.filter(r => !r.collected).length, ringIds: rings.filter(r => !r.collected).map(r => Math.round(r.x)).join(','), files: cfiles.map(f => f.st).join(','), act: checkpoints.map(k => k.active) }; }")
    await pg.evaluate("() => { die('pit'); }")
    sc = await pg.evaluate("() => scatterRings.length")
    ok = await pg.evaluate(STEP_DEATH)
    go = await pg.evaluate(GO)
    check('death after a save point: the death screen opens with the death scatter played (%d bits scattered)' % sc, ok and sc > 0, sc)
    check('death screen: RETRY FROM SAVE is the first choice and focused; Restart, Change Maid and Retry folder stay', go['list'] == ['save', 'restart', 'maid', 'retry'] and go['vis'] == ['save', 'restart', 'maid', 'retry'] and go['idx'] == 0 and go['focus'] == ['save'] and go['text'].strip().endswith('RETRY FROM SAVE') and go['rows'] == 1, go)
    p3 = await shot(pg, 'death_screen_retry_from_save.png')
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(50)
    st = await pg.evaluate(STATE)
    want_retry = dict(want, score=0, ringCount=0)
    check('RETRY FROM SAVE (Enter): every snapshot field restored except score=0 and ringCount=0 death penalty (v0.4.6 Pass 2)', st == want_retry, {k: (st[k], want_retry[k]) for k in want if st[k] != want_retry[k]})
    pos = await pg.evaluate("() => { const c = checkpoints[1]; return { right: player.x + player.width, want: c.x - 20 - 40, y: player.y + player.height, gy: world.groundY, ground: player.onGround, face: player.facing, inv: player.invulnTimer, vx: player.velX, vy: player.velY,"
                            " cam: camera.x, wantCam: Math.max(0, player.x - VIEW_W * perk('camFrac', 0.30)), open: gameOverChoicesOpen, dead: deathState.active, overlay: document.getElementById('scoreOverlay').style.display, paused: gamePaused }; }")
    check('respawn: on the floor 40 units before the drive (her right edge 40 left of it), facing right, standing still', abs(pos['right'] - pos['want']) < 1e-6 and pos['y'] == pos['gy'] and pos['ground'] and pos['face'] == 1 and pos['vx'] == 0 and pos['vy'] == 0, pos)
    check('respawn: 90 frames of invulnTimer, camera snapped to her, death screen closed, game running', pos['inv'] == 90 and abs(pos['cam'] - pos['wantCam']) < 1e-6 and not pos['open'] and not pos['dead'] and pos['overlay'] == 'none' and not pos['paused'], pos)
    post = await pg.evaluate("() => ({ pat: patrollers.length, bru: brutes.length, fly: flyers.length, rings: rings.filter(r => !r.collected).length, ringIds: rings.filter(r => !r.collected).map(r => Math.round(r.x)).join(','), files: cfiles.map(f => f.st).join(','), act: checkpoints.map(k => k.active), last: ckptLast, retries: runRetries, scatter: scatterRings.length })")
    ahead_uncollected = await pg.evaluate("() => { const rx = ckptRespawnX(checkpoints[1]); return rings.filter(r => r.x >= rx && r.collected).length; }")
    check('world state on save-retry: killed viruses stay dead, repaired files stay repaired, map bits >= ckptRespawnX respawned, both save points active', post['pat'] == pre['pat'] and post['bru'] == pre['bru'] and post['fly'] == pre['fly'] and ahead_uncollected == 0 and post['rings'] >= pre['rings'] and post['files'] == pre['files'] and post['act'] == [True, True] and post['last'] == 1 and pre['killed'] > 0, [pre, post, ahead_uncollected])
    check('records: a save-retry adds 1 to runRetries (3 -> 4); scattered bits are not lost and not left lying to collect twice', post['retries'] == 4 and post['scatter'] == 0, post)
    inv = await pg.evaluate("() => { fadeState.active = false; fadeState.alpha = 0; patrollers.push({ x: player.x + 4, y: world.groundY - 30, width: 30, height: 30, minX: player.x, maxX: player.x + 60, speed: 0, dir: 1 }); update(); const alive = !deathState.active; patrollers.pop(); return [alive, player.invulnTimer]; }")
    check('respawn grace: a virus touching her during the 90 frames does not kill her', inv[0] and inv[1] == 89, inv)
    # die again: still offered; mouse click works
    await pg.evaluate("() => { player.invulnTimer = 0; player.x += 400; camera.x = player.x - 288; die('pit'); }"); await pg.evaluate(STEP_DEATH)
    go = await pg.evaluate(GO)
    check('a second death after the save-retry offers RETRY FROM SAVE again (same save point)', go['list'][0] == 'save' and go['idx'] == 0, go)
    await pg.click('#goSaveBtn'); await pg.wait_for_timeout(50)
    st2 = await pg.evaluate(STATE)
    check('clicking RETRY FROM SAVE works the same (snapshot again except score=0 & ringCount=0, runRetries 5)', st2 == want_retry and await pg.evaluate("runRetries") == 5, st2)
    # S key
    await pg.evaluate("() => { player.invulnTimer = 0; die('pit'); }"); await pg.evaluate(STEP_DEATH)
    await pg.keyboard.press('s'); await pg.wait_for_timeout(50)
    check('S on the death screen also picks RETRY FROM SAVE', await pg.evaluate("[gameOverChoicesOpen, runRetries, player.invulnTimer]") == [False, 6, 90])
    # arena: died in the boss fight after a save point
    r = await pg.evaluate("() => { fadeState.active = false; player.x = arenaX + VIEW_W * 0.30 + 20; player.y = world.groundY - player.height; player.invulnTimer = 0; for (let i = 0; i < 5 && !arenaLocked; i++) update(); const locked = arenaLocked && !!boss;"
                          " die('pit'); for (let i = 0; i < 400 && !gameOverChoicesOpen; i++) update(); const offered = goChoiceId() === 'save'; gameOverConfirm();"
                          " return { locked, offered, after: [arenaLocked, boss, exitOpen, patrollers.some(e => e.boss), player.x < arenaX] }; }")
    check('arena: a save-retry after dying in the boss fight puts her back before the arena and the fight starts again when she walks in', r['locked'] and r['offered'] and r['after'] == [False, None, False, False, True], r)
    # Retry folder resets the folder's save points
    r = await pg.evaluate("() => { fadeState.active = false; player.invulnTimer = 0; die('pit'); for (let i = 0; i < 400 && !gameOverChoicesOpen; i++) update(); const l = goChoiceList(); const n0 = runRetries;"
                          " document.dispatchEvent(new KeyboardEvent('keydown', { key: 'f', bubbles: true })); return { l, idx: folderIdx, n: checkpoints.length, act: checkpoints.map(k => k.active), last: ckptLast, avail: saveRetryAvailable(), retries: runRetries - n0 }; }")
    check('Retry folder: back to the folder start, its 2 save points idle again, no save to retry from', r['l'] == ['save', 'restart', 'maid', 'retry'] and r['idx'] == 1 and r['n'] == 2 and r['act'] == [False, False] and r['last'] == -1 and not r['avail'] and r['retries'] == 1, r)
    # Restart resets
    r = await pg.evaluate("() => { fadeState.active = false; const c = checkpoints[0]; player.x = c.x - 10; updateCheckpoints(); const a = c.active; player.invulnTimer = 0; die('pit'); for (let i = 0; i < 400 && !gameOverChoicesOpen; i++) update();"
                          " document.dispatchEvent(new KeyboardEvent('keydown', { key: 'r', bubbles: true })); return { a, idx: folderIdx, n: checkpoints.length, act: checkpoints.map(k => k.active), last: ckptLast }; }")
    check('Restart: a fresh run, all save points idle', r['a'] and r['idx'] == 0 and r['n'] == 2 and r['act'] == [False, False] and r['last'] == -1, r)
    # New folder: fresh save points
    r = await pg.evaluate("() => { fadeState.active = false; const c = checkpoints[1]; player.x = c.x - 10; updateCheckpoints(); const a = c.active; nextFolder(); fadeState.active = false; return { a, idx: folderIdx, n: checkpoints.length, act: checkpoints.map(k => k.active), last: ckptLast, xs: checkpoints.map(k => k.x) }; }")
    check('new folder: fresh idle save points (2, in the new folder)', r['a'] and r['idx'] == 1 and r['n'] == 2 and r['act'] == [False, False] and r['last'] == -1, r)
    check('screenshot: death screen with RETRY FROM SAVE focused', os.path.exists(p3), p3)
    check('no page errors (activation / retry)', not errs, errs[:3])
    await ctx.close()

async def v043(b):
    ctx, pg, errs = await new_page(b)
    out = {}
    for name, setup in [('folder1', "() => { freshFolderStart(1, null); }"), ('folder0', "() => { placePlayerAtSpawn(); resetWorld(0); beginRun(); }"), ('endless', "() => { gameMode = 'endless'; placePlayerAtSpawn(); resetWorld(0); generateWorld(); }")]:
        await pg.evaluate(SEED, 31337)
        await pg.evaluate("() => { " + CLEAN + " }"); await pg.evaluate(setup); await pg.evaluate("() => { " + CLEAN + " player.x = 3000; camera.x = 2712; score = 0; die('pit'); }")
        await pg.evaluate(STEP_DEATH)
        out[name] = await pg.evaluate(GO)
        out[name]['ck'] = await pg.evaluate("[checkpoints.length, checkpoints.some(k => k.active), ckptLast]")
        await pg.evaluate("() => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); }")
        out[name]['afterEnter'] = await pg.evaluate("[gameOverChoicesOpen, folderIdx, player.x === SPAWN_X]")
    f1, f0, en = out['folder1'], out['folder0'], out['endless']
    check('death before any save point (folder 2): no new option; Restart / Change Maid / Retry folder exactly as v0.4.3 (Restart focused, compact 3-button style)', f1['list'] == ['restart', 'maid', 'retry'] and f1['vis'] == ['restart', 'maid', 'retry'] and f1['idx'] == 0 and f1['focus'] == ['restart'] and f1['font'] == '14px' and f1['gap'] == '14px', f1)
    check('death before any save point (Desktop, Endless): Restart / Change Maid only, Restart focused, 18px buttons as v0.4.3', f0['vis'] == ['restart', 'maid'] and en['vis'] == ['restart', 'maid'] and f0['focus'] == ['restart'] and en['focus'] == ['restart'] and f0['font'] == '18px' and en['font'] == '18px', [f0, en])
    check('Enter there still restarts (v0.4.3)', all(out[n]['afterEnter'][0] is False and out[n]['afterEnter'][2] for n in out), {n: out[n]['afterEnter'] for n in out})
    # Endless save point: activate, die, retry, + shot
    await pg.evaluate(SEED, 555)
    await pg.evaluate(ENDLESS, 300)
    r = await pg.evaluate("() => { const c = checkpoints[0]; player.x = c.x - 260; player.y = world.groundY - player.height; camera.x = Math.max(0, player.x - 288); scorePopups.length = 0; draw(); return [checkpoints.length, c.x, c.target]; }")
    p5 = await shot(pg, 'endless_save_point.png')
    r2 = await pg.evaluate("() => { const c = checkpoints[0]; ringCount = 21; score = 777; player.x = c.x - 10; updateCheckpoints(); ringCount = 2; score = 0; player.x = c.x + 700; player.invulnTimer = 0; shieldActive = 0; die('pit'); for (let i = 0; i < 400 && !gameOverChoicesOpen; i++) update();"
                           " const l = goChoiceList(); gameOverConfirm(); return { l, rc: ringCount, sc: score, right: player.x + player.width, want: c.x - 60, inv: player.invulnTimer, mode: gameMode }; }")
    check('Endless: save points work the same (RETRY FROM SAVE first, snapshot back but score 0 and bits 0 (v0.4.6 Pass 2 death penalty), 40 before, 90 invuln)', r[0] >= 1 and r2['l'] == ['save', 'restart', 'maid'] and r2['rc'] == 0 and r2['sc'] == 0 and abs(r2['right'] - r2['want']) < 1e-6 and r2['inv'] == 90 and r2['mode'] == 'endless', [r, r2])
    await pg.evaluate("() => { fadeState.active = false; fadeState.alpha = 0; scorePopups.length = 0; player.invulnTimer = 80; draw(); }")
    p4 = await shot(pg, 'respawn_at_save_point.png')
    check('screenshots: Endless save point; respawn at a save point (Endless, after RETRY FROM SAVE)', os.path.exists(p5) and os.path.exists(p4), [p5, p4])
    check('no page errors (v0.4.3 death screen / Endless)', not errs, errs[:3])
    await ctx.close()

# ------------------------------------------------------------------ AMENDMENT (Master 2026-12-17 06:20): retries reset the score; a retried run can't enter the high-score table
LBSTATE = "() => ({ retries: runRetries, score, entry: document.getElementById('scoreEntrySection').style.display, note: document.getElementById('retriedNote').style.display, noteText: document.getElementById('retriedNote').textContent, rows: Leaderboard.all().length, ids: Leaderboard.all().map(r => r.score) })"
CLOSE = "closeGameOverChoices(); document.getElementById('scoreOverlay').style.display = 'none'; document.getElementById('scoreEntrySection').style.display = 'none'; gamePaused = false; deathState.active = false; "
DIEGO = "player.invulnTimer = 0; die('pit'); for (let i = 0; i < 400 && !gameOverChoicesOpen && document.getElementById('scoreEntrySection').style.display !== 'block'; i++) update();"
async def amendment(b):
    ctx, pg, errs = await new_page(b)
    await pg.evaluate(SEED, 777)
    await pg.evaluate(FOLDER, 1)
    r = await pg.evaluate("() => { const c = checkpoints[0]; score = 5000; player.x = c.x - 10; updateCheckpoints(); score = 6000; " + DIEGO + " const rows0 = Leaderboard.all().length; gameOverConfirm(); return { rows0, after: score, snapScore: c.snap.score, retries: runRetries }; }")
    check('amendment: RETRY FROM SAVE sets the score to 0 (snapshot had %s)' % r['snapScore'], r['snapScore'] == 5000 and r['after'] == 0 and r['retries'] == 1, r)
    await pg.evaluate("() => { fadeState.active = false; score = 7000; " + DIEGO + " }")
    st = await pg.evaluate(LBSTATE)
    check('amendment: game over of a run retried from a save: no leaderboard insert (only the clean death before the retry is in the table)', st['rows'] == r['rows0'] and st['ids'] == [6000], [r, st])
    check('amendment: "Retried run, no high score" shown on the game-over screen', st['note'] == 'block' and st['noteText'] == 'Retried run, no high score', st)
    await pg.evaluate("() => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'f', bubbles: true })); }")
    r = await pg.evaluate("() => [score, runRetries, folderIdx]")
    check('amendment: Retry folder sets the score to 0', r[0] == 0 and r[1] == 2, r)
    await pg.evaluate("() => { fadeState.active = false; score = 8000; " + DIEGO + " }")
    st = await pg.evaluate(LBSTATE)
    check('amendment: game over after Retry folder: still no insert, note shown', st['rows'] == 1 and st['note'] == 'block', st)
    await pg.evaluate("() => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'r', bubbles: true })); }")
    await pg.evaluate("() => { fadeState.active = false; score = 9000; " + DIEGO + " }")
    st = await pg.evaluate(LBSTATE)
    check('amendment: after Restart (fresh run, runRetries 0) the clean run enters the table and no note is shown', st['retries'] == 0 and st['rows'] == 1 and st['ids'] == [9000] and st['note'] == 'none', st)
    await ctx.close()
    ctx = await b.new_context(viewport={'width': 960, 'height': 540}); pg = await ctx.new_page(); errs2 = []
    pg.on('pageerror', lambda e: errs2.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid','mara'); localStorage.setItem('maidrunMode','folders');")
    await pg.goto('http://127.0.0.1:%d/' % PORT); await pg.wait_for_timeout(400)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    await pg.evaluate("() => { localStorage.removeItem('maidrunPlayer'); }")
    await pg.evaluate(FOLDER, 1)
    await pg.evaluate("() => { score = 3000; " + DIEGO + " }")
    clean = await pg.evaluate(LBSTATE)
    check('amendment: a clean run without a stored name still gets the name prompt (no note)', clean['entry'] == 'block' and clean['note'] != 'block', clean)
    await pg.evaluate("() => { " + CLOSE + " }")
    await pg.evaluate(FOLDER, 1)
    await pg.evaluate("() => { const c = checkpoints[1]; score = 3000; player.x = c.x - 10; updateCheckpoints(); " + DIEGO + " submitScore(); " + " gameOverConfirm(); fadeState.active = false; score = 4000; " + DIEGO + " }")
    rt = await pg.evaluate(LBSTATE)
    check('amendment: a retried run without a stored name skips the name prompt and shows "Retried run, no high score"; nothing inserted', rt['entry'] != 'block' and rt['note'] == 'block' and rt['rows'] == 1 and rt['ids'] == [3000] and rt['retries'] == 1, rt)
    await pg.evaluate("() => { " + CLOSE + " }")
    await pg.evaluate(FOLDER, 4)
    r = await pg.evaluate("() => { const c = checkpoints[0]; player.x = c.x - 10; updateCheckpoints(); " + DIEGO + " gameOverConfirm(); fadeState.active = false;"
                          " score = 20000; runVictory = true; folderClear(); const row = document.getElementById('foStats').innerText; continueFromFolderOverlay();"
                          " return [row.includes('Folder retries'), document.getElementById('retriedNote').style.display, Leaderboard.all().length, document.getElementById('scoreEntrySection').style.display, runRetries]; }")
    check('amendment: victory of a retried run: folder overlay keeps its "Folder retries" row, no insert, no name prompt, note shown', r[:4] == [True, 'block', 1, 'none'] and r[4] >= 1, r)
    check('no page errors (amendment)', not errs and not errs2, (errs + errs2)[:3])
    await ctx.close()

async def main():
    srv = serve(); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)
            for t in (placement, files_kept, look, act_retry, v043, amendment):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran without an exception', False, repr(e))
            await b.close()
    finally:
        srv.terminate()
    n_ok = sum(1 for r in RES if r[1]); print('TOTAL %d passed, %d failed' % (n_ok, len(RES) - n_ok))
    sys.exit(0 if n_ok == len(RES) else 1)
asyncio.run(main())
