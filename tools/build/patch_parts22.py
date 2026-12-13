
# ============ round 22 (20261213f): story intro, PLAY INTRO button, custom terminal title bar ============
INTRO_JS = r'''    // ============================================================
    // ROUND 22: story intro. A calm boot log types itself out, finds the intrusion, wakes the maids, then the log is eaten by the
    // virus ("we need the USER's help"). Plays once on the very first launch (localStorage 'maidrunIntroSeen') and from the title
    // menu (PLAY INTRO / key I). Any key, click or tap skips to the final line; the next press goes to the title.
    // Visual only: its own clock (advanced from draw()), its own hash (never Math.random), nothing in the simulation is touched.
    // ============================================================
    const INTRO_SEEN_KEY = 'maidrunIntroSeen';
    const INTRO_CPS = 60, INTRO_GCPS = 26, INTRO_FCPS = 16;      // typing speed (characters / second): calm log, glitching lines, final line
    const INTRO_PAUSE_K = 0.9, INTRO_CUE_DELAY = 1.1;            // calm pauses are scaled by this; PRESS START shows this long after the last letter
    const INTRO_FINAL = "we need the USER's help";
    const INTRO_LINES = [
      { t: 'MAIDRUN OS v0.3  ::  SYSTEM BOOT LOG', c: '#00d4ff', bold: true, pause: 0.65 },
      { t: '> POWER ON .......................... OK', c: '#bfefff', pause: 0.35 },
      { t: '> MEMORY CHECK ...................... OK', c: '#bfefff', pause: 0.35 },
      { t: '> DISK CHECK ........................ OK', c: '#bfefff', pause: 0.35 },
      { t: '> SCANNING FOLDERS .................. OK', c: '#bfefff', pause: 0.60 },
      { t: '> !! INTRUSION DETECTED !!', c: '#ffd166', bold: true, pause: 0.70 },
      { t: '> VIRUSES HAVE INVADED THIS SYSTEM.', c: '#f5f6fa', pause: 0.45 },
      { t: '> SPREADING: DESKTOP > DOWNLOADS > DOCUMENTS', c: '#f5f6fa', pause: 0.30 },
      { t: '>            PROGRAM FILES > SYSTEM32', c: '#f5f6fa', pause: 0.45 },
      { t: '> BOSSES GUARDING THE EXITS:', c: '#f5f6fa', pause: 0.30 },
      { t: '>   ADWARE.EXE  TROJAN.EXE  MACRO.DOCM', c: '#ff6677', pause: 0.25 },
      { t: '>   ROOTKIT.DLL  MEGAVIRUS.SYS', c: '#ff6677', pause: 0.60 },
      { t: '> WAKING AI MAIDS ................... OK', c: '#bfefff', pause: 0.45 },
      { t: '> MAINTENANCE UNITS READY. DEPLOYING...', c: '#2ee59d', bold: true, pause: 0.90 },
      { t: '> WARNING: SIGNAL UNSTABLE_', c: '#ffd6f4', pause: 0.70, g: 1 },
      { t: '> VIRUS IS TAKING CONTROL_', c: '#ff7be3', pause: 0.70, g: 2 },
      { t: '> MAIDS CANNOT DO THIS ALONE_', c: '#ff3b5c', bold: true, pause: 0.80, g: 3 }
    ];
    const INTRO_PX = 36, INTRO_PY = 22, INTRO_PW = 790, INTRO_PH = 432;     // terminal window (logical 960x540)
    const INTRO_FLOOR_Y = VIEW_H - PCB_TH;                                  // circuit-board floor strip under the window
    const Intro = { t: 0, hold: false, lastPerf: null, skipped: false, from: 'launch', lastPress: -1e9, touch: false, starts: 0, exits: 0, skips: 0, flashUntil: 0, blips: 0, lastTyped: 0 };
    (function () {
      let tt = 0.35;
      for (const L of INTRO_LINES) { L.start = tt; L.dur = L.t.length / (L.g ? INTRO_GCPS : INTRO_CPS) + (L.g ? L.t.length * 0.012 : 0); L.end = L.start + L.dur; tt = L.end + L.pause * (L.g ? 1 : INTRO_PAUSE_K); }
      Intro.glitchAt = INTRO_LINES[14].start - 0.25;
      Intro.finalAt = tt + 0.25; Intro.finalDur = INTRO_FINAL.length / INTRO_FCPS; Intro.finalEnd = Intro.finalAt + Intro.finalDur; Intro.cueAt = Intro.finalEnd + INTRO_CUE_DELAY;
    })();
    try { Intro.touch = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches); } catch (e) {}
    window.addEventListener('touchstart', () => { Intro.touch = true; }, { once: true, passive: true });

    function introSeen() { try { return localStorage.getItem(INTRO_SEEN_KEY) === '1'; } catch (e) { return false; } }
    function introStart(from) {
      Intro.t = 0; Intro.lastPerf = null; Intro.skipped = false; Intro.from = from || 'menu'; Intro.flashUntil = 0; Intro.lastTyped = 0; Intro.lastPress = performance.now();
      Intro.starts++; gameState = 'intro';
      try { localStorage.setItem(INTRO_SEEN_KEY, '1'); } catch (e) {}
    }
    function introExit() { Intro.exits++; gameState = 'title'; Intro.lastPerf = null; SFX.menuBlip(); }
    function introSkip() { Intro.skipped = true; Intro.skips++; Intro.t = Math.max(Intro.t, Intro.cueAt); Intro.flashUntil = Intro.t + 0.4; SFX.menuBlip(); }
    // the first press skips to the final line + PRESS START; the next one (or any press once the cue is up) returns to the title
    function introPress() {
      if (gameState !== 'intro') return;
      const now = performance.now(); if (now - Intro.lastPress < 120) return; Intro.lastPress = now;   // a touch + its emulated click never count twice
      if (!Intro.skipped && Intro.t < Intro.cueAt) introSkip(); else introExit();
    }
    function introKey(e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;                                      // browser / OS shortcuts keep working
      if (e.key === 'Shift' || e.key === 'Control' || e.key === 'Alt' || e.key === 'Meta' || e.key === 'CapsLock' || e.key === 'm' || e.key === 'M') return;   // M still mutes
      e.preventDefault(); if (e.repeat) return; introPress();
    }
    function introSeek(t, hold) { Intro.t = t; Intro.hold = hold !== false; Intro.skipped = false; }   // tests / screenshots
    function introLevel(t) {
      if (t < Intro.glitchAt) return 0;
      let lv = 0.18;
      if (t >= INTRO_LINES[15].start - 0.2) lv = 0.42;
      if (t >= INTRO_LINES[16].start - 0.2) lv = 0.68;
      if (t >= Intro.finalAt - 0.3) lv = 0.95;
      return lv;
    }
    function introState() {
      const t = Intro.t; let lines = 0; for (const L of INTRO_LINES) if (t >= L.start) lines++;
      return { active: gameState === 'intro', gameState, t, glitchAt: Intro.glitchAt, finalAt: Intro.finalAt, cueAt: Intro.cueAt, skipped: Intro.skipped, cue: t >= Intro.cueAt,
        lines, total: INTRO_LINES.length, lv: introLevel(t), seen: introSeen(), starts: Intro.starts, exits: Intro.exits, skips: Intro.skips, from: Intro.from, touch: Intro.touch, hold: Intro.hold };
    }
    function introHash(a, b) { let h = (a * 374761393 + b * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177; h = h ^ (h >>> 16); return ((h >>> 0) % 100000) / 100000; }
    const INTRO_ZUP = ['\u0300','\u0301','\u0302','\u0303','\u0304','\u0306','\u0307','\u0308','\u030a','\u030b','\u030c','\u0310','\u0312','\u0313','\u031b','\u033d','\u033e','\u0342'];
    const INTRO_ZMID = ['\u0334','\u0335','\u0336','\u0337','\u0338'];
    const INTRO_ZDN = ['\u0316','\u0317','\u0318','\u0319','\u031c','\u031d','\u031e','\u0320','\u0324','\u0325','\u0326','\u0329','\u032a','\u032b','\u032c','\u032d','\u0330','\u0331'];
    const INTRO_SWAP = { O: '0', '0': 'O', I: '1', '1': 'I', E: '3', A: '4', S: '5', T: '7', L: '1', B: '8', G: '6', N: '\u0418', R: '\u042F', U: '\u0426', C: '(', D: '\u00D0' };
    // text -> [{ch, marks}]: swapped letters, stray symbols and zalgo marks, all growing with lv; protect(i) keeps a letter clean
    function introCorrupt(str, lv, tick, seed, protect) {
      const out = [];
      for (let i = 0; i < str.length; i++) {
        let ch = str[i]; const prot = protect && protect(i);
        if (ch !== ' ' && !prot) {
          const r = introHash(tick * 7 + seed, i * 3 + 1);
          if (INTRO_SWAP[ch] && r < lv * 0.45) ch = INTRO_SWAP[ch];
          else if (lv > 0.15 && r > 0.985 - lv * 0.02) ch = ['#', '%', '?', '/', '\\', '*'][Math.floor(introHash(tick, i + seed) * 6)];
        }
        let marks = '';
        if (ch !== ' ' && !prot) {
          const n = lv < 0.3 ? 0 : lv < 0.55 ? 1 : lv < 0.8 ? 2 : 3;
          if (introHash(tick + seed, i * 5 + 2) < lv * 0.9) for (let k = 0; k < n; k++) {
            const pick = introHash(tick * 3 + k, i * 11 + seed), pool = pick < 0.45 ? INTRO_ZUP : pick < 0.85 ? INTRO_ZDN : INTRO_ZMID;
            marks += pool[Math.floor(introHash(tick + k * 13, i * 17 + seed) * pool.length)];
          }
        }
        out.push({ ch, marks });
      }
      return out;
    }
    function introPlain(str) { return Array.from(str).map(ch => ({ ch, marks: '' })); }
    function introChars(arr, x, y, color, font, tick, lv) {
      ctx.textAlign = 'left'; ctx.textBaseline = 'top'; ctx.font = font; ctx.fillStyle = color;
      let cx = x;
      for (let i = 0; i < arr.length; i++) {
        const o = arr[i]; let yy = y;
        if (lv > 0.4 && introHash(tick, i + 300) < lv * 0.12) yy += (introHash(tick, i + 301) - 0.5) * 6 * lv;
        ctx.fillText(o.ch + o.marks, cx, yy); cx += ctx.measureText(o.ch).width;
      }
      return cx;
    }

    // ---- window frame: our own terminal title bar (pixel MAIDRUN mark, path title, square pixel window controls) ----
    const INTRO_ICON = [        // 14x14 pixel mark: a navy chip with a cyan M and a pink maid bow. N navy, C cyan, W white, P pink
      '.CCCCCCCCCCCC.',
      'CNNNNNNNNNNNNC',
      'CNPNPNNNNNNNNC',
      'CNNPNNNNNNNNNC',
      'CNPNPNNNNNNNNC',
      'CNNNNNNNNNNNNC',
      'CNNCNNNNNCNNNC',
      'CNNCCNNNCCNNNC',
      'CNNCNCNCNCNNNC',
      'CNNCNNCNNCNNNC',
      'CNNCNNNNNCNNNC',
      'CNNWNNNNNWNNNC',
      'CNNNNNNNNNNNNC',
      '.CCCCCCCCCCCC.'
    ];
    const INTRO_ICON_COL = { C: '#00d4ff', N: '#0e1e3a', W: '#f5f6fa', P: '#ff66cc' };
    function introDrawIcon(x, y, lv, tick) {
      for (let r = 0; r < 14; r++) for (let c = 0; c < 14; c++) {
        const k = INTRO_ICON[r][c]; if (k === '.') continue;
        let col = INTRO_ICON_COL[k];
        if (lv > 0.3 && introHash(tick, r * 14 + c + 800) < lv * 0.12) col = introHash(tick, r * 14 + c + 801) < 0.5 ? '#ff2b5c' : '#ff2bd6';   // stuck pixels
        ctx.fillStyle = col; ctx.fillRect(x + c, y + r, 1, 1);
      }
    }
    function introDrawCtrl(kind, x, y, lv, tick, i) {          // one 16x14 square pixel button: '_' minimise, 'o' maximise, 'x' close
      if (lv > 0.3 && introHash(tick, 700 + i) < lv * 0.35) { x += Math.round((introHash(tick, 710 + i) - 0.5) * 6 * lv); y += Math.round((introHash(tick, 720 + i) - 0.5) * 3 * lv); }
      const bad = kind === 'x' && lv > 0.45, col = bad ? '#ff5577' : lv > 0.6 ? '#ff7be3' : '#00d4ff';
      ctx.fillStyle = '#0b1a30'; ctx.fillRect(x, y, 16, 14);
      ctx.fillStyle = col; ctx.fillRect(x, y, 16, 1); ctx.fillRect(x, y + 13, 16, 1); ctx.fillRect(x, y, 1, 14); ctx.fillRect(x + 15, y, 1, 14);
      if (lv > 0.55 && introHash(tick, 730 + i) < lv * 0.3) {   // the glyph is eaten: three stray pixels instead
        for (let k = 0; k < 3; k++) ctx.fillRect(x + 3 + Math.floor(introHash(tick, 740 + i * 3 + k) * 10), y + 3 + Math.floor(introHash(tick, 750 + i * 3 + k) * 8), 2, 2);
      } else if (kind === '_') ctx.fillRect(x + 4, y + 9, 8, 2);
      else if (kind === 'o') { ctx.fillRect(x + 4, y + 3, 8, 1); ctx.fillRect(x + 4, y + 9, 8, 1); ctx.fillRect(x + 4, y + 3, 1, 7); ctx.fillRect(x + 11, y + 3, 1, 7); }
      else for (let k = 0; k < 7; k++) { ctx.fillRect(x + 4 + k, y + 3 + k, 2, 1); ctx.fillRect(x + 10 - k, y + 3 + k, 2, 1); }
    }
    function introDrawTitleBar(lv, tick) {
      const X = INTRO_PX, Y = INTRO_PY, W = INTRO_PW;
      ctx.fillStyle = 'rgba(0,212,255,0.10)'; ctx.fillRect(X + 2, Y + 2, W - 4, 22);
      ctx.fillStyle = lv > 0.5 ? 'rgba(255,43,92,0.55)' : 'rgba(0,212,255,0.35)'; ctx.fillRect(X + 2, Y + 24, W - 4, 1);
      introDrawIcon(X + 9, Y + 6, lv, tick);
      let title = '~/maidrun/boot.log';
      const arr = lv > 0.3 ? introCorrupt(title, lv * 0.6, tick, 99) : introPlain(title);
      introChars(arr, X + 30, Y + 7, lv > 0.5 ? '#ff9aa8' : '#9fb4c8', '12px monospace', tick, lv * 0.5);
      introDrawCtrl('_', X + W - 64, Y + 6, lv, tick, 0); introDrawCtrl('o', X + W - 44, Y + 6, lv, tick, 1); introDrawCtrl('x', X + W - 24, Y + 6, lv, tick, 2);
    }

    // ---- scene ----
    function introFloor(t, lv) {
      pcbEnsure();
      const shift = t * 14, base = Math.floor(shift / PCB_TW), k = Math.max(0, Math.min(1, (lv - 0.1) / 0.85));
      for (let i = 0; i < 5; i++) {
        const v = pcbVariantAt(base + i), tx = (base + i) * PCB_TW - shift;
        ctx.drawImage(PCB.green[v], tx, INTRO_FLOOR_Y, PCB_TW + 0.6, PCB_TH);
        if (k > 0.005) { ctx.globalAlpha = k; ctx.drawImage(PCB.red[v], tx, INTRO_FLOOR_Y, PCB_TW + 0.6, PCB_TH); ctx.globalAlpha = 1; }
      }
      ctx.fillStyle = '#c9b57a'; ctx.fillRect(0, INTRO_FLOOR_Y, VIEW_W, 1.4);
    }
    function introDrawMaid(t, alpha, pose) {
      if (alpha <= 0) return;
      const names = ['run1', 'run2', 'run3', 'run4'], fr = pose === 'hurt' ? 'hurt' : names[Math.floor(t * 8) % 4], h = 230, w = h / 2;
      ctx.save(); ctx.globalAlpha = alpha;
      drawSprite(ctx, 'maid_' + curMaid().id, maidFrame(fr), 838, INTRO_FLOOR_Y + 4 - h, w, h);
      ctx.restore();
    }
    function introLogLine(L, n, x, y, tick) {
      const font = (L.bold ? 'bold ' : '') + '17px monospace', s = L.t.slice(0, n), lineLv = L.g ? [0, 0.22, 0.5, 0.78][L.g] : 0;
      const arr = lineLv ? introCorrupt(s, lineLv, tick, INTRO_LINES.indexOf(L) * 31) : introPlain(s);
      if (!L.g && /OK$/.test(L.t) && n === L.t.length) { const cx = introChars(arr.slice(0, -2), x, y, L.c, font, tick, 0); introChars(arr.slice(-2), cx, y, '#2ee59d', 'bold 17px monospace', tick, 0); return cx; }
      return introChars(arr, x, y, L.c, font, tick, lineLv);
    }
    function introDrawFinal(t, tick) {
      const shown = Math.max(0, Math.min(INTRO_FINAL.length, Math.floor((t - Intro.finalAt) / Intro.finalDur * INTRO_FINAL.length)));
      const s = INTRO_FINAL.slice(0, shown), size = 38, y = 236;
      ctx.font = 'bold ' + size + 'px monospace';
      const userA = s.indexOf('USER'), userB = userA + 4;
      const arr = introCorrupt(s, 0.95, tick, 777, i => userA >= 0 && i >= userA && i < userB);
      const x0 = INTRO_PX + INTRO_PW / 2 - ctx.measureText(INTRO_FINAL).width / 2;
      // the log is wiped: the window goes dark, like the virus erased it, with a few leftover fragments
      const wipe = Math.min(1, (t - Intro.finalAt + 0.3) / 0.5);
      ctx.fillStyle = 'rgba(8,2,10,' + (0.975 * wipe).toFixed(3) + ')'; ctx.fillRect(INTRO_PX + 2, INTRO_PY + 26, INTRO_PW - 4, INTRO_PH - 28);
      ctx.save(); ctx.globalAlpha = 0.10 * wipe; ctx.font = '15px monospace'; ctx.textAlign = 'left'; ctx.textBaseline = 'top'; ctx.fillStyle = '#ff6677';
      const frags = ['ERR0R', '0xDEAD', 'VIRUS', '????', 'SEGFAULT', '##%%', 'M41D', 'CORRUPT'];
      for (let i = 0; i < 14; i++) { if (introHash(Math.floor(tick / 3), i + 60) < 0.45) continue; ctx.fillText(frags[Math.floor(introHash(i, 61) * frags.length)], INTRO_PX + 24 + introHash(i, 62) * (INTRO_PW - 140), INTRO_PY + 40 + introHash(i, 63) * (INTRO_PH - 80)); }
      ctx.restore();
      ctx.font = 'bold 15px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = 'rgba(255,102,119,' + (0.8 * wipe).toFixed(3) + ')';
      ctx.fillText(introCorrupt('> SYSTEM LOG CORRUPTED', 0.5, tick, 55).map(o => o.ch + o.marks).join(''), INTRO_PX + INTRO_PW / 2, 170);
      ctx.font = 'bold ' + size + 'px monospace'; ctx.textAlign = 'left'; ctx.textBaseline = 'top';
      let cx = x0;
      for (let i = 0; i < arr.length; i++) {
        const o = arr[i], isUser = userA >= 0 && i >= userA && i < userB, yy = y + (introHash(tick, i + 500) < 0.25 ? (introHash(tick, i + 501) - 0.5) * 8 : 0);
        if (isUser) { ctx.shadowColor = '#ffd166'; ctx.shadowBlur = 16; ctx.fillStyle = '#ffd166'; }
        else { ctx.shadowColor = '#ff2b5c'; ctx.shadowBlur = 10; ctx.fillStyle = introHash(tick, i + 502) < 0.2 ? '#ff7be3' : '#ff4d6d'; }
        ctx.fillText(o.ch + o.marks, cx, yy); ctx.shadowBlur = 0; cx += ctx.measureText(o.ch).width;
      }
      if (shown < INTRO_FINAL.length && Math.floor(t * 3) % 2 === 0) { ctx.fillStyle = '#ffd166'; ctx.fillRect(cx + 4, y + 4, 18, size - 6); }
    }
    // same recipe as applyGlitch (thin scanline tears, red/cyan split, flicker, scan bar), a little stronger at the top end
    function introGlitch(lv, tick, big) {
      if (lv <= 0.04) return;
      const W = canvas.width, H = canvas.height, kx = W / VIEW_W, ky = H / VIEW_H, m = big ? 1.6 : 1;
      ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
      if (introHash(tick, 901) < 0.3 + lv * 0.6) {
        const n = Math.round(lv * 7 * m);
        for (let i = 0; i < n; i++) {
          const hh = Math.max(1, Math.round((2 + introHash(tick, 910 + i) * 6) * ky * 1.4)), y0 = Math.floor(introHash(tick, 920 + i) * (VIEW_H - 8) * ky);
          const dx = (introHash(tick, 930 + i) - 0.5) * 2 * (3 + 6 * lv) * m * kx;
          ctx.drawImage(canvas, 0, y0, W, hh, dx, y0, W, hh);
        }
      }
      if (lv >= 0.25 && introHash(tick, 950) < (lv - 0.15) * 0.95 + (big ? 0.3 : 0)) {
        const d = Math.max(1, Math.round((1 + 3.5 * lv) * m * kx));
        const A = glitchBuf(0), B = glitchBuf(1), a = A.getContext('2d'), b = B.getContext('2d');
        a.globalCompositeOperation = 'copy'; a.drawImage(canvas, 0, 0); a.globalCompositeOperation = 'multiply'; a.fillStyle = '#00ffff'; a.fillRect(0, 0, W, H);
        b.globalCompositeOperation = 'copy'; b.drawImage(canvas, 0, 0); b.globalCompositeOperation = 'multiply'; b.fillStyle = '#ff0000'; b.fillRect(0, 0, W, H);
        ctx.globalCompositeOperation = 'source-over'; ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
        ctx.globalCompositeOperation = 'lighter'; ctx.drawImage(B, -d, 0); ctx.drawImage(A, d, 0);
        ctx.globalCompositeOperation = 'source-over';
      }
      const fl = introHash(tick, 970);
      if (fl < lv * 0.35) { ctx.fillStyle = fl < lv * 0.08 ? 'rgba(255,255,255,' + (0.05 + 0.06 * lv).toFixed(3) + ')' : 'rgba(0,0,0,' + (0.06 + 0.12 * lv).toFixed(3) + ')'; ctx.fillRect(0, 0, W, H); }
      if (lv > 0.35) { const by = ((tick * 7) % (VIEW_H + 60)) - 30; ctx.fillStyle = 'rgba(125,249,255,' + (0.035 + 0.04 * lv).toFixed(3) + ')'; ctx.fillRect(0, by * ky, W, 22 * ky); }
      ctx.restore();
      ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = 'rgba(0,0,0,0.10)'; for (let y = 0; y < H; y += 4 * ky) ctx.fillRect(0, y, W, ky); ctx.restore();
    }
    function drawIntro() {
      const np = performance.now(), dp = Intro.lastPerf === null ? 0 : Math.min(100, np - Intro.lastPerf); Intro.lastPerf = np;
      if (!Intro.hold) Intro.t += dp / 1000;
      const t = Intro.t, tick = Math.floor(t * 12), lv = introLevel(t), inFinal = t >= Intro.finalAt;
      // typing ticks (very quiet; silent until the browser has allowed audio)
      { let typed = 0; for (const L of INTRO_LINES) typed += Math.max(0, Math.min(L.t.length, Math.floor((t - L.start) / L.dur * L.t.length))); if (!inFinal && !Intro.hold && typed > Intro.lastTyped + 1) { Intro.blips++; try { playTone(1400 + (typed % 5) * 90, 1200, 0.012, 'square', 0.012); } catch (e) {} } if (typed > Intro.lastTyped || Intro.hold) Intro.lastTyped = typed; }
      ctx.save();
      ctx.fillStyle = 'rgba(5,12,28,0.35)'; ctx.fillRect(0, 0, VIEW_W, INTRO_FLOOR_Y);
      introFloor(t, lv);
      const wake = INTRO_LINES[12].start;
      introDrawMaid(t, t < wake ? 0 : Math.min(1, (t - wake) / 0.8) * (inFinal ? 0.55 : 1), inFinal ? 'hurt' : 'run');
      // window
      ctx.fillStyle = 'rgba(6,12,24,0.82)'; ctx.fillRect(INTRO_PX, INTRO_PY, INTRO_PW, INTRO_PH);
      ctx.strokeStyle = lv > 0.5 ? '#ff2b5c' : lv > 0 ? '#c0399e' : '#00d4ff'; ctx.lineWidth = 2; ctx.strokeRect(INTRO_PX + 1, INTRO_PY + 1, INTRO_PW - 2, INTRO_PH - 2);
      introDrawTitleBar(lv, tick);
      ctx.strokeStyle = lv > 0.5 ? '#ff6677' : '#7df9ff'; ctx.lineWidth = 2;
      for (const [x, y, sx, sy] of [[INTRO_PX, INTRO_PY, 1, 1], [INTRO_PX + INTRO_PW, INTRO_PY, -1, 1], [INTRO_PX, INTRO_PY + INTRO_PH, 1, -1], [INTRO_PX + INTRO_PW, INTRO_PY + INTRO_PH, -1, -1]]) { ctx.beginPath(); ctx.moveTo(x + sx * 10, y); ctx.lineTo(x, y); ctx.lineTo(x, y + sy * 10); ctx.stroke(); }
      // log
      let cur = -1; for (let i = 0; i < INTRO_LINES.length; i++) if (t >= INTRO_LINES[i].start) cur = i;
      for (let i = 0; i < INTRO_LINES.length; i++) {
        const L = INTRO_LINES[i]; if (t < L.start) continue;
        const n = Math.min(L.t.length, Math.floor((t - L.start) / L.dur * L.t.length)), typing = n < L.t.length;
        const cx = introLogLine(L, n, INTRO_PX + 30, INTRO_PY + 38 + i * 22.5, tick);
        if (i === cur && !inFinal && (typing || Math.floor(t * 2.5) % 2 === 0)) { ctx.fillStyle = L.g ? '#ff7be3' : '#7df9ff'; ctx.fillRect(cx + 2, INTRO_PY + 40 + i * 22.5, 9, 15); }
      }
      if (inFinal) introDrawFinal(t, tick);
      const bigTear = (t >= Intro.finalAt - 0.3 && t < Intro.finalAt + 0.35) || t < Intro.flashUntil;
      if (lv > 0.6) { const v = ctx.createRadialGradient(VIEW_W / 2, VIEW_H / 2, 200, VIEW_W / 2, VIEW_H / 2, 560); v.addColorStop(0, 'rgba(120,0,20,0)'); v.addColorStop(1, 'rgba(140,0,25,' + ((lv - 0.6) * 0.9).toFixed(3) + ')'); ctx.fillStyle = v; ctx.fillRect(0, 0, VIEW_W, VIEW_H); }
      ctx.restore();
      introGlitch(lv, tick, bigTear);
      ctx.save();
      if (t >= Intro.cueAt) {
        if (Math.floor(t * 1.6) % 2 === 0) { ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = 'bold 22px monospace'; ctx.fillStyle = '#00d4ff'; ctx.shadowColor = 'rgba(0,212,255,0.6)'; ctx.shadowBlur = 12;
          ctx.fillText(Intro.touch ? '[ TAP TO START ]' : '[ PRESS START ]', INTRO_PX + INTRO_PW / 2, 404); }
      } else if (t > 1.2) { ctx.textAlign = 'left'; ctx.textBaseline = 'middle'; ctx.font = '11px monospace'; ctx.fillStyle = 'rgba(136,153,170,0.75)'; ctx.fillText(Intro.touch ? 'tap to skip' : 'press any key to skip', INTRO_PX + 4, INTRO_FLOOR_Y - 10); }
      ctx.restore();
    }

    // ---- title menu: PLAY INTRO button (right of HIGH SCORES) + keyboard focus on the second row ----
    const INTRO_BTN = { x: 540, y: TITLE_SCORES_Y, w: 180, h: TITLE_BTN_H, col: '#2ee59d' };
    let titleFocus = 0;           // keyboard focus on the title: 0 = the FOLDERS / ENDLESS row, 1 = HIGH SCORES, 2 = PLAY INTRO (Down / Up move between rows)
    function introBtnHit(mx, my) { const r = INTRO_BTN; return mx >= r.x && mx <= r.x + r.w && my >= r.y && my <= r.y + r.h; }
    function drawIntroButton() {
      const r = INTRO_BTN, on = titleFocus === 2;
      ctx.fillStyle = '#0d1117'; ctx.fillRect(r.x, r.y, r.w, r.h);
      if (on) { ctx.globalAlpha = 0.16; ctx.fillStyle = r.col; ctx.fillRect(r.x, r.y, r.w, r.h); ctx.globalAlpha = 1; }
      ctx.strokeStyle = r.col; ctx.lineWidth = on ? 3 : 2; ctx.strokeRect(r.x, r.y, r.w, r.h);
      ctx.fillStyle = r.col; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = 'bold 20px monospace';
      ctx.fillText((on ? '\u25B6 ' : '') + 'PLAY INTRO', r.x + r.w / 2, r.y + 20);
      ctx.font = '11px monospace'; ctx.fillStyle = on ? '#c8d3e0' : '#667788'; ctx.fillText('[I] story intro', r.x + r.w / 2, r.y + 39);
    }
    function drawTitleFocus() {       // HIGH SCORES gets the same "selected" look as the mode buttons when the keyboard focus is on it
      if (titleFocus !== 1) return;
      ctx.globalAlpha = 0.16; ctx.fillStyle = '#ff3366'; ctx.fillRect(TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H); ctx.globalAlpha = 1;
      ctx.strokeStyle = '#ff3366'; ctx.lineWidth = 3; ctx.strokeRect(TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H);
    }
    function playIntro() { if (gameState !== 'title') return; introStart('menu'); }
    function titleOverlayOpen() { return document.getElementById('scoreOverlay').style.display === 'block'; }
    // returns true when the key was used by the title's extra navigation
    function titleKeyNav(e) {
      const k = e.key;
      if (titleOverlayOpen()) {       // HIGH SCORES is up: Enter / Space / Esc press its Back button when it was opened from the keyboard row
        if (titleFocus === 1 && (k === 'Enter' || k === ' ' || k === 'Space' || k === 'Escape')) { e.preventDefault(); if (!e.repeat) document.getElementById('restartBtn').click(); return true; }
        return false;
      }
      if ((k === 'i' || k === 'I') && !e.repeat) { e.preventDefault(); SFX.menuBlip(); playIntro(); return true; }
      if (k === 'ArrowDown') { e.preventDefault(); if (titleFocus === 0) { titleFocus = 1; SFX.menuBlip(); } return true; }
      if (k === 'ArrowUp') { e.preventDefault(); if (titleFocus) { titleFocus = 0; SFX.menuBlip(); } return true; }
      if (titleFocus === 0) return false;
      if (k === 'ArrowLeft' || k === 'ArrowRight' || k === 'a' || k === 'd' || k === 'A' || k === 'D') { e.preventDefault(); titleFocus = titleFocus === 1 ? 2 : 1; SFX.menuBlip(); return true; }
      if (k === 'Escape') { e.preventDefault(); titleFocus = 0; return true; }
      if (k === 'Enter' || k === ' ' || k === 'Space') {
        e.preventDefault(); if (e.repeat) return true; SFX.menuBlip();
        if (titleFocus === 1) viewHighScores(); else playIntro();
        return true;
      }
      return false;
    }
    if (!introSeen()) introStart('launch');      // first launch: the story plays before the title
'''

