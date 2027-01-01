#!/usr/bin/env python3
"""Targeted test suite + real-art anchor checks + screenshots for MAIDRUN v0.4.14."""
import asyncio, json, os, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8977
ROOT = Path(__file__).resolve().parents[2]
GAME_DIR = ROOT / 'game'
URL = f'http://127.0.0.1:{PORT}/'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
SHOTS = Path('/workspace/sonic/v0414-checks/shots')
SHOTS.mkdir(parents=True, exist_ok=True)

results = []
def check(group, name, ok, info=None):
    results.append((group, name, bool(ok), info))
    tag = 'PASS' if ok else 'FAIL'
    s = f' | {str(info)[:350]}' if info is not None else ''
    print(f'[P{group}] {tag} {name}{s}', flush=True)

SEED_JS = """(() => {
  window.requestAnimationFrame = () => 0;
  let q = [], now = performance.now();
  window.requestAnimationFrame = cb => { q.push(cb); return q.length; };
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
})();"""

async def main():
    srv = subprocess.Popen(
        [sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '-d', str(GAME_DIR)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    await asyncio.sleep(0.6)
    page_errors = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, executable_path=CHROME)
            ctx = await browser.new_context(viewport={'width': 960, 'height': 540})
            await ctx.add_init_script("localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunIntroSeen','1'); localStorage.setItem('maidrunTutorialDone','1');")
            await ctx.add_init_script(SEED_JS)
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: page_errors.append(str(e)))
            await pg.goto(URL)
            await pg.wait_for_function("typeof generateWorld === 'function' && IMG.hwRam && IMG.hwRam.complete && IMG.hwGpu && IMG.hwGpu.complete && IMG.hwPsu && IMG.hwPsu.complete")
            await pg.evaluate("() => { for (const id of ['startOverlay','introOverlay']) { const el = document.getElementById(id); if (el) el.style.display = 'none'; } }")

            # ========================================================
            # PART 1: Loose RAM
            # ========================================================
            ram_res = await pg.evaluate("""() => {
              _seedRng(4141); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              hwRams = [{ x: 2000, state: 'broken', anim: 0, popped: null }];
              hwPsus = []; hwGpus = [];
              const gy = world.groundY;
              groundSegments = [{ x: 0, width: 6000 }];
              hills = []; tunnels = []; zipLines = []; fans = []; extraExclusionZones = [];
              patrollers = []; brutes = []; flyers = []; worms = []; spywares = []; corrupts = []; platforms = [];

              // 1a. Running and sliding across loose RAM does NOT seat it or slow player
              player.x = 1850; player.y = gy - player.height; player.onGround = true; player.velX = 10; player.velY = 0;
              keys.right = true; keys.left = false; keys.jump = false;
              const vBefore = player.velX;
              for (let f = 0; f < 36; f++) update();
              const afterRun = { x: Math.round(player.x), state: hwRams[0].state, rate: ramRate, vx: player.velX, popup: scorePopups.map(p => p.text) };

              // Passing past x + 148 marks missed (rate 1.5) and pops once
              const missedPopupCount1 = scorePopups.filter(p => p.text === 'RAM LOOSE - SHORTER POWER-UPS').length;
              // Tick 600-frame powerup under missed rate (1.5) -> should take 400 frames
              magnetTimer = 600; ramAcc.magnet = 0;
              let missedFrames = 0;
              while (magnetTimer > 0 && missedFrames < 1000) { magnetTimer = tickPowerupTimer(magnetTimer, 'magnet'); missedFrames++; }

              // 1b. Going back and jumping onto missed stick seats it (replaces penalty with 2/3 bonus)
              keys.right = false;
              player.x = 2050; player.y = gy - 90 - player.height; player.onGround = false; player.velX = 0; player.velY = 5;
              for (let f = 0; f < 30; f++) { update(); if (hwRams[0].state === 'fixed') break; }
              const afterSeat = { state: hwRams[0].state, rate: ramRate, seatedPopups: scorePopups.filter(p => p.text === 'RAM SEATED - LONGER POWER-UPS').length };

              // 1c. Tick 600-frame powerups under seated rate (2/3) -> should take 900 frames for all 4 timed powerups
              const durs = {};
              for (const k of ['magnet', 'ping', 'speed', 'ram']) {
                let t = 600, n = 0; ramAcc[k] = 0;
                while (t > 0 && n < 1200) { t = tickPowerupTimer(t, k); n++; }
                durs[k] = n;
              }

              // 1d. Overclock end sound fires when ramTimer hits 0 under fractional rate
              let ocCalls = 0;
              const origOc = SFX.overclockEnd;
              SFX.overclockEnd = () => { ocCalls++; };
              speedBoostTimer = 2; ramAcc.speed = 0;
              for (let f = 0; f < 6; f++) update();
              SFX.overclockEnd = origOc;

              // 1e. FIREWALL & CACHE unaffected; resetHardware resets ramRate to 1
              shieldActive = 1; cacheState = 'magnet';
              const fwCache = { shield: shieldActive, cache: cacheState };
              resetHardware();
              const afterReset = ramRate;

              return { vBefore, afterRun, missedPopupCount1, missedFrames, afterSeat, durs, ocCalls, fwCache, afterReset };
            }""")
            check(1, 'RAM: running over loose stick does not seat or block; passing triggers missed state (1.5x drain) & popup once',
                  ram_res['afterRun']['state'] == 'missed' and ram_res['afterRun']['rate'] == 1.5
                  and ram_res['afterRun']['vx'] >= 9 and ram_res['missedPopupCount1'] == 1
                  and ram_res['missedFrames'] == 400, ram_res['afterRun'])
            check(1, 'RAM: going back and jumping onto missed stick seats it, replaces penalty with 2/3 rate, popup once',
                  ram_res['afterSeat']['state'] == 'fixed' and abs(ram_res['afterSeat']['rate'] - 2/3) < 1e-9
                  and ram_res['afterSeat']['seatedPopups'] == 1, ram_res['afterSeat'])
            check(1, 'RAM: all 4 timed powerups (magnet/ping/speed/ram) last 1.5x (900f for 600f) when seated',
                  ram_res['durs'] == {'magnet': 900, 'ping': 900, 'speed': 900, 'ram': 900}, ram_res['durs'])
            check(1, 'RAM: SFX.overclockEnd still fires on expiry; FIREWALL/CACHE unchanged; reset restores rate=1',
                  ram_res['ocCalls'] == 1 and ram_res['fwCache'] == {'shield': 1, 'cache': 'magnet'} and ram_res['afterReset'] == 1,
                  {'ocCalls': ram_res['ocCalls'], 'fwCache': ram_res['fwCache'], 'afterReset': ram_res['afterReset']})

            # ========================================================
            # PART 2: Glitching GPU
            # ========================================================
            gpu_res = await pg.evaluate("""() => {
              _seedRng(4142); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              groundSegments = [{ x: 0, width: 6000 }];
              hills = []; tunnels = []; zipLines = []; fans = []; extraExclusionZones = [];
              patrollers = []; brutes = []; flyers = []; worms = []; spywares = []; corrupts = []; platforms = []; rings = [];
              hwRams = []; hwPsus = []; hwGpus = [];
              const g = addGpuObject(2000);
              const gy = world.groundY;

              // 2a. Phase cycle: 0..69 solid no warn, 70..89 solid+warn, 90..179 non-solid; 0 GPU bits before reset
              const phases = {};
              for (const ph of [0, 69, 70, 89, 90, 179, 180]) {
                g.phase = ph;
                phases[ph] = [gpuPlatSolid(g), gpuPlatWarning(g)];
              }
              const bitsBefore = rings.filter(r => r.gpuId === g.id).length;

              // 2b. Player falls through platform 1 during non-solid phase and lands safely on floor
              g.phase = 100;
              player.x = g.plat1.x + 100; player.y = g.plat1.top - player.height - 2; player.velX = 0; player.velY = 2; player.onGround = false;
              for (let f = 0; f < 45; f++) update();
              const fellSafe = { onGround: player.onGround, feet: Math.round(player.y + player.height), gy, dead: deathState.active };

              // 2c. nearestTarget prioritizes unfixed GPU when facing it & 0 <= dx <= 480; ignores facing away or dx > 480
              player.x = g.x - 300; player.y = gy - player.height; player.facing = 1; player.onGround = true;
              const tFace = nearestTarget();
              player.facing = -1;
              const tAway = nearestTarget();
              player.facing = 1; player.x = g.x - 540;
              const tFar = nearestTarget();

              // 2d. Shoot GPU target -> resets in 1 hit, spawns 30 bits (15 per plat, 28 apart, RING_FLOAT above top), both plats solid
              player.x = g.x - 240; player.y = gy - player.height; player.facing = 1; player.velX = 0;
              ringCount = 50; homingRings = [];
              fireHomingRing();
              for (let f = 0; f < 60; f++) { update(); if (g.state === 'fixed') break; }
              const gpuBits = rings.filter(r => r.gpuId === g.id);
              const p1Bits = gpuBits.filter(r => Math.abs((r.y + RING_SIZE / 2) - (g.plat1.top - RING_FLOAT)) < 1);
              const p2Bits = gpuBits.filter(r => Math.abs((r.y + RING_SIZE / 2) - (g.plat2.top - RING_FLOAT)) < 1);
              const spacingOk = p1Bits.length === 15 && p2Bits.length === 15 &&
                Math.abs((p1Bits[1].x - p1Bits[0].x) - 28) < 0.01 && Math.abs((p2Bits[1].x - p2Bits[0].x) - 28) < 0.01;
              g.phase = 120;
              const solidAfterFix = gpuPlatSolid(g);

              // 2e. Second bolt on fixed GPU target disappears without spawning more bits
              homingRings.push({ x: g.x - 5, y: gy - HW_GPU_TARGET_Y, vx: 10, vy: 0, life: 30, size: 12 });
              for (let f = 0; f < 5; f++) update();
              const bitsAfter2nd = rings.filter(r => r.gpuId === g.id).length;
              const boltsLeft = homingRings.length;

              return { phases, bitsBefore, fellSafe, tFaceGpu: !!(tFace && tFace.type === 'gpu' && tFace.ref === g), tAway, tFar, fixed: g.state === 'fixed', bitsCount: gpuBits.length, spacingOk, solidAfterFix, bitsAfter2nd, boltsLeft };
            }""")
            check(2, 'GPU: 90f solid (last 20f warn) / 90f non-solid cycle; 0 bits before reset; falls safely to floor',
                  gpu_res['phases'] == {'0':[True,False],'69':[True,False],'70':[True,True],'89':[True,True],'90':[False,False],'179':[False,False],'180':[True,False]}
                  and gpu_res['bitsBefore'] == 0 and gpu_res['fellSafe']['onGround'] and gpu_res['fellSafe']['feet'] == gpu_res['fellSafe']['gy'] and not gpu_res['fellSafe']['dead'],
                  {'phases': gpu_res['phases'], 'fell': gpu_res['fellSafe']})
            check(2, 'GPU: nearestTarget prioritizes unfixed GPU when facing it within 480; ignores facing away or >480',
                  gpu_res['tFaceGpu'] and gpu_res['tAway'] is None and gpu_res['tFar'] is None,
                  {'face': gpu_res['tFaceGpu'], 'away': gpu_res['tAway'], 'far': gpu_res['tFar']})
            check(2, 'GPU: 1 shot resets GPU, makes platforms permanently solid, spawns 30 bits (15/plat, 28 apart)',
                  gpu_res['fixed'] and gpu_res['bitsCount'] == 30 and gpu_res['spacingOk'] and gpu_res['solidAfterFix'],
                  {'fixed': gpu_res['fixed'], 'bits': gpu_res['bitsCount'], 'spacingOk': gpu_res['spacingOk'], 'solid': gpu_res['solidAfterFix']})
            check(2, 'GPU: second bolt hitting fixed target disappears without spawning extra bits',
                  gpu_res['bitsAfter2nd'] == 30 and gpu_res['boltsLeft'] == 0,
                  {'bitsAfter2nd': gpu_res['bitsAfter2nd'], 'boltsLeft': gpu_res['boltsLeft']})

            # ========================================================
            # PART 3: Surging PSU
            # ========================================================
            psu_res = await pg.evaluate("""() => {
              _seedRng(4143); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              groundSegments = [{ x: 0, width: 6000 }];
              hills = []; tunnels = []; zipLines = []; fans = []; extraExclusionZones = [];
              patrollers = []; brutes = []; flyers = []; worms = []; spywares = []; corrupts = []; platforms = []; rings = [];
              hwRams = []; hwGpus = [];
              const u = { x: 2000, state: 'broken', damaged: false, anim: 0, sparkT: 0 };
              hwPsus = [u];
              const gy = world.groundY;

              // 3a. Spark height constant is 28; airborne at gy - 32 is safe; touching sparks adds +10 once (even with FIREWALL/slide)
              const sparkH = HW_PSU_SPARK_H;
              corruption = 0; shieldActive = 1;
              player.x = u.x + 260; player.y = gy - 34 - player.height; player.onGround = false; player.velX = 0; player.velY = 0;
              updateHardware(gy - 34, true, 0);
              const corrAbove = corruption;

              // Touch sparks while sliding with FIREWALL -> still +10 once, no death, no bounce
              player.x = u.x + 260; player.y = gy - player.height; player.onGround = true; slide.active = true;
              updateHardware(gy, false, 0);
              const corr1 = corruption;
              const shieldAfter = shieldActive;
              const deadAfter = deathState.active;
              // Second touch on same PSU does NOT add another +10
              updateHardware(gy, false, 0);
              const corr2 = corruption;
              slide.active = false; shieldActive = 0;

              // 3b. Shots and slides do NOT switch breaker
              homingRings.push({ x: u.x + 20, y: gy - 25, vx: 10, vy: 0, life: 20, size: 12 });
              for (let f = 0; f < 4; f++) update();
              const afterShot = u.state;
              player.x = u.x - 10; player.y = gy - player.height; player.onGround = true; slide.active = true;
              updateHardware(gy, false, 0);
              const afterSlide = u.state;
              slide.active = false;

              // 3c. Existing punch box switches breaker for ALL 14 characters
              const charPunch = [];
              for (let mi = 0; mi < MAIDS.length; mi++) {
                selectedMaid = mi;
                u.state = 'broken'; u.anim = 0;
                player.x = u.x - player.width - 4; player.y = gy - player.height; player.facing = 1; player.onGround = true;
                attackState.active = true; attackState.timer = 10;
                update();
                charPunch.push(u.state === 'fixed');
              }
              attackState.active = false; selectedMaid = 0;

              // 3d. On fixed strip moving right -> top speed 15 (1.5 * RUN_SPEED); leaving strip or jumping clamps immediately
              u.state = 'fixed';
              player.x = u.x + HW_PSU_STRIP_OFF + 10; player.y = gy - player.height; player.onGround = true; player.velX = 10;
              keys.right = true; keys.left = false; keys.jump = false;
              let maxVx = 0;
              for (let f = 0; f < 16; f++) { update(); if (player.velX > maxVx) maxVx = player.velX; }
              // Jump off strip -> velX clamped immediately to <= RUN_SPEED
              const vxBeforeJump = player.velX;
              keys.jump = true; keys.jumpPressed = true;
              update();
              keys.jump = false; keys.jumpPressed = false;
              const vxAfterJump = player.velX;
              keys.right = false;

              return { sparkH, corrAbove, corr1, corr2, shieldAfter, deadAfter, afterShot, afterSlide, all14Count: charPunch.length, all14Ok: charPunch.every(Boolean), maxVx, vxBeforeJump, vxAfterJump };
            }""")
            check(3, 'PSU: spark height is 28; above 28 safe; touch adds +10 once even with slide+FIREWALL; no death',
                  psu_res['sparkH'] == 28 and psu_res['corrAbove'] == 0 and psu_res['corr1'] == 10 and psu_res['corr2'] == 10
                  and psu_res['shieldAfter'] == 1 and not psu_res['deadAfter'], psu_res)
            check(3, 'PSU: shots and slides do not switch breaker; punch switches breaker for all 14 characters',
                  psu_res['afterShot'] == 'broken' and psu_res['afterSlide'] == 'broken'
                  and psu_res['all14Count'] == 14 and psu_res['all14Ok'],
                  {'shot': psu_res['afterShot'], 'slide': psu_res['afterSlide'], 'chars': psu_res['all14Count'], 'ok': psu_res['all14Ok']})
            check(3, 'PSU: fixed strip boosts top speed to 15 (1.5x RUN_SPEED) and clamps immediately on jump-off',
                  psu_res['maxVx'] >= 14.9 and psu_res['vxBeforeJump'] > 12 and psu_res['vxAfterJump'] <= 10.01,
                  {'maxVx': psu_res['maxVx'], 'beforeJump': psu_res['vxBeforeJump'], 'afterJump': psu_res['vxAfterJump']})

            # ========================================================
            # PART 4: Save point snapshot & retry
            # ========================================================
            save_res = await pg.evaluate("""() => {
              _seedRng(4144); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              groundSegments = [{ x: 0, width: 8000 }];
              hills = []; tunnels = []; zipLines = []; fans = []; extraExclusionZones = [];
              patrollers = []; brutes = []; flyers = []; worms = []; spywares = []; corrupts = []; platforms = []; rings = [];
              hwRams = [{ x: 2000, state: 'broken', anim: 0, popped: null }];
              hwPsus = [{ x: 3000, state: 'broken', damaged: false, anim: 0, sparkT: 0 }];
              hwGpus = []; const g = addGpuObject(4200);
              const k0 = { x: 1500, target: 1500, active: false, spin: 0, snap: null, order: 0 };
              const k1 = { x: 6000, target: 6000, active: false, spin: 0, snap: null, order: 1 };
              checkpoints = [k0, k1]; ckptLast = -1;

              // Save at k0 before fixing anything
              k0.active = true; k0.snap = ckptSnapshot(k0); ckptLast = 0;
              // Fix all 3
              hwRams[0].state = 'fixed'; syncRamRate();
              hwPsus[0].state = 'fixed'; hwPsus[0].damaged = true;
              resetGpu(g);
              // Retry from k0 -> all 3 return to broken, GPU bits removed, ramRate=1
              saveRetry();
              const afterK0 = {
                ram: hwRams[0].state, rate: ramRate,
                psu: hwPsus[0].state, psuDmg: hwPsus[0].damaged,
                gpu: hwGpus[0].state, gpuBits: rings.filter(r => r.gpuId === 0).length
              };

              // Now fix all 3, collect 10 GPU bits, save at k1, collect 5 more, retry from k1
              hwRams[0].state = 'fixed'; syncRamRate();
              hwPsus[0].state = 'fixed'; hwPsus[0].damaged = true;
              resetGpu(hwGpus[0]);
              const gb = rings.filter(r => r.gpuId === 0);
              for (let i = 0; i < 10; i++) gb[i].collected = true;
              ringCount = 50;
              k1.active = true; k1.snap = ckptSnapshot(k1); ckptLast = 1;
              for (let i = 10; i < 15; i++) gb[i].collected = true;
              ringCount = 55;
              saveRetry();
              const gbAfter = rings.filter(r => r.gpuId === 0);
              const afterK1 = {
                ram: hwRams[0].state, rate: ramRate,
                psu: hwPsus[0].state, psuDmg: hwPsus[0].damaged,
                gpu: hwGpus[0].state,
                totalGpuBits: gbAfter.length,
                collectedCount: gbAfter.filter(r => r.collected).length,
                uncollectedCount: gbAfter.filter(r => !r.collected).length,
                spendable: ringCount
              };
              return { afterK0, afterK1 };
            }""")
            check(4, 'Save/retry before fix restores all 3 broken, hides GPU bits, resets ramRate=1',
                  save_res['afterK0'] == {'ram':'broken','rate':1,'psu':'broken','psuDmg':False,'gpu':'broken','gpuBits':0},
                  save_res['afterK0'])
            check(4, 'Save/retry after fix keeps all 3 fixed, preserves GPU bit collected flags (no double-pay) and resets spendable bits to 0',
                  save_res['afterK1']['ram'] == 'fixed' and abs(save_res['afterK1']['rate'] - 2/3) < 1e-9
                  and save_res['afterK1']['psu'] == 'fixed' and save_res['afterK1']['psuDmg']
                  and save_res['afterK1']['gpu'] == 'fixed'
                  and save_res['afterK1']['totalGpuBits'] == 30
                  and save_res['afterK1']['collectedCount'] == 10
                  and save_res['afterK1']['uncollectedCount'] == 20
                  and save_res['afterK1']['spendable'] == 0,
                  save_res['afterK1'])

            # ========================================================
            # PART 5: Placement (100 folders + Endless)
            # ========================================================
            place_res = await pg.evaluate("""() => {
              const c = { ram: 0, psu: 0, gpu: 0, bad: 0 };
              for (let seed = 1; seed <= 20; seed++) {
                for (let fi = 0; fi < 5; fi++) {
                  _seedRng(seed * 100 + fi + 1);
                  gameMode = 'folders'; folderIdx = fi; tutorialActive = false;
                  resetWorld(0); generateWorld();
                  c.ram += hwRams.length; c.psu += hwPsus.length; c.gpu += hwGpus.length;
                  for (const r of hwRams) if (r.x < 600 || r.x + HW_RAM_W > arenaX - 600) c.bad++;
                  for (const u of hwPsus) if (u.x < 600 || u.x + HW_PSU_STRIP_OFF + HW_PSU_STRIP_W > arenaX - 600) c.bad++;
                  for (const g of hwGpus) if (g.x < 600 || g.x + HW_GPU_P2_OFF + HW_GPU_PLAT_W > arenaX - 600) c.bad++;
                }
              }
              _seedRng(1101); gameMode = 'endless'; tutorialActive = false;
              resetWorld(0);
              for (let x = 0; x < 40000; x += 1000) { camera.x = x; generateWorld(); }
              const endless = { ram: hwRams.length, psu: hwPsus.length, gpu: hwGpus.length };
              return { c, endless };
            }""")
            check(5, 'Placement: 100 folders RAM/PSU >= 80/100, GPU >= 50/100, 0 bounds errors, Endless has 0/0/0',
                  place_res['c']['ram'] >= 80 and place_res['c']['psu'] >= 80 and place_res['c']['gpu'] >= 50
                  and place_res['c']['bad'] == 0 and place_res['endless'] == {'ram': 0, 'psu': 0, 'gpu': 0},
                  place_res)

            # ========================================================
            # PART 6: Real Art Anchors & Offsets + Spec Screenshots
            # ========================================================
            art_res = await pg.evaluate("""() => {
              const dims = {
                ram: [IMG.hwRam.naturalWidth, IMG.hwRam.naturalHeight],
                gpu: [IMG.hwGpu.naturalWidth, IMG.hwGpu.naturalHeight],
                psu: [IMG.hwPsu.naturalWidth, IMG.hwPsu.naturalHeight],
              };
              const consts = {
                ramAnchor: [HW_RAM_AX, HW_RAM_AY],
                gpuTarget: [HW_GPU_TGT_CX, HW_GPU_TGT_CY, HW_GPU_TARGET_Y],
                gpuCard: [HW_GPU_CARD_AX, HW_GPU_CARD_AY, HW_GPU_CARD_FLOOR_OFF],
                gpuTile: [HW_GPU_TILE_X, HW_GPU_TILE_Y, HW_GPU_TILE_W, HW_GPU_TILE_H, HW_GPU_TILE_TOP_Y],
                psuBreaker: [HW_PSU_BRK_AX, HW_PSU_BRK_AY],
                psuBox: [HW_PSU_BOX_AX, HW_PSU_BOX_AY, HW_PSU_BOX_FLOOR_OFF],
                psuStrip: [HW_PSU_TILE_X, HW_PSU_TILE_Y, HW_PSU_TILE_W, HW_PSU_TILE_H, HW_PSU_TILE_FLOOR_Y, HW_PSU_SPARK_H],
              };
              return { dims, consts };
            }""")
            check(6, 'Real art sprite sheets loaded with exact dimensions and spec anchors/offsets',
                  art_res['dims'] == {'ram': [1056, 80], 'gpu': [2400, 96], 'psu': [1768, 88]}
                  and art_res['consts']['ramAnchor'] == [16, 46]
                  and art_res['consts']['gpuTarget'] == [120, 48, 110]
                  and art_res['consts']['gpuCard'] == [10, 3, 14]
                  and art_res['consts']['gpuTile'] == [8, 8, 48, 20, 12]
                  and art_res['consts']['psuBreaker'] == [46, 88]
                  and art_res['consts']['psuBox'] == [3, 4, 22]
                  and art_res['consts']['psuStrip'] == [38, 30, 60, 44, 60, 28],
                  art_res)

            # Take all spec screenshots at game size (960x540) with real art
            async def snap_scene(setup_js, filename):
                await pg.evaluate(setup_js)
                await pg.evaluate("() => { draw(); }")
                await pg.screenshot(path=str(SHOTS / filename))

            # Clean stage helper
            base_setup = """
              _seedRng(4149); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              groundSegments = [{ x: 0, width: 8000 }];
              patrollers = []; brutes = []; flyers = []; worms = []; spywares = []; corrupts = []; platforms = []; rings = []; chips = []; hills = []; tunnels = []; zipLines = []; fans = []; cfiles = []; fclusters = [];
              hwRams = []; hwPsus = []; hwGpus = [];
              const gy = world.groundY; corruption = 0;
            """
            # RAM broken & fixed
            await snap_scene(base_setup + "hwRams=[{x:2200,state:'broken',anim:0,popped:null}]; player.x=2020; player.y=gy-player.height; player.onGround=true; camera.x=1850; camLift=0;", 'ram_broken.png')
            await snap_scene(base_setup + "hwRams=[{x:2200,state:'fixed',anim:0,popped:'fixed'}]; player.x=2240; player.y=gy-player.height; player.onGround=true; camera.x=1850; camLift=0;", 'ram_fixed.png')
            # GPU broken & fixed
            await snap_scene(base_setup + "const g=addGpuObject(2000); g.phase=75; player.x=1860; player.y=gy-player.height; player.onGround=true; camera.x=1800; camLift=0;", 'gpu_broken.png')
            await snap_scene(base_setup + "const g=addGpuObject(2000); resetGpu(g); player.x=2320; player.y=g.plat1.top-player.height; player.onGround=true; camera.x=1900; camLift=0;", 'gpu_fixed.png')
            # PSU broken & fixed
            await snap_scene(base_setup + "hwPsus=[{x:2000,state:'broken',damaged:false,anim:0,sparkT:0}]; player.x=1880; player.y=gy-player.height; player.onGround=true; camera.x=1820; camLift=0;", 'psu_broken.png')
            await snap_scene(base_setup + "hwPsus=[{x:2000,state:'fixed',damaged:false,anim:0,sparkT:0}]; player.x=2280; player.y=gy-player.height; player.onGround=true; camera.x=1820; camLift=0;", 'psu_fixed.png')
            # All 3 at full corruption (100)
            await snap_scene(base_setup + "corruption=100; hwRams=[{x:2200,state:'broken',anim:0,popped:null}]; player.x=2020; player.y=gy-player.height; player.onGround=true; camera.x=1850; camLift=0;", 'full_corr_ram.png')
            await snap_scene(base_setup + "corruption=100; hwPsus=[{x:2000,state:'broken',damaged:false,anim:0,sparkT:0}]; player.x=1880; player.y=gy-player.height; player.onGround=true; camera.x=1820; camLift=0;", 'full_corr_psu.png')
            await snap_scene(base_setup + "corruption=100; const g=addGpuObject(2000); g.phase=20; player.x=1860; player.y=gy-player.height; player.onGround=true; camera.x=1800; camLift=0;", 'full_corr_gpu.png')

            # Tutorial stations 12, 13, 14 with prompts (Hera for station 14 to show 12 bits)
            await pg.evaluate("() => { selectedMaid = 5; startTutorial('title'); fadeState.active = false; fadeState.alpha = 0; }")
            tut_shots = [
                (12, 22200, 22050, 'tut_12_ram.png'),
                (13, 24150, 23980, 'tut_13_psu.png'),
                (14, 25750, 25620, 'tut_14_gpu.png'),
            ]
            tut_prompts = {}
            for sid, px, camx, fn in tut_shots:
                pt = await pg.evaluate(f"() => {{ player.x = {px}; player.y = world.groundY - player.height; player.onGround = true; camera.x = {camx}; camLift = 0; updateTutorial(); draw(); return tutorialSt.activePrompt?.text || null; }}")
                tut_prompts[sid] = pt
                await pg.screenshot(path=str(SHOTS / fn))

            check(6, 'Tutorial stations 12-14 prompts match spec (Hera shows 12 bits at station 14) and all 12 screenshots saved',
                  tut_prompts[12] == 'LOOSE RAM: jump onto it to make power-ups last longer'
                  and tut_prompts[13] == 'PSU: press Z to punch the breaker and turn the sparks into a speed boost'
                  and tut_prompts[14] == 'GPU: press C to shoot the reset target for 30 bits. Costs 12 bits'
                  and all((SHOTS / f).exists() and (SHOTS / f).stat().st_size > 5000 for f in [
                      'ram_broken.png','ram_fixed.png','gpu_broken.png','gpu_fixed.png','psu_broken.png','psu_fixed.png',
                      'full_corr_ram.png','full_corr_psu.png','full_corr_gpu.png','tut_12_ram.png','tut_13_psu.png','tut_14_gpu.png'
                  ]), tut_prompts)

            check(0, 'No page errors', len(page_errors) == 0, {'errs': page_errors})
            await browser.close()
    finally:
        srv.terminate()
        srv.wait()

    passed = sum(1 for r in results if r[2])
    print(f'SUMMARY {passed}/{len(results)} passed', flush=True)
    sys.exit(0 if passed == len(results) else 1)

if __name__ == '__main__':
    asyncio.run(main())
