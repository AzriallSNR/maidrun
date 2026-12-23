#!/usr/bin/env python3
# v0.4.6 Pass 2 tests + 3 Pass 2 screenshots in tools/tests/work/v045-pass2-shots/:
#   1. Checkpoint retry: ringCount = 0 death penalty, score = 0, no high-score disqualification, map bits >= ckptRespawnX respawned
#   2. Floating HDD with vertical PCB circuit gate/archway (~110-130 up); running OR jumping through gate activates (red -> green + SAVED)
#   3. USB port chance ramp: usbFound unlock kept, boolean usbCount > 0 only (2/3 does not multiply), 0.10..0.35 (+0.05/1000), 0.07 at 0, resets on port spawn
#   4. Platform support walls: native-size tiles, zero clipped IC chips across left/right/bottom bounds, pulsing circuit nodes (LEDs + trace pulses)
#   5. Folder/file nodes on higher platforms (step-2/step-3 >= 160, clean width/no overlap); wipe strip + dropped reward grounded to p.top; floor clusters kept; checkpoints never remove/convert corrupted files
import asyncio, json, os, subprocess, sys, time
from PIL import Image
from playwright.async_api import async_playwright
import intro_seen_shim

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.abspath(os.path.join(HERE, '..', '..', 'game'))
SHOTS = os.path.abspath(os.path.join(HERE, 'work', 'v045-pass2-shots'))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8796
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')

RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ('' if ok else f"  -- {detail}"), flush=True)

def serve():
    return subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                            cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def new_page(b, mode='folders', maid='mara', dpr=1):
    ctx = await b.new_context(viewport={'width': 960, 'height': 540}, device_scale_factor=dpr)
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script(
        f"localStorage.setItem('maidrunMaid',{json.dumps(maid)});"
        f"localStorage.setItem('maidrunPlayer','Tester');"
        f"localStorage.setItem('maidrunMode',{json.dumps(mode)});"
    )
    await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.wait_for_timeout(350)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(120)
    return ctx, pg, errs

SEED = """(s) => { let a = s >>> 0; Math.random = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }"""
FOLDER = """(i) => { folderIdx = i; resetWorld(0); beginRun(); fadeState.active = false; fadeState.alpha = 0; folderCard = 0; fadeState.alpha = 0; }"""

