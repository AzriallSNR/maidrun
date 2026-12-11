
# ============ round 6b: LIGHTNING BOLT shot (Master: "lightning bolt from the maid's hand, electrical theme") ============
# helpers
rep("""    function drawShotFx() {""","""    // jagged polyline between two points; re-randomised every call so bolts crackle each frame
    function jagLine(x1, y1, x2, y2, segs, amp) {
      const pts = [{ x: x1, y: y1 }], dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
      for (let i = 1; i < segs; i++) {
        const t = i / segs, o = (Math.random() - 0.5) * 2 * amp * Math.sin(Math.PI * t);
        pts.push({ x: x1 + dx * t + nx * o, y: y1 + dy * t + ny * o });
      }
      pts.push({ x: x2, y: y2 });
      return pts;
    }
    function strokePts(pts) { ctx.beginPath(); ctx.moveTo(pts[0].x, pts[0].y); for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y); ctx.stroke(); }
    // glow + colour + white core, additive
    function drawBolt(pts, col, w, alpha) {
      ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      ctx.globalAlpha = 0.28 * alpha; ctx.strokeStyle = col; ctx.lineWidth = w * 4; strokePts(pts);
      ctx.globalAlpha = 0.8 * alpha; ctx.lineWidth = w * 1.8; strokePts(pts);
      ctx.globalAlpha = alpha; ctx.strokeStyle = '#ffffff'; ctx.lineWidth = Math.max(1, w * 0.7); strokePts(pts);
      ctx.restore();
    }
    // a few short forks hanging off a bolt
    function drawForks(pts, col, n, len, alpha) {
      for (let k = 0; k < n; k++) {
        const p = pts[1 + Math.floor(Math.random() * Math.max(1, pts.length - 2))]; if (!p) continue;
        const a = Math.random() * Math.PI * 2, l = len * (0.5 + Math.random() * 0.7);
        drawBolt(jagLine(p.x, p.y, p.x + Math.cos(a) * l, p.y + Math.sin(a) * l, 3, l * 0.25), col, 1.1, alpha * 0.8);
      }
    }
    function drawZap(x, y, r, n, col, alpha) {
      for (let k = 0; k < n; k++) {
        const a = Math.random() * Math.PI * 2, l = r * (0.55 + Math.random() * 0.6);
        const pts = jagLine(x, y, x + Math.cos(a) * l, y + Math.sin(a) * l, 5, l * 0.22);
        drawBolt(pts, col, 1.6, alpha); if (Math.random() < 0.5) drawForks(pts, col, 1, l * 0.4, alpha);
      }
    }
    function drawShotFx() {""")

# muzzle: electric arcs instead of rays
rep("""          ctx.strokeStyle = b.col; ctx.lineWidth = 2; ctx.beginPath();
          for (let j = 0; j < 6; j++) { const a = (j / 6) * Math.PI * 2 + (1 - k) * 0.8; ctx.moveTo(bx + Math.cos(a) * r * 0.5, by + Math.sin(a) * r * 0.5); ctx.lineTo(bx + Math.cos(a) * r * 1.5, by + Math.sin(a) * r * 1.5); }
          ctx.stroke();""","""          ctx.restore(); drawZap(bx, by, r * 1.5, 3, b.col, k); ctx.save(); ctx.globalCompositeOperation = 'lighter';""")
# new burst kind 'zap'
rep("""        } else if (b.kind === 'pop') {""","""        } else if (b.kind === 'zap') {
          ctx.restore(); drawZap(b.x, b.y, b.r * (0.7 + 0.3 * (1 - k)), b.n, b.col, k); ctx.save(); ctx.globalCompositeOperation = 'lighter';
        } else if (b.kind === 'pop') {""")
# impact: electric zap burst + sparks + fewer digital shards
rep("""      const n = kind === 'brute' ? 26 : 20;""","""      const n = kind === 'brute' ? 14 : 10;
      for (let i = 0; i < 16; i++) {
        const ang = Math.random() * Math.PI * 2, sp = 3 + Math.random() * 5;
        addFx({ kind: 'spark', x: cx, y: cy, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp - 1, life: 12 + Math.random() * 10, max: 22, size: 2 + Math.random() * 1.5, col: i % 2 ? '#ffffff' : (i % 3 ? col : '#7df9ff'), g: 0.12 });
      }
      fxBursts.push({ kind: 'zap', x: cx, y: cy, r: kind === 'brute' ? 46 : 38, n: 6, t: 12, max: 12, col });""")
# fizzle: spark-out
rep("""      fxBursts.push({ kind: 'pop', x: hr.x, y: hr.y, t: 8, max: 8, col: hr.col || '#ffd700' });""","""      fxBursts.push({ kind: 'pop', x: hr.x, y: hr.y, t: 8, max: 8, col: hr.col || '#7df9ff' });
      fxBursts.push({ kind: 'zap', x: hr.x, y: hr.y, r: 16, n: 3, t: 7, max: 7, col: hr.col || '#7df9ff' });""")
rep("""      for (let i = 0; i < 10; i++) {
        const ang = Math.random() * Math.PI * 2, sp = 0.5 + Math.random() * 1.8;""","""      for (let i = 0; i < 12; i++) {
        const ang = Math.random() * Math.PI * 2, sp = 1 + Math.random() * 2.5;""")
