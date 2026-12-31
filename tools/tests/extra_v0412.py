"""Additional v0.4.12 checks: a full keyboard playthrough and menu/lifecycle cases."""
import asyncio, json

INIT = """
localStorage.setItem('maidrunIntroSeen','1');
localStorage.setItem('maidrunStartAsked','1');
localStorage.setItem('maidrunMode','folders');
localStorage.setItem('maidrunTutorialDone','1');
(() => {
  let q = new Map(), id = 0, now = performance.now();
  window.requestAnimationFrame = cb => { q.set(++id, cb); return id; };
  window.cancelAnimationFrame = i => { q.delete(i); };
  window.__ticks = 0;
  window.__frames = 0;
  window.__pump = n => {
    for (let k = 0; k < n; k++) {
      now += 1000 / 60;
      const cur = [...q.values()]; q.clear();
      for (const cb of cur) cb(now);
      __ticks++;
    }
  };
})();
"""

async def open_page(browser, url, errors, fresh=False):
    ctx = await browser.new_context(viewport={'width': 960, 'height': 540})
    await ctx.add_init_script(INIT + ("localStorage.removeItem('maidrunTutorialDone');" if fresh else ""))
    pg = await ctx.new_page()
    await ctx.route('**/*', lambda route: route.continue_() if route.request.url.startswith(url) or route.request.url.startswith('data:') else route.abort())
    pg.on('pageerror', lambda e: errors.append(f'extra: {e}'))
    await pg.goto(url)
    await pg.wait_for_load_state('load')
    await pg.evaluate("""() => {
      __pump(1);
      // Render only requested frames; every simulation step still goes through gameLoop.
      const realDraw = draw;
      window.__realDraw = realDraw;
      window.__render = false;
      draw = function() { if (window.__render) realDraw(); };
      const realUpdate = update;
      update = function() {
        realUpdate();
        window.__frames++;
        if (window.__observe) window.__observe();
      };
    }""")
    return ctx, pg

class Player:
    def __init__(self, pg):
        self.pg = pg
        self.held = set()
    async def hold(self, wanted):
        wanted = set(wanted)
        for k in sorted(self.held - wanted):
            await self.pg.keyboard.up(k)
        for k in sorted(wanted - self.held):
            await self.pg.keyboard.down(k)
        self.held = wanted
    async def tap(self, k):
        await self.pg.keyboard.down(k)
        await self.tick(1)
        await self.pg.keyboard.up(k)
    async def tick(self, n=1):
        await self.pg.evaluate("n => __pump(n)", n)
    async def state(self):
        return await self.pg.evaluate("""() => ({
          x: player.x + player.width/2, left: player.x, right: player.x + player.width,
          y: player.y, feet: player.y + player.height, gy: world.groundY,
          ground: player.onGround, vx: player.velX, bits: ringCount, corr: corruption,
          slide: slide.active, cool: slide.cool, zip: zip.active, lift: !!zip.lift,
          wipe: !!wipe, state: gameState, tut: tutorialActive, fade: fadeState.active,
          done: tutorialSt ? {...tutorialSt.done} : {}, prompt: tutorialSt && tutorialSt.activePrompt ? tutorialSt.activePrompt.id : null,
          enemies: patrollers.map(e => ({id:e.tutId,x:e.x,w:e.width,skipped:!!e.skipped})),
          port: !!portChoice, invuln: player.invulnTimer
        })""")
    async def reset_held(self):
        for k in list(self.held):
            await self.pg.keyboard.up(k)
        self.held.clear()

async def settle(p):
    for _ in range(200):
        if not await p.pg.evaluate("() => fadeState.active"):
            return
        await p.tick(1)
    raise AssertionError('fade did not finish')

