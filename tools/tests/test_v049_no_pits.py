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

              // v0.4.9 placement audit over the whole folder (Master 2026-12-30 15:38: exclusion = exactly each ramp's own span, no margin).
              //   Hub and every cluster file, loose corrupted files, floor pickups, floor ports: own width must not overlap a slope.
              //   Ground viruses: body and whole patrol range off the slopes, feet on the terrain. Flyers: whole range off the slopes,
              //   drawn sprite above the terrain. Floor cluster pieces on flat tops drawn at the top's height. Bits follow the terrain.
              const audit = {}, auditEx = {};
              let reachedEnd = 0;
              const bad = (kind, s, i, d) => { audit[kind] = (audit[kind] || 0) + 1; (auditEx[kind] = auditEx[kind] || []); if (auditEx[kind].length < 3) auditEx[kind].push(Object.assign({ s, i }, d)); };
              const R = Math.round;
              const onSlope = (a, b) => hills.some(h => (a < h.x1 && b > h.x) || (a < h.x3 && b > h.x2));
              const auditFolder = (s, i) => {
                const gy = world.groundY;
                if (arenaX && lastGenX >= curFolder().len - 1) reachedEnd++;
                for (const c of fclusters) {
                  const floorCl = !c.plat && hills.length;
                  const base = c.plat ? c.by : gy;
                  const hubBase = floorCl ? groundYAt(c.x) : base;
                  const parts = [{ n: 'hub', a: c.x - NODE_FOLDER / 2, b: c.x + NODE_FOLDER / 2, bottom: hubBase - NODE_FOLDER_BOTTOM - NODE_FOLDER_SOLID + NODE_FOLDER }];
                  for (const f of c.files) {
                    const fx = c.x + f.dx;
                    if (f.f) parts.push({ n: 'cfile', a: fx - CFILE_DRAW / 2, b: fx + CFILE_DRAW / 2, bottom: cfileBottom(f.f) });
                    else parts.push({ n: 'nfile', a: fx - NODE_FILE / 2, b: fx + NODE_FILE / 2, bottom: (floorCl ? groundYAt(fx) : base) - (f.up || 0) });
                  }
                  for (const p of parts) {
                    if (onSlope(p.a, p.b)) bad(p.n + (c.plat ? 'OnPlatform' : '') + 'OnSlope', s, i, { a: R(p.a), b: R(p.b), hub: c.x });
                    let buried = 0;
                    for (let x = p.a; x <= p.b; x += 2) buried = Math.max(buried, p.bottom - groundYAt(x));
                    if (buried > 3) bad(p.n + 'BuriedInHill', s, i, { x: R(p.a), bottom: R(p.bottom), buried: R(buried), plat: !!c.plat });
                  }
                }
                for (const f of cfiles) if (!f.plat && onSlope(f.x - CFILE_DRAW / 2, f.x + CFILE_DRAW / 2)) bad('looseCfileOnSlope', s, i, { x: R(f.x) });
                for (const p of pickups) if (!p.plat && onSlope(p.x - p.w / 2, p.x + p.w / 2)) bad('pickupOnSlope', s, i, { x: R(p.x), kind: p.kind });
                for (const t of terminals) if (!t.plat && onSlope(t.x, t.x + t.w)) bad('portOnSlope', s, i, { x: R(t.x) });
                for (const p of pickups) if (p.plat && onSlope(p.x - p.w / 2, p.x + p.w / 2)) bad('platPickupOnSlope', s, i, { x: R(p.x) });
                for (const t of terminals) if (t.plat && onSlope(t.x, t.x + t.w)) bad('platPortOnSlope', s, i, { x: R(t.x) });
                for (const [n, arr] of [['pat', patrollers], ['bru', brutes], ['worm', worms], ['spy', spywares]]) for (const e of arr) {
                  // pat/bru bounce when e.x + e.width >= e.maxX; worm/spy bounce when e.x >= e.maxX
                  const rightEdge = (n === 'pat' || n === 'bru') ? e.maxX : e.maxX + e.width;
                  let a = Math.min(e.x, e.minX), b = Math.max(e.x + e.width, rightEdge);
                  if (n === 'spy') { a = Math.min(a, e.homeX); b = Math.max(b, e.homeX + e.width); }
                  if (onSlope(a, b)) bad(n + (e.plat ? 'Plat' : '') + 'RangeOnSlope', s, i, { x: R(e.x), a: R(a), b: R(b) });
                  if (e.plat) continue;
                  const feet = n === 'spy' ? e.baseY : e.y + e.height;
                  const surf = groundYAt(e.x + e.width / 2);
                  if (Math.abs(feet - surf) > 3) bad(n + 'FeetOffTerrain', s, i, { x: R(e.x), feet: R(feet), surf: R(surf) });
                }
                for (const f of flyers) {
                  const a = Math.min(f.x, f.minX), b = Math.max(f.x + f.width, f.maxX + f.width);
                  if (onSlope(a, b)) bad('flyerRangeOnSlope', s, i, { x: R(f.x), a: R(a), b: R(b) });
                  const sa = f.minX + f.width / 2 - 26, sb = f.maxX + f.width / 2 + 26;
                  let terr = gy; for (let x = sa; x <= sb + 3; x += 3) terr = Math.min(terr, groundYAt(Math.min(x, sb)));
                  if (f.baseY + 14 + f.height / 2 + 22 > terr - 2) bad('flyerSpriteInTerrain', s, i, { x: R(f.x) });
                }
                for (const r of rings) if (r.y + r.size > groundYAt(r.x + r.size / 2) + 2) bad('bitBelowTerrain', s, i, { x: R(r.x), y: R(r.y) });
                for (const t of terminals) { if (t.plat) continue; const tb = t.by !== undefined ? t.by : gy; if (Math.abs(tb - groundYAt(t.x + t.w / 2)) > 2) bad('portOffTerrain', s, i, { x: R(t.x) }); }
                for (const k of checkpoints) if (groundYAt(k.x) !== gy) bad('saveGateOnHill', s, i, { x: R(k.x) });
                for (const fn of fans) if (groundYAt(fn.cx) !== gy) bad('fanOnHill', s, i, { x: R(fn.cx) });
                for (const c of corrupts) if (inHillSpan(c.x, c.x + c.w, 0)) bad('corruptedFloorOnHill', s, i, { x: R(c.x) });
              };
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
                for (const t of terminals) if (!t.plat && onSlope(t.x, t.x + t.w)) portOnRamp++;
                for (const pk of pickups) if (!pk.plat && onSlope(pk.x - pk.w / 2, pk.x + pk.w / 2)) pickupOnRamp++;
                for (const cf of cfiles) if (!cf.plat && onSlope(cf.x - 20, cf.x + 20)) cfileOnRamp++;
                // ground viruses: the whole patrol range, not just where the virus stands at generation
                for (const e of patrollers.concat(brutes, worms, spywares)) if (!e.plat && onSlope(Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width))) virusOnRamp++;
                for (const f of flyers) if (onSlope(Math.min(f.x, f.minX), Math.max(f.x + f.width, f.maxX + f.width))) virusOnRamp++;
                auditFolder(s, i);
              }
              Math.random = real;
              return { folders, pits, bridges, rots, badHillCnt, badGap, badArena, badFan, badSafe, corrInHill, ckptInHill, ductInHill, portOnRamp, pickupOnRamp, cfileOnRamp, virusOnRamp, badHillPlat, audit, auditEx, reachedEnd };
            }""")
            check("300 folders: 0 pits, 0 bridges, 0 rot tiles", res['folders'] == 300 and res['pits'] == 0 and res['bridges'] == 0 and res['rots'] == 0, res)
            check("300 folders: hill counts, spacing >=1500, safe/arena/fan clearances", res['badHillCnt'] == 0 and res['badGap'] == 0 and res['badArena'] == 0 and res['badFan'] == 0 and res['badSafe'] == 0, res)
            check("300 folders: no corrupted floor/ckpt/duct in hills, no port/pickup/cfile/virus on ramps, <=1 plat per hill", res['corrInHill'] == 0 and res['ckptInHill'] == 0 and res['ductInHill'] == 0 and res['portOnRamp'] == 0 and res['pickupOnRamp'] == 0 and res['cfileOnRamp'] == 0 and res['virusOnRamp'] == 0 and res['badHillPlat'] == 0, res)
            aud = res['audit']
            check("300 folders: hub and every cluster file, pickups, ports, ground virus patrols and flyer ranges off the slopes; flat-top objects at the top height; nothing buried in a hill", res['reachedEnd'] == 300 and not any(aud.values()), {'reachedEnd': res['reachedEnd'], 'audit': aud, 'examples': res['auditEx']})
            check("No page errors", len(errs) == 0, errs)
            await b.close()
    finally:
        srv.terminate()
    print(f"SUMMARY: pass={PASS} fail={FAIL}")
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
