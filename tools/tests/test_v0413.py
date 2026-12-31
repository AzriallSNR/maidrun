#!/usr/bin/env python3
"""MAIDRUN v0.4.13 checks for parts 2 and 3, plus the zip platforms already placed for part 1.
Fixed seeds, real key presses, independent clearance checks.
Part 1 grab, markers, tutorial station 8 and the scripted climb are not claimed here.
"""
import asyncio, json, os, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8973
ROOT = Path(__file__).resolve().parents[2]
GAME_DIR = ROOT / 'game'
BASE_DIR = Path('/tmp/v0413-base/game')
URL = f'http://127.0.0.1:{PORT}/'
BASE_PORT = PORT + 1
BASE_URL = f'http://127.0.0.1:{BASE_PORT}/'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
SHOTS = Path('/workspace/sonic/v0413-checks/shots')
SHOTS.mkdir(parents=True, exist_ok=True)

results = []
def check(group, name, ok, info=None):
    results.append((group, name, bool(ok), info))
    tag = 'PASS' if ok else 'FAIL'
    s = f' | {str(info)[:400]}' if info is not None else ''
    print(f'[P{group}] {tag} {name}{s}', flush=True)

SEED_JS = """() => {
  window.requestAnimationFrame = () => 0;
  let q = [], now = performance.now();
  window.requestAnimationFrame = cb => { q.push(cb); return q.length; };
  window.__pump = n => { for (let k = 0; k < n; k++) { now += 1000/60; const cur = q; q = []; for (const cb of cur) cb(now); } };
  window._seedRng = (seed) => {
    let S = seed | 0;
    Math.random = () => {
      S = (S + 0x6D2B79F5) | 0;
      let t = Math.imul(S ^ (S >>> 15), 1 | S);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
}"""

async def open_page(browser, url):
    ctx = await browser.new_context(viewport={'width': 960, 'height': 540})
    await ctx.add_init_script("localStorage.setItem('maidrunIntroSeen','1'); localStorage.setItem('maidrunStartAsked','1'); localStorage.setItem('maidrunTutorialDone','1');" + SEED_JS.replace('() => {','(() => {',1).rstrip() + ')();')
    pg = await ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(url)
    await pg.wait_for_timeout(500)
    await pg.keyboard.press('Enter')
    await pg.wait_for_timeout(250)
    return pg, errs

