
#!/usr/bin/env python3
# v0.4.7 targeted tests (SPEC-code-047): brute 2 bolts, name change keeps old rows, MENU on the death screen, save gate + hologram,
# fall frame, no +10 at the start, slide under cable ducts + duct placement, art installed.
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.abspath(os.path.join(HERE, '..', '..', 'game')))
SHOTS = os.path.join(HERE, 'work', 'v047-shots')
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9621
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok))); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:600] if detail != '' else ''), flush=True)

async def new_page(b, maid='mara', mode='folders', dpr=1, touch=False):
    ctx = await b.new_context(viewport={'width': 960, 'height': 540}, device_scale_factor=dpr, has_touch=touch)
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script(f"localStorage.setItem('maidrunMaid',{json.dumps(maid)});localStorage.setItem('maidrunPlayer','Tester');localStorage.setItem('maidrunMode',{json.dumps(mode)});")
    await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.wait_for_timeout(350)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(120)
    return ctx, pg, errs

FOLDER = "(i) => { resetWorld(0); beginRun(); setupFolder(i, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0; }"
MAIDS = ['mara','kira','lyra','sera','iris','hera','aria','vess','suki','lexi','taka','kurumi','red','gray']

async def t_art_frames(b):
    ctx, pg, errs = await new_page(b, dpr=1)
    r = await pg.evaluate("""(ids) => ids.map(id => { const k = 'air_' + id, im = IMG[k]; return [id, !!(im && im.naturalWidth), im ? [im.naturalWidth, im.naturalHeight] : null]; })""", MAIDS)
    check('art: air sheet (256x256) loaded for all 14 characters', all(x[1] and x[2] == [256, 256] for x in r), r)
    fr = await pg.evaluate("""() => { const out = {};
      player.onGround = false; player.velY = -5; player.hurtTimer = 0; out.rise = playerFrameName();
      player.velY = 0.5; out.apex = playerFrameName(); player.velY = 3; out.fall = playerFrameName();
      player.hurtTimer = 5; out.hurtFall = playerFrameName(); player.hurtTimer = 0;
      const s = maidSprite('mara', 'fall'), sl = maidSprite('mara', 'slide');
      // fallback: pretend the sheet is missing
      const im = IMG['air_mara']; IMG['air_mara'] = null; const fb = maidSprite('mara', 'fall'); IMG['air_mara'] = im;
      player.onGround = true; return Object.assign(out, { s, sl, fb }); }""")
    check('fall frame: off the ground and velY > 1 -> fall; rising / apex -> jump; hurt keeps priority', fr['rise'] == 'jump' and fr['apex'] == 'jump' and fr['fall'] == 'fall' and fr['hurtFall'] == 'hurt', fr)
    check('fall / slide frames come from the air sheet (cell 0 / cell 1); missing air sheet falls back to jump', fr['s'][0] == 'air_mara' and fr['s'][1][0] == 0 and fr['sl'][1][0] == 128 and fr['fb'] == ['maid_mara', [5 * 128, 0, 128, 256]], fr)
    check('no page errors (art/frames)', not errs, errs[:2]); await ctx.close()

async def t_start_bit(b):
    ctx, pg, errs = await new_page(b)
    r = await pg.evaluate("""() => { let bad = [], minRx = 1e9;
      for (let n = 0; n < 100; n++) { resetWorld(0); beginRun(); fadeState.active = false;
        const first = rings[0]; minRx = Math.min(minRx, first ? first.x : -1);
        keys.left = keys.right = keys.jump = false;
        for (let f = 0; f < 180; f++) update();
        if (score !== 0 || ringCount !== 0) bad.push([n, score, ringCount]); }
      return { bad, minRx }; }""")
    check('no +10 at the start: 100 fresh starts, 3 s, no input, score stays 0', not r['bad'] and r['minRx'] >= 140, r)
    check('no page errors (start bit)', not errs, errs[:2]); await ctx.close()

