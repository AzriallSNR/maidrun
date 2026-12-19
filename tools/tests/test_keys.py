import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
PORT='8777'
async def probe(pg, key):
    await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
    await pg.wait_for_timeout(150)
    res={}
    # jump
    await pg.keyboard.press(key['jump'])
    await pg.wait_for_timeout(60)
    res['jumped']=not await pg.evaluate('player.onGround')
    await pg.wait_for_timeout(900)
    # shoot
    await pg.evaluate("ringCount=15")   # v0.4.5 bolts: SHOT_COST 15
    before=await pg.evaluate("[castState.timer, homingRings.length]")
    await pg.keyboard.press(key['shoot'])
    await pg.wait_for_timeout(60)
    after=await pg.evaluate("[castState.timer, homingRings.length, ringCount]")
    res['shot']= after[0]>0 or after[1]>0 or after[2]<10
    res['flags']=await pg.evaluate("[gameState, gamePaused, gameOverChoicesOpen, deathState.active, document.activeElement && document.activeElement.id, JSON.stringify(keys)]")
    await pg.wait_for_timeout(900)
    return res
async def pick(pg, maid_id):
    idx=await pg.evaluate(f"MAIDS.findIndex(m=>m.id==='{maid_id}')")
    await pg.evaluate(f"chooseMaid({idx})")
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
async def die(pg, score):
    await pg.evaluate("localStorage.removeItem('maidrunPlayer')")   # round 18: the name is asked once; each test death plays a new player
    await pg.evaluate(f"score={score}")
    await pg.evaluate("() => { player.hurtTimer=0; shieldActive=0; patrollers.push({x: player.x+2, y: world.groundY-30, width:30, height:30, minX: player.x-50, maxX: player.x+100, speed:0, dir:1}); }")
    await pg.wait_for_timeout(1800)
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
        await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.wait_for_timeout(400)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pick(pg,'hera')
        out['A_fresh_hera']=await probe(pg,K)
        out['A_maid']=await pg.evaluate('curMaid().id')
        # baseline keys
        out['A_space_jump']=await probe(pg,{'jump':' ','shoot':'c'})
        out['A_up_jump']=await probe(pg,{'jump':'ArrowUp','shoot':'C'})
        # die -> name -> restart via keyboard R? use Enter confirm on Restart
        await die(pg, 70)
        out['B_name_entry']=await pg.evaluate("[document.getElementById('scoreOverlay').style.display, document.activeElement.id]")
        await pg.keyboard.type('Master'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        out['B_choices']=await pg.evaluate("[gameOverChoicesOpen, document.activeElement && document.activeElement.id]")
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
        out['B_after_restart']=await probe(pg,K)
        # die -> change maid -> hera
        await die(pg, 70)
        await pg.keyboard.type('Master'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pg.keyboard.press('m'); await pg.wait_for_timeout(400)
        out['C_state']=await pg.evaluate("[gameState, document.activeElement && document.activeElement.id]")
        await pick(pg,'hera')
        out['C_after_changemaid_hera']=await probe(pg,K)
        # die noscore -> restart button by click
        await die(pg, 0)
        await pg.click('#goRestartBtn'); await pg.wait_for_timeout(2500)
        out['D_after_click_restart']=await probe(pg,K)
        # die noscore -> change maid click -> hera by click card
        await die(pg, 0)
        await pg.click('#goChangeMaidBtn'); await pg.wait_for_timeout(400)
        pt=await pg.evaluate("(() => { const r=selCardRect(MAIDS.findIndex(m=>m.id==='hera')); return menuToClient(r.x+r.w/2, r.y+r.h/2); })()")  # round 14: menu coords -> client px via menuToClient (canvas is now fitted/scaled)
        for _ in range(2):
            await pg.mouse.click(pt['x'], pt['y']); await pg.wait_for_timeout(250)
        await pg.wait_for_timeout(2500)
        out['E_after_click_changemaid_hera']=await probe(pg,K)
        out['E_maid']=await pg.evaluate('curMaid().id')
        # uppercase / shift
        out['F_shift_XC']=await probe(pg,{'jump':'Shift+X','shoot':'Shift+C'})
        res_all={}
        # every maid fresh
        for mid in await pg.evaluate("MAIDS.map(m=>m.id)"):
            await pg.evaluate(f"localStorage.setItem('maidrunMaid','{mid}')")
            await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.wait_for_timeout(300)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
            res_all[mid]=await probe(pg,K)
        out['all_maids']=res_all
        out['errors']=errs
        await b.close()
    finally: srv.terminate()
    print(json.dumps(out,indent=1))
asyncio.run(main())
