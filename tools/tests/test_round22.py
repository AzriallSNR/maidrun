# Round 22 tests: the story intro (first-launch autoplay, skip, PLAY INTRO button + keyboard, return to title), the custom terminal title bar
# (no Mac traffic-light dots), the escalating corruption, timing (~24 s), touch, and no console errors.
# NOTE: this test does not import intro_seen_shim - it needs the real first-launch behaviour of a fresh profile.
# usage: test_round22.py [port]
import asyncio, json, subprocess, sys, time, os
from playwright.async_api import async_playwright
PORT = sys.argv[1] if len(sys.argv) > 1 else '8898'
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
URL = f'http://127.0.0.1:{PORT}/'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:600] if detail != '' else ''), flush=True)

ERRS = []; REQS = []
async def new_page(b, w=1920, h=1080, seen=False, touch=False, url=URL):
    kw = dict(viewport={'width': w, 'height': h})
    if touch: kw.update(has_touch=True, is_mobile=True)
    ctx = await b.new_context(**kw); pg = await ctx.new_page()
    pg.on('pageerror', lambda e: ERRS.append(str(e)))
    pg.on('console', lambda m: ERRS.append(m.text) if m.type == 'error' else None)
    pg.on('request', lambda r: REQS.append(r.url))
    await ctx.add_init_script("localStorage.setItem('maidrunStartAsked','1');")
    if seen: await ctx.add_init_script("localStorage.setItem('maidrunIntroSeen','1'); localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunPlayer','Tester');")
    await pg.goto(url); await pg.wait_for_timeout(500)
    return ctx, pg

async def st(pg): return await pg.evaluate('introState()')
async def gs(pg): return await pg.evaluate('gameState')

async def test_first_launch(b):
    ctx, pg = await new_page(b)
    s = await st(pg)
    check('fresh profile: the intro plays by itself on first launch (gameState intro, from launch)', s['active'] and s['from'] == 'launch' and s['starts'] == 1, s)
    check('the seen flag is stored (maidrunIntroSeen = 1)', await pg.evaluate("localStorage.getItem('maidrunIntroSeen')") == '1')
    check('build version 20261215p2', await pg.evaluate('BUILD_VER') == '20261215p2')
    await pg.wait_for_timeout(1500); s2 = await st(pg)
    check('the intro clock follows real time (about 1.5 s later)', 1.2 < s2['t'] - s['t'] < 2.0, [s['t'], s2['t']])
    # second launch: same profile (reload) -> straight to the title
    await pg.reload(); await pg.wait_for_timeout(600); s3 = await st(pg)
    check('second launch (same profile): no intro, the title screen shows', (not s3['active']) and s3['gameState'] == 'title' and s3['starts'] == 0, s3)
    await pg.reload(); await pg.wait_for_timeout(500)
    check('third launch: still the title', await gs(pg) == 'title')
    await ctx.close()

async def test_real_time(b):
    ctx, pg = await new_page(b)
    t0 = time.time(); first = await st(pg); wall0 = t0 - first['t']      # wall time of intro start
    seen_levels = []; cue_wall = None; lines_at_12 = None; samples = []
    while time.time() - wall0 < 30:
        s = await st(pg); w = time.time() - wall0; samples.append((round(w, 2), round(s['t'], 2)))
        seen_levels.append(round(s['lv'], 2))
        if lines_at_12 is None and w >= 12: lines_at_12 = s['lines']
        if s['cue']: cue_wall = w; break
        await pg.wait_for_timeout(200)
    check('timing: PRESS START appears after about 24 s of real time (23.5 .. 26.5)', cue_wall is not None and 23.5 <= cue_wall <= 26.5, cue_wall)
    drift = max(abs(a - b2) for a, b2 in samples)
    check('the intro clock never drifts from wall time by more than 1 s', drift < 1.0, drift)
    check('about 12 s in, the log is past the bosses line (>= 10 lines typed)', lines_at_12 is not None and lines_at_12 >= 10, lines_at_12)
    lv = sorted(set(seen_levels))
    check('the corruption level only rises: 0 -> 0.18 -> 0.42 -> 0.68 -> 0.95', lv == [0, 0.18, 0.42, 0.68, 0.95] and seen_levels == sorted(seen_levels), lv)
    s = await st(pg)
    check('natural end: cue is up, still on the intro (it waits for a press)', s['cue'] and s['active'] and not s['skipped'], s)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    s = await st(pg)
    check('a press at the PRESS START cue goes to the title (not to maid select)', s['gameState'] == 'title' and s['exits'] == 1, s)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    check('and the next Enter on the title starts as before (maid select)', await gs(pg) == 'select')
    await ctx.close()

