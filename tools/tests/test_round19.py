
# Round 19 tests: folder levels + bosses (main mode), Endless option, stats screen, victory, leaderboard level field, Retry folder,
# a folder-generation fairness sweep, boss damage from every attack type, every boss pattern dodged without power-ups or attacks,
# and an autopilot (seeded depth-first search over the real engine) that clears all five folders on many seeds, each clear replayed
# from a fresh folder start with no snapshots to prove it.
# usage: test_round19.py [port] [seeds]
import asyncio, json, subprocess, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r19_autopilot import state_names, AP_JS
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
PORT = sys.argv[1] if len(sys.argv) > 1 else '8871'
N_SEEDS = int(sys.argv[2]) if len(sys.argv) > 2 else 4  # 2026-12-23 wrap-up: 4 seeds instead of 10 (light automated testing; Master play tests himself); 75% bar = 3
BUILD = os.environ.get('MAIDRUN_BUILD', '/workspace/sonic/maidrun-build-d2d3d6d7/game')
URL = f'http://127.0.0.1:{PORT}/'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:900] if detail != '' else ''), flush=True)
NAMES = state_names(open(BUILD + '/index.html').read())

async def new_page(b, name='Tester', mode=None, scores=None):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    init = "localStorage.setItem('maidrunMaid','suki');"
    if name: init += "if(!localStorage.getItem('maidrunPlayer')) localStorage.setItem('maidrunPlayer'," + json.dumps(name) + ");"
    if mode: init += "if(!localStorage.getItem('maidrunMode')) localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");"
    if scores is not None: init += "if(!localStorage.getItem('sonicScores')) localStorage.setItem('sonicScores'," + json.dumps(json.dumps(scores)) + ");"
    await pg.add_init_script(init)
    await pg.goto(URL); await pg.wait_for_timeout(300)
    return ctx, pg, errs
async def start(pg, freeze=True):
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    if freeze: await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
async def step(pg, n):
    return await pg.evaluate("(n)=>{for(let i=0;i<n;i++) update();}", n)

# put her in folder i's boss arena (boss landed and idle), clean slate, no power-ups
TO_ARENA = """(a) => { const [i, extra] = a; releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; worldClockMs=0; virusClockMs=0; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none';
  freshFolderStart(i, null); fadeState.active=false; fadeState.alpha=0; const gy=world.groundY;
  patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0;
  shieldActive=0; magnetTimer=0; speedBoostTimer=0; virusScaleCur=1; usbCount=0; player.invulnTimer=0;
  player.x=arenaX+320; player.y=gy-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1;
  for (let k=0;k<400 && !(boss && boss.state==='idle'); k++) { update(); player.invulnTimer=0; }
  if (extra) (new Function(extra))();
  return [arenaLocked, boss && boss.state, boss && boss.hp, Math.round(camera.x-arenaX)]; }"""

async def test_modes_title(b):
    ctx, pg, errs = await new_page(b)
    r = await pg.evaluate("[BUILD_VER, gameMode, titleMode, localStorage.getItem('maidrunMode')]")
    check('build version 20261215p2, Folders is the default mode', r[0] == '20261215p2' and r[1] == 'folders' and r[2] == 'folders', r)
    await pg.keyboard.press('ArrowRight'); r1 = await pg.evaluate("[titleMode, localStorage.getItem('maidrunMode')]")
    await pg.keyboard.press('ArrowLeft'); r2 = await pg.evaluate("[titleMode, localStorage.getItem('maidrunMode')]")
    check('title: Left/Right switch FOLDERS <-> ENDLESS and remember it', r1 == ['endless', 'endless'] and r2 == ['folders', 'folders'], [r1, r2])
    rects = await pg.evaluate("modeBtnRects().map(r => [r.m, r.x, r.y, r.w, r.h])")
    hs = await pg.evaluate("[TITLE_BTN_X, TITLE_SCORES_Y, TITLE_BTN_W, TITLE_BTN_H]")
    ok = all(r[2] + r[4] < hs[1] for r in rects) and rects[0][1] + rects[0][3] < rects[1][1]
    check('title: two mode buttons side by side above HIGH SCORES', ok and [r[0] for r in rects] == ['folders', 'endless'], [rects, hs])
    hit = await pg.evaluate("(r) => [titleModeHit(r[0][1]+10, r[0][2]+10), titleModeHit(r[1][1]+10, r[1][2]+10), titleModeHit(5, 5)]", rects)
    check('title: mode buttons hit-test', hit == ['folders', 'endless', None], hit)
    # click ENDLESS -> picker -> endless run
    await pg.evaluate("(r) => titlePointer(r[1][1]+20, r[1][2]+20)", rects); await pg.wait_for_timeout(300)
    st = await pg.evaluate("[gameState, titleMode]")
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    r = await pg.evaluate("[gameState, gameMode, arenaX, groundSegments.some(g=>g.arena), localStorage.getItem('maidrunMode')]")
    check('clicking ENDLESS opens the maid picker and starts an Endless run (no folder arena)', st == ['select', 'endless'] and r[:4] == ['playing', 'endless', 0, False] and r[4] == 'endless', [st, r])
    check('no page errors (title)', not errs, errs[:2]); await ctx.close()

