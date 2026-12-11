
# ---------- HEAD ----------
rep('<meta charset="UTF-8">','<meta charset="UTF-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">')
rep('#muteBtn:hover { border-color: #00d4ff; color: #00d4ff; }','''#muteBtn:hover { border-color: #00d4ff; color: #00d4ff; }
    #touchControls { display:none; position:absolute; left:0; right:0; bottom:8px; z-index:6; pointer-events:none; justify-content:space-between; padding:0 10px; }
    #touchControls.show { display:flex; }
    #touchControls .grp { display:flex; gap:10px; pointer-events:auto; }
    #touchControls button { width:56px; height:56px; border-radius:50%; border:2px solid rgba(0,212,255,0.6); background:rgba(13,17,23,0.45); color:#e0f7ff; font:bold 13px monospace; touch-action:none; -webkit-user-select:none; user-select:none; }
    #touchControls button:active, #touchControls button.on { background:rgba(0,212,255,0.35); }''')
rep('<button id="muteBtn">🔊</button>','''<button id="muteBtn">🔊</button>
    <div id="touchControls">
      <div class="grp"><button data-k="left">◀</button><button data-k="right">▶</button></div>
      <div class="grp"><button data-k="homing">★</button><button data-k="attack">PUNCH</button><button data-k="jump">JUMP</button></div>
    </div>''')

# ---------- AUDIO ----------
rep("      shieldBlock() { playTone(900, 300, 0.12, 'square', 0.10); },","""      shieldBlock() { playTone(900, 300, 0.12, 'square', 0.10); },
      hit()         { playNoise(0.07, 0.16);
                      playLayered([
                        {freq:220, endFreq:70, dur:0.10, type:'square', vol:0.12},
                        {freq:1200, endFreq:400, dur:0.06, type:'sawtooth', vol:0.05},
                      ]); },""")
rep("      if (e.key === 'm' || e.key === 'M') toggleMute();","      if (isTyping(e)) return;\n      if (e.key === 'm' || e.key === 'M') toggleMute();")
rep("    // Mute toggle\n","    // Ignore game keys while typing in the name box\n    function isTyping(e) { const t = e.target; return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA'); }\n\n    // Mute toggle\n")

# ---------- SPRITES ----------
rep("    // Pre-load all spritesheets\n    const IMG = {};","""    // --- MAIDRUN cast: one 1152x256 sheet per maid, 9 frames of 128x256 ---
    const MAIDS = @@MAIDS_JSON@@;
    const MAID_FRAMES = ['stand','run1','run2','run3','run4','jump','attack','hurt','front'];
    function maidFrame(name) { const i = MAID_FRAMES.indexOf(name); return [Math.max(0, i) * 128, 0, 128, 256]; }
    const MAID_W = 50, MAID_H = 100;       // on-screen size of the maid sprite
    let selectedMaid = 0;
    try { const saved = localStorage.getItem('maidrunMaid'); const idx = MAIDS.findIndex(m => m.id === saved); if (idx >= 0) selectedMaid = idx; } catch (e) {}
    function curMaid() { return MAIDS[selectedMaid]; }

    // --- Virus enemies sheet (512x384, 128x128 frames) ---
    const SV = {
      'ground_move1':[0,0,128,128], 'ground_move2':[128,0,128,128], 'ground_hit':[256,0,128,128], 'ground_dead':[384,0,128,128],
      'brute_move1':[0,128,128,128], 'brute_move2':[128,128,128,128], 'brute_dead':[256,128,128,128],
      'flyer_fly1':[0,256,128,128], 'flyer_fly2':[128,256,128,128], 'flyer_dead':[256,256,128,128]
    };

    // --- Circuit-board ground tiles (768x128, 128x128 tiles) ---
    const SPCB = {
      'pcbLeft':[0,0,128,128], 'pcbMid':[128,0,128,128], 'pcbMid2':[256,0,128,128],
      'pcbRight':[384,0,128,128], 'pcbFill':[512,0,128,128], 'pcbFillChip':[640,0,128,128]
    };

    // Pre-load all spritesheets
    const IMG = {};""")
rep("""      let loaded = 0, total = 5;
      const sheets = {
        items: 'assets/Spritesheets/spritesheet_items.png',
        enemies: 'assets/Spritesheets/spritesheet_enemies.png',
        hud: 'assets/Spritesheets/spritesheet_hud.png',
        ground: 'assets/Spritesheets/spritesheet_ground.png',
        players: 'assets/Spritesheets/spritesheet_players.png'
      };""","""      const sheets = {
        items: 'assets/Spritesheets/spritesheet_items.png',
        hud: 'assets/Spritesheets/spritesheet_hud.png',
        viruses: 'assets/Spritesheets/spritesheet_viruses.png',
        pcb: 'assets/Spritesheets/spritesheet_pcb.png'
      };
      for (const m of MAIDS) sheets['maid_' + m.id] = 'assets/Spritesheets/spritesheet_maid_' + m.id + '.png';
      let loaded = 0;
      const total = Object.keys(sheets).length;""")

# ---------- STATE ----------
rep("    let patrollers = [];\n    let brutes = [];\n    const explosions = [];","    let patrollers = [];\n    let brutes = [];\n    let flyers = [];          // flying viruses\n    let corpses = [];         // brief dead-frame animations\n    const explosions = [];")
rep("""      width: 30,
      height: 40,""","""      width: 24,            // hitbox (sprite is drawn 50x100)
      height: 56,""")
