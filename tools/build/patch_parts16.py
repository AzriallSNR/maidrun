# ============ round 16 (20261212c): floppy + USB track pickups, USB port terminals, corrupted-data traps, bit-rot tiles, packet-loss bridges ============
#
# Pickups (from x 2400): ~10% of plain segments, plus rewards over traps (50%) and gaps (18%).
#   * Floppy (55%): lies on the track (or at a jump height); its white label carries the power-up's HUD colour stripe + icon; grants it at once.
#   * USB stick (45%): hovers 26 units off the floor with a bob and a floor shadow; goes into an inventory (max 3, HUD slots under the bit counter).
# USB port terminals (from x 3600, ~7% of eligible segments, at least one every 9000 units): a small server console with a glowing port.
#   Carrying a USB -> she plugs one in automatically when she touches it (0.4 s plug animation, then a power-up).
#   No USB -> Down / S (or the PORT touch button) while touching it spends 30 bits for a power-up; price shown on the terminal, greyed out if
#   she can't afford it. Power-up choice: random among the ones she doesn't currently have (so it always adds something); if she has all three,
#   it refreshes whichever timer is lower. One use per terminal. Decorative and safe: no collision, never blocks.
# Traps (from x 6000; chance 0.20 per eligible segment, +0.12 by 36000 and +0.015 per bit era up to 6):
#   * Corrupted data: 40-90 wide glitch patch on solid ground, >=150 from the segment start and >=110 from its end. Feet at floor level on it =
#     a hit (die('trap'): FIREWALL breaks + 1 s grace, otherwise death). Stomping can't help. Always jumpable (short hop clears 121 at walk speed).
#   * Bit rot: 2-3 tiles (60 wide) inside a segment, with solid ground before (>=100) and after (>=120). A tile cracks when stood on and
#     crumbles 0.5 s later (x worldScale, so 1 s under OVERCLOCK); cracks + shaking warn. Untouched tiles look rotten (purple, faint cracks).
#   * Packet-loss bridge: over a gap of 110-200 (always jumpable: 295 at walk speed, 589 at full speed). 2.5 s cycle: 1.4 s solid,
#     0.5 s flickering (still solid), 0.6 s gone (dotted ghost outline that brightens before it returns). Crossing 200 at walk speed takes 0.67 s.
# Fairness: a trap/terminal segment has no viruses; the segment after any trap, bridge or terminal is "calm" (no viruses, no traps);
#   bridges never follow a trap directly; terminals never sit next to traps or viruses.
# OVERCLOCK: bridge cycle runs on worldClockMs and rot timers tick by worldScale(), so both slow to half speed.
# WI-FI pulls floppies and USB sticks (not terminals) within the same 150 range as bits.