async def main():
    os.makedirs(SHOTS, exist_ok=True)
    srv = serve(); time.sleep(0.8)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)

            # ---- Version + Item 1 (Checkpoint Retry) + Item 2 (Floating HDD Gate) ----
            ctx, pg, errs = await new_page(b, maid='mara', dpr=2)
            ver = await pg.evaluate("window.MAIDRUN_VERSION")
            check('version: game/version.js is 0.4.8', ver == '0.4.8', ver)

            await pg.evaluate(SEED, 4601); await pg.evaluate(FOLDER, 1)
            # Test jumping through the gate column (above floor height!) activates checkpoint
            r_jump = await pg.evaluate("""() => {
              const k = checkpoints[0];
              k.active = false; k.snap = null; ckptLast = -1;
              player.x = k.x - player.width / 2;
              player.y = world.groundY - CKPT_GATE_H + 10; // high up in the gate column (jumping)
              player.onGround = false;
              updateCheckpoints();
              const pop = scorePopups.find(p => p.text === 'SAVED');
              return { active: k.active, gateH: CKPT_GATE_H, popY: pop ? pop.y : null, gy: world.groundY };
            }""")
            check('item 2: jumping through floating HDD gate column (~110-130 up) activates checkpoint + SAVED popup',
                  r_jump['active'] and 110 <= r_jump['gateH'] <= 130 and r_jump['popY'] is not None and r_jump['popY'] < r_jump['gy'] - 110,
                  r_jump)

            # Test Item 1: saveRetry resets ringCount=0, score=0, keeps other state, respawns map bits >= ckptRespawnX(k)
            r_retry = await pg.evaluate("""() => {
              const k = checkpoints[1];
              ringCount = 42; score = 8888; usbCount = 2; usbFound = true; shieldActive = 1; corruption = 33;
              activateCkpt(k);
              const rx = ckptRespawnX(k);
              // Collect some rings behind rx and some ahead of rx, then run cleanupWorld()
              let behind = 0, ahead = 0;
              for (const r of rings) {
                if (r.x < rx - 50 && behind < 3) { r.collected = true; behind++; }
                if (r.x >= rx && ahead < 8) { r.collected = true; ahead++; }
              }
              cleanupWorld();
              const beforeAheadCol = rings.filter(r => r.x >= rx && r.collected).length;
              const beforeBehindCol = rings.filter(r => r.x < rx - 50 && r.collected).length;
              ringCount = 19; score = 9999; usbCount = 0; shieldActive = 0;
              saveRetry();
              const afterAheadCol = rings.filter(r => r.x >= rx && r.collected).length;
              const afterBehindCol = rings.filter(r => r.x < rx - 50 && r.collected).length;
              return {
                ringCount, score, usbCount, usbFound, shieldActive, corruption, runRetries,
                ahead, behind, beforeAheadCol, afterAheadCol, beforeBehindCol, afterBehindCol,
                px: Math.round(player.x), wantX: Math.round(rx), invuln: player.invulnTimer
              };
            }""")
            check('item 1: saveRetry sets ringCount=0, score=0, keeps saved state, respawns map bits >= ckptRespawnX(k) (keeps behind collected)',
                  r_retry['ringCount'] == 0 and r_retry['score'] == 0 and r_retry['usbCount'] == 2 and r_retry['shieldActive'] == 1
                  and r_retry['corruption'] == 33 and r_retry['runRetries'] >= 1
                  and r_retry['ahead'] > 0 and r_retry['beforeAheadCol'] == r_retry['ahead'] and r_retry['afterAheadCol'] == 0
                  and r_retry['afterBehindCol'] == r_retry['beforeBehindCol']
                  and r_retry['px'] == r_retry['wantX'] and r_retry['invuln'] == 90,
                  r_retry)

            # Screenshot 1: Floating HDD gate red (before) and green + SAVED (after), combined side-by-side
            await pg.evaluate("""() => {
              groundSegments.length = 0; groundSegments.push({ x: -1000, width: 400000 }); lastGenX = 1e9;
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; rings.length = 0; platforms.length = 0;
              corrupts.length = 0; cfiles.length = 0; fclusters.length = 0; powerups.length = 0; pickups.length = 0;
              terminals.length = 0; scorePopups.length = 0; checkpoints.length = 0; ckptLast = -1;
              addCkpt(3400, 3400);
              player.x = 3260; player.y = world.groundY - player.height; player.onGround = true; player.facing = 1;
              fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              camera.x = 3120; worldClockMs = 1200; draw();
            }""")
            s1a = os.path.join(SHOTS, '_tmp_1a_red.png')
            s1b = os.path.join(SHOTS, '_tmp_1b_green.png')
            await pg.screenshot(path=s1a, clip={'x': 120, 'y': 140, 'width': 440, 'height': 360})
            await pg.evaluate("""() => {
              player.x = 3440; activateCkpt(checkpoints[0]);
              for (let i = 0; i < 8; i++) { checkpoints[0].spin--; scorePopups.forEach(p => { p.timer--; p.y += p.dy; }); }
              worldClockMs = 1500; draw();
            }""")
            await pg.screenshot(path=s1b, clip={'x': 120, 'y': 140, 'width': 440, 'height': 360})
            im_a, im_b = Image.open(s1a), Image.open(s1b)
            comb = Image.new('RGB', (im_a.width + im_b.width + 8, im_a.height), (10, 14, 22))
            comb.paste(im_a, (0, 0)); comb.paste(im_b, (im_a.width + 8, 0))
            shot1 = os.path.join(SHOTS, '1_floating_hdd_gate.png')
            comb.save(shot1)
            os.remove(s1a); os.remove(s1b)
            check('screenshot 1: floating HDD gate (red before / green+SAVED after)', os.path.getsize(shot1) > 2000, [shot1, os.path.getsize(shot1)])

            # ---- Item 3: USB Port Chance Ramp ----
            r_usb = await pg.evaluate("""() => {
              resetWorld(0);
              usbFound = false; usbCount = 0; lastTerminalX = 5000; usbRampStartX = 5000;
              const c0 = portChanceAt(9000);
              // unlock + carry 1 USB
              usbFound = true; usbCount = 1; lastTerminalX = 5000; usbRampStartX = 5000;
              const pts1 = [5000, 6000, 7000, 8000, 9000, 10000, 15000].map(x => Math.round(portChanceAt(x) * 1000) / 1000);
              // carry 2 and 3 USBs: must be identical (boolean only)
              usbCount = 2; const pts2 = [5000, 7000, 10000].map(x => Math.round(portChanceAt(x) * 1000) / 1000);
              usbCount = 3; const pts3 = [5000, 7000, 10000].map(x => Math.round(portChanceAt(x) * 1000) / 1000);
              // pickup from 0 sets usbRampStartX
              usbCount = 0; lastTerminalX = 2000; usbRampStartX = 0; player.x = 6400;
              collectTrackPickup({ kind: 'usb', x: 6400, y: world.groundY - 32 });
              const afterPick = { usbFound, usbCount, rampX: usbRampStartX, atPick: Math.round(portChanceAt(6400) * 1000) / 1000, atPlus2k: Math.round(portChanceAt(8400) * 1000) / 1000 };
              // picking up a 2nd USB does NOT reset ramp
              player.x = 8400;
              collectTrackPickup({ kind: 'usb', x: 8400, y: world.groundY - 32 });
              const afterPick2 = { usbCount, rampX: usbRampStartX, atNow: Math.round(portChanceAt(8400) * 1000) / 1000 };
              // spawning a port via pickFeature resets ramp
              const oldRnd = Math.random; Math.random = () => 0.01; featCooldown = 0;
              const feat = pickFeature(9000, 500);
              Math.random = oldRnd;
              const afterSpawn = { feat, lastTerminalX, usbRampStartX, at9000: Math.round(portChanceAt(9000) * 1000) / 1000 };
              // usbFound=false still skips terminal
              usbFound = false; usbCount = 0; featCooldown = 0; lastTerminalX = 0; usbRampStartX = 0;
              const oldRnd2 = Math.random; Math.random = () => 0.01;
              const featLocked = pickFeature(9000, 500);
              Math.random = oldRnd2;
              return { c0, pts1, pts2, pts3, afterPick, afterPick2, afterSpawn, featLocked };
            }""")
            check('item 3: USB port ramp 0.07 at 0, 0.10..0.35 (+0.05/1000) when usbCount>0, 2/3 identical, resets on port spawn, usbFound kept',
                  r_usb['c0'] == 0.07
                  and r_usb['pts1'] == [0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.35]
                  and r_usb['pts2'] == [0.1, 0.2, 0.35] and r_usb['pts3'] == [0.1, 0.2, 0.35]
                  and r_usb['afterPick']['atPick'] == 0.1 and r_usb['afterPick']['atPlus2k'] == 0.2
                  and r_usb['afterPick2']['rampX'] == 6400 and r_usb['afterPick2']['atNow'] == 0.2
                  and r_usb['afterSpawn']['feat'] == 'terminal' and r_usb['afterSpawn']['at9000'] == 0.1
                  and r_usb['featLocked'] == 'calm',
                  r_usb)

            # ---- Item 4: Platform Walls (no clipped chips + pulsing nodes) ----
            r_wall = await pg.evaluate("""() => {
              let a = 9001; Math.random = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
              folderIdx = 0; resetWorld(0); beginRun(); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const p3 = platforms.find(p => p.step === 3) || platforms.find(p => p.step === 2);
              // Seed plenty of active PCB pulses across the platform so we verify pulses draw on the wall
              PCB.pulses.length = 0;
              for (let k = 0; k < 12; k++) {
                PCB.pulses.push({ x: p3.x + 20 + k * 14, lane: k % 4, dir: k % 2 ? 1 : -1, sp: 2.5, life: 60, max: 100, pow: 0.9, kick: false });
              }
              PCB.busy = 0.4; PCB.clock = 1234;
              // Spy on pcbDrawPart (for chips) and ctx.drawImage (for PCB.dots pulsing nodes) during drawSupportBoard
              const gy = world.groundY, y0 = p3.top + PLAT_THICK, m = WALL_CHIP_MARGIN;
              let chipDraws = 0, clippedChips = 0, dotDraws = 0;
              const origPart = pcbDrawPart, origImg = ctx.drawImage;
              let curP = null, baseT = null;
              pcbDrawPart = function(g, part) {
                if (curP === p3 && baseT && part.t === 'chip') {
                  chipDraws++;
                  const T = g.getTransform();
                  const cx0 = part.x - 1, cx1 = part.x + part.w + 1, cy0 = 19, cy1 = 51;
                  const wx0 = (T.e - baseT.e) / baseT.a + cx0;
                  const wx1 = (T.e - baseT.e) / baseT.a + cx1;
                  const wy0 = (T.f - baseT.f) / baseT.d + cy0;
                  const wy1 = (T.f - baseT.f) / baseT.d + cy1;
                  if (wx0 < p3.x + m - 0.01 || wx1 > p3.x + p3.w - m + 0.01 || wy0 < y0 + 1.99 || wy1 > gy - m + 0.01) clippedChips++;
                }
                return origPart.apply(this, arguments);
              };
              const dots = new Set(PCB.dots);
              ctx.drawImage = function(img) { if (curP === p3 && dots.has(img)) dotDraws++; return origImg.apply(this, arguments); };
              camera.x = p3.x - 240;
              const origSup = drawSupportBoard;
              drawSupportBoard = function(q, ggy) {
                curP = q;
                if (q === p3) baseT = ctx.getTransform();
                try { return origSup.apply(this, arguments); } finally { curP = null; }
              };
              try { draw(); } finally { pcbDrawPart = origPart; ctx.drawImage = origImg; drawSupportBoard = origSup; }
              return { step: p3.step, x: p3.x, w: p3.w, top: p3.top, chipDraws, clippedChips, dotDraws };
            }""")
            check('item 4: support wall draws whole unclipped IC chips inside bounds and pulsing circuit nodes (LEDs + trace pulses)',
                  r_wall['clippedChips'] == 0 and r_wall['dotDraws'] > 0, r_wall)

            # Screenshot 2: close-up of platform support wall with whole unclipped IC chips & pulsing nodes
            box2 = await pg.evaluate("""() => {
              const hasChip = (p) => {
                const y0 = p.top + PLAT_THICK, gy = world.groundY, m = WALL_CHIP_MARGIN;
                let visL = p.x + m, visR = p.x + p.w - m;
                const idx = platforms.indexOf(p);
                for (let qi = idx + 1; qi < platforms.length; qi++) {
                  const q = platforms[qi];
                  if (q.top + PLAT_THICK < gy && q.x < p.x + p.w && q.x + q.w > p.x) {
                    if (q.x > p.x && q.x < p.x + p.w) visR = Math.min(visR, q.x - m);
                    if (q.x + q.w > p.x && q.x + q.w < p.x + p.w) visL = Math.max(visL, q.x + q.w + m);
                  }
                }
                for (let ty = y0; ty < gy; ty += PCB_TH)
                  for (let i = Math.floor(p.x / PCB_TW); i * PCB_TW < p.x + p.w; i++)
                    for (const part of PCB.layouts[pcbVariantAt(i)].parts)
                      if (part.t === 'chip') {
                        const tx = i * PCB_TW;
                        if (tx + part.x - 1 >= visL && tx + part.x + part.w + 1 <= visR && ty + 19 >= y0 + 2 && ty + 51 <= gy - m) return true;
                      }
                return false;
              };
              const p3 = platforms.find(p => p.step === 3 && hasChip(p)) || platforms.find(p => p.step === 2 && hasChip(p)) || platforms.find(p => hasChip(p));
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; rings.length = 0; pickups.length = 0;
              terminals.length = 0; corrupts.length = 0; cfiles.length = 0; fclusters.length = 0;
              PCB.pulses.length = 0;
              for (let k = 0; k < 10; k++) {
                PCB.pulses.push({ x: p3.x + 18 + k * 16, lane: k % 4, dir: k % 2 ? 1 : -1, sp: 2.5, life: 60, max: 100, pow: 0.95, kick: k % 3 === 0 });
              }
              PCB.busy = 0.55; PCB.clock = 900;
              player.x = p3.x - 240; player.y = world.groundY - player.height; player.onGround = true;
              camera.x = p3.x - 320;
              let T = null;
              const o = drawSupportBoard;
              drawSupportBoard = function(q, gy) { if (q === p3) T = ctx.getTransform(); return o(q, gy); };
              try { draw(); } finally { drawSupportBoard = o; }
              const r = ctx.canvas.getBoundingClientRect(), k = r.width / ctx.canvas.width;
              const X = (x) => (T.a * x + T.e) * k + r.left, Y = (y) => (T.d * y + T.f) * k + r.top;
              return { x: Math.max(0, X(p3.x - 35)), y: Math.max(0, Y(p3.top - 20)), width: T.a * (p3.w + 70) * k, height: T.d * (world.groundY - p3.top + 55) * k };
            }""")
            shot2 = os.path.join(SHOTS, '2_platform_wall_closeup.png')
            await pg.screenshot(path=shot2, clip=box2)
            check('screenshot 2: platform support wall close-up', os.path.getsize(shot2) > 10000, shot2)

            # ---- Item 5: Folder/File Nodes on Higher Platforms ----
            r_plat_nodes = await pg.evaluate("""() => {
              let platCount = 0, floorCount = 0, badPlat = 0, sample = null;
              for (let s = 1; s <= 40; s++) {
                let a = (7700 + s) >>> 0; Math.random = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
                folderIdx = s % 5; resetWorld(0); beginRun(); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
                for (const c of fclusters) {
                  if (c.plat) {
                    platCount++;
                    const rise = world.groundY - c.plat.top;
                    if (rise < 160 || c.plat.virus || c.plat.port || c.plat.pickup) badPlat++;
                    if (!sample) sample = { seed: 7700 + s, fi: s % 5, rise, w: c.plat.w, step: c.plat.step, cx: c.x, top: c.plat.top };
                  } else floorCount++;
                }
              }
              return { platCount, floorCount, badPlat, sample };
            }""")
            check('item 5: platform folder/file nodes spawn on step-2/step-3 (>=160) clean platforms alongside floor clusters',
                  r_plat_nodes['platCount'] > 0 and r_plat_nodes['floorCount'] > 0 and r_plat_nodes['badPlat'] == 0,
                  r_plat_nodes)

            # Verify wipe strip + dropped floppy/USB reward are grounded to p.top (not world.groundY)
            samp = r_plat_nodes['sample']
            r_wipe = await pg.evaluate("""(samp) => {
              let a = samp.seed >>> 0; Math.random = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
              folderIdx = samp.fi; resetWorld(0); beginRun(); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const cf = cfiles.find(f => f.plat);
              const p = cf.plat;
              // Screenshot 3 first (clean view of folder/file node on step-2/step-3 platform)
              patrollers.length = 0; brutes.length = 0; flyers.length = 0;
              player.x = p.x + 14; player.y = p.top - player.height; player.onGround = true; player.facing = 1;
              camera.x = Math.max(0, p.x - 280);
              draw();
              return { fx: cf.x, fby: cf.by, ptop: p.top, step: p.step, pw: p.w, px: p.x };
            }""", samp)
            shot3 = os.path.join(SHOTS, '3_platform_file_node.png')
            await pg.screenshot(path=shot3)
            check('screenshot 3: folder/file node on step-2/step-3 platform', os.path.getsize(shot3) > 10000, shot3)

            r_repair = await pg.evaluate("""() => {
              const cf = cfiles.find(f => f.plat);
              const p = cf.plat;
              player.x = cf.x - player.width / 2; player.y = p.top - player.height; player.onGround = true; player.facing = 1;
              updateCorruptedFiles();
              const wiping = !!wipe && wipe.f === cf;
              const pyDuringWipe = player.y + player.height;
              // Spy drawWipe y coordinate
              let wipeDrawBottom = null;
              const origSp = drawSprite;
              drawSprite = function(c, key, src, dx, dy, dw, dh) {
                if (String(key).startsWith('wipe_')) wipeDrawBottom = Math.round(dy + dh);
                return origSp.apply(this, arguments);
              };
              try { drawWipe(); } finally { drawSprite = origSp; }
              // Advance repair to completion and let reward land
              for (let i = 0; i < 95 && cf.st !== 'clean'; i++) updateCorruptedFiles();
              // Move player away so reward lands without instant auto-pickup
              player.x = p.x - 200;
              for (let i = 0; i < 60 && cfileRewards.length && !cfileRewards[0].landed; i++) updateCorruptedFiles();
              const rw = cfileRewards[0];
              const wantRestY = p.top - (rw && rw.kind === 'usb' ? 32 : 16);
              return { wiping, pyDuringWipe, wipeDrawBottom, ptop: p.top, gy: world.groundY,
                       rwKind: rw && rw.kind, rwY: rw && Math.round(rw.y), wantRestY, rwLanded: rw && rw.landed,
                       rwInPlat: rw && rw.x >= p.x && rw.x <= p.x + p.w };
            }""")
            check('item 5: repairing platform corrupted file grounds wipe strip and dropped floppy/USB reward to p.top (not groundY)',
                  r_repair['wiping'] and abs(r_repair['pyDuringWipe'] - r_repair['ptop']) < 0.1
                  and r_repair['wipeDrawBottom'] == r_repair['ptop']
                  and r_repair['rwLanded'] and r_repair['rwY'] == r_repair['wantRestY'] and r_repair['rwInPlat'],
                  r_repair)

            check('no page errors', not errs, errs[:3])
            await ctx.close()
            await b.close()
    finally:
        srv.terminate()

    f = [r for r in RES if not r[1]]
    print(f"\n{len(RES) - len(f)} passed, {len(f)} failed")
    sys.exit(1 if f else 0)

asyncio.run(main())
