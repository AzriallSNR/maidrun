# ============ round 15 (20261212b): animated night-sky scenery + bigger playable maids (1.3x) ============
#
# SKY (purely decorative, drawn behind everything in the background pass; no entities, no collision, no gameplay state):
#   * data clouds  - two slow parallax layers of pixel-slab cloud banks with a few blinking data pixels
#   * network      - distant glowing nodes joined by faint links; tiny 0/1 packets travel along the links, tinted by the current bit era
#   * sky traffic  - an occasional shooting star and a slow satellite with a blinking red light
#   Everything lives above view y~290 (the tallest jump/ring arc reaches view y~300), at low alpha, and is a pure function of a "sky clock"
#   (no Math.random in draw), which advances with the world clock (x worldScale(), so OVERCLOCK slows it to half speed) and stops when paused.
#   The OVERCLOCK Doppler tint is drawn later over the whole view, so the sky shifts blue/red with the rest of the picture.
#
# BIGGER MAIDS: MAID_SCALE 1.3. Sprite 50x100 -> 65x130; hitbox 24x56 -> 31x73. The old hitbox already matched the figure inside the
# sprite cell (the figure fills ~53% x 59% of the cell), so scaling it by the same factor keeps hitbox == visible figure.
# Physics constants are NOT touched: jump apex / airtime / gap distance are identical (feet-based). Hand/shot origin, FIREWALL bubble and
# FIREWALL spark ring scale with the sprite. Flyers hover 14 units higher so a walking maid keeps the walk-under clearance she had before.

MAID_SCALE_JS = 1.3

# --- 1) maid size ---
rep("const MAID_W = 50, MAID_H = 100;       // on-screen size of the maid sprite",
    "const MAID_SCALE = 1.3;                // round 15: playable maids are 1.3x bigger (sprite and hitbox)\n    const MAID_W = Math.round(50 * MAID_SCALE), MAID_H = Math.round(100 * MAID_SCALE);       // on-screen size of the maid sprite (65x130)")
rep("""      y: world.groundY - 40,
      width: 24,            // hitbox (sprite is drawn 50x100)
      height: 56,""","""      y: world.groundY - Math.round(56 * MAID_SCALE),
      width: Math.round(24 * MAID_SCALE),     // hitbox 31x73 = the visible figure inside the 65x130 sprite (was 24x56 in a 50x100 sprite)
      height: Math.round(56 * MAID_SCALE),""")
rep("return { x: player.x + player.width / 2 + f * 23, y: player.y + player.height - 36, f };",
    "return { x: player.x + player.width / 2 + f * Math.round(23 * MAID_SCALE), y: player.y + player.height - Math.round(36 * MAID_SCALE), f };")
rep("const cx = player.x + player.width / 2, cy = player.y + player.height / 2 - 6, col = PU_INFO.shield.col;",
    "const cx = player.x + player.width / 2, cy = player.y + player.height / 2 - 8, col = PU_INFO.shield.col;")
rep("addFx({ kind: 'spark', x: cx + Math.cos(ang) * 26, y: cy + Math.sin(ang) * 36,",
    "addFx({ kind: 'spark', x: cx + Math.cos(ang) * 34, y: cy + Math.sin(ang) * 47,")
rep("const sbx = player.x + player.width / 2, sby = player.y + player.height / 2 - 6, sbp",
    "const sbx = player.x + player.width / 2, sby = player.y + player.height / 2 - 8, sbp")
rep("ctx.beginPath(); ctx.ellipse(sbx, sby, 30, 40, 0, 0, Math.PI * 2); ctx.fill();",
    "ctx.beginPath(); ctx.ellipse(sbx, sby, 39, 52, 0, 0, Math.PI * 2); ctx.fill();")
rep("ctx.beginPath(); ctx.ellipse(sbx, sby, 30, 40, 0, 0, Math.PI * 2); ctx.stroke();",
    "ctx.beginPath(); ctx.ellipse(sbx, sby, 39, 52, 0, 0, Math.PI * 2); ctx.stroke();")
# lunge offset on cast release scales too
rep("sx + (player.facing < 0 ? -3 : 3), sy, MAID_W, MAID_H, player.facing < 0);", "sx + (player.facing < 0 ? -4 : 4), sy, MAID_W, MAID_H, player.facing < 0);")
# flyers: same walk-under clearance as before the taller hitbox
rep("x: fx, baseY: world.groundY - 120 - Math.random() * 30, y: world.groundY - 120, width: 30, height: 26,",
    "x: fx, baseY: world.groundY - FLYER_LIFT - Math.random() * 30, y: world.groundY - FLYER_LIFT, width: 30, height: 26,")
rep("    function generateWorld() {", "    const FLYER_LIFT = 134;   // was 120: keeps the walk-under clearance (24 -> 21 units) now that the maid's hitbox is 73 tall\n    function generateWorld() {")

# --- 2) select screen: bigger maids on the cards (same factor, cards are 116x134 so keep the figure inside) ---
rep("drawSprite(ctx, 'maid_' + m.id, maidFrame('front'), r.x + r.w / 2 - 30, r.y - 36 + bob, 60, 120);",
    "drawSprite(ctx, 'maid_' + m.id, maidFrame('front'), r.x + r.w / 2 - 36, r.y - 44 + bob, 72, 144);")

