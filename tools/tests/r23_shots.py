# Round 23 screenshots (1920x1080): the board with maid icons, NEW BEST game-over, lower score ignored, Jacen takes first place + a montage.
# usage: r23_shots.py [outdir]
import asyncio, json, subprocess, sys, time, os
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw, ImageFont
FONT = ImageFont.load_default(size=22)
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
PORT = '8895'
def R(i, name, score, bits, maid, mode='folders', level=3):
    return {'v': 2, 'id': 'seed%03d' % i, 'name': name, 'score': score, 'bits': bits, 'dist': score // 10, 'level': level, 'mode': mode, 'retries': 0, 'run': '', 'maid': maid, 'build': '20261213g', 'ts': 1760000000000 + i * 1000}
SEED = [R(1, 'Dad', 5400, 312, 'mara', level=6), R(2, 'Jacen', 4300, 260, 'kurumi', level=4), R(3, 'Alex', 3100, 198, 'lexi', level=3), R(4, 'Player4', 2250, 140, 'kira', level=2),
        R(5, 'Player5', 1800, 111, 'taka', 'endless'), R(6, 'Player6', 900, 66, 'suki', level=1), R(7, 'Old run', 700, 50, '')]
RUN = "(a) => { localStorage.setItem('maidrunPlayer', a[0]); selectedMaid = MAIDS.findIndex(m => m.id === a[1]); lastRun = null; bitsTotal = a[3]; gameMode = 'folders'; folderIdx = a[4]; runMaxX = SPAWN_X + a[2] / 6 * 10; endRunScreen(a[2]); }"
async def main():
    os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen(['python3', '-m', 'http.server', PORT, '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            async def page(name, maid):
                ctx = await b.new_context(viewport={'width': 1920, 'height': 1080}); pg = await ctx.new_page()
                await ctx.add_init_script("localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunMaid'," + json.dumps(maid) + ");localStorage.setItem('maidrunPlayer'," + json.dumps(name) + ");localStorage.setItem('maidrunMode','folders');localStorage.setItem('sonicScores'," + json.dumps(json.dumps(SEED)) + ");")
                await pg.goto('http://127.0.0.1:%s/' % PORT); await pg.wait_for_timeout(1200); return ctx, pg
            ctx, pg = await page('Dad', 'mara')
            await pg.evaluate('viewHighScores()'); await pg.wait_for_timeout(500); await pg.screenshot(path=OUT + '/r23_board_title.png'); await ctx.close()
            ctx, pg = await page('Alex', 'lexi')
            await pg.evaluate(RUN, ['Alex', 'lexi', 3800, 241, 3]); await pg.wait_for_timeout(500); await pg.screenshot(path=OUT + '/r23_new_best_gameover.png'); await ctx.close()
            ctx, pg = await page('Dad', 'mara')
            await pg.evaluate(RUN, ['Dad', 'mara', 2100, 96, 1]); await pg.wait_for_timeout(500); await pg.screenshot(path=OUT + '/r23_lower_score_ignored.png'); await ctx.close()
            ctx, pg = await page('Jacen', 'kurumi')
            await pg.evaluate(RUN, ['Jacen', 'kurumi', 6200, 355, 5]); await pg.wait_for_timeout(500); await pg.screenshot(path=OUT + '/r23_jacen_takes_first.png'); await ctx.close()
            await b.close()
    finally:
        srv.terminate()
    # icon close-up (the title board, rows 1-4, nearest-neighbour x2 of the 1920 screenshot)
    im = Image.open(OUT + '/r23_board_title.png').convert('RGB'); sx = im.width / 1024.0
    crop = im.crop((int(170 * sx), int(95 * sx), int(860 * sx), int(300 * sx)))
    crop.save(OUT + '/r23_icons_closeup.png')
    names = [('r23_board_title.png', '1  board with maid icon + name'), ('r23_new_best_gameover.png', '2  NEW BEST! (Alex, rank #3)'), ('r23_lower_score_ignored.png', '3  lower score ignored (Dad)'), ('r23_jacen_takes_first.png', '4  Jacen takes first place')]
    W, H = 960, 540; M = Image.new('RGB', (W * 2 + 30, (H + 36) * 2 + 10), (13, 17, 23)); d = ImageDraw.Draw(M)
    for i, (f, label) in enumerate(names):
        t = Image.open(OUT + '/' + f).convert('RGB').resize((W, H), Image.LANCZOS)
        x = 10 + (i % 2) * (W + 10); y = 4 + (i // 2) * (H + 40)
        d.text((x, y), label, fill=(125, 249, 255), font=FONT); M.paste(t, (x, y + 30))
    M.save(OUT + '/round23_montage.png'); print('saved')
asyncio.run(main())
