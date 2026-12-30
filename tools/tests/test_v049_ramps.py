import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8995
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
              // Test folder 2 (Documents: has both +80 and +160 hills)
              gameMode = 'folders'; gameState = 'playing'; beginRun(); folderIdx = 2; resetWorld(0); generateWorld(); fadeState.active = false;
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              ducts.length = 0; fans.length = 0; corrupts.length = 0;
              cfiles.length = 0; fclusters.length = 0;                  // v0.4.9: files on flat hill tops now sit at the top height, and Mara stops to wipe one she touches
              const results = [];
              for (const h of hills) {
                for (const dir of [1, -1]) {
                  const startX = dir > 0 ? h.x - 120 : h.x3 + 120;
                  const endX = dir > 0 ? h.x3 + 80 : h.x - 80;
                  player.x = startX; player.y = world.groundY - player.height; player.velX = dir * RUN_SPEED; player.velY = 0; player.onGround = true; player.facing = dir;
                  keys.right = dir > 0; keys.left = dir < 0; keys.jump = false; keys.jumpPressed = false;
                  let airFrames = 0, maxErr = 0, upDxs = [], downDxs = [], flatDxs = [];
                  for (let f = 0; f < 260; f++) {
                    const prevX = player.x;
                    const zoneBefore = hillInfoAt(player.x + player.width / 2)?.zone || 'flat';
                    update();
                    const dx = Math.abs(player.x - prevX);
                    if (!player.onGround) airFrames++;
                    const err = Math.abs((player.y + player.height) - groundYAt(player.x + player.width / 2));
                    if (err > maxErr) maxErr = err;
                    if (f > 5) {
                      if ((zoneBefore === 'up' && dir > 0) || (zoneBefore === 'down' && dir < 0)) upDxs.push(dx);
                      else if ((zoneBefore === 'down' && dir > 0) || (zoneBefore === 'up' && dir < 0)) downDxs.push(dx);
                      else if (zoneBefore === 'top') flatDxs.push(dx);
                    }
                    if ((dir > 0 && player.x >= endX) || (dir < 0 && player.x <= endX)) break;
                  }
                  const avg = a => a.length ? +(a.reduce((s, v) => s + v, 0) / a.length).toFixed(2) : 0;
                  const reached = dir > 0 ? player.x >= endX : player.x <= endX;
                  results.push({ rise: h.rise, dir, reached, airFrames, maxErr: +maxErr.toFixed(2), upSpd: avg(upDxs), flatSpd: avg(flatDxs), downSpd: avg(downDxs) });
                }
              }
              keys.right = false; keys.left = false;
              // S-curve profile checks for both +80 (W=240) and +160 (W=360)
              const curve = [RAMP_80, RAMP_160].map(rp => {
                const s0 = Math.abs((hillRampY(1, rp) - hillRampY(0, rp)) / 1);
                const s1 = Math.abs((hillRampY(rp.W, rp) - hillRampY(rp.W - 1, rp)) / 1);
                let maxS = 0;
                for (let t = 0; t < rp.W; t++) maxS = Math.max(maxS, Math.abs(hillRampY(t + 1, rp) - hillRampY(t, rp)));
                return { W: rp.W, H: rp.H, s0: +s0.toFixed(4), s1: +s1.toFixed(4), maxDeg: +(Math.atan(maxS) * 180 / Math.PI).toFixed(2) };
              });
              return { results, curve };
            }""")
            curve = res['curve']; res = res['results']
            allReached = all(r['reached'] for r in res)
            allGrounded = all(r['airFrames'] == 0 and r['maxErr'] < 0.05 for r in res)
            speedsOk = all(8.8 <= r['upSpd'] <= 9.2 and 10.8 <= r['downSpd'] <= 11.2 for r in res)
            hasBoth = any(r['rise'] == 80 for r in res) and any(r['rise'] == 160 for r in res)
            curveOk = (curve[0]['W'] == 240 and curve[1]['W'] == 360
                       and all(c['s0'] < 0.02 and c['s1'] < 0.02 for c in curve)
                       and curve[0]['maxDeg'] <= 26.6 and curve[1]['maxDeg'] <= 33.7)
            check("Both +80 and +160 hills tested in both directions", hasBoth and len(res) == 10, len(res))
            check("Smooth S-curve: W=240/360, near-zero start/end slope, mid <=26.6/33.7 deg", curveOk, curve)
            check("Runs up and down every ramp both ways without jumping", allReached and allGrounded, res[:4])
            check("Slope speeds: uphill x0.90 (~9.0), downhill x1.10 (~11.0)", speedsOk, [(r['rise'], r['dir'], r['upSpd'], r['flatSpd'], r['downSpd']) for r in res[:4]])
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