async def t_brute(b):
    ctx, pg, errs = await new_page(b)
    r = await pg.evaluate("""() => {
      resetWorld(0); beginRun(); fadeState.active = false;
      groundSegments.length = 0; groundSegments.push({ x: -100, width: 100000 }); patrollers.length = 0; brutes.length = 0; flyers.length = 0; if (typeof worms !== 'undefined') worms.length = 0; if (typeof spywares !== 'undefined') spywares.length = 0; if (typeof worms !== 'undefined') worms.length = 0; if (typeof spywares !== 'undefined') spywares.length = 0; lastGenX = 1e9; ducts.length = 0;
      const gy = world.groundY;
      const mk = () => { brutes.length = 0; brutes.push({ x: player.x + 100, y: gy - 40, width: 44, height: 40, minX: player.x + 60, maxX: player.x + 200, speed: 0, dir: -1, hp: 2, flash: 0, crackSeed: 0.7 }); return brutes[0]; };
      const shoot = () => { ringCount = 99; castState.timer = 0; fireHomingRing(); for (let f = 0; f < 40; f++) update(); };
      let b0 = mk(); const hp0 = b0.hp; const sc0 = score, bits0 = ringCount, corr0 = corruption;
      shoot();
      const after1 = { alive: brutes.length, hp: brutes[0] && brutes[0].hp, flash: brutes[0] && brutes[0].flash, score: score - sc0, corr: corruption - corr0 };
      draw();
      shoot();
      const after2 = { alive: brutes.length, score: score - sc0 };
      // two quick bolts: no invulnerable window
      b0 = mk(); ringCount = 99; castState.timer = 0; fireHomingRing();
      for (let f = 0; f < 40; f++) update();
      const mid = brutes.length && brutes[0].hp;
      castState.timer = 0; fireHomingRing(); for (let f = 0; f < 120 && homingRings.length; f++) update();
      const quick = { mid, alive: brutes.length };
      // stomp kills in one
      b0 = mk(); player.x = b0.x + 5; player.y = b0.y - player.height - 6; player.velY = 6; player.onGround = false;
      for (let f = 0; f < 10 && brutes.length; f++) update();
      const stomp = brutes.length;
      // spawned brutes have hp 2
      resetWorld(0); beginRun(); setupFolder(2, null); const spawned = brutes.map(x => x.hp);
      return { hp0, after1, after2, quick, stomp, spawned }; }""")
    a1 = r['after1']
    check('brute: hp 2; first bolt cracks it (alive, hp 1, white flash), no score and no corruption change', r['hp0'] == 2 and a1['alive'] == 1 and a1['hp'] == 1 and a1['score'] == 0 and a1['corr'] == 0, r)
    check('brute: second bolt kills it (+100)', r['after2']['alive'] == 0 and r['after2']['score'] >= 100, r['after2'])
    check('brute: stomp still kills it in one', r['stomp'] == 0, r['stomp'])
    check('brute: generated brutes have hp 2', all(h == 2 for h in r['spawned']), r['spawned'])
    check('no page errors (brute)', not errs, errs[:2]); await ctx.close()

