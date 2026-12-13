def repblock(start, end, new):
    """Replace from the (unique) start marker up to, not including, the first end marker after it."""
    global s, count
    c = s.count(start)
    if c != 1: raise SystemExit(f'repblock start expected 1 got {c}: {start[:80]!r}')
    i = s.index(start); j = s.find(end, i + len(start))
    if j < 0: raise SystemExit(f'repblock end not found: {end[:80]!r}')
    s = s[:i] + new + s[j:]; count += 1

# ============ round 18 (20261213b): bug bits burst, corruption meter, score cards, death animation, restart-flash fix ============
#
# Bit burst: every virus kill (stomp, punch, shot, FIREWALL contact all go through killEnemy) bursts into bits. Ground bugs 5-6, brutes and
#   flyers 7-8 (BURST_BITS). They scatter for 14 frames, then home in on the maid and are collected on arrival (or at the latest after
#   BURST_MAX_AGE = 60 frames = 1 s, so one can never be missed). They are their own list (burstBits), not world pickups, so there is no
#   overlap/priority problem like the old drops had. If she dies, bits still in flight are banked first.
# Corruption: 0..100 %. A virus that leaves the screen behind her alive: +20. A squash: -10. Decays slowly (0.5 %/s) except while full.
#   Full: one bit drains every 0.25 s until a squash brings it below 100. Glitch effects grow with it, capped (GLITCH_CAP).
# Score cards: records {v, id, name, score, bits, dist, level, maid, build, ts}; Leaderboard = local store + remote plug-in point + offline
#   queue. Player name is asked once, then kept (editable on the title screen with N / tap, and on the game-over screen).
# Death: DEATH_FRAMES (66 = 1.1 s): 22 frames of sprite glitch, then the maid derezzes into her own sprite pixels and 0/1 digits.
# Restart flash: root cause = restartRun() only STARTED a 1 s fade-out over the frozen last frame of the dead run (the overlay is hidden
#   at once, the canvas still shows the old world, with score reset to 0), and only respawn()ed when the fade reached black. Now the run is reset
#   in the same tick as the overlay is hidden and the new run fades in from black (10 frames).

# ---- state + tunables ----
rep("    let ringCount = 0;\n", r"""    let ringCount = 0;
    // ---- round 18 tunables ----
    const BURST_BITS = { ground: [5, 6], flyer: [7, 8], brute: [7, 8] };   // [min, max] bits per squashed virus
    const BURST_SCATTER = 14, BURST_MAX_AGE = 60, BURST_CATCH = 18, BURST_CAP = 160;   // frames scattering / hard cap until collected / catch radius
    const CORRUPT_FULL = 100, CORRUPT_SKIP = 20, CORRUPT_KILL = 10;       // percent
    const CORRUPT_DECAY_PER_S = 0.5;                                      // percent per second while below full
    const CORRUPT_DRAIN_FRAMES = 15;                                      // full: lose 1 bit per 15 frames (0.25 s)
    const CORRUPT_SKIP_MARGIN = 40;                                       // a virus counts as skipped once its right edge is 40 left of the view
    const GLITCH_CAP = 0.85;                                              // glitch strength at 100 % (0..1), keeps hazards readable
    const DEATH_FRAMES = 66, DEATH_GLITCH = 22, DEATH_COLS = 6, DEATH_ROWS = 12;
    const RESTART_FADE_RATE = 0.1;                                        // fade-in from black after a restart: 10 frames
    let burstBits = [], bitsTotal = 0, runMaxX = 0, burstSfxCd = 0;
    let corruption = 0, corruptDrain = 0, corruptFlash = 0, glitchTickOverride = null;
    let lastRun = null;                                                   // { score, bits, dist, id } of the run that just ended
    const glitchBufs = [];
    function runDist() { return Math.max(0, Math.floor((runMaxX - SPAWN_X) / 10)); }   // metres run this run (score card)
""")
rep("    const fadeState = { active: false, alpha: 0, phase: 'out' };", "    const fadeState = { active: false, alpha: 0, phase: 'out', rate: 0.017 };")
rep("    const deathState = { active: false, timer: 0, pieces: [] };", "    const deathState = { active: false, timer: 0, total: 0, pieces: [], digits: [], ax: 0, ay: 0, facing: 1 };")

# ---- per-run reset ----
rep("      ringCount = 0;\n      ringFullEffect = 0;\n", "      ringCount = 0;\n      burstBits = []; bitsTotal = 0; runMaxX = 0; burstSfxCd = 0;\n      corruption = 0; corruptDrain = 0; corruptFlash = 0;\n      ringFullEffect = 0;\n")
# gross bits collected (the leaderboard number: bits lost to corruption / ports / shots still count as collected)
rep("          ringCount++;\n          ringPopTimer = 10;\n", "          ringCount++; bitsTotal++;\n          ringPopTimer = 10;\n")
rep("          ringCount++;\n          ringPopTimer = 8;\n", "          ringCount++; bitsTotal++;\n          ringPopTimer = 8;\n")

# ---- HTML: wider score card, run stats, player row, name editor ----
rep('<div style="position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:400px;">\n        <div id="scoreEntrySection">',
    '<div style="position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:480px;">\n        <div id="scoreEntrySection">')
