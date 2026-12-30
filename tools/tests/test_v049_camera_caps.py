import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8992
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
            await pg.wait_for_timeout(350)
            res = await pg.evaluate("""() => {
              gameState = 'playing'; folderIdx = 0; resetWorld(0); beginRun(); fadeState.active = false;
              const caps = { RAM_MAX_RISE, FAN_MAX_RISE };
              // Test RAM BOOST cap
              ramTimer = 400; ramJumpActive = true; fanFlight = false;
              player.x = 300; player.y = world.groundY - RAM_MAX_RISE - player.height - 40; player.velY = -10; player.onGround = false;
              keys.jump = true;
              update(); draw();
              const ramFeet = player.y + player.height;
              const ramSpriteTopScreen = WORLD_OY + camLift + (ramFeet - MAID_H);
              const ramLift = camLift;
              // Sample top & bottom rows of canvas for any empty/transparent gap
              const g = document.getElementById('game').getContext('2d');
              const w = g.canvas.width, h = g.canvas.height;
              const topRow = g.getImageData(0, 2, w, 1).data;
              const botRow = g.getImageData(0, h - 3, w, 1).data;
              let topAlphaMin = 255, botAlphaMin = 255;
              for (let i = 3; i < topRow.length; i += 4) { if (topRow[i] < topAlphaMin) topAlphaMin = topRow[i]; }
              for (let i = 3; i < botRow.length; i += 4) { if (botRow[i] < botAlphaMin) botAlphaMin = botRow[i]; }

              // Test FAN cap
              ramTimer = 0; ramJumpActive = false; fanFlight = true;
              player.y = world.groundY - FAN_MAX_RISE - player.height - 40; player.velY = -15; player.onGround = false;
              update(); draw();
              const fanFeet = player.y + player.height;
              const fanSpriteTopScreen = WORLD_OY + camLift + (fanFeet - MAID_H);
              const fanLift = camLift;

              // Test smooth return to 0 on base floor
              keys.jump = false; fanFlight = false;
              player.y = world.groundY - player.height; player.velY = 0; player.onGround = true;
              const liftBefore = camLift;
              for (let k = 0; k < 5; k++) update();
              const liftAfter5 = camLift;
              return { caps, ramRise: +(world.groundY - ramFeet).toFixed(1), ramSpriteTopScreen: +ramSpriteTopScreen.toFixed(1), ramLift: +ramLift.toFixed(1),
                       fanRise: +(world.groundY - fanFeet).toFixed(1), fanSpriteTopScreen: +fanSpriteTopScreen.toFixed(1), fanLift: +fanLift.toFixed(1),
                       liftBefore: +liftBefore.toFixed(1), liftAfter5: +liftAfter5.toFixed(1), topAlphaMin, botAlphaMin };
            }""")
            check("Rise caps updated: RAM 420, FAN 360", res['caps']['RAM_MAX_RISE'] == 420 and res['caps']['FAN_MAX_RISE'] == 360, res['caps'])
            check("RAM cap holds at 420 and sprite top >= 40", res['ramRise'] <= 420.1 and res['ramSpriteTopScreen'] >= 39.9 and res['ramLift'] <= 200, res)
            check("FAN cap holds at 360 and sprite top >= 40", res['fanRise'] <= 360.1 and res['fanSpriteTopScreen'] >= 39.9 and res['fanLift'] <= 200, res)
            check("Camera eases back down smoothly on base floor", res['liftAfter5'] < res['liftBefore'] and res['liftAfter5'] > 0, res)
            check("No empty gap at top or bottom of canvas when lifted", res['topAlphaMin'] == 255 and res['botAlphaMin'] == 255, res)
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