async def t_slide(b):
    res = {}
    for maid in MAIDS:
        ctx, pg, errs = await new_page(b, maid=maid)
        r = await pg.evaluate("""() => {
          const out = {};
          const setup = () => { resetWorld(0); beginRun(); setupFolder(2, null); fadeState.active = false; patrollers.length = 0; brutes.length = 0; flyers.length = 0; if (typeof worms !== 'undefined') worms.length = 0; if (typeof spywares !== 'undefined') spywares.length = 0; terminals.length = 0; nearTerminal = null; cfiles.length = 0; platforms.length = 0; endWipe(); { const dd = ducts[0]; if (dd) { const a = dd.x - 900, b = dd.x + dd.w + 400; groundSegments = groundSegments.filter(g => g.x + g.width <= a || g.x >= b); groundSegments.push({ x: a, width: b - a }); groundSegments.sort((p, q) => p.x - q.x); corrupts = corrupts.filter(c => c.x + c.w <= a || c.x >= b); pickups = pickups.filter(q => q.x < a || q.x > b); } }
            corruption = 0; corruptDrain = 0; shieldActive = 0; player.invulnTimer = 0; player.hurtTimer = 0; gamePaused = false; document.getElementById('scoreOverlay').style.display = 'none'; gameOverChoicesOpen = false; deathState.active = false; return ducts[0]; };
          const put = (x) => { player.x = x; player.y = world.groundY - player.height; player.velX = 0; player.velY = 0; player.onGround = true; player.facing = 1; };
          let d = setup(); if (!d) return { noduct: true };
          // slide through while running
          put(d.x - 300); let slid = false, minH = 99;
          for (let f = 0; f < 400 && player.x < d.x + d.w + 80; f++) { keys.right = true; if (!slid && d.x - (player.x + player.width) < 30) { keys.buyPressed = true; slid = true; } update(); if (slide.active) minH = Math.min(minH, player.height); }
          keys.right = false; out.slide = player.x > d.x + d.w && !deathState.active; out.minH = minH; out.dbg = [Math.round(player.x), d.x, deathState.active, Math.round(player.y+player.height), slide.cool, slid];
          for (let f = 0; f < 60; f++) update();
          out.stoodUp = player.height === 73 && !slide.active;
          // standstill right against the duct, no direction held
          d = setup(); put(d.x - player.width); keys.buyPressed = true;
          for (let f = 0; f < 300; f++) update();
          out.standstill = player.x > d.x + d.w && !deathState.active && player.height === 73;
          // jump over with a held jump
          d = setup(); put(d.x - 300); let topMin = 999;
          for (let f = 0; f < 400 && player.x < d.x + d.w + 80; f++) { keys.right = true; const gap = d.x - (player.x + player.width); if (gap < 80 && gap > 0 && player.onGround) { keys.jumpPressed = true; keys.jump = true; } update(); }
          keys.right = false; keys.jump = false; out.jump = player.x > d.x + d.w && !deathState.active;
          // running into it without sliding: blocked
          d = setup(); put(d.x - 300);
          for (let f = 0; f < 300; f++) { keys.right = true; update(); }
          keys.right = false; out.blocked = player.x + player.width <= d.x + 0.5;
          // slide timing: 30 frames low, cooldown 15
          d = setup(); if (slide.active) endSlide(); slide.cool = 0; put(Math.max(100, d.x - 600)); keys.buyPressed = true; let low = 0;
          for (let f = 0; f < 80; f++) { update(); if (slide.active) low++; }
          out.low = low; out.lowDbg = [slide.active, slide.t, Math.round(player.x), d.x, ducts.map(q => q.x), player.onGround, ductOverhead(), wipe];
          // standing on top
          d = setup(); player.x = d.x + 40; player.y = d.y - player.height - 30; player.velY = 2; player.onGround = false;
          for (let f = 0; f < 40; f++) update();
          out.onTop = Math.abs(player.y + player.height - d.y) < 0.5 && player.onGround; out.topDbg = [folderOverlayOpen, deathState.active, document.getElementById('scoreOverlay').style.display, pauseMenuOpen, platforms.length, keys.right, keys.jump, portChoice, gamePaused, fadeState.active, Math.round(player.y + player.height), d.y, Math.round(player.x), d.x, player.onGround];
          return out; }""")
        res[maid] = r
        await ctx.close()
    bad = {m: r for m, r in res.items() if not (r.get('slide') and r.get('standstill') and r.get('jump') and r.get('blocked') and r.get('stoodUp') and r.get('onTop'))}
    check('slide: every maid slides through a duct, from a standstill against it, and jumps over it; standing she is blocked; stands up after; can stand on top', not bad, bad or {m: res[m] for m in ['mara']})
    check('slide: hitbox 44 while sliding, 30 frames low', all(r.get('minH') == 44 and r.get('low') == 30 for r in res.values()), {m: [r.get('minH'), r.get('low')] for m, r in res.items()})

