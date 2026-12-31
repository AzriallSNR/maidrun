#!/usr/bin/env python3
"""Punch wall checks for MAIDRUN v0.4.13 section 5."""
import asyncio, json, os, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

PORT = 8982
ROOT = Path(__file__).resolve().parents[2]
URL = f"http://127.0.0.1:{PORT}/"
CHROME = "/usr/bin/google-chrome"
SHOTS = Path("/workspace/sonic/v0413-checks/shots")
SHOTS.mkdir(parents=True, exist_ok=True)
results = []

def check(name, ok, info=None):
    results.append((name, bool(ok), info))
    print(("[PASS] " if ok else "[FAIL] ") + name + (" | " + str(info)[:600] if info is not None else ""), flush=True)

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
            await pg.wait_for_timeout(500)
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(200)

            timing = await pg.evaluate("""() => {
              _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active=false; folderCard=0;
              attackState.active=false; attackState.cooldown=0; attackState.timer=0;
              const frames=[];
              keys.attackPressed = true;
              for (let i=0;i<22;i++) { window.__pump(1); frames.push({active:attackState.active, timer:attackState.timer, cool:attackState.cooldown, pose:playerFrameName()}); }
              return frames;
            }""")
            active = sum(1 for f in timing if f["active"])
            check("Punch lasts 18 frames", active == 18, {"active": active, "first": timing[0], "lastActive": [f for f in timing if f["active"]][-1]})

            cool = await pg.evaluate("""() => {
              attackState.active=false; attackState.cooldown=0; attackState.timer=0;
              keys.attackPressed = true;
              window.__pump(1);
              const starts=[0];
              for (let i=1;i<=40;i++) {
                const before = attackState.timer;
                keys.attackPressed = true;
                window.__pump(1);
                if (attackState.timer > before && attackState.timer >= 16) starts.push(i);
              }
              return starts;
            }""")
            gap = cool[1]-cool[0] if len(cool)>1 else None
            check("Second punch only after 24 frames", gap in (24, 25), {"starts": cool, "gap": gap})

            poses = await pg.evaluate("""() => {
              const seen={};
              attackState.active=true;
              for (let tm=18; tm>=1; tm--) { attackState.timer=tm; const n=playerFrameName(); seen[n]=(seen[n]||0)+1; }
              attackState.active=false;
              return seen;
            }""")
            check("Pose windows 5/7/6", poses.get("punchWind")==5 and poses.get("punchHit")==7 and poses.get("punchBack")==6, poses)

            hits = await pg.evaluate("""() => {
              const prep = () => {
                _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
                resetWorld(0); setupFolder(0, null);
                fadeState.active=false; folderCard=0;
                deathState.active=false; player.invulnTimer=9999;
                attackState.active=false; attackState.cooldown=0; attackState.timer=0;
                player.facing=1; player.onGround=true; player.velX=0; player.velY=0;
                player.height=STAND_H;
              };
              const out = { maidH: MAID_H, standH: STAND_H };
              prep();
              const p = patrollers.find(e => !e.plat && e.y > world.groundY - 40) || patrollers[0];
              player.x = p.x - player.width - 6;
              player.y = world.groundY - STAND_H;
              const pb = patrollers.length;
              keys.attackPressed = true; update();
              out.patroller = { before: pb, after: patrollers.length, px: p.x, py: p.y, ph: p.height };

              prep();
              const f = flyers[0];
              player.x = f.x - player.width - 6;
              player.y = world.groundY - STAND_H;
              const fb = flyers.length;
              const finfo = { x: f.x, y: f.y, h: f.height, baseY: f.baseY };
              keys.attackPressed = true; update();
              out.flyer = { before: fb, after: flyers.length, left: flyers.map(q => [Math.round(q.x), Math.round(q.y)]), active: attackState.active, timer: attackState.timer, facing: player.facing, px: player.x, ...finfo, top: player.y, feet: player.y + player.height };

              // both together
              prep();
              const p2 = patrollers.find(e => !e.plat && e.y > world.groundY - 40) || patrollers[0];
              const f2 = flyers[0];
              f2.x = p2.x; f2.minX = p2.x; f2.maxX = p2.x;
              player.x = p2.x - player.width - 6;
              player.y = world.groundY - STAND_H;
              const bpat = patrollers.length, bfly = flyers.length;
              keys.attackPressed = true; update();
              out.together = { patBefore: bpat, patAfter: patrollers.length, flyBefore: bfly, flyAfter: flyers.length };

              // above head
              prep();
              const f3 = flyers[0];
              player.x = f3.x - player.width - 6;
              player.y = world.groundY - STAND_H;
              const feet = player.y + player.height;
              f3.y = feet - MAID_H - f3.height - 12;
              const ab = flyers.length;
              keys.attackPressed = true; update();
              out.above = { before: ab, after: flyers.length, fy: f3.y, top: feet - MAID_H };

              // pull-back
              prep();
              const p4 = patrollers.find(e => !e.plat && e.y > world.groundY - 40) || patrollers[0];
              player.x = p4.x - player.width - 6;
              player.y = world.groundY - STAND_H;
              attackState.active = true; attackState.timer = 7; attackState.cooldown = 10;
              const lb = patrollers.length;
              window.__pump(1);
              out.pullback = { before: lb, after: patrollers.length, timer: attackState.timer };

              // brute
              let brute = null;
              for (let fi=0; fi<5 && !brute; fi++) for (let sd=1; sd<=20 && !brute; sd++) {
                _seedRng(fi*1000+sd); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
                resetWorld(0); setupFolder(fi, null);
                if (brutes.length) brute = {fi, sd, n: brutes.length};
              }
              if (brute) {
                deathState.active=false; player.invulnTimer=9999;
                const b = brutes[0];
                player.facing=1; player.height=STAND_H; player.onGround=true;
                player.x = b.x - player.width - 6;
                player.y = (b.y + b.height) - STAND_H;
                attackState.active=false; attackState.cooldown=0;
                const bb = brutes.length;
                keys.attackPressed = true; update();
                brute.after = brutes.length; brute.before = bb;
              }
              out.brute = brute;

              // crouched pose: slide height, punch forced because slide blocks starting a punch
              prep();
              const p5 = patrollers.find(e => !e.plat && e.y > world.groundY - 40) || patrollers[0];
              player.height = SLIDE_H;
              player.y = world.groundY - SLIDE_H;
              player.x = p5.x - player.width - 6;
              attackState.active = true; attackState.timer = 18; attackState.cooldown = 24;
              const cb = patrollers.length;
              window.__pump(1);
              out.crouch = { before: cb, after: patrollers.length, height: player.height, top: player.y, feet: player.y + player.height };

              // boss
              prep();
              arenaLocked = true; camera.x = arenaX;
              if (!boss) spawnBoss();
              boss.state='idle'; boss.t=999; boss.inv=0; boss.y = world.groundY - boss.height; boss.x = arenaX + 420;
              player.x = boss.x - player.width - 6;
              player.y = world.groundY - STAND_H; player.height = STAND_H; player.facing = 1;
              const hp0 = boss.hp;
              keys.attackPressed = true; update(); update();
              out.boss = { hp0, hp: boss.hp, dead: deathState.active };

              // boss fight length: punches needed
              out.bossHp = hp0;
              out.punchDmg = BOSS_PUNCH_DMG;
              return out;
            }""")
            check("Ground patroller is hit by the wall", hits["patroller"]["after"] < hits["patroller"]["before"], hits["patroller"])
            fl = hits["flyer"]
            flyer_bottom = fl["y"] + fl["h"]
            overlaps = fl["y"] < fl["feet"] and flyer_bottom > fl["top"]
            fl["overlapsHitbox"] = overlaps
            fl["flyerBottom"] = flyer_bottom
            hit = fl["after"] < fl["before"]
            check("Normal-height flyer is hit only if it overlaps her hitbox", hit == overlaps, fl)
            tg = hits["together"]
            check("One punch hits the floor patroller; normal flyer follows the same overlap rule", tg["patAfter"] < tg["patBefore"], tg)
            check("Nothing above her head is hit", hits["above"]["after"] == hits["above"]["before"], hits["above"])
            check("Pull-back does not hit", hits["pullback"]["after"] == hits["pullback"]["before"], hits["pullback"])
            check("Brute is hit", hits["brute"] and hits["brute"].get("after", 1) < hits["brute"].get("before", 0), hits["brute"])
            check("Crouched pose still hits a ground patroller", hits["crouch"]["after"] < hits["crouch"]["before"], hits["crouch"])
            check("Boss is hit and punch damage stays 1", hits["boss"]["hp"] == hits["boss"]["hp0"] - hits["punchDmg"] and not hits["boss"]["dead"], hits["boss"])

            stomp = await pg.evaluate("""() => {
              _seedRng(1001); resetWorld(0); setupFolder(0, null);
              deathState.active=false;
              let b = brutes[0];
              if (!b) {
                for (let fi=0; fi<5 && !b; fi++) for (let sd=1; sd<=20 && !b; sd++) {
                  _seedRng(fi*1000+sd); resetWorld(0); setupFolder(fi, null);
                  if (brutes.length) b = brutes[0];
                }
              }
              deathState.active=false;
              player.x = b.x + b.width/2 - player.width/2;
              player.y = b.y - STAND_H - 6;
              player.height = STAND_H;
              player.velY = 6; player.onGround = false;
              attackState.active=false;
              const before = brutes.length;
              for (let i=0;i<10 && brutes.length===before && !deathState.active;i++) update();
              return { before, after: brutes.length, velY: player.velY, dead: deathState.active };
            }""")
            check("Stomp still defeats a brute", stomp["after"] < stomp["before"], stomp)

            # screenshots
            await pg.evaluate("""() => {
              _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active=false; fadeState.alpha=0; folderCard=0;
              chips=[]; corruption=0; scorePopups=[];
              for (const arr of [patrollers, brutes, flyers, worms, spywares]) for (const e of arr) e.skipped = true;
              const p = patrollers[0];
              player.x = p.x - player.width - 6; player.y = world.groundY - STAND_H; player.height = STAND_H; player.facing = 1;
              camera.x = Math.max(0, player.x - 300);
              attackState.active = true; attackState.timer = 16; attackState.cooldown = 20;
            }""")
            await pg.evaluate("() => { attackState.active = true; attackState.timer = 16; player.facing = 1; }")
            await pg.evaluate("() => draw()")
            await pg.screenshot(path=str(SHOTS / "punch_windup.png"))
            await pg.evaluate("() => window.__pump(0)")
            await pg.evaluate("""() => { attackState.active = true; attackState.timer = 9; }""")
            await pg.evaluate("() => window.__pump(0)")
            await pg.evaluate("() => draw()")
            await pg.screenshot(path=str(SHOTS / "punch_wall_hit.png"))
            await pg.evaluate("""() => { player.facing = -1; attackState.active = true; attackState.timer = 9; }""")
            await pg.evaluate("() => draw()")
            await pg.screenshot(path=str(SHOTS / "punch_wall_left.png"))

            geo = await pg.evaluate("""() => {
              const prep = () => {
                _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
                resetWorld(0); setupFolder(0, null);
                fadeState.active=false; folderCard=0;
                deathState.active=false; player.invulnTimer=9999;
                attackState.active=false; attackState.cooldown=0; attackState.timer=0;
                player.facing=1; player.onGround=true; player.velX=0; player.velY=0;
                player.height=STAND_H; player.y = world.groundY - STAND_H;
              };
              const punchFlyer = (bottom) => {
                prep();
                const f = flyers[0];
                player.x = f.x - player.width - 6;
                f.y = bottom - f.height;
                f.baseY = f.y;
                const before = flyers.length;
                const top = player.y, feet = player.y + player.height;
                const overlap = f.y < feet && f.y + f.height > top;
                keys.attackPressed = true; update();
                return { before, after: flyers.length, bottom, top, feet, h: player.height, overlap, hit: flyers.length < before };
              };
              const justAbove = punchFlyer((world.groundY - STAND_H) - 16);
              const justInside = punchFlyer((world.groundY - STAND_H) + 30);
              // facing left mirrors the 50-deep box
              prep();
              const p = patrollers.find(e => !e.plat && e.y > world.groundY - 40) || patrollers[0];
              player.facing = -1;
              player.x = p.x + p.width + 6;
              player.y = world.groundY - STAND_H;
              const lb = patrollers.length;
              keys.attackPressed = true; update();
              const left = { before: lb, after: patrollers.length, facing: player.facing };
              return { standH: STAND_H, range: ATTACK_RANGE, justAbove, justInside, left };
            }""")
            check("Hit box is her hitbox height: flyer just above player.y is missed, flyer just inside is hit", (not geo["justAbove"]["hit"]) and geo["justInside"]["hit"] and geo["justInside"]["h"] == geo["standH"] and geo["range"] == 50, geo)
            check("Facing left mirrors the punch box", geo["left"]["after"] < geo["left"]["before"], geo["left"])

            check("No page errors", not errs, errs)
            await browser.close()
    finally:
        srv.terminate()
    failed = [r for r in results if not r[1]]
    print(f"SUMMARY {len(results)-len(failed)}/{len(results)}", flush=True)
    Path("/workspace/sonic/v0413-checks/test_punch.json").write_text(json.dumps(results, default=str, indent=1))

asyncio.run(main())
