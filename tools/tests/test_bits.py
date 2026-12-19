
import asyncio, json, subprocess, time, io
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
from PIL import Image
OUT='/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'; URL='http://127.0.0.1:8774/'
SAFE="() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }"
async def start(b, maid='mara'):
    ctx=await b.new_context(viewport={'width':820,'height':420}); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    await pg.add_init_script(f"localStorage.setItem('maidrunMaid','{maid}'); localStorage.setItem('maidrunMode','endless');")
    await pg.goto(URL); await pg.wait_for_timeout(500)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    return ctx,pg,errs
async def collect(pg, n):
    # drop n bits right on the maid, one per frame, so each goes through the real collect path
    for _ in range(n):
        await pg.evaluate("() => { rings.push({x: player.x+player.width/2-7, y: player.y+20, size: RING_SIZE, collected:false, bobOff:0, glintOff:0}); }")
        await pg.wait_for_timeout(25)
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8774','--bind','127.0.0.1'],cwd='/workspace/sonic/maidrun-build-d2d3d6d7/game',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; ok=True
    def check(name, cond, val=None):
        nonlocal ok
        res[name]=('PASS' if cond else 'FAIL', val)
        if not cond: ok=False
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx,pg,errs=await start(b)
        c=pg.locator('#game')
        imgs=await pg.evaluate("[IMG.bits.naturalWidth, IMG.powerups.naturalWidth, 'items' in IMG, 'hud' in IMG, typeof SI, typeof SH]")
        # phase 2 D4 (2026-12-15): the power-up sheet gained a 4th cell (PING), 384 -> 512 wide; the first three cells are unchanged
        check('sheets_loaded_no_kenney', imgs==[1024,512,False,False,'undefined','undefined'], imgs)
        await pg.evaluate(SAFE)
        # world screenshot: a row + arc of bits ahead of the maid
        await pg.evaluate("() => { rings.length=0; const gx=player.x; for(let i=0;i<6;i++) rings.push({x:gx+120+i*40,y:world.groundY-RING_FLOAT-RING_SIZE/2,size:RING_SIZE,collected:false,bobOff:i*0.9,glintOff:i}); for(let i=0;i<5;i++){const a=i/4; rings.push({x:gx+420+i*45,y:world.groundY-60-Math.sin(a*Math.PI)*70,size:RING_SIZE,collected:false,bobOff:i*1.7,glintOff:i});} }")
        await pg.wait_for_timeout(300); await c.screenshot(path=f'{OUT}/bits_world.png')
        await pg.evaluate("rings.length=0; ringCount=0; bitEra=0; milestoneLog=[]")
        # milestones via real collection
        await collect(pg, 7)
        check('no_milestone_at_7', await pg.evaluate("[ringCount, bitEra, milestoneLog.length]")==[7,0,0], await pg.evaluate("[ringCount, bitEra, milestoneLog.length]"))
        await collect(pg, 1); await pg.wait_for_timeout(250)
        st=await pg.evaluate("[ringCount, bitEra, milestoneLog.slice(), milestoneBanner && milestoneBanner.text]")
        check('milestone_8', st[0]==8 and st[1]==1 and st[2]==[8] and st[3]=='8-BIT!', st)
        await c.screenshot(path=f'{OUT}/bits_milestone_8.png')
        await pg.wait_for_timeout(1800)
        await collect(pg, 8); await pg.wait_for_timeout(250)
        st=await pg.evaluate("[ringCount, bitEra, milestoneLog.slice(), milestoneBanner && milestoneBanner.text]")
        check('milestone_16', st[0]==16 and st[1]==2 and st[2]==[8,16] and st[3]=='16-BIT!', st)
        await c.screenshot(path=f'{OUT}/bits_milestone_16.png')
        # shot costs 10 bits (v0.4.2 B1; was a nibble)
        await pg.evaluate("() => { const gx=player.x, gy=world.groundY; player.facing=1; patrollers.push({x:gx+200,y:gy-30,width:30,height:30,minX:gx+180,maxX:gx+260,speed:0.5,dir:-1}); }")
        await pg.keyboard.press('c'); await pg.wait_for_timeout(150)
        st=await pg.evaluate("[ringCount, bitEra]")
        check('shot_costs_15_and_era_kept', st==[1,2], st)   # v0.4.5 bolts: SHOT_COST 15 (v0.4.2 B1: 10; was 4)
        # not enough bits
        await pg.wait_for_timeout(500)
        await pg.evaluate("ringCount=14"); await pg.keyboard.press('c'); await pg.wait_for_timeout(80)
        st=await pg.evaluate("[ringCount, ringDenyTimer>0, castState.timer, scorePopups.map(s=>s.text).filter(t=>/NEED/.test(t))]")
        check('denied_under_15', st[0]==14 and st[1] and st[2]==0 and st[3]==['NEED 15 BITS'], st)   # v0.4.5 bolts
        await pg.evaluate("ringCount=15; burstBits.length=0; patrollers.length=0; brutes.length=0; flyers.length=0;"); await pg.wait_for_timeout(600); await pg.keyboard.press('c'); await pg.wait_for_timeout(80)
        check('exactly_15_fires', await pg.evaluate("ringCount")==0, await pg.evaluate("ringCount"))
        # 100 no longer resets to 0; higher milestones chain
        await pg.wait_for_timeout(400)
        res['state_before_100']=await pg.evaluate('[gameState, gamePaused, deathState.active, patrollers.length]')
        await pg.evaluate(SAFE)
        await pg.evaluate("ringCount=99")
        await collect(pg, 2); await pg.wait_for_timeout(100)
        st=await pg.evaluate("[ringCount, bitEra, milestoneLog.slice()]")
        check('no_reset_at_100_and_32_64_hit', st[0]==101 and st[1]==4 and st[2]==[8,16,32,64], st)
        # era kept on damage scatter
        await pg.evaluate("() => { player.hurtTimer=0; shieldActive=0; }")
        # restart resets era
        res['state_before_r']=await pg.evaluate('[gameState, gamePaused, deathState.active, patrollers.length]')
        await pg.keyboard.press('r'); await pg.wait_for_timeout(300)
        await pg.wait_for_function('!fadeState.active && fadeState.alpha === 0', timeout=6000); await pg.wait_for_timeout(200); await pg.evaluate(SAFE)
        st=await pg.evaluate("[ringCount, bitEra, milestoneBanner, milestoneLog.length]"); check('restart_resets_era', st[0]<8 and st[1:]==[0,None,0], await pg.evaluate("[ringCount, bitEra, milestoneBanner]"))
        # flip gif: freeze a bit and capture each frame of the sequence from the sheet, scaled up
        frames=[]
        for i in range(32):
            data=await pg.evaluate("""(i) => { const n=BIT_FLIP_SEQ.length; const f=SB.flip[BIT_FLIP_SEQ[i % n]]; const cv=document.createElement('canvas'); cv.width=cv.height=224; const x=cv.getContext('2d'); x.fillStyle='#0d1035'; x.fillRect(0,0,224,224); const s=document.createElement('canvas'); s.width=s.height=28; const sx=s.getContext('2d'); sx.drawImage(IMG.bits, f[0],f[1],f[2],f[3],0,0,28,28); x.imageSmoothingEnabled=false; x.drawImage(s,0,0,28,28,0,0,224,224); return cv.toDataURL('image/png'); }""", i)
            import base64
            frames.append(Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGB'))
        frames[0].save(f'{OUT}/bits_flip.gif', save_all=True, append_images=frames[1:], duration=70, loop=0)
        # eras gallery for the report
        shots=[]
        for era in range(0,6):
            await pg.evaluate(f"() => {{ bitEra={era}; ringCount={[5,12,24,48,100,300][era]}; milestoneBanner = {era} ? {{ text: BIT_MILESTONES[{era}-1]+'-BIT!', timer: 60, max: 100, era: {era} }} : null; }}")
            await pg.wait_for_timeout(60)
            img=Image.open(io.BytesIO(await c.screenshot())).convert('RGB'); shots.append(img.crop((img.width-500,0,img.width,130)))
        g=Image.new('RGB',(500,130*6),(0,0,0))
        for i,im in enumerate(shots): g.paste(im,(0,130*i))
        g.save(f'{OUT}/bits_eras.png')
        await pg.evaluate("milestoneBanner=null; bitEra=1; ringCount=10; rings.length=0")
        # power-ups: three pickups + all three HUD timers
        await pg.evaluate("() => { const gx=player.x; powerups.length=0; ['magnet','shield','speed'].forEach((t,i)=>powerups.push({x:gx+140+i*70,y:world.groundY-60,width:22,height:22,type:t,velY:0,bobOff:i,timer:9999,grounded:true})); magnetTimer=240; shieldActive=200; speedBoostTimer=260; }")
        await pg.wait_for_timeout(120); await c.screenshot(path=f'{OUT}/powerups.png')
        st=await pg.evaluate("[PU_INFO.magnet.label, PU_INFO.shield.label, PU_INFO.speed.label]")
        check('powerup_labels', st==['WI-FI','FIREWALL','OVERCLOCK'], st)
        # collect each power-up through the real path
        await pg.evaluate("() => { magnetTimer=0; shieldActive=0; speedBoostTimer=0; powerups.length=0; ['magnet','shield','speed'].forEach((t,i)=>powerups.push({x:player.x,y:player.y+10,width:22,height:22,type:t,velY:0,bobOff:i,timer:9999,grounded:true})); }")
        await pg.wait_for_timeout(150)
        st=await pg.evaluate("[magnetTimer>0, shieldActive>0, speedBoostTimer>0]")
        check('powerups_collect', st==[True,True,True], st)
        # wifi pulls bits
        await pg.evaluate("() => { rings.length=0; rings.push({x:player.x+110,y:player.y,size:RING_SIZE,collected:false,bobOff:0,glintOff:0}); }")
        x0=await pg.evaluate("rings[0].x"); await pg.wait_for_timeout(60); x1=await pg.evaluate("rings.length ? rings[0].x : -1")
        check('wifi_pulls_bits', x1==-1 or x1<x0, [x0,x1])
        # visible text: no 'ring' left in UI strings
        ui=await pg.evaluate("[document.title, document.getElementById('scoreEntrySection').innerText]")
        check('no_ring_in_ui', all('ring' not in u.lower() for u in ui), ui)
        check('console_clean', not errs, errs)
        await ctx.close(); await b.close()
    finally:
        srv.terminate()
    print(json.dumps(res, indent=1)); print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
