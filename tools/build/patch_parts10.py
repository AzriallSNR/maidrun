
# ============ round 9 (20261211g): BITS replace rings; bit counter eras + milestones; WI-FI / FIREWALL / OVERCLOCK; no Kenney art left ============
# internal identifiers (ringCount, homingRings, scatterRings, ...) are kept so the existing test suite keeps working; every player-facing word changes.

# --- sprite tables: drop Kenney SI/SH, add our own bits + power-up sheets ---
a=s.index("    // Pre-computed sprite coordinates from Kenney Platformer Pack (CC0)"); b=s.index("    // --- MAIDRUN cast"); count+=1
s=s[:a]+r'''    // Sprite coordinates. All art is MAIDRUN original work (no third-party sprites).
    // Format: 'name':[sx, sy, sw, sh]

    // --- Bits sheet (1024x128): 7 flip frames '1' -> edge -> '0' (128x128) + bit-counter icon ---
    const SB = {
      flip: [[0,0,128,128],[128,0,128,128],[256,0,128,128],[384,0,128,128],[512,0,128,128],[640,0,128,128],[768,0,128,128]],
      icon: [896,0,128,128]
    };
    const BIT_FLIP_SEQ = [0,0,0,1,2,3,4,5,6,6,6,5,4,3,2,1];   // coin-spin: 1 squashes to its edge, comes back as 0, and back
    function bitFrame(phase, speed) {
      const n = BIT_FLIP_SEQ.length;
      return SB.flip[BIT_FLIP_SEQ[(Math.floor(Date.now() / (speed || 70) + phase * 2.546) % n + n) % n]];
    }

    // --- Power-ups sheet (384x128): WI-FI (was magnet), FIREWALL (was shield), OVERCLOCK (was speed) ---
    const SPU = { magnet: [0,0,128,128], shield: [128,0,128,128], speed: [256,0,128,128] };
    const PU_INFO = {
      magnet: { label: 'WI-FI', col: '#3fd8ff' },
      shield: { label: 'FIREWALL', col: '#ff7a2b' },
      speed:  { label: 'OVERCLOCK', col: '#b6ff3b' }
    };

    // --- Bit economy, milestones and bit-counter eras ---
    const SHOT_COST = 4;                                     // a nibble per lightning shot
    const BIT_MILESTONES = [8, 16, 32, 64, 128, 256, 512, 1024];
    const ERA_COL = ['#ffc23a', '#a59dff', '#ff8800', '#ffffff', '#ffc20e', '#ff2bd6', '#ff2bd6', '#ff2bd6', '#ff2bd6'];
    let bitEra = 0;              // highest milestone reached this run (0 = none, 1 = 8-bit ... 8 = 1024-bit); kept when bits are lost
    let milestoneBanner = null;  // { text, timer, max, era }
    let milestoneLog = [];       // milestones hit this run (for tests / game over)

    // 3x5 pixel font for the blocky 8-bit look
    const PIX3x5 = {
      '0':'111101101101111','1':'010110010010111','2':'111001111100111','3':'111001111001111','4':'101101111001001',
      '5':'111100111001111','6':'111100111101111','7':'111001001001001','8':'111101111101111','9':'111101111001111',
      'B':'110101110101110','I':'111010010010111','T':'111010010010010','S':'011100010001110','-':'000000111000000',
      '!':'010010010000010','E':'111100110100111','R':'110101110101101','A':'010101111101101',' ':'000000000000000'
    };
    function pixText(str, x, y, px, col, align) {
      const adv = 4 * px, w = str.length * adv - px;
      let sx = align === 'center' ? x - w / 2 : align === 'right' ? x - w : x;
      ctx.fillStyle = col;
      for (const ch of str) {
        const g = PIX3x5[ch];
        if (g) for (let i = 0; i < 15; i++) if (g[i] === '1') ctx.fillRect(Math.round(sx + (i % 3) * px), Math.round(y + Math.floor(i / 3) * px), px, px);
        sx += adv;
      }
      return w;
    }

'''+s[b:]

