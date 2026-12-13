# ============ round 17 (20261213a): no virus drops, OVERCLOCK viruses at 25%, FIREWALL fire, pickups clear of hazards, USB port chooser ============
#
# Virus drops: removed (Master: dropped power-ups never got collected). Root cause of the missed pickups: dropped power-ups used a
#   centre-to-centre test, |player centre - drop centre| < 24 on both axes. Since the 1.3x maids (round 15) the 73-tall hitbox puts a
#   standing maid's centre 36.5 above the floor while a landed drop's centre is 7 above it: 29.5 apart, so a drop lying on the track
#   could never be collected, even standing on it. Floppies, USB sticks and bits use box overlap and collect fine when running past.
# OVERCLOCK: viruses did run at half speed, but they only walk at 1.5-3.5 units/frame against the maid's 5-10, so it was barely visible.
#   Viruses now use virusScale(): 0.25 while OVERCLOCK is on, eased in and out over 15 frames (0.25 s). Drives walkers, brutes and the
#   flyers' drift and hover (own virus clock). worldScale() (0.5) still drives sky, bit rot and bridge timers. Maid and shots unchanged.
# FIREWALL: the bubble is replaced by a subtle fire: flickering flame tongues and rising embers hugging her silhouette (behind her),
#   plus a few small flames at her feet in front. Breaking it throws a short burst of flames and embers instead of the bubble pop.
# Pickups: floppies and USB sticks keep >= PICKUP_CLEAR (160) from every hazard edge (corrupted data, bit rot, bridges and their gaps,
#   pits, virus bodies and patrol ranges) and are never over a gap. No more rewards over corrupted patches, no pickups over gaps.
#   Pickups wait (pending, not drawn or collectable) until the generator is 360 ahead, so later hazards are known before they show.
# USB port chooser: plugging a USB or buying (Down/S) opens a chooser above the terminal with WI-FI / FIREWALL / OVERCLOCK.
#   1/2/3, Left/Right + Enter/Space, or a tap on an icon. 3 s timeout: auto-pick by the old rule. Buying charges 30 bits on confirm,
#   Esc cancels a purchase. The game is frozen while it is open.

# ---- virus drops removed ----
rep("            dropPowerup(p.x + p.width / 2, p.y + p.height / 2);\n", "", 2)
rep("                dropPowerup(e.x + e.width / 2, e.y + e.height / 2);\n", "", 1)
rep("            dropPowerup(f.x + f.width / 2, f.y + f.height / 2);\n", "", 2)
rep("            dropPowerup(b.x + b.width / 2, b.y + b.height / 2);\n", "", 1)
rep("        dropPowerup(e.x + e.width / 2, e.y + e.height / 2);\n", "", 1)
rep("    const POWERUP_DROP_CHANCE = 0.30; // 30% chance from killed enemies", "    const POWERUP_DROP_CHANCE = 0.30; // (round 17: viruses no longer drop power-ups; dropPowerup is unused)")

# ---- OVERCLOCK: virus scale ----
rep("""    function worldScale() {
      return (speedBoostTimer > 0 && gameState === 'playing' && !deathState.active && !fadeState.active) ? OVERCLOCK_SCALE : 1;
    }""", """    function worldScale() {
      return (speedBoostTimer > 0 && gameState === 'playing' && !deathState.active && !fadeState.active) ? OVERCLOCK_SCALE : 1;
    }
    // Round 17: viruses get their own OVERCLOCK scale, 0.25 (75% slower), eased in and out over ~0.25 s.
    const OVERCLOCK_VIRUS_SCALE = 0.25;
    const VIRUS_EASE_FRAMES = 15;          // 0.25 s at 60 Hz
    let virusScaleCur = 1;
    let virusClockMs = 0;                  // clock for the flyers' hover, advanced by virusScale()
    function virusScale() { return virusScaleCur; }
    function updateVirusScale() {
      const target = (speedBoostTimer > 0 && gameState === 'playing' && !deathState.active && !fadeState.active) ? OVERCLOCK_VIRUS_SCALE : 1;
      const step = (1 - OVERCLOCK_VIRUS_SCALE) / VIRUS_EASE_FRAMES;
      if (virusScaleCur < target) virusScaleCur = Math.min(target, virusScaleCur + step);
      else if (virusScaleCur > target) virusScaleCur = Math.max(target, virusScaleCur - step);
      virusClockMs += (1000 / 60) * virusScaleCur;
    }""")
