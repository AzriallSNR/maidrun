# Tests for the MAIDRUN title menu tidy (v0.4.4, 2026-12-16). Spec: /workspace/sonic/design/v044/SPEC-code-menu-tidy.md
#   one centred 2x2 grid of equal buttons: FOLDERS ENDLESS / HIGH SCORES PLAY INTRO, equal gaps
#   keyboard focus in reading order (arrows, Tab / Shift+Tab), Enter activates each button, mouse + touch over the full rectangle, hint line
# usage: test_menu_tidy.py [port]      MAIDRUN_BUILD (default: this checkout's game/)
import asyncio, os, subprocess, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8971
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.join(ROOT, 'game'))
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
URL = f'http://127.0.0.1:{PORT}/'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

def serve():
    return subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def new_page(b, w=960, h=540, touch=False):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=touch)
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(URL); await pg.wait_for_timeout(500)
    return ctx, pg, errs

FOCUS = "[titleFocusIdx(), titleMode, gameState]"
OV = "document.getElementById('scoreOverlay').style.display"
INTRO = "gameState === 'intro'"

async def rects(pg):
    return await pg.evaluate("titleGridRects().map(r => [r.m, r.x, r.y, r.w, r.h, r.label, r.sub, r.col])")

async def click_menu(pg, x, y, touch=False):
    p = await pg.evaluate("([x,y]) => menuToClient(x,y)", [x, y])
    if touch: await pg.touchscreen.tap(p['x'], p['y'])
    else: await pg.mouse.click(p['x'], p['y'])
    await pg.wait_for_timeout(300)

async def key(pg, k):
    await pg.keyboard.press(k); await pg.wait_for_timeout(120)

async def test_layout(b):
    ctx, pg, errs = await new_page(b)
    rs = await rects(pg)
    check('layout: four buttons in reading order FOLDERS, ENDLESS, HIGH SCORES, PLAY INTRO', [r[0] for r in rs] == ['folders', 'endless', 'scores', 'intro'] and [r[5] for r in rs] == ['FOLDERS', 'ENDLESS', 'HIGH SCORES', 'PLAY INTRO'], rs)
    sizes = set((r[3], r[4]) for r in rs)
    check('layout: all four buttons have identical width and height', len(sizes) == 1, sizes)
    f, e, s, i = rs
    check('layout: row 1 is FOLDERS | ENDLESS, row 2 is HIGH SCORES | PLAY INTRO (same y per row, same x per column)', f[2] == e[2] and s[2] == i[2] and f[1] == s[1] and e[1] == i[1] and s[2] > f[2], rs)
    gaps = [e[1] - (f[1] + f[3]), i[1] - (s[1] + s[3]), s[2] - (f[2] + f[4]), i[2] - (e[2] + e[4])]
    check('layout: equal gaps (both horizontal gaps and both vertical gaps are the same and > 0)', gaps[0] > 0 and len(set(gaps)) == 1, gaps)
    mw = await pg.evaluate('MENU_W')
    left, right = f[1], e[1] + e[3]
    check('layout: the grid is centred horizontally within 1 unit', abs(left - (mw - right)) <= 1 and abs((left + right) / 2 - mw / 2) <= 1, [left, right, mw])
    check('layout: subtitles kept, HIGH SCORES gets "top runs" (no H key exists), colours unchanged',
          [r[6] for r in rs] == ['5 folders \u00b7 5 bosses', 'the classic run', 'top runs', '[I] story intro'] and [r[7] for r in rs] == ['#00d4ff', '#ffb347', '#ff3366', '#2ee59d'], [[r[6] for r in rs], [r[7] for r in rs]])
    bottom = s[2] + s[4]
    ctrl_y = await pg.evaluate('MENU_H - 36')
    check('layout: the bottom row ends above the controls line (nothing overlaps it)', bottom < ctrl_y - 6, [bottom, ctrl_y])
    ver = await pg.evaluate('appVersion()')
    check('title: version text still available (bottom-right unchanged)', ver != '', ver)
    check('no page errors (layout)', not errs, errs[:2])
    await ctx.close()

