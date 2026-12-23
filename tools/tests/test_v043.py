# Tests for MAIDRUN 0.4.3 item 1 (2026-12-16). Spec: /workspace/sonic/design/v043/SPEC-043-maid-abilities.md (DESIGN.md N8, "0.4.3 release scope")
#   PERKS   the 14 always-on character perks (MAIDS[i].perk + perk() helper); each applies to its character only, everyone else keeps v0.4.2
#   WIPE    Mara-Jade's kneel-and-wipe (cleaning test bed) still plays: 84 frames held, 16-cell strip, control back afterwards
#   SELECT  perk line on the select screen: mouse hover over a card, else the selected (keyboard / touch highlighted) card; 7x2, 14 cards
#   VERSION title-screen version from package.json via tools/build/write_version.js -> game/version.js; Dockerfile, npm scripts, CI wired
# usage: test_v043.py [port]      MAIDRUN_BUILD (default: this checkout's game/), MAIDRUN_V043_SHOTS (screenshots, default work/v043-shots)
import asyncio, json, os, shutil, subprocess, sys, tempfile
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8963
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.join(ROOT, 'game'))
SHOTS = os.environ.get('MAIDRUN_V043_SHOTS', os.path.join(ROOT, 'work', 'v043-shots'))
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

IDS = ['mara', 'kira', 'lyra', 'sera', 'iris', 'hera', 'aria', 'vess', 'suki', 'lexi', 'taka', 'kurumi', 'red', 'gray']
PERKS = {   # official N8 table (proposed values final) + section 4 hover lines
    'aria': ('corruptSkip', 16, 'Missed bugs add 20% less corruption'),
    'hera': ('shotCost', 12, 'Lightning bolts cost 12 bits, not 15'),   # v0.4.5 bolts: 12, was 8
    'mara': ('wifiRange', 180, 'WI-FI pulls bits in from further away'),
    'sera': ('aimErrMax', 80, 'Long-range bolts are more accurate'),
    'iris': ('runSpeed', 10.3, 'Runs a little faster'),
    'lyra': ('repairFrames', 69, 'Corrupted files repair a little faster'),
    'kira': ('burstCatch', 22, 'Virus bits home in from further away'),
    'vess': ('pingFrames', 720, 'PING double jump lasts 2 seconds longer'),
    'suki': ('camFrac', 0.26, 'Sees a little further ahead'),
    'lexi': ('milestoneBonus', 2, 'Bit milestones give 2 bonus bits'),
    'taka': ('corruptKill', 11, 'Kills clean a little more corruption'),
    'kurumi': ('graceFrames', 90, 'Safer 0.5 s longer after FIREWALL breaks'),
    'red': ('folderBonus', 5, 'Starts each folder with 5 bonus bits'),
    'gray': ('corruptSkip', 18, 'Missed bugs add 10% less corruption'),
}

def serve(build, port):
    return subprocess.Popen(['python3', '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
# stage(i): character i, a flat empty track, nothing around her
STAGE = "(i) => { selectedMaid = i; " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; homingRings.length=0; fxParticles.length=0; fxBursts.length=0; cfiles.length=0; cfileRewards.length=0; fclusters.length=0; platforms.length=0; burstBits.length=0; endWipe(); pingRings.length=0; scorePopups.length=0; castState.timer=0; castState.fired=false; ringDenyTimer=0; attackState.active=false; attackState.timer=0; attackState.cooldown=0; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=3000; player.y=world.groundY-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1; player.invulnTimer=0; player.hurtTimer=0; camera.x=player.x-288; ringCount=0; bitsTotal=0; bitEra=0; milestoneLog=[]; corruption=0; corruptDrain=0; shieldActive=0; magnetTimer=0; speedBoostTimer=0; pingTimer=0; pingJumpUsed=false; usbCount=0; usbFound=false; portChoice=null; }"

async def new_page(b, mode='folders', maid='mara', touch=False, start=True):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720}, has_touch=touch, is_mobile=False)
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto('http://127.0.0.1:%d/' % PORT); await pg.wait_for_timeout(400)
    if start:
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    return ctx, pg, errs

