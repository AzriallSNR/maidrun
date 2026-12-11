
rep("""            patrollers.splice(pi, 1);
            score += 100;
            homingRings.splice(i, 1);
            SFX.menuBlip();
            break;
          }
        }""","""            killEnemy('ground', p);
            patrollers.splice(pi, 1);
            score += 100;
            homingRings.splice(i, 1);
            SFX.hit();
            h.dead = true;
            break;
          }
        }
        // Homing rings also take out brutes and flyers (design call: the 5-ring cost earns it)
        if (!h.dead) {
          const pools = [['brute', brutes], ['flyer', flyers]];
          for (const [kind, arr] of pools) {
            let hitOne = false;
            for (let k = arr.length - 1; k >= 0; k--) {
              const e = arr[k];
              if (h.x > e.x && h.x < e.x + e.width && h.y > e.y && h.y < e.y + e.height) {
                explosions.push({ x: e.x + e.width / 2, y: e.y + e.height / 2, timer: 18 });
                dropPowerup(e.x + e.width / 2, e.y + e.height / 2);
                killEnemy(kind, e);
                arr.splice(k, 1);
                score += 100;
                homingRings.splice(i, 1);
                SFX.hit();
                hitOne = true; h.dead = true;
                break;
              }
            }
            if (hitOne) break;
          }
        }
        if (h.dead) continue;""")
rep("""      for (const b of brutes) { b.x += b.speed * b.dir; if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }

      // --- Attack ---""","""      for (const b of brutes) { b.x += b.speed * b.dir; if (b.x <= b.minX || b.x + b.width >= b.maxX) b.dir *= -1; }
      moveFlyers();

      // --- Corpse (dead-frame) timers ---
      for (let i = corpses.length - 1; i >= 0; i--) { if (--corpses[i].timer <= 0) corpses.splice(i, 1); }
      if (player.hurtTimer > 0) player.hurtTimer--;

      // --- Attack ---""")
rep("""            dropPowerup(p.x + p.width / 2, p.y + p.height / 2);
            patrollers.splice(i, 1);
            score += 100;
            SFX.menuBlip();
          }
        }
      }""","""            dropPowerup(p.x + p.width / 2, p.y + p.height / 2);
            killEnemy('ground', p);
            patrollers.splice(i, 1);
            score += 100;
            SFX.hit();
          }
        }
        // Punch also swats flyers
        for (let i = flyers.length - 1; i >= 0; i--) {
          const f = flyers[i];
          if (punchX < f.x + f.width && punchX + ATTACK_RANGE > f.x && punchY < f.y + f.height && punchY + ATTACK_HEIGHT > f.y) {
            explosions.push({ x: f.x + f.width / 2, y: f.y + f.height / 2, timer: 18 });
            dropPowerup(f.x + f.width / 2, f.y + f.height / 2);
            killEnemy('flyer', f);
            flyers.splice(i, 1);
            score += 100;
            SFX.hit();
          }
        }
      }""")
rep("""            explosions.push({ x: b.x + b.width / 2, y: b.y + b.height / 2, timer: 22 });
            dropPowerup(b.x + b.width / 2, b.y + b.height / 2);
            brutes.splice(i, 1);""","""            explosions.push({ x: b.x + b.width / 2, y: b.y + b.height / 2, timer: 22 });
            dropPowerup(b.x + b.width / 2, b.y + b.height / 2);
            killEnemy('brute', b);
            brutes.splice(i, 1);""")
rep("""      // --- Fell off world ---""","""      // --- Flyer collision: stomp from above or get hurt ---
      for (let i = flyers.length - 1; i >= 0; i--) {
        const f = flyers[i];
        if (player.x < f.x + f.width && player.x + player.width > f.x && player.y < f.y + f.height && player.y + player.height > f.y) {
          if (player.velY > 0 && (player.y + player.height - f.y) < 16) {
            player.velY = -8;
            explosions.push({ x: f.x + f.width / 2, y: f.y + f.height / 2, timer: 18 });
            dropPowerup(f.x + f.width / 2, f.y + f.height / 2);
            killEnemy('flyer', f);
            flyers.splice(i, 1);
            score += 100;
            SFX.stomp();
          } else { die(); break; }
        }
      }

      // --- Fell off world ---""")
rep("""        for (let i = world.rings.length - 1; i >= 0; i--) {
          const r = world.rings[i];""","""        for (let i = rings.length - 1; i >= 0; i--) {
          const r = rings[i];
          if (r.collected) continue;""")
rep("            r.vy = Math.min(r.vy + 0.5, 8);\n","")
rep("""    // --- Add powerup updates into the update() function ---""","""    // ============================================================
    // ENEMY HELPERS
    // ============================================================
    function moveFlyers() {
      const t = Date.now() / 1000;
      for (const f of flyers) {
        f.x += f.speed * f.dir;
        if (f.x <= f.minX || f.x + f.width >= f.maxX) f.dir *= -1;
        f.y = f.baseY + Math.sin(t * 2.2 + f.phase) * 14;
      }
    }
    // Leave a short dead-frame animation where an enemy was destroyed
    function killEnemy(kind, e) {
      corpses.push({ kind, x: e.x, y: e.y, width: e.width, height: e.height, dir: e.dir || 1, timer: 36 });
    }
    // Restart the current run (R key / Restart button)
    function restartRun() {
      document.getElementById('scoreOverlay').style.display = 'none';
      gamePaused = false;
      deathState.active = false; deathState.pieces = [];
      pendingScore = 0; score = 0;
      fadeState.active = true; fadeState.phase = 'out'; fadeState.alpha = 0;
    }
    function escapeHtml(str) {
      return String(str).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }

    // --- Add powerup updates into the update() function ---""")