rep("""    let genCount = 0;

    function resetWorld(seedX) {""", """    let genCount = 0;

    // ---------------- round 16: track pickups, port terminals, floor traps ----------------
    const PICKUP_START_X = 2400, TERMINAL_START_X = 3600, TRAP_START_X = 6000;
    const CORRUPT_MIN_W = 40, CORRUPT_MAX_W = 90, CORRUPT_H = 10;
    const ROT_TILE = 60, ROT_DELAY = 30;                               // 0.5 s from first step to crumble (x worldScale)
    const BRIDGE_PERIOD = 150, BRIDGE_SOLID = 84, BRIDGE_WARN = 30;    // frames: 1.4 s solid, 0.5 s flicker (solid), 0.6 s gone
    const USB_MAX = 3, PORT_PRICE = 30, PLUG_FRAMES = 24;
    let corrupts = [], pickups = [], terminals = [];
    let usbCount = 0, featCooldown = 0, lastTerminalX = 0, nearTerminal = null, bridgeBlock = 0;
    let trackFeaturesOn = true;                                        // generation switch (tests)
    function bridgeFrame(seg) { const f = (worldClockMs / (1000 / 60) + seg.bridge.phase) % BRIDGE_PERIOD; return f < 0 ? f + BRIDGE_PERIOD : f; }
    function bridgeState(seg) { const f = bridgeFrame(seg); return f < BRIDGE_SOLID ? 'solid' : f < BRIDGE_SOLID + BRIDGE_WARN ? 'warn' : 'gone'; }
    function segSolid(seg) { if (seg.rot && seg.rot.gone) return false; if (seg.bridge && bridgeState(seg) === 'gone') return false; return true; }
    function trapRamp(x) { return Math.min(1, Math.max(0, (x - TRAP_START_X) / 30000)) * 0.12 + Math.min(bitEra, 6) * 0.015; }
    function pickFeature(segX, segW) {
      if (!trackFeaturesOn) return null;
      if (featCooldown > 0) { featCooldown--; return 'calm'; }
      if (segX >= TERMINAL_START_X && segW >= 360 && (Math.random() < 0.07 || segX - lastTerminalX > 9000)) { lastTerminalX = segX; featCooldown = 1; return 'terminal'; }
      if (segX >= TRAP_START_X && Math.random() < 0.20 + trapRamp(segX)) {
        if (segW >= 400 && Math.random() < 0.45) { featCooldown = 1; return 'rot'; }
        if (segW >= 300) { featCooldown = 1; return 'corrupt'; }
      }
      return null;
    }
    function addPickup(kind, x, y) {
      pickups.push({ kind, x, y, w: kind === 'usb' ? 34 : 22, h: kind === 'usb' ? 16 : 22,
        type: kind === 'floppy' ? POWERUP_TYPES[Math.floor(Math.random() * POWERUP_TYPES.length)] : null, bob: Math.random() * 6.28 });
    }
    function randomPickupKind() { return Math.random() < 0.55 ? 'floppy' : 'usb'; }
    function applyFeature(feat, segX, segW) {
      const gy = world.groundY;
      if (bridgeBlock > 0) bridgeBlock--;                              // no two bridges with only one segment between
      if (feat === 'rot') {
        groundSegments.pop();
        const avail = segW - 220, nmax = Math.min(4, Math.floor(avail / ROT_TILE));
        const n = 2 + Math.floor(Math.random() * Math.max(1, nmax - 1));
        const lead = 100 + Math.floor(Math.random() * Math.max(1, avail - n * ROT_TILE));
        groundSegments.push({ x: segX, width: lead });
        for (let i = 0; i < n; i++) groundSegments.push({ x: segX + lead + i * ROT_TILE, width: ROT_TILE, rot: { t: -1, gone: false } });
        const tx = segX + lead + n * ROT_TILE;
        groundSegments.push({ x: tx, width: segX + segW - tx });
      } else if (feat === 'corrupt') {
        const w = CORRUPT_MIN_W + Math.floor(Math.random() * (Math.min(CORRUPT_MAX_W, segW - 260) - CORRUPT_MIN_W + 1));
        const cx = segX + 150 + Math.random() * (segW - 260 - w);
        corrupts.push({ x: cx, w, seed: Math.floor(Math.random() * 1e6) });
        rings = rings.filter(r => r.x + r.size < cx - 14 || r.x > cx + w + 14 || r.y < gy - 60);   // no bits sitting on the trap
        if (Math.random() < 0.5) addPickup(randomPickupKind(), cx + w / 2, gy - 110);            // reward above it
        else placeRingArc(cx - 30, cx + w + 30, gy - 110);
      } else if (feat === 'terminal') {
        terminals.push({ x: segX + segW / 2 - 20, w: 40, h: 64, used: false, plug: 0, flash: 0, deny: 0, granted: null, via: null });
      }
      if (trackFeaturesOn && segX >= PICKUP_START_X && (feat === null || feat === 'calm') && Math.random() < 0.10) {
        const kind = randomPickupKind(), px = segX + 60 + Math.random() * (segW - 120);
        addPickup(kind, px, kind === 'usb' ? gy - 32 : (Math.random() < 0.3 ? gy - 70 : gy - 16));
      }
    }
    function crumbleFx(seg) {
      for (let i = 0; i < 14; i++) addFx({ kind: 'spark', x: seg.x + Math.random() * seg.width, y: world.groundY + Math.random() * 20, vx: (Math.random() - 0.5) * 2, vy: -Math.random() * 2,
        life: 26 + Math.random() * 14, max: 40, size: 3 + Math.random() * 3, col: i % 3 ? '#5a2a52' : '#ff6ad5', g: 0.3 });
      if (SFX.fizzle) SFX.fizzle();
    }
    function portPowerupChoice() {
      const missing = [];
      if (shieldActive <= 0) missing.push('shield');
      if (magnetTimer <= 0) missing.push('magnet');
      if (speedBoostTimer <= 0) missing.push('speed');
      if (missing.length) return missing[Math.floor(Math.random() * missing.length)];
      return magnetTimer / WIFI_FRAMES <= speedBoostTimer / OVERCLOCK_FRAMES ? 'magnet' : 'speed';
    }
    function grantPort(t) {
      const type = portPowerupChoice(); t.granted = type; t.flash = 30;
      collectPowerup({ type });
      fxBursts.push({ kind: 'shock', x: t.x + t.w / 2, y: world.groundY - t.h * 0.5, t: 14, max: 14, col: PU_INFO[type].col });
      scorePopups.push({ x: t.x + t.w / 2, y: world.groundY - t.h - 22, text: PU_INFO[type].label, timer: 50, dy: -1.1, color: PU_INFO[type].col });
    }
    function collectTrackPickup(p) {
      if (p.kind === 'floppy') {
        collectPowerup({ type: p.type });
        scorePopups.push({ x: p.x, y: p.y - 16, text: PU_INFO[p.type].label, timer: 40, dy: -1.2, color: PU_INFO[p.type].col });
      } else if (usbCount < USB_MAX) {
        usbCount++; SFX.menuBlip();
        scorePopups.push({ x: p.x, y: p.y - 14, text: 'USB ' + usbCount + '/' + USB_MAX, timer: 40, dy: -1.2, color: '#9fe8ff' });
      } else {
        score += 50; SFX.menuBlip();
        scorePopups.push({ x: p.x, y: p.y - 14, text: 'USB FULL +50', timer: 40, dy: -1.2, color: '#8899aa' });
      }
    }
    function updateTrackFeatures(standSeg) {
      const ws = worldScale(), gy = world.groundY, buy = keys.buyPressed;
      keys.buyPressed = false;
      // bit rot: a tile starts cracking when stood on and crumbles ROT_DELAY world-frames later
      if (standSeg && standSeg.rot && standSeg.rot.t < 0) standSeg.rot.t = ROT_DELAY;
      for (const seg of groundSegments) {
        const r = seg.rot; if (!r || r.gone || r.t < 0) continue;
        r.t -= ws;
        if (r.t <= 0) { r.t = 0; r.gone = true; crumbleFx(seg); }
      }
      // corrupted data: feet at floor level over the patch is a hit (FIREWALL / grace / death); stomping can't help
      const feet = player.y + player.height;
      for (const c of corrupts) {
        if (feet >= gy - CORRUPT_H && feet <= gy + 4 && player.x + player.width > c.x + 4 && player.x < c.x + c.w - 4) { die('trap'); break; }
      }
      if (deathState.active) return;
      // floppy / USB pickups (WI-FI pulls them like bits)
      const pcx = player.x + player.width / 2, pcy = player.y + player.height / 2;
      for (let i = pickups.length - 1; i >= 0; i--) {
        const p = pickups[i];
        if (magnetTimer > 0) {
          const dx = pcx - p.x, dy = pcy - p.y, d = Math.hypot(dx, dy);
          if (d < 150 && d > 0) { const f = Math.min(d, 3 + (1 - d / 150) * 5); p.x += dx / d * f; p.y += dy / d * f; }
        }
        if (Math.abs(pcx - p.x) < player.width / 2 + p.w / 2 && Math.abs(pcy - p.y) < player.height / 2 + p.h / 2) { pickups.splice(i, 1); collectTrackPickup(p); }
      }
      // USB port terminals: auto-plug a carried USB, else Down/S buys for PORT_PRICE bits
      let near = null;
      for (const t of terminals) {
        if (t.flash > 0) t.flash--;
        if (t.deny > 0) t.deny--;
        if (t.plug > 0 && --t.plug === 0) grantPort(t);
        const touching = player.x + player.width > t.x - 8 && player.x < t.x + t.w + 8 && feet > gy - t.h - 30;
        if (!touching || t.used) continue;
        near = t;
        if (usbCount > 0) { usbCount--; t.used = true; t.via = 'usb'; t.plug = PLUG_FRAMES; SFX.menuBlip(); }
        else if (buy) {
          if (ringCount >= PORT_PRICE) {
            ringCount -= PORT_PRICE; ringPopTimer = 10; t.used = true; t.via = 'bits'; t.plug = PLUG_FRAMES; SFX.menuBlip();
            scorePopups.push({ x: t.x + t.w / 2, y: gy - t.h - 34, text: '-' + PORT_PRICE + ' BITS', timer: 40, dy: -1, color: '#ffc23a' });
          } else { t.deny = 24; ringDenyTimer = 20; SFX.denied(); }
        }
      }
      nearTerminal = near;
    }
    // ---- drawing ----
    function drawUsb(cx, cy, sc, led) {                                // horizontal stick, metal plug on the right
      const w = 26 * sc, h = 12 * sc, x = cx - w / 2, y = cy - h / 2;
      ctx.fillStyle = '#2a3350'; ctx.fillRect(x, y, w * 0.68, h);
      ctx.fillStyle = '#5b6b9a'; ctx.fillRect(x, y, w * 0.68, h * 0.25);
      ctx.fillStyle = '#d6dde9'; ctx.fillRect(x + w * 0.68, y + h * 0.18, w * 0.32, h * 0.64);
      ctx.fillStyle = '#2a3350'; ctx.fillRect(x + w * 0.76, y + h * 0.34, w * 0.07, h * 0.16); ctx.fillRect(x + w * 0.88, y + h * 0.34, w * 0.07, h * 0.16);
      if (led) { ctx.fillStyle = led; ctx.fillRect(x + w * 0.1, y + h * 0.45, w * 0.1, h * 0.3); }
    }
    function drawFloppy(cx, cy, type) {
      const s = 22, x = cx - s / 2, y = cy - s / 2, col = PU_INFO[type].col;
      ctx.fillStyle = '#1b2440'; ctx.fillRect(x, y, s, s);
      ctx.fillStyle = '#c9d3e6'; ctx.fillRect(x + 5, y, 12, 7);              // metal shutter
      ctx.fillStyle = '#1b2440'; ctx.fillRect(x + 12, y + 1, 3, 5);
      ctx.fillStyle = '#f2f4fa'; ctx.fillRect(x + 3, y + 9, s - 6, 11);      // label ...
      ctx.fillStyle = col; ctx.fillRect(x + 3, y + 9, s - 6, 3);             // ... with the power-up's HUD colour
      drawSprite(ctx, 'powerups', SPU[type], x + 7, y + 12, 8, 8);
      ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, s - 1, s - 1);
    }
    function drawTrackPickups() {
      const tm = worldClockMs / 300;
      for (const p of pickups) {
        if (p.x > camera.x + VIEW_W + 40 || p.x < camera.x - 40) continue;
        const bob = Math.sin(tm + p.bob) * 3, glow = 0.5 + Math.sin(tm * 2 + p.bob) * 0.3;
        const col = p.kind === 'floppy' ? PU_INFO[p.type].col : '#7df9ff';
        ctx.globalAlpha = glow * 0.28; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(p.x, p.y + bob, 19, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1;
        if (p.kind === 'floppy') drawFloppy(p.x, p.y + bob, p.type);
        else {
          ctx.globalAlpha = 0.28; ctx.fillStyle = '#7df9ff'; ctx.beginPath(); ctx.ellipse(p.x, world.groundY - 1, 11 - bob, 2.2, 0, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1;   // hover shadow
          drawUsb(p.x, p.y + bob, 1.3, Math.floor(tm * 1.5 + p.bob) % 2 ? '#7df9ff' : '#2a6f8a');
        }
      }
    }
    function drawRotTile(seg, TILE) {
      const r = seg.rot; if (r.gone) return;
      const gy = world.groundY, cracking = r.t >= 0, prog = cracking ? 1 - r.t / ROT_DELAY : 0;
      const sh = cracking ? Math.sin(worldClockMs / 18 + seg.x) * (1 + prog * 2.5) : 0;
      const h = (k) => skyHash(Math.floor(seg.x), k);
      ctx.save(); ctx.translate(sh, prog * prog * 3);
      ctx.beginPath(); ctx.rect(seg.x, gy - 2, seg.width, world.groundHeight + 4); ctx.clip();
      drawSprite(ctx, 'pcb', SPCB.pcbMid, seg.x, gy, TILE, TILE);
      ctx.globalAlpha = 0.55; ctx.fillStyle = '#3b1530'; ctx.fillRect(seg.x, gy - 2, seg.width, TILE + 4); ctx.globalAlpha = 1;
      ctx.strokeStyle = cracking ? 'rgba(255,' + Math.round(150 - prog * 110) + ',90,' + (0.75 + 0.25 * prog).toFixed(2) + ')' : 'rgba(255,120,200,0.5)';
      ctx.lineWidth = cracking ? 2 + prog : 1.5;
      ctx.beginPath();
      const n = cracking ? 2 + Math.floor(prog * 4) : 2;
      for (let i = 0; i < n; i++) {
        let x = seg.x + 8 + h(i) * (seg.width - 16), y = gy;
        ctx.moveTo(x, y);
        for (let s2 = 0; s2 < 4; s2++) { x += (h(i * 7 + s2 + 20) - 0.5) * 22; y += (9 + h(i * 13 + s2 + 50) * 8) * (cracking ? 0.6 + prog : 0.6); ctx.lineTo(x, y); }
      }
      ctx.stroke();
      ctx.fillStyle = '#ff6ad5'; ctx.globalAlpha = 0.55;
      for (let i = 0; i < 5; i++) ctx.fillRect(seg.x + 4 + h(80 + i) * (seg.width - 8), gy - 1, 3, 2);
      ctx.globalAlpha = 1; ctx.restore();
    }
    function drawBridge(seg) {
      const st = bridgeState(seg), f = bridgeFrame(seg), gy = world.groundY;
      const n = Math.max(2, Math.round(seg.width / 22)), bw = seg.width / n;
      ctx.fillStyle = '#1d4f7a'; ctx.fillRect(seg.x - 3, gy - 6, 4, 20); ctx.fillRect(seg.x + seg.width - 1, gy - 6, 4, 20);   // anchor posts
      if (st === 'gone') {
        const back = (f - BRIDGE_SOLID - BRIDGE_WARN) / (BRIDGE_PERIOD - BRIDGE_SOLID - BRIDGE_WARN);
        ctx.strokeStyle = 'rgba(80,200,255,' + (0.15 + 0.4 * back).toFixed(2) + ')'; ctx.setLineDash([4, 5]); ctx.lineWidth = 1.5;
        ctx.strokeRect(seg.x + 1, gy, seg.width - 2, 12); ctx.setLineDash([]);
        return;
      }
      for (let i = 0; i < n; i++) {
        let a = 0.92;
        if (st === 'warn') { const k = (f - BRIDGE_SOLID) / BRIDGE_WARN; a = ((Math.floor(f / 3) + i) % 2 ? 0.22 : 0.85) * (1 - 0.5 * k); if (skyHash(i + Math.floor(seg.x), 7) < k * 0.7) a *= 0.2; }
        const x = seg.x + i * bw;
        ctx.globalAlpha = a; ctx.fillStyle = '#0c3a5c'; ctx.fillRect(x + 1, gy, bw - 2, 12);
        ctx.fillStyle = '#3fd8ff'; ctx.fillRect(x + 1, gy, bw - 2, 3);
        ctx.fillStyle = '#b4f2ff'; ctx.fillRect(x + bw / 2 - 2, gy + 6, 4, 3);
      }
      ctx.globalAlpha = 1;
    }
    function drawCorrupts() {
      const fi = Math.floor(worldClockMs / 60), gy = world.groundY;
      for (const c of corrupts) {
        if (c.x > camera.x + VIEW_W + 40 || c.x + c.w < camera.x - 40) continue;
        ctx.globalAlpha = 0.16 + 0.1 * Math.sin(worldClockMs / 90 + c.seed); ctx.fillStyle = '#ff2bd6'; ctx.fillRect(c.x - 4, gy - 18, c.w + 8, 18);   // warning haze
        ctx.globalAlpha = 1; ctx.fillStyle = '#12020f'; ctx.fillRect(c.x, gy - 3, c.w, 10);                  // burnt slot in the board
        const nPix = Math.ceil(c.w / 4) * 3;
        for (let i = 0; i < nPix; i++) {
          const h1 = skyHash(c.seed + i, fi), h2 = skyHash(c.seed + i * 3, fi + 911), h3 = skyHash(c.seed - i, fi * 7 + 3);
          ctx.fillStyle = h3 < 0.35 ? '#ff2bd6' : h3 < 0.6 ? '#39ff9c' : h3 < 0.8 ? '#ffffff' : '#7a00ff';
          ctx.globalAlpha = 0.45 + h2 * 0.55; const s = h3 < 0.8 ? 3 : 5;
          ctx.fillRect(c.x + h1 * (c.w - 4), gy - 2 - h2 * h2 * 18, s, s);
        }
        const tear = skyHash(c.seed, fi + 3);
        ctx.globalAlpha = 0.75; ctx.fillStyle = '#ff2bd6'; ctx.fillRect(c.x - 3 + tear * 6, gy - 9 - tear * 6, c.w * (0.4 + tear * 0.5), 2);
        ctx.fillStyle = '#39ff9c'; ctx.fillRect(c.x + (1 - tear) * 6, gy - 4, c.w * 0.6, 1);
        ctx.globalAlpha = 1;
      }
    }
    function drawTerminals() {
      const gy = world.groundY;
      for (const t of terminals) {
        if (t.x > camera.x + VIEW_W + 80 || t.x + t.w < camera.x - 80) continue;
        const x = t.x, y = gy - t.h, w = t.w, h = t.h, pulse = 0.5 + 0.5 * Math.sin(worldClockMs / 200 + x);
        ctx.fillStyle = '#141a33'; ctx.fillRect(x, y, w, h);
        ctx.fillStyle = '#2b3768'; ctx.fillRect(x, y, w, 4); ctx.fillRect(x, y, 3, h);
        ctx.fillStyle = '#0b0f20'; ctx.fillRect(x + w - 3, y, 3, h);
        const scr = t.used ? (t.granted ? PU_INFO[t.granted].col : '#7df9ff') : '#00d4ff';
        ctx.fillStyle = '#04121c'; ctx.fillRect(x + 5, y + 7, w - 10, 16);
        ctx.fillStyle = scr; ctx.font = 'bold 8px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(t.used ? (t.plug > 0 ? 'LOAD' : 'OK') : 'PORT', x + w / 2, y + 15.5);
        ctx.fillStyle = '#0b0f20'; for (let i = 0; i < 4; i++) ctx.fillRect(x + 7, y + 44 + i * 4, w - 14, 2);
        if (!t.used) { ctx.fillStyle = 'rgba(0,212,255,' + (0.15 + 0.22 * pulse).toFixed(2) + ')'; ctx.fillRect(x + 7, y + 26, w - 14, 14); }
        ctx.fillStyle = '#05070d'; ctx.fillRect(x + 11, y + 29, w - 22, 8);
        ctx.fillStyle = t.used ? '#2f6b4f' : '#00d4ff'; ctx.fillRect(x + 13, y + 31, w - 26, 3);
        ctx.fillStyle = t.used ? '#39ff9c' : (pulse > 0.5 ? '#ff3b4e' : '#5a1520'); ctx.fillRect(x + w - 9, y + h - 8, 4, 4);
        if (t.plug > 0) {
          const k = 1 - t.plug / PLUG_FRAMES;
          if (t.via === 'usb') drawUsb(x - 26 + Math.min(1, k * 1.4) * 36, y + 33, 1, '#7df9ff');
          else { ctx.fillStyle = '#ffc23a'; for (let i = 0; i < 4; i++) { const kk = (k + i * 0.25) % 1; ctx.globalAlpha = 1 - kk; ctx.fillRect(x - 40 + kk * 52, y + 31 - Math.sin(kk * Math.PI) * 22, 4, 6); } ctx.globalAlpha = 1; }
        }
        if (t.flash > 0) { ctx.globalAlpha = t.flash / 30 * 0.6; ctx.fillStyle = t.granted ? PU_INFO[t.granted].col : '#ffffff'; ctx.fillRect(x - 4, y - 4, w + 8, h + 8); ctx.globalAlpha = 1; }
        if (!t.used) {
          const has = usbCount > 0, afford = ringCount >= PORT_PRICE;
          const label = has ? 'PLUG USB' : '↓ ' + PORT_PRICE + ' BITS', shake = t.deny > 0 ? Math.sin(t.deny * 1.7) * 3 : 0;
          ctx.font = 'bold 10px monospace'; const tw = ctx.measureText(label).width + 10;
          ctx.fillStyle = 'rgba(8,12,24,0.88)'; ctx.fillRect(x + w / 2 - tw / 2 + shake, y - 20, tw, 15);
          ctx.strokeStyle = has ? '#7df9ff' : afford ? '#ffc23a' : '#55607a'; ctx.lineWidth = 1; ctx.strokeRect(x + w / 2 - tw / 2 + shake + 0.5, y - 19.5, tw - 1, 14);
          ctx.fillStyle = has ? '#7df9ff' : t.deny > 0 ? '#ff4757' : afford ? '#ffc23a' : '#6b7690';
          ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(label, x + w / 2 + shake, y - 12);
        }
      }
    }
    function drawUsbHud() {
      const hx = VIEW_W - 262, hy = 33;
      ctx.save();
      for (let i = 0; i < USB_MAX; i++) {
        const has = i < usbCount;
        ctx.globalAlpha = has ? 1 : 0.25;
        drawUsb(hx + 13 + i * 30, hy + 7, 0.9, has ? '#7df9ff' : null);
      }
      ctx.restore();
    }

    function resetWorld(seedX) {""")
