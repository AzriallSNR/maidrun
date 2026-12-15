# Round 20 tests: the shared home-LAN leaderboard (server/leaderboard + the game's remote leaderboard client).
# usage: test_round20.py [base_port] [build_dir]      ports used: base .. base+16 (default 8870; never 8790/8791)
#   MAIDRUN_SERVER_JS=...  path to server.js        MAIDRUN_APPIMAGE=...  AppImage for the packaged-app check (skipped when none is found)
import asyncio, glob, json, os, shutil, signal, socket, subprocess, sys, tempfile, time
import http.client
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = int(sys.argv[1]) if len(sys.argv) > 1 else 8870
BUILD = sys.argv[2] if len(sys.argv) > 2 else '/workspace/sonic/maidrun-build-d2d3d6d7/game'
def find_server():
    for c in (os.environ.get('MAIDRUN_SERVER_JS'), os.path.join(HERE, '..', '..', 'server', 'leaderboard', 'server.js'), '/workspace/sonic/maidrun-build-d2d3d6d7/server/leaderboard/server.js'):
        if c and os.path.exists(c): return os.path.abspath(c)
    raise SystemExit('server.js not found')
SERVER_JS = find_server()
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail) if detail != '' else ''), flush=True)

# ---------------------------------------------------------------- server helpers
PROCS = []
TMP = tempfile.mkdtemp(prefix='r20-')
def start_server(port, data, host='127.0.0.1', **env):
    e = dict(os.environ, PORT=str(port), HOST=host, DATA_DIR=data, QUIET='1'); e.update({k: str(v) for k, v in env.items()})
    p = subprocess.Popen(['node', SERVER_JS], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); PROCS.append(p)
    for _ in range(60):
        if p.poll() is not None: return p
        try:
            if req('GET', port, '/api/health', host=host if host != '0.0.0.0' else '127.0.0.1')[0] in (200, 403): return p
        except Exception: pass
        time.sleep(0.1)
    return p
def stop_server(p):
    if p.poll() is None: p.send_signal(signal.SIGTERM)
    try: p.wait(5)
    except Exception: p.kill()
def req(method, port, path, body=None, headers=None, host='127.0.0.1', raw=False):
    c = http.client.HTTPConnection(host, port, timeout=5)
    h = dict(headers or {})
    if body is not None and not isinstance(body, (bytes, str)): body = json.dumps(body); h.setdefault('Content-Type', 'application/json')
    c.request(method, path, body=body, headers=h); r = c.getresponse(); data = r.read(); hd = {k.lower(): v for k, v in r.getheaders()}; c.close()
    try: j = json.loads(data) if data and not raw else None
    except Exception: j = None
    return r.status, hd, j
def rec(id, name='Tester', score=1000, **kw):
    r = {'v': 2, 'id': id, 'name': name, 'score': score, 'bits': 10, 'dist': 100, 'mode': 'endless', 'level': 0, 'retries': 0, 'build': '20261213g', 'ts': int(time.time() * 1000)}
    r.update(kw); return r
def top(port, **q):
    qs = '&'.join(f'{k}={v}' for k, v in q.items()); return req('GET', port, '/api/scores' + ('?' + qs if qs else ''))[2]
def lan_ip():
    try:
        for ip in subprocess.check_output(['hostname', '-I'], text=True).split():
            if ip.startswith(('10.', '192.168.')) or (ip.startswith('172.') and 16 <= int(ip.split('.')[1]) <= 31): return ip
    except Exception: pass
    return None

