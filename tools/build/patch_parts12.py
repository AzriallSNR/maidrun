
# ============ round 12 (20261211j): OVERCLOCK Doppler shift — blue ahead of the maid, red behind, smooth swap on turn; red/blue ghost split on viruses ============

# --- state: smoothed direction for the Doppler tint (-1 = facing left, +1 = facing right) ---
rep("""    function worldScale() {
      return (speedBoostTimer > 0 && gameState === 'playing' && !deathState.active && !fadeState.active) ? OVERCLOCK_SCALE : 1;
    }
""","""    function worldScale() {
      return (speedBoostTimer > 0 && gameState === 'playing' && !deathState.active && !fadeState.active) ? OVERCLOCK_SCALE : 1;
    }
    let ocDir = 1;
    function resetOcDir() { ocDir = player.facing || 1; }
    // Ease ocDir toward the maid's direction of travel (velocity when moving, facing when standing).
    // 0.13 per frame reaches ~90% of a flip in about 0.25 s, so turning over swaps the colours smoothly instead of snapping.
    function updateOcDir() {
      const want = Math.abs(player.velX) > 0.3 ? Math.sign(player.velX) : (player.facing || 1);
      ocDir += (want - ocDir) * 0.13;
      if (Math.abs(want - ocDir) < 0.005) ocDir = want;
    }
""")

# --- new run / respawn: start with the right side (spawn facing) ---
rep("""      magnetTimer = 0;
      shieldActive = 0;
      speedBoostTimer = 0;
      genCount = 0;""","""      magnetTimer = 0;
      shieldActive = 0;
      speedBoostTimer = 0;
      ocDir = 1;
      genCount = 0;""")

# --- smooth the direction once per live simulation step ---
rep("""      worldClockMs += (1000 / 60) * worldScale();
""","""      worldClockMs += (1000 / 60) * worldScale();
      updateOcDir();
""")

# --- viruses: faint red/blue chromatic-split ghosts in place of the lime afterimages ---
rep("""      // While OVERCLOCK is on, each virus leaves a short lime afterimage so the slowed world reads clearly.""",
    """      // While OVERCLOCK is on, each virus gets a faint red/blue chromatic split, offset along its direction of travel:
      // blue on the leading side, red trailing behind (the same Doppler idea as the screen tint).""")
rep("""        if (ocOn) {
          ctx.save();
          ctx.globalAlpha = 0.16; ctx.fillStyle = PU_INFO.speed.col;
          ctx.beginPath(); ctx.ellipse(e.x + e.width / 2, e.y + e.height - 2, dw * 0.42, 5, 0, 0, Math.PI * 2); ctx.fill();   // lime glow under the feet
          for (let g = 3; g >= 1; g--) { ctx.globalAlpha = 0.07 + 0.05 * (4 - g); drawSprite(ctx, 'viruses', SV[k], dx - e.dir * g * 9, dy, dw, dh, e.dir > 0); }
          ctx.restore();
        }
        drawSprite(ctx, 'viruses', SV[k], dx, dy, dw, dh, e.dir > 0);""",
"""        if (ocOn) { ctx.save(); ctx.globalAlpha = 0.22; drawSpriteTinted(SV[k], dx - e.dir * 3, dy, dw, dh, e.dir > 0, '#ff3b4e'); drawSpriteTinted(SV[k], dx + e.dir * 3, dy, dw, dh, e.dir > 0, '#3b7bff'); ctx.restore(); }
        drawSprite(ctx, 'viruses', SV[k], dx, dy, dw, dh, e.dir > 0);""")
