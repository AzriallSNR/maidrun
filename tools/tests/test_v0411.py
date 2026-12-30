# MAIDRUN v0.4.11 targeted tests (7 groups, fixed seeds, independent geometry checks).
# Usage: /workspace/sonic/.venv-art/bin/python tools/tests/test_v0411.py [port]
import asyncio, json, os, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8961
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
SHOTS = os.environ.get('MAIDRUN_V0411_SHOTS', '/workspace/sonic/v0411-checks/shots')
os.makedirs(SHOTS, exist_ok=True)
URL = f'http://127.0.0.1:{PORT}/'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')

GROUPS = {}
def check(group, name, ok, detail=''):
    GROUPS.setdefault(group, []).append((name, bool(ok), detail))
    print(f"[G{group}] {'PASS' if ok else 'FAIL'} {name}" + (f" | {str(detail)[:320]}" if detail != '' else ''), flush=True)

async def main():
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '-d', BUILD],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errs = []
    try:
        await asyncio.sleep(0.5)
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])

            # ================================================================
            # GROUP 7 FIRST (fresh context with no localStorage -> first-start name screen)
            # ================================================================
            ctx7 = await browser.new_context(viewport={'width': 960, 'height': 540})
            pg7 = await ctx7.new_page()
            pg7.on('pageerror', lambda e: errs.append('G7:' + str(e)))
            await pg7.goto(URL)
            await pg7.wait_for_timeout(700)

            # Screenshot: first-start name screen with NEXT highlighted
            await pg7.screenshot(path=f'{SHOTS}/start_name_next.png')

            g7_start = await pg7.evaluate("""() => {
              const inp = document.getElementById('startNameInput');
              const btn = document.getElementById('startNextBtn');
              const hint = document.querySelector('#startStep1 .dlgHint');
              return {
                open: startScreenOpen,
                step: startScreenStep,
                val: inp ? inp.value : null,
                focusedId: document.activeElement ? document.activeElement.id : null,
                hasHint: !!(hint && hint.textContent.includes('SPACE / ENTER')),
                btnShadow: btn ? getComputedStyle(btn).boxShadow : ''
              };
            }""")
            check(7, 'First-start name opens with NEXT focused, prefilled Maid, hint shown',
                  g7_start['open'] and g7_start['step'] == 1 and g7_start['val'] == 'Maid'
                  and g7_start['focusedId'] == 'startNextBtn' and g7_start['hasHint']
                  and g7_start['btnShadow'] != 'none', g7_start)

            # ArrowUp moves to text box, Space types a space inside text box, ArrowDown returns to NEXT
            await pg7.keyboard.press('ArrowUp')
            await pg7.keyboard.press('End')
            await pg7.keyboard.press('Space')
            await pg7.keyboard.type('X')
            val_after_space = await pg7.evaluate("document.getElementById('startNameInput').value")
            await pg7.keyboard.press('ArrowDown')
            focused_after_down = await pg7.evaluate("document.activeElement.id")
            check(7, 'ArrowUp/ArrowDown navigate start name box and Space types space inside box',
                  val_after_space == 'Maid X' and focused_after_down == 'startNextBtn',
                  {'val': val_after_space, 'focused': focused_after_down})

            # Hold Space on NEXT: confirms step 1 ONCE, does NOT confirm step 2 while held
            await pg7.keyboard.down('Space')
            await pg7.wait_for_timeout(120)
            # dispatch synthetic repeat while held
            await pg7.evaluate("window.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', repeat: true, bubbles: true, cancelable: true }));")
            step_while_held = await pg7.evaluate("({ open: startScreenOpen, step: startScreenStep })")
            await pg7.keyboard.up('Space')
            await pg7.wait_for_timeout(60)
            step_after_up = await pg7.evaluate("({ open: startScreenOpen, step: startScreenStep })")
            check(7, 'Holding Space on NEXT confirms step 1 once and does not confirm step 2',
                  step_while_held == {'open': True, 'step': 2} and step_after_up == {'open': True, 'step': 2},
                  {'held': step_while_held, 'up': step_after_up})

            # Press Space on step 2 -> finishes start screen
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            after_step2 = await pg7.evaluate("({ open: startScreenOpen, name: getPlayerName() })")
            check(7, 'Space on share step finishes start screen and saves name',
                  after_step2['open'] is False and after_step2['name'] == 'Maid X', after_step2)

            # Skip intro to title, test Change player name & Score server settings & Score entry dialogs
            await pg7.evaluate("if (gameState === 'intro') { try { localStorage.setItem('maidrunIntroSeen', '1'); } catch (e) {} gameState = 'title'; }")
            await pg7.evaluate("openNameEdit();")
            ne_open = await pg7.evaluate("({ open: nameEditOpen, focus: document.activeElement.id })")
            # Typing while Save is focused focuses input and replaces selected text
            await pg7.keyboard.press('KeyK')
            await pg7.keyboard.press('Space')
            await pg7.keyboard.press('KeyA')
            ne_typed = await pg7.evaluate("({ focus: document.activeElement.id, val: document.getElementById('nameEditInput').value })")
            await pg7.keyboard.press('ArrowDown')
            await pg7.keyboard.press('Space')
            ne_done = await pg7.evaluate("({ open: nameEditOpen, name: getPlayerName() })")
            check(7, 'Change player name: opens on Save, typing focuses & replaces, Space in box types space, Space on Save confirms',
                  ne_open == {'open': True, 'focus': 'nameEditSave'}
                  and ne_typed == {'focus': 'nameEditInput', 'val': 'k a'}
                  and ne_done == {'open': False, 'name': 'k a'},
                  {'open': ne_open, 'typed': ne_typed, 'done': ne_done})

            # Score server settings: opens on Save, local only focuses Save, Space confirms
            await pg7.evaluate("openServerSettings();")
            sv_open = await pg7.evaluate("({ open: serverOpen, focus: document.activeElement.id })")
            await pg7.click('#serverLocal')
            sv_after_local = await pg7.evaluate("document.activeElement.id")
            await pg7.keyboard.press('Space')
            sv_done = await pg7.evaluate("({ open: serverOpen, url: Leaderboard.serverUrl() })")
            check(7, 'Score server settings: opens on Save, local-only focuses Save, Space confirms',
                  sv_open == {'open': True, 'focus': 'serverSave'}
                  and sv_after_local == 'serverSave'
                  and sv_done == {'open': False, 'url': ''},
                  {'open': sv_open, 'localFocus': sv_after_local, 'done': sv_done})

            # Score card name entry dialog: opens on Submit, Space types in box, Space on Submit confirms
            await pg7.evaluate("showHighScoreEntry(500);")
            sc_open = await pg7.evaluate("({ focus: document.activeElement.id, visible: document.getElementById('scoreEntrySection').style.display !== 'none' })")
            await pg7.keyboard.press('ArrowUp')
            await pg7.keyboard.type('J B')
            sc_val = await pg7.evaluate("document.getElementById('nameInput').value")
            await pg7.keyboard.press('ArrowDown')
            await pg7.keyboard.press('Space')
            sc_done = await pg7.evaluate("({ entryHidden: document.getElementById('scoreEntrySection').style.display === 'none', name: getPlayerName() })")
            check(7, 'Score card entry: opens on Submit, Space types in box, Space on Submit confirms',
                  sc_open == {'focus': 'submitBtn', 'visible': True}
                  and sc_val == 'J B'
                  and sc_done == {'entryHidden': True, 'name': 'J B'},
                  {'open': sc_open, 'val': sc_val, 'done': sc_done})

            # Hold Space from maid select into gameplay: does NOT jump; after release, fresh Space press jumps!
            await pg7.evaluate("""() => {
              window.requestAnimationFrame = () => 0;
              closeGameOverChoices();
              document.getElementById('scoreOverlay').style.display = 'none';
              gamePaused = false;
              gameState = 'select';
            }""")
            await pg7.keyboard.down('Space')
            await pg7.evaluate("""() => {
              fadeState.active = false;
              window.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', repeat: true, bubbles: true, cancelable: true }));
              for (let i = 0; i < 6; i++) update();
            }""")
            play_held = await pg7.evaluate("({ state: gameState, onGround: player.onGround, jump: keys.jump, jumpPressed: keys.jumpPressed, velY: player.velY })")
            await pg7.keyboard.up('Space')
            await pg7.keyboard.down('Space')
            await pg7.evaluate("update(); update();")
            play_fresh = await pg7.evaluate("({ onGround: player.onGround, velY: player.velY, jump: keys.jump, jp: keys.jumpPressed, held: [...menuHeldKeys], paused: gamePaused, state: gameState })")
            await pg7.keyboard.up('Space')
            check(7, 'Holding Space from maid select into gameplay does not jump; fresh Space press jumps',
                  play_held['state'] == 'playing' and play_held['onGround'] is True and not play_held['jump'] and not play_held['jumpPressed']
                  and play_fresh['onGround'] is False and play_fresh['velY'] < 0,
                  {'held': play_held, 'fresh': play_fresh})

            # Real Space key verification across every remaining menu (spec §9 line 180):
            # intro, title (both rows), high scores, maid select, USB port chooser, pause, folder results, victory, game-over choices

            # Intro: first Space skips to cue, second Space exits to title (same as Enter)
            await pg7.evaluate("() => { gameState = 'title'; introStart('menu'); Intro.lastPress = 0; }")
            await pg7.wait_for_timeout(140)
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(140)
            intro_after_1 = await pg7.evaluate("() => ({ state: gameState, skipped: Intro.skipped })")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            intro_after_2 = await pg7.evaluate("() => ({ state: gameState })")
            check(7, 'Intro: Space skips to cue then exits to title',
                  intro_after_1['state'] == 'intro' and intro_after_1['skipped'] and intro_after_2['state'] == 'title',
                  {'after1': intro_after_1, 'after2': intro_after_2})

            # Title row 0 (FOLDERS/ENDLESS) -> maid select with Space
            await pg7.evaluate("() => { gameState = 'title'; titleFocus = 0; }")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            t_row0 = await pg7.evaluate("() => gameState")
            check(7, 'Title row 0: Space opens maid select', t_row0 == 'select', {'state': t_row0})

            # Title row 1 (HIGH SCORES & PLAY INTRO) + High Scores Back with Space
            await pg7.evaluate("() => { gameState = 'title'; titleFocus = 1; }")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            hs_open = await pg7.evaluate("() => document.getElementById('scoreOverlay').style.display === 'block'")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            hs_closed = await pg7.evaluate("() => document.getElementById('scoreOverlay').style.display === 'none' && gameState === 'title'")
            # Also verify High Scores opened with titleFocus=0 (e.g. mouse click) still closes cleanly with Space
            await pg7.evaluate("() => { gameState = 'title'; titleFocus = 0; viewHighScores(); }")
            await pg7.wait_for_timeout(60)
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            hs_mouse_closed = await pg7.evaluate("() => document.getElementById('scoreOverlay').style.display === 'none' && gameState === 'title'")
            await pg7.evaluate("() => { gameState = 'title'; titleFocus = 2; }")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            t_row1_intro = await pg7.evaluate("() => gameState")
            check(7, 'Title row 1 (HIGH SCORES / PLAY INTRO) & High Scores Back: Space confirms',
                  hs_open and hs_closed and hs_mouse_closed and t_row1_intro == 'intro',
                  {'hs_open': hs_open, 'hs_closed': hs_closed, 'hs_mouse_closed': hs_mouse_closed, 'playIntro': t_row1_intro})

            # Maid select: Space confirms and starts play
            await pg7.evaluate("() => { gameState = 'select'; selectedMaid = 0; }")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            ms_st = await pg7.evaluate("() => ({ state: gameState, maid: selectedMaid })")
            check(7, 'Maid select: Space confirms maid and starts play',
                  ms_st['state'] == 'playing' and ms_st['maid'] == 0, ms_st)

            # USB port chooser: Space confirms highlighted power-up
            await pg7.evaluate("""() => {
              gameMode = 'folders'; gameState = 'playing'; resetWorld(0); setupFolder(0, null);
              ringCount = 50;
              openPortChoice({ x: player.x, y: world.groundY, used: false, via: 'bits' });
            }""")
            await pg7.wait_for_timeout(60)
            pc_open = await pg7.evaluate("() => !!portChoice")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(60)
            pc_done = await pg7.evaluate("() => ({ open: !!portChoice, rings: ringCount })")
            check(7, 'USB port chooser: Space confirms highlighted option',
                  pc_open and not pc_done['open'] and pc_done['rings'] < 50,
                  {'wasOpen': pc_open, 'after': pc_done})

            # Pause menu: Space confirms Resume (choice 0)
            await pg7.evaluate("() => { gameState = 'playing'; openPauseMenu(); }")
            await pg7.wait_for_timeout(60)
            pm_open = await pg7.evaluate("() => pauseMenuOpen && gamePaused")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(60)
            pm_done = await pg7.evaluate("() => ({ open: pauseMenuOpen, paused: gamePaused })")
            check(7, 'Pause menu: Space confirms selected choice',
                  pm_open and not pm_done['open'] and not pm_done['paused'],
                  {'wasOpen': pm_open, 'after': pm_done})

            # Folder results overlay: Space advances to next folder
            await pg7.evaluate("""() => {
              gameMode = 'folders'; gameState = 'playing'; folderIdx = 0; runVictory = false;
              folderOverlayOpen = true; gamePaused = true; showFolderOverlay(false);
            }""")
            await pg7.wait_for_timeout(60)
            fo_open = await pg7.evaluate("() => folderOverlayOpen")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            fo_done = await pg7.evaluate("() => ({ open: folderOverlayOpen, folderIdx })")
            check(7, 'Folder results: Space advances to next folder',
                  fo_open and not fo_done['open'] and fo_done['folderIdx'] == 1,
                  {'wasOpen': fo_open, 'after': fo_done})

            # Victory overlay: Space advances to end-run score card
            await pg7.evaluate("""() => {
              gameMode = 'folders'; gameState = 'playing'; folderIdx = 4; runVictory = true; score = 1234;
              folderOverlayOpen = true; gamePaused = true; showFolderOverlay(true);
            }""")
            await pg7.wait_for_timeout(60)
            vic_open = await pg7.evaluate("() => folderOverlayOpen && runVictory")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            vic_done = await pg7.evaluate("() => ({ folderOpen: folderOverlayOpen, scoreOpen: document.getElementById('scoreOverlay').style.display === 'block' })")
            check(7, 'Victory overlay: Space advances to end-run score screen',
                  vic_open and not vic_done['folderOpen'] and vic_done['scoreOpen'],
                  {'wasOpen': vic_open, 'after': vic_done})

            # Game-over choices: Space confirms selected choice (Restart)
            await pg7.evaluate("""() => {
              document.getElementById('scoreEntrySection').style.display = 'none';
              document.getElementById('leaderboardSection').style.display = 'block';
              document.getElementById('scoreOverlay').style.display = 'block';
              runVictory = false;
              ckptLast = -1; folderEntry = null;
              openGameOverChoices();
              setGoChoice(0);
            }""")
            await pg7.wait_for_timeout(60)
            go_open = await pg7.evaluate("() => gameOverChoicesOpen")
            await pg7.keyboard.press('Space')
            await pg7.wait_for_timeout(80)
            go_done = await pg7.evaluate("() => ({ choicesOpen: gameOverChoicesOpen, scoreOpen: document.getElementById('scoreOverlay').style.display === 'block', state: gameState })")
            check(7, 'Game-over choices: Space confirms selected choice',
                  go_open and not go_done['choicesOpen'] and not go_done['scoreOpen'] and go_done['state'] == 'playing',
                  {'wasOpen': go_open, 'after': go_done})


            await ctx7.close()

            # ================================================================
            # MAIN TEST CONTEXT (skip first-start & intro via localStorage)
            # ================================================================
            ctx = await browser.new_context(viewport={'width': 960, 'height': 540})
            await ctx.add_init_script("""
              try {
                localStorage.setItem('maidrunStartAsked', '1');
                localStorage.setItem('maidrunPlayerName', 'Test');
                localStorage.setItem('maidrunIntroSeen', '1');
              } catch (e) {}
            """)
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append('MAIN:' + str(e)))
            await pg.goto(URL)
            await pg.wait_for_timeout(700)
            await pg.evaluate("window.requestAnimationFrame = () => 0;")

            # Inject deterministic seeded RNG helper (same Mulberry32 as r19_autopilot)
            await pg.evaluate("""() => {
              window._origRand = Math.random;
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

            # ================================================================
            # GROUP 1: Slide kills and tunnel recoil
            # ================================================================
            g1 = await pg.evaluate("""() => {
              const out = {};
              const freshArena = () => {
                gameMode = 'folders'; selectedMaid = 0; gameState = 'playing';
                resetWorld(0); beginRun();
                patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                corrupts.length = 0; tunnels.length = 0; hills.length = 0; platforms.length = 0; chips.length = 0;
                cfiles.length = 0; fclusters.length = 0; pickups.length = 0; terminals.length = 0; fans.length = 0;
                groundSegments.length = 0; groundSegments.push({ x: 0, width: 6000 });
                rings.length = 0; lastGenX = 1e12; arenaX = 5600;
                player.x = 600; player.y = world.groundY - STAND_H; player.height = STAND_H;
                player.velX = 0; player.velY = 0; player.onGround = true; player.facing = 1;
                deathState.active = false; fadeState.active = false; player.invulnTimer = 0; shieldActive = 0; score = 0; corruption = 50;
                burstBits.length = 0; ringCount = 0;
                if (slide.active) endSlide(); slide.cool = 0; resetRecoil();
              };

              // 1a. Slide kills every ground virus type + low flyer + worm half, both directions, normal rewards, FIREWALL retained, grace window works
              const testKill = (dir, kind, setupFn) => {
                freshArena();
                player.facing = dir;
                shieldActive = 600; // FIREWALL active - must NOT be consumed!
                corruption = 50;
                setupFn();
                startSlide();
                const spd0 = slide.spd;
                for (let f = 0; f < 16; f++) update();
                return {
                  alive: !deathState.active,
                  score,
                  corrDelta: Math.round((50 - corruption) * 10) / 10,
                  shieldLeft: shieldActive > 0,
                  burstOrBits: burstBits.length + ringCount,
                  leftCount: patrollers.length + brutes.length + flyers.length + worms.length + spywares.length,
                  spdKept: Math.abs(slide.spd - spd0) < 0.01
                };
              };

              const gy = world.groundY;
              out.patR = testKill(1, 'pat', () => patrollers.push({ x: 645, y: gy - 32, width: 32, height: 32, minX: 640, maxX: 700, speed: 0, dir: 1 }));
              out.patL = testKill(-1, 'pat', () => patrollers.push({ x: 540, y: gy - 32, width: 32, height: 32, minX: 500, maxX: 580, speed: 0, dir: -1 }));
              out.brute = testKill(1, 'brute', () => brutes.push({ x: 645, y: gy - 44, width: 44, height: 44, minX: 640, maxX: 700, speed: 0, dir: 1, hp: 2 }));
              out.wormFull = testKill(1, 'worm', () => worms.push({ x: 645, y: gy - 26, width: 40, height: 26, minX: 640, maxX: 700, speed: 0, dir: 1, half: false, splitTimer: 0, safeTimer: 0 }));
              out.wormHalf = testKill(1, 'wormHalf', () => worms.push({ x: 645, y: gy - 20, width: 20, height: 20, minX: 640, maxX: 700, speed: 0, dir: 1, half: true, splitTimer: 0, safeTimer: 0 }));
              out.spyRisen = testKill(1, 'spyRisen', () => spywares.push({ x: 645, homeX: 645, y: gy - 34, baseY: gy, width: 32, height: 34, minX: 640, maxX: 700, speed: 0, dir: 1, state: 'risen' }));
              out.spyHidden = testKill(1, 'spyHidden', () => spywares.push({ x: 645, homeX: 645, y: gy, baseY: gy, width: 32, height: 34, minX: 640, maxX: 700, speed: 0, dir: 1, state: 'hidden' }));
              out.flyLow = testKill(1, 'flyLow', () => flyers.push({ x: 645, y: gy - 34, baseY: gy - 34, width: 30, height: 24, minX: 640, maxX: 700, speed: 0, dir: 1, phase: 0 }));
              out.flyHigh = testKill(1, 'flyHigh', () => flyers.push({ x: 645, y: gy - 110, baseY: gy - 110, width: 30, height: 24, minX: 640, maxX: 700, speed: 0, dir: 1, phase: 0 }));

              // Multiple kills in one slide + grace window
              freshArena();
              player.invulnTimer = 40;
              corruption = 50;
              patrollers.push({ x: 645, y: gy - 32, width: 32, height: 32, minX: 640, maxX: 700, speed: 0, dir: 1 });
              brutes.push({ x: 690, y: gy - 44, width: 44, height: 44, minX: 685, maxX: 740, speed: 0, dir: 1, hp: 2 });
              startSlide();
              for (let f = 0; f < 20; f++) update();
              out.multiGrace = { alive: !deathState.active, score, left: patrollers.length + brutes.length };

              // Boss unchanged: sliding into boss does not kill or damage it
              freshArena();
              arenaX = 500; arenaLocked = true; camera.x = 500;
              boss = { kind: 'adware', x: 660, y: gy - 80, width: 80, height: 80, hp: 5, maxHp: 5, state: 'idle', t: 30, invuln: 0, dir: -1, patsDone: 0 };
              player.x = 600; player.facing = 1;
              startSlide();
              for (let f = 0; f < 12; f++) update();
              out.boss = { bossHp: boss ? boss.hp : -1, died: deathState.active };

              // 1b. Tunnel recoil: both sides, 60 back over 12 frames, 20 arc high, keeps facing tunnel, no second recoil within 30 frames, slide passes through
              const testRecoil = (side) => {
                freshArena();
                const tx = 800;
                tunnels.push({ x: tx, w: TUNNEL_W, topY: gy - TUNNEL_TOP_H, underY: gy - TUNNEL_UNDER, h: TUNNEL_TOP_H - TUNNEL_UNDER, spanA: tx - 250, spanB: tx + TUNNEL_W + 250 });
                if (side === 'left') {
                  player.x = tx - player.width - 2; player.velX = 6; player.facing = 1; keys.right = true; keys.left = false;
                } else {
                  player.x = tx + TUNNEL_W + 2; player.velX = -6; player.facing = -1; keys.left = true; keys.right = false;
                }
                update(); // hits side -> starts recoil
                const startX = player.x;
                const triggered = recoil.active;
                let maxArc = 0, frames = 0;
                while (recoil.active && frames < 30) {
                  update();
                  frames++;
                  const arc = gy - (player.y + player.height);
                  if (arc > maxArc) maxArc = arc;
                }
                const endX = player.x;
                const dist = Math.abs(endX - startX);
                const facingToward = (side === 'left' && player.facing === 1) || (side === 'right' && player.facing === -1);
                const coolAtLand = recoil.cool;
                // Walk right back into same side within 30 frames -> must NOT recoil again
                let secondRecoil = false;
                for (let f = 0; f < 20; f++) {
                  update();
                  if (recoil.active) secondRecoil = true;
                }
                keys.left = false; keys.right = false;
                return { triggered, frames, dist: Math.round(dist * 10) / 10, maxArc: Math.round(maxArc * 10) / 10, facingToward, coolAtLand, secondRecoil, alive: !deathState.active, corrUnchanged: Math.abs(corruption - 50) < 0.2 };
              };
              out.recoilLeft = testRecoil('left');
              out.recoilRight = testRecoil('right');

              // Sliding passes through tunnel
              freshArena();
              const tx = 800;
              tunnels.push({ x: tx, w: TUNNEL_W, topY: gy - TUNNEL_TOP_H, underY: gy - TUNNEL_UNDER, h: TUNNEL_TOP_H - TUNNEL_UNDER, spanA: tx - 250, spanB: tx + TUNNEL_W + 250 });
              player.x = tx - player.width - 20; player.facing = 1;
              startSlide();
              for (let f = 0; f < 45; f++) update();
              out.slideThrough = { passed: player.x > tx + TUNNEL_W, recoilHit: recoil.active };

              return out;
            }""")

            check(1, 'Slide kills patroller (L/R), brute (1-hit), worm (no split), worm half, risen spyware, low flyer; keeps FIREWALL & speed',
                  g1['patR']['alive'] and g1['patR']['score'] == 100 and g1['patR']['leftCount'] == 0 and g1['patR']['shieldLeft'] and g1['patR']['burstOrBits'] >= 5 and g1['patR']['spdKept']
                  and g1['patL']['alive'] and g1['patL']['score'] == 100 and g1['patL']['leftCount'] == 0
                  and g1['brute']['alive'] and g1['brute']['score'] == 100 and g1['brute']['leftCount'] == 0 and g1['brute']['burstOrBits'] >= 7
                  and g1['wormFull']['alive'] and g1['wormFull']['score'] == 100 and g1['wormFull']['leftCount'] == 0
                  and g1['wormHalf']['alive'] and g1['wormHalf']['score'] == 50 and g1['wormHalf']['leftCount'] == 0 and 4.8 <= g1['wormHalf']['corrDelta'] <= 5.2
                  and g1['spyRisen']['alive'] and g1['spyRisen']['score'] == 100 and g1['spyRisen']['leftCount'] == 0
                  and g1['flyLow']['alive'] and g1['flyLow']['score'] == 100 and g1['flyLow']['leftCount'] == 0,
                  {k: g1[k] for k in ['patR','patL','brute','wormFull','wormHalf','spyRisen','flyLow']})
            check(1, 'Hidden spyware & high flyer unaffected; multi-kill in grace window works; boss unchanged',
                  g1['spyHidden']['leftCount'] == 1 and g1['spyHidden']['score'] == 0
                  and g1['flyHigh']['leftCount'] == 1 and g1['flyHigh']['score'] == 0
                  and g1['multiGrace'] == {'alive': True, 'score': 200, 'left': 0}
                  and g1['boss']['bossHp'] == 5,
                  {'spyHidden': g1['spyHidden'], 'flyHigh': g1['flyHigh'], 'multiGrace': g1['multiGrace'], 'boss': g1['boss']})
            check(1, 'Tunnel recoil on both sides: 60 back, 12 frames, 20 arc, facing tunnel, 30f cooldown, slide passes through',
                  g1['recoilLeft']['triggered'] and g1['recoilLeft']['frames'] == 12 and abs(g1['recoilLeft']['dist'] - 60) < 0.5 and abs(g1['recoilLeft']['maxArc'] - 20) < 0.5 and g1['recoilLeft']['facingToward'] and g1['recoilLeft']['coolAtLand'] == 30 and not g1['recoilLeft']['secondRecoil']
                  and g1['recoilRight']['triggered'] and g1['recoilRight']['frames'] == 12 and abs(g1['recoilRight']['dist'] - 60) < 0.5 and abs(g1['recoilRight']['maxArc'] - 20) < 0.5 and g1['recoilRight']['facingToward'] and g1['recoilRight']['coolAtLand'] == 30 and not g1['recoilRight']['secondRecoil']
                  and g1['slideThrough']['passed'] and not g1['slideThrough']['recoilHit'],
                  {'L': g1['recoilLeft'], 'R': g1['recoilRight'], 'through': g1['slideThrough']})

            # Screenshots for Group 1: slide_kill.png and tunnel_recoil.png
            await pg.evaluate("""() => {
              _seedRng(11); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
              const gy = world.groundY;
              const px = 900;
              patrollers.length = 0;
              patrollers.push({ x: px + 46, y: gy - 32, width: 32, height: 32, minX: px, maxX: px + 140, speed: 0, dir: -1 });
              player.x = px; player.y = gy - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = 1;
              camera.x = px - 260;
              startSlide();
              for (let f = 0; f < 5; f++) update();
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/slide_kill.png')

            await pg.evaluate("""() => {
              _seedRng(11); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
              const t = tunnels[0]; const gy = world.groundY;
              patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
              if (slide.active) endSlide(); resetRecoil();
              player.x = t.x - player.width - 2; player.y = gy - STAND_H; player.height = STAND_H; player.velX = 6; player.onGround = true; player.facing = 1;
              keys.right = true; keys.left = false;
              update();
              for (let f = 0; f < 6; f++) update(); // mid-arc at peak 20
              keys.right = false;
              camera.x = Math.max(0, t.x - 360);
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/tunnel_recoil.png')

            # ================================================================
            # GROUPS 2, 3, 5, 6 (100 seeded folders: 20 per folder type, half with usbFound)
            # Independent geometry checks!
            # ================================================================
            g_bulk = await pg.evaluate("""() => {
              const HILL_EXP = [8, 8, 10, 10, 12];
              const PATCH_EXP = [8, 14, 20, 26, 32];
              const CHIP_EXP = [2, 2, 3, 3, 3];
              const stats = {
                folders: 0,
                // G2: virus patrols
                collapsedPatrols: 0, virusOnRampOrTunnel: 0, desktopSeed8Collapsed: 0, spawnsBesideRampOrTunnel: 0,
                // G3: hills, tunnels, zips, patches, ports, no ducts
                hillShortfalls: [], hillNoPlat: 0, hillGapUnder240: 0, hillGapUnder400Bad: 0,
                tunnelShortfalls: [], zipShortfalls: [], patchShortfalls: [], missingPortsUsb: 0,
                ductCount: 0, ductBits: 0,
                // G5: files
                filesUnderHigherPlat: 0, filesInTunnel: 0, hubsUnderHigherPlat: 0, normalUnderHigherPlat: 0,
                fileFixStuck: 0, filesNearTunnelFlat: 0,
                // G6: chips
                chipShortfalls: [], chipBadPlacement: 0, chipBadSpacing: 0
              };

              const gap = (a1, b1, a2, b2) => Math.max(a2 - b1, a1 - b2);

              for (let fi = 0; fi < 5; fi++) {
                for (let s = 1; s <= 20; s++) {
                  const seed = fi * 1000 + s;
                  _seedRng(seed);
                  gameMode = 'folders'; selectedMaid = 0; gameState = 'playing';
                  resetWorld(0);
                  usbFound = (s % 2 === 1); // half with usbFound
                  setupFolder(fi, null);
                  stats.folders++;

                  // --- G2: Independent virus patrol & exclusion check ---
                  for (const [k, arr] of [['pat', patrollers], ['bru', brutes], ['worm', worms], ['spy', spywares]]) {
                    for (const e of arr) {
                      if (e.plat) continue;
                      const rightConv = (k === 'pat' || k === 'bru');
                      const walkDist = rightConv ? (e.maxX - e.width - e.minX) : (e.maxX - e.minX);
                      if (walkDist < 59.5) {
                        stats.collapsedPatrols++;
                        if (fi === 0 && s === 8) stats.desktopSeed8Collapsed++;
                      }
                      const loX = Math.min(e.x, e.minX);
                      const hiX = rightConv ? Math.max(e.x + e.width, e.maxX) : Math.max(e.x + e.width, e.maxX + e.width);
                      const hitsRamp = hills.some(h => (loX < h.x1 && hiX > h.x) || (loX < h.x3 && hiX > h.x2));
                      const hitsTun = tunnels.some(t => loX < t.x + t.w && hiX > t.x);
                      if (hitsRamp || hitsTun) stats.virusOnRampOrTunnel++;
                      const nearFlat = hills.some(h => gap(loX, hiX, h.x, h.x3) >= 0 && gap(loX, hiX, h.x, h.x3) < 120)
                        || tunnels.some(t => gap(loX, hiX, t.x, t.x + t.w) >= 0 && gap(loX, hiX, t.x, t.x + t.w) < 120);
                      if (nearFlat) stats.spawnsBesideRampOrTunnel++;
                    }
                  }

                  // --- G3: Hills, hilltop platforms, tunnels, zips, patches, ports, no ducts ---
                  if (hills.length !== HILL_EXP[fi]) stats.hillShortfalls.push({ fi, s, got: hills.length, exp: HILL_EXP[fi] });
                  for (const h of hills) {
                    const hasP = platforms.some(p => p.x < h.x3 && p.x + p.w > h.x && p.top < h.topY);
                    if (!hasP) stats.hillNoPlat++;
                  }
                  const sh = hills.slice().sort((a, b) => a.x - b.x);
                  for (let i = 1; i < sh.length; i++) {
                    const g = sh[i].x - sh[i - 1].x3;
                    if (g < 240) stats.hillGapUnder240++;
                    if (g < 400 && (sh[i].gapRetry || 0) < 2 && (sh[i - 1].gapRetry || 0) < 2) stats.hillGapUnder400Bad++;
                  }
                  if (tunnels.length !== 3) stats.tunnelShortfalls.push({ fi, s, got: tunnels.length });
                  if (zipLines.length !== 2) stats.zipShortfalls.push({ fi, s, got: zipLines.length });
                  if (corrupts.length !== PATCH_EXP[fi]) stats.patchShortfalls.push({ fi, s, got: corrupts.length, exp: PATCH_EXP[fi] });
                  if (usbFound && terminals.length < 1) stats.missingPortsUsb++;
                  if (typeof ducts !== 'undefined') stats.ductCount += ducts.length;
                  stats.ductBits += rings.filter(r => r.duct).length;

                  // --- G5: Independent file-under-higher-platform & tunnel check ---
                  const checkHigherPlat = (l, r, botY, surfY, ownPlat) => {
                    for (const p of platforms) {
                      if (ownPlat && p === ownPlat) continue;
                      if (p.top >= surfY) continue;
                      if (botY <= p.top) continue;
                      if (l < p.x + p.w && r > p.x) return true;
                    }
                    return false;
                  };
                  const inTunFloor = (l, r, surfY, ownPlat) => !ownPlat && surfY >= world.groundY - 4 && tunnels.some(t => l < t.x + t.w && r > t.x);
                  for (const f of cfiles) {
                    const sy = f.plat ? f.plat.top : groundYAt(f.x);
                    if (checkHigherPlat(f.x - 53, f.x + 53, sy, sy, f.plat || null)) stats.filesUnderHigherPlat++;
                    if (inTunFloor(f.x - 20, f.x + 20, sy, f.plat || null)) stats.filesInTunnel++;
                    if (!f.plat && tunnels.some(t => gap(f.x - 20, f.x + 20, t.x, t.x + t.w) >= 0 && gap(f.x - 20, f.x + 20, t.x, t.x + t.w) < 250)) stats.filesNearTunnelFlat++;
                  }
                  for (const c of fclusters) {
                    const hb = c.plat ? c.plat.top : groundYAt(c.x);
                    if (checkHigherPlat(c.x - 30, c.x + 30, hb - NODE_FOLDER_BOTTOM, hb, c.plat || null)) stats.hubsUnderHigherPlat++;
                    if (inTunFloor(c.x - 30, c.x + 30, hb, c.plat || null)) stats.filesInTunnel++;
                    for (const n of c.files) {
                      if (n.f) continue;
                      const nx = c.x + n.dx, nb = c.plat ? c.plat.top : groundYAt(nx);
                      if (checkHigherPlat(nx - 18, nx + 18, nb - n.up, nb, c.plat || null)) stats.normalUnderHigherPlat++;
                      if (!n.up && inTunFloor(nx - 18, nx + 18, nb, c.plat || null)) stats.filesInTunnel++;
                    }
                  }
                  if (fileFixInfo && fileFixInfo.stuck.length) stats.fileFixStuck += fileFixInfo.stuck.length;

                  // --- G6: Independent chip count & placement check ---
                  if (chips.length !== CHIP_EXP[fi]) stats.chipShortfalls.push({ fi, s, got: chips.length, exp: CHIP_EXP[fi] });
                  for (let i = 0; i < chips.length; i++) {
                    const ch = chips[i];
                    const a = ch.sx, b = ch.sx + 340;
                    let ok = true;
                    if (ch.cx !== ch.sx + 220) ok = false;
                    // Flat base floor
                    if (hills.some(h => a < h.x3 && b > h.x)) ok = false;
                    if (tunnels.some(t => a < t.spanB && b > t.spanA)) ok = false;
                    if (zipLines.some(z => a < z.spanB && b > z.spanA)) ok = false;
                    if (fans.some(fn => a < fn.platB + FAN_FLOOR_PAD && b > fn.cx - FAN_FLOOR_PAD)) ok = false;
                    if (platforms.some(p => ch.sx + 50 < p.x + p.w && b > p.x)) ok = false;
                    if (corrupts.some(c => gap(a, b, c.x, c.x + c.w) < 60)) ok = false;
                    if (terminals.some(t => !t.plat && gap(a, b, t.x, t.x + t.w) < 20)) ok = false;
                    if (checkpoints.some(k => gap(a, b, k.x - CKPT_W / 2, k.x + CKPT_W / 2) < 160)) ok = false;
                    if (cfiles.some(f => !f.plat && gap(ch.sx, ch.sx + 100, f.x, f.x) < 53)) ok = false;
                    if (!ok) stats.chipBadPlacement++;
                    if (i > 0 && ch.sx - (chips[i - 1].sx + 340) < 1500) stats.chipBadSpacing++;
                  }
                }
              }
              return stats;
            }""")

            print("BULK 100-FOLDER STATS:", json.dumps(g_bulk), flush=True)

            # Group 2 checks
            check(2, '100 folders (incl. Desktop seed 8): zero collapsed ground-virus patrols (<60)',
                  g_bulk['collapsedPatrols'] == 0 and g_bulk['desktopSeed8Collapsed'] == 0,
                  {'collapsed': g_bulk['collapsedPatrols'], 'desktop8': g_bulk['desktopSeed8Collapsed']})
            check(2, '100 folders: zero ground viruses overlap ramps or tunnels; flat ground beside them allows spawns',
                  g_bulk['virusOnRampOrTunnel'] == 0 and g_bulk['spawnsBesideRampOrTunnel'] > 0,
                  {'overlap': g_bulk['virusOnRampOrTunnel'], 'beside': g_bulk['spawnsBesideRampOrTunnel']})

            # Group 3 checks (+ 20,000 units of Endless for no ducts & no chips & no files under higher plat)
            g_endless = await pg.evaluate("""() => {
              _seedRng(42);
              gameMode = 'endless'; selectedMaid = 0; gameState = 'playing';
              resetWorld(0); generateWorld();
              let badFile = 0, badHub = 0, badNorm = 0;
              const checkHigher = (l, r, botY, surfY, ownPlat) => platforms.some(p => (!ownPlat || p !== ownPlat) && p.top < surfY && botY > p.top && l < p.x + p.w && r > p.x);
              for (let x = 0; x <= 20000; x += 600) {
                camera.x = x; player.x = x + 288;
                generateWorld();
              }
              for (const f of cfiles) {
                const sy = f.plat ? f.plat.top : world.groundY;
                if (checkHigher(f.x - 53, f.x + 53, sy, sy, f.plat || null)) badFile++;
              }
              for (const c of fclusters) {
                const hb = c.plat ? c.plat.top : world.groundY;
                if (checkHigher(c.x - 30, c.x + 30, hb - NODE_FOLDER_BOTTOM, hb, c.plat || null)) badHub++;
                for (const n of c.files) {
                  if (n.f) continue;
                  const nx = c.x + n.dx;
                  if (checkHigher(nx - 18, nx + 18, hb - n.up, hb, c.plat || null)) badNorm++;
                }
              }
              return {
                lastGenX,
                ductsDefined: typeof ducts !== 'undefined',
                ductBits: rings.filter(r => r.duct).length,
                tunnels: tunnels.length,
                chips: chips.length,
                cfiles: cfiles.length,
                badFile, badHub, badNorm
              };
            }""")

            check(3, '100 folders: every hill has a platform, gaps >=240 (<400 only on tier-2 retry), <=1% hill shortfall reported',
                  len(g_bulk['hillShortfalls']) <= 1 and g_bulk['hillNoPlat'] == 0 and g_bulk['hillGapUnder240'] == 0 and g_bulk['hillGapUnder400Bad'] == 0,
                  {'shortfalls': g_bulk['hillShortfalls'][:5], 'noPlat': g_bulk['hillNoPlat'], 'u240': g_bulk['hillGapUnder240'], 'u400Bad': g_bulk['hillGapUnder400Bad']})
            check(3, '100 folders: 3 tunnels, 2 zip lines, 8/14/20/26/32 corrupted floors, >=1 port when usbFound',
                  len(g_bulk['tunnelShortfalls']) == 0 and len(g_bulk['zipShortfalls']) == 0 and len(g_bulk['patchShortfalls']) == 0 and g_bulk['missingPortsUsb'] == 0,
                  {'tun': g_bulk['tunnelShortfalls'][:3], 'zip': g_bulk['zipShortfalls'][:3], 'patch': g_bulk['patchShortfalls'][:3], 'noPort': g_bulk['missingPortsUsb']})
            check(3, 'Zero cable ducts or duct bits in 100 folders and 20,000 units of Endless',
                  g_bulk['ductCount'] == 0 and g_bulk['ductBits'] == 0 and not g_endless['ductsDefined'] and g_endless['ductBits'] == 0 and g_endless['tunnels'] == 0,
                  g_endless)

            # Screenshot: hill_platform.png
            await pg.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing';
              resetWorld(0); setupFolder(0, null);
              const h = hills[0];
              player.x = h.x + 60; player.y = groundYAt(player.x + player.width / 2) - player.height; player.onGround = true; player.facing = 1;
              camera.x = Math.max(0, h.x - 160);
              camLift = 40;
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/hill_platform.png')

            # ================================================================
            # GROUP 4: RAM BOOST (29/30, USB free, auto-pick) & corruption popups
            # ================================================================
            g4 = await pg.evaluate("""() => {
              gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
              const out = {};
              const t = { x: 400, w: 40, h: 64, used: true, via: 'bits', plug: 0, flash: 0, deny: 0 };
              // 29 bits -> refused
              ringCount = 29; ramTimer = 0; openPortChoice(t); confirmPortChoice(5);
              out.at29 = { rings: ringCount, ram: ramTimer };
              // 30 bits -> bought
              ringCount = 30; ramTimer = 0; t.via = 'bits'; openPortChoice(t); confirmPortChoice(5);
              out.at30 = { rings: ringCount, ram: ramTimer };
              // USB free
              ringCount = 0; ramTimer = 0;
              const t2 = { x: 500, w: 40, h: 64, used: true, via: 'usb', plug: 0, flash: 0, deny: 0 };
              openPortChoice(t2); confirmPortChoice(5);
              out.usbFree = { rings: ringCount, ram: ramTimer };
              // Auto-pick can choose ram when missing and when all held
              shieldActive = 1; magnetTimer = 600; speedBoostTimer = 480; pingTimer = 600; ramTimer = 0; cacheState = 'empty';
              out.autoMissingRam = portPowerupChoice();
              ramTimer = 10; // lowest remaining fraction
              out.autoLowestRam = portPowerupChoice();

              // Corruption popups at 0, 85, and 100
              const testFloorPop = (startC) => {
                resetWorld(0); beginRun();
                corrupts.length = 0; scorePopups.length = 0;
                const gy = world.groundY;
                corrupts.push({ x: 500, w: 80, seed: 1, spent: false });
                corruption = startC;
                player.x = 520; player.y = gy - player.height; player.onGround = true;
                updateTrackFeatures(groundSegments[0]);
                const pop = scorePopups.filter(p => p.text.includes('CORRUPTION')).pop();
                return { text: pop ? pop.text : null, after: Math.round(corruption) };
              };
              out.pop0 = testFloorPop(0);
              out.pop85 = testFloorPop(85);
              out.pop100 = testFloorPop(100);

              // Worm-half kill still removes 5
              corruption = 20;
              killEnemy('wormHalf', { x: 500, y: world.groundY - 20, width: 20, height: 20, dir: 1 });
              out.wormHalfAfter = Math.round(corruption * 10) / 10;
              return out;
            }""")
            check(4, 'RAM BOOST refused at 29, bought at 30, free with USB, included in auto-pick',
                  g4['at29'] == {'rings': 29, 'ram': 0}
                  and g4['at30'] == {'rings': 0, 'ram': 480}
                  and g4['usbFree'] == {'rings': 0, 'ram': 480}
                  and g4['autoMissingRam'] == 'ram' and g4['autoLowestRam'] == 'ram', g4)
            check(4, 'Corrupted floor popups at 0 (+20%), 85 (+15% MAX), 100 (CORRUPTION MAX); worm-half removes 5',
                  g4['pop0'] == {'text': '+20% CORRUPTION', 'after': 20}
                  and g4['pop85'] == {'text': '+15% CORRUPTION (MAX)', 'after': 100}
                  and g4['pop100'] == {'text': 'CORRUPTION MAX', 'after': 100}
                  and g4['wormHalfAfter'] == 15, g4)

            # ================================================================
            # GROUP 5: Files & cleaning (100 folders + 20k Endless + constructed staggered + floor fallback + slide no-clean)
            # ================================================================
            check(5, '100 folders + 20k Endless: zero files/hubs/normal files/cleaning areas under higher platforms or inside tunnels',
                  g_bulk['filesUnderHigherPlat'] == 0 and g_bulk['hubsUnderHigherPlat'] == 0 and g_bulk['normalUnderHigherPlat'] == 0
                  and g_bulk['filesInTunnel'] == 0 and g_bulk['fileFixStuck'] == 0
                  and g_endless['badFile'] == 0 and g_endless['badHub'] == 0 and g_endless['badNorm'] == 0,
                  {'bulk': {k: g_bulk[k] for k in ['filesUnderHigherPlat','hubsUnderHigherPlat','normalUnderHigherPlat','filesInTunnel','fileFixStuck','filesNearTunnelFlat']}, 'endless': g_endless})

            # Constructed staggered-platform case (matching measure/platform-file-cleaning.png: +160 at 7769, +240 ending at 7829) + floor fallback + runtime slide no-clean
            g5_rt = await pg.evaluate("""() => {
              const out = {};
              const setupBase = () => {
                gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                corrupts.length = 0; tunnels.length = 0; hills.length = 0; platforms.length = 0; chips.length = 0;
                cfiles.length = 0; fclusters.length = 0; pickups.length = 0; terminals.length = 0; fans.length = 0; checkpoints.length = 0;
                groundSegments.length = 0; groundSegments.push({ x: 0, width: 12000 });
                deathState.active = false; fadeState.active = false; lastGenX = 1e12; arenaX = 11000;
              };

              // 5a. Constructed staggered platforms (+160 at 7769 w=300, +240 ending at 7829 -> x=7589 w=240)
              setupBase();
              const gy = world.groundY;
              const pHigh = { x: 7589, w: 240, top: gy - 240, step: 3, role: 'single', group: null, rings: [] };
              const pLow = { x: 7769, w: 340, top: gy - 160, step: 2, role: 'single', group: null, rings: [], cluster: true };
              platforms.push(pHigh, pLow);
              const fBad = { x: 7809, st: 'corrupt', t: 0, ph: 0, plat: pLow, by: pLow.top };
              const cl = { x: 7869, by: pLow.top, plat: pLow, icon: 3, files: [
                { dx: -60, up: 0, f: fBad }, { dx: 0, up: 60, f: null }, { dx: 60, up: 0, f: null }
              ]};
              fBad.cl = cl; cfiles.push(fBad); fclusters.push(cl);
              fileFixInfo = null;
              fixFileClusters(false);
              out.staggered = {
                moved: fileFixInfo.moved, stuck: fileFixInfo.stuck.length,
                newFx: fBad.x, newClX: cl.x, onSamePlat: fBad.plat === pLow,
                clearOfHigh: fBad.x - 53 >= pHigh.x + pHigh.w
              };

              // Draw screenshot of staggered platforms with files moved!
              player.x = 7780; player.y = pLow.top - player.height; player.onGround = true; player.facing = 1;
              camera.x = 7520; camLift = 120;
              draw();

              // 5b. Case that needs relocation to the floor (low platform completely covered by a wider higher platform)
              setupBase();
              const pHigh2 = { x: 2400, w: 460, top: gy - 240, step: 3, role: 'single', group: null, rings: [] };
              const pLow2 = { x: 2500, w: 220, top: gy - 160, step: 2, role: 'single', group: null, rings: [], cluster: true };
              platforms.push(pHigh2, pLow2);
              const f2 = { x: 2610, st: 'corrupt', t: 0, ph: 0, plat: pLow2, by: pLow2.top };
              const cl2 = { x: 2610, by: pLow2.top, plat: pLow2, icon: 1, files: [
                { dx: 0, up: 0, f: f2 }, { dx: -50, up: 0, f: null }, { dx: 50, up: 0, f: null }
              ]};
              f2.cl = cl2; cfiles.push(f2); fclusters.push(cl2);
              fileFixInfo = null;
              fixFileClusters(false);
              out.toFloor = {
                moved: fileFixInfo.moved, stuck: fileFixInfo.stuck.length,
                nowOnFloor: !cl2.plat && !f2.plat && !pLow2.cluster,
                clearOfHigh: f2.x + 53 <= pHigh2.x || f2.x - 53 >= pHigh2.x + pHigh2.w
              };

              // 5c. Sliding L/R through a file on floor and on platform leaves it corrupted; touching without sliding cleans once
              const testSlideClean = (onPlat, dir) => {
                setupBase();
                const surfY = onPlat ? gy - 160 : gy;
                let plat = null;
                if (onPlat) { plat = { x: 1000, w: 500, top: surfY, step: 2, role: 'single', group: null, rings: [] }; platforms.push(plat); }
                const f = { x: 1250, st: 'corrupt', t: 0, ph: 0 };
                if (plat) { f.plat = plat; f.by = plat.top; }
                cfiles.push(f);
                player.x = dir > 0 ? 1180 : 1320;
                player.y = surfY - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = dir;
                startSlide();
                for (let i = 0; i < 18; i++) update();
                const afterSlide = f.st;
                // End slide & touch normally
                if (slide.active) endSlide();
                player.x = 1240; player.y = surfY - STAND_H; player.onGround = true;
                updateCorruptedFiles();
                const startedClean = f.st === 'repair';
                return { afterSlide, startedClean };
              };
              out.slideFloorR = testSlideClean(false, 1);
              out.slideFloorL = testSlideClean(false, -1);
              out.slidePlatR = testSlideClean(true, 1);
              out.slidePlatL = testSlideClean(true, -1);
              return out;
            }""")
            await pg.screenshot(path=f'{SHOTS}/staggered_files_moved.png')
            check(5, 'Constructed staggered platforms shifted clear; covered platform relocated to floor; slide never starts cleaning (floor & platform, L & R)',
                  g5_rt['staggered']['moved'] == 1 and g5_rt['staggered']['onSamePlat'] and g5_rt['staggered']['clearOfHigh']
                  and g5_rt['toFloor']['moved'] == 1 and g5_rt['toFloor']['nowOnFloor'] and g5_rt['toFloor']['clearOfHigh']
                  and all(g5_rt[k] == {'afterSlide': 'corrupt', 'startedClean': True} for k in ['slideFloorR','slideFloorL','slidePlatR','slidePlatL']),
                  g5_rt)

            # ================================================================
            # GROUP 6: Chips (100 folders counts & placement, runtime cooling/missing/perks/save-retry/next-folder)
            # ================================================================
            check(6, '100 folders: valid flat chip placement & >=1500 spacing, none in Endless, shortfalls reported',
                  len(g_bulk['chipShortfalls']) <= 5 and g_bulk['chipBadPlacement'] == 0 and g_bulk['chipBadSpacing'] == 0 and g_endless['chips'] == 0,
                  {'shortfalls': g_bulk['chipShortfalls'][:5], 'badPlace': g_bulk['chipBadPlacement'], 'badSpace': g_bulk['chipBadSpacing'], 'endless': g_endless['chips']})

            g6_rt = await pg.evaluate("""() => {
              const out = {};
              const setupChipRoom = (maidIdx) => {
                gameMode = 'folders'; selectedMaid = maidIdx; gameState = 'playing'; resetWorld(0); beginRun();
                patrollers.length = 0; brutes.length = 0; flyers.length = 0; worms.length = 0; spywares.length = 0;
                corrupts.length = 0; tunnels.length = 0; hills.length = 0; platforms.length = 0;
                cfiles.length = 0; fclusters.length = 0; pickups.length = 0; terminals.length = 0; fans.length = 0; checkpoints.length = 0;
                groundSegments.length = 0; groundSegments.push({ x: 0, width: 6000 });
                rings.length = 0; lastGenX = 1e12; arenaX = 5600;
                chips = [
                  { sx: 1000, cx: 1220, state: 'hot', flipT: 0 },
                  { sx: 2800, cx: 3020, state: 'hot', flipT: 0 }
                ];
                player.x = 900; player.y = world.groundY - STAND_H; player.height = STAND_H;
                player.onGround = true; player.facing = 1; score = 0; corruption = 40;
                if (slide.active) endSlide(); slide.cool = 0; resetRecoil();
              };

              // Running and jumping over switch do nothing
              setupChipRoom(0);
              player.x = 1030; updateChips();
              const afterRun = chips[0].state;
              player.y = world.groundY - STAND_H - 30; player.onGround = false; startSlide();
              updateChips();
              const afterJump = chips[0].state;

              // Sliding over switch on base floor cools once, +100 score, -10 corruption, does not increment squashed
              setupChipRoom(0);
              const sq0 = folderStats.squashed;
              player.x = 1010; startSlide();
              updateChips();
              const s1 = score, c1 = Math.round(corruption), st1 = chips[0].state, flip1 = chips[0].flipT;
              updateChips(); // second frame: no second reward
              out.cool = { afterRun, afterJump, st1, flip1, s1, s2: score, c1, c2: Math.round(corruption), sqSame: folderStats.squashed === sq0 };

              // Missed chip updates skip penalty for Mara (0), Aria (2), Tetsu (13) + worm halves + corrupted floor stays +20
              const maidIdxById = (id) => MAIDS.findIndex(m => m.id === id);
              const testSkip = (id) => {
                setupChipRoom(maidIdxById(id));
                const vals = [];
                for (let m = 0; m <= 2; m++) {
                  for (let i = 0; i < chips.length; i++) chips[i].state = i < m ? 'missed' : 'hot';
                  vals.push([currentSkipPenalty(false), currentSkipPenalty(true)]);
                }
                return vals;
              };
              out.skips = { mara: testSkip('mara'), aria: testSkip('aria'), tetsu: testSkip('gray') };

              // Passing chip right edge marks missed
              setupChipRoom(0);
              player.x = 1220 + 120;
              updateChips();
              out.missedOnPass = chips[0].state;

              // RETRY FROM SAVE restores chip states (cooled before save stays cooled; cooled after save reverts to hot)
              setupChipRoom(0);
              player.x = 1010; startSlide(); updateChips(); // chips[0] cooled before save
              if (slide.active) endSlide();
              const k = { x: 1600, active: false, spin: 0, snap: null, order: 0 };
              checkpoints.push(k);
              player.x = 1600; activateCkpt(k);
              // Cool chips[1] AFTER save
              player.x = 2810; slide.cool = 0; startSlide(); updateChips();
              const beforeRetry = chips.map(c => c.state);
              saveRetry();
              const afterRetry = chips.map(c => c.state);
              out.saveRetry = { beforeRetry, afterRetry };

              // Next folder resets M = 0
              setupFolder(1, takeCarry());
              out.nextFolderM = missedChipsCount();
              return out;
            }""")
            check(6, 'Chips: run/jump ignored, slide cools once (+100, -10 corr, not a kill), missed updates Mara/Aria/Tetsu & halves, save-retry restores, next folder resets',
                  g6_rt['cool'] == {'afterRun': 'hot', 'afterJump': 'hot', 'st1': 'cooled', 'flip1': 4, 's1': 100, 's2': 100, 'c1': 30, 'c2': 30, 'sqSame': True}
                  and g6_rt['skips']['mara'] == [[20, 10], [25, 12.5], [30, 15]]
                  and g6_rt['skips']['aria'] == [[16, 8], [21, 10.5], [26, 13]]
                  and g6_rt['skips']['tetsu'] == [[18, 9], [23, 11.5], [28, 14]]
                  and g6_rt['missedOnPass'] == 'missed'
                  and g6_rt['saveRetry'] == {'beforeRetry': ['cooled', 'cooled'], 'afterRetry': ['cooled', 'hot']}
                  and g6_rt['nextFolderM'] == 0, g6_rt)

            # Screenshots for Group 6: chip_hot.png, chip_cooled.png, chip_missed_hud.png
            await pg.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing';
              resetWorld(0); setupFolder(0, null); fadeState.active = false; fadeState.alpha = 0;
              const ch = chips[0];
              player.x = ch.sx - 90; player.y = world.groundY - STAND_H; player.height = STAND_H; player.onGround = true; player.facing = 1;
              camera.x = Math.max(0, ch.sx - 180); camLift = 0; corruption = 20;
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/chip_hot.png')

            await pg.evaluate("""() => {
              const ch = chips[0];
              ch.state = 'cooled'; ch.flipT = 0;
              player.x = ch.sx + 90; player.facing = 1;
              camera.x = Math.max(0, ch.sx - 180);
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/chip_cooled.png')

            await pg.evaluate("""() => {
              const ch = chips[0];
              ch.state = 'missed'; ch.flipT = 0;
              player.x = ch.cx + 150; player.facing = 1;
              camera.x = Math.max(0, ch.sx - 120);
              corruption = 40;
              draw();
            }""")
            await pg.screenshot(path=f'{SHOTS}/chip_missed_hud.png')

            await ctx.close()
            await browser.close()
    finally:
        srv.terminate()
        srv.wait()

    if errs:
        print("PAGE ERRORS:", errs, flush=True)
    print("\n=== SUMMARY ===", flush=True)
    total_pass = total_all = 0
    for g in sorted(GROUPS):
        p_cnt = sum(1 for _, ok, _ in GROUPS[g] if ok)
        a_cnt = len(GROUPS[g])
        total_pass += p_cnt; total_all += a_cnt
        print(f"Group {g}: {p_cnt}/{a_cnt} PASS", flush=True)
    print(f"TOTAL: {total_pass}/{total_all} PASS, pageErrors={len(errs)}", flush=True)
    sys.exit(0 if total_pass == total_all and not errs else 1)

if __name__ == '__main__':
    asyncio.run(main())
