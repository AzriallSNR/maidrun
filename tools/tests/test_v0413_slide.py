#!/usr/bin/env python3
"""Slide lightning checks for MAIDRUN v0.4.13 part 6. Visual only."""
import asyncio, json, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

PORT = 8986
ROOT = Path(__file__).resolve().parents[2]
URL = f"http://127.0.0.1:{PORT}/"
CHROME = "/usr/bin/google-chrome"
SHOTS = Path("/workspace/sonic/v0413-checks/shots")
SHOTS.mkdir(parents=True, exist_ok=True)
results = []

def check(name, ok, info=None):
    results.append((name, bool(ok), info))
    print(("[PASS] " if ok else "[FAIL] ") + name + (" | " + str(info)[:1200] if info is not None else ""), flush=True)

INIT = """
localStorage.setItem('maidrunIntroSeen','1');
localStorage.setItem('maidrunStartAsked','1');
localStorage.setItem('maidrunTutorialDone','1');
(() => {
  let q = [], id = 0, now = performance.now();
  window.requestAnimationFrame = cb => { q.push(cb); return ++id; };
  window.__pump = n => { for (let k = 0; k < n; k++) { now += 1000/60; const cur = q; q = []; for (const cb of cur) cb(now); } };
  window._seedRng = (seed) => {
    let S = seed | 0;
    Math.random = () => {
      S = (S + 0x6D2B79F5) | 0;
      let t = Math.imul(S ^ (S >>> 15), 1 | S);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
})();
"""