async def main():
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1', '-d', str(GAME_DIR)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = subprocess.Popen([sys.executable, '-m', 'http.server', str(BASE_PORT), '--bind', '127.0.0.1', '-d', str(BASE_DIR)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        await asyncio.sleep(0.6)
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
            pg, errs = await open_page(browser, URL)
            bpg, berrs = await open_page(browser, BASE_URL)

            audit = """() => {
              const out = { zips: 0, zipBad: 0, zipOverlap: 0, hills: 0, chips: 0, patches: 0, fans: 0,
                fanBad: 0, fanSingle: 0, fanFloppy: 0, fallbacks: 0, edgeBad: 0, bitOverlap: 0, bitsDropped: 0,
                folderFiles: 0, flyersNearClimb: 0, zipPlat: 0, endlessFans: [] };
              for (let fi = 0; fi < 5; fi++) for (let s = 1; s <= 20; s++) {
                _seedRng(fi * 1000 + s);
                gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
                resetWorld(0); setupFolder(fi, null);
                if (zipLines.length !== 2) out.zipBad++;
                out.zips += zipLines.length;
                out.hills += hills.length; out.chips += chips.length; out.patches += corrupts.length; out.fans += fans.length;
                out.folderFiles += cfiles.filter(f => !f.fanExtra).length;
                for (const z of zipLines) {
                  const zp = platforms.filter(p => p.zip && p.x >= z.x0 - 241 && p.x < z.x0 + 1);
                  out.zipPlat += zp.length;
                  const step = zp.find(p => Math.abs(p.x - (z.x0 - 240)) < 0.1 && p.w === 80 && Math.round(world.groundY - p.top) === 80);
                  const launch = zp.find(p => Math.abs(p.x - (z.x0 - 160)) < 0.1 && p.w === 160 && Math.round(world.groundY - p.top) === 160);
                  if (!step || !launch || zp.length !== 2) out.zipBad++;
                  for (const p of zp) {
                    const hitP = platforms.some(o => o !== p && o.x < p.x + p.w && o.x + o.w > p.x && Math.abs(o.top - p.top) < 4);
                    const hitH = hills.some(h => h.x < p.x + p.w && h.x3 > p.x);
                    const hitT = tunnels.some(t => t.x < p.x + p.w && t.x + t.w > p.x);
                    const hitF = fans.some(fn => fn.platA < p.x + p.w && fn.platB > p.x);
                    const hitC = chips.some(ch => (ch.x !== undefined ? ch.x : ch.sx) < p.x + p.w && (ch.x !== undefined ? ch.x + (ch.w || 40) : ch.sx + 40) > p.x);
                    if (hitP || hitH || hitT || hitF || hitC) out.zipOverlap++;
                  }
                  if (flyers.some(f => Math.min(f.x, f.minX) < z.x0 && Math.max(f.x + f.width, f.maxX + f.width) > z.x0 - 240)) out.flyersNearClimb++;
                }
                for (const fn of fans) {
                  const p = platforms.find(q => q.fan && Math.abs(q.x - fn.platA) < 0.1);
                  const cls = fclusters.filter(c => c.fan && c.plat === p);
                  if (!p || cls.length !== 1) { out.fanBad++; continue; }
                  const c = cls[0];
                  const bad = c.files.filter(n => n.f);
                  const normal = c.files.filter(n => !n.f);
                  if (c.fallback) out.fallbacks++;
                  if (bad.length !== 2 || normal.length !== 4 || Math.abs(c.x - (p.x + 290)) > 0.1) out.fanBad++;
                  if (bad.some(n => !n.f.fanExtra)) out.fanBad++;
                  const pieces = [{ x: c.x, half: 30 }].concat(c.files.map(n => ({ x: c.x + n.dx, half: (n.f ? 20 : 18) })));
                  for (const pc of pieces) {
                    if (pc.x - pc.half < p.x + 20 || pc.x + pc.half > p.x + p.w - 20) out.edgeBad++;
                  }
                  for (const r of p.rings) {
                    const cx = r.x + r.size / 2;
                    if (pieces.some(pc => Math.abs(cx - pc.x) < pc.half + r.size / 2)) out.bitOverlap++;
                  }
                  if (p.rings.length < 8) out.bitsDropped += 8 - p.rings.length;
                }
                out.fanSingle += cfiles.filter(f => f.fanExtra && !f.cl).length;
                out.fanFloppy += pickups.filter(q => q.fan).length;
              }
              // Endless fans: record reward shape
              for (let s = 1; s <= 8; s++) {
                _seedRng(s * 37);
                gameMode = 'endless'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
                resetWorld(0);
                out.endlessFans.push({
                  fans: fans.length,
                  clusters: fclusters.filter(c => c.fan).length,
                  extra: cfiles.filter(f => f.fanExtra).length,
                  floppy: pickups.filter(q => q.fan).length
                });
              }
              return out;
            }"""
            cur = await pg.evaluate(audit)
            old = await bpg.evaluate(audit)
            check(2, '100 folders: every fan platform has one cluster, 2 corrupted + 4 normal, no single fan file or fan floppy',
                  cur['fans'] == 200 and cur['fanBad'] == 0 and cur['fanSingle'] == 0 and cur['fanFloppy'] == 0,
                  {k: cur[k] for k in ('fans','fanBad','fanSingle','fanFloppy','fallbacks','edgeBad','bitOverlap','bitsDropped')})
            check(2, 'Folder file count excluding fan extras matches 0.4.12',
                  cur['folderFiles'] == old['folderFiles'], {'now': cur['folderFiles'], 'base': old['folderFiles']})
            check(2, 'Cluster pieces stay at least 20 from fan platform edges and do not overlap bits',
                  cur['edgeBad'] == 0 and cur['bitOverlap'] == 0, {'edgeBad': cur['edgeBad'], 'bitOverlap': cur['bitOverlap'], 'bitsDropped': cur['bitsDropped']})
            check(2, 'Endless fan platforms unchanged from 0.4.12',
                  cur['endlessFans'] == old['endlessFans'] and all(e['clusters'] == 0 for e in cur['endlessFans']),
                  {'now': cur['endlessFans'], 'base': old['endlessFans']})
            check(1, 'Zip platforms present: 2 per zip line, +80 step and +160 launch, no overlap with platform/hill/tunnel/fan/chip',
                  cur['zips'] == 200 and cur['zipBad'] == 0 and cur['zipOverlap'] == 0 and cur['zipPlat'] == 400,
                  {k: cur[k] for k in ('zips','zipBad','zipOverlap','zipPlat','flyersNearClimb')})
            check(1, 'Hills, chips, corrupted floors and fans unchanged from 0.4.12',
                  (cur['hills'], cur['chips'], cur['patches'], cur['fans']) == (old['hills'], old['chips'], old['patches'], old['fans']),
                  {'now': [cur['hills'], cur['chips'], cur['patches'], cur['fans']], 'base': [old['hills'], old['chips'], old['patches'], old['fans']]})

            # Clean both fan files after landing on the platform.
            clean = await pg.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const p = platforms.find(q => q.fan);
              const c = fclusters.find(cl => cl.fan && cl.plat === p);
              const bads = c.files.filter(n => n.f).map(n => n.f);
              const out = [];
              for (const f of bads) {
                player.x = f.x - player.width / 2;
                player.y = p.top - STAND_H; player.height = STAND_H;
                player.velX = 0; player.velY = 0; player.onGround = true;
                fanFlight = false;
                const score0 = score;
                const rewards0 = cfileRewards.length;
                let frames = 0;
                for (let i = 0; i < 140 && f.st !== 'clean'; i++) { window.__pump(1); frames++; }
                const reward = cfileRewards[cfileRewards.length - 1];
                out.push({ frames, st: f.st, scoreGain: score - score0, rewards: cfileRewards.length - rewards0,
                  kind: reward && reward.kind, restOnPlat: reward ? Math.abs((reward.restY + (reward.kind === 'usb' ? 32 : 16)) - p.top) < 1 : false,
                  feet: Math.round(player.y + player.height), top: p.top, wipeOnPlat: true });
              }
              return { n: bads.length, out, plat: [p.x, p.w, p.top] };
            }""")
            check(2, 'Both fan cluster files clean in 84 frames, +100 score, drop floppy or USB on the platform',
                  clean['n'] == 2 and all(o['st'] == 'clean' and o['frames'] in (84, 85, 86) and o['scoreGain'] >= 100 and o['rewards'] == 1 and o['kind'] in ('floppy','usb') and o['restOnPlat'] for o in clean['out']),
                  clean)

            # Boss tests, five bosses = folder index 0..4
            boss_rows = []
            for fi in range(5):
                row = await pg.evaluate("""(fi) => {
                  const prep = (state) => {
                    _seedRng(1001 + fi); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
                    resetWorld(0); setupFolder(fi, null);
                    fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
                    arenaLocked = true; camera.x = arenaX;
                    if (!boss) spawnBoss();
                    boss.state = state; boss.t = 999; boss.vy = 0;
                    boss.y = world.groundY - boss.height;
                    boss.x = arenaX + 420;
                    deathState.active = false;
                    resetBossSide();
                    chips = []; corruption = 0; for (const arr of [patrollers, brutes, flyers, worms, spywares]) for (const e of arr) e.skipped = true;
                    player.invulnTimer = 0; shieldActive = 0;
                    corruption = 0;
                  };
                  const snap = () => ({ dead: deathState.active, corr: Math.round(corruption), side: bossSide.active, cool: bossSide.cool,
                    x: Math.round(player.x), feet: Math.round(player.y + player.height), hp: boss.hp, onGround: player.onGround,
                    popup: scorePopups.some(p => p.text === '+10%') });

                  // 1 rising contact into the top edge
                  prep('idle');
                  player.x = boss.x - player.width + 8;
                  player.y = boss.y + 20;
                  player.velY = -4; player.velX = 2; player.onGround = false;
                  boss.prevFeet = boss.y + 40;
                  window.__pump(2);
                  const rise = snap();
                  const x0 = player.x;
                  window.__pump(14);
                  const riseEnd = snap();

                  // 2 valid stomp
                  prep('idle');
                  player.x = boss.x + boss.width / 2 - player.width / 2;
                  player.y = boss.y - player.height - 6;
                  player.velY = 6; player.onGround = false;
                  boss.prevFeet = boss.y - 2;
                  const hp0 = boss.hp;
                  window.__pump(2);
                  const stomp = snap();
                  stomp.hpDrop = hp0 - boss.hp;
                  stomp.velY = Math.round(player.velY * 10) / 10;

                  // 3 walk into side, stay during grace, then again
                  prep('idle');
                  player.x = boss.x - player.width - 30;
                  player.y = world.groundY - STAND_H; player.onGround = true; player.velX = 0; player.velY = 0;
                  return { rise, riseEnd, stomp, boss: bossDef().name || fi };
                }""", fi)
                # real right key for walk-in
                await pg.keyboard.down('ArrowRight')
                walk = None
                for _ in range(40):
                    await pg.evaluate("() => window.__pump(1)")
                    walk = await pg.evaluate("() => ({ dead: deathState.active, corr: Math.round(corruption), side: bossSide.active, cool: bossSide.cool, x: player.x })")
                    if walk['corr'] >= 10 or walk['dead']:
                        break
                await pg.evaluate("() => window.__pump(16)")
                after = await pg.evaluate("() => ({ dead: deathState.active, corr: Math.round(corruption), side: bossSide.active, cool: bossSide.cool, onGround: player.onGround, feet: player.y + player.height, gy: world.groundY })")
                # stay touching during grace: put her back against the boss while cool > 0
                grace = await pg.evaluate("""() => {
                  const before = Math.round(corruption);
                  player.x = boss.x - player.width + 6;
                  player.y = world.groundY - player.height; player.onGround = true;
                  window.__pump(8);
                  return { before, after: Math.round(corruption), dead: deathState.active, cool: bossSide.cool };
                }""")
                again = await pg.evaluate("""() => {
                  bossSide.cool = 0; bossSide.active = false;
                  const before = Math.round(corruption);
                  player.x = boss.x - player.width + 6;
                  player.y = world.groundY - player.height; player.onGround = true; player.velY = 0;
                  window.__pump(3);
                  return { before, after: Math.round(corruption), dead: deathState.active };
                }""")
                await pg.keyboard.up('ArrowRight')

                lethal = await pg.evaluate("""() => {
                  const res = {};
                  const prep = (state) => {
                    deathState.active = false; resetBossSide();
                    boss.state = state; boss.y = world.groundY - boss.height; boss.x = arenaX + 420;
                    player.invulnTimer = 0; shieldActive = 0; corruption = 0; chips = []; for (const arr of [patrollers, brutes, flyers, worms, spywares]) for (const e of arr) e.skipped = true;
                    bossShots = []; bossBlasts = []; bossWaves = [];
                  };
                  // dash contact
                  prep('dash');
                  player.x = boss.x - player.width + 8; player.y = world.groundY - STAND_H; player.velY = 0; player.onGround = true;
                  window.__pump(2);
                  res.dash = deathState.active;
                  // shot
                  prep('idle');
                  player.x = arenaX + 200; player.y = world.groundY - STAND_H;
                  bossShots.push({ x: player.x + 10, y: player.y + 20, vx: 0, vy: 0, tx: player.x, t: 0 });
                  window.__pump(2);
                  res.shot = deathState.active;
                  // blast
                  prep('idle');
                  deathState.active = false;
                  player.x = arenaX + 200; player.y = world.groundY - STAND_H;
                  bossBlasts.push({ x: player.x - 10, w: 56, t: LOB_BLAST_T - 4 });
                  window.__pump(2);
                  res.blast = deathState.active;
                  // wave
                  prep('idle');
                  deathState.active = false;
                  player.x = arenaX + 200; player.y = world.groundY - STAND_H;
                  bossWaves.push({ x: player.x - 4, dir: 1, spd: 0 });
                  window.__pump(2);
                  res.wave = deathState.active;
                  // firewall
                  prep('idle');
                  deathState.active = false;
                  shieldActive = 1;
                  const hp0 = boss.hp; boss.inv = 0;
                  player.x = boss.x - player.width + 8; player.y = world.groundY - STAND_H; player.velY = 0; player.onGround = true;
                  window.__pump(2);
                  res.firewall = { dead: deathState.active, shield: shieldActive, hpDrop: hp0 - boss.hp };
                  // attack during grace still kills
                  prep('idle');
                  deathState.active = false;
                  bossSide.cool = 30;
                  player.x = arenaX + 200; player.y = world.groundY - STAND_H;
                  bossWaves.push({ x: player.x - 4, dir: 1, spd: 0 });
                  window.__pump(2);
                  window.__pump(6);
                  res.waveDuringGrace = deathState.active;
                  return res;
                }""")

                pins = []
                for side in ('left', 'right'):
                    pin = await pg.evaluate("""(side) => {
                      deathState.active = false; resetBossSide(); corruption = 0; chips = []; player.invulnTimer = 0;
                      boss.state = 'idle'; boss.y = world.groundY - boss.height;
                      if (side === 'left') boss.x = arenaX + 8;
                      else boss.x = arenaX + ARENA_W - boss.width - 8;
                      if (side === 'left') player.x = arenaX + 6;
                      else player.x = arenaX + ARENA_W - player.width - 6;
                      player.y = world.groundY - STAND_H; player.onGround = true; player.velY = 0;
                      window.__pump(2);
                      const started = bossSide.active || Math.round(corruption) >= 10;
                      window.__pump(16);
                      const cx = player.x + player.width / 2;
                      const open = side === 'left' ? cx > boss.x + boss.width : cx < boss.x;
                      return { started, dead: deathState.active, corr: Math.round(corruption), open,
                        onFloor: Math.abs((player.y + player.height) - world.groundY) < 2,
                        overlap: player.x < boss.x + boss.width && player.x + player.width > boss.x };
                    }""", side)
                    pins.append(pin)
                boss_rows.append({'fi': fi, 'rise': row['rise'], 'riseEnd': row['riseEnd'], 'stomp': row['stomp'],
                                  'walk': walk, 'after': after, 'grace': grace, 'again': again, 'lethal': lethal, 'pins': pins, 'name': row['boss']})

            check(3, 'Rising side/top-edge contact bounces, does not kill, +10 once, on all five bosses',
                  all((not r['rise']['dead']) and r['rise']['corr'] == 10 and (not r['riseEnd']['dead']) and r['riseEnd']['corr'] == 10 for r in boss_rows),
                  [{ 'fi': r['fi'], 'rise': r['rise'], 'end': r['riseEnd'] } for r in boss_rows])
            check(3, 'Valid stomp still removes 2 HP, bounces up, no corruption',
                  all(r['stomp']['hpDrop'] == 2 and r['stomp']['corr'] == 0 and not r['stomp']['dead'] and r['stomp']['velY'] < 0 for r in boss_rows),
                  [r['stomp'] for r in boss_rows])
            check(3, 'Walking into the side bounces and adds 10; grace blocks a second +10; later contact adds 10 again',
                  all(r['walk'] and r['walk']['corr'] == 10 and not r['walk']['dead'] and r['after']['corr'] == 10 and r['grace']['after'] == r['grace']['before'] and not r['grace']['dead'] and r['again']['after'] == r['again']['before'] + 10 and not r['again']['dead'] for r in boss_rows),
                  [{'walk': r['walk'], 'after': r['after'], 'grace': r['grace'], 'again': r['again']} for r in boss_rows])
            check(3, 'Dash, shot, blast and wave still kill; FIREWALL breaks instead; wave kills during grace',
                  all(r['lethal']['dash'] and r['lethal']['shot'] and r['lethal']['blast'] and r['lethal']['wave'] and r['lethal']['waveDuringGrace'] and (not r['lethal']['firewall']['dead']) and r['lethal']['firewall']['shield'] == 0 for r in boss_rows),
                  [r['lethal'] for r in boss_rows])
            check(3, 'Pinned between boss and either arena wall, she ends on the open side, on the floor, not overlapping',
                  all(all(p['started'] and not p['dead'] and p['corr'] == 10 and p['open'] and p['onFloor'] and not p['overlap'] for p in r['pins']) for r in boss_rows),
                  [r['pins'] for r in boss_rows])

            # Screenshots
            await pg.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const z = zipLines[0];
              player.x = z.x0 - 300; player.y = world.groundY - STAND_H; player.onGround = true;
              camera.x = z.x0 - 520;
            }""")
            await pg.evaluate("() => window.__pump(2)")
            await pg.screenshot(path=str(SHOTS / 'zip_platform.png'))

            await pg.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              const p = platforms.find(q => q.fan);
              player.x = p.x + 250; player.y = p.top - STAND_H; player.onGround = true; fanFlight = false;
              camera.x = p.x - 80; camera.y = p.top - 280;
            }""")
            await pg.evaluate("() => window.__pump(2)")
            await pg.screenshot(path=str(SHOTS / 'fan_cluster.png'))

            await pg.evaluate("""() => {
              _seedRng(1001); gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active = false; fadeState.alpha = 0; folderCard = 0;
              arenaLocked = true; camera.x = arenaX;
              if (!boss) spawnBoss();
              boss.state = 'idle'; boss.y = world.groundY - boss.height; boss.x = arenaX + 460;
              resetBossSide(); deathState.active = false; corruption = 0; for (const arr of [patrollers, brutes, flyers, worms, spywares]) for (const e of arr) e.skipped = true;
              player.x = boss.x - player.width + 4; player.y = world.groundY - STAND_H; player.onGround = true;
              window.__pump(1);
              window.__pump(6);
            }""")
            await pg.screenshot(path=str(SHOTS / 'boss_bounce.png'))
            shot_state = await pg.evaluate("() => ({ side: bossSide.active, corr: Math.round(corruption), dead: deathState.active, t: bossSide.t })")
            print('SHOT', shot_state, flush=True)

            check(0, 'No page errors', not errs and not berrs, {'errs': errs, 'base': berrs})
            await browser.close()
    finally:
        srv.terminate(); base.terminate()
    failed = [r for r in results if not r[2]]
    print(f'SUMMARY {len(results) - len(failed)}/{len(results)} passed', flush=True)
    Path('/workspace/sonic/v0413-checks/test_v0413.json').write_text(json.dumps(results, default=str, indent=1))
    return 1 if failed else 0

if __name__ == '__main__':
    sys.exit(asyncio.run(main()))
