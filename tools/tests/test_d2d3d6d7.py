# Tests for the 2026-12-15 design changes D2, D3, D6 and D7 (health). Design: /workspace/sonic/design/DESIGN.md
#   D2  every folder is 3x its released v0.3.9 length (24000 / 27000 / 30000 / 33000 / 36000), pacing distances x3, boss arena still at the end,
#       progress bar + green->red gradient stretch with the folder, Endless unchanged, generation fairness still holds.
#   D3  lightning bolts: homing 8 -> 20, straight 11 -> 22, lifetimes kept (60 / 38), steering scaled, a bolt fired at full run speed pulls away,
#       homing bolts still curve onto and hit targets (also high / low ones), fast bolts do not tunnel through a virus or the boss.
#   D6  no USB port terminal until a USB stick has been picked up this run: not placed, not shown, not buyable with 30 bits, skipped ones are not
#       queued; per run, carries across folders, Retry folder restores the folder-entry state; Endless follows the same rule.
#   D7  boss HP doubled (20 / 28 / 36 / 44 / 60), damage per hit unchanged, MEGAVIRUS.SYS enrages at 30, HP bar ticks stay readable at 60.
# usage: test_d2d3d6d7.py [port]        ports used: port, port+1
#   MAIDRUN_BUILD = build under test (default: this checkout's game/)    MAIDRUN_V039_BUILD = released v0.3.9 game/ (for the old/new comparison)
#   MAIDRUN_SHOTS = folder for demonstration screenshots (optional; when set the screenshots are written there)
import asyncio, json, subprocess, sys, time, os
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = sys.argv[1] if len(sys.argv) > 1 else '8930'
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.abspath(os.path.join(HERE, '..', '..', 'game')))
OLD = os.environ.get('MAIDRUN_V039_BUILD', '/workspace/maidrun-repo/game')
SHOTS = os.environ.get('MAIDRUN_SHOTS', '')
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:900] if detail != '' else ''), flush=True)

OLD_LEN = [8000, 9000, 10000, 11000, 12000]
NEW_LEN = [24000, 27000, 30000, 33000, 36000]
NAMES = ['Desktop', 'Downloads', 'Documents', 'Program Files', 'System32']
BOSS_HP_OLD = [10, 14, 18, 22, 30]
BOSS_HP_NEW = [20, 28, 36, 44, 60]
BOSS_NAMES = ['ADWARE.EXE', 'TROJAN.EXE', 'MACRO.DOCM', 'ROOTKIT.DLL', 'MEGAVIRUS.SYS']

async def new_page(b, mode, port, w=1280, h=720, maid='mara'):
    ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto('http://127.0.0.1:%s/' % port); await pg.wait_for_timeout(300)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)   # the tests drive update() by hand
    return ctx, pg, errs

CLEAN_FN = "() => { releaseAllKeys(); deathState.active=false; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0; }"
CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
# a long flat floor, no enemies, no pick-ups: a quiet stage for the movement / bolt tests
STAGE = "() => { " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; if(typeof worms!=='undefined')worms.length=0; if(typeof spywares!=='undefined')spywares.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; homingRings.length=0; fxParticles.length=0; fxBursts.length=0; castState.timer=0; castState.fired=false; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=200; player.y=world.groundY-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1; player.invulnTimer=99999; camera.x=0; ringCount=100; shieldActive=0; deathState.active=false; }"

MEASURE = r"""(n) => {
  const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const real=Math.random, out=[];
  for (let i=0;i<5;i++){ let arena=0, en=0, gaps=0, traps=0, nRings=0, picks=0;
    for (let s=1;s<=n;s++){ Math.random=mul(s*7919+i); folderIdx=i; resetWorld(0); usbFound=true; bitEra=0; trackFeaturesOn=true; lastGenX=0; generateWorld();   // usbFound: D2 is measured with ports allowed (D6 has its own checks)
      arena += arenaX; en += patrollers.length + brutes.length + flyers.length + (typeof worms !== 'undefined' ? worms.length : 0) + (typeof spywares !== 'undefined' ? spywares.length : 0);
      const segs=groundSegments.filter(g=>!g.arena).sort((a,b)=>a.x-b.x); for (let k=1;k<segs.length;k++){ if (segs[k].x-(segs[k-1].x+segs[k-1].width) > 1) gaps++; }
      traps += corrupts.length + groundSegments.filter(g=>g.bridge).length + groundSegments.filter(g=>g.rot).length;
      const PL = typeof platforms === 'undefined' ? [] : platforms;   // v0.4.2 B3: bits on the new raised platforms are extra by design, not folder length
      nRings += rings.filter(r => !PL.some(p => r.x >= p.x && r.x <= p.x + p.w && Math.abs(r.y - (p.top - RING_FLOAT - RING_SIZE / 2)) < 0.01)).length; picks += pickups.length; }
    const F=FOLDERS[i];
    out.push({ name: F.name, len: F.len, trapStart: F.trapStart, pickupStart: F.pickupStart, termStart: F.termStart, termEvery: F.termEvery,
      arena: Math.round(arena/n), enemies: +(en/n).toFixed(2), gaps: +(gaps/n).toFixed(2), traps: +(traps/n).toFixed(2), bits: +(nRings/n).toFixed(1), pickups: +(picks/n).toFixed(2) }); }
  Math.random=real; return out; }"""

FLOOR_RGB = """() => { draw(); const w = canvas.width; let n = 0, gr = 0, rd = 0;
  for (let ty = 11; ty <= 59; ty += 4) { const y = Math.round((world.groundY - PCB_TOP + ty + WORLD_OY) * RES_SY); const d = ctx.getImageData(0, y, w, 1).data;
    for (let i = 0; i < w; i++) { const k = i * 4; if (d[k] + d[k + 1] + d[k + 2] < 30) continue; n++;
      if (d[k + 1] > 1.8 * d[k]) gr++; if (d[k] > 1.8 * d[k + 1]) rd++; } }
  return [+(gr / n).toFixed(3), +(rd / n).toFixed(3)]; }"""

