
# ============ round 7: game-over choices (Restart / Change Maid) + remove camera speed stretch ============
# --- stretch: the "speed stretch" scaled the whole world horizontally by up to 3% as speed rose ---
rep("""      camera.stretch = 1 + (absSpeed / RUN_SPEED) * MAX_CAMERA_STRETCH;""",
"""      camera.stretch = 1;   // round 7: no speed stretch (it made the field look stretched while running)""")

# --- markup: two choices under the leaderboard ---
rep("""          <button id="restartBtn" style="background:#ff3366; color:#fff; border:none; padding:10px 40px; margin-top:15px; font-size:18px; cursor:pointer; font-family:monospace;">Restart</button>""",
"""          <button id="restartBtn" style="background:#ff3366; color:#fff; border:none; padding:10px 40px; margin-top:15px; font-size:18px; cursor:pointer; font-family:monospace;">Restart</button>
          <div id="gameOverChoices" style="display:none; margin-top:14px;">
            <div style="display:flex; gap:14px; justify-content:center; flex-wrap:wrap;">
              <button id="goRestartBtn" class="goChoice" data-i="0" style="background:#0d1117; color:#00d4ff; border:3px solid #00d4ff; border-radius:6px; padding:10px 22px; font-size:18px; cursor:pointer; font-family:monospace; min-width:170px;">&#8635; Restart<br><span style="font-size:12px; color:#8899aa;">R &middot; same maid</span></button>
              <button id="goChangeMaidBtn" class="goChoice" data-i="1" style="background:#0d1117; color:#ff66cc; border:3px solid #ff66cc; border-radius:6px; padding:10px 22px; font-size:18px; cursor:pointer; font-family:monospace; min-width:170px;">&#9787; Change Maid<br><span style="font-size:12px; color:#8899aa;">M &middot; maid picker</span></button>
            </div>
            <div style="color:#667; font-size:12px; margin-top:8px;">&larr; &rarr; choose &middot; ENTER confirm &middot; R restart &middot; M change maid</div>
          </div>""")

# --- death with no score: show the choices instead of silently respawning ---
rep("""          fadeState.active = true;
          fadeState.phase = 'out';
          fadeState.alpha = 0;
        }
        return;
      }""","""          showGameOverChoices(0);
        }
        return;
      }""")

