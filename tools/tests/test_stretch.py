import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
TAG=sys.argv[1]
OUT=SHOTS_DIR
async def rect(pg, sel):
    return await pg.evaluate(f"() => {{ const r=document.querySelector('{sel}').getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(v=>+v.toFixed(2)); }}")
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8774','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
        for name,vp,touch in [('desk',{'width':1920,'height':1080},False),('phone',{'width':844,'height':390},True),('phoneportrait',{'width':390,'height':844},True)]:
            ctx=await b.new_context(viewport=vp,has_touch=touch,is_mobile=touch); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto('http://127.0.0.1:8774/'); await pg.wait_for_timeout(500)
            r={}
            r['title_rect']=await rect(pg,'#game'); r['title_wrap']=await rect(pg,'#game-container') if await pg.locator('#game-container').count() else None
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
            r['state']=await pg.evaluate('gameState')
            await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
            await pg.wait_for_timeout(300)
            r['stand_rect']=await rect(pg,'#game')
            r['stand']=await pg.evaluate('[player.velX, camera.stretch, camera.x, player.x]')
            await pg.screenshot(path=f'{OUT}/stretch_{TAG}_{name}_before.png')
            await pg.keyboard.down('ArrowRight')
            seq=[]
            for i in range(12):
                await pg.wait_for_timeout(100)
                seq.append(await pg.evaluate('[+player.velX.toFixed(2), +camera.stretch.toFixed(4), Math.round(camera.x), Math.round(player.x)]'))
                if i in (1,4): await pg.screenshot(path=f'{OUT}/stretch_{TAG}_{name}_run_{(i+1)*100}ms.png')
            await pg.keyboard.up('ArrowRight')
            r['run_seq']=seq
            r['run_rect']=await rect(pg,'#game')
            r['canvas_css']=await pg.evaluate("() => { const c=document.getElementById('game'); const s=getComputedStyle(c); return [s.width,s.height,s.transform, c.width, c.height, window.devicePixelRatio]; }")
            r['touch_vis']=await pg.evaluate("() => { const t=document.getElementById('touchControls'); return t? [getComputedStyle(t).display, getComputedStyle(t).visibility]:null }")
            r['errors']=errs; res[name]=r
            await ctx.close()
        await b.close()
    finally: srv.terminate()
    print(json.dumps(res,indent=1))
asyncio.run(main())