async def test_progression(b):
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    r = await pg.evaluate("""() => ({ names: FOLDERS.map(f=>f.name), lens: FOLDERS.map(f=>f.len), idx: folderIdx, mode: gameMode, arenaX, len: curFolder().len,
        arena: groundSegments.filter(g=>g.arena).map(g=>[g.x, g.width]), lastSolid: Math.max(...groundSegments.filter(g=>!g.arena).map(g=>g.x+g.width)),
        card: folderCard, path: folderPath(0), lastGenX })""")
    check('five folders in order Desktop, Downloads, Documents, Program Files, System32', r['names'] == ['Desktop', 'Downloads', 'Documents', 'Program Files', 'System32'], r['names'])
    # D2 (2026-12-15): every folder is 3x its v0.3.9 length (8000..12000 -> 24000..36000); the old round-19 range check is updated
    check('folder lengths 24000..36000 rising (3x the v0.3.9 8000..12000)', r['lens'] == [24000, 27000, 30000, 33000, 36000] and r['lens'] == sorted(r['lens']), r['lens'])
    check('folders mode starts in Desktop with a fixed-length folder ending in one boss arena', r['mode'] == 'folders' and r['idx'] == 0 and len(r['arena']) == 1 and r['arena'][0][0] == r['arenaX'] >= r['len'] and r['arena'][0][1] >= 960 and r['lastGenX'] >= 1e12 and r['lastSolid'] <= r['arenaX'], r)
    check('title card shows the Desktop path with the player name', r['path'] == 'C:\\Users\\Tester\\Desktop' and r['card'] > 0, [r['path'], r['card']])
    paths = await pg.evaluate("[0,1,2,3,4].map(folderPath)")
    check('folder paths', paths == ['C:\\Users\\Tester\\Desktop', 'C:\\Users\\Tester\\Downloads', 'C:\\Users\\Tester\\Documents', 'C:\\Program Files', 'C:\\Windows\\System32'], paths)
    # arena does not lock before she gets there; locks once she is in
    r = await pg.evaluate("""() => { const gy=world.groundY; player.x = arenaX - 1200; player.y=gy-player.height; player.invulnTimer=999; patrollers.length=0; brutes.length=0; flyers.length=0;
        for (let i=0;i<5;i++) update(); const before=[arenaLocked, !!boss];
        player.x = arenaX + 300; for (let i=0;i<3;i++) update(); return [before, arenaLocked, boss && boss.state, Math.round(camera.x - arenaX)]; }""")
    check('arena locks (camera fixed, boss drops in) only when she enters it', r[0] == [False, False] and r[1] and r[2] == 'enter' and r[3] == 0, r)
    r = await pg.evaluate("""() => { for (let i=0;i<20;i++){ keys.left=true; update(); } keys.left=false; const lx=player.x-arenaX; for (let i=0;i<200;i++){ keys.right=true; update(); player.invulnTimer=999; } keys.right=false; return [Math.round(lx), Math.round(player.x-arenaX), Math.round(camera.x-arenaX)]; }""")
    check('arena walls keep her on the locked screen', r[0] >= 6 and r[1] <= 960 - 31 - 6 + 1 and r[2] == 0, r)
    # carry + corruption reset across a folder change
    r = await pg.evaluate("""() => { score = 4321; ringCount = 77; bitsTotal = 210; corruption = 83; shieldActive = 1; nextFolder();
        const o = [folderIdx, score, ringCount, bitsTotal, corruption, shieldActive, folderCard > 0, curFolder().name, folderPath(folderIdx), arenaX > 9000, folderEntry.score]; for (let i=0;i<12;i++) update(); return o; }""")
    check('next folder: Downloads, score + bits + FIREWALL carry, corruption resets to 0', r[0] == 1 and r[1] == 4321 and r[2] == 77 and r[3] == 210 and r[4] == 0 and r[5] == 1 and r[6] and r[7] == 'Downloads' and r[10] == 4321, r)
    # HUD draws for every folder (+ endless) without errors, progress bar moves
    r = await pg.evaluate("""() => { const out=[]; for (let i=0;i<5;i++){ freshFolderStart(i, takeCarry()); fadeState.active=false; for (let k=0;k<3;k++) update(); draw();
          player.x = (arenaX) * 0.5; draw(); out.push(curFolder().sky[0]); } return out; }""")
    check('every folder has its own sky colour and draws', len(set(r)) == 5 and not errs, r)
    # difficulty ramp: mean over seeds per folder
    ramp = await pg.evaluate("""() => { const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
        const real=Math.random, out=[];
        for (let i=0;i<5;i++){ let en=0, sp=0, ns=0, gaps=[], hz=0, len=0;
          for (let s=1;s<=1000;s++){ Math.random=mul(s*7919+i); folderIdx=i; resetWorld(0); bitEra=0; lastGenX=0; generateWorld();   // v0.4.8: 1000 seeds per folder (40 was too small: folders 3 and 4 tied)
            const L=arenaX; len+=L; const es=patrollers.concat(brutes, flyers, worms, spywares); en+=es.length; for (const e of es){ sp+=e.speed; ns++; }   // v0.4.8: worms and spywares are viruses too
            const segs=groundSegments.filter(g=>!g.arena).sort((a,b)=>a.x-b.x); for (let k=1;k<segs.length;k++){ const g=segs[k].x-(segs[k-1].x+segs[k-1].width); if (g>1) gaps.push(g); }
            hz += corrupts.length + groundSegments.filter(g=>g.bridge).length + groundSegments.filter(g=>g.rot).length; }
          out.push({ enemiesPer1k: +(en/len*1000).toFixed(2), speed: +(sp/ns).toFixed(2), gapsPer1k: +(gaps.length/len*1000).toFixed(2), maxGap: Math.round(Math.max(...gaps)), meanGap: Math.round(gaps.reduce((a,b)=>a+b,0)/gaps.length), trapsPer1k: +(hz/len*1000).toFixed(2) }); }
        Math.random=real; return out; }""")
    print('  ramp', ramp)
    inc = lambda k: all(ramp[i + 1][k] > ramp[i][k] for i in range(4))
    check('difficulty ramps folder by folder: virus density and speed rise', inc('enemiesPer1k') and inc('speed'), [(x['enemiesPer1k'], x['speed']) for x in ramp])
    check('difficulty ramps: gaps more frequent and wider, traps more frequent', ramp[4]['gapsPer1k'] > ramp[0]['gapsPer1k'] and inc('meanGap') and ramp[4]['trapsPer1k'] > ramp[0]['trapsPer1k'] * 1.5 and max(x['maxGap'] for x in ramp) <= 200, ramp)
    check('no page errors (progression)', not errs, errs[:2]); await ctx.close()

