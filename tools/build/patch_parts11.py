
# ============ round 11 (20261211i): power-up rework — FIREWALL until hit, WI-FI 10 s, OVERCLOCK slows the world (maid stays normal) ============
# internal identifiers (magnetTimer, shieldActive, speedBoostTimer, 'magnet'/'shield'/'speed') are kept; only behaviour and player-facing text change.

# --- state + world clock ---
rep("""    let speedBoostTimer = 0; // >0 = faster for a while
""","""    let speedBoostTimer = 0; // >0 = OVERCLOCK: the world (enemies, drops) runs at half speed; the maid stays normal
    // Power-up tuning (frames at 60 Hz). FIREWALL has no timer: shieldActive just flags "armed" until it blocks one hit.
    const WIFI_FRAMES = 600;          // WI-FI: 10 s
    const OVERCLOCK_FRAMES = 480;     // OVERCLOCK: 8 s
    const OVERCLOCK_SCALE = 0.5;      // world speed while OVERCLOCK is on
    // World clock: advances by one step * worldScale() per simulation step, so enemy animation and the flyers' hover slow down smoothly with the world.
    let worldClockMs = 0;
    // 1 normally, 0.5 during OVERCLOCK. Only applies in normal gameplay (never during the death animation or the restart fade).
    function worldScale() {
      return (speedBoostTimer > 0 && gameState === 'playing' && !deathState.active && !fadeState.active) ? OVERCLOCK_SCALE : 1;
    }
""")

# --- die(): a real death ends the timed power-ups (the shield branch above it returns first) ---
rep("""      SFX.death();
      // Reset streak""","""      SFX.death();
      magnetTimer = 0; speedBoostTimer = 0;
      // Reset streak""")

# --- advance the world clock once per live simulation step ---
rep("""      if (hitStop > 0) { hitStop--; return; }          // brief freeze on impact
""","""      if (hitStop > 0) { hitStop--; return; }          // brief freeze on impact
      worldClockMs += (1000 / 60) * worldScale();
""")

# --- enemy movement: patrollers + brutes (death loop and live loop share the same text) ---
rep("""        for (const p of patrollers) { p.x += p.speed * p.dir; if (p.x <= p.minX || p.x + p.width >= p.maxX) p.dir *= -1; }""",
    """        for (const p of patrollers) { p.x += p.speed * p.dir * worldScale(); if (p.x <= p.minX || p.x + p.width >= p.maxX) p.dir *= -1; }""")
rep("""        for (const b of brutes) { b.x += b.speed * b.dir; if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }""",
    """        for (const b of brutes) { b.x += b.speed * b.dir * worldScale(); if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }""")
rep("""      for (const p of patrollers) { p.x += p.speed * p.dir; if (p.x <= p.minX || p.x + p.width >= p.maxX) p.dir *= -1; }
      for (const b of brutes) { b.x += b.speed * b.dir; if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }""",
    """      for (const p of patrollers) { p.x += p.speed * p.dir * worldScale(); if (p.x <= p.minX || p.x + p.width >= p.maxX) p.dir *= -1; }
      for (const b of brutes) { b.x += b.speed * b.dir * worldScale(); if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }""")

# --- flyers: drift + hover bob both run on the world clock ---
rep("""    function moveFlyers() {
      const t = Date.now() / 1000;
      for (const f of flyers) {
        f.x += f.speed * f.dir;""","""    function moveFlyers() {
      const t = worldClockMs / 1000, ws = worldScale();
      for (const f of flyers) {
        f.x += f.speed * f.dir * ws;""")

# --- dead-frame animations belong to the enemy, so they slow down too ---
rep("""      for (let i = corpses.length - 1; i >= 0; i--) { if (--corpses[i].timer <= 0) corpses.splice(i, 1); }""",
    """      for (let i = corpses.length - 1; i >= 0; i--) { corpses[i].timer -= worldScale(); if (corpses[i].timer <= 0) corpses.splice(i, 1); }""")

# --- the maid no longer speeds up with OVERCLOCK ---
rep("""      const speedMult = speedBoostTimer > 0 ? 1.5 : 1;
      if (keys.left && !keys.right) {
        player.velX -= ACCEL * speedMult;
        if (player.velX < -RUN_SPEED * speedMult) player.velX = -RUN_SPEED * speedMult;
        player.facing = -1;
      } else if (keys.right && !keys.left) {
        player.velX += ACCEL * speedMult;
        if (player.velX > RUN_SPEED * speedMult) player.velX = RUN_SPEED * speedMult;
        player.facing = 1;""","""      if (keys.left && !keys.right) {
        player.velX -= ACCEL;
        if (player.velX < -RUN_SPEED) player.velX = -RUN_SPEED;
        player.facing = -1;
      } else if (keys.right && !keys.left) {
        player.velX += ACCEL;
        if (player.velX > RUN_SPEED) player.velX = RUN_SPEED;
        player.facing = 1;""")