rep("""      genCount = 0;
      lastGenX = Math.max(0, seedX - 200);""", """      genCount = 0;
      corrupts = []; pickups = []; terminals = []; usbCount = 0; featCooldown = 0; lastTerminalX = 0; nearTerminal = null; bridgeBlock = 0;
      lastGenX = Math.max(0, seedX - 200);""")
rep("""        groundSegments.push({ x: segX, width: segW });
        genCount++;
        const safeZone = genCount <= 3;""", """        groundSegments.push({ x: segX, width: segW });
        genCount++;
        const safeZone = genCount <= 3;
        const feat = pickFeature(segX, segW);      // round 16: 'terminal' | 'corrupt' | 'rot' | 'calm' (no viruses) | null""")
rep("if (!safeZone && segW > 250 && Math.random() < 0.30) {", "if (!safeZone && !feat && segW > 250 && Math.random() < 0.30) {")
rep("if (!safeZone && segW > 380 && Math.random() < 0.20) {", "if (!safeZone && !feat && segW > 380 && Math.random() < 0.20) {")
rep("if (genCount > 5 && segW > 260 && Math.random() < 0.18) {", "if (genCount > 5 && !feat && segW > 260 && Math.random() < 0.18) {")
rep("""        // Gap with ring arc
        if (Math.random() < GAP_CHANCE) {""", """        applyFeature(feat, segX, segW);

        // Gap with ring arc
        if (Math.random() < GAP_CHANCE) {""")
