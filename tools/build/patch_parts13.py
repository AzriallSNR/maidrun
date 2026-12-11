
# ============ round 13 (20261211k): FIREWALL turns a contact into a kill + 1 s grace; Suki/all maids: visible run cycle (own clock, bob + lean) ============
#
# BUG 1 root cause: die() consumed the FIREWALL on the first overlapping frame but left the virus alive and gave the maid no
# invulnerability (hurtTimer only picked the 'hurt' sprite). The virus was still touching her one step later, die() ran again
# with shieldActive == 0, and she died. The old test cleared the patroller before stepping on, so it never saw this.
#
# BUG 2: the run frames are on the sheet and the frame logic is unchanged since round 9, but Suki's four run frames differ only by a
# few px of leg/arm at 50x100 on screen (her long hakama hides the legs), and nothing else moved, so she read as static.

# --- player state: grace window after a FIREWALL break + run-animation phase ---
rep("""      hurtTimer: 0,
    };""","""      hurtTimer: 0,
      invulnTimer: 0,   // frames of grace after the FIREWALL breaks (enemy contact is ignored; pits still kill)
      animPhase: 0,     // run-cycle position in frames (advances with |velX| per simulation step, independent of OVERCLOCK)
    };""")

# --- the frame the maid shows, in one place (draw() and tests both use it) ---
rep("""    function maidFrame(name) {""","""    const RUN_BOB = true;       // procedural bob + forward lean while running (the sheet's run frames differ by only a few px)
    const GRACE_FRAMES = 60;    // 1 s of invulnerability after FIREWALL breaks
    function playerFrameName() {
      if (player.hurtTimer > 0) return 'hurt';
      if (castState.timer > 0) return castState.timer > CAST_TOTAL - CAST_WINDUP ? 'cast1' : 'cast2';
      if (attackState.active) return 'attack';
      if (!player.onGround) return 'jump';
      if (Math.abs(player.velX) > 0.5) return 'run' + (1 + Math.floor(player.animPhase) % 4);
      return 'stand';
    }
    function maidFrame(name) {""")
rep("""        let frame = 'stand';
        if (player.hurtTimer > 0) frame = 'hurt';
        else if (castState.timer > 0) frame = castState.timer > CAST_TOTAL - CAST_WINDUP ? 'cast1' : 'cast2';
        else if (attackState.active) frame = 'attack';
        else if (!player.onGround) frame = 'jump';
        else if (Math.abs(player.velX) > 0.5) {
          const period = Math.max(60, 160 - Math.abs(player.velX) * 9);   // faster run -> faster legs
          frame = 'run' + (1 + Math.floor(Date.now() / period) % 4);
        }
""","""        const frame = playerFrameName();
""")

# --- run clock: one step per simulation frame, faster legs at higher speed (14 fps at full speed), never scaled by worldScale() ---
rep("""      updateOcDir();
      if (castState.timer > 0) {""","""      updateOcDir();
      updatePlayerAnim();
      if (castState.timer > 0) {""")
rep("""    let ocDir = 1;
""","""    let ocDir = 1;
    function updatePlayerAnim() {
      const v = Math.abs(player.velX);
      if (v <= 0.5) { player.animPhase = 0; return; }                          // standing: next run starts on run1
      if (player.onGround) player.animPhase += (1000 / Math.max(60, 160 - v * 9)) / 60;   // frames per second -> per step
    }
""")

# --- drawing: flicker during grace, bob + lean while running ---
rep("""        } else drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
        if (player.glowTimer > 0) ctx.restore();""","""        } else {
          ctx.save();
          if (player.invulnTimer > 0 && ((player.invulnTimer >> 2) & 1)) ctx.globalAlpha = 0.35;   // grace-window flicker
          if (RUN_BOB && frame.startsWith('run')) {
            const spd = Math.min(1, Math.abs(player.velX) / RUN_SPEED);
            const bob = -(2 + 2.5 * spd) * Math.abs(Math.sin(player.animPhase * Math.PI / 2));    // up on the passing frames, down on the contacts
            const px = sx + MAID_W / 2, py = sy + MAID_H;                                           // pivot at the feet
            ctx.translate(px, py + bob); ctx.rotate(player.facing * (0.04 + 0.05 * spd)); ctx.translate(-px, -py);   // lean into the run (2-5 degrees)
          }
          drawSprite(ctx, maidKey, maidFrame(frame), sx, sy, MAID_W, MAID_H, player.facing < 0);
          ctx.restore();
        }
        if (player.glowTimer > 0) ctx.restore();""")

