
# ============ round 6: cast/shoot animation + shot FX ============
rep("""    const MAID_FRAMES = ['stand','run1','run2','run3','run4','jump','attack','hurt','front'];""",
"""    const MAID_FRAMES = ['stand','run1','run2','run3','run4','jump','attack','hurt','front','cast1','cast2'];""")

# --- sounds ---
rep("""      homing()      { playTone(1400, 1800, 0.06, 'sine', 0.06); },""",
"""      homing()      { playTone(1400, 1800, 0.06, 'sine', 0.06); },
      castCharge()  { playLayered([
                        {freq:320, endFreq:960, dur:0.09, type:'triangle', vol:0.07},
                        {freq:640, endFreq:1920, dur:0.09, type:'sine', vol:0.03},
                      ]); },
      shoot()       { playLayered([
                        {freq:1500, endFreq:2600, dur:0.10, type:'sine', vol:0.08},
                        {freq:700, endFreq:180, dur:0.09, type:'square', vol:0.05},
                      ]); playNoise(0.05, 0.05); },
      impact()      { playLayered([
                        {freq:240, endFreq:50, dur:0.18, type:'square', vol:0.10},
                        {freq:1900, endFreq:500, dur:0.12, type:'sawtooth', vol:0.04},
                      ]); playNoise(0.14, 0.12);
                      setTimeout(() => playTone(2600, 2600, 0.025, 'square', 0.035), 40);
                      setTimeout(() => playTone(1300, 1300, 0.025, 'square', 0.035), 80); },
      fizzle()      { playTone(900, 260, 0.14, 'sine', 0.04); playNoise(0.06, 0.025); },
      denied()      { playTone(190, 150, 0.07, 'square', 0.06); setTimeout(() => playTone(150, 120, 0.09, 'square', 0.06), 85); },""")