rep("""          placeRingArc(gapStart, gapEnd, world.groundY - 120 - Math.random() * 60);
          lastGenX = gapEnd;""", """          placeRingArc(gapStart, gapEnd, world.groundY - 120 - Math.random() * 60);
          if (trackFeaturesOn && segX >= TRAP_START_X && (feat === null || feat === 'calm') && bridgeBlock <= 0 && gap >= 110 && Math.random() < 0.30 + trapRamp(segX)) {
            groundSegments.push({ x: gapStart, width: gap, bridge: { phase: Math.floor(Math.random() * BRIDGE_PERIOD) } });   // packet-loss bridge
            featCooldown = Math.max(featCooldown, 1); bridgeBlock = 2;
          }
          if (trackFeaturesOn && segX >= PICKUP_START_X && Math.random() < 0.18) addPickup(randomPickupKind(), gapStart + gap / 2, world.groundY - 120);
          lastGenX = gapEnd;""")
rep("""      trailParticles = trailParticles.filter(p => p.alpha > 0);
    }""", """      trailParticles = trailParticles.filter(p => p.alpha > 0);
      corrupts = corrupts.filter(c => c.x + c.w > killX);
      pickups = pickups.filter(p => p.x + 20 > killX);
      terminals = terminals.filter(t => t.x + t.w > killX || t.plug > 0);
    }""")