def ok_only(rows, want):   # rows: {id: value}; want(id) -> expected
    bad = {k: v for k, v in rows.items() if v != want(k)}
    return not bad, bad

# ------------------------------------------------------------------ PERKS
async def perks(b):
    ctx, pg, errs = await new_page(b)
    m = await pg.evaluate("() => MAIDS.map(x => ({ id: x.id, name: x.name, role: x.role, perk: x.perk, perkText: x.perkText }))")
    check('14 characters, same order and ids as v0.4.2 (old saves keep their index)', [x['id'] for x in m] == IDS, [x['id'] for x in m])
    bad = [x['id'] for x in m if not x['perk'] or [x['perk']['k'], x['perk']['v'], x['perkText']] != list(PERKS[x['id']])]
    check('every MAIDS entry has the official N8 perk {k, v} and the section-4 perkText', not bad, bad)
    check('Akai and Tetsu stay "Butler"; names Nigel / Tetsu (v0.4.5: Akai renamed Nigel; never "Gray")', [m[12]['name'], m[12]['role'], m[13]['name'], m[13]['role']] == ['Nigel', 'Butler', 'Tetsu', 'Butler'])
    r = await pg.evaluate("() => { const out = {}; const ks = ['corruptSkip','shotCost','wifiRange','aimErrMax','runSpeed','repairFrames','burstCatch','pingFrames','camFrac','milestoneBonus','corruptKill','graceFrames','folderBonus'];"
                          " for (let i = 0; i < MAIDS.length; i++) { selectedMaid = i; out[MAIDS[i].id] = ks.filter(k => perk(k, -12345) !== -12345); } return out; }")
    check('perk(k, dflt) returns the default for every key except the character\'s own one', all(r[i] == [PERKS[i][0]] for i in IDS), r)
    k = await pg.evaluate("() => [CORRUPT_SKIP, SHOT_COST, AIM_ERR_MAX, RUN_SPEED, CFILE_REPAIR_FRAMES, BURST_CATCH, PING_FRAMES, CORRUPT_KILL, GRACE_FRAMES, BIT_MILESTONES]")
    check('the base constants: CORRUPT_SKIP 20, SHOT_COST 15 and AIM_ERR_MAX 110 (v0.4.5 bolts; were 10, 80), 10, 84, 18, 600, 10, 60, milestones', k == [20, 15, 110, 10, 84, 18, 600, 10, 60, [8, 16, 32, 64, 128, 256, 512, 1024]], k)

    async def each(js):
        out = {}
        for i, mid in enumerate(IDS):
            await pg.evaluate(STAGE, i)
            out[mid] = await pg.evaluate(js)
        return out

    # Aria / Tetsu: a virus left behind alive
    r = await each("() => { const c0 = corruption; patrollers.push({ x: camera.x - 200, y: world.groundY - 40, width: 40, height: 40, minX: camera.x - 300, maxX: camera.x - 100, dir: 1, speed: 0, skipped: false });"
                   " updateRunExtras(); return [Math.round(corruption - c0), scorePopups.map(p => p.text).filter(t => t.includes('CORRUPTION'))[0]]; }")
    ok, bad = ok_only(r, lambda i: [16, '+16% CORRUPTION'] if i == 'aria' else [18, '+18% CORRUPTION'] if i == 'gray' else [20, '+20% CORRUPTION'])
    check('Aria: a missed bug adds 16% (popup +16%); Tetsu 18%; every other character 20%', ok, bad or r['aria'])
    # Hera: shot cost 8, NEED 8 BITS
    r = await each("() => { ringCount = 7; fireHomingRing(); const deny = [ringCount, castState.timer > 0, (scorePopups.find(p => p.text.startsWith('NEED')) || {}).text];"
                   " scorePopups.length = 0; ringDenyTimer = 0; castState.timer = 0; ringCount = 13; fireHomingRing(); const at9 = [ringCount, castState.timer > 0, (scorePopups.find(p => p.text.startsWith('NEED')) || {}).text || ''];"
                   " castState.timer = 0; homingRings.length = 0; scorePopups.length = 0; ringDenyTimer = 0; ringCount = 25; fireHomingRing(); return [deny, at9, ringCount]; }")
    ok, bad = ok_only(r, lambda i: [[7, False, 'NEED 12 BITS'], [1, True, ''], 13] if i == 'hera' else [[7, False, 'NEED 15 BITS'], [13, False, 'NEED 15 BITS'], 10])
    check('Hera: a bolt costs 12 bits and below 12 she sees "NEED 12 BITS"; everyone else 15 / "NEED 15 BITS" (v0.4.5)', ok, bad or r['hera'])
    # Mara-Jade: WI-FI range 180 (track bits only)
    r = await each("() => { magnetTimer = 600; const cx = player.x + player.width / 2, cy = player.y + player.height / 2;"
                   " const mk = (d) => ({ x: cx + d, y: cy, size: RING_SIZE, collected: false, bobOff: 0, glintOff: 0 }); const a = mk(170), c = mk(-195); rings.push(a, c);"
                   " update(); return [a.x < cx + 170, c.x === cx - 195]; }")
    ok, bad = ok_only(r, lambda i: [True, True] if i == 'mara' else [False, True])
    check('Mara-Jade: WI-FI pulls a track bit at 170 units (range 180); others leave it (range 150); 195 is out of range for everyone', ok, bad or r['mara'])
    # Sera: aim offset
    r = await each("() => [aimSpread(AIM_FAR, 1).off, aimSpread(AIM_FAR, 0).off, aimSpread(AIM_SURE, 1).off]")
    ok, bad = ok_only(r, lambda i: [80, -80, 0] if i == 'sera' else [110, -110, 0])
    check('Sera: maximum aim offset 80 at long range (others 110); point-blank still 0 (v0.4.5)', ok, bad or r['sera'])
    # Iris: top speed
    r = await each("() => { let mx = 0; for (let k = 0; k < 90; k++) { keys.right = true; update(); mx = Math.max(mx, player.velX); } keys.right = false; let mn = 0; player.velX = 0; for (let k = 0; k < 90; k++) { keys.left = true; update(); mn = Math.min(mn, player.velX); } keys.left = false; return [Math.round(mx * 100) / 100, Math.round(mn * 100) / 100]; }")
    ok, bad = ok_only(r, lambda i: [10.3, -10.3] if i == 'iris' else [10, -10])
    check('Iris: top speed 10.3 both ways (others 10)', ok, bad or r['iris'])
    # Lyra: repair frames (file already in repair, so nobody kneels)
    r = await each("() => { const f = addCfile(player.x + 2000); f.st = 'repair'; f.t = 0; let n = 0; while (f.st === 'repair' && n < 200) { updateCorruptedFiles(); n++; } return n; }")
    ok, bad = ok_only(r, lambda i: 69 if i == 'lyra' else 84)
    check('Lyra: a corrupted file repairs in 69 frames; all others, Mara-Jade included, 84', ok, bad or r['lyra'])
    # Kira: burst catch 22 (a bit 25 away moves 17% in, to 20.75)
    r = await each("() => { const tx = player.x + player.width / 2, ty = player.y + player.height / 2; burstBits.push({ x: tx + 25, y: ty, vx: 0, vy: 0, age: BURST_SCATTER + 1, ph: 0 }); const r0 = ringCount; updateBurstBits(); return [burstBits.length, ringCount - r0]; }")
    ok, bad = ok_only(r, lambda i: [0, 1] if i == 'kira' else [1, 0])
    check('Kira: a virus bit 20.75 units away is caught (catch range 22); others still chase it (18)', ok, bad or r['kira'])
    # Vess: PING frames
    r = await each("() => { if (typeof cacheState !== 'undefined') cacheState = 'none'; collectPowerup({ type: 'ping', x: player.x, y: player.y }); const a = pingTimer; magnetTimer = WIFI_FRAMES; speedBoostTimer = OVERCLOCK_FRAMES; shieldActive = 1; if (typeof cacheState !== 'undefined') cacheState = 'empty'; pingTimer = perk('pingFrames', PING_FRAMES) * 0.55; const top = portPowerupChoice(); return [a, top]; }")
    ok, bad = ok_only(r, lambda i: [720, 'ping'] if i == 'vess' else [600, 'ping'])
    check('Vess: PING double jump lasts 720 frames (12 s); others 600; the USB-port top-up compares PING against her own 720', ok, bad or r['vess'])
    r = await pg.evaluate("""() => { const o = drawSprite, out = []; drawSprite = function (c, k, r) { if (k === 'pingHud') out.push(r[0] / 128); return o.apply(this, arguments); };
        const cells = []; for (const id of ['vess', 'mara']) { selectedMaid = MAIDS.findIndex(m => m.id === id); for (const t of (id === 'vess' ? [720, 600, 360] : [600, 360])) { out.length = 0; pingTimer = t; draw(); cells.push(out[0]); } } drawSprite = o; pingTimer = 0; return cells; }""")
    check('Vess: the PING HUD icon drains against 720 (720 full, 600 cell 1, 360 half = cell 4); others against 600', r == [0, 1, 4, 0, 3], r)
    # Suki: camera framing
    r = await each("() => { player.x = 6000; camera.x = 0; update(); return Math.round((player.x - camera.x) * 10) / 10; }")
    ok, bad = ok_only(r, lambda i: 249.6 if i == 'suki' else 288)
    check('Suki: camera keeps her left edge 249.6 from the view\'s left (38.4 more ahead); others 288', ok, bad or r['suki'])
    r = await pg.evaluate("() => { selectedMaid = MAIDS.findIndex(m => m.id === 'suki'); player.x = 120; camera.x = 0; update(); const a = camera.x; return [a, String(folderGoalX).includes('0.30')]; }")
    check('Suki: at the folder start the camera is still clamped to 0; the arena lock / goal keep 30%', r == [0, True], r)
    # Lexi: milestone bonus
    r = await each("() => { ringCount = 8; bitsTotal = 8; checkBitMilestone(); const a = [ringCount, bitEra, bitsTotal]; checkBitMilestone(); const b2 = [ringCount, bitEra]; ringCount = 16; checkBitMilestone(); return [a, b2, [ringCount, bitEra], (scorePopups.find(p => p.text.includes('BONUS')) || {}).text || '']; }")
    ok, bad = ok_only(r, lambda i: [[10, 1, 8], [10, 1], [18, 2], '+2 BONUS'] if i == 'lexi' else [[8, 1, 8], [8, 1], [16, 2], ''])
    check('Lexi: reaching 8 bits gives +2 (wallet 10, bitsTotal unchanged), no double bonus, again +2 at 16; others no bonus', ok, bad or r['lexi'])
    r = await pg.evaluate("() => { selectedMaid = MAIDS.findIndex(m => m.id === 'lexi'); bitEra = 0; ringCount = 40; checkBitMilestone(); return [ringCount, bitEra]; }")
    check('Lexi: two milestones in one go (8 and 16, then 32) give +2 each and no bonus for a milestone reached by a bonus', r == [46, 3], r)
    # Taka: kill cleans 11
    r = await each("() => { corruption = 50; const e = { x: player.x + 100, y: world.groundY - 40, width: 40, height: 40, dir: 1 }; killEnemy('patroller', e); return [corruption, (scorePopups.find(p => p.text.includes('CORRUPTION')) || {}).text]; }")
    ok, bad = ok_only(r, lambda i: [39, '-11% CORRUPTION'] if i == 'taka' else [40, '-10% CORRUPTION'])
    check('Taka: squashing a virus removes 11% corruption (others 10%)', ok, bad or r['taka'])
    # Kurumi: grace
    r = await each("() => { shieldActive = 1; breakFirewall(); return [player.invulnTimer, shieldActive]; }")
    ok, bad = ok_only(r, lambda i: [90, 0] if i == 'kurumi' else [60, 0])
    check('Kurumi: grace after her FIREWALL breaks lasts 90 frames (others 60)', ok, bad or r['kurumi'])
    # Akai: folder bonus
    AK = """() => { const o = {}; placePlayerAtSpawn(); resetWorld(0); beginRun(); o.start = [ringCount, bitsTotal, folderEntry.ringCount];
      ringCount = 12; retryFolder(); o.retry = [folderIdx, ringCount, bitsTotal];
      ringCount = 20; bitsTotal = 30; nextFolder(); o.next = [folderIdx, ringCount, bitsTotal];
      ringCount = 3; retryFolder(); retryFolder(); o.retry2 = [folderIdx, ringCount, bitsTotal];
      gameMode = 'endless'; respawn(); o.endless = [ringCount, bitsTotal]; gameMode = 'folders'; return o; }"""
    r = await each(AK)
    ok, bad = ok_only(r, lambda i: {'start': [5, 0, 5], 'retry': [0, 5, 0], 'next': [1, 25, 30], 'retry2': [1, 25, 30], 'endless': [5, 0]} if i == 'red' else
                      {'start': [0, 0, 0], 'retry': [0, 0, 0], 'next': [1, 20, 30], 'retry2': [1, 20, 30], 'endless': [0, 0]})
    check('Akai: wallet 5 at the Desktop start, +5 on each next folder, Retry restores the entry value without +5 again, bitsTotal unchanged, Endless +5 once', ok, bad or r['red'])
    src = open(os.path.join(BUILD, 'index.html'), encoding='utf-8').read()
    import re
    body = src[src.index('function perk('):]
    body = body[:body.index('}') + 1]
    check('perks never call Math.random (perk() is a plain lookup)', 'random' not in body, body)
    check('no page errors (perks)', not errs, errs[:3]); await ctx.close()

