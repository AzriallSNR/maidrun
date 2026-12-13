# ============ round 20 (20261213d): shared home-LAN leaderboard (client side; server is in server/leaderboard) ============
#
# Leaderboard.remote is now a real remote: GET/POST {server}/api/scores. The server URL is a setting on the title screen (key S or the
# SCORES chip, top left), kept in localStorage 'maidrunServer'. Empty = LOCAL (scores stay on this device, nothing is ever sent).
# Every request has a short timeout and runs in the background; runs wait in the offline queue until the server answers.

# ---- settings overlay (HTML) + status row in the leaderboard card ----
rep('    <div id="folderOverlay" style="display:none;', r"""    <div id="serverOverlay" style="display:none; position:absolute; top:0; left:0; width:100%; height:100%; background:rgba(13,17,23,0.92); color:#f5f6fa; text-align:center; z-index:13; font-family:monospace;">
      <div style="position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:470px;">
        <h2 style="color:#00d4ff; font-size:24px; margin-bottom:10px;">SCORE SERVER</h2>
        <p style="color:#8899aa; font-size:13px; margin-bottom:12px; line-height:1.5;">Share one leaderboard with everyone on your home network.<br>Leave it empty to keep scores on this device only.</p>
        <input id="serverInput" type="text" maxlength="100" spellcheck="false" autocomplete="off" placeholder="http://192.168.50.11:8787" style="background:#161b22; border:2px solid #00d4ff; color:#f5f6fa; padding:8px 12px; font-size:16px; width:340px; text-align:center; outline:none; font-family:monospace;">
        <div id="serverMsg" style="min-height:36px; margin-top:8px; font-size:13px; color:#8899aa; line-height:1.4;"></div>
        <div style="margin-top:6px;">
          <button id="serverSave" style="background:#00d4ff; color:#0d1117; border:none; padding:8px 20px; font-size:16px; cursor:pointer; font-family:monospace;">Save</button>
          <button id="serverTest" style="background:#0d1117; color:#00d4ff; border:2px solid #00d4ff; padding:6px 16px; margin-left:8px; font-size:16px; cursor:pointer; font-family:monospace;">Test</button>
          <button id="serverCancel" style="background:#0d1117; color:#9fb4c8; border:2px solid #556678; padding:6px 16px; margin-left:8px; font-size:16px; cursor:pointer; font-family:monospace;">Cancel</button>
        </div>
        <div style="margin-top:12px; font-size:12px;">
          <button id="serverHome" style="background:none; border:1px solid #556678; color:#9fb4c8; font-family:monospace; font-size:12px; padding:2px 8px; cursor:pointer;">use the home server</button>
          <button id="serverLocal" style="background:none; border:1px solid #556678; color:#9fb4c8; font-family:monospace; font-size:12px; padding:2px 8px; margin-left:6px; cursor:pointer;">local only (clear)</button>
        </div>
        <div style="color:#667; font-size:12px; margin-top:8px;">ENTER save &middot; ESC cancel</div>
      </div>
    </div>
    <div id="folderOverlay" style="display:none;""")
rep('          <div id="lbPlayerRow" style="margin-top:8px; font-size:12px; color:#8899aa;">', r"""          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; column-gap:12px; row-gap:6px; margin-top:8px;">
            <div id="lbStatusRow" style="font-size:12px; color:#8899aa;">SCORES: <b id="lbStatusChip" data-state="local" style="color:#8899aa;">LOCAL</b> <button id="lbServerBtn" style="background:none; border:1px solid #556678; color:#9fb4c8; font-family:monospace; font-size:12px; padding:2px 8px; margin-left:4px; cursor:pointer;">server [S]</button></div>
            <div id="lbPlayerRow" style="font-size:12px; color:#8899aa;">""")
rep('change name [N]</button></div>', 'change name [N]</button></div>\n          </div>')

# ---- typing guard: nothing typed into the server box may reach the game ----
rep("    function isTyping(e) {\n", "    function isTyping(e) {\n      if (serverOpen) return true;                 // round 20: the server settings box is open\n")

