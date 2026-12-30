import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PASS = FAIL = 0
def check(name, ok, detail=None):
    global PASS, FAIL
    if ok: PASS += 1; print(f"PASS {name} | {detail}")
    else:  FAIL += 1; print(f"FAIL {name} | {detail}")

PORT = 8983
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
            await pg.wait_for_timeout(400)
            res = await pg.evaluate("""() => {
              const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
              const real = Math.random;
              const bad = {};
              const bump = (k) => { bad[k] = (bad[k] || 0) + 1; };
              let folders = 0, totalTunnels = 0, totalZips = 0;
              for (let s = 1; s <= 60; s++) for (let i = 0; i < 5; i++) {
                Math.random = mul(s * 1009 + i * 37);
                gameMode = 'folders'; gameState = 'playing'; beginRun(); folderIdx = i; resetWorld(0); usbFound = true; generateWorld();
                folders++;
                totalTunnels += tunnels.length; totalZips += zipLines.length;
                if (tunnels.length !== 2) bump('badTunnelCnt');
                if (zipLines.length !== 2) bump('badZipCnt');

                // Tunnel checks
                for (const t of tunnels) {
                  if (hills.some(h => h.x < t.spanB && h.x3 > t.spanA)) bump('hillInTunnelSpan');
                  if (ducts.some(d => d.x < t.spanB && d.x + d.w > t.spanA)) bump('ductInTunnelSpan');
                  if (fans.some(fn => fn.x < t.spanB && fn.x + FAN_W > t.spanA)) bump('fanInTunnelSpan');
                  if (checkpoints.some(k => k.x > t.spanA && k.x < t.spanB)) bump('ckptInTunnelSpan');
                  if (corrupts.some(c => c.x < t.spanB && c.x + c.w > t.spanA)) bump('corruptInTunnelSpan');
                  if (platforms.some(p => !p.tunnel && p.x < t.spanB && p.x + p.w > t.spanA)) bump('platInTunnelSpan');
                  // Exclusion on exact 240 tunnel span
                  if (cfiles.some(f => !f.plat && f.x + CFILE_DRAW/2 > t.x && f.x - CFILE_DRAW/2 < t.x + t.w)) bump('cfileInTunnel');
                  if (pickups.some(p => !p.plat && p.x + p.w/2 > t.x && p.x - p.w/2 < t.x + t.w)) bump('pickupInTunnel');
                  if (terminals.some(p => !p.plat && p.x + p.w > t.x && p.x < t.x + t.w)) bump('portInTunnel');
                  for (const [n, arr] of [['pat', patrollers], ['bru', brutes], ['worm', worms], ['spy', spywares]]) for (const e of arr) {
                    if (e.plat) continue;
                    const re = (n === 'pat' || n === 'bru') ? e.maxX : e.maxX + e.width;
                    if (Math.min(e.x, e.minX) < t.x + t.w && Math.max(e.x + e.width, re) > t.x) bump('virusInTunnel');
                  }
                  for (const f of flyers) if (Math.min(f.x, f.minX) < t.x + t.w && Math.max(f.x + f.width, f.maxX + f.width) > t.x) bump('flyerInTunnel');
                }

                // Zip line checks
                for (const z of zipLines) {
                  if (hills.some(h => h.x < z.spanB && h.x3 > z.spanA)) bump('hillInZipSpan');
                  if (tunnels.some(t => t.spanA < z.spanB && t.spanB > z.spanA)) bump('tunnelInZipSpan');
                  if (ducts.some(d => d.x < z.spanB && d.x + d.w > z.spanA)) bump('ductInZipSpan');
                  if (platforms.some(p => !p.zip && p.x < z.x1 + 60 && p.x + p.w > z.spanA)) bump('platInZipRide');
                  if (corrupts.some(c => c.x < z.x1 + ZIP_LAND_CLEAR && c.x + c.w > z.x1)) bump('corruptInZipLanding');
                  if (fclusters.some(c => !c.plat && c.x + 100 > z.x0 && c.x - 100 < z.x1 + 20)) bump('clusterInZipRide');
                  if (checkpoints.some(k => k.x > z.spanA - 300 && k.x < z.spanB + 300)) bump('ckptNearZip');
                  if (arenaX && z.spanB > arenaX - 300) bump('zipNearArena');
                  // Viruses within 60 of ride path or in landing zone
                  const hitZip = (a, b, topY, botY) => {
                    if (a < z.x1 + ZIP_LAND_CLEAR && b > z.x1) return 'landing';
                    if (a < z.x1 + 60 && b > z.x0 - 60) {
                      const sx0 = Math.max(z.x0, a), sx1 = Math.min(z.x1, b);
                      const cyMin = Math.min(zipCableY(z, sx0), zipCableY(z, sx1));
                      const cyMax = Math.max(zipCableY(z, sx0), zipCableY(z, sx1));
                      if (botY >= cyMin - 60 && topY <= cyMax + 90 + 60) return 'ride';
                    }
                    return null;
                  };
                  for (const [n, arr] of [['pat', patrollers], ['bru', brutes], ['worm', worms], ['spy', spywares]]) for (const e of arr) {
                    const re = (n === 'pat' || n === 'bru') ? e.maxX : e.maxX + e.width;
                    const topY = n === 'spy' ? e.baseY - e.height : e.y;
                    const botY = n === 'spy' ? e.baseY : e.y + e.height;
                    const why = hitZip(Math.min(e.x, e.minX), Math.max(e.x + e.width, re), topY, botY);
                    if (why) bump('virusInZip_' + why);
                  }
                  for (const f of flyers) {
                    const why = hitZip(Math.min(f.x, f.minX), Math.max(f.x + f.width, f.maxX + f.width), f.baseY - 14, f.baseY + 14 + f.height);
                    if (why) bump('flyerInZip_' + why);
                  }
                }
              }
              Math.random = real;
              return { folders, totalTunnels, totalZips, bad };
            }""")
            check("300 folders: exactly 2 tunnels and 2 zip lines per folder (600 each)", res['folders'] == 300 and res['totalTunnels'] == 600 and res['totalZips'] == 600, {k: res[k] for k in ('folders','totalTunnels','totalZips')})
            check("300 folders: 0 hazards in ride paths, landing zones, tunnel spans, or exclusions", not any(res['bad'].values()), res['bad'])
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
