#!/usr/bin/env python3
"""MAIDRUN v0.4.13 checks for parts 2 and 3, plus the zip platforms already placed for part 1.
Fixed seeds, real key presses, independent clearance checks.
Part 1 platform grab, markers and tutorial station 8 are covered below.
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
                folderFiles: 0, flyersNearClimb: 0, zipPlat: 0, endlessFans: [], length: 0, fanCountBad: 0 };
              for (let fi = 0; fi < 5; fi++) for (let s = 1; s <= 20; s++) {
                _seedRng(fi * 1000 + s);
                gameMode = 'folders'; selectedMaid = 0; gameState = 'playing'; tutorialActive = false;
                resetWorld(0); setupFolder(fi, null);
                // v0.4.15: longer folders contain proportionally more features.
                const scale = [1, 1.1, 1.2, 1.3, 1.4][fi];
                out.length += curFolder().len;
                if (zipLines.length < 2 || zipLines.length > Math.ceil(2 * scale - 1e-9)) out.zipBad++;
                if (fans.length < 2 || fans.length > Math.ceil(2 * scale - 1e-9)) out.fanCountBad++;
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
            density = lambda count, data: count / data['length']
            check(2, '100 folders: every fan platform has one cluster, 2 corrupted + 4 normal, no single fan file or fan floppy',
                  cur['fans'] >= 200 and cur['fanCountBad'] == 0 and abs(density(cur['fans'], cur) / density(old['fans'], old) - 1) <= 0.15 and cur['fanBad'] == 0 and cur['fanSingle'] == 0 and cur['fanFloppy'] == 0,
                  {k: cur[k] for k in ('fans','fanBad','fanSingle','fanFloppy','fallbacks','edgeBad','bitOverlap','bitsDropped')})
            check(2, 'Folder file density excluding fan extras matches 0.4.12',
                  abs(density(cur['folderFiles'], cur) / density(old['folderFiles'], old) - 1) <= 0.15, {'now': cur['folderFiles'], 'base': old['folderFiles']})
            check(2, 'Cluster pieces stay at least 20 from fan platform edges and do not overlap bits',
                  cur['edgeBad'] == 0 and cur['bitOverlap'] == 0, {'edgeBad': cur['edgeBad'], 'bitOverlap': cur['bitOverlap'], 'bitsDropped': cur['bitsDropped']})
            check(2, 'Endless fan platforms unchanged from 0.4.12',
                  cur['endlessFans'] == old['endlessFans'] and all(e['clusters'] == 0 for e in cur['endlessFans']),
                  {'now': cur['endlessFans'], 'base': old['endlessFans']})
            check(1, 'Zip platforms present: 2 per zip line, +80 step and +160 launch, no overlap with platform/hill/tunnel/fan/chip',
                  cur['zips'] >= 200 and abs(density(cur['zips'], cur) / density(old['zips'], old) - 1) <= 0.15 and cur['zipBad'] == 0 and cur['zipOverlap'] == 0 and cur['zipPlat'] == 2 * cur['zips'],
                  {k: cur[k] for k in ('zips','zipBad','zipOverlap','zipPlat','flyersNearClimb')})
            check(1, 'Hills, chips, corrupted floors and fans keep the 0.4.12 density',
                  all(abs(density(cur[k], cur) / density(old[k], old) - 1) <= 0.15 for k in ('hills', 'chips', 'patches', 'fans')),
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


            # --- Part 1 rest: platform auto grab, markers, tutorial station 8 ---
            zip_cases = await pg.evaluate("""() => {
              const setup = () => {
                _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
                resetWorld(0); setupFolder(0, null);
                fadeState.active=false; fadeState.alpha=0; folderCard=0;
                deathState.active=false; player.invulnTimer=9999;
                zip.active=false; zip.lift=null; zip.cool=0;
                patrollers=[]; brutes=[]; flyers=[]; worms=[]; spywares=[];
                return zipLines[0];
              };
              const place = (cx, feet) => {
                player.x = cx - player.width/2;
                player.y = feet - player.height;
                player.height = STAND_H;
                player.velX = 6; player.velY = 0; player.onGround = true; player.facing = 1;
              };
              const out = {};
              let z = setup();
              place(z.x0 + 10, world.groundY);
              checkZipAutoGrab();
              out.floor = { lift: !!zip.lift, zip: zip.active, x0: z.x0, gy: world.groundY };

              z = setup();
              const launch = platforms.find(pl => pl.zip && pl.step === 2 && Math.abs(pl.x - (z.x0 - 160)) < 2);
              place(z.x0 - 80, launch.top);
              checkZipAutoGrab();
              out.before = { lift: !!zip.lift, cx: player.x + player.width/2, gate: z.x0 - 50, top: launch.top };

              z = setup();
              place(z.x0 - 40, launch.top);
              checkZipAutoGrab();
              out.onPlat = { lift: !!zip.lift, sy: zip.lift && zip.lift.sy, top: launch.top, cx: player.x + player.width/2 };

              z = setup();
              const step = platforms.find(pl => pl.zip && pl.step === 1 && Math.abs(pl.x - (z.x0 - 240)) < 2);
              place(step.x + 40, step.top);
              player.velX = 6;
              checkZipAutoGrab();
              out.step = { lift: !!zip.lift, top: step.top };

              startTutorial('offer');
              fadeState.active=false;
              const tz = zipLines.find(q => q.x0 === 15150);
              const tplats = platforms.filter(pl => pl.zip && pl.x >= 15150 - 250 && pl.x < 15150).map(pl => ({x:pl.x, w:pl.w, top:pl.top, step:pl.step}));
              const st = TUTORIAL_STATIONS.find(q => q.id === 8);
              out.tut = { plats: tplats, kb: st.kb, touch: st.touch, x0: tz && tz.x0, launchTop: platTop(2), stepTop: platTop(1) };
              return out;
            }""")
            check(1, 'Floor run into the zip start no longer auto-grabs', not zip_cases['floor']['lift'] and not zip_cases['floor']['zip'], zip_cases['floor'])
            check(1, 'Launch platform before x0-50 does not grab', not zip_cases['before']['lift'], zip_cases['before'])
            check(1, 'Launch platform from x0-50 auto-grabs and starts the lift from the platform', zip_cases['onPlat']['lift'] and abs(zip_cases['onPlat']['sy'] - zip_cases['onPlat']['top']) < 1, zip_cases['onPlat'])
            check(1, 'The +80 step does not auto-grab', not zip_cases['step']['lift'], zip_cases['step'])
            tut = zip_cases['tut']
            check(1, 'Tutorial station 8 has the step and launch platform and the new prompts',
                  len(tut['plats']) == 2 and any(p['w']==80 and p['step']==1 for p in tut['plats']) and any(p['w']==160 and p['step']==2 for p in tut['plats'])
                  and tut['kb'] == 'Jump up the steps to the zip line platform and run into the zip line. Stay on the floor to skip it'
                  and tut['touch'] == 'Jump up the steps to the zip line platform and run into it. Stay on the floor to skip it', tut)

            marks = await pg.evaluate("""() => {
              _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
              resetWorld(0); setupFolder(0, null);
              fadeState.active=false; folderCard=0;
              const z = zipLines[0];
              camera.x = Math.max(0, z.x0 - 420);
              const calls = [];
              const orig = ctx.fillText.bind(ctx);
              ctx.fillText = function(t, x, y) { calls.push({t:String(t), x, y}); return orig(t, x, y); };
              draw();
              ctx.fillText = orig;
              const arrows = calls.filter(c => c.t === '>>');
              return { arrows, x0: z.x0, gy: world.groundY, launchTop: platTop(2), cam: camera.x };
            }""")
            arr = marks['arrows']
            on_plat = [a for a in arr if abs(a['y'] - (marks['launchTop'] - 4)) < 1.5]
            on_floor = [a for a in arr if abs(a['y'] - (marks['gy'] - 4)) < 1.5]
            xs = sorted(round(a['x']) for a in on_plat)
            check(1, 'Zip markers are >> on the launch platform at x0-110 and x0-60, not on the floor',
                  len(on_floor) == 0 and any(abs(x - (marks['x0'] - 110)) < 2 for x in xs) and any(abs(x - (marks['x0'] - 60)) < 2 for x in xs),
                  {'arrows': arr, 'x0': marks['x0'], 'launchTop': marks['launchTop'], 'gy': marks['gy']})

            # --- Slide kill reach to the arrow tip ---
            slide_reach = await pg.evaluate("""() => {
              const prep = (facing) => {
                _seedRng(1001); gameMode='folders'; selectedMaid=0; gameState='playing'; tutorialActive=false;
                resetWorld(0); setupFolder(0, null);
                fadeState.active=false; fadeState.alpha=0; folderCard=0;
                deathState.active=false; player.invulnTimer=0;
                hills=[]; tunnels=[];
                brutes=[]; flyers=[]; worms=[]; spywares=[];
                const proto = patrollers[0];
                patrollers = [];
                player.height = STAND_H;
                player.y = world.groundY - STAND_H;
                player.x = 2000;
                player.facing = facing;
                player.velX = 0; player.velY = 0; player.onGround = true;
                if (slide.active) endSlide();
                slide.cool = 0;
                return proto;
              };
              const addPat = (proto, x) => {
                const p = Object.assign({}, proto);
                p.x = x; p.y = world.groundY - p.height; p.minX = x - 5; p.maxX = x + 5; p.speed = 0;
                patrollers.push(p);
                return p;
              };
              const run = (facing, enemyLeft, sliding) => {
                const proto = prep(facing);
                const p = addPat(proto, enemyLeft);
                if (sliding) {
                  slide.active = true; slide.t = 40; slide.dir = facing; slide.spd = 0; slide.age = 0; slide.killT = 0;
                  player.height = SLIDE_H; player.y = world.groundY - SLIDE_H;
                }
                const before = patrollers.length;
                const h = player.height;
                update();
                return { killed: patrollers.length < before, h, slideH: player.height, dead: deathState.active, width: player.width, corr: corruption };
              };
              const px = 2000;
              const w = 31;
              // facing right tip at player.x + 65; old body end player.x + 31
              const rightInside = run(1, px + 60, true);
              const rightOutside = run(1, px + 68, true);
              const rightBodyGap = run(1, px + 40, true);
              const leftInside = run(-1, px - 35 - 30 + 4, true);
              const leftOutside = run(-1, px - 35 - 30 - 6, true);
              const stand = run(1, px + 40, false);
              return { rightInside, rightOutside, rightBodyGap, leftInside, leftOutside, stand, slideH: SLIDE_H };
            }""")
            check(6, 'Facing right, slide kills an enemy past the body and inside the arrow tip', slide_reach['rightInside']['killed'] and slide_reach['rightBodyGap']['killed'], slide_reach)
            check(6, 'Facing right, slide does not kill an enemy beyond the arrow tip', not slide_reach['rightOutside']['killed'], slide_reach['rightOutside'])
            check(6, 'Facing left, slide kills an enemy past the body and inside the mirrored tip', slide_reach['leftInside']['killed'], slide_reach['leftInside'])
            check(6, 'Facing left, slide does not kill an enemy beyond the mirrored tip', not slide_reach['leftOutside']['killed'], slide_reach['leftOutside'])
            check(6, 'Slide kill keeps height 44 and does not widen the standing damage box',
                  slide_reach['rightInside']['h'] == 44 and slide_reach['stand']['h'] == 73 and not slide_reach['stand']['killed'],
                  {'slide': slide_reach['rightInside'], 'stand': slide_reach['stand']})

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
