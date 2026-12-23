# Round 23 tests: ONE leaderboard row per player (best run only) + the maid icon and name on every row.
#   server (server/leaderboard/server.js): best-per-player, strict improvement, ties to the first, maid validation, startup migration (.bak kept),
#   rename, old-client / old-server compatibility (the v1.0.0 server is tests/fixtures/leaderboard_server_v1.0.0.js);
#   client: 800 then 400, Jacen beats Dad, case-insensitive names, local migration, maid icon + name, old records without a maid, callouts,
#   offline queue keeps only the best run, rename, table fit at 1920x1080 / 1280x720 (packaged app) / phones.
# usage: test_round23.py [base_port] [build_dir]      ports used: base .. base+12 (default 8920)
#   MAIDRUN_SERVER_JS=...  server.js     MAIDRUN_OLD_BUILD=...  the previous (v0.3.8) game build, for the old-client check (skipped when missing)
import asyncio, json, os, shutil, signal, subprocess, sys, tempfile, time
import http.client
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = int(sys.argv[1]) if len(sys.argv) > 1 else 8920
BUILD = sys.argv[2] if len(sys.argv) > 2 else '/workspace/sonic/maidrun-build-d2d3d6d7/game'
SHOTS = os.environ.get('MAIDRUN_SHOTS', '')
def first(*c):
    for x in c:
        if x and os.path.exists(x): return os.path.abspath(x)
    return None
SERVER_JS = first(os.environ.get('MAIDRUN_SERVER_JS'), os.path.join(HERE, '..', '..', 'server', 'leaderboard', 'server.js'), '/workspace/sonic/maidrun-build-d2d3d6d7/server/leaderboard/server.js')
OLD_SERVER_JS = first(os.path.join(HERE, 'fixtures', 'leaderboard_server_v1.0.0.js'), '/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/fixtures/leaderboard_server_v1.0.0.js')
OLD_BUILD = os.environ.get('MAIDRUN_OLD_BUILD', '/workspace/sonic/rollback-20261213g')
assert SERVER_JS and OLD_SERVER_JS, 'server.js or the old-server fixture not found'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:500] if detail != '' else ''), flush=True)

# ---------------------------------------------------------------- server helpers
PROCS = []; TMP = tempfile.mkdtemp(prefix='r23-')
def req(method, port, path, body=None, headers=None, host='127.0.0.1'):
    c = http.client.HTTPConnection(host, port, timeout=5); h = dict(headers or {})
    if body is not None and not isinstance(body, (bytes, str)): body = json.dumps(body); h.setdefault('Content-Type', 'application/json')
    c.request(method, path, body=body, headers=h); r = c.getresponse(); data = r.read(); c.close()
    try: j = json.loads(data) if data else None
    except Exception: j = None
    return r.status, j
def start_server(port, data, js=None, **env):
    e = dict(os.environ, PORT=str(port), HOST='127.0.0.1', DATA_DIR=data, QUIET='1'); e.update({k: str(v) for k, v in env.items()})
    p = subprocess.Popen(['node', js or SERVER_JS], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); PROCS.append(p)
    for _ in range(60):
        if p.poll() is not None: return p
        try:
            if req('GET', port, '/api/health')[0] == 200: return p
        except Exception: pass
        time.sleep(0.1)
    return p
def stop_server(p):
    if p.poll() is None: p.send_signal(signal.SIGTERM)
    try: p.wait(5)
    except Exception: p.kill()
NOW = int(time.time() * 1000)
def rec(id, name, score, maid='mara', ts=None, **kw):
    r = {'v': 2, 'id': id, 'name': name, 'score': score, 'bits': 10, 'dist': 100, 'mode': 'folders', 'level': 3, 'retries': 0, 'run': '', 'maid': maid, 'build': '20261213g', 'ts': ts or NOW}
    r.update(kw); return r
def rows(port, limit=100): return req('GET', port, '/api/scores?limit=%d' % limit)[1]['scores']
def post(port, r): return req('POST', port, '/api/scores', r)
def summary(port): return [(r['name'], r['score'], r['maid']) for r in rows(port)]