rep("      glowTimer: 0,\n    };","      glowTimer: 0,\n      hurtTimer: 0,\n    };")

# ---------- INPUT ----------
rep("""      // Start game from title screen with Space / Enter
      if (gameState === 'title' && (e.key === ' ' || e.key === 'Space' || e.key === 'Enter')) {
        e.preventDefault();
        startGame();
        return;
      }""","""      if (isTyping(e)) return;
      // Title -> maid select with Space / Enter
      if (gameState === 'title' && (e.key === ' ' || e.key === 'Space' || e.key === 'Enter')) {
        e.preventDefault();
        startFromTitle('key');
        return;
      }
      if (gameState === 'select') { handleSelectKey(e); return; }
      if (gameState === 'playing' && (e.key === 'p' || e.key === 'P') && !e.repeat && !deathState.active && document.getElementById('scoreOverlay').style.display !== 'block') {
        gamePaused = !gamePaused; SFX.menuBlip(); return;
      }
      if (gameState === 'playing' && (e.key === 'r' || e.key === 'R') && !e.repeat) { restartRun(); return; }""")
rep("""    document.addEventListener('keyup', (e) => {
      if (e.key === 'ArrowLeft')  keys.left = false;""","""    document.addEventListener('keyup', (e) => {
      if (isTyping(e)) return;
      if (e.key === 'ArrowLeft')  keys.left = false;""")

# ---------- WORLD ----------
rep("""      patrollers = [];
      brutes = [];
      rings = [];""","""      patrollers = [];
      brutes = [];
      flyers = [];
      corpses = [];
      rings = [];""")
rep("""            y: world.groundY - 24, width: 24, height: 24,
            minX: segX + 10, maxX: segX + segW - 24,""","""            y: world.groundY - 30, width: 30, height: 30,
            minX: segX + 10, maxX: segX + segW - 30,""")
rep("""            x: segX + margin + Math.random() * (segW - margin * 2 - 36),
            y: world.groundY - 30, width: 36, height: 30,
            minX: segX + 10, maxX: segX + segW - 36,""","""            x: segX + margin + Math.random() * (segW - margin * 2 - 44),
            y: world.groundY - 40, width: 44, height: 40,
            minX: segX + 10, maxX: segX + segW - 44,""")
rep("""        // Gap with ring arc
        if (Math.random() < GAP_CHANCE) {""","""        // Flying viruses (new) — hover at head height and drift back and forth
        if (genCount > 5 && segW > 260 && Math.random() < 0.18) {
          const fx = segX + 40 + Math.random() * (segW - 110);
          flyers.push({
            x: fx, baseY: world.groundY - 120 - Math.random() * 30, y: world.groundY - 120, width: 30, height: 26,
            minX: fx - 90, maxX: fx + 90, speed: 1.2 + Math.random() * 1.2,
            dir: Math.random() < 0.5 ? 1 : -1, phase: Math.random() * Math.PI * 2,
          });
        }

        // Gap with ring arc
        if (Math.random() < GAP_CHANCE) {""")
rep("      brutes = brutes.filter(b => b.x + b.width > killX);","      brutes = brutes.filter(b => b.x + b.width > killX);\n      flyers = flyers.filter(f => f.maxX + f.width > killX);")
rep("""      if (!nearest) return;
      ringCount -= 5;""","""      for (const f of flyers) {
        const dx = f.x + f.width / 2 - (player.x + player.width / 2);
        const dy = f.y + f.height / 2 - (player.y + player.height / 2);
        const d = dx * dx + dy * dy;
        if (d < nearDist) { nearDist = d; nearest = { x: f.x + f.width / 2, y: f.y + f.height / 2, type: 'flyer' }; }
      }
      if (!nearest) return;
      ringCount -= 5;""")
rep("""      const hw = player.width / 2;
      const hh = player.height / 2;
      deathState.pieces = [
        { x: player.x, y: player.y, w: hw, h: hh, vx: -4, vy: -6, rot: 0, alpha: 1 },
        { x: player.x + hw, y: player.y, w: hw, h: hh, vx: 4, vy: -6, rot: 0, alpha: 1 },
        { x: player.x, y: player.y + hh, w: hw, h: hh, vx: -3, vy: -2, rot: 0, alpha: 1 },
        { x: player.x + hw, y: player.y + hh, w: hw, h: hh, vx: 3, vy: -2, rot: 0, alpha: 1 },
      ];""","""      // One piece: the maid's hurt frame tumbles away and fades
      deathState.pieces = [
        { x: player.x + player.width / 2, y: player.y + player.height - MAID_H / 2, vx: -player.facing * 2.5, vy: -7, rot: 0, alpha: 1, facing: player.facing },
      ];""")
rep("""        // Brief invulnerability flash
        player.glowTimer = 20;
        return;""","""        // Brief invulnerability flash
        player.glowTimer = 20;
        player.hurtTimer = 18;
        return;""")
rep("""        for (const b of brutes) { b.x += b.speed * b.dir; if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }
        if (deathState.timer <= 0) {""","""        for (const b of brutes) { b.x += b.speed * b.dir; if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }
        moveFlyers();
        if (deathState.timer <= 0) {""")
