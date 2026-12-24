
# Round 18 tests: bit burst, corruption meter + glitch, death animation, score cards + leaderboard, restart flash.
# usage: test_round18.py [port] [build_dir] [only_restart]   (build_dir/only_restart: run against another build, e.g. the rollback, to show the flash test catches the old bug)
import asyncio, json, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
PORT = sys.argv[1] if len(sys.argv) > 1 else '8861'
BUILD = sys.argv[2] if len(sys.argv) > 2 else '/workspace/sonic/maidrun-build-d2d3d6d7/game'
ONLY_RESTART = len(sys.argv) > 3
URL = f'http://127.0.0.1:{PORT}/'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail) if detail != '' else ''), flush=True)
SAFE = """() => {
  window.requestAnimationFrame = () => 0;
  const gy = world.groundY;
  groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; rings.length=0;
  if(typeof worms!=='undefined')worms.length=0; if(typeof spywares!=='undefined')spywares.length=0;   // v0.4.8: worms / spywares left behind would add their own skip corruption
  corrupts.length=0; pickups.length=0; terminals.length=0; scorePopups.length=0; corpses.length=0; lastGenX=1e9; keys.left=keys.right=keys.jump=keys.jumpPressed=false;
  shieldActive=0; magnetTimer=0; speedBoostTimer=0; virusScaleCur=1; usbCount=0; player.invulnTimer=0; deathState.active=false; gameState='playing'; gamePaused=false;
  fadeState.active=false; fadeState.alpha=0; hitStop=0; burstBits.length=0; corruption=0; corruptDrain=0; scatterRings.length=0;
  player.x=20000; player.velX=0; player.velY=0; player.y=gy-player.height; player.onGround=true; player.facing=1; camera.x=player.x-300;
  ringCount=0; bitsTotal=0; score=0; runMaxX=player.x;
}"""
async def new_page(b, name=None, seed=None, width=1280):
    ctx = await b.new_context(viewport={'width': width, 'height': 720}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    init = "localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunMode','endless');"   # round 19: these round 18 checks are about the Endless run
    if name: init += "if(!localStorage.getItem('maidrunPlayer')) localStorage.setItem('maidrunPlayer'," + json.dumps(name) + ");"
    if seed is not None: init += "if(!localStorage.getItem('sonicScores')) localStorage.setItem('sonicScores'," + json.dumps(json.dumps(seed)) + ");"
    await pg.add_init_script(init)
    await pg.goto(URL); await pg.wait_for_timeout(300)
    return ctx, pg, errs
async def start(pg, safe=True):
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    if safe: await pg.evaluate(SAFE); await pg.wait_for_timeout(150)      # let the one queued real frame run out (loop is frozen)
async def step(pg, n, draw=False):
    return await pg.evaluate("(a)=>{for(let i=0;i<a[0];i++){update(); if(a[1]) draw();} }", [n, draw])

async def test_burst(b):
    ctx, pg, errs = await new_page(b, 'Tester'); await start(pg)
    # counts (killEnemy is the one place every kill goes through)
    c = await pg.evaluate("""() => { const o={ground:[],brute:[],flyer:[]}; for (const k of Object.keys(o)) for (let i=0;i<200;i++){ burstBits.length=0; killEnemy(k,{x:player.x+300,y:world.groundY-30,width:30,height:30}); o[k].push(burstBits.length);} burstBits.length=0; return Object.fromEntries(Object.entries(o).map(([k,v])=>[k,[Math.min(...v),Math.max(...v)]])); }""")
    check('burst counts: ground 5-6', c['ground'][0] >= 5 and c['ground'][1] <= 6 and c['ground'][1] > c['ground'][0], c['ground'])
    check('burst counts: brute 7-8', c['brute'][0] >= 7 and c['brute'][1] <= 8, c['brute'])
    check('burst counts: flyer 7-8', c['flyer'][0] >= 7 and c['flyer'][1] <= 8, c['flyer'])
    await pg.evaluate(SAFE)
    # each kill path really bursts, and the bits are all collected within 1 s even while she runs away at full speed
    paths = {
      'punch': "() => { patrollers.push({x:player.x+player.width+4,y:world.groundY-30,width:30,height:30,minX:player.x,maxX:player.x+400,speed:0,dir:1}); attackState.active=true; attackState.timer=12; }",
      'brute_stomp': "() => { const ey=world.groundY-40; brutes.push({x:player.x-2,y:ey,width:44,height:40,minX:player.x-50,maxX:player.x+400,speed:0,dir:1}); player.y=ey-player.height+8; player.velY=4; player.onGround=false; }",
      'flyer_stomp': "() => { const ey=world.groundY-130; flyers.push({x:player.x-2,y:ey,baseY:ey,width:30,height:26,minX:player.x-90,maxX:player.x+90,speed:0,dir:1,phase:-((worldClockMs+16.7)/1000*2.2)}); player.y=ey-player.height+8; player.velY=4; player.onGround=false; }",
      'firewall': "() => { shieldActive=1; patrollers.push({x:player.x+player.width-6,y:world.groundY-30,width:30,height:30,minX:player.x,maxX:player.x+400,speed:0,dir:1}); }",
      'shot': "() => { ringCount=20; patrollers.push({x:player.x+230,y:world.groundY-30,width:30,height:30,minX:player.x+200,maxX:player.x+300,speed:0,dir:1}); fireHomingRing(); }",
    }
    for name, setup in paths.items():
        await pg.evaluate(SAFE); await pg.evaluate("()=>{ringCount=ringCount||0;}")
        await pg.evaluate(setup)
        # step until the burst exists
        seen = await pg.evaluate("() => { let n=0, spawned=0; for (let i=0;i<120;i++){ update(); if (burstBits.length>spawned) spawned=burstBits.length; if (spawned>0 && burstBits.length>=spawned) {n=i;break;} } return [spawned, n]; }")
        before = await pg.evaluate("[ringCount, bitsTotal, burstBits.length]")
        # she runs away at full speed
        await pg.evaluate("()=>{ keys.right=true; }")
        frames = await pg.evaluate("() => { let f=0; while (burstBits.length && f<120) { update(); f++; } keys.right=false; return f; }")
        after = await pg.evaluate("[ringCount, bitsTotal, burstBits.length]")
        got = after[1] - before[1]
        check(f'burst from {name}: {seen[0]} bits, all collected', seen[0] >= 5 and after[2] == 0 and got == seen[0] - (seen[0]-before[2]) and after[1] >= seen[0], [seen, before, after, frames])
        check(f'burst from {name}: collected within 60 frames (1 s) of the kill', frames <= 62, frames)
    # in-flight bits are banked when she dies
    await pg.evaluate(SAFE)
    r = await pg.evaluate("() => { killEnemy('brute',{x:player.x+100,y:world.groundY-40,width:44,height:40}); const n=burstBits.length; const b0=bitsTotal; die('pit'); return [n, bitsTotal-b0, burstBits.length]; }")
    check('bits in flight are banked on death', r[0] >= 7 and r[1] == r[0] and r[2] == 0, r)
    check('no page errors (burst)', not errs, errs[:2]); await ctx.close()

async def test_corruption(b):
    ctx, pg, errs = await new_page(b, 'Tester'); await start(pg)
    r = await pg.evaluate("""() => { if(typeof worms!=='undefined')worms.length=0; if(typeof spywares!=='undefined')spywares.length=0; patrollers.push({x:camera.x-400,y:world.groundY-30,width:30,height:30,minX:camera.x-500,maxX:camera.x-300,speed:0,dir:1}); const a=corruption; update(); const b=corruption; update(); update(); return [a,b,corruption]; }""")
    check('skipped virus (left behind alive) adds 20% once', r[0] == 0 and abs(r[1] - 20) < 0.1 and abs(r[2] - 20) < 0.2, r)
    r = await pg.evaluate("""() => { const o=[]; for (const k of ['ground','brute','flyer']) { corruption=35; killEnemy(k,{x:player.x+300,y:0,width:30,height:30}); o.push(corruption); } corruption=4; killEnemy('ground',{x:0,y:0,width:30,height:30}); o.push(corruption); burstBits.length=0; return o; }""")
    check('squash lowers corruption by 10% (never below 0)', r == [25, 25, 25, 0], r)
    await pg.evaluate(SAFE)
    r = await pg.evaluate("() => { corruption=30; for (let i=0;i<120;i++) update(); return corruption; }")
    check('slow decay 0.5%/s (2 s -> -1%)', abs(r - 29) < 0.05, r)
    # full: drains 1 bit / 0.25 s, no decay while full, stops once a squash brings it below full
    await pg.evaluate(SAFE)
    r = await pg.evaluate("() => { ringCount=20; addCorruption(100); const c0=corruption; for (let i=0;i<60;i++) update(); const a=ringCount; for (let i=0;i<60;i++) update(); return [c0, a, ringCount, corruption]; }")
    check('full: 1 bit per 15 frames (0.25 s), no decay', r[0] == 100 and r[1] == 16 and r[2] == 12 and r[3] == 100, r)
    r = await pg.evaluate("() => { killEnemy('ground',{x:player.x+300,y:0,width:30,height:30}); burstBits.length=0; const c=corruption, rc=ringCount; for (let i=0;i<60;i++) update(); return [c, rc, ringCount]; }")
    check('squash below full stops the drain', r[0] == 90 and r[1] == r[2], r)
    r = await pg.evaluate("() => { ringCount=0; addCorruption(100); for (let i=0;i<60;i++) update(); return ringCount; }")
    check('drain never takes bits below 0', r == 0, r)
    # reset per run
    await pg.evaluate("() => { corruption=77; corruptDrain=5; }")
    await pg.evaluate("() => restartRun()")
    r = await pg.evaluate("[corruption, corruptDrain, bitsTotal, burstBits.length]")
    check('corruption resets with the run (restart)', r == [0, 0, 0, 0], r)
    check('tunables', await pg.evaluate("[CORRUPT_SKIP, CORRUPT_KILL, CORRUPT_DECAY_PER_S, CORRUPT_DRAIN_FRAMES, GLITCH_CAP]") == [20, 10, 0.5, 15, 0.85])
    check('no page errors (corruption)', not errs, errs[:2]); await ctx.close()

async def test_glitch(b):
    ctx, pg, errs = await new_page(b, 'Tester', width=1920); await pg.set_viewport_size({'width': 1920, 'height': 1080}); await start(pg)
    await pg.evaluate(SAFE)
    # a pit and a virus ahead; render clean and glitched at max corruption over many glitch ticks and compare
    await pg.evaluate("""() => { const gy=world.groundY, X=player.x; groundSegments.length=0; groundSegments.push({x:-1000,width:X+250+1000}); groundSegments.push({x:X+400,width:400000});
       patrollers.push({x:X+470,y:gy-30,width:30,height:30,minX:X+450,maxX:X+520,speed:0,dir:1}); camera.x=X-300; corruption=0; glitchTickOverride=null; }""")
    info = await pg.evaluate("""() => { const sx=RES_SX, sy=RES_SY, X=player.x, gy=world.groundY;
       const px0=(X+250+14-camera.x)*sx, px1=(X+400-14-camera.x)*sx, py0=(gy+WORLD_OY+10)*sy, py1=(VIEW_H-4)*sy;
       const ex=(X+470-camera.x)*sx, ey=(gy-30+WORLD_OY)*sy, ew=30*sx, eh=30*sy;
       return {pit:[Math.round(px0),Math.round(py0),Math.round(px1-px0),Math.round(py1-py0)], en:[Math.round(ex),Math.round(ey),Math.round(ew),Math.round(eh)], cw:canvas.width, ch:canvas.height}; }""")
    res = await pg.evaluate("""(info) => {
       const g = canvas.getContext('2d');
       const grab = (r) => g.getImageData(r[0], r[1], r[2], r[3]).data;
       corruption=0; glitchTickOverride=0; draw(); const cleanPit=grab(info.pit), cleanEn=grab(info.en);
       const bright=(d)=>{ let n=0; for (let i=0;i<d.length;i+=4) if (Math.max(d[i],d[i+1],d[i+2])>150) n++; return n/(d.length/4); };
       const base=bright(cleanPit); let worstPit=0, changed=0, worstEn=0;
       corruption=100;
       for (let tk=1; tk<=90; tk++) { glitchTickOverride=tk; draw(); const p=grab(info.pit), e=grab(info.en);
         worstPit=Math.max(worstPit, bright(p));
         let diff=0, any=0; for (let i=0;i<e.length;i+=4) { diff += Math.abs(e[i]-cleanEn[i])+Math.abs(e[i+1]-cleanEn[i+1])+Math.abs(e[i+2]-cleanEn[i+2]); }
         diff /= (e.length/4)*3; worstEn=Math.max(worstEn, diff);
         const full=grab([0,0,canvas.width,canvas.height]); let c=0; for (let i=0;i<full.length;i+=997*4) c+=full[i]+full[i+1]; if (tk===1) window.__c0=c; if (Math.abs(c-window.__c0)>1) changed++; }
       glitchTickOverride=null; corruption=0;
       return {base, worstPit, worstEn, changed, lvl: GLITCH_CAP}; }""", info)
    check('glitch at 100% leaves the pit interior clear of ground pixels', res['worstPit'] <= res['base'] + 0.02, res)
    # C5 (playtest 2026-12-15): 100 % is now the heaviest severity step (whole-playfield shake up to 2.6 units + short frame jumps), which displaces the
    #   whole virus a little and raises this pixel diff (~50). The virus is never torn apart; test_playtest_c1_c6 checks every step (mean < 40, worst < 60).
    check('glitch at 100% keeps the virus recognisable (worst-frame mean diff < 60/255; was < 45 before the C5 severity steps)', res['worstEn'] < 60, res['worstEn'])
    check('glitch actually varies frame to frame', res['changed'] >= 20, res['changed'])
    r = await pg.evaluate("() => { corruption=0; const a=corruptLevel(); corruption=50; const b=corruptLevel(); corruption=100; const c=corruptLevel(); return [a,b,c]; }")
    check('glitch level ramps 0 -> capped', r[0] == 0 and 0 < r[1] < r[2] <= 0.85, r)
    check('no page errors (glitch)', not errs, errs[:2]); await ctx.close()

async def test_death(b):
    ctx, pg, errs = await new_page(b); await start(pg)          # no stored name: first death asks for it
    await pg.evaluate("() => { score=300; ringCount=15; bitsTotal=40; player.x=SPAWN_X+1234; camera.x=player.x-300; runMaxX=player.x; patrollers.push({x:player.x+2,y:world.groundY-30,width:30,height:30,minX:player.x-50,maxX:player.x+100,speed:0,dir:1}); }")
    await step(pg, 1)
    r = await pg.evaluate("[deathState.active, deathState.timer, deathState.total, deathState.pieces.length, pendingScore, document.getElementById('scoreOverlay').style.display]")
    check('death starts the animation (not an instant game over)', r[0] and r[1] == 66 and r[2] == 66 and r[3] == 72 and r[4] == 300 and r[5] == 'none', r)
    secs = r[2] / 60
    check('death animation lasts 0.8-1.2 s', 0.8 <= secs <= 1.2, secs)
    # inputs during the animation must not break anything
    for k in ['r', 'R', 'ArrowRight', ' ', 'z', 'c', 'p', 'm', 'ArrowDown', 'Enter']:
        await pg.keyboard.press(k)
    await pg.evaluate("() => { keys.jumpPressed=true; keys.attackPressed=true; keys.buyPressed=true; }")
    mid = await pg.evaluate("[deathState.active, pendingScore, document.getElementById('scoreOverlay').style.display, gamePaused, score]")
    check('R and other keys are ignored mid-animation', mid[0] and mid[1] == 300 and mid[2] == 'none' and mid[3] is False and mid[4] == 0, mid)
    drawn = await pg.evaluate("""() => { let maxG=0, n=0; for (let i=0;i<70 && deathState.active;i++) { update(); draw(); maxG=Math.max(maxG, deathGlitchLevel()); n++; if (i==10) window.__mid=[deathState.pieces.some(p=>p.alpha<1), deathState.digits.length]; } return [n, maxG, window.__mid]; }""")
    check('animation runs 66 more updates (67 frames incl. the hit = 1.1 s) and draws without errors', drawn[0] == 66, drawn)
    check('screen glitch peaks during death, derez has pixels + digits', drawn[1] > 0.9, drawn)
    s = await pg.evaluate("[deathState.active, document.getElementById('scoreOverlay').style.display, document.getElementById('scoreEntrySection').style.display, document.getElementById('finalScore').textContent, document.getElementById('finalRings').textContent, document.getElementById('finalDist').textContent]")
    check('then the score card appears with score, bits, distance', s[0] is False and s[1] == 'block' and s[2] == 'block' and s[3] == '300' and s[4] == '40' and s[5] == '123', s)
    await pg.evaluate("() => { for (let i=0;i<60;i++) update(); }")
    check('card stays up (no second game over)', await pg.evaluate("document.getElementById('scoreOverlay').style.display") == 'block')
    # pit death: the derez happens on screen
    await pg.evaluate(SAFE)
    r = await pg.evaluate("() => { player.y = WORLD_H + 60; update(); return [deathState.active, deathState.ay + MAID_H, WORLD_H]; }")
    check('pit death derezzes on-screen', r[0] and r[1] <= r[2] - 15, r)
    check('no page errors (death)', not errs, errs[:2]); await ctx.close()

async def die_with(pg, score, bits=50, dist=800):
    await pg.evaluate(SAFE)
    await pg.evaluate("([s,b,d]) => { score=s; bitsTotal=b; ringCount=b; player.x=SPAWN_X+d*10; camera.x=player.x-300; runMaxX=player.x; patrollers.push({x:player.x+2,y:world.groundY-30,width:30,height:30,minX:player.x-50,maxX:player.x+100,speed:0,dir:1}); for (let i=0;i<80;i++) update(); }", [score, bits, dist])

async def test_cards(b):
    legacy = [{'name': 'OldTimer', 'score': 1500}, {'v': 2, 'id': 'z1', 'name': 'Sama', 'score': 700, 'bits': 33, 'dist': 210, 'level': 1}]
    ctx, pg, errs = await new_page(b, None, legacy); await start(pg)
    await die_with(pg, 900, 61, 555)
    r = await pg.evaluate("[document.getElementById('scoreEntrySection').style.display, getPlayerName(), Leaderboard.all().length]")
    check('first death: asks for the name once', r[0] == 'block' and r[1] == '' and r[2] == 2, r)
    await pg.fill('#nameInput', 'Tester'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200)
    rec = await pg.evaluate("Leaderboard.all().find(r=>r.name==='Tester')")
    check('record has name, score, bits, dist, id, build, ts', rec and rec['score'] == 900 and rec['bits'] == 61 and rec['dist'] == 555 and rec['v'] == 2 and rec['id'] and rec['build'] == '20261215p2' and rec['ts'] > 0, rec)
    check('name stored locally', await pg.evaluate("localStorage.getItem('maidrunPlayer')") == 'Tester')
    rows = await pg.evaluate("[...document.querySelectorAll('#leaderboardList .lbRow')].map(r=>r.innerText.replace(/\\s+/g,' ').trim())")
    check('leaderboard rows show score, bits and distance (header + 3 rows, legacy row has dashes)', len(rows) == 4 and '900' in rows[2] and '61' in rows[2] and '555m' in rows[2] and '\u2014' in rows[1], rows)
    check('own run highlighted', await pg.evaluate("document.querySelectorAll('#leaderboardList .lbMine').length") == 1)
    stats = await pg.evaluate("document.getElementById('runStats').innerText.replace(/\\s+/g,' ')")
    check('card header shows score, bits, distance', '900' in stats and '61' in stats and '555m' in stats, stats)
    check('choices open after submit', await pg.evaluate("gameOverChoicesOpen"))
    # second death: no prompt, filed straight away
    await pg.evaluate("() => restartRun()"); await pg.wait_for_timeout(50)
    await die_with(pg, 400, 20, 100)
    r = await pg.evaluate("[document.getElementById('scoreEntrySection').style.display, gameOverChoicesOpen, Leaderboard.all().filter(r=>r.name==='Tester').length]")
    check('second death: no prompt; round 23: one row per player, the lower 400 run is ignored (still one Tester row)', r[0] == 'none' and r[1] and r[2] == 1, r)
    await pg.evaluate("() => restartRun()"); await pg.wait_for_timeout(50)
    await die_with(pg, 0, 0, 0)
    r = await pg.evaluate("[gameOverChoicesOpen, Leaderboard.all().length]")
    check('score 0: card shows, nothing filed', r[0] and r[1] == 3, r)
    # name editing from the game-over screen renames this run
    await pg.evaluate("() => restartRun()"); await pg.wait_for_timeout(50)
    await die_with(pg, 450, 10, 50)
    await pg.keyboard.press('n'); await pg.wait_for_timeout(100)
    check('N on the game-over card opens the name editor', await pg.evaluate("nameEditOpen"))
    await pg.fill('#nameEditInput', 'Renamed'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(150)
    r = await pg.evaluate("[getPlayerName(), Leaderboard.all().some(r=>r.name==='Tester'&&r.score===900)&&!Leaderboard.all().some(r=>r.name==='Renamed'), nameEditOpen, gameOverChoicesOpen]")
    check('v0.4.7 item 2: rename from the game-over card updates the player name without relabeling the old Tester row', r == ['Renamed', True, False, True], r)
    # title screen: N / tap opens the editor; typing a space never starts the game
    await pg.evaluate("() => { document.getElementById('scoreOverlay').style.display='none'; closeGameOverChoices(); gamePaused=false; gameState='title'; }")
    await pg.keyboard.press('n'); await pg.wait_for_timeout(100)
    await pg.fill('#nameEditInput', ''); await pg.keyboard.type('A B'); await pg.wait_for_timeout(100)
    r = await pg.evaluate("[gameState, nameEditOpen]")
    check('title: typing in the name box does not start the game', r == ['title', True], r)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(100)
    check('title: Enter saves the name', await pg.evaluate("[getPlayerName(), nameEditOpen, gameState]") == ['A B', False, 'title'])
    await pg.keyboard.press('n'); await pg.fill('#nameEditInput', 'Nope'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
    check('title: Escape cancels', await pg.evaluate("[getPlayerName(), nameEditOpen]") == ['A B', False])
    await pg.evaluate("() => titlePointer(740, 12)"); await pg.wait_for_timeout(100)
    check('title: tapping the player chip opens the editor', await pg.evaluate("nameEditOpen"))
    await pg.keyboard.press('Escape')
    await pg.evaluate("() => viewHighScores()")
    check('title high scores table has the new columns', await pg.evaluate("document.querySelector('#leaderboardList .lbHead').innerText.replace(/\\s+/g,' ')") == '# PLAYER MAID SCORE BITS REACHED')   # round 19: DIST became REACHED (folder, or metres for Endless)
    check('no page errors (cards)', not errs, errs[:2]); await ctx.close()

async def test_queue(b):
    ctx, pg, errs = await new_page(b, 'Tester'); await start(pg)
    await pg.evaluate("""() => { window.__srv=[{v:2,id:'lan1',name:'Sama',score:99999,bits:1,dist:1,level:1,maid:'',build:'x',ts:5}]; window.__fail=true;
       Leaderboard.remote={ fetch: async()=>{ if(__fail) throw new Error('offline'); return __srv.slice(); }, submit: async(r)=>{ if(__fail) throw new Error('offline'); __srv.push(r); } }; }""")
    await die_with(pg, 123, 9, 99); await pg.wait_for_timeout(100)
    r = await pg.evaluate("[Leaderboard.pending(), __srv.length, Leaderboard.all().filter(r=>r.score===123).length]")
    check('offline: record kept locally and queued', r == [1, 1, 1], r)
    r = await pg.evaluate("async () => [await Leaderboard.refresh(), Leaderboard.all()[0].name]")
    check('offline: refresh fails quietly, local board still shown', r == [False, 'Tester'] or r[0] is False, r)
    await pg.evaluate("() => { __fail=false; window.dispatchEvent(new Event('online')); }"); await pg.wait_for_timeout(300)
    r = await pg.evaluate("[Leaderboard.pending(), __srv.length, __srv.filter(r=>r.score===123).length]")
    check("back online: queue flushed once ('online' event)", r == [0, 2, 1], r)
    r = await pg.evaluate("async () => { const ok = await Leaderboard.refresh(); const all = Leaderboard.all(); return [ok, all[0].id, all.filter(r=>r.score===123).length, Leaderboard.pending()]; }")
    check('fetch merges the shared board (no duplicates of our own record)', r == [True, 'lan1', 1, 0], r)
    r = await pg.evaluate("async () => { Leaderboard.remote.submit = async()=>{ throw new Error('x'); }; await die_noop(); }".replace("await die_noop();", "return 1;"))
    check('no page errors (queue)', not errs, errs[:2]); await ctx.close()

async def test_restart(b):
    ctx, pg, errs = await new_page(b, 'Tester')
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(1500)
    await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-1000,width:4000000}); patrollers.length=0; brutes.length=0; flyers.length=0; corrupts.length=0; lastGenX=1e9; keys.left=keys.right=false; }")
    await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(3000)
    # spy on every frame drawn (real, un-frozen game loop)
    await pg.evaluate("""() => { window.__log=[]; const od = window.draw; const tmp=document.createElement('canvas'); tmp.width=64; tmp.height=36; const tg=tmp.getContext('2d');
       window.draw = function() { od(); tg.drawImage(canvas,0,0,64,36); const d=tg.getImageData(0,0,64,36).data; const sig=[]; for (let i=0;i<d.length;i+=4) sig.push((d[i]+d[i+1]+d[i+2])/3);
         __log.push({t:performance.now(), cam:camera.x, score:score, ring:ringCount, death:deathState.active, fade:fadeState.alpha, px:player.x, sig}); }; }""")
    await pg.evaluate("() => { score=4242; ringCount=77; die('pit'); }")
    await pg.wait_for_function("document.getElementById('scoreOverlay').style.display === 'block'", timeout=5000); await pg.wait_for_timeout(200)
    ov = await pg.evaluate("[document.getElementById('scoreOverlay').style.display, gameOverChoicesOpen, camera.x, deathState.active]")
    check('setup: old run is over, card up, camera far from start', ov[0] == 'block' and ov[1] and ov[2] > 400, ov)
    await pg.keyboard.up('ArrowRight')
    if await pg.evaluate("document.getElementById('scoreEntrySection').style.display") == 'block':      # (older builds ask for the name every time)
        await pg.fill('#nameInput', 'Tester'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200)
    await pg.evaluate("() => { window.__log.length = 0; }"); await pg.wait_for_timeout(120)
    old = await pg.evaluate("__log[__log.length-1]")
    await pg.evaluate("() => { window.__log.length = 0; const orr = window.restartRun; window.restartRun = function() { __log.push({mark: true}); orr(); }; }")
    await pg.keyboard.press('r')
    await pg.wait_for_timeout(700)
    log = await pg.evaluate("__log")
    mk = [i for i, f in enumerate(log) if f.get('mark')]
    check('restart happened (marker logged)', len(mk) == 1, len(mk))
    log = log[mk[0] + 1:] if mk else log
    check('frames captured after restart', len(log) >= 10, len(log))
    n = min(len(log), 14)
    bad_state = [i for i, f in enumerate(log[:n]) if not (f['cam'] < 200 and f['px'] < 400 and not f['death'] and (f['fade'] <= 0 or (f['ring'] == 0 and f['score'] == 0)))]
    check('no frame of the old run: every frame after restart is fresh state (camera and player at the start, score and bits 0 during the fade)', not bad_state, {'bad_frames': bad_state, 'old_cam': old['cam'], 'first': {k: log[0][k] for k in ('cam','px','score','ring','death','fade')}})
    def mad(a, b2): return sum(abs(x - y) for x, y in zip(a, b2)) / len(a)
    sims = [round(mad(f['sig'], old['sig']), 1) for f in log[:10]]
    check('no frame looks like the old run (first 10 frames differ from the last old frame by > 4/255)', all(s > 4 for s in sims), sims)
    check('first frame after restart is the fresh run fading in (dark), not the old frame', log[0]['fade'] > 0.3 and sum(log[0]['sig']) / len(log[0]['sig']) < sum(old['sig']) / len(old['sig']) * 0.8, [log[0]['fade']])
    check('fade-in finishes quickly (<= 0.3 s)', await pg.evaluate("[fadeState.active, fadeState.rate]") == [False, 0.017])
    check('game is playable right after', await pg.evaluate("[gameState, gamePaused, deathState.active, document.getElementById('scoreOverlay').style.display]") == ['playing', False, False, 'none'])
    check('no page errors (restart)', not errs, errs[:2]); await ctx.close()

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', PORT, '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            if ONLY_RESTART: await test_restart(b)
            else:
                ctx, pg, _ = await new_page(b); check('build version 20261215p2', await pg.evaluate("BUILD_VER") == '20261215p2'); await ctx.close()
                for t in (test_burst, test_corruption, test_glitch, test_death, test_cards, test_queue, test_restart):
                    try: await t(b)
                    except Exception as e: check(t.__name__ + ' ran', False, repr(e)[:300])
            await b.close()
    finally: srv.terminate()
    f = [r for r in RES if not r[1]]
    print(f'\n{len(RES)-len(f)} passed, {len(f)} failed')
    sys.exit(1 if f else 0)
asyncio.run(main())