SWEEP = r'''
() => {
  const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const realRandom=Math.random, gy=world.groundY, o={runs:0, bad:[], minHazardSpacing:1e9, maxBridge:0, minBridge:1e9, unreachablePickups:0, terminalsNoGround:0, maxGap:0, arenaOk:0, hazards:0, pickups:0, terminals:0, firstHazard:[1e9,1e9,1e9,1e9,1e9], gapAfterArena:0};
  const apex=108.75, bad=(s,m)=>{ if (o.bad.length<12) o.bad.push(s+': '+m); };
  for (let fi=0; fi<5; fi++) for (let seed=1; seed<=60; seed++){
    Math.random=mul(seed*104729+fi*31); folderIdx=fi; resetWorld(0); usbFound=true; bitEra = seed%2 ? 0 : 6; trackFeaturesOn=true; lastGenX=0; generateWorld(); o.runs++;
    const F=FOLDERS[fi];
    const segs=groundSegments.slice();
    const ai=segs.findIndex(g=>g.arena), A=segs[ai];
    if (ai!==segs.length-1 || segs.filter(g=>g.arena).length!==1 || A.x<F.len || A.width<ARENA_W) bad('f'+fi+'s'+seed,'arena'); else o.arenaOk++;
    if (A && A.x - (segs[ai-1].x+segs[ai-1].width) > 0) o.gapAfterArena++;
    if (patrollers.concat(brutes, flyers).some(e=>e.x+e.width > A.x)) bad('f'+fi+'s'+seed,'enemy in arena');
    for (let k=1;k<segs.length;k++){ const g=segs[k].x-(segs[k-1].x+segs[k-1].width); o.maxGap=Math.max(o.maxGap,g); if (g>F.maxGap+0.5) bad('f'+fi+'s'+seed,'gap '+g); }
    const enemies=patrollers.concat(brutes).map(e=>[e.minX, e.maxX+e.width]).concat(flyers.map(f=>[f.minX, f.maxX+f.width]));
    const nearEnemy=(a,b,m)=>enemies.some(([l,r])=>r>a-m && l<b+m);
    const hz=[];
    for (let i=0;i<segs.length;i++){ if(!segs[i].rot) continue; let j=i; while(j+1<segs.length && segs[j+1].rot && segs[j+1].x===segs[j].x+segs[j].width) j++;
      const a=segs[i].x, b=segs[j].x+segs[j].width, pre=segs[i-1], post=segs[j+1];
      if (!pre || pre.rot || pre.bridge || pre.x+pre.width!==a || pre.width<100) bad('f'+fi+'s'+seed,'rot lead '+a);
      if (!post || post.rot || post.bridge || post.x!==b || post.width<120) bad('f'+fi+'s'+seed,'rot tail '+a);
      if (j-i+1<2 || j-i+1>4) bad('f'+fi+'s'+seed,'rot count');
      if (nearEnemy(a,b,40)) bad('f'+fi+'s'+seed,'enemy at rot '+a);
      hz.push([a,b,'rot']); i=j; }
    for (const c of corrupts){
      const s=segs.find(g=>!g.bridge && !g.rot && g.x<=c.x && g.x+g.width>=c.x+c.w);
      if (!s) { bad('f'+fi+'s'+seed,'corrupt not on ground '+c.x); continue; }
      if (c.x-s.x<150 || s.x+s.width-(c.x+c.w)<110) bad('f'+fi+'s'+seed,'corrupt runway '+c.x);
      if (nearEnemy(c.x,c.x+c.w,100)) bad('f'+fi+'s'+seed,'enemy near corrupt '+c.x);
      if (rings.some(r=>r.x+r.size>c.x-10 && r.x<c.x+c.w+10 && r.y>gy-60)) bad('f'+fi+'s'+seed,'bit on corrupt');
      hz.push([c.x,c.x+c.w,'corrupt']); }
    for (let i=0;i<segs.length;i++){ const s=segs[i]; if(!s.bridge) continue; o.maxBridge=Math.max(o.maxBridge,s.width); o.minBridge=Math.min(o.minBridge,s.width);
      const pre=segs[i-1], post=segs[i+1];
      if (!pre || pre.x+pre.width!==s.x || !post || post.x!==s.x+s.width || pre.rot || post.rot || post.arena) bad('f'+fi+'s'+seed,'bridge not anchored '+s.x);
      if (!pre || !post) continue;
      if (corrupts.some(c=>c.x>=pre.x && c.x<s.x)) bad('f'+fi+'s'+seed,'bridge right after corrupt '+s.x);
      if (corrupts.some(c=>c.x>=post.x && c.x<post.x+post.width)) bad('f'+fi+'s'+seed,'corrupt right after bridge '+s.x);
      if (patrollers.concat(brutes).some(e=>e.minX>=post.x && e.minX<post.x+post.width)) bad('f'+fi+'s'+seed,'virus right after bridge '+s.x);
      hz.push([s.x,s.x+s.width,'bridge']); }
    hz.sort((a,b)=>a[0]-b[0]); o.hazards+=hz.length; if (hz.length) o.firstHazard[fi]=Math.min(o.firstHazard[fi], hz[0][0]);
    for (let i=1;i<hz.length;i++){ const d=hz[i][0]-hz[i-1][1]; o.minHazardSpacing=Math.min(o.minHazardSpacing,d); if (d<300) bad('f'+fi+'s'+seed,'hazards too close '+d); }
    if (hz.some(h=>h[1] > A.x - 200)) bad('f'+fi+'s'+seed,'hazard at the arena door');
    for (const t of terminals){ o.terminals++;
      if (!segs.some(g=>!g.bridge && !g.rot && !g.arena && g.x<=t.x-8 && g.x+g.width>=t.x+t.w+8) && !(t.plat && platforms.some(q => q === t.plat && t.x >= q.x - 1 && t.x + t.w <= q.x + q.w + 1 && Math.abs(t.by - q.top) < 1))) o.terminalsNoGround++;   // v0.4.4 platforms: a port on a step stands on that step
      if (hz.some(([a,b])=>b>t.x-300 && a<t.x+t.w+300)) bad('f'+fi+'s'+seed,'terminal near trap '+t.x);
      if (nearEnemy(t.x,t.x+t.w,100)) bad('f'+fi+'s'+seed,'terminal near virus '+t.x); }
    for (const p of pickups){ o.pickups++; const rise=gy-p.y; if (rise - p.h/2 > apex + player.height - 10 && !platforms.some(q => p.x >= q.x && p.x <= q.x + q.w && p.y < q.top && q.top - p.y <= apex + player.height)) o.unreachablePickups++; }   // v0.4.4 platforms: a pickup on a platform step is reached from that step
  }
  Math.random=realRandom; bitEra=0; folderIdx=0;
  return o;
}'''
async def test_fairness(b):
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    t0 = time.time(); s = await pg.evaluate(SWEEP)
    print('  sweep', round(time.time() - t0, 1), 's', {k: v for k, v in s.items() if k != 'bad'}, flush=True)
    check('folder sweep (5 folders x 60 seeds): existing hazard/pickup/terminal fairness rules all hold', s['runs'] == 300 and not s['bad'], s['bad'])
    check('folder sweep: one boss arena at the end of every folder, no viruses inside it, no hazard at its door', s['arenaOk'] == 300, s['arenaOk'])
    check('folder sweep: hazard spacing >= 300, gaps within the folder cap (<= 200), bridges 110-200', s['minHazardSpacing'] >= 300 and s['maxGap'] <= 200 and 110 <= s['minBridge'] and s['maxBridge'] <= 200, [s['minHazardSpacing'], s['maxGap'], s['minBridge'], s['maxBridge']])
    check('folder sweep: pickups reachable, terminals on solid ground, every hazard type appears', s['unreachablePickups'] == 0 and s['terminalsNoGround'] == 0 and s['hazards'] > 300 and s['pickups'] > 120 and s['terminals'] > 200, s)
    check('no page errors (fairness)', not errs, errs[:2]); await ctx.close()