rep('<span id="finalEra" style="color:#a59dff; font-size:14px;"></span></h3>', '<span id="finalEra" style="color:#a59dff; font-size:14px;"></span> <span style="color:#7df9ff; font-size:18px;">&middot; DIST <span id="finalDist">0</span>m</span></h3>')
rep('<p style="color:#888; margin-bottom:12px;">New High Score! Enter your name:</p>', '<p style="color:#888; margin-bottom:12px;">Score card: enter your name (kept on this device, change it any time):</p>')
rep('<h2 style="color:#ff3366; font-size:24px; margin-bottom:12px;">╔══ TOP 10 ══╗</h2>', '<h2 id="lbHeading" style="color:#ff3366; font-size:24px; margin-bottom:8px;">╔══ TOP 10 ══╗</h2>\n          <div id="runStats"></div>')
rep('<div id="leaderboardList" style="text-align:left; margin:0 auto; width:280px;"></div>',
    '<div id="leaderboardList" style="text-align:left; margin:0 auto; width:460px;"></div>\n          <div id="lbPlayerRow" style="margin-top:8px; font-size:12px; color:#8899aa;">PLAYER: <b id="lbPlayerName" style="color:#ffd6f4;"></b> &middot; <button id="lbRenameBtn" style="background:none; border:1px solid #556678; color:#9fb4c8; font-family:monospace; font-size:12px; padding:2px 8px; cursor:pointer;">change name [N]</button></div>')
rep('    <div id="scoreOverlay" style="display:none;', r"""    <div id="nameEditOverlay" style="display:none; position:absolute; top:0; left:0; width:100%; height:100%; background:rgba(13,17,23,0.9); color:#f5f6fa; text-align:center; z-index:12; font-family:monospace;">
      <div style="position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:420px;">
        <h2 style="color:#00d4ff; font-size:24px; margin-bottom:10px;">PLAYER NAME</h2>
        <p style="color:#8899aa; font-size:13px; margin-bottom:12px;">Shown on your score cards and the leaderboard. Kept on this device.</p>
        <input id="nameEditInput" type="text" maxlength="12" placeholder="Your name..." style="background:#161b22; border:2px solid #00d4ff; color:#f5f6fa; padding:8px 12px; font-size:18px; width:240px; text-align:center; outline:none;">
        <div style="margin-top:12px;">
          <button id="nameEditSave" style="background:#00d4ff; color:#0d1117; border:none; padding:8px 20px; font-size:16px; cursor:pointer; font-family:monospace;">Save</button>
          <button id="nameEditCancel" style="background:#0d1117; color:#9fb4c8; border:2px solid #556678; padding:6px 18px; margin-left:8px; font-size:16px; cursor:pointer; font-family:monospace;">Cancel</button>
        </div>
      </div>
    </div>
    <div id="scoreOverlay" style="display:none;""")
# typing in the name editor must never reach the game / title keys
rep("""      const ov = document.getElementById('scoreOverlay');
      return !!ov && ov.style.display !== 'none' && t.offsetParent !== null;""", """      const ne = document.getElementById('nameEditOverlay');
      if (ne && ne.style.display !== 'none' && ne.contains(t)) return true;
      const ov = document.getElementById('scoreOverlay');
      return !!ov && ov.style.display !== 'none' && t.offsetParent !== null;""")

# ---- keys: R is ignored while the death animation plays; N edits the player name on the title ----
rep("      if (gameState === 'playing' && (e.key === 'r' || e.key === 'R') && !e.repeat) { restartRun(); return; }",
    "      if (gameState === 'playing' && deathState.active) { if (e.key === ' ' || e.key.indexOf('Arrow') === 0) e.preventDefault(); return; }   // round 18: keys are ignored while the death animation plays\n      if (gameState === 'playing' && (e.key === 'r' || e.key === 'R') && !e.repeat) { restartRun(); return; }")
rep("      if (isTyping(e)) return;\n      // Title -> maid select with Space / Enter\n", "      if (isTyping(e)) return;\n      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat) { e.preventDefault(); openNameEdit(); return; }\n      // Title -> maid select with Space / Enter\n")

