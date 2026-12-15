
import asyncio, json, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
OUT='/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'; URL='http://127.0.0.1:8778/'
SAFE="() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; rings.length=0; corpses.length=0; lastGenX=1e9; keys.left=keys.right=false; player.velX=0; player.velY=0; player.onGround=true; player.y=world.groundY-player.height; player.x=3000; player.hurtTimer=0; player.invulnTimer=0; magnetTimer=0; shieldActive=0; speedBoostTimer=0; hitStop=0; }"
# In-page scenario helpers: put the maid and one enemy in contact (side or top), step update(), report what happened.
HELPERS="""() => {
  window.__mk = (kind, x, y) => {
    if (kind === 'ground') { const e = {x, y, width: 30, height: 30, minX: x - 5, maxX: x + 600, speed: 0, dir: 1}; patrollers.push(e); return e; }
    if (kind === 'brute')  { const e = {x, y, width: 44, height: 40, minX: x - 5, maxX: x + 600, speed: 0, dir: 1}; brutes.push(e); return e; }
    const t = (worldClockMs + 1000 / 60 * worldScale()) / 1000;           // flyer y = baseY + sin(t*2.2+phase)*14 -> pick phase so the sine is 0
    const e = {x, y, baseY: y, width: 30, height: 26, minX: x - 90, maxX: x + 90, speed: 0, dir: 1, phase: -(t * 2.2)}; flyers.push(e); return e;
  };
  window.__list = (kind) => kind === 'ground' ? patrollers : kind === 'brute' ? brutes : flyers;
  window.__dims = (kind) => kind === 'ground' ? [30, 30] : kind === 'brute' ? [44, 40] : [30, 26];
  window.__arm = () => { window.__blocks = 0; if (!window.__origBlock) window.__origBlock = SFX.shieldBlock; SFX.shieldBlock = () => { window.__blocks++; }; };
  window.__contact = (kind, mode, oc) => {
    const px = player.x, [w, h] = window.__dims(kind);
    patrollers.length = 0; brutes.length = 0; flyers.length = 0; corpses.length = 0;
    player.velX = 0; player.hurtTimer = 0; player.invulnTimer = 0; shieldActive = 1; speedBoostTimer = oc ? 480 : 0; window.__arm();
    let e;
    if (mode === 'side') {                       // standing on the ground, enemy overlapping her from the right
      player.y = world.groundY - player.height; player.onGround = true; player.velY = 0;
      const ey = kind === 'flyer' ? player.y + 20 : world.groundY - h;
      e = window.__mk(kind, px + player.width - 6, ey);
    } else if (mode === 'top') {                 // falling onto the enemy from above (overlap well inside the stomp window)
      const ey = kind === 'flyer' ? world.groundY - 130 : world.groundY - h;
      e = window.__mk(kind, px - 2, ey);
      player.y = ey - player.height + 8; player.velY = 4; player.onGround = false;
    } else {                                     // 'deep': falling but already 30 px into the enemy -> not a stomp, a real hit
      const ey = kind === 'flyer' ? world.groundY - 130 : world.groundY - h;
      e = window.__mk(kind, px - 2, ey);
      player.y = ey - player.height + 30; player.velY = 4; player.onGround = false;
    }
    const score0 = score; window.__rnd = Math.random; Math.random = () => (window.__dropRoll ?? 0.99);   // 0.99 = no power-up drop (so a drop can't re-arm the shield mid-test)
    update(); Math.random = window.__rnd;
    return { enemyAlive: window.__list(kind).includes(e), shield: shieldActive, dead: deathState.active, blocks: window.__blocks, invuln: player.invulnTimer,
             scoreGain: score - score0, corpses: corpses.length, fx: fxParticles.length + fxBursts.length };
  };
}"""
async def start(b, maid='mara'):
    ctx=await b.new_context(viewport={'width':820,'height':420}); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    await pg.add_init_script(f"localStorage.setItem('maidrunMaid','{maid}'); localStorage.setItem('maidrunMode','endless')")
    await pg.goto(URL); await pg.wait_for_timeout(500)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate(HELPERS); await pg.evaluate(SAFE)
    return ctx,pg,errs