async def test_boss_damage(b):
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    hp = await pg.evaluate("BOSSES.map(d => d.hp)")
    check('boss HP rises per folder (final boss biggest)', hp == sorted(hp) and hp[-1] == max(hp) and len(set(hp)) == 5, hp)
    r = await pg.evaluate(TO_ARENA, [0, None])
    check('arena: boss lands and idles, HP full', r[0] and r[1] == 'idle' and r[2] == hp[0], r)
    out = {}
    # stomp
    out['stomp'] = await pg.evaluate("""() => { const b=boss; b.state='stun'; b.t=999; b.inv=0; const h0=b.hp; player.x=b.x+b.width/2-player.width/2; player.y=b.y-player.height-6; player.velY=3; player.onGround=false;
        b.prevFeet=player.y+player.height; let n=0; while (b.hp===h0 && n<20){ update(); n++; } return [h0-b.hp, player.velY < 0, b.flash>0, b.inv>0, deathState.active]; }""")
    # punch: one hit per swing
    out['punch'] = await pg.evaluate("""() => { const b=boss; b.inv=0; b.state='stun'; b.t=999; const gy=world.groundY; player.y=gy-player.height; player.onGround=true; player.velY=0; player.velX=0;
        player.x=b.x-player.width-10; player.facing=1; const h0=b.hp; keys.attackPressed=true; keys.attack=true; for(let i=0;i<30;i++){ update(); b.inv=0; } keys.attack=false; return [h0-b.hp, deathState.active]; }""")
    # shot (homing) costs bits and hits
    out['shot'] = await pg.evaluate("""() => { const b=boss; b.inv=0; b.state='stun'; b.t=999; const gy=world.groundY; player.x=b.x-320; player.y=gy-player.height; player.onGround=true; player.facing=1; ringCount=20;
        const h0=b.hp; fireHomingRing(); let n=0; while (b.hp===h0 && n<120){ update(); n++; } return [h0-b.hp, 20-ringCount, n, deathState.active]; }""")
    # FIREWALL contact: shield breaks, boss takes 3, she survives
    out['firewall'] = await pg.evaluate("""() => { const b=boss; b.inv=0; b.state='stun'; b.t=999; const gy=world.groundY; player.invulnTimer=0; shieldActive=1; player.y=gy-player.height; player.onGround=true; player.velY=0;
        player.x=b.x-player.width+8; player.velX=2; hitStop=0; const h0=b.hp; update(); return [h0-b.hp, shieldActive, player.invulnTimer>0, deathState.active]; }""")
    # contact without shield = death
    out['contact'] = await pg.evaluate("""() => { const b=boss; b.inv=0; b.state='stun'; b.t=999; const gy=world.groundY; for(let i=0;i<70;i++) update(); player.invulnTimer=0; shieldActive=0; player.y=gy-player.height; player.onGround=true;
        player.x=b.x+10; update(); const d=deathState.active; deathState.active=false; return d; }""")
    print('  damage', out)
    check('stomp = 2 damage, she bounces, hit flash + i-frames', out['stomp'][0] == 2 and out['stomp'][1] and out['stomp'][2] and out['stomp'][3] and not out['stomp'][4], out['stomp'])
    check('punch = 1 damage, once per swing', out['punch'] == [1, False], out['punch'])
    check('lightning shot homes onto the boss: 2 damage for 15 bits (v0.4.5 bolts: SHOT_COST 15; v0.4.2 B1 was 10)', out['shot'][0] == 2 and out['shot'][1] == 15 and not out['shot'][3], out['shot'])
    check('FIREWALL on contact: shield breaks, boss takes 3, she survives with grace', out['firewall'][0] == 3 and out['firewall'][1] == 0 and out['firewall'][2] and not out['firewall'][3], out['firewall'])
    check('boss contact without FIREWALL kills', out['contact'] is True, out['contact'])
    # i-frames stop double hits
    r = await pg.evaluate("() => { const b=boss; b.inv=0; const h0=b.hp; damageBoss(1,'punch',0,0); damageBoss(1,'punch',0,0); return h0-b.hp; }")
    check('boss i-frames: two hits in the same moment count once', r == 1, r)
    # OVERCLOCK: boss at 25%
    r = await pg.evaluate("""() => { const b=boss; const run=()=>{ b.state='dash'; b.dir=1; b.x=arenaX+200; b.dashTo=arenaX+700; const x0=b.x; hitStop=0; update(); const dx=b.x-x0;
          b.state='tele'; b.t=40; hitStop=0; update(); const dt=40-b.t; return [+dx.toFixed(3), +dt.toFixed(3), +virusScale().toFixed(3)]; };
        player.x=arenaX+20; player.invulnTimer=999; speedBoostTimer=0; virusScaleCur=1; const n=run();
        speedBoostTimer=900; for (let i=0;i<120;i++){ b.state='stun'; b.t=99; hitStop=0; update(); player.invulnTimer=999; } const o=run(); speedBoostTimer=0; virusScaleCur=1; return [n, o]; }""")
    check('OVERCLOCK slows the boss to 25% (dash speed and telegraph timer)', r[1][2] == 0.25 and abs(r[1][0] - r[0][0] * 0.25) < 0.01 and abs(r[1][1] - r[0][1] * 0.25) < 0.01, r)
    # HP bar drawn: sample pixels where the bar is
    r = await pg.evaluate("""() => { boss.hp = Math.ceil(boss.maxHp/2); boss.flash=0; draw(); const c=document.getElementById('gameCanvas') || document.querySelector('canvas'); const g=c.getContext('2d');
        const sx=c.width/VIEW_W, sy=c.height/VIEW_H; const px=(x,y)=>Array.from(g.getImageData(Math.round(x*sx), Math.round(y*sy), 1, 1).data).slice(0,3);
        const X=(VIEW_W-420)/2; return [px(X+20, 57), px(X+400, 57)]; }""")
    check('boss HP bar drawn (left filled in boss colour, right empty)', sum(r[0]) > 250 and sum(r[1]) < 150, r)
    check('no page errors (boss damage)', not errs, errs[:2]); await ctx.close()