# --- fire logic: wind-up -> release, straight shot when nothing to target, "not enough rings" cue ---
a=s.index("    function fireHomingRing() {"); b=s.index("    // ============================================================\n    // SPEED TRAIL PARTICLES")
s=s[:a]+"""    // ---- Cast / shoot state + shot FX (round 6) ----
    const CAST_WINDUP = 5, CAST_TOTAL = 15;      // 60 Hz steps: ~83 ms wind-up, ~170 ms release hold
    const castState = { timer: 0, fired: false };
    let ringDenyTimer = 0, hitStop = 0, shakeTimer = 0, shakeMag = 0, shotFlash = 0, shotFlashCol = '#ffffff';
    let fxParticles = [];   // sparks / shards / puffs
    let fxBursts = [];      // muzzle flashes, shock rings
    const FX_MAX = 260;
    function maidTheme() { const m = curMaid(); return (m && m.theme) || '#00e5ff'; }
    function addFx(p) { if (fxParticles.length >= FX_MAX) fxParticles.shift(); fxParticles.push(p); }
    function handPos() {
      const f = player.facing < 0 ? -1 : 1;
      return { x: player.x + player.width / 2 + f * 23, y: player.y + player.height - 36, f };
    }
    function nearestTarget() {
      let nearest = null, nearDist = 560 * 560;
      const cx = player.x + player.width / 2, cy = player.y + player.height / 2;
      const consider = (e, type) => {
        const dx = e.x + e.width / 2 - cx, dy = e.y + e.height / 2 - cy;
        if (dx * (player.facing < 0 ? -1 : 1) < -30) return;      // only things in front (or right on top of her)
        const d = dx * dx + dy * dy;
        if (d < nearDist) { nearDist = d; nearest = { x: e.x + e.width / 2, y: e.y + e.height / 2, type, ref: e }; }
      };
      for (const p of patrollers) consider(p, 'patroller');
      for (const b of brutes) consider(b, 'brute');
      for (const f of flyers) consider(f, 'flyer');
      return nearest;
    }
    function fireHomingRing() {
      if (castState.timer > 0) return;                 // one cast at a time
      if (ringCount < 5) {                             // not enough rings: small cue, no cast
        if (ringDenyTimer <= 0) {
          SFX.denied();
          ringDenyTimer = 24;
          scorePopups.push({ x: player.x + player.width / 2, y: player.y - 6, text: 'NEED 5 RINGS', timer: 34, dy: -1.0, color: '#ff4757' });
        }
        return;
      }
      ringCount -= 5;
      ringPopTimer = 15;
      castState.timer = CAST_TOTAL; castState.fired = false;
      SFX.castCharge();
      const h = handPos(), col = maidTheme();
      for (let i = 0; i < 6; i++) {                    // charge motes drawn in toward the hand
        const ang = Math.random() * Math.PI * 2, r = 18 + Math.random() * 10;
        addFx({ kind: 'mote', x: h.x - h.f * 10 + Math.cos(ang) * r, y: h.y + Math.sin(ang) * r, tx: h.x - h.f * 10, ty: h.y, life: CAST_WINDUP + 1, max: CAST_WINDUP + 1, size: 2.5, col });
      }
    }
    function releaseShot() {
      const h = handPos(), col = maidTheme();
      const target = nearestTarget();
      let vx, vy;
      if (target) {
        const d = Math.hypot(target.x - h.x, target.y - h.y) || 1;
        vx = (target.x - h.x) / d * 6; vy = (target.y - h.y) / d * 6;
      } else { vx = h.f * 9; vy = 0; }                  // nothing to aim at: straight shot
      homingRings.push({ x: h.x, y: h.y, vx, vy, target, size: 12, alpha: 1, life: target ? 70 : 48, trail: [], col, spin: 0, age: 0 });
      SFX.shoot();
      fxBursts.push({ kind: 'muzzle', attach: true, ox: h.x - player.x, oy: h.y - player.y, t: 9, max: 9, col, f: h.f });
      for (let i = 0; i < 12; i++) {
        const sp = 2 + Math.random() * 4, ang = (h.f > 0 ? 0 : Math.PI) + (Math.random() - 0.5) * 1.6;
        addFx({ kind: 'spark', x: h.x, y: h.y, vx: Math.cos(ang) * sp + player.velX * 0.5, vy: Math.sin(ang) * sp, life: 14 + Math.random() * 8, max: 22, size: 2 + Math.random() * 1.5, col: i % 3 === 0 ? '#ffffff' : col, g: 0.05 });
      }
    }
    function shatterEnemy(e, kind, col) {
      const cx = e.x + e.width / 2, cy = e.y + e.height / 2;
      const glitch = ['#00ffe1', '#ff2bd6', '#ffffff', col, '#7cff4d'];
      const n = kind === 'brute' ? 26 : 20;
      for (let i = 0; i < n; i++) {
        const ang = Math.random() * Math.PI * 2, sp = 2 + Math.random() * 5;
        addFx({ kind: 'shard', x: cx + (Math.random() - 0.5) * e.width * 0.6, y: cy + (Math.random() - 0.5) * e.height * 0.6,
                vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp - 2, life: 22 + Math.random() * 16, max: 38,
                size: 3 + Math.floor(Math.random() * 4), col: glitch[i % glitch.length], g: 0.22, rot: Math.random() * 6 });
      }
      fxBursts.push({ kind: 'shock', x: cx, y: cy, t: 14, max: 14, col });
      fxBursts.push({ kind: 'glitch', x: cx, y: cy, w: e.width + 26, h: e.height + 20, t: 8, max: 8 });
      scorePopups.push({ x: cx, y: cy - 20, text: '+100', timer: 40, dy: -1.4, color: col });
      hitStop = 3; shakeTimer = 8; shakeMag = kind === 'brute' ? 4 : 3; shotFlash = 5; shotFlashCol = col;
      SFX.impact();
    }
    function fizzleShot(hr) {
      for (let i = 0; i < 10; i++) {
        const ang = Math.random() * Math.PI * 2, sp = 0.5 + Math.random() * 1.8;
        addFx({ kind: 'puff', x: hr.x, y: hr.y, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp - 0.4, life: 18 + Math.random() * 10, max: 28, size: 2 + Math.random() * 2, col: i % 2 ? '#aab4c8' : (hr.col || '#ffd700'), g: -0.02 });
      }
      fxBursts.push({ kind: 'pop', x: hr.x, y: hr.y, t: 8, max: 8, col: hr.col || '#ffd700' });
      SFX.fizzle();
    }
    function updateShotFx() {
      if (ringDenyTimer > 0) ringDenyTimer--;
      if (shakeTimer > 0) shakeTimer--;
      if (shotFlash > 0) shotFlash--;
      for (let i = fxParticles.length - 1; i >= 0; i--) {
        const p = fxParticles[i];
        if (p.kind === 'mote') { p.x += (p.tx - p.x) * 0.35; p.y += (p.ty - p.y) * 0.35; }
        else { p.x += p.vx; p.y += p.vy; p.vy += p.g || 0; p.vx *= 0.97; if (p.rot !== undefined) p.rot += 0.3; }
        if (p.kind === 'shard' && p.y > world.groundY - 2) { p.y = world.groundY - 2; p.vy *= -0.35; p.vx *= 0.7; }
        if (--p.life <= 0) fxParticles.splice(i, 1);
      }
      for (let i = fxBursts.length - 1; i >= 0; i--) { if (--fxBursts[i].t <= 0) fxBursts.splice(i, 1); }
    }
    function drawShotFx() {
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      for (const b of fxBursts) {
        const k = b.t / b.max;
        const bx = b.attach ? player.x + b.ox : b.x, by = b.attach ? player.y + b.oy : b.y;
        if (b.kind === 'muzzle') {
          const r = 6 + (1 - k) * 16;
          const g = ctx.createRadialGradient(bx, by, 0, bx, by, r * 1.6);
          g.addColorStop(0, 'rgba(255,255,255,' + (0.95 * k) + ')'); g.addColorStop(0.35, b.col); g.addColorStop(1, 'rgba(0,0,0,0)');
          ctx.globalAlpha = k; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(bx, by, r * 1.6, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = b.col; ctx.lineWidth = 2; ctx.beginPath();
          for (let j = 0; j < 6; j++) { const a = (j / 6) * Math.PI * 2 + (1 - k) * 0.8; ctx.moveTo(bx + Math.cos(a) * r * 0.5, by + Math.sin(a) * r * 0.5); ctx.lineTo(bx + Math.cos(a) * r * 1.5, by + Math.sin(a) * r * 1.5); }
          ctx.stroke();
          ctx.globalAlpha = 0.8 * k; ctx.fillStyle = '#ffffff';            // forward streak
          ctx.fillRect(b.f > 0 ? bx : bx - r * 2.2, by - 1.5, r * 2.2, 3);
        } else if (b.kind === 'shock') {
          ctx.globalAlpha = k; ctx.strokeStyle = b.col; ctx.lineWidth = 3 * k + 1;
          ctx.beginPath(); ctx.arc(b.x, b.y, 8 + (1 - k) * 38, 0, Math.PI * 2); ctx.stroke();
          ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(b.x, b.y, 4 + (1 - k) * 24, 0, Math.PI * 2); ctx.stroke();
        } else if (b.kind === 'pop') {
          ctx.globalAlpha = k * 0.7; ctx.strokeStyle = b.col; ctx.lineWidth = 1.5;
          ctx.beginPath(); ctx.arc(b.x, b.y, 4 + (1 - k) * 12, 0, Math.PI * 2); ctx.stroke();
        }
      }
      for (const p of fxParticles) {
        const k = Math.max(0, p.life / p.max);
        ctx.globalAlpha = Math.min(1, k * 1.4);
        ctx.fillStyle = p.col;
        if (p.kind === 'shard') {
          ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.rot || 0); ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size); ctx.restore();
        } else if (p.kind === 'spark') {
          ctx.fillRect(p.x - p.size / 2, p.y - p.size / 2, p.size, p.size);
          ctx.globalAlpha *= 0.5; ctx.fillRect(p.x - p.vx * 1.5 - 1, p.y - p.vy * 1.5 - 1, 2, 2);
        } else {
          ctx.beginPath(); ctx.arc(p.x, p.y, p.size * (p.kind === 'puff' ? (1.6 - k) : 1), 0, Math.PI * 2); ctx.fill();
        }
      }
      ctx.restore();
      // glitch slices (normal blend) on fresh kills
      for (const b of fxBursts) {
        if (b.kind !== 'glitch') continue;
        ctx.save(); ctx.globalAlpha = 0.55 * (b.t / b.max);
        for (let j = 0; j < 4; j++) {
          const yy = b.y - b.h / 2 + Math.random() * b.h, hh = 2 + Math.random() * 4, off = (Math.random() - 0.5) * 16;
          ctx.fillStyle = j % 2 ? '#00ffe1' : '#ff2bd6';
          ctx.fillRect(b.x - b.w / 2 + off, yy, b.w, hh);
        }
        ctx.restore();
      }
    }

"""+s[b:]; count+=1

