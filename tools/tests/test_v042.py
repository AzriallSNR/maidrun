# Tests for MAIDRUN 0.4.2 (2026-12-16). Spec: /workspace/sonic/design/v042/SPEC-code-042.md (+ Sonic Producer update 05:35: Hera ninja
# stocking run, Mara-Jade stocking cleaning strip)
#   A1  TROJAN.EXE without the bow: TROJAN row of the boss sheet = T4 no-bow sheet, other four rows = v0.4.1, no behaviour change
#   A2  folder-node clusters: 1-2 corrupted files + 4 normal files per cluster, folder hub bottom 90 above the ground (decoration, not solid),
#       corrupted files on the floor (CFILE_LIFT 0), 3-5 per folder, placement rules kept, node lines behind folder + files, endless uses folder.png
#   A3  Mara-Jade cleaning wipe: only Mara-Jade, held beside the file for the 84-frame repair, 16 cells stretched, aligned on the file and the
#       ground, no run sprite / file sprite during it, hits count; other maids unchanged
#   A4  Hera's run8 = the stocking ninja run (T1_hera_ninja/stockings), not the old ninja sheet; every other maid sheet = v0.4.1; Taka unchanged
#   MENU  Escape / P pause menu: Resume, Restart, Return to title (SPEC-code-042-escape-menu.md)
#   B1 SHOT_COST 10 (NEED 10 BITS)  B2 no broken-heart landing notice / sound  B3 one-way raised platforms, nothing deleted behind the camera
#   RED butler Red appended as the 13th character, 7x2 select grid (SPEC-code-042-red.md)
#   kept: CFILE_MIN/MAX 3/5, CFILE_LIFT 0, PORT_PRICE 30, PING, boss HP, stockings, bits carry between folders
# usage: test_v042.py [port]      MAIDRUN_BUILD (default: this checkout's game/), MAIDRUN_V042_SHOTS (screenshots, default work/v042-shots)
import asyncio, io, json, os, subprocess, sys
from playwright.async_api import async_playwright
import intro_seen_shim  # the first-launch intro is skipped
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PORT = sys.argv[1] if len(sys.argv) > 1 else '8962'
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.join(ROOT, 'game'))
SHOTS = os.environ.get('MAIDRUN_V042_SHOTS', os.path.join(ROOT, 'work', 'v042-shots'))
BASE = '7ecf14b'   # released v0.4.1
T = '/workspace/sonic/design/art/trials-20261215/'
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)

def git_png(path):
    from PIL import Image
    return Image.open(io.BytesIO(subprocess.check_output(['git', '-C', ROOT, 'show', '%s:%s' % (BASE, path)]))).convert('RGBA')

def static():
    from PIL import Image
    px = lambda im: im.convert('RGBA').tobytes()
    sp = os.path.join(BUILD, 'assets', 'Spritesheets')
    # A1
    cur = Image.open(os.path.join(sp, 'spritesheet_bosses.png')).convert('RGBA'); old = git_png('game/assets/Spritesheets/spritesheet_bosses.png')
    nob = Image.open(T + 'T4_trojan_nobow/spritesheet_boss_trojan_nobow.png').convert('RGBA')
    check('A1 boss sheet still 1152x960', cur.size == (1152, 960) == old.size, cur.size)
    check('A1 the TROJAN row (y 192-383) is the no-bow sheet, pixel for pixel', px(cur.crop((0, 192, 1152, 384))) == px(nob))
    same = [r for r in (0, 2, 3, 4) if px(cur.crop((0, r * 192, 1152, r * 192 + 192))) == px(old.crop((0, r * 192, 1152, r * 192 + 192)))]
    check('A1 the ADWARE, MACRO, ROOTKIT and MEGA rows are pixel-identical to v0.4.1', same == [0, 2, 3, 4], same)
    check('A1 the TROJAN row did change (the bow is gone)', px(cur.crop((0, 192, 1152, 384))) != px(old.crop((0, 192, 1152, 384))))
    # A4 + stockings
    maids = ['mara', 'kira', 'lyra', 'sera', 'iris', 'hera', 'aria', 'vess', 'suki', 'lexi', 'taka', 'kurumi']
    hera = Image.open(os.path.join(sp, 'spritesheet_maid_hera_run8.png'))
    check('A4 Hera run8 is the stocking ninja run (T1_hera_ninja/stockings/hera_ninja_stockings_run8.png)', px(hera) == px(Image.open(T + 'T1_hera_ninja/stockings/hera_ninja_stockings_run8.png')))
    check('A4 Hera run8 is NOT the old no-stockings ninja sheet', px(hera) != px(Image.open(T + 'T1_hera_ninja/hera_ninja_run8.png')))
    diff_run = [m for m in maids if m != 'hera' and px(Image.open(os.path.join(sp, 'spritesheet_maid_%s_run8.png' % m))) != px(git_png('game/assets/Spritesheets/spritesheet_maid_%s_run8.png' % m))]
    check('stocking run sheets of the other 11 maids are unchanged from v0.4.1 (Taka, Suki, Lexi included)', not diff_run, diff_run)
    t5 = [m for m in ('mara', 'kira', 'sera', 'iris', 'aria', 'vess', 'lyra', 'taka', 'kurumi') if px(Image.open(os.path.join(sp, 'spritesheet_maid_%s_run8.png' % m))) != px(Image.open(T + 'T5_stockings/run/spritesheet_maid_%s_run8.png' % m))]
    check('the 9 other stocking maids still use the T5 stocking runs', not t5, t5)
    diff_main = [m for m in maids if px(Image.open(os.path.join(sp, 'spritesheet_maid_%s.png' % m))) != px(git_png('game/assets/Spritesheets/spritesheet_maid_%s.png' % m))]
    check('every main maid sheet (stand, jump, attack, hurt, front, cast) is unchanged from v0.4.1', not diff_main, diff_main)
    rv = T + 'T5_stockings/revert-current/'
    miss = [m for m in ('mara', 'kira', 'sera', 'iris', 'aria', 'vess', 'lyra', 'hera', 'taka', 'kurumi') for suf in ('', '_run8') if not os.path.isfile(rv + 'spritesheet_maid_%s%s.png' % (m, suf))]
    check('undo copies of the pre-stocking sheets are still in T5_stockings/revert-current/', not miss, miss)
    # A3 strip, A2 icons
    wipe = Image.open(os.path.join(sp, 'spritesheet_maid_mara_wipe.png'))
    check('A3 the wipe sheet is the stocking cleaning strip (T3_marajade_clean_file_stockings), 3072x256', wipe.size == (3072, 256) and px(wipe) == px(Image.open(T + 'T3_marajade_clean_file_stockings/marajade_clean_file.png')))
    check('A3 the wipe sheet is NOT the old-tights strip', px(wipe) != px(Image.open(T + 'T3_marajade_clean_file/marajade_clean_file.png')))
    nodes = Image.open(os.path.join(sp, 'spritesheet_file_nodes.png')).convert('RGBA')
    names = ['folder', 'folder_desktop', 'folder_downloads', 'folder_documents', 'folder_programfiles', 'folder_system32', 'file_normal']
    bad = [n for i, n in enumerate(names) if px(nodes.crop((i * 128, 0, i * 128 + 128, 128))) != px(Image.open(T + 'T2_file_nodes/icons/%s.png' % n))]
    check('A2 file-node sheet cells are the T2 icons (folder, 5 folder tints, normal file)', nodes.size == (896, 128) and not bad, bad)
    src = open(os.path.join(BUILD, 'index.html'), encoding='utf-8').read()
    check('source: SHOT_COST = 10 and CFILE_LIFT = 0', 'const SHOT_COST = 10;' in src and 'const CFILE_LIFT = 0;' in src)

CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
STAGE = "() => { " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; homingRings.length=0; fxParticles.length=0; fxBursts.length=0; cfiles.length=0; cfileRewards.length=0; fclusters.length=0; platforms.length=0; endWipe(); pingRings.length=0; scorePopups.length=0; castState.timer=0; castState.fired=false; attackState.active=false; attackState.timer=0; attackState.cooldown=0; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=600; player.y=world.groundY-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1; player.invulnTimer=0; player.hurtTimer=0; camera.x=300; ringCount=100; shieldActive=0; magnetTimer=0; speedBoostTimer=0; pingTimer=0; pingJumpUsed=false; usbCount=0; usbFound=false; portChoice=null; }"
SPY = """() => { window.__spy = []; window.__spyOn = false; if (!window.__origDS) { window.__origDS = drawSprite;
  drawSprite = function (c, k, r, dx, dy, dw, dh, f) { if (window.__spyOn) window.__spy.push({ k, r: r ? r.slice() : null, dx, dy, dw, dh, f: !!f }); return window.__origDS.apply(this, arguments); };
  const st = CanvasRenderingContext2D.prototype.stroke; CanvasRenderingContext2D.prototype.stroke = function () { if (window.__spyOn) window.__spy.push({ k: 'stroke', col: String(this.strokeStyle), dash: this.getLineDash().length }); return st.apply(this, arguments); }; } }"""
SPYDRAW = "(() => { window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; return window.__spy; })()"