async def test_keys(b):
    ctx, pg, errs = await new_page(b)
    check('keys: start focus is FOLDERS', (await pg.evaluate(FOCUS))[:2] == [0, 'folders'])
    await key(pg, 'ArrowRight'); check('arrows: Right: FOLDERS -> ENDLESS', (await pg.evaluate(FOCUS))[0] == 1)
    await key(pg, 'ArrowDown'); check('arrows: Down: ENDLESS -> PLAY INTRO (same column)', (await pg.evaluate(FOCUS))[0] == 3)
    await key(pg, 'ArrowLeft'); check('arrows: Left: PLAY INTRO -> HIGH SCORES', (await pg.evaluate(FOCUS))[0] == 2)
    await key(pg, 'ArrowUp'); check('arrows: Up: HIGH SCORES -> FOLDERS (same column)', (await pg.evaluate(FOCUS))[:2] == [0, 'folders'])
    await key(pg, 'ArrowDown'); check('arrows: Down: FOLDERS -> HIGH SCORES', (await pg.evaluate(FOCUS))[0] == 2)
    await key(pg, 'ArrowRight'); check('arrows: Right: HIGH SCORES -> PLAY INTRO', (await pg.evaluate(FOCUS))[0] == 3)
    await key(pg, 'ArrowUp'); check('arrows: Up: PLAY INTRO -> ENDLESS', (await pg.evaluate(FOCUS))[:2] == [1, 'endless'])
    await key(pg, 'ArrowLeft'); check('arrows: Left: ENDLESS -> FOLDERS', (await pg.evaluate(FOCUS))[0] == 0)
    seen = []
    for _ in range(5):
        await key(pg, 'Tab'); seen.append((await pg.evaluate(FOCUS))[0])
    check('Tab: FOLDERS -> ENDLESS -> HIGH SCORES -> PLAY INTRO -> FOLDERS (reading order, wraps)', seen == [1, 2, 3, 0, 1], seen)
    seen = []
    for _ in range(5):
        await key(pg, 'Shift+Tab'); seen.append((await pg.evaluate(FOCUS))[0])
    check('Shift+Tab: goes backwards through the same order and wraps', seen == [0, 3, 2, 1, 0], seen)
    check('Tab keeps the page on the title (nothing started)', (await pg.evaluate(FOCUS))[2] == 'title')
    await key(pg, 'ArrowLeft'); check('shortcut: Left on FOLDERS still toggles to ENDLESS (old behaviour kept)', (await pg.evaluate(FOCUS))[0] == 1)
    await key(pg, 'i'); await pg.wait_for_timeout(250)
    check('shortcut: I still plays the intro', await pg.evaluate(INTRO))
    check('no page errors (keys)', not errs, errs[:2])
    await ctx.close()

async def test_enter(b):
    ctx, pg, errs = await new_page(b)
    await key(pg, 'Enter'); await pg.wait_for_timeout(200)
    r = await pg.evaluate('[gameState, titleMode]')
    check('Enter on FOLDERS goes to maid select with mode folders', r == ['select', 'folders'], r)
    await ctx.close()
    ctx, pg, errs = await new_page(b)
    await key(pg, 'ArrowRight'); await key(pg, 'Enter'); await pg.wait_for_timeout(200)
    r = await pg.evaluate('[gameState, titleMode]')
    check('Enter on ENDLESS goes to maid select with mode endless', r == ['select', 'endless'], r)
    await ctx.close()
    ctx, pg, errs = await new_page(b)
    await key(pg, 'ArrowDown'); await key(pg, 'Enter'); await pg.wait_for_timeout(250)
    check('Enter on HIGH SCORES opens the high scores', await pg.evaluate(OV) == 'block' and await pg.evaluate('gameState') == 'title')
    await key(pg, 'Enter'); await pg.wait_for_timeout(250)
    check('Enter again closes the high scores (Back)', await pg.evaluate(OV) != 'block' and await pg.evaluate('gameState') == 'title')
    await ctx.close()
    ctx, pg, errs = await new_page(b)
    for _ in range(3): await key(pg, 'Tab')
    fi = (await pg.evaluate(FOCUS))[0]
    await key(pg, 'Enter'); await pg.wait_for_timeout(250)
    check('Enter on PLAY INTRO (reached by Tab x3) plays the intro', fi == 3 and await pg.evaluate(INTRO), fi)
    check('no page errors (Enter)', not errs, errs[:2])
    await ctx.close()

async def test_pointer(b, touch=False):
    kind = 'touch' if touch else 'mouse'
    verb = 'tap' if touch else 'click'
    want = {0: 'select', 1: 'select', 2: 'scores', 3: 'intro'}
    ST = "[gameState, titleMode, document.getElementById('scoreOverlay').style.display, gameState]"
    def ok_for(idx, r, st):
        if want[idx] == 'select': return st[0] == 'select' and st[1] == r[0]
        if want[idx] == 'scores': return st[2] == 'block' and st[0] == 'title'
        return st[0] == 'intro'
    for where in ('corner', 'centre'):
        for idx in range(4):
            ctx, pg, errs = await new_page(b, 844 if touch else 960, 390 if touch else 540, touch=touch)
            r = (await rects(pg))[idx]
            if where == 'centre': cx, cy = r[1] + r[3] / 2, r[2] + r[4] / 2
            elif idx % 2 == 0: cx, cy = r[1] + 4, r[2] + 4
            else: cx, cy = r[1] + r[3] - 4, r[2] + r[4] - 4
            await click_menu(pg, cx, cy, touch)
            st = await pg.evaluate(ST)
            check(f'{kind}: {verb} the {where} of {r[5]} activates it', ok_for(idx, r, st), st)
            check(f'{kind}: no page errors ({r[5]}, {where})', not errs, errs[:2])
            await ctx.close()