def test_server():
    P = BASE; D = os.path.join(TMP, 'srv'); RL = dict(RATE_POST_PER_MIN=5000, RATE_GET_PER_MIN=5000); p = start_server(P, D, **RL)
    s, h, j = req('GET', P, '/api/health')
    check('health: 200 ok, name, version, record count', s == 200 and j['ok'] and j['name'] == 'maidrun-leaderboard' and j['records'] == 0 and j['version'], j)
    s, h, j = req('POST', P, '/api/scores', rec('aaaa0001', 'Sam', 1200))
    check('valid submit -> 201 created', s == 201 and j['status'] == 'created' and j['id'] == 'aaaa0001', (s, j))
    s, h, j = req('POST', P, '/api/scores', rec('aaaa0001', 'Sam', 1200))
    t = top(P)
    check('dedupe by id: same record again -> 200 duplicate, still one row', s == 200 and j['status'] == 'duplicate' and t['total'] == 1, (s, j, t['total']))
    s, h, j = req('POST', P, '/api/scores', rec('aaaa0001', 'Sam', 1500, retries=1))
    t = top(P)
    check('same id with a higher score (Retry folder) replaces the row', j['status'] == 'updated' and t['total'] == 1 and t['scores'][0]['score'] == 1500 and t['scores'][0]['retries'] == 1, j)
    s, h, j = req('POST', P, '/api/scores', rec('aaaa0001', 'Sam', 900))
    check('same id with a lower score is ignored', j['status'] == 'duplicate' and top(P)['scores'][0]['score'] == 1500, j)
    s, h, j = req('POST', P, '/api/scores', rec('aaaa0001', 'Samantha', 1500, retries=1))
    check('same id, same score, new name = rename', j['status'] == 'renamed' and top(P)['scores'][0]['name'] == 'Samantha', j)
    # invalid records: each must be 400 and nothing may be stored
    ok_ts = int(time.time() * 1000)
    bad = {
      'no id': {k: v for k, v in rec('x').items() if k != 'id'}, 'id too short': rec('ab'), 'id bad chars': rec('abc def!'), 'id too long': rec('a' * 65),
      'name 17 chars': rec('bad00001', 'A' * 17), 'name empty': rec('bad00002', ''), 'name only markup': rec('bad00003', '<><>'), 'name number': rec('bad00004', 12),
      'score negative': rec('bad00005', 'N', -1), 'score float': rec('bad00006', 'N', 12.5), 'score string': rec('bad00007', 'N', '99'), 'score huge': rec('bad00008', 'N', 10**12),
      'score NaN-ish null': rec('bad00009', 'N', None), 'bits negative': rec('bad00010', bits=-5), 'dist huge': rec('bad00011', dist=10**9),
      'mode bad': rec('bad00012', mode='hard'), 'level 99': rec('bad00013', level=99), 'retries negative': rec('bad00014', retries=-1),
      'v 1': rec('bad00015', v=1), 'v missing': {k: v for k, v in rec('bad00016').items() if k != 'v'}, 'ts 0': rec('bad00017', ts=0), 'ts far future': rec('bad00018', ts=ok_ts + 30 * 86400000),
      'build with spaces': rec('bad00019', build='a b c'), 'run with quotes': rec('bad00020', run='"><x'),
    }
    fails = {}
    for k, r in bad.items():
        s, h, j = req('POST', P, '/api/scores', r)
        if s != 400 or j.get('ok') is not False or not j.get('error'): fails[k] = (s, j)
    check(f'invalid records rejected with 400 and a reason ({len(bad)} kinds)', not fails, fails)
    s1 = req('POST', P, '/api/scores', '{nope', {'Content-Type': 'application/json'})[0]
    s2 = req('POST', P, '/api/scores', '[1,2]', {'Content-Type': 'application/json'})[0]
    s3 = req('POST', P, '/api/scores', 'null', {'Content-Type': 'application/json'})[0]
    s4 = req('POST', P, '/api/scores', json.dumps(rec('bad00030')), {'Content-Type': 'application/xml'})[0]
    s5 = req('POST', P, '/api/scores', json.dumps(rec('bad00031', 'X' * 6000)), {'Content-Type': 'application/json'})[0]
    check('garbage bodies: bad JSON 400, array 400, null 400, wrong content-type 415, oversize 413', [s1, s2, s3, s4, s5] == [400, 400, 400, 415, 413], [s1, s2, s3, s4, s5])
    check('nothing invalid was stored', top(P)['total'] == 1, top(P)['total'])
    s, h, j = req('POST', P, '/api/scores', rec('ctl00001', 'Bo\x07b<i>', 300))
    check('control characters and <> are stripped from a name', s == 201 and [r['name'] for r in top(P)['scores'] if r['id'] == 'ctl00001'] == ['Bobi'], j)
    check('unicode name within 16 characters is accepted', req('POST', P, '/api/scores', rec('uni00001', 'Zo\u00eb \u2605 \u30de\u30b9\u30bf\u30fc', 10))[0] == 201)
    check('unknown extra fields are not stored', (lambda j: 'evil' not in json.dumps(top(P)))(req('POST', P, '/api/scores', dict(rec('ext00001', 'E', 5), evil='<script>'))))
    check('wrong methods: PUT/DELETE on scores -> 405, unknown path -> 404, POST health -> 405',
          [req('PUT', P, '/api/scores', '{}')[0], req('DELETE', P, '/api/scores')[0], req('GET', P, '/nope')[0], req('POST', P, '/api/health', '{}')[0]] == [405, 405, 404, 405])
    # ordering: score desc, then bits desc, then older first
    now = int(time.time() * 1000)
    for i, (sc, bits, mode) in enumerate([(500, 1, 'folders'), (500, 9, 'folders'), (500, 9, 'endless'), (9000, 0, 'endless'), (2500, 3, 'folders'), (700, 2, 'endless'), (1, 1, 'endless')]):
        req('POST', P, '/api/scores', rec(f'ord{i:05d}', f'P{i}', sc, bits=bits, mode=mode, ts=now - 1000 + i))
    allr = top(P, limit=100)['scores']
    key = [(-r['score'], r['ts']) for r in allr]       # round 23: ties go to whoever got the score first (bits no longer break ties)
    check('top-N is ordered best first (score, then oldest)', key == sorted(key) and allr[0]['score'] == 9000, [(r['name'], r['score'], r['bits']) for r in allr[:6]])
    t3 = top(P, limit=3)
    check('limit=3 returns exactly the 3 best', t3['count'] == 3 and [r['score'] for r in t3['scores']] == [r['score'] for r in allr[:3]], t3['count'])
    check('default limit is 10 and limit is capped at 100', len(top(P)['scores']) == min(10, len(allr)) and top(P, limit=100000)['count'] <= 100)
    tf = top(P, mode='folders'); te = top(P, mode='endless')
    check('mode filter: only that mode, both modes add up', tf['scores'] and all(r['mode'] == 'folders' for r in tf['scores']) and all(r['mode'] == 'endless' for r in te['scores']) and tf['total'] + te['total'] == len(allr), (tf['total'], te['total'], len(allr)))
    check('bad limit / mode -> 400', [req('GET', P, '/api/scores?limit=0')[0], req('GET', P, '/api/scores?limit=abc')[0], req('GET', P, '/api/scores?limit=-3')[0], req('GET', P, '/api/scores?mode=nightmare')[0]] == [400] * 4)
    # CORS
    s, h, j = req('GET', P, '/api/scores', headers={'Origin': 'null'})
    check('CORS: GET carries Access-Control-Allow-Origin', h.get('access-control-allow-origin') == '*', h.get('access-control-allow-origin'))
    s, h, _ = req('OPTIONS', P, '/api/scores', headers={'Origin': 'null', 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type', 'Access-Control-Request-Private-Network': 'true'})
    check('CORS: preflight 204 allows POST, Content-Type, private network', s == 204 and 'POST' in h['access-control-allow-methods'] and 'content-type' in h['access-control-allow-headers'].lower() and h.get('access-control-allow-private-network') == 'true' and h['access-control-allow-origin'] == '*', (s, h))
    s, h, _ = req('POST', P, '/api/scores', rec('bad99999', score=-4))
    check('CORS headers are on error replies too (a browser must be able to read a 400)', s == 400 and h.get('access-control-allow-origin') == '*')
    s, h, _ = req('GET', P, '/api/health'); check('CORS on health', h.get('access-control-allow-origin') == '*')
    # persistence + atomic file
    n_before = top(P, limit=100)['total']; snap = json.dumps(top(P, limit=100)['scores'], sort_keys=True)
    f = os.path.join(D, 'scores.json')
    check('data file exists, is complete JSON, no temp files left', os.path.exists(f) and len(json.load(open(f))['records']) == n_before and not [x for x in os.listdir(D) if '.tmp' in x], os.listdir(D))
    check('previous generation kept as scores.json.bak', os.path.exists(f + '.bak'))
    stop_server(p); p = start_server(P, D, **RL)
    check('persistence: same scores after a restart', json.dumps(top(P, limit=100)['scores'], sort_keys=True) == snap and top(P)['total'] == n_before, top(P)['total'])
    req('POST', P, '/api/scores', rec('after001', 'After', 77)); stop_server(p); p = start_server(P, D, **RL)
    check('persistence: a score filed after the restart survives the next one', any(r['id'] == 'after001' for r in top(P, limit=100)['scores']))
    # damaged file -> falls back to .bak; both damaged -> refuses to start and does not overwrite
    stop_server(p); open(f, 'w').write('{"records": [tru'); p = start_server(P, D)
    check('damaged scores.json: starts from scores.json.bak', p.poll() is None and top(P)['total'] >= 1, top(P)['total'] if p.poll() is None else 'exited')
    stop_server(p); open(f, 'w').write('garbage'); open(f + '.bak', 'w').write('garbage2'); p = start_server(P, D); time.sleep(0.5)
    check('both files damaged: refuses to start (exit 1) and leaves them alone', p.poll() == 1 and open(f).read() == 'garbage' and open(f + '.bak').read() == 'garbage2', p.poll())
    shutil.rmtree(D, ignore_errors=True)

def test_server_limits():
    P = BASE + 1; D = os.path.join(TMP, 'rate'); p = start_server(P, D, RATE_POST_PER_MIN=5, RATE_GET_PER_MIN=6)
    codes = [req('POST', P, '/api/scores', rec(f'rate{i:04d}', f'R{i}', i + 1))[0] for i in range(8)]       # round 23: one row per player, so 8 different players
    check('rate limit: 5 POSTs per minute per IP, then 429', codes == [201] * 5 + [429] * 3, codes)
    s, h, j = req('POST', P, '/api/scores', rec('rate9999', 'R', 5))
    check('429 has Retry-After and CORS headers', s == 429 and int(h.get('retry-after', 0)) >= 1 and h.get('access-control-allow-origin') == '*', h)
    g = [req('GET', P, '/api/scores')[0] for _ in range(8)]
    check('GET has its own bucket (6 per minute here)', g == [200] * 6 + [429] * 2, g)
    check('health checks are never rate limited', all(req('GET', P, '/api/health')[0] == 200 for _ in range(15)))
    stop_server(p)
    # record cap: only the best N are kept
    P = BASE + 2; D = os.path.join(TMP, 'cap'); p = start_server(P, D, MAX_RECORDS=5)
    for i in range(9): req('POST', P, '/api/scores', rec(f'cap{i:05d}', f'C{i}', (i + 1) * 100))
    t = top(P, limit=100)
    check('size cap: MAX_RECORDS=5 keeps only the best 5', t['total'] == 5 and [r['score'] for r in t['scores']] == [900, 800, 700, 600, 500], [r['score'] for r in t['scores']])
    s, h, j = req('POST', P, '/api/scores', rec('cap99999', 'Low', 1))
    check('a record below the cut is accepted but not kept', top(P, limit=100)['total'] == 5 and all(r['id'] != 'cap99999' for r in top(P, limit=100)['scores']), (s, j))
    stop_server(p)
    # file cap: writes that would exceed it fail cleanly and change nothing
    P = BASE + 3; D = os.path.join(TMP, 'bytes'); p = start_server(P, D, MAX_FILE_BYTES=1500)
    codes = []
    for i in range(12): codes.append(req('POST', P, '/api/scores', rec(f'big{i:05d}', f'B{i}', i + 1))[0])
    f = os.path.join(D, 'scores.json'); sz = os.path.getsize(f); tot = top(P, limit=100)['total']
    check('file cap: once full, saving fails with 500 and the file stays valid and under the cap', 500 in codes and sz <= 1500 and len(json.load(open(f))['records']) == tot and tot == codes.count(201), (codes, sz, tot))
    stop_server(p)
    # LAN only
    P = BASE + 4; D = os.path.join(TMP, 'lan'); p = start_server(P, D)
    check('LAN_ALLOW=private (default): loopback client is accepted', req('GET', P, '/api/health')[0] == 200); stop_server(p)
    p = start_server(P, D, LAN_ALLOW='10.99.0.0/16')
    s, h, j = req('GET', P, '/api/scores'); s2 = req('POST', P, '/api/scores', rec('lan00001'))[0]; s3 = req('GET', P, '/api/health')[0]
    check('a client outside LAN_ALLOW gets 403 on everything (scores, submit, health)', (s, s2, s3) == (403, 403, 403), (s, s2, s3)); stop_server(p)
    p = start_server(P, D, LAN_ALLOW='127.0.0.0/8,192.168.50.0/24')
    check('LAN_ALLOW CIDR list including the client works', req('GET', P, '/api/health')[0] == 200); stop_server(p)
    p = start_server(P, D, LAN_ALLOW='any'); check('LAN_ALLOW=any accepts', req('GET', P, '/api/health')[0] == 200); stop_server(p)
    out = subprocess.run(['node', '-e', "const s=require(process.argv[1]);const t=['10.1.2.3','172.16.0.1','172.31.255.1','192.168.50.11','127.0.0.1','169.254.1.1','::1','fd12::1','fe80::1','::ffff:192.168.1.5'],f=['8.8.8.8','172.32.0.1','172.15.0.1','100.64.1.1','192.169.0.1','1.1.1.1','2001:db8::1','::ffff:8.8.8.8'];console.log(JSON.stringify([t.every(s.lanOk),f.some(s.lanOk)]))", SERVER_JS], capture_output=True, text=True, env=dict(os.environ, QUIET='1'))
    check('private-range check: RFC1918/loopback/link-local/ULA pass; public, 172.32, 100.64, 8.8.8.8 and mapped public are refused', out.stdout.strip() == '[true,false]', out.stdout + out.stderr)

# ---------------------------------------------------------------- browser
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
STATIC = BASE + 5; LB = BASE + 6; LB2 = BASE + 7
def url(port, host='127.0.0.1'): return f'http://{host}:{port}'
async def new_player(b, name, server=None, mode='endless', extra='', seed=None, origin=None):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720}); pg = await ctx.new_page(); errs = []; reqs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('request', lambda r: reqs.append(r.url))
    init = f"localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunMode','{mode}');"
    if name: init += f"localStorage.setItem('maidrunPlayer',{json.dumps(name)});"
    if server: init += f"localStorage.setItem('maidrunServer',{json.dumps(server)});"
    if seed: init += f"if(!localStorage.getItem('sonicScores')) localStorage.setItem('sonicScores',{json.dumps(json.dumps(seed))});"
    await pg.add_init_script(init + extra)
    await pg.goto(origin or url(STATIC) + '/'); await pg.wait_for_timeout(400)
    return ctx, pg, errs, reqs
