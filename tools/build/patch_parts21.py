
# ============ round 21 (20261213e): circuit-board floor (PCB tiles, green -> red near the boss, trace pulses on kills) ============
PCB_JS = r'''    // ============================================================
    // ROUND 21: circuit-board floor. Pre-rendered PCB tiles (green and red solder mask, crossfaded by folder progress),
    // copper traces on fixed lanes so every tile joins the next one, components, and light pulses that run along the traces.
    // Visual only: its own PRNG (never Math.random) and its own clock, advanced from draw(), so the simulation is untouched.
    // ============================================================
    const PCB_TW = 240, PCB_TH = 64, PCB_TOP = 2;          // tile size in world units; a tile is drawn from groundY - PCB_TOP
    const PCB_VARIANTS = 8;
    const PCB_LANES = [17, 29, 41, 53];                     // trace lanes (tile y); every tile enters and leaves at these heights
    const PCB_RED_FROM = 0.45, PCB_RED_TO = 0.97;           // folder progress where the board starts / finishes turning red
    const PCB_CLEAN_MS = 1500;                              // after a boss is deleted the board fades back to green
    const PCB_PULSE_CAP = 48;                               // all pulses on screen (ambient + kill bursts)
    const PCB_KICK = { kill: { n: 6, busy: 0.35, sp: 7 }, boss: { n: 10, busy: 0.6, sp: 8 }, bossDead: { n: 24, busy: 1, sp: 9, hold: 1200 } };
    const PCB_BUSY_DECAY = 1 / 900;                         // busy level falls from 1 to 0 in 0.9 s (per ms)
    const PCB_PAL = {
      green: { mask: '#0f5534', mask2: '#093d25', maskHi: '#16704a', pour: '#11603c', rail: '#7dffb8', silk: '#d6eedf', glow: '#b8ffd9' },
      red:   { mask: '#741414', mask2: '#520c0c', maskHi: '#9a2222', pour: '#841c1c', rail: '#ff9a7a', silk: '#f4dcd6', glow: '#ffd2a0' }
    };
    const PCB_CHIP_LABELS = ['MR-32', '8051', 'NE555', '74HC04', 'MAID-OS', 'BIOS', 'SYS-32', 'ATM328', 'RAM 4K', 'KRNL'];
    const PCB_BANDS = ['#1b1b1b', '#7a3b10', '#d42a1e', '#ff8a1f', '#f2d02b', '#2e9b57', '#2b5bd7', '#8e44ad', '#8a8a8a', '#f5f5f5'];
    const PCB = { S: 0, layouts: null, green: [], red: [], glowG: [], glowR: [], dots: [], pulses: [], rings: [], spans: [], busy: 0, hold: 0, clean: 0, clock: 0, lastPerf: null, kicks: 0 };
    function pcbRng(seed) {
      let a = seed >>> 0;
      return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    }
    const pcbR = pcbRng(0x5eed21);
    function pcbSmooth(a, b, x) { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
    function folderGoalX() { return arenaX > 0 ? arenaX + VIEW_W * 0.30 : curFolder().len; }
    function folderProgAt(x) { return Math.max(0, Math.min(1, (x - SPAWN_X) / (folderGoalX() - SPAWN_X))); }
    // 0 = green board, 1 = red board, for the floor at world x. Endless stays green; the boss arena is fully red.
    function pcbRedAt(x) {
      if (!inFolders()) return 0;
      const k = (arenaX > 0 && x >= arenaX - 40) ? 1 : pcbSmooth(PCB_RED_FROM, PCB_RED_TO, folderProgAt(x));
      return k * (1 - PCB.clean);
    }
    // which variant each 240-unit tile uses: a fixed 64-entry sequence with no tile next to a copy of itself
    const PCB_SEQ = (() => { const R = pcbRng(0x7a11e5), q = []; for (let i = 0; i < 64; i++) { let v; do { v = Math.floor(R() * PCB_VARIANTS); } while (v === q[i - 1] || (i === 63 && v === q[0])); q.push(v); } return q; })();
    function pcbVariantAt(i) { return PCB_SEQ[((i % 64) + 64) % 64]; }
    function pcbJoins(o) { return !!o && !o.bridge && !(o.rot && o.rot.gone); }
    function pcbHex(c) { return [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)]; }
    function pcbMix(c1, c2, t) { const a = pcbHex(c1), b = pcbHex(c2); return 'rgb(' + a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(',') + ')'; }

    // ---- layout of one tile variant (palette independent) ----
    function pcbLayout(v) {
      const R = pcbRng(0xC0FFEE + v * 7919), TW = PCB_TW, L = PCB_LANES;
      const lay = { v, lanes: L.map(y => [[0, y], [TW, y]]), hidden: [[], [], [], []], parts: [], stubs: [], vias: [], leds: [], labels: [], blocks: [], pours: [] };
      const occ = {};
      const free = (band, a, b) => !(occ[band] || []).some(s => a < s[1] && b > s[0]);
      const take = (band, a, b) => (occ[band] = occ[band] || []).push([a, b]);
      const gapY = (g) => (L[g] + L[g + 1]) / 2;
      const ri = (n) => Math.floor(R() * n);
      let nR = 1 + ri(40), nC = 1 + ri(30), nU = 1 + ri(9);
      // staggered 45-degree bundle jog: all four lanes step up or down together, then back
      if (R() < 0.6) {
        const dir = R() < 0.5 ? -1 : 1, a = 16 + ri(90), len = 36 + ri(50);
        for (let i = 0; i < 4; i++) {
          const o = (dir < 0 ? i : 3 - i) * 5, y = L[i], dy = 4 * dir;
          lay.lanes[i] = [[0, y], [a + o, y], [a + o + 4, y + dy], [a + o + 4 + len, y + dy], [a + o + 8 + len, y], [TW, y]];
        }
        for (const band of ['L0', 'L1', 'L2', 'L3', 'G0', 'G1', 'G2']) take(band, a - 4, a + len + 30);
      }
      // IC chip over the two middle lanes, pins top and bottom, a few pins tied to the outer lanes
      if (R() < 0.85) for (let tr = 0; tr < 8; tr++) {
        const w = 34 + ri(4) * 6, x = 10 + ri(TW - w - 20);
        if (['G0', 'L1', 'G1', 'L2', 'G2'].every(b => free(b, x - 3, x + w + 3))) {
          for (const b of ['G0', 'L1', 'G1', 'L2', 'G2']) take(b, x - 3, x + w + 3);
          lay.hidden[1].push([x - 1, x + w + 1]); lay.hidden[2].push([x - 1, x + w + 1]);
          const pins = Math.floor((w - 4) / 5), links = [];
          for (let j = 0; j < pins; j++) { if (R() < 0.35) links.push([x + 3.2 + j * 5, 0]); if (R() < 0.35) links.push([x + 3.2 + j * 5, 1]); }
          lay.parts.push({ t: 'chip', x, w, pins, label: PCB_CHIP_LABELS[ri(PCB_CHIP_LABELS.length)], ref: 'U' + (nU++), links });
          lay.leds.push([x + w - 6, 25.5, R() < 0.5 ? 0 : 1]);
          lay.blocks.push([x - 1, 19, w + 2, 32]);
          break;
        }
      }
      const onLane = (w, tries, lanes) => {
        for (let k = 0; k < tries; k++) { const i = lanes[ri(lanes.length)], x = 6 + ri(TW - w - 12);
          if (free('L' + i, x - 3, x + w + 3)) { take('L' + i, x - 3, x + w + 3); return [i, x]; } }
        return null;
      };
      const label = (i, x, text) => { const g = i > 0 ? i - 1 : 0; if (free('G' + g, x - 1, x + 13)) { take('G' + g, x - 1, x + 13); lay.labels.push([x, gapY(g), text]); } };
      // through-hole resistors in series with a lane
      for (let k = 1 + ri(3); k > 0; k--) { const p = onLane(16, 14, [0, 1, 2, 3]); if (!p) continue; const [i, x] = p;
        lay.parts.push({ t: 'res', x, y: L[i], body: R() < 0.6 ? 0 : 1, bands: [ri(10), ri(10), ri(10)] });
        lay.hidden[i].push([x + 2, x + 14]); lay.blocks.push([x, L[i] - 3, 16, 6]); label(i, x + 2, 'R' + (nR++)); }
      // SMD ceramic caps
      for (let k = 1 + ri(2); k > 0; k--) { const p = onLane(9, 14, [0, 1, 2, 3]); if (!p) continue; const [i, x] = p;
        lay.parts.push({ t: 'cap', x, y: L[i] }); lay.hidden[i].push([x + 1, x + 8]); lay.blocks.push([x, L[i] - 2.4, 9, 4.8]); label(i, x, 'C' + (nC++)); }
      // electrolytic can on an outer lane
      if (R() < 0.55) { const p = onLane(12, 10, [0, 3]); if (p) { const [i, x] = p, g = i ? 'G2' : 'G0';
        if (free(g, x - 1, x + 13)) { take(g, x - 1, x + 13); lay.parts.push({ t: 'ecap', x: x + 6, y: L[i] }); lay.hidden[i].push([x + 0.5, x + 11.5]); lay.blocks.push([x, L[i] - 5.4, 12, 10.8]); } } }
      // little SMD parts bridging two lanes
      for (let k = 2 + ri(3); k > 0; k--) { for (let tr = 0; tr < 8; tr++) { const g = ri(3), x = 6 + ri(TW - 14);
        if (free('G' + g, x - 3, x + 6)) { take('G' + g, x - 3, x + 6); lay.parts.push({ t: 'smd', x, g }); break; } } }
      // 45-degree stubs off a lane, ending in a via
      for (let k = 2 + ri(3); k > 0; k--) { for (let tr = 0; tr < 8; tr++) { const i = ri(4), d = i === 0 ? 1 : i === 3 ? -1 : (R() < 0.5 ? 1 : -1), g = d > 0 ? i : i - 1;
        const len = 8 + ri(12), x = 8 + ri(TW - len - 24);
        if (free('G' + g, x - 2, x + len + 9) && free('L' + i, x - 1, x + 2)) { take('G' + g, x - 2, x + len + 9);
          const yy = L[i] + 4.5 * d; lay.stubs.push([[x, L[i]], [x + 4.5, yy], [x + 4.5 + len, yy]]); lay.vias.push([x + 6.5 + len, yy]); break; } } }
      // via rows and the odd mounting hole
      for (let k = 1 + ri(2); k > 0; k--) { for (let tr = 0; tr < 8; tr++) { const g = ri(3), n = 2 + ri(3), x = 6 + ri(TW - n * 4.5 - 12);
        if (free('G' + g, x - 3, x + n * 4.5 + 2)) { take('G' + g, x - 3, x + n * 4.5 + 2); for (let j = 0; j < n; j++) lay.vias.push([x + j * 4.5, gapY(g)]); break; } } }
      if (R() < 0.2) { for (let tr = 0; tr < 6; tr++) { const g = ri(3), x = 10 + ri(TW - 20);
        if (free('G' + g, x - 6, x + 6)) { take('G' + g, x - 6, x + 6); lay.parts.push({ t: 'hole', x, y: gapY(g) }); break; } } }
      // status LEDs on the board (they flicker with the chip LEDs)
      for (let k = 1 + ri(2); k > 0; k--) { for (let tr = 0; tr < 8; tr++) { const g = ri(3), x = 6 + ri(TW - 16);
        if (free('G' + g, x - 2, x + 10)) { take('G' + g, x - 2, x + 10); lay.leds.push([x, gapY(g) - 0.9, R() < 0.6 ? 0 : 1]); lay.labels.push([x + 4, gapY(g), 'D' + (1 + ri(9))]); break; } } }
      // copper pour patches under the mask
      for (let k = 1 + ri(2); k > 0; k--) { const g = ri(3), w = 30 + ri(40), x = ri(TW - w); lay.pours.push([x, gapY(g) - 3.4, w, 6.8]); }
      return lay;
    }
    function pcbLayouts() { if (!PCB.layouts) PCB.layouts = Array.from({ length: PCB_VARIANTS }, (_, v) => pcbLayout(v)); return PCB.layouts; }

    // ---- render one tile (or its glow layer) at S device pixels per unit ----
    function pcbDrawPart(g, p) {
      const rr = (x, y, w, h, r) => { g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, r); else g.rect(x, y, w, h); g.fill(); };
      const L = PCB_LANES;
      if (p.t === 'res') { const { x, y } = p;
        g.fillStyle = '#d9b14f'; g.fillRect(x, y - 2, 2.6, 4); g.fillRect(x + 13.4, y - 2, 2.6, 4);
        g.fillStyle = '#c9ccd3'; g.fillRect(x + 1.5, y - 0.5, 13, 1);
        g.fillStyle = '#20140a'; rr(x + 3, y - 3, 10, 6, 1.8);
        g.fillStyle = p.body ? '#5d93d8' : '#dcc596'; rr(x + 3.4, y - 2.6, 9.2, 5.2, 1.5);
        for (let j = 0; j < 3; j++) { g.fillStyle = PCB_BANDS[p.bands[j]]; g.fillRect(x + 5 + j * 1.9, y - 2.6, 1.1, 5.2); }
        g.fillStyle = '#c9a227'; g.fillRect(x + 10.8, y - 2.6, 0.9, 5.2);
        g.fillStyle = 'rgba(255,255,255,0.35)'; g.fillRect(x + 4, y - 2.2, 8, 0.8);
      } else if (p.t === 'cap') { const { x, y } = p;
        g.fillStyle = '#c9ccd3'; g.fillRect(x, y - 2, 2, 4); g.fillRect(x + 7, y - 2, 2, 4);
        g.fillStyle = '#c79a5e'; g.fillRect(x + 2, y - 2, 5, 4);
        g.fillStyle = 'rgba(255,255,255,0.3)'; g.fillRect(x + 0.4, y - 1.7, 8.2, 0.7);
      } else if (p.t === 'ecap') { const { x, y } = p;
        g.fillStyle = '#0a0f0c'; g.beginPath(); g.arc(x + 0.4, y + 0.5, 5.3, 0, 6.283); g.fill();
        g.fillStyle = '#c7ccd4'; g.beginPath(); g.arc(x, y, 5, 0, 6.283); g.fill();
        g.fillStyle = '#1f2d5c'; g.beginPath(); g.arc(x, y, 4.2, 0, 6.283); g.fill();
        g.fillStyle = '#a9b8dc'; g.beginPath(); g.moveTo(x, y); g.arc(x, y, 4.2, 2.4, 3.9); g.closePath(); g.fill();
        g.strokeStyle = '#c7ccd4'; g.lineWidth = 0.6; g.beginPath(); g.moveTo(x - 2.4, y); g.lineTo(x + 2.4, y); g.moveTo(x, y - 2.4); g.lineTo(x, y + 2.4); g.stroke();
      } else if (p.t === 'smd') { const x = p.x, y0 = L[p.g], y1 = L[p.g + 1];
        g.fillStyle = '#b9762f'; g.fillRect(x + 0.7, y0, 1.6, y1 - y0);
        g.fillStyle = '#d9b14f'; g.fillRect(x, y0 + 1.6, 3, 2); g.fillRect(x, y1 - 3.6, 3, 2);
        g.fillStyle = '#18181d'; g.fillRect(x - 0.2, y0 + 3.4, 3.4, y1 - y0 - 6.8);
        g.fillStyle = 'rgba(255,255,255,0.25)'; g.fillRect(x + 0.2, y0 + 3.8, 0.7, y1 - y0 - 7.6);
      } else if (p.t === 'hole') { const { x, y } = p;
        g.fillStyle = '#d9b14f'; g.beginPath(); g.arc(x, y, 4.2, 0, 6.283); g.fill();
        g.fillStyle = '#04080a'; g.beginPath(); g.arc(x, y, 2.6, 0, 6.283); g.fill();
      } else if (p.t === 'chip') { const { x, w } = p;
        g.fillStyle = '#b9762f';
        for (const [px, side] of p.links) { if (side === 0) g.fillRect(px, L[0], 2.4, 19.6 - L[0]); else g.fillRect(px, 50.4, 2.4, L[3] - 50.4); }
        g.fillStyle = '#c9ccd3';
        for (let j = 0; j < p.pins; j++) { const px = x + 3.2 + j * 5; g.fillRect(px, 19.6, 2.4, 2.6); g.fillRect(px, 47.8, 2.4, 2.6); }
        g.fillStyle = '#050608'; rr(x - 0.4, 21.6, w + 0.8, 26.8, 1.6);
        g.fillStyle = '#17191f'; rr(x, 22, w, 26, 1.3);
        g.fillStyle = '#2a2e3a'; g.fillRect(x + 1, 22.6, w - 2, 1.4);
        g.fillStyle = '#0b0c10'; g.beginPath(); g.arc(x, 35, 2.2, -1.571, 1.571); g.fill();
        g.fillStyle = '#3a3f4d'; g.beginPath(); g.arc(x + 3.4, 44.6, 1, 0, 6.283); g.fill();
        g.textAlign = 'center'; g.textBaseline = 'middle';
        g.fillStyle = '#c9ccd3'; g.globalAlpha = 0.85; g.font = 'bold 6px monospace'; g.fillText(p.label, x + w / 2, 33.6, w - 8);
        g.globalAlpha = 0.55; g.font = '4px monospace'; g.fillText(p.ref, x + w / 2, 41.4); g.globalAlpha = 1;
        g.fillStyle = '#1d2a1c'; g.fillRect(x + w - 6, 25.5, 2.6, 1.8);
      }
    }
    function pcbRenderTile(lay, pal, S, glow) {
      const cv = document.createElement('canvas'); cv.width = Math.ceil(PCB_TW * S); cv.height = Math.ceil(PCB_TH * S);
      const g = cv.getContext('2d'); g.scale(S, S); g.lineCap = 'round'; g.lineJoin = 'round';
      const path = (pts, dy) => { g.beginPath(); g.moveTo(pts[0][0], pts[0][1] + (dy || 0)); for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1] + (dy || 0)); };
      if (glow) {
        g.strokeStyle = pal.glow; g.lineCap = 'butt';
        for (const [w, a] of [[5.5, 0.22], [2.2, 0.9]]) { g.globalAlpha = a; g.lineWidth = w; for (const ln of lay.lanes) { path(ln); g.stroke(); } for (const st of lay.stubs) { path(st); g.stroke(); } }
        g.globalAlpha = 1; g.fillStyle = pal.glow; for (const [x, y] of lay.vias) { g.beginPath(); g.arc(x, y, 2.6, 0, 6.283); g.fill(); }
        g.globalCompositeOperation = 'destination-out'; for (const [x, y, w, h] of lay.blocks) g.fillRect(x, y, w, h);
        return cv;
      }
      const gr = g.createLinearGradient(0, 0, 0, PCB_TH); gr.addColorStop(0, pal.maskHi); gr.addColorStop(0.3, pal.mask); gr.addColorStop(1, pal.mask2);
      g.fillStyle = gr; g.fillRect(0, 0, PCB_TW, PCB_TH);
      const N = pcbRng(0xABCD + lay.v * 31);
      for (let i = 0; i < 180; i++) { g.globalAlpha = 0.05 + N() * 0.07; g.fillStyle = N() < 0.5 ? '#000000' : '#ffffff'; g.fillRect(N() * PCB_TW, 9 + N() * (PCB_TH - 9), 0.8, 0.8); }
      g.globalAlpha = 1;
      for (const [x, y, w, h] of lay.pours) {
        g.fillStyle = pal.pour; g.fillRect(x, y, w, h);
        g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.strokeStyle = pal.maskHi; g.globalAlpha = 0.55; g.lineWidth = 0.5; g.beginPath();
        for (let k = 0; k < w + h; k += 2.5) { g.moveTo(x + k, y); g.lineTo(x + k - h, y + h); } g.stroke(); g.restore();
      }
      // walkable edge: bright board-edge line over a row of gold edge-connector fingers
      g.fillStyle = pal.mask2; g.fillRect(0, 2, PCB_TW, 7.6);
      for (let x = 2; x < PCB_TW; x += 10) { g.fillStyle = '#6e5016'; g.fillRect(x - 0.4, 3.3, 6.8, 5.4); g.fillStyle = '#d9b14f'; g.fillRect(x, 3.6, 6, 4.8); g.fillStyle = '#ffe49a'; g.fillRect(x + 0.8, 3.9, 1.4, 4.1); }
      g.fillStyle = pal.rail; g.fillRect(0, 0, PCB_TW, 2.2); g.globalAlpha = 0.45; g.fillRect(0, 2.2, PCB_TW, 0.8); g.globalAlpha = 1;
      // copper traces (butt caps so lanes join cleanly at the tile edges)
      g.lineCap = 'butt';
      for (const [w, col] of [[3, '#4a2c0c'], [2.4, '#b9762f']]) { g.strokeStyle = col; g.lineWidth = w; for (const ln of lay.lanes) { path(ln); g.stroke(); } }
      g.strokeStyle = '#eeb06a'; g.lineWidth = 0.7; for (const ln of lay.lanes) { path(ln, -0.7); g.stroke(); }
      g.lineCap = 'round';
      for (const st of lay.stubs) { g.strokeStyle = '#b9762f'; g.lineWidth = 1.8; path(st); g.stroke(); g.strokeStyle = '#eeb06a'; g.lineWidth = 0.5; path(st, -0.5); g.stroke(); }
      for (const [x, y] of lay.vias) { g.fillStyle = '#d9b14f'; g.beginPath(); g.arc(x, y, 1.9, 0, 6.283); g.fill(); g.fillStyle = '#07140d'; g.beginPath(); g.arc(x, y, 0.8, 0, 6.283); g.fill(); }
      for (const p of lay.parts) pcbDrawPart(g, p);
      g.fillStyle = pal.silk; g.globalAlpha = 0.75; g.font = 'bold 4.2px monospace'; g.textBaseline = 'middle'; g.textAlign = 'left';
      for (const lb of lay.labels) g.fillText(lb[2], lb[0], lb[1] + 0.3);
      g.globalAlpha = 1;
      return cv;
    }
    function pcbDot(col) {
      const cv = document.createElement('canvas'); cv.width = cv.height = 32; const g = cv.getContext('2d');
      const gr = g.createRadialGradient(16, 16, 0, 16, 16, 16);
      gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.22, col); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(0, 0, 32, 32); return cv;
    }
    function pcbEnsure() {
      const S = Math.min(3, Math.max(1, Math.ceil(RES_SX - 0.05)));
      if (PCB.S === S) return;
      const L = pcbLayouts(); PCB.S = S;
      PCB.green = L.map(l => pcbRenderTile(l, PCB_PAL.green, S, false)); PCB.red = L.map(l => pcbRenderTile(l, PCB_PAL.red, S, false));
      PCB.glowG = L.map(l => pcbRenderTile(l, PCB_PAL.green, S, true)); PCB.glowR = L.map(l => pcbRenderTile(l, PCB_PAL.red, S, true));
      PCB.dots = [0, 0.25, 0.5, 0.75, 1].map(k => pcbDot(pcbMix(PCB_PAL.green.glow, PCB_PAL.red.glow, k)));
    }

    // ---- pulses ----
    function pcbLaneY(x, lane) {
      const i = Math.floor(x / PCB_TW), lx = x - i * PCB_TW, pts = pcbLayouts()[pcbVariantAt(i)].lanes[lane];
      for (let k = 1; k < pts.length; k++) if (lx <= pts[k][0]) { const a = pts[k - 1], b = pts[k], d = b[0] - a[0]; return a[1] + (b[1] - a[1]) * (d ? (lx - a[0]) / d : 0); }
      return pts[pts.length - 1][1];
    }
    function pcbHiddenAt(x, lane) {
      const i = Math.floor(x / PCB_TW), lx = x - i * PCB_TW, h = pcbLayouts()[pcbVariantAt(i)].hidden[lane];
      for (const s of h) if (lx >= s[0] && lx <= s[1]) return true;
      return false;
    }
    function pcbOnSolid(x) { for (const s of PCB.spans) if (x >= s[0] + 3 && x <= s[1] - 3) return true; return false; }
    function pcbAddPulse(p) {
      PCB.pulses.push(p);
      while (PCB.pulses.length > PCB_PULSE_CAP) { const j = PCB.pulses.findIndex(q => !q.kick); PCB.pulses.splice(j >= 0 ? j : 0, 1); }
    }
    // a kill (or a boss hit / boss death) sends a burst of pulses out from x and makes the board busy for a moment; stacks, capped
    function pcbKick(x, kind) {
      const k = PCB_KICK[kind] || PCB_KICK.kill;
      PCB.busy = Math.min(1, PCB.busy + k.busy); PCB.kicks++;
      if (k.hold) PCB.hold = Math.max(PCB.hold, k.hold);
      const spread = kind === 'bossDead' ? 420 : kind === 'boss' ? 40 : 6;
      for (let i = 0; i < k.n; i++) {
        const life = 70 + pcbR() * 30;
        pcbAddPulse({ x: x + (pcbR() * 2 - 1) * spread, lane: i % 4, dir: ((i + Math.floor(i / 4)) % 2) ? 1 : -1, sp: k.sp * (0.8 + pcbR() * 0.4), life, max: life, pow: 1, kick: true, ox: x });
      }
      PCB.rings.push({ x, t: 0, big: kind !== 'kill' }); if (PCB.rings.length > 8) PCB.rings.shift();
    }
    function pcbAdvance(dt) {
      const f = Math.min(6, dt / (1000 / 60)) * (gameState === 'playing' ? worldScale() : 1);
      PCB.clock += dt;
      if (PCB.hold > 0) PCB.hold -= dt; else PCB.busy = Math.max(0, PCB.busy - PCB_BUSY_DECAY * dt);
      const cleared = inFolders() && boss && (boss.state === 'dying' || boss.state === 'dead');
      PCB.clean = cleared ? Math.min(1, PCB.clean + dt / PCB_CLEAN_MS) : 0;
      const lo = camera.x - 500, hi = camera.x + VIEW_W + 500;
      for (let i = PCB.pulses.length - 1; i >= 0; i--) { const p = PCB.pulses[i]; p.x += p.dir * p.sp * f; p.life -= f; if (p.life <= 0 || p.x < lo || p.x > hi) PCB.pulses.splice(i, 1); }
      for (let i = PCB.rings.length - 1; i >= 0; i--) { PCB.rings[i].t += f; if (PCB.rings[i].t > 30) PCB.rings.splice(i, 1); }
      let amb = 0; for (const p of PCB.pulses) if (!p.kick) amb++;
      const want = 7 + Math.round(PCB.busy * 16);
      if (amb < want && pcbR() < (0.12 + PCB.busy * 0.6) * f) {
        const life = 90 + pcbR() * 120;
        pcbAddPulse({ x: camera.x + pcbR() * VIEW_W, lane: Math.floor(pcbR() * 4), dir: pcbR() < 0.5 ? -1 : 1, sp: 2.2 + pcbR() * 2.4 + PCB.busy * 3, life, max: life, pow: 0.5 + pcbR() * 0.3 + PCB.busy * 0.35, kick: false });
      }
    }
    function pcbFrame() {
      pcbEnsure();
      const np = performance.now(), dt = PCB.lastPerf === null ? 0 : Math.min(100, np - PCB.lastPerf); PCB.lastPerf = np;
      if (!gamePaused && !portChoice) pcbAdvance(dt);
    }
    function pcbState() { return { busy: PCB.busy, pulses: PCB.pulses.length, kick: PCB.pulses.filter(p => p.kick).length, clean: PCB.clean, kicks: PCB.kicks, S: PCB.S }; }

    // ---- drawing (world space; ctx is translated to the world) ----
    function drawPcbSpan(x0, w, edges) {
      pcbEnsure();
      const y0 = world.groundY - PCB_TOP, a = Math.max(x0, camera.x - 80), b = Math.min(x0 + w, camera.x + VIEW_W + 80);
      if (b <= a) return;
      ctx.save(); ctx.beginPath(); ctx.rect(x0, y0, w, PCB_TH); ctx.clip();
      const busy = PCB.busy, t = PCB.clock;
      for (let i = Math.floor(a / PCB_TW); i * PCB_TW < b; i++) {
        const v = pcbVariantAt(i), tx = i * PCB_TW, k = pcbRedAt(tx + PCB_TW / 2), lay = PCB.layouts[v];
        if (k < 0.995) ctx.drawImage(PCB.green[v], tx, y0, PCB_TW + 0.6, PCB_TH);
        if (k > 0.005) { ctx.globalAlpha = k; ctx.drawImage(PCB.red[v], tx, y0, PCB_TW + 0.6, PCB_TH); ctx.globalAlpha = 1; }
        if (busy > 0.02) {
          ctx.globalCompositeOperation = 'lighter';
          if (k < 0.995) { ctx.globalAlpha = busy * 0.6 * (1 - k); ctx.drawImage(PCB.glowG[v], tx, y0, PCB_TW + 0.6, PCB_TH); }
          if (k > 0.005) { ctx.globalAlpha = busy * 0.6 * k; ctx.drawImage(PCB.glowR[v], tx, y0, PCB_TW + 0.6, PCB_TH); }
          ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
        }
        // chip LEDs: a slow heartbeat, flickering hard while the board is busy
        for (let j = 0; j < lay.leds.length; j++) {
          const [lx, ly, c] = lay.leds[j], fast = busy > 0.05;
          const on = skyHash(i * 13 + j, Math.floor(t / (fast ? 50 : 650)) + j * 977) < (fast ? 0.35 + 0.6 * busy : 0.45);
          ctx.fillStyle = on ? (c ? '#ffc04d' : '#7dff9a') : '#1d2a1c'; ctx.fillRect(tx + lx, y0 + ly, 2.6, 1.8);
          if (on) { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = fast ? 0.35 + 0.55 * busy : 0.3; ctx.drawImage(PCB.dots[c ? 4 : 0], tx + lx - 3.7, y0 + ly - 4.1, 10, 10);
            ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; }
        }
      }
      if (busy > 0.02) { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = busy * 0.06; ctx.fillStyle = '#fff4e6'; ctx.fillRect(a, y0, b - a, PCB_TH); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; }
      // FR4 board edge where the floor really ends (bit 1 = left end, bit 2 = right end); joined segments show no seam
      if (edges & 1) { ctx.fillStyle = '#c9b57a'; ctx.fillRect(x0, y0, 1.6, PCB_TH); ctx.fillStyle = 'rgba(0,0,0,0.45)'; ctx.fillRect(x0 + 1.6, y0 + 2.2, 2, PCB_TH); }
      if (edges & 2) { ctx.fillStyle = '#c9b57a'; ctx.fillRect(x0 + w - 1.6, y0, 1.6, PCB_TH); ctx.fillStyle = 'rgba(0,0,0,0.45)'; ctx.fillRect(x0 + w - 3.6, y0 + 2.2, 2, PCB_TH); }
      ctx.restore();
    }
    function drawPcbPulses() {
      if (!PCB.layouts || (!PCB.pulses.length && !PCB.rings.length)) return;
      const gy = world.groundY, y0 = gy - PCB_TOP;
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      for (const p of PCB.pulses) {
        if (!pcbOnSolid(p.x) || pcbHiddenAt(p.x, p.lane)) continue;
        const dot = PCB.dots[Math.round(pcbRedAt(p.x) * 4)];
        const a = Math.min(1, p.pow * Math.min(1, p.life / 20, (p.max - p.life) / 6 + 0.25));
        const s = p.kick ? 11 : 8, tx = p.x - p.dir * s * 0.7;      // a stretched tail, then the head
        if (!pcbHiddenAt(tx, p.lane) && pcbOnSolid(tx)) { ctx.globalAlpha = a * 0.55; ctx.drawImage(dot, tx - s, y0 + pcbLaneY(tx, p.lane) - s * 0.3, s * 2, s * 0.6); }
        ctx.globalAlpha = a; ctx.drawImage(dot, p.x - s / 2, y0 + pcbLaneY(p.x, p.lane) - s / 2, s, s);
      }
      for (const r of PCB.rings) {                       // spark on the board edge where a burst starts
        if (!pcbOnSolid(r.x)) continue;
        const t = r.t / 30, s = (r.big ? 46 : 26) * (1 - 0.5 * t);
        ctx.globalAlpha = (1 - t) * 0.9; ctx.drawImage(PCB.dots[Math.round(pcbRedAt(r.x) * 4)], r.x - s / 2, gy + 1 - s / 2, s, s);
      }
      ctx.restore();
    }

    // build the tiles while the title screen is up, so the first run never stalls on them (and rasterise each one once)
    setTimeout(() => { try { pcbEnsure(); const c = document.createElement('canvas'); c.width = c.height = 2; const g = c.getContext('2d');
      for (const set of [PCB.green, PCB.red, PCB.glowG, PCB.glowR]) for (const cv of set) g.drawImage(cv, 0, 0, 2, 2); } catch (e) {} }, 0);

    // ---------------- drawing ----------------
    function drawFolderFloor() {
      // round 21: the circuit-board floor replaces the folder-colour floor wash; the board turns red near each boss instead
    }
'''
_i0 = s.index("    // ---------------- drawing ----------------\n    function drawFolderFloor() {"); _i1 = s.index("    function drawFolderIcon(", _i0)
assert s.count("    function drawFolderFloor() {") == 1
s = s[:_i0] + PCB_JS + s[_i1:]; count += 1