# ground collision: missing bridges / crumbled tiles don't hold; remember the tile she stands on
rep("      let onSegment = false;", "      let onSegment = false, standSeg = null;")
rep("""      for (const seg of groundSegments) {
        const centerX = player.x + player.width / 2;""", """      for (const seg of groundSegments) {
        if (!segSolid(seg)) continue;
        const centerX = player.x + player.width / 2;""")
rep("""              onSegment = true;
              break;""", """              onSegment = true;
              standSeg = seg;
              break;""")
rep("      player.onGround = onSegment;\n", "      player.onGround = onSegment;\n      updateTrackFeatures(standSeg);\n")
# input: Down / S = use a port terminal; touch PORT button
rep("""      attack: false, attackPressed: false,
    };""", """      attack: false, attackPressed: false,
      buyPressed: false,
    };""")
rep("      keys.jumpPressed = false; keys.attackPressed = false;", "      keys.jumpPressed = false; keys.attackPressed = false; keys.buyPressed = false;")
rep("""      if (e.key === 'z' || e.key === 'Z') {
        if (!keys.attack) keys.attackPressed = true;
        keys.attack = true;
        e.preventDefault();
      }
    });""", """      if (e.key === 'z' || e.key === 'Z') {
        if (!keys.attack) keys.attackPressed = true;
        keys.attack = true;
        e.preventDefault();
      }
      if ((e.key === 'ArrowDown' || e.key === 's' || e.key === 'S') && gameState === 'playing' && !e.repeat) { keys.buyPressed = true; e.preventDefault(); }
    });""")