# ---- kills: bit burst + corruption relief (killEnemy is the one place every kill goes through) ----
rep("      corpses.push({ kind, x: e.x, y: e.y, width: e.width, height: e.height, dir: e.dir || 1, timer: 36 });\n    }", r"""      corpses.push({ kind, x: e.x, y: e.y, width: e.width, height: e.height, dir: e.dir || 1, timer: 36 });
      spawnBitBurst(kind, e);
      if (corruption > 0) scorePopups.push({ x: e.x + e.width / 2, y: e.y + e.height / 2 - 46, text: '-' + CORRUPT_KILL + '% CORRUPTION', timer: 50, dy: -1.1, color: '#2ee59d' });
      addCorruption(-CORRUPT_KILL);
    }

    // ============================================================
    // BIT BURST (round 18): a squashed virus bursts into bits that fly out, then home in on the maid
    // ============================================================
    function spawnBitBurst(kind, e) {
      const r = BURST_BITS[kind] || BURST_BITS.ground;
      const n = r[0] + Math.floor(Math.random() * (r[1] - r[0] + 1));
      const cx = e.x + e.width / 2, cy = e.y + e.height / 2, a0 = Math.random() * Math.PI * 2;
      for (let i = 0; i < n; i++) {
        if (burstBits.length >= BURST_CAP) { collectBurstBit(); continue; }
        const a = a0 + i * Math.PI * 2 / n + (Math.random() - 0.5) * 0.5, sp = 3 + Math.random() * 3.5;
        burstBits.push({ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 1.5, age: 0, ph: Math.random() * 6 });
      }
    }
    function collectBurstBit() {
      ringCount++; bitsTotal++;
      ringPopTimer = Math.max(ringPopTimer, 6);
      if (burstSfxCd <= 0) { SFX.collect(); burstSfxCd = 3; }
      checkBitMilestone();
    }
    function updateBurstBits() {
      if (burstSfxCd > 0) burstSfxCd--;
      const tx = player.x + player.width / 2, ty = player.y + player.height / 2;
      for (let i = burstBits.length - 1; i >= 0; i--) {
        const b = burstBits[i];
        b.age++;
        if (b.age <= BURST_SCATTER) { b.x += b.vx; b.y += b.vy; b.vx *= 0.88; b.vy = b.vy * 0.88 + 0.12; }
        else { const k = Math.min(0.6, 0.10 + 0.035 * (b.age - BURST_SCATTER)); b.x += (tx - b.x) * k; b.y += (ty - b.y) * k; }
        if ((b.age > BURST_SCATTER && Math.hypot(tx - b.x, ty - b.y) < BURST_CATCH) || b.age >= BURST_MAX_AGE) {
          burstBits.splice(i, 1);
          collectBurstBit();
        }
      }
    }
    function drawBurstBits() {
      for (const b of burstBits) {
        const s = 22, t = b.age;
        ctx.globalAlpha = 0.28; ctx.fillStyle = '#7df9ff';
        ctx.beginPath(); ctx.arc(b.x, b.y, 11, 0, Math.PI * 2); ctx.fill();
        ctx.globalAlpha = 1;
        drawSprite(ctx, 'bits', bitFrame(b.ph + t * 0.05, 40), b.x - s / 2, b.y - s / 2, s, s);
      }
      ctx.globalAlpha = 1;
    }

    // ============================================================
    // CORRUPTION (round 18)
    // ============================================================
    function addCorruption(d) {
      const before = corruption;
      corruption = Math.max(0, Math.min(CORRUPT_FULL, corruption + d));
      if (d > 0) {
        corruptFlash = 18;
        if (before < CORRUPT_FULL && corruption >= CORRUPT_FULL) {
          corruptDrain = 0;
          scorePopups.push({ x: player.x + player.width / 2, y: player.y - 40, text: 'CORRUPTION FULL - BITS DRAINING', timer: 70, dy: -0.8, color: '#ff2b5c' });
        }
      }
    }
    function updateRunExtras() {
      if (player.x > runMaxX) runMaxX = player.x;
      updateBurstBits();
      const edge = camera.x - CORRUPT_SKIP_MARGIN;
      for (const arr of [patrollers, brutes, flyers]) {
        for (const v of arr) {
          if (!v.skipped && v.x + v.width < edge) {
            v.skipped = true;                                   // left the screen behind her alive
            scorePopups.push({ x: player.x + player.width / 2, y: player.y - 30, text: '+' + CORRUPT_SKIP + '% CORRUPTION', timer: 50, dy: -1.1, color: '#ff2bd6' });
            SFX.streakLost();
            addCorruption(CORRUPT_SKIP);
          }
        }
      }
      if (corruptFlash > 0) corruptFlash--;
      if (corruption >= CORRUPT_FULL) {
        if (++corruptDrain >= CORRUPT_DRAIN_FRAMES) {
          corruptDrain = 0;
          if (ringCount > 0) { ringCount--; ringPopTimer = 8; ringDenyTimer = 8; SFX.streakLost(); }
        }
      } else {
        corruptDrain = 0;
        if (corruption > 0) corruption = Math.max(0, corruption - CORRUPT_DECAY_PER_S / 60);
      }
    }
""")
rep("      // Scatter rings first\n      scatterPlayerRings();", "      for (let bi = burstBits.length - 1; bi >= 0; bi--) collectBurstBit();   // bits still in flight are banked first\n      burstBits = [];\n      releaseAllKeys();                                                        // nothing held (or queued) leaks out of the death\n      // Scatter rings first\n      scatterPlayerRings();")
rep("      // --- Collect rings ---\n      const margin = 4;", "      updateRunExtras();                                  // round 18: run distance, bit burst, corruption\n\n      // --- Collect rings ---\n      const margin = 4;")
rep("      // --- Lightning bolt shots (round 6b):", "      drawBurstBits();\n\n      // --- Lightning bolt shots (round 6b):")