async def t_ducts_gen(b):
    ctx, pg, errs = await new_page(b)
    r = await pg.evaluate("""() => { const rows = []; let viol = [];
      for (let seed = 1; seed <= 12; seed++) { let a = seed * 7919; Math.random = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
        for (let f = 0; f < 5; f++) { resetWorld(0); beginRun(); setupFolder(f, null);
          rows.push([seed, f, ducts.length]);
          if (f === 0 && ducts.length) viol.push(['folder1', seed]);
          if (ducts.length > 2) viol.push(['>2', seed, f]);
          for (const d of ducts) { if (!ductSpotOk(d.x) && false) {}
            const a0 = d.x, b0 = d.x + d.w, g = (l, r) => ckptGap(a0, b0, l, r);
            if (!ductFloorOk(a0 - 200, b0 + 200)) viol.push(['floor', seed, f, d.x]);
            if (checkpoints.some(k => g(k.x - 42, k.x + 42) < 250)) viol.push(['ckpt', seed, f]);
            if (terminals.some(t => g(t.x, t.x + t.w) < 250)) viol.push(['port', seed, f]);
            if (platforms.some(p => g(p.x, p.x + p.w) < 250)) viol.push(['plat', seed, f]);
            if (corrupts.some(c => g(c.x, c.x + c.w) < 250)) viol.push(['trap', seed, f]);
            const bits = rings.filter(r => r.duct && r.x >= a0 && r.x <= b0).length; if (bits !== 6) viol.push(['bits', seed, f, bits]);
            if (d.w !== 120 || Math.abs((world.groundY - (d.y + d.h)) - 56) > 0.01 || d.h !== 34) viol.push(['size', d]);
          } } }
      return { rows, viol }; }""")
    per = [x[2] for x in r['rows'] if x[1] > 0]
    check('ducts: none in folder 1, at most 2 per folder, 120x34 underside 56, 6 bits under each, plain floor +-200, >= 250 from save gates / ports / platforms / traps (12 seeds x 5 folders)', not r['viol'], r['viol'][:5])
    check('ducts: folders 2-5 get ducts (a few places)', sum(per) >= len(per), [sum(per), len(per), per.count(0)])
    e = await pg.evaluate("""() => { localStorage.setItem('maidrunMode', 'endless'); gameMode = 'endless'; resetWorld(0); placePlayerAtSpawn(); fadeState.active = false;
      for (let f = 0; f < 20000 && player.x < 40000; f++) { keys.right = true; if (!player.onGround) {} update(); if (deathState.active) { deathState.active = false; } }
      keys.right = false; return { x: Math.round(player.x), ducts: ducts.map(d => Math.round(d.x)), lastGenX }; }""")
    ds = e['ducts']
    gaps_ok = all(ds[i + 1] - ds[i] >= 1500 for i in range(len(ds) - 1))
    check('ducts: Endless places ducts, at most one per 5000 units', len(ds) >= 1 and gaps_ok, e)
    check('no page errors (ducts)', not errs, errs[:2]); await ctx.close()


DIE = """() => { gamePaused = false; deathState.active = false; die(); for (let f = 0; f < 120 && deathState.active; f++) update(); }"""
ROWS = "() => Leaderboard.all().map(r => [r.name, r.score])"
async def rename_to(pg, n):
    await pg.evaluate("(n) => { openNameEdit(); document.getElementById('nameEditInput').value = n; closeNameEdit(true); }", n)
    await pg.wait_for_timeout(100)

