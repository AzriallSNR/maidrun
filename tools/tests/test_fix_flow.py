import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
URL=sys.argv[1]; PFX=sys.argv[2]; SERVE=len(sys.argv)<=3
OUT=SHOTS_DIR
async def main():
    srv=None
    if SERVE:
        srv=subprocess.Popen(['python3','-m','http.server','8772','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
        for name,vp,touch in [('desk',{'width':1920,'height':1080},False),('phone',{'width':844,'height':390},True)]:
            ctx=await b.new_context(viewport=vp,has_touch=touch,is_mobile=touch); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append(m.text) if m.type=='error' and 'favicon' not in m.text and '404' not in m.text else None)
            await pg.goto(URL); t0=time.time(); r={}
            async def at(lbl,s):
                d=s-(time.time()-t0)
                if d>0: await pg.wait_for_timeout(int(d*1000))
                r[lbl]=await pg.evaluate('gameState')
            await at('0s',0.5); await pg.screenshot(path=f'{OUT}/{PFX}_{name}_title_0s.png')
            await at('3s',3); await at('6s',6); await at('20s',20); await at('30s',30)
            await pg.screenshot(path=f'{OUT}/{PFX}_{name}_title_30s.png')
            box=await pg.locator('#game').bounding_box()
            async def click(x,y):  # round 14: menu coords -> client px via menuToClient (canvas is now fitted/scaled)
                pt=await pg.evaluate('([x,y]) => menuToClient(x,y)', [x,y])
                if touch: await pg.touchscreen.tap(pt['x'], pt['y'])
                else: await pg.mouse.click(pt['x'], pt['y'])
            # HIGH SCORES
            hsr=await pg.evaluate('(() => { const r = titleGridRects()[2]; return [r.x + r.w / 2, r.y + r.h / 2]; })()')   # v0.4.4 menu tidy: HIGH SCORES moved from menu (400,330) to the left half of the bottom row
            await click(*hsr); await pg.wait_for_timeout(400)
            r['after_highscores_click']=await pg.evaluate("[gameState, document.getElementById('scoreOverlay').style.display]")
            await pg.screenshot(path=f'{OUT}/{PFX}_{name}_highscores.png')
            await pg.evaluate("document.getElementById('restartBtn').click()"); await pg.wait_for_timeout(300)
            r['after_back']=await pg.evaluate("[gameState, document.getElementById('scoreOverlay').style.display]")
            # START
            await click(400,262); await pg.wait_for_timeout(500)
            r['after_start_click']=await pg.evaluate('gameState')
            await pg.screenshot(path=f'{OUT}/{PFX}_{name}_select.png')
            await pg.wait_for_timeout(25000); r['select_after_25s']=await pg.evaluate('gameState')
            await pg.screenshot(path=f'{OUT}/{PFX}_{name}_select_25s.png')
            # pick a maid (card 3), then confirm by second tap
            for k in range(2):
                rc=await pg.evaluate('selCardRect(2)'); await click(rc['x']+rc['w']/2, rc['y']+rc['h']/2); await pg.wait_for_timeout(300)
                if k==0: r['after_first_card_tap']=await pg.evaluate('[gameState, selectedMaid]')
            await pg.wait_for_timeout(2500); r['after_second_tap']=await pg.evaluate('[gameState, curMaid().name]')
            await pg.screenshot(path=f'{OUT}/{PFX}_{name}_play.png')
            r['errors']=errs; res[name]=r; await ctx.close()
        # keyboard path, fresh profile
        ctx=await b.new_context(viewport={'width':1920,'height':1080}); pg=await ctx.new_page(); await pg.goto(URL); await pg.wait_for_timeout(500)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); k1=await pg.evaluate('gameState')
        await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(200)
        k2=await pg.evaluate('gameState'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
        res['keyboard']=[k1,k2,await pg.evaluate('[gameState, curMaid().name]')]
        await pg.screenshot(path=f'{OUT}/{PFX}_desk_keyboard_play.png')
        # remembered pick must not skip menus on reload
        await pg.goto(URL); await pg.wait_for_timeout(1500); res['reload_with_saved_pick']=await pg.evaluate('gameState')
        res['served_has_autostart']=await pg.evaluate('String(scheduleAutoStart).length < 120')
        await b.close()
    finally:
        if srv: srv.terminate()
    print(json.dumps(res,indent=1))
asyncio.run(main())
