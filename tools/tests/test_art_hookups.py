# Tests for the phase 2 art hookups (2026-12-15). Spec: /workspace/sonic/design/SPEC-code-20261215.md items 5-9, DESIGN.md D1 D4 D5 D7 D8
#   D1  8-frame run cycles for all 12 maids, 18-24 fps scaled with speed, bob halved, lean kept, fallback to the old 4 frames
#   D4  PING: one extra mid-air jump per airtime at 90% strength, 10 s, re-pickup tops up, chooser has 4 options (keys 1-4, touch),
#       3 s auto-pick prefers a missing one, HUD icon + timer, from floppies / chooser / corrupted files, ping ring on the 2nd jump
#   D5  corrupted files: 3-5 per folder after the opening stretch, never on hazards / gaps or within 160 of a trap / virus,
#       repaired on touch without stopping (~0.6 s), reward one floppy or one USB (50/50, once) + 100 score, USB calls noteUsbFound()
#   D7  each boss draws from its own sprite set (idle / move / telegraph / hurt) and derezzes from its own sprite; HP stays doubled
#   D8  FIREWALL fire bubble (~95 px on screen, Master's decision) + pop on break; 1 s grace flicker and gameplay unchanged
# usage: test_art_hookups.py [port]      MAIDRUN_BUILD (default: this checkout's game/), MAIDRUN_SHOTS (screenshot folder, optional)
import asyncio, base64, io, json, os, subprocess, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = sys.argv[1] if len(sys.argv) > 1 else '8940'
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.abspath(os.path.join(HERE, '..', '..', 'game')))
OLD = os.environ.get('MAIDRUN_V039_BUILD', '/workspace/maidrun-repo/game')
SHOTS = os.environ.get('MAIDRUN_SHOTS', '')
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

async def new_page(b, mode, w=1280, h=720, maid='mara'):
    ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto('http://127.0.0.1:%s/' % PORT); await pg.wait_for_timeout(300)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    await pg.evaluate(SPY)
    return ctx, pg, errs

# drawSprite spy: records every sprite draw (sheet key, source rect, destination, alpha) while window.__spyOn is true
SPY = """() => { window.__spy = []; window.__spyOn = false; if (!window.__origDS) { window.__origDS = drawSprite;
  drawSprite = function (c, k, r, dx, dy, dw, dh, f) { if (window.__spyOn) window.__spy.push({ k, r: r ? r.slice() : null, dx, dy, dw, dh, a: c.globalAlpha, f: !!f }); return window.__origDS.apply(this, arguments); }; } }"""
CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
STAGE = "() => { " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; homingRings.length=0; fxParticles.length=0; fxBursts.length=0; cfiles.length=0; cfileRewards.length=0; pingRings.length=0; castState.timer=0; castState.fired=false; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=600; player.y=world.groundY-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1; player.invulnTimer=0; player.hurtTimer=0; camera.x=300; ringCount=100; shieldActive=0; magnetTimer=0; speedBoostTimer=0; pingTimer=0; pingJumpUsed=false; usbCount=0; usbFound=false; portChoice=null; deathState.active=false; }"
SPYDRAW = "(() => { window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; return window.__spy; })()"