def serve(build, port):
    return subprocess.Popen(['python3', '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def new_page(b, mode='folders', maid='mara', w=1280, h=720):
    ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode'," + json.dumps(mode) + ");")
    await pg.goto('http://127.0.0.1:%s/' % PORT); await pg.wait_for_timeout(300)
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
    await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    await pg.evaluate(SPY)
    return ctx, pg, errs

async def shot(pg, name, prep, crop=None, scale=2):
    os.makedirs(SHOTS, exist_ok=True)
    await pg.evaluate(prep); p = os.path.join(SHOTS, name); await pg.screenshot(path=p)
    if crop:
        from PIL import Image
        im = Image.open(p).convert('RGB'); w, h = im.size
        c = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
        c.resize((c.width * scale, c.height * scale), Image.NEAREST).save(p.replace('.png', '_zoom.png'))

# ------------------------------------------------------------------ A2 generation over many seeds
GEN = """(args) => { const [n] = args; const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const real = Math.random, out = [];
  for (let i = 0; i < 5; i++) for (let s = 1; s <= n; s++) { Math.random = mul(s * 7919 + i * 13); folderIdx = i; resetWorld(0); usbFound = (s % 2 === 0); bitEra = 0; trackFeaturesOn = true; lastGenX = 0; generateWorld();
    const hz = []; for (const c of corrupts) hz.push([c.x, c.x + c.w]); const segs = groundSegments.slice().sort((a, b) => a.x - b.x);
    for (let k = 0; k < segs.length; k++) { const g = segs[k]; if (g.rot || g.bridge) hz.push([g.x, g.x + g.width]); const nx = segs[k + 1]; if (nx && nx.x > g.x + g.width + 0.5 && !g.bridge && !nx.bridge) hz.push([g.x + g.width, nx.x]); }
    for (const e of patrollers.concat(brutes, flyers)) hz.push([Math.min(e.x, e.minX), Math.max(e.x + e.width, e.maxX + e.width)]);
    const dmin = (x) => { let d = 1e9; for (const [a, b] of hz) { const q = x < a ? a - x : x > b ? x - b : 0; d = Math.min(d, q); } return d; };
    const solid = (x, hw) => segs.some(g => !g.rot && !g.bridge && !g.arena && x - hw >= g.x && x + hw <= g.x + g.width);
    out.push({ i, n: cfiles.length, lone: cfiles.filter(f => !f.cl || !fclusters.includes(f.cl)).length, bottom: world.groundY - cfileBottom(), lift: CFILE_LIFT,
      cl: fclusters.map(c => ({ icon: c.icon, bad: c.files.filter(q => q.f).length, norm: c.files.filter(q => !q.f).length, badUp: c.files.filter(q => q.f).map(q => q.up), badAt: c.files.filter(q => q.f).every(q => q.f.x === c.x + q.dx),
        badX: c.files.filter(q => q.f).map(q => q.f.x), sig: c.files.map(q => q.dx + ':' + q.up + ':' + (q.f ? 1 : 0)).join(','), badD: c.files.filter(q => q.f).map(q => Math.round(dmin(q.f.x))), badSolid: c.files.filter(q => q.f).every(q => solid(q.f.x, 20)),
        floorNormOk: c.files.filter(q => !q.f && !q.up).every(q => solid(c.x + q.dx, 18) && dmin(c.x + q.dx) >= 30), term: c.files.filter(q => q.f).some(q => terminals.some(t => q.f.x > t.x - 80 && q.f.x < t.x + t.w + 80)), x: c.x })),
      start: LV().pickupStart, len: curFolder().len }); }
  Math.random = real; return out; }"""

async def a2(b, allerrs):
    ctx, pg, errs = await new_page(b)
    k = await pg.evaluate("() => [SHOT_COST, CFILE_LIFT, CFILE_MIN, CFILE_MAX, CFILE_REPAIR_FRAMES, CFILE_SCORE, BOSSES.map(x => x.hp), NODE_FOLDER_BOTTOM]")
    check('SHOT_COST 10 (B1); kept: CFILE_LIFT 0, 3-5 files per folder, repair 84 frames, +100, boss HP 20/28/36/44/60; hub bottom 90', k == [10, 0, 3, 5, 84, 100, [20, 28, 36, 44, 60], 90], k)
    g = await pg.evaluate(GEN, [30])
    cls = [c for r in g for c in r['cl']]
    check('A2 every generated folder keeps 3-5 corrupted files (150 folders)', all(3 <= r['n'] <= 5 for r in g), sorted(set(r['n'] for r in g)))
    check('A2 no corrupted file is alone: every one belongs to a cluster', all(r['lone'] == 0 for r in g), [r['lone'] for r in g if r['lone']][:5])
    check('A2 each cluster has 1 or 2 corrupted files', cls and all(c['bad'] in (1, 2) for c in cls), {n: sum(1 for c in cls if c['bad'] == n) for n in (0, 1, 2, 3)})
    check('A2 each cluster has 4 normal files (about 4, as in the mockup)', all(c['norm'] == 4 for c in cls), sorted(set(c['norm'] for c in cls)))
    check('A2 both 1- and 2-corrupted clusters occur', any(c['bad'] == 1 for c in cls) and any(c['bad'] == 2 for c in cls))
    check('A2 every corrupted file stays on the floor (height 0, cfileBottom == ground, CFILE_LIFT 0)', all(u == 0 for c in cls for u in c['badUp']) and all(r['bottom'] == 0 and r['lift'] == 0 for r in g) and all(c['badAt'] for c in cls))
    check('A2 placement kept: corrupted files on solid floor, >= 160 from any hazard / gap / virus range, clear of terminals', all(c['badSolid'] and min(c['badD']) >= 160 and not c['term'] for c in cls), [c for c in cls if not (c['badSolid'] and min(c['badD']) >= 160 and not c['term'])][:3])
    check('A2 placement kept: corrupted files after pickupStart and before the run-up to the arena', all(r['start'] <= x <= r['len'] - 400 - 160 for r in g for c in r['cl'] for x in c['badX']))
    check('A2 floor normal files are on solid floor, not over a hazard or gap', all(c['floorNormOk'] for c in cls))
    check('A2 each folder uses its own folder tint icon (desktop..system32)', all(c['icon'] == r['i'] + 1 for r in g for c in r['cl']))
    sigs = set(c['sig'] for c in cls)
    check('A2 layouts vary from cluster to cluster', len(sigs) >= len(cls) * 0.9, [len(sigs), len(cls)])
    # drawing: hub height, order (lines behind folder and files), dashed pink for corrupted, solid light blue for normal
    dr = await pg.evaluate("""() => { (%s)(); fclusters.length = 0; const c = makeCluster(player.x + 420, 2, [], 0, 1e9); camera.x = c.x - 640; const s = %s; return { s, gy: world.groundY, cx: c.x }; }""" % (STAGE, SPYDRAW))
    s, gy = dr['s'], dr['gy']
    hub = [q for q in s if q['k'] == 'fileNodes' and q['r'][0] < 6 * 128]
    files = [q for q in s if (q['k'] == 'fileNodes' and q['r'][0] == 6 * 128) or q['k'] == 'cfile']
    lines = [i for i, q in enumerate(s) if q['k'] == 'stroke' and q['col'] in ('#aacdff', '#ff2e78')]
    hubi = [i for i, q in enumerate(s) if q in hub]; filei = [i for i, q in enumerate(s) if q in files]
    check('A2 the folder hub is drawn 60x60 with its solid bottom 90 above the ground', len(hub) == 1 and abs(hub[0]['dy'] + 54 - (gy - 90)) < 0.01 and hub[0]['dw'] == 60, hub)
    check('A2 node lines are drawn before (behind) the folder and all files', lines and hubi and max(lines) < min(hubi + filei), [len(lines), hubi[:1], filei[:2]])
    cols = [q for q in s if q['k'] == 'stroke' and q['col'] in ('#aacdff', '#ff2e78')]
    check('A2 corrupted files use the dashed hot-pink line, normal files the thin solid light-blue line', sum(1 for q in cols if q['col'] == '#ff2e78' and q['dash']) == 2 and sum(1 for q in cols if q['col'] == '#aacdff' and not q['dash']) == 4, [(q['col'], q['dash']) for q in cols])
    check('A2 6 files drawn in a 2-corrupted cluster (2 corrupted on the floor + 4 normal)', len(files) == 6 and all(abs(q['dy'] + q['dh'] - gy) < 0.01 for q in files if q['k'] == 'cfile'), [(q['k'], q['dy']) for q in files])
    await shot(pg, 'A2_folder_node_cluster.png', "() => { player.x = fclusters[0].x - 330; camera.x = fclusters[0].x - 560; draw(); }", (0.25, 0.3, 0.85, 0.95), 2)
    # hub not solid, normal files do nothing
    ns = await pg.evaluate("""() => { (%s)(); fclusters.length = 0; const c = makeCluster(player.x + 300, 1, [], 0, 1e9); const gy = world.groundY;
        player.x = c.x - player.width / 2; player.y = gy - 90 - 60 - player.height; player.velY = 0; player.onGround = false; for (let k = 0; k < 40; k++) update();
        const fell = [player.onGround, Math.round(player.y + player.height - gy)];
        const n = c.files.find(q => !q.f && !q.up) || c.files.find(q => !q.f); const sc = score; player.x = c.x + n.dx - player.width / 2; player.y = gy - player.height - n.up; player.velY = 0;
        update(); return { fell, score: score - sc, sts: cfiles.map(f => f.st), rew: cfileRewards.length }; }""" % STAGE)
    check('A2 the folder hub is not solid: dropped onto it she falls through to the ground', ns['fell'] == [True, 0], ns)
    check('A2 touching a normal file does nothing (no score, no repair)', ns['score'] == 0 and ns['rew'] == 0 and all(x == 'corrupt' for x in ns['sts']), ns)
    allerrs += errs; await ctx.close()
    # endless
    ctx, pg, errs = await new_page(b, 'endless')
    en = await pg.evaluate("""() => { resetWorld(0); trackFeaturesOn = true; lastGenX = 0; for (let cx = 0; cx < 90000; cx += 500) { camera.x = cx; generateWorld(); }
        return { n: cfiles.length, cl: fclusters.map(c => [c.icon, c.files.filter(q => q.f).length, c.files.filter(q => !q.f).length]), lone: cfiles.filter(f => !f.cl).length }; }""")
    check('A2 Endless gets the same clusters with the plain folder.png icon (1-2 corrupted + 4 normal each)', en['cl'] and all(c[0] == 0 and c[1] in (1, 2) and c[2] == 4 for c in en['cl']) and en['lone'] == 0 and 5 <= en['n'] <= 18, en)
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ A3
WIPERUN = """() => { (%s)(); keys.right = true; for (let k = 0; k < 30; k++) { update(); camera.x = player.x - 300; } const f = { x: player.x + 260, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f);
  let started = -1, done = -1, rew = null; const xs = [], cells = [], keysDrawn = new Set(), al = []; const real = Math.random; Math.random = () => 0.9;
  for (let k = 0; k < 220; k++) { keys.right = !(done >= 0 && k <= done + 30); if (done < 0 && k %% 7 === 0) { keys.jumpPressed = true; keys.jump = true; keys.attackPressed = true; } update(); keys.jump = false; camera.x = player.x - 300;
    if (started < 0 && f.st === 'repair') started = k;
    if (started >= 0 && done < 0 && f.st === 'repair') { xs.push([+player.x.toFixed(2), +player.velX.toFixed(2), player.onGround, attackState.active]);
      window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false;
      for (const q of window.__spy) { if (q.k === 'maraWipe') { cells.push(q.r[0] / 192); al.push([+(q.dx + (72 + 39.5) * q.dw / 192 - f.x).toFixed(2), +(q.dy + q.dh - world.groundY).toFixed(2), +(q.dw / 192 * 79).toFixed(2)]); }
        if (q.k === 'cfile' || q.k.startsWith('maid_') || q.k.startsWith('run8_')) keysDrawn.add(q.k); } }
    if (done < 0 && f.st === 'clean') done = k;
    if (done >= 0 && k === done + 30) rew = cfileRewards.map(r => [r.landed, Math.round(r.x - f.x)]).concat([[+(player.x + player.width / 2 - f.x).toFixed(1), player.velX]]); }
  Math.random = real;
  const after = []; for (let k = 0; k < 20; k++) { update(); after.push(+player.velX.toFixed(2)); } keys.right = false;
  return { started, done, frames: done - started, xs, cells, al, keysDrawn: [...keysDrawn], after, wipeAfter: !!wipe, rewards: rew }; }""" % STAGE

async def a3(b, allerrs):
    ctx, pg, errs = await new_page(b, maid='mara')
    w = await pg.evaluate(WIPERUN)
    xs = w['xs']
    check('A3 Mara-Jade: the repair still takes 84 frames', w['frames'] == 84, w['frames'])
    check('A3 Mara-Jade is held beside the file for the whole repair (x fixed, speed 0, on the ground) even with Right held', xs and len(set(x[0] for x in xs)) == 1 and all(x[1] == 0 and x[2] for x in xs), xs[:3])
    check('A3 jump / punch presses during the wipe do nothing', all(not x[3] for x in xs) and all(x[2] for x in xs))
    runs = {}
    for c in w['cells']: runs[c] = runs.get(c, 0) + 1
    check('A3 the 16 strip cells are stretched evenly across the 84 frames (5-6 frames each, in order)', sorted(runs) == list(range(16)) and all(5 <= v <= 6 for v in runs.values()) and w['cells'] == sorted(w['cells']), runs)
    check('A3 the strip file is centred on the real file, same 40-unit size, and the strip ground row sits on the ground', w['al'] and all(abs(a[0]) < 0.01 and abs(a[1]) < 0.01 and abs(a[2] - 40) < 0.01 for a in w['al']), w['al'][:2])
    check('A3 during the wipe neither her run / normal sprite nor the separate corrupted-file sprite is drawn', not w['keysDrawn'], w['keysDrawn'])
    check('A3 control comes back after the repair: holding Right she runs again', not w['wipeAfter'] and max(w['after']) > 2, w['after'][-5:])
    check('A3 C3 after the repair: one drop, lands beside the file and is still there 0.5 s later while she stands (not pulled in)', w['rewards'] and len(w['rewards']) == 2 and w['rewards'][0] == [True, 14], w['rewards'])
    hit = await pg.evaluate("""() => { const out = {}; (%s)(); const f = { x: player.x + 40, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f); update(); const on = !!wipe;
        shieldActive = 1; const inv0 = player.invulnTimer; die('trap'); out.shield = [on, inv0, shieldActive]; player.invulnTimer = 0; die('trap'); out.dead = deathState.active; update(); out.wipeAfterDeath = !!wipe; return out; }""" % STAGE)
    pk = await pg.evaluate("""() => { (%s)(); const f = { x: player.x + 40, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f); update(); const real = Math.random; Math.random = () => 0.9;
        for (let k = 0; k < 120 && f.st !== 'clean'; k++) update(); for (let k = 0; k < 40; k++) update(); Math.random = real; const lying = cfileRewards.length;
        keys.right = true; for (let k = 0; k < 30 && cfileRewards.length; k++) update(); keys.right = false; return [lying, cfileRewards.length, usbCount, usbFound]; }""" % STAGE)
    check('A3 C3 the lying drop is collected when she touches it (steps onto it after the wipe)', pk == [1, 0, 1, True], pk)
    check('A3 a hit during the wipe still counts (not invulnerable: FIREWALL breaks, then the next hit kills)', hit['shield'] == [True, 0, 0] and hit['dead'] is True and hit['wipeAfterDeath'] is False, hit)
    sh = await pg.evaluate("""() => { (%s)(); const f = { x: player.x + 40, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f); update(); const r0 = ringCount; fireHomingRing(); return [!!wipe, ringCount - r0, castState.timer]; }""" % STAGE)
    check('A3 no bolt can be fired while kneeling (no bits spent)', sh == [True, 0, 0], sh)
    await pg.evaluate("""() => { (%s)(); fclusters.length = 0; const c = makeCluster(player.x + 420, 1, [], 0, 1e9); const f = c.files.find(q => q.f).f;
        player.x = f.x - 150; keys.right = true; for (let k = 0; k < 60 && f.st === 'corrupt'; k++) update(); keys.right = false; for (let k = 0; k < 36; k++) update(); camera.x = f.x - 520; }""" % STAGE)
    await shot(pg, 'A3_mara_wiping_file.png', "() => { firewallBurst = null; draw(); }", (0.25, 0.35, 0.75, 0.95), 3)
    allerrs += errs; await ctx.close()
    others = {}
    for m in ('kira', 'hera', 'taka', 'suki', 'lexi', 'kurumi'):
        ctx, pg, errs = await new_page(b, maid=m)
        o = await pg.evaluate(WIPERUN)
        others[m] = [o['frames'], min(x[1] for x in o['xs']) if o['xs'] else None, len(o['cells']), o['wipeAfter']]
        allerrs += errs; await ctx.close()
    check('A3 the wipe is used only for Mara-Jade: other maids keep the v0.4.1 repair (84 frames, keep running, no wipe strip)', all(v[0] == 84 and v[1] is not None and v[1] > 2 and v[2] == 0 and not v[3] for v in others.values()), others)

# ------------------------------------------------------------------ A1 / A4 screenshots
async def shots_misc(b, allerrs):
    ctx, pg, errs = await new_page(b)
    r = await pg.evaluate("""() => { %s freshFolderStart(1, null); %s const gy = world.groundY; player.x = arenaX + 320; player.y = gy - player.height; player.invulnTimer = 99999;
        for (let k = 0; k < 400 && !(boss && boss.state === 'idle'); k++) { update(); player.invulnTimer = 99999; }
        for (let k = 0; k < 90; k++) { update(); player.invulnTimer = 99999; } patrollers.length = 0; brutes.length = 0; flyers.length = 0; player.x = arenaX + 160; player.y = gy - player.height; camera.x = arenaX; boss.t = 9999; boss.state = 'idle'; boss.flash = 0; corruption = 0; corruptDrain = 0; bossShots.length = 0; bossBlasts.length = 0; bossWaves.length = 0;
        window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; player.invulnTimer = 0;
        return [curFolder().name, bossDef().name, window.__spy.filter(q => q.k === 'bosses').map(q => q.r[1])]; }""" % (CLEAN, CLEAN))
    check('A1 TROJAN.EXE in Downloads draws from the TROJAN row (y 192)', r[0] == 'Downloads' and r[1] == 'TROJAN.EXE' and r[2] and all(y == 192 for y in r[2]), r)
    await shot(pg, 'A1_trojan_downloads.png', "() => draw()", (0.3, 0.3, 1.0, 0.95), 2)
    allerrs += errs; await ctx.close()
    ctx, pg, errs = await new_page(b, maid='hera')
    hr = await pg.evaluate("""() => { (%s)(); keys.right = true; const ks = new Set(); for (let k = 0; k < 40; k++) { update(); camera.x = player.x - 400; window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; for (const q of window.__spy) if (q.k.endsWith('hera')) ks.add(q.k); } return [...ks]; }""" % STAGE)
    check('A4 Hera runs on the run8 sheet (the stocking ninja run)', 'run8_hera' in hr, hr)
    os.makedirs(SHOTS, exist_ok=True)
    for i, k in enumerate((3, 5, 8)):
        await pg.evaluate("() => { keys.right = true; for (let j = 0; j < %d; j++) update(); camera.x = player.x - 400; draw(); }" % k)
        await shot(pg, 'A4_hera_ninja_run_%d.png' % (i + 1), "() => draw()", (0.18, 0.5, 0.52, 0.95), 3)
    await pg.evaluate("() => { keys.right = false; }")
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ v0.4.2 pause menu (SPEC-code-042-escape-menu.md)
MST = "() => ({ open: pauseMenuOpen, sel: pauseSel, shown: document.getElementById('pauseMenu').style.display, paused: gamePaused, state: gameState, x: +player.x.toFixed(2), clock: worldClockMs, score, maid: curMaid().id, mode: gameMode, folder: folderIdx, fo: folderOverlayOpen, chooser: !!portChoice })"
LBSPY = "() => { window.__lbSubmits = 0; if (!window.__lbWrapped) { const o = Leaderboard.submit.bind(Leaderboard); Leaderboard.submit = function () { window.__lbSubmits++; return o.apply(null, arguments); }; window.__lbWrapped = true; } window.__ls0 = JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)])); }"
def kev(key, repeat=False):
    return "() => window.dispatchEvent(new KeyboardEvent('keydown', { key: %s, repeat: %s, bubbles: true, cancelable: true }))" % (json.dumps(key), 'true' if repeat else 'false')

async def menu(b, allerrs):
    ctx, pg, errs = await new_page(b, maid='kira')
    await pg.evaluate("() => { %s freshFolderStart(0, null); %s player.invulnTimer = 99999; keys.right = true; for (let k = 0; k < 40; k++) update(); keys.right = false; }" % (CLEAN, CLEAN))
    await pg.keyboard.down('ArrowRight'); s0 = await pg.evaluate(MST)
    await pg.keyboard.press('Escape'); s1 = await pg.evaluate(MST)
    fr = await pg.evaluate("() => { const x = player.x, c = worldClockMs; for (let k = 0; k < 60; k++) update(); return [player.x - x, worldClockMs - c, keys.right]; }")
    await pg.keyboard.up('ArrowRight')
    check('MENU Escape during play opens the pause menu (Resume highlighted)', s1['open'] and s1['shown'] == 'block' and s1['paused'] and s1['sel'] == 0, s1)
    check('MENU the game stops moving while it is open (60 updates: no movement, world clock frozen, held Right released)', fr == [0, 0, False], fr)
    await shot(pg, 'MENU_escape_menu.png', "() => draw()")
    seq = []
    for k in ('ArrowDown', 's', 'S', 'w', 'ArrowUp', 'ArrowUp'):
        await pg.keyboard.press(k); seq.append((await pg.evaluate(MST))['sel'])
    check('MENU Up/Down and W/S move the highlight (wrapping)', seq == [1, 2, 0, 2, 1, 0], seq)
    await pg.keyboard.press('Enter'); s2 = await pg.evaluate(MST)
    mv = await pg.evaluate("() => { keys.right = true; const x = player.x; for (let k = 0; k < 10; k++) update(); keys.right = false; return player.x - x; }")
    check('MENU Resume (Enter) closes it and the same run continues from the same position', not s2['open'] and s2['shown'] == 'none' and not s2['paused'] and s2['x'] == s1['x'] and s2['score'] == s1['score'] and s2['state'] == 'playing' and mv > 0, [s1['x'], s2, mv])
    res = {}
    for opener, closer in (('Escape', 'Escape'), ('p', 'p'), ('P', 'Escape'), ('Escape', 'P'), ('Escape', ' '), ('Escape', 'z')):
        await pg.keyboard.press(opener); a = await pg.evaluate(MST); await pg.keyboard.press(closer); c = await pg.evaluate(MST)
        res[opener + '/' + closer] = [a['open'], a['shown'], c['open'], c['paused']]
    check('MENU P also opens the same menu; Escape or P resumes; Space / Z confirm Resume', all(v == [True, 'block', False, False] for v in res.values()), res)
    # held confirm key: its auto-repeat must not jump afterwards
    await pg.keyboard.press('Escape'); await pg.keyboard.down('Space')
    for _ in range(3): await pg.evaluate(kev(' ', True))
    hj = await pg.evaluate("() => [pauseMenuOpen, keys.jump, keys.jumpPressed]"); await pg.keyboard.up('Space')
    check('MENU holding the confirming Space does not make her jump after Resume', hj == [False, False, False], hj)
    # Restart (keyboard), same maid, from the beginning
    await pg.evaluate("() => { score = 777; player.x += 2000; }")
    await pg.keyboard.press('Escape'); await pg.keyboard.press('ArrowDown'); await pg.keyboard.press('Enter'); r = await pg.evaluate(MST)
    sx = await pg.evaluate("SPAWN_X")
    check('MENU Restart starts the run again from the beginning with the same maid (like R)', not r['open'] and r['shown'] == 'none' and r['state'] == 'playing' and r['x'] == sx and r['score'] == 0 and r['maid'] == 'kira' and r['folder'] == 0 and not r['paused'], r)
    # Return to title (mouse click), no leaderboard entry
    await pg.evaluate(LBSPY)
    await pg.evaluate("() => { fadeState.active = false; fadeState.alpha = 0; score = 4321; ringCount = 50; for (let k = 0; k < 5; k++) update(); }")
    await pg.keyboard.press('Escape')
    box = await pg.evaluate("() => { const r = document.querySelector('#pauseMenu .pmItem[data-i=\"2\"]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }")
    await pg.mouse.move(box[0], box[1]); hov = (await pg.evaluate(MST))['sel']
    await pg.mouse.click(box[0], box[1]); t = await pg.evaluate(MST)
    for _ in range(3): await pg.evaluate("() => { update(); draw(); }")
    lb = await pg.evaluate("() => [window.__lbSubmits, JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)])) === window.__ls0, document.getElementById('scoreOverlay').style.display]")
    check('MENU the menu can be clicked: hover highlights, click on Return to title works', hov == 2 and t['state'] == 'title' and not t['open'] and t['shown'] == 'none', [hov, t])
    check('MENU Return to title shows the title screen and adds no leaderboard entry (no submit, storage unchanged, no score screen)', t['state'] == 'title' and not t['paused'] and lb[0] == 0 and lb[1] is True and lb[2] != 'block', lb)
    await shot(pg, 'MENU_after_return_to_title.png', "() => draw()")
    # title -> play again works after leaving
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
    again = await pg.evaluate("() => [gameState, pauseMenuOpen]")
    check('MENU after Return to title a new game can be started (title -> select -> playing)', again == ['playing', False], again)
    # USB chooser: Escape cancels it, does not open the menu
    await pg.evaluate("() => { %s fadeState.active = false; const t = { x: player.x - 10, w: 40, h: 64, used: true, plug: 0, flash: 0, deny: 0, granted: null, via: 'bits' }; terminals.push(t); usbFound = true; openPortChoice(t); }" % CLEAN)
    c0 = await pg.evaluate(MST); await pg.keyboard.press('Escape'); c1 = await pg.evaluate(MST)
    check('MENU Escape on the USB port chooser (a 30-bit purchase) still cancels the chooser and does not open the menu', c0['chooser'] and not c1['chooser'] and not c1['open'] and c1['shown'] == 'none', [c0['chooser'], c1])
    await pg.evaluate("() => { const t = { x: player.x - 10, w: 40, h: 64, used: true, plug: 0, flash: 0, deny: 0, granted: null, via: 'usb' }; terminals.push(t); openPortChoice(t); }")
    u0 = await pg.evaluate(MST); await pg.keyboard.press('Escape'); u1 = await pg.evaluate(MST)
    check('MENU Escape on a plugged-USB chooser (not cancellable, as before) does not open the menu either', u0['chooser'] and u1['chooser'] and not u1['open'] and u1['shown'] == 'none', u1)
    await pg.evaluate("() => { portChoice = null; }")
    # folder-complete screen
    await pg.evaluate("() => { %s fadeState.active = false; folderIdx = 0; folderClear(); }" % CLEAN)
    f0 = await pg.evaluate(MST); await pg.keyboard.press('Escape'); f1 = await pg.evaluate(MST); await pg.keyboard.press('Escape'); f2 = await pg.evaluate(MST)
    check('MENU on the folder-complete screen Escape opens the menu over it; Resume returns to that screen', f0['fo'] and f1['open'] and f1['fo'] and not f2['open'] and f2['fo'] and f2['paused'], [f0['fo'], f1['open'], f2])
    await pg.keyboard.press('Enter'); fn = await pg.evaluate(MST)
    check('MENU (folder-complete screen still works: Enter continues to the next folder)', not fn['fo'] and fn['folder'] == 1, fn)
    await pg.evaluate("() => { %s fadeState.active = false; folderClear(); }" % CLEAN)
    await pg.keyboard.press('Escape'); await pg.keyboard.press('ArrowUp'); await pg.keyboard.press('z'); ft = await pg.evaluate(MST)
    check('MENU Return to title from the folder-complete screen closes it and shows the title', ft['state'] == 'title' and not ft['fo'] and not ft['open'] and await pg.evaluate("document.getElementById('folderOverlay').style.display") == 'none', ft)
    allerrs += errs; await ctx.close()
    # death animation / game over: no menu
    ctx, pg, errs = await new_page(b, maid='mara')
    await pg.evaluate("() => { %s fadeState.active = false; player.invulnTimer = 0; shieldActive = 0; die('trap'); }" % CLEAN)
    d0 = await pg.evaluate("() => deathState.active"); await pg.keyboard.press('Escape'); await pg.keyboard.press('p'); d1 = await pg.evaluate(MST)
    await pg.evaluate("() => { for (let k = 0; k < 400 && deathState.active; k++) update(); }")
    g0 = await pg.evaluate("() => document.getElementById('scoreOverlay').style.display"); await pg.keyboard.press('Escape'); g1 = await pg.evaluate(MST)
    check('MENU not opened during the death animation', d0 and not d1['open'] and d1['shown'] == 'none', d1)
    check('MENU not opened on the game-over screen', g0 == 'block' and not g1['open'] and g1['shown'] == 'none', [g0, g1])
    allerrs += errs; await ctx.close()
    # Endless
    ctx, pg, errs = await new_page(b, mode='endless', maid='lexi')
    await pg.evaluate("() => { %s fadeState.active = false; player.invulnTimer = 99999; keys.right = true; for (let k = 0; k < 40; k++) update(); keys.right = false; score = 99; }" % CLEAN)
    await pg.keyboard.press('Escape'); e1 = await pg.evaluate(MST)
    fz = await pg.evaluate("() => { const x = player.x; for (let k = 0; k < 30; k++) update(); return player.x - x; }")
    await pg.keyboard.press('s'); await pg.keyboard.press('Enter'); e2 = await pg.evaluate(MST)
    check('MENU works in Endless: opens, freezes, Restart gives a new Endless run with the same maid', e1['open'] and fz == 0 and e1['mode'] == 'endless' and not e2['open'] and e2['mode'] == 'endless' and e2['maid'] == 'lexi' and e2['score'] == 0 and e2['state'] == 'playing', [e1, e2])
    allerrs += errs; await ctx.close()
    src = open(os.path.join(ROOT, 'desktop', 'main.js'), encoding='utf-8').read()
    check('MENU desktop app: the wrapper does not capture Escape (only F11), so the page gets it', 'Escape' not in src and 'F11' in src)

# ------------------------------------------------------------------ v0.4.2 B1-B3 (SPEC-code-042-platforms-bits.md)
PGEN = """(args) => { const [n] = args; const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const real = Math.random, out = [];
  for (let i = 0; i < 5; i++) for (let s = 1; s <= n; s++) { Math.random = mul(s * 3571 + i * 17); folderIdx = i; resetWorld(0); usbFound = (s % 2 === 0); bitEra = 0; trackFeaturesOn = true; lastGenX = 0; generateWorld();
    const gy = world.groundY, segs = groundSegments.slice().sort((a, b) => a.x - b.x), safeEnd = segs.length > 2 ? segs[2].x + segs[2].width : 0;
    out.push({ i, plats: platforms.map(p => ({ x: p.x, w: p.w, rise: gy - p.top,
      solid: segs.some(g => !g.rot && !g.bridge && !g.arena && p.x >= g.x && p.x + p.w <= g.x + g.width),
      safe: p.x < safeEnd, arena: !!arenaX && p.x + p.w > arenaX - 1,
      bits: rings.filter(r => !r.collected && r.x >= p.x && r.x <= p.x + p.w && Math.abs(r.y - (p.top - RING_FLOAT - RING_SIZE / 2)) < 0.01).length,
      virus: patrollers.concat(brutes).filter(e => e.plat === p && e.y + e.height === p.top && e.minX >= p.x && e.maxX <= p.x + p.w).length,
      pickup: pickups.filter(q => q.plat === p).length, port: terminals.filter(t => t.plat === p && t.by === p.top).length,
      flyer: flyers.some(f => f.minX < p.x + p.w && f.maxX + f.width > p.x && false) })),
      clustersNear: fclusters.filter(c => { const xs = c.files.map(q => c.x + q.dx); const a = Math.min(...xs, c.x - 30) - 20, b = Math.max(...xs, c.x + 30) + 20; return platforms.some(p => p.x < b + 40 && p.x + p.w > a - 40); }).length,
      cfileUp: cfiles.filter(f => !f.cl).length, nCfiles: cfiles.length }); }
  Math.random = real; return out; }"""

async def platbits(b, allerrs):
    from PIL import Image
    ctx, pg, errs = await new_page(b, maid='kurumi')
    k = await pg.evaluate("() => [SHOT_COST, PORT_PRICE, CFILE_LIFT, PLAT_RISE]")
    check('B1 SHOT_COST is 10 (PORT_PRICE stays 30, CFILE_LIFT 0); B3 platform surface 80 above the ground', k == [10, 30, 0, 80], k)
    sh = await pg.evaluate("""() => { const out = {}; (%s)(); ringCount = 9; fireHomingRing(); out.nine = [ringCount, castState.timer, scorePopups.map(s => s.text).filter(t => /NEED/.test(t))];
        (%s)(); ringCount = 10; fireHomingRing(); out.ten = [ringCount, castState.timer > 0]; (%s)(); ringCount = 25; fireHomingRing(); out.tf = ringCount; return out; }""" % (STAGE, STAGE, STAGE))
    check('B1 a shot with 9 bits is refused with "NEED 10 BITS" (no bits spent, no cast)', sh['nine'] == [9, 0, ['NEED 10 BITS']], sh['nine'])
    check('B1 a shot spends 10 bits (10 -> 0, 25 -> 15)', sh['ten'] == [0, True] and sh['tf'] == 15, sh)
    await shot(pg, 'B1_shot_refused_need_10_bits.png', "() => { (%s)(); ringCount = 9; fireHomingRing(); for (let k = 0; k < 3; k++) update(); camera.x = player.x - 288; draw(); }" % STAGE, (0.0, 0.0, 0.6, 0.95), 2)
    hl = await pg.evaluate("""() => { (%s)(); let calls = 0; const o = SFX.streakLost; SFX.streakLost = () => { calls++; }; const gy = world.groundY;
        player.y = gy - player.height - 60; player.onGround = false; prevOnGround = false; player.velY = 0; streak = 7; scorePopups.length = 0;
        for (let k = 0; k < 60 && !player.onGround; k++) update(); for (let k = 0; k < 5; k++) update(); SFX.streakLost = o;
        return [player.onGround, streak, calls, scorePopups.map(s => s.text)]; }""" % STAGE)
    check('B2 landing after an airborne combo of 7: no broken heart, no "lost!" notice, no streakLost sound; the combo ends', hl[0] and hl[1] == 0 and hl[2] == 0 and not any(('lost' in t) or ('\U0001F494' in t) for t in hl[3]), hl)
    src = open(os.path.join(BUILD, 'index.html'), encoding='utf-8').read()
    check('B2 the broken-heart text is gone from the game; SFX.streakLost() is still used by corruption (skipped virus, full-corruption drain)', "' lost!'" not in src and "'\U0001F494 x'" not in src and src.count('SFX.streakLost();') == 2, src.count('SFX.streakLost();'))
    old = subprocess.check_output(['git', '-C', ROOT, 'show', BASE + ':game/index.html']).decode('utf-8')
    pick = lambda t: [l.strip() for l in t.splitlines() if l.strip().startswith('const PING_') or 'PING_JUMP_MULT' in l]
    check('B3/keep: PING is unchanged (every PING constant and use of PING_JUMP_MULT identical to v0.4.1)', pick(src) == pick(old) and pick(src), len(pick(src)))
    # generation
    g = await pg.evaluate(PGEN, [16])
    pl = [p for r in g for p in r['plats']]
    check('B3 platforms are generated in folder mode (80 folders)', len(pl) >= 80 and all(r['plats'] for r in g), [len(pl), min(len(r['plats']) for r in g)])
    check('B3 every platform surface is 80 above the ground and 180-320 long', all(p['rise'] == 80 and 180 <= p['w'] <= 320 for p in pl), [p for p in pl if not (p['rise'] == 80 and 180 <= p['w'] <= 320)][:3])
    check('B3 the floor under every platform is solid (no gap, bridge or bit rot): she can run underneath', all(p['solid'] for p in pl), [p for p in pl if not p['solid']][:3])
    check('B3 none in the 3-segment safe opening, none in a boss arena', not any(p['safe'] or p['arena'] for p in pl))
    check('B3 every platform carries bits', all(p['bits'] >= 3 for p in pl), min(p['bits'] for p in pl))
    nv, npk, npt = sum(1 for p in pl if p['virus']), sum(1 for p in pl if p['pickup']), sum(1 for p in pl if p['port'])
    check('B3 some platforms carry a ground virus that walks the platform (turns at its ends)', nv >= 10, nv)
    check('B3 some platforms carry a floppy / USB stick; ports appear on some once a USB was found', npk >= 5 and npt >= 1, [npk, npt])
    check('B3 folder-node clusters keep at least 40 from every platform; corrupted files never on platforms (all in floor clusters)', all(r['clustersNear'] == 0 and r['cfileUp'] == 0 and 3 <= r['nCfiles'] <= 5 for r in g), [(r['clustersNear'], r['nCfiles']) for r in g if r['clustersNear'] or not 3 <= r['nCfiles'] <= 5][:5])
    # physics
    ph = await pg.evaluate("""() => { const out = {}; const gy = world.groundY; const P = () => { platforms.length = 0; platforms.push({ x: player.x + 120, w: 240, top: gy - 80 }); return platforms[0]; };
        (%s)(); let p = P(); keys.right = true; keys.jumpPressed = true; keys.jump = true; let landed = false;
        for (let k = 0; k < 90; k++) { update(); if (player.onGround && Math.abs(player.y + player.height - p.top) < 0.01) { landed = true; break; } } keys.right = false; keys.jump = false;
        out.held = [landed, Math.round(player.y + player.height - gy)]; player.velX = 0; player.x = p.x + p.w / 2 - player.width / 2;
        for (let k = 0; k < 20; k++) update(); out.stays = [player.onGround, Math.round(player.y + player.height - gy)];
        keys.right = true; for (let k = 0; k < 80 && player.y + player.height < gy; k++) update(); for (let k = 0; k < 10; k++) update(); keys.right = false;
        out.walkOff = [player.onGround, Math.round(player.y + player.height - gy), player.x > p.x + p.w];
        (%s)(); p = P(); player.x = p.x + 60; keys.jumpPressed = true; keys.jump = true; update(); keys.jump = false; let top = 0;
        for (let k = 0; k < 60; k++) { update(); top = Math.max(top, gy - (player.y + player.height)); } out.tap = [Math.round(top), player.onGround, Math.round(player.y + player.height - gy)];
        (%s)(); p = P(); player.x = p.x + 60; keys.jumpPressed = true; keys.jump = true; let up = false; for (let k = 0; k < 90; k++) { update(); if (player.onGround && Math.abs(player.y + player.height - p.top) < 0.01) { up = true; break; } } keys.jump = false;
        out.fromBelow = up;
        (%s)(); p = P(); player.x = p.x - 200; keys.right = true; let off = false; for (let k = 0; k < 70; k++) { update(); if (!player.onGround || Math.abs(player.y + player.height - gy) > 0.01) off = true; } keys.right = false;
        out.under = [off, player.x > p.x + p.w + 20];
        return out; }""" % (STAGE, STAGE, STAGE, STAGE))
    check('B3 a held jump lands on the platform and she stands there', ph['held'] == [True, -80] and ph['stays'] == [True, -80], ph)
    check('B3 she can walk off the end and fall to the floor', ph['walkOff'] == [True, 0, True], ph['walkOff'])
    check('B3 a short tap from the floor does not reach it (peak ~51)', 40 <= ph['tap'][0] < 80 and ph['tap'][1:] == [True, 0], ph['tap'])
    check('B3 she passes up through it from below and lands on top (one-way)', ph['fromBelow'] is True, ph)
    check('B3 running on the floor passes under the platform and through its supports without stopping or leaving the floor', ph['under'] == [False, True], ph['under'])
    vp = await pg.evaluate("""() => { (%s)(); const gy = world.groundY; platforms.push({ x: player.x - 200, w: 240, top: gy - 80 }); const p = platforms[0];
        const e = { x: p.x + 100, y: p.top - 30, width: 30, height: 30, minX: p.x, maxX: p.x + p.w, speed: 3, dir: 1, plat: p }; patrollers.push(e); player.invulnTimer = 0;
        let lo = 1e9, hi = -1e9; for (let k = 0; k < 300; k++) { update(); lo = Math.min(lo, e.x); hi = Math.max(hi, e.x + e.width); } return [Math.round(lo - p.x), Math.round(p.x + p.w - hi), deathState.active, e.y + e.height === p.top]; }""" % STAGE)
    check('B3 a platform virus walks on the platform and turns at its ends; she runs underneath unharmed', vp[0] >= -4 and vp[1] >= -4 and vp[2] is False and vp[3], vp)
    # going back
    gb = await pg.evaluate("""() => { %s freshFolderStart(0, null); %s const gy = world.groundY; player.invulnTimer = 99999;
        const seg = groundSegments.find(s => !s.rot && !s.bridge && s.x > 1200 && s.width > 300); const n0 = [groundSegments.length, platforms.length, rings.filter(q => q.x < 10000).length, patrollers.length + brutes.length, pickups.length, cfiles.length, terminals.length];
        const f = cfiles[0]; f.st = 'clean'; const r = rings.find(q => q.x > 1500); r.collected = true;
        player.x = 12000; player.y = gy - 400; for (let k = 0; k < 60; k++) { update(); camera.x = player.x - 288; player.invulnTimer = 99999; } cleanupWorld();
        const n1 = [groundSegments.length, platforms.length, rings.filter(q => q.x < 10000).length + 1, patrollers.length + brutes.length, pickups.length, cfiles.length, terminals.length];
        player.x = seg.x + seg.width / 2 - player.width / 2; player.y = gy - player.height - 30; player.velY = 0; player.onGround = false; keys.left = true;
        for (let k = 0; k < 20; k++) { update(); player.invulnTimer = 99999; } keys.left = false;
        return { n0, n1, back: [player.onGround, Math.round(player.y + player.height - gy), Math.round(camera.x) < 2000], file: [cfiles.includes(f), f.st], ring: rings.includes(r) }; }""" % (CLEAN, CLEAN))
    check('B3 nothing behind the camera is deleted any more (ground, platforms, bits, viruses, pickups, files, ports all kept)', gb['n0'] == gb['n1'], gb)
    check('B3 moving back left returns to an earlier part of the folder and the ground is still there', gb['back'] == [True, 0, True], gb['back'])
    check('B3 a repaired file stays repaired and a collected bit stays collected after going back', gb['file'] == [True, 'clean'] and gb['ring'] is False, gb)
    cy = await pg.evaluate("""() => { %s freshFolderStart(0, null); %s ringCount = 77; folderClear(); continueFromFolderOverlay(); return [folderIdx, ringCount]; }""" % (CLEAN, CLEAN))
    check('keep: bits still carry between folders', cy == [1, 77], cy)
    # screenshots: platform with bits, maid standing on a platform
    await pg.evaluate("""() => { %s freshFolderStart(1, null); %s window.__p = platforms.find(p => p.virus) || platforms[0]; }""" % (CLEAN, CLEAN))
    await shot(pg, 'B3_platform_with_bits.png', "() => { const p = window.__p; player.x = p.x - 260; player.y = world.groundY - player.height; player.onGround = true; camera.x = p.x - 420; draw(); }", (0.2, 0.3, 0.8, 0.95), 2)
    await pg.evaluate("""() => { %s freshFolderStart(0, null); %s const p = platforms.find(q => !q.virus) || platforms[0]; window.__p = p; player.x = p.x + p.w / 2 - player.width / 2; player.y = p.top - player.height; player.velY = 0; player.onGround = true; player.invulnTimer = 99999;
        patrollers.length = 0; brutes.length = 0; flyers.length = 0; for (let k = 0; k < 3; k++) update(); player.invulnTimer = 0; camera.x = p.x - 400; }""" % (CLEAN, CLEAN))
    st = await pg.evaluate("() => [player.onGround, Math.round(world.groundY - (player.y + player.height))]")
    check('B3 (screenshot setup) the maid is standing on a platform', st == [True, 80], st)
    await shot(pg, 'B3_maid_on_platform.png', "() => draw()", (0.2, 0.3, 0.8, 0.95), 2)
    allerrs += errs; await ctx.close()
    ctx, pg, errs = await new_page(b, mode='endless')
    en = await pg.evaluate("() => { resetWorld(0); trackFeaturesOn = true; lastGenX = 0; for (let cx = 0; cx < 60000; cx += 500) { camera.x = cx; generateWorld(); cleanupWorld(); } return [platforms.length, platforms.every(p => world.groundY - p.top === 80), groundSegments[0].x, rings.some(r => r.x < 2000)]; }")
    check('B3 Endless gets platforms too, and its ground behind the camera is kept (first segment still at 0)', en[0] >= 10 and en[1] and en[2] == 0 and en[3], en)
    allerrs += errs; await ctx.close()

# ------------------------------------------------------------------ v0.4.2 butler Red (SPEC-code-042-red.md)
RED_SHA = {'spritesheet_maid_red.png': 'e6a19ff5f92722a5829bdf68a577bc8d375756344bce845a43401a5bd71fe795', 'spritesheet_maid_red_run8.png': '45f4e6003bc54a6e08929d8efdc93be1c6dd60f1750eba5b39e3f7f1b1edc874'}
TWELVE = ['mara', 'kira', 'lyra', 'sera', 'iris', 'hera', 'aria', 'vess', 'suki', 'lexi', 'taka', 'kurumi']
async def red(b, allerrs):
    import hashlib
    sp = os.path.join(BUILD, 'assets', 'Spritesheets')
    hs = {n: hashlib.sha256(open(os.path.join(sp, n), 'rb').read()).hexdigest() for n in RED_SHA}
    check('RED both sheets are in the build unchanged (sha256 match)', hs == RED_SHA, hs)
    ctx, pg, errs = await new_page(b, maid='red')
    mm = await pg.evaluate("() => [MAIDS.map(m => m.id), MAIDS[12], curMaid().id, IMG.maid_red.naturalWidth, IMG.maid_red.naturalHeight, IMG.run8_red.naturalWidth, MAIDS.map(m => !!(IMG['run8_' + m.id] && IMG['run8_' + m.id].naturalWidth === 1024))]")
    check('RED MAIDS has 13 entries: the 12 maids unchanged and in order, butler Akai (id red) last', mm[0] == TWELVE + ['red'] and mm[1] == {'id': 'red', 'name': 'Akai', 'role': 'Butler', 'theme': '#d61f2b'}, mm[:2])
    check('RED a saved "red" selection picks Red; his sheets load (1408x256, run8 1024 wide); all 13 run sheets loaded', mm[2] == 'red' and mm[3:6] == [1408, 256, 1024] and all(mm[6]), mm[2:])
    pl = await pg.evaluate("""() => { const out = {}; (%s)(); const used = new Set(); const grab = () => { window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false; for (const q of window.__spy) if (q.k.endsWith('_red')) used.add(q.k + ':' + q.r[0] / 128); };
        grab(); out.stand = playerFrameName(); keys.right = true; for (let k = 0; k < 24; k++) { update(); player.x = 600; camera.x = 300; grab(); } keys.right = false; player.velX = 0;
        keys.jumpPressed = true; keys.jump = true; update(); out.jump = playerFrameName(); grab(); keys.jump = false; for (let k = 0; k < 60; k++) update();
        keys.attackPressed = true; update(); out.attack = playerFrameName(); grab(); for (let k = 0; k < 40; k++) update();
        ringCount = 30; fireHomingRing(); update(); out.cast = [playerFrameName(), ringCount]; grab();
        (%s)(); const f = { x: player.x + 200, st: 'corrupt', t: 0, ph: 0 }; cfiles.push(f); keys.right = true; let vmin = 99, wiped = false;
        for (let k = 0; k < 120; k++) { update(); camera.x = player.x - 300; if (f.st === 'repair') { vmin = Math.min(vmin, Math.abs(player.velX)); if (wipe) wiped = true; } } keys.right = false;
        out.repair = [f.st, vmin, wiped]; out.used = [...used].sort(); return out; }""" % (STAGE, STAGE))
    runcells = sorted(set(u for u in pl['used'] if u.startswith('run8_red')))
    check('RED plays like the maids: stand, 8-frame run (all 8 cells), jump, punch, lightning shot (10 bits)', pl['stand'] == 'stand' and len(runcells) == 8 and pl['jump'] == 'jump' and pl['attack'] == 'attack' and pl['cast'][0] in ('cast1', 'cast2') and pl['cast'][1] == 20 and 'maid_red:0' in pl['used'], pl)
    check("RED's repair is the normal run-on repair, not Mara-Jade's wipe", pl['repair'][0] == 'clean' and pl['repair'][1] > 2 and pl['repair'][2] is False, pl['repair'])
    sel = await pg.evaluate("""() => { gameState = 'select'; selectedMaid = 12; const rs = MAIDS.map((m, i) => selCardRect(i)); const ov = [];
        for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) { const a = rs[i], c = rs[j]; if (a.x < c.x + c.w && c.x < a.x + a.w && a.y < c.y + c.h && c.y < a.y + a.h) ov.push([i, j]); }
        const texts = []; const ft = ctx.fillText; ctx.fillText = function (t, x, y) { texts.push([String(t), ctx.measureText(String(t)).width, x, y]); return ft.apply(this, arguments); }; draw(); ctx.fillText = ft;
        return { akai: texts.some(t => t[0] === 'Akai') && texts.some(t => t[0] === 'Akai  \u2014  Butler'), noRed: !texts.some(t => t[0] === 'Red' || /Testing|Gray/.test(t[0])), rs, ov, cols: SEL_COLS, w: SEL_W, x0: SEL_X0, y0: SEL_Y0, h: SEL_H, texts, title: texts.some(t => t[0] === 'CHOOSE YOUR MAID') }; }""")
    rs = sel['rs']
    check('RED the select screen shows the butler as "Akai" (card and name line "Akai — Butler"); no "Red", "Testing" or "Gray" text', sel['akai'] and sel['noRed'], [sel['akai'], sel['noRed']])
    check('RED select grid: 7 columns x 2 rows, 100 wide, gap 8, SEL_X0 26, SEL_Y0 48, SEL_H 134; title unchanged', [sel['cols'], sel['w'], sel['x0'], sel['y0'], sel['h']] == [7, 100, 26, 48, 134] and sel['title'] and len(set(r['y'] for r in rs)) == 2, [sel['cols'], sel['w'], sel['x0'], sel['y0'], sel['h']])
    check('RED all 13 cards inside the 800-wide menu, none overlapping, all above the name line (y 348) and controls', not sel['ov'] and all(r['x'] >= 0 and r['x'] + r['w'] <= 800 and r['y'] + r['h'] < 340 for r in rs), [sel['ov'], max(r['y'] + r['h'] for r in rs)])
    card_txt = [(t, w, x) for (t, w, x, y) in sel['texts'] if 40 < y < 335]
    spill = [t for (t, w, x) in card_txt if w > 96.01]
    check('RED every card name and role fits its 100-wide card (shrunk when needed, no spill onto neighbours)', card_txt and not spill, spill)
    await shot(pg, 'RED_select_screen_13_cards_akai.png', "() => { gameState = 'select'; selectedMaid = 12; draw(); }")
    nav = await pg.evaluate("() => { const out = []; selectedMaid = 12; const ev = (k) => handleSelectKey({ key: k, preventDefault() {} }); ev('ArrowUp'); out.push(selectedMaid); ev('ArrowDown'); out.push(selectedMaid); ev('ArrowRight'); out.push(selectedMaid); return out; }")
    check('RED arrow keys step by the 7 columns (Up from Red -> card 5, Down back to Red)', nav[:2] == [5, 12], nav)
    allerrs += errs; await ctx.close()
    saved = {}
    for i, m in enumerate(TWELVE):
        if m not in ('mara', 'suki', 'kurumi'): continue
        ctx, pg, errs = await new_page(b, maid=m); saved[m] = await pg.evaluate("() => [selectedMaid, curMaid().id]"); allerrs += errs; await ctx.close()
    check('RED saved selections of the 12 maids still select the same maid (Mara-Jade, Suki, Kurumi sampled)', saved == {'mara': [0, 'mara'], 'suki': [8, 'suki'], 'kurumi': [11, 'kurumi']}, saved)
    ctx, pg, errs = await new_page(b, maid='red')
    await pg.evaluate("""() => { %s freshFolderStart(0, null); %s player.x = 900; player.y = world.groundY - player.height; player.velX = 0; player.onGround = true; player.invulnTimer = 0; patrollers.length = 0; brutes.length = 0; flyers.length = 0; for (let k = 0; k < 3; k++) update(); camera.x = player.x - 288; }""" % (CLEAN, CLEAN))
    await shot(pg, 'RED_akai_standing_in_level.png', "() => draw()", (0.15, 0.4, 0.5, 0.95), 3)
    allerrs += errs; await ctx.close()

async def main():
    static()
    srv = serve(BUILD, PORT); await asyncio.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--autoplay-policy=no-user-gesture-required'])
            allerrs = []
            for fn in (a2, a3, shots_misc, menu, platbits, red):
                try: await fn(b, allerrs)
                except Exception as e: check('%s ran without a test error' % fn.__name__, False, repr(e)[:600])
            check('no page errors in any v0.4.2 page', not allerrs, allerrs[:5])
            await b.close()
    finally:
        srv.terminate()
    nf = sum(1 for r in RES if not r[1])
    print('SUMMARY %d checks, %d failed' % (len(RES), nf)); print('ALL PASS' if nf == 0 else 'SOME FAILED')
    sys.exit(1 if nf else 0)

asyncio.run(main())