async def test_patterns(b):
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    await pg.evaluate(AP_JS, NAMES)
    pats = await pg.evaluate("BOSSES.map(d => d.pats)")
    check('patterns escalate per folder (2 -> 3 -> ... final boss uses all 4)', [len(p) for p in pats] == [2, 3, 3, 3, 4] and pats[0] == ['dash', 'lob'] and set(pats[4]) == {'dash', 'lob', 'shock', 'spawn'}, pats)
    total, okc, na, fails = 0, 0, 0, []
    for fi in range(5):
        for pat in pats[fi]:
            for pos in (40, 230, 430, 880):
                for enr in ([False, True] if fi == 4 else [False]):
                    extra = f"""const b=boss; b.enraged={'true' if enr else 'false'}; const P={json.dumps(pat)}; b.pi=BOSSES[{fi}].pats.indexOf(P)-1; b.state='idle'; b.t=1; b.patsDone=0;
                        player.x=arenaX+{pos}; if (player.x+player.width > b.x-20 && player.x < b.x+b.width+20) player.x = b.x-140; window.__P=P;"""
                    r = await pg.evaluate(TO_ARENA, [fi, extra])
                    started = await pg.evaluate("() => { update(); return boss.pat === window.__P ? 'ok' : boss.pat; }")
                    if started != 'ok': na += 1; continue
                    total += 1
                    res = await pg.evaluate("() => { const r = AP.search({ noAttack: true, maxNodes: 6000, done: \"boss.patsDone >= 1 && boss.state === 'idle' && !bossShots.length && !bossWaves.length && !bossBlasts.length\" }); delete r.trace; return [r, boss.hp, boss.maxHp, shieldActive, virusScaleCur]; }")
                    if res[0]['ok'] and res[1] == res[2] and res[3] == 0 and res[4] == 1: okc += 1
                    else: fails.append([fi, pat, pos, enr, res])
    print('  patterns', total, okc, 'n/a', na, fails[:3])
    check(f'every boss pattern in every folder is dodged from 4 start spots with no power-ups and no attacks ({okc}/{total})', total >= 50 and okc == total, fails[:4])
    # telegraph lengths and a reaction window exist for each pattern type
    tele = await pg.evaluate("BOSSES.map(d => d.tele)")
    check('every attack is telegraphed (>= 38 frames, shrinking per folder)', tele == sorted(tele, reverse=True) and min(tele) >= 38, tele)
    check('no page errors (patterns)', not errs, errs[:2]); await ctx.close()