async def test_skip(b):
    # keyboard
    ctx, pg = await new_page(b)
    await pg.wait_for_timeout(1500)
    await pg.keyboard.press('Shift'); await pg.keyboard.press('m'); await pg.wait_for_timeout(250)
    s = await st(pg)
    check('Shift / M do not skip (M still mutes)', s['active'] and not s['skipped'] and s['t'] < 6, s)
    await pg.keyboard.press('n'); await pg.wait_for_timeout(250)
    s = await st(pg)
    nm = await pg.evaluate("document.getElementById('nameEditOverlay').style.display")
    check('any other key skips straight to the final line + PRESS START (and does not trigger N = name box)', s['skipped'] and s['cue'] and s['active'] and s['t'] >= s['cueAt'] and nm in ('none', ''), [s, nm])
    await pg.keyboard.press('x'); await pg.wait_for_timeout(300)
    s = await st(pg)
    check('the next press goes to the title screen', s['gameState'] == 'title' and s['exits'] == 1 and s['skips'] == 1, s)
    check('the keys pressed during the intro did not start a run or open the maid picker', await gs(pg) == 'title')
    # a touch + emulated click must never count twice
    skips0 = (await st(pg))['skips']
    await pg.evaluate("playIntro()"); await pg.wait_for_timeout(300)
    await pg.evaluate("introPress(); introPress();"); await pg.wait_for_timeout(100)
    s = await st(pg)
    check('two presses within 120 ms count once (a skip, no instant exit)', s['active'] and s['skipped'] and s['skips'] == skips0 + 1, [skips0, s])
    await ctx.close()
    # mouse
    ctx, pg = await new_page(b)
    await pg.wait_for_timeout(1500)
    await pg.mouse.click(960, 540); await pg.wait_for_timeout(300)
    s = await st(pg); check('mouse click skips to the final line', s['skipped'] and s['cue'] and s['active'], s)
    await pg.mouse.click(700, 300); await pg.wait_for_timeout(300)
    check('second click goes to the title (the click does not also press START / HIGH SCORES)', await gs(pg) == 'title' and await pg.evaluate("document.getElementById('scoreOverlay').style.display") != 'block')
    await ctx.close()
    # touch (phone landscape)
    ctx, pg = await new_page(b, 844, 390, touch=True)
    await pg.wait_for_timeout(1500)
    s = await st(pg); check('touch device: the intro autoplays and shows the tap hints', s['active'] and s['touch'], s)
    await pg.touchscreen.tap(420, 195); await pg.wait_for_timeout(400)
    s = await st(pg); check('tap skips to the final line', s['skipped'] and s['cue'] and s['active'], s)
    await pg.touchscreen.tap(420, 195); await pg.wait_for_timeout(400)
    s = await st(pg); check('second tap goes to the title (a tap + its emulated click count once)', s['gameState'] == 'title' and s['exits'] == 1, s)
    # PLAY INTRO by tap
    p = await pg.evaluate('(() => { const r = INTRO_BTN; return menuToClient(r.x + r.w / 2, r.y + r.h / 2); })()')
    await pg.touchscreen.tap(p['x'], p['y']); await pg.wait_for_timeout(400)
    s = await st(pg); check('touch: tapping PLAY INTRO replays it', s['active'] and s['from'] == 'menu' and s['starts'] == 2, s)
    await ctx.close()