# --- timers: WI-FI and OVERCLOCK count down; FIREWALL does not ---
rep("""      if (magnetTimer > 0) magnetTimer--;
      if (speedBoostTimer > 0) speedBoostTimer--;
      if (shieldActive > 0) shieldActive--;
""","""      if (magnetTimer > 0) magnetTimer--;
      if (speedBoostTimer > 0 && --speedBoostTimer === 0) SFX.overclockEnd();   // world speeds back up
      // FIREWALL (shieldActive) has no countdown: it stays until die() consumes it
""")

# --- falling power-up drops run on world time ---
rep("""        if (!pu.grounded) {
          pu.velY += 0.6;
          pu.y += pu.velY;""","""        const pws = worldScale();
        if (!pu.grounded) {
          pu.velY += 0.6 * pws;
          pu.y += pu.velY * pws;""")
rep("""        pu.timer--;
        if (pu.timer <= 0) { powerups.splice(i, 1); continue; }""","""        pu.timer -= pws;
        if (pu.timer <= 0) { powerups.splice(i, 1); continue; }""")

# --- pickups ---
rep("""        case 'magnet':
          magnetTimer = 300; // 5 seconds
          break;
        case 'shield':
          shieldActive = 240; // blocks 1 hit (timer = visual duration)
          break;
        case 'speed':
          speedBoostTimer = 300; // 5 seconds
          break;
      }
      SFX.powerup();""","""        case 'magnet':
          magnetTimer = WIFI_FRAMES; // WI-FI: 10 seconds (picking up another refreshes it, no stacking)
          break;
        case 'shield':
          if (shieldActive <= 0) shieldActive = 1; // FIREWALL: armed until it blocks one hit; a second pickup adds nothing
          break;
        case 'speed':
          speedBoostTimer = OVERCLOCK_FRAMES; // OVERCLOCK: world at half speed for 8 seconds (refreshes, no stacking)
          break;
      }
      if (pu.type === 'speed') SFX.overclock(); else SFX.powerup();""")

# --- sounds: OVERCLOCK winds the world down (falling sweep + low thump) and back up (rising sweep) ---
rep("""      shieldBlock() { playTone(900, 300, 0.12, 'square', 0.10); },
""","""      shieldBlock() { playTone(900, 300, 0.12, 'square', 0.10); },
      overclock()   { playLayered([                           // tape-stop style wind-down
                        {freq:1100, endFreq:180, dur:0.45, type:'sawtooth', vol:0.07},
                        {freq:300, endFreq:70, dur:0.50, type:'sine', vol:0.10},
                      ]); },
      overclockEnd(){ playTone(160, 900, 0.22, 'triangle', 0.08); },   // world spins back up
""")

# --- drawing: enemy animation frames run on the world clock; drops too ---
rep("""      const puTime = Date.now() / 300;""","""      const puTime = worldClockMs / 300;""")
a=s.index("      // --- Viruses (sprites face left; flip when moving right) ---"); b=s.index("      // Dead frames (brief, fading)"); count+=1
s=s[:a]+r'''      // --- Viruses (sprites face left; flip when moving right) ---
      // While OVERCLOCK is on, each virus leaves a short lime afterimage so the slowed world reads clearly.
      const ocOn = worldScale() < 1;
      function virusDraw(e, k, dw, dh, ox, oy) {
        const dx = e.x + e.width / 2 - dw / 2, dy = e.y + e.height - dh + oy;
        if (ocOn) {
          ctx.save();
          ctx.globalAlpha = 0.16; ctx.fillStyle = PU_INFO.speed.col;
          ctx.beginPath(); ctx.ellipse(e.x + e.width / 2, e.y + e.height - 2, dw * 0.42, 5, 0, 0, Math.PI * 2); ctx.fill();   // lime glow under the feet
          for (let g = 3; g >= 1; g--) { ctx.globalAlpha = 0.07 + 0.05 * (4 - g); drawSprite(ctx, 'viruses', SV[k], dx - e.dir * g * 9, dy, dw, dh, e.dir > 0); }
          ctx.restore();
        }
        drawSprite(ctx, 'viruses', SV[k], dx, dy, dw, dh, e.dir > 0);
      }
      const pAnim = Math.floor(worldClockMs / 180) % 2;
      for (const p of patrollers) virusDraw(p, pAnim === 0 ? 'ground_move1' : 'ground_move2', 44, 44, 0, 0);
      for (const b of brutes) virusDraw(b, pAnim === 0 ? 'brute_move1' : 'brute_move2', 60, 60, 0, 0);
      const fAnim = Math.floor(worldClockMs / 120) % 2;
      for (const f of flyers) {
        // flyers are centred on their box rather than standing on it
        const k = fAnim === 0 ? 'flyer_fly1' : 'flyer_fly2', dx = f.x + f.width / 2 - 26, dy = f.y + f.height / 2 - 30;
        if (ocOn) {
          ctx.save(); ctx.globalAlpha = 0.14; ctx.fillStyle = PU_INFO.speed.col;
          ctx.beginPath(); ctx.arc(f.x + f.width / 2, f.y + f.height / 2, 20, 0, Math.PI * 2); ctx.fill();
          for (let g = 3; g >= 1; g--) { ctx.globalAlpha = 0.07 + 0.05 * (4 - g); drawSprite(ctx, 'viruses', SV[k], dx - f.dir * g * 9, dy, 52, 52, f.dir > 0); }
          ctx.restore();
        }
        drawSprite(ctx, 'viruses', SV[k], dx, dy, 52, 52, f.dir > 0);
      }
'''+s[b:]

