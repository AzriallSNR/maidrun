
rep("""      // Parallax far mountains (deep blue)
      ctx.fillStyle = '#121248';
      const farX = -(camera.x * 0.08) % 480;
      for (let i = -1; i < 5; i++) {
        const px = i * 480 + farX;
        ctx.beginPath();
        ctx.moveTo(px, canvas.height);
        ctx.lineTo(px + 60, canvas.height - 200 - (i % 3) * 40);
        ctx.lineTo(px + 130, canvas.height - 120 - (i % 2) * 50);
        ctx.lineTo(px + 200, canvas.height - 240 - (i % 4) * 30);
        ctx.lineTo(px + 280, canvas.height - 150 - (i % 5) * 30);
        ctx.lineTo(px + 350, canvas.height);
        ctx.closePath();
        ctx.fill();
      }

      // Medium hills (purple)
      ctx.fillStyle = '#1a1a55';
      const midX = -(camera.x * 0.25) % 320;
      for (let i = -1; i < 7; i++) {
        const hx = i * 320 + midX;
        ctx.beginPath();
        ctx.moveTo(hx, canvas.height);
        ctx.quadraticCurveTo(hx + 80, canvas.height - 160 - (i % 3) * 40, hx + 160, canvas.height);
        ctx.fill();
      }""","""      // Far layer: faint motherboard traces (deep blue, slow parallax)
      const farX = -(camera.x * 0.08) % 480;
      ctx.strokeStyle = 'rgba(40,60,140,0.35)';
      ctx.lineWidth = 2;
      for (let i = -1; i < 3; i++) {
        const px = i * 480 + farX;
        ctx.beginPath();
        for (let k = 0; k < 5; k++) {
          const y = 150 + k * 34;
          ctx.moveTo(px, y); ctx.lineTo(px + 120 + k * 20, y);
          ctx.lineTo(px + 150 + k * 20, y - 30); ctx.lineTo(px + 480, y - 30);
        }
        ctx.stroke();
        ctx.fillStyle = 'rgba(60,90,180,0.35)';
        for (let k = 0; k < 5; k++) { ctx.beginPath(); ctx.arc(px + 120 + k * 20, 150 + k * 34, 3, 0, Math.PI * 2); ctx.fill(); }
      }

      // Mid layer: chip and capacitor silhouettes
      const midX = -(camera.x * 0.25) % 320;
      for (let i = -1; i < 4; i++) {
        const hx = i * 320 + midX;
        const h = 90 + (Math.abs(i) % 3) * 30;
        ctx.fillStyle = '#161a4e';
        ctx.fillRect(hx + 20, canvas.height - h, 120, h);
        ctx.fillStyle = '#1d2260';
        for (let p = 0; p < 8; p++) ctx.fillRect(hx + 26 + p * 14, canvas.height - h - 8, 6, 8);
        ctx.fillStyle = '#141848';
        ctx.fillRect(hx + 190, canvas.height - 70, 34, 70);
        ctx.beginPath(); ctx.ellipse(hx + 207, canvas.height - 70, 17, 6, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = 'rgba(0,212,255,0.25)';
        ctx.fillRect(hx + 30, canvas.height - h + 10, 4, 4);
      }""")
rep("""      // --- Title screen ---
      if (gameState === 'title') {
        drawTitleContent();
        return;
      }""","""      // --- Title / select screens ---
      if (gameState === 'title') {
        drawTitleContent();
        return;
      }
      if (gameState === 'select') {
        drawSelectScreen();
        return;
      }""")