rep("""    function restartGame() {""","""    // ---- Game over: Restart (same maid) or Change Maid (back to the picker) ----
    let goChoiceIndex = 0, gameOverChoicesOpen = false;
    function setGoChoice(i) {
      goChoiceIndex = (i + 2) % 2;
      const btns = document.querySelectorAll('#gameOverChoices .goChoice');
      btns.forEach((b, k) => {
        const on = k === goChoiceIndex;
        b.style.boxShadow = on ? '0 0 0 3px #fff8, 0 0 18px ' + (k ? '#ff66cc' : '#00d4ff') : 'none';
        b.style.background = on ? (k ? '#3a1430' : '#0b2a36') : '#0d1117';
        b.style.transform = on ? 'scale(1.05)' : 'none';
      });
    }
    function showGameOverChoices(pts) {
      document.getElementById('finalScore').textContent = pts;
      document.getElementById('scoreEntrySection').style.display = 'none';
      const list = document.getElementById('leaderboardList');
      list.innerHTML = '';
      const head = document.createElement('div');
      head.style.cssText = 'text-align:center; color:#00d4ff; font-size:18px; padding:4px 0 8px;';
      head.textContent = 'SCORE: ' + pts;
      list.appendChild(head);
      for (const e of loadHighScores().slice(0, 5)) {
        const row = document.createElement('div');
        row.style.cssText = 'display:flex; justify-content:space-between; padding:4px 10px; border-bottom:1px solid #222; font-size:15px;';
        row.innerHTML = '<span>' + escapeHtml(e.name) + '</span><span style="color:#00d4ff;">' + escapeHtml(e.score) + '</span>';
        list.appendChild(row);
      }
      document.getElementById('leaderboardSection').style.display = 'block';
      document.getElementById('scoreOverlay').style.display = 'block';
      openGameOverChoices();
    }
    function openGameOverChoices() {
      gameOverChoicesOpen = true;
      document.getElementById('restartBtn').style.display = 'none';
      document.getElementById('gameOverChoices').style.display = 'block';
      setGoChoice(0);
      gamePaused = true;
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    }
    function closeGameOverChoices() {
      gameOverChoicesOpen = false;
      document.getElementById('gameOverChoices').style.display = 'none';
      document.getElementById('restartBtn').style.display = '';
    }
    function gameOverRestart() {
      if (!gameOverChoicesOpen) return;
      closeGameOverChoices();
      SFX.menuBlip();
      restartRun();                       // same maid
    }
    function gameOverChangeMaid() {
      if (!gameOverChoicesOpen) return;
      closeGameOverChoices();
      SFX.menuBlip();
      document.getElementById('scoreOverlay').style.display = 'none';
      gamePaused = false;
      deathState.active = false; deathState.pieces = [];
      pendingScore = 0; score = 0;
      fadeState.active = false; fadeState.alpha = 0;
      keys.left = keys.right = keys.jump = keys.attack = false;
      gameState = 'select';               // picker waits for an explicit choice (no auto-start)
    }
    function gameOverConfirm() { if (goChoiceIndex === 0) gameOverRestart(); else gameOverChangeMaid(); }
    document.addEventListener('keydown', function gameOverKeys(e) {
      if (!gameOverChoicesOpen || isTyping(e)) return;
      const k = e.key;
      if (k === 'ArrowLeft' || k === 'ArrowUp') { setGoChoice(goChoiceIndex - 1); SFX.menuBlip(); }
      else if (k === 'ArrowRight' || k === 'ArrowDown') { setGoChoice(goChoiceIndex + 1); SFX.menuBlip(); }
      else if (k === 'Enter' || k === ' ' || k === 'Spacebar') gameOverConfirm();
      else if (k === 'r' || k === 'R') gameOverRestart();
      else if (k === 'm' || k === 'M') gameOverChangeMaid();
      else return;
      e.preventDefault(); e.stopPropagation();
    }, true);

    function restartGame() {""")

# after submitting a name, offer the two choices
rep("""      document.getElementById('leaderboardSection').style.display = 'block';
      document.getElementById('restartBtn').textContent = 'Restart';
    }""","""      document.getElementById('leaderboardSection').style.display = 'block';
      document.getElementById('restartBtn').textContent = 'Restart';
      openGameOverChoices();
    }""")

# title HIGH SCORES view keeps its single Back button
rep("""      document.getElementById('restartBtn').textContent = 'Back';
      document.getElementById('scoreOverlay').style.display = 'block';""","""      closeGameOverChoices();
      document.getElementById('restartBtn').textContent = 'Back';
      document.getElementById('scoreOverlay').style.display = 'block';""")
rep("""    function restartRun() {
      document.getElementById('scoreOverlay').style.display = 'none';""","""    function restartRun() {
      closeGameOverChoices();
      document.getElementById('scoreOverlay').style.display = 'none';""")
rep("""      document.getElementById('restartBtn').addEventListener('click', restartGame);""","""      document.getElementById('restartBtn').addEventListener('click', restartGame);
      document.getElementById('goRestartBtn').addEventListener('click', gameOverRestart);
      document.getElementById('goChangeMaidBtn').addEventListener('click', gameOverChangeMaid);
      for (const b of document.querySelectorAll('#gameOverChoices .goChoice')) {
        const pick = () => setGoChoice(parseInt(b.dataset.i, 10));
        b.addEventListener('mouseenter', pick);
        b.addEventListener('touchstart', pick, { passive: true });
      }""")
# overlay must sit above the touch buttons
rep("""z-index:10; font-family:monospace;\">""","""z-index:10; font-family:monospace;\">""")
