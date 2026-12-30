import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8982
async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.7)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))
            ctx = await b.new_context(viewport={'width': 1280, 'height': 720})
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script("localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunStartAsked','1');localStorage.setItem('maidrunMaid','mara');localStorage.setItem('maidrunMode','folders');")
            await pg.goto(f'http://127.0.0.1:{PORT}/')
            await pg.wait_for_timeout(600)
            res = await pg.evaluate("""() => {
              gameMode = 'folders'; gameState = 'playing'; beginRun(); folderIdx = 0; resetWorld(0); generateWorld(); fadeState.active = false;
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              const z = zipLines[0];
              if (!z) return { err: 'no zip line in Desktop' };

              // 1. Jump from +160 launch platform while HOLDING JUMP through grab -> grabs and does NOT instantly release
              const launchP = platforms.find(p => p.zip && p.step === 2 && Math.abs(p.x + p.w - z.x0) < 2);
              player.x = z.x0 - 50; player.y = launchP.top - player.height; player.velX = 10; player.velY = 0; player.onGround = true; player.facing = 1;
              keys.right = true; keys.jump = true; keys.jumpPressed = true;
              let grabbedAt = -1, rideFrames = 0, dxs = [], feetBelow = [], attackBlocked = true, shotBlocked = true;
              ringCount = 20;
              for (let f = 0; f < 80; f++) {
                const px0 = player.x;
                if (zip.active && rideFrames === 3) {
                  keys.attackPressed = true;
                  const shotsBefore = homingRings.length;
                  fireHomingRing();
                  if (homingRings.length > shotsBefore) shotBlocked = false;
                }
                update();
                if (zip.active) {
                  if (grabbedAt < 0) grabbedAt = f;
                  if (attackState.active) attackBlocked = false;
                  rideFrames++;
                  if (rideFrames > 1) {
                    dxs.push(+(player.x - px0).toFixed(2));
                    const cy = zipCableY(z, player.x + player.width / 2);
                    feetBelow.push(+((player.y + player.height) - cy).toFixed(1));
                  }
                } else if (grabbedAt >= 0) {
                  break; // auto-released at end
                }
              }
              const autoReleaseVelX = +player.velX.toFixed(2);
              const autoReleaseCool = zip.cool;
              keys.right = false; keys.jump = false;

              // 2. JUMP release gives velY = -6, velX = 10, cool = 30, no re-grab during cool
              zip.cool = 0;
              player.x = z.x0 + 40; player.y = zipCableY(z, z.x0 + 40 + player.width / 2); player.velX = 10; player.velY = -1; player.onGround = false;
              update(); // grab
              const grabbed2 = zip.active;
              update(); // 1 ride frame
              keys.jumpPressed = true;
              update(); // jump release
              const jumpRel = { released: !zip.active, velY: +player.velY.toFixed(2), velX: +player.velX.toFixed(2), cool: zip.cool };
              // Immediately try to re-grab while cool > 0
              player.y = zipCableY(z, player.x + player.width / 2);
              update();
              const noRegrab = !zip.active;

              // 3. Down/S (and touch SLIDE) drops her with velY = 0, velX = 10
              zip.cool = 0;
              player.x = z.x0 + 40; player.y = zipCableY(z, z.x0 + 40 + player.width / 2); player.velX = 10; player.velY = -1; player.onGround = false;
              update(); update();
              document.getElementById('touchSlide').dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
              update();
              const dropRel = { released: !zip.active, velY: +player.velY.toFixed(2), velX: +player.velX.toFixed(2) };
              document.getElementById('touchSlide').dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));

              // 4. Respawn clears zip ride state
              zip.cool = 0; zip.active = true; zip.idx = 0;
              respawn();
              const respawnClean = !zip.active && zip.idx === -1 && zip.cool === 0;

              // 5. All 14 zip poses loaded and have ZIP_POINTS entries
              const loadedZips = MAIDS.filter(m => IMG['zip_' + m.id] && IMG['zip_' + m.id].complete && IMG['zip_' + m.id].naturalWidth === 160 && ZIP_POINTS[m.id]).length;

              return {
                nZips: zipLines.length, grabbedAt, rideFrames,
                speedOk: dxs.length > 10 && dxs.every(d => Math.abs(d - 13) < 0.01),
                feetOk: feetBelow.length > 10 && feetBelow.every(d => Math.abs(d - 90) < 0.5),
                attackBlocked, shotBlocked, autoReleaseVelX, autoReleaseCool,
                grabbed2, jumpRel, noRegrab, dropRel, respawnClean, loadedZips
              };
            }""")
            check("2 zip lines in Desktop & all 14 zip poses loaded", res['nZips'] == 2 and res['loadedZips'] == 14, {'nZips': res['nZips'], 'loadedZips': res['loadedZips']})
            check("Holding JUMP through grab rides whole cable at speed 13, feet ~90 below, auto-releases at end (velX 10)", res['grabbedAt'] >= 0 and res['rideFrames'] >= 35 and res['speedOk'] and res['feetOk'] and res['autoReleaseVelX'] == 10 and res['autoReleaseCool'] == 30, res)
            check("No punching or shooting while riding", res['attackBlocked'] and res['shotBlocked'], {'attackBlocked': res['attackBlocked'], 'shotBlocked': res['shotBlocked']})
            check("JUMP releases (velY -6, velX 10, 30f no re-grab) and touch SLIDE/Down drops (velY 0, velX 10)", res['grabbed2'] and res['jumpRel']['released'] and res['jumpRel']['velY'] == -6 and res['jumpRel']['velX'] == 10 and res['noRegrab'] and res['dropRel']['released'] and res['dropRel']['velY'] == 0 and res['dropRel']['velX'] == 10, {'jumpRel': res['jumpRel'], 'noRegrab': res['noRegrab'], 'dropRel': res['dropRel']})
            check("Respawn clears zip state & no page errors", res['respawnClean'] and len(errs) == 0, {'respawnClean': res['respawnClean'], 'errs': errs})
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
