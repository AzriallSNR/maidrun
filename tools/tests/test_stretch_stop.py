import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time, sys, io
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
from PIL import Image
import numpy as np
TAG=sys.argv[1]; OUT=SHOTS_DIR
def seams(img):
    a=np.asarray(img.convert('RGB')).astype(float)
    red=(a[...,0]>180)&(a[...,1]<100)&(a[...,2]<140)
    ys,xs=np.where(red); x0,x1,y0,y1=xs.min(),xs.max(),ys.min(),ys.max(); H=y1-y0
    band=a[int(y0+H*0.90):int(y0+H*0.985), x0:x1]
    gold=(band[...,0]>170)&(band[...,1]>90)&(band[...,1]<190)&(band[...,2]<90)
    col=gold.sum(0); xs2=np.where(col>=band.shape[0]*0.6)[0]; groups=[]
    for x in xs2:
        if groups and x-groups[-1][-1]<=3: groups[-1].append(x)
        else: groups.append([x])
    pos=[float(np.mean(g)) for g in groups]
    return [round(float(d),1) for d in np.diff(pos)]
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8776','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
        ctx=await b.new_context(viewport={'width':1920,'height':1080}); pg=await ctx.new_page()
        await pg.goto('http://127.0.0.1:8776/'); await pg.wait_for_timeout(400)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
        c=pg.locator('#game')
        async def cap():
            img=Image.open(io.BytesIO(await c.screenshot()))
            return img, await pg.evaluate('[+player.velX.toFixed(2), camera.stretch, Math.round(camera.x)]')
        await pg.wait_for_timeout(300)
        img,st=await cap(); img.save(f'{OUT}/stretch_{TAG}_stop_1_standing.png'); res['1_standing']=[st,seams(img)]
        await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(700)
        img,st=await cap(); img.save(f'{OUT}/stretch_{TAG}_stop_2_running.png'); res['2_running']=[st,seams(img)]
        await pg.keyboard.up('ArrowRight'); await pg.wait_for_timeout(700)
        img,st=await cap(); img.save(f'{OUT}/stretch_{TAG}_stop_3_stopped.png'); res['3_stopped']=[st,seams(img)]
        await b.close()
    finally: srv.terminate()
    print(TAG, json.dumps(res))
asyncio.run(main())
