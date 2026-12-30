import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8993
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
              const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
              const real = Math.random;
              const wantHills = [4, 4, 5, 5, 6], wantHigh = [0, 0, 2, 3, 3];
              let folders = 0, pits = 0, bridges = 0, rots = 0, badHillCnt = 0, badGap = 0, badArena = 0, badFan = 0, badSafe = 0;
              let corrInHill = 0, ckptInHill = 0, ductInHill = 0, portOnRamp = 0, pickupOnRamp = 0, cfileOnRamp = 0, virusOnRamp = 0, badHillPlat = 0;
              for (let s = 1; s <= 60; s++) for (let i = 0; i < 5; i++) {
                Math.random = mul(s * 7919 + i * 131 + 17);
                gameMode = 'folders'; gameState = 'playing'; folderIdx = i; resetWorld(0); usbFound = true; trackFeaturesOn = true; lastGenX = 0; generateWorld();
                folders++;
                const segs = groundSegments;
                for (let k = 0; k < segs.length; k++) {
                  const g = segs[k];
                  if (g.bridge) bridges++;
                  if (g.rot) rots++;
                  const n = segs[k+1];
                  if (n && n.x > g.x + g.width + 0.01 && g.x < arenaX) pits++;
                }
                if (hills.length !== wantHills[i] || hills.filter(h => h.rise === 160).length !== wantHigh[i]) badHillCnt++;
                const safeEnd = ckptSafeEnd();
                for (let k = 0; k < hills.length; k++) {
                  const h = hills[k];
                  if (h.x < safeEnd) badSafe++;
                  if (h.x3 > curFolder().len - 600) badArena++;
                  if (k > 0 && h.x - hills[k-1].x3 < 1500) badGap++;
                  if (fanReserved.some(fn => h.x < fn.spanB && h.x3 > fn.spanA)) badFan++;
                  const ovPlats = platforms.filter(p => p.x < h.x3 && p.x + p.w > h.x);
                  if (ovPlats.length > 1) badHillPlat++;
                  for (const p of ovPlats) { if (world.groundY - p.top > 240 || p.top !== h.topY - 80) badHillPlat++; }
                }
                for (const c of corrupts) if (inHillSpan(c.x, c.x + c.w, 59)) corrInHill++;
                for (const k of checkpoints) if (inHillSpan(k.x - 20, k.x + 20, 59)) ckptInHill++;
                for (const d of ducts) if (inHillSpan(d.x, d.x + d.w, 59)) ductInHill++;
                for (const t of terminals) if (!t.plat && nearRamp(t.x, t.x + t.w, 59)) portOnRamp++;
                for (const pk of pickups) if (!pk.plat && nearRamp(pk.x - 10, pk.x + 10, 59)) pickupOnRamp++;
                for (const cf of cfiles) if (!cf.plat && nearRamp(cf.x - 15, cf.x + 15, 59)) cfileOnRamp++;
                for (const e of patrollers.concat(brutes, worms, spywares)) if (!e.plat && nearRamp(e.x, e.x + e.width, 0)) virusOnRamp++;
              }
              Math.random = real;
              return { folders, pits, bridges, rots, badHillCnt, badGap, badArena, badFan, badSafe, corrInHill, ckptInHill, ductInHill, portOnRamp, pickupOnRamp, cfileOnRamp, virusOnRamp, badHillPlat };
            }""")
            check("300 folders: 0 pits, 0 bridges, 0 rot tiles", res['folders'] == 300 and res['pits'] == 0 and res['bridges'] == 0 and res['rots'] == 0, res)
            check("300 folders: hill counts, spacing >=1500, safe/arena/fan clearances", res['badHillCnt'] == 0 and res['badGap'] == 0 and res['badArena'] == 0 and res['badFan'] == 0 and res['badSafe'] == 0, res)
            check("300 folders: no corrupted floor/ckpt/duct in hills, no port/pickup/cfile/virus on ramps, <=1 plat per hill", res['corrInHill'] == 0 and res['ckptInHill'] == 0 and res['ductInHill'] == 0 and res['portOnRamp'] == 0 and res['pickupOnRamp'] == 0 and res['cfileOnRamp'] == 0 and res['virusOnRamp'] == 0 and res['badHillPlat'] == 0, res)
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