rep("    const TITLE_SCORES_Y = 300;\n", "    const TITLE_SCORES_Y = 300;\n\n" + INTRO_JS)
# keyboard: the intro swallows every key; the title gets I / Up / Down focus navigation
rep("      if (isTyping(e)) return;\n      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat)",
    "      if (isTyping(e)) return;\n      if (gameState === 'intro') { introKey(e); return; }                     // round 22\n      if (gameState === 'title' && titleKeyNav(e)) return;                    // round 22\n      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat)")
# pointer: any click / tap during the intro
rep("    function handlePointer(clientX, clientY) {\n", "    function handlePointer(clientX, clientY) {\n      if (gameState === 'intro') { introPress(); return; }                      // round 22\n")
rep("      { const mb = titleModeHit(mx, my); if (mb) { setTitleMode(mb); startFromTitle('click-mode'); return; } }",
    "      if (introBtnHit(mx, my)) { SFX.menuBlip(); playIntro(); return; }                // round 22\n      { const mb = titleModeHit(mx, my); if (mb) { setTitleMode(mb); startFromTitle('click-mode'); return; } }")
# draw: the intro replaces the title / select layer (the sky and skyline stay)
rep("      // --- Title / select screens ---\n      if (gameState === 'title') {",
    "      // --- Title / select screens ---\n      if (gameState === 'intro') { drawIntro(); return; }                      // round 22\n      if (gameState === 'title') {")
rep("      drawTitleButton(TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H, 'HIGH SCORES', '#ff3366');\n",
    "      drawTitleButton(TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H, 'HIGH SCORES', '#ff3366');\n      drawTitleFocus(); drawIntroButton();                // round 22: keyboard focus ring + PLAY INTRO\n")
rep(r"      ctx.fillText('\u2190 \u2192 choose mode \u00b7 ENTER start', MENU_W / 2, TITLE_START_Y - 10);",
    r"      ctx.fillText(titleFocus ? '\u2190 \u2192 choose \u00b7 ENTER select \u00b7 \u2191 back' : '\u2190 \u2192 choose mode \u00b7 ENTER start \u00b7 \u2193 more', MENU_W / 2, TITLE_START_Y - 10);")