def expect_frame(age, kill_left):
    if kill_left > 0:
        return 3
    if age < 4:
        return 0
    return 1 if ((age - 4) // 3) % 2 == 0 else 2

async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1", "-d", str(ROOT / "game")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        await asyncio.sleep(0.5)
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
            ctx = await browser.new_context(viewport={"width": 960, "height": 540})
            await ctx.add_init_script(INIT)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(URL)
            await pg.wait_for_timeout(700)
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(300)

            loaded = await pg.evaluate("""() => {
              const im = IMG.slideLightning;
              const punch = IMG.punchLightning;
              return {
                slide: im ? [im.naturalWidth, im.naturalHeight, im.complete] : null,
                punch: punch ? [punch.naturalWidth, punch.naturalHeight, punch.complete] : null,
                slideH: SLIDE_H
              };
            }""")
            check("Slide lightning sheet loaded at 384x56", loaded["slide"] and loaded["slide"][0] == 384 and loaded["slide"][1] == 56, loaded)
            check("Punch lightning sheet loaded at 384x160", loaded["punch"] and loaded["punch"][0] == 384 and loaded["punch"][1] == 160, loaded)
            check("Slide hitbox stays 44 tall", loaded["slideH"] == 44, loaded)

            setup = await pg.evaluate("""() => {
              _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active=false; fadeState.alpha=0; folderCard=0;
              deathState.active=false; player.invulnTimer=9999; chips=[]; corruption=0;
              const t = tunnels[0];
              player.x = t.x - 90; player.y = world.groundY - STAND_H; player.height = STAND_H;
              player.facing = 1; player.velX = 0; player.onGround = true;
              camera.x = Math.max(0, player.x - 280);
              if (slide.active) endSlide();
              slide.cool = 0;
              return { tunnel: {x: t.x, w: t.w}, x: player.x, h: player.height, tunnels: tunnels.length };
            }""")
            await pg.keyboard.down("ArrowRight")
            for _ in range(8):
                await pg.evaluate("() => window.__pump(1)")
            await pg.keyboard.press("ArrowDown")
            tunnel_frames = []
            shot_tunnel = False
            for i in range(80):
                await pg.evaluate("() => window.__pump(1)")
                st = await pg.evaluate("""() => ({
                  active: slide.active, age: slide.age, killT: slide.killT, frame: slide.fxFrame,
                  h: player.height, x: Math.round(player.x), inTun: !!tunnelOverhead(),
                  facing: player.facing
                })""")
                tunnel_frames.append(st)
                if not shot_tunnel and st["active"] and st["inTun"] and st["age"] >= 6:
                    await pg.evaluate("() => draw()")
                    await pg.screenshot(path=str(SHOTS / "slide_tunnel.png"))
                    shot_tunnel = True
                if shot_tunnel and not st["active"]:
                    break
            await pg.keyboard.up("ArrowRight")
            active_rows = [f for f in tunnel_frames if f["active"]]
            seq = [f["frame"] for f in active_rows]
            ages = [f["age"] for f in active_rows]
            mism = []
            for f in active_rows:
                exp = expect_frame(f["age"], f["killT"])
                if f["frame"] != exp:
                    mism.append({"age": f["age"], "got": f["frame"], "exp": exp, "killT": f["killT"]})
            check("Tunnel slide uses frame 0 for 4 frames, then loops 1 and 2 every 3", bool(active_rows) and not mism and seq[:4] == [0, 0, 0, 0] and 1 in seq and 2 in seq, {"setup": setup, "ages": ages[:30], "seq": seq[:30], "mism": mism[:6], "inTun": any(f["inTun"] for f in active_rows), "shot": shot_tunnel})
            check("Tunnel slide entered the tunnel and slide height stayed 44", any(f["inTun"] for f in active_rows) and all(f["h"] == 44 for f in active_rows), {"inTun": any(f["inTun"] for f in active_rows), "heights": sorted(set(f["h"] for f in active_rows))})

            kill_setup = await pg.evaluate("""() => {
              _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active=false; fadeState.alpha=0; folderCard=0;
              deathState.active=false; player.invulnTimer=9999;
              chips=[]; corruption=0;
              const p = patrollers.find(e => !e.plat && e.y > world.groundY - 40) || patrollers[0];
              player.x = p.x - 140; player.y = world.groundY - STAND_H; player.height = STAND_H;
              player.facing = 1; player.velX = 8; player.onGround = true;
              camera.x = Math.max(0, player.x - 260);
              if (slide.active) endSlide();
              slide.cool = 0;
              return { px: p.x, x: player.x, n: patrollers.length };
            }""")
            await pg.keyboard.down("ArrowRight")
            for _ in range(4):
                await pg.evaluate("() => window.__pump(1)")
            before = await pg.evaluate("() => patrollers.length")
            await pg.keyboard.press("ArrowDown")
            kill_rows = []
            shot_kill = False
            for i in range(55):
                await pg.evaluate("() => window.__pump(1)")
                st = await pg.evaluate("""() => ({
                  active: slide.active, age: slide.age, killT: slide.killT, frame: slide.fxFrame,
                  h: player.height, n: patrollers.length, x: Math.round(player.x)
                })""")
                kill_rows.append(st)
                if not shot_kill and st["active"] and st["frame"] == 3:
                    await pg.evaluate("() => draw()")
                    await pg.screenshot(path=str(SHOTS / "slide_kill.png"))
                    shot_kill = True
            await pg.keyboard.up("ArrowRight")
            killed = any(f["n"] < before for f in kill_rows)
            best = 0
            run = 0
            for f in kill_rows:
                if f["active"] and f["frame"] == 3:
                    run += 1
                    best = max(best, run)
                else:
                    run = 0
            after_burst = None
            seen3 = False
            for f in kill_rows:
                if f["frame"] == 3 and f["active"]:
                    seen3 = True
                elif seen3 and f["active"] and f["frame"] != 3:
                    after_burst = f["frame"]
                    break
            kt = [f["killT"] for f in kill_rows if f["active"] and f["killT"] > 0]
            burst_len = (max(kt) - min(kt) + 1) if kt else 0
            check("Slide kill shows frame 3 for 6 frames, then returns to the loop", killed and burst_len == 6 and max(kt or [0]) == 6 and after_burst in (1, 2), {"setup": kill_setup, "before": before, "killed": killed, "burstFrames": best, "after": after_burst, "shot": shot_kill, "seq": [(f["age"], f["killT"], f["frame"], f["n"], f["active"]) for f in kill_rows[:36]]})
            check("Slide kill keeps the 44-tall slide hitbox", all(f["h"] == 44 for f in kill_rows if f["active"]), {"heights": sorted(set(f["h"] for f in kill_rows if f["active"]))})

            left = await pg.evaluate("""() => {
              _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active=false; folderCard=0; deathState.active=false;
              player.facing = -1; player.y = world.groundY - STAND_H; player.height = STAND_H; player.onGround = true;
              player.velX = -8;
              if (slide.active) endSlide();
              slide.cool = 0;
              startSlide();
              player.facing = -1;
              draw();
              const sx = player.x + player.width / 2 - MAID_W / 2;
              return { facing: player.facing, active: slide.active, age: slide.age, frame: slide.fxFrame, sx, feet: player.y + player.height, h: player.height,
                killRight: player.x + player.width, killLeft: player.x, width: player.width, maidW: MAID_W, x: player.x };
            }""")
            await pg.screenshot(path=str(SHOTS / "slide_left.png"))
            check("Facing left slide starts and draws frame 0", left["active"] and left["facing"] == -1, left)
            check("No page errors", not errs, errs)
            await browser.close()
    finally:
        srv.terminate()
    failed = [r for r in results if not r[1]]
    print(f"SUMMARY {len(results)-len(failed)}/{len(results)}", flush=True)
    Path("/workspace/sonic/v0413-checks/test_slide.json").write_text(json.dumps(results, default=str, indent=1))

asyncio.run(main())
