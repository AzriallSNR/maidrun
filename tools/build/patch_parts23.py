
# ============ round 23 (20261213g): one leaderboard row per player (best run only) + maid icon and name on every row ============
# A player is a name (whitespace collapsed, trimmed, case-insensitive). Only the player's best run is kept; a new run replaces it only
# when its score is strictly higher (equal or lower is ignored); ties on the board go to whoever got the score first. The same rules
# run in the local table, the shared table (Leaderboard.merge collapses whatever the server sends, so an old server that still sends
# several rows per name is shown correctly) and the server (server/leaderboard/server.js). Rows show the maid: a 32 px portrait (cropped from
# the maid's front-facing frame) plus her name; records without a maid (older runs) show a dash.
rep("    function lbSort(a, b) { return b.score - a.score || (b.bits || 0) - (a.bits || 0) || (a.ts || 0) - (b.ts || 0); }\n",
r'''    // round 23: ties go to whoever got the score first; one row per player (name trimmed, whitespace collapsed, case-insensitive)
    function lbSort(a, b) { return b.score - a.score || (a.ts || 0) - (b.ts || 0) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); }
    function lbKey(n) { return String(n == null ? '' : n).replace(/\s+/g, ' ').trim().toLowerCase(); }
    function lbCollapse(list) { const seen = new Set(), out = []; for (const r of list.slice().sort(lbSort)) { const k = lbKey(r.name); if (!seen.has(k)) { seen.add(k); out.push(r); } } return out; }
''')
rep("      merge(list) { const seen = new Set(), out = []; for (const r of list.map(lbNormalise).sort(lbSort)) { if (!seen.has(r.id)) { seen.add(r.id); out.push(r); } } return out; },",
    "      merge(list) { const seen = new Set(), out = []; for (const r of list.map(lbNormalise).sort(lbSort)) { if (!seen.has(r.id)) { seen.add(r.id); out.push(r); } } return lbCollapse(out); },   // round 23: one row per player")
rep("      _enqueue(rec) { lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).filter(r => r.id !== rec.id).concat([rec])); lbUpdateChip(); },",
    "      _enqueue(rec) { const k = lbKey(rec.name); lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).filter(r => r.id !== rec.id && !(lbKey(r.name) === k && r.score <= rec.score)).concat([rec])); lbUpdateChip(); },   // round 23: only a player's best run waits in the queue")