async def fresh(pg):
    await pg.evaluate("() => restartRun()"); await pg.wait_for_function('!fadeState.active && fadeState.alpha === 0', timeout=8000); await pg.wait_for_timeout(300)
    await pg.evaluate(SAFE); await pg.evaluate("() => { camera.x = player.x - 280; }")
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8778','--bind','127.0.0.1'],cwd='/workspace/sonic/maidrun-build-d2d3d6d7/game',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; ok=True
    def check(name, cond, val=None):
        nonlocal ok
        res[name]=('PASS' if cond else 'FAIL', val)
        if not cond: ok=False
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx,pg,errs=await start(b); c=pg.locator('#game')
        # ---- pickup really arms FIREWALL (walk-through pickup path, not just collectPowerup) ----
        r=await pg.evaluate("""() => { powerups.push({x:player.x,y:player.y+30,width:14,height:14,type:'shield',velY:0,bobOff:0,timer:480,grounded:true}); update(); return shieldActive; }""")
        check('pickup_arms_firewall', r==1, r); await pg.evaluate(SAFE)
        # ---- every enemy type x side / top / deep contact, with and without OVERCLOCK ----
        for oc in (False, True):
          for kind in ('ground','brute','flyer'):
            for mode in ('side','top','deep'):
                if await pg.evaluate('deathState.active'): await fresh(pg)
                await pg.evaluate(SAFE)
                r=await pg.evaluate("(a)=>window.__contact(a[0],a[1],a[2])",[kind,mode,oc]); tag=f"{kind}_{mode}{'_oc' if oc else ''}"
                stomp = mode=='top' and kind in ('brute','flyer')       # a legit stomp is not a hit: enemy dies, FIREWALL stays armed
                if stomp:
                    check('fw_'+tag, (not r['enemyAlive']) and not r['dead'] and r['shield']==1 and r['blocks']==0 and r['invuln']==0 and r['scoreGain']>=100, r)
                else:
                    check('fw_'+tag, (not r['enemyAlive']) and not r['dead'] and r['shield']==0 and r['blocks']==1 and r['invuln']>=58 and r['scoreGain']>=100 and r['corpses']>=1 and r['fx']>5, r)
        # ---- round 17: viruses no longer drop power-ups (forced roll here) ----
        await fresh(pg)
        r=await pg.evaluate("""() => { window.__dropRoll=0.0; const out=window.__contact('ground','side',false); window.__dropRoll=undefined; return {out, drops:powerups.length}; }""")
        check('fw_kill_never_drops_powerup', r['drops']==0 and not r['out']['dead'], r)
        await fresh(pg)
        # ---- grace window: same spot, a fresh overlapping enemy of each type is ignored for 1 s, then kills ----
        for kind in ('ground','brute','flyer'):
            await fresh(pg)
            r=await pg.evaluate("""(kind) => {
              window.__contact(kind,'side',false); const out={};
              const [w,h]=window.__dims(kind);
              const mk=()=>window.__mk(kind, player.x+player.width-6, kind==='flyer'?player.y+20:world.groundY-h);
              mk(); let diedAt=-1;
              for(let i=1;i<=120;i++){ if(kind==='flyer') for(const f of flyers){ f.baseY=player.y+20; } update(); if(deathState.active){ diedAt=i; break; } }
              out.diedAt=diedAt; out.shield=shieldActive; return out; }""", kind)
            # 60 simulated frames of grace (+3 frames of hit-stop from the kill effect)
            check('grace_1s_then_vulnerable_'+kind, 60<=r['diedAt']<=64 and r['shield']==0, r)
        # ---- same instant: three different enemies overlapping at once -> exactly one dies, maid lives ----
        await fresh(pg)
        r=await pg.evaluate("""() => { window.__arm(); shieldActive=1; player.y=world.groundY-player.height; player.onGround=true; player.velY=0;
          const a=window.__mk('ground',player.x+player.width-6,world.groundY-30), b=window.__mk('brute',player.x+4,world.groundY-40), f=window.__mk('flyer',player.x,player.y+20);
          update(); return {dead:deathState.active, shield:shieldActive, blocks:window.__blocks, left:patrollers.length+brutes.length+flyers.length}; }""")
        check('simultaneous_enemies_one_dies_maid_lives', (not r['dead']) and r['shield']==0 and r['blocks']==1 and r['left']==2, r)
        # ---- no shield: contact still kills (side + deep), grace never applies ----
        for kind in ('ground','brute','flyer'):
            await fresh(pg)
            r=await pg.evaluate("""(kind) => { const [w,h]=window.__dims(kind); shieldActive=0; player.invulnTimer=0; window.__mk(kind, player.x+player.width-6, kind==='flyer'?player.y+20:world.groundY-h); update(); return deathState.active; }""", kind)
            check('no_shield_contact_kills_'+kind, r is True, r)
        # ---- pits: FIREWALL and the grace window do not stop a fall ----
        await pg.evaluate(SAFE)
        r=await pg.evaluate("""() => { shieldActive=1; player.invulnTimer=0; player.y=WORLD_H+80; player.onGround=false; update(); return {dead:deathState.active, shield:shieldActive}; }""")
        check('pit_kills_through_firewall', r['dead'], r)
        await fresh(pg)
        r=await pg.evaluate("""() => { shieldActive=0; player.invulnTimer=50; player.y=WORLD_H+80; player.onGround=false; update(); return deathState.active; }""")
        check('pit_kills_during_grace', r is True, r)
        # ---- dying/restarting clears the grace window ----
        await fresh(pg)
        r=await pg.evaluate("() => ({inv:player.invulnTimer, sh:shieldActive, dead:deathState.active})")
        check('new_run_clears_grace_and_shield', r['inv']==0 and r['sh']==0 and not r['dead'], r)
        # ---- end to end in the REAL game loop: FIREWALL up, run into a virus with the keyboard, keep running ----
        for kind in ('ground','brute'):
            await fresh(pg)
            await pg.evaluate("""(kind) => { const [w,h]=window.__dims(kind); window.__arm(); dropPowerup=function(){}; /* round 15: a random FIREWALL drop that the running maid picked up made this check flaky */ shieldActive=1; player.x=3000; camera.x=2720; window.__mk(kind, 3140, world.groundY-h); keys.right=true; keys.left=false; }""", kind)
            await pg.wait_for_timeout(2200)
            r=await pg.evaluate("""(kind) => { keys.right=false; return {dead:deathState.active, shield:shieldActive, blocks:window.__blocks, enemies:window.__list(kind).length, x:player.x}; }""", kind)
            check('realtime_run_into_'+kind+'_survives', (not r['dead']) and r['shield']==0 and r['blocks']==1 and r['enemies']==0 and r['x']>3200, r)
        check('no_page_errors', not errs, errs[:3])
        await b.close()
    finally:
        srv.terminate()
    for k,v in res.items(): print(v[0], k, '' if v[0]=='PASS' else v[1])
    print('RESULT', 'ALL PASS' if ok else 'FAILURES', sum(1 for v in res.values() if v[0]=='PASS'), '/', len(res))
    sys.exit(0 if ok else 1)
asyncio.run(main())