# ---- death: glitch, then derez into pixels and bits ----
repblock("      deathState.active = true;\n      deathState.timer = 30;", "    }\n\n    // ============================================================\n    // RESPAWN", r"""      deathState.active = true;
      deathState.total = DEATH_FRAMES;
      deathState.timer = DEATH_FRAMES;
      deathState.facing = player.facing;
      deathState.digits = [];
      const feetY = Math.min(player.y + player.height, WORLD_H - 16);       // a pit death derezzes at the bottom of the view, not off-screen
      deathState.ax = player.x + player.width / 2 - MAID_W / 2;
      deathState.ay = feetY - MAID_H;
      const cw = MAID_W / DEATH_COLS, ch = MAID_H / DEATH_ROWS;
      deathState.pieces = [];
      for (let r = 0; r < DEATH_ROWS; r++) for (let c = 0; c < DEATH_COLS; c++) {
        deathState.pieces.push({ c, r, x: deathState.ax + c * cw, y: deathState.ay + r * ch,
          vx: (c - (DEATH_COLS - 1) / 2) * 0.45 + (Math.random() - 0.5) * 0.8, vy: -0.8 - Math.random() * 2.4,
          delay: Math.floor(r / DEATH_ROWS * 14 + Math.random() * 5), alpha: 1 });
      }
""")
repblock("      // --- Death animation ---\n      if (deathState.active) {", "      // --- Fade transition ---", r"""      // --- Death animation (round 18): sprite glitch, then derez into pixels and 0/1 digits ---
      if (deathState.active) {
        deathState.timer--;
        const de = deathState.total - deathState.timer;
        if (de > DEATH_GLITCH) {
          for (const p of deathState.pieces) {
            if (de - DEATH_GLITCH >= p.delay) { p.x += p.vx; p.y += p.vy; p.vy += 0.04; p.alpha = Math.max(0, p.alpha - 0.035); }
          }
        }
        if (de >= DEATH_GLITCH && de < deathState.total - 14) {
          for (let k = 0; k < 2 && deathState.digits.length < 60; k++) {
            deathState.digits.push({ x: deathState.ax + Math.random() * MAID_W, y: deathState.ay + Math.random() * MAID_H,
              vx: (Math.random() - 0.5) * 0.6, vy: -(0.8 + Math.random() * 1.6), alpha: 1, ch: Math.random() < 0.5 ? '0' : '1' });
          }
        }
        for (let i = deathState.digits.length - 1; i >= 0; i--) {
          const d = deathState.digits[i];
          d.x += d.vx; d.y += d.vy; d.alpha -= 0.03;
          if (d.alpha <= 0) deathState.digits.splice(i, 1);
        }
        for (const p of patrollers) { p.x += p.speed * p.dir * virusScale(); if (p.x <= p.minX || p.x + p.width >= p.maxX) p.dir *= -1; }
        for (const b of brutes) { b.x += b.speed * b.dir * virusScale(); if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }
        moveFlyers();
        if (deathState.timer <= 0) {
          deathState.active = false;
          deathState.pieces = []; deathState.digits = [];
          const s = pendingScore;
          pendingScore = 0;
          endRunScreen(s);
        }
        return;
      }

""")
repblock("      if (deathState.active) {\n        for (const p of deathState.pieces) {\n          ctx.save();", "      } else {\n        if (player.glowTimer > 0) {", "      if (deathState.active) {\n        drawDeathAnim(maidKey);\n")
# fade rate
rep("          fadeState.alpha += 0.017;", "          fadeState.alpha += fadeState.rate;")
rep("          fadeState.alpha -= 0.017;\n          if (fadeState.alpha <= 0) { fadeState.alpha = 0; fadeState.active = false; }", "          fadeState.alpha -= fadeState.rate;\n          if (fadeState.alpha <= 0) { fadeState.alpha = 0; fadeState.active = false; fadeState.rate = 0.017; }")
rep("      fadeState.active = true;\n      fadeState.phase = 'out';\n      fadeState.alpha = 0;\n    }", "      fadeState.active = true;\n      fadeState.phase = 'out';\n      fadeState.alpha = 0;\n      fadeState.rate = 0.017;\n    }")
rep("      fadeState.active = false; fadeState.alpha = 0;\n      keys.left = keys.right", "      fadeState.active = false; fadeState.alpha = 0; fadeState.rate = 0.017;\n      keys.left = keys.right")
rep("      deathState.active = false; deathState.pieces = [];\n      pendingScore = 0; score = 0;\n      fadeState.active = false;", "      deathState.active = false; deathState.pieces = []; deathState.digits = [];\n      pendingScore = 0; score = 0;\n      fadeState.active = false;")

# ---- restart: reset in the same tick, fade in from black ----
repblock("    function restartRun() {", "    function escapeHtml", r"""    function restartRun() {
      releaseAllKeys();
      closeGameOverChoices();
      closeNameEdit(false);
      document.getElementById('scoreOverlay').style.display = 'none';
      gamePaused = false;
      deathState.active = false; deathState.pieces = []; deathState.digits = [];
      pendingScore = 0; score = 0; lastRun = null;
      attackState.active = false; attackState.timer = 0;
      // Round 18: the fresh run exists BEFORE the next frame is drawn. (Old: this started a 1 s fade-out over the frozen last frame of the
      // dead run and only called respawn() once the fade reached black, so the previous screen was visible, fading, after pressing restart.)
      respawn();
      fadeState.active = true; fadeState.phase = 'in'; fadeState.alpha = 1; fadeState.rate = RESTART_FADE_RATE;
    }
""")