rep('<button data-k="homing">★</button>', '<button data-k="buy" style="display:none">PORT</button><button data-k="homing">★</button>')
rep("          else if (k === 'homing' && gameState === 'playing'", "          else if (k === 'buy') keys.buyPressed = true;\n          else if (k === 'homing' && gameState === 'playing'")
rep("C Lightning Shot   P Pause   M Mute'", "C Lightning Shot   ↓ Port   P Pause   M Mute'")
# drawing
rep("""      for (const seg of groundSegments) {
        const nTiles = Math.ceil(seg.width / TILE);""", """      for (const seg of groundSegments) {
        if (seg.bridge) { drawBridge(seg); continue; }
        if (seg.rot) { drawRotTile(seg, TILE); continue; }
        const nTiles = Math.ceil(seg.width / TILE);""")
rep("""      // --- Trail particles ---
      for (const p of trailParticles) {""", """      drawCorrupts();
      drawTerminals();

      // --- Trail particles ---
      for (const p of trailParticles) {""")
rep("      // --- Power-up pickups (WI-FI / FIREWALL / OVERCLOCK icons) ---\n", "      drawTrackPickups();\n      // --- Power-up pickups (WI-FI / FIREWALL / OVERCLOCK icons) ---\n")
rep("      drawBitCounter();\n", """      drawBitCounter();
      drawUsbHud();
      { const bb = document.querySelector('#touchControls [data-k="buy"]');
        if (bb) { const want = nearTerminal && !nearTerminal.used && usbCount === 0 ? '' : 'none'; if (bb.style.display !== want) bb.style.display = want; } }
""")