# ---------------------------------------------------------------- server tests
def test_server():
    P = BASE + 10; D = os.path.join(TMP, 's1'); p = start_server(P, D)
    h = req('GET', P, '/api/health')[1]
    check('server 1.1.0 announces the one-row-per-player rule', h['ok'] and h['version'] == '1.1.0' and h.get('rules') == 'one-row-per-player' and h['name'] == 'maidrun-leaderboard', h)
    s, j = post(P, rec('dad00001', 'Dad', 800)); check('first run creates the row (201)', s == 201 and j['status'] == 'created', (s, j))
    s, j = post(P, rec('dad00002', 'Dad', 400)); check('800 then 400: the lower run is ignored (200, status ignored)', s == 200 and j['status'] == 'ignored', (s, j))
    check('still exactly one row for Dad, score 800', summary(P) == [('Dad', 800, 'mara')], summary(P))
    s, j = post(P, rec('dad00003', 'Dad', 800)); check('an equal score is ignored too (strictly higher is required)', j['status'] == 'ignored' and rows(P)[0]['id'] == 'dad00001', j)
    s, j = post(P, rec('dad00001', 'Dad', 800)); check('the same record twice is a harmless duplicate', j['status'] == 'duplicate' and len(rows(P)) == 1, j)
    s, j = post(P, rec('dad00004', 'Dad', 1200)); check('a higher run replaces the row (200 updated)', s == 200 and j['status'] == 'updated' and summary(P) == [('Dad', 1200, 'mara')], (s, j))
    post(P, rec('jac00001', 'Jacen', 900, 'kurumi'))
    check('Jacen with 900 sits below Dad 1200', [r['name'] for r in rows(P)] == ['Dad', 'Jacen'], summary(P))
    s, j = post(P, rec('jac00002', 'Jacen', 1300, 'kurumi'))
    check('Jacen beats Dad (1300 > 1200): he moves to first place, still one row each', [r['name'] for r in rows(P)] == ['Jacen', 'Dad'] and rows(P)[0]['score'] == 1300, summary(P))
    s, j = post(P, rec('jac00003', 'jacen ', 5000, 'kurumi')); check('"jacen " is the same player as "Jacen" (trimmed, case-insensitive): row replaced, shown as submitted', j['status'] == 'updated' and len(rows(P)) == 2 and rows(P)[0]['name'] == 'jacen' and rows(P)[0]['score'] == 5000, summary(P))
    post(P, rec('jac00004', 'JACEN', 10, 'kurumi')); check('"JACEN" with a low score changes nothing', len(rows(P)) == 2 and rows(P)[0]['score'] == 5000)
    post(P, rec('a1111111', 'Alex', 700, 'lexi', ts=NOW - 5000)); post(P, rec('b2222222', 'Eve', 700, 'kira', ts=NOW - 1000)); post(P, rec('c3333333', 'Zed', 700, 'taka', ts=NOW - 3000))
    check('ties go to whoever got the score first (Alex, then Zed, then Eve)', [r['name'] for r in rows(P) if r['score'] == 700] == ['Alex', 'Zed', 'Eve'], summary(P))
    # maid field
    cases = [('mid00001', 'M1', 'Mara-Jade', 'mara'), ('mid00002', 'M2', 'kurumi', 'kurumi'), ('mid00003', 'M3', 'KURUMI', 'kurumi'), ('mid00004', 'M4', 'zorro', '?'), ('mid00005', 'M5', '', ''), ('mid00006', 'M6', None, '')]
    for i, n, m, want in cases:
        r = rec(i, n, 5); 
        if m is None: del r['maid']
        else: r['maid'] = m
        s, j = post(P, r)
        got = [x['maid'] for x in rows(P) if x['id'] == i]
        check('maid %r is stored as %r' % (m, want), s in (200, 201) and got == [want], (s, got))
    s, j = post(P, rec('mid00007', 'M7', 5, 'not a token!!')); check('a maid that is not a short token is rejected (400)', s == 400, (s, j))
    s, j = post(P, rec('mid00008', 'M8', 5, 'x' * 40)); check('a 40-character maid is rejected (400)', s == 400, (s, j))
    # rename: same id, same score, new name -> the row moves; into an existing name -> merge, better score stays
    post(P, rec('ren00001', 'Renny', 600, 'sera')); s, j = post(P, rec('ren00001', 'Renamed', 600, 'sera'))
    check('rename: same run id with a new name renames the player row (no duplicate left)', j['status'] == 'renamed' and 'Renny' not in [r['name'] for r in rows(P)] and [r['id'] for r in rows(P) if r['name'] == 'Renamed'] == ['ren00001'], (j, summary(P)[:5]))
    s, j = post(P, rec('ren00001', 'Dad', 600, 'sera'))
    check('rename into a name that already has a better row: merged, the better score stays, nothing left under the old name', j['status'] == 'merged' and [r['score'] for r in rows(P) if r['name'] == 'Dad'] == [1200] and 'Renamed' not in [r['name'] for r in rows(P)], (j, summary(P)[:6]))
    stop_server(p)
    # restart: the file holds one row per player and loads as is
    p = start_server(P, D); a = summary(P); stop_server(p)
    check('restart keeps the table as it was (one row per player, no extra backup churn needed)', a[0][0] == 'jacen' and len({x[0].lower() for x in a}) == len(a), a[:4])
    shutil.rmtree(D, ignore_errors=True)

def test_migration():
    P = BASE + 11; D = os.path.join(TMP, 's2'); os.makedirs(D)
    old = [rec('o%07d' % i, n, sc, m, ts=NOW - 100000 + i * 10) for i, (n, sc, m) in enumerate([('Dad', 500, ''), ('Dad', 900, 'mara'), ('Dad', 700, 'mara'), ('Jacen', 400, ''), ('jacen', 650, 'kurumi'), ('Jacen ', 650, 'kurumi'), ('Alex', 300, 'lexi'), ('ALEX', 100, 'lexi'), ('Solo', 50, 'zorro')])]
    old[0].pop('maid')
    f = os.path.join(D, 'scores.json'); raw = json.dumps({'format': 1, 'saved': 'x', 'records': old}); open(f, 'w').write(raw)
    p = start_server(P, D); got = summary(P)
    check('migration: 9 rows collapse to the best per player (Dad 900, Jacen 650, Alex 300, Solo 50)', [(n.lower().strip(), s) for n, s, m in got] == [('dad', 900), ('jacen', 650), ('alex', 300), ('solo', 50)], got)
    check('migration: Jacen\'s tie (650) goes to the run that came first ("jacen", not "Jacen ")', [r['id'] for r in rows(P) if r['name'].strip().lower() == 'jacen'] == ['o0000004'], [r['id'] for r in rows(P)])
    check('migration: an unknown maid becomes "?", a missing one ""', {r['name']: r['maid'] for r in rows(P)}.get('Solo') == '?', summary(P))
    check('migration: scores.json.bak and scores.json.pre-r23.bak keep the original rows', os.path.exists(f + '.bak') and len(json.load(open(f + '.pre-r23.bak'))['records']) == 9 and len(json.load(open(f + '.bak'))['records']) == 9, os.listdir(D))
    check('migration: the file on disk now holds 4 players', len(json.load(open(f))['records']) == 4)
    stop_server(p); before = open(f).read(); p = start_server(P, D); stop_server(p)
    check('migration is a one-off: a second start changes nothing and the original backup is untouched', open(f).read() == before and len(json.load(open(f + '.pre-r23.bak'))['records']) == 9)
    shutil.rmtree(D, ignore_errors=True)