rep("""      worldClockMs += (1000 / 60) * worldScale();
      updateOcDir();""", """      worldClockMs += (1000 / 60) * worldScale();
      updateVirusScale();
      updateOcDir();""")
rep("""      speedBoostTimer = 0;
      ocDir = 1;""", """      speedBoostTimer = 0;
      virusScaleCur = 1;
      ocDir = 1;""")
rep("p.x += p.speed * p.dir * worldScale();", "p.x += p.speed * p.dir * virusScale();", 2)
rep("b.x += b.speed * b.dir * worldScale();", "b.x += b.speed * b.dir * virusScale();", 2)
rep("""      const t = worldClockMs / 1000, ws = worldScale();
      for (const f of flyers) {""", """      const t = virusClockMs / 1000, ws = virusScale();
      for (const f of flyers) {""")
rep("      if (gamePaused) return;\n", "      if (portChoice) { updatePortChoice(); return; }   // round 17: USB port chooser freezes the game\n      if (gamePaused) return;\n")

# ---- pickups clear of hazards ----
rep("""    function addPickup(kind, x, y) {
      pickups.push({ kind, x, y, w: kind === 'usb' ? 34 : 22, h: kind === 'usb' ? 16 : 22,
        type: kind === 'floppy' ? POWERUP_TYPES[Math.floor(Math.random() * POWERUP_TYPES.length)] : null, bob: Math.random() * 6.28 });
    }""", """    const PICKUP_CLEAR = 160;          // min horizontal gap between a floppy / USB stick and any hazard edge
    function addPickup(kind, x, y) {
      pickups.push({ kind, x, y, w: kind === 'usb' ? 34 : 22, h: kind === 'usb' ? 16 : 22, pending: true,
        type: kind === 'floppy' ? POWERUP_TYPES[Math.floor(Math.random() * POWERUP_TYPES.length)] : null, bob: Math.random() * 6.28 });
    }
    // hazard extents [left, right] near x: corrupted patches, bit rot, bridges (their gaps), pits, virus bodies and patrol ranges
    function hazardSpans() {
      const hz = [];
      for (const c of corrupts) hz.push([c.x, c.x + c.w]);
      const segs = groundSegments;
      for (let i = 0; i < segs.length; i++) {
        const s = segs[i];
        if (s.rot || s.bridge) hz.push([s.x, s.x + s.width]);
        const n = segs[i + 1];
        if (n && !n.bridge && !s.bridge && n.x > s.x + s.width + 0.01) hz.push([s.x + s.width, n.x]);   // pit
      }
      for (const e of patrollers.concat(brutes)) hz.push([Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width)]);
      for (const f of flyers) hz.push([Math.min(f.x, f.minX), Math.max(f.x + f.width, f.maxX + f.width)]);
      return hz;
    }
    function pickupClearance(p, hz) {
      let best = 1e9;
      for (const [a, b] of hz) { const d = p.x < a ? a - p.x : p.x > b ? p.x - b : 0; if (d < best) best = d; }
      return best;
    }
    function pickupOnGround(p) { return groundSegments.some(s => !s.bridge && !s.rot && p.x >= s.x && p.x <= s.x + s.width); }
    function settlePickups() {
      if (!pickups.some(p => p.pending)) return;
      const hz = hazardSpans();
      pickups = pickups.filter(p => {
        if (!p.pending || lastGenX < p.x + 360) return true;          // later hazards not generated yet
        p.pending = false;
        return pickupOnGround(p) && pickupClearance(p, hz) >= PICKUP_CLEAR;
      });
    }""")
rep("""        rings = rings.filter(r => r.x + r.size < cx - 14 || r.x > cx + w + 14 || r.y < gy - 60);   // no bits sitting on the trap
        if (Math.random() < 0.5) addPickup(randomPickupKind(), cx + w / 2, gy - 110);            // reward above it
        else placeRingArc(cx - 30, cx + w + 30, gy - 110);""", """        rings = rings.filter(r => r.x + r.size < cx - 14 || r.x > cx + w + 14 || r.y < gy - 60);   // no bits sitting on the trap
        placeRingArc(cx - 30, cx + w + 30, gy - 110);                                           // round 17: no reward pickup over the trap""")