rep("""        if (ocOn) {
          ctx.save(); ctx.globalAlpha = 0.14; ctx.fillStyle = PU_INFO.speed.col;
          ctx.beginPath(); ctx.arc(f.x + f.width / 2, f.y + f.height / 2, 20, 0, Math.PI * 2); ctx.fill();
          for (let g = 3; g >= 1; g--) { ctx.globalAlpha = 0.07 + 0.05 * (4 - g); drawSprite(ctx, 'viruses', SV[k], dx - f.dir * g * 9, dy, 52, 52, f.dir > 0); }
          ctx.restore();
        }""",
"""        if (ocOn) { ctx.save(); ctx.globalAlpha = 0.22; drawSpriteTinted(SV[k], dx - f.dir * 3, dy, 52, 52, f.dir > 0, '#ff3b4e'); drawSpriteTinted(SV[k], dx + f.dir * 3, dy, 52, 52, f.dir > 0, '#3b7bff'); ctx.restore(); }""")

# --- tinted sprite helper (silhouette of a virus sprite in one colour), cached per frame + colour ---
rep("""      const ocOn = worldScale() < 1;
""","""      const ocOn = worldScale() < 1;
      const tintCache = {};
      function drawSpriteTinted(sp, dx, dy, dw, dh, flipX, col) {
        const key = sp.join(',') + col;
        let cv = tintCache[key];
        if (!cv) {
          cv = document.createElement('canvas'); cv.width = sp[2]; cv.height = sp[3];
          const g = cv.getContext('2d');
          g.drawImage(IMG.viruses, sp[0], sp[1], sp[2], sp[3], 0, 0, sp[2], sp[3]);
          g.globalCompositeOperation = 'source-in'; g.fillStyle = col; g.fillRect(0, 0, sp[2], sp[3]);
          tintCache[key] = cv;
        }
        const prev = ctx.imageSmoothingEnabled; ctx.imageSmoothingEnabled = false;
        if (flipX) { ctx.save(); ctx.translate(dx + dw, dy); ctx.scale(-1, 1); ctx.drawImage(cv, 0, 0, dw, dh); ctx.restore(); }
        else ctx.drawImage(cv, dx, dy, dw, dh);
        ctx.imageSmoothingEnabled = prev;
      }
""")

# --- screen: Doppler tint replaces the lime wash + vignette ---
a=s.index("      // --- OVERCLOCK tint: faint lime wash + lime vignette while the world is slowed ---"); b=s.index("      // --- Fade overlay ---"); count+=1
s=s[:a]+r'''      // --- OVERCLOCK Doppler tint: the side the maid runs towards shifts blue, the side behind her shifts red ---
      if (worldScale() < 1) {
        const W = canvas.width, H = canvas.height;
        const ocFade = Math.min(1, speedBoostTimer / 30);                                  // fades out over the last half second
        const spd = Math.min(1, Math.abs(player.velX) / RUN_SPEED);
        const strength = (0.26 + 0.12 * spd) * ocFade;                                     // visible even standing still, a bit stronger at speed
        const t = (ocDir + 1) / 2;                                                         // 0 = heading left, 1 = heading right
        const mix = (a, b) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
        const RED = [255, 56, 64], BLUE = [52, 120, 255];
        const left = mix(BLUE, RED), right = mix(RED, BLUE);                               // left edge: blue when heading left, red when heading right
        const rgba = (c, al) => 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + al.toFixed(3) + ')';
        ctx.save();
        const gl = ctx.createLinearGradient(0, 0, W * 0.36, 0);                            // strongest at the edge, clear by the middle third
        gl.addColorStop(0, rgba(left, strength)); gl.addColorStop(0.55, rgba(left, strength * 0.35)); gl.addColorStop(1, rgba(left, 0));
        ctx.fillStyle = gl; ctx.fillRect(0, 0, W * 0.36, H);
        const gr = ctx.createLinearGradient(W, 0, W * 0.64, 0);
        gr.addColorStop(0, rgba(right, strength)); gr.addColorStop(0.55, rgba(right, strength * 0.35)); gr.addColorStop(1, rgba(right, 0));
        ctx.fillStyle = gr; ctx.fillRect(W * 0.64, 0, W * 0.36, H);
        ctx.restore();
      }

'''+s[b:]
