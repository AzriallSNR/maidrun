import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8991
async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.7)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))
            for vw, vh in [(667, 375), (740, 360)]:
                ctx = await b.new_context(viewport={'width': vw, 'height': vh}, has_touch=True, is_mobile=True)
                pg = await ctx.new_page(); errs = []
                pg.on('pageerror', lambda e: errs.append(str(e)))
                await pg.add_init_script("localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunStartAsked','1');localStorage.setItem('maidrunMaid','mara');localStorage.setItem('maidrunMode','folders');")
                await pg.goto(f'http://127.0.0.1:{PORT}/')
                await pg.wait_for_timeout(350)
                await pg.evaluate("""() => {
                  gameState = 'playing'; resetWorld(0); beginRun(); fadeState.active = false;
                  document.getElementById('touchControls')?.classList.add('on');
                  if (typeof tcShow === 'function') tcShow();
                  update(); draw();
                }""")
                await pg.wait_for_timeout(150)
                res = await pg.evaluate("""() => {
                  const cv = document.getElementById('game').getBoundingClientRect();
                  const floorScreenY = WORLD_OY + world.groundY;
                  const floorCssY = cv.top + (floorScreenY / VIEW_H) * cv.height;
                  const feetCssY = cv.top + ((WORLD_OY + camLift + player.y + player.height) / VIEW_H) * cv.height;
                  const btns = Array.from(document.querySelectorAll('#touchControls button, .tc-btn')).filter(el => {
                    const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0;
                  });
                  const minBtnTop = btns.length ? Math.min(...btns.map(el => el.getBoundingClientRect().top)) : 9999;
                  return { floorScreenY, floorCssY: +floorCssY.toFixed(1), feetCssY: +feetCssY.toFixed(1), minBtnTop: +minBtnTop.toFixed(1), btnCount: btns.length, clearanceCss: +(minBtnTop - feetCssY).toFixed(1) };
                }""")
                check(f"{vw}x{vh}: floor top at 420", res['floorScreenY'] == 420, res)
                check(f"{vw}x{vh}: touch buttons visible & strictly below feet", res['btnCount'] >= 4 and res['minBtnTop'] > res['feetCssY'], res)
                check(f"{vw}x{vh}: no page errors", len(errs) == 0, errs)
                await ctx.close()

            # Check Endless mode also has floor top 420 and keeps pits/bridges/rot
            ctx = await b.new_context(viewport={'width': 1280, 'height': 720})
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script("localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunStartAsked','1');localStorage.setItem('maidrunMaid','mara');localStorage.setItem('maidrunMode','endless');")
            await pg.goto(f'http://127.0.0.1:{PORT}/')
            await pg.wait_for_timeout(350)
            eres = await pg.evaluate("""() => {
              gameMode = 'endless'; gameState = 'playing'; resetWorld(0); beginRun(); fadeState.active = false;
              camera.x = 12000; generateWorld();
              let pits = 0;
              for (let i = 0; i + 1 < groundSegments.length; i++) {
                const g = groundSegments[i], n = groundSegments[i+1];
                if (!g.bridge && !n.bridge && n.x > g.x + g.width + 0.01) pits++;
              }
              return { floorScreenY: WORLD_OY + world.groundY, pits, hills: hills.length };
            }""")
            check("Endless: floor top at 420, keeps pits, 0 hills", eres['floorScreenY'] == 420 and eres['pits'] > 0 and eres['hills'] == 0, eres)
            check("Endless: no page errors", len(errs) == 0, errs)
            await ctx.close()
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