# ---- score cards: Leaderboard (local now, remote plug-in + offline queue for the LAN server), player name ----
repblock("    function loadHighScores() {", "    // ============================================================\n    // PLAYER", r"""    // Score record v2: { v:2, id, name, score, bits, dist, level, maid, build, ts }   (v1 rows had only name + score: bits/dist show as a dash)
    // Leaderboard = the one place scores go through. Local storage today. A shared LAN leaderboard plugs in by setting
    //   Leaderboard.remote = { fetch(): Promise<Record[]>, submit(record): Promise<void> }  (reject/throw = offline).
    // submit() always keeps the record locally; with a remote it is also queued (localStorage) and sent by flush(), which is retried on
    //   every submit, refresh and the browser's 'online' event, so a record is never lost while the server is unreachable. ids make
    //   re-sends idempotent (merge de-duplicates by id).
    const LB_KEY = 'sonicScores', LB_QUEUE_KEY = 'maidrunScoreQueue', LB_REMOTE_KEY = 'maidrunScoresRemote', LB_NAME_KEY = 'maidrunPlayer';
    const LB_KEEP = 50, LB_SHOW = 10;
    function lbRead(key) { try { const a = JSON.parse(localStorage.getItem(key) || '[]'); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
    function lbWrite(key, arr) { try { localStorage.setItem(key, JSON.stringify(arr)); } catch (e) {} }
    function lbNormalise(r, i) {
      return { v: 2, id: String(r.id || ('v1-' + i + '-' + (r.name || '') + '-' + (r.score || 0))), name: String(r.name || 'Maid').slice(0, 12),
               score: +r.score || 0, bits: r.bits == null ? null : +r.bits, dist: r.dist == null ? null : +r.dist,
               level: r.level || 1, maid: r.maid || '', build: r.build || '', ts: +r.ts || 0 };
    }
    function lbSort(a, b) { return b.score - a.score || (b.bits || 0) - (a.bits || 0) || (a.ts || 0) - (b.ts || 0); }
    const Leaderboard = {
      remote: null,
      _busy: false,
      merge(list) { const seen = new Set(), out = []; for (const r of list.map(lbNormalise).sort(lbSort)) { if (!seen.has(r.id)) { seen.add(r.id); out.push(r); } } return out; },
      all() { return this.merge(lbRead(LB_KEY).concat(lbRead(LB_REMOTE_KEY))); },
      top(n) { return this.all().slice(0, n || LB_SHOW); },
      pending() { return lbRead(LB_QUEUE_KEY).length; },
      makeRecord(name, run) {
        return { v: 2, id: Date.now().toString(36) + Math.random().toString(36).slice(2, 8), name: String(name || 'Maid').slice(0, 12),
                 score: run.score | 0, bits: run.bits | 0, dist: run.dist | 0, level: 1,
                 maid: (typeof curMaid === 'function' && curMaid()) ? curMaid().id : '', build: BUILD_VER, ts: Date.now() };
      },
      submit(rec) {
        const local = lbRead(LB_KEY).map(lbNormalise);
        local.push(rec); local.sort(lbSort);
        lbWrite(LB_KEY, local.slice(0, LB_KEEP));
        if (this.remote) { lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).concat([rec])); this.flush(); }
        return rec;
      },
      async flush() {
        if (!this.remote || this._busy) return 0;
        this._busy = true; let sent = 0;
        try {
          for (;;) {
            const q = lbRead(LB_QUEUE_KEY); if (!q.length) break;
            const head = q[0];
            try { await this.remote.submit(head); } catch (e) { break; }
            lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).filter(r => r.id !== head.id)); sent++;
          }
        } finally { this._busy = false; }
        return sent;
      },
      async refresh() {
        if (!this.remote) return false;
        try { const list = await this.remote.fetch(); lbWrite(LB_REMOTE_KEY, this.merge(list).slice(0, LB_KEEP)); await this.flush(); return true; }
        catch (e) { return false; }
      },
      rename(id, name) {
        lbWrite(LB_KEY, lbRead(LB_KEY).map(lbNormalise).map(r => r.id === id ? Object.assign({}, r, { name: String(name).slice(0, 12) }) : r));
      },
    };
    window.addEventListener('online', () => { Leaderboard.flush(); Leaderboard.refresh(); });
    function loadHighScores() { return Leaderboard.top(LB_SHOW); }
    function saveHighScore(name, pts, run) {
      Leaderboard.submit(Leaderboard.makeRecord(name, Object.assign({ bits: bitsTotal, dist: runDist() }, run || {}, { score: pts })));
      return Leaderboard.top(LB_SHOW);
    }
    function cleanName(n) { return String(n || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 12); }
    function getPlayerName() { try { return cleanName(localStorage.getItem(LB_NAME_KEY)); } catch (e) { return ''; } }
    function setPlayerName(n) { n = cleanName(n); if (n) { try { localStorage.setItem(LB_NAME_KEY, n); } catch (e) {} } return n; }

""")