# --- loader: our sheets instead of the Kenney ones ---
rep('''        items: 'assets/Spritesheets/spritesheet_items.png',
        hud: 'assets/Spritesheets/spritesheet_hud.png',
''','''        bits: 'assets/Spritesheets/spritesheet_bits.png',
        powerups: 'assets/Spritesheets/spritesheet_powerups.png',
''')

# --- names / text ---
rep('<title>MAIDRUN — Ring of the System</title>','<title>MAIDRUN — Bit by Bit</title>')
rep('''    // MAIDRUN — Ring of the System''','''    // MAIDRUN — Bit by Bit''')
rep('''    // and a ring system.''','''    // and a bit system (bits flip 1/0; milestones at powers of two).''')
rep('''<h3 style="color:#ffd700; font-size:22px; margin-bottom:12px;">⭘ <span id="finalRings">0</span> rings</h3>''',
    '''<h3 style="color:#ffc23a; font-size:22px; margin-bottom:12px;">BITS: <span id="finalRings">0</span> <span id="finalEra" style="color:#a59dff; font-size:14px;"></span></h3>''')
rep('''      document.getElementById('finalRings').textContent = ringCount;''','''      document.getElementById('finalRings').textContent = ringCount;
      document.getElementById('finalEra').textContent = bitEra ? '\u2022 reached ' + BIT_MILESTONES[bitEra - 1] + '-BIT' : '';''')
rep("""ctx.fillText('Collect the rings. Clean the system.', canvas.width / 2, 180);""","""ctx.fillText('Collect the bits. Clean the system.', canvas.width / 2, 180);""")
rep("""ctx.fillText('(+' + (streak * 5) + ' bonus/ring)', 0, 15);""","""ctx.fillText('(+' + (streak * 5) + ' bonus/bit)', 0, 15);""")
rep("""        // Homing rings also take out brutes and flyers (design call: the 5-ring cost earns it)""","""        // Lightning shots also take out brutes and flyers (design call: the 4-bit cost earns it)""")

# --- shot costs a nibble ---
rep('''      if (ringCount < 5) {                             // not enough rings: small cue, no cast''','''      if (ringCount < SHOT_COST) {                     // not enough bits (a nibble): small cue, no cast''')
rep("""text: 'NEED 5 RINGS', timer: 34""","""text: 'NEED ' + SHOT_COST + ' BITS', timer: 34""")
rep('''      ringCount -= 5;
      ringPopTimer = 15;''','''      ringCount -= SHOT_COST;
      ringPopTimer = 15;''')

# --- no more reset-to-zero at 100: milestones at powers of two instead ---
rep('''          // Check for 100 rings
''','')
rep('''          if (ringCount >= RING_FULL) {
            triggerRingFull();
          }''','''          checkBitMilestone();''',2)