def test_compat_servers():
    # (a) an OLD client (v0.3.8 and earlier: POSTs every run, reads 200/201, sorts what it gets) against the NEW server
    P = BASE + 10; D = os.path.join(TMP, 's3'); p = start_server(P, D)
    codes = [post(P, {k: v for k, v in rec('oc%06d' % i, 'Old Dad', sc).items() if k != 'maid'})[0] for i, sc in enumerate([500, 300, 700, 700, 100])]
    check('old client: every POST still answers 200/201 (never an error), even for runs the board ignores', all(c in (200, 201) for c in codes), codes)
    j = req('GET', P, '/api/scores?limit=50')[1]
    check('old client: GET still has ok/scores/total and the rows carry every field the old client reads', j['ok'] and isinstance(j['scores'], list) and len(j['scores']) == 1 and all(k in j['scores'][0] for k in ('id', 'name', 'score', 'bits', 'dist', 'level', 'mode', 'retries', 'ts')) and j['scores'][0]['score'] == 700, j)
    check('old client: health still says maidrun-leaderboard / ok (its Test button)', req('GET', P, '/api/health')[1]['name'] == 'maidrun-leaderboard')
    stop_server(p); shutil.rmtree(D, ignore_errors=True)
    # (b) the NEW client's records against the OLD server: accepted (maid is a plain short token, extra fields ignored)
    P2 = BASE + 11; D2 = os.path.join(TMP, 's4'); p2 = start_server(P2, D2, js=OLD_SERVER_JS)
    s, j = post(P2, rec('nc000001', 'Dad', 800, 'mara')); s2, j2 = post(P2, rec('nc000002', 'Dad', 400, 'mara'))
    check('new client records are accepted by the old v1.0.0 server (it keeps both rows; the new client collapses them when it shows them)', s == 201 and s2 == 201 and len(rows(P2)) == 2, (s, s2))
    stop_server(p2); shutil.rmtree(D2, ignore_errors=True)

# ---------------------------------------------------------------- client tests
from playwright.async_api import async_playwright
STATIC = BASE; LB = BASE + 1; LBOLD = BASE + 2; LBDEAD = BASE + 3; OLDSTATIC = BASE + 4
def url(port): return 'http://127.0.0.1:%d' % port
def R(i, name, score, bits=10, maid='mara', mode='folders', level=3, ts=None):
    return {'v': 2, 'id': 'seed%03d' % i, 'name': name, 'score': score, 'bits': bits, 'dist': score // 10, 'level': level, 'mode': mode, 'retries': 0, 'run': '', 'maid': maid, 'build': '20261213f', 'ts': ts or (1760000000000 + i * 1000)}
async def new_player(b, name='Dad', maid='mara', seed=None, server=None, vw=1280, vh=720, origin=None, mobile=False):
    kw = dict(viewport={'width': vw, 'height': vh})
    if mobile: kw.update(has_touch=True, is_mobile=True)
    ctx = await b.new_context(**kw); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and not m.text.startswith('Failed to load resource') else None)      # (a refused connection to a dead server is expected)
    init = "localStorage.setItem('maidrunIntroSeen','1'); localStorage.setItem('maidrunStartAsked','1'); localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunMode','folders');"
    if name: init += "localStorage.setItem('maidrunPlayer'," + json.dumps(name) + ");"
    if server: init += "localStorage.setItem('maidrunServer'," + json.dumps(server) + ");"
    if seed is not None: init += "if(!localStorage.getItem('sonicScores')) localStorage.setItem('sonicScores'," + json.dumps(json.dumps(seed)) + ");"
    await ctx.add_init_script(init); await pg.goto(origin or (url(STATIC) + '/')); await pg.wait_for_timeout(500)
    return ctx, pg, errs
async def wait_for(pg, expr, ms=6000, step=150):
    t = time.time()
    while (time.time() - t) * 1000 < ms:
        try:
            if await pg.evaluate(expr): return True
        except Exception: pass
        await pg.wait_for_timeout(step)
    return False
# play a run as <name> with <maid>: the game-over card, exactly as a death files it
RUN = "(a) => { localStorage.setItem('maidrunPlayer', a[0]); selectedMaid = MAIDS.findIndex(m => m.id === a[1]); lastRun = null; bitsTotal = a[3] || 7; endRunScreen(a[2]); }"
async def run_as(pg, name, maid, score, bits=7):
    await pg.evaluate(RUN, [name, maid, score, bits]); await pg.wait_for_timeout(250)
    return await pg.evaluate("({heading: document.getElementById('lbHeading').textContent, callout: (document.getElementById('lbCallout') || {}).textContent || '', kind: (document.getElementById('lbCallout') || {dataset:{}}).dataset.kind || '', mine: [...document.querySelectorAll('#leaderboardList .lbMine .lbName')].map(e => e.textContent.trim())})")
