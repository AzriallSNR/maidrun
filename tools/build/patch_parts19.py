# ============================================================
# patch_parts19.py - round 19: folder levels + bosses (main mode), Endless kept as an option
# ============================================================

def insert_after_once(marker, new):
    global s
    assert s.count(marker) == 1, ('insert_after_once', marker[:60], s.count(marker))
    i = s.index(marker) + len(marker)
    s = s[:i] + new + s[i:]

R19_STATE = r'''
    // ============================================================
    // ROUND 19: folder levels + bosses (main mode). Endless is kept as a title-screen option.
    // ============================================================
    const FOLDERS = [   // tunable: len = folder length in world units before the boss arena; the rest feed the existing generator + fairness rules
      { id: 'desktop',   name: 'Desktop',       short: 'Desk',  len: 8000,  pat: 0.24, bru: 0.10, fly: 0.08, spd: 0.85, gapChance: 0.28, minGap: 80, maxGap: 150,
        trapStart: 2600, trapBase: 0.16, trapAdd: 0.00, pickupStart: 1200, termStart: 1800, termEvery: 4500, col: '#4fc3ff', floor: '#3fa9ff', sky: ['#05122a', '#0a2148', '#0e1e3a'] },
      { id: 'downloads', name: 'Downloads',     short: 'Down',  len: 9000,  pat: 0.30, bru: 0.16, fly: 0.14, spd: 1.00, gapChance: 0.33, minGap: 80, maxGap: 170,
        trapStart: 1800, trapBase: 0.20, trapAdd: 0.04, pickupStart: 1200, termStart: 1800, termEvery: 4500, col: '#2ee59d', floor: '#22c98a', sky: ['#03170e', '#08291c', '#0d2820'] },
      { id: 'documents', name: 'Documents',     short: 'Docs',  len: 10000, pat: 0.37, bru: 0.22, fly: 0.20, spd: 1.10, gapChance: 0.36, minGap: 85, maxGap: 185,
        trapStart: 1500, trapBase: 0.22, trapAdd: 0.07, pickupStart: 1200, termStart: 1800, termEvery: 4300, col: '#ffb347', floor: '#ffa62b', sky: ['#1a1003', '#2e1e07', '#2a1c0f'] },
      { id: 'progfiles', name: 'Program Files', short: 'Prog',  len: 11000, pat: 0.43, bru: 0.27, fly: 0.25, spd: 1.20, gapChance: 0.39, minGap: 90, maxGap: 195,
        trapStart: 1200, trapBase: 0.24, trapAdd: 0.10, pickupStart: 1200, termStart: 1800, termEvery: 4200, col: '#b46bff', floor: '#9b59ff', sky: ['#11052a', '#210f49', '#1d1137'] },
      { id: 'system32',  name: 'System32',      short: 'Sys32', len: 12000, pat: 0.50, bru: 0.32, fly: 0.30, spd: 1.30, gapChance: 0.42, minGap: 95, maxGap: 200,
        trapStart: 1200, trapBase: 0.26, trapAdd: 0.13, pickupStart: 1200, termStart: 1800, termEvery: 4200, col: '#ff3b5c', floor: '#ff2b4a', sky: ['#1c0307', '#33060e', '#2a0911'] }
    ];
    const BOSSES = [    // patterns escalate per folder; every one is telegraphed and dodgeable without power-ups
      { name: 'ADWARE.EXE',    hp: 10, tele: 54, idle: 80, dashSpd: 8,   lobN: 2, waveSpd: 4.5, shocks: 1, pats: ['dash', 'lob'],                   col: '#4fc3ff', enrage: false },
      { name: 'TROJAN.EXE',    hp: 14, tele: 50, idle: 70, dashSpd: 9,   lobN: 3, waveSpd: 5,   shocks: 1, pats: ['dash', 'lob', 'shock'],          col: '#2ee59d', enrage: false },
      { name: 'MACRO.DOCM',    hp: 18, tele: 46, idle: 62, dashSpd: 9.5, lobN: 3, waveSpd: 5,   shocks: 1, pats: ['dash', 'spawn', 'lob'],          col: '#ffb347', enrage: false },
      { name: 'ROOTKIT.DLL',   hp: 22, tele: 42, idle: 55, dashSpd: 10,  lobN: 3, waveSpd: 5.5, shocks: 2, pats: ['dash', 'shock', 'lob'],          col: '#b46bff', enrage: false },
      { name: 'MEGAVIRUS.SYS', hp: 30, tele: 38, idle: 48, dashSpd: 11,  lobN: 4, waveSpd: 6,   shocks: 2, pats: ['dash', 'lob', 'shock', 'spawn'], col: '#ff3b5c', enrage: true }
    ];
    const ARENA_W = 960, ARENA_EXTRA = 400;                 // arena = one locked screen (+ off-screen floor to the right)
    const BOSS_W = 100, BOSS_H = 92, BOSS_DRAW = 150;       // boss hitbox / sprite size
    const BOSS_SCORE = 1000, BOSS_BITS_BASE = 30, BOSS_BITS_STEP = 10, VICTORY_BONUS = 25000;
    const BOSS_STOMP_DMG = 2, BOSS_PUNCH_DMG = 1, BOSS_SHOT_DMG = 2, BOSS_FIREWALL_DMG = 3, BOSS_INV = 14;
    const DASH_SAFE = 170, DASH_MAX = 520, DASH_MIN_ROOM = 150, STUN_FRAMES = 50;
    const LOB_FLIGHT = 48, LOB_W = 56, LOB_SPREAD = 150, LOB_BLAST_T = 14, LOB_BLAST_H = 34, LOB_G = 0.4;
    const WAVE_W = 26, WAVE_H = 22, SHOCK_JUMP_V = -11, SHOCK_G = 0.5, SPAWN_MAX = 4;
    const FOLDER_CARD = 170, BOSS_ENRAGE_TELE = 0.85, BOSS_MIN_TELE = 32;
    let gameMode = (function () { try { return localStorage.getItem('maidrunMode') === 'endless' ? 'endless' : 'folders'; } catch (e) { return 'folders'; } })();
    let titleMode = gameMode;
    let folderIdx = 0, arenaX = 0, arenaLocked = false, exitOpen = false, boss = null, bossShots = [], bossBlasts = [], bossWaves = [], bossPieces = [];
    let folderEntry = null, folderStats = null, folderCard = 0, runId = '', runRetries = 0, folderOverlayOpen = false, runVictory = false, runTotals = null;
    const runRecIds = {};
    function inFolders() { return gameMode === 'folders'; }
    function curFolder() { return FOLDERS[Math.max(0, Math.min(folderIdx, FOLDERS.length - 1))]; }
    function bossDef() { return BOSSES[Math.max(0, Math.min(folderIdx, BOSSES.length - 1))]; }
    let endlessLvCache = null;
    function LV() {
      if (inFolders()) return curFolder();
      if (!endlessLvCache) endlessLvCache = { pat: 0.30, bru: 0.20, fly: 0.18, spd: 1, gapChance: GAP_CHANCE, minGap: MIN_GAP, maxGap: MAX_GAP,
        trapStart: TRAP_START_X, trapBase: 0.20, pickupStart: PICKUP_START_X, termStart: TERMINAL_START_X, termEvery: 9000 };
      return endlessLvCache;
    }
    function folderFinale(segX, segW) { return inFolders() && segX + segW + 400 > curFolder().len; }   // last stretch before the arena door stays trap-free
    function trapAdd(segX) { return inFolders() ? curFolder().trapAdd + Math.min(bitEra, 6) * 0.01 : trapRamp(segX); }
    function folderPath(i) {
      const u = getPlayerName() || 'Master';
      return ['C:\\Users\\' + u + '\\Desktop', 'C:\\Users\\' + u + '\\Downloads', 'C:\\Users\\' + u + '\\Documents', 'C:\\Program Files', 'C:\\Windows\\System32'][i] || '';
    }
    function reachText(r) {
      if (r && r.mode === 'folders') { const l = +r.level || 1; return l >= 6 ? '\u2605 ALL' : (FOLDERS[l - 1] || FOLDERS[0]).short; }
      return (r && r.dist != null) ? r.dist + 'm' : '\u2014';
    }
    function setTitleMode(m) { titleMode = m === 'endless' ? 'endless' : 'folders'; try { localStorage.setItem('maidrunMode', titleMode); } catch (e) {} }
    function bossAlive() { return !!boss && boss.state !== 'dying' && boss.state !== 'dead' && boss.state !== 'enter'; }
    function retryAvailable() { return inFolders() && !!folderEntry && !runVictory && folderIdx >= 1; }
'''
insert_after_once('    const glitchBufs = [];\n', R19_STATE)