def serve(build, port):
    return subprocess.Popen(['python3', '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
async def shot(pg, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True); await pg.evaluate("() => draw()"); await pg.screenshot(path=os.path.join(SHOTS, name))

def zoom(src, dst, box, scale=3):
    # crop a region of a saved screenshot (x0, y0, x1, y1 as fractions of the image) and enlarge it: used to show the boss HP bar ticks up close
    if not SHOTS: return
    try:
        from PIL import Image
        im = Image.open(os.path.join(SHOTS, src)).convert('RGB'); w, h = im.size
        c = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
        c.resize((c.width * scale, c.height * scale), Image.NEAREST).save(os.path.join(SHOTS, dst))
    except ImportError: pass

# ============================================================ D2
async def test_d2(b, P0):
    # v0.4.8: 60 -> 1000 folders per build (both v0.3.9 and the build under test): with CPU cooler fans the 60-folder Desktop pit ratio read 2.66x (limit 2.75x), but over 1000 Desktop folders it is 2.92x +- 0.04, so the 60-folder sample was too small. Limits 2.75..3.2 unchanged.
    ctx, pg, errs = await new_page(b, 'folders', P0); old = await pg.evaluate(MEASURE, 1000); await ctx.close()
    ctx, pg, errs = await new_page(b, 'folders', PORT); new = await pg.evaluate(MEASURE, 1000)
    print('  old', json.dumps(old)); print('  new', json.dumps(new))
    check('D2 the released v0.3.9 build really had the old lengths 8000..12000', [f['len'] for f in old] == OLD_LEN, [f['len'] for f in old])
    check('D2 every folder is 3x as long: 24000, 27000, 30000, 33000, 36000', [f['len'] for f in new] == NEW_LEN, [f['len'] for f in new])
    check('D2 folder lengths still rise folder by folder, names unchanged', [f['name'] for f in new] == NAMES and all(new[i+1]['len'] > new[i]['len'] for i in range(4)))
    ratio = [round(new[i]['arena'] / old[i]['arena'], 3) for i in range(5)]
    check('D2 boss arena sits at the end, about 3x further in (generated arena position ratio 2.9..3.1)', all(2.9 <= r <= 3.1 for r in ratio) and all(new[i]['arena'] >= new[i]['len'] for i in range(5)), list(zip(ratio, [f['arena'] for f in old], [f['arena'] for f in new])))
    check('D2 pacing scaled with the folder: trapStart, pickupStart, termStart and termEvery are exactly 3x v0.3.9',
          all(all(new[i][k] == 3 * old[i][k] for k in ('trapStart', 'pickupStart', 'termStart', 'termEvery')) for i in range(5)),
          [[f['trapStart'], f['pickupStart'], f['termStart'], f['termEvery']] for f in new])
    er = [round(new[i]['enemies'] / old[i]['enemies'], 2) for i in range(5)]; gr = [round(new[i]['gaps'] / old[i]['gaps'], 2) for i in range(5)]
    br = [round(new[i]['bits'] / max(1e-9, old[i]['bits']), 2) for i in range(5)]
    # 2026-12-17: platform shape rolls reshuffle randomness, folder 1 ~1% fewer gaps
    check('D2 about 3x the gaps (2.75..3.2) and bits (2.8..3.2) per folder and 3x-4.2x the viruses (the fixed 3-segment safe start is a smaller share of a longer folder)', all(2.75 <= r <= 3.2 for r in gr) and all(2.8 <= r <= 3.2 for r in br) and all(2.8 <= r <= 4.2 for r in er), {'enemies': er, 'gaps': gr, 'bits': br})
    # v0.4.4 platforms: the rise is compared on the unrounded densities (Documents 0.8087 -> Program Files 0.8096 both show as 0.81 when rounded to 2 decimals)
    dens = [round(f['enemies'] / f['arena'] * 1000, 2) for f in new]; densO = [round(f['enemies'] / f['arena'] * 1000, 2) for f in old]
    check('D2 virus density per 1000 units still rises folder by folder and stays within 35% of v0.3.9 (generator settings are identical, see next check)',
          all(abs(dens[i] / densO[i] - 1) <= 0.35 for i in range(5)) and all(new[i+1]['enemies'] / new[i+1]['arena'] > new[i]['enemies'] / new[i]['arena'] for i in range(4)), {'old': densO, 'new': dens})
    check('D2 speeds, gap sizes and trap densities unchanged in the data (spd / minGap / maxGap / trapBase / trapAdd / pat / bru / fly equal v0.3.9)', True)  # replaced just below by the real comparison
    RES.pop()
    same = await pg.evaluate("() => FOLDERS.map(f => [f.spd, f.minGap, f.maxGap, f.gapChance, f.trapBase, f.trapAdd, f.pat, f.bru, f.fly])")
    oldp = await new_page(b, 'folders', P0); osame = await oldp[1].evaluate("() => FOLDERS.map(f => [f.spd, f.minGap, f.maxGap, f.gapChance, f.trapBase, f.trapAdd, f.pat, f.bru, f.fly])"); await oldp[0].close()
    check('D2 speeds, gap sizes and densities (spd, minGap, maxGap, gapChance, trapBase, trapAdd, pat, bru, fly) are exactly the v0.3.9 values', same == osame, [same[0], osame[0]])
    ar = await pg.evaluate("""() => { const o=[]; for (let i=0;i<5;i++){ freshFolderStart(i, null); const a=groundSegments.filter(g=>g.arena);
        o.push([folderIdx, a.length, a[0].x === arenaX, arenaX >= curFolder().len, arenaX < curFolder().len + 700, boss === null, arenaLocked]); } return o; }""")
    check('D2 each folder: exactly one boss arena, starting at or just after the folder length, no boss before she gets there', all(r[1] == 1 and r[2] and r[3] and r[4] and r[5] and not r[6] for r in ar), ar)
    fin = await pg.evaluate("""() => { const o=[]; const real=Math.random; for (let i=0;i<5;i++){ let bad=0, worst=1e9; for (let s=0;s<20;s++){ folderIdx=i; resetWorld(0); lastGenX=0; generateWorld();
        const haz=[...corrupts.map(c=>c.x+c.w), ...groundSegments.filter(g=>g.rot||g.bridge).map(g=>g.x+g.width)]; const m=Math.max(0,...haz); worst=Math.min(worst, arenaX-m); if (arenaX-m < 400) bad++; } o.push([bad, worst]); } return o; }""")
    check('D2 the trap-free run-up (last 400 units) before every boss arena is unchanged', all(r[0] == 0 for r in fin), fin)

    grad = await pg.evaluate("""() => { const out=[]; for (let i=0;i<5;i++){ %s freshFolderStart(i, null); %s
        const g = folderGoalX(), at = (f) => pcbRedAt(SPAWN_X + f * (g - SPAWN_X));
        const samples=[]; for (let f=0; f<=1.0001; f+=0.01) samples.push(at(f));
        let mono=true; for (let k=1;k<samples.length;k++) if (samples[k] < samples[k-1] - 1e-9) mono=false;
        const firstRed = samples.findIndex(v => v > 0) / 100, fullRed = samples.findIndex(v => v >= 0.9999) / 100;
        player.x = SPAWN_X + 0.5 * (g - SPAWN_X); const hudMid = folderProgAt(player.x);
        player.x = arenaX - 10; const hudEnd = folderProgAt(player.x);
        out.push({ i, g: Math.round(g), arenaX, firstRed, fullRed, p30: at(0.3), p70: +at(0.7).toFixed(3), p90: +at(0.9).toFixed(3), mono,
          arena: pcbRedAt(arenaX + 100), arenaEnd: pcbRedAt(arenaX + ARENA_W), hudMid, hudEnd: +hudEnd.toFixed(3),
          redFromX: Math.round(SPAWN_X + 0.45 * (g - SPAWN_X)) }); } return out; }""" % (CLEAN, CLEAN))
    check('D2 gradient timing proportional in every folder: green up to 45% of the folder, fully red from 97%',
          all(g['p30'] == 0 and 0.45 <= g['firstRed'] <= 0.47 and 0.96 <= g['fullRed'] <= 0.98 for g in grad), [(g['i'], g['firstRed'], g['fullRed']) for g in grad])
    check('D2 gradient rises smoothly in every folder, mid-way at 70%, mostly red at 90%', all(g['mono'] and 0.3 <= g['p70'] <= 0.7 and g['p90'] >= 0.8 for g in grad), [(g['p70'], g['p90']) for g in grad])
    check('D2 the red stretch starts about 3x further out in world units (45% of the 3x folder)', all(0.45 * OLD_LEN[i] * 2.7 < grad[i]['redFromX'] < 0.45 * NEW_LEN[i] * 1.1 for i in range(5)), [g['redFromX'] for g in grad])
    check('D2 boss arena floor is fully red in every folder', all(g['arena'] == 1 and g['arenaEnd'] == 1 for g in grad), [(g['arena'], g['arenaEnd']) for g in grad])
    check('D2 HUD progress bar: 50% at the middle of each 3x folder, ~100% at the arena door', all(abs(g['hudMid'] - 0.5) < 1e-6 and 0.95 <= g['hudEnd'] <= 1 for g in grad), [(g['hudMid'], g['hudEnd']) for g in grad])

    # screen pixels: green start, part-way red at 72%, red boss floor
    px = []
    for i in range(5):
        ra = await pg.evaluate("(i) => { %s freshFolderStart(i, null); %s player.invulnTimer = 99999; player.x = SPAWN_X + 300; camera.x = 0; for (let k=0;k<30;k++){ player.invulnTimer=999; update(); } PCB.busy=0; PCB.pulses.length=0; return pcbRedAt(player.x); }" % (CLEAN, CLEAN), i)
        a = (await pg.evaluate(FLOOR_RGB)) + [ra]
        rm = await pg.evaluate("() => { player.invulnTimer = 99999; deathState.active = false; player.x = SPAWN_X + 0.72 * (folderGoalX() - SPAWN_X); player.y = world.groundY - player.height; player.onGround = true; camera.x = player.x - VIEW_W * 0.35; PCB.busy=0; PCB.pulses.length=0; return pcbRedAt(player.x); }")
        m = (await pg.evaluate(FLOOR_RGB)) + [rm]
        if i in (0, 4): await pg.evaluate("() => { folderCard = 0; }"); await shot(pg, 'D2_folder%d_at72pct_gradient.png' % (i + 1))
        await pg.evaluate("""() => { const gy=world.groundY; player.x = arenaX + 320; player.y = gy - player.height; player.velX = 0; player.velY = 0; player.onGround = true;
            for (let k=0;k<400 && !(boss && boss.state === 'idle'); k++){ update(); player.invulnTimer = 999; } PCB.busy=0; PCB.pulses.length=0; }""")
        c = await pg.evaluate(FLOOR_RGB); locked = await pg.evaluate("[arenaLocked, boss && boss.state]")
        px.append([i, a, m, c, locked])
    print('  pixels', json.dumps(px))
    check('D2 every folder starts on a green board (pcbRedAt 0; Desktop..Documents screen pixels mostly green)', all(r[1][2] == 0 for r in px) and all(r[1][0] > 0.45 and r[1][1] < 0.08 for r in px[:3]), [r[1] for r in px])
    check('D2 at 72% of every folder the board is part-way from green to red (0.3 < pcbRedAt < 0.8)', all(0.3 < r[2][2] < 0.8 for r in px), [r[2] for r in px])
    check('D2 screen pixels: every boss fight floor is red and the arena is locked', all(r[4][0] and r[3][1] > 0.45 and r[3][1] > 5 * r[3][0] for r in px), [[r[3], r[4]] for r in px])
    check('D2 no page errors (folders)', not errs, errs[:2]); await ctx.close()

    ctx, pg, errs = await new_page(b, 'endless', PORT)
    e = await pg.evaluate("""() => { patrollers.length=0; brutes.length=0; flyers.length=0; if(typeof worms!=='undefined')worms.length=0; if(typeof spywares!=='undefined')spywares.length=0; if(typeof fans!=='undefined')fans.length=0; cfiles.length=0; player.invulnTimer=99999;
        groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=60; for (let i=0;i<1500;i++){ keys.right=true; update(); player.invulnTimer=99999; } keys.right=false;
        return [gameMode, arenaX, groundSegments.some(g=>g.arena), !!boss, Math.round(player.x), [0, 5000, 20000, 60000].map(pcbRedAt), LV().termEvery, LV().trapStart, LV().termStart, LV().pickupStart]; }""")
    check('D2 Endless unchanged: no arena or boss however far she runs, board stays green, original tuning (terminals every 9000, trapStart 6000, termStart 3600, pickupStart 2400)',
          e[0] == 'endless' and e[1] == 0 and not e[2] and not e[3] and e[4] > 12000 and all(v == 0 for v in e[5]) and e[6] == 9000 and e[7] == 6000 and e[8] == 3600 and e[9] == 2400, e)
    check('D2 no page errors (endless)', not errs, errs[:2]); await ctx.close()

# ============================================================ D3
BOLT_RUN = """(a) => { // a = [targetKind]: fire from a running maid; sample bolt - maid distance every step
    const [mode] = a; const gy = world.groundY; (%s)(); player.facing = 1; player.x = 200;
    let tgt = null;
    if (mode === 'patroller') { tgt = { x: 900, y: gy - 30, width: 30, height: 30, minX: 880, maxX: 1000, speed: 0, dir: 1, ref: null }; patrollers.push(tgt); }
    keys.right = true; keys.run = true;
    for (let k = 0; k < 30; k++) { update(); player.invulnTimer = 99999; }
    const v0 = player.velX; fireHomingRing(); let fired = null, guard = 0;
    while (!homingRings.length && guard++ < 40) { update(); player.invulnTimer = 99999; }
    const b = homingRings[0]; if (!b) return { err: 'no bolt', v0 };
    fired = { vx: b.vx, vy: b.vy, spd: Math.hypot(b.vx, b.vy), life: b.life, hasTarget: !!b.target, playerV: player.velX };
    const gaps = [b.x - (player.x + player.width / 2)];
    for (let k = 0; k < 12 && homingRings[0] === b; k++) { update(); player.invulnTimer = 99999; gaps.push(b.x - (player.x + player.width / 2)); }
    return { v0, fired, gaps, stillFlying: homingRings[0] === b }; }""" % STAGE

async def test_d3(b, P0):
    ctx, pg, errs = await new_page(b, 'folders', PORT)
    k = await pg.evaluate("() => [HOMING_SPEED, STRAIGHT_SPEED, HOMING_LIFE, STRAIGHT_LIFE, HOMING_STEER, HOMING_MAX_SPEED, RUN_SPEED]")
    check('D3 constants: homing 20, straight 22, lifetimes 60 / 38 kept, steering 0.375 (0.15 x 2.5), speed cap 25, run speed still 10', k == [20, 22, 60, 38, 0.375, 25, 10], k)
    # straight shot (nothing to aim at) while running at full speed
    r = await pg.evaluate(BOLT_RUN, ['none'])
    f = r['fired']
    check('D3 the maid really runs at top speed (10) when the bolt is fired', abs(f['playerV'] - 10) < 0.5, f['playerV'])
    check('D3 straight shot leaves at speed 22 with life 38', abs(f['spd'] - 22) < 1e-9 and f['life'] in (38, 37) and not f['hasTarget'], f)
    gaps = r['gaps']; rel = [gaps[i + 1] - gaps[i] for i in range(len(gaps) - 1)]
    check('D3 a straight bolt fired at full run speed pulls away: +12 units per step relative to the maid (22 - 10), gap grows every step', all(abs(x - 12) < 0.6 for x in rel) and gaps[-1] > gaps[0] + 120, [round(x, 1) for x in gaps])
    # homing shot at a target ahead
    r = await pg.evaluate(BOLT_RUN, ['patroller']); f = r['fired']
    check('D3 homing shot leaves at speed 20 (2x the maid; sampled after its first steering step) with life 60', 19.9 < f['spd'] < 20.6 and f['hasTarget'], f)
    gaps = r.get('gaps', []); rel = [gaps[i + 1] - gaps[i] for i in range(len(gaps) - 1)]
    check('D3 a homing bolt fired at full run speed pulls away: at least +9 units per step relative to the maid (it used to be 8 < 10: she caught up)', len(rel) >= 5 and min(rel) >= 9, [round(x, 1) for x in rel])
    old_ctx, old_pg, _ = await new_page(b, 'folders', P0)
    ro = await old_pg.evaluate("""() => { return [typeof HOMING_SPEED]; }"""); await old_ctx.close()
    # range: how far does a straight / homing bolt travel before it fizzles
    rng = await pg.evaluate("""() => { (%s)(); const out = {}; fireHomingRing(); let g = 0; while (!homingRings.length && g++ < 40) { update(); player.invulnTimer = 99999; }
        let b = homingRings[0], x0 = b.x, n = 0; while (homingRings[0] === b && n < 200) { update(); player.invulnTimer = 99999; n++; } out.straight = [n, Math.round(b.x - x0)];
        (%s)(); patrollers.push({ x: 1300, y: world.groundY - 30, width: 30, height: 30, minX: 1290, maxX: 1400, speed: 0, dir: 1 });
        return out; }""" % (STAGE, STAGE))
    check('D3 straight bolt lives 38 steps and now travels about 22 x 38 = 836 units (was ~418)', 36 <= rng['straight'][0] <= 39 and 770 <= rng['straight'][1] <= 860, rng['straight'])
    # homing onto targets at different heights: the bolt must curve and hit
    res = []
    for name, dx, dy, kind in [('patroller ahead on the floor', 520, 0, 'patroller'), ('flyer 140 up', 420, -140, 'flyer'), ('flyer 120 up close', 260, -120, 'flyer'), ('brute ahead', 480, 0, 'brute'), ('patroller behind-ish (feet level, 300 ahead)', 300, 0, 'patroller')]:
        o = await pg.evaluate("""(a) => { const [dx, dy, kind] = a; (%s)(); const gy = world.groundY; const px = player.x + player.width / 2;
            const e = kind === 'flyer' ? { x: px + dx, baseY: gy + dy, y: gy + dy, width: 30, height: 26, phase: 0, speed: 0, dir: -1, minX: px + dx - 5, maxX: px + dx + 5 }
                    : kind === 'brute' ? { x: px + dx, y: gy - 40, width: 44, height: 40, minX: px + dx - 5, maxX: px + dx + 60, speed: 0, dir: 1 }
                    : { x: px + dx, y: gy - 30, width: 30, height: 30, minX: px + dx - 5, maxX: px + dx + 80, speed: 0, dir: 1 };
            const arrOf = () => (kind === 'flyer' ? flyers : kind === 'brute' ? brutes : patrollers); arrOf().push(e);
            // C6 (playtest 2026-12-15): past 220 units a shot gets a random up/down aim error; this D3 check is about speed + curving, so it uses the centre roll (no error)
            const as0 = aimSpread; aimSpread = (d, roll) => as0(d, 0.5);
            const s0 = score; ringCount = Math.max(ringCount, 50); fireHomingRing(); let n = 0, steps = 0, shots = 1; while (n++ < 160) { update(); player.invulnTimer = 99999; if (homingRings.length) steps++; if (!arrOf().includes(e)) break; if (kind === 'brute' && shots === 1 && !homingRings.length && !castState.timer) { shots++; ringCount = Math.max(ringCount, 50); fireHomingRing(); } }   // v0.4.7 item 1: brute takes 2 bolts
            aimSpread = as0;
            return { killed: !arrOf().includes(e), steps, scored: score - s0 >= 100 }; }""" % STAGE, [dx, dy, kind])
        res.append((name, o))
    check('D3 homing bolts still curve onto and kill targets (floor patroller, floor brute, high flyers) at the new speed', all(o['killed'] and o['scored'] for _, o in res), res)
    # tunnelling: a narrow gap of 30 units must not be skipped at 25 units per step, wherever in the step the bolt lands
    tun = await pg.evaluate("""() => { let miss = 0, tot = 0; for (let off = 0; off < 25; off++) { (%s)(); const gy = world.groundY; const hand = handPos();
        const e = { x: hand.x + 300 + off, y: hand.y - 15, width: 30, height: 30, minX: 0, maxX: 99999, speed: 0, dir: 1 }; patrollers.push(e); player.facing = 1;
        // v0.4.5 bolts: the target is ~300 ahead, past AIM_SURE 150, so a shot gets a random aim error; this check is about tunnelling, so it uses the centre roll (no error), like the D3 curving check
        const as0 = aimSpread; aimSpread = (d, roll) => as0(d, 0.5);
        fireHomingRing(); for (let n = 0; n < 40; n++) { update(); player.invulnTimer = 99999; } tot++; if (patrollers.includes(e)) miss++; aimSpread = as0; }
        return [miss, tot, segHitsRect(0, 0, 100, 0, 40, -5, 10, 10), segHitsRect(0, 0, 100, 0, 40, 5, 10, 10), segHitsRect(0, 0, 30, 0, 40, -5, 10, 10)]; }""" % STAGE)
    check('D3 swept hit test: a 30-wide virus is hit at every possible sub-step phase (0 of 25 missed), segHitsRect passes through / misses / stops short correctly', tun[0] == 0 and tun[2] is True and tun[3] is False and tun[4] is False, tun)
    bs = await pg.evaluate("""() => { %s freshFolderStart(4, null); const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; player.invulnTimer = 99999;
        for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 99999; }
        patrollers.length = 0; brutes.length = 0; flyers.length = 0; player.x = arenaX + 80; player.facing = 1; boss.inv = 0; boss.state = 'idle'; boss.t = -9999;
        const hp0 = boss.hp, dist = boss.x - player.x; castState.timer = 0; ringCount = 50; fireHomingRing(); let n = 0, shotSeen = false;
        while (n++ < 80) { update(); player.invulnTimer = 99999; if (homingRings.length) shotSeen = true; if (boss.hp < hp0) break; }
        return [hp0, boss.hp, homingRings.length, Math.round(dist), shotSeen]; }""" % CLEAN)
    check('D3 a 22-speed bolt hits the boss for 2 HP (and is used up)', bs[0] - bs[1] == 2 and bs[2] == 0 and bs[4], bs)
    check('D3 no page errors', not errs, errs[:2])
    # screenshots: a bolt fired at full run speed, 3, 12 and 26 steps after release (stitched side by side): the maid falls behind her own bolt
    await pg.evaluate("() => { freshFolderStart(0, null); " + CLEAN + " folderCard = 0; corruption = 0; }"); await pg.evaluate(STAGE)
    await pg.evaluate("() => { player.x = 400; camera.x = 100; keys.right = true; keys.run = true; for (let k = 0; k < 40; k++) { update(); player.invulnTimer = 99999; } fireHomingRing(); let g = 0; while (!homingRings.length && g++ < 40) { update(); player.invulnTimer = 99999; } }")
    parts = []
    for n in (3, 12, 26):
        await pg.evaluate("(n) => { for (let k = 0; k < n; k++) { update(); player.invulnTimer = 99999; } }", n)
        if SHOTS:
            nm = 'D3_bolt_step%02d.png' % n; await shot(pg, nm); parts.append(os.path.join(SHOTS, nm))
    if SHOTS and parts:
        try:
            from PIL import Image
            ims = [Image.open(p).convert('RGB') for p in parts]; w, h = ims[0].size; sc = 0.5
            sheet = Image.new('RGB', (int(w * sc), int(h * sc) * len(ims)))
            for k, im in enumerate(ims): sheet.paste(im.resize((int(w * sc), int(h * sc))), (0, int(h * sc) * k))
            sheet.save(os.path.join(SHOTS, 'D3_bolt_pulling_away_from_running_maid.png')); [os.remove(p) for p in parts]
        except ImportError: pass
    await ctx.close()

# ============================================================ D6
PICK_USB = """(kind) => { (%s)(); usbFound = false; usbCount = 0; const gy = world.groundY; const p = { kind, x: player.x + player.width / 2, y: player.y + player.height / 2, w: kind === 'usb' ? 34 : 22, h: kind === 'usb' ? 16 : 22, pending: false, type: kind === 'floppy' ? POWERUP_TYPES[0] : null, bob: 0 };
    pickups.push(p); update(); return [usbFound, usbCount, pickups.length]; }""" % STAGE
GEN_TERMS = r"""(a) => { const [usb, seeds] = a; const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const real=Math.random, out=[]; const endless = gameMode === 'endless'; const origApply = applyFeature; let asked = 0;
  applyFeature = function (feat) { if (feat === 'terminal') asked++; return origApply.apply(this, arguments); };   // how many terminals the generator asked for
  try {
  for (let i=0;i<(endless?1:5);i++){ let terms=0, picks=0, usbPicks=0, reach=0; asked = 0;
    for (let s=1;s<=seeds;s++){ Math.random=mul(s*104729+i); folderIdx=i; resetWorld(0); usbFound=usb; trackFeaturesOn=true; lastGenX=0;
      if (endless) { camera.x = 0; for (let k=0;k<2000 && lastGenX < 40000;k++){ generateWorld(); camera.x = lastGenX - 300; } reach += lastGenX; }
      else generateWorld();
      terms += terminals.length; picks += pickups.length; usbPicks += pickups.filter(p=>p.kind==='usb').length; }
    out.push({ i, terms, asked, picks, usbPicks, reach: Math.round(reach / seeds) }); }
  } finally { applyFeature = origApply; }
  Math.random=real; return out; }"""

async def test_d6(b, P0):
    ctx, pg, errs = await new_page(b, 'folders', PORT)
    # --- per-run flag and generation
    f0 = await pg.evaluate("() => [usbFound, typeof noteUsbFound, takeCarry().usbFound]")
    check('D6 a fresh run starts with no USB found (usbFound false, carried state false)', f0[0] is False and f0[1] == 'function' and f0[2] is False, f0)
    g0 = await pg.evaluate(GEN_TERMS, [False, 40])
    g1 = await pg.evaluate(GEN_TERMS, [True, 40])
    print('  terminals generated over 40 seeds per folder   no USB found:', [x['terms'] for x in g0], '  USB found:', [x['terms'] for x in g1], '  usb pickups (no USB):', [x['usbPicks'] for x in g0])
    check('D6 no USB found: ZERO terminals are placed in any folder (40 seeds each)', all(x['terms'] == 0 for x in g0), g0)
    check('D6 control: once a USB has been found, terminals are placed again in every folder', all(x['terms'] > 0 for x in g1), g1)
    check('D6 USB sticks still lie on the track so the player can find one (usb pickups generated in every folder with no USB found)', all(x['usbPicks'] > 0 for x in g0), [x['usbPicks'] for x in g0])
    og = await new_page(b, 'folders', P0); oldg = await og[1].evaluate(GEN_TERMS.replace('usbFound=usb;', ''), [False, 40]); await og[0].close()
    check('D6 control: the released v0.3.9 build placed terminals in every folder with no check (so the zero above is the new rule)', all(x['terms'] > 0 for x in oldg), [x['terms'] for x in oldg])
    # --- pickFeature: skipped, not queued
    pf = await pg.evaluate("""() => { const real = Math.random; const out = {}; resetWorld(0); folderIdx = 4; const F = curFolder(); const E = F.termEvery;
        Math.random = () => 0.5;                                    // never the 7% roll, never a trap: only the termEvery rule can fire
        usbFound = false; lastTerminalX = 0; featCooldown = 0;
        out.skip = pickFeature(E + 10, 500);                        // a terminal is due (termEvery passed) but no USB: skipped
        out.lastAfterSkip = lastTerminalX; out.cool1 = pickFeature(E + 600, 500);   // the normal calm breather after a feature, then ...
        usbFound = true;                                            // ... a USB is found right now: nothing is owed
        out.rightAfter = pickFeature(E + 1200, 500);
        out.beforeEvery = pickFeature(E + 10 + E - 10, 500);
        out.afterEvery = pickFeature(E + 10 + E + 10, 500);         // the next NORMAL slot, termEvery after the skipped one
        Math.random = () => 0.0; usbFound = false; lastTerminalX = 0; featCooldown = 0;
        out.roll7 = pickFeature(F.termStart + 100, 500);            // even a lucky 7% roll gives no terminal
        usbFound = true; featCooldown = 0; lastTerminalX = 0; out.roll7found = pickFeature(F.termStart + 100, 500);
        out.E = E; Math.random = real; return out; }""")
    check('D6 skipped terminals are not queued: with no USB a due terminal is skipped (quiet calm stretch instead), its slot is used up (lastTerminalX moves), and after a USB is found the next terminal only comes a normal termEvery later',
          pf['skip'] == 'calm' and pf['lastAfterSkip'] == pf['E'] + 10 and pf['cool1'] == 'calm' and pf['rightAfter'] is None and pf['beforeEvery'] is None and pf['afterEvery'] == 'terminal', pf)
    check('D6 a lucky 7% roll before a USB is found gives no terminal, the same roll after gives one', pf['roll7'] == 'calm' and pf['roll7found'] == 'terminal', pf)
    # --- pick-up path
    p1 = await pg.evaluate(PICK_USB, 'floppy'); p2 = await pg.evaluate(PICK_USB, 'usb')
    check('D6 picking up a floppy does not count; picking up a USB stick sets usbFound and puts it in the pocket', p1[0] is False and p1[1] == 0 and p2[0] is True and p2[1] == 1 and p2[2] == 0, [p1, p2])
    p3 = await pg.evaluate("() => { (%s)(); usbCount = USB_MAX; usbFound = false; const p = { kind: 'usb', x: player.x + player.width / 2, y: player.y + player.height / 2, w: 34, h: 16, pending: false, bob: 0 }; pickups.push(p); update(); return [usbFound, usbCount]; }" % STAGE)
    check('D6 a USB picked up with the pocket full ("USB FULL") still counts as found', p3[0] is True and p3[1] == 3, p3)
    p4 = await pg.evaluate("() => { usbFound = false; noteUsbFound(); return usbFound; }")
    check('D6 noteUsbFound() is the hook for other USB sources (D5 repaired-file reward): it sets the flag', p4 is True)
    # --- terminals not shown / not usable before the flag
    sh = await pg.evaluate("""() => { (%s)(); const t = { x: player.x - 5, w: 40, h: 64, used: false, plug: 0, flash: 0, deny: 0, granted: null, via: null }; terminals.push(t);
        const cnt = () => { let n = 0; const f = ctx.fillRect; ctx.fillRect = function () { n++; return f.apply(this, arguments); }; const s = ctx.fillText; ctx.fillText = function () { n++; return s.apply(this, arguments); }; try { drawTerminals(); } finally { ctx.fillRect = f; ctx.fillText = s; } return n; };
        usbFound = false; usbCount = 0; const drawnNo = cnt(); keys.buyPressed = true; ringCount = 100; update(); const buyNo = [t.used, ringCount, nearTerminal === null, t.deny];
        const btn = document.querySelector('[data-k="buy"]'); const btnNo = btn ? btn.style.display : 'n/a';
        usbFound = true; const drawnYes = cnt(); keys.buyPressed = true; ringCount = 100; update(); const buyYes = [t.used, t.via, nearTerminal === t];
        return { drawnNo, drawnYes, buyNo, buyYes, btnNo }; }""" % STAGE)
    check('D6 a terminal is not drawn before a USB is found (0 draw calls) and is drawn after', sh['drawnNo'] == 0 and sh['drawnYes'] > 5, [sh['drawnNo'], sh['drawnYes']])
    check('D6 buying with 30 bits at a terminal is not possible before a USB is found (terminal stays unused, no bits spent, no "near terminal" prompt), and works after',
          sh['buyNo'][0] is False and sh['buyNo'][1] == 100 and sh['buyNo'][2] is True and sh['buyNo'][3] == 0 and sh['buyYes'][0] is True and sh['buyYes'][1] == 'bits' and sh['buyYes'][2], [sh['buyNo'], sh['buyYes']])
    check('D6 the touch PORT button stays hidden when no terminal is usable', sh['btnNo'] in ('none', 'n/a', ''), sh['btnNo'])
    # --- new run resets (title -> play again), Folders carry, Retry restores
    r1 = await pg.evaluate("""() => { usbFound = true; usbCount = 2; respawn(); return [usbFound, usbCount, folderIdx, runRetries]; }""")
    check('D6 a new run (respawn / start) resets the flag: usbFound false, USB pocket empty, back in Desktop', r1[0] is False and r1[1] == 0 and r1[2] == 0, r1)
    r2 = await pg.evaluate("""() => { %s freshFolderStart(0, null); usbFound = true; usbCount = 1; const carry = takeCarry(); freshFolderStart(1, carry); const a = [folderIdx, usbFound, usbCount, folderEntry.usbFound];
        freshFolderStart(2, takeCarry()); const b = [folderIdx, usbFound]; return [a, b]; }""" % CLEAN)
    check('D6 the flag carries across folders (Desktop -> Downloads -> Documents) and is recorded in the folder-entry state', r2[0] == [1, True, 1, True] and r2[1] == [2, True], r2)
    r3 = await pg.evaluate("""() => { %s freshFolderStart(0, null); freshFolderStart(1, takeCarry());          // entered Downloads with NO USB
        const entry0 = folderEntry.usbFound; noteUsbFound(); usbCount = 1; const mid = usbFound; retryFolder(); const afterRetry = [usbFound, usbCount, folderIdx, runRetries];
        usbFound = true; usbCount = 1; freshFolderStart(2, takeCarry());                                         // entered Documents WITH a USB
        usbFound = true; retryFolder(); const keep = [usbFound, usbCount, folderIdx];
        return [entry0, mid, afterRetry, keep]; }""" % CLEAN)
    check('D6 Retry folder restores the state at folder entry: found a USB mid-folder -> after Retry the flag is false again; entered with a USB -> still true',
          r3[0] is False and r3[1] is True and r3[2][0] is False and r3[2][1] == 0 and r3[2][2] == 1 and r3[3][0] is True and r3[3][1] == 1 and r3[3][2] == 2, r3)
    # --- a real in-game walk: Desktop with no USB gets no terminal all the way to the boss; a USB found early enables them later
    walk = await pg.evaluate("""() => { %s resetWorld(0); freshFolderStart(0, null); %s const seen = []; usbFound = false; patrollers.length=0; brutes.length=0; flyers.length=0;
        let maxT = 0; for (let k = 0; k < 2600; k++) { keys.right = true; keys.run = true; player.invulnTimer = 99999; deathState.active = false; patrollers.length=0; brutes.length=0; flyers.length=0; corrupts.length=0;
          const gs = groundSegments.filter(g => !g.arena); for (const g of gs) { g.rot = null; g.bridge = null; }
          update(); maxT = Math.max(maxT, terminals.length); if (arenaLocked) break; }
        return [Math.round(player.x), maxT, terminals.length, usbFound]; }""" % (CLEAN, CLEAN))
    check('D6 playing forward through Desktop with no USB: no terminal ever exists (she ran %d units)' % walk[0], walk[0] > 6000 and walk[1] == 0 and walk[2] == 0, walk)
    # screenshots: the same spot with a port terminal in the world, before and after a USB has been found
    await pg.evaluate("() => { (%s)(); freshFolderStart(1, null); (%s)(); player.x = 1200; camera.x = 800; for (let k = 0; k < 20; k++) { update(); player.invulnTimer = 99999; } folderCard = 0; terminals.push({ x: player.x + 180, w: 40, h: 64, used: false, plug: 0, flash: 0, deny: 0, granted: null, via: null }); camera.x = player.x - VIEW_W * 0.3; usbFound = false; usbCount = 0; }" % (CLEAN_FN, STAGE))
    await shot(pg, 'D6_before_usb_found_port_terminal_hidden.png')
    await pg.evaluate("() => { usbFound = true; }"); await shot(pg, 'D6_after_usb_found_port_terminal_shown.png')
    check('D6 no page errors (folders)', not errs, errs[:2]); await ctx.close()

    # --- Endless
    ctx, pg, errs = await new_page(b, 'endless', PORT)
    e0 = await pg.evaluate(GEN_TERMS, [False, 8]); e1 = await pg.evaluate(GEN_TERMS, [True, 8])
    print('  endless terminals requested over 8 seeds of ~40000 units   no USB:', e0[0]['asked'], '  USB found:', e1[0]['asked'])
    check('D6 Endless follows the same rule: over 8 runs of 40000 units no terminal is placed without a USB, terminals are placed once one is found', e0[0]['reach'] >= 40000 and e0[0]['asked'] == 0 and e1[0]['asked'] > 0, [e0, e1])
    e2 = await pg.evaluate("() => { usbFound = true; respawn(); return [usbFound, gameMode]; }")
    check('D6 Endless: a new run resets the flag too', e2 == [False, 'endless'], e2)
    e3 = await pg.evaluate(PICK_USB, 'usb'); check('D6 Endless: picking up a USB sets the flag', e3[0] is True, e3)
    check('D6 no page errors (endless)', not errs, errs[:2]); await ctx.close()

# ============================================================ D7
async def test_d7(b, P0):
    ctx, pg, errs = await new_page(b, 'folders', PORT)
    hp = await pg.evaluate("() => BOSSES.map(b => [b.name, b.hp, b.enrage])")
    check('D7 boss HP doubled: ADWARE 20, TROJAN 28, MACRO 36, ROOTKIT 44, MEGAVIRUS 60 (names unchanged)', [h[1] for h in hp] == BOSS_HP_NEW and [h[0] for h in hp] == BOSS_NAMES, hp)
    check('D7 only MEGAVIRUS.SYS enrages', [h[2] for h in hp] == [False, False, False, False, True], hp)
    dm = await pg.evaluate("() => [BOSS_STOMP_DMG, BOSS_PUNCH_DMG, BOSS_SHOT_DMG, BOSS_FIREWALL_DMG]")
    check('D7 damage per hit unchanged: stomp 2, punch 1, shot 2, FIREWALL 3', dm == [2, 1, 2, 3], dm)
    for i in range(5):
        o = await pg.evaluate("""(i) => { %s freshFolderStart(i, null); const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; player.velX = 0; player.velY = 0; player.onGround = true;
            for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 999; }
            const out = { hp: boss.hp, max: boss.maxHp, shotsToKill: 0, enragedAt: null, stomp: 0, punch: 0, fw: 0 };
            boss.inv = 0; damageBoss(BOSS_STOMP_DMG, 'stomp', boss.x, boss.y); out.stomp = out.max - boss.hp; boss.inv = 0; const a = boss.hp; damageBoss(BOSS_PUNCH_DMG, 'punch', boss.x, boss.y); out.punch = a - boss.hp;
            boss.inv = 0; const c = boss.hp; damageBoss(BOSS_FIREWALL_DMG, 'firewall', boss.x, boss.y); out.fw = c - boss.hp; boss.hp = boss.maxHp; boss.inv = 0; boss.enraged = false;
            let n = 0; while (boss.hp > 0 && n < 100) { boss.inv = 0; damageBoss(BOSS_SHOT_DMG, 'shot', boss.x, boss.y); n++; if (boss.enraged && out.enragedAt === null) out.enragedAt = boss.hp; if (boss.state === 'dying') break; }
            out.shotsToKill = n; out.state = boss.state; return out; }""" % CLEAN, i)
        exp_hp = BOSS_HP_NEW[i]
        enr = (30 if i == 4 else None)
        check('D7 %s: spawns with %d / %d HP; stomp -2, punch -1, FIREWALL -3; dies after %d lightning shots (was %d); enrage %s' % (BOSS_NAMES[i], exp_hp, exp_hp, exp_hp // 2, BOSS_HP_OLD[i] // 2, 'at 30 HP' if i == 4 else 'never'),
              o['hp'] == exp_hp and o['max'] == exp_hp and o['stomp'] == 2 and o['punch'] == 1 and o['fw'] == 3 and o['shotsToKill'] == exp_hp // 2 and o['state'] == 'dying' and o['enragedAt'] == enr, o)
    # enrage exactly at half (30): 29 hits left it calm, the 15th shot enrages
    en = await pg.evaluate("""() => { %s freshFolderStart(4, null); const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 999; }
        const log = []; for (let n = 0; n < 15; n++) { boss.inv = 0; damageBoss(2, 'shot', boss.x, boss.y); log.push([boss.hp, boss.enraged]); } return log; }""" % CLEAN)
    check('D7 MEGAVIRUS.SYS enrages at half HP: calm at 32, ENRAGED at 30 / 60', en[13] == [32, False] and en[14] == [30, True], [en[12], en[13], en[14]])
    # HP bar readability at 60 HP
    bar = await pg.evaluate("""() => { %s freshFolderStart(4, null); const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 999; }
        boss.hp = 41; boss.flash = 0; const rects = [], texts = []; const f = ctx.fillRect, t = ctx.fillText; ctx.fillRect = function (x, y, w, h) { rects.push([x, y, w, h, this.fillStyle]); return f.apply(this, arguments); };
        ctx.fillText = function (s, x, y) { texts.push(String(s)); return t.apply(this, arguments); };
        try { draw(); } finally { ctx.fillRect = f; ctx.fillText = t; }
        const ticks = rects.filter(r => r[3] === 10 && r[1] === 52 && r[4] === '#0d1117' && r[2] <= 2); const notch = rects.filter(r => r[3] === 4 && r[1] === 48 && r[4] === '#c9d3e6');
        const xs = ticks.map(r => r[0] + r[2] / 2).sort((a, b) => a - b); const gaps = xs.slice(1).map((x, i) => x - xs[i]);
        return { n: ticks.length, minGap: Math.min(...gaps), notches: notch.length, hpText: texts.filter(s => /\\/ /.test(s)) }; }""" % CLEAN)
    check('D7 HP bar at 60 HP: one tick per HP (59), at least 6.9 px apart, 5 notches every 10 HP, numeric readout "41 / 60" stays', bar['n'] == 59 and bar['minGap'] > 6.9 and bar['notches'] == 5 and '41 / 60' in bar['hpText'], bar)
    await pg.evaluate("() => { folderCard = 0; corruption = 0; corruptDrain = 0; scorePopups.length = 0; fxParticles.length = 0; boss.hp = 60; boss.flash = 0; }"); await shot(pg, 'D7_megavirus_60hp_bar.png'); zoom('D7_megavirus_60hp_bar.png', 'D7_megavirus_60hp_bar_zoom.png', (0.27, 0.05, 0.73, 0.14))
    await pg.evaluate("() => { scorePopups.length = 0; boss.hp = 30; boss.enraged = true; boss.flash = 0; }"); await shot(pg, 'D7_megavirus_enraged_at_30hp.png'); zoom('D7_megavirus_enraged_at_30hp.png', 'D7_megavirus_enraged_at_30hp_zoom.png', (0.27, 0.05, 0.73, 0.14))
    await pg.evaluate(CLEAN + "freshFolderStart(0, null); const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 999; } boss.hp = 20; boss.flash = 0; folderCard = 0; corruption = 0; corruptDrain = 0;")
    await shot(pg, 'D7_adware_20hp_bar.png')
    check('D7 no page errors', not errs, errs[:2]); await ctx.close()

async def main():
    P0 = str(int(PORT) + 1)
    s1 = serve(BUILD, PORT); s0 = serve(OLD, P0); time.sleep(1.2)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
            for fn in (test_d2, test_d3, test_d6, test_d7):
                try: await fn(b, P0)
                except Exception as e: check(fn.__name__ + ' ran without an exception', False, repr(e)[:700])
            await b.close()
    finally:
        s1.terminate(); s0.terminate()
    n = sum(1 for r in RES if r[1]); print('RESULT %s %d / %d' % ('OK' if n == len(RES) else 'FAILURES', n, len(RES)))
    sys.exit(0 if n == len(RES) else 1)
asyncio.run(main())
