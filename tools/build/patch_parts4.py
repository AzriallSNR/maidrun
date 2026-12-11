
rep("      drawMaidIcon(320, 140);\n      drawBugIcon(680, 145);","      drawMaidIcon(150, 150);\n      drawBugIcon(655, 150);")
rep("""    function drawMaidIcon(cx, cy) {
      drawSprite(ctx, 'players', SP['alienBeige_stand'], cx - 20, cy - 30, 40, 60);
    }

    function drawBugIcon(cx, cy) {
      drawSprite(ctx, 'enemies', SE['slimeBlue'], cx - 18, cy - 16, 36, 32);
    }""","""    function drawMaidIcon(cx, cy) {
      drawSprite(ctx, 'maid_' + curMaid().id, maidFrame('front'), cx - 30, cy - 70, 60, 120);
    }

    function drawBugIcon(cx, cy) {
      drawSprite(ctx, 'viruses', SV['ground_move1'], cx - 32, cy - 40, 64, 64, true);
    }

    // ============================================================
    // MAID SELECT SCREEN
    // ============================================================
    const SEL_COLS = 6, SEL_W = 116, SEL_H = 134, SEL_X0 = (800 - SEL_COLS * SEL_W - (SEL_COLS - 1) * 8) / 2, SEL_Y0 = 48;
    let selectIdleTimer = null;
    function selCardRect(i) {
      const c = i % SEL_COLS, r = Math.floor(i / SEL_COLS);
      return { x: SEL_X0 + c * (SEL_W + 8), y: SEL_Y0 + r * (SEL_H + 8), w: SEL_W, h: SEL_H };
    }
    function drawSelectScreen() {
      const t = Date.now() / 1000;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = '#00d4ff'; ctx.font = 'bold 24px monospace';
      ctx.fillText('CHOOSE YOUR MAID', canvas.width / 2, 24);
      for (let i = 0; i < MAIDS.length; i++) {
        const m = MAIDS[i], r = selCardRect(i), sel = i === selectedMaid;
        ctx.fillStyle = sel ? 'rgba(255,107,214,0.18)' : 'rgba(13,17,23,0.78)';
        ctx.fillRect(r.x, r.y, r.w, r.h);
        ctx.strokeStyle = sel ? '#ff6bd6' : '#2a3a5a'; ctx.lineWidth = sel ? 3 : 1.5;
        ctx.strokeRect(r.x, r.y, r.w, r.h);
        const bob = sel ? Math.sin(t * 5) * 2 : 0;
        // front frame: figure occupies the lower ~60% of the 128x256 cell
        drawSprite(ctx, 'maid_' + m.id, maidFrame('front'), r.x + r.w / 2 - 30, r.y - 36 + bob, 60, 120);
        ctx.fillStyle = sel ? '#ffd6f4' : '#e6edf3'; ctx.font = 'bold 14px monospace';
        ctx.fillText(m.name, r.x + r.w / 2, r.y + r.h - 24);
        ctx.fillStyle = '#8fa3b8'; ctx.font = '10px monospace';
        const shortRole = m.role.split('\\u2022').pop().trim();
        ctx.fillText(shortRole.length > 19 ? shortRole.slice(0, 18) + '\\u2026' : shortRole, r.x + r.w / 2, r.y + r.h - 9);
      }
      const m = curMaid();
      ctx.fillStyle = '#ffd6f4'; ctx.font = 'bold 16px monospace';
      ctx.fillText(m.name + '  \\u2014  ' + m.role, canvas.width / 2, 348);
      ctx.fillStyle = '#667788'; ctx.font = '12px monospace';
      ctx.fillText('\\u2190 \\u2192 \\u2191 \\u2193 choose  \\u2022  ENTER / tap again to start  \\u2022  ESC back', canvas.width / 2, 376);
    }
    function chooseMaid(i) {
      selectedMaid = (i + MAIDS.length) % MAIDS.length;
      try { localStorage.setItem('maidrunMaid', MAIDS[selectedMaid].id); } catch (e) {}
      SFX.menuBlip();
      armSelectIdle();
    }
    function handleSelectKey(e) {
      const k = e.key;
      if (k === 'ArrowRight') { chooseMaid(selectedMaid + 1); e.preventDefault(); }
      else if (k === 'ArrowLeft') { chooseMaid(selectedMaid - 1); e.preventDefault(); }
      else if (k === 'ArrowDown') { chooseMaid(selectedMaid + SEL_COLS); e.preventDefault(); }
      else if (k === 'ArrowUp') { chooseMaid(selectedMaid - SEL_COLS); e.preventDefault(); }
      else if (k === 'Enter' || k === ' ' || k === 'Space') { e.preventDefault(); confirmMaid(); }
      else if (k === 'Escape') { clearTimeout(selectIdleTimer); gameState = 'title'; }
    }
    function confirmMaid() {
      clearTimeout(selectIdleTimer);
      try { localStorage.setItem('maidrunMaid', curMaid().id); } catch (e) {}
      SFX.menuBlip();
      startGame();
    }
    function armSelectIdle() {
      // Telegram WebView fallback: if nobody interacts, start with the remembered maid
      clearTimeout(selectIdleTimer);
      selectIdleTimer = setTimeout(() => { if (gameState === 'select') confirmMaid(); }, 15000);
    }
    function selectPointer(mx, my) {
      for (let i = 0; i < MAIDS.length; i++) {
        const r = selCardRect(i);
        if (mx >= r.x && mx <= r.x + r.w && my >= r.y && my <= r.y + r.h) {
          if (i === selectedMaid) confirmMaid(); else chooseMaid(i);
          return;
        }
      }
    }""")
