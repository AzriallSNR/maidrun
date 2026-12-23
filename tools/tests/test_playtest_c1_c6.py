# Tests for the v0.4.0 playtest code changes C1-C6 (2026-12-15). Spec: /workspace/sonic/design/code/SPEC-code-playtest-20261215.md
#   C1  USB chooser: punch (Z / touch PUNCH) = next, shot (C / touch star) = previous, jump (Space / X / Up / touch JUMP) = confirm;
#       1-4, left/right, A/D, Enter, Escape kept; none of them punch / jump / fire; game frozen; 3 s auto-pick kept
#   C2  (withdrawn by Master 20:57: files stay on the floor as in v0.4.0) CFILE_LIFT is 0, the file is drawn on the floor and touching it there starts the repair
#   C3  the repaired file's floppy / USB pops out, lands beside the file and stays; touch only; lost once it leaves the screen behind her;
#       a USB counts as found only when picked up; squashed-virus bits still fly to her; +100 kept
#   C4  repair 84 frames (1.4 s), she keeps running, the 4 repair cells stretched over it
#   C5  corruption severity steps 0-39 / 40-59 / 60-79 / 80-99 / 100 %, visual only, HUD steady, readable, drops when a squash lowers corruption
#   T5  stocking trial (Master 21:07): stand cell + 8-frame run of 10 maids from the T5 trial; other cells, Suki and Lexi unchanged
#   C6  homing bolts: within 220 as before, past 220 weaker steering + up/down aim error growing with distance; ~800 mostly misses
# usage: test_playtest_c1_c6.py [port]      MAIDRUN_BUILD (default: this checkout's game/), MAIDRUN_SHOTS (screenshot folder, optional)
import asyncio, json, os, subprocess, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = sys.argv[1] if len(sys.argv) > 1 else '8952'
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.abspath(os.path.join(HERE, '..', '..', 'game')))
SHOTS = os.environ.get('MAIDRUN_SHOTS', '')
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
STAGE = "() => { " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; burstBits.length=0; homingRings.length=0; fxParticles.length=0; fxBursts.length=0; cfiles.length=0; cfileRewards.length=0; pingRings.length=0; scorePopups.length=0; corpses.length=0; castState.timer=0; castState.fired=false; attackState.active=false; attackState.timer=0; attackState.cooldown=0; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=600; player.y=world.groundY-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1; player.invulnTimer=0; player.hurtTimer=0; camera.x=300; ringCount=100; shieldActive=0; magnetTimer=0; speedBoostTimer=0; pingTimer=0; pingJumpUsed=false; usbCount=0; usbFound=false; portChoice=null; corruption=0; corruptDrain=0; glitchTickOverride=null; }"

