import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
OUT=SHOTS_DIR
async def state(pg):
    return await pg.evaluate("[gameState, gameOverChoicesOpen, goChoiceIndex, curMaid().id, document.getElementById('scoreOverlay').style.display, document.getElementById('scoreEntrySection').style.display, document.getElementById('gameOverChoices').style.display, score]")
async def start(pg):
    await pg.goto('http://127.0.0.1:8775/'); await pg.wait_for_timeout(400)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
async def die(pg, score):
    await pg.evaluate("localStorage.removeItem('maidrunPlayer')")   # round 18: the name is asked once; each test death plays a new player
    await pg.evaluate(f"() => {{ score = {score}; }}")
    await pg.evaluate("() => { player.hurtTimer=0; shieldActive=0; patrollers.push({x: player.x+2, y: world.groundY-30, width:30, height:30, minX: player.x-50, maxX: player.x+100, speed:0, dir:1}); }")
    await pg.wait_for_timeout(1800)
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8775','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; errs=[]
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
        # desktop keyboard paths
        ctx=await b.new_context(viewport={'width':1920,'height':1080}); pg=await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.evaluate("0") ; await pg.goto('http://127.0.0.1:8775/'); await pg.evaluate("localStorage.clear()")
        await start(pg)
        r={}
        await die(pg, 120); r['after_death_scored']=await state(pg)
        await pg.screenshot(path=f'{OUT}/gameover_desk_name_entry.png')
        await pg.keyboard.type('Master'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        r['after_submit']=await state(pg)
        await pg.screenshot(path=f'{OUT}/gameover_desk_choices.png')
        await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(150); r['after_right']=await state(pg)
        await pg.screenshot(path=f'{OUT}/gameover_desk_choices_changemaid_selected.png')
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400); r['enter_on_changemaid']=await state(pg)
        await pg.screenshot(path=f'{OUT}/gameover_desk_picker_after_change.png')
        await pg.wait_for_timeout(16000); r['picker_after_16s']=await state(pg)
        # pick another maid (Suki index 8) with keyboard
        for k in ['ArrowDown','ArrowRight','ArrowRight']: await pg.keyboard.press(k); await pg.wait_for_timeout(80)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600); r['after_pick']=await state(pg)
        # die with score 0 -> choices directly
        await die(pg, 0); r['after_death_noscore']=await state(pg)
        await pg.screenshot(path=f'{OUT}/gameover_desk_noscore_choices.png')
        maid_before=(await state(pg))[3]
        await pg.keyboard.press('r'); await pg.wait_for_timeout(2500); r['R_restart']=await state(pg); r['maid_same']= (await state(pg))[3]==maid_before
        await pg.screenshot(path=f'{OUT}/gameover_desk_after_restart.png')
        # M shortcut
        await die(pg, 50); await pg.keyboard.type('Bob'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        await pg.keyboard.press('m'); await pg.wait_for_timeout(400); r['M_changemaid']=await state(pg)
        # Esc back to title from picker, then HIGH SCORES keeps Back
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        await pg.evaluate('viewHighScores()'); await pg.wait_for_timeout(200)
        r['title_highscores']=[await pg.evaluate('gameState'), await pg.evaluate("document.getElementById('restartBtn').textContent"), await pg.evaluate("document.getElementById('gameOverChoices').style.display"), await pg.evaluate("document.getElementById('restartBtn').style.display")]
        await pg.screenshot(path=f'{OUT}/gameover_desk_title_highscores_back.png')
        res['desktop']=r; await ctx.close()
        # mouse click on desktop
        ctx=await b.new_context(viewport={'width':1280,'height':720}); pg=await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await start(pg); await die(pg, 80)
        await pg.fill('#nameInput','Mouse'); await pg.click('#submitBtn'); await pg.wait_for_timeout(300)
        await pg.click('#goChangeMaidBtn'); await pg.wait_for_timeout(400)
        res['desk_mouse_changemaid']=await state(pg)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        await die(pg, 0); await pg.click('#goRestartBtn'); await pg.wait_for_timeout(2500)
        res['desk_mouse_restart']=await state(pg); await ctx.close()
        # phone touch
        ctx=await b.new_context(viewport={'width':844,'height':390}, has_touch=True, is_mobile=True); pg=await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await start(pg); await die(pg, 90)
        await pg.fill('#nameInput','Phone'); await pg.tap('#submitBtn'); await pg.wait_for_timeout(300)
        await pg.screenshot(path=f'{OUT}/gameover_phone_choices.png')
        await pg.tap('#goChangeMaidBtn'); await pg.wait_for_timeout(400)
        res['phone_tap_changemaid']=await state(pg)
        await pg.screenshot(path=f'{OUT}/gameover_phone_picker.png')
        await pg.evaluate('confirmMaid()'); await pg.wait_for_timeout(2600)
        await die(pg, 0); await pg.screenshot(path=f'{OUT}/gameover_phone_noscore_choices.png')
        await pg.tap('#goRestartBtn'); await pg.wait_for_timeout(2500)
        res['phone_tap_restart']=await state(pg); await ctx.close()
        await b.close()
    finally: srv.terminate()
    res['errors']=errs
    print(json.dumps(res,indent=1))
asyncio.run(main())
