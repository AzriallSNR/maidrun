#!/usr/bin/env python3
# v0.4.8 CPU cooler fans + fan platforms tests (SPEC-code-048.md §1 + Producer ruling 2026-12-23 19:20)
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9881
BUILD = sys.argv[2] if len(sys.argv) > 2 else os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
SHOTS = os.path.abspath(os.path.join(os.path.dirname(__file__), 'work', 'v048-shots'))
os.makedirs(SHOTS, exist_ok=True)

RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:400] if detail != '' else ''), flush=True)

async def new_page(b, maid='mara', mode='folders'):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720})
    await ctx.add_init_script(f"localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunStartAsked','1');localStorage.setItem('maidrunMaid',{json.dumps(maid)});localStorage.setItem('maidrunMode',{json.dumps(mode)});")
    pg = await ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    await pg.goto(f'http://127.0.0.1:{PORT}/')
    await pg.wait_for_timeout(350)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(350)
    await pg.evaluate("window.requestAnimationFrame = () => 0")
    return ctx, pg, errs

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.7)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))

            # 1. 200 folders (40 seeds x 5 folders) placement, clearances, stats
            ctx, pg, errs = await new_page(b)
            f200 = await pg.evaluate("""() => {
                const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
                const real = Math.random;
                let folders = 0, with2 = 0, with1 = 0, with0 = 0;
                let cleanH = 0, rem1H = 0, rem2H = 0, skipH = 0;
                let sumGrpB = 0, sumPlatB = 0, sumGrpA = 0, sumPlatA = 0;
                let badHalf = 0, badFloor = 0, badVirus = 0, badClear = 0, badContents = 0, badCfiles = 0;
                let cfCount = 0, flpCount = 0;
                for (let s = 1; s <= 40; s++) {
                    for (let i = 0; i < 5; i++) {
                        Math.random = mul(s * 7919 + i * 131 + 17);
                        folderIdx = i; resetWorld(0); usbFound = true; trackFeaturesOn = true; lastGenX = 0; generateWorld();
                        folders++;
                        if (fans.length === 2) with2++;
                        else if (fans.length === 1) with1++;
                        else with0++;
                        cleanH += fanStats.clean; rem1H += fanStats.rem1; rem2H += fanStats.rem2; skipH += fanStats.skipped;
                        sumGrpB += fanStats.groupsBefore; sumPlatB += fanStats.platsBefore;
                        sumGrpA += fanStats.groupsAfter; sumPlatA += fanStats.platsAfter;
                        const mid = curFolder().len / 2;
                        const h1 = fans.filter(f => f.cx < mid).length, h2 = fans.filter(f => f.cx >= mid).length;
                        if (h1 > 1 || h2 > 1) badHalf++;
                        const ordCf = cfiles.filter(f => !f.fanExtra).length;
                        if (ordCf < 3 || ordCf > 5) badCfiles++;
                        for (const f of fans) {
                            const a = f.platA, b = f.platB, spanA = f.cx - 300, spanB = b + 300;
                            if (!ductFloorOk(spanA, spanB)) badFloor++;
                            const gapTo = (l, r) => ckptGap(a, b, l, r);
                            if (checkpoints.some(k => gapTo(k.x - CKPT_OPEN / 2 - CKPT_POST_W, k.x + CKPT_OPEN / 2 + CKPT_POST_W) < 200)) badClear++;
                            if (terminals.some(t => gapTo(t.x, t.x + t.w) < 250)) badClear++;
                            if (corrupts.some(cr => gapTo(cr.x, cr.x + cr.w) < 250)) badClear++;
                            if (ducts.some(d => gapTo(d.x, d.x + d.w) < 250)) badClear++;
                            if (platforms.some(pl => !pl.fan && (gapTo(pl.x, pl.x + pl.w) < 250 || (pl.step >= 2 && gapTo(pl.x, pl.x + pl.w) < 700)))) badClear++;
                            // Virus check in [spanA, spanB]
                            for (const e of patrollers.concat(brutes, worms)) {
                                if (e.plat) continue;
                                const l = Math.min(e.x, e.minX != null ? e.minX : e.x), r = Math.max(e.x + e.width, e.maxX != null ? e.maxX : e.x + e.width);
                                if (l < spanB && r > spanA) badVirus++;
                            }
                            for (const e of spywares) {
                                if (e.homeX - 120 < spanB && e.homeX + e.width + 120 > spanA) badVirus++;
                            }
                            for (const f of flyers) {   // v0.4.8: flying viruses count too (SPEC: no virus patrols in the span)
                                const l = Math.min(f.x, f.minX), r = Math.max(f.x + f.width, f.maxX + f.width);
                                if (l < spanB && r > spanA) badVirus++;
                            }
                            // Fan platform contents: 8 bits + (1 extra cfile OR 1 floppy)
                            const fp = platforms.find(pl => pl.fan && pl.x === a);
                            const nBits = fp ? fp.rings.length : 0;
                            const nCf = cfiles.filter(cf => cf.plat === fp && cf.fanExtra).length;
                            const nFl = pickups.filter(pk => pk.plat === fp && pk.kind === 'floppy').length;
                            cfCount += nCf; flpCount += nFl;
                            if (!fp || Math.round(world.groundY - fp.top) !== 240 || fp.w !== 580 || nBits !== 8 || (nCf + nFl) !== 1) badContents++;
                        }
                    }
                }
                Math.random = real;
                return {
                    folders, with2, with1, with0,
                    cleanH, rem1H, rem2H, skipH,
                    avgGrpBefore: +(sumGrpB / folders).toFixed(2),
                    avgPlatBefore: +(sumPlatB / folders).toFixed(2),
                    avgGrpAfter: +(sumGrpA / folders).toFixed(2),
                    avgPlatAfter: +(sumPlatA / folders).toFixed(2),
                    badHalf, badFloor, badVirus, badClear, badContents, badCfiles,
                    cfCount, flpCount
                };
            }""")
            print('  200-folder metrics:', json.dumps(f200), flush=True)
            check('200 folders: 0 folders with 0 fans, >= 98% (196/200) have 2 fans, max 1 per half', f200['with0'] == 0 and f200['with2'] >= 196 and f200['badHalf'] == 0, f200)
            check('200 folders: plain floor [-300,+300], clearances (200 gate / 250 feat / 700 stair), 0 viruses in span', f200['badFloor'] == 0 and f200['badClear'] == 0 and f200['badVirus'] == 0, f200)
            check('200 folders: fan platform 240x580, 8 bits + 1 extra cfile/floppy (both appear), folder keeps 3-5 ord cfiles', f200['badContents'] == 0 and f200['badCfiles'] == 0 and f200['cfCount'] > 100 and f200['flpCount'] > 100, f200)
            await ctx.close()

            # 1b. v0.4.8: floor viruses moved out of a fan span must not be stacked on the same spot (5 folders x 1000 seeds, sweep seeding)
            ctx, pg, errsS = await new_page(b)
            stk = await pg.evaluate("""() => {
                const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
                let folders = 0, stacked = 0, stackedFolders = 0; const ex = [];
                for (let fi = 0; fi < 5; fi++) for (let seed = 1; seed <= 1000; seed++) {
                    Math.random = mul(seed * 104729 + fi * 31); folderIdx = fi; resetWorld(0); usbFound = true; bitEra = seed % 2 ? 0 : 6; trackFeaturesOn = true; lastGenX = 0; generateWorld();
                    folders++;
                    let ex0 = 0;
                    for (const arr of [patrollers, brutes, worms, spywares]) {
                        const seen = new Map();
                        for (const e of arr) { if (e.plat) continue; const key = [Math.round(e.x), Math.round(e.minX ?? 0), Math.round(e.maxX ?? 0)].join(','); seen.set(key, (seen.get(key) || 0) + 1); }
                        for (const v of seen.values()) if (v > 1) ex0 += v - 1;
                    }
                    if (ex0) { stacked += ex0; stackedFolders++; if (ex.length < 8) ex.push([fi + 1, seed, ex0]); }
                }
                return { folders, stacked, stackedFolders, ex };
            }""")
            check('5000 folders: 0 floor viruses of the same kind stacked on the same x and patrol range (fan relocation)', stk['stacked'] == 0, stk)
            await ctx.close()

            # 2. Endless fan slots at FAN_ENDLESS_EVERY (Producer ruling 2026-12-23: 10000, since none of 8000/9000/10000 kept
            #    ducts, USB ports and corrupted patches within 5% of no-fans; 20 seeds x 10 slots = 200 slots)
            ctx, pg, errs2 = await new_page(b, mode='endless')
            e200 = await pg.evaluate("""() => {
                const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
                const real = Math.random;
                let slots = 0, placed = 0, badFloor = 0, badVirus = 0, badSpacing = 0, E = 0;
                for (let s = 1; s <= 20; s++) {
                    Math.random = mul(s * 9973 + 5);
                    gameMode = 'endless'; resetWorld(0); usbFound = true; trackFeaturesOn = true;
                    E = FAN_ENDLESS_EVERY;
                    for (let x = 0; x <= 11 * E + 8000; x += 800) { camera.x = x; generateWorld(); }
                    // slots 1..10: slot k owns [k*E - E/2, k*E + E/2); its reserved centre lies within 2400 of k*E
                    for (let k = 1; k <= 10; k++) {
                        slots++;
                        const inSlot = fans.filter(f => f.cx >= k * E - E / 2 && f.cx < k * E + E / 2);
                        if (inSlot.length >= 1) placed++;
                        if (inSlot.length > 1) badSpacing++;
                    }
                    const inWin = fans.filter(f => f.cx >= E / 2 && f.cx < 10 * E + E / 2);
                    for (const f of inWin) {
                        const spanA = f.cx - 300, spanB = f.platB + 300;
                        if (!ductFloorOk(spanA, spanB)) badFloor++;
                        for (const e of patrollers.concat(brutes, worms)) {
                            if (e.plat) continue;
                            const l = Math.min(e.x, e.minX != null ? e.minX : e.x), r = Math.max(e.x + e.width, e.maxX != null ? e.maxX : e.x + e.width);
                            if (l < spanB && r > spanA) badVirus++;
                        }
                    }
                }
                Math.random = real;
                return { slots, placed, badFloor, badVirus, badSpacing, E };
            }""")
            print('  200-Endless fan slots:', json.dumps(e200), flush=True)
            check('Endless: >= 98% of fan slots (one per FAN_ENDLESS_EVERY = 10000) get their fan across 200 slots, plain floor & 0 viruses in span', e200['E'] == 10000 and e200['placed'] >= 0.98 * e200['slots'] and e200['badSpacing'] == 0 and e200['badFloor'] == 0 and e200['badVirus'] == 0, e200)
            await ctx.close()

            # 3. Physics: lift peaks, 300 cap (hold + PING), all 14 maids land on 240 platform, slide over fan, OVERCLOCK, floor bypass
            ctx, pg, errs3 = await new_page(b)
            phys = await pg.evaluate("""() => {
                const stage = (maidIdx) => {
                    selectedMaid = maidIdx; resetWorld(0); beginRun(); fadeState.active = false;
                    groundSegments.length = 0; groundSegments.push({ x: -1000, width: 20000 }); lastGenX = 1e9;
                    patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                    platforms.length = 0; fans.length = 0; rings.length = 0; pickups.length = 0; cfiles.length = 0;
                    addFan(1200);
                    player.x = 700; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true; player.facing = 1;
                    camera.x = 500;
                };
                // Peaks without platform blocking? Measure max rise above floor (feet)
                const measurePeak = (holdJump, usePing, overclock) => {
                    stage(0);
                    platforms.length = 0; // remove platform so we measure pure lift apex
                    if (usePing) pingTimer = PING_FRAMES;
                    if (overclock) speedBoostTimer = OVERCLOCK_FRAMES;
                    player.x = 1200 - player.width / 2; player.y = world.groundY - player.height; player.onGround = true;
                    let maxRise = 0, usedPing = false, v0 = 0;
                    for (let f = 0; f < 100; f++) {
                        keys.jump = holdJump;
                        if (usePing && !usedPing && f === 16) { keys.jumpPressed = true; usedPing = true; }
                        update();
                        if (f === 0) v0 = player.velY;
                        const rise = world.groundY - (player.y + player.height);
                        if (rise > maxRise) maxRise = rise;
                        if (f > 5 && player.onGround) break;
                    }
                    keys.jump = false;
                    return { v0: +v0.toFixed(2), maxRise: Math.round(maxRise) };
                };
                const pkNoHold = measurePeak(false, false, false);
                const pkHold = measurePeak(true, false, false);
                const pkPing = measurePeak(true, true, false);
                const pkOc = measurePeak(false, false, true);

                // All 14 maids run at full speed onto fan and land on the 240 platform
                const maidsLand = {};
                for (let i = 0; i < MAIDS.length; i++) {
                    stage(i);
                    let landed = false;
                    for (let f = 0; f < 160; f++) {
                        keys.right = true; update();
                        const feet = Math.round(world.groundY - (player.y + player.height));
                        if (player.onGround && feet === 240 && player.x > 1140 && player.x < 1720) { landed = true; break; }
                    }
                    keys.right = false;
                    maidsLand[MAIDS[i].id] = landed;
                }

                // Sliding onto fan ends slide and lifts onto platform
                stage(0);
                let slideLifted = false, slideEnded = false;
                for (let f = 0; f < 160; f++) {
                    keys.right = true;
                    if (f === 35) keys.buyPressed = true;
                    update();
                    if (fanFlight && !slide.active) slideEnded = true;
                    const feet = Math.round(world.groundY - (player.y + player.height));
                    if (player.onGround && feet === 240) { slideLifted = true; break; }
                }
                keys.right = false;

                // Jumping over the fan stays on floor route (passes x > 1800 on floor)
                stage(0);
                let bypassed = false;
                for (let f = 0; f < 180; f++) {
                    keys.right = true;
                    if (player.onGround && player.x + player.width > 1110 && player.x < 1140) { keys.jumpPressed = true; keys.jump = true; }
                    if (player.x > 1250) keys.jump = false;
                    update();
                    if (player.onGround && Math.round(world.groundY - (player.y + player.height)) === 0 && player.x > 1800) { bypassed = true; break; }
                }
                keys.right = false; keys.jump = false;

                return { pkNoHold, pkHold, pkPing, pkOc, maidsLand, slideEnded, slideLifted, bypassed };
            }""")
            print('  physics:', json.dumps(phys), flush=True)
            check('lift peaks: no-hold > 240 & <= 300; hold & PING capped at 300; OVERCLOCK unchanged',
                  250 <= phys['pkNoHold']['maxRise'] <= 295 and phys['pkHold']['maxRise'] == 300 and phys['pkPing']['maxRise'] == 300 and phys['pkOc']['maxRise'] == phys['pkNoHold']['maxRise'],
                  {k: phys[k] for k in ('pkNoHold', 'pkHold', 'pkPing', 'pkOc')})
            check('all 14 maids land cleanly on the 240 fan platform at full run', all(phys['maidsLand'].values()), phys['maidsLand'])
            check('sliding onto fan ends slide and lifts onto platform; jumping over fan takes floor route', phys['slideEnded'] and phys['slideLifted'] and phys['bypassed'], [phys['slideEnded'], phys['slideLifted'], phys['bypassed']])

            # 4. Screenshots: fan_lifting.png & fan_platform.png
            await pg.evaluate("""() => {
                selectedMaid = 0; resetWorld(0); beginRun(); fadeState.active = false; folderCard = 0;
                groundSegments.length = 0; groundSegments.push({ x: -1000, width: 20000 }); lastGenX = 1e9;
                patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                platforms.length = 0; fans.length = 0; rings.length = 0; pickups.length = 0; cfiles.length = 0;
                addFan(1200);
                player.x = 1120; player.y = world.groundY - player.height; player.velX = 8; player.velY = 0; player.onGround = true; player.facing = 1;
                for (let f = 0; f < 16; f++) { keys.right = true; update(); }
                keys.right = false;
                camera.x = 1040;
                draw();
            }""")
            await pg.screenshot(path=os.path.join(SHOTS, 'fan_lifting.png'))

            await pg.evaluate("""() => {
                for (let f = 0; f < 45; f++) { keys.right = true; update(); if (player.onGround && Math.round(world.groundY - (player.y + player.height)) === 240) break; }
                keys.right = false;
                camera.x = 1060;
                draw();
            }""")
            await pg.screenshot(path=os.path.join(SHOTS, 'fan_platform.png'))
            check('no page errors (fans)', not (errs or errs2 or errs3), (errs + errs2 + errs3)[:3])
            await ctx.close()
            await b.close()
    finally:
        srv.terminate()
    bad = [r for r in RES if not r[1]]
    print(f'\n{len(RES)-len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)

asyncio.run(main())