# --- FIREWALL bubble: clearly visible for as long as it is armed ---
rep("""          ctx.globalAlpha = 0.25 + Math.sin(Date.now() / 120) * 0.08;
          ctx.strokeStyle = PU_INFO.shield.col; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.ellipse(player.x + player.width / 2, player.y + player.height / 2 - 6, 30, 40, 0, 0, Math.PI * 2); ctx.stroke();""",
"""          const sbx = player.x + player.width / 2, sby = player.y + player.height / 2 - 6, sbp = Math.sin(Date.now() / 160) * 0.1;
          ctx.globalAlpha = 0.10 + sbp * 0.5; ctx.fillStyle = PU_INFO.shield.col;
          ctx.beginPath(); ctx.ellipse(sbx, sby, 30, 40, 0, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 0.65 + sbp; ctx.strokeStyle = PU_INFO.shield.col; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.ellipse(sbx, sby, 30, 40, 0, 0, Math.PI * 2); ctx.stroke();""")

# --- OVERCLOCK screen tint + vignette (screen space, under the HUD) ---
rep("""      // --- Fade overlay ---
      if (fadeState.active || fadeState.alpha > 0) {""","""      // --- OVERCLOCK tint: faint lime wash + lime vignette while the world is slowed ---
      if (worldScale() < 1) {
        const ocFade = Math.min(1, speedBoostTimer / 30);   // fades out over the last half second
        ctx.save();
        ctx.globalAlpha = 0.07 * ocFade; ctx.fillStyle = PU_INFO.speed.col; ctx.fillRect(0, 0, canvas.width, canvas.height);
        const vg = ctx.createRadialGradient(canvas.width / 2, canvas.height / 2, canvas.height * 0.35, canvas.width / 2, canvas.height / 2, canvas.width * 0.62);
        vg.addColorStop(0, 'rgba(182,255,59,0)'); vg.addColorStop(1, 'rgba(182,255,59,0.28)');
        ctx.globalAlpha = ocFade; ctx.fillStyle = vg; ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.restore();
      }

      // --- Fade overlay ---
      if (fadeState.active || fadeState.alpha > 0) {""")

# --- HUD rows: WI-FI 10 s bar + countdown, FIREWALL "ACTIVE" (no bar), OVERCLOCK 8 s bar + countdown ---
a=s.index("      let puHudY = 36;"); b=s.index("      // Score HUD"); count+=1
s=s[:a]+r'''      let puHudY = 36;
      function puHudRow(sheetKey, info, pulse, pct, secs) {
        ctx.globalAlpha = 0.4 + Math.sin(Date.now() / pulse) * 0.15;
        drawSprite(ctx, 'powerups', SPU[sheetKey], 12, puHudY, 18, 18); ctx.globalAlpha = 1;   // icon pulses, label stays readable
        ctx.fillStyle = info.col;
        ctx.font = 'bold 13px monospace';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'top';
        ctx.fillText(info.label, 34, puHudY + 2);
        if (pct === null) {                                   // no timer: just show it is armed
          ctx.fillText('ACTIVE', 120, puHudY + 2);
        } else {
          ctx.fillStyle = '#333';
          ctx.fillRect(120, puHudY + 4, 100, 8);
          ctx.fillStyle = info.col;
          ctx.fillRect(120, puHudY + 4, 100 * pct, 8);
          ctx.fillText(secs + 's', 226, puHudY + 2);
        }
        puHudY += 22;
      }
      if (magnetTimer > 0) puHudRow('magnet', PU_INFO.magnet, 100, magnetTimer / WIFI_FRAMES, Math.ceil(magnetTimer / 60));
      if (shieldActive > 0) puHudRow('shield', PU_INFO.shield, 120, null, 0);
      if (speedBoostTimer > 0) puHudRow('speed', PU_INFO.speed, 80, speedBoostTimer / OVERCLOCK_FRAMES, Math.ceil(speedBoostTimer / 60));
      ctx.globalAlpha = 1;

'''+s[b:]
