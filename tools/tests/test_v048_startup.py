# v0.4.8 targeted tests: first-open name and "SHARE YOUR SCORES?" screens (SPEC-code-048-startup.md).
# Does NOT import intro_seen_shim.py (tests real first-open behaviour).
# usage: test_v048_startup.py [port]
import asyncio, json, os, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8941
LB_PORT = PORT + 1
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
SHOTS = os.environ.get('MAIDRUN_V048_SHOTS', '/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/work/v048-shots')
os.makedirs(SHOTS, exist_ok=True)
URL = f'http://127.0.0.1:{PORT}/'
LB_URL = f'http://127.0.0.1:{LB_PORT}'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')

RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:400] if detail != '' else ''), flush=True)

class MockLB:
    def __init__(self):
        self.scores = []
        self.requests = []
        self.up = True
        self.srv = None
        self.th = None

    def start(self):
        parent = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _cors(self):
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
                self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            def do_OPTIONS(self):
                self.send_response(204); self._cors(); self.end_headers()
            def do_GET(self):
                parent.requests.append(('GET', self.path))
                if not parent.up:
                    self.send_response(503); self._cors(); self.end_headers(); return
                if self.path.startswith('/api/health'):
                    body = json.dumps({'ok': True, 'name': 'maidrun-leaderboard', 'version': '1', 'records': len(parent.scores)}).encode()
                elif self.path.startswith('/api/scores'):
                    body = json.dumps({'scores': parent.scores}).encode()
                else:
                    self.send_response(404); self._cors(); self.end_headers(); return
                self.send_response(200); self._cors(); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)
            def do_POST(self):
                ln = int(self.headers.get('Content-Length') or 0)
                raw = self.rfile.read(ln)
                parent.requests.append(('POST', self.path, raw.decode('utf-8', 'replace')))
                if not parent.up:
                    self.send_response(503); self._cors(); self.end_headers(); return
                rec = json.loads(raw.decode('utf-8'))
                parent.scores = [s for s in parent.scores if s.get('id') != rec.get('id')]
                parent.scores.append(rec)
                body = json.dumps({'ok': True, 'id': rec.get('id')}).encode()
                self.send_response(201); self._cors(); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)
        self.srv = HTTPServer(('127.0.0.1', LB_PORT), H)
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def stop(self):
        if self.srv: self.srv.shutdown(); self.srv.server_close()