async def test_menu(b):
    ctx, pg = await new_page(b, seen=True)
    s = await st(pg)
    check('seen profile: title screen, no intro', s['gameState'] == 'title' and s['starts'] == 0, s)
    geo = await pg.evaluate("[INTRO_BTN, TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H, MENU_W]")
    ib, bx, by, bw, bh, mw = geo
    # v0.4.4 menu tidy: HIGH SCORES and PLAY INTRO are now equal-size halves of the bottom row of a centred 2x2 grid (TITLE_BTN_* is the old single HIGH SCORES button)
    hs = await pg.evaluate("(() => { const r = titleGridRects()[2]; return [r.x, r.y, r.w, r.h]; })()")
    hc = await pg.evaluate("(() => { const r = titleGridRects()[2]; return [r.x + r.w / 2, r.y + r.h / 2]; })()")
    check('PLAY INTRO sits on the HIGH SCORES row, same height, same width, no overlap, inside the menu (v0.4.4 grid)', ib['y'] == hs[1] and ib['h'] == hs[3] and ib['w'] == hs[2] and ib['x'] > hs[0] + hs[2] and ib['x'] + ib['w'] <= mw, [geo, hs])
    check('HIGH SCORES centre click point still hits HIGH SCORES, not PLAY INTRO (v0.4.4: centre moved from 400,325 to the left half)', not await pg.evaluate('introBtnHit(%f, %f)' % tuple(hc)) and await pg.evaluate('introBtnHit(%d, %d)' % (ib['x'] + 5, ib['y'] + 5)), hc)
    # mouse
    p = await pg.evaluate('(() => { const r = INTRO_BTN; return menuToClient(r.x + r.w / 2, r.y + r.h / 2); })()')
    await pg.mouse.click(p['x'], p['y']); await pg.wait_for_timeout(300)
    s = await st(pg); check('mouse: clicking PLAY INTRO plays the intro (from menu)', s['active'] and s['from'] == 'menu' and s['starts'] == 1 and s['t'] < 1.5, s)
    await pg.wait_for_timeout(1200)
    await pg.keyboard.press('Space'); await pg.wait_for_timeout(200)
    await pg.keyboard.press('Space'); await pg.wait_for_timeout(300)
    s = await st(pg); check('after the intro (skip + press) it returns to the title, the mode is unchanged', s['gameState'] == 'title' and s['exits'] == 1 and await pg.evaluate('titleMode') == 'folders', s)
    # I key
    await pg.keyboard.press('i'); await pg.wait_for_timeout(300)
    s = await st(pg); check('key I replays the intro', s['active'] and s['starts'] == 2, s)
    await pg.keyboard.press('a'); await pg.wait_for_timeout(200); await pg.keyboard.press('a'); await pg.wait_for_timeout(300)
    check('...and returns to the title again', await gs(pg) == 'title')
    # keyboard row navigation
    await pg.keyboard.press('ArrowLeft'); await pg.wait_for_timeout(100)
    check('Left / Right on the top row still switch FOLDERS / ENDLESS', await pg.evaluate('titleMode') == 'endless' and await pg.evaluate('titleFocus') == 0)
    await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(100)
    check('(and back to FOLDERS)', await pg.evaluate('titleMode') == 'folders')
    await pg.keyboard.press('ArrowDown'); await pg.wait_for_timeout(100)
    check('Down moves the focus to HIGH SCORES', await pg.evaluate('titleFocus') == 1)
    await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(100)
    check('Right moves it to PLAY INTRO', await pg.evaluate('titleFocus') == 2)
    await pg.keyboard.press('ArrowLeft'); await pg.keyboard.press('ArrowUp'); await pg.wait_for_timeout(100)
    check('Left then Up returns to the top row', await pg.evaluate('titleFocus') == 0)
    await pg.keyboard.press('ArrowDown'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    ov = await pg.evaluate("document.getElementById('scoreOverlay').style.display")
    check('keyboard: Enter on HIGH SCORES opens the high scores', ov == 'block' and await gs(pg) == 'title', ov)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    ov = await pg.evaluate("document.getElementById('scoreOverlay').style.display")
    check('Enter again closes it (Back) and does not start a run behind it', ov != 'block' and await gs(pg) == 'title', [ov, await gs(pg)])
    await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    s = await st(pg); check('keyboard: Down, Right, Enter on PLAY INTRO plays the intro', s['active'] and s['starts'] == 3, s)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    check('returns to the title with the focus still on PLAY INTRO', await gs(pg) == 'title' and await pg.evaluate('titleFocus') == 2)
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
    check('Esc returns the focus to the top row', await pg.evaluate('titleFocus') == 0)
    # the old title keys still work
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    check('Enter on the top row still goes to maid select', await gs(pg) == 'select')
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
    # old click paths
    p = await pg.evaluate('(() => { const r = titleGridRects()[2]; return menuToClient(r.x + r.w / 2, r.y + r.h / 2); })()'); await pg.mouse.click(p['x'], p['y']); await pg.wait_for_timeout(300)   # v0.4.4: HIGH SCORES moved to the left half of the bottom row
    check('mouse: HIGH SCORES click (centre of the button) still opens the high scores', await pg.evaluate("document.getElementById('scoreOverlay').style.display") == 'block')
    await pg.evaluate("document.getElementById('restartBtn').click()"); await pg.wait_for_timeout(200)
    p = await pg.evaluate('menuToClient(400, 260)'); await pg.mouse.click(p['x'], p['y']); await pg.wait_for_timeout(300)
    check('mouse: START area (menu 400,260) still goes to maid select', await gs(pg) == 'select')
    # a run still starts and plays after the intro was used
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2200)
    check('a run starts normally after the intro (gameState playing)', await gs(pg) == 'playing')
    await ctx.close()