a=s.index("      // --- Ground segments (sprite-tiled) ---")
b=s.index("      // --- Trail particles ---")
s=s[:a]+"""      // --- Ground segments: circuit-board tiles, clipped to the real segment width ---
      const TILE = world.groundHeight;   // one 60x60 row of PCB tiles
      for (const seg of groundSegments) {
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

"""+s[b:]; count+=1
a=s.index("      // --- Patrollers (slimes) ---")
b=s.index("      // --- Explosions ---")
s=s[:a]+"""      // --- Viruses (sprites face left; flip when moving right) ---
      const pAnim = Math.floor(Date.now() / 180) % 2;
      for (const p of patrollers) {
        const k = pAnim === 0 ? 'ground_move1' : 'ground_move2';
        drawSprite(ctx, 'viruses', SV[k], p.x + p.width / 2 - 22, p.y + p.height - 44, 44, 44, p.dir > 0);
      }
      for (const b of brutes) {
        const k = pAnim === 0 ? 'brute_move1' : 'brute_move2';
        drawSprite(ctx, 'viruses', SV[k], b.x + b.width / 2 - 30, b.y + b.height - 60, 60, 60, b.dir > 0);
      }
      const fAnim = Math.floor(Date.now() / 120) % 2;
      for (const f of flyers) {
        const k = fAnim === 0 ? 'flyer_fly1' : 'flyer_fly2';
        drawSprite(ctx, 'viruses', SV[k], f.x + f.width / 2 - 26, f.y + f.height / 2 - 30, 52, 52, f.dir > 0);
      }
      // Dead frames (brief, fading)
      for (const c of corpses) {
        const size = c.kind === 'brute' ? 60 : c.kind === 'flyer' ? 52 : 44;
        let k = c.kind + '_dead';
        if (c.kind === 'ground' && c.timer > 28) k = 'ground_hit';
        const fall = c.kind === 'flyer' ? (36 - c.timer) * 2.2 : 0;
        const by = c.kind === 'flyer' ? Math.min(world.groundY, c.y + c.height + fall) : c.y + c.height;
        ctx.globalAlpha = Math.min(1, c.timer / 12);
        drawSprite(ctx, 'viruses', SV[k], c.x + c.width / 2 - size / 2, by - size, size, size, c.dir > 0);
        ctx.globalAlpha = 1;
      }

"""+s[b:]; count+=1
a=s.index("      // --- Character ---\n      if (deathState.active) {")
b=s.index("      ctx.restore(); // camera transform")
s=s[:a]+"""      // --- Character ---
      const maidKey = 'maid_' + curMaid().id;
      if (deathState.active) {
        for (const p of deathState.pieces) {
          ctx.save();
          ctx.globalAlpha = p.alpha;
          ctx.translate(p.x, p.y);
          ctx.rotate(p.rot * 0.5 * -p.facing);
          drawSprite(ctx, maidKey, maidFrame('hurt'), -MAID_W / 2, -MAID_H / 2, MAID_W, MAID_H, p.facing < 0);
          ctx.restore();
        }
      } else {
        if (player.glowTimer > 0) {
          ctx.save();
          ctx.shadowColor = '#ffd700';
          ctx.shadowBlur = 20 + Math.sin(Date.now() / 100) * 10;
        }
        // Select sprite frame based on state (fixes: onGround for jump, velX for running)
        let frame = 'stand';
        if (player.hurtTimer > 0) frame = 'hurt';
        else if (attackState.active) frame = 'attack';
        else if (!player.onGround) frame = 'jump';
        else if (Math.abs(player.velX) > 0.5) {
          const period = Math.max(60, 160 - Math.abs(player.velX) * 9);   // faster run -> faster legs
          frame = 'run' + (1 + Math.floor(Date.now() / period) % 4);
        }
        const sx = player.x + player.width / 2 - MAID_W / 2;
        const sy = player.y + player.height - MAID_H;
        if (shieldActive > 0) {
          ctx.save();
          ctx.globalAlpha = 0.25 + Math.sin(Date.now() / 120) * 0.08;
          ctx.strokeStyle = '#00ccff'; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.ellipse(player.x + player.width / 2, player.y + player.height / 2 - 6, 30, 40, 0, 0, Math.PI * 2); ctx.stroke();
          ctx.restore();
        }
        drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
        if (player.glowTimer > 0) ctx.restore();
      }

"""+s[b:]; count+=1
rep("""      let puHudY = 8;""","""      // Selected maid name chip (top-left)
      ctx.save();
      ctx.font = 'bold 14px monospace';
      const chipLabel = curMaid().name;
      const chipW = ctx.measureText(chipLabel).width + 42;
      ctx.fillStyle = 'rgba(13,17,23,0.75)';
      ctx.fillRect(8, 6, chipW, 24);
      ctx.strokeStyle = '#ff6bd6'; ctx.lineWidth = 1.5; ctx.strokeRect(8, 6, chipW, 24);
      const ff = maidFrame('front');
      const fimg = IMG[maidKey];
      if (fimg && fimg.complete && fimg.naturalWidth) ctx.drawImage(fimg, ff[0] + 24, ff[1] + 100, 80, 80, 10, 7, 22, 22);
      ctx.fillStyle = '#ffd6f4'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.fillText(chipLabel, 36, 19);
      ctx.restore();

      let puHudY = 36;""")
rep("""      // Speed indicator (debug-feel)
      if (speed > TRAIL_THRESHOLD) {
        ctx.fillStyle = '#88ccff';
        ctx.globalAlpha = Math.min(1, (speed - TRAIL_THRESHOLD) * 0.15);
        ctx.font = '11px monospace';
        ctx.textAlign = 'left';
        ctx.fillText('>> ' + speed.toFixed(1), 10, 10);
        ctx.globalAlpha = 1;
      }""","""      // Paused overlay
      if (gamePaused && document.getElementById('scoreOverlay').style.display !== 'block') {
        ctx.fillStyle = 'rgba(0,0,0,0.5)';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#00d4ff'; ctx.font = 'bold 40px monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText('PAUSED', canvas.width / 2, canvas.height / 2 - 10);
        ctx.fillStyle = '#8899aa'; ctx.font = '14px monospace';
        ctx.fillText('P to resume  \\u2022  R to restart', canvas.width / 2, canvas.height / 2 + 26);
      }""")
rep("""        row.innerHTML = '<span>' + medal + ' ' + e.name + '</span><span style="color:#00d4ff;">' + e.score + '</span>';""","""        row.innerHTML = '<span>' + medal + ' ' + escapeHtml(e.name) + '</span><span style="color:#00d4ff;">' + escapeHtml(e.score) + '</span>';""", 2)
rep("""    function restartGame() {
      document.getElementById('scoreOverlay').style.display = 'none';
      if (gameState === 'playing') {
        gamePaused = false;
        fadeState.active = true;
        fadeState.phase = 'out';
        fadeState.alpha = 0;
      }
    }""","""    function restartGame() {
      document.getElementById('scoreOverlay').style.display = 'none';
      if (gameState === 'playing') restartRun();
    }""")
rep("""      ctx.fillText('&mdash; a maid&rsquo;s endless run &mdash;', canvas.width / 2, 205);""","""      ctx.fillText('\\u2014 a maid\\u2019s endless run \\u2014', canvas.width / 2, 205);""")
rep("""Z  Attack    |    C  Homing Ring'""","""Z  Punch    |    C  Homing Ring'""")
rep("""      ctx.fillText('M  Mute    |    P  Pause    |    R  Restart (after death)', canvas.width / 2, canvas.height - 34);""","""      ctx.fillText('M  Mute    |    P  Pause    |    R  Restart run', canvas.width / 2, canvas.height - 34);""")