rep("""          if (trackFeaturesOn && segX >= PICKUP_START_X && Math.random() < 0.18) addPickup(randomPickupKind(), gapStart + gap / 2, world.groundY - 120);
""", """          // round 17: no pickups over gaps
""")
rep("""        } else {
          lastGenX = segX + segW;
        }
      }
    }""", """        } else {
          lastGenX = segX + segW;
        }
      }
      settlePickups();
    }""")
rep("""      // floppy / USB pickups (WI-FI pulls them like bits)
      const pcx""", """      // floppy / USB pickups (WI-FI pulls them like bits)
      const pcx""")
rep("""      for (let i = pickups.length - 1; i >= 0; i--) {
        const p = pickups[i];
        if (magnetTimer > 0) {""", """      for (let i = pickups.length - 1; i >= 0; i--) {
        const p = pickups[i];
        if (p.pending) continue;
        if (magnetTimer > 0) {""")
rep("""      for (const p of pickups) {
        if (p.x > camera.x + VIEW_W + 40 || p.x < camera.x - 40) continue;""", """      for (const p of pickups) {
        if (p.pending) continue;
        if (p.x > camera.x + VIEW_W + 40 || p.x < camera.x - 40) continue;""")

# ---- USB port chooser ----
rep("""    function grantPort(t) {
      const type = portPowerupChoice(); t.granted = type; t.flash = 30;""", """    const PORT_CHOICE_FRAMES = 180;                  // 3 s to choose, then auto-pick
    const PORT_CHOICES = ['magnet', 'shield', 'speed'];
    let portChoice = null;                           // { t, via, sel, timer }
    function openPortChoice(t) {
      let sel = PORT_CHOICES.indexOf(portPowerupChoice());
      portChoice = { t, via: t.via, sel: Math.max(0, sel), timer: PORT_CHOICE_FRAMES };
      releaseAllKeys(); SFX.menuBlip();
    }
    function portChoiceMove(d) {
      if (!portChoice) return;
      portChoice.sel = (portChoice.sel + d + 3) % 3; SFX.menuBlip();
    }
    function confirmPortChoice(i) {
      if (!portChoice) return;
      const pc = portChoice, type = PORT_CHOICES[i === undefined ? pc.sel : i];
      if (type === 'shield' && shieldActive > 0) { SFX.denied(); return; }          // already have FIREWALL: nothing to gain
      if (pc.via === 'bits') {
        if (ringCount < PORT_PRICE) { cancelPortChoice(); return; }
        ringCount -= PORT_PRICE; ringPopTimer = 10;
        scorePopups.push({ x: pc.t.x + pc.t.w / 2, y: world.groundY - pc.t.h - 34, text: '-' + PORT_PRICE + ' BITS', timer: 40, dy: -1, color: '#ffc23a' });
      }
      portChoice = null;
      grantPort(pc.t, type);
    }
    function cancelPortChoice() {                    // Esc: only a purchase can be cancelled (the USB is already plugged in)
      if (!portChoice || portChoice.via !== 'bits') return;
      portChoice.t.used = false; portChoice.t.via = null; portChoice = null; SFX.menuBlip();
    }
    function updatePortChoice() {
      const pc = portChoice; if (!pc) return;
      if (--pc.timer <= 0) { pc.sel = Math.max(0, PORT_CHOICES.indexOf(portPowerupChoice())); confirmPortChoice(pc.sel); if (portChoice) { portChoice = null; grantPort(pc.t, portPowerupChoice()); } }
    }
    function portChoiceRects() {
      const t = portChoice.t, cw = 40, ch = 40, gap = 8, W = cw * 3 + gap * 2 + 12;
      const x0 = t.x + t.w / 2 - W / 2, y0 = world.groundY - t.h - 16 - ch - 22;
      return PORT_CHOICES.map((k, i) => ({ x: x0 + 6 + i * (cw + gap), y: y0 + 6, w: cw, h: ch, k }));
    }
    function portChoiceTap(clientX, clientY) {
      if (!portChoice) return false;
      const p = canvasPoint(clientX, clientY), wx = p.mx + camera.x, wy = p.my - WORLD_OY;
      const rs = portChoiceRects();
      for (let i = 0; i < rs.length; i++) { const r = rs[i]; if (wx >= r.x - 4 && wx <= r.x + r.w + 4 && wy >= r.y - 4 && wy <= r.y + r.h + 4) { portChoice.sel = i; confirmPortChoice(i); return true; } }
      return true;
    }
    function drawPortChoice() {
      if (!portChoice) return;
      const rs = portChoiceRects(), x0 = rs[0].x - 6, y0 = rs[0].y - 6, W = rs[2].x + rs[2].w + 6 - x0, H = rs[0].h + 12 + 14;
      ctx.save();
      ctx.fillStyle = 'rgba(6,10,22,0.92)'; ctx.fillRect(x0, y0, W, H);
      ctx.strokeStyle = '#7df9ff'; ctx.lineWidth = 1.5; ctx.strokeRect(x0 + 0.5, y0 + 0.5, W - 1, H - 1);
      rs.forEach((r, i) => {
        const grey = r.k === 'shield' && shieldActive > 0, sel = i === portChoice.sel;
        ctx.globalAlpha = grey ? 0.35 : 1;
        ctx.fillStyle = sel ? 'rgba(255,255,255,0.12)' : 'rgba(255,255,255,0.04)'; ctx.fillRect(r.x, r.y, r.w, r.h);
        ctx.strokeStyle = sel ? '#ffffff' : PU_INFO[r.k].col; ctx.lineWidth = sel ? 2.5 : 1; ctx.strokeRect(r.x + 0.5, r.y + 0.5, r.w - 1, r.h - 1);
        drawSprite(ctx, 'powerups', SPU[r.k], r.x + 8, r.y + 3, 24, 24);
        ctx.fillStyle = PU_INFO[r.k].col; ctx.font = 'bold 8px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(String(i + 1), r.x + 6, r.y + 7);
        ctx.fillText(grey ? 'HAVE' : PU_INFO[r.k].label, r.x + r.w / 2, r.y + r.h - 7);
        ctx.globalAlpha = 1;
      });
      const secs = Math.max(0, portChoice.timer / 60).toFixed(1);
      ctx.fillStyle = '#cfd8ea'; ctx.font = 'bold 8px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText((portChoice.via === 'bits' ? PORT_PRICE + ' BITS  ' : '') + 'AUTO ' + secs + 's' + (portChoice.via === 'bits' ? '  ESC' : ''), x0 + W / 2, y0 + H - 8);
      // countdown bar
      ctx.fillStyle = '#7df9ff'; ctx.fillRect(x0 + 2, y0 + H - 2, (W - 4) * Math.max(0, portChoice.timer / PORT_CHOICE_FRAMES), 1.5);
      ctx.restore();
    }
    function grantPort(t, chosen) {
      const type = chosen || portPowerupChoice(); t.granted = type; t.flash = 30;""")