rep('''      ringFullFlash = 0;
      ringPopTimer = 0;
''','''      ringFullFlash = 0;
      ringPopTimer = 0;
      bitEra = 0; milestoneBanner = null; milestoneLog = [];
''')
rep('''      if (ringPopTimer > 0) ringPopTimer--;
''','''      if (ringPopTimer > 0) ringPopTimer--;
      if (milestoneBanner && --milestoneBanner.timer <= 0) milestoneBanner = null;
''')
rep('''    // ============================================================
    // HOMING RING (optional — steer toward nearest enemy)''','''    // ============================================================
    // BIT MILESTONES (8, 16, 32 ... 1024): banner + chiptune + bit-counter era
    // ============================================================
    function checkBitMilestone() {
      while (bitEra < BIT_MILESTONES.length && ringCount >= BIT_MILESTONES[bitEra]) {
        const m = BIT_MILESTONES[bitEra];
        bitEra++;
        milestoneLog.push(m);
        milestoneBanner = { text: m + '-BIT!', timer: 100, max: 100, era: bitEra };
        SFX.milestone(bitEra);
        ringPopTimer = 24; ringFullEffect = 60; ringFullFlash = 6;
        const col = ERA_COL[Math.min(bitEra, ERA_COL.length - 1)];
        for (let i = 0; i < 14; i++) {
          const ang = Math.random() * Math.PI * 2, sp = 1.5 + Math.random() * 4;
          trailParticles.push({ x: player.x + player.width / 2, y: player.y + player.height / 2, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp,
            alpha: 1, life: 30 + Math.random() * 20, maxLife: 50, size: 2 + Math.random() * 3, color: col });
        }
      }
    }

    // Era plate behind the bit counter / milestone banner
    function eraPlate(x, y, w, h, e) {
      if (e === 1) {                                            // 8-bit: C64 blues, chunky border
        ctx.fillStyle = '#40318d'; ctx.fillRect(x, y, w, h);
        ctx.fillStyle = '#7869c4'; ctx.fillRect(x, y, w, 2); ctx.fillRect(x, y + h - 2, w, 2); ctx.fillRect(x, y, 2, h); ctx.fillRect(x + w - 2, y, 2, h);
      } else if (e === 2) {                                     // 16-bit: Amiga/Mega Drive bevelled blue panel
        const g = ctx.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, '#0066cc'); g.addColorStop(1, '#002255');
        ctx.fillStyle = g; ctx.fillRect(x, y, w, h);
        ctx.fillStyle = '#ffffff'; ctx.fillRect(x, y, w, 1); ctx.fillRect(x, y, 1, h);
        ctx.fillStyle = '#000000'; ctx.fillRect(x, y + h - 1, w, 1); ctx.fillRect(x + w - 1, y, 1, h);
      } else if (e === 3) {                                     // 32-bit: PS1-style grey glass + four-colour strip
        ctx.fillStyle = 'rgba(24,24,32,0.85)'; ctx.fillRect(x, y, w, h);
        ctx.strokeStyle = '#8a8a99'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
        const pc = ['#40e0a0', '#ff5468', '#7ea6ff', '#f78fd5'];
        for (let i = 0; i < 4; i++) { ctx.fillStyle = pc[i]; ctx.fillRect(x + 2 + i * (w - 4) / 4, y + h - 3, (w - 4) / 4, 2); }
      } else if (e === 4) {                                     // 64-bit: N64-style four-colour frame
        ctx.fillStyle = 'rgba(10,10,14,0.85)'; ctx.fillRect(x, y, w, h);
        const nc = ['#e4002b', '#00a650', '#0068b7', '#ffc20e'];
        const sides = [[x, y, x + w, y], [x + w, y, x + w, y + h], [x + w, y + h, x, y + h], [x, y + h, x, y]];
        ctx.lineWidth = 2;
        for (let i = 0; i < 4; i++) { ctx.strokeStyle = nc[i]; ctx.beginPath(); ctx.moveTo(sides[i][0], sides[i][1]); ctx.lineTo(sides[i][2], sides[i][3]); ctx.stroke(); }
      } else if (e >= 5) {                                      // 128-bit and up: modern neon
        ctx.fillStyle = 'rgba(11,11,26,0.8)'; ctx.fillRect(x, y, w, h);
        ctx.save(); ctx.shadowColor = '#ff2bd6'; ctx.shadowBlur = 10; ctx.strokeStyle = '#ff2bd6'; ctx.lineWidth = 1.5;
        ctx.strokeRect(x + 1, y + 1, w - 2, h - 2); ctx.restore();
      }
    }
    // Era-styled text (non-pixel eras). Returns its width.
    function eraText(str, x, y, e, size, deny, align) {
      ctx.save();
      ctx.font = 'bold ' + size + 'px monospace'; ctx.textBaseline = 'middle'; ctx.textAlign = align || 'left';
      let col = deny ? '#ff4757' : '#ffc23a';
      const o = Math.max(1, Math.round(size / 16));
      if (e === 2) { ctx.fillStyle = '#ff8800'; ctx.fillText(str, x + o, y + o); if (!deny) col = '#ffffff'; }
      else if (e === 3) { if (!deny) { const g = ctx.createLinearGradient(0, y - size / 2, 0, y + size / 2); g.addColorStop(0, '#ffffff'); g.addColorStop(1, '#9aa0b4'); col = g; } }
      else if (e === 4) { ctx.fillStyle = '#9a5a00'; ctx.fillText(str, x + 2 * o, y + 2 * o); ctx.fillText(str, x + o, y + o); if (!deny) col = '#ffc20e'; }
      else if (e >= 5) { if (!deny) { col = '#7df9ff'; ctx.shadowColor = '#7df9ff'; ctx.shadowBlur = 8; } }
      else if (ringFullEffect > 0 && !deny) { ctx.shadowColor = '#ffc23a'; ctx.shadowBlur = 12; }
      ctx.fillStyle = col; ctx.fillText(str, x, y);
      const w = ctx.measureText(str).width;
      ctx.restore();
      return w;
    }
    const ERA_LABEL_COL = ['#c9a14a', '#7869c4', '#ffb04d', '#b8bccb', '#7fd37f', '#ff7be3', '#ff7be3', '#ff7be3', '#ff7be3'];
    function drawBitCounter() {
      const popScale = ringPopTimer > 0 ? 1 + (ringPopTimer / 15) * 0.25 : 1;
      const deny = ringDenyTimer > 0, e = bitEra;
      const digits = String(ringCount).padStart(3, '0');
      const x = canvas.width - 262, y = 5, w = 104, h = 24;
      ctx.save();
      ctx.translate(x + w / 2, y + h / 2); ctx.scale(popScale, popScale); ctx.translate(-(x + w / 2), -(y + h / 2));
      if (deny) ctx.translate(Math.sin(ringDenyTimer * 1.7) * 3, 0);
      eraPlate(x, y, w, h, e);
      drawSprite(ctx, 'bits', SB.icon, x + 4, y + 3, 18, 18);
      const tx = x + 26;
      if (e === 1) {
        const wn = pixText(digits, tx, y + 5, 3, deny ? '#ff4757' : '#a59dff');
        pixText('BITS', tx + wn + 6, y + 9, 2, '#7869c4');
      } else {
        const wn = eraText(digits, tx, y + h / 2 + 1, e, 16, deny);
        ctx.font = 'bold 9px monospace'; ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
        ctx.fillStyle = ERA_LABEL_COL[Math.min(e, ERA_LABEL_COL.length - 1)];
        ctx.fillText('BITS', tx + wn + 5, y + h / 2 + 2);
      }
      ctx.restore();
    }
    function drawMilestoneBanner() {
      const b = milestoneBanner; if (!b) return;
      const age = b.max - b.timer;
      const a = Math.max(0, Math.min(1, age / 6, b.timer / 18));
      const sc = age < 10 ? 0.7 + 0.3 * (age / 10) + Math.sin(age / 10 * Math.PI) * 0.12 : 1;
      const e = b.era, w = 210, h = 44, cx = canvas.width / 2, cy = 96;
      ctx.save();
      ctx.globalAlpha = a * 0.92;
      ctx.translate(cx, cy); ctx.scale(sc, sc);
      eraPlate(-w / 2, -h / 2, w, h, e);
      if (e === 1) pixText(b.text, 0, -12, 5, '#a59dff', 'center');
      else eraText(b.text, 0, 1, e, 30, false, 'center');
      ctx.font = 'bold 10px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = ERA_LABEL_COL[Math.min(e, ERA_LABEL_COL.length - 1)];
      ctx.fillText('BIT COUNTER UPGRADED', 0, h / 2 + 10);
      ctx.restore();
    }

    // ============================================================
    // LIGHTNING SHOT (homing — steer toward nearest enemy)''')

