
import asyncio, base64, io, json, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
from PIL import Image, ImageChops, ImageDraw
BUILD=os.environ.get('MAIDRUN_BUILD','/workspace/sonic/maidrun-build-d2d3d6d7/game'); OUT='/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'; URL='http://127.0.0.1:8779/'
TAG=os.environ.get('MAIDRUN_SHOT_TAG','after')
SAFE="() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; rings.length=0; lastGenX=1e9; keys.left=keys.right=false; player.velX=0; magnetTimer=0; shieldActive=0; speedBoostTimer=0; }"
# Deterministic run capture: freeze the real rAF loop, fake Date.now, step update()+draw() by hand and crop the maid from the canvas.
# The maid is pinned at x=3000 with a fixed camera so every pixel that changes inside the crop is the maid (or her own effects), not scrolling scenery.
CAP="""(args) => {
  const [oc, nsteps, vx] = args;
  window.requestAnimationFrame = () => 0;
  let T = 5e6; Date.now = () => T;
  player.x = 3000; player.velX = 0; player.facing = 1; player.onGround = true; player.y = world.groundY - player.height; player.animPhase = 0;
  keys.right = vx === 0 ? false : true; keys.left = false; speedBoostTimer = oc ? 99999 : 0;
  const out = [];
  for (let i = 0; i < nsteps; i++) {
    T += 1000/60; update(); player.x = 3000; camera.x = 2720; trailParticles.length = 0; fxParticles.length = 0; fxBursts.length = 0; draw();
    const sx = Math.round(player.x + player.width/2 - MAID_W/2 - camera.x), sy = Math.round(player.y + player.height - MAID_H);
    const CW = MAID_W + 40, CH = MAID_H + 16;   // round 15: crop follows the 1.3x maid (was a fixed 90x116 window for the 50x100 sprite)
    const t = document.createElement('canvas'); t.width = CW; t.height = CH;
    const rx = (typeof RES_SX === 'number') ? RES_SX : 1, ry = (typeof RES_SY === 'number') ? RES_SY : 1, oy = (typeof WORLD_OY === 'number') ? WORLD_OY : 0;   // round 14: backing store is device px, world drawn WORLD_OY down
    t.getContext('2d').drawImage(canvas, (sx - 20) * rx, (sy + oy - 8) * ry, CW * rx, CH * ry, 0, 0, CW, CH);
    out.push({ png: t.toDataURL('image/png'), name: (typeof playerFrameName === 'function') ? playerFrameName() : null, vx: player.velX, phase: player.animPhase });
  }
  keys.right = false; speedBoostTimer = 0;
  return out;
}"""
def decode(d): return Image.open(io.BytesIO(base64.b64decode(d.split(',')[1]))).convert('RGB')
def ndiff(a,b): return sum(1 for p in ImageChops.difference(a,b).convert('L').getdata() if p>24)
async def start(b, maid):
    ctx=await b.new_context(viewport={'width':820,'height':420}); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script(f"localStorage.setItem('maidrunMaid','{maid}')")
    await pg.goto(URL); await pg.wait_for_timeout(500)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate(SAFE)
    return ctx,pg,errs
async def capture(b, maid, oc, nsteps=130, vx=1):
    ctx,pg,errs=await start(b, maid)
    r=await pg.evaluate(CAP,[oc,nsteps,vx]); await ctx.close()
    return [dict(img=decode(x['png']), name=x['name'], vx=x['vx'], phase=x['phase']) for x in r], errs
def strip(fr, path, every=3, n=16, scale=3):
    sel=fr[60::every][:n]; w,h=sel[0]['img'].size
    S=Image.new('RGB',(w*scale*len(sel),h*scale+18),(30,30,46)); d=ImageDraw.Draw(S)
    for i,f in enumerate(sel):
        S.paste(f['img'].resize((w*scale,h*scale),Image.NEAREST),(i*w*scale,18)); d.text((i*w*scale+4,3),f"{i} {f['name'] or ''}",fill=(255,255,255))
    S.save(path)
def gif(fr, path, scale=3):
    sel=fr[60::3]; w,h=sel[0]['img'].size
    ims=[f['img'].resize((w*scale,h*scale),Image.NEAREST) for f in sel]; ims[0].save(path,save_all=True,append_images=ims[1:],duration=50,loop=0)