async def wait_for(pg, expr, ms=6000, step=150):
    t = time.time()
    while (time.time() - t) * 1000 < ms:
        try:
            if await pg.evaluate(expr): return True
        except Exception: pass
        await pg.wait_for_timeout(step)
    return False
async def start_game(pg):
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2300)
SUBMIT = "async (a) => { const r = Leaderboard.makeRecord(a.name, {score:a.score, bits:a.bits||5, dist:a.dist||50, mode:a.mode||'endless', level:a.level||0, retries:0, run:a.run||''}); Leaderboard.submit(r); return r.id; }"
async def names_in_table(pg):
    return await pg.evaluate("[...document.querySelectorAll('#leaderboardList .lbRow:not(.lbHead)')].map(r => r.children[1].textContent.replace(/\\s*\\u21BA/, '').trim())")

async def test_settings_ui(b):
    ctx, pg, errs, reqs = await new_player(b, 'Setter')
    check('default: no server set -> LOCAL, chip says LOCAL', await pg.evaluate("[Leaderboard.status().key, Leaderboard.serverUrl(), localStorage.getItem('maidrunServer')]") == ['local', '', None])
    await pg.keyboard.press('s'); await pg.wait_for_timeout(150)
    st = await pg.evaluate("[document.getElementById('serverOverlay').style.display, document.activeElement && document.activeElement.id, gameState]")
    check('title: S opens the server settings box with the input focused', st == ['block', 'serverInput', 'title'], st)
    await pg.screenshot(path=os.path.join(SHOTS, 'r20_settings_open.png')) if SHOTS else None
    await pg.keyboard.type('nss ss'); await pg.wait_for_timeout(100)
    check('typing in the box does not reach the game (still on title, text arrived)', await pg.evaluate("[gameState, document.getElementById('serverInput').value]") == ['title', 'nss ss'])
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(150)
    st = await pg.evaluate("[document.getElementById('serverOverlay').style.display, document.getElementById('serverMsg').textContent, localStorage.getItem('maidrunServer')]")
    # 'nss ss' is an invalid host (space) -> error, stays open, nothing saved
    check('invalid address: error shown, box stays open, nothing saved', st[0] == 'block' and st[2] is None and len(st[1]) > 5, st)
    await pg.fill('#serverInput', 'ftp://example.com'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(100)
    check('non-http scheme is refused', await pg.evaluate("[document.getElementById('serverOverlay').style.display, localStorage.getItem('maidrunServer')]") == ['block', None])
    await pg.click('#serverHome'); await pg.wait_for_timeout(100)
    check('"use the home server" fills http://192.168.50.11:8787', await pg.input_value('#serverInput') == 'http://192.168.50.11:8787')
    await pg.fill('#serverInput', f'127.0.0.1:{LB}/some/path?x=1'); await pg.click('#serverTest'); await pg.wait_for_timeout(1200)
    msg = await pg.inner_text('#serverMsg')
    check('Test: reaches the running server and says Connected', msg.startswith('Connected') and 'scores' in msg, msg)
    await pg.fill('#serverInput', f'http://127.0.0.1:{BASE + 15}'); await pg.click('#serverTest'); await pg.wait_for_timeout(1500)
    msg = await pg.inner_text('#serverMsg'); check('Test: a dead address says it could not reach it', msg.startswith('Could not reach'), msg)
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
    check('Escape cancels: box closed, nothing saved', await pg.evaluate("[document.getElementById('serverOverlay').style.display, localStorage.getItem('maidrunServer'), gameState]") == ['none', None, 'title'])
    await pg.keyboard.press('s'); await pg.fill('#serverInput', f'127.0.0.1:{LB}/some/path?x=1'); await pg.click('#serverSave'); await pg.wait_for_timeout(1200)
    st = await pg.evaluate("[document.getElementById('serverOverlay').style.display, localStorage.getItem('maidrunServer'), Leaderboard.status().key, gameState]")
    check('Save normalises host:port/path to http://host:port, closes, goes ONLINE', st == ['none', url(LB), 'online', 'title'], st)
    await pg.keyboard.press('s'); await pg.wait_for_timeout(100)
    await pg.focus('#serverSave'); await pg.keyboard.press('Space'); await pg.wait_for_timeout(150)
    check('Space/Enter on a focused settings button never starts the game', await pg.evaluate("gameState") == 'title')
    await pg.keyboard.press('Escape')
    await pg.keyboard.press('s'); await pg.click('#serverLocal'); await pg.click('#serverSave'); await pg.wait_for_timeout(200)
    st = await pg.evaluate("[localStorage.getItem('maidrunServer'), Leaderboard.status().key, !!Leaderboard.remote]")
    check('"local only (clear)" + Save goes back to LOCAL', st == [None, 'local', False], st)
    await pg.evaluate("titlePointer(20, 16)"); await pg.wait_for_timeout(100)
    check('clicking the SCORES chip (top left of the title) opens the settings', await pg.evaluate("document.getElementById('serverOverlay').style.display") == 'block')
    check('no page errors (settings)', not errs, errs[:2]); await ctx.close()

async def test_two_players(b):
    A = await new_player(b, 'Alice', url(LB)); B = await new_player(b, 'Bob', url(LB))
    a, bb = A[1], B[1]
    check('both devices come up ONLINE', await wait_for(a, "Leaderboard.status().key==='online'") and await wait_for(bb, "Leaderboard.status().key==='online'"))
    ida = await a.evaluate(SUBMIT, {'name': 'Alice', 'score': 4200, 'bits': 21}); await wait_for(a, "Leaderboard.pending()===0")
    idb = await bb.evaluate(SUBMIT, {'name': 'Bob', 'score': 6100, 'bits': 30, 'mode': 'folders', 'level': 3}); await wait_for(bb, "Leaderboard.pending()===0")
    await a.evaluate("Leaderboard.refresh()"); await bb.evaluate("Leaderboard.refresh()")
    na = await a.evaluate("Leaderboard.top(10).map(r=>r.name)"); nb = await bb.evaluate("Leaderboard.top(10).map(r=>r.name)")
    check('two players, separate localStorage: each sees the other on the shared list', 'Bob' in na and 'Alice' in na and 'Alice' in nb and 'Bob' in nb and na == nb, (na, nb))
    check('shared order is by score (Bob 6100 above Alice 4200)', na.index('Bob') < na.index('Alice'), na)
    ls = await a.evaluate("JSON.parse(localStorage.getItem('sonicScores')||'[]').map(r=>r.name)")
    check('Alice\'s own storage only has her run (Bob arrives via the server)', ls == ['Alice'], ls)
    await a.evaluate("viewHighScores()"); await a.wait_for_timeout(1500)
    rows = await names_in_table(a); chip = await a.evaluate("[document.getElementById('lbStatusChip').textContent, document.getElementById('lbStatusChip').dataset.state]")
    check('leaderboard view lists both players and shows the ONLINE chip', rows[:2] == ['Bob', 'Alice'] and chip == ['ONLINE', 'online'], (rows, chip))
    await a.screenshot(path=os.path.join(SHOTS, 'r20_leaderboard_shared_alice.png')) if SHOTS else None
    await bb.evaluate("viewHighScores()"); await bb.wait_for_timeout(1500)
    await bb.screenshot(path=os.path.join(SHOTS, 'r20_leaderboard_shared_bob.png')) if SHOTS else None
    # a third device that never played still sees them, and the server holds exactly the two records
    C = await new_player(b, None, url(LB)); await wait_for(C[1], "Leaderboard.status().key==='online'")
    nc = await C[1].evaluate("Leaderboard.top(10).map(r=>r.name)"); check('a fresh device sees the shared list straight away', nc[:2] == ['Bob', 'Alice'], nc)
    srv = [r['id'] for r in top(LB, limit=100)['scores']]; check('server holds each run once', srv.count(ida) == 1 and srv.count(idb) == 1, srv)
    # rename after filing: the server row follows
    await a.evaluate("(id) => Leaderboard.rename(id, 'Alicia')", ida); await wait_for(a, "Leaderboard.pending()===0"); await a.wait_for_timeout(300)
    check('renaming a filed run renames the shared row', [r['name'] for r in top(LB, limit=100)['scores'] if r['id'] == ida] == ['Alicia'], top(LB)['scores'][:3])
    # Retry-folder style: same run id re-filed with a higher score updates, lower does not
    rid = 'runretry1'
    await a.evaluate(SUBMIT, {'name': 'Retrier', 'score': 1000, 'mode': 'folders', 'level': 2, 'run': rid}); await wait_for(a, "Leaderboard.pending()===0")
    await a.evaluate(SUBMIT, {'name': 'Retrier', 'score': 3000, 'mode': 'folders', 'level': 2, 'run': rid}); await wait_for(a, "Leaderboard.pending()===0")
    await a.evaluate(SUBMIT, {'name': 'Retrier', 'score': 2000, 'mode': 'folders', 'level': 2, 'run': rid}); await wait_for(a, "Leaderboard.pending()===0")
    rows = [r for r in top(LB, limit=100)['scores'] if r['run'] == rid]
    check('Retry folder: one shared row per run, keeps the best score', len(rows) == 1 and rows[0]['score'] == 3000, rows)
    for x in (A, B, C): check('no page errors (' + str(await x[1].evaluate("getPlayerName()")) + ')', not x[2], x[2][:2]); await x[0].close()

async def test_real_runs(b):
    for mode in ('endless', 'folders'):
        ctx, pg, errs, reqs = await new_player(b, 'Runner' + mode[:1], url(LB), mode=mode)
        await wait_for(pg, "Leaderboard.status().key==='online'"); await start_game(pg)
        await pg.evaluate("() => { window.requestAnimationFrame = () => 0; bitsTotal = 12; endRunScreen(2345); }")
        await wait_for(pg, "Leaderboard.pending()===0"); await pg.wait_for_timeout(400)
        rid = await pg.evaluate("lastRun.id"); row = [r for r in top(LB, limit=100)['scores'] if r['id'] == rid]
        check(f'a real {mode} game-over record passes the server validation and is filed', len(row) == 1 and row[0]['mode'] == mode and row[0]['score'] == 2345 and row[0]['bits'] == 12, row)
        chip = await pg.evaluate("document.getElementById('lbStatusChip').dataset.state"); rows = await names_in_table(pg)
        check(f'{mode}: game-over card shows the run in the shared list, status ONLINE', chip == 'online' and ('Runner' + mode[:1]) in rows, (chip, rows[:4]))
        check(f'no page errors ({mode} run)', not errs, errs[:2]); await ctx.close()

async def test_offline_queue(b):
    d = os.path.join(TMP, 'offq'); dead = BASE + 8
    ctx, pg, errs, reqs = await new_player(b, 'Queue', url(dead))
    await wait_for(pg, "Leaderboard.status().key==='offline'", 5000)
    t0 = time.time(); await pg.evaluate(SUBMIT, {'name': 'Queue', 'score': 800}); await pg.evaluate(SUBMIT, {'name': 'Queue', 'score': 900})
    check('nothing is online: status OFFLINE; round 23: only the best run of a player waits in the queue (queued 1)', await wait_for(pg, "Leaderboard.status().text==='OFFLINE (queued 1)'", 5000), await pg.evaluate("Leaderboard.status().text"))
    await pg.evaluate("viewHighScores()"); await pg.wait_for_timeout(300)
    chip = await pg.evaluate("[document.getElementById('lbStatusChip').textContent, document.getElementById('lbStatusChip').dataset.state]"); rows = await names_in_table(pg)
    check('offline leaderboard view: chip OFFLINE (queued 1), local runs still listed', chip == ['OFFLINE (queued 1)', 'offline'] and len(rows) >= 1, (chip, rows))
    await pg.screenshot(path=os.path.join(SHOTS, 'r20_status_offline_leaderboard.png')) if SHOTS else None
    await pg.evaluate("closeGameOverChoices && 0; document.getElementById('scoreOverlay').style.display='none'")
    check('queue is persisted in localStorage (survives a reload)', await pg.evaluate("JSON.parse(localStorage.getItem('maidrunScoreQueue')).length") == 1)
    await pg.reload(); await pg.wait_for_timeout(600)
    check('after a reload the best run is still queued', await pg.evaluate("Leaderboard.pending()") == 1)
    await pg.screenshot(path=os.path.join(SHOTS, 'r20_status_offline_title.png')) if SHOTS else None
    p = start_server(dead, d)                                    # the server "comes up"
    ok = await wait_for(pg, "Leaderboard.pending()===0 && Leaderboard.status().key==='online'", 30000, 500)
    got = sorted(r['score'] for r in top(dead, limit=100)['scores'])
    check('server comes up: the queue flushes by itself (periodic retry) and the best run arrives', ok and got == [900], (ok, got))
    check('after the flush the chip is ONLINE with an empty queue', await pg.evaluate("[Leaderboard.status().text, Leaderboard.pending()]") == ['ONLINE', 0])
    stop_server(p); shutil.rmtree(d, ignore_errors=True)
    # the 'online' browser event flushes at once too
    await pg.evaluate(SUBMIT, {'name': 'Queue', 'score': 950}); await wait_for(pg, "Leaderboard.status().key==='offline'", 6000)
    p = start_server(dead, d); await pg.evaluate("window.dispatchEvent(new Event('online'))")
    check('browser "online" event flushes immediately', await wait_for(pg, "Leaderboard.pending()===0", 6000) and [r['score'] for r in top(dead, limit=100)['scores']] == [950])
    # a record the server refuses is dropped from the queue, not retried forever
    await pg.evaluate("() => { const r = Leaderboard.makeRecord('', {score: 5}); r.name = ''; r.id = 'refused01'; Leaderboard._enqueue(r); Leaderboard.flush(); }")
    ok = await wait_for(pg, "Leaderboard.pending()===0 && Leaderboard.rejected===1", 5000)
    check('a record the server rejects (400) is dropped from the queue and counted, not retried forever', ok and top(dead)['total'] == 1, await pg.evaluate("[Leaderboard.pending(), Leaderboard.rejected]"))
    # ONLINE shows the shared list, OFFLINE adds this device's own history
    await pg.evaluate("localStorage.setItem('sonicScores', JSON.stringify([{v:2,id:'oldlocal1',name:'OldLocal',score:77,bits:1,dist:1,level:0,mode:'endless',build:'x',ts:1}].concat(JSON.parse(localStorage.getItem('sonicScores')||'[]'))))")
    on = await pg.evaluate("Leaderboard.all().map(r=>r.name)"); stop_server(p); await pg.evaluate("Leaderboard.refresh()")
    off = await pg.evaluate("Leaderboard.all().map(r=>r.name)")
    check('ONLINE lists the shared runs only; OFFLINE adds this device\'s older local runs', 'OldLocal' not in on and 'OldLocal' in off, (on, off))
    check('no page errors (offline queue)', not errs, errs[:2])
    # LOCAL: nothing but the game's own files is requested
    await ctx.close(); shutil.rmtree(d, ignore_errors=True)
    ctx, pg, errs, reqs = await new_player(b, 'Solo'); await pg.evaluate(SUBMIT, {'name': 'Solo', 'score': 123}); await pg.wait_for_timeout(1500)
    foreign = [u for u in reqs if not u.startswith(url(STATIC))]
    check('LOCAL (no server set): no request ever leaves the game origin, run kept locally', not foreign and await pg.evaluate("[Leaderboard.status().key, Leaderboard.pending(), Leaderboard.top(5).length]") == ['local', 0, 1], foreign)
    await ctx.close()

async def test_never_stalls(b):
    # a black-hole address: the submit call returns at once, the loop keeps its pace, the app falls back to OFFLINE within the short timeouts
    ctx, pg, errs, reqs = await new_player(b, 'Stall', 'http://10.255.255.1:8787')
    t0 = time.time(); r = await pg.evaluate("() => { const t = performance.now(); Leaderboard.submit(Leaderboard.makeRecord('Stall', {score: 10, bits:1, dist:1})); return performance.now() - t; }")
    check('submit() returns in under 50 ms even with an unreachable server', r < 50, round(r, 2))
    await start_game(pg); n0 = await pg.evaluate("worldClockMs"); await pg.wait_for_timeout(2000); n1 = await pg.evaluate("worldClockMs")
    check('the game keeps running while the request hangs (world clock advances ~2 s)', n1 - n0 > 1200, round(n1 - n0))
    ok = await wait_for(pg, "Leaderboard.status().key==='offline'", 7000)
    check('an unreachable server turns into OFFLINE within a few seconds (short timeouts)', ok and time.time() - t0 < 8, round(time.time() - t0, 1))
    await ctx.close()

async def test_file_origin(b, lan):
    # the page as file:// (Electron / opened from disk): origin is null, the request is cross-origin and must still work (CORS)
    ctx, pg, errs, reqs = await new_player(b, 'FileOrigin', url(LB), origin='file://' + os.path.join(BUILD, 'index.html'))
    ok = await wait_for(pg, "Leaderboard.status().key==='online'", 6000)
    check('file:// page (origin null) reaches the server: ONLINE', ok and (await pg.evaluate("location.protocol")) == 'file:', await pg.evaluate("[location.href, Leaderboard.status().key]"))
    await pg.evaluate(SUBMIT, {'name': 'FileOrigin', 'score': 3333}); await wait_for(pg, "Leaderboard.pending()===0")
    check('file:// page can POST a score', any(r['name'] == 'FileOrigin' for r in top(LB, limit=100)['scores']))
    check('no page errors (file://)', not errs, errs[:2]); await ctx.close()
    if lan:
        ctx, pg, errs, reqs = await new_player(b, 'LanIp', url(LB2, lan), origin='file://' + os.path.join(BUILD, 'index.html'))
        ok = await wait_for(pg, "Leaderboard.status().key==='online'", 6000)
        check(f'file:// page reaches the server by its LAN address {lan}:{LB2} (not loopback)', ok, await pg.evaluate("Leaderboard.status().key")); await ctx.close()

async def test_packaged(p, lan):
    app = os.environ.get('MAIDRUN_APPIMAGE') or next(iter(sorted(glob.glob('/workspace/sonic/r20-pack/*.AppImage') + glob.glob(os.path.join(HERE, '..', '..', 'release', '*.AppImage')), key=os.path.getmtime, reverse=True)), None)
    if not app or not shutil.which('xvfb-run') or not lan:
        check('packaged app check skipped (no AppImage / xvfb / LAN address)', True, 'skipped'); return
    d = os.path.join(TMP, 'pk'); srv = start_server(LB2, d, host='0.0.0.0'); port = BASE + 9
    # unpack the AppImage and start its AppRun directly (same app.asar; no FUSE needed, and APPIMAGE stays unset so the self-updater is off)
    xd = os.path.join(TMP, 'apx'); os.makedirs(xd); subprocess.run([app, '--appimage-extract'], cwd=xd, capture_output=True, timeout=120)
    env = {k: v for k, v in os.environ.items() if k != 'APPIMAGE'}
    proc = subprocess.Popen(['xvfb-run', '-a', os.path.join(xd, 'squashfs-root', 'AppRun'), '--no-sandbox', f'--remote-debugging-port={port}'], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        br = None
        for _ in range(60):
            try: br = await p.chromium.connect_over_cdp(f'http://127.0.0.1:{port}'); break
            except Exception: await asyncio.sleep(1)
        if not br: check('packaged AppImage starts and exposes its page', False, (proc.poll(), (proc.stdout.read(800) if proc.poll() is not None else b'')[:300])); return
        pg = None
        for _ in range(30):
            ps = [pp for c in br.contexts for pp in c.pages if 'index.html' in pp.url]
            if ps: pg = ps[0]; break
            await asyncio.sleep(1)
        check('packaged AppImage runs the game from its asar (file://)', pg is not None and pg.url.startswith('file://') and 'app.asar' in pg.url, pg.url if pg else None)
        if not pg: return
        await pg.evaluate(f"localStorage.setItem('maidrunPlayer','Packed'); localStorage.setItem('maidrunMode','endless'); localStorage.setItem('maidrunServer', {json.dumps(url(LB2, lan))})")
        await pg.reload(); await asyncio.sleep(1)
        ok = await wait_for(pg, "Leaderboard.status().key==='online'", 8000)
        check(f'packaged app reaches the LAN server at http://{lan}:{LB2}: ONLINE (no CSP / permission blocks it)', ok, await pg.evaluate("[Leaderboard.status().key, Leaderboard.serverUrl()]"))
        await pg.evaluate(SUBMIT, {'name': 'Packed', 'score': 5150, 'bits': 9}); await wait_for(pg, "Leaderboard.pending()===0", 6000)
        check('packaged app files a score on the server', any(r['name'] == 'Packed' and r['score'] == 5150 for r in top(LB2, limit=100)['scores']))
        if SHOTS:
            await pg.keyboard.press('s'); await asyncio.sleep(0.4); await pg.screenshot(path=os.path.join(SHOTS, 'r20_settings_packaged_app.png')); await pg.keyboard.press('Escape')
            await pg.evaluate("viewHighScores()"); await asyncio.sleep(1.2); await pg.screenshot(path=os.path.join(SHOTS, 'r20_leaderboard_shared_packaged_app.png'))
    finally:
        try: os.killpg(proc.pid, signal.SIGTERM)
        except Exception: pass
        try: await br.close()
        except Exception: pass
        time.sleep(1)
        try: os.killpg(proc.pid, signal.SIGKILL)
        except Exception: pass
        stop_server(srv)

SHOTS = os.environ.get('R20_SHOTS')
async def main():
    test_server(); test_server_limits()
    shutil.rmtree(os.path.join(TMP, 'lb'), ignore_errors=True)
    static = subprocess.Popen(['python3', '-m', 'http.server', str(STATIC), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); PROCS.append(static)
    lb = start_server(LB, os.path.join(TMP, 'lb')); lan = lan_ip()
    lb2 = start_server(LB2, os.path.join(TMP, 'lb2'), host='0.0.0.0') if lan else None
    time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            ctx, pg, _, _ = await new_player(b, 'V'); check('build version 20261215p2', await pg.evaluate("BUILD_VER") == '20261215p2'); await ctx.close()
            for t in (test_settings_ui, test_two_players, test_real_runs, test_offline_queue, test_never_stalls):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran', False, repr(e)[:300])
            try: await test_file_origin(b, lan)
            except Exception as e: check('test_file_origin ran', False, repr(e)[:300])
            await b.close()
            if lb2: stop_server(lb2)
            try: await test_packaged(p, lan)
            except Exception as e: check('test_packaged ran', False, repr(e)[:300])
    finally:
        for q in PROCS:
            if q.poll() is None: q.terminate()
        shutil.rmtree(TMP, ignore_errors=True)
    f = [r for r in RES if not r[1]]
    print(f'\n{len(RES)-len(f)} passed, {len(f)} failed')
    sys.exit(1 if f else 0)
if __name__ == '__main__':
    asyncio.run(main())