# --- FIREWALL ---
rep("""    function die() {
      if (deathState.active) return;
      // Shield blocks one hit
      if (shieldActive > 0) {
        shieldActive = 0;
        SFX.shieldBlock();
        // Brief invulnerability flash
        player.glowTimer = 20;
        player.hurtTimer = 18;
        return;
      }
      SFX.death();""","""    // FIREWALL breaks: shieldBlock sound, a pop + ring in the FIREWALL colour, and 1 s of grace so a second enemy
    // overlapping in the same instant (or the same one next frame) cannot kill her.
    function breakFirewall() {
      shieldActive = 0;
      SFX.shieldBlock();
      player.glowTimer = 20;
      player.hurtTimer = 18;
      player.invulnTimer = GRACE_FRAMES;
      const cx = player.x + player.width / 2, cy = player.y + player.height / 2 - 6, col = PU_INFO.shield.col;
      fxBursts.push({ kind: 'pop', x: cx, y: cy, t: 10, max: 10, col });
      fxBursts.push({ kind: 'shock', x: cx, y: cy, t: 14, max: 14, col });
      for (let i = 0; i < 14; i++) {
        const ang = (i / 14) * Math.PI * 2, sp = 2.5 + Math.random() * 2;
        addFx({ kind: 'spark', x: cx + Math.cos(ang) * 26, y: cy + Math.sin(ang) * 36, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp, life: 14 + Math.random() * 8, max: 22, size: 2 + Math.random() * 1.5, col: i % 2 ? '#ffffff' : col, g: 0.03 });
      }
    }
    // The one place an enemy touching the maid is resolved (side or top, any virus type). Returns true if she died.
    // Grace window: contact is ignored. FIREWALL up: the enemy is destroyed with its normal kill effects and the shield breaks.
    function enemyContact(kind, arr, i) {
      if (deathState.active || player.invulnTimer > 0) return false;
      if (shieldActive > 0) {
        const e = arr[i];
        shatterEnemy(e, kind, PU_INFO.shield.col);                       // sparks, shards, +100 popup, impact sound
        dropPowerup(e.x + e.width / 2, e.y + e.height / 2);
        killEnemy(kind, e);
        arr.splice(i, 1);
        score += 100;
        breakFirewall();
        return false;
      }
      die();
      return true;
    }
    // die('pit') = fell out of the world: neither FIREWALL nor the grace window helps. Any other caller still respects both.
    function die(cause) {
      if (deathState.active) return;
      if (cause !== 'pit') {
        if (player.invulnTimer > 0) return;
        if (shieldActive > 0) { breakFirewall(); return; }
      }
      SFX.death();""")
rep("""      for (const p of patrollers) {
        if (player.x < p.x + p.width && player.x + player.width > p.x && player.y < p.y + p.height && player.y + player.height > p.y) {
          die(); break;
        }
      }""","""      for (let i = patrollers.length - 1; i >= 0; i--) {
        const p = patrollers[i];
        if (player.x < p.x + p.width && player.x + player.width > p.x && player.y < p.y + p.height && player.y + player.height > p.y) {
          if (enemyContact('ground', patrollers, i)) break;
        }
      }""")
rep("""          } else {
            die(); break;
          }""","""          } else if (enemyContact('brute', brutes, i)) break;""")
rep("""          } else { die(); break; }""","""          } else if (enemyContact('flyer', flyers, i)) break;""")
rep("""      if (player.y > canvas.height + 50) { die(); }""","""      if (player.y > canvas.height + 50) { die('pit'); }""")
rep("""      if (player.hurtTimer > 0) player.hurtTimer--;""","""      if (player.hurtTimer > 0) player.hurtTimer--;
      if (player.invulnTimer > 0) player.invulnTimer--;""")
rep("""      ocDir = 1;
      genCount = 0;""","""      ocDir = 1;
      player.invulnTimer = 0; player.hurtTimer = 0; player.animPhase = 0;
      genCount = 0;""")