rep("""      // --- Ground segments: circuit-board tiles, clipped to the real segment width ---
      const TILE = world.groundHeight;   // one 60x60 row of PCB tiles
      for (const seg of groundSegments) {
        if (seg.bridge) { drawBridge(seg); continue; }
        if (seg.rot) { drawRotTile(seg, TILE); continue; }
        const nTiles = Math.ceil(seg.width / TILE);
        ctx.save();
        ctx.beginPath();
        ctx.rect(seg.x, world.groundY - 2, seg.width, world.groundHeight + 4);
        ctx.clip();
        for (let i = 0; i < nTiles; i++) {
          let key = (Math.floor(seg.x / TILE) + i) % 3 === 1 ? 'pcbMid2' : 'pcbMid';
          if (i === 0) key = 'pcbLeft';
          drawSprite(ctx, 'pcb', SPCB[key], seg.x + i * TILE, world.groundY, TILE, TILE);
        }
        // right edge tile aligned to the true end of the segment
        drawSprite(ctx, 'pcb', SPCB['pcbRight'], seg.x + seg.width - TILE, world.groundY, TILE, TILE);
        ctx.restore();
      }
""", """      // --- Ground segments: round 21 circuit-board floor (pre-rendered PCB tiles), clipped to the real segment width ---
      const TILE = world.groundHeight;
      pcbFrame();
      PCB.spans.length = 0;
      for (let si = 0; si < groundSegments.length; si++) {
        const seg = groundSegments[si];
        if (seg.bridge) { drawBridge(seg); continue; }
        if (seg.rot) { drawRotTile(seg, TILE); continue; }
        if (seg.x > camera.x + VIEW_W + 80 || seg.x + seg.width < camera.x - 80) continue;
        const pv = groundSegments[si - 1], nx = groundSegments[si + 1];
        const joinL = pcbJoins(pv) && Math.abs(pv.x + pv.width - seg.x) < 1, joinR = pcbJoins(nx) && Math.abs(nx.x - seg.x - seg.width) < 1;
        const last = PCB.spans[PCB.spans.length - 1];
        if (last && Math.abs(last[1] - seg.x) < 1) last[1] = seg.x + seg.width; else PCB.spans.push([seg.x, seg.x + seg.width]);
        drawPcbSpan(seg.x, seg.width, (joinL ? 0 : 1) | (joinR ? 0 : 2));
      }
      drawPcbPulses();                                    // round 21: light pulses along the traces
""")
rep("      drawSprite(ctx, 'pcb', SPCB.pcbMid, seg.x, gy, TILE, TILE);\n      ctx.globalAlpha = 0.55; ctx.fillStyle = '#3b1530';",
    "      drawPcbSpan(seg.x, seg.width, 0);                 // round 21: same board as the floor, darker wash + hazard dashes so it reads on green and red\n"
    "      ctx.globalAlpha = 0.68; ctx.fillStyle = '#2a0c2e';")
