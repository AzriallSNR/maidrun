import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8981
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
            await pg.wait_for_timeout(450)
            res = await pg.evaluate("""() => {
              gameMode = 'folders'; gameState = 'playing'; beginRun(); folderIdx = 0; resetWorld(0); generateWorld(); fadeState.active = false;
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              cfiles.length = 0; fclusters.length = 0;
              const t = tunnels[0];
              if (!t) return { err: 'no tunnel in Desktop' };

              // 1. Slide both ways (dir +1 and -1), check speed >= 8 inside and clean exit, never trapped
              const slideRes = [];
              for (const dir of [1, -1]) {
                if (slide.active) endSlide(); slide.cool = 0;
                player.x = dir > 0 ? t.x - 90 : t.x + t.w + 90 - player.width;
                player.y = world.groundY - player.height; player.velX = dir * 6; player.velY = 0; player.onGround = true; player.facing = dir;
                keys.right = false; keys.left = false; keys.jump = false; keys.buyPressed = true;
                let minSpdIn = 999, entered = false, exited = false, stuck = false;
                for (let f = 0; f < 100; f++) {
                  update();
                  const inX = player.x + player.width > t.x + 8 && player.x < t.x + t.w - 8;
                  if (inX) { entered = true; minSpdIn = Math.min(minSpdIn, Math.abs(player.velX)); }
                  if (entered && ((dir > 0 && player.x > t.x + t.w + 2) || (dir < 0 && player.x + player.width < t.x - 2))) { exited = true; break; }
                }
                if (entered && !exited) stuck = true;
                slideRes.push({ dir, entered, exited, stuck, minSpdIn: +minSpdIn.toFixed(2), stoodUp: !slide.active || !tunnelOverhead() });
              }

              // 2. Touch SLIDE button triggers slide through tunnel
              if (slide.active) endSlide(); slide.cool = 0;
              player.x = t.x - 60; player.y = world.groundY - player.height; player.velX = 8; player.velY = 0; player.onGround = true; player.facing = 1;
              const touchBtn = document.getElementById('touchSlide');
              touchBtn.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
              let touchCleared = false;
              for (let f = 0; f < 90; f++) { update(); if (player.x > t.x + t.w + 2) { touchCleared = true; break; } }
              touchBtn.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));

              // 3. Standing walk into face is blocked (solid), then sliding from flush against face clears it
              if (slide.active) endSlide(); slide.cool = 0;
              player.x = t.x - player.width - 10; player.y = world.groundY - player.height; player.velX = 10; player.velY = 0; player.onGround = true; player.facing = 1;
              keys.right = true;
              for (let f = 0; f < 10; f++) update();
              const blockedStanding = player.x + player.width <= t.x + 1;
              keys.right = false; keys.buyPressed = true;
              let clearedFromFace = false;
              for (let f = 0; f < 90; f++) { update(); if (player.x > t.x + t.w + 2) { clearedFromFace = true; break; } }

              // 4. Roof reachable without sliding via the +80 floating step on the left, and can drop off right end
              if (slide.active) endSlide(); slide.cool = 0;
              const leftStep = platforms.find(p => p.tunnel && p.x < t.x);
              const rightStep = platforms.find(p => p.tunnel && p.x > t.x);
              let reachedStep = false, reachedRoof = false, droppedOff = false;
              if (leftStep) {
                // Jump from base floor onto left +80 step
                player.x = leftStep.x - 70; player.y = world.groundY - player.height; player.velX = 4; player.velY = 0; player.onGround = true; player.facing = 1;
                keys.right = true; keys.jump = true; keys.jumpPressed = true;
                for (let f = 0; f < 55; f++) {
                  if (player.x + player.width / 2 > leftStep.x + 15) keys.right = false;
                  update();
                  if (player.onGround && Math.abs((player.y + player.height) - leftStep.top) < 2) { reachedStep = true; break; }
                }
                keys.jump = false; keys.right = false;
                // Jump from left +80 step onto tunnel roof (+160)
                if (reachedStep) {
                  player.x = leftStep.x + 30; player.velX = 6;
                  keys.right = true; keys.jump = true; keys.jumpPressed = true;
                  for (let f = 0; f < 55; f++) {
                    if (player.x + player.width / 2 > t.x + 60) keys.right = false;
                    update();
                    if (player.onGround && Math.abs((player.y + player.height) - t.topY) < 2 && player.x + player.width / 2 >= t.x) { reachedRoof = true; break; }
                  }
                  keys.jump = false; keys.right = true;
                }
                // Run off right end of roof and land on floor
                if (reachedRoof) {
                  for (let f = 0; f < 90; f++) { update(); if (player.x > t.x + t.w + 10 && player.onGround && Math.abs((player.y + player.height) - world.groundY) < 2) { droppedOff = true; break; } }
                }
                keys.right = false;
              }

              // 5. Respawn clears slide state while inside tunnel
              player.x = t.x + 80; player.y = world.groundY - SLIDE_H; player.height = SLIDE_H; slide.active = true; slide.t = 10;
              respawn();
              const respawnClean = !slide.active && player.height === STAND_H;

              return { nTunnels: tunnels.length, slideRes, touchCleared, blockedStanding, clearedFromFace, hasSteps: !!(leftStep && rightStep), reachedStep, reachedRoof, droppedOff, respawnClean, endPos: [Math.round(player.x), Math.round(player.y + player.height), leftStep && leftStep.x, leftStep && leftStep.top, t.x, t.topY] };
            }""")
            check("2 tunnels in Desktop", res.get('nTunnels') == 2, res.get('nTunnels'))
            check("Passable by slide both ways (speed >= 8, never trapped)", all(s['entered'] and s['exited'] and not s['stuck'] and s['minSpdIn'] >= 8 for s in res['slideRes']), res['slideRes'])
            check("Touch SLIDE button and flush-face slide both clear tunnel", res['touchCleared'] and res['blockedStanding'] and res['clearedFromFace'], {k: res[k] for k in ('touchCleared','blockedStanding','clearedFromFace')})
            check("Roof reachable without sliding via +80 step & drop off end", res['hasSteps'] and res['reachedStep'] and res['reachedRoof'] and res['droppedOff'], {k: res[k] for k in ('hasSteps','reachedStep','reachedRoof','droppedOff')})
            check("Respawn clears tunnel/slide state & no page errors", res['respawnClean'] and len(errs) == 0, {'respawnClean': res['respawnClean'], 'errs': errs})
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
