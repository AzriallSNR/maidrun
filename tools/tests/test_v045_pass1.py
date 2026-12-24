# Tests for MAIDRUN 0.4.5 Pass 1 (2026-12-19). Spec: /workspace/sonic/design/v045/SPEC-code-045-pass1.md
#   BOLTS  SHOT_COST 15 (Hera 12), NEED <cost> BITS, AIM_SURE 150, AIM_ERR_MAX 110 (Sera 80), spread exponent 1.1, AIM_FAR 800 / AIM_STEER_LOSS 0.75 kept
#   WIPE   all 14 characters load spritesheet_maid_<id>_wipe.png (approved v2 strips) and kneel and wipe; 16 cells spread over the repair (84, Lyra 69)
#   NIGEL  id "red" shows "Nigel" (never "Akai"), id "gray" shows "Tetsu" (never "Gray"); theme colours swapped (Nigel #9fb0cc, Tetsu #d61f2b); recoloured sheets
# usage: test_v045_pass1.py [port]      screenshots -> tools/tests/work/v045-pass1-shots/
import asyncio, hashlib, json, os, subprocess, sys
from playwright.async_api import async_playwright
from PIL import Image
import intro_seen_shim
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8965
BUILD = os.environ.get('MAIDRUN_BUILD', os.path.join(ROOT, 'game'))
SHOTS = os.path.join(HERE, 'work', 'v045-pass1-shots')
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
ART = '/workspace/sonic/design/art/'
IDS = ['mara', 'kira', 'lyra', 'sera', 'iris', 'hera', 'aria', 'vess', 'suki', 'lexi', 'taka', 'kurumi', 'red', 'gray']
RES = []
def check(name, ok, detail=''):
    RES.append((name, bool(ok), detail)); print(('PASS ' if ok else 'FAIL ') + name + (' | ' + str(detail)[:700] if detail != '' else ''), flush=True)
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()

CLEAN = "releaseAllKeys(); deathState.active=false; deathState.pieces=[]; deathState.digits=[]; hitStop=0; folderOverlayOpen=false; gamePaused=false; document.getElementById('folderOverlay').style.display='none'; fadeState.active=false; fadeState.alpha=0; folderCard=0;"
STAGE = "(i) => { selectedMaid = i; " + CLEAN + " patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0; rings.length=0; homingRings.length=0; fxParticles.length=0; fxBursts.length=0; cfiles.length=0; cfileRewards.length=0; fclusters.length=0; platforms.length=0; burstBits.length=0; endWipe(); pingRings.length=0; scorePopups.length=0; castState.timer=0; castState.fired=false; ringDenyTimer=0; attackState.active=false; attackState.timer=0; attackState.cooldown=0; groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); lastGenX=1e9; player.x=3000; player.y=world.groundY-player.height; player.velX=0; player.velY=0; player.onGround=true; player.facing=1; player.invulnTimer=0; player.hurtTimer=0; camera.x=player.x-288; ringCount=0; bitsTotal=0; bitEra=0; milestoneLog=[]; corruption=0; corruptDrain=0; shieldActive=0; magnetTimer=0; speedBoostTimer=0; pingTimer=0; pingJumpUsed=false; usbCount=0; usbFound=false; portChoice=null; }"

async def new_page(b, maid='mara', start=True):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720})
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(maid) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode','folders');")
    await pg.goto('http://127.0.0.1:%d/' % PORT); await pg.wait_for_timeout(400)
    if start:
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
    return ctx, pg, errs

SPY = """() => { window.__spy = []; window.__spyOn = false; if (!window.__origDS) { window.__origDS = drawSprite;
  drawSprite = function (c, k, r, dx, dy, dw, dh, f) { if (window.__spyOn) window.__spy.push({ k, r: r ? r.slice() : null }); return window.__origDS.apply(this, arguments); }; } }"""

