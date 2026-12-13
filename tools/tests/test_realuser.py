import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
PORT=sys.argv[1] if len(sys.argv)>1 else '8771'
PFX=sys.argv[2] if len(sys.argv)>2 else 'repro'
URL=sys.argv[3] if len(sys.argv)>3 else f'http://127.0.0.1:{PORT}/'
SERVE = len(sys.argv)<=3
OUT=SHOTS_DIR
async def run(b, name, vp, touch=False, action=None):
    ctx=await b.new_context(viewport=vp, has_touch=touch, is_mobile=touch, device_scale_factor=1)  # fresh profile each
    pg=await ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' and 'favicon' not in m.text and '404' not in m.text else None)
    await pg.goto(URL); t0=time.time(); res={}
    async def snap(label, at):
        d=at-(time.time()-t0)
        if d>0: await pg.wait_for_timeout(int(d*1000))
        st=await pg.evaluate('gameState'); res[label]=st
        await pg.screenshot(path=f'{OUT}/{PFX}_{name}_{label}.png')
    if action is None:
        for lbl,at in [('0s',0.3),('3s',3),('6s',6),('20s',20)]: await snap(lbl,at)
    else:
        await snap('0s',0.5)
        await action(pg)
        await pg.wait_for_timeout(600); res['after_action']=await pg.evaluate('gameState')
        await pg.screenshot(path=f'{OUT}/{PFX}_{name}_after_action.png')
        await pg.wait_for_timeout(20000); res['after_action+20s']=await pg.evaluate('gameState')
        await pg.screenshot(path=f'{OUT}/{PFX}_{name}_after_action_20s.png')
    res['errors']=errs
    await ctx.close(); return res
async def main():
    srv=None
    if SERVE:
        srv=subprocess.Popen(['python3','-m','http.server',PORT,'--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
            D={'width':1920,'height':1080}; M={'width':390,'height':844}
            async def click_center(pg): await pg.mouse.click(960,540)
            async def tap(pg): await pg.touchscreen.tap(195,420)
            out={}
            out['desktop_idle']=await run(b,'desk',D)
            out['phone_idle']=await run(b,'phone',M,True)
            out['desktop_click']=await run(b,'deskclick',D,False,click_center)
            out['phone_tap']=await run(b,'phonetap',M,True,tap)
            print(json.dumps(out,indent=1))
            await b.close()
    finally:
        if srv: srv.terminate()
asyncio.run(main())