rep("""        if (t.plug > 0 && --t.plug === 0) grantPort(t);""", """        if (t.plug > 0 && --t.plug === 0) openPortChoice(t);""")
rep("""        else if (buy) {
          if (ringCount >= PORT_PRICE) {
            ringCount -= PORT_PRICE; ringPopTimer = 10; t.used = true; t.via = 'bits'; t.plug = PLUG_FRAMES; SFX.menuBlip();
            scorePopups.push({ x: t.x + t.w / 2, y: gy - t.h - 34, text: '-' + PORT_PRICE + ' BITS', timer: 40, dy: -1, color: '#ffc23a' });
          } else { t.deny = 24; ringDenyTimer = 20; SFX.denied(); }
        }""", """        else if (buy) {
          if (ringCount >= PORT_PRICE) {
            t.used = true; t.via = 'bits'; t.plug = PLUG_FRAMES; SFX.menuBlip();   // bits are charged when the choice is confirmed
          } else { t.deny = 24; ringDenyTimer = 20; SFX.denied(); }
        }""")
rep("""      corrupts = []; pickups = []; terminals = []; usbCount = 0;""", """      corrupts = []; pickups = []; terminals = []; usbCount = 0; portChoice = null;""")
rep("""      drawTerminals();
""", """      drawTerminals();
      drawPortChoice();
""")
# chooser keys, captured before gameplay keys
rep("""      if (gameState === 'select') { handleSelectKey(e); return; }
""", """      if (gameState === 'select') { handleSelectKey(e); return; }
      if (portChoice && gameState === 'playing') {           // round 17: USB port chooser keys never reach jump / punch
        e.preventDefault();
        if (e.repeat) return;
        const k = e.key;
        if (k === '1' || k === '2' || k === '3') { portChoice.sel = +k - 1; confirmPortChoice(+k - 1); }
        else if (k === 'ArrowLeft' || k === 'a' || k === 'A') portChoiceMove(-1);
        else if (k === 'ArrowRight' || k === 'd' || k === 'D') portChoiceMove(1);
        else if (k === 'Enter' || k === ' ' || k === 'Space') confirmPortChoice();
        else if (k === 'Escape') cancelPortChoice();
        return;
      }
""")
rep("""      if (gameState === 'playing' && (e.key === 'p' || e.key === 'P') && !e.repeat &&""", """      if (portChoice) return;
      if (gameState === 'playing' && (e.key === 'p' || e.key === 'P') && !e.repeat &&""")
