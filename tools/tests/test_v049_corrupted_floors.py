import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8994
async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.7)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))
            ctx = await b.new_context(viewport={'width': 1280, 'height': 720})
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script("localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunStartAsked','1');localStorage.setItem('maidrunMaid','aria');localStorage.setItem('maidrunMode','folders');")
            await pg.goto(f'http://127.0.0.1:{PORT}/')
            await pg.wait_for_timeout(350)
            res = await pg.evaluate("""() => {
              // Use Aria (whose skip perk is +16) to verify no perk changes the +20
              selectedMaid = MAIDS.findIndex(m => m.id === 'aria');
              gameMode = 'folders'; gameState = 'playing'; folderIdx = 0; resetWorld(0); beginRun(); fadeState.active = false;
              const k = checkpoints[0];
              // Activate save gate before touching any patch
              activateCkpt(k);
              const c = corrupts.find(x => x.x > k.x + 100);
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              shieldActive = 1; player.invulnTimer = 60; player.hurtTimer = 30; corruption = 0;
              player.x = c.x + 10; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true;
              update();
              const corr1 = Math.round(corruption * 10) / 10;
              const shieldAfter = shieldActive;
              const spent1 = c.spent;
              const dead1 = deathState.active;
              const hasPopup = scorePopups.some(p => p.text === '+20% CORRUPTION');
              // Stand on it & walk back: must not repeat
              for (let i = 0; i < 10; i++) update();
              const corrStay = Math.round(corruption * 10) / 10;
              player.x = c.x - 60; update();
              player.x = c.x + 10; update();
              const corrBack = Math.round(corruption * 10) / 10;
              // RETRY FROM SAVE must re-arm c
              saveRetry(); fadeState.active = false;
              const spentAfterSaveRetry = c.spent;
              const corrAfterSaveRetry = Math.round(corruption * 10) / 10;
              // Touch again after respawn -> +20 again
              player.x = c.x + 10; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true;
              update();
              const corrRetouch = Math.round(corruption * 10) / 10;

              // Endless mode: touching corrupts is still fatal (FIREWALL blocks it)
              gameMode = 'endless'; resetWorld(0); beginRun(); fadeState.active = false;
              corrupts.push({ x: 300, w: 80, seed: 1 });
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              shieldActive = 1; player.x = 320; player.y = world.groundY - player.height; player.onGround = true;
              update();
              const endlessShieldBroken = shieldActive === 0 && !deathState.active;
              player.invulnTimer = 0; player.hurtTimer = 0;
              update();
              const endlessFatal = deathState.active;
              return { corr1, shieldAfter, spent1, dead1, hasPopup, corrStay, corrBack, spentAfterSaveRetry, corrAfterSaveRetry, corrRetouch, endlessShieldBroken, endlessFatal };
            }""")
            check("Folders: +20 once (Aria perk ignored), FIREWALL kept, grace ignored, popup shown", res['corr1'] >= 19.8 and res['corr1'] <= 20.1 and res['shieldAfter'] == 1 and res['spent1'] and not res['dead1'] and res['hasPopup'], res)
            check("Folders: standing or walking back does not repeat", res['corrStay'] <= 20.1 and res['corrBack'] <= 20.1, res)
            check("Folders: RETRY FROM SAVE re-arms patch and retouching gives +20", not res['spentAfterSaveRetry'] and res['corrAfterSaveRetry'] == 0 and res['corrRetouch'] >= 19.8, res)
            check("Endless: corrupted patch still breaks FIREWALL then kills", res['endlessShieldBroken'] and res['endlessFatal'], res)
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