# ---- generator: level parameters ----
rep("      const viewRight = camera.x + VIEW_W + 800;\n      while (lastGenX < viewRight) {\n",
    "      const viewRight = inFolders() ? 1e11 : camera.x + VIEW_W + 800;     // round 19: a folder is generated whole, up to its boss arena\n      const L = LV();\n      while (lastGenX < viewRight) {\n        if (inFolders() && lastGenX >= curFolder().len) { buildArena(lastGenX); break; }\n")
rep("        if (!safeZone && !feat && segW > 250 && Math.random() < 0.30) {", "        if (!safeZone && !feat && segW > 250 && Math.random() < L.pat) {")
rep("        if (!safeZone && !feat && segW > 380 && Math.random() < 0.20) {", "        if (!safeZone && !feat && segW > 380 && Math.random() < L.bru) {")
rep("        if (genCount > 5 && !feat && segW > 260 && Math.random() < 0.18) {", "        if (genCount > 5 && !feat && segW > 260 && Math.random() < L.fly) {")
rep("            speed: 1.5 + Math.random() * 2.0,", "            speed: (1.5 + Math.random() * 2.0) * L.spd,", 2)
rep("speed: 1.2 + Math.random() * 1.2,", "speed: (1.2 + Math.random() * 1.2) * L.spd,")
rep("        if (Math.random() < GAP_CHANCE) {\n          const gap = MIN_GAP + Math.random() * (MAX_GAP - MIN_GAP);",
    "        if (Math.random() < L.gapChance) {\n          const gap = L.minGap + Math.random() * (L.maxGap - L.minGap);")
rep("segX >= TRAP_START_X && (feat === null || feat === 'calm') && bridgeBlock <= 0 && gap >= 110 && Math.random() < 0.30 + trapRamp(segX)",
    "segX >= L.trapStart && !(inFolders() && segX + segW + gap + 700 > curFolder().len) && (feat === null || feat === 'calm') && bridgeBlock <= 0 && gap >= 110 && Math.random() < 0.30 + trapAdd(segX)")
rep("if (segX >= TERMINAL_START_X && segW >= 360 && (Math.random() < 0.07 || segX - lastTerminalX > 9000))",
    "if (segX >= LV().termStart && segW >= 360 && (Math.random() < 0.07 || segX - lastTerminalX > LV().termEvery))")
rep("      if (segX >= TRAP_START_X && Math.random() < 0.20 + trapRamp(segX)) {", "      if (segX >= LV().trapStart && Math.random() < LV().trapBase + trapAdd(segX)) {")
rep("      if (featCooldown > 0) { featCooldown--; return 'calm'; }\n", "      if (featCooldown > 0) { featCooldown--; return 'calm'; }\n      if (folderFinale(segX, segW)) return null;          // round 19: quiet run-up to the boss arena\n")
rep("trackFeaturesOn && segX >= PICKUP_START_X &&", "trackFeaturesOn && segX >= LV().pickupStart &&")

# ---- resetWorld: clear boss state ----
rep("      lastGenX = Math.max(0, seedX - 200);\n    }\n",
    "      boss = null; bossShots = []; bossBlasts = []; bossWaves = []; bossPieces = []; arenaLocked = false; exitOpen = false; arenaX = 0;   // round 19\n      lastGenX = Math.max(0, seedX - 200);\n    }\n")

# ---- camera lock in the arena ----
rep("      camera.x = Math.max(0, targetCamX);\n", "      camera.x = Math.max(0, targetCamX);\n      if (arenaLocked) camera.x = arenaX;                // round 19: boss arena = one locked screen\n")

# ---- stats hooks ----
rep("      spawnBitBurst(kind, e);\n", "      spawnBitBurst(kind, e);\n      if (folderStats) folderStats.squashed++;           // round 19\n")
rep("            v.skipped = true;", "            v.skipped = true; if (folderStats) folderStats.skipped++;")
rep("      updateRunExtras();", "      updateRunExtras();\n      updateFolderMode();                                 // round 19: folder progress, arena + boss")

# ---- shots target the boss ----
rep("      for (const f of flyers) consider(f, 'flyer');\n      return nearest;",
    "      for (const f of flyers) consider(f, 'flyer');\n      if (bossAlive() && arenaLocked) consider(boss, 'boss');\n      return nearest;")
rep("if (patrollers.includes(t) || brutes.includes(t) || flyers.includes(t)) {", "if (patrollers.includes(t) || brutes.includes(t) || flyers.includes(t) || (t === boss && bossAlive())) {")
rep("        // Check hit enemy\n",
    "        if (bossAlive() && h.x > boss.x && h.x < boss.x + boss.width && h.y > boss.y && h.y < boss.y + boss.height) {   // round 19: shots hurt the boss\n          damageBoss(BOSS_SHOT_DMG, 'shot', h.x, h.y); homingRings.splice(i, 1); continue;\n        }\n        // Check hit enemy\n")

# ---- run start / folder setup hooks ----
rep("      camera.stretch = 1;\n      resetWorld(0);\n      generateWorld();\n    }\n",
    "      camera.stretch = 1;\n      resetWorld(0);\n      if (inFolders()) beginRun();                       // round 19: a fresh run starts in Desktop\n      generateWorld();\n    }\n")
rep("      gameState = 'playing';\n      resetWorld(0);\n      generateWorld();\n      fadeState.active = true;\n      fadeState.phase = 'out';",
    "      gameState = 'playing';\n      gameMode = titleMode;                               // round 19: mode chosen on the title screen\n      resetWorld(0);\n      if (inFolders()) beginRun();\n      generateWorld();\n      fadeState.active = true;\n      fadeState.phase = 'out';")

# ---- pause key must not unpause under the folder overlay ----
rep("!deathState.active && document.getElementById('scoreOverlay').style.display !== 'block') {",
    "!deathState.active && !folderOverlayOpen && document.getElementById('scoreOverlay').style.display !== 'block') {")
rep("      if (gamePaused && document.getElementById('scoreOverlay').style.display !== 'block') {",
    "      if (gamePaused && !folderOverlayOpen && document.getElementById('scoreOverlay').style.display !== 'block') {")

# ---- sky / floor / world layer / HUD ----
rep("      grad.addColorStop(0, '#070720');\n      grad.addColorStop(0.4, '#0d1035');\n      grad.addColorStop(1, '#151530');",
    "      const skyC = (inFolders() && gameState === 'playing') ? curFolder().sky : ['#070720', '#0d1035', '#151530'];   // round 19: folder sky\n      grad.addColorStop(0, skyC[0]);\n      grad.addColorStop(0.4, skyC[1]);\n      grad.addColorStop(1, skyC[2]);")
rep("      drawCorrupts();\n      drawTerminals();", "      drawFolderFloor();                                  // round 19: folder floor tint + accent\n      drawCorrupts();\n      drawTerminals();")
rep("      // --- Character ---\n", "      drawArenaWorld(drawSpriteTinted);                   // round 19: arena walls, exit, boss + attacks\n      // --- Character ---\n")
rep("      drawBitCounter();\n      drawCorruptionMeter();\n      drawUsbHud();\n", "      drawBitCounter();\n      drawCorruptionMeter();\n      drawUsbHud();\n      drawFolderHud();                                    // round 19\n")

# ---- title screen: FOLDERS / ENDLESS ----
rep("      drawTitleButton(TITLE_BTN_X, TITLE_START_Y, TITLE_BTN_W, TITLE_BTN_H, 'START', '#00d4ff');\n", "      drawModeButtons();                                  // round 19: FOLDERS | ENDLESS (replaces START)\n")
rep("      ctx.fillText('\\u2014 a maid\\u2019s endless run \\u2014', MENU_W / 2, 205);", "      ctx.fillText('\\u2014 five folders, five bosses \\u00b7 or run forever \\u2014', MENU_W / 2, 205);")
rep("      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat) { e.preventDefault(); openNameEdit(); return; }",
    "      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat) { e.preventDefault(); openNameEdit(); return; }\n      if (gameState === 'title' && (e.key === 'ArrowLeft' || e.key === 'ArrowRight' || e.key === 'a' || e.key === 'd' || e.key === 'A' || e.key === 'D')) { e.preventDefault(); setTitleMode(titleMode === 'folders' ? 'endless' : 'folders'); SFX.menuBlip(); return; }")
rep("      if (my < 32 && mx > MENU_W - 300) { SFX.menuBlip(); openNameEdit(); return; }\n",
    "      if (my < 32 && mx > MENU_W - 300) { SFX.menuBlip(); openNameEdit(); return; }\n      { const mb = titleModeHit(mx, my); if (mb) { setTitleMode(mb); startFromTitle('click-mode'); return; } }\n")