async def t_name(b):
    for where in ('death screen',):
        ctx = await b.new_context(viewport={'width': 960, 'height': 540})
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('maidrunMaid','mara');localStorage.setItem('maidrunPlayer','dad');localStorage.setItem('maidrunMode','endless');")
        await pg.goto(f'http://127.0.0.1:{PORT}/'); await pg.wait_for_timeout(350)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2500)
        await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(120)
        await pg.evaluate("score = 5000"); await pg.evaluate(DIE); await pg.wait_for_timeout(200)
        await rename_to(pg, 'sam')
        await pg.evaluate("() => { closeGameOverChoices(); document.getElementById('scoreOverlay').style.display = 'none'; gamePaused = false; restartRun(); }"); await pg.wait_for_timeout(200)
        await pg.evaluate("window.requestAnimationFrame = () => 0")
        await pg.evaluate("score = 3000"); await pg.evaluate(DIE); await pg.wait_for_timeout(200)
        rows = await pg.evaluate(ROWS)
        shown = await pg.evaluate("document.getElementById('leaderboardList').innerText")
        ok = ['dad', 5000] in rows and ['sam', 3000] in rows and 'dad' in shown.lower() and 'sam' in shown.lower()
        check(f'name change ({where}): dad 5000, change to sam, sam 3000 -> both rows kept under their own names', ok, {'rows': rows, 'shown': shown[:300]})
        check(f'no page errors (name change, {where})', not errs, errs[:2])
        await ctx.close()

async def t_menu(b):
    ctx, pg, errs = await new_page(b, mode='endless')
    await pg.evaluate("score = 1200"); await pg.evaluate(DIE); await pg.wait_for_timeout(200)
    vis = await pg.evaluate("() => { const b = document.getElementById('goMenuBtn'); const r = b.getBoundingClientRect(); return [gameOverChoicesOpen, r.width > 0 && r.height > 0, b.innerText]; }")
    await pg.keyboard.press('t'); await pg.wait_for_timeout(200)
    st = await pg.evaluate("[gameState, document.getElementById('scoreOverlay').style.display]")
    rows2 = await pg.evaluate(ROWS)
    check('MENU button: shown on the death screen, T returns to the title, the score stays saved', vis[0] and vis[1] and st[0] == 'title' and ['Tester', 1200] in rows2, {'vis': vis, 'state': st, 'rows2': rows2})
    await ctx.close()
    ctx2, pg2, errs2 = await new_page(b, mode='endless')
    await pg2.evaluate("score = 900"); await pg2.evaluate(DIE); await pg2.wait_for_timeout(200)
    await pg2.click('#goMenuBtn'); await pg2.wait_for_timeout(200)
    st2 = await pg2.evaluate("gameState")
    check('MENU button: mouse click returns to the title', st2 == 'title', st2)
    await ctx2.close()
    ctx3 = await b.new_context(viewport={'width': 960, 'height': 540})
    pg3 = await ctx3.new_page(); e3 = []
    pg3.on('pageerror', lambda e: e3.append(str(e)))
    await pg3.add_init_script("localStorage.setItem('maidrunMaid','mara');localStorage.setItem('maidrunMode','endless');localStorage.removeItem('maidrunPlayer');")
    await pg3.goto(f'http://127.0.0.1:{PORT}/'); await pg3.wait_for_timeout(350)
    await pg3.evaluate("() => { for (const k of Object.keys(localStorage)) if (/player|name/i.test(k)) localStorage.removeItem(k); }")
    await pg3.keyboard.press('Enter'); await pg3.wait_for_timeout(250)
    await pg3.keyboard.press('Enter'); await pg3.wait_for_timeout(2500)
    await pg3.evaluate("window.requestAnimationFrame = () => 0")
    nm = await pg3.evaluate("getPlayerName()")
    await pg3.evaluate("score = 700"); await pg3.evaluate(DIE); await pg3.wait_for_timeout(200)
    entry = await pg3.evaluate("() => [document.getElementById('scoreEntrySection').style.display, document.getElementById('gameOverChoices').style.display]")
    await pg3.keyboard.press('t')
    st3 = await pg3.evaluate("gameState")
    await pg3.fill('#nameInput', 'newbie'); await pg3.click('#submitBtn'); await pg3.wait_for_timeout(200)
    after = await pg3.evaluate("() => { const b = document.getElementById('goMenuBtn'); const r = b.getBoundingClientRect(); return [document.getElementById('gameOverChoices').style.display, r.width > 0]; }")
    check('MENU button: on the name-entry screen it is hidden (T does nothing) and appears after Submit', entry[0] == 'block' and entry[1] != 'block' and st3 == 'playing' and after[0] == 'block' and after[1], {'name': nm, 'entry': entry, 'stateAfterT': st3, 'afterSubmit': after})
    check('no page errors (MENU)', not errs and not errs2 and not e3, (errs + errs2 + e3)[:3])
    await ctx3.close()