# --- 3) sky scenery ---
rep("      // Far layer: faint motherboard traces (deep blue, slow parallax)", """      drawSkyScenery();

      // Far layer: faint motherboard traces (deep blue, slow parallax)""")
rep("    function draw() {\n      fitIfNeeded();", """    // ---------------- sky scenery (decor only) ----------------
    let skyMs = 0, skyLastPerf = null;
    function skyHash(a, b) {                       // deterministic 0..1 from two ints (no Math.random in draw)
      let h = Math.imul((a | 0) ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul((b | 0) + 0x7f4a7c15, 0xc2b2ae35);
      h ^= h >>> 13; h = Math.imul(h, 0x27d4eb2f); h ^= h >>> 16;
      return (h >>> 0) / 4294967296;
    }
    const SKY_CLOUD_LAYERS = [
      { par: 0.030, drift: 7,  P: 1500, n: 5, y0: 26,  y1: 120, a: 0.105, k: 1.15 },
      { par: 0.065, drift: 12, P: 1300, n: 5, y0: 120, y1: 226, a: 0.085, k: 0.9 },
    ].map((L, li) => {
      L.clouds = [];
      for (let i = 0; i < L.n; i++) {
        const w = (150 + skyHash(li * 50 + i, 1) * 150) * L.k;
        const rows = [0, 1, 2, 3].map(r => ({ w: w * [0.45, 0.78, 1.0, 0.68][r] * (0.88 + skyHash(li * 50 + i, 10 + r) * 0.24), dx: 0 }));
        for (const r of rows) r.dx = (w - r.w) * (0.15 + skyHash(li * 50 + i, 20) * 0.7);
        const dots = [0, 1, 2, 3].map(d => ({ x: skyHash(li * 50 + i, 30 + d) * w, y: skyHash(li * 50 + i, 40 + d) * 28, ph: skyHash(li * 50 + i, 50 + d) * 6.28 }));
        L.clouds.push({ x: (i + skyHash(li * 50 + i, 2) * 0.8) * L.P / L.n, y: L.y0 + skyHash(li * 50 + i, 3) * (L.y1 - L.y0), w, rows, dots });
      }
      return L;
    });
    const SKY_NET_P = 1100, SKY_NODES = (() => {
      const nodes = [];
      for (let i = 0; i < 12; i++) nodes.push({ x: (i + 0.15 + skyHash(i, 100) * 0.7) * SKY_NET_P / 12, y: 30 + skyHash(i, 101) * 215, ph: skyHash(i, 102) * 6.28 });
      const links = [];
      for (let i = 0; i < 12; i++) {
        links.push({ a: i, b: (i + 1) % 12, wrap: i === 11, sp: 0.07 + skyHash(i, 103) * 0.06, off: skyHash(i, 104), bit: skyHash(i, 105) > 0.5 });
        if (skyHash(i, 106) < 0.45) links.push({ a: i, b: (i + 2) % 12, wrap: i >= 10, sp: 0.05 + skyHash(i, 107) * 0.06, off: skyHash(i, 108), bit: skyHash(i, 109) > 0.5 });
      }
      return { nodes, links };
    })();
    function skyFade(y) { return y < 200 ? 1 : Math.max(0, 1 - (y - 200) / 90); }   // everything dissolves before the playfield (view y ~290)
    function drawSkyScenery() {
      const t = skyMs / 1000, cam = camera.x;
      ctx.save();
      // 1) data clouds
      for (const L of SKY_CLOUD_LAYERS) {
        const scroll = cam * L.par + t * L.drift;
        for (const c of L.clouds) {
          let x = ((c.x - scroll) % L.P + L.P) % L.P - 320;
          if (x > VIEW_W) continue;
          const f = skyFade(c.y) * L.a;
          if (f <= 0.002) continue;
          for (let r = 0; r < 4; r++) {
            const row = c.rows[r];
            ctx.fillStyle = r === 0 ? 'rgba(150,170,255,' + (f * 1.25).toFixed(3) + ')' : 'rgba(80,100,215,' + (f * (1.1 - r * 0.12)).toFixed(3) + ')';
            ctx.fillRect(x + row.dx, c.y + r * 7, row.w, 6);
          }
          for (const d of c.dots) {                                     // blinking data pixels inside the bank
            const bl = 0.5 + 0.5 * Math.sin(t * 1.6 + d.ph);
            ctx.fillStyle = 'rgba(0,212,255,' + (f * 2.4 * bl).toFixed(3) + ')';
            ctx.fillRect(x + d.x, c.y + d.y, 2, 2);
          }
        }
      }
      // 2) network of distant nodes with travelling 0/1 packets (packet colour = current bit era)
      const eraCol = ERA_COL[Math.min(bitEra, ERA_COL.length - 1)];
      const off = -(((cam * 0.05 + t * 3) % SKY_NET_P) + SKY_NET_P) % SKY_NET_P;
      const N = SKY_NODES.nodes;
      ctx.lineWidth = 1; ctx.font = 'bold 9px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (let copy = 0; copy < 2; copy++) {
        const ox = off + copy * SKY_NET_P;
        if (ox > VIEW_W + 100 || ox + SKY_NET_P < -100) continue;
        ctx.strokeStyle = 'rgba(90,130,255,0.16)'; ctx.beginPath();
        for (const L of SKY_NODES.links) {
          const A = N[L.a], B = N[L.b], bx = B.x + (L.wrap ? SKY_NET_P : 0);
          ctx.moveTo(ox + A.x, A.y); ctx.lineTo(ox + bx, B.y);
        }
        ctx.stroke();
        for (const n of N) {
          const x = ox + n.x; if (x < -20 || x > VIEW_W + 20) continue;
          const pu = 0.5 + 0.5 * Math.sin(t * 1.3 + n.ph), f = skyFade(n.y);
          ctx.fillStyle = 'rgba(0,212,255,' + (0.05 * f * (0.6 + pu * 0.6)).toFixed(3) + ')'; ctx.fillRect(x - 5, n.y - 5, 10, 10);
          ctx.fillStyle = 'rgba(150,215,255,' + (0.5 * f * (0.65 + pu * 0.35)).toFixed(3) + ')'; ctx.fillRect(x - 1.5, n.y - 1.5, 3, 3);
        }
        for (const L of SKY_NODES.links) {
          const A = N[L.a], B = N[L.b], bx = B.x + (L.wrap ? SKY_NET_P : 0);
          const u = (t * L.sp + L.off) % 1, px = ox + A.x + (bx - A.x) * u, py = A.y + (B.y - A.y) * u;
          if (px < -10 || px > VIEW_W + 10) continue;
          const e = Math.min(1, u * 6, (1 - u) * 6), f = skyFade(py);
          ctx.globalAlpha = 0.42 * e * f; ctx.fillStyle = eraCol;
          ctx.fillText((Math.floor(t * 2 + L.off * 9) % 2 === 0) === L.bit ? '1' : '0', px, py);
        }
        ctx.globalAlpha = 1;
      }
      // 3) sky traffic: shooting stars (9 s slots) and a slow satellite (50 s slots)
      const slot = Math.floor(t / 9), lt = t - slot * 9;
      for (let k = slot - 1; k <= slot; k++) {
        if (skyHash(k, 200) > 0.72) continue;                           // ~every 12 s on average
        const st = k * 9 + skyHash(k, 201) * 6, u = (t - st) / 1.0;
        if (u < 0 || u > 1) continue;
        const sx0 = 120 + skyHash(k, 202) * (VIEW_W - 160), sy0 = 14 + skyHash(k, 203) * 120, dirx = skyHash(k, 204) > 0.5 ? 1 : -1;
        const hx = sx0 + dirx * 230 * u, hy = sy0 + 110 * u, len = 90 * Math.sin(Math.PI * Math.min(1, u * 1.2));
        const g = ctx.createLinearGradient(hx, hy, hx - dirx * len, hy - len * 0.48);
        g.addColorStop(0, 'rgba(235,245,255,0.55)'); g.addColorStop(1, 'rgba(235,245,255,0)');
        ctx.strokeStyle = g; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(hx - dirx * len, hy - len * 0.48); ctx.stroke();
      }
      const sk = Math.floor(t / 50);
      for (let k = sk - 1; k <= sk; k++) {
        if (skyHash(k, 210) > 0.6) continue;
        const st = k * 50 + skyHash(k, 211) * 22, u = (t - st) / 26;
        if (u < 0 || u > 1) continue;
        const dirx = skyHash(k, 212) > 0.5 ? 1 : -1, x = dirx > 0 ? -20 + u * (VIEW_W + 40) : VIEW_W + 20 - u * (VIEW_W + 40);
        const y = 150 + skyHash(k, 213) * 40 - Math.sin(u * Math.PI) * 90;
        ctx.fillStyle = 'rgba(190,205,230,0.55)'; ctx.fillRect(x - 2, y - 1, 4, 3);
        ctx.fillStyle = 'rgba(110,150,255,0.5)'; ctx.fillRect(x - 8, y - 1, 5, 2); ctx.fillRect(x + 3, y - 1, 5, 2);
        if (Math.floor(t * 1.2) % 2 === 0 && (t * 1.2) % 1 < 0.35) { ctx.fillStyle = 'rgba(255,60,70,0.95)'; ctx.fillRect(x - 1, y - 3, 2, 2); ctx.fillStyle = 'rgba(255,60,70,0.18)'; ctx.fillRect(x - 4, y - 6, 8, 8); }
      }
      ctx.restore();
    }

    function draw() {
      { const np = performance.now(); const dp = skyLastPerf === null ? 0 : Math.min(100, np - skyLastPerf); skyLastPerf = np;
        if (!gamePaused) skyMs += dp * (gameState === 'playing' ? worldScale() : 1); }   // sky clock: real time, slowed with the world by OVERCLOCK, frozen while paused
      fitIfNeeded();""")