rep("""col: i % 2 ? '#aab4c8' : (hr.col || '#ffd700'), g: -0.02 });""","""col: i % 2 ? '#ffffff' : (hr.col || '#7df9ff'), g: 0.04 });""")

# projectile draw: jagged bolt head + flickering jagged trail + tether arc from the hand right after release
a=s.index("      // --- Ring shots: additive glowing trail, spinning/pulsing ring (round 6) ---"); b=s.index("      // --- Viruses (sprites face left; flip when moving right) ---")
s=s[:a]+"""      // --- Lightning bolt shots (round 6b): crackling head, flickering jagged trail, forks ---
      for (const h of homingRings) {
        const col = h.col || '#7df9ff', al = h.alpha || 1;
        const sp = Math.hypot(h.vx || 0, h.vy || 0) || 1, ux = (h.vx || 1) / sp, uy = (h.vy || 0) / sp;
        // head: short bright jagged segment along the direction of travel
        const head = jagLine(h.x - ux * 44, h.y - uy * 44, h.x + ux * 8, h.y + uy * 8, 6, 8);
        drawBolt(head, col, 3.2, al);
        // trail: jagged line through recent positions, flickering
        if (h.trail && h.trail.length > 2 && Math.random() < 0.85) {
          const tr = h.trail, pts = [];
          for (let t = 0; t < tr.length; t++) pts.push({ x: tr[t].x + (Math.random() - 0.5) * 7, y: tr[t].y + (Math.random() - 0.5) * 7 });
          drawBolt(pts, col, 1.7, al * 0.75);
        }
        if (Math.random() < 0.6) drawForks(head, col, 2, 18, al);
        // tether from her hand for the first few frames (the bolt "leaving" the hand)
        if ((h.age || 0) < 6 && !deathState.active) {
          const hp = handPos();
          drawBolt(jagLine(hp.x, hp.y, h.x, h.y, 7, 7), col, 1.8, al * (1 - (h.age || 0) / 6));
        }
        // hot glow at the tip
        ctx.save(); ctx.globalCompositeOperation = 'lighter';
        const g = ctx.createRadialGradient(h.x, h.y, 0, h.x, h.y, 16);
        g.addColorStop(0, 'rgba(255,255,255,0.9)'); g.addColorStop(0.35, col); g.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.globalAlpha = al * 0.8; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(h.x, h.y, 16, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }
      ctx.globalAlpha = 1;

"""+s[b:]; count+=1
# bolts are faster than rings
rep("""        vx = (target.x - h.x) / d * 6; vy = (target.y - h.y) / d * 6;
      } else { vx = h.f * 9; vy = 0; }""","""        vx = (target.x - h.x) / d * 8; vy = (target.y - h.y) / d * 8;
      } else { vx = h.f * 11; vy = 0; }""")
rep("""            if (spd > 8) { h.vx = (h.vx / spd) * 8; h.vy = (h.vy / spd) * 8; }""","""            if (spd > 10) { h.vx = (h.vx / spd) * 10; h.vy = (h.vy / spd) * 10; }""")
rep("""life: target ? 70 : 48, trail: [], col, spin: 0, age: 0 });""","""life: target ? 60 : 38, trail: [], col, spin: 0, age: 0 });""")
rep("""        if (h.trail.length > 14) h.trail.shift();""","""        if (h.trail.length > 7) h.trail.shift();""")

# sounds: zap / crackle instead of ring chime
rep("""      shoot()       { playLayered([
                        {freq:1500, endFreq:2600, dur:0.10, type:'sine', vol:0.08},
                        {freq:700, endFreq:180, dur:0.09, type:'square', vol:0.05},
                      ]); playNoise(0.05, 0.05); },""","""      shoot()       { playLayered([                           // electric zap
                        {freq:2600, endFreq:220, dur:0.13, type:'sawtooth', vol:0.07},
                        {freq:90, endFreq:60, dur:0.08, type:'square', vol:0.06},
                      ]); playNoise(0.09, 0.07);
                      for (let i = 0; i < 4; i++) setTimeout(() => playTone(1800 + Math.random() * 2400, 600, 0.018, 'square', 0.03), 15 + i * 22); },""")
rep("""      impact()      { playLayered([
                        {freq:240, endFreq:50, dur:0.18, type:'square', vol:0.10},
                        {freq:1900, endFreq:500, dur:0.12, type:'sawtooth', vol:0.04},
                      ]); playNoise(0.14, 0.12);""","""      impact()      { playLayered([                           // crackling discharge + thump
                        {freq:240, endFreq:45, dur:0.18, type:'square', vol:0.10},
                        {freq:3200, endFreq:400, dur:0.16, type:'sawtooth', vol:0.05},
                      ]); playNoise(0.16, 0.12);
                      for (let i = 0; i < 5; i++) setTimeout(() => playTone(900 + Math.random() * 3000, 300, 0.02, 'square', 0.03), 30 + i * 28);""")
rep("""      fizzle()      { playTone(900, 260, 0.14, 'sine', 0.04); playNoise(0.06, 0.025); },""","""      fizzle()      { playNoise(0.08, 0.03); for (let i = 0; i < 3; i++) setTimeout(() => playTone(2000 + Math.random() * 1500, 800, 0.015, 'square', 0.02), i * 30); },""")
