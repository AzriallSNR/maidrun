
# round-4 test fixes: ring HUD digits overlapped the coin; title "000" preview overlapped the MAIDRUN logo
rep("""      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      // Gold glow behind counter when full effect active""","""      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      // Gold glow behind counter when full effect active""")
rep("""      ctx.fillText(String(ringCount).padStart(3, '0'), 0, 0);""","""      ctx.fillText(String(ringCount).padStart(3, '0'), 2, 1);""")
rep("""      // Ring counter preview
      drawSprite(ctx, 'hud', SH['hudCoin'], canvas.width / 2 - 22, 113, 16, 16);
      ctx.font = '14px monospace';
      ctx.fillStyle = '#ffd700';
      ctx.textAlign = 'left';
      ctx.fillText('000', canvas.width / 2 - 4, 125);
""","")
# homing rings track the live target (flyers bob, brutes patrol; a snapshot target made rings miss)
rep("""nearest = { x: p.x + p.width / 2, y: p.y + p.height / 2, type: 'patroller' }; }""","""nearest = { x: p.x + p.width / 2, y: p.y + p.height / 2, type: 'patroller', ref: p }; }""")
rep("""nearest = { x: b.x + b.width / 2, y: b.y + b.height / 2, type: 'brute' }; }""","""nearest = { x: b.x + b.width / 2, y: b.y + b.height / 2, type: 'brute', ref: b }; }""")
rep("""nearest = { x: f.x + f.width / 2, y: f.y + f.height / 2, type: 'flyer' }; }""","""nearest = { x: f.x + f.width / 2, y: f.y + f.height / 2, type: 'flyer', ref: f }; }""")
rep("""        // Steer toward target
        if (h.target) {""","""        // Steer toward target (follow it while it is still alive)
        if (h.target && h.target.ref) {
          const t = h.target.ref;
          if (patrollers.includes(t) || brutes.includes(t) || flyers.includes(t)) {
            h.target.x = t.x + t.width / 2; h.target.y = t.y + t.height / 2;
          }
        }
        if (h.target) {""")
# launch homing rings with an initial push toward the target so far/receding brutes are reachable within the ring's life
rep("""      homingRings.push({
        x: player.x + player.width / 2,
        y: player.y + player.height / 2,
        target: nearest,""","""      const _hx = player.x + player.width / 2, _hy = player.y + player.height / 2;
      const _hd = Math.hypot(nearest.x - _hx, nearest.y - _hy) || 1;
      homingRings.push({
        x: _hx,
        y: _hy,
        vx: (nearest.x - _hx) / _hd * 5,
        vy: (nearest.y - _hy) / _hd * 5,
        target: nearest,""")
# ring counter moved left so it no longer collides with the right-aligned SCORE text
rep("""      ctx.translate(canvas.width - 130, 24);
      ctx.scale(popScale, popScale);
      // Coin sprite icon""","""      ctx.translate(canvas.width - 232, 16);
      ctx.scale(popScale, popScale);
      // Coin sprite icon""")
# on touch devices move the mute button to bottom-centre so it doesn't sit under the JUMP button
rep("""    #touchControls.show { display:flex; }""","""    #touchControls.show { display:flex; }
    body:has(#touchControls.show) #muteBtn { right:auto; left:50%; transform:translateX(-50%); }""")

# ---- round-5 fix: the menus were skipped by two auto-start timers (4 s title -> select, 15 s select -> run) ----
rep("""    function armSelectIdle() {
      // Telegram WebView fallback: if nobody interacts, start with the remembered maid
      clearTimeout(selectIdleTimer);
      selectIdleTimer = setTimeout(() => { if (gameState === 'select') confirmMaid(); }, 15000);
    }""","""    function armSelectIdle() {
      // intentionally empty: the picker waits for an explicit choice (the old 15 s idle auto-start skipped it)
      clearTimeout(selectIdleTimer);
    }""")
rep("""    function scheduleAutoStart() {
      clearTimeout(autoStartTimer);
      autoStartTimer = setTimeout(() => {
        if (gameState === 'title') {
          startFromTitle('autostart');
        }
      }, 4000);
    }""","""    function scheduleAutoStart() {
      // intentionally empty: the title waits for START / Enter / tap (the old 4 s auto-start skipped the menus)
      clearTimeout(autoStartTimer);
    }""")
# cache busting: no-cache meta + versioned asset URLs
rep("""  <title>MAIDRUN — Ring of the System</title>""","""  <meta http-equiv="Cache-Control" content="no-cache, must-revalidate">
  <meta http-equiv="Pragma" content="no-cache">
  <title>MAIDRUN — Ring of the System</title>""")
rep("""    const IMG = {};
    function loadSpritesheets(callback) {""","""    const IMG = {};
    const BUILD_VER = '@@BUILD_VER@@';
    function loadSpritesheets(callback) {""")
rep("""        IMG[key].src = url;""","""        IMG[key].src = url + '?v=' + BUILD_VER;""")
# touch buttons only while playing (they covered the picker cards on phones)
rep("""      draw();
      requestAnimationFrame(gameLoop);""","""      draw();
      if (touchEl) touchEl.style.visibility = (gameState === 'playing') ? 'visible' : 'hidden';
      requestAnimationFrame(gameLoop);""")
rep("""    const STEP_MS = 1000 / 60;""","""    const STEP_MS = 1000 / 60;
    const touchEl = document.getElementById('touchControls');""")
rep("""  <meta http-equiv="Pragma" content="no-cache">""","""  <meta http-equiv="Pragma" content="no-cache">
  <link rel="icon" href="data:,">""")
