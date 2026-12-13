import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, os, subprocess, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
OUT=SHOTS_DIR
URL='http://127.0.0.1:8765/index.html'
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8765','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(1)
    log=[]; report={}
    try:
        async with async_playwright() as p:
            b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}), args=['--autoplay-policy=no-user-gesture-required'])
            ctx=await b.new_context(viewport={'width':820,'height':420})
            pg=await ctx.new_page()
            pg.on('console', lambda m: log.append(('console.'+m.type, m.text)) if m.type in ('error','warning') else None)
            pg.on('pageerror', lambda e: log.append(('pageerror', str(e))))
            pg.on('requestfailed', lambda r: log.append(('requestfailed', r.url)))
            pg.on('response', lambda r: log.append(('http'+str(r.status), r.url)) if r.status>=400 else None)
            pg.on('console', lambda m: log.append(('loc', str(m.location))) if m.type=='error' else None)
            await pg.goto(URL); await pg.wait_for_timeout(1200)
            c=pg.locator('#game')
            await c.screenshot(path=f'{OUT}/01_title.png')
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
            report['state_after_enter']=await pg.evaluate('gameState')
            for _ in range(3): await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(80)
            await pg.wait_for_timeout(300)
            await c.screenshot(path=f'{OUT}/02_select.png')
            report['selected']=await pg.evaluate('curMaid().name'); report['ls']=await pg.evaluate("localStorage.getItem('maidrunMaid')")
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
            report['state_play']=await pg.evaluate('gameState')
            await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100, width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
            await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(900)
            await pg.keyboard.press('Space'); await pg.wait_for_timeout(150)
            report['frame_check_jump']=await pg.evaluate('player.onGround')
            await c.screenshot(path=f'{OUT}/03_run_jump.png')
            await pg.wait_for_timeout(600); await pg.keyboard.up('ArrowRight')
            # spawn viruses right in front for screenshot
            await pg.wait_for_timeout(700); report['dbg_pre_spawn']=await pg.evaluate('[deathState.active, player.velX, player.onGround]')
            await pg.evaluate('''() => { player.velX=0; const gx=player.x; const gy=world.groundY;
              groundSegments.push({x: gx-200, width: 900});
              patrollers.push({x: gx+200, y: gy-30, width:30, height:30, minX: gx+60, maxX: gx+260, speed:1.2, dir:-1});
              brutes.push({x: gx+330, y: gy-40, width:44, height:40, minX: gx+200, maxX: gx+420, speed:1, dir:1});
              flyers.push({x: gx+120, baseY: gy-150, y: gy-150, width:30, height:26, minX: gx+100, maxX: gx+400, speed:1, dir:-1, phase:0});
              }''')
            await pg.wait_for_timeout(250)
            await c.screenshot(path=f'{OUT}/04_viruses.png')
            report['dbg_before_punch']=await pg.evaluate('[gameState,gamePaused,deathState.active,player.x,patrollers.length]')
            await pg.evaluate("() => { player.facing=1; patrollers.push({x: player.x+player.width+4, y: world.groundY-30, width:30, height:30, minX: player.x, maxX: player.x+200, speed:0, dir:1}); }")
            await pg.keyboard.press('z'); await pg.wait_for_timeout(120)
            await c.screenshot(path=f'{OUT}/05_punch.png')
            report['corpses_after_punch']=await pg.evaluate('corpses.length')
            await pg.wait_for_timeout(200)
            # homing at brute
            report['pre_homing']=await pg.evaluate('[brutes.length, flyers.length, deathState.active]')
            await pg.evaluate('ringCount = 20'); await pg.keyboard.press('c'); await pg.wait_for_timeout(500); await pg.keyboard.press('c'); await pg.wait_for_timeout(900)
            report['brutes_after_homing']=await pg.evaluate('brutes.length'); report['flyers_after']=await pg.evaluate('flyers.length')
            # magnet
            report['pre_magnet']=await pg.evaluate('[deathState.active, gamePaused, patrollers.length, brutes.length]')
            await pg.evaluate('() => { patrollers.length=0; brutes.length=0; flyers.length=0; magnetTimer = 300; }'); await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(700); await pg.keyboard.up('ArrowRight')
            report['magnet_ok']=await pg.evaluate('magnetTimer')
            # left
            await pg.keyboard.down('ArrowLeft'); await pg.wait_for_timeout(500)
            report['facing_left']=await pg.evaluate('player.facing')
            await c.screenshot(path=f'{OUT}/06_left.png'); await pg.keyboard.up('ArrowLeft')
            # pause
            await pg.keyboard.press('p'); await pg.wait_for_timeout(200)
            report['paused']=await pg.evaluate('gamePaused'); await c.screenshot(path=f'{OUT}/07_paused.png')
            await pg.keyboard.press('p'); await pg.wait_for_timeout(100); report['unpaused']=not await pg.evaluate('gamePaused')
            await pg.keyboard.press('r'); await pg.wait_for_timeout(30); report['restart_fade']=await pg.evaluate('fadeState.active')   # round 18: the fade-in after a restart lasts 10 frames
            await pg.wait_for_timeout(2500)
            # die test: collide with patroller
            await pg.evaluate('''() => { patrollers.push({x: player.x+4, y: world.groundY-30, width:30, height:30, minX: player.x-50, maxX: player.x+100, speed:0, dir:1}); }''')
            await pg.wait_for_timeout(250); await c.screenshot(path=f'{OUT}/08_hurt.png')
            report['death']=await pg.evaluate('deathState.active')
            await pg.wait_for_timeout(1500)
            report['overlay']=await pg.evaluate("document.getElementById('scoreOverlay').style.display")
            # XSS check in leaderboard
            await pg.evaluate('''() => localStorage.setItem('sonicScores', JSON.stringify([{name:'<img src=x onerror=window.__x=1>', score: 5}]))''')
            await pg.evaluate('viewHighScores()'); await pg.wait_for_timeout(200)
            report['xss_imgs']=await pg.evaluate("document.querySelectorAll('#leaderboardList img').length")
            # second maid: Suki
            await pg.evaluate("localStorage.setItem('maidrunMaid','suki'); localStorage.removeItem('sonicScores')")
            await pg.goto(URL); await pg.wait_for_timeout(800)
            p0=await pg.evaluate('menuToClient(400,260)'); await pg.mouse.click(p0['x'], p0['y'])  # click START area (title)  # round 14: menu coords -> client px via menuToClient (canvas is now fitted/scaled)
            await pg.wait_for_timeout(300); report['state_click']=await pg.evaluate('gameState'); report['maid2']=await pg.evaluate('curMaid().name')
            await c.screenshot(path=f'{OUT}/09_select_suki.png')
            # tap selected card -> start
            pt=await pg.evaluate('(() => { const r=selCardRect(selectedMaid); return menuToClient(r.x+r.w/2, r.y+r.h/2); })()')  # round 14: menu coords -> client px via menuToClient (canvas is now fitted/scaled)
            await pg.mouse.click(pt['x'], pt['y']); await pg.wait_for_timeout(2600)
            report['state_after_card']=await pg.evaluate('gameState')
            await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(1500)
            await pg.evaluate('''() => { const gx=player.x; brutes.push({x: gx+200, y: world.groundY-40, width:44, height:40, minX: gx+150, maxX: gx+400, speed:1, dir:-1}); flyers.push({x: gx+300, baseY: world.groundY-140, y: world.groundY-140, width:30, height:26, minX: gx+250, maxX: gx+450, speed:1, dir:-1, phase:1}); groundSegments.push({x: gx-100, width: 800}); }''')
            await pg.wait_for_timeout(200)
            await c.screenshot(path=f'{OUT}/10_suki_run.png'); await pg.keyboard.up('ArrowRight')
            # 3rd maid Kurumi quick gameplay
            await pg.evaluate("localStorage.setItem('maidrunMaid','kurumi')"); await pg.goto(URL); await pg.wait_for_timeout(500)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
            await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
            await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(1000)
            await pg.evaluate("() => { const gx=player.x, gy=world.groundY; patrollers.push({x:gx+330,y:gy-30,width:30,height:30,minX:gx+250,maxX:gx+450,speed:1,dir:-1}); flyers.push({x:gx+420,baseY:gy-160,y:gy-160,width:30,height:26,minX:gx+300,maxX:gx+500,speed:1,dir:-1,phase:2}); }")
            await pg.keyboard.press('Space'); await pg.wait_for_timeout(250)
            await c.screenshot(path=f'{OUT}/11_kurumi_jump.png'); await pg.keyboard.up('ArrowRight')
            await ctx.close()
            # mobile
            m=await b.new_context(viewport={'width':844,'height':390}, has_touch=True, is_mobile=True, device_scale_factor=2)
            mp=await m.new_page(); mp.on('pageerror', lambda e: log.append(('pageerror-mobile', str(e))))
            await mp.goto(URL); await mp.wait_for_timeout(600)
            await mp.touchscreen.tap(422,300); await mp.wait_for_timeout(300)
            report['mobile_state']=await mp.evaluate('gameState')
            await mp.evaluate('confirmMaid()'); await mp.wait_for_timeout(2600)
            await mp.screenshot(path=f'{OUT}/12_mobile.png')
            report['touch_shown']=await mp.evaluate("document.getElementById('touchControls').classList.contains('show')")
            await b.close()
    finally:
        srv.terminate()
    print(json.dumps(report, indent=0)); print('LOG', json.dumps(log, indent=0))
asyncio.run(main())