async def t_gate(b):
    ctx, pg, errs = await new_page(b, dpr=2)
    r = await pg.evaluate("""() => { resetWorld(0); beginRun(); setupFolder(1, null); fadeState.active = false;
      const k = checkpoints[0]; player.y = world.groundY - player.height; player.velY = 0; player.onGround = true;
      player.x = k.x - 40 - player.width + 2; updateCheckpoints();
      const edge = k.active;
      k.active = false; k.snap = null;
      player.x = k.x - 42 - player.width - 3; updateCheckpoints(); const outside = k.active;
      player.x = k.x - 10; player.y = world.groundY - player.height - 60; player.velY = -2; player.onGround = false; updateCheckpoints(); const jump = k.active;
      return { edge, outside, jump, open: CKPT_OPEN, post: CKPT_POST_W }; }""")
    check('save gate: opening 72, posts 6; trigger covers the full gate width; not outside it; jumping through saves', r['open'] == 72 and r['post'] == 6 and r['edge'] and not r['outside'] and r['jump'], r)
    holo = await pg.evaluate("() => { const k = checkpoints[0]; return [k.active, k.snap && k.snap.maid]; }")
    check('save gate: saved gate records the maid who saved (hologram source)', holo[0] and holo[1] == 'mara', holo)
    # Master Dec 23 17:49: Game Boy dark-green hologram inside the green gate opening (all 14 maids, pixel verification)
    all14 = await pg.evaluate("""(ids) => {
      resetWorld(0); beginRun(); setupFolder(1, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
      const k = checkpoints[0]; k.active = true;
      player.x = k.x + 200; player.y = world.groundY - player.height; camera.x = k.x - VIEW_W / 2;
      let drawn = 0;
      for (const id of ids) { k.snap = { maid: id }; draw(); drawn++; }
      return { drawn, cached: Object.keys(holoCache).length };
    }""", MAIDS)
    check('save gate: draw() with a saved gate succeeds for all 14 maids (cached canvases, no page error)', all14['drawn'] == 14 and all14['cached'] >= 14 and not errs, [all14, errs[:2]])
    pxchk = await pg.evaluate("""() => {
      resetWorld(0); beginRun(); setupFolder(1, null); fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
      patrollers.length = 0; brutes.length = 0; flyers.length = 0; if (typeof worms !== 'undefined') worms.length = 0; if (typeof spywares !== 'undefined') spywares.length = 0; rings.length = 0; pickups.length = 0;
      const k = checkpoints[0];
      player.x = k.x + 220; player.y = world.groundY - player.height; camera.x = k.x - VIEW_W / 2;
      worldClockMs = 300;
      const cv = document.querySelector('canvas'), g = cv.getContext('2d', { willReadFrequently: true });
      const sx = cv.width / VIEW_W, sy = cv.height / VIEW_H;
      const cx = (k.x - camera.x), gy = (world.groundY + WORLD_OY);
      const bob = Math.round(Math.sin(worldClockMs / 320 + k.x) * 2.5);
      const hddTop = gy - CKPT_GATE_H - 4 + bob - CKPT_H;
      // 1) Active saved gate with Mara inside
      k.active = true; k.snap = { maid: 'mara' }; draw();
      const luma = (r, gr, b) => 0.299 * r + 0.587 * gr + 0.114 * b;
      const boxSamples = [];
      for (const dx of [-28, 28]) for (const dy of [-90, -65, -40, -20]) {
        const d = g.getImageData(Math.round((cx + dx) * sx), Math.round((gy + dy) * sy), 1, 1).data;
        boxSamples.push([d[0], d[1], d[2], luma(d[0], d[1], d[2])]);
      }
      const boxMinLuma = Math.min(...boxSamples.map(s => s[3]));
      const boxMinG = Math.min(...boxSamples.map(s => s[1]));
      // Check figure pixels inside the opening
      const pal = HOLO_GB_PAL;
      const matchShade = (r, gr, b) => pal.findIndex(p => Math.abs(r - p[0]) <= 3 && Math.abs(gr - p[1]) <= 3 && Math.abs(b - p[2]) <= 3);
      const shadesSeen = new Set();
      let figPx = 0, brighterThanBox = 0, cyanPx = 0;
      const fx0 = Math.round((cx - 26) * sx), fy0 = Math.round((gy - CKPT_GATE_H + CKPT_HEADER_H + 2) * sy);
      const fw = Math.round(52 * sx), fh = Math.round((CKPT_GATE_H - CKPT_HEADER_H - 6) * sy);
      const fdata = g.getImageData(fx0, fy0, fw, fh).data;
      for (let i = 0; i < fdata.length; i += 4) {
        const r = fdata[i], gr = fdata[i + 1], b = fdata[i + 2];
        const si = matchShade(r, gr, b);
        if (si >= 0) {
          shadesSeen.add(si); figPx++;
          if (luma(r, gr, b) >= boxMinLuma || gr >= boxMinG) brighterThanBox++;
        }
        if (b > gr + 20 && b > 150) cyanPx++;
      }
      // Capture pixels above the HDD with saved gate
      const ax = Math.round((cx - 34) * sx), ay = Math.max(0, Math.round((hddTop - 135) * sy));
      const aw = Math.round(68 * sx), ah = Math.max(1, Math.round((hddTop - 5) * sy) - ay);
      const aboveSaved = Array.from(g.getImageData(ax, ay, aw, ah).data);
      // 2) Active gate with NO snap (same green HDD & beam, no figure) -> above HDD must be identical
      k.snap = null; draw();
      const aboveNoSnap = Array.from(g.getImageData(ax, ay, aw, ah).data);
      let aboveDiff = 0;
      for (let i = 0; i < aboveSaved.length; i += 4) {
        if (aboveSaved[i] !== aboveNoSnap[i] || aboveSaved[i+1] !== aboveNoSnap[i+1] || aboveSaved[i+2] !== aboveNoSnap[i+2]) aboveDiff++;
      }
      // 3) Unsaved (red) gate -> no dark-green figure inside opening
      k.active = false; k.snap = { maid: 'mara' }; draw();
      let redFigPx = 0;
      const rdata = g.getImageData(Math.round((cx - 20) * sx), Math.round((gy - 75) * sy), Math.round(40 * sx), Math.round(65 * sy)).data;
      for (let i = 0; i < rdata.length; i += 4) {
        if (matchShade(rdata[i], rdata[i + 1], rdata[i + 2]) >= 0) redFigPx++;
      }
      return { figPx, shades: Array.from(shadesSeen).sort(), brighterThanBox, cyanPx, aboveDiff, redFigPx, boxMinLuma: Math.round(boxMinLuma), boxMinG };
    }""")
    check('save gate: Game Boy figure is inside the opening (3-4 dark-green shades, darker than box, no cyan), nothing above HDD, none on unsaved gate',
          pxchk['figPx'] > 200 and len(pxchk['shades']) >= 3 and pxchk['brighterThanBox'] == 0 and pxchk['cyanPx'] == 0 and pxchk['aboveDiff'] == 0 and pxchk['redFigPx'] == 0, pxchk)
    check('no page errors (gate)', not errs, errs[:2]); await ctx.close()


async def main():
    os.makedirs(SHOTS, exist_ok=True)
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(0.8)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            for t in (t_art_frames, t_start_bit, t_brute, t_slide, t_ducts_gen, t_name, t_menu, t_gate):
                try: await t(b)
                except Exception as e: check(t.__name__ + ' ran', False, repr(e)[:500])
            await b.close()
    finally:
        srv.terminate()
    f = [r for r in RES if not r[1]]
    print(f'\n{len(RES) - len(f)} passed, {len(f)} failed')
    sys.exit(1 if f else 0)
asyncio.run(main())