WIPE = """(i) => { (%s)(i); const f = addCfile(player.x + 220); let started = -1, done = -1, held = 0; const cells = [], drawn = new Set(), xs = [];
  keys.right = true;
  for (let k = 0; k < 260; k++) { update(); camera.x = player.x - 300;
    if (started < 0 && f.st === 'repair') { started = k; keys.right = false; }
    if (started >= 0 && done < 0 && f.st === 'repair') { if (wipe) held++; xs.push(+player.velX.toFixed(2));
      window.__spy = []; window.__spyOn = true; draw(); window.__spyOn = false;
      for (const q of window.__spy) { if (q.k.startsWith('wipe_')) cells.push([q.k, q.r[0] / 192]); if (q.k === 'cfile' || q.k.startsWith('maid_') || q.k.startsWith('run8_')) drawn.add(q.k); } }
    if (done < 0 && f.st === 'clean') done = k; }
  const after = !!wipe; keys.right = true; for (let k = 0; k < 20; k++) update(); keys.right = false;
  const runs = []; for (const c of cells) if (!runs.length || runs[runs.length - 1] !== c[1]) runs.push(c[1]);
  return { frames: done - started, held, cells: runs, sheets: [...new Set(cells.map(c => c[0]))], keys: [...drawn], vmax: Math.max(...xs.map(Math.abs)), after, ran: player.velX, st: f.st,
           img: IMG['wipe_' + MAIDS[i].id] ? [IMG['wipe_' + MAIDS[i].id].naturalWidth, IMG['wipe_' + MAIDS[i].id].naturalHeight] : null }; }""" % STAGE

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(0.8)
    os.makedirs(SHOTS, exist_ok=True)
    try:
        sp = os.path.join(BUILD, 'assets', 'Spritesheets')
        # ---- art files
        bad = []
        for m in IDS:
            src = ART + ('nigel-tetsu-recolour/' if m in ('red', 'gray') else 'v047/' if m == 'suki' else 'cleaning-all-characters/') + 'spritesheet_maid_%s_wipe.png' % m   # Suki: split-skirt wipe strip from v0.4.7 (e03c55c)
            p = os.path.join(sp, 'spritesheet_maid_%s_wipe.png' % m)
            if not os.path.isfile(p) or sha(p) != sha(src) or Image.open(p).size != (3072, 256): bad.append(m)
        check('ART all 14 wipe strips installed, byte-identical to the approved v2 (12 maids from cleaning-all-characters, red/gray from nigel-tetsu-recolour), 3072x256', not bad, bad)
        old = [m for m in ('red', 'gray') if sha(os.path.join(sp, 'spritesheet_maid_%s_wipe.png' % m)) == sha(ART + 'cleaning-all-characters/spritesheet_maid_%s_wipe.png' % m)]
        check('ART red/gray wipe strips are NOT the older cleaning-all-characters ones', not old, old)
        want = {'spritesheet_maid_red.png': '85a47e48', 'spritesheet_maid_red_run8.png': '41d0dc72', 'spritesheet_maid_red_wipe.png': 'bfd7f1bf',
                'spritesheet_maid_gray.png': 'eedbb0f5', 'spritesheet_maid_gray_run8.png': '4ae4cacd', 'spritesheet_maid_gray_wipe.png': '501a860d'}
        hs = {n: sha(os.path.join(sp, n))[:8] for n in want}
        check('ART Nigel (red) and Tetsu (gray) recoloured sheets: main, run8, wipe match the approved hashes', hs == want, hs)
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
            ctx, pg, errs = await new_page(b)
            await pg.evaluate(SPY)
            # ---- bolts
            k = await pg.evaluate("() => [SHOT_COST, AIM_SURE, AIM_FAR, AIM_ERR_MAX, AIM_STEER_LOSS]")
            check('BOLTS SHOT_COST 15, AIM_SURE 150, AIM_ERR_MAX 110; AIM_FAR 800 and AIM_STEER_LOSS 0.75 kept', k == [15, 150, 800, 110, 0.75], k)
            e = await pg.evaluate("""() => { const o = []; for (let i = 0; i < MAIDS.length; i++) { selectedMaid = i; const m = perk('aimErrMax', AIM_ERR_MAX);
                o.push([MAIDS[i].id, m, +aimSpread(AIM_FAR, 1).off.toFixed(3), +aimSpread(400, 1).off.toFixed(3)]); } selectedMaid = 0; return o; }""")
            bad = [x for x in e if abs(x[2] - x[1]) > 1e-3 or abs(x[3] - x[1] * ((400 - 150) / 650) ** 1.1) > 1e-3]
            check('BOLTS spread exponent 1.1: offset at 400 = max * k^1.1, at 800 = max (110; Sera 80)', not bad and dict((x[0], x[1]) for x in e)['sera'] == 80, bad or e[:2])
            r = await pg.evaluate("""(st) => { const o = {}; for (const id of ['kira', 'hera']) { const i = MAIDS.findIndex(m => m.id === id); (eval(st))(i);
                const cost = perk('shotCost', SHOT_COST); ringCount = cost - 1; fireHomingRing(); const deny = [ringCount, castState.timer > 0, (scorePopups.find(p => p.text.startsWith('NEED')) || {}).text];
                castState.timer = 0; ringDenyTimer = 0; scorePopups.length = 0; ringCount = cost; fireHomingRing(); o[id] = [cost, deny, ringCount, castState.timer > 0]; } return o; }""", STAGE)
            check('BOLTS a bolt costs 15 (Hera 12); one short is refused with "NEED 15 BITS" (Hera "NEED 12 BITS"), exactly the cost fires',
                  r['kira'] == [15, [14, False, 'NEED 15 BITS'], 0, True] and r['hera'] == [12, [11, False, 'NEED 12 BITS'], 0, True], r)
            pk = await pg.evaluate("() => MAIDS.map(m => [m.id, m.perkText]).filter(x => /cost|bolt/i.test(x[1]))")
            check('BOLTS Hera perk text "Lightning bolts cost 12 bits, not 15"', ['hera', 'Lightning bolts cost 12 bits, not 15'] in pk and not any('not 10' in x[1] for x in pk), pk)
            # ---- wipe: all 14
            bad = {}
            summ = {}
            for i, m in enumerate(IDS):
                w = await pg.evaluate(WIPE, i)
                dur = 69 if m == 'lyra' else 84
                summ[m] = [w['frames'], w['held'], len(w['cells']), w['sheets'], w['img']]
                ok = (w['frames'] == dur and w['held'] == dur and w['cells'] == list(range(16)) and w['sheets'] == ['wipe_' + m] and w['img'] == [3072, 256]
                      and not w['keys'] and w['vmax'] == 0 and not w['after'] and w['ran'] > 0 and w['st'] == 'clean')
                if not ok: bad[m] = w
            check('WIPE all 14 characters kneel and wipe with their own strip: held the whole repair (84, Lyra 69), cells 0..15 in order, no run sprite / file sprite, control back after', not bad, bad or summ)
            ly = summ['lyra']
            check('WIPE Lyra spreads the 16 cells over her 69-frame repair', ly[0] == 69 and ly[2] == 16, ly)
            check('no page errors', not errs, errs[:3])
            # mid-wipe shots: Nigel and Lyra
            shots = []
            for m in ('red', 'lyra'):
                i = IDS.index(m)
                await pg.evaluate("(i) => { (%s)(i); addCfile(player.x + 220); keys.right = true; for (let k = 0; k < 200 && !(wipe && wipe.f.t >= Math.floor(perk('repairFrames', CFILE_REPAIR_FRAMES) / 2)); k++) { update(); if (wipe) keys.right = false; } camera.x = player.x - 300; draw(); }" % STAGE, i)
                st = await pg.evaluate("() => [curMaid().id, !!wipe, wipe && wipe.f.t, wipe && wipeCell()]")
                shots.append(st)
            await ctx.close()
            # two characters side by side
            imgs = []
            for m in ('red', 'lyra'):
                i = IDS.index(m)
                ctx2, pg2, e2 = await new_page(b, maid=m)
                await pg2.evaluate("(i) => { (%s)(i); addCfile(player.x + 220); keys.right = true; for (let k = 0; k < 200 && !(wipe && wipe.f.t >= Math.floor(perk('repairFrames', CFILE_REPAIR_FRAMES) / 2)); k++) { update(); if (wipe) keys.right = false; } camera.x = player.x - 300; draw(); }" % STAGE, i)
                st = await pg2.evaluate("() => [curMaid().id, !!wipe, wipe && wipe.f.t, wipe && wipeCell()]")
                p = os.path.join(SHOTS, '_%s_midwipe.png' % m); await pg2.screenshot(path=p); imgs.append((p, st))
                await ctx2.close()
            # ---- select screen
            ctx, pg, errs = await new_page(b, start=False)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(500)
            await pg.evaluate("window.requestAnimationFrame = () => 0")
            sel = await pg.evaluate("""() => { gameState = 'select'; selectedMaid = 12; const texts = []; const ft = ctx.fillText; ctx.fillText = function (t, x, y) { texts.push(String(t)); return ft.apply(this, arguments); }; draw(); ctx.fillText = ft;
                return { state: gameState, nigel: texts.includes('Nigel'), tetsu: texts.includes('Tetsu'), akai: texts.some(t => /akai/i.test(t)), gray: texts.some(t => /gray/i.test(t)),
                         themes: [MAIDS[12].theme, MAIDS[13].theme], names: [MAIDS[12].name, MAIDS[13].name], ids: [MAIDS[12].id, MAIDS[13].id], roles: [MAIDS[12].role, MAIDS[13].role],
                         perks: [MAIDS[12].perk, MAIDS[13].perk] }; }""")
            await pg.screenshot(path=os.path.join(SHOTS, 'select_nigel_tetsu.png'))
            check('NIGEL select screen shows "Nigel" and "Tetsu", never "Akai" or "Gray"; ids red/gray, role Butler', sel['state'] == 'select' and sel['nigel'] and sel['tetsu'] and not sel['akai'] and not sel['gray']
                  and sel['ids'] == ['red', 'gray'] and sel['roles'] == ['Butler', 'Butler'] and sel['names'] == ['Nigel', 'Tetsu'], sel)
            check('NIGEL theme colours swapped: Nigel #9fb0cc (blue), Tetsu #d61f2b (red)', sel['themes'] == ['#9fb0cc', '#d61f2b'], sel['themes'])
            check('NIGEL perks kept: Nigel folderBonus 5, Tetsu corruptSkip 18', sel['perks'] == [{'k': 'folderBonus', 'v': 5}, {'k': 'corruptSkip', 'v': 18}], sel['perks'])
            src = open(os.path.join(BUILD, 'index.html')).read()
            check('NIGEL "Akai" appears nowhere as a displayed string (only in code comments)', "'Akai'" not in src and '"Akai"' not in src and '>Akai' not in src)
            await ctx.close(); await b.close()
            crops = []
            for p, st in imgs:
                im = Image.open(p).convert('RGB'); W, H = im.size
                crops.append(im.crop((int(W * 0.25), int(H * 0.45), int(W * 0.75), int(H * 0.95))))
            cw, ch = crops[0].size
            comp = Image.new('RGB', (cw * 2 + 8, ch), (255, 255, 255)); comp.paste(crops[0], (0, 0)); comp.paste(crops[1], (cw + 8, 0))
            comp.save(os.path.join(SHOTS, 'midwipe_nigel_lyra.png'))
            for p, st in imgs: os.remove(p)
            check('SHOTS mid-wipe shots taken while Nigel and Lyra wipe (about half way, cell ~7)', all(s[1] and 6 <= s[3] <= 8 for p, s in imgs), [s for p, s in imgs])
    finally:
        srv.terminate()
    p = sum(1 for r in RES if r[1]); f = len(RES) - p
    print('TOTAL pass=%d fail=%d' % (p, f))
asyncio.run(main())