async def test_exit_stats_victory(b):
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    r = await pg.evaluate(TO_ARENA, [0, None])
    r = await pg.evaluate("""() => { const e=exitRect(); player.invulnTimer=999; boss.state='stun'; boss.t=9999; player.x=e.x+10; update(); const locked=[exitOpen, folderOverlayOpen];
        player.x=arenaX+100; const s0=score, b0=bitsTotal; boss.inv=0; boss.hp=1; damageBoss(2,'shot',boss.x,boss.y); const st=boss.state; let n=0; while(!exitOpen && n<300){ update(); n++; player.invulnTimer=999; }
        return [locked, st, n, exitOpen, score-s0, bitsTotal-b0, bossPieces.length >= 0]; }""")
    check('exit stays locked while the boss lives', r[0] == [False, False], r)
    check('defeat: derez + big bit burst (>= 30 bits), +1000 score, exit opens after the animation', r[1] == 'dying' and 90 <= r[2] <= 120 and r[3] and r[4] >= 1000 and r[5] >= 30, r)
    r = await pg.evaluate("""() => { const e=exitRect(); player.x=e.x+12; folderStats.squashed=3; folderStats.skipped=2; folderStats.corrPeak=64; update();
        return [folderOverlayOpen, gamePaused, document.getElementById('folderOverlay').style.display, document.getElementById('foTitle').textContent, document.getElementById('foStats').innerText, document.getElementById('foContinue').innerText, folderStats.frames]; }""")
    txt = r[4]
    check('touching the open exit clears the folder: stats screen, game paused', r[0] and r[1] and r[2] == 'block' and r[3] == 'DESKTOP CLEAN', r[:4])
    check('stats screen shows folder time, bits, bugs squashed, bugs skipped, corruption and score', all(k in txt for k in ('Folder time', 'Bits', 'Bugs squashed', 'Bugs skipped', 'Corruption', 'Score')) and 'peak 64%' in txt, txt)
    check('stats screen continue button names the next folder', 'Downloads' in r[5], r[5])
    await pg.screenshot(path='/tmp/r19_test_stats.png')
    # keys are swallowed under the overlay; P can't unpause it
    r2 = await pg.evaluate("() => { const x=player.x; return x; }")
    await pg.keyboard.press('p'); await pg.keyboard.press('ArrowRight')
    r3 = await pg.evaluate("[gamePaused, folderOverlayOpen]")
    check('stats screen: P / arrows do nothing underneath', r3 == [True, True], r3)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(50)
    r = await pg.evaluate("() => { for(let i=0;i<12;i++) update(); return [folderOverlayOpen, gamePaused, folderIdx, corruption, curFolder().name, arenaLocked, Math.round(player.x)]; }")
    check('Enter continues to Downloads at its start', r[:3] == [False, False, 1] and r[3] == 0 and r[4] == 'Downloads' and not r[5] and r[6] < 200, r)
    # click continue works too
    await pg.evaluate(TO_ARENA, [1, "boss.hp=0; bossDefeated(); for(let i=0;i<120;i++) update(); player.x=exitRect().x+12; update();"])
    await pg.click('#foContinue'); await pg.wait_for_timeout(50)
    r = await pg.evaluate("[folderOverlayOpen, folderIdx]")
    check('clicking Continue also works', r == [False, 2], r)
    # victory after System32
    r = await pg.evaluate(TO_ARENA, [4, "score=50000; boss.hp=0; bossDefeated(); for(let i=0;i<120;i++) update(); window.__s=score; player.x=exitRect().x+12; update();"])
    v = await pg.evaluate("[runVictory, score - window.__s, document.getElementById('foTitle').textContent, document.getElementById('foStats').innerText, document.getElementById('foContinue').innerText]")
    check('System32 clear = victory screen with the victory bonus', v[0] and v[1] == 25000 and 'SYSTEM CLEAN' in v[2] and 'Victory bonus' in v[3] and 'Finish' in v[4], v)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200)
    r = await pg.evaluate("""() => { const all = Leaderboard.all(); const mine = all.find(x => x.id === (lastRun && lastRun.id));
        return [document.getElementById('scoreOverlay').style.display, document.getElementById('lbHeading').textContent, mine && mine.level, mine && mine.mode, document.getElementById('goRetryBtn').style.display,
                Array.from(document.querySelectorAll('#leaderboardList .lbRow')).map(r => r.innerText.replace(/\\s+/g,' ')).slice(0,3)]; }""")
    check('victory ends the run with the card: SYSTEM CLEAN heading, record level 6 shown as ALL, no Retry', r[0] == 'block' and 'SYSTEM CLEAN' in r[1] and r[2] == 6 and r[3] == 'folders' and r[4] == 'none' and any('ALL' in x for x in r[5]), r)
    check('no page errors (exit/stats/victory)', not errs, errs[:2]); await ctx.close()

async def die_now(pg):
    await pg.evaluate("() => { player.invulnTimer=0; shieldActive=0; die('test'); for (let i=0;i<90;i++) update(); }")
    await pg.wait_for_timeout(100)

async def test_leaderboard_retry(b):
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    # die in Desktop: level 1, no Retry button
    await pg.evaluate("() => { score = 900; }")
    await die_now(pg)
    r = await pg.evaluate("""() => { const mine = Leaderboard.all().find(x => x.id === lastRun.id); return [mine.level, mine.mode, mine.retries, document.getElementById('goRetryBtn').style.display,
        document.querySelector('#leaderboardList .lbHead').innerText.replace(/\\s+/g,' '), document.getElementById('runStats').innerText.replace(/\\s+/g,' ')]; }""")
    check('record stores the folder reached in level (Desktop = 1, mode folders)', r[0] == 1 and r[1] == 'folders' and r[2] == 0, r)
    check('leaderboard has a REACHED column; card shows FOLDER', 'REACHED' in r[4] and 'FOLDER' in r[5] and 'Desk' in r[5], r[4:])
    check('no Retry folder on Desktop (it would just be Restart)', r[3] == 'none', r[3])
    await pg.keyboard.press('r'); await pg.wait_for_timeout(100)
    # reach Documents (folder 3) with an entry score, then die there with more
    r = await pg.evaluate("""() => { score = 3000; ringCount = 40; bitsTotal = 120; nextFolder(); for(let i=0;i<12;i++) update(); score = 6000; nextFolder(); for(let i=0;i<12;i++) update();
        const e = [folderIdx, folderEntry.score, folderEntry.ringCount]; score = 7777; ringCount = 99; corruption = 50; return e; }""")
    await die_now(pg)
    d = await pg.evaluate("""() => { const mine = Leaderboard.all().find(x => x.id === lastRun.id); return [mine.level, mine.score, mine.retries, document.getElementById('goRetryBtn').style.display, runId, mine.run]; }""")
    check('die in Documents: level 3, Retry folder offered', r[0] == 2 and d[0] == 3 and d[1] == 7777 and d[3] == '', [r, d])
    await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowRight')
    sel = await pg.evaluate("goChoiceIndex")
    await pg.keyboard.press('ArrowRight'); sel2 = await pg.evaluate("goChoiceIndex")
    check('arrow keys cycle all three game-over choices', sel == 2 and sel2 == 0, [sel, sel2])
    await pg.keyboard.press('f'); await pg.wait_for_timeout(100)
    r2 = await pg.evaluate("() => { const o = [folderIdx, score, ringCount, bitsTotal, corruption, runRetries, gamePaused, document.getElementById('scoreOverlay').style.display, Math.round(player.x), runId]; for(let i=0;i<12;i++) update(); return o; return [folderIdx, score, ringCount, bitsTotal, corruption, runRetries, gamePaused, document.getElementById('scoreOverlay').style.display, Math.round(player.x), runId]; }")
    # the opening bit at the spawn point can be collected (+1) while this test waits 100 ms with the game loop running: a pre-existing ~1-in-3 random flake
    # (reproduced on released v0.3.9: folderEntry.ringCount is 41 instead of 40 in ~4 of 12 fresh runs), so compare with the recorded entry value, allowing that one bit
    # v0.4.4 amendment (Master 2026-12-17 06:20): any retry resets the score to 0 (was: back to the folder entry score 6000)
    check('F = Retry folder: restarts Documents at its start with the entry bits, score 0 (v0.4.4 amendment), corruption 0', r2[0] == 2 and r2[1] == 0 and r2[2] in (r[2], r[2] + 1) and r2[4] == 0 and r2[5] == 1 and not r2[6] and r2[7] == 'none' and r2[8] < 200 and r2[9] == d[4], r2)
    # die again lower: the run keeps one row (best score) ...
    await pg.evaluate("() => { score = 6500; }")
    await die_now(pg)
    rows = await pg.evaluate("(run) => Leaderboard.all().filter(x => x.run === run).map(x => [x.score, x.retries, x.level])", d[4])
    check('one leaderboard row per run: a lower retry score does not add a second row', rows == [[7777, 0, 3]], rows)
    # ... and a higher one after Retry (v0.4.4 amendment: a retried run can NOT enter the high-score table, so the row stays 7777;
    #     was: it replaced the row and was flagged retries=2)
    await pg.keyboard.press('f'); await pg.wait_for_timeout(100)
    await pg.evaluate("() => { for(let i=0;i<12;i++) update(); score = 9100; nextFolder(); for(let i=0;i<12;i++) update(); score = 9900; }")
    await die_now(pg)
    rows = await pg.evaluate("(run) => Leaderboard.all().filter(x => x.run === run).map(x => [x.score, x.retries, x.level])", d[4])
    marks = await pg.evaluate("Array.from(document.querySelectorAll('#leaderboardList .lbRow')).filter(r => r.querySelector('.lbRetry')).map(r => r.innerText.replace(/\\s+/g,' '))")
    check('v0.4.4 amendment: a higher score after Retry does not enter the table, the clean row 7777 stays', rows == [[7777, 0, 3]], rows)
    note = await pg.evaluate("document.getElementById('retriedNote') ? document.getElementById('retriedNote').style.display : 'missing'")
    check('v0.4.4 amendment: no retried run is listed (no ↺ marker), and "Retried run, no high score" is shown instead', len(marks) == 0 and note == 'block', [marks, note])
    # normalising older records: endless + legacy rows show distance
    r = await pg.evaluate("""() => [reachText(lbNormalise({name:'a', score:1, dist:812, level:1})), reachText(lbNormalise({name:'b', score:1, dist:50, mode:'endless', level:0})), reachText({mode:'folders', level:6}), reachText({mode:'folders', level:5})]""")
    check('REACHED: legacy/endless rows show metres, folder rows the folder, 6 = ALL', r == ['812m', '50m', '\u2605 ALL', 'Sys32'], r)
    check('no page errors (leaderboard/retry)', not errs, errs[:2]); await ctx.close()