# --- reset per run ---
rep("""      explosions.length = 0;
      ringCount = 0;""","""      explosions.length = 0;
      homingRings = []; fxParticles = []; fxBursts = [];
      castState.timer = 0; castState.fired = false; ringDenyTimer = 0; hitStop = 0; shakeTimer = 0; shotFlash = 0;
      ringCount = 0;""")

# --- update: hit-stop, cast timeline, fx ---
rep("""    function update() {
      if (gameState !== 'playing') return;
      if (gamePaused) return;
""","""    function update() {
      if (gameState !== 'playing') return;
      if (gamePaused) return;
      updateShotFx();
      if (hitStop > 0) { hitStop--; return; }          // brief freeze on impact
      if (castState.timer > 0) {
        castState.timer--;
        if (!castState.fired && castState.timer <= CAST_TOTAL - CAST_WINDUP) { castState.fired = true; if (!deathState.active) releaseShot(); }
      }
""")

# --- homing ring update: spin, longer trail, fizzle, shatter on hit ---
rep("""        h.life--;
        if (h.life <= 0) { homingRings.splice(i, 1); continue; }""","""        h.life--; h.age = (h.age || 0) + 1; h.spin = (h.spin || 0) + 0.35;
        if (h.life <= 0) { fizzleShot(h); homingRings.splice(i, 1); continue; }
        if (h.y > world.groundY + 40) { homingRings.splice(i, 1); continue; }
        if (h.age % 2 === 0) addFx({ kind: 'spark', x: h.x, y: h.y, vx: -(h.vx || 0) * 0.15 + (Math.random() - 0.5), vy: (Math.random() - 0.5), life: 12, max: 12, size: 2, col: h.col || '#ffd700', g: 0 });""")