rep("""    function startFromTitle(src) {
      if (gameState !== 'title') return;
      SFX.menuBlip();
      hideStartOverlay();
      startGame();
    }""","""    function startFromTitle(src) {
      if (gameState !== 'title') return;
      SFX.menuBlip();
      hideStartOverlay();
      gameState = 'select';
      armSelectIdle();
    }""")
a=s.index("    // Overlay button — real DOM element, most reliable in Telegram WebView")
b=s.index("      if (mx >= TITLE_BTN_X && mx <= TITLE_BTN_X + TITLE_BTN_W) {")
s=s[:a]+"""    // One pointer handler for title + select, in canvas coordinates (the canvas may be CSS-scaled)
    function canvasPoint(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      return { mx: (clientX - rect.left) * canvas.width / rect.width, my: (clientY - rect.top) * canvas.height / rect.height };
    }
    function handlePointer(clientX, clientY) {
      const { mx, my } = canvasPoint(clientX, clientY);
      if (gameState === 'select') { selectPointer(mx, my); return; }
      if (gameState === 'title') titlePointer(mx, my);
    }
    // Overlay button — real DOM element, most reliable in Telegram WebView. It now forwards the
    // real position, so the HIGH SCORES button is reachable.
    const startOverlay = document.getElementById('startOverlayBtn');
    startOverlay.addEventListener('click', (e) => handlePointer(e.clientX, e.clientY));
    startOverlay.addEventListener('touchstart', (e) => { e.preventDefault(); const t = e.changedTouches[0]; handlePointer(t.clientX, t.clientY); }, {passive: false});
    canvas.addEventListener('touchstart', (e) => { if (gameState === 'playing') return; e.preventDefault(); const t = e.changedTouches[0]; handlePointer(t.clientX, t.clientY); }, {passive: false});
    canvas.addEventListener('click', (e) => handlePointer(e.clientX, e.clientY));

    function titlePointer(mx, my) {
"""+s[b:]; count+=1
rep("""      // Click anywhere below the title area starts the game
      if (my > 210) {
        startFromTitle('click-anywhere');
      }
    });""","""      // Click anywhere below the title area goes to maid select
      if (my > 210) {
        startFromTitle('click-anywhere');
      }
    }""")
rep("""    function gameLoop() {
      update();
      draw();
      requestAnimationFrame(gameLoop);
    }""","""    // Fixed 60 Hz simulation step, decoupled from the display refresh rate
    const STEP_MS = 1000 / 60;
    let lastTime = null, accMs = 0;
    function gameLoop(now) {
      if (now === undefined) now = performance.now();
      if (lastTime === null) lastTime = now;
      accMs += Math.min(250, now - lastTime);
      lastTime = now;
      let steps = 0;
      while (accMs >= STEP_MS && steps < 5) { update(); accMs -= STEP_MS; steps++; }
      if (steps === 5) accMs = 0;
      draw();
      requestAnimationFrame(gameLoop);
    }

    // ============================================================
    // TOUCH CONTROLS (shown on touch devices)
    // ============================================================
    (function setupTouch() {
      const tc = document.getElementById('touchControls');
      const showTc = () => tc.classList.add('show');
      if (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) showTc();
      window.addEventListener('touchstart', showTc, { once: true, passive: true });
      for (const b of tc.querySelectorAll('button')) {
        const k = b.dataset.k;
        const down = (e) => {
          e.preventDefault(); b.classList.add('on'); initAudio();
          if (k === 'left') keys.left = true;
          else if (k === 'right') keys.right = true;
          else if (k === 'jump') { if (!keys.jump) keys.jumpPressed = true; keys.jump = true; }
          else if (k === 'attack') { if (!keys.attack) keys.attackPressed = true; keys.attack = true; }
          else if (k === 'homing' && gameState === 'playing' && !deathState.active && !gamePaused) fireHomingRing();
        };
        const up = (e) => {
          e.preventDefault(); b.classList.remove('on');
          if (k === 'left') keys.left = false;
          else if (k === 'right') keys.right = false;
          else if (k === 'jump') keys.jump = false;
          else if (k === 'attack') keys.attack = false;
        };
        b.addEventListener('touchstart', down, { passive: false });
        b.addEventListener('touchend', up, { passive: false });
        b.addEventListener('touchcancel', up, { passive: false });
        b.addEventListener('mousedown', down);
        b.addEventListener('mouseup', up);
        b.addEventListener('mouseleave', up);
      }
    })();""")
rep("""    loadSpritesheets(() => {
      scheduleAutoStart();
      gameLoop();
    });""","""    loadSpritesheets(() => {
      scheduleAutoStart();
      requestAnimationFrame(gameLoop);
    });""")
# remove now-unused Kenney player/enemy/ground tables (sheets are no longer shipped)
a=s.index("    // --- Enemies sheet (1024x2048) ---"); b=s.index("    // --- HUD sheet (1024x1024) ---"); s=s[:a]+s[b:]; count+=1
a=s.index("    // --- Ground/terrain sheet (1024x2048) ---"); b=s.index("    // --- MAIDRUN cast"); s=s[:a]+s[b:]; count+=1