# ---- records / leaderboard ----
rep("score: run.score | 0, bits: run.bits | 0, dist: run.dist | 0, level: 1,",
    "score: run.score | 0, bits: run.bits | 0, dist: run.dist | 0, level: run.level == null ? 1 : run.level | 0, mode: run.mode || 'endless', retries: run.retries | 0, run: run.run || '',")
rep("return { v: 2, id: Date.now().toString(36) + Math.random().toString(36).slice(2, 8), name:",
    "return { v: 2, id: (run.run && runRecIds[run.run]) || (runRecIds[run.run || '-'] = Date.now().toString(36) + Math.random().toString(36).slice(2, 8)), name:")
rep("level: r.level || 1, maid: r.maid || '',", "level: r.level == null ? 1 : +r.level, mode: r.mode === 'folders' ? 'folders' : 'endless', retries: +r.retries || 0, run: r.run || '', maid: r.maid || '',")
rep("        const local = lbRead(LB_KEY).map(lbNormalise);\n        local.push(rec); local.sort(lbSort);",
    "        let local = lbRead(LB_KEY).map(lbNormalise);\n        const same = local.find(r => r.id === rec.id);      // round 19: one row per run (Retry folder re-submits under the same id)\n        if (same && same.score >= rec.score) return same;\n        local = local.filter(r => r.id !== rec.id);\n        local.push(rec); local.sort(lbSort);")
rep("      const cells = head ? ['#', 'NAME', 'SCORE', 'BITS', 'DIST'] :\n        [rank, escapeHtml(r.name), String(r.score), r.bits == null ? dash : String(r.bits), r.dist == null ? dash : r.dist + 'm'];",
    "      const cells = head ? ['#', 'NAME', 'SCORE', 'BITS', 'REACHED'] :\n        [rank, escapeHtml(r.name) + (r.retries > 0 ? ' <span class=\"lbRetry\" title=\"used Retry folder\" style=\"color:#ffb347;\">\\u21BA</span>' : ''), String(r.score), r.bits == null ? dash : String(r.bits), reachText(r)];")
rep("statBox('DISTANCE', run.dist + 'm', '#7df9ff')", "(run.mode === 'folders' ? statBox('FOLDER', reachText(run), '#7df9ff') : statBox('DISTANCE', run.dist + 'm', '#7df9ff'))")
rep("document.getElementById('lbHeading').textContent = rank === 0 ? '\\u2605 NEW HIGH SCORE \\u2605' : 'SYSTEM CRASH';",
    "document.getElementById('lbHeading').textContent = run.victory ? '\\u2605 SYSTEM CLEAN \\u2605' : rank === 0 ? '\\u2605 NEW HIGH SCORE \\u2605' : 'SYSTEM CRASH';")
rep("      lastRun = { score: pts, bits: bitsTotal, dist: runDist(), id: null };\n      const name = getPlayerName();",
    "      lastRun = runRecord(pts);\n      const name = getPlayerName();")
rep("      if (!lastRun) lastRun = { score: pts, bits: bitsTotal, dist: runDist(), id: null };", "      if (!lastRun) lastRun = runRecord(pts);")

# ---- game-over card: third button "Retry folder" ----
RETRY_BTN = '\n              <button id="goRetryBtn" class="goChoice" data-i="2" style="display:none; background:#0d1117; color:#ffb347; border:3px solid #ffb347; border-radius:6px; padding:10px 22px; font-size:18px; cursor:pointer; font-family:monospace; min-width:170px;">&#8634; Retry folder<br><span style="font-size:12px; color:#8899aa;">F &middot; from folder start</span></button>'
_i = s.index('<button id="goChangeMaidBtn"'); _j = s.index('</button>', _i) + len('</button>')
s = s[:_j] + RETRY_BTN + s[_j:]
rep("R restart &middot; M change maid</div>", "R restart &middot; M change maid &middot; F retry folder</div>")
repblock("    function setGoChoice(i) {", "    function showGameOverChoices(pts) {", r'''    function setGoChoice(i) {
      const n = retryAvailable() ? 3 : 2;                  // round 19: third choice "Retry folder" when available
      goChoiceIndex = ((i % n) + n) % n;
      const glow = ['#00d4ff', '#ff66cc', '#ffb347'], bg = ['#0b2a36', '#3a1430', '#36260b'];
      const btns = document.querySelectorAll('#gameOverChoices .goChoice');
      btns.forEach((b, k) => {
        const on = k === goChoiceIndex;
        b.style.boxShadow = on ? '0 0 0 3px #fff8, 0 0 18px ' + glow[k] : 'none';
        b.style.background = on ? bg[k] : '#0d1117';
        b.style.transform = on ? 'scale(1.05)' : 'none';
      });
    }
''')
rep("      document.getElementById('gameOverChoices').style.display = 'block';\n      setGoChoice(0);",
    "      document.getElementById('gameOverChoices').style.display = 'block';\n      { const three = retryAvailable(); document.getElementById('goRetryBtn').style.display = three ? '' : 'none';\n        document.querySelectorAll('#gameOverChoices .goChoice').forEach(b => { b.style.minWidth = three ? '0' : '170px'; b.style.padding = three ? '8px 9px' : '10px 22px'; b.style.fontSize = three ? '14px' : '18px';\n          const sub = b.querySelector('span'); if (sub) sub.style.fontSize = three ? '10px' : '12px'; }); }\n      setGoChoice(0);")
rep("    function gameOverConfirm() { if (goChoiceIndex === 0) gameOverRestart(); else gameOverChangeMaid(); }",
    "    function gameOverConfirm() { if (goChoiceIndex === 0) gameOverRestart(); else if (goChoiceIndex === 2) gameOverRetry(); else gameOverChangeMaid(); }")
rep("      else if (k === 'm' || k === 'M') gameOverChangeMaid();\n", "      else if (k === 'm' || k === 'M') gameOverChangeMaid();\n      else if ((k === 'f' || k === 'F') && retryAvailable()) gameOverRetry();\n")
rep("      document.getElementById('goRestartBtn').addEventListener('click', gameOverRestart);\n",
    "      document.getElementById('goRestartBtn').addEventListener('click', gameOverRestart);\n      document.getElementById('goRetryBtn').addEventListener('click', gameOverRetry);\n      document.getElementById('foContinue').addEventListener('click', continueFromFolderOverlay);\n")

# ---- folder stats / victory overlay (DOM) ----
FOLDER_OVERLAY = r'''<div id="folderOverlay" style="display:none; position:absolute; left:0; top:0; width:100%; height:100%; background:rgba(8,10,18,0.90); z-index:11; font-family:monospace; color:#f5f6fa;">
      <div id="foBox" style="position:absolute; left:50%; top:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:540px; text-align:center; border:3px solid #00d4ff; background:#0d1117; padding:22px 26px; box-shadow:0 0 30px rgba(0,212,255,0.25);">
        <div id="foKicker" style="font-size:12px; letter-spacing:3px; color:#8899aa;"></div>
        <h2 id="foTitle" style="margin:6px 0 2px; font-size:30px; letter-spacing:2px;"></h2>
        <div id="foPath" style="font-size:13px; color:#8899aa; margin-bottom:14px;"></div>
        <div id="foStats" style="text-align:left; font-size:16px; line-height:1.75;"></div>
        <button id="foContinue" style="margin-top:16px; background:#0b2a36; color:#00d4ff; border:3px solid #00d4ff; border-radius:6px; padding:10px 30px; font-size:18px; cursor:pointer; font-family:monospace;">Continue &#9654;</button>
        <div style="color:#667; font-size:12px; margin-top:8px;">ENTER / SPACE continue</div>
      </div>
    </div>
    '''
_k = s.index('<div id="scoreOverlay"')
s = s[:_k] + FOLDER_OVERLAY + s[_k:]