def transitions(names): return sum(1 for a,b in zip(names,names[1:]) if a!=b)
async def main():
    os.makedirs(OUT,exist_ok=True)
    srv=subprocess.Popen(['python3','-m','http.server','8779','--bind','127.0.0.1'],cwd=BUILD,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; ok=True
    def check(name, cond, val=None):
        nonlocal ok
        res[name]=('PASS' if cond else 'FAIL', val)
        if not cond: ok=False
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx,pg,errs=await start(b,'suki')
        maids=await pg.evaluate("() => MAIDS.map(m=>m.id)"); await ctx.close()
        check('fourteen_characters_found', len(maids)==14 and maids[-2:]==['red', 'gray'], maids)   # v0.4.2: the 12 maids + butlers Akai and Tetsu
        # ---- every maid, with and without OVERCLOCK: frames cycle run1..run4 in order, pixels change, OVERCLOCK changes nothing ----
        for m in maids:
            A,e1=await capture(b,m,False); B,e2=await capture(b,m,True)
            run=[f for f in A[30:] if f['name'] and f['name'].startswith('run')]
            seq=[f['name'] for f in run]; order=[]
            for n in seq:
                if not order or order[-1]!=n: order.append(n)
            # phase 2 D1 (2026-12-15): 8-frame run cycles (was run1..run4)
            cyc=all(int(b2[3])==int(a2[3])%8+1 for a2,b2 in zip(order,order[1:]))
            check(f'{m}_frames_cycle_run1_to_run8', set(seq)=={'run%d'%k for k in range(1,9)} and cyc and len(order)>=24, order[:10])
            # displayed pixels: consecutive samples that show different frames must differ on screen (bob + leg pose), and the whole run isn't a still image
            changes=[ndiff(x['img'],y['img']) for x,y in zip(A[40:],A[41:]) if x['name']!=y['name']]
            distinct=len({f['img'].tobytes() for f in A[40:]})
            # phase 2 D1: at full speed the 8-frame cycle repeats exactly every 20 steps (8 frames / 0.4 per step), so 20 distinct images is the
            # most a perfectly periodic run can show; >= 16 still proves frames + bob change the picture (was >= 40 for the irregular old 4-frame timing)
            check(f'{m}_displayed_pixels_change', len(changes)>=8 and min(changes)>=12 and distinct>=16, dict(minchg=min(changes) if changes else None, mean=sum(changes)/max(1,len(changes)), distinct=distinct))
            check(f'{m}_overclock_does_not_touch_run_anim', [f['name'] for f in A]==[f['name'] for f in B] and [round(f['phase'],6) for f in A]==[round(f['phase'],6) for f in B] and [f['vx'] for f in A]==[f['vx'] for f in B], dict(a=transitions([f['name'] for f in A]), b=transitions([f['name'] for f in B])))
            check(f'{m}_no_page_errors', not e1 and not e2, (e1+e2)[:2])
            if m=='suki':
                strip(A, f'{OUT}/suki_run_{TAG}.png'); gif(A, f'{OUT}/suki_run_{TAG}.gif'); strip(B, f'{OUT}/suki_run_{TAG}_overclock.png')
                # standing baseline for the report: how many pixels move when she is NOT running
                S,_=await capture(b,m,False,nsteps=100,vx=0)
                base=[ndiff(x['img'],y['img']) for x,y in zip(S[40:],S[41:])]
                check('standing_still_is_still', max(base)<=4 and all(f['name']=='stand' for f in S[10:]), dict(maxdiff=max(base)))
                print('suki run: mean px changed between consecutive different frames =', round(sum(changes)/len(changes),1), '| standing noise floor max =', max(base))
        # ---- rate scales with speed (unit-level) and is the same with OVERCLOCK on ----
        ctx,pg,errs=await start(b,'suki')
        r=await pg.evaluate("""() => { const out={}; for (const oc of [0,1]) for (const v of [1,3,6,10]) { speedBoostTimer = oc?480:0; player.onGround=true; player.velX=v; player.animPhase=0; for(let i=0;i<60;i++) updatePlayerAnim(); out[(oc?'oc':'n')+v]=player.animPhase; } speedBoostTimer=0; return out; }""")
        # phase 2 D1: frames advanced in 60 steps (= 1 s) = frames per second: 18-24 fps scaled with speed, 24 at full run speed (was ~7-14)
        check('anim_rate_increases_with_speed', r['n1']<r['n3']<r['n6']<r['n10'] and 18<=r['n1']<19 and 23.9<r['n10']<=24.01, r)
        check('anim_rate_same_under_overclock', all(r['n%d'%v]==r['oc%d'%v] for v in (1,3,6,10)), r)
        # ---- states: stand when stopped, jump in the air (phase held), run again on landing ----
        r=await pg.evaluate("""() => { player.hurtTimer=0; castState.timer=0; attackState.active=false; player.onGround=true; player.velX=0; const s=playerFrameName();
            player.velX=5; player.animPhase=2.5; const run=playerFrameName(); player.onGround=false; const jump=playerFrameName(); const ph=player.animPhase; updatePlayerAnim(); const held=player.animPhase===ph;
            player.onGround=true; player.velX=0; updatePlayerAnim(); return {s,run,jump,held,reset:player.animPhase}; }""")
        check('stand_run_jump_states', r=={'s':'stand','run':'run3','jump':'jump','held':True,'reset':0}, r)
        check('page_errors_none', not errs, errs[:2])
        await b.close()
    finally: srv.terminate()
    for k,v in res.items(): print(v[0], k, '' if v[0]=='PASS' else v[1])
    print('RESULT', 'ALL PASS' if ok else 'FAILURES', sum(1 for v in res.values() if v[0]=='PASS'), '/', len(res))
    sys.exit(0 if ok else 1)
asyncio.run(main())