async def table(pg):
    return await pg.evaluate("[...document.querySelectorAll('#leaderboardList .lbRow:not(.lbHead)')].map(r => ({name: r.querySelector('.lbName').textContent.replace(/\\s*\\u21BA/, '').trim(), maid: r.querySelector('.lbMaid').textContent.trim(), icon: r.querySelector('.lbIcon').dataset.maid, ok: r.querySelector('.lbIcon').dataset.ok || '', score: r.children[3].textContent.trim(), bits: r.children[4].textContent.trim()}))")
async def ls(pg, key='sonicScores'): return await pg.evaluate("(k) => JSON.parse(localStorage.getItem(k) || '[]')", key)

async def test_local_rules(b):
    ctx, pg, errs = await new_player(b, 'Dad', 'mara')
    r1 = await run_as(pg, 'Dad', 'mara', 800)
    check('first run: filed, callout says #1 / NEW BEST', r1['kind'] in ('best1', 'first', 'onboard') and ('#1' in r1['callout'] or 'NEW BEST' in r1['callout']), r1)
    r2 = await run_as(pg, 'Dad', 'mara', 400)
    t = await table(pg); mine = await ls(pg)
    check('800 then 400: the table still has ONE Dad row with 800', [(x['name'], x['score']) for x in t] == [('Dad', '800')], t)
    check('800 then 400: the lower run is not stored locally either', [(x['name'], x['score']) for x in mine] == [('Dad', 800)], mine)
    check('800 then 400: the card says the lower score was ignored and the best stays 800', r2['kind'] == 'ignored' and 'IGNORED' in r2['callout'] and '800' in r2['callout'] and r2['heading'] == 'SYSTEM CRASH', r2)
    check('800 then 400: the player\'s row (800) stays highlighted', r2['mine'] == ['Dad'], r2)
    await pg.screenshot(path=os.path.join(SHOTS, 'r23_lower_score_ignored.png')) if SHOTS else None
    r3 = await run_as(pg, 'Dad', 'mara', 800)
    check('an equal score (800 again) is ignored as well', r3['kind'] == 'ignored' and len(await table(pg)) == 1, r3)
    r4 = await run_as(pg, 'Dad', 'mara', 950)
    check('a higher run replaces it: one row, 950, NEW HIGH SCORE (#1)', [(x['name'], x['score']) for x in await table(pg)] == [('Dad', '950')] and r4['kind'] == 'best1' and 'was 800' in r4['callout'] and 'NEW HIGH SCORE' in r4['heading'], r4)
    # Jacen beats Dad: moves to first place
    r5 = await run_as(pg, 'Jacen', 'kurumi', 700)
    t = await table(pg)
    check('Jacen with 700 is on the board below Dad (950)', [x['name'] for x in t] == ['Dad', 'Jacen'] and 'NEW BEST' in r5['callout'] and 'rank #2' in r5['callout'], (t, r5))
    r6 = await run_as(pg, 'Jacen', 'kurumi', 1100)
    t = await table(pg)
    check('Jacen beats Dad (1100 > 950): he is first, Dad second, one row each', [(x['name'], x['score'], x['maid']) for x in t] == [('Jacen', '1100', 'Kurumi'), ('Dad', '950', 'Mara-Jade')], t)
    check('Jacen taking first place: callout names it and Dad', r6['kind'] == 'first' and '#1' in r6['callout'] and 'FIRST PLACE' in r6['callout'] and 'Dad' in r6['callout'] and 'NEW HIGH SCORE' in r6['heading'], r6)
    await pg.screenshot(path=os.path.join(SHOTS, 'r23_jacen_takes_first.png')) if SHOTS else None
    # case-insensitive, trimmed
    r7 = await run_as(pg, 'jacen ', 'kurumi', 1200)       # cleanName trims, so use the raw submit as well
    await pg.evaluate("() => { const r = Leaderboard.makeRecord('JACEN', {score: 1300, bits: 3, dist: 9, mode: 'folders', level: 2, retries: 0, run: ''}); Leaderboard.submit(r); }")
    await pg.evaluate("renderLeaderboardTable(null)"); t = await table(pg)
    check('"Jacen", "jacen " and "JACEN" are one player: still two rows, the best (1300) kept', len(t) == 2 and t[0]['score'] == '1300' and t[0]['name'].lower() == 'jacen', t)
    ids = await pg.evaluate("Leaderboard.all().map(r => r.name)")
    check('Leaderboard.all() has no duplicate player', len({n.strip().lower() for n in ids}) == len(ids), ids)
    # tie: whoever got it first keeps the spot
    await pg.evaluate("() => { Leaderboard.submit(Object.assign(Leaderboard.makeRecord('Later', {score: 1300, bits: 1, dist: 1, mode: 'folders', level: 1}), {ts: Date.now() + 5000})); }")
    await pg.evaluate("renderLeaderboardTable(null)"); t = await table(pg); check('a tie on the board goes to whoever got the score first (Jacen 1300 stays above Later 1300)', [x['name'].lower() for x in t[:3]] == ['jacen', 'later', 'dad'], t)
    check('no page errors (local rules)', not errs, errs[:2]); await ctx.close()

