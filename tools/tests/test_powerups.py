
import asyncio, json, subprocess, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
OUT='/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'; URL='http://127.0.0.1:8777/'
SAFE="() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; rings.length=0; lastGenX=1e9; keys.left=keys.right=false; player.velX=0; magnetTimer=0; shieldActive=0; speedBoostTimer=0; }"
async def start(b, maid='mara'):
    ctx=await b.new_context(viewport={'width':820,'height':420}); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    await pg.add_init_script(f"localStorage.setItem('maidrunMaid','{maid}')")
    await pg.goto(URL); await pg.wait_for_timeout(500)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    return ctx,pg,errs
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8777','--bind','127.0.0.1'],cwd='/workspace/sonic/maidrun-build-d2d3d6d7/game',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; ok=True
    def check(name, cond, val=None):
        nonlocal ok
        res[name]=('PASS' if cond else 'FAIL', val)
        if not cond: ok=False
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx,pg,errs=await start(b); c=pg.locator('#game')
        await pg.evaluate(SAFE)
        # ---- FIREWALL: lasts past 10 s of simulated frames, no stacking, consumed by exactly one hit ----
        r=await pg.evaluate("""() => {
          const out={}; let blocks=0; const orig=SFX.shieldBlock; SFX.shieldBlock=()=>{ blocks++; };
          shieldActive=0; collectPowerup({type:'shield'}); out.afterPickup=shieldActive;
          for(let i=0;i<720;i++) update();                       // 12 s of frames
          out.after12s=shieldActive; collectPowerup({type:'shield'}); out.afterSecondPickup=shieldActive;
          // first hit: a patroller on top of the maid
          patrollers.push({x:player.x,y:player.y,width:30,height:30,minX:player.x-5,maxX:player.x+500,speed:0,dir:1});
          update(); out.afterHit1={shield:shieldActive, dying:deathState.active, blocks};
          out.enemyDestroyed=patrollers.length===0; patrollers.length=0; for(let i=0;i<80;i++) update(); out.stillAlive=!deathState.active;   // 80 frames = past the 1 s grace window
          // second hit has no shield left -> real death
          patrollers.push({x:player.x,y:player.y,width:30,height:30,minX:player.x-5,maxX:player.x+500,speed:0,dir:1});
          update(); out.afterHit2={shield:shieldActive, dying:deathState.active, blocks};
          SFX.shieldBlock=orig; return out; }""")
        check('firewall_survives_12s', r['afterPickup']>0 and r['after12s']>0, r)
        check('firewall_no_stacking', r['afterSecondPickup']==r['after12s'], r)
        check('firewall_blocks_exactly_one_hit', r['afterHit1']=={'shield':0,'dying':False,'blocks':1} and r['enemyDestroyed'] and r['stillAlive'] and r['afterHit2']['dying'] and r['afterHit2']['blocks']==1, r)
        # death -> fresh run clears everything (restart path)
        await pg.evaluate("() => { restartRun(); }"); await pg.wait_for_function('!fadeState.active && fadeState.alpha === 0', timeout=8000); await pg.wait_for_timeout(300)
        await pg.evaluate(SAFE)
        # ---- WI-FI lasts exactly 600 frames ----
        r=await pg.evaluate("""() => { magnetTimer=0; collectPowerup({type:'magnet'}); const start=magnetTimer; let n=0; while(magnetTimer>0 && n<2000){ update(); n++; } return {start, frames:n}; }""")
        check('wifi_600_frames', r['start']==600 and r['frames']==600, r)
        # ---- OVERCLOCK lasts exactly 480 frames and scales the world only ----
        r=await pg.evaluate("""() => { speedBoostTimer=0; collectPowerup({type:'speed'}); const out={start:speedBoostTimer, scale:worldScale()}; let n=0; while(speedBoostTimer>0 && n<2000){ update(); n++; } out.frames=n; out.scaleAfter=worldScale(); return out; }""")
        check('overclock_480_frames_then_normal', r['start']==480 and r['frames']==480 and r['scale']==0.5 and r['scaleAfter']==1, r)
        # ---- maid max speed identical with and without OVERCLOCK ----
        r=await pg.evaluate("""() => {
          const run=(oc)=>{ player.x=1000; player.velX=0; keys.right=true; keys.left=false; speedBoostTimer=oc?480:0; let mx=0, acc=[];
            for(let i=0;i<120;i++){ update(); mx=Math.max(mx,Math.abs(player.velX)); if(i<6) acc.push(player.velX); } keys.right=false; speedBoostTimer=0; player.velX=0; return {mx,acc}; };
          const a=run(false), b=run(true); return {normal:a, oc:b, RUN_SPEED}; }""")
        check('maid_max_speed_same_during_overclock', r['normal']['mx']==r['oc']['mx']==r['RUN_SPEED'] and r['normal']['acc']==r['oc']['acc'], r)
        # ---- maid jump identical ----
        r=await pg.evaluate("""() => {
          const jump=(oc)=>{ player.velX=0; player.y=world.groundY-player.height; player.onGround=true; speedBoostTimer=oc?480:0; keys.jumpPressed=true; keys.jump=true; let top=1e9; for(let i=0;i<50;i++){ update(); top=Math.min(top,player.y); if(i==20) keys.jump=false; } keys.jump=false; speedBoostTimer=0; for(let i=0;i<60;i++) update(); return top; };
          return [jump(false), jump(true)]; }""")
        check('maid_jump_same_during_overclock', r[0]==r[1], r)
        # ---- every enemy type moves a quarter as far per frame (round 17: OVERCLOCK viruses at 25%, was 50%) ----
        r=await pg.evaluate("""() => {
          const mk=()=>{ patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; const x=player.x+300;
            patrollers.push({x,y:world.groundY-30,width:30,height:30,minX:x-1,maxX:x+9000,speed:2,dir:1});
            brutes.push({x,y:world.groundY-40,width:44,height:40,minX:x-1,maxX:x+9000,speed:3,dir:1});
            flyers.push({x,baseY:world.groundY-120,y:world.groundY-120,width:30,height:26,minX:x-1,maxX:x+9000,speed:2,dir:1,phase:0});
            powerups.push({x:player.x+100,y:world.groundY-300,width:14,height:14,type:'magnet',velY:0,bobOff:0,timer:480,grounded:false}); };
          const sim=(oc)=>{ mk(); speedBoostTimer=oc?480:0; virusScaleCur=oc?0.25:1; /* round 17: start eased-in so the 30-frame window measures the steady 25% */ const p0=patrollers[0].x,b0=brutes[0].x,f0=flyers[0].x,c0=worldClockMs,u0=powerups[0].y; const ys=[];
            for(let i=0;i<30;i++){ update(); ys.push(flyers[0].y); } const o={p:patrollers[0].x-p0,b:brutes[0].x-b0,f:flyers[0].x-f0,clock:worldClockMs-c0,drop:powerups[0].y-u0,fy:Math.abs(flyers[0].y-(flyers[0].baseY+Math.sin(virusClockMs/1000*2.2+flyers[0].phase)*14))}; speedBoostTimer=0; return o; };
          const n=sim(false), o=sim(true); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; return {n,o}; }""")
        n,o=r['n'],r['o']
        check('patroller_quarter_speed', abs(o['p']/n['p']-0.25)<0.01, [n['p'],o['p']])
        check('brute_quarter_speed', abs(o['b']/n['b']-0.25)<0.01, [n['b'],o['b']])
        check('flyer_quarter_speed_x', abs(o['f']/n['f']-0.25)<0.01, [n['f'],o['f']])
        check('flyer_hover_bob_follows_virus_clock', n['fy']<1e-6 and o['fy']<1e-6, [n['fy'],o['fy']])
        check('enemy_animation_clock_half', abs(o['clock']/n['clock']-0.5)<0.01, [n['clock'],o['clock']])
        check('falling_drop_slowed', o['drop']<n['drop']*0.4, [n['drop'],o['drop']])
        # not applied during death or fade
        r=await pg.evaluate("() => { speedBoostTimer=480; const a=worldScale(); deathState.active=true; const b=worldScale(); deathState.active=false; fadeState.active=true; const c=worldScale(); fadeState.active=false; speedBoostTimer=0; return [a,b,c]; }")
        check('no_slowdown_in_death_or_fade', r==[0.5,1,1], r)
        # shot speed stays normal (own shots are not scaled): homing ring flies the same distance
        r=await pg.evaluate("""() => { const f=(oc)=>{ speedBoostTimer=oc?480:0; homingRings.length=0; homingRings.push({x:player.x+20,y:player.y+20,vx:5,vy:0,life:30,age:0,spin:0,col:'#fff'}); const x0=homingRings[0].x; for(let i=0;i<10;i++) update(); const d=homingRings.length? homingRings[0].x-x0 : -1; speedBoostTimer=0; homingRings.length=0; return d; }; return [f(false),f(true)]; }""")
        check('own_shots_normal_speed', r[0]==r[1] and r[0]>0, r)

        # ================= screenshots (real time) =================
        await pg.evaluate("() => { restartRun(); }"); await pg.wait_for_function('!fadeState.active && fadeState.alpha === 0', timeout=8000); await pg.wait_for_timeout(300)
        await pg.evaluate(SAFE)
        # 1) FIREWALL still up after 10+ s of real time
        await pg.evaluate("() => { shieldActive=0; collectPowerup({type:'shield'}); }")
        await pg.wait_for_timeout(10800)
        st=await pg.evaluate("[shieldActive, deathState.active]")
        check('firewall_after_10s_real_time', st[0]>0 and not st[1], st)
        await c.screenshot(path=f'{OUT}/powerups2_firewall.png')
        # 2) OVERCLOCK with a spread of enemies in view
        await pg.evaluate(SAFE)
        await pg.evaluate("""() => { const x=player.x; 
          patrollers.push({x:x+200,y:world.groundY-30,width:30,height:30,minX:x+170,maxX:x+330,speed:0,dir:1});
          brutes.push({x:x+360,y:world.groundY-40,width:44,height:40,minX:x+330,maxX:x+520,speed:2,dir:-1});
          flyers.push({x:x+260,baseY:world.groundY-120,y:world.groundY-120,width:30,height:26,minX:x+180,maxX:x+420,speed:1.5,dir:1,phase:0});
          speedBoostTimer=0; collectPowerup({type:'speed'}); }""")
        await pg.wait_for_timeout(1200)
        st=await pg.evaluate("[speedBoostTimer, worldScale(), deathState.active]")
        check('overclock_active_for_shot', st[0]>0 and st[1]==0.5 and not st[2], st)
        await c.screenshot(path=f'{OUT}/powerups2_overclock.png')
        # same scene without OVERCLOCK for a side-by-side comparison
        await pg.evaluate("() => { speedBoostTimer=0; }"); await pg.wait_for_timeout(200)
        await c.screenshot(path=f'{OUT}/powerups2_normal_compare.png')
        # 3) WI-FI pulling bits
        await pg.evaluate(SAFE)
        await pg.evaluate("""() => { const gx=player.x, gy=player.y; for(let i=0;i<6;i++) rings.push({x:gx+60+i*18,y:gy+30-(i%3)*18,size:RING_SIZE,collected:false,bobOff:i,glintOff:i});
          for(let i=0;i<4;i++) rings.push({x:gx-40-i*20,y:gy+20-(i%2)*25,size:RING_SIZE,collected:false,bobOff:i,glintOff:i}); magnetTimer=0; collectPowerup({type:'magnet'}); ringCount=3; }""")
        await pg.wait_for_timeout(120)
        d0=await pg.evaluate("rings.filter(r=>!r.collected).length")
        await c.screenshot(path=f'{OUT}/powerups2_wifi.png')
        await pg.wait_for_timeout(900)
        d1=await pg.evaluate("[rings.filter(r=>!r.collected).length, ringCount]")
        check('wifi_pulls_bits_in', d1[0]<d0 or d1[1]>3, [d0,d1])
        # HUD with all three timers
        await pg.evaluate("() => { shieldActive=1; magnetTimer=450; speedBoostTimer=200; }")
        await pg.wait_for_timeout(100); await c.screenshot(path=f'{OUT}/powerups2_hud.png')

        # ================= round 12: Doppler tint =================
        await pg.evaluate("() => { closeGameOverChoices(); document.getElementById('scoreOverlay').style.display='none'; restartRun(); }")
        await pg.wait_for_function('!fadeState.active && fadeState.alpha === 0', timeout=8000); await pg.wait_for_timeout(300)
        await pg.evaluate(SAFE)
        # enemies parked well ahead so the maid can run without touching them
        await pg.evaluate("""() => { const x=player.x; 
          patrollers.push({x:x+250,y:world.groundY-30,width:30,height:30,minX:x+240,maxX:x+290,speed:0.6,dir:1});
          brutes.push({x:x+420,y:world.groundY-40,width:44,height:40,minX:x+400,maxX:x+520,speed:0.6,dir:-1});
          flyers.push({x:x+330,baseY:world.groundY-120,y:world.groundY-120,width:30,height:26,minX:x+300,maxX:x+380,speed:0.6,dir:1,phase:0}); }""")
        # sample mean colour of the left and right edge strips (middle band, away from HUD)
        sample = """() => { const cv=document.getElementById('game'); const g=cv.getContext('2d'); const W=cv.width, H=cv.height;
          const avg=(x0)=>{ const d=g.getImageData(x0, Math.floor(H*0.35), Math.floor(W*0.08), Math.floor(H*0.3)).data; let r=0,gg=0,b=0,n=0; for(let i=0;i<d.length;i+=4){r+=d[i];gg+=d[i+1];b+=d[i+2];n++;} return [r/n,gg/n,b/n]; };
          return {left:avg(2), right:avg(W-2-Math.floor(W*0.08)), ocDir, facing:player.facing, velX:player.velX, oc:speedBoostTimer, dead:deathState.active}; }"""
        # freeze the world for sampling so the background is pixel-identical between samples
        await pg.evaluate("gamePaused = true"); await pg.wait_for_timeout(100)
        base=await pg.evaluate(sample)
        await pg.evaluate("() => { gamePaused=false; speedBoostTimer=0; player.facing=1; keys.right=true; collectPowerup({type:'speed'}); }")
        await pg.wait_for_timeout(500)
        await pg.evaluate("() => { keys.right=false; player.velX=0; player.facing=1; gamePaused=true; }"); await pg.wait_for_timeout(100)
        right=await pg.evaluate(sample)
        await pg.evaluate('gamePaused = false'); await pg.wait_for_timeout(40)
        await c.screenshot(path=f'{OUT}/powerups3_redshift_right.png')
        await pg.evaluate('gamePaused = true')
        # turn to face left while standing still
        await pg.evaluate("() => { gamePaused=false; player.facing=-1; }")
        await pg.wait_for_timeout(120)
        mid=await pg.evaluate("ocDir")
        await pg.wait_for_timeout(600)
        await pg.evaluate("gamePaused = true"); await pg.wait_for_timeout(100)
        left=await pg.evaluate(sample)
        await pg.evaluate('gamePaused = false'); await pg.wait_for_timeout(40)
        await c.screenshot(path=f'{OUT}/powerups3_redshift_left.png')
        await pg.evaluate('gamePaused = true')
        def rb(c): return c[0]-c[2]   # >0 reddish, <0 bluish
        res['doppler_samples']=[base,right,mid,left]
        check('doppler_right_blue_ahead_red_behind', right['oc']>0 and not right['dead'] and rb(right['right'])<rb(base['right'])-8 and rb(right['left'])>rb(base['left'])+8 and right['ocDir']>0.95, [base,right])
        check('doppler_left_flips_sides', left['oc']>0 and not left['dead'] and rb(left['left'])<rb(base['left'])-8 and rb(left['right'])>rb(base['right'])+8 and left['ocDir']<-0.95, [base,left])
        check('doppler_eases_not_snaps', -0.9<mid<0.9, mid)
        await pg.evaluate("() => { gamePaused=false; speedBoostTimer=0; player.facing=1; }")
        check('console_clean', not errs, errs)
        await ctx.close(); await b.close()
    finally:
        srv.terminate()
    print(json.dumps(res, indent=1)); print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