def serve(build, port):
    return subprocess.Popen(['python3', '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def new_page(b, mode='folders', w=1280, h=720, maid='mara'):
    ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto('http://127.0.0.1:%s/' % PORT); await pg.wait_for_timeout(300)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    return ctx, pg, errs

async def shot(pg, name, prep=None):
    if not SHOTS: return
    os.makedirs(SHOTS, exist_ok=True)
    await pg.evaluate("() => draw()" if prep is None else prep); await pg.screenshot(path=os.path.join(SHOTS, name))

# the chooser state the tests look at after each input
ST = "() => ({ open: !!portChoice, sel: portChoice ? portChoice.sel : null, timer: portChoice ? portChoice.timer : null, granted: (terminals[0] || {}).granted || null, bits: ringCount, cast: castState.timer, homing: homingRings.length, attack: attackState.active, jumpKey: keys.jump, jp: keys.jumpPressed, ap: keys.attackPressed, vy: player.velY, x: player.x, y: player.y, timers: [magnetTimer > 0, shieldActive > 0, speedBoostTimer > 0, pingTimer > 0] })"
OPEN = "(via) => { (%s)(); const t = { x: player.x - 10, w: 40, h: 64, used: true, plug: 0, flash: 0, deny: 0, granted: null, via }; terminals.push(t); usbFound = true; openPortChoice(t); portChoice.sel = 0; }" % STAGE
def key_ev(key, typ='keydown', repeat=False):
    return "() => document.dispatchEvent(new KeyboardEvent(%s, { key: %s, repeat: %s, bubbles: true, cancelable: true }))" % (json.dumps(typ), json.dumps(key), 'true' if repeat else 'false')

# ------------------------------------------------------------------ C1
async def c1(b, allerrs):
    ctx, pg, errs = await new_page(b)
    await pg.evaluate(OPEN, 'usb')
    s0 = await pg.evaluate(ST)
    await pg.keyboard.press('z'); s1 = await pg.evaluate(ST)
    await pg.keyboard.press('z'); s2 = await pg.evaluate(ST)
    await pg.keyboard.press('c'); s3 = await pg.evaluate(ST)
    await pg.keyboard.press('c'); await pg.keyboard.press('c'); s4 = await pg.evaluate(ST)
    check('C1 punch (Z) moves the highlight to the next power-up', s0['sel'] == 0 and s1['sel'] == 1 and s2['sel'] == 2 and s1['open'] and s2['open'], [s0['sel'], s1['sel'], s2['sel']])
    check('C1 the shot button (C) moves to the previous power-up (wrapping 0 -> last)', s3['sel'] == 1 and s4['sel'] == 5 and s4['open'], [s3['sel'], s4['sel']])
    check('C1 Z / C in the chooser do not punch or fire (no attack, no cast, no bolt, no bits spent)', not any(s['attack'] or s['cast'] or s['homing'] or s['ap'] for s in (s1, s2, s3, s4)) and s4['bits'] == s0['bits'] == 100, s4)
    await pg.keyboard.press('ArrowRight'); a1 = await pg.evaluate(ST); await pg.keyboard.press('a'); a2 = await pg.evaluate(ST); await pg.keyboard.press('d'); a3 = await pg.evaluate(ST); await pg.keyboard.press('ArrowLeft'); a4 = await pg.evaluate(ST)
    check('C1 left/right and A/D still move the highlight', [a1['sel'], a2['sel'], a3['sel'], a4['sel']] == [0, 5, 0, 5], [a1['sel'], a2['sel'], a3['sel'], a4['sel']])
    # freeze: updates do not move the world while it is open
    fz = await pg.evaluate("() => { keys.right = true; const x = player.x, t = portChoice.timer; for (let k = 0; k < 30; k++) update(); keys.right = false; return [player.x - x, t - portChoice.timer]; }")
    check('C1 the chooser still freezes the game (she does not move, only the countdown runs)', fz[0] == 0 and fz[1] == 30, fz)
    # jump confirms: Space, X, ArrowUp, each on a fresh chooser, highlight on PING (3)
    conf = {}
    for k in ['Space', 'x', 'ArrowUp']:
        await pg.evaluate(OPEN, 'usb'); await pg.evaluate("() => { portChoice.sel = 3; }")
        await pg.keyboard.down(k); s = await pg.evaluate(ST); await pg.evaluate("() => { for (let i = 0; i < 3; i++) update(); }"); s2 = await pg.evaluate(ST); await pg.keyboard.up(k)
        conf[k] = [s['open'], s['granted'], s['timers'][3], s['jumpKey'], s['jp'], round(s2['vy'], 2), round(s2['y'] - s['y'], 2)]
    check('C1 jump (Space, X, Up) confirms the highlighted power-up (PING)', all(v[0] is False and v[1] == 'ping' and v[2] is True for v in conf.values()), conf)
    check('C1 the confirming jump press does not make her jump', all(v[3] is False and v[4] is False and v[5] == 0 and v[6] == 0 for v in conf.values()), conf)
    # held-key auto-repeat after the chooser closed must not jump / punch / fire until the key is released
    await pg.evaluate(OPEN, 'usb'); await pg.evaluate("() => { portChoice.sel = 0; }")
    await pg.keyboard.down('Space')
    for _ in range(3): await pg.evaluate(key_ev(' ', 'keydown', True))
    rp = await pg.evaluate(ST); await pg.keyboard.up('Space')
    await pg.evaluate(OPEN, 'usb'); await pg.evaluate(key_ev('z')); await pg.evaluate(key_ev('Enter'))
    for _ in range(3): await pg.evaluate(key_ev('z', 'keydown', True))
    rz = await pg.evaluate(ST); await pg.evaluate(key_ev('z', 'keyup'))
    await pg.evaluate(OPEN, 'usb'); await pg.evaluate(key_ev('c')); await pg.evaluate(key_ev('Enter')); await pg.evaluate(key_ev('c', 'keydown', True))
    rc = await pg.evaluate(ST); await pg.evaluate(key_ev('c', 'keyup'))
    await pg.keyboard.press('Space'); after = await pg.evaluate(ST); await pg.evaluate("() => { keys.jump = false; keys.jumpPressed = false; }")
    check('C1 holding the confirming key: its auto-repeat after the chooser closes does not jump / punch / fire', not rp['jumpKey'] and not rp['jp'] and not rz['ap'] and not rz['attack'] and rc['cast'] == 0 and rc['bits'] == 100, [rp['jp'], rz['ap'], rc['cast'], rc['bits']])
    check('C1 after the key is released it works normally again (Space jumps)', after['jp'] is True, after['jp'])
    # 1-4 and Enter still confirm, Escape still cancels a bits purchase
    await pg.evaluate(OPEN, 'usb'); await pg.keyboard.press('3'); k3 = await pg.evaluate(ST)
    await pg.evaluate(OPEN, 'usb'); await pg.evaluate("() => { portChoice.sel = 0; }"); await pg.keyboard.press('Enter'); ke = await pg.evaluate(ST)
    await pg.evaluate(OPEN, 'bits'); await pg.keyboard.press('Escape'); kx = await pg.evaluate("() => [!!portChoice, ringCount, terminals[0].used]")
    check('C1 keys 1-4, Enter and Escape kept (3 -> OVERCLOCK, Enter -> WI-FI, Escape cancels a bits buy without charging)', k3['granted'] == 'speed' and not k3['open'] and ke['granted'] == 'magnet' and kx == [False, 100, False], [k3['granted'], ke['granted'], kx])
    # auto-pick after 3 s
    await pg.evaluate(OPEN, 'usb'); ap = await pg.evaluate("() => { let n = 0; while (portChoice && n < 400) { update(); n++; } return [n, PORT_CHOICE_FRAMES, terminals[0].granted]; }")
    check('C1 the 3 s auto-pick stays (180 frames)', ap[0] == ap[1] == 180 and ap[2] is not None, ap)
    # touch buttons
    await pg.evaluate(OPEN, 'usb')
    tb = await pg.evaluate("""() => { const btn = (k) => document.querySelector('#touchControls [data-k="' + k + '"]'); const ev = (el, t) => el.dispatchEvent(new MouseEvent(t, { bubbles: true, cancelable: true }));
        const out = []; const s0 = portChoice.sel;
        ev(btn('attack'), 'mousedown'); ev(btn('attack'), 'mouseup'); out.push(portChoice.sel);
        ev(btn('attack'), 'mousedown'); ev(btn('attack'), 'mouseup'); out.push(portChoice.sel);
        ev(btn('homing'), 'mousedown'); ev(btn('homing'), 'mouseup'); out.push(portChoice.sel);
        const noAct = [keys.attackPressed, attackState.active, castState.timer, ringCount, homingRings.length];
        const want = PORT_CHOICES[portChoice.sel];
        ev(btn('jump'), 'mousedown'); const jp = [keys.jumpPressed, keys.jump, !!portChoice, terminals[0].granted]; ev(btn('jump'), 'mouseup');
        return { s0, out, noAct, jp, want }; }""")
    check('C1 touch PUNCH = next, star = previous, JUMP = confirm; none of them act on the maid', tb['out'] == [tb['s0'] + 1, tb['s0'] + 2, tb['s0'] + 1] and tb['noAct'] == [False, False, 0, 100, 0] and tb['jp'] == [False, False, False, tb['want']], tb)
    await pg.evaluate(OPEN, 'usb'); await pg.evaluate("() => { portChoice.sel = 3; draw(); }")
    await shot(pg, 'C1_usb_chooser.png')
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ C2 / C3 / C4
async def files(b, allerrs):
    ctx, pg, errs = await new_page(b, maid='kira')   # v0.4.2 A3: Mara-Jade now kneels for the repair; the run-on repair is checked on another maid (test_v042 covers Mara)
    k = await pg.evaluate("() => [CFILE_LIFT, CFILE_DRAW, CFILE_REPAIR_FRAMES, CFILE_SCORE, CFILE_MIN, CFILE_MAX, world.groundY - cfileBottom()]")
    check('C2/C4 tunables: CFILE_LIFT 0 (files on the floor, C2 lift withdrawn), 40-unit file, repair 84 frames, +100, 3-5 per folder', k == [0, 40, 84, 100, 3, 5, 0], k)
    dr = await pg.evaluate("""() => { (%s)(); cfiles.push({ x: player.x + 300, st: 'corrupt', t: 0, ph: 0 }); const rec = []; const o = drawSprite;
        drawSprite = function (c, key, r, dx, dy, dw, dh) { if (key === 'cfile') rec.push([dx, dy, dw, dh]); return o.apply(this, arguments); }; draw(); drawSprite = o; return [rec, world.groundY]; }""" % STAGE)
    check('C2 the corrupted file is drawn on the floor (bottom edge on the ground, as in v0.4.0)', len(dr[0]) == 1 and abs(dr[0][0][1] + dr[0][0][3] - dr[1]) < 0.01 and dr[0][0][3] == 40, dr)
    await shot(pg, 'C2_corrupted_file_on_floor.png', "() => { player.x = cfiles[0].x - 150; camera.x = player.x - 288; draw(); }")
    st = await pg.evaluate("""() => { (%s)(); const f = { x: player.x + player.width / 2, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f); update(); const stand = f.st;
        (%s)(); const g = { x: player.x + 200, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(g); keys.right = true; let k = 0; while (g.st === 'corrupt' && k++ < 60) { update(); camera.x = player.x - 288; } keys.right = false;
        return [stand, g.st, player.onGround]; }""" % (STAGE, STAGE))
    check('C2 standing at the file or running into it on the floor starts the repair', st == ['repair', 'repair', True], st)
    # C4: 84 frames, still running at full speed, 4 cells stretched
    rp = await pg.evaluate("""() => { (%s)(); keys.right = true; for (let k = 0; k < 60; k++) { update(); camera.x = player.x - 288; } const f = { x: player.x + 300, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f);
        let started = -1, done = -1, vmin = 99, s0 = 0; const cells = [];
        for (let k = 0; k < 200; k++) {
          const sp = score; update(); camera.x = player.x - 288;
          if (started < 0 && f.st === 'repair') started = k; if (started >= 0 && done < 0) { vmin = Math.min(vmin, Math.abs(player.velX)); if (f.st === 'repair') cells.push(3 + Math.min(3, Math.floor(f.t / (CFILE_REPAIR_FRAMES / 4)))); }
          if (done < 0 && f.st === 'clean') { done = k; s0 = score - sp; } }
        keys.right = false; const runs = {}; for (const c of cells) runs[c] = (runs[c] || 0) + 1;
        return { frames: done - started, vmin: +vmin.toFixed(2), vrun: RUN_SPEED, score: s0, runs }; }""" % STAGE)
    check('C4 the repair now takes 84 frames (1.4 s)', rp['frames'] == 84, rp)
    check('C4 v0.4.5: every character kneels and wipes during the repair, held at speed 0 (was: keeps running)', rp['vmin'] == 0, rp)
    check('C4 the 4 repair cells are stretched over it (about 21 frames each)', sorted(rp['runs'].keys()) == ['3', '4', '5', '6'] and all(19 <= v <= 22 for v in rp['runs'].values()), rp['runs'])
    check('C3 +100 repair score kept', 100 <= rp['score'] <= 103, rp['score'])
    # C3: the drop stays beside the file and is not pulled to her (USB, then floppy); WI-FI does not pull it either
    dp = await pg.evaluate("""() => { const out = {}; for (const [roll, name] of [[0.9, 'usb'], [0.1, 'floppy']]) { (%s)(); magnetTimer = 600;
          const f = { x: player.x + 200, st: 'repair', t: CFILE_REPAIR_FRAMES - 1, ph: 0 }; cfiles.push(f); const real = Math.random; Math.random = () => roll; update(); Math.random = real;
          const r = cfileRewards[0]; const ys = []; for (let k = 0; k < 240; k++) { update(); if (k < 40) ys.push(Math.round(r.y)); }
          out[name] = { kind: r.kind, n: cfileRewards.length, x: r.x, fx: f.x, y: r.y, rest: world.groundY - (r.kind === 'usb' ? 32 : 16), landed: r.landed, top: Math.min(...ys), start: world.groundY - CFILE_LIFT - 20,
            usbFound, usbCount, pu: [shieldActive > 0, speedBoostTimer > 0, pingTimer > 0] }; }
        return out; }""" % STAGE)
    u, fl = dp['usb'], dp['floppy']
    check('C3 the drop pops up a little, falls back beside the file and stays there (4 s later still there, not pulled even with WI-FI)', all(d['n'] == 1 and d['landed'] and abs(d['x'] - d['fx'] - 14) < 0.01 and d['y'] == d['rest'] and d['top'] < d['start'] for d in (u, fl)), dp)
    check('C3 an uncollected USB does not count as found (no port unlock, no pocket slot)', u['kind'] == 'usb' and u['usbFound'] is False and u['usbCount'] == 0, u)
    check('C3 an uncollected floppy gives no power-up', fl['kind'] == 'floppy' and fl['pu'] == [False, False, False], fl)
    await shot(pg, 'C3_dropped_reward_sitting.png', "() => { camera.x = player.x - 288; draw(); }")
    # touch collects it; USB counts as found only now
    tc = await pg.evaluate("""() => { (%s)(); const f = { x: player.x + 250, st: 'repair', t: CFILE_REPAIR_FRAMES - 1, ph: 0 }; cfiles.push(f); const real = Math.random; Math.random = () => 0.9; update(); Math.random = real;
        for (let k = 0; k < 60; k++) update(); const before = [usbFound, usbCount, cfileRewards.length]; keys.right = true; let k = 0; while (cfileRewards.length && k++ < 120) { update(); camera.x = player.x - 288; } keys.right = false;
        return [before, usbFound, usbCount, cfileRewards.length]; }""" % STAGE)
    check('C3 touching the lying USB collects it and only then counts as finding a USB (D6 unlock)', tc == [[False, 0, 1], True, 1, 0], tc)
    # run past without touching (jump over it): lost once it leaves the screen behind her
    ms = await pg.evaluate("""() => { (%s)(); const f = { x: player.x + 260, st: 'repair', t: CFILE_REPAIR_FRAMES - 1, ph: 0 }; cfiles.push(f); const real = Math.random; Math.random = () => 0.9; update(); Math.random = real;
        for (let k = 0; k < 40; k++) update(); const r = cfileRewards[0]; keys.right = true; let gone = -1, seenOff = false;
        for (let k = 0; k < 300; k++) { if (player.onGround && player.x + player.width > r.x - 120 && player.x < r.x) { keys.jump = true; keys.jumpPressed = true; } update(); keys.jump = false; camera.x = Math.max(0, player.x - 288);
          if (gone < 0 && !cfileRewards.length) { gone = k; seenOff = r.x + r.w / 2 < camera.x; } }
        keys.right = false; const back = []; keys.left = true; for (let k = 0; k < 120; k++) { update(); camera.x = Math.max(0, player.x - 288); } keys.left = false;
        return [gone >= 0, seenOff, usbFound, usbCount, cfileRewards.length]; }""" % STAGE)
    check('C3 running past it (jumping over) loses it once it leaves the screen; turning back does not bring it back', ms == [True, True, False, 0, 0], ms)
    # squashed-virus bits still fly to her
    bb = await pg.evaluate("""() => { (%s)(); const e = { x: player.x + 220, y: world.groundY - 30, width: 30, height: 30, minX: 0, maxX: 99999, speed: 0, dir: 1 }; const r0 = ringCount;
        killEnemy('ground', e); const n = burstBits.length; for (let k = 0; k < 120; k++) update(); return [n, ringCount - r0, burstBits.length]; }""" % STAGE)
    check('C3 bits from a squashed virus are unchanged: they still fly to her and are collected without touching', bb[0] >= 5 and bb[1] >= bb[0] and bb[2] == 0, bb)
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ C5
async def c5(b, allerrs):
    ctx, pg, errs = await new_page(b, w=1920, h=1080)
    sv = await pg.evaluate("() => [0, 20, 39, 39.9, 40, 59, 60, 79, 80, 99, 99.9, 100].map(c => { corruption = c; return corruptSeverity(); })")
    check('C5 severity steps: 0-39 -> 0, 40-59 -> 1, 60-79 -> 2, 80-99 -> 3, 100 -> 4', sv == [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 3, 4], sv)
    st = await pg.evaluate("""() => { (%s)(); const out = {}; for (const c of [30, 50, 70, 90, 100]) { corruption = c; let sh = 0, jumps = 0, slices = 0, rgb = 0, tears = 0;
          for (let tk = 1; tk <= 120; tk++) { glitchTickOverride = tk; draw(); const g = lastGlitch; sh = Math.max(sh, Math.hypot(g.shake[0], g.shake[1] - g.jump)); if (g.jump) jumps++; slices += g.slices; rgb = Math.max(rgb, g.rgb); tears += g.tears; }
          out[c] = { sev: corruptSeverity(), shake: +sh.toFixed(2), jumps, slices, rgb: +rgb.toFixed(2), tears }; }
        glitchTickOverride = null; corruption = 0; return out; }""" % STAGE)
    s = [st[str(c)] for c in (30, 50, 70, 90, 100)]
    check('C5 0-39 %%: the old light tears only (no shake, no slices, no frame jumps)', s[0]['shake'] == 0 and s[0]['slices'] == 0 and s[0]['jumps'] == 0 and s[0]['tears'] > 0, s[0])
    check('C5 40-59 %%: the playfield starts to jitter (small shake) and the tears get stronger', 0 < s[1]['shake'] <= 1.5 and s[1]['tears'] > s[0]['tears'] and s[1]['slices'] == 0, [s[0], s[1]])
    check('C5 60-79 %%: bigger broken slices, stronger RGB split, short frame jumps', s[2]['slices'] > 0 and s[2]['jumps'] > 0 and s[2]['rgb'] > s[1]['rgb'], [s[1], s[2]])
    check('C5 80-99 %% heavier than 60-79, and 100 %% the heaviest (shake, slices, tears, jumps all rise)', s[3]['shake'] > s[2]['shake'] and s[4]['shake'] > s[3]['shake'] and s[2]['slices'] < s[3]['slices'] < s[4]['slices'] and s[2]['tears'] < s[3]['tears'] < s[4]['tears'] and s[2]['jumps'] <= s[3]['jumps'] <= s[4]['jumps'], s)
    # visual only: drawing at 100 %% changes nothing in the world, collisions unchanged
    vo = await pg.evaluate("""() => { (%s)(); patrollers.push({ x: player.x + 400, y: world.groundY - 30, width: 30, height: 30, minX: player.x + 390, maxX: player.x + 500, speed: 0, dir: 1 });
        groundSegments.length = 0; groundSegments.push({ x: -1000, width: player.x + 1250 }); groundSegments.push({ x: player.x + 400, width: 400000 });
        const snap = () => JSON.stringify([player.x, player.y, camera.x, patrollers.map(p => [p.x, p.y]), groundSegments.map(g => [g.x, g.width])]);
        corruption = 100; const a = snap(); for (let tk = 1; tk <= 60; tk++) { glitchTickOverride = tk; draw(); } const b = snap(); glitchTickOverride = null; return [a === b, a]; }""" % STAGE)
    check('C5 the jitter is visual only: drawing 60 glitched frames at 100 %% moves nothing in the world (pits, viruses, maid, camera)', vo[0] is True, vo[1][:200])
    # HUD steady: the HUD is drawn after the glitch (so the shake / slices never reach it) with the same transform as with no corruption
    hud = await pg.evaluate("""() => { (%s)(); const names = ['applyGlitch', 'drawBitCounter', 'drawCorruptionMeter', 'drawUsbHud', 'drawFolderHud']; const orig = {}; let log = [];
        for (const n of names) { orig[n] = window[n]; window[n] = function () { const t = ctx.getTransform(); log.push([n, t.a, t.d, t.e, t.f]); return orig[n].apply(this, arguments); }; }
        const run = (c) => { corruption = c; log = []; let tk = 1; for (; tk < 300; tk++) { glitchTickOverride = tk; draw(); if (c === 0 || (lastGlitch.shake[0] && lastGlitch.slices)) break; } return [tk, log.map(x => x.join(':')), lastGlitch.shake.slice(), lastGlitch.slices]; };
        const calm = run(0), wild = run(100);
        for (const n of names) window[n] = orig[n]; glitchTickOverride = null; corruption = 0; return [calm, wild]; }""" % STAGE)
    calm, wild = hud
    order = [x.split(':')[0] for x in wild[1]]
    check('C5 the HUD stays steady: it is drawn after the glitch with exactly the same transform as with no corruption', order and order[0] == 'applyGlitch' and calm[1][1:] == wild[1][1:] and wild[2] != [0, 0] and wild[3] > 0, [wild[0], wild[2], wild[3], wild[1]])
    # readability at 100 %%: the round-18 pit / virus checks, now with the heaviest step
    info = await pg.evaluate("""() => { (%s)(); const gy = world.groundY, X = player.x; groundSegments.length = 0; groundSegments.push({ x: -1000, width: X + 250 + 1000 }); groundSegments.push({ x: X + 400, width: 400000 });
        patrollers.push({ x: X + 470, y: gy - 30, width: 30, height: 30, minX: X + 450, maxX: X + 520, speed: 0, dir: 1 }); camera.x = X - 300;
        const sx = RES_SX, sy = RES_SY; const px0 = (X + 250 + 14 - camera.x) * sx, px1 = (X + 400 - 14 - camera.x) * sx, py0 = (gy + WORLD_OY + 10) * sy, py1 = (VIEW_H - 4) * sy;
        const ex = (X + 470 - camera.x) * sx, ey = (gy - 30 + WORLD_OY) * sy, ew = 30 * sx, eh = 30 * sy;
        const pit = [Math.round(px0), Math.round(py0), Math.round(px1 - px0), Math.round(py1 - py0)], en = [Math.round(ex), Math.round(ey), Math.round(ew), Math.round(eh)];
        const g = canvas.getContext('2d'); const grab = (r) => g.getImageData(r[0], r[1], r[2], r[3]).data;
        const bright = (d) => { let n = 0; for (let i = 0; i < d.length; i += 4) if (Math.max(d[i], d[i + 1], d[i + 2]) > 150) n++; return n / (d.length / 4); };
        corruption = 0; glitchTickOverride = 0; draw(); const cleanPit = grab(pit), cleanEn = grab(en); const base = bright(cleanPit); const out = {};
        for (const c of [50, 70, 90, 100]) { corruption = c; let worstPit = 0, worstEn = 0, sumEn = 0;
          for (let tk = 1; tk <= 90; tk++) { glitchTickOverride = tk; draw(); const p = grab(pit), e = grab(en); worstPit = Math.max(worstPit, bright(p));
            let diff = 0; for (let i = 0; i < e.length; i += 4) diff += Math.abs(e[i] - cleanEn[i]) + Math.abs(e[i + 1] - cleanEn[i + 1]) + Math.abs(e[i + 2] - cleanEn[i + 2]); diff /= (e.length / 4) * 3; worstEn = Math.max(worstEn, diff); sumEn += diff; }
          out[c] = { worstPit: +worstPit.toFixed(3), worstEn: +worstEn.toFixed(1), meanEn: +(sumEn / 90).toFixed(1) }; }
        glitchTickOverride = null; corruption = 0; return [base, out]; }""" % STAGE)
    base, out = info
    check('C5 pits stay readable at every step: the pit interior never fills with ground pixels', all(v['worstPit'] <= base + 0.02 for v in out.values()), info)
    # the virus is never torn apart: it is only displaced by the shake (<= 2.6 units) and the odd frame jump (<= 5), so the pixel diff of its box grows with the step
    check('C5 the virus stays recognisable at every step (mean diff over 90 frames < 40/255, worst frame < 60/255)', all(v['meanEn'] < 40 and v['worstEn'] < 60 for v in out.values()), out)
    # squashing lowers corruption and the step drops with it
    sq = await pg.evaluate("""() => { (%s)(); corruption = 100; const a = corruptSeverity(); const e = { x: player.x + 30, y: world.groundY - 30, width: 30, height: 30, minX: 0, maxX: 9999, speed: 0, dir: 1 };
        killEnemy('ground', e); const b = [corruption, corruptSeverity()]; corruption = 62; killEnemy('ground', e); const c = [corruption, corruptSeverity()]; corruption = 45; killEnemy('ground', e); const d = [corruption, corruptSeverity()];
        return [a, b, c, d, [CORRUPT_SKIP, CORRUPT_KILL, CORRUPT_DECAY_PER_S, CORRUPT_DRAIN_FRAMES]]; }""" % STAGE)
    check('C5 squashing a virus lowers corruption and the severity drops with it (100 -> 90 = step 3, 62 -> 52 = step 1, 45 -> 35 = step 0)', sq[0] == 4 and sq[1] == [90, 3] and sq[2] == [52, 1] and sq[3] == [35, 0], sq)
    check('C5 corruption rules unchanged (+20 skip, -10 squash, 0.5 %%/s fade, drain 1 bit / 15 frames)', sq[4] == [20, 10, 0.5, 15], sq[4])
    for c, tk in [(50, 7), (70, 0), (90, 0), (100, 0)]:
        # pick a tick that shows the step clearly (a shake + slices where the step has them)
        await pg.evaluate("""(c) => { (%s)(); patrollers.push({ x: player.x + 420, y: world.groundY - 30, width: 30, height: 30, minX: player.x + 400, maxX: player.x + 520, speed: 0, dir: 1 });
            corruption = c; let best = 1, bs = -1; for (let tk = 1; tk <= 200; tk++) { glitchTickOverride = tk; draw(); const g = lastGlitch; const sc = g.slices * 3 + Math.abs(g.shake[0]) + (g.rgb > 0 ? 2 : 0) + g.tears * 0.3; if (sc > bs) { bs = sc; best = tk; } }
            glitchTickOverride = best; draw(); }""" % STAGE, c)
        await shot(pg, 'C5_corruption_%d.png' % c, "() => draw()")
    await pg.evaluate("() => { glitchTickOverride = null; corruption = 0; }")
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ C6
async def c6(b, allerrs):
    ctx, pg, errs = await new_page(b)
    k = await pg.evaluate("() => [HOMING_SPEED, STRAIGHT_SPEED, HOMING_LIFE, STRAIGHT_LIFE, HOMING_STEER, HOMING_MAX_SPEED, SHOT_COST, AIM_SURE, AIM_FAR]")
    check('C6 bolt speed, lifetime and cost unchanged (20 / 22, 60 / 38 steps, steer 0.375, cap 25), accuracy falls from 150 to 800 (v0.4.5 bolts; was 220)', k[:6] == [20, 22, 60, 38, 0.375, 25] and k[7:] == [150, 800], k)
    # hit rate by distance: a floor virus straight ahead (dx from the maid's centre), N shots each with the real random roll
    TRIAL = """(a) => { const [dx, n, kind, force] = a; let hits = 0, offs = [], spd = [], life = []; const nt = nearestTarget;
        for (let i = 0; i < n; i++) { (%s)(); const gy = world.groundY, px = player.x + player.width / 2;
          const e = kind === 'flyer' ? { x: px + dx - 15, baseY: gy - 60, y: gy - 60, width: 30, height: 26, phase: 0, speed: 0, dir: -1, minX: px + dx - 20, maxX: px + dx - 10 } : { x: px + dx - 15, y: gy - 30, width: 30, height: 30, minX: px + dx - 20, maxX: px + dx + 80, speed: 0, dir: 1 };
          (kind === 'flyer' ? flyers : patrollers).push(e);
          if (force) nearestTarget = () => ({ x: e.x + e.width / 2, y: e.y + e.height / 2, type: 'patroller', ref: e });   // lock even past the 560 lock radius
          fireHomingRing(); let g = 0; while (!homingRings.length && g++ < 30) { update(); player.invulnTimer = 9999; }
          nearestTarget = nt; const h = homingRings[0]; if (h) { offs.push(Math.round(h.aimOff)); spd.push(Math.round(Math.hypot(h.vx, h.vy))); life.push(h.life + 1); }
          let s = 0; while (homingRings.length && s++ < 80) { update(); player.invulnTimer = 9999; player.x = 600; player.velX = 0; e.x = px + dx - 15; }
          if (!(kind === 'flyer' ? flyers : patrollers).includes(e)) hits++; }
        nearestTarget = nt; return { dx, hits, n, offs: offs.slice(0, 12), spd: [...new Set(spd)], life: [...new Set(life)] }; }""" % STAGE
    rates = {}
    for dx in (120, 200, 400, 540):
        rates[dx] = await pg.evaluate(TRIAL, [dx, 60, 'patroller', False])
    far = await pg.evaluate(TRIAL, [800, 80, 'patroller', True])
    farfly = await pg.evaluate(TRIAL, [800, 80, 'flyer', True])
    print('hit rates', {d: '%d/%d' % (r['hits'], r['n']) for d, r in rates.items()}, 'forced 800 floor', far['hits'], '/', far['n'], 'forced 800 flyer', farfly['hits'], '/', farfly['n'], flush=True)
    check('C6 close shots (120 units, within AIM_SURE 150) keep their accuracy: every shot hits, no aim error; 200 units still hit every time (v0.4.5 bolts: spread starts past 150, was 220)', rates[120]['hits'] == 60 and set(rates[120]['offs']) == {0} and rates[200]['hits'] == 60, [rates[120], rates[200]])
    check('C6 400 units: some aim error (v0.4.5 bolts: AIM_SURE 150, AIM_ERR_MAX 110, exp 1.1 lower the 400-unit hit rate below the old >= 75 %; recorded, not gated)', any(o != 0 for o in rates[400]['offs']), rates[400])
    check('C6 540 units (near the right edge of the screen): not a reliable hit (<= 80 %; v0.4.5 bolts, old band 25-80 %)', rates[540]['hits'] <= 48, rates[540])
    check('C6 ~800 units (forced lock): a shot often misses (<= 45 % hits on a floor virus and on a flyer)', far['hits'] <= 36 and farfly['hits'] <= 36, [far, farfly])
    check('C6 hit rate falls with distance', rates[200]['hits'] >= rates[400]['hits'] >= rates[540]['hits'] >= far['hits'] * 60 / 80 - 3, {d: r['hits'] for d, r in rates.items()})
    check('C6 launch speed and lifetime of a homing bolt unchanged at every range (20, 60)', all(r['spd'] == [20] and r['life'] == [60] for r in list(rates.values()) + [far]), [(r['spd'], r['life']) for r in rates.values()])
    sp = await pg.evaluate("() => [[0, 150, 400, 540, 800, 1200].map(d => { const a = aimSpread(d, 1); return [d, +a.steer.toFixed(3), +a.off.toFixed(1)]; }), aimSpread(800, 0).off, aimSpread(800, 0.5).off]")
    check('C6 the aim error grows with distance (up or down) and the steering weakens: none at <= 150, ~110 at 800+ (v0.4.5 bolts; was 220 / 80)', sp[0][0][1:] == [0.375, 0] and sp[0][1][1:] == [0.375, 0] and sp[0][4][1] < sp[0][3][1] < sp[0][2][1] < 0.375 and sp[0][4][2] == 110 and sp[0][5][2] == 110 and sp[1] == -110 and sp[2] == 0, sp)
    # straight shot: no target -> straight, as before
    ss = await pg.evaluate("""() => { (%s)(); fireHomingRing(); let g = 0; while (!homingRings.length && g++ < 30) update(); const h = homingRings[0]; const ys = []; let s = 0; while (homingRings.length && s++ < 60) { ys.push(h.y); update(); } return [h.vx, h.vy, h.steer, h.aimOff, Math.max(...ys) - Math.min(...ys), ringCount]; }""" % STAGE)
    check('C6 a straight shot (nothing to aim at) stays straight and still costs the same', ss[0] == 22 and ss[1] == 0 and ss[3] == 0 and ss[4] == 0 and ss[5] == 100 - (await pg.evaluate('SHOT_COST')), ss)
    # screenshot: a long-range bolt passing over / under a far virus
    await pg.evaluate("""() => { (%s)(); const gy = world.groundY, px = player.x + player.width / 2; const e = { x: px + 525, y: gy - 30, width: 30, height: 30, minX: px + 520, maxX: px + 600, speed: 0, dir: 1 }; patrollers.push(e);
        const real = Math.random; Math.random = () => 0.02; fireHomingRing(); let g = 0; while (!homingRings.length && g++ < 30) update(); Math.random = real;
        let s = 0; while (homingRings.length && homingRings[0].x < e.x + 40 && s++ < 60) { update(); player.x = 600; player.velX = 0; camera.x = 300; } draw(); }""" % STAGE)
    await shot(pg, 'C6_long_range_bolt_miss.png', "() => draw()")
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ T5 stocking sprites (no browser: compares the sheet files)
ART = '/workspace/sonic/design/art/trials-20261215/T5_stockings/'
STOCK = ['mara', 'kira', 'sera', 'iris', 'aria', 'vess', 'lyra', 'hera', 'taka', 'kurumi']
def stockings():
    from PIL import Image
    if not os.path.isdir(ART):
        check('T5 stocking trial art folder present', False, ART); return
    sp = os.path.join(BUILD, 'assets', 'Spritesheets')
    px = lambda im: im.convert('RGBA').tobytes()
    bad_stand, bad_rest, bad_run = [], [], []
    for n in STOCK:
        sh = Image.open(os.path.join(sp, 'spritesheet_maid_%s.png' % n)).convert('RGBA'); old = Image.open(ART + 'revert-current/spritesheet_maid_%s.png' % n).convert('RGBA')
        if px(sh.crop((0, 0, 128, 256))) != px(Image.open(ART + 'stand/%s_stand.png' % n)): bad_stand.append(n)
        if n not in ('lyra', 'kurumi') and (sh.size != old.size or px(sh.crop((128, 0, sh.size[0], 256))) != px(old.crop((128, 0, old.size[0], 256)))): bad_rest.append(n)   # v0.4.7: Lyra/Kurumi leg colours
        run_src = '/workspace/sonic/design/art/trials-20261215/T1_hera_ninja/stockings/hera_ninja_stockings_run8.png' if n == 'hera' else ART + 'run/spritesheet_maid_%s_run8.png' % n   # v0.4.2 A4: Hera has the stocking ninja run
        if px(Image.open(os.path.join(sp, 'spritesheet_maid_%s_run8.png' % n))) != px(Image.open(run_src)): bad_run.append(n)
    check('T5 the stand cell (first 128x256) of the 10 maids is the stocking trial art', not bad_stand, bad_stand)
    check('T5 every other cell of those sheets (jump, attack, hurt, front, cast...) is unchanged current art', not bad_rest, bad_rest)
    check('T5 the 8-frame run sheets of the 10 maids are the stocking trial sheets (Hera: the v0.4.2 stocking ninja run)', not bad_run, bad_run)
    same = [n for n in ('lexi',) for suf in ('', '_run8') if px(Image.open(os.path.join(sp, 'spritesheet_maid_%s%s.png' % (n, suf)))) == px(Image.open(ART + 'revert-current/spritesheet_maid_%s%s.png' % (n, suf)))]   # v0.4.7: Suki split skirt art
    check('T5 Lexi unchanged (Suki updated in v0.4.7)', len(same) == 2, same)

async def main():
    srv = serve(BUILD, PORT); await asyncio.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--autoplay-policy=no-user-gesture-required'])
            allerrs = []
            stockings()
            for fn in (c1, files, c5, c6):
                try: await fn(b, allerrs)
                except Exception as e: check('%s ran without a test error' % fn.__name__, False, repr(e)[:600])
            check('no page errors in any C1-C6 page', not allerrs, allerrs[:5])
            await b.close()
    finally:
        srv.terminate()
    nf = sum(1 for r in RES if not r[1])
    print('SUMMARY %d checks, %d failed' % (len(RES), nf)); print('ALL PASS' if nf == 0 else 'SOME FAILED')
    sys.exit(1 if nf else 0)

asyncio.run(main())