def serve(build, port):
    return subprocess.Popen(['python3', '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
async def shot(pg, name, prep=None):
    if not SHOTS: return
    os.makedirs(SHOTS, exist_ok=True)
    await pg.evaluate("() => draw()" if prep is None else prep); await pg.screenshot(path=os.path.join(SHOTS, name))
def zoom(src, dst, box, scale=3):
    if not SHOTS: return
    from PIL import Image
    im = Image.open(os.path.join(SHOTS, src)).convert('RGB'); w, h = im.size
    c = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    c.resize((c.width * scale, c.height * scale), Image.NEAREST).save(os.path.join(SHOTS, dst))

async def main():
    srv = serve(BUILD, PORT); await asyncio.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--autoplay-policy=no-user-gesture-required'])
            allerrs = []
            await d1(b, allerrs); await d4(b, allerrs); await d5(b, allerrs); await d7(b, allerrs); await d8(b, allerrs)
            check('no page errors in any phase-2 page', not allerrs, allerrs[:5])
            await b.close()
    finally:
        srv.terminate()
    nf = sum(1 for r in RES if not r[1])
    print('SUMMARY %d checks, %d failed' % (len(RES), nf)); print('ALL PASS' if nf == 0 else 'SOME FAILED')
    sys.exit(1 if nf else 0)

# ------------------------------------------------------------------ D1
async def d1(b, allerrs):
    ctx, pg, errs = await new_page(b, 'endless')
    info = await pg.evaluate("""() => MAIDS.map(m => { const im = IMG['run8_' + m.id]; if (!im || !im.naturalWidth) return [m.id, 0, 0, []];
        const c = document.createElement('canvas'); c.width = 1024; c.height = 256; const g = c.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, 1024, 256).data;
        const cells = []; for (let k = 0; k < 8; k++) { let n = 0; for (let y = 0; y < 256; y += 2) for (let x = k * 128; x < k * 128 + 128; x += 2) if (d[(y * 1024 + x) * 4 + 3] > 40) n++; cells.push(n); }
        return [m.id, im.naturalWidth, im.naturalHeight, cells]; })""")
    check('D1 all 14 characters (12 maids + v0.4.2 butlers Akai and Tetsu) have an 8-frame run sheet loaded (1024x256) with 8 non-empty cells', len(info) == 14 and info[12][0] == 'red' and all(i[1] == 1024 and i[2] == 256 and min(i[3]) > 500 for i in info), [(i[0], i[1], min(i[3]) if i[3] else 0) for i in info])
    seq = await pg.evaluate("""() => { (%s)(); keys.right = true; const names = []; for (let k = 0; k < 160; k++) { update(); player.x = 600; camera.x = 300; names.push(playerFrameName()); } keys.right = false; return names; }""" % STAGE)
    order = []
    for n in seq[30:]:
        if n.startswith('run') and (not order or order[-1] != n): order.append(n)
    cyc = all(int(b2[3:]) == int(a2[3:]) % 8 + 1 for a2, b2 in zip(order, order[1:]))
    check('D1 while running the frames cycle run1..run8 in order', set(order) == {'run%d' % i for i in range(1, 9)} and cyc and len(order) >= 16, order[:18])
    fps = await pg.evaluate("""() => { const out = []; for (const v of [1, 2.5, 5, 7.5, 10, 14]) { player.onGround = true; player.velX = v; player.animPhase = 0; for (let k = 0; k < 60; k++) updatePlayerAnim(); out.push([v, +player.animPhase.toFixed(2)]); } player.velX = 0; return [out, RUN_SPEED]; }""")
    f = fps[0]
    check('D1 run cycle plays at 18-24 frames per second and speeds up with speed (24 fps at full run speed)', all(18 - 1e-6 <= x[1] <= 24 + 1e-6 for x in f) and all(a[1] <= b2[1] for a, b2 in zip(f, f[1:])) and abs(f[4][1] - 24) < 0.05 and f[0][1] < 19, f)
    ms = await pg.evaluate("""() => { const a = maidSprite('mara', 'run5'), b = maidSprite('mara', 'jump'); const keep = IMG.run8_mara; delete IMG.run8_mara; const c = maidSprite('mara', 'run5'), d = maidSprite('mara', 'run8'); IMG.run8_mara = keep; return [a, b, c, d]; }""")
    check('D1 run frames come from the run8 sheet (run5 = cell 4), other poses from the main sheet', ms[0][0] == 'run8_mara' and ms[0][1][0] == 512 and ms[1][0] == 'maid_mara', ms[:2])
    check('D1 fallback: without a run8 sheet run5 / run8 map to the old run3 / run4 frames', ms[2] == ['maid_mara', [384, 0, 128, 256]] and ms[3] == ['maid_mara', [512, 0, 128, 256]], ms[2:])
    # the drawn run frame really is the run8 sheet, with the halved bob and the lean (spy the transform at draw time)
    bob = await pg.evaluate("""() => { (%s)(); keys.right = true; for (let k = 0; k < 40; k++) { update(); player.x = 600; camera.x = 300; }
        const out = []; const real = CanvasRenderingContext2D.prototype.rotate; let rot = []; CanvasRenderingContext2D.prototype.rotate = function (a) { rot.push(a); return real.call(this, a); };
        for (let k = 0; k < 40; k++) { update(); player.x = 600; camera.x = 300; rot = []; window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false;
          const m = window.__spy.filter(s => s.k.startsWith('run8_') || s.k.startsWith('maid_')); const sx = player.x + player.width / 2 - MAID_W / 2, sy = player.y + player.height - MAID_H;
          out.push([m.length ? m[m.length - 1].k : null, rot.length ? +rot[0].toFixed(3) : null, +player.animPhase.toFixed(2)]); }
        CanvasRenderingContext2D.prototype.rotate = real; keys.right = false;
        const dsrc = draw.toString(); return [out, dsrc.includes('-(1 + 1.25 * spd) * Math.abs(Math.sin(player.animPhase * Math.PI / 4))'), dsrc.includes('ctx.rotate(player.facing * (0.04 + 0.05 * spd))')]; }""" % STAGE)
    keys_ = {o[0] for o in bob[0]}
    check('D1 the maid on screen is drawn from her run8 sheet while running', keys_ == {'run8_mara'}, list(keys_))
    check('D1 bob is half the old amplitude (max 2.25 px, was 4.5) on a 4-frame period; lean (2-5 degrees) kept', bob[1] and bob[2] and all(o[1] is not None and 0.03 <= abs(o[1]) <= 0.1 for o in bob[0]), [bob[1], bob[2], bob[0][:4]])
    # the intro run uses the 8-frame cycle too
    intro = await pg.evaluate("""() => { window.__spy = []; window.__spyOn = true; for (let k = 0; k < 8; k++) introDrawMaid(k / 20, 1, null); window.__spyOn = false; return window.__spy.map(s => [s.k, s.r[0]]); }""")
    check('D1 the intro maid runs on the 8-frame cycle (8 consecutive 20 fps ticks = 8 different cells)', len({x[1] for x in intro}) == 8 and all(x[0] == 'run8_mara' for x in intro), intro)
    if SHOTS:
        from PIL import Image, ImageDraw
        rows = []
        for i in range(12):
            crops = await pg.evaluate("""(i) => { selectedMaid = i; (%s)(); const out = []; for (let n = 1; n <= 8; n++) { player.animPhase = n - 1; player.velX = 6; keys.right = false;
                draw(); const sx = Math.round(player.x + player.width / 2 - MAID_W / 2 - camera.x), sy = Math.round(player.y + player.height - MAID_H);
                const t = document.createElement('canvas'); t.width = MAID_W + 30; t.height = MAID_H + 14; t.getContext('2d').drawImage(canvas, (sx - 15) * RES_SX, (sy + WORLD_OY - 8) * RES_SY, (MAID_W + 30) * RES_SX, (MAID_H + 14) * RES_SY, 0, 0, MAID_W + 30, MAID_H + 14);
                out.push(t.toDataURL('image/png')); } return [MAIDS[i].id, out]; }""" % STAGE, i)
            rows.append(crops)
        cw, ch = 95, 144; S = Image.new('RGB', (cw * 8 * 2 + 70, ch * 2 * 12 // 2 + 10), (20, 22, 34))
        sc = 1.4; cw2, ch2 = int(cw * sc), int(ch * sc)
        S = Image.new('RGB', (cw2 * 8 + 70, ch2 * 12 + 20), (20, 22, 34)); d = ImageDraw.Draw(S)
        for r, (mid, cs) in enumerate(rows):
            d.text((4, r * ch2 + ch2 // 2 + 10), mid, fill=(255, 255, 255))
            for k, u in enumerate(cs):
                im = Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGB').resize((cw2, ch2), Image.NEAREST); S.paste(im, (70 + k * cw2, 20 + r * ch2))
        for k in range(8): d.text((70 + k * cw2 + 4, 4), 'run%d' % (k + 1), fill=(255, 220, 120))
        S.save(os.path.join(SHOTS, 'D1_run8_all_12_maids.png'))
        await pg.evaluate("() => { selectedMaid = MAIDS.findIndex(m => m.id === 'mara'); }")
    await ctx.close()
    # in a real folder, mid-run
    ctx, pg, errs2 = await new_page(b, 'folders')
    # (2026-12-15 playtest pass) test-setup fix: the folder's opening can have a gap ~350-450 in, and 45 frames of running sometimes ended mid-fall
    #   ('jump' frame; about 1 run in 6, the same on v0.4.0). A floor plank over the first 1400 units keeps her on the ground; the folder is otherwise real.
    await pg.evaluate("() => { %s freshFolderStart(0, null); %s groundSegments.push({ x: 0, width: 1400 }); keys.right = true; for (let k = 0; k < 45; k++) { update(); player.invulnTimer = 999; } }" % (CLEAN, CLEAN))
    alive = await pg.evaluate("() => [deathState.active, player.onGround, Math.round(player.velX), playerFrameName()]")
    check('D1 in a real folder she is running on the run8 cycle (screenshot state)', alive[0] is False and alive[3].startswith('run'), alive)
    await shot(pg, 'D1_ingame_running_mara.png', "() => { scorePopups.length = 0; milestoneBanner = null; corruption = 0; player.invulnTimer = 0; draw(); }")
    zoom('D1_ingame_running_mara.png', 'D1_ingame_running_mara_zoom.png', (0.0, 0.5, 0.5, 1.0), 2)
    allerrs += errs + errs2; await ctx.close()

# ------------------------------------------------------------------ D4
async def d4(b, allerrs):
    ctx, pg, errs = await new_page(b, 'endless')
    base = await pg.evaluate("""() => [POWERUP_TYPES.slice(), PORT_CHOICES.slice(), PU_INFO.ping, SPU.ping, PING_FRAMES, PING_JUMP_MULT, IMG.powerups.naturalWidth]""")
    check('D4 PING is a power-up type (floppies), the 4th chooser option, gold #ffd640, 4th cell of the 512-wide power-up sheet, 10 s, 90% jump', base[0] == ['magnet', 'shield', 'speed', 'ping', 'cache'] and base[1] == ['magnet', 'shield', 'speed', 'ping', 'cache', 'ram'] and base[2]['col'] == '#ffd640' and base[3] == [384, 0, 128, 128] and base[4] == 600 and abs(base[5] - 0.9) < 1e-9 and base[6] == 512, base)
    try:
        from PIL import Image, ImageChops
        a = Image.open(os.path.join(OLD, 'assets/Spritesheets/spritesheet_powerups.png')).convert('RGBA'); n = Image.open(os.path.join(BUILD, 'assets/Spritesheets/spritesheet_powerups.png')).convert('RGBA')
        check('D4 the WI-FI / FIREWALL / OVERCLOCK icons are pixel-identical to the released sheet', ImageChops.difference(a, n.crop((0, 0, 384, 128))).getbbox() is None, [a.size, n.size])
    except Exception as e:
        check('D4 the WI-FI / FIREWALL / OVERCLOCK icons are pixel-identical to the released sheet', False, repr(e))
    J = """(ping) => { (%s)(); pingTimer = ping ? PING_FRAMES : 0; const log = [];
        keys.jumpPressed = true; keys.jump = true; update(); log.push(['jump1', +player.velY.toFixed(3)]);
        for (let k = 0; k < 12; k++) update();
        keys.jumpPressed = true; update(); log.push(['jump2', +player.velY.toFixed(3), pingRings.length, pingJumpUsed]);
        for (let k = 0; k < 6; k++) update();
        const v = player.velY; keys.jumpPressed = true; update(); log.push(['jump3', +(player.velY - v).toFixed(3), pingRings.length]);
        keys.jump = false; let k = 0; while (!player.onGround && k++ < 300) update(); log.push(['landed', player.onGround, pingJumpUsed]);
        keys.jumpPressed = true; keys.jump = true; update(); for (let k = 0; k < 12; k++) update(); keys.jumpPressed = true; update(); log.push(['again', +player.velY.toFixed(3)]);
        keys.jump = false; k = 0; while (!player.onGround && k++ < 300) update(); return [log, JUMP_VELOCITY, GRAVITY_HOLD, GRAVITY]; }""" % STAGE
    on = await pg.evaluate(J, True); off = await pg.evaluate(J, False)
    jv = on[1]; gh = on[2]; gn = on[3]; L = {x[0]: x for x in on[0]}; Lo = {x[0]: x for x in off[0]}
    # velY is read after the whole update(), i.e. after gravity was added once (GRAVITY_HOLD while the jump key is held)
    check('D4 with PING a mid-air jump press sets the jump to 90% of normal strength (-6.75) and spawns the ping ring', abs(L['jump1'][1] - (jv + gh)) < 1e-6 and abs(L['jump2'][1] - (jv * 0.9 + gh)) < 1e-6 and L['jump2'][2] == 1 and L['jump2'][3] is True, on[0])
    check('D4 only one extra jump per airtime (a third press does nothing)', abs(L['jump3'][1] - (0.0)) < 1.0 and L['jump3'][1] > 0 and L['jump3'][2] <= 1, L['jump3'])
    check('D4 landing gives the PING jump back (works again on the next jump)', L['landed'][1] is True and L['landed'][2] is False and abs(L['again'][1] - (jv * 0.9 + gh)) < 1e-6, [L['landed'], L['again']])
    check('D4 without PING a mid-air press does nothing (single jump as before)', Lo['jump2'][1] > 0 - 4.5 and Lo['jump2'][1] != round(jv * 0.9 + gh, 3) and Lo['jump2'][2] == 0, off[0])
    ledge = await pg.evaluate("""() => { (%s)(); pingTimer = PING_FRAMES; groundSegments.length = 0; groundSegments.push({x:-1000, width: 1700}); player.x = 680; player.velX = 6; keys.right = true;
        let k = 0; while (player.onGround && k++ < 60) update(); keys.right = false; const v0 = player.velY; keys.jumpPressed = true; update(); return [player.onGround, +v0.toFixed(2), +player.velY.toFixed(3)]; }""" % STAGE)
    check('D4 running off a ledge (no ground jump) still allows the one PING jump', ledge[0] is False and abs(ledge[2] - (jv * 0.9 + gn)) < 1e-6, ledge)
    hts = await pg.evaluate("""() => { const peak = (dbl) => { (%s)(); pingTimer = PING_FRAMES; const y0 = player.y; let top = y0; keys.jumpPressed = true; keys.jump = true; update();
          let k = 0, pressed = false; while (k++ < 300) { if (dbl && !pressed && player.velY >= 0) { keys.jumpPressed = true; pressed = true; } update(); top = Math.min(top, player.y); if (player.onGround) break; } keys.jump = false; return Math.round(y0 - top); };
        return [peak(false), peak(true)]; }""" % (STAGE))
    check('D4 the double jump reaches clearly higher than a single jump', hts[1] > hts[0] * 1.5, {'single_px': hts[0], 'double_at_apex_px': hts[1]})
    tm = await pg.evaluate("""() => { (%s)(); collectPowerup({ type: 'ping' }); const a = pingTimer; for (let k = 0; k < 300; k++) update(); const b = pingTimer; collectPowerup({ type: 'ping' }); const c = pingTimer;
        for (let k = 0; k < 600; k++) update(); const d = pingTimer; collectPowerup({ type: 'ping' }); die('test'); const e = pingTimer; return [a, b, c, d, e]; }""" % STAGE)
    check('D4 PING lasts 10 s (600 frames), a re-pickup tops it up to the full 10 s (no stacking), death clears it', tm[0] == 600 and tm[1] == 300 and tm[2] == 600 and tm[3] == 0 and tm[4] == 0, tm)
    rg = await pg.evaluate("""() => { (%s)(); pingTimer = PING_FRAMES; keys.jumpPressed = true; update(); for (let k = 0; k < 10; k++) update(); keys.jumpPressed = true; update();
        const fr = []; for (let k = 0; k < 20; k++) { window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; const r = window.__spy.filter(s => s.k === 'pingRing'); fr.push(r.length ? r[0].r[0] / 192 : -1); update(); }
        return fr; }""" % STAGE)
    seen = [x for x in rg if x >= 0]
    check('D4 the ping ring plays once (cells 0..5 in order, ~0.3 s) and then disappears', seen == sorted(seen) and set(seen) == {0, 1, 2, 3, 4, 5} and rg[-1] == -1, rg)
    hud = await pg.evaluate("""() => { (%s)(); pingTimer = PING_FRAMES; const a = %s.filter(s => s.k === 'pingHud').map(s => [s.r[0] / 128, s.dx, s.dy]); pingTimer = 75; const b = %s.filter(s => s.k === 'pingHud').map(s => s.r[0] / 128);
        pingTimer = 0; const c = %s.filter(s => s.k === 'pingHud').length; return [a, b, c]; }""" % (STAGE, SPYDRAW, SPYDRAW, SPYDRAW))
    check('D4 HUD shows the PING icon + timer while active (full icon at 10 s, drained icon near the end, gone when over)', len(hud[0]) == 1 and hud[0][0][0] == 0 and hud[1] == [7] and hud[2] == 0, hud)
    await pg.evaluate("() => { (%s)(); pingTimer = 360; magnetTimer = 400; }" % STAGE)
    await shot(pg, 'D4_hud_ping_timer.png'); zoom('D4_hud_ping_timer.png', 'D4_hud_ping_timer_zoom.png', (0, 0.03, 0.25, 0.16), 3)
    # chooser
    CH = """() => { (%s)(); usbFound = true; const t = { x: 800, w: 40, h: 60, used: true, via: 'usb', plug: 0, flash: 0, deny: 0 }; terminals.push(t); openPortChoice(t); return [PORT_CHOICES.length, portChoiceRects().map(r => r.k)]; }""" % STAGE
    c1 = await pg.evaluate(CH)
    check('D4 chooser shows 6 options in order 1 WI-FI, 2 FIREWALL, 3 OVERCLOCK, 4 PING, 5 CACHE, 6 RAM BOOST', c1 == [6, ['magnet', 'shield', 'speed', 'ping', 'cache', 'ram']], c1)
    await pg.evaluate("() => { camera.x = 500; player.x = 780; ringCount = 0; scorePopups.length = 0; milestoneBanner = null; corruption = 0; player.invulnTimer = 0; }")
    await shot(pg, 'D4_chooser_4_options.png')
    await pg.keyboard.press('4'); k4 = await pg.evaluate("() => [portChoice === null, pingTimer]")
    check('D4 key 4 picks PING', k4[0] and k4[1] == 600, k4)
    await pg.evaluate(CH); mv = await pg.evaluate("() => { portChoice.sel = PORT_CHOICES.length - 1; portChoiceMove(1); const a = portChoice.sel; portChoiceMove(-1); const b = portChoice.sel; return [a, b]; }")
    check('D4 left / right wraps over all options', mv == [0, 5], mv)
    await pg.evaluate(CH)
    tap = await pg.evaluate("""() => { const r = portChoiceRects()[3]; const R = canvas.getBoundingClientRect();
        const mx = r.x + r.w / 2 - camera.x, my = r.y + r.h / 2 + WORLD_OY; const cx = R.left + mx * R.width / VIEW_W, cy = R.top + my * R.height / VIEW_H; return [cx, cy]; }""")
    await pg.evaluate("([x, y]) => portChoiceTap(x, y)", tap); tp = await pg.evaluate("() => [portChoice === null, pingTimer]")
    check('D4 touch: tapping the PING icon picks PING', tp[0] and tp[1] == 600, [tap, tp])
    auto = await pg.evaluate("""() => { const out = []; for (let n = 0; n < 30; n++) { (%s)(); usbFound = true; shieldActive = 1; magnetTimer = 500; speedBoostTimer = 400;
          const t = { x: 800, w: 40, h: 60, used: true, via: 'usb', plug: 0, flash: 0, deny: 0 }; terminals.push(t); openPortChoice(t); for (let k = 0; k < PORT_CHOICE_FRAMES + 2; k++) updatePortChoice(); out.push(t.granted); }
        (%s)(); shieldActive = 1; magnetTimer = 500; speedBoostTimer = 100; pingTimer = 500; if (typeof cacheState !== 'undefined') cacheState = 'empty'; const low = portPowerupChoice(); return [out, low, PORT_CHOICE_FRAMES]; }""" % (STAGE, STAGE))
    check('D4 3 s auto-pick prefers the one she does not have (PING when she holds the other three, 30 of 30)', all(x == 'ping' for x in auto[0]) and auto[2] == 180, auto[0][:5])
    check('D4 auto-pick with everything held tops up the one closest to running out', auto[1] == 'speed', auto[1])
    miss = await pg.evaluate("""() => { const seen = {}; for (let n = 0; n < 400; n++) { (%s)(); shieldActive = 1; magnetTimer = 1; speedBoostTimer = 1; seen[portPowerupChoice()] = 1; (%s)(); seen['all_' + portPowerupChoice()] = 1; } return Object.keys(seen).sort(); }""" % (STAGE, STAGE))
    check('D4 with nothing held the auto-pick can choose any of the 4 (PING included)', all(('all_' + k) in miss for k in ['magnet', 'shield', 'speed', 'ping']), miss)
    fl = await pg.evaluate("""() => { (%s)(); const n = {}; for (let k = 0; k < 800; k++) { addPickup('floppy', 1000, 300); const p = pickups.pop(); n[p.type] = (n[p.type] || 0) + 1; }
        if (typeof cacheState !== 'undefined') cacheState = 'none'; collectTrackPickup({ kind: 'floppy', type: 'ping', x: 600, y: 300 }); return [n, pingTimer]; }""" % STAGE)
    check('D4 floppies can carry PING (about 1 in 4) and picking one up starts PING', 120 < fl[0].get('ping', 0) < 280 and fl[1] == 600, fl)
    # screenshot: mid-air ping jump with the ring
    await pg.evaluate("() => { (%s)(); pingTimer = PING_FRAMES; keys.jumpPressed = true; update(); for (let k = 0; k < 12; k++) update(); keys.jumpPressed = true; update(); update(); update(); }" % STAGE)
    await shot(pg, 'D4_ping_double_jump_ring.png'); zoom('D4_ping_double_jump_ring.png', 'D4_ping_double_jump_ring_zoom.png', (0.2, 0.25, 0.45, 0.85), 2)
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ D5
GEN = """(args) => { const [n, mode] = args; const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const real = Math.random, out = [];
  for (let i = 0; i < 5; i++) for (let s = 1; s <= n; s++) { Math.random = mul(s * 104729 + i * 7); folderIdx = i; resetWorld(0); usbFound = (s % 2 === 0); bitEra = 0; trackFeaturesOn = true; lastGenX = 0; generateWorld();
    const hz = []; for (const c of corrupts) hz.push([c.x, c.x + c.w, 'corrupt']);
    const segs = groundSegments.slice().sort((a, b) => a.x - b.x);
    for (let k = 0; k < segs.length; k++) { const g = segs[k]; if (g.rot) hz.push([g.x, g.x + g.width, 'rot']); if (g.bridge) hz.push([g.x, g.x + g.width, 'bridge']);
      const nx = segs[k + 1]; if (nx && nx.x > g.x + g.width + 0.5 && !g.bridge && !nx.bridge) hz.push([g.x + g.width, nx.x, 'gap']); }
    for (const e of patrollers.concat(brutes, flyers)) hz.push([Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width), 'virus']);
    const files = cfiles.map(f => { let dmin = 1e9, what = ''; for (const [a, b, w] of hz) { const d = f.x < a ? a - f.x : f.x > b ? f.x - b : 0; if (d < dmin) { dmin = d; what = w; } }
      const seg = segs.find(g => f.x >= g.x && f.x <= g.x + g.width); return { x: f.x, dmin: Math.round(dmin), what, solid: !!seg && !seg.rot && !seg.bridge && !seg.arena, st: f.st, plat: !!f.plat,
        platOk: !f.plat || (world.groundY - f.plat.top >= 160 && !f.plat.virus && platforms.some(p => p === f.plat) && (() => { for (let x = f.plat.x; x <= f.plat.x + f.plat.w; x += 5) if (!groundSegments.some(g => !g.rot && !g.bridge && x >= g.x && x <= g.x + g.width)) return false; return true; })()) }; });
    const ordFiles = files.filter((_, idx) => !cfiles[idx].fanExtra); out.push({ i, s, n: ordFiles.length, files: ordFiles, start: LV().pickupStart, len: curFolder().len, arenaX }); }
  Math.random = real; return out; }"""
async def d5(b, allerrs):
    ctx, pg, errs = await new_page(b, 'folders', maid='kira')   # v0.4.2 A3: Mara-Jade kneels for the repair now (test_v042); the run-on repair is checked on Kira
    g = await pg.evaluate(GEN, [40, 'folders'])
    counts = [r['n'] for r in g]
    check('D5 every generated folder gets 3-5 corrupted files (200 folders: 40 seeds x 5 folders)', all(3 <= c <= 5 for c in counts), {k: counts.count(k) for k in sorted(set(counts))})
    bad_start = [(r['i'], r['s'], f['x']) for r in g for f in r['files'] if f['x'] < r['start'] or f['x'] > r['len'] - 400]
    check('D5 files lie after the opening stretch (pickupStart) and before the trap-free run-up to the boss arena', not bad_start, bad_start[:5])
    # v0.4.6 Pass 2 item 5: corrupted files may sit on clean step-2/3 platforms >= 160 above the floor, so the 160-unit floor clearance applies to floor files;
    #   a platform file must be on a platform still in the world, >= 160 up, with no virus walking on it, and plain floor under that platform
    bad_haz = [(r['i'], r['s'], f) for r in g for f in r['files'] if (not f['plat'] and (not f['solid'] or f['dmin'] < 160)) or not f['platOk']]
    check('D5 never on a hazard or gap, never within 160 units of a trap or virus (independent check of the generated layout)', not bad_haz, bad_haz[:5])
    mind = min([f['dmin'] for r in g for f in r['files'] if not f['plat']] + [160])
    check('D5 closest file-to-hazard distance found', mind >= 160, mind)
    # Endless: same placement rules as the world streams in
    ctx2, pg2, errs2 = await new_page(b, 'endless')
    en = await pg2.evaluate("""() => { resetWorld(0); trackFeaturesOn = true; lastGenX = 0; for (let cx = 0; cx < 90000; cx += 500) { camera.x = cx; generateWorld(); }
        const hz = []; for (const c of corrupts) hz.push([c.x, c.x + c.w]); const segs = groundSegments.slice().sort((a, b) => a.x - b.x);
        for (let k = 0; k < segs.length; k++) { const g = segs[k]; if (g.rot || g.bridge) hz.push([g.x, g.x + g.width]); const nx = segs[k + 1]; if (nx && nx.x > g.x + g.width + 0.5 && !g.bridge && !nx.bridge) hz.push([g.x + g.width, nx.x]); }
        for (const e of patrollers.concat(brutes, flyers)) hz.push([Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width)]);
        const ordCf = cfiles.filter(f => !f.fanExtra); return [ordCf.length, ordCf.map(f => { let d = 1e9; for (const [a, b] of hz) { const q = f.x < a ? a - f.x : f.x > b ? f.x - b : 0; d = Math.min(d, q); } return [Math.round(f.x), Math.round(d), !!f.plat && world.groundY - f.plat.top >= 160 && !f.plat.virus && platforms.includes(f.plat)]; }), PICKUP_START_X]; }""")
    check('D5 Endless also gets corrupted files (about one per 6000-9000 units), with the same 160-unit clearance', 6 <= en[0] <= 16 and all((d >= 160 or okp) and x >= en[2] for x, d, okp in en[1]), [en[0], en[1][:6]])
    allerrs += errs2; await ctx2.close()
    # repair on touch, without stopping
    rp = await pg.evaluate("""() => { (%s)(); keys.right = true; for (let k = 0; k < 60; k++) { update(); camera.x = player.x - 300; } const f = { x: player.x + 400, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f);
        const log = []; let started = -1, done = -1, vmin = 99, s0 = score; const real = Math.random; Math.random = () => 0.9;   // 0.9 -> USB reward
        for (let k = 0; k < 170; k++) { const sPrev = score; update(); camera.x = player.x - 300;   /* C4: 84-frame repair needs a longer run */
          if (started < 0 && f.st === 'repair') started = k; if (started >= 0 && done < 0) vmin = Math.min(vmin, Math.abs(player.velX)); if (done < 0 && f.st === 'clean') { done = k; log.push(score - sPrev); } }
        Math.random = real;   /* v0.4.5: every character kneels for the repair, so she runs on only afterwards; keep Right held until the drop is off-screen */
        for (let k = 0; k < 300 && cfileRewards.length; k++) { update(); camera.x = player.x - 300; }
        keys.right = false;
        return { started, done, frames: done - started, vmin: +vmin.toFixed(2), vrun: RUN_SPEED, jump: log, st: f.st, usbFound, usbCount, rewards: cfileRewards.length }; }""" % STAGE)
    check('D5 v0.4.5: touching a corrupted file starts the repair and every character kneels and wipes, held at speed 0 (was: keeps running)', rp['started'] >= 0 and rp['vmin'] == 0, rp)
    check('D5 the repair animation takes 1.4 s (84 frames; C4 playtest change, was 0.6 s / 36)', rp['frames'] in (83, 84, 85), rp['frames'])
    check('D5 a repaired file gives +100 score', len(rp['jump']) == 1 and 100 <= rp['jump'][0] <= 103, rp['jump'])
    # C3 (playtest 2026-12-15): the reward no longer flies to her. She ran on at full speed, so the stick was left lying behind and lost off-screen
    check('D5/C3 a USB reward she runs past is not auto-collected: no pocket slot, no USB found, and it is gone once off-screen', rp['usbFound'] is False and rp['usbCount'] == 0 and rp['rewards'] == 0, rp)
    fp = await pg.evaluate("""() => { (%s)(); let calls = 0; const orig = noteUsbFound; noteUsbFound = function () { calls++; return orig(); };
        const real = Math.random; const res = [];
        for (const r of [0.1, 0.9]) { cfiles.length = 0; cfileRewards.length = 0; usbFound = false; usbCount = 0; magnetTimer = 0; shieldActive = 0; speedBoostTimer = 0; pingTimer = 0;
          cfiles.push({ x: player.x + player.width / 2, st: 'corrupt', t: 0, ph: 0 }); Math.random = () => r; let atRepair = null;
          for (let k = 0; k < 130; k++) { update(); if (atRepair === null && cfiles[0].st === 'clean') atRepair = [usbFound, cfileRewards.length]; }
          keys.right = true; for (let k = 0; k < 30 && cfileRewards.length; k++) update(); keys.right = false; Math.random = real;   /* v0.4.5: after the wipe she kneels beside the file; she steps onto the lying drop (as v0.4.2 A3 C3) */   /* C4: 84 frames; standing at the file she touches the drop */
          res.push({ r, usbFound, usbCount, timers: [magnetTimer > 0, shieldActive > 0, speedBoostTimer > 0, pingTimer > 0], st: cfiles[0].st, left: cfileRewards.length, atRepair }); }
        const sc = score; for (let k = 0; k < 120; k++) update(); const again = [score - sc, cfileRewards.length, usbCount];
        noteUsbFound = orig; return [res, calls, again]; }""" % STAGE)
    r0, r1 = fp[0]
    check('D5 a floppy reward (roll < 0.5) gives a power-up and no USB', r0['usbFound'] is False and r0['usbCount'] == 0 and any(r0['timers']) and r0['left'] == 0, r0)
    # C3 (playtest 2026-12-15): noteUsbFound() runs only when she actually picks the stick up (here: it drops beside the file she is standing at)
    check('D5 a USB reward (roll >= 0.5), once touched, calls noteUsbFound() and fills a pocket slot', r1['usbFound'] is True and r1['usbCount'] == 1 and fp[1] >= 1, [r1, fp[1]])
    check('D5/C3 the USB unlock waits for the pickup: not yet found the moment the repair finishes (stick still lying there)', r1['atRepair'] == [False, 1], r1['atRepair'])
    check('D5 each file rewards once: standing on a repaired file gives nothing more', fp[2][0] < 100 and fp[2][1] == 0 and fp[2][2] == 1, fp[2])
    st = await pg.evaluate("""() => { (%s)(); let usb = 0, n = 300; for (let k = 0; k < n; k++) { cfiles.length = 0; cfileRewards.length = 0; cfiles.push({ x: player.x, st: 'repair', t: CFILE_REPAIR_FRAMES - 1, ph: 0 }); updateCorruptedFiles(); if (cfileRewards[0].kind === 'usb') usb++; }
        cfileRewards.length = 0; return [usb, n]; }""" % STAGE)
    check('D5 rewards split about 50/50 floppy / USB (300 repairs)', 0.4 <= st[0] / st[1] <= 0.6, st)
    pf = await pg.evaluate("""() => { const n = {}; for (let k = 0; k < 2000; k++) { (%s)(); cfiles.push({ x: player.x, st: 'repair', t: CFILE_REPAIR_FRAMES - 1, ph: 0 }); updateCorruptedFiles(); const r = cfileRewards[0]; if (r.kind === 'floppy') n[r.type] = (n[r.type] || 0) + 1; } return n; }""" % STAGE)
    check('D5 corrupted-file floppies can carry PING (a PING source)', pf.get('ping', 0) > 100, pf)
    dr = await pg.evaluate("""() => { (%s)(); cfiles.push({ x: 900, st: 'corrupt', t: 0, ph: 0 }, { x: 1000, st: 'repair', t: 20, ph: 0 }, { x: 1100, st: 'clean', t: 0, ph: 0 });
        return %s.filter(s => s.k === 'cfile').map(s => [s.r[0] / 128, Math.round(s.dw), Math.round(s.dy + s.dh - world.groundY)]); }""" % (STAGE, SPYDRAW))
    check('D5 drawn at 40 px on the floor: corrupt loop cells 0-2, repair cells 3-6, clean cell 7', len(dr) == 3 and dr[0][0] in (0, 1, 2) and 3 <= dr[1][0] <= 6 and dr[2][0] == 7 and all(x[1] == 40 and x[2] == 0 for x in dr), dr)
    # screenshots in a real folder
    await pg.evaluate("() => { %s freshFolderStart(1, null); %s const f = cfiles[0]; player.x = f.x - 260; player.y = world.groundY - player.height; player.onGround = true; camera.x = player.x - 300; player.invulnTimer = 999; update(); camera.x = f.x - 560; }" % (CLEAN, CLEAN))
    await shot(pg, 'D5_corrupted_file_on_floor.png', "() => { player.invulnTimer = 0; draw(); }"); zoom('D5_corrupted_file_on_floor.png', 'D5_corrupted_file_on_floor_zoom.png', (0.3, 0.55, 0.65, 0.9), 3)
    await pg.evaluate("() => { const f = cfiles[0]; keys.right = true; let k = 0; while (f.st === 'corrupt' && k++ < 200) { update(); player.invulnTimer = 999; camera.x = f.x - 560; } for (let j = 0; j < 14; j++) { update(); player.invulnTimer = 999; camera.x = f.x - 560; } keys.right = false; }")
    await shot(pg, 'D5_repair_in_progress.png', "() => { player.invulnTimer = 0; draw(); }"); zoom('D5_repair_in_progress.png', 'D5_repair_in_progress_zoom.png', (0.3, 0.45, 0.75, 0.9), 2)
    await pg.evaluate("() => { const f = cfiles[0]; const real = Math.random; Math.random = () => 0.2; let k = 0; while (f.st !== 'clean' && k++ < 60) { update(); player.invulnTimer = 999; camera.x = f.x - 560; } Math.random = real; for (let j = 0; j < 6; j++) { update(); camera.x = f.x - 560; } player.velX = 0; }")
    await shot(pg, 'D5_repaired_reward_flying.png', "() => { player.invulnTimer = 0; draw(); }"); zoom('D5_repaired_reward_flying.png', 'D5_repaired_reward_flying_zoom.png', (0.3, 0.4, 0.8, 0.9), 2)
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ D7
NAMES = ['adware', 'trojan', 'macro', 'rootkit', 'mega']
async def d7(b, allerrs):
    ctx, pg, errs = await new_page(b, 'folders')
    sz = await pg.evaluate("() => [IMG.bosses.naturalWidth, IMG.bosses.naturalHeight, BOSSES.map(x => x.hp)]")
    check('D7 boss sprite sheet loaded (1152x960: 5 bosses x 6 frames) and HP stays doubled (20/28/36/44/60)', sz[0] == 1152 and sz[1] == 960 and sz[2] == [20, 28, 36, 44, 60], sz)
    res = []
    for i in range(5):
        r = await pg.evaluate("""(i) => { %s freshFolderStart(i, null); %s const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; player.invulnTimer = 99999;
            for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 99999; }
            patrollers.length = 0; brutes.length = 0; flyers.length = 0; player.x = arenaX + 120; camera.x = arenaX; boss.t = 9999;
            const grab = () => { window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; return window.__spy.filter(s => s.k === 'bosses' || (s.k === 'viruses' && s.dw >= 140)).map(s => [s.k, s.r[0] / 192, s.r[1] / 192, Math.round(s.dw)]); };
            const out = {};
            boss.state = 'idle'; boss.flash = 0; out.idle = grab(); worldClockMs += 334; out.idle2 = grab();
            boss.state = 'dash'; out.move = grab(); worldClockMs += 72; out.move2 = grab();
            boss.state = 'tele'; boss.pat = 'dash'; out.tele = grab();
            boss.state = 'idle'; boss.flash = 6; out.hurt = grab(); boss.flash = 0;
            boss.state = 'stun'; out.stun = grab(); boss.state = 'idle';
            return out; }""" % (CLEAN, CLEAN), i)
        res.append(r)
        if SHOTS:
            await pg.evaluate("() => { boss.state = 'idle'; boss.flash = 0; boss.t = 9999; }")
            await pg.evaluate("() => { scorePopups.length = 0; milestoneBanner = null; corruption = 0; player.invulnTimer = 0; }")
            await shot(pg, 'D7_boss%d_%s_idle.png' % (i + 1, NAMES[i]))
            if i in (0, 4):
                await pg.evaluate("() => { boss.state = 'tele'; boss.pat = 'dash'; boss.t = 20; }"); await shot(pg, 'D7_boss%d_%s_telegraph.png' % (i + 1, NAMES[i]))
                await pg.evaluate("() => { boss.state = 'idle'; boss.flash = 5; }"); await shot(pg, 'D7_boss%d_%s_hurt.png' % (i + 1, NAMES[i])); await pg.evaluate("() => { boss.flash = 0; }")
    def cells(lst): return {(x[1], x[2]) for x in lst if x[0] == 'bosses'}
    ok_rows = all(all(x[0] == 'bosses' and x[2] == i for k in r for x in r[k]) for i, r in enumerate(res))
    check('D7 each boss draws only from its own row of the boss sheet (no tinted brute sprite)', ok_rows, [{k: v[:1] for k, v in r.items()} for r in res][:2])
    ok_frames = all(cells(r['idle']) | cells(r['idle2']) <= {(0, i), (1, i)} and len(cells(r['idle']) | cells(r['idle2'])) == 2 and cells(r['move']) | cells(r['move2']) == {(2, i), (3, i)}
                    and cells(r['tele']) == {(4, i)} and cells(r['hurt']) == {(5, i)} and cells(r['stun']) == {(5, i)} for i, r in enumerate(res))
    check('D7 frames follow the state: idle 1/2, move 1/2 when dashing, telegraph, hurt when hit / stunned', ok_frames, [{k: sorted(cells(v)) for k, v in r.items()} for r in res][:2])
    check('D7 bosses drawn at the old 150 px size (telegraph / stun keep the old squash: 158 / 162 wide)', all(x[3] == 150 for r in res for k, v in r.items() for x in v if k not in ('tele', 'stun')) and all(x[3] in (158, 162) for r in res for k in ('tele', 'stun') for x in r[k]), '')
    dz = await pg.evaluate("""() => { const out = []; for (let i = 0; i < 5; i++) { folderIdx = i; bossPieces.length = 0; const b = { x: 1000, y: world.groundY - BOSS_H, width: BOSS_W, height: BOSS_H, dir: -1, hp: 0 };
          const keepB = burstBits.length; bossDerez(b); out.push([bossPieces.length, [...new Set(bossPieces.map(p => p.img))], [...new Set(bossPieces.map(p => Math.floor(p.sy / 192)))], Math.min(...bossPieces.map(p => p.sx)), Math.max(...bossPieces.map(p => p.sx + p.sw))]); }
        bossPieces.length = 0; burstBits.length = 0; return out; }""")
    check('D7 derez shatters the boss\'s own sprite (its own row, hurt cell 5 of the boss sheet)', all(d[0] == 49 and d[1] == ['bosses'] and d[2] == [i] and d[3] >= 960 - 0.01 and d[4] <= 1152.01 for i, d in enumerate(dz)), dz)
    # derez screenshot (MEGAVIRUS.SYS)
    if SHOTS:
        await pg.evaluate("() => { boss.hp = 1; bossDefeated(); let k = 0; while (!bossPieces.length && k++ < 300) { update(); player.invulnTimer = 999; } for (let j = 0; j < 10; j++) update(); camera.x = arenaX; scorePopups.length = 0; milestoneBanner = null; corruption = 0; player.invulnTimer = 0; }")
        await shot(pg, 'D7_boss5_mega_derez.png')
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ D8
async def d8(b, allerrs):
    ctx, pg, errs = await new_page(b, 'endless')
    bb = await pg.evaluate("""() => { (%s)(); shieldActive = 1; let tongues = 0; const ft = flameTongue; flameTongue = function () { tongues++; return ft.apply(this, arguments); };
        const fr = new Set(); let geo = null; for (let k = 0; k < 12; k++) { const s = %s.filter(s => s.k === 'fwBubble'); s.forEach(x => fr.add(x.r[0] / 256 + ':' + x.r[1] / 256)); geo = s.map(x => [Math.round(x.dw * 10) / 10, +(x.dx + x.dw * 128 / 256).toFixed(1), +(x.dy + x.dh * 150 / 256).toFixed(1), +x.a.toFixed(2)]);
          const t = performance.now(); while (performance.now() - t < 40) {} }
        flameTongue = ft; return [geo, [...fr], tongues, player.x + player.width / 2, player.y + player.height, IMG.fwBubble.naturalWidth]; }""" % (STAGE, SPYDRAW))
    geo, frs, tongues, cx, feet, iw = bb
    diam = geo[0][0] * 188 / 256 if geo else 0
    check('D8 FIREWALL draws the fire-bubble sprite loop (row 0 cells) instead of the flame tongues', iw == 2048 and tongues == 0 and len(geo) == 2 and all(f.endswith(':0') for f in frs) and len(frs) >= 3, [frs, tongues])
    check('D8 bubble is ~95 px across on screen (Master\'s size decision, not 160) and centred on her body ~38 px above her feet', 93 <= diam <= 97 and abs(geo[0][1] - cx) < 0.6 and abs(geo[0][2] - (feet - 38)) < 0.6, {'diameter_px': round(diam, 1), 'geo': geo, 'cx': cx, 'feet': feet})
    check('D8 drawn behind her at full alpha with a faint front pass (0.3)', geo and geo[0][3] == 1 and geo[1][3] == 0.3, geo)
    await shot(pg, 'D8_fire_bubble_on_maid.png'); zoom('D8_fire_bubble_on_maid.png', 'D8_fire_bubble_on_maid_zoom.png', (0.24, 0.6, 0.43, 0.95), 4)
    pop = await pg.evaluate("""() => { (%s)(); shieldActive = 1; const out = { grace: [], pop: [] };
        const e = { x: player.x + 200, y: world.groundY - 30, width: 30, height: 30, minX: 0, maxX: 99999, speed: 0, dir: 1 };
        die('virus'); out.after = [shieldActive, deathState.active, player.invulnTimer, GRACE_FRAMES];
        for (let k = 0; k < 30; k++) { const s = %s; const p = s.filter(x => x.k === 'fwBubble'); out.pop.push(p.length ? p[0].r[0] / 256 + ':' + p[0].r[1] / 256 : '-');
          const m = s.filter(x => x.k.startsWith('maid_') || x.k.startsWith('run8_')); out.grace.push(m.length ? +m[0].a.toFixed(2) : null); update(); }
        die('virus'); out.second = deathState.active; return out; }""" % (STAGE, SPYDRAW))
    popc = [x for x in pop['pop'] if x != '-']
    check('D8 breaking FIREWALL plays the pop (row 1 cells 0..5 once, ~0.4 s) and the bubble is gone afterwards', popc == sorted(popc) and {c.split(':')[0] for c in popc} == {'0', '1', '2', '3', '4', '5'} and all(c.endswith(':1') for c in popc) and pop['pop'][-1] == '-', pop['pop'])
    check('D8 gameplay unchanged: the break uses up FIREWALL, she survives, 1 s grace (60 frames) during which a second hit does nothing', pop['after'][0] == 0 and pop['after'][1] is False and pop['after'][2] == 60 and pop['after'][3] == 60 and pop['second'] is False, pop['after'])
    check('D8 the 1 s grace flicker is kept (maid alternates 1.0 / 0.35 alpha every 4 frames)', 0.35 in pop['grace'] and 1 in pop['grace'], pop['grace'])
    await pg.evaluate("() => { (%s)(); shieldActive = 1; die('virus'); for (let k = 0; k < 9; k++) { update(); draw(); } }" % STAGE)
    await shot(pg, 'D8_fire_bubble_pop.png'); zoom('D8_fire_bubble_pop.png', 'D8_fire_bubble_pop_zoom.png', (0.24, 0.6, 0.43, 0.95), 4)
    await pg.evaluate("() => { for (let k = 0; k < 22; k++) { update(); draw(); } while (!((player.invulnTimer >> 2) & 1)) { update(); draw(); } }")   # the pop advances per drawn frame
    await shot(pg, 'D8_grace_flicker_after_pop.png'); zoom('D8_grace_flicker_after_pop.png', 'D8_grace_flicker_after_pop_zoom.png', (0.24, 0.6, 0.43, 0.95), 4)
    allerrs += errs; await ctx.close()

asyncio.run(main())