async def test_hint(b):
    ctx, pg, errs = await new_page(b)
    hint = await pg.evaluate("""() => { const out = []; const orig = ctx.fillText; ctx.fillText = function(t, ...a) { out.push(String(t)); return orig.call(this, t, ...a); };
        drawTitleContent(); ctx.fillText = orig; return out; }""")
    hints = [t for t in hint if 'ENTER' in t and 'choose' in t]
    check('hint: the line under the tagline reads the new controls', hints == ['\u2190 \u2192 \u2191 \u2193 choose \u00b7 ENTER start'], hints)
    check('hint: the old "choose mode" / "more" wording is gone', not any('choose mode' in t or 'more' in t for t in hint), [t for t in hint if 'more' in t])
    v = await pg.evaluate('appVersion()')
    check('hint: the version text is still drawn on the title', ('v' + v) in hint, v)
    await ctx.close()


def overlap(a, b):
    return a['x'] < b['x'] + b['w'] and b['x'] < a['x'] + a['w'] and a['y'] < b['y'] + b['h'] and b['y'] < a['y'] + a['h']

GEOM = """() => { const v = titleVersionRect(), m = muteBtnMenuRect(), g = titleGridRects();
  const top = viewToMenu(0, 0).uy, bot = viewToMenu(0, VIEW_H).uy;
  return { v, m, grid: { x: g[0].x, y: g[0].y, w: g[1].x + g[1].w - g[0].x, h: g[2].y + g[2].h - g[0].y },
           ctrl: { y: MENU_H - 36 }, view: { top, bot }, touch: document.getElementById('touchControls').classList.contains('show') }; }"""

async def test_version(b):
    sizes = [(960, 540, False), (1280, 720, False), (1920, 1080, False), (390, 844, False), (600, 1000, False), (480, 320, False), (300, 600, False), (844, 390, False), (1024, 768, False), (2560, 1080, False),
             (844, 390, True), (390, 844, True)]
    for w, h, touch in sizes:
        tag = f'{w}x{h}' + (' touch' if touch else '')
        ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=touch); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(500)
        if touch:   # touch controls show once a run starts; go back to the title with the sound button in its touch position (bottom centre)
            await pg.evaluate("gameState = 'playing'"); await pg.wait_for_timeout(100)
        d = await pg.evaluate(GEOM)
        if touch:
            await pg.evaluate("gameState = 'title'")
        v, m = d['v'], d['m']
        drawn = await pg.evaluate("""() => { const out = []; const orig = ctx.fillText; ctx.fillText = function(t, x, y) { out.push([String(t), x, y]); return orig.call(this, t, x, y); };
            if (gameState === 'title') drawTitleContent(); ctx.fillText = orig; return out.filter(o => /^v\\d/.test(o[0])); }""")
        check(f'version {tag}: the version text is drawn on the title', len(drawn) == 1, drawn)
        if drawn:
            check(f'version {tag}: drawn at the computed rect (right edge / baseline)', abs(drawn[0][1] - (v['x'] + v['w'])) < 0.01 and abs(drawn[0][2] - (v['y'] + v['h'] - 2)) < 0.01, [drawn, v])
        check(f'version {tag}: never overlaps the sound button', not overlap(v, m), [v, m, d['touch']])
        inside = v['x'] >= 0 and v['x'] + v['w'] <= 800 and v['y'] >= d['view']['top'] and v['y'] + v['h'] <= d['view']['bot']
        check(f'version {tag}: stays inside the screen', inside, [v, d['view']])
        check(f'version {tag}: does not overlap the menu grid', not overlap(v, d['grid']), [v, d['grid']])
        ctrl = {'x': 0, 'y': d['ctrl']['y'] - 7, 'w': 800, 'h': 14}
        # the controls line is centred text ending at x 717; compare against its text span
        span = await pg.evaluate("() => { ctx.save(); ctx.font = '13px monospace'; const w = ctx.measureText('\\u2190\\u2192 Move   SPACE/X/\\u2191 Jump   Z Punch   C Lightning Shot   \\u2193 Port   P Pause   M Mute').width; ctx.restore(); return w; }")
        ctrl = {'x': 400 - span / 2, 'y': d['ctrl']['y'] - 7, 'w': span, 'h': 14}
        check(f'version {tag}: does not overlap the controls line', not overlap(v, ctrl), [v, ctrl])
        check(f'version {tag}: no page errors', not errs, errs[:2])
        await ctx.close()

async def main():
    srv = serve(); await asyncio.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)
            await test_layout(b); await test_keys(b); await test_enter(b)
            await test_pointer(b, False); await test_pointer(b, True); await test_hint(b); await test_version(b)
            await b.close()
    finally:
        srv.terminate()
    n = sum(1 for r in RES if r[1]); f = len(RES) - n
    print(f'SUMMARY test_menu_tidy: {n} passed, {f} failed')
    sys.exit(1 if f else 0)
asyncio.run(main())