async def test_script(b):
    ctx, pg = await new_page(b, seen=True)
    r = await pg.evaluate("""() => { const all = INTRO_LINES.map(l => l.t).join('\\n'); return { n: INTRO_LINES.length, calm: INTRO_LINES.filter(l => !l.g).length, glitch: INTRO_LINES.filter(l => l.g).length,
        all, final: INTRO_FINAL, maxLen: Math.max(...INTRO_LINES.map(l => l.t.length)), cps: [INTRO_CPS, INTRO_GCPS, INTRO_FCPS] }; }""")
    check('script: 14 calm log lines + 3 glitching lines + the final line', r['calm'] == 14 and r['glitch'] == 3 and r['final'] == "we need the USER's help", [r['calm'], r['glitch'], r['final']])
    need = ['INTRUSION DETECTED', 'DESKTOP', 'DOWNLOADS', 'DOCUMENTS', 'PROGRAM FILES', 'SYSTEM32', 'ADWARE.EXE', 'TROJAN.EXE', 'MACRO.DOCM', 'ROOTKIT.DLL', 'MEGAVIRUS.SYS', 'DEPLOYING', 'MAIDS']
    check('script names the intrusion, all five folders, all five bosses and the maids', all(x in r['all'] for x in need), [x for x in need if x not in r['all']])
    check('calm typing speed is about 60 characters per second', r['cps'][0] == 60, r['cps'])
    check('every line fits the window (<= 46 characters)', r['maxLen'] <= 46, r['maxLen'])
    # corruption helper: calm text stays clean, heavy text is damaged but USER stays readable
    c = await pg.evaluate("""() => { const clean = introCorrupt('MAIDRUN OS BOOT', 0, 5, 1).map(o => o.ch + o.marks).join('');
        let damaged = 0, userOk = true, marks = 0;
        for (let tk = 0; tk < 200; tk++) { const arr = introCorrupt(INTRO_FINAL, 0.95, tk, 777, i => i >= 12 && i < 16); const s = arr.map(o => o.ch).join(''); if (s !== INTRO_FINAL || arr.filter(o => o.marks).length >= 3) damaged++; if (s.slice(12, 16) !== 'USER') userOk = false; marks += arr.filter(o => o.marks).length; }
        const light = introCorrupt('> WARNING: SIGNAL UNSTABLE_', 0.22, 9, 31).filter(o => o.marks).length;
        return { clean, damaged, userOk, marks, light }; }""")
    check('lv 0 text is untouched', c['clean'] == 'MAIDRUN OS BOOT', c['clean'])
    check('lv 0.95: nearly every frame is visibly damaged (swaps / zalgo marks), and USER is never scrambled', c['damaged'] > 190 and c['userOk'] and c['marks'] > 200 * 8, c)
    check('lv 0.22 (first glitch line): swaps only, no zalgo marks yet', c['light'] == 0, c['light'])
    await ctx.close()