rep("""            explosions.push({ x: p.x + p.width / 2, y: p.y + p.height / 2, timer: 18 });
            dropPowerup(p.x + p.width / 2, p.y + p.height / 2);
            killEnemy('ground', p);
            patrollers.splice(pi, 1);
            score += 100;
            homingRings.splice(i, 1);
            SFX.hit();""","""            shatterEnemy(p, 'ground', h.col || maidTheme());
            dropPowerup(p.x + p.width / 2, p.y + p.height / 2);
            killEnemy('ground', p);
            patrollers.splice(pi, 1);
            score += 100;
            homingRings.splice(i, 1);""")
rep("""                explosions.push({ x: e.x + e.width / 2, y: e.y + e.height / 2, timer: 18 });
                dropPowerup(e.x + e.width / 2, e.y + e.height / 2);
                killEnemy(kind, e);
                arr.splice(k, 1);
                score += 100;
                homingRings.splice(i, 1);
                SFX.hit();""","""                shatterEnemy(e, kind, h.col || maidTheme());
                dropPowerup(e.x + e.width / 2, e.y + e.height / 2);
                killEnemy(kind, e);
                arr.splice(k, 1);
                score += 100;
                homingRings.splice(i, 1);""")
rep("""        h.trail.push({ x: h.x, y: h.y });
        if (h.trail.length > 8) h.trail.shift();""","""        h.trail.push({ x: h.x, y: h.y });
        if (h.trail.length > 14) h.trail.shift();""")

# --- draw: camera shake ---
rep("""      ctx.save();
      ctx.translate(-camera.x, 0);
""","""      ctx.save();
      let shX = 0, shY = 0;
      if (shakeTimer > 0) { const m = shakeMag * (shakeTimer / 8); shX = (Math.random() - 0.5) * 2 * m; shY = (Math.random() - 0.5) * 2 * m; }
      ctx.translate(-camera.x + shX, shY);
""")