# ---- the Leaderboard object: real remote, status, offline queue ----
repblock("    const Leaderboard = {", "    function loadHighScores() {", r"""    // ---- round 20: remote = the home-LAN server (server/leaderboard) ----
    const LB_URL_KEY = 'maidrunServer', LB_HOME_URL = 'http://192.168.50.11:8787';
    const LB_FETCH_MS = 2500, LB_POST_MS = 3000, LB_TICK_MS = 20000;      // short timeouts: the game never waits for the network
    function lbCleanUrl(raw) {
      raw = String(raw == null ? '' : raw).trim();
      if (!raw) return { url: '' };
      if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(raw)) raw = 'http://' + raw;
      let u; try { u = new URL(raw); } catch (e) { return { error: 'That is not a web address. Example: ' + LB_HOME_URL }; }
      if (u.protocol !== 'http:' && u.protocol !== 'https:') return { error: 'Use an http:// address. Example: ' + LB_HOME_URL };
      if (!u.hostname || !(/^[a-z0-9._-]+$/i.test(u.hostname) || u.hostname[0] === '[')) return { error: 'The address needs a host name or IP, like 192.168.50.11:8787' };
      return { url: u.origin };
    }
    async function lbReq(url, opts, ms) {
      const ac = typeof AbortController === 'function' ? new AbortController() : null;
      const timer = setTimeout(() => { if (ac) ac.abort(); }, ms);
      try {
        const res = await Promise.race([fetch(url, Object.assign({ mode: 'cors', cache: 'no-store', credentials: 'omit', signal: ac ? ac.signal : undefined }, opts || {})),
                                        new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), ms + 200))]);
        let json = null; try { json = await res.json(); } catch (e) {}
        return { status: res.status, json };
      } finally { clearTimeout(timer); }
    }
    function makeLbRemote(base) {
      return {
        base,
        async fetch() {
          const r = await lbReq(base + '/api/scores?limit=' + LB_KEEP, null, LB_FETCH_MS);
          if (r.status !== 200 || !r.json || !Array.isArray(r.json.scores)) throw new Error('bad reply ' + r.status);
          return r.json.scores;
        },
        async submit(rec) {                    // 'ok' | 'rejected' (the server says the record itself is invalid: do not retry); throws = try again later
          const r = await lbReq(base + '/api/scores', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(rec) }, LB_POST_MS);
          if (r.status === 200 || r.status === 201) return 'ok';
          if (r.status === 400 || r.status === 413 || r.status === 415) return 'rejected';
          throw new Error('http ' + r.status);
        },
        async ping() {
          const r = await lbReq(base + '/api/health', null, LB_FETCH_MS);
          if (r.status !== 200 || !r.json || r.json.ok !== true || r.json.name !== 'maidrun-leaderboard') throw new Error('not a MAIDRUN leaderboard (' + r.status + ')');
          return r.json;
        },
      };
    }
    const Leaderboard = {
      remote: null,
      net: 'local',                 // local | checking | online | offline
      rejected: 0,
      _busy: false, _refreshing: false,
      merge(list) { const seen = new Set(), out = []; for (const r of list.map(lbNormalise).sort(lbSort)) { if (!seen.has(r.id)) { seen.add(r.id); out.push(r); } } return out; },
      // Shared list while the server is reachable (+ runs still waiting to be sent); otherwise this device's runs + the last shared list we saw.
      all() {
        const cache = lbRead(LB_REMOTE_KEY);
        if (this.remote && this.net === 'online') return this.merge(lbRead(LB_QUEUE_KEY).concat(cache));
        return this.merge(lbRead(LB_QUEUE_KEY).concat(lbRead(LB_KEY), cache));
      },
      top(n) { return this.all().slice(0, n || LB_SHOW); },
      pending() { return lbRead(LB_QUEUE_KEY).length; },
      serverUrl() { return this.remote && this.remote.base ? this.remote.base : ''; },
      status() {
        if (!this.remote) return { key: 'local', text: 'LOCAL', col: '#8899aa' };
        if (this.net === 'online') return { key: 'online', text: 'ONLINE', col: '#2ee59d' };
        if (this.net === 'checking') return { key: 'checking', text: 'CONNECTING\u2026', col: '#ffd166' };
        return { key: 'offline', text: 'OFFLINE (queued ' + this.pending() + ')', col: '#ffb347' };
      },
      _setNet(n) { const was = this.net; this.net = n; if (was !== n) lbStatusChanged(); },
      setServer(url) {
        url = url || '';
        if (url === this.serverUrl()) return;
        try { if (url) localStorage.setItem(LB_URL_KEY, url); else localStorage.removeItem(LB_URL_KEY); } catch (e) {}
        this.remote = url ? makeLbRemote(url) : null;
        lbWrite(LB_REMOTE_KEY, []);
        this.net = url ? 'checking' : 'local'; lbStatusChanged();
        if (url) this.refresh();
      },
      makeRecord(name, run) {
        return { v: 2, id: (run.run && runRecIds[run.run]) || (runRecIds[run.run || '-'] = Date.now().toString(36) + Math.random().toString(36).slice(2, 8)), name: String(name || 'Maid').slice(0, 12),
                 score: run.score | 0, bits: run.bits | 0, dist: run.dist | 0, level: run.level == null ? 1 : run.level | 0, mode: run.mode || 'endless', retries: run.retries | 0, run: run.run || '',
                 maid: (typeof curMaid === 'function' && curMaid()) ? curMaid().id : '', build: BUILD_VER, ts: Date.now() };
      },
      _enqueue(rec) { lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).filter(r => r.id !== rec.id).concat([rec])); lbUpdateChip(); },
      submit(rec) {
        let local = lbRead(LB_KEY).map(lbNormalise);
        const same = local.find(r => r.id === rec.id);      // round 19: one row per run (Retry folder re-submits under the same id)
        if (same && same.score >= rec.score) return same;
        local = local.filter(r => r.id !== rec.id);
        local.push(rec); local.sort(lbSort);
        lbWrite(LB_KEY, local.slice(0, LB_KEEP));
        if (this.remote) { this._enqueue(rec); this.flush(); }
        return rec;
      },
      async flush() {
        if (!this.remote || this._busy) return 0;
        const remote = this.remote;
        this._busy = true; let sent = 0;
        try {
          for (;;) {
            const q = lbRead(LB_QUEUE_KEY); if (!q.length) break;
            const head = q[0]; let out;
            try { out = await remote.submit(head); } catch (e) { if (remote === this.remote) this._setNet('offline'); return sent; }
            if (remote !== this.remote) return sent;                                           // the server was changed meanwhile
            const sig = JSON.stringify(head);                                                  // drop only the version we sent (a rename may have replaced it)
            lbWrite(LB_QUEUE_KEY, lbRead(LB_QUEUE_KEY).filter(r => JSON.stringify(r) !== sig));
            lbUpdateChip();
            if (out === 'rejected') this.rejected++;
            else { sent++; lbWrite(LB_REMOTE_KEY, this.merge([head].concat(lbRead(LB_REMOTE_KEY))).slice(0, LB_KEEP)); }
            this._setNet('online');
          }
        } finally { this._busy = false; }
        return sent;
      },
      async refresh() {
        if (!this.remote || this._refreshing) return false;
        const remote = this.remote;
        this._refreshing = true;
        try {
          const list = await remote.fetch();
          if (remote !== this.remote) return false;
          lbWrite(LB_REMOTE_KEY, this.merge(list).slice(0, LB_KEEP));
          this._setNet('online');
          await this.flush();
          return true;
        } catch (e) { if (remote === this.remote) this._setNet('offline'); return false; }
        finally { this._refreshing = false; }
      },
      tick() { if (this.remote) this.refresh().then(ok => { if (ok) lbRerenderIfOpen(); }); },
      rename(id, name) {
        name = String(name).slice(0, 12); let rec = null;
        lbWrite(LB_KEY, lbRead(LB_KEY).map(lbNormalise).map(r => r.id === id ? (rec = Object.assign({}, r, { name })) : r));
        if (rec && this.remote) { this._enqueue(rec); this.flush(); }       // the server renames the row (same id, same score)
      },
    };
    window.addEventListener('online', () => { Leaderboard.flush(); Leaderboard.refresh(); });
    // status chip (title screen draws its own; this one is in the leaderboard card) and settings box
    function lbStatusChanged() { lbUpdateChip(); lbRerenderIfOpen(); }
    function lbUpdateChip() {
      const chip = document.getElementById('lbStatusChip'); if (!chip) return;
      const st = Leaderboard.status();
      chip.textContent = st.text; chip.style.color = st.col; chip.dataset.state = st.key;
      chip.title = st.key === 'online' ? 'Showing the shared list from the score server' : st.key === 'local' ? 'No score server set: scores stay on this device' : st.key === 'offline' ? 'Server unreachable: showing the last shared list plus this device\'s runs; queued runs are sent when it answers' : 'Contacting the score server';
    }
    function lbRerenderIfOpen() {
      const sec = document.getElementById('leaderboardSection'), ov = document.getElementById('scoreOverlay');
      if (!sec || !ov || ov.style.display !== 'block' || sec.style.display !== 'block') return;
      if (typeof gameOverChoicesOpen !== 'undefined' && gameOverChoicesOpen) renderGameOverCard(); else renderLeaderboardTable(null);
    }
    try { const saved = lbCleanUrl(localStorage.getItem(LB_URL_KEY)).url; if (saved) { Leaderboard.remote = makeLbRemote(saved); Leaderboard.net = 'checking'; Leaderboard.refresh(); } } catch (e) {}
    setInterval(() => Leaderboard.tick(), LB_TICK_MS);
""")
rep("name: String(r.name || 'Maid').slice(0, 12),\n               score: +r.score || 0,", "name: String(r.name || 'Maid').slice(0, 16),\n               score: +r.score || 0,")