# --- SID-ish chiptune jingle (pulse waves via PeriodicWave) ---
rep('''      shieldBlock() { playTone(900, 300, 0.12, 'square', 0.10); },''','''      shieldBlock() { playTone(900, 300, 0.12, 'square', 0.10); },
      milestone(level) {                         // short arpeggio on pulse waves; longer and higher for bigger eras
        if (muted || !audioCtx) return;
        const t = audioCtx.currentTime + 0.01;
        const root = 523.25 * Math.pow(2, ((level - 1) % 6) * 2 / 12);
        const steps = [0, 4, 7, 12, 16, 19, 24];
        const n = Math.min(4 + Math.floor(level / 2), 7);
        const duty = [0.5, 0.25, 0.125][level % 3];
        for (let i = 0; i < n; i++) chipNote(root * Math.pow(2, steps[i] / 12), t + i * 0.065, 0.08, duty, 0.06);
        chipNote(root * Math.pow(2, steps[n - 1] / 12), t + n * 0.065, 0.24, duty, 0.06);
        chipNote(root * Math.pow(2, steps[n - 1] / 12) * 1.007, t + n * 0.065, 0.24, 0.5, 0.025);   // detuned double, SID-style
        chipNote(root / 4, t, n * 0.065 + 0.22, 0.5, 0.045);                                         // bass
      },''')
