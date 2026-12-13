import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8766','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {})); pg=await b.new_page(viewport={'width':820,'height':420})
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://127.0.0.1:8766/'); await pg.wait_for_timeout(500)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
        await pg.wait_for_timeout(300)
        out=[]
        for kind in ['brute','flyer']:
            await pg.evaluate("""(k) => { const gx=player.x, gy=world.groundY; if (k==='brute') brutes.push({x:gx+200,y:gy-40,width:44,height:40,minX:gx+150,maxX:gx+400,speed:1,dir:1});
               else flyers.push({x:gx+160,baseY:gy-150,y:gy-150,width:30,height:26,minX:gx+100,maxX:gx+400,speed:1,dir:-1,phase:0}); ringCount=20; }""", kind)
            await pg.wait_for_timeout(100)
            await pg.keyboard.press('c')
            samples=[]
            for i in range(12):
                await pg.wait_for_timeout(100)
                samples.append(await pg.evaluate("[ringCount, homingRings.length, homingRings[0] ? [Math.round(homingRings[0].x),Math.round(homingRings[0].y),homingRings[0].life] : null, brutes.length, flyers.length, brutes[0]?[Math.round(brutes[0].x),Math.round(brutes[0].y)]:null, flyers[0]?[Math.round(flyers[0].x),Math.round(flyers[0].y)]:null, Math.round(player.x), deathState.active]"))
            out.append((kind,samples))
        print(json.dumps(out)); print(errs)
        await b.close()
    finally: srv.terminate()
asyncio.run(main())