async def test_new_best_card(b):
    ctx, pg, errs = await new_player(b, 'Dad', 'mara', seed=[R(1, 'Dad', 5400, 312, 'mara', level=6), R(2, 'Jacen', 4300, 260, 'kurumi', level=4), R(3, 'Alex', 3100, 198, 'lexi', level=3), R(4, 'Player4', 2250, 140, 'kira', level=2), R(5, 'Player5', 1800, 111, 'taka', 'endless'), R(6, 'Player6', 900, 66, 'suki', level=1), R(7, 'Old run', 700, 50, '')])
    await pg.evaluate("viewHighScores()"); await pg.wait_for_timeout(300)
    await pg.screenshot(path=os.path.join(SHOTS, 'r23_board_title.png')) if SHOTS else None
    await pg.evaluate("closeGameOverChoices(); document.getElementById('scoreOverlay').style.display='none'")
    r = await run_as(pg, 'Player5', 'taka', 2600, 130)
    check('beating your own best without reaching the top: NEW BEST! (was 1800), rank #4 of 7', r['kind'] == 'best' and r['callout'].startswith('NEW BEST!') and 'was 1800' in r['callout'] and 'rank #4' in r['callout'] and r['heading'] == '\u2605 NEW BEST! \u2605', r)
    await pg.screenshot(path=os.path.join(SHOTS, 'r23_new_best_gameover.png')) if SHOTS else None
    r = await run_as(pg, 'Newcomer', 'iris', 10)
    check('a first-ever run for a new player: NEW BEST! You are on the board', r['kind'] == 'onboard' and 'on the board' in r['callout'], r)
    r = await run_as(pg, 'Dad', 'mara', 9000, 400)
    check('the leader improving on their own score: #1! NEW BEST (was 5400)', r['kind'] == 'best1' and r['callout'].startswith('#1!') and 'was 5400' in r['callout'], r)
    check('no page errors (new best card)', not errs, errs[:2]); await ctx.close()

async def test_migration_local(b):
    seed = [R(1, 'Dad', 500, 5, ''), R(2, 'Dad', 900, 9, 'mara'), R(3, 'dad', 700, 7, 'mara'), R(4, 'Jacen', 400, 4, 'kurumi'), R(5, 'jacen ', 650, 6, 'kurumi'), R(6, 'Alex', 300, 3, '')]
    for r in seed[:1] + seed[5:]: r.pop('maid')
    ctx, pg, errs = await new_player(b, 'Dad', 'mara', seed=seed)
    mine = await ls(pg); before = await ls(pg, 'maidrunScoresBefore23')
    check('local migration: 6 old rows collapse to the best per name on load (Dad 900, Jacen 650, Alex 300)', sorted((x['name'].strip().lower(), x['score']) for x in mine) == [('alex', 300), ('dad', 900), ('jacen', 650)], mine)
    check('local migration: the untouched old list is kept under maidrunScoresBefore23', len(before) == 6, len(before))
    await pg.evaluate("viewHighScores()"); await pg.wait_for_timeout(300); t = await table(pg)
    check('old records stay readable: a record without a maid shows a dash, the others show icon + maid name', [(x['name'].lower(), x['maid'], x['score']) for x in t] == [('dad', 'Mara-Jade', '900'), ('jacen', 'Kurumi', '650'), ('alex', '\u2014', '300')], t)
    await pg.reload(); await pg.wait_for_timeout(500); mine2 = await ls(pg)
    check('reloading does not collapse again or lose anything', len(mine2) == 3 and len(await ls(pg, 'maidrunScoresBefore23')) == 6)
    check('no page errors (local migration)', not errs, errs[:2]); await ctx.close()

async def test_maid_column(b):
    seed = [R(i + 1, 'P%d' % i, 5000 - i * 100, 10 + i, m) for i, m in enumerate(['mara', 'kira', 'lyra', 'sera', 'iris', 'hera', 'aria', 'vess', 'suki'])] + [R(20, 'Ghost', 10, 1, 'nosuchmaid')]
    ctx, pg, errs = await new_player(b, 'P0', 'mara', seed=seed)
    await pg.evaluate("viewHighScores()"); await pg.wait_for_timeout(300); t = await table(pg)
    names = ['Mara-Jade', 'Kira', 'Lyra', 'Sera', 'Iris', 'Hera', 'Aria', 'Vess', 'Suki']
    check('every row shows its maid name next to the player', [x['maid'] for x in t[:9]] == names, [x['maid'] for x in t])
    check('every known maid has a portrait drawn from her sprite sheet (not the placeholder)', all(x['icon'] == m.lower().replace('-jade', '') and x['ok'] == '1' for x, m in zip(t[:9], names)), [(x['icon'], x['ok']) for x in t])
    px = await pg.evaluate("""() => [...document.querySelectorAll('#leaderboardList .lbIcon')].slice(0, 9).map(c => { const d = c.getContext('2d').getImageData(0, 0, 64, 64).data; const cols = new Set(); let lit = 0; for (let i = 0; i < d.length; i += 4) { if (d[i] + d[i+1] + d[i+2] > 90) lit++; cols.add((d[i] >> 5) + ',' + (d[i+1] >> 5) + ',' + (d[i+2] >> 5)); } return [c.dataset.maid, lit, cols.size, c.clientWidth, c.clientHeight]; })""")
    check('the portraits are real pictures (lots of lit pixels and colours) shown at 32x32 CSS px (30x30 inside the 1 px frame)', all(lit > 600 and cols > 8 and w == 30 and h == 30 for _, lit, cols, w, h in px), px)
    hashes = await pg.evaluate("[...document.querySelectorAll('#leaderboardList .lbIcon')].slice(0, 9).map(c => { const d = c.getContext('2d').getImageData(0, 0, 64, 64).data; let h = 0; for (let i = 0; i < d.length; i++) h = (h * 31 + d[i]) | 0; return h; })")
    check('each maid has her own portrait (9 different images)', len(set(hashes)) == 9, hashes)
    check('a record with an unknown maid shows "?" and a placeholder icon, no error', t[9]['name'] == 'Ghost' and t[9]['maid'] == '?' and t[9]['ok'] == '', t[9])
    check('no page errors (maid column)', not errs, errs[:2]); await ctx.close()