async def playthrough(browser, url, check, errors, shots):
    ctx, pg = await open_page(browser, url, errors, fresh=True)
    p = Player(pg)
    try:
        await pg.evaluate("() => { titleMode='folders'; gameState='select'; selectedMaid=MAIDS.findIndex(m=>m.id==='mara'); if(selectedMaid<0) selectedMaid=0; }")
        await pg.keyboard.press('Enter')
        offered = await pg.evaluate("() => ({open:tutorialOfferOpen,sel:tutorialOfferSel,state:gameState})")
        check(3, 'First-play offer opens on TUTORIAL', offered['open'] and offered['sel'] == 0, offered)
        await pg.keyboard.press('Enter')
        started = await pg.evaluate("() => ({tut:tutorialActive,origin:tutorialOrigin,done:tutorialDone(),state:gameState})")
        check(3, 'Choosing TUTORIAL on the first-play offer starts the tutorial',
              started == {'tut':True,'origin':'offer','done':True,'state':'playing'}, started)
        await settle(p)

        await pg.evaluate("""() => {
          window.__log = {shown:{}, cleared:{}, events:{}, hits:0, bad:[]};
          const initial = {
            p3: patrollers.find(e=>e.tutId==='p3'), p5a:patrollers.find(e=>e.tutId==='p5a'),
            p5b:patrollers.find(e=>e.tutId==='p5b'), p7:patrollers.find(e=>e.tutId==='p7'),
            f4:flyers[0]
          };
          window.__initial = initial;
          const prev = {done:{}, corr:corruption, bits:ringCount, chip:chips[0].state, file:cfiles[0].st, inv:0};
          const realKill = killEnemy;
          killEnemy = function(kind,e) {
            const before=corruption;
            const how = kind==='flyer' ? 'flyer' : slide.active ? 'slide' : attackState.active ? 'punch' : kind;
            const r=realKill(kind,e);
            __log.events['kill_'+(e.tutId||kind)] = {before,after:corruption,how,x:player.x+player.width/2,punch:attackState.active,slide:slide.active};
            return r;
          };
          window.__observe = () => {
            if (!tutorialActive || !tutorialSt) return;
            const x=player.x+player.width/2;
            const pr=tutorialSt.activePrompt;
            if (pr && !__log.shown[pr.id]) __log.shown[pr.id]={text:pr.text,x};
            for (const st of TUTORIAL_STATIONS) {
              if (tutorialSt.done[st.id] && !prev.done[st.id]) {
                __log.cleared[st.id]={x,prompt:pr?pr.id:null};
              }
              if (pr && pr.id===st.id && tutorialSt.done[st.id]) __log.bad.push('completed prompt '+st.id);
            }
            prev.done={...tutorialSt.done};
            for (const [id,y] of [['flyer',flyers[0]]]) {
              if(y && !Number.isFinite(y.y)) __log.bad.push('flyer y is not finite');
            }
            if (__log.events.top4 === undefined && tutorialSt.topped4) __log.events.top4={bits:ringCount,x};
            if (__log.events.top10 === undefined && tutorialSt.topped10) __log.events.top10={bits:ringCount,x};
            if (__initial.p5a.skipped && !__log.events.skipA) __log.events.skipA={corr:corruption,before:prev.corr,x,alive:patrollers.includes(__initial.p5a)};
            if (zip.lift) __log.events.lift=(__log.events.lift||0)+1;
            if (zip.active) __log.events.ride=true;
            if (prev.zip && !zip.active) __log.events.release={x};
            prev.zip=zip.active;
            if (playerInsideTunnel()) __log.events.tunnel={slide:slide.active || !!__log.events.tunnel?.slide};
            if (recoil.active) __log.events.recoil=true;
            if (bounce.active) __log.events.bounce=true;
            if (cfiles[0].st==='repair') __log.events.repair=true;
            if (prev.chip==='hot' && chips[0].state!=='hot') __log.events.chip={state:chips[0].state,before:prev.bits,after:ringCount,slide:slide.active};
            prev.chip=chips[0].state; prev.bits=ringCount; prev.corr=corruption;
            if (player.invulnTimer===60 && prev.inv!==60) __log.hits++;
            prev.inv=player.invulnTimer;
          };
        }""")

        flags = set()
        jump_hold = 0
        shot = None
        port_before = None
        port_after = None
        last_x = None
        z8air = 0
        z8short = 0

        async def jump():
            nonlocal jump_hold
            await pg.keyboard.down('Space')
            p.held.add('Space')
            jump_hold = 40

        async def face_right():
            if await pg.evaluate("() => player.facing < 0"):
                await p.tap('ArrowRight')

        for step in range(8000):
            s = await p.state()
            if not s['tut']:
                raise AssertionError('left tutorial before finish')
            x = s['x']
            if await pg.evaluate("() => tutorialDoneTimer > 0"):
                break

            if jump_hold:
                jump_hold -= 1
                if jump_hold == 0:
                    await pg.keyboard.up('Space')
                    p.held.discard('Space')
            if z8short:
                z8short -= 1
                if z8short == 0 and 'z8j2' not in flags:
                    await pg.keyboard.up('Space')
                    p.held.discard('Space')
                    jump_hold = 0

            move = 'ArrowRight'
            enemy = {e['id']:e for e in s['enemies']}

            def punch_target(id):
                nonlocal move
                e = enemy.get(id)
                if not e:
                    return None
                if e['x'] - s['right'] < 0 and s['left'] > e['x']:
                    move = 'ArrowLeft'
                    return None
                gap = e['x'] - s['right']
                if gap <= 43:
                    return 'punch'
                if gap <= 100 and s['vx'] > 4:
                    move = None   # slow down before reaching punching range
                return None

            action = None
            # 1: collect bits by running through them.
            # 2: jump onto platform
            if x >= 3000 and x < 3100 and 'j2' not in flags and s['ground']:
                flags.add('j2'); action='jump'
            if 2 not in [int(k) for k,v in s['done'].items() if v] and 3300 < x < 3590:
                move=None

            # 3: punch
            if 4600 <= x < 5850 and 'p3' in enemy:
                action = punch_target('p3') or action

            # 4: top up and shoot flyer
            if 5750 <= x < 5850 and 'low4' not in flags:
                flags.add('low4')
                await pg.evaluate("() => { ringCount=3; }")
            if 6600 <= x < 7650 and 'shot' not in flags:
                # stop and fire
                move=None
                if abs(s['vx']) < 0.5:
                    await face_right()
                    before=await pg.evaluate("() => ({bits:ringCount,cost:perk('shotCost',SHOT_COST)})")
                    await p.hold([])
                    await p.tap('c')
                    after=await pg.evaluate("() => ringCount")
                    shot={'before':before['bits'],'after':after,'cost':before['cost']}
                    flags.add('shot')
            if 'shot' in flags and 6500 <= x < 7650 and not s['done'].get('4'):
                move=None

            # 5: jump over A, punch B
            if 8000 <= x < 8400 and 'j5' not in flags and s['ground']:
                flags.add('j5'); action='jump'
            if 8900 <= x < 10050 and 'p5b' in enemy:
                if not enemy.get('p5a',{}).get('skipped',True):
                    move=None
                    action=None
                else:
                    action=punch_target('p5b') or action

            # 6: jump corrupted floor
            if 10680 <= x < 10800 and 'j6' not in flags and s['ground']:
                flags.add('j6'); action='jump'

            # 7: slide through tunnel
            if 12700 <= x < 12760 and 's7' not in flags and s['ground']:
                flags.add('s7'); action='slide'
            if 12990 <= x < 13200 and 'p7' in enemy and not s['slide'] and s['cool']<=0 and s['ground']:
                if enemy['p7']['x'] - s['right'] < 110:
                    action='slide'

            # 9: clean file and leave the random reward behind
            if s['wipe'] or await pg.evaluate("() => cfiles[0].st==='repair'"):
                move=None
            if 17750 < x < 17950 and await pg.evaluate("() => cfiles[0].st==='clean'"):
                # jump across the dropped reward so station 10 is a purchase
                if 'j9' not in flags and s['ground']:
                    flags.add('j9'); action='jump'

            # 10: top up and buy
            if 18650 <= x < 18750 and 'low10' not in flags:
                flags.add('low10')
                await pg.evaluate("() => { ringCount=4; }")
            if 19700 <= x < 20300 and not await pg.evaluate("() => !!terminals[0].used") and not s['port']:
                if x >= 19948:
                    move=None
                if 19930 <= x <= 20000 and abs(s['vx'])<1:
                    await p.hold([])
                    await pg.keyboard.down('ArrowDown')
                    await p.tick(1)
                    await pg.keyboard.up('ArrowDown')
                    continue
                elif x > 20000:
                    move='ArrowLeft'
            if s['port']:
                await p.hold([])
                port_before=await pg.evaluate("() => ({bits:ringCount,price:PORT_PRICE})")
                # Choose the first (30-bit) power-up using the chooser controls.
                for _ in range(8):
                    if await pg.evaluate("() => portChoice.sel===0"):
                        break
                    await pg.keyboard.press('c')
                await pg.keyboard.press('Enter')
                port_after=await pg.evaluate("() => ({bits:ringCount,used:terminals[0].used,granted:terminals[0].granted,via:terminals[0].via})")
                continue

            # 11: slide over chip switch
            if 21100 <= x < 21180 and 's11' not in flags and s['ground']:
                flags.add('s11'); action='slide'

            # 12: jump onto loose RAM stick at 22650
            if 22260 <= x < 22320 and 's12' not in flags and s['ground']:
                flags.add('s12'); action='jump'

            # 13: punch PSU breaker at 24350
            if 24280 <= x < 24360 and 's13' not in flags:
                flags.add('s13'); action='punch'

            # 14: shoot GPU target at 25950
            if 25620 <= x < 25880 and 's14' not in flags:
                flags.add('s14')
                await pg.keyboard.down('c')
                await p.tick(1)
                await pg.keyboard.up('c')
                continue

            # 8: climb the +80 step, release right, jump onto the launch platform, then run into the zip line
            if 14580 <= x < 15340 and not s['zip'] and not s['lift']:
                if 'z8j1' not in flags and s['ground'] and x >= 14620:
                    flags.add('z8j1'); action='jump'
                    z8short=24
                if 'z8j1' in flags and 'z8stop' not in flags and s['ground'] and abs(s['feet'] - 260) < 3 and x > 14890:
                    flags.add('z8stop')
                if 'z8stop' in flags and 'z8re' not in flags:
                    move=None
                if 'z8stop' in flags and 'z8j2' not in flags and s['ground'] and abs(s['feet'] - 260) < 3:
                    flags.add('z8j2'); action='jump'; z8air=0
            if 'z8j2' in flags and 'z8re' not in flags:
                if not s['ground']:
                    z8air += 1
                if z8air >= 28:
                    flags.add('z8re')
                elif 'z8stop' in flags:
                    move=None

            wanted=[move] if move else []
            if 'Space' in p.held: wanted.append('Space')
            await p.hold(wanted)
            if action=='jump':
                await jump()
            elif action=='punch':
                await pg.keyboard.down('z')
                await p.tick(1)
                await pg.keyboard.up('z')
                continue
            elif action=='slide':
                await pg.keyboard.down('ArrowDown')
                await p.tick(1)
                await pg.keyboard.up('ArrowDown')
                continue
            await p.tick(1)
        else:
            raise AssertionError('tutorial playthrough exceeded frame limit')

        await p.reset_held()
        data=await pg.evaluate("""() => ({
          log:__log, done:tutorialSt.done, bits:rings.slice(0,20).filter(r=>r.collected).length,
          landed:tutorialSt.landedPlat2, corrupt:corrupts[0].spent,
          skipA:__initial.p5a.skipped, aliveA:patrollers.includes(__initial.p5a),
          file:cfiles[0].st, chip:chips[0].state, zipDone:tutorialSt.zip8Done,
          ram:hwRams[0]?.state, psu:hwPsus[0]?.state, gpu:hwGpus[0]?.state,
          save:{active:checkpoints[0].active,snap:!!checkpoints[0].snap,last:ckptLast},
          timer:tutorialDoneTimer,frames:__frames,prompt:tutorialSt.activePrompt,
          expected:TUTORIAL_STATIONS.map(s=>s.kb),state:gameState
        })""")
        ev=data['log']['events']
        actions={
          1:data['bits']>=15,
          2:data['landed'],
          3:'kill_p3' in ev and ev['kill_p3']['punch'],
          4:'kill_f4' in ev and shot is not None and shot['before']-shot['after']==shot['cost'],
          5:data['skipA'] and data['aliveA'] and 'skipA' in ev and ev['skipA']['corr']>ev['skipA']['before'] and 'kill_p5b' in ev and ev['kill_p5b']['punch'] and ev['kill_p5b']['after']<ev['kill_p5b']['before'],
          6:not data['corrupt'] and not ev.get('bounce'),
          7:bool(ev.get('tunnel',{}).get('slide')) and not ev.get('recoil') and 'kill_p7' in ev and ev['kill_p7']['slide'],
          8:ev.get('lift')==12 and ev.get('ride') and 'release' in ev and data['zipDone'],
          9:data['file']=='clean' and ev.get('repair'),
          10:port_before is not None and port_after is not None and bool(port_after['granted']) and port_after['used'] and port_after['via']=='bits' and port_before['bits']-port_after['bits']==30,
          11:data['chip']=='cooled' and 'chip' in ev and ev['chip']['after']>=ev['chip']['before']+40,
          12:data['ram']=='fixed',
          13:data['psu']=='fixed',
          14:data['gpu']=='fixed',
          15:data['save']['active'] and data['save']['snap'] and data['save']['last']==0,
        }
        ends=[2250,4050,5850,7650,10050,11850,14250,16950,18750,20550,21900,23700,25500,27300,28200]
        for i in range(1,16):
            k=str(i)
            shown=data['log']['shown'].get(k)
            cleared=data['log']['cleared'].get(k)
            early=i not in (5,6,7)
            ok=bool(actions[i] and shown and cleared and data['done'].get(k) and cleared['prompt']!=i and (not early or cleared['x']<=ends[i-1]))
            check(3,f'Playthrough station {i}: action completes it and prompt clears',ok,
                  {'action':bool(actions[i]),'shown':shown,'cleared':cleared})
        check(3,'Playthrough: stations 4 and 10 top up low bit counts',
              ev.get('top4',{}).get('bits')==15 and ev.get('top10',{}).get('bits')==30,
              {'4':ev.get('top4'),'10':ev.get('top10')})
        check(3,'Playthrough: no tutorial hits or invalid state',data['log']['hits']==0 and not data['log']['bad'],
              {'hits':data['log']['hits'],'bad':data['log']['bad'][:5]})

        before=await pg.evaluate("() => ({timer:tutorialDoneTimer,mode:localStorage.getItem('maidrunMode')})")
        await p.tick(150-before['timer']-1)
        nearly=await pg.evaluate("() => ({tut:tutorialActive,timer:tutorialDoneTimer})")
        await p.tick(1)
        after=await pg.evaluate("() => ({tut:tutorialActive,state:gameState,mode:gameMode,arena:arenaX,hills:hills.length,origin:tutorialOrigin,st:tutorialSt,bits:ringCount,modeSaved:localStorage.getItem('maidrunMode'),scores:JSON.parse(localStorage.getItem('maidrunScores')||'[]').length})")
        await settle(p)
        final=await pg.evaluate("() => ({tut:tutorialActive,state:gameState,mode:gameMode,bits:ringCount,arena:arenaX,hills:hills.length,goal:folderGoalX()})")
        check(3,'Playthrough: finish card waits 150 frames, then enters the chosen mode',
              before['timer']==1 and nearly=={'tut':True,'timer':149} and not after['tut'] and after['state']=='playing'
              and after['mode']=='folders' and not final['tut'] and final['arena']>0 and final['hills']>0 and after['scores']==0,
              {'before':before,'nearly':nearly,'after':after,'final':final})
        print('PLAYTHROUGH DETAIL',json.dumps({'events':ev,'shot':shot,'port':[port_before,port_after],'frames':data['frames']}),flush=True)
    except Exception as e:
        try:
            detail=await p.state()
            detail['log']=await pg.evaluate("() => window.__log || null")
        except Exception:
            detail=None
        check(3,'Playthrough reached the finish',False,{'error':repr(e),'detail':str(detail)})
        print('PLAYTHROUGH ERROR',repr(e),json.dumps(detail),flush=True)
    finally:
        await p.reset_held()
        await ctx.close()

