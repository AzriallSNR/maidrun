# Round 22 screenshots (1920x1080) of the story intro, the custom title bar and the PLAY INTRO menu, plus a montage.
# usage: r22_shots.py [outdir]
import asyncio, subprocess, sys, time, os
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw, ImageFont
FONT = ImageFont.load_default(size=18)
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
PORT = '8896'
async def main():
    os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen(['python3', '-m', 'http.server', PORT, '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            ctx = await b.new_context(viewport={'width': 1920, 'height': 1080}); pg = await ctx.new_page()
            await ctx.add_init_script("localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunPlayer','Master');")
            await pg.goto('http://127.0.0.1:%s/' % PORT); await pg.wait_for_timeout(700)      # fresh profile: the intro autoplays
            assert await pg.evaluate('gameState') == 'intro'
            async def at(t, name):
                await pg.evaluate('(t) => introSeek(t)', t); await pg.wait_for_timeout(350)
                await pg.screenshot(path=OUT + '/' + name)
            await at(6.2, 'r22_intro_boot.png')
            await at(13.6, 'r22_intro_deploy.png')
            await at(17.9, 'r22_intro_glitch.png')
            cue_t = await pg.evaluate('Intro.cueAt')
            t = cue_t + 0.35
            # a moment when the PRESS START cue is lit and the screen is in a readable (no RGB split) glitch frame
            while True:
                if int(t * 1.6) % 2 == 0 and await pg.evaluate('(t) => introHash(Math.floor(t * 12), 950) > 0.85 && introHash(Math.floor(t * 12), 970) > 0.6', t): break
                t += 0.02
            await at(t, 'r22_intro_final.png')
            # title bar close-up: calm and corrupted, left part and controls, nearest-neighbour x2 on top of the 2x canvas
            await at(8.0, '_bar_calm.png'); await at(21.9, '_bar_glitch.png')
            await pg.evaluate('introPress(); ') ; await pg.wait_for_timeout(200)
            # menu: back on the title (second press), keyboard focus on PLAY INTRO
            await pg.evaluate("Intro.lastPress = 0; introPress()"); await pg.wait_for_timeout(300)
            assert await pg.evaluate('gameState') == 'title'
            await pg.keyboard.press('ArrowDown'); await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(300)
            await pg.screenshot(path=OUT + '/r22_menu_play_intro.png')
            await b.close()
    finally:
        srv.terminate()
    # close-up
    def crop(name):
        im = Image.open(OUT + '/' + name).convert('RGB')
        sx = im.width / 960.0
        l = im.crop((int(36 * sx), int(22 * sx), int(366 * sx), int(50 * sx))); r = im.crop((int(676 * sx), int(22 * sx), int(826 * sx), int(50 * sx)))
        return l, r
    rows = []
    for nm in ('_bar_calm.png', '_bar_glitch.png'):
        l, r = crop(nm); k = 3
        l = l.resize((l.width * k // 1, l.height * k // 1), Image.NEAREST); r = r.resize((r.width * k, r.height * k), Image.NEAREST)
        row = Image.new('RGB', (l.width + r.width + 40, l.height), (10, 14, 24)); row.paste(l, (0, 0)); row.paste(r, (l.width + 40, 0)); rows.append(row)
    W = max(r.width for r in rows); H = sum(r.height for r in rows) + 90
    cl = Image.new('RGB', (W, H), (10, 14, 24)); d = ImageDraw.Draw(cl); y = 10
    for i, (row, lab) in enumerate(zip(rows, ('calm boot log: pixel MAIDRUN mark, ~/maidrun/boot.log, square _ [] x controls', 'corrupted: stuck pixels, zalgo path, jittering controls, red close button'))):
        d.text((10, y), lab, fill=(159, 180, 200), font=FONT); y += 28; cl.paste(row, (0, y)); y += row.height + 18
    cl = cl.crop((0, 0, W, y)); cl.save(OUT + '/r22_titlebar_closeup.png')
    for nm in ('_bar_calm.png', '_bar_glitch.png'): os.remove(OUT + '/' + nm)
    # montage 3 x 2
    tiles = [('r22_intro_boot.png', '1 boot'), ('r22_intro_deploy.png', '2 deploy'), ('r22_intro_glitch.png', '3 glitch'), ('r22_intro_final.png', '4 final'), ('r22_menu_play_intro.png', 'title: PLAY INTRO'), ('r22_titlebar_closeup.png', 'custom title bar')]
    TW, TH = 800, 450
    M = Image.new('RGB', (TW * 3 + 40, TH * 2 + 3 * 42 + 20), (10, 14, 24)); d = ImageDraw.Draw(M)
    for i, (fn, lab) in enumerate(tiles):
        im = Image.open(OUT + '/' + fn).convert('RGB'); im.thumbnail((TW, TH), Image.LANCZOS)
        x = 10 + (i % 3) * (TW + 10); y = 10 + (i // 3) * (TH + 42 + 8)
        d.text((x, y), lab, fill=(125, 249, 255), font=FONT); M.paste(im, (x, y + 24))
    M.save(OUT + '/round22_montage.png')
    print('ok')
asyncio.run(main())
