import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
PORT='8778'
exec(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'test_keys.py')).read().split('async def main')[0])
async def st(pg):
    return await pg.evaluate("[gameState, gamePaused, gameOverChoicesOpen, deathState.active, document.getElementById('scoreOverlay').style.display, document.activeElement && (document.activeElement.id||document.activeElement.tagName), JSON.stringify(keys)]")
async def main():
    srv=subprocess.Popen(['python3','-m','http.server',PORT,'--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    out={}
    K={'jump':'x','shoot':'c'}
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
        ctx=await b.new_context(viewport={'width':1280,'height':720}); pg=await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.evaluate("localStorage.clear()")
        async def fresh():
            await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.wait_for_timeout(300)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250)
            await pick(pg,'hera')
        # 1 submit name by clicking Submit, then click Restart
        await fresh(); await die(pg, 70)
        await pg.keyboard.type('Master'); await pg.click('#submitBtn'); await pg.wait_for_timeout(300)
        out['1_after_submit_click_focus']=await st(pg)
        await pg.click('#goRestartBtn'); await pg.wait_for_timeout(2500)
        out['1_state']=await st(pg); out['1_probe']=await probe(pg,K)
        # 2 submit by Enter, then click Change Maid, then click Hera card twice
        await fresh(); await die(pg, 70)
        await pg.keyboard.type('Master'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pg.click('#goChangeMaidBtn'); await pg.wait_for_timeout(400)
        pt=await pg.evaluate("(() => { const r=selCardRect(MAIDS.findIndex(m=>m.id==='hera')); return menuToClient(r.x+r.w/2, r.y+r.h/2); })()")  # round 14: menu coords -> client px via menuToClient (canvas is now fitted/scaled)
        for _ in range(2):
            await pg.mouse.click(pt['x'], pt['y']); await pg.wait_for_timeout(250)
        await pg.wait_for_timeout(2500)
        out['2_state']=await st(pg); out['2_probe']=await probe(pg,K)
        # 3 name entry: type name containing x and c, submit with Enter, restart with R key, then X C
        await fresh(); await die(pg, 70)
        await pg.keyboard.type('xc'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pg.keyboard.press('r'); await pg.wait_for_timeout(2500)
        out['3_state']=await st(pg); out['3_probe']=await probe(pg,K)
        # 4 hold X while dying? press X during death animation and release after overlay
        await fresh()
        await pg.keyboard.down('x')
        await die(pg, 70)
        await pg.keyboard.up('x')
        await pg.keyboard.type('Master'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
        out['4_state']=await st(pg); out['4_probe']=await probe(pg,K)
        # 5 press X during name entry (should type), submit, restart, test
        await fresh(); await die(pg, 70)
        await pg.keyboard.press('x'); await pg.keyboard.press('c'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
        out['5_state']=await st(pg); out['5_probe']=await probe(pg,K)
        # 6 touch device emulation: tap, select Hera
        ctx2=await b.new_context(viewport={'width':844,'height':390}, has_touch=True, is_mobile=True); pg2=await ctx2.new_page()
        await pg2.goto(f'http://127.0.0.1:{PORT}/'); await pg2.wait_for_timeout(300)
        await pg2.keyboard.press('Enter'); await pg2.wait_for_timeout(250); await pick(pg2,'hera')
        out['6_mobile_hera']=await probe(pg2,K)
        # 7 P pause accidentally? press p then test
        await fresh(); await pg.keyboard.press('p'); await pg.wait_for_timeout(200)
        out['7_paused_state']=await st(pg); out['7_probe']=await probe(pg,K)
        out['errors']=errs
        await b.close()
    finally: srv.terminate()
    print(json.dumps(out,indent=1))
asyncio.run(main())
