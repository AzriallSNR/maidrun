# v0.4.8 targeted tests: CACHE power-up.
# usage: test_v048_cache.py [port]
import asyncio, os, subprocess, sys
import intro_seen_shim
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8952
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

            # 1. Empty cache stores next power-up; full cache uses next immediately & preserves stored; V releases; FIREWALL HAVE guard
            r1 = await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
              const out = {};
              out.types = POWERUP_TYPES.slice();
              out.vWhenNone = releaseCache();
              collectPowerup({ type: 'cache' });
              out.afterCache = cacheState;
              out.vWhenEmpty = releaseCache();
              collectPowerup({ type: 'magnet' });
              out.afterMagnet = [cacheState, magnetTimer];
              collectPowerup({ type: 'speed' });
              out.afterSpeedWhileFull = [cacheState, speedBoostTimer];
              // release stored magnet
              out.released = releaseCache();
              out.afterRelease = [cacheState, magnetTimer];
              // store shield, arm shield, try to release -> HAVE, kept stored
              collectPowerup({ type: 'shield' });
              shieldActive = 1;
              out.releaseShieldWhileArmed = releaseCache();
              out.stillShield = cacheState;
              return out;
            }""")
            check('POWERUP_TYPES has 5 types including cache', len(r1['types']) == 5 and 'cache' in r1['types'], r1['types'])
            check('V does nothing when none or empty', not r1['vWhenNone'] and not r1['vWhenEmpty'])
            check('empty cache stores magnet instead of using it', r1['afterMagnet'] == ['magnet', 0], r1['afterMagnet'])
            check('full cache uses speed immediately and keeps magnet stored', r1['afterSpeedWhileFull'][0] == 'magnet' and r1['afterSpeedWhileFull'][1] > 0, r1['afterSpeedWhileFull'])
            check('releaseCache activates magnet with normal timer and empties cache', r1['released'] and r1['afterRelease'][0] == 'empty' and r1['afterRelease'][1] == 600, r1['afterRelease'])
            check('releasing FIREWALL while armed keeps it stored (HAVE)', not r1['releaseShieldWhileArmed'] and r1['stillShield'] == 'shield')

            # Screenshots: CACHE HUD empty & full
            await pg.evaluate("cacheState = 'empty'; draw();")
            await pg.screenshot(path=f'{SHOTS}/cache_hud_empty.png')
            await pg.evaluate("cacheState = 'ping'; draw();")
            await pg.screenshot(path=f'{SHOTS}/cache_hud_full.png')

            # Approved art: CACHE icon sheet used in the HUD and the port chooser
            rI = await pg.evaluate("""() => {
              const proto = CanvasRenderingContext2D.prototype, orig = proto.drawImage; let n = 0;
              proto.drawImage = function(...a) { if (a[0] === IMG.puCache) n++; return orig.apply(this, a); };
              gameState = 'playing'; resetWorld(0); beginRun();
              cacheState = 'ping'; n = 0; draw(); const hud = n;
              ringCount = 50; usbFound = true;
              const t = { x: 300, w: 40, h: 64, used: true, via: 'bits', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t); n = 0; draw(); const chooser = n; portChoice = null;
              proto.drawImage = orig;
              return { loaded: !!(IMG.puCache && IMG.puCache.naturalWidth === 128 && IMG.puCache.naturalHeight === 128), hud, chooser };
            }""")
            check('CACHE icon sheet loaded (128x128) and drawn in the HUD and the port chooser', rI['loaded'] and rI['hud'] >= 1 and rI['chooser'] >= 1, rI)

            # 2. Port chooser key 5 picks CACHE
            r2 = await pg.evaluate("""() => {
              gameState = 'playing'; resetWorld(0); beginRun();
              ringCount = 50; usbFound = true;
              const t = { x: 300, w: 40, h: 64, used: true, via: 'bits', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t);
              confirmPortChoice(4); // index 4 = key 5 = cache
              return { cacheState, ringCount, portChoice };
            }""")
            check('port chooser option 5 picks CACHE for 30 bits', r2['cacheState'] == 'empty' and r2['ringCount'] == 20 and r2['portChoice'] is None, r2)

            # 3. Death clears; save retry restores; retry folder & next folder clear
            r3 = await pg.evaluate("""() => {
              gameState = 'playing'; resetWorld(0); beginRun(); setupFolder(0, null);
              cacheState = 'ping';
              const snap = ckptSnapshot();
              die('trap');
              const afterDie = cacheState;
              checkpoints.push({ snap, x: 500, active: true, spin: 0, order: 1 }); ckptLast = checkpoints.length - 1;
              saveRetry();
              const afterRestore = cacheState;
              setupFolder(1, takeCarry());
              const afterNextFolder = cacheState;
              return { afterDie, afterRestore, afterNextFolder };
            }""")
            check('death clears cache, save retry restores, next folder clears',
                  r3['afterDie'] == 'none' and r3['afterRestore'] == 'ping' and r3['afterNextFolder'] == 'none', r3)

            # 4. Touch CACHE button appears only when full and releases
            ctxT = await b.new_context(viewport={'width': 667, 'height': 375}, has_touch=True, is_mobile=True)
            pgT = await ctxT.new_page()
            await pgT.goto(URL); await pgT.wait_for_timeout(700)
            await pgT.evaluate("window.requestAnimationFrame = () => 0; gameState = 'playing'; resetWorld(0); beginRun(); document.getElementById('touchControls').classList.add('show'); cacheState = 'empty'; draw();")
            disp_empty = await pgT.evaluate("document.getElementById('touchCache').style.display")
            await pgT.evaluate("cacheState = 'magnet'; draw();")
            disp_full = await pgT.evaluate("document.getElementById('touchCache').style.display")
            await pgT.screenshot(path=f'{SHOTS}/cache_touch_button.png')
            await pgT.tap('#touchCache')
            after_tap = await pgT.evaluate("[cacheState, magnetTimer > 0]")
            check('touch CACHE button hidden when empty, shown when full, tap releases',
                  disp_empty == 'none' and disp_full == '' and after_tap == ['empty', True], [disp_empty, disp_full, after_tap])
            await ctxT.close()

            await b.close()
    finally:
        srv.terminate()

    check('no page errors', len(errs) == 0, errs)
    passed = sum(1 for _, ok, _ in RES if ok)
    failed = sum(1 for _, ok, _ in RES if not ok)
    print(f'SUMMARY: pass={passed} fail={failed}', flush=True)
    sys.exit(0 if failed == 0 else 1)

asyncio.run(main())