# ------------------------------------------------------------------ Mara-Jade wipe (cleaning test bed)
async def wipe(b):
    ctx, pg, errs = await new_page(b, maid='mara')
    r = await pg.evaluate("(st) => { (eval(st))(0); const f = addCfile(player.x + 60); let started = -1, held = 0, mid = null, n = 0; keys.right = true;"
                          " for (; n < 300; n++) { update(); if (wipe && started < 0) { started = n; keys.right = false; } if (wipe) { held++; if (held === 42) mid = [wipeCell(), player.velX]; } if (started >= 0 && !wipe) break; }"
                          " return { started: started >= 0, held, mid, clean: f.st, wipeNow: !!wipe, n }; }", STAGE)
    check('Mara-Jade: touching a corrupted file starts the kneel-and-wipe, holds her the full 84 frames, file clean, control returns', r['started'] and r['held'] == 84 and r['clean'] == 'clean' and not r['wipeNow'] and r['mid'] and r['mid'][1] == 0, r)
    r = await pg.evaluate("() => [WIPE_N, typeof maidWipes === 'function' && maidWipes()]")
    check('Mara-Jade: the wipe strip is still 16 cells and she wipes', r == [16, True], r)
    # mid-wipe screenshot
    await pg.evaluate("(st) => { (eval(st))(0); const f = addCfile(player.x + 60); keys.right = true; for (let n = 0; n < 200 && !(wipe && wipe.f.t >= 40); n++) { update(); if (wipe) keys.right = false; } draw(); }", STAGE)
    os.makedirs(SHOTS, exist_ok=True); await pg.screenshot(path=os.path.join(SHOTS, 'mara_midwipe.png'))
    r = await pg.evaluate("() => [!!wipe, wipe && wipe.f.t, wipe && wipeCell()]")
    check('Mara-Jade: mid-wipe screenshot taken while the wipe runs (cell ~7 of 16)', r[0] and 40 <= r[1] <= 44, r)
    r = await pg.evaluate("(st) => { (eval(st))(MAIDS.findIndex(m => m.id === 'lyra')); const f = addCfile(player.x + 60); let w = false; keys.right = true; for (let n = 0; n < 120; n++) { update(); if (wipe) w = true; } keys.right = false; return [w, f.st]; }", STAGE)
    check('Lyra (repair perk) now kneels and wipes too (v0.4.5: all 14 characters) and the file repairs', r == [True, 'clean'], r)
    check('no page errors (wipe)', not errs, errs[:3]); await ctx.close()