async def menu_checks(browser, url, check, errors):
    ctx, pg = await open_page(browser,url,errors)
    p=Player(pg)
    try:
        async def press(k):
            await pg.keyboard.press(k)

        async def title(mode='folders', focus=0):
            await pg.evaluate("""([mode,focus]) => {
              if(pauseMenuOpen) closePauseMenu();
              goToTitle(); setTitleMode(mode); titleFocus=focus; selectedMaid=0;
              if(document.activeElement && document.activeElement.blur) document.activeElement.blur();
            }""",[mode,focus])

        async def offer(mode,key='Enter'):
            await title(mode)
            await pg.evaluate("() => { localStorage.removeItem('maidrunTutorialDone'); }")
            await press(key)       # title -> maid select
            await press(key)       # maid select -> offer

        async def info():
            return await pg.evaluate("""() => ({
              state:gameState,mode:gameMode,titleMode,tut:tutorialActive,origin:tutorialOrigin,
              pending:tutorialPending,offer:tutorialOfferOpen,timer:tutorialDoneTimer,hasSt:!!tutorialSt,
              paused:gamePaused,pauseOpen:pauseMenuOpen,bits:ringCount,total:bitsTotal,score,
              corr:corruption,arena:arenaX,hills:hills.length,goal:folderGoalX(),lastGenX,
              x:player.x,savedMode:localStorage.getItem('maidrunMode'),done:localStorage.getItem('maidrunTutorialDone'),
              tutorialEnemies:[...patrollers,...flyers].filter(e=>e.tutId).length,
              power:!!(shieldActive||magnetTimer||speedBoostTimer||pingTimer||ramTimer),
              usb:usbFound,zip:!!(zip.active||zip.lift),fx:fadeState.active
            })""")

        def clean(s,mode):
            base=(s['state']=='playing' and s['mode']==mode and s['titleMode']==mode and not s['tut']
              and s['origin'] is None and not s['pending'] and not s['offer'] and s['timer']==0
              and not s['hasSt'] and not s['paused'] and not s['pauseOpen'] and s['bits']==0
              and s['total']==0 and s['score']==0 and s['corr']==0 and not s['tutorialEnemies']
              and not s['power'] and not s['usb'] and not s['zip'])
            if mode=='folders':
                return base and s['arena']>0 and s['hills']>=7 and s['goal']!=28200
            return base and s['arena']==0 and s['lastGenX']<1e11

        results=[]
        for key in ('Space','Enter'):
            await title('folders',3)
            await press(key)
            a=await info()
            await press(key)
            await settle(p)
            b=await info()
            results.append({'key':key,'select':a['state'],'pending':a['pending'],'state':b['state'],'tut':b['tut'],'origin':b['origin']})
        check(3,'Space and Enter confirm the title TUTORIAL button',
              all(r['select']=='select' and r['pending'] and r['state']=='playing' and r['tut'] and r['origin']=='title' for r in results),results)

        await title('folders',3)
        await press('Enter')
        await press('Escape')
        backed=await info()
        await pg.evaluate("() => { titleFocus=0; }")
        await press('Enter')
        await press('Enter')
        await settle(p)
        later=await info()
        check(3,'Backing out of maid select cancels the pending tutorial',
              backed['state']=='title' and not backed['pending'] and not later['tut'] and later['state']=='playing' and later['mode']=='folders',
              {'backed':backed['state'],'pending':backed['pending'],'later':later})

        finishes=[]
        for mode in ('folders','endless'):
            await offer(mode,'Space')
            a=await info()
            await press('Space')
            await settle(p)
            b=await info()
            await pg.evaluate("""() => {
              ringCount=47; bitsTotal=47; score=500; corruption=25;
              player.x=28210; camera.x=27600;
            }""")
            await p.tick(1)
            card=await info()
            await press('Enter')
            await settle(p)
            c=await info()
            finishes.append({'mode':mode,'offer':a['offer'],'started':b['tut'] and b['origin']=='offer','timer':card['timer'],'exit':c,'clean':clean(c,mode)})
        check(3,'Finishing an offered tutorial starts the chosen Folders or Endless mode with a fresh run',
              all(f['offer'] and f['started'] and f['timer']==1 and f['clean'] and f['exit']['savedMode']==f['mode'] for f in finishes),finishes)

        async def dirty_tutorial(mode='folders',origin='offer'):
            await title(mode,3)
            await pg.evaluate("o => startTutorial(o)",origin)
            await settle(p)
            await p.hold(['ArrowRight']); await p.tick(80); await p.hold([])
            await pg.evaluate("() => { ringCount=42; bitsTotal=42; score=300; corruption=20; chips[0].state='missed'; }")

        async def fresh(s,origin):
            world=await pg.evaluate("""() => ({chips:chips.map(c=>c.state),bits:rings.filter(r=>r.collected).length,
              done:tutorialSt?Object.keys(tutorialSt.done).length:-1,top:tutorialSt?[tutorialSt.topped4,tutorialSt.topped10]:null})""")
            return (s['state']=='playing' and s['tut'] and s['origin']==origin and s['mode']=='folders'
              and s['goal']==28200 and s['arena']==0 and abs(s['x']-await pg.evaluate("() => SPAWN_X"))<2
              and s['bits']==0 and s['score']==0 and s['corr']==0 and not s['paused'] and not s['pauseOpen']
              and world=={'chips':['hot'],'bits':0,'done':0,'top':[False,False]})

        async def pause_choose(index,key='Enter'):
            await press('Escape')
            for _ in range(index):
                await press('ArrowDown')
            await press(key)

        await dirty_tutorial('endless','offer')
        await press('r'); await settle(p)
        rr=await info()
        check(3,'R restarts the tutorial from the beginning and keeps its origin',await fresh(rr,'offer') and rr['savedMode']=='endless',rr)

        await dirty_tutorial()
        await press('Escape')
        frozen1=await pg.evaluate("() => ({x:player.x,frames:__frames,clock:worldClockMs})")
        await p.tick(10)
        frozen2=await pg.evaluate("() => ({x:player.x,frames:__frames,clock:worldClockMs})")
        await press('Enter')
        resumed=await info()
        check(3,'Tutorial pause freezes play; Resume continues the same tutorial',
              frozen1['x']==frozen2['x'] and frozen1['clock']==frozen2['clock'] and resumed['tut'] and not resumed['paused']
              and not resumed['pauseOpen'] and resumed['bits']==42 and resumed['x']==frozen1['x'],resumed)

        await pause_choose(2,'Space'); await settle(p)
        restarted=await info()
        check(3,'Tutorial pause Restart resets the tutorial and keeps its origin',await fresh(restarted,'offer'),restarted)

        returns=[]
        for origin in ('offer','title'):
            await dirty_tutorial('endless',origin)
            await pause_choose(3,'Enter')
            t=await info()
            returns.append({'origin':origin,'t':t})
        check(3,'Tutorial pause Return to title clears the tutorial and restores the chosen mode',
              all(r['t']['state']=='title' and not r['t']['tut'] and r['t']['origin'] is None and not r['t']['hasSt']
                  and not r['t']['paused'] and r['t']['mode']=='endless' and r['t']['titleMode']=='endless'
                  and r['t']['savedMode']=='endless' for r in returns),
              [r['t'] for r in returns])

        # Leave a powered-up tutorial and start both normal modes.
        after=[]
        for mode in ('folders','endless'):
            await dirty_tutorial(mode,'title')
            await pg.evaluate("""() => {
              const t=terminals[0]; t.used=true; t.via='bits'; grantPort(t,'magnet');
              zip.active=true; zip.idx=0;
              player.x=28210;
            }""")
            await p.tick(1)
            await press('Enter')
            left=await info()
            await pg.evaluate("() => { titleFocus=0; }")
            await press('Enter'); await press('Enter'); await settle(p)
            n=await info()
            await press('Escape')
            items=await pg.evaluate("() => visiblePauseButtons().map(b=>b.textContent)")
            await press('Enter')
            growth=None
            if mode=='endless':
                growth=await pg.evaluate("""() => {
                  const before=lastGenX;
                  player.x=before; camera.x=before-300; generateWorld();
                  return {before,after:lastGenX,arena:arenaX};
                }""")
            after.append({'mode':mode,'left':left['state'],'normal':n,'clean':clean(n,mode),'items':items,'growth':growth})
        check(3,'After leaving the tutorial, Folders has its arena and hills and no leftover tutorial state',
              after[0]['left']=='title' and after[0]['clean'] and after[0]['items']==['Resume','Restart','Return to title'],after[0])
        g=after[1]['growth']
        check(3,'After leaving the tutorial, Endless starts fresh and keeps generating',
              after[1]['left']=='title' and after[1]['clean'] and g and g['after']>g['before'] and g['arena']==0,after[1])

        # Part 1 remaining dialog and navigation checks
        dialogs=[
          ('first-start name','start',None),
          ('change name','name','nameEditCancel'),
          ('score server','server','serverCancel'),
          ('score card','score',None),
        ]
        storage="""() => JSON.stringify(Object.keys(localStorage).sort().map(k=>[k,localStorage.getItem(k)]))"""
        for label,kind,cancel in dialogs:
            await title('folders')
            await pg.evaluate("""kind => {
              document.activeElement && document.activeElement.blur();
              if(kind==='start') openStartScreen();
              else if(kind==='name') openNameEdit();
              else if(kind==='server') openServerSettings();
              else {
                document.getElementById('scoreOverlay').style.display='block';
                document.getElementById('scoreEntrySection').style.display='block';
                document.getElementById('leaderboardSection').style.display='none';
                document.getElementById('nameInput').value='Maid';
                document.getElementById('submitBtn').focus();
              }
            }""",kind)
            before=await pg.evaluate("""() => { const d=activeTextDialog(); return {focus:document.activeElement.id,button:d.btn.id,input:d.inp.id,value:d.inp.value}; }""")
            saved=await pg.evaluate(storage)
            await press('ArrowUp')
            up=await pg.evaluate("""() => { const d=activeTextDialog(); return d?{focus:document.activeElement.id,value:d.inp.value}:null; }""")
            await press('x')
            typed=await pg.evaluate("""() => { const d=activeTextDialog(); return d?{focus:document.activeElement.id,value:d.inp.value,step:startScreenStep}:null; }""")
            saved2=await pg.evaluate(storage)
            check(1,f'Up then X types x in the {label} dialog',
                  before['focus']==before['button'] and up is not None and up['focus']==before['input']
                  and typed is not None and typed['focus']==before['input'] and typed['value']=='x' and saved==saved2,
                  {'before':before,'up':up,'typed':typed,'unchanged':saved==saved2})
            if cancel:
                await pg.evaluate("id => document.getElementById(id).focus()",cancel)
                await press('x')
                closed=await pg.evaluate("() => activeTextDialog()===null")
                saved3=await pg.evaluate(storage)
                check(1,f'X on Cancel closes the {label} dialog without saving',closed and saved3==saved,
                      {'closed':closed,'unchanged':saved3==saved})
            await pg.evaluate("""() => {
              if(nameEditOpen) closeNameEdit(false);
              if(serverOpen) closeServerSettings(false);
              startScreenOpen=false; document.getElementById('startOverlay').style.display='none';
              document.getElementById('scoreOverlay').style.display='none';
              document.activeElement && document.activeElement.blur();
            }""")

        await title('folders',1)
        await press('ArrowUp')
        t1=await pg.evaluate("() => ({state:gameState,focus:titleFocusIdx(),tut:tutorialActive})")
        await title('endless',3)
        await press('ArrowUp')
        t2=await pg.evaluate("() => ({state:gameState,focus:titleFocusIdx(),tut:tutorialActive})")
        await pg.evaluate("() => { gameState='select'; selectedMaid=SEL_COLS; }")
        await press('ArrowUp')
        m=await pg.evaluate("() => ({state:gameState,selected:selectedMaid,offer:tutorialOfferOpen})")
        await pg.evaluate("() => startGame()"); await settle(p)
        await press('Escape'); await press('ArrowDown'); await press('ArrowDown')
        pb=await pg.evaluate("() => visiblePauseButtons()[pauseSel].dataset.act")
        await press('ArrowUp')
        pa=await pg.evaluate("() => ({open:pauseMenuOpen,paused:gamePaused,act:visiblePauseButtons()[pauseSel].dataset.act})")
        await press('Escape')
        check(1,'Up navigates without confirming on title, maid select and pause',
              t1=={'state':'title','focus':0,'tut':False} and t2=={'state':'title','focus':1,'tut':False}
              and m=={'state':'select','selected':0,'offer':False} and pa['open'] and pa['paused'] and pa['act']!=pb
              and [pb,pa['act']]==['title','restart'],
              {'title':[t1,t2],'maid':m,'pause':[pb,pa]})

        spots=[]
        for key in ('Enter','Space'):
            await title('folders',0)
            await press(key); a=await pg.evaluate("() => gameState")
            await press(key); await settle(p)
            b=await info()
            await press('Escape')
            await press('ArrowDown')
            await press('ArrowUp')
            await press(key)
            c=await info()
            await title('folders',0)
            await pg.evaluate("() => openNameEdit()")
            await pg.evaluate("() => { document.getElementById('nameEditInput').value='Tester'; }")
            await press(key)
            d=await pg.evaluate("() => ({open:nameEditOpen,name:getPlayerName(),state:gameState})")
            spots.append({'key':key,'select':a,'play':b['state'],'normal':not b['tut'],'resumed':not c['pauseOpen'] and not c['paused'] and c['state']=='playing','dialog':d})
        check(1,'Enter and Space still start play, resume from pause, and save a dialog',
              all(s['select']=='select' and s['play']=='playing' and s['normal'] and s['resumed']
                  and s['dialog']=={'open':False,'name':'Tester','state':'title'} for s in spots),spots)
    except Exception as e:
        import traceback
        traceback.print_exc()
        check(3,'Additional menu checks completed',False,repr(e))
    finally:
        await p.reset_held()
        await ctx.close()

if __name__=='__main__':
    import subprocess,sys
    from pathlib import Path
    from playwright.async_api import async_playwright
    async def run():
        port=8973
        root=Path(__file__).resolve().parents[2]
        srv=subprocess.Popen([sys.executable,'-m','http.server',str(port),'--bind','127.0.0.1','-d',str(root/'game')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        errs=[]
        res=[]
        def check(g,n,ok,info=None):
            res.append(bool(ok))
            print(f'[P{g}]', 'PASS' if ok else 'FAIL',n,'|',str(info)[:1000] if info is not None else '',flush=True)
        try:
            await asyncio.sleep(.4)
            async with async_playwright() as pw:
                b=await pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
                url=f'http://127.0.0.1:{port}/'
                if len(sys.argv)<2 or sys.argv[1]!='menus':
                    await playthrough(b,url,check,errs,None)
                if len(sys.argv)<2 or sys.argv[1]=='menus':
                    if 'menu_checks' in globals():
                        await menu_checks(b,url,check,errs)
                await b.close()
        finally:
            srv.terminate();srv.wait()
        print('SUMMARY',sum(res),'/',len(res),'errors',errs)
    asyncio.run(run())
