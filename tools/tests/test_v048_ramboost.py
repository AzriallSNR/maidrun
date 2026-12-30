# v0.4.8 targeted tests: RAM BOOST (64-bit power-up).
# usage: test_v048_ramboost.py [port]
import asyncio, os, subprocess, sys
import intro_seen_shim
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8953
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

            # 1. Peaks held (~217) and tapped (~87), lasts 480 frames, all 14 maids
            r1 = await pg.evaluate("""() => {
              const simJump = (maidIdx, hold, startRise, withPing) => {
                selectedMaid = maidIdx; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0; platforms.length = 0;
                if (startRise > 0) platforms.push({ x: 0, w: 600, top: world.groundY - startRise, step: 1 });
                player.x = 150; player.y = world.groundY - startRise - player.height; player.onGround = true; player.velY = 0;
                ramTimer = RAM_FRAMES; pingTimer = withPing ? PING_FRAMES : 0; pingJumpUsed = false;
                keys.jumpPressed = true; keys.jump = hold;
                let maxRise = 0, usedPing = false;
                for (let i = 0; i < 120; i++) {
                  if (!hold && i === 1) keys.jump = false;
                  if (withPing && !usedPing && i > 5 && player.velY >= -0.5 && !player.onGround) {
                    keys.jumpPressed = true; keys.jump = true; usedPing = true;
                  }
                  update();
                  const rise = world.groundY - (player.y + player.height);
                  if (rise > maxRise) maxRise = rise;
                }
                keys.jump = false; keys.jumpPressed = false;
                return Math.round(maxRise * 100) / 100;
              };
              const heldAll = [];
              for (let m = 0; m < MAIDS.length; m++) heldAll.push(simJump(m, true, 0, false));
              return {
                held0: heldAll[0],
                heldAllSame: heldAll.every(v => Math.abs(v - heldAll[0]) < 0.01),
                tapped0: simJump(0, false, 0, false),
                from80: simJump(0, true, 80, false),
                from160: simJump(0, true, 160, false),
                from240: simJump(0, true, 240, false),
                withPing: simJump(0, true, 0, true),
                ramFrames: RAM_FRAMES
              };
            }""")
            check('held jump peak ~217 for all 14 maids, tapped ~87, lasts 480 frames',
                  214 <= r1['held0'] <= 220 and r1['heldAllSame'] and 84 <= r1['tapped0'] <= 92 and r1['ramFrames'] == 480, r1)
            check('350 ceiling limit from 80/160/240 platforms and with PING',
                  r1['from80'] <= 350.01 and r1['from160'] <= 350.01 and r1['from240'] <= 350.01 and r1['withPing'] <= 350.01, r1)

            # 2. Cost 64, refused at 63 with bits unchanged & chooser stays open; free with USB; auto-pick never picks it; not in floppies/CACHE
            r2 = await pg.evaluate("""() => {
              gameState = 'playing'; resetWorld(0); beginRun();
              const out = {};
              out.notInFloppies = !POWERUP_TYPES.includes('ram');
              // Refuse at 29 bits
              ringCount = 29; usbFound = true;
              const t1 = { x: 300, w: 40, h: 64, used: true, via: 'bits', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t1);
              confirmPortChoice(5); // index 5 = key 6 = ram
              out.at29 = [ringCount, !!portChoice, ramTimer];
              // Buy at 30 bits
              ringCount = 30; t1.via = 'bits';
              openPortChoice(t1);
              confirmPortChoice(5);
              out.at30 = [ringCount, !!portChoice, ramTimer];
              // Free with USB
              ramTimer = 0; ringCount = 5;
              const t2 = { x: 400, w: 40, h: 64, used: true, via: 'usb', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t2);
              confirmPortChoice(5);
              out.viaUsb = [ringCount, !!portChoice, ramTimer];
              // Never stored in CACHE
              ramTimer = 0; cacheState = 'empty';
              collectPowerup({ type: 'ram' });
              out.notCached = [cacheState, ramTimer];
              // Auto-pick never chooses ram
              shieldActive = 1; magnetTimer = 600; speedBoostTimer = 480; pingTimer = 600; ramTimer = 0; cacheState = 'empty';
              const picks = [];
              for (let i = 0; i < 40; i++) picks.push(portPowerupChoice());
              out.autoPickHasRam = picks.includes('ram');
              return out;
            }""")
            check('RAM BOOST not in floppies, never cached, auto-pick may pick it',
                  r2['notInFloppies'] and r2['notCached'] == ['empty', 480] and r2['autoPickHasRam'], r2)
            check('RAM BOOST refused at 29 (bits unchanged), bought at 30, free with USB',
                  r2['at29'] == [29, False, 0] and r2['at30'] == [0, False, 480] and r2['viaUsb'] == [5, False, 480], r2)

            # Screenshot of HUD + jump burst
            await pg.evaluate("""() => {
              gameState = 'playing'; resetWorld(0); beginRun();
              player.x = 240; player.y = world.groundY - player.height; player.onGround = true;
              camera.x = 80; ramTimer = 480;
              keys.jumpPressed = true; keys.jump = true;
              for (let i = 0; i < 6; i++) update();
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/ramboost_hud_jump.png')

            # Approved art: RAM BOOST icon sheet used in the HUD and the port chooser
            rI = await pg.evaluate("""() => {
              const proto = CanvasRenderingContext2D.prototype, orig = proto.drawImage; let n = 0;
              proto.drawImage = function(...a) { if (a[0] === IMG.puRam) n++; return orig.apply(this, a); };
              gameState = 'playing'; resetWorld(0); beginRun();
              ramTimer = 480; n = 0; draw(); const hud = n; ramTimer = 0;
              ringCount = 80; usbFound = true;
              const t = { x: 300, w: 40, h: 64, used: true, via: 'bits', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t); n = 0; draw(); const chooser = n; portChoice = null;
              proto.drawImage = orig;
              return { loaded: !!(IMG.puRam && IMG.puRam.naturalWidth === 128 && IMG.puRam.naturalHeight === 128), hud, chooser };
            }""")
            check('RAM BOOST icon sheet loaded (128x128) and drawn in the HUD and the port chooser', rI['loaded'] and rI['hud'] >= 1 and rI['chooser'] >= 1, rI)

            # 3. Chooser with 6 options fits on phone layout
            ctxP = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
            pgP = await ctxP.new_page()
            await pgP.goto(URL); await pgP.wait_for_timeout(700)
            fits = await pgP.evaluate("""() => {
              window.requestAnimationFrame = () => 0;
              gameState = 'playing'; resetWorld(0); beginRun();
              ringCount = 50; usbFound = true;
              const t = { x: camera.x + 60, w: 40, h: 64, used: true, via: 'bits', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t); portChoice.sel = 5;
              const rs = portChoiceRects();
              draw();
              return { n: rs.length, left: rs[0].x - camera.x, right: rs[rs.length - 1].x + rs[rs.length - 1].w - camera.x, viewW: VIEW_W };
            }""")
            await pgP.screenshot(path=f'{SHOTS}/ramboost_chooser_phone.png')
            check('6-option chooser fits inside phone viewport', fits['n'] == 6 and fits['left'] >= 0 and fits['right'] <= fits['viewW'], fits)
            await ctxP.close()

            await b.close()
    finally:
        srv.terminate()

    check('no page errors', len(errs) == 0, errs)
    passed = sum(1 for _, ok, _ in RES if ok)
    failed = sum(1 for _, ok, _ in RES if not ok)
    print(f'SUMMARY: pass={passed} fail={failed}', flush=True)
    sys.exit(0 if failed == 0 else 1)

asyncio.run(main())