async def test_rename_local(b):
    ctx, pg, errs = await new_player(b, 'Alex', 'lexi', seed=[R(1, 'Alex', 300, 3, 'lexi'), R(2, 'Jacen', 900, 9, 'kurumi')])
    await pg.evaluate("() => { lastRun = {id: null, score: 0, bits: 0, dist: 0}; }")
    await pg.evaluate("() => { openNameEdit(); document.getElementById('nameEditInput').value = 'Alexander'; closeNameEdit(true); }"); await pg.wait_for_timeout(150)
    names = await pg.evaluate("Leaderboard.all().map(r => [r.name, r.score, r.maid])")
    check('v0.4.7 item 2: renaming yourself does not relabel old rows (Alex keeps 300; player name becomes Alexander)', names == [['Jacen', 900, 'kurumi'], ['Alex', 300, 'lexi']] and await pg.evaluate('getPlayerName()') == 'Alexander', names)
    await pg.evaluate("() => { openNameEdit(); document.getElementById('nameEditInput').value = 'jacen'; closeNameEdit(true); }"); await pg.wait_for_timeout(150)
    names = await pg.evaluate("Leaderboard.all().map(r => [r.name, r.score])")
    check('v0.4.7 item 2: renaming into an existing name does not relabel or merge old rows (both rows stay)', names == [['Jacen', 900], ['Alex', 300]], names)
    check('no page errors (rename)', not errs, errs[:2]); await ctx.close()

async def test_server_client(b):
    ctxA, A, ea = await new_player(b, 'Dad', 'mara', server=url(LB)); ctxB, B, eb = await new_player(b, 'Jacen', 'kurumi', server=url(LB))
    check('both devices come up ONLINE', await wait_for(A, "Leaderboard.status().key==='online'") and await wait_for(B, "Leaderboard.status().key==='online'"))
    await run_as(A, 'Dad', 'mara', 800); await wait_for(A, "Leaderboard.pending()===0")
    r = await run_as(A, 'Dad', 'mara', 400)
    check('online: 800 then 400 is ignored on the card and nothing is queued for the server', r['kind'] == 'ignored' and await A.evaluate("Leaderboard.pending()") == 0, r)
    check('server holds one Dad row with 800 and the maid', summary(LB) == [('Dad', 800, 'mara')], summary(LB))
    await B.evaluate("Leaderboard.refresh()"); await B.wait_for_timeout(300)
    await run_as(B, 'Jacen', 'kurumi', 700); await wait_for(B, "Leaderboard.pending()===0")
    r = await run_as(B, 'Jacen', 'kurumi', 1000); await wait_for(B, "Leaderboard.pending()===0")
    check('Jacen\'s 1000 beats Dad\'s 800 on the shared board: #1 callout', r['kind'] == 'first' and 'FIRST PLACE' in r['callout'], r)
    check('server: Jacen first, Dad second, one row each, maids stored', summary(LB) == [('Jacen', 1000, 'kurumi'), ('Dad', 800, 'mara')], summary(LB))
    await A.evaluate("Leaderboard.refresh()"); await A.wait_for_timeout(300)
    check('Dad\'s device sees Jacen in first place after a refresh', await A.evaluate("Leaderboard.all().map(r => r.name)") == ['Jacen', 'Dad'])
    await A.evaluate("viewHighScores()"); await A.wait_for_timeout(1200); t = await table(A)
    check('shared table shows the maid icon and name for both players', [(x['name'], x['maid'], x['ok']) for x in t] == [('Jacen', 'Kurumi', '1'), ('Dad', 'Mara-Jade', '1')], t)
    # rename follows on the server (your row moves; no ghost under the old name)
    await A.evaluate("() => { document.getElementById('scoreOverlay').style.display='none'; lastRun = {id: null, score: 0, bits: 0, dist: 0}; openNameEdit(); document.getElementById('nameEditInput').value = 'Daddy'; closeNameEdit(true); }")
    await wait_for(A, "Leaderboard.pending()===0"); await A.wait_for_timeout(300)
    check('v0.4.7 item 2: rename does not relabel the server row (Dad stays 800; player name becomes Daddy)', summary(LB) == [('Jacen', 1000, 'kurumi'), ('Dad', 800, 'mara')] and await A.evaluate('getPlayerName()') == 'Daddy', summary(LB))
    check('no page errors (server + client)', not ea and not eb, (ea[:2], eb[:2])); await ctxA.close(); await ctxB.close()