rep("""    canvas.addEventListener('click', (e) => handlePointer(e.clientX, e.clientY));""", """    canvas.addEventListener('click', (e) => handlePointer(e.clientX, e.clientY));
    canvas.addEventListener('pointerdown', (e) => { if (portChoice && gameState === 'playing') { e.preventDefault(); portChoiceTap(e.clientX, e.clientY); } });""")
rep("""        const k = b.dataset.k;
        const down = (e) => {
          e.preventDefault(); b.classList.add('on'); initAudio();""", """        const k = b.dataset.k;
        const down = (e) => {
          e.preventDefault(); if (portChoice) return; b.classList.add('on'); initAudio();""")

# ---- FIREWALL fire ----
rep("""        if (shieldActive > 0) {
          ctx.save();
          const sbx = player.x + player.width / 2, sby = player.y + player.height / 2 - 8, sbp = Math.sin(Date.now() / 160) * 0.1;
          ctx.globalAlpha = 0.10 + sbp * 0.5; ctx.fillStyle = PU_INFO.shield.col;
          ctx.beginPath(); ctx.ellipse(sbx, sby, 39, 52, 0, 0, Math.PI * 2); ctx.fill();
          ctx.globalAlpha = 0.65 + sbp; ctx.strokeStyle = PU_INFO.shield.col; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.ellipse(sbx, sby, 39, 52, 0, 0, Math.PI * 2); ctx.stroke();
          ctx.restore();
        }""", """        if (shieldActive > 0) drawFirewallFire(false);""")
rep("""      const cx = player.x + player.width / 2, cy = player.y + player.height / 2 - 8, col = PU_INFO.shield.col;
      fxBursts.push({ kind: 'pop', x: cx, y: cy, t: 10, max: 10, col });
      fxBursts.push({ kind: 'shock', x: cx, y: cy, t: 14, max: 14, col });
      for (let i = 0; i < 14; i++) {
        const ang = (i / 14) * Math.PI * 2, sp = 2.5 + Math.random() * 2;
        addFx({ kind: 'spark', x: cx + Math.cos(ang) * 34, y: cy + Math.sin(ang) * 47, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp, life: 14 + Math.random() * 8, max: 22, size: 2 + Math.random() * 1.5, col: i % 2 ? '#ffffff' : col, g: 0.03 });
      }""", """      // round 17: a short burst of flames and embers instead of the bubble pop
      const cx = player.x + player.width / 2, feet = player.y + player.height;
      firewallBurst = { x: cx, y: feet, t: 18 };
      for (let i = 0; i < 18; i++) {
        const side = i % 2 ? 1 : -1;
        addFx({ kind: 'spark', x: cx + side * (6 + Math.random() * 26), y: feet - Math.random() * 60, vx: side * (0.6 + Math.random() * 2.2), vy: -1.2 - Math.random() * 2.6,
          life: 16 + Math.random() * 12, max: 28, size: 2 + Math.random() * 2.5, col: ['#ff7a2b', '#ff3b1f', '#ffd166', '#ffb347'][i % 4], g: -0.03 });
      }""")
