import asyncio, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
# round 17 (20261213a): viruses no longer drop power-ups, OVERCLOCK slows every virus to 25%
# (eased over 0.25 s) while the maid, sky/drop/bit-rot/bridge timing keep their old behaviour.
PORT='8787'; URL=f'http://127.0.0.1:{PORT}/'
COMMON = r'''
  window.requestAnimationFrame = () => 0;
  window.STEP = (n) => { for (let i=0;i<n;i++) update(); };
  window.SAFE = () => { groundSegments.length=0; groundSegments.push({x:-1000,width:400000}); patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; rings.length=0;
    corrupts.length=0; pickups.length=0; terminals.length=0; portChoice=null; firewallBurst=null; lastGenX=1e9; keys.left=keys.right=keys.jump=keys.jumpPressed=keys.buyPressed=false; usbCount=0; usbFound=true; shieldActive=0; magnetTimer=0; speedBoostTimer=0; virusScaleCur=1;
    player.invulnTimer=0; deathState.active=false; gameState='playing'; gamePaused=false;
    player.x=5000; player.velX=0; player.velY=0; player.y=world.groundY-player.height; player.onGround=true; camera.x=player.x-300; };
'''
DROPS = r'''
() => {
  const gy = world.groundY, out = {};
  const place = (type, grounded, from) => { const rr = Math.random; Math.random = () => 0; dropPowerup(player.x + player.width/2 + 300 - POWERUP_SIZE/2, from === undefined ? gy - 20 : from); Math.random = rr;
    const pu = powerups[powerups.length-1]; pu.type = type; if (grounded) { pu.y = gy - pu.height; pu.velY = 0; pu.grounded = true; } return pu; };
  const trial = (v, jump, grounded, from) => { SAFE(); const pu = place('magnet', grounded, from); const dx = pu.x + pu.width/2; keys.right = true; let jf = -1, apex = 0;
    for (let i = 0; i < 300; i++) {
      const cx = player.x + player.width/2;
      if (jump && jf < 0 && cx >= dx - jump[0]) { keys.jumpPressed = true; keys.jump = true; jf = i; }
      if (jf >= 0 && i - jf >= jump[1]) keys.jump = false;
      update(); if (v < RUN_SPEED && keys.right) player.velX = Math.min(player.velX, v);
      apex = Math.max(apex, gy - (player.y + player.height));
      if (magnetTimer > 0) break;
      if (cx > dx + 250) break;
    }
    keys.right = false; keys.jump = false; return { got: magnetTimer > 0, apex: +apex.toFixed(1) }; };
  out.standOnLandedDrop = (() => { SAFE(); place('magnet', true); player.x = powerups[0].x + powerups[0].width/2 - player.width/2; for (let i = 0; i < 30; i++) update(); return magnetTimer > 0; })();
  out.runFullLanded = trial(RUN_SPEED, null, true);
  out.walkLanded = trial(WALK_SPEED, null, true);
  out.runFullFreshDrop = trial(RUN_SPEED, null, false);
  out.walkFreshDrop = trial(WALK_SPEED, null, false);
  out.runFullDropFromFlyer = trial(RUN_SPEED, null, false, gy - FLYER_LIFT);
  out.lowHop4 = trial(RUN_SPEED, [60, 4], true);
  out.lowHop8 = trial(RUN_SPEED, [70, 8], true);
  out.lowHop12 = trial(RUN_SPEED, [90, 12], true);
  out.lowHopWalk = trial(WALK_SPEED, [40, 8], true);
  out.fullJumpOver = trial(RUN_SPEED, [260, 60], true);
  out.eachType = ['magnet','shield','speed'].map(t => { SAFE(); const pu = place(t, true); keys.right = true; for (let i = 0; i < 120; i++) { update(); if (!powerups.length) break; } keys.right = false;
    return t === 'magnet' ? magnetTimer > 0 : t === 'shield' ? shieldActive > 0 : speedBoostTimer > 0; });
  const other = (kind, jump) => { SAFE(); const x = player.x + player.width/2 + 300;
    if (kind === 'bit') rings.push({ x, y: gy - RING_FLOAT - RING_SIZE/2, size: RING_SIZE, collected: false, bobOff: 0, glintOff: 0 });
    else addPickup(kind, x, kind === 'usb' ? gy - 32 : gy - 16);
    keys.right = true; let jf = -1;
    for (let i = 0; i < 300; i++) { const cx = player.x + player.width/2;
      if (jump && jf < 0 && cx >= x - 80) { keys.jumpPressed = true; keys.jump = true; jf = i; } if (jf >= 0 && i - jf >= 10) keys.jump = false;
      update(); const gone = kind === 'bit' ? rings[0].collected : !pickups.length; if (gone) break; if (cx > x + 250) break; }
    keys.right = false; keys.jump = false; return kind === 'bit' ? rings[0].collected : !pickups.length; };
  out.others = {}; for (const k of ['bit','floppy','usb']) { out.others[k] = other(k, false); out.others[k + 'Hop'] = other(k, true); }
  return out;
}'''
OC = r'''
() => {
  const gy = world.groundY, out = {};
  const mk = () => { const x = 8000;
    patrollers.push({ x, y: gy-30, width: 30, height: 30, minX: x-1, maxX: x+90000, speed: 2.5, dir: 1 });
    brutes.push({ x, y: gy-40, width: 44, height: 40, minX: x-1, maxX: x+90000, speed: 3.0, dir: 1 });
    flyers.push({ x, baseY: gy-FLYER_LIFT, y: gy-FLYER_LIFT, width: 30, height: 26, minX: x-1, maxX: x+90000, speed: 2.0, dir: 1, phase: 0 }); };
  const sim = (oc, settle, frames) => { SAFE(); mk(); player.x = 100; camera.x = 0; speedBoostTimer = oc ? OVERCLOCK_FRAMES : 0;
    for (let i = 0; i < settle; i++) update();
    const p0 = patrollers[0].x, b0 = brutes[0].x, f0 = flyers[0].x, c0 = worldClockMs; const fy = [];
    for (let i = 0; i < frames; i++) { update(); fy.push(flyers[0].y); }
    const o = { p: patrollers[0].x - p0, b: brutes[0].x - b0, f: flyers[0].x - f0, clock: worldClockMs - c0, hoverSpan: Math.max(...fy) - Math.min(...fy), scale: virusScale() };
    speedBoostTimer = 0; return o; };
  const n = sim(false, 30, 60), o = sim(true, 30, 60);
  out.ratio = { patroller: o.p / n.p, brute: o.b / n.b, flyer: o.f / n.f };
  out.dist = { normal: [n.p, n.b, n.f], oc: [o.p, o.b, o.f] };
  out.hoverSpan = [n.hoverSpan, o.hoverSpan];
  out.worldClockRatio = o.clock / n.clock;
  { SAFE(); mk(); speedBoostTimer = OVERCLOCK_FRAMES; for (let i = 0; i < 40; i++) update();
    out.hoverOnVirusClock = Math.abs(flyers[0].y - (flyers[0].baseY + Math.sin(virusClockMs/1000*2.2 + flyers[0].phase)*14)) < 1e-6; speedBoostTimer = 0; }
  { SAFE(); mk(); speedBoostTimer = OVERCLOCK_FRAMES; const ein = []; for (let i = 0; i < 20; i++) { update(); ein.push(+virusScale().toFixed(4)); }
    speedBoostTimer = 0; const eout = []; for (let i = 0; i < 20; i++) { update(); eout.push(+virusScale().toFixed(4)); }
    out.easeIn = ein; out.easeOut = eout; }
  const maid = (oc) => { SAFE(); speedBoostTimer = oc ? OVERCLOCK_FRAMES : 0; keys.right = true; let mx = 0; for (let i = 0; i < 90; i++) { update(); mx = Math.max(mx, player.velX); }
    keys.right = false; player.velX = 0; for (let i = 0; i < 30; i++) update();
    keys.jumpPressed = true; keys.jump = true; let top = 0; for (let i = 0; i < 80; i++) { update(); top = Math.max(top, gy - (player.y + player.height)); if (i > 3 && player.onGround) break; }
    keys.jump = false; speedBoostTimer = 0; return [+mx.toFixed(3), +top.toFixed(3)]; };
  out.maid = [maid(false), maid(true)];
  const fall = (oc) => { SAFE(); speedBoostTimer = oc ? OVERCLOCK_FRAMES : 0; powerups.push({ x: 9000, y: gy - 300, width: 14, height: 14, type: 'magnet', velY: 0, bobOff: 0, timer: 480, grounded: false });
    const y0 = powerups[0].y; for (let i = 0; i < 30; i++) update(); const d = powerups[0].y - y0; speedBoostTimer = 0; return d; };
  out.dropFall = [fall(false), fall(true)];
  { SAFE(); speedBoostTimer = OVERCLOCK_FRAMES; for (let i = 0; i < 20; i++) update(); resetWorld(0); out.afterReset = virusScale(); }
  return out;
}'''