# ---- server settings box: open / test / save ----
rep("    // End of a run: score card. First time", r"""    let serverOpen = false;
    function serverMsg(text, col) { const m = document.getElementById('serverMsg'); if (m) { m.textContent = text; m.style.color = col || '#8899aa'; } }
    function openServerSettings() {
      const ov = document.getElementById('serverOverlay'), input = document.getElementById('serverInput');
      if (!ov || serverOpen || nameEditOpen) return;
      releaseAllKeys();
      serverOpen = true; ov.style.display = 'block';
      input.value = Leaderboard.serverUrl();
      const st = Leaderboard.status();
      serverMsg(st.key === 'local' ? 'Not connected: scores stay on this device.' : 'Status: ' + st.text, st.col);
      input.focus(); input.select();
    }
    function closeServerSettings(save) {
      const ov = document.getElementById('serverOverlay'), input = document.getElementById('serverInput');
      if (!ov || !serverOpen) return;
      if (save) {
        const c = lbCleanUrl(input.value);
        if (c.error) { serverMsg(c.error, '#ff6677'); input.focus(); return; }
        Leaderboard.setServer(c.url);
      }
      serverOpen = false; ov.style.display = 'none';
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
      lbStatusChanged();
    }
    async function testServerSettings() {
      const c = lbCleanUrl(document.getElementById('serverInput').value);
      if (c.error) { serverMsg(c.error, '#ff6677'); return; }
      if (!c.url) { serverMsg('Empty: scores stay on this device (LOCAL).', '#8899aa'); return; }
      serverMsg('Testing ' + c.url + ' \u2026', '#ffd166');
      try { const h = await makeLbRemote(c.url).ping(); if (serverOpen) serverMsg('Connected \u2713 ' + h.records + ' scores on the server (v' + h.version + ').', '#2ee59d'); }
      catch (e) { if (serverOpen) serverMsg('Could not reach it. Is the leaderboard server running and on this network?', '#ff6677'); }
    }
    document.addEventListener('DOMContentLoaded', function() {
      const ov = document.getElementById('serverOverlay'), inp = document.getElementById('serverInput');
      ov.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Escape') closeServerSettings(false); else if (e.key === 'Enter' && e.target === inp) closeServerSettings(true); });
      document.getElementById('serverSave').addEventListener('click', () => closeServerSettings(true));
      document.getElementById('serverCancel').addEventListener('click', () => closeServerSettings(false));
      document.getElementById('serverTest').addEventListener('click', testServerSettings);
      document.getElementById('serverHome').addEventListener('click', () => { inp.value = LB_HOME_URL; serverMsg('Home server address filled in: press Test or Save.'); inp.focus(); });
      document.getElementById('serverLocal').addEventListener('click', () => { inp.value = ''; serverMsg('Cleared: Save to keep scores on this device only.'); inp.focus(); });
      document.getElementById('lbServerBtn').addEventListener('click', openServerSettings);
      lbStatusChanged();
      const sbox = document.getElementById('scoreOverlay').firstElementChild;
      if (sbox && typeof ResizeObserver === 'function') new ResizeObserver(lbFitBox).observe(sbox);
      window.addEventListener('resize', lbFitBox);
    });
    // A full table (10 rows) plus the game-over buttons is taller than the 480-unit design height: shrink the card to fit the window
    function lbFitBox() {
      const ov = document.getElementById('scoreOverlay'), box = ov && ov.firstElementChild;
      if (!box || ov.style.display === 'none') return;
      const ui = parseFloat(getComputedStyle(box).getPropertyValue('--ui-scale')) || 1, h = box.offsetHeight;
      if (!h) return;
      const f = Math.min(1, (ov.clientHeight - 10) / (h * ui));
      box.style.transform = 'translate(-50%,-50%) scale(' + (f < 1 ? (ui * f).toFixed(4) : 'var(--ui-scale,1)') + ')';
    }

    // End of a run: score card. First time""")