async def test_endless(b):
    ctx, pg, errs = await new_page(b, mode='endless'); await start(pg)
    r = await pg.evaluate("""() => { const gy=world.groundY; patrollers.length=0; brutes.length=0; flyers.length=0; player.invulnTimer=99999; shieldActive=0;
        groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=60; let k=0; for (let i=0;i<1500;i++){ keys.right=true; update(); player.invulnTimer=99999; } keys.right=false;
        return [gameMode, arenaX, groundSegments.some(g=>g.arena), arenaLocked, !!boss, Math.round(player.x), folderStats === null || gameMode==='endless']; }""")
    check('Endless: no folders, no arena, no boss however far she runs', r[0] == 'endless' and r[1] == 0 and not r[2] and not r[3] and not r[4] and r[5] > 12000, r)
    r = await pg.evaluate("""() => { resetWorld(0); camera.x = 0; lastGenX = 0; generateWorld(); const a = lastGenX; camera.x = 50000; generateWorld(); return [a < 3000 + 600,  /* v0.4.4: Endless starts 1300 ahead of the view instead of 800 */ lastGenX > 50000, LV().gapChance === GAP_CHANCE, LV().trapStart === TRAP_START_X, LV().pat]; }""")
    check('Endless keeps the streaming generator and its original tuning', r == [True, True, True, True, 0.3], r)
    await pg.evaluate("() => { score = 1234; runMaxX = SPAWN_X + 5000; }")
    await die_now(pg)
    r = await pg.evaluate("() => { const m = Leaderboard.all().find(x => x.id === lastRun.id); return [m.mode, m.level, m.dist, m.retries, document.getElementById('goRetryBtn').style.display, document.getElementById('runStats').innerText.includes('DISTANCE')]; }")
    check('Endless record: mode endless, level 0, distance kept, no Retry folder', r == ['endless', 0, 500, 0, 'none', True], r)
    r = await pg.evaluate("() => { draw(); return true; }")
    check('no page errors (endless)', not errs, errs[:2]); await ctx.close()