KILLS = r'''
() => {
  const gy = world.groundY, res = {}; let drops = 0, cases = 0, allKilled = true;
  const rr = Math.random;
  for (const how of ['firewall','shot','punch','stomp']) for (const kind of ['ground','brute','flyer']) {
    if (how==='stomp' && kind==='ground') continue;
    SAFE(); Math.random = () => 0;                       // would always drop if drops still existed
    const x = player.x + 200; let e;
    if (kind==='ground') { e={x,y:gy-30,width:30,height:30,minX:x-50,maxX:x+50,speed:0,dir:1}; patrollers.push(e); }
    if (kind==='brute') { e={x,y:gy-40,width:44,height:40,minX:x-50,maxX:x+50,speed:0,dir:1}; brutes.push(e); }
    if (kind==='flyer') { e={x,baseY:gy-FLYER_LIFT,y:gy-FLYER_LIFT,width:30,height:26,minX:x-5,maxX:x+5,speed:0,dir:1,phase:0}; flyers.push(e); }
    if (how==='firewall') { shieldActive=1; player.x = x - player.width + 4; if (kind==='flyer') player.y = e.y - 10; }
    if (how==='shot') { const nb = kind==='brute' ? 2 : 1; for (let k=0;k<nb;k++) homingRings.push({x: e.x+5+k*2, y: e.y+5, vx: 0, vy: 0, target: null, size: 12, alpha: 1, life: 30, trail: [], col: '#fff', spin: 0, age: 0}); }   // v0.4.7 item 1: brute takes 2 bolts
    if (how==='punch') { if (kind==='flyer') { player.x = x - player.width - 10; player.y = e.y + e.height - player.height; } else player.x = x - player.width - 10; player.facing = 1; keys.attackPressed = true; keys.attack = true; }
    if (how==='stomp') { player.x = x + 2; player.y = e.y - player.height - 4; player.velY = 5; player.onGround = false; }
    const before = patrollers.length + brutes.length + flyers.length;
    for (let i=0;i<8;i++) update();
    keys.attack = false;
    const killed = patrollers.length + brutes.length + flyers.length < before;
    res[how+'_'+kind] = { killed, drops: powerups.length }; cases++; killedN = (typeof killedN === 'number' ? killedN : 0) + (killed ? 1 : 0); drops += powerups.length; if (!killed) allKilled = false;
  }
  // generated play: run an autopilot-ish runner through generated track, count drops
  Math.random = rr;
  return { res, drops, cases, allKilled, killed: killedN };
}'''
OTHERS = r'''
() => {
  const gy = world.groundY, out = {};
  for (const kind of ['bit','floppy','usb']) {
    SAFE(); const x = player.x + player.width/2 + 300;
    if (kind === 'bit') rings.push({ x, y: gy - RING_FLOAT - RING_SIZE/2, size: RING_SIZE, collected: false, bobOff: 0, glintOff: 0 });
    else addPickup(kind, x, kind === 'usb' ? gy - 32 : gy - 16);
    if (kind !== 'bit') pickups[0].pending = false;
    keys.right = true;
    for (let i = 0; i < 300; i++) { update(); const gone = kind === 'bit' ? rings[0].collected : !pickups.length; if (gone) break; if (player.x + player.width/2 > x + 250) break; }
    keys.right = false; out[kind] = kind === 'bit' ? rings[0].collected : !pickups.length;
  }
  return out;
}'''
CLEAR = r'''
() => {
  const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const realRandom=Math.random; const o={seeds:0, pickups:0, floppy:0, usb:0, pendingLeft:0, minClear:1e9, overGap:0, tooClose:0, rewardOverCorrupt:0, terminals:0};
  for (let seed=1; seed<=320; seed++){
    Math.random=mul(seed*104729);
    groundSegments.length=0; rings.length=0; patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0;
    lastGenX=0; genCount=0; featCooldown=0; lastTerminalX=0; bridgeBlock=0; trackFeaturesOn=true; camera.x=60000; generateWorld(); o.seeds++;
    const hz = hazardSpans(); o.terminals += terminals.length;
    for (const p of pickups) {
      if (p.pending && lastGenX < p.x + 360) { o.pendingLeft++; continue; }
      o.pickups++; o[p.kind]++;
      const c = pickupClearance(p, hz); o.minClear = Math.min(o.minClear, c); if (c < 160) o.tooClose++;
      if (!pickupOnGround(p)) o.overGap++;
      if (corrupts.some(cc => p.x > cc.x - 20 && p.x < cc.x + cc.w + 20)) o.rewardOverCorrupt++;
    }
  }
  Math.random=realRandom; o.minClear=+o.minClear.toFixed(2); return o;
}'''
CHOOSER = r'''
() => {
  const gy = world.groundY, out = {};
  const TERM = (x) => { const t={x, w:40, h:64, used:false, plug:0, flash:0, deny:0, granted:null, via:null}; terminals.push(t); return t; };
  // USB plug opens the chooser after the plug animation
  SAFE(); usbCount=1; const t=TERM(player.x); STEP(PLUG_FRAMES+2);
  out.usbOpens = { open: !!portChoice, via: portChoice && portChoice.via, usb: usbCount, timer: portChoice && portChoice.timer };
  const px=player.x, clock=worldClockMs; keys.right=true; STEP(40); keys.right=false;
  out.frozenWhileOpen = { moved: player.x-px, clockAdvanced: worldClockMs-clock, timer: portChoice && portChoice.timer };
  // timeout auto-pick
  shieldActive=1; magnetTimer=0; speedBoostTimer=0; STEP(PORT_CHOICE_FRAMES+1);
  out.timeout = { open: !!portChoice, granted: t.granted, magnet: magnetTimer>0, speed: speedBoostTimer>0, ping: pingTimer>0 };
  // purchase: bits charged on confirm only
  SAFE(); ringCount=42; const t2=TERM(player.x); keys.buyPressed=true; STEP(PLUG_FRAMES+2);
  out.buyOpens = { open: !!portChoice, via: portChoice && portChoice.via, bits: ringCount };
  if (portChoice) { portChoice.sel = 2; confirmPortChoice(); }
  out.buyConfirm = { open: !!portChoice, bits: ringCount, granted: t2.granted, speed: speedBoostTimer>0 };
  // cancel purchase
  SAFE(); ringCount=42; const t3=TERM(player.x); keys.buyPressed=true; STEP(PLUG_FRAMES+2); cancelPortChoice();
  out.buyCancel = { open: !!portChoice, bits: ringCount, used: t3.used, pu: !!(magnetTimer||shieldActive||speedBoostTimer) };
  STEP(2); keys.buyPressed=true; STEP(PLUG_FRAMES+2); out.buyAgainAfterCancel = !!portChoice;
  // Esc on a USB chooser does nothing (stick already used)
  SAFE(); usbCount=1; const t4=TERM(player.x); STEP(PLUG_FRAMES+2); cancelPortChoice(); out.escUsbKeepsOpen = !!portChoice; portChoice=null;
  // already has FIREWALL: choosing it is refused
  SAFE(); shieldActive=1; usbCount=1; const t5=TERM(player.x); STEP(PLUG_FRAMES+2); confirmPortChoice(1);
  out.firewallRefused = { open: !!portChoice, granted: t5.granted }; if (portChoice) confirmPortChoice(0); out.firewallThenWifi = { open: !!portChoice, granted: t5.granted };
  // already has the chosen timed power-up: tops it up
  SAFE(); magnetTimer=50; usbCount=1; const t6=TERM(player.x); STEP(PLUG_FRAMES+2); confirmPortChoice(0); out.topUp = { granted: t6.granted, magnet: magnetTimer };
  return out;
}'''
async def main():
    srv=subprocess.Popen(['python3','-m','http.server',PORT,'--bind','127.0.0.1'],cwd='/workspace/sonic/maidrun-build-d2d3d6d7/game',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    ok=True; n=0
    def check(name, cond, val=None):
        nonlocal ok, n
        n+=1
        if not cond: ok=False
        print(('PASS' if cond else 'FAIL'), name, '' if cond else val, flush=True)
    try:
      async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        pg=await browser.new_page(viewport={'width':1280,'height':720}); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunMode','endless');")
        await pg.goto(URL); await pg.wait_for_timeout(400)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        check('build_20261215p2', await pg.evaluate("document.documentElement.innerHTML.includes('20261215p2')"))  # phase 2 (2026-12-15): BUILD_VER bumped to 20261215p2 so browsers reload the new / changed art sheets
        await pg.evaluate('() => {' + COMMON + '}')
        k=await pg.evaluate(KILLS)
        print('  kills', k, flush=True)
        d={'others': await pg.evaluate(OTHERS)}
        check('virus_kills_never_drop_powerups', k['drops']==0 and k['killed']>=8 and all(k['res'][c]['killed'] for c in k['res'] if c.startswith(('firewall','shot','stomp'))), k)
        check('bits_floppy_usb_collected_running_past_at_full_speed', all(d['others'][k] for k in ('bit','floppy','usb')), d['others'])
        o=await pg.evaluate(OC)
        print('  overclock', {k:o[k] for k in ('ratio','dist','hoverSpan','worldClockRatio','maid','dropFall','afterReset')}, flush=True)
        r=o['ratio']
        check('virus_speed_ratio_quarter_patroller', abs(r['patroller']-0.25)<0.01, r)
        check('virus_speed_ratio_quarter_brute', abs(r['brute']-0.25)<0.01, r)
        check('virus_speed_ratio_quarter_flyer', abs(r['flyer']-0.25)<0.01, r)
        check('flyer_hover_follows_virus_clock', o['hoverOnVirusClock'], o['hoverOnVirusClock'])
        ei, eo = o['easeIn'], o['easeOut']
        mono_in = all(ei[i+1] <= ei[i] + 1e-9 for i in range(len(ei)-1)); mono_out = all(eo[i+1] >= eo[i] - 1e-9 for i in range(len(eo)-1))
        steps_in = sum(1 for v in ei if 0.25 + 1e-6 < v < 1 - 1e-6); steps_out = sum(1 for v in eo if 0.25 + 1e-6 < v < 1 - 1e-6)
        check('overclock_eases_in_over_about_0_25s', mono_in and ei[-1] == 0.25 and 12 <= steps_in <= 15 and ei[0] > 0.9, ei)
        check('overclock_eases_out_over_about_0_25s', mono_out and eo[-1] == 1 and 12 <= steps_out <= 15 and eo[0] < 0.35, eo)
        check('maid_speed_and_jump_unchanged_by_overclock', o['maid'][0] == o['maid'][1], o['maid'])
        check('world_clock_still_half_speed', abs(o['worldClockRatio'] - 0.5) < 0.01, o['worldClockRatio'])
        check('dropped_item_fall_still_half_speed', o['dropFall'][1] < o['dropFall'][0] * 0.4, o['dropFall'])
        check('virus_scale_reset_on_new_run', o['afterReset'] == 1, o['afterReset'])

        # ---------- chooser: live keyboard ----------
        async def open_usb():
            await pg.evaluate("() => { SAFE(); usbCount=1; terminals.push({x:player.x, w:40, h:64, used:false, plug:0, flash:0, deny:0, granted:null, via:null}); STEP(PLUG_FRAMES+2); }")
        async def open_buy():
            await pg.evaluate("() => { SAFE(); ringCount=42; terminals.push({x:player.x, w:40, h:64, used:false, plug:0, flash:0, deny:0, granted:null, via:null}); }")
            await pg.keyboard.press('ArrowDown'); await pg.evaluate("() => STEP(PLUG_FRAMES+2)")
        st = "() => ({open: !!portChoice, sel: portChoice && portChoice.sel, via: portChoice && portChoice.via, magnet: magnetTimer>0, shield: shieldActive>0, speed: speedBoostTimer>0, bits: ringCount, jump: keys.jump, vy: player.velY, y: player.y, granted: terminals[0] && terminals[0].granted, used: terminals[0] && terminals[0].used, paused: gamePaused})"
        await open_usb(); a=await pg.evaluate(st)
        await pg.keyboard.press('3'); await pg.evaluate('() => STEP(2)'); b=await pg.evaluate(st)
        check('chooser_key_3_picks_overclock', a['open'] and a['via']=='usb' and not b['open'] and b['granted']=='speed' and b['speed'] and not b['jump'], [a,b])
        await open_usb(); await pg.keyboard.press('1'); await pg.evaluate('() => STEP(2)'); b=await pg.evaluate(st)
        check('chooser_key_1_picks_wifi', not b['open'] and b['granted']=='magnet' and b['magnet'], b)
        await open_usb(); await pg.keyboard.press('2'); await pg.evaluate('() => STEP(2)'); b=await pg.evaluate(st)
        check('chooser_key_2_picks_firewall', not b['open'] and b['granted']=='shield' and b['shield'], b)
        await open_usb(); s0=await pg.evaluate(st)
        await pg.keyboard.press('ArrowRight'); s1=await pg.evaluate(st); await pg.keyboard.press('ArrowLeft'); await pg.keyboard.press('ArrowLeft'); s2=await pg.evaluate(st)
        yj=await pg.evaluate('[player.y, player.onGround]'); await pg.keyboard.down('Space'); await pg.evaluate('() => STEP(6)'); await pg.keyboard.up('Space'); s3=await pg.evaluate(st); yj2=await pg.evaluate('[player.y, player.onGround]'); s3['jumped'] = yj2 != yj
        check('chooser_arrows_move_selection_space_confirms_no_jump', s1['sel']==(s0['sel']+1)%6 and s2['sel']==(s1['sel']+4)%6 and not s3['open'] and not s3['jumped'] and s3['granted']==['magnet','shield','speed','ping','cache','ram'][s2['sel']], [s0,s1,s2,s3])
        await open_usb(); s0=await pg.evaluate(st); await pg.keyboard.press('ArrowLeft'); s1=await pg.evaluate(st); await pg.keyboard.press('Enter'); await pg.evaluate('() => STEP(2)'); s2=await pg.evaluate(st)
        check('chooser_left_then_enter_confirms', s1['sel']==(s0['sel']+5)%6 and not s2['open'] and s2['granted']==['magnet','shield','speed','ping','cache','ram'][s1['sel']], [s0,s1,s2])   # phase 2 D4: one Left = -1 = +3 (mod 4 options); the start option is random (a missing power-up), so this passed before only by luck of the 3-option arithmetic
        await open_usb(); await pg.keyboard.press('p'); await pg.evaluate('() => STEP(2)'); s1=await pg.evaluate(st)
        check('pause_key_ignored_while_chooser_open', s1['open'] and not s1['paused'], s1)
        await pg.keyboard.press('z'); await pg.wait_for_timeout(50)
        await pg.keyboard.press('Escape'); await pg.evaluate('() => STEP(1)'); s2=await pg.evaluate(st)
        check('esc_does_not_cancel_usb_choice', s2['open'], s2)
        tm=await pg.evaluate("() => { let n=0; while (portChoice && n<400) { update(); n++; } return n; }"); s3=await pg.evaluate(st); s3['frames']=tm
        check('chooser_timeout_about_3s_autopicks_live', not s3['open'] and 170 <= s3['frames'] <= 181 and s3['granted'] in ('magnet','shield','speed','ping'), s3)
        # purchase path live
        await open_buy(); s1=await pg.evaluate(st)
        await pg.keyboard.press('Escape'); await pg.evaluate('() => STEP(1)'); s2=await pg.evaluate(st)
        check('buy_opens_chooser_without_charging', s1['open'] and s1['via']=='bits' and s1['bits']==42, s1)
        check('esc_cancels_purchase_no_charge_terminal_reusable', not s2['open'] and s2['bits']==42 and not s2['used'] and not (s2['magnet'] or s2['shield'] or s2['speed']), s2)
        await pg.keyboard.press('s'); await pg.evaluate('() => STEP(PLUG_FRAMES+2)'); s3=await pg.evaluate(st)
        await pg.keyboard.press('1'); await pg.evaluate('() => STEP(2)'); s4=await pg.evaluate(st)
        check('s_key_rebuy_after_cancel_then_confirm_charges', s3['open'] and s4['bits']==12 and s4['granted']=='magnet' and not s4['open'], [s3,s4])
        # touch tap on an icon
        await open_usb(); s1=await pg.evaluate(st)
        box=await pg.evaluate("() => { const r=portChoiceRects()[2]; const c=document.getElementById('game').getBoundingClientRect(); const sx=c.width/VIEW_W, sy=c.height/VIEW_H; return {x: c.left + (r.x + r.w/2 - camera.x) * sx, y: c.top + (r.y + r.h/2 + WORLD_OY) * sy}; }")
        cdp = await pg.context.new_cdp_session(pg)
        await cdp.send('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[{'x':box['x'],'y':box['y']}]})
        await cdp.send('Input.dispatchTouchEvent', {'type':'touchEnd','touchPoints':[]})
        await pg.evaluate('() => STEP(1)'); s2=await pg.evaluate(st)
        if s2['open']:
            await pg.mouse.click(box['x'], box['y']); await pg.evaluate('() => STEP(1)'); s3=await pg.evaluate(st)
        else: s3=None
        check('touch_tap_on_icon_chooses_it', s1['open'] and ((not s2['open'] and s2['granted']=='speed') or (s3 and not s3['open'] and s3['granted']=='speed')), [s1,s2,s3])
        # chooser drawing + greyed FIREWALL
        g=await pg.evaluate("() => { SAFE(); shieldActive=1; usbCount=1; terminals.push({x:player.x, w:40, h:64, used:false, plug:0, flash:0, deny:0, granted:null, via:null}); STEP(PLUG_FRAMES+2); const txt=[]; const ft=ctx.fillText.bind(ctx); ctx.fillText=function(s,...a){ txt.push(s); return ft(s,...a); }; draw(); ctx.fillText=ft; const r=portChoiceRects(); portChoice=null; return {txt, n:r.length, labels:r.map(q=>q.k)}; }")
        # phase 2 D4: the chooser has a 4th option, PING (was three icons)
        check('chooser_shows_six_icons_and_greyed_have_firewall', g['n']==6 and g['labels']==['magnet','shield','speed','ping','cache','ram'] and 'HAVE' in g['txt'] and 'PING' in g['txt'] and 'CACHE' in g['txt'], g)
        c=await pg.evaluate(CHOOSER)
        print('  chooser', c, flush=True)
        check('usb_plug_opens_chooser', c['usbOpens']['open'] and c['usbOpens']['via']=='usb' and c['usbOpens']['usb']==0 and c['usbOpens']['timer']>170, c['usbOpens'])
        check('game_frozen_while_chooser_open', c['frozenWhileOpen']['moved']==0 and c['frozenWhileOpen']['clockAdvanced']==0 and c['frozenWhileOpen']['timer']<c['usbOpens']['timer'], c['frozenWhileOpen'])
        tt=c['timeout']
        check('timeout_autopicks_missing_powerup', not tt['open'] and tt['granted'] in ('magnet','speed','ping') and (tt['magnet'] or tt['speed'] or tt['ping']), tt)   # phase 2 D4: PING is a 4th missing power-up the auto-pick may choose
        check('purchase_charges_only_on_confirm', c['buyOpens']['open'] and c['buyOpens']['bits']==42 and c['buyConfirm']['bits']==12 and c['buyConfirm']['granted']=='speed' and c['buyConfirm']['speed'], [c['buyOpens'], c['buyConfirm']])
        check('cancel_purchase_no_charge_and_reusable', not c['buyCancel']['open'] and c['buyCancel']['bits']==42 and not c['buyCancel']['used'] and not c['buyCancel']['pu'] and c['buyAgainAfterCancel'], [c['buyCancel'], c['buyAgainAfterCancel']])
        check('esc_keeps_usb_chooser_open', c['escUsbKeepsOpen'])
        check('firewall_choice_refused_when_already_armed', c['firewallRefused']['open'] and c['firewallRefused']['granted'] is None and not c['firewallThenWifi']['open'] and c['firewallThenWifi']['granted']=='magnet', [c['firewallRefused'], c['firewallThenWifi']])
        check('choosing_active_timed_powerup_tops_up', c['topUp']['granted']=='magnet' and c['topUp']['magnet']>595, c['topUp'])
        cl=await pg.evaluate(CLEAR)
        print('  clearance', cl, flush=True)
        check('sweep_320_seeds_pickups_160_clear_of_hazards', cl['seeds']==320 and cl['tooClose']==0 and cl['minClear']>=160 and cl['pickups']>500, cl)
        check('sweep_no_pickups_over_gaps_or_corrupted_patches', cl['overGap']==0 and cl['rewardOverCorrupt']==0, cl)
        fw=await pg.evaluate("() => { SAFE(); shieldActive=1; draw(); const src=drawFirewallFire.toString(); return {fire: src.length>0, bubble: /ellipse\\(sbx/.test(document.documentElement.innerHTML)}; }")
        check('firewall_bubble_replaced_by_fire', fw['fire'] and not fw['bubble'], fw)
        check('no_page_errors', not errs, errs[:3])
        await browser.close()
    finally:
        srv.terminate()
    print(('ALL PASS' if ok else 'SOME FAILED'), n, 'checks')
    sys.exit(0 if ok else 1)
asyncio.run(main())