# ---- title screen: S key, clickable chip, drawn chip ----
rep("      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat) { e.preventDefault(); openNameEdit(); return; }",
    "      if (gameState === 'title' && (e.key === 'n' || e.key === 'N') && !e.repeat) { e.preventDefault(); openNameEdit(); return; }\n"
    "      if (gameState === 'title' && (e.key === 's' || e.key === 'S') && !e.repeat) { e.preventDefault(); openServerSettings(); return; }")
rep("      if (my < 32 && mx > MENU_W - 300) { SFX.menuBlip(); openNameEdit(); return; }",
    "      if (my < 32 && mx > MENU_W - 300) { SFX.menuBlip(); openNameEdit(); return; }\n      if (my < 32 && mx < 300) { SFX.menuBlip(); openServerSettings(); return; }")
rep("      // Controls legend\n", r"""      { const st = Leaderboard.status();                                 // round 20: shared-leaderboard status chip (S or click to set the server)
        ctx.textAlign = 'left'; ctx.textBaseline = 'middle'; ctx.font = 'bold 13px monospace';
        ctx.fillStyle = st.col; ctx.fillText('\u25CF', 14, 16);
        ctx.fillStyle = '#8899aa'; ctx.fillText('SCORES:', 30, 16); const w1 = ctx.measureText('SCORES: ').width;
        ctx.fillStyle = st.col; ctx.fillText(st.text, 30 + w1, 16); const w2 = ctx.measureText(st.text + ' ').width;
        ctx.font = '12px monospace'; ctx.fillStyle = '#667788'; ctx.fillText('[S] server', 30 + w1 + w2 + 6, 16); }

      // Controls legend
""")

rep("    function renderLeaderboardTable(hiId) {\n      const list = document.getElementById('leaderboardList');", "    function renderLeaderboardTable(hiId) {\n      lbUpdateChip();\n      const list = document.getElementById('leaderboardList');")