async def px(pg, x, y):
    return await pg.evaluate("""([x, y]) => { const d = ctx.getImageData(Math.round(x * RES_SX), Math.round(y * RES_SY), 1, 1).data; return [d[0], d[1], d[2]]; }""", [x, y])

async def test_titlebar(b):
    ctx, pg = await new_page(b, seen=True)
    src = await pg.evaluate("document.documentElement.outerHTML")
    check('no Mac traffic-light colours anywhere in the game source (#ff5f57 / #febc2e / #28c840)', not any(c in src.lower() for c in ['ff5f57', 'febc2e', '28c840']))
    await pg.evaluate("playIntro(); introSeek(6.0); window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(200)
    await pg.evaluate("draw()")
    g = await pg.evaluate("[INTRO_PX, INTRO_PY, INTRO_PW]")
    X, Y, W = g
    # three square controls at the right: outline cyan #00d4ff (0,212,255), navy fill
    outs = [await px(pg, X + W - 64 + 8, Y + 6), await px(pg, X + W - 44 + 8, Y + 6), await px(pg, X + W - 24 + 8, Y + 6)]
    check('three square window controls on the right, drawn with the cyan outline', all(abs(o[0] - 0) < 40 and abs(o[1] - 212) < 40 and abs(o[2] - 255) < 40 for o in outs), outs)
    fills = [await px(pg, X + W - 64 + 2, Y + 8), await px(pg, X + W - 44 + 2, Y + 8), await px(pg, X + W - 24 + 2, Y + 8)]
    check('their fill is navy (square buttons, not round dots)', all(f[2] < 90 and f[0] < 40 for f in fills), fills)
    # round dots would show background at the corners; the square corner pixel is the outline colour
    corner = await px(pg, X + W - 24 + 0.5, Y + 6.5)
    check('square corners (the corner pixel is outline cyan, a dot would leave it empty)', corner[1] > 150 and corner[2] > 200, corner)
    # icon on the left (14x14 at X+9, Y+6): cyan frame and a pink maid bow somewhere inside it
    ic = await pg.evaluate("""([x, y]) => { const S = RES_SX, d = ctx.getImageData(Math.round(x * S), Math.round(y * S), Math.round(14 * S), Math.round(14 * S)).data; let cy = 0, pk = 0, nv = 0;
        for (let i = 0; i < d.length; i += 4) { const r = d[i], g = d[i + 1], b = d[i + 2]; if (r < 40 && g > 190 && b > 230) cy++; else if (r > 230 && g > 80 && g < 130 && b > 170) pk++; else if (r < 25 && g < 45 && b > 40 && b < 70) nv++; }
        return { cy, pk, nv, n: d.length / 4 }; }""", [X + 9, Y + 6])
    check('the pixel MAIDRUN mark is on the left (cyan frame, pink maid bow, navy chip)', ic['cy'] > 30 and ic['pk'] > 4 and ic['nv'] > 60, ic)
    # glitch: at full corruption the controls change (offsets / eaten glyphs) and the close button turns red
    before = await pg.evaluate("ctx.getImageData(Math.round((%d) * RES_SX), Math.round((%d) * RES_SY), Math.round(62 * RES_SX), Math.round(16 * RES_SY)).data.join(',')" % (X + W - 66, Y + 4))
    diffs = 0; red = 0
    for tk in range(6):
        await pg.evaluate("introSeek(%f)" % (26.0 + tk * 0.09)); await pg.evaluate("draw()")
        after = await pg.evaluate("ctx.getImageData(Math.round((%d) * RES_SX), Math.round((%d) * RES_SY), Math.round(62 * RES_SX), Math.round(16 * RES_SY)).data.join(',')" % (X + W - 66, Y + 4))
        if after != before: diffs += 1
    check('the window controls glitch with the corruption (they change from the calm state)', diffs >= 5, diffs)
    await pg.evaluate("introSeek(23.0)")
    seen_red = False
    for k in range(12):
        await pg.evaluate("introSeek(%f)" % (22.3 + k * 0.17)); await pg.evaluate("draw()")
        o = await px(pg, X + W - 24 + 8, Y + 6)
        if o[0] > 200 and o[1] < 140: seen_red = True
    check('at high corruption the close button turns red', seen_red)
    await ctx.close()

async def test_render(b):
    ctx, pg = await new_page(b, seen=True)
    await pg.evaluate("playIntro(); window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(200)
    r = await pg.evaluate("""() => { const out = {}; introSeek(0.1); draw();
        const pts = []; for (let t = 0; t < 26; t += 0.7) { introSeek(t); draw(); pts.push(introState().lines); }
        out.monotone = pts.every((v, i) => i === 0 || v >= pts[i - 1]); out.last = pts[pts.length - 1];
        introSeek(24.5); draw(); const f = introState(); out.finalCue = f.cue;
        introSeek(23.0); draw(); out.noCueBefore = !introState().cue;
        // cost per frame at full corruption
        introSeek(22.4); const t0 = performance.now(); for (let i = 0; i < 40; i++) { draw(); ctx.getImageData(0, 0, 1, 1); } out.ms = +((performance.now() - t0) / 40).toFixed(2);
        introSeek(4.0); const c0 = performance.now(); for (let i = 0; i < 40; i++) { draw(); ctx.getImageData(0, 0, 1, 1); } out.msCalm = +((performance.now() - c0) / 40).toFixed(2);
        return out; }""")
    check('lines only ever get added as the time advances (17 by the end)', r['monotone'] and r['last'] == 17, r)
    check('PRESS START cue only after the final line (cue at 24.5 s, not at 23 s)', r['finalCue'] and r['noCueBefore'], r)
    check('draw cost at 1920x1080 (headless software GL; the game own big glitch frame costs ~37 ms here): calm < 20 ms, full corruption < 60 ms', r['msCalm'] < 20 and r['ms'] < 60, [r['msCalm'], r['ms']])
    await ctx.close()
    for (w, h) in [(1280, 720), (800, 600), (390, 844), (844, 390), (3840, 2160)]:
        ctx, pg = await new_page(b, w, h)
        await pg.evaluate("window.requestAnimationFrame = () => 0")
        ok = await pg.evaluate("""() => { let bad = 0; for (const t of [3, 12, 17, 22.4, 26]) { introSeek(t); draw(); const d = ctx.getImageData(0, 0, canvas.width, canvas.height).data; let n = 0; for (let i = 0; i < d.length; i += 4 * 97) if (d[i] + d[i + 1] + d[i + 2] > 60) n++; if (n < 30) bad++; } return bad; }""")
        check('renders at %dx%d without blank frames' % (w, h), ok == 0, ok)
        await ctx.close()

async def test_network_and_errors():
    local = [u for u in REQS if not u.startswith(URL)]
    check('no external requests (no intro assets, nothing outside the game origin)', not local, local[:5])
    check('no files named like intro assets were requested', not [u for u in REQS if 'intro' in u.lower() or 'story' in u.lower()], [u for u in REQS if 'intro' in u.lower()][:3])
    check('no console errors / page errors in any test above', not ERRS, ERRS[:5])

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', PORT, '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            for fn in (test_first_launch, test_script, test_skip, test_menu, test_titlebar, test_render, test_real_time):
                try: await fn(b)
                except Exception as e: check(fn.__name__ + ' ran without an exception', False, repr(e))
            await test_network_and_errors()
            await b.close()
    finally:
        srv.terminate()
    bad = [r for r in RES if not r[1]]
    print('\nSUMMARY: %d passed, %d failed' % (len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)
asyncio.run(main())