# ------------------------------------------------------------------ select screen
SPYTEXT = """() => { if (!window.__ft) { window.__ft = []; const o = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function (t, x, y) { if (window.__ftOn) window.__ft.push({ t: String(t), x, y, col: String(this.fillStyle), font: this.font }); return o.apply(this, arguments); }; } }"""
FRAME = "() => { window.__ft = []; window.__ftOn = true; draw(); window.__ftOn = false; return window.__ft; }"

async def to_select(pg):
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(100)
    await pg.evaluate(SPYTEXT)

def perk_line(frame):
    texts = [f for f in frame if 355 <= f['y'] <= 370]
    return texts

async def select(b):
    ctx, pg, errs = await new_page(b, maid='mara', start=False)
    await to_select(pg)
    st = await pg.evaluate("[gameState, MAIDS.length, SEL_COLS]")
    check('select screen: 14 cards on a 7x2 grid', st == ['select', 14, 7], st)
    themes = await pg.evaluate("MAIDS.map(m => m.theme)")
    fr = await pg.evaluate(FRAME)
    check('select screen title is still "CHOOSE YOUR MAID"', any(f['t'] == 'CHOOSE YOUR MAID' for f in fr))
    pl = perk_line(fr)
    check('no hover: the selected card\'s perk line (Mara-Jade) shows at y 363, 12 px monospace, in her theme colour', len(pl) == 1 and pl[0]['t'] == PERKS['mara'][2] and pl[0]['font'].startswith('12px') and pl[0]['col'].lower() == themes[0].lower(), pl)
    ys = sorted(set(round(f['y']) for f in fr if f['y'] > 330))
    check('lines under the grid: NAME - ROLE 348, perk 363, controls 378, in-game keys 392 (no overlap, all inside 400)', ys == [348, 363, 378, 392], ys)
    widths = await pg.evaluate("() => { ctx.font = '12px monospace'; return MAIDS.map(m => ctx.measureText(m.perkText).width); }")
    check('every perk line fits on one line (< 760 menu units)', max(widths) < 760, [round(w) for w in widths])
    # hover every card
    bad = []
    for i in range(14):
        c = await pg.evaluate("(i) => { const r = selCardRect(i); return menuToClient(r.x + r.w / 2, r.y + r.h / 2); }", i)
        await pg.mouse.move(c['x'], c['y']); await pg.wait_for_timeout(30)
        fr = await pg.evaluate(FRAME); pl = perk_line(fr)
        sel = await pg.evaluate("[selectedMaid, selHover]")
        if not (len(pl) == 1 and pl[0]['t'] == PERKS[IDS[i]][2] and pl[0]['col'].lower() == themes[i].lower() and sel == [0, i]): bad.append([i, pl, sel])
        if IDS[i] in ('kira', 'gray'):
            os.makedirs(SHOTS, exist_ok=True); await pg.screenshot(path=os.path.join(SHOTS, 'select_hover_%s.png' % ('tetsu' if IDS[i] == 'gray' else IDS[i])))
    check('mouse hover over each of the 14 cards shows that card\'s perk line in its theme colour; selection unchanged', not bad, bad[:3])
    # off the cards (but on the canvas): back to the selected line
    c = await pg.evaluate("() => menuToClient(400, 335)")
    await pg.mouse.move(c['x'], c['y']); await pg.wait_for_timeout(30)
    pl = perk_line(await pg.evaluate(FRAME))
    check('mouse between / below the cards: the selected card\'s line again', len(pl) == 1 and pl[0]['t'] == PERKS['mara'][2], pl)
    # keyboard
    await pg.mouse.move(2, 2); await pg.wait_for_timeout(30)
    await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowDown'); await pg.wait_for_timeout(50)
    sel = await pg.evaluate("selectedMaid")
    pl = perk_line(await pg.evaluate(FRAME))
    check('keyboard: Right + Down selects card 8 (Suki) and her line shows', sel == 8 and len(pl) == 1 and pl[0]['t'] == PERKS['suki'][2] and pl[0]['col'].lower() == themes[8].lower(), [sel, pl])
    await pg.screenshot(path=os.path.join(SHOTS, 'select_highlight_keyboard.png'))
    # mouse leaves the canvas entirely
    await pg.evaluate("canvas.dispatchEvent(new MouseEvent('mouseleave'))")
    check('mouse leaving the canvas clears the hover', await pg.evaluate("selHover") == -1)
    # click on a card selects it (first click), line follows
    c = await pg.evaluate("() => { const r = selCardRect(13); return menuToClient(r.x + r.w / 2, r.y + r.h / 2); }")
    await pg.mouse.click(c['x'], c['y']); await pg.wait_for_timeout(50)
    st = await pg.evaluate("[gameState, selectedMaid]")
    check('a first click on Tetsu selects him (does not start)', st == ['select', 13], st)
    check('no page errors (select, mouse/keyboard)', not errs, errs[:3]); await ctx.close()
    # touch
    ctx, pg, errs = await new_page(b, maid='mara', touch=True, start=False)
    await to_select(pg)
    c = await pg.evaluate("() => { const r = selCardRect(10); return menuToClient(r.x + r.w / 2, r.y + r.h / 2); }")
    await pg.touchscreen.tap(c['x'], c['y']); await pg.wait_for_timeout(80)
    st = await pg.evaluate("[gameState, selectedMaid, selHover]")
    pl = perk_line(await pg.evaluate(FRAME))
    check('touch: a tap on Taka selects her (no start) and the highlighted card\'s line shows', st[0] == 'select' and st[1] == 10 and len(pl) == 1 and pl[0]['t'] == PERKS['taka'][2], [st, pl])
    await pg.screenshot(path=os.path.join(SHOTS, 'select_touch_taka.png'))
    await pg.touchscreen.tap(c['x'], c['y']); await pg.wait_for_timeout(80)
    st = await pg.evaluate("[gameState, curMaid().id]")
    check('touch: a second tap starts the game as Taka (unchanged)', st == ['playing', 'taka'], st)
    check('no page errors (select, touch)', not errs, errs[:3]); await ctx.close()

