import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8984
async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.7)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))
            ctx = await b.new_context(viewport={'width': 960, 'height': 540})
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(f'http://127.0.0.1:{PORT}/')
            await pg.wait_for_timeout(800)
            await pg.evaluate("window.requestAnimationFrame = () => 0;")
            res = await pg.evaluate("""() => {
              const fists = {
                mara:   { punchHit: [117, 162.5], punchBack: [95, 166] },
                kira:   { punchHit: [109, 164], punchBack: [90, 167] },
                lyra:   { punchHit: [118, 156], punchBack: [112, 162] },
                sera:   { punchHit: [119, 160], punchBack: [110, 161] },
                iris:   { punchHit: [111, 165], punchBack: [90, 168] },
                hera:   { punchHit: [114, 163], punchBack: [107, 166] },
                aria:   { punchHit: [112, 162], punchBack: [90, 166] },
                vess:   { punchHit: [114, 161], punchBack: [109, 162] },
                suki:   { punchHit: [114, 148], punchBack: [104, 151] },
                lexi:   { punchHit: [118, 166], punchBack: [108, 167] },
                taka:   { punchHit: [119, 157], punchBack: [108, 161] },
                kurumi: { punchHit: [112, 153], punchBack: [95, 156] },
                red:    { punchHit: [106, 160], punchBack: [95, 164] },
                gray:   { punchHit: [111, 152], punchBack: [91, 152] }
              };
              const badSheet = [], out = [];
              const proto = CanvasRenderingContext2D.prototype;
              const om = proto.moveTo, ol = proto.lineTo, os = proto.stroke;
              let strokes = [], cur = [];
              proto.moveTo = function(x, y) { cur = [[x, y]]; return om.call(this, x, y); };
              proto.lineTo = function(x, y) { cur.push([x, y]); return ol.call(this, x, y); };
              proto.stroke = function() { if (cur.length) strokes.push(cur.slice()); cur = []; return os.call(this); };

              for (let mi = 0; mi < MAIDS.length; mi++) {
                selectedMaid = mi;
                const id = curMaid().id;
                gameState = 'playing'; resetWorld(0); beginRun(); fadeState.active = false;
                for (const [t, fn, cx] of [[8, 'punchWind', 0], [5, 'punchHit', 128], [2, 'punchBack', 256]]) {
                  attackState.active = true; attackState.timer = t;
                  const [sk, rect] = maidSprite(id, fn);
                  if (sk !== 'punch_' + id || rect[0] !== cx || rect[2] !== 128 || rect[3] !== 256) badSheet.push([id, fn, sk, rect]);
                }
                for (const facing of [1, -1]) for (const [t, fn] of [[5, 'punchHit'], [2, 'punchBack']]) {
                  player.x = 300; player.y = world.groundY - player.height; player.onGround = true; player.facing = facing;
                  camera.x = 0; camLift = 0;
                  attackState.active = true; attackState.timer = t; attackState.hitFlash = 0;
                  strokes = []; cur = []; draw();
                  const pcx = player.x + player.width / 2, pcy = player.y + player.height / 2;
                  const pts = strokes.filter(s => s.length === 5 && s.every(([x, y]) => Math.abs(x - pcx) < 100 && Math.abs(y - pcy) < 100)).flat();
                  if (!pts.length) { out.push({ id, facing, fn, err: 'no lightning' }); continue; }
                  const lx = pts.reduce((s, p) => s + p[0], 0) / pts.length, ly = pts.reduce((s, p) => s + p[1], 0) / pts.length;
                  const [fx, fy] = fists[id][fn];
                  const sx = player.x + player.width / 2 - MAID_W / 2 + punchDrawDx('punch_' + id);
                  const ex = facing > 0 ? sx + (fx / 128) * MAID_W : sx + MAID_W - (fx / 128) * MAID_W;
                  const ey = (player.y + player.height - MAID_H) + (fy / 256) * MAID_H;
                  out.push({ id, facing, fn, dist: +Math.hypot(lx - ex, ly - ey).toFixed(2) });
                }
              }
              proto.moveTo = om; proto.lineTo = ol; proto.stroke = os;
              return { badSheet, out };
            }""")
            badL = [o for o in res['out'] if 'err' in o or o['dist'] > 2]
            maxD = max([o.get('dist', 99) for o in res['out']] or [0])
            check("All 14 maids load 3-cell punch sheet (punchWind/punchHit/punchBack)", len(res['badSheet']) == 0, res['badSheet'][:5])
            check("All 14 maids: lightning within 2 px of fist facing right & left (56 checks)", len(res['out']) == 56 and len(badL) == 0, {'checked': len(res['out']), 'maxDist': maxD, 'bad': badL[:5]})
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