async def test_offline_queue(b):
    ctx, pg, errs = await new_player(b, 'Queue', 'suki', server=url(LBDEAD))
    await wait_for(pg, "Leaderboard.status().key==='offline'", 5000)
    for sc in (300, 500, 200, 800, 800): await run_as(pg, 'Queue', 'suki', sc)
    q = await ls(pg, 'maidrunScoreQueue')
    check('offline: five runs by one player leave ONE record in the queue, the best (800)', [(x['name'], x['score']) for x in q] == [('Queue', 800)], q)
    p = start_server(LBDEAD, os.path.join(TMP, 'offq')); ok = await wait_for(pg, "Leaderboard.pending()===0 && Leaderboard.status().key==='online'", 30000, 500)
    check('server comes up: the queue flushes by itself, the server gets exactly one Queue row (800, suki)', ok and summary(LBDEAD) == [('Queue', 800, 'suki')], summary(LBDEAD))
    stop_server(p); shutil.rmtree(os.path.join(TMP, 'offq'), ignore_errors=True)
    check('no page errors (offline queue)', not errs, errs[:2]); await ctx.close()

async def test_old_server_new_client(b):
    # the OLD v1.0.0 server keeps every run and returns several rows per name; the new client shows one row per player
    post(LBOLD, rec('x0000001', 'Dad', 500, 'mara')); post(LBOLD, rec('x0000002', 'Dad', 900, 'mara')); post(LBOLD, rec('x0000003', 'dad ', 700, 'mara'))
    post(LBOLD, rec('x0000004', 'Jacen', 600, 'kurumi')); post(LBOLD, rec('x0000005', 'Jacen', 100, 'kurumi'))
    check('old server really holds 5 rows (3 for Dad)', len(rows(LBOLD)) == 5, summary(LBOLD))
    ctx, pg, errs = await new_player(b, 'Dad', 'mara', server=url(LBOLD))
    check('new client vs old server: connects (ONLINE)', await wait_for(pg, "Leaderboard.status().key==='online'"))
    await pg.evaluate("viewHighScores()"); await pg.wait_for_timeout(1200); t = await table(pg)
    check('new client vs old server: the table collapses the duplicates (Dad 900, Jacen 600) and shows the maids', [(x['name'], x['score'], x['maid']) for x in t] == [('Dad', '900', 'Mara-Jade'), ('Jacen', '600', 'Kurumi')], t)
    await pg.evaluate("document.getElementById('scoreOverlay').style.display='none'")
    r = await run_as(pg, 'Dad', 'mara', 300); check('new client vs old server: a lower run is ignored client-side (nothing is even sent)', r['kind'] == 'ignored' and await pg.evaluate("Leaderboard.pending()") == 0, r)
    r = await run_as(pg, 'Dad', 'mara', 1500); await wait_for(pg, "Leaderboard.pending()===0")
    check('new client vs old server: a better run is accepted (the old server just stores another row)', r['kind'] == 'best1' and any(x['score'] == 1500 for x in rows(LBOLD)), summary(LBOLD))
    t = await pg.evaluate("Leaderboard.top(10).map(r => [r.name, r.score])"); check('...and the board still shows one Dad row (1500)', t == [['Dad', 1500], ['Jacen', 600]], t)
    check('no page errors (old server)', not errs, errs[:2]); await ctx.close()

async def test_old_client_new_server(b):
    if not os.path.exists(os.path.join(OLD_BUILD, 'index.html')):
        print('SKIP old v0.3.8 build not found (' + OLD_BUILD + ')'); return
    ctx, pg, errs = await new_player(b, 'OldDad', 'mara', server=url(LB), origin=url(OLDSTATIC) + '/')
    check('old client vs new server: the v0.3.8 game connects (ONLINE)', await wait_for(pg, "Leaderboard.status().key==='online'", 8000) and await pg.evaluate("BUILD_VER") == '20261213f')
    for sc in (500, 300, 700): await pg.evaluate("(sc) => { Leaderboard.submit(Leaderboard.makeRecord('OldDad', {score: sc, bits: 5, dist: 50, mode: 'folders', level: 2, retries: 0, run: ''})); }", sc); await wait_for(pg, "Leaderboard.pending()===0", 6000)
    mine = [r for r in rows(LB) if r['name'] == 'OldDad']
    check('old client vs new server: three runs sent, the server keeps one row (700) and the old client\'s queue drains normally', [r['score'] for r in mine] == [700] and await pg.evaluate("Leaderboard.pending()") == 0 and await pg.evaluate("Leaderboard.status().key") == 'online', (mine, await pg.evaluate("[Leaderboard.pending(), Leaderboard.rejected]")))
    check('old client vs new server: refresh works, rows come back with the fields it reads', await pg.evaluate("Leaderboard.refresh().then(ok => ok)") and 'OldDad' in await pg.evaluate("Leaderboard.all().map(r => r.name)"))
    check('no page errors (old client)', not errs, errs[:2]); await ctx.close()

