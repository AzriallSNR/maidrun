import asyncio, json, subprocess, sys, time, io, base64
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
from PIL import Image, ImageChops
# round 15: 1.3x playable maids (sprite + hitbox) and the animated sky scenery.
# Baselines (apex / airtime / max gap) were measured on the v0.3.3 build with the same SIM helper: physics must be unchanged.
PORT='8782'; URL=f'http://127.0.0.1:{PORT}/'; OUT='/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'
BASE={'apex':108.75,'airFrames':59,'maxGapCleared':589}
SIM = r'''
() => {
  const SAFE = () => { groundSegments.length=0; (typeof platforms!=='undefined') && (platforms.length=0); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; rings.length=0; scatterRings && (scatterRings.length=0); corpses && (corpses.length=0); lastGenX=1e9; keys.left=keys.right=keys.jump=keys.jumpPressed=false; shieldActive=0; magnetTimer=0; speedBoostTimer=0; player.invulnTimer=0; player.hurtTimer=0; hitStop=0; deathState.active=false; };
  const out = {};
  // apex (feet height above ground) and airtime of a held jump from standing
  SAFE(); groundSegments.push({x:-1000,width:100000}); player.x=5000; player.velX=0; player.velY=0; player.y=world.groundY-player.height; player.onGround=true;
  keys.jumpPressed=true; keys.jump=true; let apex=0, n=0;
  for (let i=0;i<200;i++){ update(); const h=world.groundY-(player.y+player.height); apex=Math.max(apex,h); n++; if(i>5&&player.onGround) break; }
  keys.jump=false; out.apex=+apex.toFixed(3); out.airFrames=n;
  // longest gap cleared by a full-speed held jump launched at the very edge (binary search on real update())
  const tryGap = (gap) => {
    SAFE(); const E=5000; groundSegments.push({x:E-3000,width:3000}); groundSegments.push({x:E+gap,width:3000});
    player.x=E-60-player.width/2; player.velX=RUN_SPEED; player.velY=0; player.y=world.groundY-player.height; player.onGround=true; keys.right=true; keys.jump=false;
    let jumped=false;
    for (let i=0;i<400;i++){
      const cx=player.x+player.width/2;
      if(!jumped && cx+player.velX>=E){ keys.jumpPressed=true; keys.jump=true; jumped=true; }
      update();
      if (jumped && player.onGround && cx>E+gap) { keys.right=false; keys.jump=false; return true; }
      if (player.y>world.groundY+100) { keys.right=false; keys.jump=false; return false; }
    }
    keys.right=false; keys.jump=false; return false;
  };
  let lo=0, hi=700; while(hi-lo>1){ const m=(lo+hi)>>1; if(tryGap(m)) lo=m; else hi=m; }
  out.maxGapCleared=lo;
  return out;
}'''
async def main():
    srv=subprocess.Popen(['python3','-m','http.server',PORT,'--bind','127.0.0.1'],cwd='/workspace/sonic/maidrun-build-d2d3d6d7/game',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; ok=True
    def check(name, cond, val=None):
        nonlocal ok
        res[name]=('PASS' if cond else 'FAIL', val)
        if not cond: ok=False
        print(('PASS' if cond else 'FAIL'), name, '' if cond else val, flush=True)
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx=await b.new_context(viewport={'width':1280,'height':720}); pg=await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('maidrunMaid','suki')")
        await pg.goto(URL); await pg.wait_for_timeout(400)
        # ---------- select screen: maid sprites stay inside their cards (checked while on the select screen) ----------
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
        r=await pg.evaluate("""() => { const calls=[]; const orig=ctx.drawImage.bind(ctx); ctx.drawImage=function(img,...a){ for (let i=0;i<MAIDS.length;i++) if (img===IMG['maid_'+MAIDS[i].id] && a.length===8) calls.push([i,a[4],a[5],a[6],a[7]]); return orig(img,...a); };
          draw(); ctx.drawImage=orig; return MAIDS.map((m,i)=>{ const rc=selCardRect(i); const c=calls.find(x=>x[0]===i); return {i, card:rc, dst:c&&c.slice(1)}; }); }""")
        bad=[]
        for e in r:
            c=e['card']; d=e['dst']
            if not d: bad.append((e['i'],'not drawn')); continue
            x,y,w,h=d; figTop=y+h*0.41; figBottom=y+h*0.99; figL=x+w*0.2; figR=x+w*0.8
            if not (figL>=c['x'] and figR<=c['x']+c['w'] and figTop>=c['y'] and figBottom<=c['y']+c['h']-26): bad.append((e['i'],d,c))
        check('select_cards_figure_inside_card_all_14', not bad and len(r)==14, bad[:2])   # v0.4.2: 12 maids + butlers Akai and Tetsu
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        # ---------- scale + hitbox + ground alignment ----------
        await pg.evaluate("() => { groundSegments.length=0; (typeof platforms!=='undefined') && (platforms.length=0); groundSegments.push({x:-1000,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; rings.length=0; powerups.length=0; lastGenX=1e9; keys.left=keys.right=false; player.velX=0; player.x=5000; player.velY=0; player.y=world.groundY-player.height; player.onGround=true; }")
        await pg.wait_for_timeout(200)
        g=await pg.evaluate("""() => { const calls=[]; const orig=ctx.drawImage.bind(ctx); const mk=IMG['maid_'+curMaid().id];
          ctx.drawImage=function(img,...a){ if (img===mk && a.length===8 && a[6]>=MAID_W-1) calls.push(a.slice(4)); return orig(img,...a); };
          window.requestAnimationFrame=()=>0; update(); draw(); ctx.drawImage=orig;
          return {MAID_SCALE, MAID_W, MAID_H, pw:player.width, ph:player.height, calls, py:player.y, onGround:player.onGround, centre:player.x+player.width/2, camX:camera.x, VIEW_W, lead:VIEW_W*(typeof perk==='function'?perk('camFrac',0.30):0.30)}; }""")
        check('maid_scale_1_3', g['MAID_SCALE']==1.3 and g['MAID_W']==65 and g['MAID_H']==130, g)
        check('hitbox_scaled_with_sprite', g['pw']==31 and g['ph']==73 and abs(g['pw']/g['MAID_W']-24/50)<0.01 and abs(g['ph']/g['MAID_H']-56/100)<0.01, [g['pw'],g['ph']])
        dx,dy,dw,dh=g['calls'][-1]
        check('sprite_drawn_65x130_feet_on_ground', dw==65 and dh==130 and abs((dy+dh)-(g['py']+g['ph']))<1 and g['onGround'] and abs((dx+dw/2)-g['centre'])<1, g['calls'][-1:])
        # v0.4.3: the lead is VIEW_W * 0.30 (288), or Suki's N8 perk 0.26 (249.6); this test runs as Suki
        check('camera_lead_and_sprite_on_screen', abs(g['centre']-g['camX']-g['lead'])<20 and g['centre']-g['camX']-dw/2>0 and g['centre']-g['camX']+dw/2<g['VIEW_W'], [g['centre']-g['camX']])
        # ---------- physics unchanged: apex, airtime, max gap ----------
        s=await pg.evaluate(SIM)
        check('physics_unchanged_vs_v0_3_3', s==BASE, s)
        check('max_jump_far_exceeds_generated_gaps', s['maxGapCleared']>=await pg.evaluate("MAX_GAP+150"), s)
        # ---------- real-update jumps over generated obstacles (brute 40x44, patroller, lowest flyer) ----------
        r=await pg.evaluate("""() => {
          const out={};
          const run=(kind)=>{ groundSegments.length=0; (typeof platforms!=='undefined') && (platforms.length=0); patrollers.length=0; brutes.length=0; flyers.length=0; rings.length=0; scatterRings.length=0; powerups.length=0; lastGenX=1e9; shieldActive=0; player.invulnTimer=0; player.hurtTimer=0; deathState.active=false;
            groundSegments.push({x:-1000,width:100000}); const x0=7000; player.x=x0; player.velX=0; player.velY=0; player.y=world.groundY-player.height; player.onGround=true; keys.right=true; keys.jump=false; keys.jumpPressed=false;
            const ex=x0+260; if(kind==='brute') brutes.push({x:ex,y:world.groundY-40,width:44,height:40,minX:ex,maxX:ex,speed:0,dir:1}); else if(kind==='ground') patrollers.push({x:ex,y:world.groundY-30,width:30,height:30,minX:ex,maxX:ex,speed:0,dir:1});
            let jumped=false, alive=true; for(let i=0;i<160;i++){ if(!jumped && player.x+player.width>=ex-110){ keys.jumpPressed=true; keys.jump=true; jumped=true; } if(jumped && player.y>world.groundY-player.height-0 && i>12) keys.jump=false; update(); if(deathState.active){alive=false;break;} if(player.x>ex+200) break; }
            keys.right=false; keys.jump=false; return {alive, passed:player.x>ex+44}; };
          out.brute=run('brute'); out.ground=run('ground'); return out; }""")
        check('jump_clears_brute_and_patroller', r['brute']['alive'] and r['brute']['passed'] and r['ground']['alive'] and r['ground']['passed'], r)
        # ---------- generator, 300 seeds: gaps, obstacle heights, ring reach, flyer walk-under ----------
        r=await pg.evaluate("""(apexIn) => {
          const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
          const realRandom=Math.random; const o={seeds:0, maxGap:0, minRingY:1e9, maxEnemyH:0, minFlyerClear:1e9, brokenGap:0, ringsTooHigh:0, flyers:0, rings:0, gaps:0};
          const bodyTopAtApex = world.groundY - apexIn - player.height;   // lowest y the hitbox top reaches at the top of a jump
          for (let seed=1; seed<=300; seed++){
            Math.random=mul(seed*7919);
            groundSegments.length=0; (typeof platforms!=='undefined') && (platforms.length=0); rings.length=0; patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; lastGenX=0; genCount=0; camera.x=30000;
            generateWorld(); o.seeds++;
            for (let i=1;i<groundSegments.length;i++){ const gap=groundSegments[i].x-(groundSegments[i-1].x+groundSegments[i-1].width); if(gap>0){ o.gaps++; o.maxGap=Math.max(o.maxGap,gap); } }
            for (const e of patrollers.concat(brutes)) o.maxEnemyH=Math.max(o.maxEnemyH,e.height);
            for (const f of flyers){ o.flyers++; const bottomLow=f.baseY+14+f.height; o.minFlyerClear=Math.min(o.minFlyerClear, (world.groundY-bottomLow)-player.height); }
            // v0.4.4: bits on a platform step are reached from that step (its top, not the floor); test_platforms covers reaching the steps
            const onPlat=new Map(); if (typeof platforms!=='undefined') for (const p of platforms) for (const q of (p.rings||[])) onPlat.set(q, p);
            for (const r of rings){ o.rings++; o.minRingY=Math.min(o.minRingY,r.y); const p=onPlat.get(r); const lift=p ? world.groundY-p.top : 0; if (p) o.platRings=(o.platRings||0)+1; if (r.y + r.size + 30 <= bodyTopAtApex - lift) o.ringsTooHigh++; }
          }
          Math.random=realRandom; return o; }""", BASE['apex'])
        check('seeds_300_all_gaps_clearable', r['seeds']==300 and r['gaps']>50 and r['maxGap']<=200 and r['maxGap']+150<=BASE['maxGapCleared'], r)
        check('seeds_300_obstacles_low_enough', r['maxEnemyH']<=40 and BASE['apex']>=40+40, r)
        check('seeds_300_every_ring_reachable', r['ringsTooHigh']==0 and r['rings']>2000, r)
        check('seeds_300_flyers_walk_under_clearance', r['flyers']>20 and r['minFlyerClear']>=15, r)
        # ---------- stomp from above, WI-FI range, pickups ----------
        r=await pg.evaluate("""() => {
          const SAFE=()=>{ groundSegments.length=0; (typeof platforms!=='undefined') && (platforms.length=0); groundSegments.push({x:-1000,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; rings.length=0; scatterRings.length=0; powerups.length=0; lastGenX=1e9; keys.left=keys.right=keys.jump=false; shieldActive=0; magnetTimer=0; player.invulnTimer=0; player.hurtTimer=0; deathState.active=false; player.velX=0; player.x=9000; camera.x=8712; };
          const out={};
          for (const kind of ['brute','flyer']) { SAFE(); const e = kind==='brute' ? {x:9000-6,y:world.groundY-40,width:44,height:40,minX:8000,maxX:9500,speed:0,dir:1} : {x:9000-6,y:world.groundY-110,baseY:world.groundY-110,width:30,height:26,minX:8900,maxX:9100,speed:0,dir:1,phase:0};
            (kind==='brute'?brutes:flyers).push(e); player.y=e.y-player.height-40; player.velY=3; player.onGround=false; let n=0; while(n<60 && (kind==='brute'?brutes:flyers).length){ update(); n++; if(deathState.active) break; }
            out[kind]={killed:(kind==='brute'?brutes:flyers).length===0, dead:deathState.active, bounced:player.velY<0, vy:player.velY, n, y:player.y, oy:e.y}; }
          // WI-FI: ring 140 away is pulled in, ring 170 away is not
          SAFE(); player.y=world.groundY-player.height-200; player.velY=-0; player.onGround=false; player.velY=-0.0001; keys.jump=false;
          magnetTimer=100; const cx=player.x+player.width/2, cy=player.y+player.height/2; rings.push({x:cx+140,y:cy,size:RING_SIZE,collected:false,bobOff:0,glintOff:0},{x:cx+170,y:cy,size:RING_SIZE,collected:false,bobOff:0,glintOff:0});
          const x0=[rings[0].x,rings[1].x]; const save=player.y; update(); player.y=save; out.magnet={near:rings[0].x<x0[0], far:rings[1] ? rings[1].x===x0[1] : null};
          return out; }""")
        check('stomp_brute_and_flyer_from_above', all(r[k]['killed'] and not r[k]['dead'] and r[k]['bounced'] for k in ('brute','flyer')), r)
        check('wifi_range_unchanged_150', r['magnet']['near'] and r['magnet']['far'] is True, r['magnet'])
        # ---------- sky: non-colliding, decor only, below-sky pixels identical, rate under OVERCLOCK, perf ----------
        r=await pg.evaluate("""() => {
          const names=['groundSegments','rings','patrollers','brutes','flyers','powerups','scatterRings','corpses','explosions','fxParticles','fxBursts','trailParticles','homingRings','scorePopups'];
          const snap=()=>JSON.stringify([names.map(n=>(typeof eval(n)!=='undefined'&&eval(n).length)||0), player.x,player.y,player.velX,player.velY,score,ringCount,deathState.active,shieldActive,magnetTimer,speedBoostTimer]);
          const before=snap(); for(let i=0;i<300;i++){ skyMs=i*37; drawSkyScenery(); } const after=snap();
          return {same: before===after, hasHitbox: typeof SKY_NODES!=='undefined' && JSON.stringify(SKY_NODES).includes('width')}; }""")
        check('sky_does_not_touch_game_state', r['same'] and not r['hasHitbox'], r)
        # pixel diff: decor on vs off, same frozen state
        async def frame():
            d=await pg.evaluate("() => { window.requestAnimationFrame=()=>0; draw(); return canvas.toDataURL('image/png'); }")
            return Image.open(io.BytesIO(base64.b64decode(d.split(',')[1]))).convert('RGB')
        await pg.evaluate("() => { Date.now=()=>5e6; Math.random=()=>0.5; skyMs=33000; groundSegments.length=0; (typeof platforms!=='undefined') && (platforms.length=0); groundSegments.push({x:-1000,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; rings.length=0; player.x=3000; camera.x=2712; player.velX=0; player.y=world.groundY-player.height; keys.left=keys.right=false; milestoneBanner=null; window.__sky=drawSkyScenery; if (typeof pcbAdvance === 'function') pcbAdvance=function(){}; }")   # round 21: freeze the animated floor so the two frames differ only by the sky
        for oc in (False, True):
            await pg.evaluate(f"() => {{ speedBoostTimer={480 if oc else 0}; if (!{str(oc).lower()}) speedBoostTimer=0; ringFullFlash=0; shotFlash=0; }}")
            on=await frame()
            await pg.evaluate("() => { drawSkyScenery=function(){}; }"); off=await frame(); await pg.evaluate("() => { drawSkyScenery=window.__sky; }")
            sc=on.width/960; diff=ImageChops.difference(on,off).convert('L')
            W,H=diff.size; ys=[y for y in range(H)]
            top=diff.crop((0,0,W,int(296*sc))); bot=diff.crop((0,int(296*sc),W,H))
            nz=lambda im: sum(1 for v in im.tobytes() if v>3)
            check(f'sky_visible_only_above_playfield_oc={oc}', nz(top)>300 and nz(bot)==0, {'sky_px':nz(top),'below_px':nz(bot)})
        await pg.evaluate("() => { speedBoostTimer=0; }")
        # sky clock: normal / OVERCLOCK / paused
        r=await pg.evaluate("""() => { let T=1000; const pn=performance.now.bind(performance); performance.now=()=>T; const rate=(setup)=>{ setup(); skyLastPerf=null; draw(); const s0=skyMs; for(let i=0;i<10;i++){ T+=100; draw(); } return skyMs-s0; };
          gameState='playing'; const normal=rate(()=>{speedBoostTimer=0;gamePaused=false;}); const oc=rate(()=>{speedBoostTimer=480;gamePaused=false;}); const paused=rate(()=>{speedBoostTimer=0;gamePaused=true;}); gamePaused=false; speedBoostTimer=0; performance.now=pn; return {normal,oc,paused}; }""")
        check('sky_clock_half_speed_in_overclock_and_frozen_when_paused', abs(r['normal']-1000)<1 and abs(r['oc']-500)<1 and r['paused']==0, r)
        r=await pg.evaluate("() => { const t0=performance.now(); for(let i=0;i<400;i++){ skyMs=i*16; camera.x=i*8; drawSkyScenery(); } return (performance.now()-t0)/400; }")
        check('sky_draw_cost_under_1_5ms_per_frame', r<1.5, round(r,3))
        check('no_page_errors', not errs, errs)
        await b.close()
    finally: srv.terminate()
    print('RESULT', 'ALL PASS' if ok else 'FAILURES', sum(1 for v in res.values() if v[0]=='PASS'), '/', len(res))
asyncio.run(main())