# ------------------------------------------------------------------ version
def pkg_version(root):
    return json.load(open(os.path.join(root, 'package.json')))['version']

async def title_version(b, port, shot=None):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto('http://127.0.0.1:%d/' % port); await pg.wait_for_timeout(500)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(100)
    await pg.evaluate(SPYTEXT)
    fr = await pg.evaluate(FRAME)
    st = await pg.evaluate("[gameState, window.MAIDRUN_VERSION === undefined ? null : window.MAIDRUN_VERSION]")
    if shot: await pg.screenshot(path=shot)
    v = [f for f in fr if f['t'].startswith('v') and f['t'][1:2].isdigit()]
    await ctx.close()
    return st, v, errs

async def title_version_rect(b, port):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720}); pg = await ctx.new_page()
    await pg.goto('http://127.0.0.1:%d/' % port); await pg.wait_for_timeout(500)
    r = await pg.evaluate("({ v: titleVersionRect(), m: muteBtnMenuRect() })")
    await ctx.close()
    return r

async def version(b):
    root_v = pkg_version(ROOT)
    js = open(os.path.join(BUILD, 'version.js'), encoding='utf-8').read()
    check('game/version.js holds package.json\'s version (%s); they never drift' % root_v, 'window.MAIDRUN_VERSION = %s;' % json.dumps(root_v) in js, js)
    rc = subprocess.run(['node', os.path.join(ROOT, 'tools', 'build', 'write_version.js'), '--check'], capture_output=True, text=True)
    check('write_version.js --check agrees', rc.returncode == 0, rc.stdout + rc.stderr)
    src = open(os.path.join(BUILD, 'index.html'), encoding='utf-8').read()
    check('index.html loads version.js before the main script', src.index('<script src="version.js"></' + 'script>') < src.index('<script>'))
    check('the version string is never typed in index.html (no quoted "%s")' % root_v, ("'" + root_v + "'" not in src and '"' + root_v + '"' not in src), root_v)
    pj = json.load(open(os.path.join(ROOT, 'package.json')))
    sc = pj['scripts']
    check('npm prestart / predist (+ predist:win, predist:linux, presmoke) run write_version.js', all('write_version.js' in sc.get(k, '') for k in ('prestart', 'predist', 'predist:win', 'predist:linux', 'presmoke')), sc)
    check('electron-builder packages game/** (version.js included)', 'game/**' in pj['build']['files'], pj['build']['files'])
    df = open(os.path.join(ROOT, 'docker', 'Dockerfile')).read()
    check('Dockerfile copies version.js next to index.html', 'COPY game/version.js /usr/share/nginx/html/version.js' in df, df)
    wf = open(os.path.join(ROOT, '.github', 'workflows', 'build.yml')).read()
    check('CI writes version.js before electron-builder', 0 <= wf.find('write_version.js') < wf.find('electron-builder'), '')
    ls = subprocess.run(['git', '-C', ROOT, 'ls-files', '--error-unmatch', 'game/version.js'], capture_output=True)
    check('game/version.js is committed (opening index.html directly shows the version)', ls.returncode == 0, ls.stderr.decode()[:200])
    os.makedirs(SHOTS, exist_ok=True)
    st, v, errs = await title_version(b, PORT, os.path.join(SHOTS, 'title_version.png'))
    # v0.4.4: the version moved from the bottom-right corner (x 792, y 392), where the sound button hid it, to just above the sound button,
    # right-aligned with it; that spot depends on the window size, so check it against titleVersionRect() and that it clears the button.
    vr = await title_version_rect(b, PORT)
    ok_pos = len(v) == 1 and abs(v[0]['x'] - (vr['v']['x'] + vr['v']['w'])) < 0.01 and abs(v[0]['y'] - (vr['v']['y'] + vr['v']['h'] - 2)) < 0.01 \
        and vr['v']['y'] + vr['v']['h'] <= vr['m']['y']
    check('title screen shows "v%s" just above the sound button, right-aligned with it (v0.4.4; was bottom-right x 792, y 392), 11 px monospace, #556677' % root_v, st[0] == 'title' and len(v) == 1 and v[0]['t'] == 'v' + root_v and ok_pos and v[0]['font'].startswith('11px') and v[0]['col'].lower() == '#556677', [st, v, vr])
    check('no page errors (title)', not errs, errs[:3])
    # a temp copy: bump package.json, rerun the script -> the title changes; remove version.js -> no version, no error
    tmp = tempfile.mkdtemp(prefix='v043ver-')
    try:
        os.makedirs(os.path.join(tmp, 'tools', 'build')); os.makedirs(os.path.join(tmp, 'game'))
        shutil.copy(os.path.join(ROOT, 'tools', 'build', 'write_version.js'), os.path.join(tmp, 'tools', 'build'))
        shutil.copy(os.path.join(BUILD, 'index.html'), os.path.join(tmp, 'game'))
        os.symlink(os.path.join(BUILD, 'assets'), os.path.join(tmp, 'game', 'assets'))
        pj2 = dict(pj); pj2['version'] = '0.4.3'; json.dump(pj2, open(os.path.join(tmp, 'package.json'), 'w'), indent=2)
        rc = subprocess.run(['node', os.path.join(tmp, 'tools', 'build', 'write_version.js')], capture_output=True, text=True)
        srv = serve(os.path.join(tmp, 'game'), PORT + 1); await asyncio.sleep(0.8)
        try:
            st, v, errs = await title_version(b, PORT + 1)
            check('package.json 0.4.3 + write_version.js -> the title reads "v0.4.3"', rc.returncode == 0 and st[1] == '0.4.3' and len(v) == 1 and v[0]['t'] == 'v0.4.3', [rc.stdout, st, v])
            os.remove(os.path.join(tmp, 'game', 'version.js'))
            st, v, errs2 = await title_version(b, PORT + 1)
            check('version.js missing -> no version drawn and the game still runs', st[0] == 'title' and st[1] is None and not v and not [e for e in errs2 if 'version' in e.lower()], [st, v, errs2[:2]])
        finally: srv.terminate()
    finally: shutil.rmtree(tmp, ignore_errors=True)

async def main():
    srv = serve(BUILD, PORT); await asyncio.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)
            for t in (perks, wipe, select, version):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran', False, repr(e)[:600])
            await b.close()
    finally: srv.terminate()
    f = [r for r in RES if not r[1]]
    print('SUMMARY %d passed, %d failed' % (len(RES) - len(f), len(f)), flush=True)
    sys.exit(1 if f else 0)

asyncio.run(main())
