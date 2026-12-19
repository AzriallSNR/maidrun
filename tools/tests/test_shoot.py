import os as _os
GAME_DIR=_os.environ.get('MAIDRUN_GAME', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'..','..','game'))
SHOTS_DIR=_os.environ.get('MAIDRUN_SHOTS', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'shots'))
_os.makedirs(SHOTS_DIR, exist_ok=True)

import asyncio, json, subprocess, time, io
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
from PIL import Image
OUT=SHOTS_DIR; URL='http://127.0.0.1:8773/'
SAFE="() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }"
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8773','--bind','127.0.0.1'],cwd=GAME_DIR,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; gif=[]
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(**({'executable_path':_os.environ['CHROME']} if _os.environ.get('CHROME') else {}))
        for maid,enemy in [('sera','ground'),('suki','brute'),('kurumi','flyer')]:
            ctx=await b.new_context(viewport={'width':820,'height':420}); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
            await pg.add_init_script(f"localStorage.setItem('maidrunMaid','{maid}')")
            await pg.add_init_script("window.__freeze=false; const _raf=window.requestAnimationFrame.bind(window); window.requestAnimationFrame=(cb)=>_raf((t)=>{ if(window.__freeze){ window.requestAnimationFrame(cb); } else cb(t); });")
            await pg.goto(URL); await pg.wait_for_timeout(500)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
            await pg.evaluate(SAFE); await pg.wait_for_timeout(200)
            c=pg.locator('#game'); r={}
            spawn={'ground':"patrollers.push({x:gx+230,y:gy-30,width:30,height:30,minX:gx+200,maxX:gx+300,speed:0.6,dir:-1})",
                   'brute':"brutes.push({x:gx+240,y:gy-40,width:44,height:40,minX:gx+200,maxX:gx+330,speed:0.6,dir:-1})",
                   'flyer':"flyers.push({x:gx+220,baseY:gy-120,y:gy-120,width:30,height:26,minX:gx+180,maxX:gx+320,speed:0.6,dir:-1,phase:0})"}[enemy]
            await pg.evaluate("() => { player.velX=0; player.facing=1; const gx=player.x, gy=world.groundY; "+spawn+"; ringCount=20; }")
            await pg.wait_for_timeout(150)
            await pg.evaluate("window.__freeze=true")
            await pg.keyboard.press('c')
            seq=[]; tags={1:'1_windup',6:'2_release',16:'3_midflight'}
            impact_at=None
            for step in range(1,84):
                st=await pg.evaluate("() => { update(); draw(); return [castState.timer, homingRings.length, patrollers.length+brutes.length+flyers.length, fxParticles.length, hitStop]; }")
                seq.append((step,st))
                tag=tags.get(step)
                if st[2]==0 and impact_at is None: impact_at=step; tag='4_impact'
                if impact_at is not None and step==impact_at+6: tag='5_shatter'
                if impact_at is not None and step==impact_at+22: tag='5b_deadframe'
                if tag or (maid=='sera' and step%2==0):
                    img=Image.open(io.BytesIO(await c.screenshot())).convert('RGB')
                    if tag: img.save(f'{OUT}/shoot_{maid}_{tag}.png')
                    if maid=='sera' and step%2==0: gif.append(img.resize((600,300)))
            await pg.evaluate("window.__freeze=false")
            r['impact_step']=impact_at
            r['seq']=seq[:6]+seq[-2:]; r['frames']=len(seq)
            r['killed']=await pg.evaluate("patrollers.length+brutes.length+flyers.length")==0
            r['rings_after']=await pg.evaluate('ringCount')
            # straight shot with no target + fizzle
            await pg.evaluate(SAFE); await pg.evaluate("ringCount=15")   # v0.4.5 bolts: SHOT_COST 15
            await pg.keyboard.press('c'); await pg.wait_for_timeout(200)
            r['straight']=await pg.evaluate("homingRings.length ? [Math.round(homingRings[0].vx), Math.round(homingRings[0].vy), homingRings[0].target===null] : null")
            await c.screenshot(path=f'{OUT}/shoot_{maid}_6_straight.png')
            await pg.wait_for_timeout(700)
            r['after_fizzle']=await pg.evaluate("[homingRings.length, fxParticles.length]")
            # not enough rings
            await pg.evaluate("ringCount=2"); await pg.keyboard.press('c'); await pg.wait_for_timeout(120)
            r['denied']=await pg.evaluate("[ringCount, ringDenyTimer>0, castState.timer]")
            await c.screenshot(path=f'{OUT}/shoot_{maid}_7_denied.png')
            # running shot (legs blend not required; pose held)
            await pg.evaluate("ringCount=15"); await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(400); await pg.keyboard.press('c'); await pg.wait_for_timeout(110)
            await c.screenshot(path=f'{OUT}/shoot_{maid}_8_running_cast.png'); await pg.keyboard.up('ArrowRight')
            # particle cap stress
            await pg.evaluate("() => { for (let k=0;k<40;k++) shatterEnemy({x:player.x+100,y:world.groundY-40,width:40,height:40},'brute','#ff00ff'); }")
            await pg.wait_for_timeout(100); r['fx_cap']=await pg.evaluate('fxParticles.length')
            r['errors']=errs; res[maid]=r; await ctx.close()
        await b.close()
    finally: srv.terminate()
    if gif:
        gif[0].save(f'{OUT}/shoot_demo.gif', save_all=True, append_images=gif[1:], duration=33, loop=0, optimize=True)
    print(json.dumps(res))
asyncio.run(main())