# ---- name editor ----
rep("    function showHighScoreEntry(pts) {", r"""    let nameEditOpen = false;
    function openNameEdit() {
      const ov = document.getElementById('nameEditOverlay'), input = document.getElementById('nameEditInput');
      if (!ov || nameEditOpen) return;
      releaseAllKeys();
      nameEditOpen = true; ov.style.display = 'block';
      input.value = getPlayerName(); input.focus(); input.select();
    }
    function closeNameEdit(save) {
      const ov = document.getElementById('nameEditOverlay'), input = document.getElementById('nameEditInput');
      if (!ov || !nameEditOpen) return;
      if (save) {
        const n = setPlayerName(input.value);
        if (n && lastRun && lastRun.id) Leaderboard.rename(lastRun.id, n);
      }
      nameEditOpen = false; ov.style.display = 'none';
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
      if (gameOverChoicesOpen || document.getElementById('scoreOverlay').style.display === 'block') renderGameOverCard();
    }
    document.addEventListener('DOMContentLoaded', function() {
      const inp = document.getElementById('nameEditInput');
      inp.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Enter') closeNameEdit(true); else if (e.key === 'Escape') closeNameEdit(false); });
      document.getElementById('nameEditSave').addEventListener('click', () => closeNameEdit(true));
      document.getElementById('nameEditCancel').addEventListener('click', () => closeNameEdit(false));
      document.getElementById('lbRenameBtn').addEventListener('click', openNameEdit);
    });

    // End of a run: score card. First time (no stored name) ask for it, afterwards the record is filed straight away.
    function endRunScreen(pts) {
      lastRun = { score: pts, bits: bitsTotal, dist: runDist(), id: null };
      const name = getPlayerName();
      if (pts > 0 && !name) { showHighScoreEntry(pts); return; }
      if (pts > 0) lastRun.id = Leaderboard.submit(Leaderboard.makeRecord(name, lastRun)).id;
      showGameOverChoices(pts);
    }
    function statBox(label, val, col) {
      return '<div style="border:2px solid ' + col + '; background:#0d1117; padding:5px 14px; min-width:104px;"><div style="color:#8899aa; font-size:11px; letter-spacing:2px;">' + label +
             '</div><div style="color:' + col + '; font-size:24px; font-weight:bold;">' + escapeHtml(val) + '</div></div>';
    }
    function lbRow(rank, r, hi, head) {
      const row = document.createElement('div');
      row.className = 'lbRow' + (hi ? ' lbMine' : '') + (head ? ' lbHead' : '');
      row.style.cssText = 'display:grid; grid-template-columns:36px 1fr 78px 62px 70px; gap:4px; padding:3px 8px; font-size:' + (head ? 11 : 14) + 'px; border-bottom:1px solid #222;' +
        (head ? 'color:#667788; letter-spacing:1px;' : '') + (hi ? 'background:rgba(0,212,255,0.16); box-shadow:inset 3px 0 0 #00d4ff;' : '');
      const dash = '\u2014';
      const cells = head ? ['#', 'NAME', 'SCORE', 'BITS', 'DIST'] :
        [rank, escapeHtml(r.name), String(r.score), r.bits == null ? dash : String(r.bits), r.dist == null ? dash : r.dist + 'm'];
      const cols = ['', '', 'text-align:right; color:#00d4ff;', 'text-align:right; color:#ffc23a;', 'text-align:right; color:#7df9ff;'];
      row.innerHTML = cells.map((c, i) => '<span style="' + (head ? (i > 1 ? 'text-align:right;' : '') : cols[i]) + ' overflow:hidden; white-space:nowrap;">' + c + '</span>').join('');
      return row;
    }
    function renderLeaderboardTable(hiId) {
      const list = document.getElementById('leaderboardList');
      list.innerHTML = '';
      const all = Leaderboard.all(), top = all.slice(0, LB_SHOW);
      if (!top.length) { list.innerHTML = '<div style="color:#8899aa; padding:24px; font-size:16px; text-align:center;">No scores recorded yet. Go clean some bugs!</div>'; return; }
      list.appendChild(lbRow('', null, false, true));
      top.forEach((r, i) => list.appendChild(lbRow(i === 0 ? '\uD83E\uDD47' : i === 1 ? '\uD83E\uDD48' : i === 2 ? '\uD83E\uDD49' : (i + 1) + '.', r, r.id === hiId, false)));
      const k = hiId ? all.findIndex(r => r.id === hiId) : -1;
      if (k >= LB_SHOW) list.appendChild(lbRow((k + 1) + '.', all[k], true, false));      // her run, when it is not in the top 10
    }
    // The game-over card: this run's score / bits / distance on top, the leaderboard below with the run highlighted
    function renderGameOverCard() {
      const run = lastRun || { score: 0, bits: bitsTotal, dist: runDist(), id: null };
      document.getElementById('runStats').innerHTML = '<div style="display:flex; gap:10px; justify-content:center; margin:0 0 10px;">' +
        statBox('SCORE', String(run.score), '#00d4ff') + statBox('BITS', String(run.bits), '#ffc23a') + statBox('DISTANCE', run.dist + 'm', '#7df9ff') + '</div>';
      const rank = run.id ? Leaderboard.all().findIndex(r => r.id === run.id) : -1;
      document.getElementById('lbHeading').textContent = rank === 0 ? '\u2605 NEW HIGH SCORE \u2605' : 'SYSTEM CRASH';
      renderLeaderboardTable(run.id);
      document.getElementById('lbPlayerName').textContent = getPlayerName() || '(not set)';
    }

    function showHighScoreEntry(pts) {""")
rep("      document.getElementById('finalRings').textContent = ringCount;", "      document.getElementById('finalRings').textContent = bitsTotal;\n      document.getElementById('finalDist').textContent = runDist();")
rep("      input.value = '';\n      input.focus();\n      gamePaused = true;", "      input.value = '';\n      input.focus();\n      gamePaused = true;\n      document.getElementById('lbPlayerName').textContent = getPlayerName() || '(not set)';")
repblock("    function submitScore() {", "    // ---- Game over: Restart", r"""    function submitScore() {
      const name = setPlayerName(document.getElementById('nameInput').value) || setPlayerName('Maid');
      const pts = parseInt(document.getElementById('finalScore').textContent, 10) || 0;
      if (!lastRun) lastRun = { score: pts, bits: bitsTotal, dist: runDist(), id: null };
      lastRun.id = Leaderboard.submit(Leaderboard.makeRecord(name, Object.assign({}, lastRun, { score: pts }))).id;
      showGameOverChoices(pts);
    }

""")
repblock("    function showGameOverChoices(pts) {", "    function openGameOverChoices() {", r"""    function showGameOverChoices(pts) {
      document.getElementById('finalScore').textContent = pts;
      lastRun = Object.assign({ bits: bitsTotal, dist: runDist(), id: null }, lastRun || {}, { score: pts });
      document.getElementById('scoreEntrySection').style.display = 'none';
      renderGameOverCard();
      document.getElementById('leaderboardSection').style.display = 'block';
      document.getElementById('scoreOverlay').style.display = 'block';
      openGameOverChoices();
      if (Leaderboard.remote) Leaderboard.refresh().then(ok => { if (ok && gameOverChoicesOpen) renderGameOverCard(); });
    }
""")
rep("      else if (k === 'm' || k === 'M') gameOverChangeMaid();\n", "      else if (k === 'm' || k === 'M') gameOverChangeMaid();\n      else if ((k === 'n' || k === 'N') && !e.repeat) openNameEdit();\n")
repblock("    function viewHighScores() {", "    // Universal title-screen start helper", r"""    function viewHighScores() {
      document.getElementById('runStats').innerHTML = '';
      document.getElementById('lbHeading').textContent = '\u2554\u2550\u2550 TOP 10 \u2550\u2550\u2557';
      renderLeaderboardTable(null);
      document.getElementById('lbPlayerName').textContent = getPlayerName() || '(not set)';
      document.getElementById('scoreEntrySection').style.display = 'none';
      document.getElementById('leaderboardSection').style.display = 'block';
      closeGameOverChoices();
      document.getElementById('restartBtn').textContent = 'Back';
      document.getElementById('scoreOverlay').style.display = 'block';
      if (Leaderboard.remote) Leaderboard.refresh().then(ok => { if (ok && document.getElementById('scoreOverlay').style.display === 'block') renderLeaderboardTable(null); });
    }

""")
# title: player chip (top right), click or N to edit
rep("      drawTitleButton(TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H, 'HIGH SCORES', '#ff3366');", r"""      drawTitleButton(TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H, 'HIGH SCORES', '#ff3366');
      { const pn = getPlayerName();                                       // round 18: player name chip (N or click to change)
        ctx.textAlign = 'right'; ctx.textBaseline = 'middle'; ctx.font = 'bold 13px monospace';
        ctx.fillStyle = pn ? '#ffd6f4' : '#8899aa';
        ctx.fillText((pn ? 'PLAYER: ' + pn : 'PLAYER: not set') + '   [N] ' + (pn ? 'change' : 'set'), MENU_W - 14, 16); }""")