FIT_SEED = [R(i + 1, ('WWWWWWWWWWWW' if i == 0 else 'Player%02d' % i), 12345678 - i * 1111, 99999 - i, 'mara' if i % 2 == 0 else 'kurumi', 'folders', 4 if i % 3 else 6) for i in range(12)]
FIT_JS = """() => { const ov = document.getElementById('scoreOverlay'), box = ov.firstElementChild, o = ov.getBoundingClientRect(), bb = box.getBoundingClientRect();
  const rowsEl = [...document.querySelectorAll('#leaderboardList .lbRow')];
  const clip = [...document.querySelectorAll('#leaderboardList .lbRow:not(.lbHead) > span, #leaderboardList .lbName')].filter(e => e.scrollWidth > e.clientWidth + 1).length;
  const btn = [...document.querySelectorAll('#gameOverChoices .goChoice')].filter(x => x.offsetParent).map(x => { const r = x.getBoundingClientRect(); return r.left >= o.left - 1 && r.right <= o.right + 1 && r.top >= o.top - 1 && r.bottom <= o.bottom + 1; });
  const back = document.getElementById('restartBtn'), br = back.getBoundingClientRect();
  return { inside: bb.left >= o.left - 1 && bb.right <= o.right + 1 && bb.top >= o.top - 1 && bb.bottom <= o.bottom + 1, rowsFit: rowsEl.every(r => r.scrollWidth <= r.clientWidth + 1), clip, nrows: rowsEl.length - 1,
           cols: rowsEl[0].children.length, btnOK: btn.length ? btn.every(Boolean) : (back.offsetParent ? br.bottom <= o.bottom + 1 && br.top >= o.top - 1 : true), box: [Math.round(bb.width), Math.round(bb.height)], ov: [Math.round(o.width), Math.round(o.height)], iconPx: Math.round(document.querySelector('#leaderboardList .lbIcon').getBoundingClientRect().width) }; }"""
async def test_fit(b):
    for (w, h, label, mobile) in ((1920, 1080, '1920x1080', False), (1280, 720, '1280x720 (the packaged app window)', False), (844, 390, 'phone landscape 844x390', True), (667, 375, 'phone landscape 667x375', True), (390, 844, 'phone portrait 390x844', True), (300, 600, 'tiny phone 300x600', True)):
        ctx, pg, errs = await new_player(b, 'Player05', 'kurumi', seed=FIT_SEED, vw=w, vh=h, mobile=mobile)
        await pg.evaluate("viewHighScores()"); await pg.wait_for_timeout(400); f = await pg.evaluate(FIT_JS)
        check(f'{label}: title high scores: 10 rows, worst-case names/scores fit, the card is inside the screen, nothing clipped', f['nrows'] == 10 and f['inside'] and f['rowsFit'] and f['clip'] == 0 and f['btnOK'], f)
        await pg.evaluate("closeGameOverChoices(); document.getElementById('scoreOverlay').style.display='none'")
        await pg.evaluate(RUN, ['Player05', 'kurumi', 1000, 9]); await pg.wait_for_timeout(500); f2 = await pg.evaluate(FIT_JS)
        check(f'{label}: game-over card (score boxes + callout + 10 rows + buttons) fits on screen', f2['nrows'] >= 10 and f2['inside'] and f2['rowsFit'] and f2['clip'] == 0 and f2['btnOK'], f2)
        if SHOTS and w in (1920, 1280, 844, 390): await pg.screenshot(path=os.path.join(SHOTS, '_fit_%dx%d.png' % (w, h)))
        if w >= 1280: check(f'{label}: all six columns (# player maid score bits reached) are shown; portraits are at least 32 px on screen', f2['cols'] == 6 and f2['iconPx'] >= 32, f2)
        elif w < 360: check(f'{label}: too narrow for the full table: the REACHED column is dropped, name + maid icon and name + score + bits stay and fit', f2['cols'] == 5 and f2['nrows'] >= 10 and f2['rowsFit'] and f2['clip'] == 0, f2)
        else: check(f'{label}: small screen keeps name, maid icon+name, score and bits (nothing dropped here: the card is scaled to the width; REACHED is only dropped when the screen is too narrow)', f2['cols'] in (5, 6), f2)
        check(f'no page errors ({label})', not errs, errs[:2]); await ctx.close()

async def main():
    test_server(); test_migration(); test_compat_servers()
    static = subprocess.Popen(['python3', '-m', 'http.server', str(STATIC), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); PROCS.append(static)
    if os.path.exists(os.path.join(OLD_BUILD, 'index.html')):
        PROCS.append(subprocess.Popen(['python3', '-m', 'http.server', str(OLDSTATIC), '--bind', '127.0.0.1'], cwd=OLD_BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    lb = start_server(LB, os.path.join(TMP, 'lb')); lbold = start_server(LBOLD, os.path.join(TMP, 'lbold'), js=OLD_SERVER_JS)
    time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            ctx, pg, _ = await new_player(b); check('build version 20261215p2', await pg.evaluate("BUILD_VER") == '20261215p2'); await ctx.close()
            for t in (test_local_rules, test_new_best_card, test_migration_local, test_maid_column, test_rename_local, test_server_client, test_offline_queue, test_old_server_new_client, test_old_client_new_server, test_fit):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran', False, repr(e)[:400])
            await b.close()
    finally:
        for q in PROCS:
            if q.poll() is None: q.terminate()
        shutil.rmtree(TMP, ignore_errors=True)
    f = [r for r in RES if not r[1]]
    print(f'\n{len(RES)-len(f)} passed, {len(f)} failed'); sys.exit(1 if f else 0)
if __name__ == '__main__': asyncio.run(main())