async def run_tests():
    lb = MockLB(); lb.start()
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '-d', BUILD],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errs = []
    try:
        await asyncio.sleep(0.5)
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])

            async def mk_ctx(w=960, h=540, touch=False, init=''):
                kw = dict(viewport={'width': w, 'height': h})
                if touch: kw.update(has_touch=True, is_mobile=True)
                ctx = await b.new_context(**kw)
                if init: await ctx.add_init_script(init)
                pg = await ctx.new_page()
                pg.on('pageerror', lambda e: errs.append(str(e)))
                return ctx, pg

            # 1. First open: Screen 1 + empty name + Screen 2 + desktop screenshots + NO sends zero requests
            lb.requests.clear()
            ctx, pg = await mk_ctx(960, 540, init="localStorage.setItem('maidrunIntroSeen','1');")
            await pg.goto(URL); await pg.wait_for_timeout(400)
            st = await pg.evaluate("[startScreenOpen, startScreenStep, document.getElementById('startOverlay').style.display]")
            check('first open shows Screen 1 (WHO\'S PLAYING?)', st == [True, 1, 'block'], st)
            await pg.screenshot(path=f'{SHOTS}/startup_screen1_desktop.png')

            # Game keys ignored while open
            await pg.keyboard.press('Space')
            check('game keys ignored while Screen 1 open', await pg.evaluate('gameState') == 'title')

            # Empty name refused
            await pg.click('#startNextBtn'); await pg.wait_for_timeout(100)
            err_txt = await pg.text_content('#startNameErr')
            check('empty name stays on Screen 1 with message', await pg.evaluate('startScreenStep') == 1 and 'Type a name to continue.' in (err_txt or ''), err_txt)

            # Enter name, press Enter -> Screen 2
            await pg.fill('#startNameInput', 'Alice')
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(150)
            check('Enter advances to Screen 2 with YES highlighted', await pg.evaluate('[startScreenStep, startShareSel]') == [2, 0])
            await pg.screenshot(path=f'{SHOTS}/startup_screen2_desktop.png')

            # Closed before answering -> asks again next time (maidrunStartAsked not set yet)
            check('maidrunStartAsked not set before YES/NO', await pg.evaluate("localStorage.getItem('maidrunStartAsked')") is None)
            await pg.reload(); await pg.wait_for_timeout(400)
            check('reopening before YES/NO asks again with saved name filled', await pg.evaluate("[startScreenOpen, startScreenStep, document.getElementById('startNameInput').value]") == [True, 1, 'Alice'])

            # Keyboard-only: Enter -> Right (select NO) -> Enter
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(100)
            await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(100)
            check('Right highlights NO', await pg.evaluate('startShareSel') == 1)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
            check('NO sets flag, LOCAL chip, zero server requests',
                  await pg.evaluate("[localStorage.getItem('maidrunStartAsked'), Leaderboard.status().key, startScreenOpen]") == ['1', 'local', False] and len(lb.requests) == 0,
                  [len(lb.requests), await pg.evaluate("Leaderboard.status().key")])
            await pg.screenshot(path=f'{SHOTS}/startup_title_local.png')

            # Second open asks nothing
            await pg.reload(); await pg.wait_for_timeout(400)
            check('second open goes straight to title (no prompt)', await pg.evaluate("[startScreenOpen, gameState]") == [False, 'title'])
            await ctx.close()

            # 2. Updated device with saved address + queued score + local scores:
            #    ZERO requests before YES/NO; NO keeps saved address for S; S offers it and turns sharing on!
            lb.requests.clear(); lb.scores.clear()
            local_rows = [
                {'v': 2, 'id': 'r_alice_best', 'name': 'Alice', 'score': 4200, 'retries': 0, 'mode': 'folders', 'ts': 1000},
                {'v': 2, 'id': 'r_retry_only', 'name': 'RetryGuy', 'score': 9999, 'retries': 1, 'mode': 'folders', 'ts': 1001},
                {'v': 2, 'id': 'r_bob_best', 'name': 'Bob', 'score': 5500, 'retries': 0, 'mode': 'folders', 'ts': 1002},
            ]
            queued = [{'v': 2, 'id': 'q_old', 'name': 'OldQ', 'score': 1234, 'retries': 0, 'mode': 'endless', 'ts': 900}]
            init_upd = (
                "localStorage.setItem('maidrunIntroSeen','1');"
                "localStorage.setItem('maidrunPlayer','Alice');"
                f"localStorage.setItem('maidrunServer',{json.dumps(LB_URL)});"
                f"localStorage.setItem('sonicScores',{json.dumps(json.dumps(local_rows))});"
                f"localStorage.setItem('maidrunScoreQueue',{json.dumps(json.dumps(queued))});"
            )
            ctx, pg = await mk_ctx(960, 540, init=init_upd)
            await pg.goto(URL); await pg.wait_for_timeout(600)
            check('updated device with saved URL + queue: zero server requests before answer', len(lb.requests) == 0, lb.requests)
            check('updated device pre-fills saved name', await pg.input_value('#startNameInput') == 'Alice')
            # Pick NO
            await pg.click('#startNextBtn'); await pg.wait_for_timeout(100)
            await pg.click('#startNoBtn'); await pg.wait_for_timeout(400)
            check('after NO on updated device: zero requests, LOCAL, queue intact',
                  len(lb.requests) == 0 and await pg.evaluate("[Leaderboard.status().key, Leaderboard.pending(), localStorage.getItem('maidrunServer')]") == ['local', 1, None])
            # Open S -> offers old address, Save turns sharing on & sends Alice's best (not retry, not Bob)
            await pg.keyboard.press('s'); await pg.wait_for_timeout(150)
            offered = await pg.input_value('#serverInput')
            check('S offers saved address after NO', offered == LB_URL, offered)
            await pg.click('#serverSave'); await pg.wait_for_timeout(700)
            posted_ids = [json.loads(r[2]).get('id') for r in lb.requests if r[0] == 'POST']
            check('S turns sharing on (ONLINE) and sends Alice best only (not retried row, not Bob)',
                  await pg.evaluate("Leaderboard.status().key") == 'online'
                  and 'r_alice_best' in posted_ids and 'r_retry_only' not in posted_ids and 'r_bob_best' not in posted_ids,
                  posted_ids)
            await pg.screenshot(path=f'{SHOTS}/startup_title_online.png')

            # Change name with N to Bob while sharing is on -> sends Bob's local best!
            lb.requests.clear()
            await pg.keyboard.press('n'); await pg.wait_for_timeout(150)
            await pg.fill('#nameEditInput', 'Bob'); await pg.click('#nameEditSave'); await pg.wait_for_timeout(600)
            posted_bob = [json.loads(r[2]).get('id') for r in lb.requests if r[0] == 'POST']
            check('N name change while sharing is on sends new name local best', 'r_bob_best' in posted_bob, posted_bob)
            # Change name with N to RetryGuy (whose only row has retries > 0) -> must NOT send it
            lb.requests.clear()
            await pg.keyboard.press('n'); await pg.wait_for_timeout(150)
            await pg.fill('#nameEditInput', 'RetryGuy'); await pg.click('#nameEditSave'); await pg.wait_for_timeout(500)
            posted_retry = [json.loads(r[2]).get('id') for r in lb.requests if r[0] == 'POST']
            check('N name change to RetryGuy never sends row with retries > 0', len(posted_retry) == 0, posted_retry)
            await ctx.close()

            # 3. YES with server down then up (queued score arrives) + local best sent on YES
            lb.up = False; lb.requests.clear(); lb.scores.clear()
            init_yes = (
                "localStorage.setItem('maidrunIntroSeen','1');"
                "localStorage.setItem('maidrunPlayer','Alice');"
                f"localStorage.setItem('maidrunServer',{json.dumps(LB_URL)});"
                f"localStorage.setItem('sonicScores',{json.dumps(json.dumps(local_rows))});"
            )
            ctx, pg = await mk_ctx(960, 540, init=init_yes)
            await pg.goto(URL); await pg.wait_for_timeout(400)
            await pg.click('#startNextBtn'); await pg.wait_for_timeout(100)
            await pg.click('#startYesBtn'); await pg.wait_for_timeout(600)
            check('YES with server down: goes to title, OFFLINE, local best queued',
                  await pg.evaluate("[gameState, Leaderboard.status().key, Leaderboard.pending()]") == ['title', 'offline', 1])
            lb.up = True
            await pg.evaluate("Leaderboard.refresh()"); await pg.wait_for_timeout(500)
            check('when server comes back up: ONLINE and queued local best arrives',
                  await pg.evaluate("[Leaderboard.status().key, Leaderboard.pending()]") == ['online', 0]
                  and any(s.get('id') == 'r_alice_best' for s in lb.scores),
                  [await pg.evaluate("Leaderboard.status().key"), [s.get('id') for s in lb.scores]])
            await ctx.close()

            # 4. First launch with NO maidrunIntroSeen -> story intro plays AFTER Screen 2
            ctx, pg = await mk_ctx(960, 540, init="")
            await pg.goto(URL); await pg.wait_for_timeout(400)
            check('first launch: start screen before intro (gameState title, intro not started)', await pg.evaluate("[startScreenOpen, gameState]") == [True, 'title'])
            await pg.fill('#startNameInput', 'NewPlayer'); await pg.click('#startNextBtn'); await pg.wait_for_timeout(100)
            await pg.click('#startNoBtn'); await pg.wait_for_timeout(300)
            check('after NO on fresh profile: story intro plays', await pg.evaluate("gameState") == 'intro')
            await ctx.close()

            # 5. Phone / touch screenshots + button height >= 44px + top half check + BACK button
            ctx, pg = await mk_ctx(390, 844, touch=True, init="localStorage.setItem('maidrunIntroSeen','1');")
            await pg.goto(URL); await pg.wait_for_timeout(400)
            box1 = await pg.locator('#startOverlayBox').bounding_box()
            btn1 = await pg.locator('#startNextBtn').bounding_box()
            check('phone Screen 1: in top half and NEXT button >= 44px',
                  box1 and btn1 and (box1['y'] + box1['height']) <= 450 and btn1['height'] >= 44,
                  [box1, btn1])
            await pg.screenshot(path=f'{SHOTS}/startup_screen1_phone.png')
            await pg.fill('#startNameInput', 'PhoneUser')
            await pg.tap('#startNextBtn'); await pg.wait_for_timeout(150)
            btnY = await pg.locator('#startYesBtn').bounding_box()
            btnN = await pg.locator('#startNoBtn').bounding_box()
            btnB = await pg.locator('#startBackBtn').bounding_box()
            check('phone Screen 2: YES/NO/BACK buttons >= 44px',
                  btnY and btnN and btnB and btnY['height'] >= 44 and btnN['height'] >= 44 and btnB['height'] >= 44,
                  [btnY['height'] if btnY else 0, btnN['height'] if btnN else 0, btnB['height'] if btnB else 0])
            await pg.screenshot(path=f'{SHOTS}/startup_screen2_phone.png')
            await pg.tap('#startBackBtn'); await pg.wait_for_timeout(100)
            check('touch BACK returns to Screen 1', await pg.evaluate('startScreenStep') == 1)
            await pg.tap('#startNextBtn'); await pg.wait_for_timeout(100)
            await pg.tap('#startNoBtn'); await pg.wait_for_timeout(200)
            check('touch NO closes start screen to title', await pg.evaluate('[startScreenOpen, gameState]') == [False, 'title'])
            await ctx.close()

            await b.close()
    finally:
        srv.terminate(); lb.stop()

    check('no page errors', len(errs) == 0, errs)
    passed = sum(1 for _, ok, _ in RES if ok)
    failed = sum(1 for _, ok, _ in RES if not ok)
    print(f'SUMMARY: pass={passed} fail={failed}', flush=True)
    sys.exit(0 if failed == 0 else 1)

asyncio.run(run_tests())
