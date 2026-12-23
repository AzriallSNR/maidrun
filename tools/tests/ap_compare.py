# v0.4.3 item 1: autopilot comparison per character (SPEC-043-maid-abilities.md section 6). Same seeded autopilot as test_round19.test_autopilot
# (r19_autopilot.py: search, then replay from a fresh folder start; all five folders, bosses included), run as one chosen character.
# v0.4.6: if the normal search fails, the folder is retried with shooting off (no-shot boss settings: maxNodes 200000, arenaMul 6, maxPats 160; every boss can be beaten by stomps/punches only),
#   then with shooting and the same larger budget. Real game rules throughout.
# usage: ap_compare.py BUILD_DIR PORT MAID_ID N_SEEDS OUT_JSON
import asyncio, json, os, subprocess, sys, time
from r19_autopilot import state_names, AP_JS
from playwright.async_api import async_playwright
import intro_seen_shim
BUILD, PORT, MAID, NS, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5]
NAMES = state_names(open(os.path.join(BUILD, 'index.html')).read())
START = """(a) => { const [seed, i, carry] = a; AP.seed(seed);
  releaseAllKeys(); folderOverlayOpen=false; document.getElementById('folderOverlay').style.display='none'; gamePaused=false;
  if (i === 0) { placePlayerAtSpawn(); resetWorld(0); beginRun(); fadeState.active=false; } else { freshFolderStart(i, carry); }
  worldClockMs = 0; virusClockMs = 0; for (let k=0;k<12;k++) update(); return [folderIdx, arenaX]; }"""
async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    rows = []; t0 = time.time()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))
            for seed in range(int(os.environ.get('AP_SEED_FROM', '1')), NS + 1):   # AP_SEED_FROM: continue from a later seed (reuse earlier results)
                ctx = await b.new_context(viewport={'width': 1280, 'height': 720}); pg = await ctx.new_page(); errs = []
                pg.on('pageerror', lambda e: errs.append(str(e)))
                await pg.add_init_script("localStorage.setItem('maidrunMaid'," + json.dumps(MAID) + "); localStorage.setItem('maidrunPlayer','Tester'); localStorage.setItem('maidrunMode','folders');")
                await pg.goto('http://127.0.0.1:%d/' % PORT); await pg.wait_for_timeout(300)
                await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
                await pg.evaluate("window.requestAnimationFrame = () => 0"); await pg.wait_for_timeout(150)
                who = await pg.evaluate("curMaid().id")
                await pg.evaluate(AP_JS, NAMES)
                carry = None; folders = []; fail = None
                for i in range(5):
                    fs = seed * 1000 + i
                    await pg.evaluate(START, [fs, i, carry])
                    res = await pg.evaluate("() => { const s0 = AP.snap(); let r, nodes = 0; for (let at = 0; at < 4; at++) { AP.restore(s0); r = AP.search({ maxNodes: 40000, shuffle: at * 7919 }); nodes += r.nodes || 0; r.attempt = at; if (r.ok) break; } if (!r.ok) { for (let at = 0; at < 4; at++) { AP.restore(s0); r = AP.search({ maxNodes: 200000, arenaMul: 6, maxPats: 160, noShoot: true, shuffle: at * 7919 }); nodes += r.nodes || 0; r.attempt = at; r.fallback = 'noshoot'; if (r.ok) break; } } if (!r.ok) { for (let at = 0; at < 2; at++) { AP.restore(s0); r = AP.search({ maxNodes: 200000, arenaMul: 6, maxPats: 160, shuffle: at * 7919 }); nodes += r.nodes || 0; r.attempt = at; r.fallback = 'bigshoot'; if (r.ok) break; } } r.totalNodes = nodes; window.__tr = r.trace; delete r.trace; return r; }")
                    if not res['ok']: fail = ['search', i, res.get('why')]; break
                    await pg.evaluate(START, [fs, i, carry])
                    rep = await pg.evaluate("() => AP.replay(window.__tr)")
                    st = await pg.evaluate("() => ({ clear: folderOverlayOpen, hp: boss && boss.hp, frames: folderStats.frames, peak: folderStats.corrPeak, bits: ringCount })")
                    if not (rep['ok'] and st['clear'] and st['hp'] == 0): fail = ['replay', i]; break
                    folders.append({'f': i, 'nodes': res['totalNodes'], 'steps': res['steps'], 'attempt': res['attempt'], 'frames': st['frames'], 'peak': st['peak'], 'bits': st['bits']})
                    carry = await pg.evaluate("() => takeCarry()")
                victory = await pg.evaluate("runVictory")
                rows.append({'seed': seed, 'maid': who, 'victory': bool(victory) and len(folders) == 5 and not errs, 'folders': folders, 'fail': fail, 'errs': errs[:2]})
                print(MAID, seed, rows[-1]['victory'], fail, flush=True)
                await ctx.close()
            await b.close()
    finally: srv.terminate()
    json.dump({'build': BUILD, 'maid': MAID, 'secs': round(time.time() - t0), 'rows': rows}, open(OUT, 'w'))
asyncio.run(main())
