import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intro_seen_shim
from r19_autopilot import state_names, AP_JS

BUILD = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'game'))
PORT = 9010
PASS = FAIL = 0
GROUPS = {}
def check(name, ok, detail=None):
    global PASS, FAIL
    group = name.split(':', 1)[0]
    g = GROUPS.setdefault(group, [0, 0])
    if ok: PASS += 1; g[0] += 1; print('PASS', name)
    else:
        FAIL += 1; g[1] += 1; print('FAIL', name, '|', detail)

async def main():
    srv = subprocess.Popen(['python3','-m','http.server',str(PORT),'--bind','127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.7)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME','/usr/bin/google-chrome'))
            ctx = await b.new_context(viewport={'width':1280,'height':720})
            pg = await ctx.new_page(); errs=[]
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script("localStorage.setItem('maidrunIntroSeen','1');localStorage.setItem('maidrunStartAsked','1');localStorage.setItem('maidrunMaid','mara');localStorage.setItem('maidrunMode','folders');")
            await pg.goto(f'http://127.0.0.1:{PORT}/')
            await pg.wait_for_timeout(400)
            await pg.evaluate("window.requestAnimationFrame = () => 0")
            await pg.evaluate("""() => {
              window.testSeed = (n) => {
                let a = n;
                Math.random = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a>>>15, 1|a); t = t + Math.imul(t ^ t>>>7, 61|t) ^ t; return ((t ^ t>>>14)>>>0)/4294967296; };
              };
              window.testSeed(410);
            }""")

            cache = await pg.evaluate("""() => {
              testSeed(410);
              selectedMaid = MAIDS.findIndex(m => m.id === 'mara');
              gameMode = 'folders'; gameState = 'playing'; freshFolderStart(0, null); fadeState.active = false;
              const out = {};
              cacheState = 'empty';
              collectPowerup({type:'magnet'});
              out.stored = cacheState;
              const released = releaseCache();
              out.released = released; out.afterRelease = cacheState; out.magnet = magnetTimer > 0;
              magnetTimer = 0;
              collectPowerup({type:'speed'});
              out.nextUsed = speedBoostTimer > 0 && cacheState === 'none';
              collectPowerup({type:'cache'});
              out.newCache = cacheState;
              collectPowerup({type:'ping'});
              out.storedAgain = cacheState;
              // refused release
              cacheState = 'shield'; shieldActive = 1;
              const refused = releaseCache();
              out.refused = refused === false && cacheState === 'shield' && shieldActive === 1;
              // save restore
              shieldActive = 0; cacheState = 'magnet';
              const k = checkpoints[0]; activateCkpt(k);
              const saved = k.snap.cacheState;
              releaseCache();
              const afterUse = cacheState;
              die('virus'); deathState.active = true;
              saveRetry(); fadeState.active = false;
              out.save = { saved, afterUse, restored: cacheState };
              // saved with no cache
              cacheState = 'none'; activateCkpt(checkpoints[0]);
              cacheState = 'empty'; collectPowerup({type:'magnet'}); releaseCache();
              saveRetry(); fadeState.active = false;
              out.saveNone = cacheState;

              draw();
              cacheState = 'empty';
              collectPowerup({type:'speed'});
              document.getElementById('touchCache').dispatchEvent(new MouseEvent('mousedown', {bubbles:true}));
              out.touch = cacheState;
              return out;
            }""")
            check('CACHE: stores next power-up and release removes the Cache', cache['stored']=='magnet' and cache['released'] and cache['afterRelease']=='none' and cache['magnet'], cache)
            check('CACHE: next power-up activates, new Cache works', cache['nextUsed'] and cache['newCache']=='empty' and cache['storedAgain']=='ping', cache)
            check('CACHE: refused release keeps Cache and contents', cache['refused'], cache)
            check('CACHE: RETRY FROM SAVE restores saved Cache, or none', cache['save']['saved']=='magnet' and cache['save']['afterUse']=='none' and cache['save']['restored']=='magnet' and cache['saveNone']=='none', cache)

            check('CACHE: touch button releases and removes the Cache', cache['touch']=='none', cache)

            await pg.evaluate("() => { releaseAllKeys(); fadeState.active=false; gameState='playing'; cacheState='empty'; collectPowerup({type:'magnet'}); }")
            await pg.keyboard.press('v')
            key_cache = await pg.evaluate("() => cacheState")
            check('CACHE: V key releases and removes the Cache', key_cache=='none', key_cache)

            rating = await pg.evaluate("""() => {
              const g = (sq, sk, peak) => diskHealthGrade({squashed: sq, skipped: sk, corrPeak: peak});
              // health = round((cleared + (100-peak))/2)
              const rows = [];
              const cases = [
                ['S', g(100,0,0)],
                ['S', g(90,10,10)],
                ['A', g(75,25,25)],
                ['A', g(89,11,11)],
                ['B', g(60,40,40)],
                ['B', g(74,26,26)],
                ['C', g(40,60,60)],
                ['C', g(59,41,41)],
                ['D', g(0,100,100)],
                ['D', g(39,61,61)],
                ['S', g(0,0,0)],
              ];
              // boundary: cleared 100, peak 20 => (100+80)/2 = 90 S
              // cleared 100, peak 21 => (100+79)/2 = 89.5 -> 90 S
              // cleared 100, peak 22 => (100+78)/2 = 89 A
              return { cases, b90: g(100,0,20), b895: g(100,0,21), b89: g(100,0,22), zero: g(0,0,0) };
            }""")
            bad = [c for c in rating['cases'] if c[0] != c[1]]
            check('Rating: grades and zero-bug case', not bad and rating['zero']=='S', rating)
            check('Rating: boundaries around S/A', rating['b90']=='S' and rating['b89']=='A', rating)

            overlay = await pg.evaluate("""() => {
              gameMode='folders'; gameState='playing'; freshFolderStart(0, null); fadeState.active=false;
              folderStats.squashed = 8; folderStats.skipped = 2; folderStats.corrPeak = 10;
              const before = score;
              showFolderOverlay(false);
              const html = document.getElementById('foStats').innerHTML;
              const iH = html.indexOf('Disk health'); const iS = html.indexOf('Score');
              folderIdx = 4; runVictory = true;
              folderStats.squashed = 1; folderStats.skipped = 9; folderStats.corrPeak = 80;
              runTotals = { frames: 1, squashed: 100, skipped: 0 };
              showFolderOverlay(true);
              const html2 = document.getElementById('foStats').innerHTML;
              return { html, order: iH>=0 && iS>iH, grade: diskHealthGrade(folderStats), html2, scoreSame: score===before, finalHas: html2.includes('Disk health') && html2.indexOf('Disk health') < html2.indexOf('Final score') };
            }""")
            check('Rating: row above Score on folder and final screens', overlay['order'] and overlay['finalHas'] and overlay['scoreSame'] and 'D' in overlay['html2'], {k: overlay[k] for k in overlay if k not in ('html','html2')})

            await pg.evaluate("() => { folderOverlayOpen=false; document.getElementById('folderOverlay').style.display='none'; runVictory=false; }")
            floors = await pg.evaluate("""() => {
              const targets = [8,14,20,26,32];
              const bad = [], short = [0,0,0,0,0];
              let folders = 0;
              for (let seed=1; seed<=20; seed++) for (let f=0; f<5; f++) {
                // Capture the patches just before thinning, to check which ones were kept.
                const originalThin = window.thinCorruptedFloors;
                let before = null, bitsBefore = null;
                window.thinCorruptedFloors = function() {
                  before = corrupts.map(c => c.x).sort((a,b)=>a-b);
                  bitsBefore = rings.length;
                  return originalThin.apply(this, arguments);
                };
                testSeed(seed*1000+f);
                gameMode='folders'; gameState='playing';
                try { freshFolderStart(f, {score:0, ringCount:0, bitsTotal:0, bitEra:0, milestoneLog:[], shieldActive:0, usbCount:0, usbFound:true}); }
                finally { window.thinCorruptedFloors = originalThin; }
                folders++;
                if (!before) { bad.push({seed,f,why:'not thinned'}); continue; }
                const N=targets[f], expected=[];
                if (before.length < N) { short[f]++; expected.push(...before); }
                else if (before.length === N) expected.push(...before);
                else for (let k=0;k<N;k++) expected.push(before[Math.floor((k+0.5)*before.length/N)]);
                const actual=corrupts.map(c=>c.x).sort((a,b)=>a-b);
                if (JSON.stringify(actual)!==JSON.stringify(expected) || rings.length!==bitsBefore) bad.push({seed,f,before:before.length,actual:actual.length});
              }
              return {folders,bad,short};
            }""")
            check('Corrupted floors: 100 folders keep the specified evenly spaced patches and their bits', floors['folders']==100 and not floors['bad'], floors)

            bounce = await pg.evaluate("""() => {
              function setup() {
                testSeed(410);
                gameMode='folders'; gameState='playing'; releaseAllKeys();
                freshFolderStart(1, null); fadeState.active=false;
                patrollers.length=0; brutes.length=0; flyers.length=0; worms.length=0; spywares.length=0;
                const c=corrupts.slice().sort((a,b)=>a.x-b.x).find(x=>x.x>800) || corrupts[0];
                corrupts=[c];
                return c;
              }
              function runCase(dir, moving, slideOn, edge) {
                const c=setup();
                corruption=0;
                let x0;
                if (edge === 'behind') {
                  // The exit point lies behind her: she should still travel only the 40 minimum forward.
                  x0 = dir>0 ? c.x+c.w+10 : c.x-player.width-10;
                } else if (edge) {
                  x0 = dir>0 ? c.x+c.w-5 : c.x+5-player.width;
                } else {
                  x0 = dir>0 ? c.x+8 : c.x+c.w-player.width-8;
                }
                player.x=x0;
                player.y=groundYAt(player.x+player.width/2)-player.height;
                player.onGround=true; player.velY=0; player.facing=dir;
                player.velX=moving ? dir*8 : 0;
                keys.right=dir>0 && moving; keys.left=dir<0 && moving;
                if (slideOn) { startSlide(); slide.dir=dir; slide.spd=8; player.velX=dir*8; }
                if (edge === 'behind') startCorruptBounce(c); else update();
                const corr1=corruption, started=bounce.active, sx=player.x, planned=bounce.dist;
                keys.right=keys.left=false;
                let maxUp=0, frames=0;
                while (bounce.active && frames<240) {
                  update(); frames++;
                  maxUp=Math.max(maxUp,world.groundY-(player.y+player.height));
                }
                const lx=player.x, feet=player.y+player.height;
                const landed=player.onGround && Math.abs(feet-groundYAt(player.x+player.width/2))<1.5;
                const outside=dir>0 ? lx >= c.x+c.w+4-0.01 : lx+player.width <= c.x-4+0.01;
                const travelled=(lx-sx)*dir;
                const exit=dir>0 ? c.x+c.w+4 : c.x-4-player.width;
                const expected=Math.max(40,(exit-sx)*dir);
                let again=0;
                if (edge !== 'behind') {
                  const before=corruption;
                  player.x=c.x+6; player.y=groundYAt(player.x+player.width/2)-player.height; player.onGround=true; player.velX=0;
                  update();
                  again=Math.round((corruption-before)*10)/10;
                  // corruption naturally fades; a second +20 would still be obvious
                }
                return {dir,moving,slideOn,edge,corr1:Math.round(corr1*10)/10,started,frames,maxUp:Math.round(maxUp),landed,outside,spent:c.spent,again,travelled:Math.round(travelled*100)/100,expected:Math.round(expected*100)/100,planned,x:Math.round(lx),patch:[Math.round(c.x),Math.round(c.w)]};
              }
              return [
                runCase(1,true,false,false), runCase(-1,true,false,false),
                runCase(1,false,false,false), runCase(-1,false,false,false),
                runCase(1,true,true,false),
                runCase(1,false,false,true), runCase(-1,false,false,true),
                runCase(1,true,false,'behind'), runCase(-1,true,false,'behind')
              ];
            }""")
            for c in bounce:
                if c['edge']=='behind':
                    check(f"Bounce: dir={c['dir']} exit point behind her travels the 40 minimum", c['started'] and abs(c['planned']-40)<0.01 and abs(c['travelled']-40)<0.6, c)
                else:
                    check(f"Bounce: dir={c['dir']} moving={c['moving']} slide={c['slideOn']} nearExit={c['edge']}", c['started'] and c['landed'] and c['outside'] and c['spent'] and 19.5<=c['corr1']<=20.5 and c['again']<=0 and c['maxUp']>20 and abs(c['travelled']-c['expected'])<0.6, c)

            bits = await pg.evaluate("""() => {
              testSeed(410);
              gameMode='folders'; gameState='playing'; freshFolderStart(1, null); fadeState.active=false;
              const k = checkpoints[0];
              // put bits on both sides
              const before = rings.filter(r => r.x < k.x - 200).slice(0, 3);
              const after = rings.filter(r => r.x > k.x + 80).slice(0, 4);
              const snap = r => ({x:r.x, y:r.y, ox:r.origX, oy:r.origY});
              const origBefore = before.map(r => ({x:r.x,y:r.y}));
              const origAfter = after.map(r => ({x:r.x,y:r.y}));
              activateCkpt(k);
              magnetTimer = 600;
              // drag bits by moving player near them
              for (const r of before.concat(after)) {
                player.x = r.x - 20; player.y = r.y - 20;
                for (let i=0;i<8;i++) update();
              }
              const moved = after.some(r => r.origX !== undefined && (Math.abs(r.x-r.origX)>1 || Math.abs(r.y-r.origY)>1));
              // collect some after bits
              if (after[0]) after[0].collected = true;
              die('virus');
              saveRetry(); fadeState.active=false;
              const rx = ckptRespawnX(k);
              const afterOk = after.every((r,i) => {
                const ox = origAfter[i].x;
                if (ox < rx) return true;
                return Math.abs(r.x-ox)<0.01 && Math.abs(r.y-origAfter[i].y)<0.01 && !r.collected;
              });
              const beforeUnchanged = before.every((r,i) => {
                const ox = origBefore[i].x;
                if (ox >= rx) return Math.abs(r.x-ox)<0.01 && !r.collected;
                return true;
              });
              return { moved, afterOk, beforeUnchanged, rx: Math.round(rx), nAfter: after.length, nBefore: before.length, ringCount };
            }""")
            check('Bits: RETRY FROM SAVE restores original positions from respawn point on', bits['moved'] and bits['afterOk'] and bits['beforeUnchanged'] and bits['ringCount']==0, bits)

            ports = await pg.evaluate("""() => {
              // Independent implementation of section 5 of the v0.4.10 spec.
              const gap = (l1,r1,l2,r2) => Math.max(0, l1-r2, l2-r1);
              const overlap = (l1,r1,l2,r2) => l1 < r2 && l2 < r1;
              function violations(t) {
                const left=t.x, right=t.x+40, out=[];
                const blocks=[];
                for (const c of fclusters) {
                  let a=c.x-60/2, b=c.x+60/2;
                  for (const n of c.files) {
                    const width=n.f ? 40 : 36;
                    a=Math.min(a,c.x+n.dx-width/2);
                    b=Math.max(b,c.x+n.dx+width/2);
                  }
                  blocks.push(['cluster',a,b]);
                }
                for (const f of cfiles) blocks.push(['corrupted file',f.x-20,f.x+20]);
                const onPlatform=!!t.plat;
                const bottom=t.by !== undefined ? t.by : (onPlatform ? t.plat.top : world.groundY);
                let ownAllowed=false;
                if (onPlatform) {
                  ownAllowed=left >= t.plat.x+10 && right <= t.plat.x+t.plat.w-10;
                  if (!ownAllowed) out.push('too close to end of own platform');
                }
                for (const p of platforms) {
                  if (onPlatform && p===t.plat && ownAllowed) continue;
                  if (onPlatform && p!==t.plat && p.top >= bottom) continue;
                  blocks.push(['platform',p.x,p.x+p.w]);
                }
                for (const [kind,a,b] of blocks) if (gap(left,right,a,b)<40) out.push(kind);
                return out;
              }
              function gen(seed,f,off) {
                testSeed(seed);
                portFixOff=off; gameMode='folders'; gameState='playing';
                freshFolderStart(f,{score:0,ringCount:0,bitsTotal:0,bitEra:0,milestoneLog:[],shieldActive:0,usbCount:0,usbFound:true});
                fadeState.active=false;
              }
              const issues=[];
              let folders=0, moved=0, stuck=0, mismatch=0, portCount=0, baselineViolations=0, afterViolations=0;
              const short=[0,0,0,0,0], targets=[8,14,20,26,32];
              let pickupGuard=null;
              for (let seed=1;seed<=20;seed++) for (let f=0;f<5;f++) {
                const s=seed*1000+f;
                gen(s,f,true);
                const before=terminals.map(t=>t.x);
                window.__lastBefore=terminals.map(t=>!!t.plat);
                const beforePatches=corrupts.map(c=>c.x);
                baselineViolations += terminals.filter(t=>violations(t).length).length;
                gen(s,f,false);
                folders++;
                if (corrupts.length<targets[f]) short[f]++;
                stuck += portFixInfo.stuck.length;
                portCount += terminals.length;
                if (terminals.length!==before.length) { mismatch++; continue; }
                if (JSON.stringify(beforePatches)!==JSON.stringify(corrupts.map(c=>c.x))) issues.push({seed,f,why:'port fix changed patches'});
                terminals.forEach((t,i)=>{
                  const v=violations(t);
                  if (v.length) { afterViolations++; issues.push({seed,f,x:t.x,why:v}); }
                });
                // Record is rebuilt by comparing positions; include platform-to-floor changes from the disabled run's records.
                const captured=window.__lastBefore;
                let folderMoved=0;
                terminals.forEach((t,i)=>{
                  if (Math.abs(t.x-before[i])<0.001 && !!t.plat===captured[i]) return;
                  folderMoved++; moved++;
                  const a=t.x,b=t.x+40, bad=[];
                  if (!t.plat) {
                    if (hills.some(h=>overlap(a,b,h.x,h.x1)||overlap(a,b,h.x2,h.x3))) bad.push('ramp');
                    if (tunnels.some(q=>overlap(a,b,q.x,q.x+q.w))) bad.push('tunnel');
                    if (fans.some(q=>overlap(a,b,q.x,q.x+q.w))) bad.push('fan');
                    if (fans.some(q=>overlap(a,b,q.cx-300,q.platB+300))) bad.push('fan span');
                    const y=groundYAt(t.x+20);
                    if ((t.by===undefined?world.groundY:t.by)!==y) bad.push('wrong floor height');
                  } else {
                    if (!t.plat.port || t.by!==t.plat.top) bad.push('platform link');
                  }
                  if (ducts.some(d=>overlap(a,b,d.x,d.x+d.w))) bad.push('duct');
                  if (pickups.some(q=>overlap(a,b,q.x-q.w/2,q.x+q.w/2))) bad.push('pickup');
                  if (b>arenaX-300) bad.push('boss arena');
                  const enemies=patrollers.concat(brutes,flyers,worms,spywares);
                  for (const e of enemies) {
                    const lo=Math.min(e.x,e.minX), hi=Math.max(e.x,e.maxX)+e.width;
                    if (gap(a,b,lo,hi)<100) { bad.push('virus'); break; }
                  }
                  if (corrupts.some(c=>gap(a,b,c.x,c.x+c.w)<100)) bad.push('corrupted floor');
                  if (checkpoints.some(k=>gap(a,b,k.x-20,k.x+20)<160)) bad.push('save gate');
                  if (terminals.some(o=>o!==t&&gap(a,b,o.x,o.x+40)<160)) bad.push('other port');
                  if (bad.length) issues.push({seed,f,x:t.x,why:bad});
                });
                if (folderMoved!==portFixInfo.moved) issues.push({seed,f,why:'moved count mismatch',folderMoved,reported:portFixInfo.moved});
              }
              portFixOff=false;
              return {folders,moved,stuck,mismatch,portCount,baselineViolations,afterViolations,short,issues};
            }""")
            check('Ports: 100 folders have no clearance violations under an independent spec check', ports['folders']==100 and ports['afterViolations']==0 and ports['baselineViolations']>0, ports)
            check('Ports: same number of ports with the fix disabled', ports['mismatch']==0, ports)
            check('Ports: every relocated port is in a valid place and none is stuck', not ports['issues'] and ports['stuck']==0, ports['issues'])
            check('Ports: same seeded folders have the same short-folder counts', ports['short']==floors['short'], [ports['short'],floors['short']])

            guards = await pg.evaluate("""() => {
              testSeed(410);
              gameMode='folders'; gameState='playing';
              freshFolderStart(2,{score:0,ringCount:0,bitsTotal:0,bitEra:0,milestoneLog:[],shieldActive:0,usbCount:0,usbFound:true});
              // Find a valid floor position for a synthetic port, then put obstacles there.
              const t={x:0,w:40,h:64,plat:null};
              let x=null;
              for (let c=1000;c<arenaX-400 && x===null;c+=10) if (portSpotOk(t,c,null)) x=c;
              if (x===null) return {found:false};
              const save={pickups,fans,ducts,fanReserved};
              const out={found:true,base:portSpotOk(t,x,null)};
              try {
                pickups=[{x:x+20,y:world.groundY-10,w:34,h:16}];
                out.pickupCenter=portSpotOk(t,x,null);
                pickups=[{x:x+56,y:world.groundY-10,w:34,h:16}]; // covers x+39 .. x+73
                out.pickupEdge=portSpotOk(t,x,null);
                pickups=[{x:x+57,y:world.groundY-10,w:34,h:16}]; // touches the right edge only
                out.pickupTouch=portSpotOk(t,x,null);
                pickups=save.pickups;
                fans=save.fans.concat([{x:x,w:80,cx:x+40,platB:x+560}]);
                out.fan=portSpotOk(t,x,null);
                fans=save.fans.concat([{x:x+140,w:80,cx:x+180,platB:x+700}]);
                out.fanSpan=portSpotOk(t,x,null);
                fans=save.fans;
                ducts=save.ducts.concat([{x:x+20,w:120}]);
                out.duct=portSpotOk(t,x,null);
              } finally { pickups=save.pickups; fans=save.fans; ducts=save.ducts; fanReserved=save.fanReserved; }
              return out;
            }""")
            check('Ports: relocated ports reject pickups, fans, fan spans and ducts', guards['found'] and guards['base'] and not guards['pickupCenter'] and not guards['pickupEdge'] and guards['pickupTouch'] and not guards['fan'] and not guards['fanSpan'] and not guards['duct'], guards)
            print('COUNTS', json.dumps({'folders':ports['folders'],'moved':ports['moved'],'stuck':ports['stuck'],'shortByFolder':ports['short'],'shortTotal':sum(ports['short']),'ports':ports['portCount'],'baselineViolations':ports['baselineViolations'],'afterViolations':ports['afterViolations']}))

            # The autopilot saves and restores bounce state along with the rest of the game.
            captured = await pg.evaluate(AP_JS, state_names(open(os.path.join(BUILD,'index.html')).read()))
            ap = await pg.evaluate("""() => {
              startCorruptBounce({x:player.x-5,w:100});
              const before=JSON.parse(JSON.stringify(bounce));
              const snap=AP.snap();
              bounce.active=false; bounce.t=99;
              AP.restore(snap);
              const after=JSON.parse(JSON.stringify(bounce));
              cancelBounce();
              return {before,after};
            }""")
            check('Autopilot: bounce is saved and restored in snapshots', 'bounce' in captured and ap['before']['active'] and ap['before']==ap['after'], ap)

            check('Page: no errors', len(errs)==0, errs)
            await b.close()
    finally:
        srv.terminate()
    for group,(passed,failed) in GROUPS.items():
        print(f'{group}: {passed}/{passed+failed} passed')
    print(f'SUMMARY pass={PASS} fail={FAIL}')
    sys.exit(1 if FAIL else 0)

if __name__ == '__main__':
    asyncio.run(main())