repblock("      submit(rec) {\n        let local = lbRead(LB_KEY).map(lbNormalise);", "      async flush() {", r'''      // round 23: one row per player. The run only counts when it is strictly better than the best this player has anywhere we can see
      // (this device's table and the shared list). this.lastOutcome tells the game-over card what happened.
      submit(rec) {
        const key = lbKey(rec.name), board = this.all(), local = lbCollapse(lbRead(LB_KEY).map(lbNormalise));
        const known = board.filter(r => lbKey(r.name) === key).concat(local.filter(r => lbKey(r.name) === key)).sort(lbSort)[0] || null;
        const top = board[0] || null;
        const better = !known || rec.score > known.score;
        const oc = { kind: !known ? 'first' : better ? 'best' : 'ignored', name: rec.name, score: rec.score, prevBest: known ? known.score : null,
                     prevTop: top && lbKey(top.name) !== key ? top.name : null, prevTopScore: top && lbKey(top.name) !== key ? top.score : null, id: better ? rec.id : known.id };
        this.lastOutcome = oc;
        if (!better) return known;                                  // a lower or equal run changes nothing
        const rest = local.filter(r => lbKey(r.name) !== key && r.id !== rec.id);
        rest.push(rec);
        lbWrite(LB_KEY, lbCollapse(rest).slice(0, LB_KEEP));
        if (this.remote) { this._enqueue(rec); this.flush(); }
        return rec;
      },
''')
repblock("      rename(id, name) {", "    };\n    window.addEventListener('online'", r'''      lastOutcome: null,
      rename(id, name) {
        name = String(name).slice(0, 12); let rec = null;
        lbWrite(LB_KEY, lbRead(LB_KEY).map(lbNormalise).map(r => r.id === id ? (rec = Object.assign({}, r, { name })) : r));
        if (rec && this.remote) { this._enqueue(rec); this.flush(); }       // the server renames the row (same id, same score)
      },
      // round 23: renaming yourself renames YOUR row (the player's best run) on this device and on the server. If the new name already has
      // a row, the two merge and the better score stays.
      renamePlayer(oldName, name) {
        name = String(name).slice(0, 12); const ko = lbKey(oldName);
        const mine = this.all().filter(r => lbKey(r.name) === ko).sort(lbSort)[0] || null;
        const re = (r) => lbKey(r.name) === ko ? Object.assign({}, r, { name }) : r;
        lbWrite(LB_KEY, lbCollapse(lbRead(LB_KEY).map(lbNormalise).map(re)).slice(0, LB_KEEP));
        lbWrite(LB_REMOTE_KEY, this.merge(lbRead(LB_REMOTE_KEY).map(re)).slice(0, LB_KEEP));
        lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).map(re));
        if (mine && this.remote) { this._enqueue(Object.assign({}, mine, { name })); this.flush(); }
        return !!mine;
      },
''')
rep("    function loadHighScores() { return Leaderboard.top(LB_SHOW); }\n",
r'''    // round 23: collapse this device's old table (several rows per name) to the best row per player on load. The untouched old list is kept once
    // under 'maidrunScoresBefore23'; rows without a maid stay readable (shown with a dash).
    try {
      const raw = lbRead(LB_KEY);
      if (raw.length) { const c = lbCollapse(raw.map(lbNormalise)); if (c.length < raw.length) { if (!localStorage.getItem('maidrunScoresBefore23')) localStorage.setItem('maidrunScoresBefore23', JSON.stringify(raw)); lbWrite(LB_KEY, c.slice(0, LB_KEEP)); } }
    } catch (e) {}
    function loadHighScores() { return Leaderboard.top(LB_SHOW); }
''')
# ---- game-over bookkeeping + rename
rep("      if (pts > 0) lastRun.id = Leaderboard.submit(Leaderboard.makeRecord(name, lastRun)).id;",
    "      if (pts > 0) { lastRun.id = Leaderboard.submit(Leaderboard.makeRecord(name, lastRun)).id; lastRun.outcome = Leaderboard.lastOutcome; }      // round 23")
rep("      lastRun.id = Leaderboard.submit(Leaderboard.makeRecord(name, Object.assign({}, lastRun, { score: pts }))).id;",
    "      lastRun.id = Leaderboard.submit(Leaderboard.makeRecord(name, Object.assign({}, lastRun, { score: pts }))).id; lastRun.outcome = Leaderboard.lastOutcome;      // round 23")
rep("        const n = setPlayerName(input.value);\n        if (n && lastRun && lastRun.id) Leaderboard.rename(lastRun.id, n);",
    "        const old = getPlayerName(), n = setPlayerName(input.value);\n        if (n && old && old !== n) Leaderboard.renamePlayer(old, n);                        // round 23: renames your row (your best run)\n        else if (n && !old && lastRun && lastRun.id) Leaderboard.rename(lastRun.id, n);")
rep("      const f = Math.min(1, (ov.clientHeight - 10) / (h * ui));",
    "      const w = box.offsetWidth || 560, f = Math.min(1, (ov.clientHeight - 10) / (h * ui), (ov.clientWidth - 8) / (w * ui));      // round 23: fit the width too (phones)")
rep("      <div style=\"position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:480px;\">\n        <div id=\"scoreEntrySection\">",
    "      <div style=\"position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:560px;\">\n        <div id=\"scoreEntrySection\">")