rep("      spawnBitBurst(kind, e);\n      if (folderStats) folderStats.squashed++;",
    "      spawnBitBurst(kind, e);\n      pcbKick(e.x + e.width / 2, 'kill');                // round 21: pulses burst out along the floor traces\n      if (folderStats) folderStats.squashed++;")
rep("      SFX.impact();\n      if (bossDef().enrage", "      SFX.impact();\n      pcbKick(hx, 'boss');                               // round 21\n      if (bossDef().enrage")
rep("      hitStop = 12; shotFlash = 8; shotFlashCol = '#ffffff';\n      SFX.death();",
    "      hitStop = 12; shotFlash = 8; shotFlashCol = '#ffffff';\n      pcbKick(b.x + b.width / 2, 'bossDead');            // round 21: the whole board lights up, then fades back to green\n      SFX.death();")
rep("      const goal = arenaX > 0 ? arenaX + VIEW_W * 0.30 : f.len;\n      const prog = arenaLocked ? 1 : Math.max(0, Math.min(1, (player.x - SPAWN_X) / (goal - SPAWN_X)));",
    "      const prog = arenaLocked ? 1 : folderProgAt(player.x);   // round 21: shared with the board's red gradient")
rep("      for (let i = 0; i < 5; i++) ctx.fillRect(seg.x + 4 + h(80 + i) * (seg.width - 8), gy - 1, 3, 2);\n",
    "      for (let i = 0; i < 5; i++) ctx.fillRect(seg.x + 4 + h(80 + i) * (seg.width - 8), gy - 1, 3, 2);\n"
    "      ctx.globalAlpha = 0.9; for (let dx = 2; dx < seg.width - 6; dx += 12) ctx.fillRect(seg.x + dx, gy - 2, 7, 2.5);   // round 21: hazard dashes on the edge\n")