rep("""    function breakFirewall() {""", """    let firewallBurst = null;
    function flameTongue(x, base, w, h, sway, alpha) {
      ctx.globalAlpha = alpha;
      ctx.fillStyle = '#e8341a';
      ctx.beginPath(); ctx.moveTo(x - w, base); ctx.quadraticCurveTo(x - w * 0.9, base - h * 0.55, x + sway, base - h);
      ctx.quadraticCurveTo(x + w * 0.9, base - h * 0.55, x + w, base); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#ff9a2b';
      ctx.beginPath(); ctx.moveTo(x - w * 0.6, base); ctx.quadraticCurveTo(x - w * 0.5, base - h * 0.4, x + sway * 0.6, base - h * 0.68);
      ctx.quadraticCurveTo(x + w * 0.5, base - h * 0.4, x + w * 0.6, base); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#ffe27a';
      ctx.beginPath(); ctx.moveTo(x - w * 0.28, base); ctx.quadraticCurveTo(x, base - h * 0.2, x + sway * 0.3, base - h * 0.38);
      ctx.quadraticCurveTo(x, base - h * 0.2, x + w * 0.28, base); ctx.closePath(); ctx.fill();
    }
    // FIREWALL fire (round 17): front = false draws the flames behind the maid, true the small ones in front of her feet.
    function drawFirewallFire(front) {
      const cx = player.x + player.width / 2, feet = player.y + player.height, t = performance.now() / 1000;
      const flick = player.invulnTimer > 0 && ((player.invulnTimer >> 2) & 1);   // grace-window flicker hides her, keep the fire calm
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      if (!front) {
        ctx.globalAlpha = 0.10; ctx.fillStyle = '#ff6a1a';                      // faint warm glow
        ctx.beginPath(); ctx.ellipse(cx, feet - 34, 36, 50, 0, 0, Math.PI * 2); ctx.fill();
        const spots = [[-27, 0, 7, 26], [-19, -2, 6, 34], [19, -2, 6, 32], [27, 0, 7, 24], [-31, -30, 5, 20], [31, -30, 5, 22], [-29, -58, 4, 16], [29, -58, 4, 15], [-12, -104, 5, 14], [10, -106, 5, 16]];
        for (let i = 0; i < spots.length; i++) {
          const [ox, oy, w, h] = spots[i], f = 0.7 + 0.3 * Math.sin(t * 13 + i * 2.1) * Math.sin(t * 7.3 + i);
          flameTongue(cx + ox, feet + oy + 2, w, h * f, Math.sin(t * 9 + i * 1.3) * 3, 0.55);
        }
        for (let i = 0; i < 8; i++) {                                           // rising embers
          const life = (t * 0.55 + i * 0.125) % 1, side = i % 2 ? 1 : -1;
          const x = cx + side * (18 + (i * 7) % 14) + Math.sin(t * 4 + i * 1.9) * 3, y = feet - 4 - life * 80;
          ctx.globalAlpha = (1 - life) * 0.8; ctx.fillStyle = i % 3 ? '#ffb347' : '#ffe27a';
          ctx.fillRect(x, y, 2, 2);
        }
      } else {
        for (let i = 0; i < 3; i++) {
          const ox = -14 + i * 14, f = 0.7 + 0.3 * Math.sin(t * 12 + i * 2.7);
          flameTongue(cx + ox + 4, feet + 1, 4, 11 * f, Math.sin(t * 10 + i) * 2, 0.42);
        }
      }
      ctx.restore();
    }
    function drawFirewallBurst() {
      if (!firewallBurst) return;
      const b = firewallBurst, k = b.t / 18;
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 9; i++) {
        const a = -Math.PI + (i / 8) * Math.PI, r = 18 + (1 - k) * 34;
        flameTongue(b.x + Math.cos(a) * r, b.y - 10 + Math.sin(a) * r * 0.8, 6 * k + 2, (26 + (i % 3) * 8) * (0.5 + 0.5 * k), Math.sin(i * 2.3) * 3, 0.75 * k);
      }
      ctx.restore();
      if (--b.t <= 0) firewallBurst = null;
    }
    function breakFirewall() {""")
# front flames after the maid sprite: anchor on the trail particles comment? use the sprite restore
rep("""          drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
          ctx.restore();
""", """          drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
          ctx.restore();
          if (shieldActive > 0) drawFirewallFire(true);
          drawFirewallBurst();
""")