rep('''    // Layered sound: play two tones simultaneously''','''    // Pulse-wave chip notes (C64 SID-ish): duty cycle via a PeriodicWave
    const _pulseWaves = {};
    function pulseWave(duty) {
      if (!_pulseWaves[duty]) {
        const n = 40, re = new Float32Array(n), im = new Float32Array(n);
        for (let k = 1; k < n; k++) re[k] = (2 / (k * Math.PI)) * Math.sin(k * Math.PI * duty);
        _pulseWaves[duty] = audioCtx.createPeriodicWave(re, im);
      }
      return _pulseWaves[duty];
    }
    function chipNote(freq, t0, dur, duty, vol) {
      if (muted || !audioCtx) return;
      try {
        const o = audioCtx.createOscillator(), g = audioCtx.createGain();
        o.setPeriodicWave(pulseWave(duty || 0.5));
        o.frequency.setValueAtTime(freq, t0);
        g.gain.setValueAtTime(0.0001, t0);
        g.gain.linearRampToValueAtTime(vol, t0 + 0.004);
        g.gain.setValueAtTime(vol * 0.7, t0 + dur * 0.6);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
        o.connect(g); g.connect(audioCtx.destination);
        o.start(t0); o.stop(t0 + dur + 0.02);
      } catch (e) { /* audio fail silently */ }
    }

    // Layered sound: play two tones simultaneously''')

# --- world drawing: power-up pickups ---
a=s.index("      // --- Power-up pickups (gem sprites) ---"); b=s.index("      // --- Lightning bolt shots (round 6b)"); count+=1
s=s[:a]+'''      // --- Power-up pickups (WI-FI / FIREWALL / OVERCLOCK icons) ---
      const puTime = Date.now() / 300;
      const PU_SIZE = 26;
      for (const pu of powerups) {
        const bob = Math.sin(puTime + pu.bobOff) * 3;
        const cx = pu.x + pu.width / 2 - PU_SIZE / 2;
        const cy = pu.y + pu.height / 2 - PU_SIZE / 2 + bob;
        const glow = 0.5 + Math.sin(puTime * 2 + pu.bobOff) * 0.3;
        const info = PU_INFO[pu.type] || PU_INFO.magnet;
        ctx.globalAlpha = glow * 0.25;
        ctx.fillStyle = info.col;
        ctx.beginPath();
        ctx.arc(pu.x + pu.width / 2, pu.y + pu.height / 2 + bob, PU_SIZE * 0.85, 0, Math.PI * 2);
        ctx.fill();
        ctx.globalAlpha = 1;
        drawSprite(ctx, 'powerups', SPU[pu.type] || SPU.magnet, cx, cy, PU_SIZE, PU_SIZE);
      }
      ctx.globalAlpha = 1;

      // --- Bits (in-world): glowing digits flipping 1 <-> 0 on the spot ---
      const bitTime = Date.now() / 400;
      const BIT_DRAW = 28;
      for (const r of rings) {
        if (r.collected) continue;
        const cx = r.x + r.size / 2 - BIT_DRAW / 2;
        const cy = r.y + r.size / 2 - BIT_DRAW / 2 + Math.sin(bitTime + r.bobOff) * 2;
        ctx.globalAlpha = 0.85 + Math.sin(bitTime * 1.5 + r.glintOff) * 0.15;
        drawSprite(ctx, 'bits', bitFrame(r.bobOff, 70), cx, cy, BIT_DRAW, BIT_DRAW);
        ctx.globalAlpha = 1;
      }

      // --- Scattered bits (with physics, flipping fast) ---
      for (const s of scatterRings) {
        if (s.alpha <= 0) continue;
        ctx.globalAlpha = s.alpha;
        drawSprite(ctx, 'bits', bitFrame(s.vx || 0, 40), s.x - BIT_DRAW / 2, s.y - BIT_DRAW / 2, BIT_DRAW, BIT_DRAW);
      }
      ctx.globalAlpha = 1;

'''+s[b:]