async def test_autopilot(b, seeds, no_shots=False):
    tag = 'seeded'
    START = """(a) => { const [seed, i, carry, noShots] = a; AP.seed(seed);
      releaseAllKeys(); folderOverlayOpen=false; document.getElementById('folderOverlay').style.display='none'; gamePaused=false;
      if (i === 0) { placePlayerAtSpawn(); resetWorld(0); beginRun(); fadeState.active=false; } else { freshFolderStart(i, carry); }
      if (noShots) ringCount = 0;
      worldClockMs = 0; virusClockMs = 0; for (let k=0;k<12;k++) update(); return [folderIdx, arenaX]; }"""
    results = []
    t_all = time.time()
    for seed in seeds:
        ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
        await pg.evaluate(AP_JS, NAMES)
        carry = None; row = [seed]
        for i in range(5):
            fs = seed * 1000 + i
            await pg.evaluate(START, [fs, i, carry, no_shots])
            res = await pg.evaluate("""() => { const s0 = AP.snap(); let r; for (let at = 0; at < 4; at++) { AP.restore(s0); r = AP.search({ maxNodes: 40000, shuffle: at * 7919 }); r.attempt = at; if (r.ok) break; }
              // v0.4.6: same fallback as ap_compare.py. The v0.4.5 bolts make the shooting boss search run out of budget more often, although every boss can be
              //   beaten with stomps / punches only (no-shot bosses 10/10). Retry with shooting off (no-shot boss settings), then with shooting and a larger budget.
              if (!r.ok) { for (let at = 0; at < 4; at++) { AP.restore(s0); r = AP.search({ maxNodes: 200000, arenaMul: 6, maxPats: 160, noShoot: true, shuffle: at * 7919 }); r.attempt = at; r.fallback = 'noshoot'; if (r.ok) break; } }
              if (!r.ok) { for (let at = 0; at < 2; at++) { AP.restore(s0); r = AP.search({ maxNodes: 200000, arenaMul: 6, maxPats: 160, shuffle: at * 7919 }); r.attempt = at; r.fallback = 'bigshoot'; if (r.ok) break; } }
              window.__tr = r.trace; delete r.trace; return r; }""")
            if not res['ok']: row.append(['search', i, res]); break
            await pg.evaluate(START, [fs, i, carry, no_shots])
            rep = await pg.evaluate("() => AP.replay(window.__tr)")
            st = await pg.evaluate("() => ({ clear: folderOverlayOpen, victory: runVictory, hits: boss && boss.hits, hp: boss && boss.hp, frames: folderStats.frames, score })")
            if not (rep['ok'] and st['clear'] and st['hp'] == 0): row.append(['replay', i, rep, st]); break
            row.append([i, res['steps'], st['frames'], st['hits']])
            carry = await pg.evaluate("() => takeCarry()")
        row.append({'victory': await pg.evaluate("runVictory"), 'errs': errs[:2]})
        results.append(row)
        print('  autopilot', tag, json.dumps(row)[:400], flush=True)
        await ctx.close()
    good = [r for r in results if r[-1]['victory'] and not r[-1]['errs'] and len(r) == 7]
    bad_replay = [r for r in results if any(isinstance(x, list) and x and x[0] == 'replay' for x in r)]
    any_errs = [r for r in results if r[-1]['errs']]
    return results, good, bad_replay, any_errs
    print('  autopilot time', round(time.time() - t_all, 1), 's', flush=True)
    return results, good

async def test_bosses_without_shots(b):
    # D7 (2026-12-15): boss HP is doubled, so the stomp/punch-only fights are about twice as long; the search budget went from 40000 nodes / 70 patterns
    # (v0.3.9) to 400000 / 160 (MEGAVIRUS.SYS from the far start spot needs ~186000 nodes; every boss is still beaten, replayed, with 0 shots).
    ctx, pg, errs = await new_page(b, mode='folders'); await start(pg)
    await pg.evaluate(AP_JS, NAMES)
    rows, good = [], 0
    for fi in range(5):
        for k, pos in enumerate((80, 520)):
            extra = f"ringCount = 0; player.x = arenaX + {pos}; if (player.x + player.width > boss.x - 20 && player.x < boss.x + boss.width + 20) player.x = boss.x - 160;"
            seed = 500 + fi * 10 + k
            await pg.evaluate("(s) => AP.seed(s)", seed); await pg.evaluate(TO_ARENA, [fi, extra])
            res = await pg.evaluate("""() => { const s0 = AP.snap(); let r; for (let at = 0; at < 10; at++) { AP.restore(s0); r = AP.search({ maxNodes: 400000, maxPats: 160, shuffle: at * 7919, noShoot: true, done: "boss && boss.state === 'dead'" }); r.attempt = at; if (r.ok) break; }
                window.__tr = r.trace; delete r.trace; return r; }""")
            rep = None
            if res['ok']:
                await pg.evaluate("(s) => AP.seed(s)", seed); await pg.evaluate(TO_ARENA, [fi, extra])
                rep = await pg.evaluate("() => { const r = AP.replay(window.__tr); return [r, boss && boss.state, boss && boss.hits, ringCount >= 0, homingRings.length]; }")
            ok = res['ok'] and rep and rep[1] == 'dead' and rep[2]['shot'] == 0
            good += ok
            rows.append([fi, pos, res.get('steps'), res.get('attempt'), rep and rep[2]])
    print('  bosses without shots', rows, flush=True)
    check(f'every boss (all 5) beaten with NO lightning shots, only stomps/punches, from 2 start spots each, replayed ({good}/10)', good == 10, rows)
    check('no page errors (no-shot bosses)', not errs, errs[:2]); await ctx.close()

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', PORT, '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            # R19_ONLY=autopilot: run only the seeded autopilot section (e.g. to carry on after a timeout), same checks and pass condition
            for t in (() if os.environ.get('R19_ONLY') == 'autopilot' else (test_modes_title, test_progression, test_fairness, test_boss_damage, test_patterns, test_exit_stats_victory, test_leaderboard_retry, test_endless) + (() if os.environ.get('R19_SKIP_BOSS_NOSHOT') == '1' else (test_bosses_without_shots,))):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran', False, repr(e)[:400])
            if os.environ.get('R19_SKIP_AUTOPILOT') == '1':
                print('  autopilot skipped (R19_SKIP_AUTOPILOT=1; covered by Mara autopilot)', flush=True)
            else:
              try:
                first = int(os.environ.get('R19_SEED_FROM', '1'))  # small start-seed option, e.g. R19_SEED_FROM=2 with 1 seed runs only seed 2
                seeds = list(range(first, first + N_SEEDS))
                res, good, bad_replay, any_errs = await test_autopilot(b, seeds)
                # Master's decision 2026-12-23 (16:09): Mara winning 75% of her autopilot runs is a success. Budget losses beyond that do not fail;
                #   replay mismatches and page errors still fail.
                need = -(-3 * len(seeds) // 4)
                check(f'autopilot clears all five folders (bosses included) on {len(good)}/{len(seeds)} seeds (pass bar 75% = {need}, Master 2026-12-23), every clear replayed from a fresh folder start', len(good) >= need, [r for r in res if r not in good][:3])
                check('autopilot: no replay mismatch and no page errors on any seed', not bad_replay and not any_errs, [bad_replay[:2], any_errs[:2]])
                hits = {}
                for r in good:
                    for f in r[1:6]:
                        for k, v in (f[3] or {}).items(): hits[k] = hits.get(k, 0) + v
                print('  autopilot boss hits by type', hits)
              except Exception as e: check('autopilot ran', False, repr(e)[:400])
            await b.close()
    finally: srv.terminate()
    f = [r for r in RES if not r[1]]
    print(f'\n{len(RES)-len(f)} passed, {len(f)} failed')
    sys.exit(1 if f else 0)
asyncio.run(main())
