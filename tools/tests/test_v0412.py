#!/usr/bin/env python3
"""Targeted test suite for MAIDRUN v0.4.12 (Parts 1-4).
Fixed seeds, real Playwright key presses, independent placement/clearance checks,
and screenshot capture into /workspace/sonic/v0412-checks/shots/.
"""
import asyncio, json, os, subprocess, sys, time
from pathlib import Path
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8971
ROOT = Path(__file__).resolve().parents[2]
GAME_DIR = ROOT / 'game'
URL = f'http://127.0.0.1:{PORT}/'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
SHOTS = Path('/workspace/sonic/v0412-checks/shots')
SHOTS.mkdir(parents=True, exist_ok=True)

results = []
def check(group, name, ok, info=None):
    results.append((group, name, bool(ok), info))
    tag = 'PASS' if ok else 'FAIL'
    s = f' | {str(info)[:240]}' if info is not None else ''
    print(f'[P{group}] {tag} {name}{s}', flush=True)

async def main():
    srv = subprocess.Popen(
        [sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '-d', str(GAME_DIR)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    page_errors = []
    try:
        await asyncio.sleep(0.5)
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])

            # ==================================================================
            # PART 1: X confirms in menus & all 4 text dialogs (real key presses)
            # ==================================================================
            ctx1 = await browser.new_context(viewport={'width': 960, 'height': 540})
            await ctx1.add_init_script(
                "localStorage.setItem('maidrunIntroSeen','1');"
                "localStorage.setItem('maidrunTutorialDone','1');"
                "localStorage.removeItem('maidrunStartAsked');"
                "localStorage.removeItem('maidrunPlayerName');"
            )
            pg1 = await ctx1.new_page()
            pg1.on('pageerror', lambda e: page_errors.append(f'P1: {e}'))
            await pg1.goto(URL)
            await pg1.wait_for_timeout(600)

            # 1.1 First-start name dialog: X on focused NEXT confirms step 1 once; holding X does not confirm step 2; fresh X confirms share step
            s1_open = await pg1.evaluate("() => ({ open: startScreenOpen, step: startScreenStep, val: document.getElementById('startNameInput').value, focus: document.activeElement && document.activeElement.id, hint: document.querySelector('#startStep1 .dlgHint').textContent })")
            await pg1.keyboard.down('x')
            await pg1.wait_for_timeout(200)
            s1_held = await pg1.evaluate("() => ({ open: startScreenOpen, step: startScreenStep })")
            await pg1.keyboard.up('x')
            await pg1.wait_for_timeout(80)
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(80)
            s1_done = await pg1.evaluate("() => ({ open: startScreenOpen, name: getPlayerName() })")
            check(1, 'First-start name & share step: X confirms once, hold does not double-confirm, hint lists X',
                  s1_open['open'] and s1_open['step'] == 1 and s1_open['val'] == 'Maid'
                  and s1_open['focus'] == 'startNextBtn' and 'SPACE / ENTER / X' in s1_open['hint']
                  and s1_held['open'] and s1_held['step'] == 2
                  and not s1_done['open'] and s1_done['name'] == 'Maid',
                  {'open': s1_open, 'held': s1_held, 'done': s1_done})

            # 1.2 Up arrow enters text box and lets X type "x" (e.g. "Xena") in Change player name, then Down+X saves
            await pg1.evaluate("() => { gameState = 'title'; openNameEdit(); }")
            await pg1.wait_for_timeout(60)
            await pg1.keyboard.press('ArrowUp')
            await pg1.wait_for_timeout(40)
            await pg1.keyboard.type('Xena')
            await pg1.keyboard.press('ArrowDown')
            await pg1.wait_for_timeout(40)
            ne_before = await pg1.evaluate("() => ({ val: document.getElementById('nameEditInput').value, focus: document.activeElement && document.activeElement.id })")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            ne_after = await pg1.evaluate("() => ({ open: nameEditOpen, name: getPlayerName() })")
            check(1, 'Change player name: Up focuses box so X types Xena; Down+X confirms Save',
                  ne_before == {'val': 'Xena', 'focus': 'nameEditSave'} and ne_after == {'open': False, 'name': 'Xena'},
                  {'before': ne_before, 'after': ne_after})

            # 1.3 Score server settings: X on focused Save confirms; local-only focuses Save and X confirms
            await pg1.evaluate("() => openServerSettings()")
            await pg1.wait_for_timeout(60)
            await pg1.click('#serverLocal')
            await pg1.wait_for_timeout(40)
            srv_focus = await pg1.evaluate("() => document.activeElement && document.activeElement.id")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            srv_after = await pg1.evaluate("() => ({ open: serverOpen })")
            check(1, 'Score server settings: X on Save confirms',
                  srv_focus == 'serverSave' and not srv_after['open'],
                  {'focus': srv_focus, 'after': srv_after})

            # 1.4 Score card entry: Up lets X type in box, Down+X submits
            await pg1.evaluate("""() => {
              document.getElementById('scoreOverlay').style.display = 'block';
              document.getElementById('scoreEntrySection').style.display = 'block';
              document.getElementById('leaderboardSection').style.display = 'none';
              document.getElementById('nameInput').value = 'Maid';
              document.getElementById('submitBtn').focus();
            }""")
            await pg1.wait_for_timeout(60)
            await pg1.keyboard.press('ArrowUp')
            await pg1.keyboard.type('Xav')
            await pg1.keyboard.press('ArrowDown')
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            sc_after = await pg1.evaluate("() => ({ hidden: document.getElementById('scoreEntrySection').style.display === 'none', name: getPlayerName() })")
            await pg1.evaluate("() => { document.getElementById('scoreOverlay').style.display = 'none'; closeGameOverChoices(); }")
            check(1, 'Score card entry: Up lets X type Xav; Down+X submits',
                  sc_after == {'hidden': True, 'name': 'Xav'}, sc_after)

            # 1.5 Title (row 0, row 1 HIGH SCORES + Back, PLAY INTRO, TUTORIAL), Maid select, Pause, Folder overlay, Game over with real X
            await pg1.evaluate("() => { gameState = 'title'; titleFocus = 0; titleMode = 'folders'; }")
            await pg1.wait_for_timeout(80)
            # Screenshot: title with TUTORIAL button and new hint
            await pg1.screenshot(path=str(SHOTS / 'title_tutorial.png'))

            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            st_title0 = await pg1.evaluate("() => gameState")

            # Title row 1: HIGH SCORES open & close with X
            await pg1.evaluate("() => { gameState = 'title'; titleFocus = 1; }")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            hs_open = await pg1.evaluate("() => document.getElementById('scoreOverlay').style.display === 'block'")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            hs_closed = await pg1.evaluate("() => document.getElementById('scoreOverlay').style.display === 'none' && gameState === 'title'")

            # Title row 1: PLAY INTRO with X -> intro exits with X
            await pg1.evaluate("() => { gameState = 'title'; titleFocus = 2; }")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(150)
            in_intro = await pg1.evaluate("() => gameState === 'intro'")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(150)
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            out_intro = await pg1.evaluate("() => gameState === 'title'")

            # Maid select: hold X into gameplay -> does NOT jump; release -> fresh X jumps
            await pg1.evaluate("() => { window.requestAnimationFrame = () => 0; gameState = 'select'; selectedMaid = 0; }")
            await pg1.keyboard.down('x')
            await pg1.wait_for_timeout(120)
            await pg1.evaluate("() => { fadeState.active = false; fadeState.alpha = 0; for (let k = 0; k < 4; k++) update(); }")
            held_play = await pg1.evaluate("() => ({ state: gameState, onGround: player.onGround, jump: keys.jump, jp: keys.jumpPressed, velY: player.velY })")
            await pg1.keyboard.up('x')
            await pg1.wait_for_timeout(40)
            await pg1.keyboard.down('x')
            await pg1.wait_for_timeout(40)
            await pg1.evaluate("() => { update(); update(); }")
            fresh_play = await pg1.evaluate("() => ({ onGround: player.onGround, velY: player.velY })")
            await pg1.keyboard.up('x')

            # Pause menu with X
            await pg1.evaluate("() => { gameState = 'playing'; openPauseMenu(); }")
            await pg1.wait_for_timeout(40)
            pm_open = await pg1.evaluate("() => pauseMenuOpen")
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(40)
            pm_closed = await pg1.evaluate("() => !pauseMenuOpen && !gamePaused")

            # Folder overlay with X
            await pg1.evaluate("() => { gameMode = 'folders'; folderIdx = 0; runVictory = false; folderOverlayOpen = true; gamePaused = true; showFolderOverlay(false); }")
            await pg1.wait_for_timeout(40)
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            fo_after = await pg1.evaluate("() => ({ open: folderOverlayOpen, fi: folderIdx })")

            # Game-over choices with X
            await pg1.evaluate("() => { document.getElementById('scoreEntrySection').style.display='none'; document.getElementById('leaderboardSection').style.display='block'; document.getElementById('scoreOverlay').style.display='block'; runVictory=false; ckptLast=-1; folderEntry=null; openGameOverChoices(); setGoChoice(0); }")
            await pg1.wait_for_timeout(40)
            await pg1.keyboard.press('x')
            await pg1.wait_for_timeout(60)
            go_after = await pg1.evaluate("() => ({ open: gameOverChoicesOpen, state: gameState })")

            check(1, 'All menus confirm once with X (title, high scores, intro, maid select, pause, folder overlay, game over) & hold-X does not jump',
                  st_title0 == 'select' and hs_open and hs_closed and in_intro and out_intro
                  and held_play['state'] == 'playing' and held_play['onGround'] and not held_play['jump'] and not held_play['jp']
                  and (not fresh_play['onGround'] and fresh_play['velY'] < 0)
                  and pm_open and pm_closed
                  and (not fo_after['open'] and fo_after['fi'] == 1)
                  and (not go_after['open'] and go_after['state'] == 'playing'),
                  {'t0': st_title0, 'hs': (hs_open, hs_closed), 'intro': (in_intro, out_intro),
                   'held': held_play, 'fresh': fresh_play, 'pm': (pm_open, pm_closed), 'fo': fo_after, 'go': go_after})
            await ctx1.close()

            # ==================================================================
            # PART 2 & PART 4 BULK + RUNTIME TESTS (100 folders, seeds 1-20)
            # ==================================================================
            ctx2 = await browser.new_context(viewport={'width': 960, 'height': 540})
            await ctx2.add_init_script("localStorage.setItem('maidrunIntroSeen','1'); localStorage.setItem('maidrunStartAsked','1'); localStorage.setItem('maidrunTutorialDone','1');")
            pg2 = await ctx2.new_page()
            pg2.on('pageerror', lambda e: page_errors.append(f'P2/4: {e}'))
            await pg2.goto(URL)
            await pg2.wait_for_timeout(600)
            await pg2.evaluate("""() => {
              window.requestAnimationFrame = () => 0;
              window._seedRng = (seed) => {
                let S = seed | 0;
                Math.random = () => {
                  S = (S + 0x6D2B79F5) | 0;
                  let t = Math.imul(S ^ (S >>> 15), 1 | S);
                  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
                  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
                };
              };
            }""")

            # 100-folder independent audit for Part 2 (zip lines, approach clearance, hill & chip counts) & Part 4 (chip 360 run-up)
            bulk = await pg2.evaluate("""() => {
              const PATCH_EXP = [8, 14, 20, 26, 32];
              const HILL_EXP = [8, 8, 10, 10, 12];
              const CHIP_EXP = [2, 2, 3, 3, 3];
              let zipCountBad = 0, zipStepPlats = 0, zipApproachCorrupt = 0, zipApproachVirus = 0, patchShort = 0;
              let totalHills = 0, minHills = 999, hillShortfalls = [];
              let totalChips = 0, chipShortfalls = [], chipRelaxed = [], chipBadRunUp = 0;
              for (let fi = 0; fi < 5; fi++) {
                for (let s = 1; s <= 20; s++) {
                  _seedRng(fi * 1000 + s);
                  gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
                  resetWorld(0); setupFolder(fi, null);
                  if (zipLines.length !== 2) zipCountBad++;
                  zipStepPlats += platforms.filter(p => p.zip).length;
                  if (corrupts.length !== PATCH_EXP[fi]) patchShort++;
                  // Independent approach check: [z.x0 - 240, z.x0 + 100]
                  for (const z of zipLines) {
                    const a = z.x0 - 240, b = z.x0 + 100;
                    for (const c of corrupts) {
                      if (c.x < b && c.x + c.w > a) zipApproachCorrupt++;
                    }
                    for (const [k, arr] of [['pat', patrollers], ['bru', brutes], ['worm', worms], ['spy', spywares]]) {
                      for (const e of arr) {
                        if (e.plat) continue;
                        const ea = Math.min(e.x, e.minX);
                        const eb = (k === 'pat' || k === 'bru') ? Math.max(e.x + e.width, e.maxX) : Math.max(e.x + e.width, e.maxX + e.width);
                        if (ea < b && eb > a) zipApproachVirus++;
                      }
                    }
                  }
                  totalHills += hills.length;
                  if (hills.length < minHills) minHills = hills.length;
                  if (hills.length < HILL_EXP[fi]) hillShortfalls.push({ fi, s, got: hills.length, exp: HILL_EXP[fi] });
                  totalChips += chips.length;
                  if (chips.length < CHIP_EXP[fi]) chipShortfalls.push({ fi, s, got: chips.length, exp: CHIP_EXP[fi] });
                  for (const ch of chips) {
                    const ru = ch.runUp == null ? 360 : ch.runUp;
                    if (ru < 360) chipRelaxed.push({ fi, s, sx: ch.sx, runUp: ru });
                    if (ru > 0) {
                      const ra = ch.sx - ru, rb = ch.sx;
                      const hitHill = hills.some(h => h.x < rb && h.x3 > ra);
                      const hitTun = tunnels.some(t => t.x < rb && t.x + t.w > ra);
                      const hitCorr = corrupts.some(c => c.x < rb && c.x + c.w > ra);
                      if (hitHill || hitTun || hitCorr) chipBadRunUp++;
                    }
                  }
                }
              }
              return {
                zipCountBad, zipStepPlats, zipApproachCorrupt, zipApproachVirus, patchShort,
                avgHills: +(totalHills / 100).toFixed(2), minHills, hillShortfalls,
                totalChips, chipShortfalls, relaxedCount: chipRelaxed.length, chipRelaxed: chipRelaxed.slice(0, 10), chipBadRunUp
              };
            }""")
            print('BULK_100:', json.dumps(bulk), flush=True)
            check(2, '100 folders: 2 zips/folder, 4 zip step/launch platforms per folder, 0 corrupts or ground viruses in [x0-240, x0+100], exact corrupted floor counts',
                  bulk['zipCountBad'] == 0 and bulk['zipStepPlats'] == 400
                  and bulk['zipApproachCorrupt'] == 0 and bulk['zipApproachVirus'] == 0
                  and bulk['patchShort'] == 0,
                  bulk)
            check(4, '100 folders: every chip satisfies its 360 run-up (or is recorded relaxed) with 0 violations',
                  bulk['chipBadRunUp'] == 0,
                  {'totalChips': bulk['totalChips'], 'shortfalls': len(bulk['chipShortfalls']), 'relaxed': bulk['relaxedCount'], 'badRunUp': bulk['chipBadRunUp']})

            # Part 2 runtime: 10 folders auto-grab, 12-frame lift, ride, release; run left / stand still / jump over / slide through / drop-down cool / jump off / bounce ending in window
            zip_rt = await pg2.evaluate("""() => {
              let autoGrabOk = 0, autoGrabTotal = 0, liftFramesOk = true;
              for (let s = 1; s <= 10; s++) {
                _seedRng(s * 37);
                gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
                resetWorld(0); setupFolder(s % 5, null); fadeState.active = false; fadeState.alpha = 0;
                for (let zi = 0; zi < zipLines.length; zi++) {
                  autoGrabTotal++;
                  const z = zipLines[zi];
                  releaseAllKeys();
                  zip.active = false; zip.idx = -1; zip.cool = 0; zip.lift = null;
                  player.x = z.x0 - 40 - player.width / 2; player.y = platTop(2) - STAND_H; player.height = STAND_H;
                  player.velX = RUN_SPEED; player.velY = 0; player.onGround = true; player.facing = 1;
                  keys.right = true;
                  let sawLift = false, liftFrames = 0, sawRide = false, released = false;
                  for (let f = 0; f < 260; f++) {
                    update();
                    if (zip.lift) { sawLift = true; liftFrames++; }
                    if (zip.active && zip.idx === zi) sawRide = true;
                    if (sawRide && !zip.active) { released = true; break; }
                  }
                  if (sawLift && sawRide && released) autoGrabOk++;
                  if (liftFrames !== 12) liftFramesOk = false;
                }
              }

              // Edge cases on folder 0 seed 1
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0;
              const z = zipLines[0];

              // Run left into start -> no grab
              releaseAllKeys(); zip.active = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 + 70; player.y = world.groundY - STAND_H; player.height = STAND_H; player.velX = -RUN_SPEED; player.onGround = true; keys.left = true;
              let leftGrab = false;
              for (let f = 0; f < 30; f++) { update(); if (zip.lift || zip.active) leftGrab = true; }

              // Stand still in window -> no grab
              releaseAllKeys(); zip.active = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 + 10 - player.width / 2; player.y = world.groundY - STAND_H; player.velX = 0; player.onGround = true;
              let stillGrab = false;
              for (let f = 0; f < 20; f++) { update(); if (zip.lift || zip.active) stillGrab = true; }

              // Jump from 300 before x0 -> passes over without grabbing
              releaseAllKeys(); zip.active = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 - 300 - player.width / 2; player.y = world.groundY - STAND_H; player.velX = RUN_SPEED; player.onGround = true;
              keys.right = true; keys.jump = true; keys.jumpPressed = true;
              let jumpGrab = false;
              for (let f = 0; f < 75; f++) { update(); if (zip.lift || zip.active) jumpGrab = true; }

              // Slide through window -> no grab
              releaseAllKeys(); zip.active = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 - 100; player.y = world.groundY - STAND_H; player.height = STAND_H; player.velX = RUN_SPEED; player.onGround = true; player.facing = 1;
              keys.right = true; keys.buyPressed = true;
              let slideGrab = false;
              for (let f = 0; f < 35; f++) { update(); if (zip.lift || zip.active) slideGrab = true; }

              // Drop with Down mid-ride -> no instant re-grab during 30f cooldown; jump off mid-ride works
              releaseAllKeys(); zip.active = true; zip.idx = 0; zip.justGrabbed = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 + 120; player.y = zipCableY(z, z.x0 + 120) + 90 - STAND_H; player.height = STAND_H;
              keys.right = true; keys.buyPressed = true;
              update();
              const droppedCool = zip.cool;
              let regrabDuringCool = false;
              for (let f = 0; f < 25; f++) { update(); if (zip.lift || zip.active) regrabDuringCool = true; }

              releaseAllKeys(); zip.active = true; zip.idx = 0; zip.justGrabbed = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 + 120; player.y = zipCableY(z, z.x0 + 120) + 90 - STAND_H;
              keys.jump = true; keys.jumpPressed = true;
              update();
              const jumpedOff = !zip.active && player.velY < 0;

              // Forced bounce ending inside [x0-10, x0+60] -> no grab airborne, grabs once after landing
              releaseAllKeys(); zip.active = false; zip.cool = 0; zip.lift = null;
              player.x = z.x0 - 80; player.y = world.groundY - STAND_H; player.height = STAND_H; player.velX = 8; player.onGround = true;
              startCorruptBounce({ x: z.x0 - 70, w: 60 });
              let bounceAirGrab = false, bounceLandGrab = false;
              keys.right = true;
              for (let f = 0; f < 40; f++) {
                const wasBounce = bounce.active;
                update();
                if (wasBounce && (zip.lift || zip.active)) bounceAirGrab = true;
                if (!wasBounce && (zip.lift || zip.active)) { bounceLandGrab = true; break; }
              }

              return { autoGrabOk, autoGrabTotal, liftFramesOk, leftGrab, stillGrab, jumpGrab, slideGrab, droppedCool, regrabDuringCool, jumpedOff, bounceAirGrab, bounceLandGrab };
            }""")
            check(2, 'Zip runtime: 10 folders platform auto-grab & 12f lift, left/still/jump/slide skip, Down drop cool, jump off, floor bounce does not grab',
                  zip_rt['autoGrabOk'] == zip_rt['autoGrabTotal'] and zip_rt['autoGrabTotal'] == 20 and zip_rt['liftFramesOk']
                  and not zip_rt['leftGrab'] and not zip_rt['stillGrab'] and not zip_rt['jumpGrab'] and not zip_rt['slideGrab']
                  and zip_rt['droppedCool'] == 30 and not zip_rt['regrabDuringCool'] and zip_rt['jumpedOff']
                  and not zip_rt['bounceAirGrab'] and not zip_rt['bounceLandGrab'],
                  zip_rt)

            # Screenshots for Part 2: zip_auto_grab.png and zip_auto_lift.png (folderCard = 0 so no intro card covers them)
            await pg2.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const z = zipLines[0];
              player.x = z.x0 - 150; player.y = world.groundY - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = 1;
              camera.x = Math.max(0, z.x0 - 280); camLift = 0;
              draw();
            }""")
            await pg2.screenshot(path=str(SHOTS / 'zip_auto_grab.png'))

            await pg2.evaluate("""() => {
              const z = zipLines[0];
              zip.lift = { idx: 0, t: 5, sx: z.x0, sy: world.groundY };
              updateZipLift();
              camera.x = Math.max(0, z.x0 - 260); camLift = 0;
              draw();
            }""")
            await pg2.screenshot(path=str(SHOTS / 'zip_auto_lift.png'))

            # Part 4 runtime: miss at 0 -> 40 locked, decay & kills cannot lower below 40, skip penalty unchanged, 2nd miss -> 80, 3rd -> 100 & drains, miss at 90 shows +10% (MAX), cool -> +40 bits +100 -10 (not below L), save-retry restores L, next folder resets to 0
            chip_rt = await pg2.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(2, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              // Ensure 3 chips for clean 40 / 80 / 100 test
              chips = [
                { sx: 3000, cx: 3220, state: 'hot', flipT: 0, runUp: 360 },
                { sx: 5000, cx: 5220, state: 'hot', flipT: 0, runUp: 360 },
                { sx: 7000, cx: 7220, state: 'hot', flipT: 0, runUp: 360 }
              ];
              corruption = 0; ringCount = 10; score = 0; scorePopups = [];
              const skipBefore = currentSkipPenalty(false);
              // Miss chip 0
              player.x = chips[0].cx + CHIP_W + 5;
              updateChips();
              const m1 = { corr: corruption, floor: lockedCorruptionFloor(), bits: ringCount, skip: currentSkipPenalty(false), pop: scorePopups[scorePopups.length - 1]?.text };
              // Decay & kill cannot lower below 40
              addCorruption(-15);
              for (let f = 0; f < 60; f++) { const fl = lockedCorruptionFloor(); if (corruption > fl) corruption = Math.max(fl, corruption - CORRUPT_DECAY_PER_S / 60); }
              const afterDecay = corruption;

              // Save snapshot at 1 missed chip (L=40)
              checkpoints = [{ x: 4000, active: true, spin: 0, glow: 0, snap: ckptSnapshot(), seq: 1 }];
              ckptLast = 0;

              // Miss chip 1 -> 80 locked
              player.x = chips[1].cx + CHIP_W + 5;
              updateChips();
              const m2 = { corr: corruption, floor: lockedCorruptionFloor() };

              // Miss chip 2 at 90 -> clamped +10% (MAX), L=100, bits drain at 100
              corruption = 90; scorePopups = [];
              player.x = chips[2].cx + CHIP_W + 5;
              updateChips();
              const m3 = { corr: corruption, floor: lockedCorruptionFloor(), pop: scorePopups[scorePopups.length - 1]?.text };

              // RETRY FROM SAVE restores chip states and L=40
              saveRetry();
              const afterRetry = { states: chips.map(c => c.state), floor: lockedCorruptionFloor(), corr: corruption };

              // Cool chip 1 while L=40 and corruption=45 -> +40 bits, +100 score, corruption clamped to 40 (not 35!)
              corruption = 45; ringCount = 10; score = 0; scorePopups = [];
              player.x = chips[1].sx - 30; player.y = world.groundY - SLIDE_H; player.height = SLIDE_H; player.onGround = true;
              slide.active = true; slide.t = 5;
              updateChips();
              const afterCool = { st: chips[1].state, bits: ringCount, score, corr: corruption, pop: scorePopups[scorePopups.length - 1]?.text };

              // Next folder resets L to 0
              setupFolder(3, null);
              const nextFolder = { floor: lockedCorruptionFloor(), corr: corruption };

              return { skipBefore, m1, afterDecay, m2, m3, afterRetry, afterCool, nextFolder };
            }""")
            check(4, 'Chip runtime: miss +40 locked (no bit loss, skip unchanged), decay/kills clamped, 80/100 + (MAX) popup, cool +40 bits/+100/-10 clamped, save-retry & next-folder reset',
                  chip_rt['m1']['corr'] == 40 and chip_rt['m1']['floor'] == 40 and chip_rt['m1']['bits'] == 10
                  and chip_rt['m1']['skip'] == chip_rt['skipBefore']
                  and chip_rt['m1']['pop'] == 'CHIP OVERHEATED +40% LOCKED'
                  and chip_rt['afterDecay'] == 40
                  and chip_rt['m2'] == {'corr': 80, 'floor': 80}
                  and chip_rt['m3'] == {'corr': 100, 'floor': 100, 'pop': 'CHIP OVERHEATED +10% (MAX)'}
                  and chip_rt['afterRetry']['states'] == ['missed', 'hot', 'hot'] and chip_rt['afterRetry']['floor'] == 40
                  and chip_rt['afterCool'] == {'st': 'cooled', 'bits': 50, 'score': 100, 'corr': 40, 'pop': 'CHIP COOLED +40 BITS'}
                  and chip_rt['nextFolder'] == {'floor': 0, 'corr': 0},
                  chip_rt)

            # Screenshots for Part 4: chip_switch_new.png and chip_missed_popup.png (folderCard = 0)
            await pg2.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const ch = chips[0];
              player.x = ch.sx - 230; player.y = world.groundY - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = 1;
              camera.x = Math.max(0, ch.sx - 360); camLift = 0; corruption = 0;
              draw();
            }""")
            await pg2.screenshot(path=str(SHOTS / 'chip_switch_new.png'))

            await pg2.evaluate("""() => {
              const ch = chips[0];
              corruption = 0; scorePopups = [];
              player.x = ch.cx + CHIP_W + 10; player.y = world.groundY - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = 1;
              updateChips();
              // Show the popup to the left of Mara, with her clear of the text.
              player.x = ch.cx + CHIP_W + 190;
              player.y = groundYAt(player.x + player.width / 2) - STAND_H;
              camera.x = Math.max(0, ch.sx - 120); camLift = 0;
              draw();
            }""")
            await pg2.screenshot(path=str(SHOTS / 'chip_missed_popup.png'))
            await ctx2.close()

            # ==================================================================
            # PART 3: Tutorial level (offer, replay from title, 12 stations, no death, skip, no leaderboard/mode leak)
            # ==================================================================
            ctx3 = await browser.new_context(viewport={'width': 960, 'height': 540})
            await ctx3.add_init_script(
                "localStorage.setItem('maidrunIntroSeen','1');"
                "localStorage.setItem('maidrunStartAsked','1');"
                "localStorage.setItem('maidrunMode','endless');"
                "localStorage.removeItem('maidrunTutorialDone');"
            )
            pg3 = await ctx3.new_page()
            pg3.on('pageerror', lambda e: page_errors.append(f'P3: {e}'))
            await pg3.goto(URL)
            await pg3.wait_for_timeout(600)

            # 3.1 First play shows TRY THE TUTORIAL? offer; capture screenshot; SKIP starts chosen mode (endless) & marks done
            await pg3.evaluate("() => { gameState = 'select'; selectedMaid = 0; }")
            await pg3.keyboard.press('Enter')
            await pg3.wait_for_timeout(120)
            offer_on = await pg3.evaluate("() => ({ open: tutorialOfferOpen, sel: tutorialOfferSel })")
            await pg3.screenshot(path=str(SHOTS / 'tutorial_offer.png'))
            await pg3.keyboard.press('ArrowRight')
            await pg3.keyboard.press('x')
            await pg3.wait_for_timeout(100)
            after_skip = await pg3.evaluate("() => ({ state: gameState, mode: gameMode, tut: tutorialActive, done: tutorialDone(), lsMode: localStorage.getItem('maidrunMode') })")
            check(3, 'First play shows TRY THE TUTORIAL? offer once; SKIP starts chosen mode and marks done',
                  offer_on == {'open': True, 'sel': 0}
                  and after_skip == {'state': 'playing', 'mode': 'endless', 'tut': False, 'done': True, 'lsMode': 'endless'},
                  {'offer': offer_on, 'afterSkip': after_skip})

            # 3.2 Second launch goes straight to normal play (no offer)
            await pg3.evaluate("() => { gameState = 'select'; selectedMaid = 0; }")
            await pg3.keyboard.press('Space')
            await pg3.wait_for_timeout(80)
            second_go = await pg3.evaluate("() => ({ state: gameState, offer: tutorialOfferOpen, tut: tutorialActive })")
            check(3, 'Second launch goes straight to normal play without offer',
                  second_go == {'state': 'playing', 'offer': False, 'tut': False}, second_go)

            # 3.3 Title TUTORIAL button starts tutorial with chosen maid (X, Space, Enter all work)
            await pg3.evaluate("() => { gameState = 'title'; titleFocus = 3; }")
            await pg3.keyboard.press('x')
            await pg3.wait_for_timeout(60)
            tut_sel = await pg3.evaluate("() => ({ state: gameState, pending: tutorialPending })")
            await pg3.evaluate("() => { selectedMaid = 5; }")   # Hera (12-bit shot cost!)
            await pg3.keyboard.press('Space')
            await pg3.wait_for_timeout(100)
            tut_started = await pg3.evaluate("() => ({ state: gameState, tut: tutorialActive, maid: curMaid().id, goal: folderGoalX() })")
            check(3, 'Title TUTORIAL button goes to maid select and starts tutorial with chosen maid (Hera)',
                  tut_sel == {'state': 'select', 'pending': True}
                  and tut_started == {'state': 'playing', 'tut': True, 'maid': 'hera', 'goal': 28200},
                  {'sel': tut_sel, 'started': tut_started})

            # 3.4 Verify all 12 stations exist at spec x, prompts appear & clear, Hera shows 12 bits, no death on virus touch, finish card -> returns to title
            await pg3.evaluate("() => { window.requestAnimationFrame = () => 0; fadeState.active = false; fadeState.alpha = 0; }")
            stations_info = await pg3.evaluate("""() => {
              const objs = {
                s1_bits: rings.slice(0, 20).length,
                s2_plat: platforms[0] ? [platforms[0].x, platforms[0].w] : null,
                s3_pat: patrollers.find(e => e.tutId === 'p3')?.x,
                s4_fly: flyers.find(f => f.tutId === 'f4')?.x,
                s5_pats: patrollers.filter(e => e.tutId === 'p5a' || e.tutId === 'p5b').map(e => e.x),
                s6_corr: corrupts[0] ? [corrupts[0].x, corrupts[0].w] : null,
                s7_tun: tunnels[0] ? [tunnels[0].x, tunnels[0].w] : null,
                s8_zip: zipLines[0] ? [zipLines[0].x0, zipLines[0].len] : null,
                s9_file: cfiles[0]?.x,
                s10_port: terminals[0]?.x,
                s11_chip: chips[0] ? [chips[0].sx, chips[0].cx] : null,
                s12_ram: hwRams[0]?.x,
                s13_psu: hwPsus[0]?.x,
                s14_gpu: hwGpus[0]?.x,
                s15_ckpt: checkpoints[0]?.x
              };
              const prompts = [];
              for (const st of TUTORIAL_STATIONS) {
                player.x = st.from + 100 - player.width / 2;
                updateTutorial();
                prompts.push({ id: st.id, text: tutorialSt.activePrompt?.text || null });
              }
              // Touch a virus in tutorial: no death, invulnTimer=60, no bit loss
              ringCount = 25;
              player.invulnTimer = 0; shieldActive = 0;
              const died = enemyContact('patroller', patrollers, 0);
              const touchRes = { died, deathActive: deathState.active, invuln: player.invulnTimer, bits: ringCount };
              return { objs, prompts, touchRes };
            }""")
            check(3, 'Tutorial: all 12 stations at spec x, all 12 prompts appear (Hera shows 12 bits), virus touch never kills or loses bits',
                  stations_info['objs']['s1_bits'] == 20
                  and stations_info['objs']['s2_plat'] == [3150, 450]
                  and stations_info['objs']['s3_pat'] == 5100
                  and stations_info['objs']['s4_fly'] == 6900
                  and stations_info['objs']['s5_pats'] == [8400, 9450]
                  and stations_info['objs']['s6_corr'] == [10950, 140]
                  and stations_info['objs']['s7_tun'] == [12750, 240]
                  and stations_info['objs']['s8_zip'] == [15150, 700]
                  and stations_info['objs']['s9_file'] == 17850
                  and stations_info['objs']['s10_port'] == 19950
                  and stations_info['objs']['s11_chip'] == [21150, 21370]
                  and stations_info['objs']['s12_ram'] == 22650
                  and stations_info['objs']['s13_psu'] == 24350
                  and stations_info['objs']['s14_gpu'] == 25950
                  and stations_info['objs']['s15_ckpt'] == 27750
                  and all(p['text'] for p in stations_info['prompts'])
                  and '12 bits' in stations_info['prompts'][3]['text']
                  and stations_info['touchRes'] == {'died': False, 'deathActive': False, 'invuln': 60, 'bits': 25},
                  {'objs': stations_info['objs'], 'p4': stations_info['prompts'][3], 'touch': stations_info['touchRes']})

            # Capture 3 tutorial station screenshots with prompts (stations 1, 7, 11)
            for st_num, px, camx, fname in [
                (1, 520, 320, 'tut_station_1.png'),
                (7, 12520, 12360, 'tut_station_7.png'),
                (11, 20920, 20760, 'tut_station_11.png'),
            ]:
                await pg3.evaluate(f"""() => {{
                  startTutorial('title'); fadeState.active = false; fadeState.alpha = 0;
                  player.x = {px}; player.y = world.groundY - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = 1;
                  camera.x = {camx}; camLift = 0;
                  updateTutorial();
                  draw();
                }}""")
                await pg3.screenshot(path=str(SHOTS / fname))

            # 3.5 Finish card at x >= 22800 -> confirm exits to title (since started from title); Pause -> Skip tutorial from offer exits into chosen mode; no leaderboard written & maidrunMode unchanged
            await pg3.evaluate("""() => {
              startTutorial('title'); fadeState.active = false; fadeState.alpha = 0;
              player.x = 28250;
              updateTutorial();
            }""")
            done_timer = await pg3.evaluate("() => tutorialDoneTimer")
            await pg3.keyboard.press('x')
            await pg3.wait_for_timeout(60)
            after_finish = await pg3.evaluate("() => ({ state: gameState, tut: tutorialActive, mode: titleMode, lsMode: localStorage.getItem('maidrunMode') })")

            # Skip tutorial from pause menu when started from offer -> enters chosen mode (endless)
            await pg3.evaluate("() => { titleMode = 'endless'; startTutorial('offer'); fadeState.active = false; fadeState.alpha = 0; openPauseMenu(); }")
            await pg3.wait_for_timeout(40)
            pm_items = await pg3.evaluate("() => visiblePauseButtons().map(b => b.textContent)")
            await pg3.keyboard.press('ArrowDown')
            await pg3.keyboard.press('x')
            await pg3.wait_for_timeout(80)
            after_pause_skip = await pg3.evaluate("() => ({ state: gameState, tut: tutorialActive, mode: gameMode, lsMode: localStorage.getItem('maidrunMode'), lbLen: JSON.parse(localStorage.getItem('maidrunScores') || '[]').length })")
            check(3, 'Finish card exits to title; Pause Skip tutorial (2nd item) exits to chosen mode; no leaderboard entry & maidrunMode unchanged',
                  done_timer > 0 and after_finish == {'state': 'title', 'tut': False, 'mode': 'endless', 'lsMode': 'endless'}
                  and pm_items[:2] == ['Resume', 'Skip tutorial']
                  and after_pause_skip['state'] == 'playing' and not after_pause_skip['tut']
                  and after_pause_skip['mode'] == 'endless' and after_pause_skip['lsMode'] == 'endless'
                  and after_pause_skip['lbLen'] == 0,
                  {'doneTimer': done_timer, 'finish': after_finish, 'pmItems': pm_items, 'pauseSkip': after_pause_skip})

            await ctx3.close()
            from extra_v0412 import playthrough, menu_checks
            await playthrough(browser, URL, check, page_errors, SHOTS)
            await menu_checks(browser, URL, check, page_errors)
            await browser.close()
    finally:
        srv.terminate()
        srv.wait()

    print('\n=== SUMMARY ===', flush=True)
    for g in (1, 2, 3, 4):
        gr = [r for r in results if r[0] == g]
        passed = sum(1 for r in gr if r[2])
        print(f'Part {g}: {passed}/{len(gr)} PASS', flush=True)
    tot_p = sum(1 for r in results if r[2])
    print(f'TOTAL: {tot_p}/{len(results)} PASS, pageErrors={len(page_errors)}', flush=True)
    if page_errors:
        print('PAGE ERRORS:', page_errors, flush=True)
    sys.exit(0 if tot_p == len(results) and not page_errors else 1)

asyncio.run(main())
