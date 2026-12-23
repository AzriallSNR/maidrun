# v0.4.8 targeted tests: Punch (3 pictures, fist lightning, reach 50).
# usage: test_v048_punch.py [port]
import asyncio, os, subprocess, sys
import intro_seen_shim
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8951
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

            # 1. All 14 maids: timer 9-7 punchWind, 6-4 punchHit, 3-1 punchBack (ground & air), fallback to attack
            r1 = await pg.evaluate("""() => {
              const bad = [];
              for (let mi = 0; mi < MAIDS.length; mi++) {
                selectedMaid = mi;
                const id = curMaid().id;
                gameState = 'playing'; resetWorld(0); beginRun();
                for (const onG of [true, false]) {
                  player.onGround = onG; player.velY = onG ? 0 : -4;
                  for (let t = 9; t >= 1; t--) {
                    attackState.active = true; attackState.timer = t;
                    const want = t >= 7 ? 'punchWind' : t >= 4 ? 'punchHit' : 'punchBack';
                    const fn = playerFrameName();
                    const [sk, rect] = maidSprite(id, fn);
                    if (fn !== want) bad.push([id, onG, t, 'frame', fn]);
                    if (sk !== 'maid_' + id || rect[0] !== maidFrame('attack')[0]) bad.push([id, onG, t, 'fallback', sk, rect]);
                  }
                }
              }
              return { count: MAIDS.length, bad };
            }""")
            check('all 14 maids: timer 9-7/6-4/3-1 frames ground & air + attack fallback', r1['count'] == 14 and len(r1['bad']) == 0, r1['bad'][:5])

            # 2. Timing: exactly 9 hit frames, 0 bits spent
            r2 = await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
              ringCount = 20;
              patrollers.length = 0; flyers.length = 0; brutes.length = 0;
              keys.attackPressed = true;
              const timers = [];
              for (let i = 0; i < 15; i++) {
                update();
                if (attackState.active) timers.push(attackState.timer);
              }
              return { timers, bitsAfter: ringCount };
            }""")
            check('punch active on exactly 9 frames (9..1) and spends 0 bits',
                  r2['timers'] == [9, 8, 7, 6, 5, 4, 3, 2, 1] and r2['bitsAfter'] == 20, r2)

            # 3. Reach: patroller 50 ahead hit, 51 ahead miss; flyer 50 hit, 51 miss; brute NOT hurt at 50; boss 50 hit (1 dmg), 51 miss
            r3 = await pg.evaluate("""() => {
              const testPat = (dist) => {
                selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0;
                player.x = 200; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true;
                attackState.cooldown = 0; attackState.active = false; patrollers.push({ x: player.x + player.width + dist - 0.5, y: world.groundY - 32, width: 32, height: 32, speed: 0, dir: 1, minX: 0, maxX: 9999 });
                keys.attackPressed = true; update();
                return patrollers.length === 0;
              };
              const testFly = (dist) => {
                selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0;
                player.x = 200; player.y = world.groundY - player.height - 60; player.facing = 1; player.onGround = false; player.velY = 0;
                attackState.cooldown = 0; attackState.active = false; flyers.push({ x: player.x + player.width + dist - 0.5, y: player.y + 20, baseY: player.y + 20, phase: 0, width: 32, height: 32, speed: 0, dir: 1, minX: 0, maxX: 9999 });
                keys.attackPressed = true; update();
                return flyers.length === 0;
              };
              const testBrute = () => {
                selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; flyers.length = 0; brutes.length = 0;
                player.x = 200; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true;
                attackState.cooldown = 0; attackState.active = false; brutes.push({ x: player.x + player.width + 20, y: world.groundY - 48, width: 48, height: 48, speed: 0, dir: 1, minX: 0, maxX: 9999, boltHits: 0 });
                keys.attackPressed = true; for (let i = 0; i < 10; i++) update();
                return brutes.length === 1;
              };
              return {
                pat50: testPat(50), pat51: testPat(51.5),
                fly50: testFly(50), fly51: testFly(51.5),
                bruteSafe: testBrute(),
                range: ATTACK_RANGE
              };
            }""")
            check('reach 50 hits patroller & flyer, 51.5 misses; brute still safe from punch',
                  r3['range'] == 50 and r3['pat50'] and not r3['pat51'] and r3['fly50'] and not r3['fly51'] and r3['bruteSafe'], r3)

            # 4. Boss punch: damage 1 per swing at 50 reach
            r4 = await pg.evaluate("""() => {
              selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun(); setupFolder(0, null);
              arenaLocked = true; arenaX = 0; spawnBoss(); attackState.cooldown = 0; attackState.active = false; boss.state = 'idle'; boss.t = 999; boss.inv = 0; boss.hp = 10; boss.y = world.groundY - boss.height; boss.punchUsed = false;
              player.x = boss.x - player.width - 42; player.y = world.groundY - player.height; player.facing = 1;
              keys.attackPressed = true;
              for (let i = 0; i < 10; i++) update();
              return { hpAfter: boss.hp, hitFlashSeen: attackState.hitFlash >= 0 };
            }""")
            check('boss punch within 50 deals exactly 1 damage per swing', r4['hpAfter'] == 9, r4)

            # 5. Screenshots of punch wind-up, hit + lightning, pull-back + lightning
            for fname, tval, hf in [('punch_wind.png', 8, 0), ('punch_hit_lightning.png', 5, 5), ('punch_back_lightning.png', 2, 0)]:
                await pg.evaluate(f"""() => {{
                  selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                  player.x = 240; player.y = world.groundY - player.height; player.facing = 1; player.onGround = true;
                  camera.x = 80;
                  attackState.active = true; attackState.timer = {tval}; attackState.hitFlash = {hf};
                  draw();
                }}""")
                await pg.screenshot(path=f'{SHOTS}/{fname}')

            await b.close()
    finally:
        srv.terminate()

    check('no page errors', len(errs) == 0, errs)
    passed = sum(1 for _, ok, _ in RES if ok)
    failed = sum(1 for _, ok, _ in RES if not ok)
    print(f'SUMMARY: pass={passed} fail={failed}', flush=True)
    sys.exit(0 if failed == 0 else 1)

asyncio.run(main())