rep("<div id=\"leaderboardList\" style=\"text-align:left; margin:0 auto; width:460px;\">", "<div id=\"leaderboardList\" style=\"text-align:left; margin:0 auto; width:100%;\">")
# ---- the table + the game-over card
repblock("    function lbRow(rank, r, hi, head) {", "    function showHighScoreEntry(pts) {", r'''    // ---- round 23: the table (rank, maid icon + player, maid name, score, bits, reached) and the game-over callout ----
    const LB_COLS = { wide: '34px minmax(0,1fr) 88px 76px 48px 56px', narrow: '28px minmax(0,1fr) 78px 74px 46px' };
    function maidLabel(id) {
      if (!id) return { text: '\u2014', col: '#667788' };                          // older record without a maid
      const m = MAIDS.find(x => x.id === id);
      return m ? { text: m.name, col: m.theme } : { text: '?', col: '#667788' };
    }
    // The portrait is cropped from the maid's front-facing frame (64x64 of the 128x256 sprite: head and hair) and drawn on a canvas, so it
    // works from file:// too (no toDataURL). Shown at 32 px, a 2:1 pixel-art downscale of the 64 px crop.
    function maidIconEl(id, px) {
      const m = MAIDS.find(x => x.id === id), cv = document.createElement('canvas'), col = m ? m.theme : '#445566';
      cv.width = 64; cv.height = 64; cv.className = 'lbIcon'; cv.dataset.maid = m ? m.id : '';
      cv.style.cssText = 'width:' + px + 'px; height:' + px + 'px; flex:none; display:block; background:#0d1117; border:1px solid ' + col + '; box-sizing:border-box;';
      const g = cv.getContext('2d'), img = m ? IMG['maid_' + m.id] : null;
      g.fillStyle = '#0d1117'; g.fillRect(0, 0, 64, 64);
      if (img && img.complete && img.naturalWidth) { try { g.imageSmoothingEnabled = false; g.drawImage(img, 8 * 128 + 32, 102, 64, 64, 0, 0, 64, 64); cv.dataset.ok = '1'; } catch (e) {} }
      if (!cv.dataset.ok) { g.fillStyle = col; g.globalAlpha = 0.35; g.fillRect(0, 0, 64, 64); g.globalAlpha = 1; g.fillStyle = col; g.font = 'bold 36px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(m ? m.name[0] : (id ? '?' : '\u2014'), 32, 34); }
      return cv;
    }
    function lbNarrow() {
      const c = document.getElementById('gameContainer'), box = document.getElementById('scoreOverlay').firstElementChild;
      const ui = parseFloat(getComputedStyle(box).getPropertyValue('--ui-scale')) || 1;
      return !!c && c.clientWidth > 0 && c.clientWidth < 560 * ui;                 // too narrow for the full table: drop the REACHED column
    }
    function lbRow(rank, r, hi, head, narrow) {
      const row = document.createElement('div');
      row.className = 'lbRow' + (hi ? ' lbMine' : '') + (head ? ' lbHead' : '');
      row.style.cssText = 'display:grid; align-items:center; grid-template-columns:' + (narrow ? LB_COLS.narrow : LB_COLS.wide) + '; gap:4px; padding:' + (head ? '2px 8px' : '1px 8px') + '; font-size:' + (head ? 11 : 14) + 'px; border-bottom:1px solid #222;' +
        (head ? 'color:#667788; letter-spacing:1px;' : '') + (hi ? 'background:rgba(0,212,255,0.16); box-shadow:inset 3px 0 0 #00d4ff;' : '');
      const dash = '\u2014', ml = head ? null : maidLabel(r.maid);
      const span = (html, css) => { const e = document.createElement('span'); e.style.cssText = 'overflow:hidden; white-space:nowrap; text-overflow:ellipsis; min-width:0; ' + (css || ''); e.innerHTML = html; return e; };
      if (head) {
        ['#', 'PLAYER', 'MAID', 'SCORE', 'BITS', 'REACHED'].forEach((c, i) => { if (narrow && i === 5) return; row.appendChild(span(c, i > 2 ? 'text-align:right;' : '')); });
        return row;
      }
      row.appendChild(span(String(rank), ''));
      const who = document.createElement('span'); who.className = 'lbWho'; who.style.cssText = 'display:flex; align-items:center; gap:6px; min-width:0; overflow:hidden; white-space:nowrap;';
      who.appendChild(maidIconEl(r.maid, 32));
      const nm = document.createElement('span'); nm.className = 'lbName'; nm.style.cssText = 'overflow:hidden; text-overflow:ellipsis; min-width:0;';
      nm.innerHTML = escapeHtml(r.name) + (r.retries > 0 ? ' <span class="lbRetry" title="used Retry folder" style="color:#ffb347;">\u21BA</span>' : '');
      who.appendChild(nm); row.appendChild(who);
      const mn = span(escapeHtml(ml.text), 'color:' + ml.col + '; font-size:12px;'); mn.className = 'lbMaid'; row.appendChild(mn);
      row.appendChild(span(String(r.score), 'text-align:right; color:#00d4ff;'));
      row.appendChild(span(r.bits == null ? dash : String(r.bits), 'text-align:right; color:#ffc23a;'));
      if (!narrow) row.appendChild(span(reachText(r), 'text-align:right; color:#7df9ff;'));
      return row;
    }
    function renderLeaderboardTable(hiId) {
      lbUpdateChip();
      const list = document.getElementById('leaderboardList'), narrow = lbNarrow();
      const box = document.getElementById('scoreOverlay').firstElementChild; if (box) box.style.width = narrow ? '470px' : '560px';
      list.innerHTML = '';
      const all = Leaderboard.all(), top = all.slice(0, LB_SHOW);
      if (!top.length) { list.innerHTML = '<div style="color:#8899aa; padding:24px; font-size:16px; text-align:center;">No scores recorded yet. Go clean some bugs!</div>'; return; }
      list.appendChild(lbRow('', null, false, true, narrow));
      top.forEach((r, i) => list.appendChild(lbRow(i === 0 ? '\uD83E\uDD47' : i === 1 ? '\uD83E\uDD48' : i === 2 ? '\uD83E\uDD49' : (i + 1) + '.', r, r.id === hiId, false, narrow)));
      const k = hiId ? all.findIndex(r => r.id === hiId) : -1;
      if (k >= LB_SHOW) list.appendChild(lbRow((k + 1) + '.', all[k], true, false, narrow));      // her row, when it is not in the top 10
    }
    // What happened to this run on the board (round 23): { text, col } for the callout under the score boxes
    function lbCallout(run, rank, total) {
      const oc = run.outcome; if (!oc) return null;
      const nth = rank >= 0 ? ' \u00B7 rank #' + (rank + 1) + ' of ' + total : '';
      if (oc.kind === 'ignored') return { key: 'ignored', col: '#8899aa', text: 'LOWER SCORE IGNORED \u00B7 your best stays ' + oc.prevBest + (rank >= 0 ? ' (#' + (rank + 1) + ')' : '') };
      if (rank === 0) return { key: oc.prevTop ? 'first' : 'best1', col: '#ffd166', text: oc.prevTop ? '#1! YOU TAKE FIRST PLACE from ' + oc.prevTop : '#1! NEW BEST' + (oc.prevBest != null ? ' \u00B7 was ' + oc.prevBest : '') };
      if (oc.kind === 'first') return { key: 'onboard', col: '#2ee59d', text: 'NEW BEST! You are on the board' + nth };
      return { key: 'best', col: '#2ee59d', text: 'NEW BEST! ' + oc.score + ' (was ' + oc.prevBest + ')' + nth };
    }
    // The game-over card: this run's score / bits / distance on top, the leaderboard below with the player's row highlighted
    function renderGameOverCard() {
      const run = lastRun || { score: 0, bits: bitsTotal, dist: runDist(), id: null };
      const all = Leaderboard.all(), mk = run.outcome ? lbKey(run.outcome.name) : (getPlayerName() ? lbKey(getPlayerName()) : '');
      let rank = run.id ? all.findIndex(r => r.id === run.id) : -1;
      if (rank < 0 && run.outcome && mk) rank = all.findIndex(r => lbKey(r.name) === mk);
      const co = lbCallout(run, rank, all.length);
      document.getElementById('runStats').innerHTML = '<div style="display:flex; gap:10px; justify-content:center; margin:0 0 10px;">' +
        statBox('SCORE', String(run.score), '#00d4ff') + statBox('BITS', String(run.bits), '#ffc23a') + (run.mode === 'folders' ? statBox('FOLDER', reachText(run), '#7df9ff') : statBox('DISTANCE', run.dist + 'm', '#7df9ff')) + '</div>' +
        (co ? '<div id="lbCallout" data-kind="' + co.key + '" style="margin:0 auto 10px; padding:4px 10px; max-width:520px; font-size:' + (co.key === 'ignored' ? 12 : 14) + 'px; font-weight:bold; letter-spacing:1px; color:' + co.col + '; border:2px solid ' + co.col + '; background:#0d1117;">' + escapeHtml(co.text) + '</div>' : '');
      const gained = run.outcome && run.outcome.kind !== 'ignored';
      document.getElementById('lbHeading').textContent = run.victory ? '\u2605 SYSTEM CLEAN \u2605' : (rank === 0 && gained) ? '\u2605 NEW HIGH SCORE \u2605' : gained ? '\u2605 NEW BEST! \u2605' : 'SYSTEM CRASH';
      renderLeaderboardTable(run.id);
      document.getElementById('lbPlayerName').textContent = getPlayerName() || '(not set)';
    }

''')