R19_FUNCS = r'''
    // ============================================================
    // ROUND 19: folder flow, arena, boss
    // ============================================================
    function runRecord(pts) {
      return { score: pts, bits: bitsTotal, dist: runDist(), id: null, mode: gameMode, level: inFolders() ? (runVictory ? 6 : folderIdx + 1) : 0,
               retries: inFolders() ? runRetries : 0, run: inFolders() ? runId : '', victory: inFolders() && runVictory };
    }
    function takeCarry() { return { score, ringCount, bitsTotal, bitEra, milestoneLog: milestoneLog.slice(), shieldActive, usbCount }; }
    function beginRun() {
      runId = Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
      runRetries = 0; runVictory = false; score = 0;
      runTotals = { frames: 0, squashed: 0, skipped: 0 };
      setupFolder(0, null);
    }
    function setupFolder(i, carry) {
      folderIdx = i; arenaLocked = false; exitOpen = false; boss = null; arenaX = 0;
      if (carry) {
        score = carry.score; ringCount = carry.ringCount; bitsTotal = carry.bitsTotal; bitEra = carry.bitEra;
        milestoneLog = carry.milestoneLog.slice(); shieldActive = carry.shieldActive; usbCount = carry.usbCount;
      }
      corruption = 0; corruptDrain = 0;                    // corruption resets per folder; score + bits carry over
      folderEntry = takeCarry();
      folderStats = { frames: 0, bits0: bitsTotal, score0: score, squashed: 0, skipped: 0, corrPeak: 0 };
      folderCard = FOLDER_CARD;
      lastGenX = 0;
      generateWorld();
    }
    function buildArena(x) {
      arenaX = x;
      groundSegments.push({ x: arenaX, width: ARENA_W + ARENA_EXTRA, arena: true });
      lastGenX = 1e12;
    }
    function placePlayerAtSpawn() {
      player.x = SPAWN_X; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0;
      player.onGround = true; player.facing = 1; player.glowTimer = 0; prevOnGround = true;
      camera.x = 0; camera.stretch = 1;
    }
    function freshFolderStart(idx, carry) {
      releaseAllKeys();
      attackState.active = false; attackState.timer = 0;
      placePlayerAtSpawn();
      resetWorld(0);
      setupFolder(idx, carry);
      fadeState.active = true; fadeState.phase = 'in'; fadeState.alpha = 1; fadeState.rate = RESTART_FADE_RATE;
    }
    function nextFolder() {
      const carry = takeCarry();
      folderOverlayOpen = false;
      document.getElementById('folderOverlay').style.display = 'none';
      gamePaused = false;
      freshFolderStart(folderIdx + 1, carry);
    }
    function retryFolder() {
      const carry = folderEntry, idx = folderIdx;
      closeGameOverChoices(); closeNameEdit(false);
      document.getElementById('scoreOverlay').style.display = 'none';
      gamePaused = false;
      deathState.active = false; deathState.pieces = []; deathState.digits = [];
      pendingScore = 0; lastRun = null;
      runRetries++;
      freshFolderStart(idx, carry);                      // score back to its value on entering this folder
    }
    function gameOverRetry() {
      if (!gameOverChoicesOpen || !retryAvailable()) return;
      SFX.menuBlip();
      retryFolder();
    }
    function exitRect() { return { x: arenaX + ARENA_W - 128, y: world.groundY - 74, w: 70, h: 74 }; }
    function exitHitRect() { const e = exitRect(); return { x: e.x, y: e.y - 60, w: arenaX + ARENA_W - e.x, h: e.h + 60 }; }   // icon to the wall: she can't slip past it
    function rectHit(a, b) { return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y; }
    function maidBox() { return { x: player.x, y: player.y, w: player.width, h: player.height }; }
    function updateFolderMode() {
      if (!inFolders() || !folderStats || deathState.active) return;
      folderStats.frames++;
      if (corruption > folderStats.corrPeak) folderStats.corrPeak = corruption;
      if (folderCard > 0) folderCard--;
      if (!arenaLocked && arenaX > 0 && player.x - VIEW_W * 0.30 >= arenaX && player.x < arenaX + ARENA_W &&
          groundSegments.some(g => g.arena && g.x === arenaX)) { arenaLocked = true; camera.x = arenaX; spawnBoss(); }
      if (!arenaLocked) return;
      const lo = arenaX + 6, hi = arenaX + ARENA_W - player.width - 6;
      if (player.x < lo) { player.x = lo; if (player.velX < 0) player.velX = 0; }
      if (player.x > hi) { player.x = hi; if (player.velX > 0) player.velX = 0; }
      camera.x = arenaX;
      updateBoss();
      if (exitOpen && !deathState.active && rectHit(maidBox(), exitHitRect())) folderClear();
    }
    function spawnBoss() {
      const d = bossDef();
      boss = { x: arenaX + ARENA_W - 300, y: -BOSS_H - 60, width: BOSS_W, height: BOSS_H, vy: 0, hp: d.hp, maxHp: d.hp, state: 'enter', t: 0,
               pat: '', pi: -1, dir: -1, flash: 0, inv: 0, dashTo: 0, shocksLeft: 0, next: '', enraged: false, deadT: 0, punchUsed: true, lastAtk: false,
               prevFeet: player.y + player.height, patsDone: 0, hits: { stomp: 0, punch: 0, shot: 0, firewall: 0 } };
      bossShots = []; bossBlasts = []; bossWaves = []; bossPieces = [];
      SFX.overclock();
    }
    function bossTele() { const d = bossDef(); return Math.max(BOSS_MIN_TELE, d.tele * (boss.enraged ? BOSS_ENRAGE_TELE : 1)); }
    function maidCX() { return player.x + player.width / 2; }
    function dashPlan(b) {      // returns end x for the boss (left edge) or null when there is not enough room for a fair dash
      const dir = maidCX() >= b.x + b.width / 2 ? 1 : -1;
      const wallL = arenaX, wallR = arenaX + ARENA_W;
      let end;
      if (dir > 0) {
        const limit = wallR - DASH_SAFE - b.width;          // her safe pocket by the wall stays >= DASH_SAFE wide
        end = Math.min(limit, b.x + DASH_MAX, maidCX() + 140 - b.width);
        end = Math.max(end, Math.min(limit, b.x + DASH_MIN_ROOM));
        if (end - b.x < DASH_MIN_ROOM) return null;
      } else {
        const limit = wallL + DASH_SAFE;
        end = Math.max(limit, b.x - DASH_MAX, maidCX() - 140);
        end = Math.min(end, Math.max(limit, b.x - DASH_MIN_ROOM));
        if (b.x - end < DASH_MIN_ROOM) return null;
      }
      return { dir, end };
    }
    function arenaBugs() { return patrollers.filter(p => p.x >= arenaX && p.x < arenaX + ARENA_W).length; }
    function startBossPattern(b) {
      const d = bossDef();
      for (let tries = 0; tries < d.pats.length; tries++) {
        b.pi = (b.pi + 1) % d.pats.length;
        const p = d.pats[b.pi];
        if (p === 'dash') { const plan = dashPlan(b); if (!plan) continue; b.dir = plan.dir; b.dashTo = plan.end; }
        if (p === 'spawn' && arenaBugs() > SPAWN_MAX - 2) continue;
        b.pat = p; b.state = 'tele'; b.t = bossTele();
        return;
      }
      b.pat = 'lob'; b.state = 'tele'; b.t = bossTele();     // fallback: lob always fits
    }
    function bossAct(b) {
      const d = bossDef(), gy = world.groundY;
      if (b.pat === 'dash') { b.state = 'dash'; SFX.castCharge && SFX.castCharge(); }
      else if (b.pat === 'lob') {
        const m = Math.max(arenaX + 40, Math.min(arenaX + ARENA_W - 40, maidCX()));
        const xs = [m];
        for (let k = 1; xs.length < d.lobN && k < 8; k++) {
          const off = Math.ceil(k / 2) * LOB_SPREAD * (k % 2 ? 1 : -1), x = m + off;
          if (x >= arenaX + 40 && x <= arenaX + ARENA_W - 40) xs.push(x);
        }
        const sx = b.x + b.width / 2, sy = b.y + 18;
        for (const tx of xs) {
          bossShots.push({ x: sx, y: sy, vx: (tx - sx) / LOB_FLIGHT, vy: ((gy - 9) - sy - 0.5 * LOB_G * LOB_FLIGHT * LOB_FLIGHT) / LOB_FLIGHT, tx, t: 0 });
        }
        b.state = 'rest'; b.t = LOB_FLIGHT + 14; b.next = 'idle';
        SFX.shoot && SFX.shoot();
      } else if (b.pat === 'shock') { b.vy = SHOCK_JUMP_V; b.state = 'jump'; b.shocksLeft = d.shocks; }
      else if (b.pat === 'spawn') {
        for (const side of [-1, 1]) {
          if (arenaBugs() >= SPAWN_MAX) break;
          const x = side < 0 ? b.x - 40 : b.x + b.width + 10;
          if (x < arenaX + 30 || x > arenaX + ARENA_W - 60 || Math.abs(x + 15 - maidCX()) < 130) continue;
          patrollers.push({ x, y: gy - 30, width: 30, height: 30, minX: arenaX + 20, maxX: arenaX + ARENA_W - 20, speed: 1.4 + 0.15 * folderIdx, dir: side, boss: true });
          fxBursts.push({ kind: 'glitch', x: x + 15, y: gy - 15, w: 50, h: 44, t: 10, max: 10 });
        }
        b.state = 'rest'; b.t = 34; b.next = 'idle';
      }
    }
    function bossLand(b) {
      const d = bossDef(), gy = world.groundY;
      b.y = gy - b.height; b.vy = 0;
      shakeTimer = 10; shakeMag = 5; SFX.impact();
      bossWaves.push({ x: b.x - WAVE_W, dir: -1, spd: d.waveSpd });
      bossWaves.push({ x: b.x + b.width, dir: 1, spd: d.waveSpd });
      b.shocksLeft--;
      if (b.shocksLeft > 0) { b.state = 'rest'; b.t = 30; b.next = 'jump'; }
      else { b.state = 'stun'; b.t = 36; }
    }
    function bossHurtMaid() { if (!deathState.active) die('boss'); }
    function updateBossAttacks(vs) {
      const gy = world.groundY, mb = maidBox();
      for (let i = bossShots.length - 1; i >= 0; i--) {
        const p = bossShots[i];
        p.t += vs; p.x += p.vx * vs; p.y += p.vy * vs; p.vy += LOB_G * vs;
        if (rectHit(mb, { x: p.x - 9, y: p.y - 9, w: 18, h: 18 })) { bossShots.splice(i, 1); bossHurtMaid(); continue; }
        if (p.y >= gy - 9 || p.t >= LOB_FLIGHT + 2) {
          bossBlasts.push({ x: p.tx - LOB_W / 2, w: LOB_W, t: LOB_BLAST_T });
          bossShots.splice(i, 1); shakeTimer = Math.max(shakeTimer, 4); shakeMag = Math.max(shakeMag, 2);
        }
      }
      for (let i = bossBlasts.length - 1; i >= 0; i--) {
        const bl = bossBlasts[i];
        if (bl.t > LOB_BLAST_T - 9 && rectHit(mb, { x: bl.x, y: gy - LOB_BLAST_H, w: bl.w, h: LOB_BLAST_H })) bossHurtMaid();
        bl.t -= 1; if (bl.t <= 0) bossBlasts.splice(i, 1);
      }
      for (let i = bossWaves.length - 1; i >= 0; i--) {
        const w = bossWaves[i];
        w.x += w.dir * w.spd * vs;
        if (w.x + WAVE_W < arenaX || w.x > arenaX + ARENA_W) { bossWaves.splice(i, 1); continue; }
        if (rectHit(mb, { x: w.x, y: gy - WAVE_H, w: WAVE_W, h: WAVE_H })) bossHurtMaid();
      }
    }
    function updateBoss() {
      const b = boss; if (!b) return;
      const d = bossDef(), vs = virusScale(), gy = world.groundY;
      if (b.flash > 0) b.flash--;
      if (b.inv > 0) b.inv--;
      if (bossAlive() || b.state === 'enter') updateBossAttacks(vs);
      switch (b.state) {
        case 'enter':
          b.vy += 0.6 * vs; b.y += b.vy * vs;
          if (b.y >= gy - b.height) { b.y = gy - b.height; b.vy = 0; b.state = 'idle'; b.t = 50; shakeTimer = 14; shakeMag = 6; SFX.impact(); }
          break;
        case 'idle': {
          const dx = maidCX() - (b.x + b.width / 2), ad = Math.abs(dx);
          b.dir = dx >= 0 ? 1 : -1;
          if (ad > 320) b.x += b.dir * 1.2 * vs; else if (ad < 170) b.x -= b.dir * 1.0 * vs;
          b.t -= vs;
          if (b.t <= 0) startBossPattern(b);
          break;
        }
        case 'tele': b.t -= vs; if (b.t <= 0) bossAct(b); break;
        case 'dash':
          b.x += b.dir * d.dashSpd * vs;
          if ((b.dir > 0 && b.x >= b.dashTo) || (b.dir < 0 && b.x <= b.dashTo)) { b.x = b.dashTo; b.state = 'stun'; b.t = STUN_FRAMES; shakeTimer = 8; shakeMag = 4; SFX.impact(); }
          break;
        case 'jump':
          b.vy += SHOCK_G * vs; b.y += b.vy * vs;
          if (b.vy > 0 && b.y >= gy - b.height) bossLand(b);
          break;
        case 'rest':
          b.t -= vs;
          if (b.t <= 0) { if (b.next === 'jump') { b.vy = SHOCK_JUMP_V; b.state = 'jump'; } else { b.state = 'idle'; b.t = d.idle * (b.enraged ? 0.8 : 1); b.patsDone++; } }
          break;
        case 'stun': b.t -= vs; if (b.t <= 0) { b.state = 'idle'; b.t = d.idle * (b.enraged ? 0.8 : 1); b.patsDone++; } break;
        case 'dying':
          b.deadT++;
          if (b.deadT === 36) bossDerez(b);
          if (b.deadT >= 96) { b.state = 'dead'; exitOpen = true; SFX.powerup();
            scorePopups.push({ x: exitRect().x + 35, y: gy - 110, text: 'EXIT OPEN \u25B6', timer: 90, dy: -0.6, color: curFolder().col }); }
          break;
      }
      b.x = Math.max(arenaX + 8, Math.min(arenaX + ARENA_W - b.width - 8, b.x));
      for (const p of bossPieces) { p.x += p.vx; p.y += p.vy; p.vy += 0.25; p.rot += p.vr; p.life--; }
      bossPieces = bossPieces.filter(p => p.life > 0);
      if (bossAlive()) {
        // contact: stomp from above, otherwise she gets hurt (FIREWALL breaks and dents the boss)
        const mb = maidBox(), bb = { x: b.x, y: b.y, w: b.width, h: b.height };
        if (rectHit(mb, bb)) {
          if (player.velY > 0 && b.prevFeet <= b.y + 12) {
            damageBoss(BOSS_STOMP_DMG, 'stomp', maidCX(), b.y);
            player.y = b.y - player.height; player.velY = -9.5; player.onGround = false;
          } else if (player.invulnTimer > 0) {
            player.x = maidCX() < b.x + b.width / 2 ? b.x - player.width - 1 : b.x + b.width + 1;
          } else if (shieldActive > 0) {
            const away = maidCX() < b.x + b.width / 2 ? -1 : 1;
            breakFirewall();
            damageBoss(BOSS_FIREWALL_DMG, 'firewall', maidCX(), player.y + 30);
            player.velX = away * 9; player.velY = -6; player.onGround = false;
            player.x = away < 0 ? b.x - player.width - 1 : b.x + b.width + 1;
          } else bossHurtMaid();
        }
        // punch: one hit per swing
        if (attackState.active && !b.lastAtk) b.punchUsed = false;
        if (attackState.active && !b.punchUsed) {
          const reach = { x: player.facing > 0 ? player.x + player.width - 4 : player.x - ATTACK_RANGE + 4, y: player.y, w: ATTACK_RANGE, h: player.height };
          if (rectHit(reach, bb)) { b.punchUsed = true; damageBoss(BOSS_PUNCH_DMG, 'punch', player.facing > 0 ? b.x : b.x + b.width, player.y + player.height * 0.4); }
        }
      }
      b.lastAtk = attackState.active;
      b.prevFeet = player.y + player.height;
    }
    function damageBoss(n, src, hx, hy) {
      const b = boss;
      if (!bossAlive() || b.inv > 0) return false;
      b.hp = Math.max(0, b.hp - n); b.inv = BOSS_INV; b.flash = 12;
      b.hits[src] = (b.hits[src] || 0) + 1;
      score += 50 * n;
      scorePopups.push({ x: hx, y: hy - 20, text: '-' + n + ' HP', timer: 40, dy: -1.3, color: '#ffffff' });
      for (let i = 0; i < 10; i++) { const a = Math.random() * Math.PI * 2, sp = 2 + Math.random() * 4;
        addFx({ kind: 'spark', x: hx, y: hy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 1, life: 14, max: 14, size: 2.5, col: i % 2 ? '#ffffff' : bossDef().col, g: 0.1 }); }
      hitStop = Math.max(hitStop, 3); shakeTimer = Math.max(shakeTimer, 6); shakeMag = Math.max(shakeMag, 3);
      SFX.impact();
      if (bossDef().enrage && !b.enraged && b.hp <= b.maxHp / 2) { b.enraged = true;
        scorePopups.push({ x: b.x + b.width / 2, y: b.y - 40, text: 'ENRAGED', timer: 60, dy: -0.8, color: '#ff3b5c' }); }
      if (b.hp <= 0) bossDefeated();
      return true;
    }
    function bossDefeated() {
      const b = boss;
      b.state = 'dying'; b.deadT = 0;
      bossShots = []; bossWaves = []; bossBlasts = [];
      const pts = BOSS_SCORE * (folderIdx + 1);
      score += pts;
      scorePopups.push({ x: b.x + b.width / 2, y: b.y - 30, text: '+' + pts + '  ' + bossDef().name + ' DELETED', timer: 80, dy: -0.8, color: '#ffd166' });
      hitStop = 12; shotFlash = 8; shotFlashCol = '#ffffff';
      SFX.death();
    }
    function bossDerez(b) {
      const d = bossDef(), cx = b.x + b.width / 2, foot = b.y + b.height;
      const k = 'brute_move1', sp = SV[k], N = 7, dw = BOSS_DRAW, dx = cx - dw / 2, dy = foot - dw + 12;
      for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
        const px = dx + (i + 0.5) * dw / N, py = dy + (j + 0.5) * dw / N, a = Math.atan2(py - (foot - 50), px - cx) + (Math.random() - 0.5) * 0.6, s2 = 2 + Math.random() * 5;
        bossPieces.push({ sx: sp[0] + i * sp[2] / N, sy: sp[1] + j * sp[3] / N, sw: sp[2] / N, sh: sp[3] / N, x: px, y: py, w: dw / N, vx: Math.cos(a) * s2, vy: Math.sin(a) * s2 - 2.5,
                          rot: 0, vr: (Math.random() - 0.5) * 0.3, life: 50 + Math.random() * 20, max: 70, flip: b.dir > 0 });
      }
      const n = BOSS_BITS_BASE + BOSS_BITS_STEP * folderIdx;          // big bit burst
      for (let i = 0; i < n; i++) {
        if (burstBits.length >= BURST_CAP) { collectBurstBit(); continue; }
        const a = i * Math.PI * 2 / n + (Math.random() - 0.5) * 0.4, s2 = 3 + Math.random() * 6;
        burstBits.push({ x: cx, y: foot - 50, vx: Math.cos(a) * s2, vy: Math.sin(a) * s2 - 2.5, age: 0, ph: Math.random() * 6 });
      }
      shatterEnemy({ x: b.x, y: b.y, width: b.width, height: b.height }, 'brute', d.col);
      fxBursts.push({ kind: 'shock', x: cx, y: foot - 50, t: 26, max: 26, col: d.col });
      shakeTimer = 20; shakeMag = 8;
    }
    function folderClear() {
      if (folderOverlayOpen) return;
      releaseAllKeys();
      for (let bi = burstBits.length - 1; bi >= 0; bi--) collectBurstBit();
      burstBits = [];
      runTotals.frames += folderStats.frames; runTotals.squashed += folderStats.squashed; runTotals.skipped += folderStats.skipped;
      const last = folderIdx >= FOLDERS.length - 1;
      if (last) { runVictory = true; score += VICTORY_BONUS; }
      folderOverlayOpen = true; gamePaused = true;
      showFolderOverlay(last);
      SFX.milestone(last ? 6 : folderIdx + 1);
    }
    function fmtTime(frames) { const s2 = Math.floor(frames / 60); return Math.floor(s2 / 60) + ':' + String(s2 % 60).padStart(2, '0') + '.' + String(Math.floor((frames % 60) / 6)); }
    function foRow(label, val, col) { return '<div style="display:flex; justify-content:space-between; border-bottom:1px solid #1d2430;"><span style="color:#8899aa;">' + label + '</span><span style="color:' + (col || '#f5f6fa') + '; font-weight:bold;">' + val + '</span></div>'; }
    function showFolderOverlay(victory) {
      const f = curFolder(), st = folderStats;
      const box = document.getElementById('foBox');
      box.style.borderColor = victory ? '#ffd166' : f.col;
      document.getElementById('foKicker').textContent = victory ? 'ALL FIVE FOLDERS CLEAN' : 'FOLDER ' + (folderIdx + 1) + ' / ' + FOLDERS.length + ' CLEARED';
      const t = document.getElementById('foTitle');
      t.textContent = victory ? '\u2605 SYSTEM CLEAN \u2605' : f.name.toUpperCase() + ' CLEAN';
      t.style.color = victory ? '#ffd166' : f.col;
      document.getElementById('foPath').textContent = victory ? bossDef().name + ' deleted \u00b7 C:\\ is safe' : folderPath(folderIdx) + '  \u00b7  ' + bossDef().name + ' deleted';
      let h = '';
      if (!victory) {
        h += foRow('Folder time', fmtTime(st.frames), '#7df9ff');
        h += foRow('Bits', '+' + (bitsTotal - st.bits0) + '  (wallet ' + ringCount + ')', '#ffc23a');
        h += foRow('Bugs squashed', String(st.squashed), '#2ee59d');
        h += foRow('Bugs skipped', String(st.skipped), st.skipped ? '#ff7a8a' : '#2ee59d');
        h += foRow('Corruption', 'peak ' + Math.round(st.corrPeak) + '%  \u00b7  end ' + Math.round(corruption) + '%  (resets)', '#ff2b5c');
        h += foRow('Score', '+' + (score - st.score0) + '  \u2192  ' + score, '#00d4ff');
        document.getElementById('foContinue').innerHTML = 'Next: ' + FOLDERS[folderIdx + 1].name + ' &#9654;';
      } else {
        h += foRow('Total time', fmtTime(runTotals.frames), '#7df9ff');
        h += foRow('Bits collected', String(bitsTotal), '#ffc23a');
        h += foRow('Bugs squashed', String(runTotals.squashed), '#2ee59d');
        h += foRow('Bugs skipped', String(runTotals.skipped), runTotals.skipped ? '#ff7a8a' : '#2ee59d');
        h += foRow('Folder retries', runRetries ? runRetries + ' \u21BA (flagged)' : 'none', runRetries ? '#ffb347' : '#2ee59d');
        h += foRow('Victory bonus', '+' + VICTORY_BONUS, '#ffd166');
        h += foRow('Final score', String(score), '#00d4ff');
        document.getElementById('foContinue').innerHTML = 'Finish run &#9654;';
      }
      document.getElementById('foStats').innerHTML = h;
      document.getElementById('folderOverlay').style.display = 'block';
    }
    function continueFromFolderOverlay() {
      if (!folderOverlayOpen) return;
      SFX.menuBlip();
      if (!runVictory) { nextFolder(); return; }
      folderOverlayOpen = false;
      document.getElementById('folderOverlay').style.display = 'none';
      const pts = score; score = 0; pendingScore = 0;
      endRunScreen(pts);
    }
    document.addEventListener('keydown', function folderOverlayKeys(e) {
      if (!folderOverlayOpen || isTyping(e)) return;
      e.preventDefault(); e.stopImmediatePropagation();
      if ((e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') && !e.repeat) continueFromFolderOverlay();
    }, true);
    document.addEventListener('keyup', function folderOverlayKeyUp(e) { if (folderOverlayOpen) { e.stopPropagation(); } }, true);

    // ---------------- drawing ----------------
    function drawFolderFloor() {
      if (!inFolders() || gameState !== 'playing') return;
      const f = curFolder(), gy = world.groundY;
      ctx.save();
      for (const seg of groundSegments) {
        if (seg.bridge || seg.rot) continue;
        if (seg.x > camera.x + VIEW_W + 40 || seg.x + seg.width < camera.x - 40) continue;
        ctx.globalAlpha = 0.18; ctx.fillStyle = f.floor; ctx.fillRect(seg.x, gy, seg.width, world.groundHeight);
        ctx.globalAlpha = 0.9; ctx.fillRect(seg.x, gy - 1, seg.width, 2);
        if (seg.arena) {
          ctx.globalAlpha = 0.10;
          for (let x = seg.x; x < seg.x + ARENA_W; x += 48) ctx.fillRect(x, gy, 2, world.groundHeight);
        }
      }
      ctx.restore();
    }
    function drawFolderIcon(x, y, w, h, col, open) {
      ctx.fillStyle = col;
      ctx.fillRect(x, y + h * 0.12, w * 0.42, h * 0.16);
      ctx.fillRect(x, y + h * 0.22, w, h * 0.78);
      if (open) { ctx.fillStyle = 'rgba(255,255,255,0.35)'; ctx.beginPath(); ctx.moveTo(x + w * 0.08, y + h); ctx.lineTo(x + w * 0.2, y + h * 0.42); ctx.lineTo(x + w * 1.08, y + h * 0.42); ctx.lineTo(x + w * 0.96, y + h); ctx.closePath(); ctx.fill(); }
    }
    function drawArenaWorld(tint) {
      if (!inFolders() || !arenaX) return;
      const gy = world.groundY, f = curFolder(), t = worldClockMs / 1000;
      if (arenaX > camera.x + VIEW_W + 200 || arenaX + ARENA_W < camera.x - 200) return;
      ctx.save();
      // gate markers at the arena entrance (visible on approach) / glowing walls once locked
      const wallA = arenaLocked ? 0.55 + 0.25 * Math.sin(t * 6) : 0.35;
      for (const wx of [arenaX, arenaX + ARENA_W - 6]) {
        if (!arenaLocked && wx !== arenaX) continue;
        ctx.globalAlpha = wallA; ctx.fillStyle = f.col; ctx.fillRect(wx, gy - 400, 6, 400);
        ctx.globalAlpha = wallA * 0.35; ctx.fillRect(wx - 8, gy - 400, 22, 400);
      }
      ctx.globalAlpha = 1;
      // exit folder icon
      const er = exitRect();
      ctx.save();
      if (exitOpen) { ctx.shadowColor = '#ffd166'; ctx.shadowBlur = 18 + 8 * Math.sin(t * 5); }
      drawFolderIcon(er.x, er.y + 6, er.w, er.h - 6, exitOpen ? '#ffd166' : '#4a5163', exitOpen);
      ctx.restore();
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = 'bold 12px monospace';
      if (!exitOpen) { ctx.fillStyle = '#ff3b5c'; ctx.font = 'bold 30px monospace'; ctx.fillText('\u2715', er.x + er.w / 2, er.y + er.h * 0.62);
        ctx.font = 'bold 11px monospace'; ctx.fillStyle = '#8899aa'; ctx.fillText('LOCKED', er.x + er.w / 2, er.y - 8); }
      else { ctx.fillStyle = '#1a1200'; ctx.font = 'bold 22px monospace'; ctx.fillText('\u25B6', er.x + er.w / 2, er.y + er.h * 0.64);
        ctx.fillStyle = '#ffd166'; ctx.font = 'bold 11px monospace';
        ctx.fillText(folderIdx < FOLDERS.length - 1 ? 'EXIT \u2192 ' + FOLDERS[folderIdx + 1].short.toUpperCase() : 'EXIT \u2192 C:\\', er.x + er.w / 2, er.y - 8 - 3 * Math.abs(Math.sin(t * 4))); }
      const b = boss;
      // telegraphs
      if (b && b.state === 'tele' && b.pat === 'dash') {
        const x0 = b.dir > 0 ? b.x + b.width : b.dashTo, x1 = b.dir > 0 ? b.dashTo + b.width : b.x;
        ctx.globalAlpha = 0.18 + 0.18 * Math.abs(Math.sin(b.t * 0.3)); ctx.fillStyle = '#ff2b4a'; ctx.fillRect(x0, gy - 96, x1 - x0, 96);
        ctx.globalAlpha = 0.9; ctx.fillRect(x0, gy - 3, x1 - x0, 3);
        ctx.font = 'bold 26px monospace'; ctx.fillStyle = '#ff2b4a';
        for (let k = 0; k < 3; k++) ctx.fillText(b.dir > 0 ? '\u25B6' : '\u25C0', (x0 + x1) / 2 + (k - 1) * 34 * b.dir, gy - 120);
        ctx.globalAlpha = 1;
      }
      if (b && b.state === 'tele' && b.pat === 'shock') {
        ctx.globalAlpha = 0.5 + 0.4 * Math.sin(b.t * 0.5); ctx.fillStyle = '#ffd166';
        ctx.fillRect(arenaX + 6, gy - 2, ARENA_W - 12, 2); ctx.font = 'bold 13px monospace'; ctx.fillText('JUMP THE SHOCKWAVE', b.x + b.width / 2, b.y - 46); ctx.globalAlpha = 1;
      }
      if (b && b.state === 'tele' && b.pat === 'lob') { ctx.globalAlpha = 0.6 + 0.4 * Math.sin(b.t * 0.6); ctx.fillStyle = '#ff66cc'; ctx.font = 'bold 13px monospace'; ctx.fillText('MALWARE INCOMING', b.x + b.width / 2, b.y - 46); ctx.globalAlpha = 1; }
      if (b && b.state === 'tele' && b.pat === 'spawn') { ctx.globalAlpha = 0.6 + 0.4 * Math.sin(b.t * 0.6); ctx.fillStyle = '#2ee59d'; ctx.font = 'bold 13px monospace'; ctx.fillText('SPAWNING BUGS', b.x + b.width / 2, b.y - 46); ctx.globalAlpha = 1; }
      // lob landing markers + packets
      for (const p of bossShots) {
        const k = Math.min(1, p.t / LOB_FLIGHT);
        ctx.globalAlpha = 0.25 + 0.5 * k; ctx.fillStyle = '#ff2b4a'; ctx.fillRect(p.tx - LOB_W / 2, gy - 4, LOB_W, 4);
        ctx.globalAlpha = 0.12 + 0.2 * k; ctx.fillRect(p.tx - LOB_W / 2, gy - LOB_BLAST_H, LOB_W, LOB_BLAST_H - 4);
        ctx.globalAlpha = 1; ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.t * 0.25);
        ctx.fillStyle = '#ff66cc'; ctx.fillRect(-9, -9, 18, 18); ctx.fillStyle = '#1a0010'; ctx.fillRect(-5, -5, 10, 10); ctx.fillStyle = '#ff66cc'; ctx.fillRect(-2, -2, 4, 4);
        ctx.restore();
      }
      for (const bl of bossBlasts) {
        const k = bl.t / LOB_BLAST_T;
        ctx.globalAlpha = k; ctx.fillStyle = '#ff66cc'; ctx.fillRect(bl.x, gy - LOB_BLAST_H * (1.2 - 0.2 * k), bl.w, LOB_BLAST_H * (1.2 - 0.2 * k));
        ctx.fillStyle = '#ffffff'; ctx.fillRect(bl.x + 6, gy - LOB_BLAST_H * 0.7, bl.w - 12, 4);
      }
      ctx.globalAlpha = 1;
      for (const w of bossWaves) {
        ctx.fillStyle = '#ffd166'; ctx.beginPath(); ctx.moveTo(w.x, gy); ctx.lineTo(w.x + WAVE_W / 2, gy - WAVE_H); ctx.lineTo(w.x + WAVE_W, gy); ctx.closePath(); ctx.fill();
        ctx.globalAlpha = 0.35; ctx.fillRect(w.x - w.dir * 30, gy - 6, 30, 6); ctx.globalAlpha = 1;
      }
      // boss
      if (b && b.state !== 'dead') {
        const d = bossDef(), cx = b.x + b.width / 2, foot = b.y + b.height;
        if (b.state !== 'dying' || b.deadT < 36) {
          let dw = BOSS_DRAW, dh = BOSS_DRAW;
          if (b.state === 'stun') { dh *= 0.86; dw *= 1.08; }
          if (b.state === 'tele' && (b.pat === 'shock' || b.pat === 'dash')) { dh *= 0.9; dw *= 1.05; }
          let jx = 0; if (b.state === 'dying') jx = (Math.random() - 0.5) * 10; if (b.state === 'tele') jx = Math.sin(b.t * 1.7) * 2;
          const dx = cx - dw / 2 + jx, dy = foot - dh + 12;
          const key = (Math.floor(t * (b.state === 'dash' ? 14 : 5)) % 2) ? 'brute_move2' : 'brute_move1', flip = b.dir > 0;
          ctx.globalAlpha = 0.35; ctx.fillStyle = '#000'; ctx.beginPath(); ctx.ellipse(cx, gy + 2, 60 * (1 - Math.min(0.6, (gy - foot) / 300)), 8, 0, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1;
          drawSprite(ctx, 'viruses', SV[key], dx, dy, dw, dh, flip);
          ctx.globalAlpha = 0.40; tint(SV[key], dx, dy, dw, dh, flip, d.col);
          if (b.enraged) { ctx.globalAlpha = 0.25 + 0.15 * Math.sin(t * 12); tint(SV[key], dx, dy, dw, dh, flip, '#ff0022'); }
          if (b.state === 'tele') { ctx.globalAlpha = 0.25 + 0.35 * Math.abs(Math.sin(b.t * 0.35)); tint(SV[key], dx, dy, dw, dh, flip, { dash: '#ff2b4a', lob: '#ff66cc', shock: '#ffd166', spawn: '#2ee59d' }[b.pat] || '#ffffff'); }
          if ((b.flash > 0 && (b.flash & 2)) || (b.state === 'dying' && (b.deadT & 4))) { ctx.globalAlpha = 0.85; tint(SV[key], dx, dy, dw, dh, flip, '#ffffff'); }
          ctx.globalAlpha = 1;
          if (b.state === 'stun') { ctx.fillStyle = '#ffd166'; ctx.font = 'bold 16px monospace';
            for (let k = 0; k < 3; k++) { const a = t * 5 + k * 2.1; ctx.fillText('\u2605', cx + Math.cos(a) * 36, b.y - 14 + Math.sin(a) * 8); } }
        }
        for (const p of bossPieces) {
          ctx.save(); ctx.globalAlpha = Math.min(1, p.life / 30); ctx.translate(p.x, p.y); ctx.rotate(p.rot);
          if (p.flip) ctx.scale(-1, 1);
          ctx.drawImage(IMG.viruses, p.sx, p.sy, p.sw, p.sh, -p.w / 2, -p.w / 2, p.w, p.w);
          ctx.globalAlpha *= 0.5; ctx.fillStyle = d.col; ctx.fillRect(-p.w / 2, -p.w / 2, p.w, 2);
          ctx.restore();
        }
      }
      ctx.restore();
    }
    function drawFolderHud() {
      if (gameState !== 'playing') return;
      ctx.save();
      ctx.textBaseline = 'middle';
      const x = 118, y = 6, w = 396, h = 22;
      ctx.globalAlpha = 0.85; ctx.fillStyle = '#0d1117'; ctx.fillRect(x, y, w, h); ctx.globalAlpha = 1;
      if (!inFolders()) {
        ctx.strokeStyle = '#ffb347'; ctx.lineWidth = 1.5; ctx.strokeRect(x + 0.5, y + 0.5, 150, h - 1);
        ctx.fillStyle = '#ffb347'; ctx.font = 'bold 12px monospace'; ctx.textAlign = 'left';
        ctx.fillText('\u221E ENDLESS  ' + runDist() + 'm', x + 8, y + h / 2 + 1);
        ctx.restore(); return;
      }
      const f = curFolder();
      ctx.strokeStyle = f.col; ctx.lineWidth = 1.5; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
      drawFolderIcon(x + 6, y + 4, 18, 14, f.col, false);
      ctx.fillStyle = f.col; ctx.font = 'bold 12px monospace'; ctx.textAlign = 'left';
      ctx.fillText(f.name.toUpperCase() + ' ' + (folderIdx + 1) + '/' + FOLDERS.length, x + 30, y + h / 2 + 1);
      const bx = x + 176, bw = w - 204, by = y + 7, bh = 8;
      const goal = arenaX > 0 ? arenaX + VIEW_W * 0.30 : f.len;
      const prog = arenaLocked ? 1 : Math.max(0, Math.min(1, (player.x - SPAWN_X) / (goal - SPAWN_X)));
      ctx.fillStyle = '#1d2430'; ctx.fillRect(bx, by, bw, bh);
      ctx.fillStyle = f.col; ctx.fillRect(bx, by, bw * prog, bh);
      ctx.fillStyle = '#ffffff'; ctx.fillRect(bx + bw * prog - 1, by - 2, 2, bh + 4);
      ctx.fillStyle = boss && boss.state === 'dead' ? '#2ee59d' : '#ff3b5c'; ctx.fillRect(x + w - 22, y + 4, 16, 14);
      ctx.fillStyle = '#0d1117'; ctx.font = 'bold 10px monospace'; ctx.textAlign = 'center'; ctx.fillText(boss && boss.state === 'dead' ? '\u2713' : 'B', x + w - 14, y + h / 2 + 1);
      // boss HP bar
      if (boss && arenaLocked && boss.state !== 'dead') {
        const d = bossDef(), W = 420, X = (VIEW_W - W) / 2, Y = 52;
        ctx.globalAlpha = 0.85; ctx.fillStyle = '#0d1117'; ctx.fillRect(X - 6, Y - 18, W + 12, 34); ctx.globalAlpha = 1;
        ctx.fillStyle = d.col; ctx.font = 'bold 12px monospace'; ctx.textAlign = 'left'; ctx.fillText(d.name + (boss.enraged ? '  \u26A0 ENRAGED' : ''), X, Y - 8);
        ctx.textAlign = 'right'; ctx.fillStyle = '#8899aa'; ctx.fillText(boss.hp + ' / ' + boss.maxHp, X + W, Y - 8);
        ctx.fillStyle = '#1d2430'; ctx.fillRect(X, Y, W, 10);
        ctx.fillStyle = boss.flash > 0 ? '#ffffff' : d.col; ctx.fillRect(X, Y, W * boss.hp / boss.maxHp, 10);
        ctx.fillStyle = '#0d1117'; for (let k = 1; k < boss.maxHp; k++) ctx.fillRect(X + W * k / boss.maxHp, Y, 1, 10);
      }
      // folder title card
      if (folderCard > 0) {
        const el = FOLDER_CARD - folderCard, a = Math.min(1, el / 12, folderCard / 24);
        const path = folderPath(folderIdx), shown = path.slice(0, Math.min(path.length, Math.floor(el * 1.3)));
        const W = 540, X = (VIEW_W - W) / 2, Y = 128;
        ctx.globalAlpha = a * 0.9; ctx.fillStyle = '#0d1117'; ctx.fillRect(X, Y, W, 76);
        ctx.globalAlpha = a; ctx.strokeStyle = f.col; ctx.lineWidth = 2; ctx.strokeRect(X + 1, Y + 1, W - 2, 74);
        ctx.textAlign = 'center'; ctx.fillStyle = '#8899aa'; ctx.font = 'bold 11px monospace';
        ctx.fillText('FOLDER ' + (folderIdx + 1) + ' / ' + FOLDERS.length + (folderIdx === FOLDERS.length - 1 ? '  \u00b7  FINAL' : ''), VIEW_W / 2, Y + 16);
        ctx.fillStyle = f.col; ctx.font = 'bold 22px monospace';
        ctx.fillText(shown + ((Math.floor(el / 8) % 2 || shown.length < path.length) ? '_' : ' '), VIEW_W / 2, Y + 44);
        ctx.fillStyle = '#667788'; ctx.font = '11px monospace'; ctx.fillText('boss: ' + bossDef().name, VIEW_W / 2, Y + 64);
      }
      ctx.restore();
    }
    const MODE_BTN_W = 205, MODE_BTN_GAP = 20;
    function modeBtnRects() {
      const x0 = (MENU_W - (MODE_BTN_W * 2 + MODE_BTN_GAP)) / 2;
      return [{ m: 'folders', x: x0, y: TITLE_START_Y, w: MODE_BTN_W, h: TITLE_BTN_H, label: 'FOLDERS', sub: '5 folders \u00b7 5 bosses', col: '#00d4ff' },
              { m: 'endless', x: x0 + MODE_BTN_W + MODE_BTN_GAP, y: TITLE_START_Y, w: MODE_BTN_W, h: TITLE_BTN_H, label: 'ENDLESS', sub: 'the classic run', col: '#ffb347' }];
    }
    function titleModeHit(mx, my) { for (const r of modeBtnRects()) if (mx >= r.x && mx <= r.x + r.w && my >= r.y && my <= r.y + r.h) return r.m; return null; }
    function drawModeButtons() {
      for (const r of modeBtnRects()) {
        const on = titleMode === r.m;
        ctx.fillStyle = '#0d1117'; ctx.fillRect(r.x, r.y, r.w, r.h);
        if (on) { ctx.globalAlpha = 0.16; ctx.fillStyle = r.col; ctx.fillRect(r.x, r.y, r.w, r.h); ctx.globalAlpha = 1; }
        ctx.strokeStyle = r.col; ctx.lineWidth = on ? 3 : 1.5; ctx.globalAlpha = on ? 1 : 0.55; ctx.strokeRect(r.x, r.y, r.w, r.h);
        ctx.fillStyle = r.col; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.font = 'bold 20px monospace'; ctx.fillText((on ? '\u25B6 ' : '') + r.label, r.x + r.w / 2, r.y + 19);
        ctx.font = '11px monospace'; ctx.fillStyle = on ? '#c8d3e0' : '#667788'; ctx.fillText(r.sub, r.x + r.w / 2, r.y + 38);
        ctx.globalAlpha = 1;
      }
      ctx.font = '11px monospace'; ctx.fillStyle = '#667788'; ctx.textAlign = 'center';
      ctx.fillText('\u2190 \u2192 choose mode \u00b7 ENTER start', MENU_W / 2, TITLE_START_Y - 10);
    }
'''
insert_after_once("    function escapeHtml(str) {\n      return String(str).replace(/[&<>\"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '\"': '&quot;', \"'\": '&#39;' }[c]));\n    }\n", R19_FUNCS)