# FIREWALL bubble around the maid is orange now
rep('''          ctx.strokeStyle = '#00ccff'; ctx.lineWidth = 3;''','''          ctx.strokeStyle = PU_INFO.shield.col; ctx.lineWidth = 3;''')
# milestone flash uses the era colour, kept faint
rep('''        ctx.fillStyle = `rgba(255, 215, 0, ${ringFullFlash / 20 * 0.3})`;''','''        ctx.globalAlpha = ringFullFlash / 20 * 0.3; ctx.fillStyle = ERA_COL[Math.min(bitEra, ERA_COL.length - 1)];''')
rep('''        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }

      // --- Fade overlay ---''','''        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.globalAlpha = 1;
      }

      // --- Fade overlay ---''')

# --- HUD: bit counter replaces ring counter ---
a=s.index("      // ============================================================\n      // (C) RING COUNTER HUD"); b=s.index("      // ============================================================\n      // (D) POWER-UP HUD"); count+=1
s=s[:a]+'''      // ============================================================
      // (C) BIT COUNTER HUD — top-right (style = highest era reached this run)
      // ============================================================
      drawBitCounter();

'''+s[b:]
rep('''      // Paused overlay
      if (gamePaused''','''      drawMilestoneBanner();

      // Paused overlay
      if (gamePaused''')

# power-up HUD rows
for key,old_icon,old_col,old_label in [('magnet',"SI['gemBlue']","'#ffaa00'","'MAGNET'"),('shield',"SI['gemRed']","'#00ccff'","'SHIELD'"),('speed',"SI['gemYellow']","'#00ff88'","'SPEED'")]:
    rep("drawSprite(ctx, 'items', "+old_icon+", 12, puHudY, 18, 18);", "drawSprite(ctx, 'powerups', SPU."+key+", 12, puHudY, 18, 18); ctx.globalAlpha = 1;   // icon pulses, label stays readable")
    rep("        ctx.fillStyle = "+old_col+";\n        ctx.font = 'bold 13px monospace';", "        ctx.fillStyle = PU_INFO."+key+".col;\n        ctx.font = 'bold 13px monospace';")
    rep("ctx.fillText("+old_label+", 34, puHudY + 2);", "ctx.fillText(PU_INFO."+key+".label, 34, puHudY + 2);")
    rep("        ctx.fillStyle = "+old_col+";\n        ctx.fillRect(120, puHudY + 4, 100 * pct, 8);", "        ctx.fillStyle = PU_INFO."+key+".col;\n        ctx.fillRect(120, puHudY + 4, 100 * pct, 8);")
# power-up icons in the HUD drew at reduced alpha; keep the label fully readable
# --- title: floating bits instead of rings ---
a=s.index("      // Floating animated rings around title"); b=s.index("      // Title text with animated glow shadow"); count+=1
s=s[:a]+'''      // Floating flipping bits around the title
      for (let i = 0; i < 6; i++) {
        const angle = t * 1.2 + i * (Math.PI * 2 / 6);
        const rx = canvas.width / 2 + Math.cos(angle) * (90 + Math.sin(t * 0.7 + i) * 15);
        const ry = 130 + Math.sin(angle) * 30 + Math.sin(t * 0.9 + i * 2) * 8;
        const size = 16 + Math.sin(t * 1.5 + i) * 3;
        ctx.globalAlpha = 0.35 + Math.sin(t + i) * 0.12;
        drawSprite(ctx, 'bits', bitFrame(i * 1.3, 80), rx - size / 2, ry - size / 2, size, size);
      }
      ctx.globalAlpha = 1;

'''+s[b:]