rep("    function titlePointer(mx, my) {\n", "    function titlePointer(mx, my) {\n      if (my < 32 && mx > MENU_W - 300) { SFX.menuBlip(); openNameEdit(); return; }\n")

# ---- death animation drawing ----
rep("    function respawn() {", r"""    function gTick() { return glitchTickOverride !== null ? glitchTickOverride : Math.floor(performance.now() / 55); }
    function drawDeathAnim(maidKey) {
      const d = deathState, de = d.total - d.timer, img = IMG[maidKey];
      if (!img || !img.complete || !img.naturalWidth) return;
      const fr = maidFrame('hurt'), flip = d.facing < 0, tk = gTick();
      ctx.save();
      if (flip) { ctx.translate(2 * (d.ax + MAID_W / 2), 0); ctx.scale(-1, 1); }
      if (de <= DEATH_GLITCH) {
        // glitch: the sprite tears into shifting horizontal slices and blinks, harder and harder
        const k = de / DEATH_GLITCH, amp = 1.5 + 12 * k, N = 16, sh = fr[3] / N, dh = MAID_H / N;
        if (!(de > 3 && skyHash(tk, 301) < 0.22 * k)) {
          for (let i = 0; i < N; i++) {
            const off = skyHash(tk, 310 + i) < 0.4 ? (skyHash(tk, 340 + i) - 0.5) * 2 * amp : 0;
            ctx.drawImage(img, fr[0], fr[1] + i * sh, fr[2], sh, d.ax + off, d.ay + i * dh, MAID_W, dh + 0.6);
          }
        }
      } else {
        // derez: the sprite's own pixels (6x12 blocks) break away top to bottom, with a scan line sweeping down her
        const cw = MAID_W / DEATH_COLS, ch = MAID_H / DEATH_ROWS, sw = fr[2] / DEATH_COLS, sh = fr[3] / DEATH_ROWS;
        for (const p of d.pieces) {
          if (p.alpha <= 0) continue;
          const s = 0.35 + 0.65 * p.alpha;
          ctx.globalAlpha = p.alpha;
          ctx.drawImage(img, fr[0] + p.c * sw, fr[1] + p.r * sh, sw, sh, p.x + cw * (1 - s) / 2, p.y + ch * (1 - s) / 2, cw * s, ch * s);
        }
        ctx.globalAlpha = 1;
        const sp = de - DEATH_GLITCH;
        if (sp < 16) { ctx.globalAlpha = 0.85 * (1 - sp / 16); ctx.fillStyle = '#7df9ff'; ctx.fillRect(d.ax - 14, d.ay + Math.min(1, sp / 14) * MAID_H, MAID_W + 28, 2); ctx.globalAlpha = 1; }
      }
      ctx.restore();
      ctx.save();
      ctx.font = 'bold 12px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (const g of d.digits) { ctx.globalAlpha = Math.max(0, g.alpha); ctx.fillStyle = g.ch === '1' ? '#7df9ff' : maidTheme(); ctx.fillText(g.ch, g.x, g.y); }
      ctx.restore();
    }
    function deathGlitchLevel() {
      if (!deathState.active) return 0;
      const de = deathState.total - deathState.timer;
      return de <= DEATH_GLITCH ? 0.45 + 0.55 * de / DEATH_GLITCH : Math.max(0, 1 - (de - DEATH_GLITCH) / (deathState.total - DEATH_GLITCH)) * 0.9;
    }
    function corruptLevel() { return Math.min(1, corruption / CORRUPT_FULL) * GLITCH_CAP; }

    // ---- screen glitch (corruption meter + death): scanline tears, RGB split, flicker. Offsets are small and thin, so pits / traps stay where they are. ----
    function glitchBuf(i) {
      if (!glitchBufs[i]) glitchBufs[i] = document.createElement('canvas');
      const b = glitchBufs[i];
      if (b.width !== canvas.width || b.height !== canvas.height) { b.width = canvas.width; b.height = canvas.height; }
      return b;
    }
    function applyGlitch(level, big) {
      if (level <= 0.04) return;
      const W = canvas.width, H = canvas.height, kx = W / VIEW_W, ky = H / VIEW_H, tk = gTick(), m = big ? 1.8 : 1;
      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      // scanline tears: thin strips (2-7 units tall) shifted sideways by at most 3 + 9 * level units
      if (skyHash(tk, 901) < 0.3 + level * 0.55) {
        const n = Math.round(level * 5 * (big ? 1.4 : 1));
        for (let i = 0; i < n; i++) {
          const hh = Math.max(1, Math.round((2 + skyHash(tk, 910 + i) * 5) * ky)), y0 = Math.floor(skyHash(tk, 920 + i) * (VIEW_H - 8) * ky);
          const dx = (skyHash(tk, 930 + i) - 0.5) * 2 * (3 + 9 * level) * m * kx;
          ctx.drawImage(canvas, 0, y0, W, hh, dx, y0, W, hh);
        }
      }
      // RGB split: red channel left, cyan right, in pulses (more often as it rises)
      if (level >= 0.25 && skyHash(tk, 950) < (level - 0.15) * 0.9 + (big ? 0.3 : 0)) {
        const d = Math.max(1, Math.round((1 + 2.5 * level) * m * kx));
        const A = glitchBuf(0), B = glitchBuf(1), a = A.getContext('2d'), b = B.getContext('2d');
        a.globalCompositeOperation = 'copy'; a.drawImage(canvas, 0, 0); a.globalCompositeOperation = 'multiply'; a.fillStyle = '#00ffff'; a.fillRect(0, 0, W, H);
        b.globalCompositeOperation = 'copy'; b.drawImage(canvas, 0, 0); b.globalCompositeOperation = 'multiply'; b.fillStyle = '#ff0000'; b.fillRect(0, 0, W, H);
        ctx.globalCompositeOperation = 'source-over'; ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
        ctx.globalCompositeOperation = 'lighter'; ctx.drawImage(B, -d, 0); ctx.drawImage(A, d, 0);
        ctx.globalCompositeOperation = 'source-over';
      }
      // flicker: a brief dim (never more than ~13 %) or a faint bright flash
      const fl = skyHash(tk, 970);
      if (fl < level * (big ? 0.5 : 0.28)) {
        ctx.fillStyle = fl < level * 0.08 ? 'rgba(255,255,255,' + (0.05 + 0.05 * level).toFixed(3) + ')' : 'rgba(0,0,0,' + (0.05 + 0.08 * level).toFixed(3) + ')';
        ctx.fillRect(0, 0, W, H);
      }
      // slow scan bar
      if (level > 0.35) {
        const by = ((tk * 6) % (VIEW_H + 60)) - 30;
        ctx.fillStyle = 'rgba(125,249,255,' + (0.035 + 0.04 * level).toFixed(3) + ')';
        ctx.fillRect(0, by * ky, W, 22 * ky);
      }
      ctx.restore();
    }

    // ---- HUD: corruption meter, left of the bit counter ----
    function drawCorruptionMeter() {
      const f = Math.min(1, corruption / CORRUPT_FULL), full = corruption >= CORRUPT_FULL, tk = gTick();
      const x = VIEW_W - 262 - 176, y = 5, w = 168, h = 24;
      ctx.save();
      if (f > 0.6) ctx.translate((skyHash(tk, 880) - 0.5) * 2 * (f - 0.5) * 3, 0);
      const blink = full && (Math.floor(performance.now() / 250) & 1);
      ctx.globalAlpha = f > 0 ? 1 : 0.65;
      ctx.fillStyle = 'rgba(13,17,23,0.78)'; ctx.fillRect(x, y, w, h);
      ctx.strokeStyle = full ? (blink ? '#ffffff' : '#ff2b5c') : corruptFlash > 0 ? '#ff2bd6' : f > 0.5 ? '#c0399e' : '#2a5a6a'; ctx.lineWidth = 1.5; ctx.strokeRect(x, y, w, h);
      ctx.font = 'bold 9px monospace'; ctx.textBaseline = 'top'; ctx.textAlign = 'left';
      ctx.fillStyle = full ? '#ff5c7a' : '#9fb4c8';
      ctx.fillText(full ? 'CORRUPTED - BITS DRAINING' : 'CORRUPTION', x + 6, y + 3);
      if (!full) { ctx.textAlign = 'right'; ctx.fillStyle = f > 0.5 ? '#ff7ad9' : '#9fb4c8'; ctx.fillText(Math.round(corruption) + '%', x + w - 6, y + 3); }
      const bx = x + 6, by = y + 14, bw = w - 12, bh = 6;
      ctx.fillStyle = '#1a2230'; ctx.fillRect(bx, by, bw, bh);
      if (f > 0) {
        const g = ctx.createLinearGradient(bx, 0, bx + bw, 0);
        g.addColorStop(0, '#2ee59d'); g.addColorStop(0.5, '#ffd166'); g.addColorStop(1, '#ff2b5c');
        ctx.fillStyle = g; ctx.fillRect(bx, by, bw * f, bh);
      }
      ctx.fillStyle = 'rgba(13,17,23,0.9)';
      for (let i = 1; i < 5; i++) ctx.fillRect(bx + bw * i / 5 - 0.5, by, 1, bh);       // 20 % ticks = one skipped virus each
      ctx.restore();
    }
    function respawn() {""")
rep("      // --- Fade overlay ---\n      if (fadeState.active || fadeState.alpha > 0) {", r"""      // --- Round 18: screen glitch (corruption meter / death) and the death flash, under the HUD ---
      applyGlitch(Math.max(corruptLevel(), deathGlitchLevel()), deathState.active);
      if (deathState.active && deathState.total - deathState.timer <= 4) {
        ctx.globalAlpha = 0.4 * (1 - (deathState.total - deathState.timer) / 4); ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, VIEW_W, VIEW_H); ctx.globalAlpha = 1;
      }

      // --- Fade overlay ---
      if (fadeState.active || fadeState.alpha > 0) {""")
rep("      drawBitCounter();\n      drawUsbHud();", "      drawBitCounter();\n      drawCorruptionMeter();\n      drawUsbHud();")