# --- draw: glowing additive ring shots ---
a=s.index("      // --- Homing rings (gold coins with trail) ---"); b=s.index("      // --- Viruses (sprites face left; flip when moving right) ---")
s=s[:a]+"""      // --- Ring shots: additive glowing trail, spinning/pulsing ring (round 6) ---
      for (const h of homingRings) {
        const col = h.col || '#ffd700', al = h.alpha || 1;
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        if (h.trail && h.trail.length > 1) {
          for (let t = 1; t < h.trail.length; t++) {
            const k = t / h.trail.length;
            ctx.globalAlpha = al * k * 0.75;
            ctx.strokeStyle = t > h.trail.length - 4 ? '#ffffff' : col;
            ctx.lineWidth = 1 + k * 9;
            ctx.lineCap = 'round';
            ctx.beginPath(); ctx.moveTo(h.trail[t - 1].x, h.trail[t - 1].y); ctx.lineTo(h.trail[t].x, h.trail[t].y); ctx.stroke();
          }
        }
        const pulse = 1 + Math.sin((h.age || 0) * 0.6) * 0.15;
        const R = 9 * pulse;
        const g = ctx.createRadialGradient(h.x, h.y, 0, h.x, h.y, R * 2.6);
        g.addColorStop(0, 'rgba(255,255,255,0.9)'); g.addColorStop(0.3, col); g.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.globalAlpha = al * 0.85; ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(h.x, h.y, R * 2.6, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
        // the ring itself: gold coin spinning on its axis, with a bright rim
        ctx.save();
        ctx.globalAlpha = al;
        ctx.translate(h.x, h.y);
        const sx = Math.max(0.18, Math.abs(Math.cos(h.spin || 0)));
        ctx.scale(sx, 1);
        ctx.lineWidth = 3.2; ctx.strokeStyle = '#ffd700';
        ctx.beginPath(); ctx.arc(0, 0, R, 0, Math.PI * 2); ctx.stroke();
        ctx.lineWidth = 1.2; ctx.strokeStyle = '#ffffff';
        ctx.beginPath(); ctx.arc(0, 0, R - 2.2, 0, Math.PI * 2); ctx.stroke();
        ctx.restore();
      }
      ctx.globalAlpha = 1;

"""+s[b:]; count+=1

# --- draw: player cast frames + fx layer on top of the maid ---
rep("""        if (player.hurtTimer > 0) frame = 'hurt';
        else if (attackState.active) frame = 'attack';""","""        if (player.hurtTimer > 0) frame = 'hurt';
        else if (castState.timer > 0) frame = castState.timer > CAST_TOTAL - CAST_WINDUP ? 'cast1' : 'cast2';
        else if (attackState.active) frame = 'attack';""")
rep("""        drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
        if (player.glowTimer > 0) ctx.restore();
      }
""","""        if (frame === 'cast2' && castState.timer > CAST_TOTAL - CAST_WINDUP - 3) {   // tiny forward lunge on release
          drawSprite(ctx, maidKey, maidFrame(frame), sx + (player.facing < 0 ? -3 : 3), sy, MAID_W, MAID_H, player.facing < 0);
        } else drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
        if (player.glowTimer > 0) ctx.restore();
      }
      drawShotFx();
""")

# --- impact screen flash (after camera restore) ---
rep("""      // --- Ring full screen flash ---
      if (ringFullFlash > 0) {""","""      if (shotFlash > 0) {
        ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = shotFlash / 5 * 0.15;
        ctx.fillStyle = shotFlashCol; ctx.fillRect(0, 0, canvas.width, canvas.height); ctx.restore();
      }
      // --- Ring full screen flash ---
      if (ringFullFlash > 0) {""")

# --- ring counter: red shake when a shot is refused ---
rep("""      // Number text
      ctx.fillStyle = '#ffd700';""","""      // Number text (red + shake when a shot is refused for lack of rings)
      ctx.fillStyle = ringDenyTimer > 0 ? '#ff4757' : '#ffd700';
      if (ringDenyTimer > 0) ctx.translate(Math.sin(ringDenyTimer * 1.7) * 3, 0);""")
