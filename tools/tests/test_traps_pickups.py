import asyncio, json, subprocess, sys, time
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
# round 16 (20261212c): floppy / USB pickups, USB port terminals (inventory, auto-plug, buy with bits), corrupted-data traps,
# bit-rot tiles, packet-loss bridges, OVERCLOCK timer scaling, and a 320-seed generator fairness sweep + an autopilot run.
PORT='8783'; URL=f'http://127.0.0.1:{PORT}/'
COMMON = r'''
  window.__gy = world.groundY;
  window.SAFE = (segs) => { groundSegments.length=0; for (const s of (segs||[{x:-1000,width:200000}])) groundSegments.push(s);
    patrollers.length=0; brutes.length=0; flyers.length=0; if(typeof worms!=='undefined')worms.length=0; if(typeof spywares!=='undefined')spywares.length=0; if(typeof fans!=='undefined')fans.length=0; if(typeof ducts!=='undefined')ducts.length=0; if(typeof cfiles!=='undefined')cfiles.length=0; powerups.length=0; rings.length=0; scatterRings && (scatterRings.length=0);
    corrupts.length=0; pickups.length=0; terminals.length=0; scorePopups.length=0; lastGenX=1e9;
    keys.left=keys.right=keys.jump=keys.jumpPressed=keys.buyPressed=false; shieldActive=0; magnetTimer=0; speedBoostTimer=0; usbCount=0; usbFound=true;   /* D6: these scenarios hand-place terminals, i.e. a USB has been found */
    player.invulnTimer=0; player.hurtTimer=0; hitStop=0; deathState.active=false; gameState='playing';
    player.velX=0; player.velY=0; player.x=5000; player.y=world.groundY-player.height; player.onGround=true; camera.x=player.x-300; };
  window.CX = () => player.x + player.width/2;
  window.STEP = (n) => { for (let i=0;i<n;i++) update(); };
  window.TERM = (x) => { const t={x, w:40, h:64, used:false, plug:0, flash:0, deny:0, granted:null, via:null}; terminals.push(t); return t; };
  window.ACTIVE = (t) => t==='magnet' ? magnetTimer>0 : t==='shield' ? shieldActive>0 : t==='ping' ? pingTimer>0 : speedBoostTimer>0;   // phase 2 D4: PING can be the auto-picked option
'''
UNIT = r'''
() => {
  const out = {}; const gy = world.groundY;
  // ---- floppy grants its power-up directly ----
  out.floppy = {};
  for (const t of ['magnet','shield','speed']) { SAFE(); addPickup('floppy', CX(), gy-16); pickups[0].type=t; STEP(1); out.floppy[t] = pickups.length===0 && ACTIVE(t) && usbCount===0; }
  // floppy label uses the power-up's HUD colour (spy the draw)
  { SAFE(); const cols=[]; const of=ctx.fillRect.bind(ctx); ctx.fillRect=function(...a){ cols.push(ctx.fillStyle); return of(...a); };
    for (const t of ['magnet','shield','speed']) drawFloppy(100,100,t); ctx.fillRect=of;
    out.floppyColours = ['magnet','shield','speed'].every(t => cols.includes(PU_INFO[t].col.toLowerCase()) || cols.includes(PU_INFO[t].col)); }
  // ---- USB sticks go into the inventory (max 3); a 4th = +50 score ----
  { SAFE(); const r=[]; for (let i=0;i<4;i++){ const s0=score; addPickup('usb', CX(), gy-32); STEP(1); r.push([usbCount, score-s0, pickups.length]); }
    out.usb = r; out.usbNoPowerup = !magnetTimer && !shieldActive && !speedBoostTimer; }
  // ---- WI-FI pulls pickups ----
  { SAFE(); magnetTimer=WIFI_FRAMES; addPickup('usb', CX()+130, gy-40); let n=0; while (pickups.length && n<60) { STEP(1); n++; } out.wifiPull = {got: pickups.length===0, frames:n, usb:usbCount};
    SAFE(); addPickup('usb', CX()+130, gy-40); STEP(60); out.noWifiNoPull = pickups.length===1 && Math.abs(pickups[0].x-(CX()+130))<1; }
  // ---- corrupted data ----
  { SAFE(); corrupts.push({x:player.x-10, w:60, seed:1}); STEP(1); out.corruptKills = deathState.active;
    SAFE(); shieldActive=1; corrupts.push({x:player.x-10, w:60, seed:1}); STEP(1); out.corruptFirewall = {alive:!deathState.active, shield:shieldActive, invuln:player.invulnTimer, grace:GRACE_FRAMES};
    STEP(30); out.corruptGraceHolds = !deathState.active;
    STEP(40); out.corruptAfterGraceKills = deathState.active;
    SAFE(); corrupts.push({x:player.x-10, w:60, seed:1}); player.y=gy-player.height-40; player.onGround=false; player.velY=0; STEP(1); out.corruptAirSafe = !deathState.active;
    SAFE(); corrupts.push({x:player.x-10, w:60, seed:1}); player.y=gy-player.height-30; player.onGround=false; player.velY=6; STEP(20); out.corruptStompKills = deathState.active;
    // a short hop clears the widest patch at walking speed and at full speed (real update)
    const hop = (v) => { SAFE(); const cx0=CX(); corrupts.push({x:cx0+60, w:CORRUPT_MAX_W, seed:3}); player.velX=v; keys.right=true; let j=false;
      for (let i=0;i<200;i++){ if(v<=WALK_SPEED) player.velX=Math.min(player.velX, v); if(!j && CX()+player.velX>=cx0+60-22){ keys.jumpPressed=true; keys.jump=true; j=true; } else keys.jump=false; update(); if(deathState.active) break; if (CX()>cx0+60+CORRUPT_MAX_W+60 && player.onGround) break; }
      keys.right=false; return !deathState.active && CX()>cx0+60+CORRUPT_MAX_W; };
    out.corruptHopWalk = hop(WALK_SPEED); out.corruptHopRun = hop(RUN_SPEED);
  }
  // ---- bit rot ----
  const rotSegs = () => [{x:-1000,width:6000},{x:5000,width:ROT_TILE,rot:{t:-1,gone:false}},{x:5060,width:ROT_TILE,rot:{t:-1,gone:false}},{x:5120,width:ROT_TILE,rot:{t:-1,gone:false}},{x:5180,width:5000}];
  const rotTiming = (oc) => { SAFE(rotSegs()); if (oc) speedBoostTimer=OVERCLOCK_FRAMES; player.x=5030-player.width/2; const tile=groundSegments[1]; let gone=-1;
    for (let i=1;i<=200;i++){ update(); if (tile.rot.gone && gone<0) { gone=i; break; } } let fell=false;
    for (let i=0;i<60;i++){ update(); if (player.y+player.height>gy+20 || deathState.active) { fell=true; break; } }
    return {gone, fell, neighbourIntact: !groundSegments[2].rot.gone && groundSegments[2].rot.t<0}; };
  out.rot = rotTiming(false); out.rotOverclock = rotTiming(true);
  { SAFE(rotSegs()); player.x=4800; player.velX=WALK_SPEED; keys.right=true; for (let i=0;i<120;i++){ player.velX=Math.min(player.velX,WALK_SPEED); update(); } keys.right=false;
    out.rotWalkAcross = {alive:!deathState.active, onTail: CX()>5180 && player.onGround, crumbled: groundSegments.slice(1,4).filter(s=>s.rot.gone).length}; }   // all 3 crumble, but only after she has passed
  // ---- packet-loss bridge ----
  const brSegs = (w) => [{x:-1000,width:6000},{x:5000,width:w,bridge:{phase:0}},{x:5000+w,width:5000}];
  { SAFE(brSegs(200)); const b=groundSegments[1]; player.x=3000; const seq=[]; for (let i=0;i<2*BRIDGE_PERIOD;i++){ update(); seq.push(bridgeState(b)); }
    const cnt=s=>seq.slice(0,BRIDGE_PERIOD).filter(x=>x===s).length; let trans=[]; for (let i=1;i<seq.length;i++) if(seq[i]!==seq[i-1]) trans.push(seq[i-1]+'>'+seq[i]);
    out.bridgeCycle = {solid:cnt('solid'), warn:cnt('warn'), gone:cnt('gone'), trans:[...new Set(trans)]};
    SAFE(brSegs(200)); speedBoostTimer=OVERCLOCK_FRAMES; const b2=groundSegments[1]; player.x=3000; const s2=[]; for (let i=0;i<2*BRIDGE_PERIOD;i++){ update(); s2.push(bridgeState(b2)); }
    out.bridgeOverclock = {solid:s2.filter(x=>x==='solid').length, warn:s2.filter(x=>x==='warn').length, gone:s2.filter(x=>x==='gone').length}; }
  { // standing on it when it drops = falls into the pit, even with a FIREWALL (pits always kill)
    SAFE(brSegs(200)); shieldActive=1; const b=groundSegments[1]; player.x=5100-player.width/2; let n=0; while (bridgeState(b)!=='gone' && n<200) { update(); n++; }
    let dead=false; for (let i=0;i<120;i++){ update(); if (deathState.active){ dead=true; break; } } out.bridgeDropPitKills = dead; }
  { // crossable on foot at walking speed when she steps on at the start of the solid window, and jumpable at any phase
    const cross = (phaseStart, jump, speed) => { SAFE(brSegs(200)); const b=groundSegments[1]; const cur=(worldClockMs/(1000/60))%BRIDGE_PERIOD;
      b.bridge.phase=((phaseStart-cur)%BRIDGE_PERIOD+BRIDGE_PERIOD)%BRIDGE_PERIOD; player.x=5000-player.width/2; player.velX=speed; keys.right=true; let j=false;
      for (let i=0;i<300;i++){ player.velX=Math.min(player.velX,speed); if (jump && !j && CX()+player.velX>=5000){ keys.jumpPressed=true; keys.jump=true; j=true; } update(); if (deathState.active || player.y>gy+50) break; if (CX()>5260 && player.onGround) break; }
      keys.right=false; keys.jump=false; return !deathState.active && player.y<gy && CX()>5200; };
    out.bridgeWalkFromSolidStart = cross(0,false,WALK_SPEED);
    const lastSafe = BRIDGE_SOLID + BRIDGE_WARN - Math.ceil((200 + player.width) / WALK_SPEED);
    out.bridgeWalkWindow = {lastSafe, ok: [0, 20, 40, Math.max(0,lastSafe-2)].every(p=>cross(p,false,WALK_SPEED))};
    let jumpAll=true; for (let p=0;p<BRIDGE_PERIOD;p+=5) if(!cross(p,true,RUN_SPEED)) jumpAll=false; out.bridgeJumpAnyPhase = jumpAll;
    let jumpWalk=true; for (let p=0;p<BRIDGE_PERIOD;p+=10) if(!cross(p,true,WALK_SPEED+1)) jumpWalk=false; out.bridgeJumpAnyPhaseSlow = jumpWalk;
    out.bridgeGoneFalls = !cross(BRIDGE_SOLID+BRIDGE_WARN, false, WALK_SPEED);
  }
  // ---- USB port terminals ----
  { SAFE(); usbCount=2; const t=TERM(player.x); STEP(1); const a={usb:usbCount, used:t.used, via:t.via, plug:t.plug}; STEP(PLUG_FRAMES); a.chooser=!!portChoice; STEP(PORT_CHOICE_FRAMES + 1); a.granted=t.granted; a.active=t.granted && ACTIVE(t.granted);
    STEP(30); a.usbAfter=usbCount; out.autoPlug=a; }
  { SAFE(); ringCount=42; const t=TERM(player.x); keys.buyPressed=true; STEP(1); const a={bits:ringCount, used:t.used, via:t.via}; STEP(PLUG_FRAMES); a.chooser=!!portChoice; a.bitsWhileChoosing=ringCount; STEP(PORT_CHOICE_FRAMES + 1); a.bits=ringCount; a.granted=t.granted; a.active=t.granted && ACTIVE(t.granted);
    keys.buyPressed=true; STEP(1); a.bitsAfterSecondPress=ringCount; out.buyEnough=a; }
  { SAFE(); ringCount=12; const t=TERM(player.x); keys.buyPressed=true; STEP(1); out.buyNotEnough={bits:ringCount, used:t.used, deny:t.deny, pu:!!(magnetTimer||shieldActive||speedBoostTimer)}; }
  { SAFE(); ringCount=42; const t=TERM(player.x+400); keys.buyPressed=true; STEP(1); out.buyAway={bits:ringCount, used:t.used, cleared:!keys.buyPressed}; }
  { SAFE(); ringCount=42; TERM(player.x); STEP(5); out.noAutoBuy = ringCount===42 && !terminals[0].used; }
  { SAFE(); if(typeof cacheState!=='undefined')cacheState='empty'; shieldActive=1; magnetTimer=100; pingTimer=PING_FRAMES; let ok=true; for(let i=0;i<50;i++) if(portPowerupChoice()!=='speed') ok=false; out.choiceMissing=ok;
    pingTimer=0;
    SAFE(); if(typeof cacheState!=='undefined')cacheState='empty'; const seen=new Set(); for(let i=0;i<200;i++) seen.add(portPowerupChoice()); out.choiceNone=[...seen].sort().join(',');
    SAFE(); if(typeof cacheState!=='undefined')cacheState='empty'; shieldActive=1; magnetTimer=100; speedBoostTimer=400; pingTimer=PING_FRAMES; out.choiceAllLowest=portPowerupChoice();
    SAFE(); if(typeof cacheState!=='undefined')cacheState='empty'; shieldActive=1; magnetTimer=590; speedBoostTimer=40; pingTimer=PING_FRAMES; out.choiceAllLowest2=portPowerupChoice(); pingTimer=0; }
  { // price label: gold when affordable, grey when not; PLUG USB when carrying one; HUD inventory slots
    const labels=(setup)=>{ SAFE(); setup(); TERM(player.x+200); const r=[]; const ft=ctx.fillText.bind(ctx); ctx.fillText=function(s,...a){ if(/BITS|USB/.test(s)) r.push([s, ctx.fillStyle]); return ft(s,...a); }; draw(); ctx.fillText=ft; return r; };
    out.labelAfford = labels(()=>{ ringCount=42; }); out.labelBroke = labels(()=>{ ringCount=12; }); out.labelUsb = labels(()=>{ usbCount=1; ringCount=0; });
    const hud=(n)=>{ SAFE(); usbCount=n; let leds=0, dim=0; const of=ctx.fillRect.bind(ctx); ctx.fillRect=function(...a){ if(ctx.fillStyle==='#7df9ff') leds++; if(ctx.globalAlpha===0.25) dim++; return of(...a); }; drawUsbHud(); ctx.fillRect=of; return [leds, dim>0]; };
    out.hud = [0,1,2,3].map(hud); }
  return out;
}'''
SWEEP = r'''
() => {
  const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const realRandom=Math.random, gy=world.groundY, o={seeds:0, corrupts:0, rotGroups:0, rotTiles:0, bridges:0, terminals:0, floppy:0, usb:0, bad:[], first:{corrupt:1e9,rot:1e9,bridge:1e9,terminal:1e9,pickup:1e9},
    minHazardSpacing:1e9, maxBridge:0, minBridge:1e9, usbHover:[1e9,-1e9], density:{early0:0, late0:0, early6:0, late6:0}, unreachablePickups:0, terminalsNoGround:0};
  const apex=108.75, bad=(s,m)=>{ if (o.bad.length<12) o.bad.push(s+': '+m); };
  const savedEra=bitEra;
  for (let seed=1; seed<=320; seed++){
    Math.random=mul(seed*104729); bitEra = seed%2 ? 0 : 6;
    groundSegments.length=0; rings.length=0; patrollers.length=0; brutes.length=0; flyers.length=0; powerups.length=0; corrupts.length=0; pickups.length=0; terminals.length=0;
    lastGenX=0; genCount=0; featCooldown=0; bridgeBlock=0; lastTerminalX=0; trackFeaturesOn=true; camera.x=60000; generateWorld(); o.seeds++;
    const segs=groundSegments.slice();
    const enemies=patrollers.concat(brutes).map(e=>[e.minX, e.maxX+e.width]).concat(flyers.map(f=>[f.minX, f.maxX+f.width]));
    const nearEnemy=(a,b,m)=>enemies.some(([l,r])=>r>a-m && l<b+m);
    const hz=[];
    // rot groups = runs of contiguous rot tiles
    for (let i=0;i<segs.length;i++){ if(!segs[i].rot) continue; let j=i; while(j+1<segs.length && segs[j+1].rot && segs[j+1].x===segs[j].x+segs[j].width) j++;
      const a=segs[i].x, b=segs[j].x+segs[j].width, pre=segs[i-1], post=segs[j+1]; o.rotGroups++; o.rotTiles+=j-i+1; o.first.rot=Math.min(o.first.rot,a);
      if (!pre || pre.rot || pre.bridge || pre.x+pre.width!==a || pre.width<100) bad('s'+seed,'rot lead '+a);
      if (!post || post.rot || post.bridge || post.x!==b || post.width<120) bad('s'+seed,'rot tail '+a);
      if (j-i+1<2 || j-i+1>4) bad('s'+seed,'rot count');
      if (nearEnemy(a,b,40)) bad('s'+seed,'enemy at rot '+a);
      hz.push([a,b,'rot']); i=j; }
    for (const c of corrupts){ o.corrupts++; o.first.corrupt=Math.min(o.first.corrupt,c.x);
      const s=segs.find(g=>!g.bridge && !g.rot && g.x<=c.x && g.x+g.width>=c.x+c.w);
      if (!s) { bad('s'+seed,'corrupt not on ground '+c.x); continue; }
      if (c.x-s.x<150 || s.x+s.width-(c.x+c.w)<110) bad('s'+seed,'corrupt runway '+c.x);
      if (c.w<CORRUPT_MIN_W || c.w>CORRUPT_MAX_W) bad('s'+seed,'corrupt width');
      if (nearEnemy(c.x,c.x+c.w,100)) bad('s'+seed,'enemy near corrupt '+c.x);
      if (rings.some(r=>r.x+r.size>c.x-10 && r.x<c.x+c.w+10 && r.y>gy-60)) bad('s'+seed,'bit on corrupt');
      hz.push([c.x,c.x+c.w,'corrupt']); }
    for (let i=0;i<segs.length;i++){ const s=segs[i]; if(!s.bridge) continue; o.bridges++; o.first.bridge=Math.min(o.first.bridge,s.x); o.maxBridge=Math.max(o.maxBridge,s.width); o.minBridge=Math.min(o.minBridge,s.width);
      if (s.x > 60000) continue;   // generation frontier
      const pre=segs[i-1], post=segs[i+1];
      if (!pre || pre.x+pre.width!==s.x || !post || post.x!==s.x+s.width || pre.rot || post.rot) bad('s'+seed,'bridge not anchored '+s.x);
      if (!pre || !post) { bad('s'+seed,'bridge at list end i='+i+'/'+segs.length+' x='+s.x); continue; }
      if (corrupts.some(c=>c.x>=pre.x && c.x<s.x)) bad('s'+seed,'bridge right after corrupt '+s.x);
      if (corrupts.some(c=>c.x>=post.x && c.x<post.x+post.width)) bad('s'+seed,'corrupt right after bridge '+s.x);
      if (post && patrollers.concat(brutes).some(e=>e.minX>=post.x && e.minX<post.x+post.width)) bad('s'+seed,'virus right after bridge '+s.x);
      if ((BRIDGE_SOLID+BRIDGE_WARN)*WALK_SPEED < s.width+player.width+40) bad('s'+seed,'bridge window too short');
      hz.push([s.x,s.x+s.width,'bridge']); }
    hz.sort((a,b)=>a[0]-b[0]); for (let i=1;i<hz.length;i++){ const d=hz[i][0]-hz[i-1][1]; o.minHazardSpacing=Math.min(o.minHazardSpacing,d); if (d<300) bad('s'+seed,'hazards too close '+hz[i-1][2]+'>'+hz[i][2]+' '+d); }
    for (const t of terminals){ if (t.pending && lastGenX < t.x + t.w + 400) continue;   // v0.4.4: Endless is generated further ahead, so a platform port at the frontier is still pending (its trap / virus clearance is checked once the world exists 400 past it)
      o.terminals++; o.first.terminal=Math.min(o.first.terminal,t.x);
      if (!segs.some(g=>!g.bridge && !g.rot && g.x<=t.x-8 && g.x+g.width>=t.x+t.w+8) && !(t.plat && platforms.some(q => q === t.plat && t.x >= q.x - 1 && t.x + t.w <= q.x + q.w + 1 && Math.abs(t.by - q.top) < 1))) o.terminalsNoGround++;   // v0.4.4 platforms: a port on a step stands on that step (which may span two touching floor segments)
      if (hz.some(([a,b])=>b>t.x-300 && a<t.x+t.w+300)) bad('s'+seed,'terminal near trap '+t.x);
      if (nearEnemy(t.x,t.x+t.w,100)) bad('s'+seed,'terminal near virus '+t.x); }
    for (const p of pickups){ if(p.kind==='floppy') o.floppy++; else o.usb++; o.first.pickup=Math.min(o.first.pickup,p.x);
      const rise=gy-p.y; if (rise - p.h/2 > apex + player.height - 10 && !platforms.some(q => p.x >= q.x && p.x <= q.x + q.w && p.y < q.top && q.top - p.y <= apex + player.height)) o.unreachablePickups++;   // v0.4.4 platforms: a pickup on a platform step is reached from that step (each step is 80 above the one below)
      if (p.kind==='usb' && Math.abs(p.y-(gy-32))<0.01){ const bottom=rise-p.h/2; o.usbHover=[Math.min(o.usbHover[0],bottom), Math.max(o.usbHover[1],bottom)]; } }
    const cnt=(a,b)=>hz.filter(h=>h[0]>=a && h[0]<b).length;
    if (seed%2){ o.density.early0+=cnt(6000,20000); o.density.late0+=cnt(46000,60000); } else { o.density.early6+=cnt(6000,20000); o.density.late6+=cnt(46000,60000); }
  }
  Math.random=realRandom; bitEra=savedEra;
  return o;
}'''
BOT = r'''
(seeds) => {
  // autopilot over generated tracks (viruses removed): runs at full speed, jumps gaps / bridges / corrupted patches,
  // runs straight over bit rot, and picks the shortest hold-jump that lands on safe ground (jump table measured with the real update()).
  const mul=(a)=>()=>{ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  const realRandom=Math.random, gy=world.groundY;
  const HOLDS=[0,4,8,12,16,20,26,34];
  if (slide.active) endSlide(); slide.cool = 0;
  const table = HOLDS.map(k => { SAFE(); if (slide.active) endSlide(); slide.cool = 0; player.velX=RUN_SPEED; keys.right=true; const x0=CX(); keys.jumpPressed=true; keys.jump=true; let n=0;
    for (let i=0;i<200;i++){ keys.jump = i<k; update(); n++; if (i>2 && player.onGround) break; } keys.right=false; keys.jump=false; return CX()-x0; });
  const res=[];
  for (const seed of seeds){
    Math.random=mul(seed*31337+11);
    worldClockMs=0; virusClockMs=0; pingTimer=0; pingJumpUsed=false; portChoice=null; player.animPhase=0;   // v0.4.3: start every seed from the same clock / power-up state;
    // before, the bridge phase (worldClockMs) and PING left over from the live chooser checks depended on how many live frames ran before the freeze (flaky on v0.4.2 too)
    resetWorld(0);   // v0.4.3: nothing behind the camera is deleted any more (v0.4.2 B3), so without this platforms / files of earlier seeds stayed on the track
    SAFE([]); groundSegments.length=0; lastGenX=0; genCount=0; featCooldown=0; bridgeBlock=0; lastTerminalX=0; trackFeaturesOn=true; player.x=100; player.y=gy-player.height; camera.x=0; generateWorld();
    const hist=[]; let hold=-1, frames=0, jumps=0, noPlan=0, dead=false, feats={c:0,r:0,b:0};
    const runs=()=>{ const r=[]; for (const s of groundSegments){ if (s.bridge) continue; const L=r[r.length-1]; if (L && Math.abs(L[1]-s.x)<0.01) L[1]=s.x+s.width; else r.push([s.x,s.x+s.width]); } return r; };
    const safeLanding=(L, R)=>{ if (!R.some(([a,b])=>L-6>=a && L+25<=b)) return false; /* land with room to take off again */ return !corrupts.some(c=>L+player.width/2>c.x-40 && L-player.width/2<c.x+c.w+20); };   
    while (player.x < 30000 && frames < 6000){
      patrollers.length=0; brutes.length=0; flyers.length=0; if(typeof worms!=='undefined')worms.length=0; if(typeof spywares!=='undefined')spywares.length=0; if(typeof fans!=='undefined')fans.length=0; keys.right=true;
      if (hold>=0){ keys.jump = hold>0; hold--; }
      else if (player.onGround){
        const cx=CX(), R=runs(), cur=R.find(([a,b])=>cx>=a-1 && cx<=b+1);
        const nd = ducts.find(d => d.x > cx && d.x - cx < 80); if (nd && !slide.active && slide.cool <= 0) keys.buyPressed = true;   // v0.4.7: slide under cable ducts
        const edge = cur ? cur[1] : cx; const nc = corrupts.filter(c=>c.x+c.w>cx-player.width/2).sort((a,b)=>a.x-b.x)[0];
        const trig = (cx+player.velX >= edge-1) || (nc && cx+player.velX >= nc.x-24 && nc.x < edge);
        if (trig){ let k=-1; for (let i=0;i<HOLDS.length;i++){ if (safeLanding(cx+table[i], R)) { k=i; break; } }
          if (k<0){ noPlan++; k=HOLDS.length-1; } keys.jumpPressed=true; keys.jump=true; hold=HOLDS[k]; jumps++; hist.push([Math.round(cx), Math.round(edge), nc?Math.round(nc.x):null, HOLDS[k], Math.round(cx+table[k])]); }
      }
      update(); frames++;
      if (deathState.active || player.y>gy+40){ dead=true;
        (window.__botDeath=window.__botDeath||[]).push({seed, x:CX(), y:player.y, vx:player.velX, inv:player.invulnTimer, segs:groundSegments.filter(g=>g.x<CX()+400 && g.x+g.width>CX()-600).map(g=>[Math.round(g.x),Math.round(g.width),g.bridge?bridgeState(g):g.rot?(g.rot.gone?'rotgone':'rot'):'']),
          cor:corrupts.filter(c=>Math.abs(c.x-CX())<600).map(c=>[Math.round(c.x),c.w]), hist:hist.slice(-6)}); break; }
    }
    feats.c=corrupts.length; feats.b=groundSegments.filter(s=>s.bridge).length; feats.r=groundSegments.filter(s=>s.rot).length;
    res.push({seed, reachedX:Math.round(player.x), dead, noPlan, jumps, frames});
    keys.right=false; keys.jump=false;
  }
  Math.random=realRandom;
  const death=window.__botDeath||null; window.__botDeath=null;
  return {table:table.map(v=>Math.round(v)), res, death};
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
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx=await b.new_context(viewport={'width':1280,'height':720}); pg=await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('maidrunMaid','suki'); localStorage.setItem('maidrunMode','endless');")
        await pg.goto(URL); await pg.wait_for_timeout(400)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        await pg.evaluate('() => {' + COMMON + '}')
        info=await pg.evaluate("() => ({ver: document.documentElement.innerHTML.includes('20261215p2'), start:[corrupts.length, terminals.length, pickups.length, groundSegments.filter(s=>s.bridge||s.rot).length], legend: document.documentElement.innerHTML.includes('↓ Port')})")
        check('build_20261215p2_and_title_legend', info['ver'] and info['legend'], info)
        check('opening_stretch_has_no_traps_terminals_or_pickups', info['start']==[0,0,0,0], info)
        # ---------- live game loop: real Down key and the touch PORT button ----------
        r=await pg.evaluate("() => { SAFE(); ringCount=42; TERM(player.x); return true; }"); await pg.wait_for_timeout(150)
        await pg.keyboard.press('ArrowDown'); await pg.wait_for_timeout(700)
        mid=await pg.evaluate("() => ({open: !!portChoice, via: portChoice && portChoice.via, bits: ringCount})")
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200)
        r=await pg.evaluate("() => ({bits:ringCount, used:terminals[0]&&terminals[0].used, via:terminals[0]&&terminals[0].via, granted:terminals[0]&&terminals[0].granted, state:gameState, open: !!portChoice})")
        check('down_key_buys_from_terminal_live', mid['open'] and mid['via']=='bits' and mid['bits']==42 and r['bits']==12 and r['used'] and r['via']=='bits' and r['granted'] in ('magnet','shield','speed','ping') and r['state']=='playing' and not r['open'], [mid, r])   # phase 2 D4: the preselected (auto) option may be PING
        await pg.evaluate("() => { SAFE(); ringCount=42; TERM(player.x+600); }"); await pg.wait_for_timeout(150)
        hidden_away=await pg.evaluate("() => document.querySelector('#touchControls [data-k=buy]').style.display")
        await pg.evaluate("() => { SAFE(); ringCount=42; TERM(player.x); }"); await pg.wait_for_timeout(150)
        shown=await pg.evaluate("() => document.querySelector('#touchControls [data-k=buy]').style.display")
        await pg.evaluate("() => { const b=document.querySelector('#touchControls [data-k=buy]'); b.dispatchEvent(new MouseEvent('mousedown',{bubbles:true})); b.dispatchEvent(new MouseEvent('mouseup',{bubbles:true})); }")
        await pg.wait_for_timeout(700)
        opened=await pg.evaluate("() => !!portChoice")
        await pg.keyboard.press('2'); await pg.wait_for_timeout(200)
        r=await pg.evaluate("() => ({bits:ringCount, used:terminals[0].used, via:terminals[0].via, granted:terminals[0].granted, btn: document.querySelector('#touchControls [data-k=buy]').style.display})")
        r['opened']=opened
        check('touch_port_button_shown_only_at_terminal', hidden_away=='none' and shown=='', [hidden_away, shown])
        check('touch_port_button_buys', r['opened'] and r['bits']==12 and r['used'] and r['via']=='bits' and r['granted'] and r['btn']=='none', r)
        await pg.evaluate("() => { SAFE(); usbCount=1; TERM(player.x+20); }"); await pg.wait_for_timeout(120)
        await pg.wait_for_timeout(600)
        r=await pg.evaluate("() => ({btn: document.querySelector('#touchControls [data-k=buy]').style.display, usb: usbCount, used: terminals[0].used, open: !!portChoice, via: portChoice && portChoice.via})")
        check('auto_plug_live_no_button_needed', r['usb']==0 and r['used'] and r['open'] and r['via']=='usb', r)
        await pg.keyboard.press('Escape'); await pg.keyboard.press('1'); await pg.wait_for_timeout(150)
        # ---------- frozen loop: deterministic unit checks ----------
        await pg.evaluate("() => { window.requestAnimationFrame = () => 0; }"); await pg.wait_for_timeout(100)
        u=await pg.evaluate(UNIT)
        check('floppy_grants_each_powerup', all(u['floppy'].values()), u['floppy'])
        check('floppy_label_uses_hud_colour', u['floppyColours'])
        check('usb_inventory_max_3_then_bonus', u['usb']==[[1,0,0],[2,0,0],[3,0,0],[3,50,0]] and u['usbNoPowerup'], u['usb'])
        check('wifi_pulls_pickups', u['wifiPull']['got'] and u['wifiPull']['usb']==1 and u['noWifiNoPull'], [u['wifiPull'], u['noWifiNoPull']])
        check('corrupt_trap_kills', u['corruptKills'])
        fw=u['corruptFirewall']
        check('corrupt_trap_breaks_firewall_with_grace', fw['alive'] and fw['shield']==0 and fw['invuln']>=fw['grace']-2 and u['corruptGraceHolds'] and u['corruptAfterGraceKills'], [fw, u['corruptGraceHolds'], u['corruptAfterGraceKills']])
        check('corrupt_trap_safe_in_air_but_stomp_kills', u['corruptAirSafe'] and u['corruptStompKills'], [u['corruptAirSafe'], u['corruptStompKills']])
        check('corrupt_trap_short_hop_clears_widest_walk_and_run', u['corruptHopWalk'] and u['corruptHopRun'], [u['corruptHopWalk'], u['corruptHopRun']])
        check('bit_rot_crumbles_after_0_5s_and_drops_her', 29<=u['rot']['gone']<=32 and u['rot']['fell'] and u['rot']['neighbourIntact'], u['rot'])
        check('overclock_doubles_bit_rot_delay', 58<=u['rotOverclock']['gone']<=63 and u['rotOverclock']['fell'], u['rotOverclock'])
        check('bit_rot_walk_across_is_safe', u['rotWalkAcross']['alive'] and u['rotWalkAcross']['onTail'] and u['rotWalkAcross']['crumbled']==3, u['rotWalkAcross'])
        bc=u['bridgeCycle']
        check('bridge_blinks_on_schedule', bc['solid']==84 and bc['warn']==30 and bc['gone']==36 and set(bc['trans'])<= {'solid>warn','warn>gone','gone>solid'} and 'warn>gone' in bc['trans'], bc)
        check('overclock_halves_bridge_rhythm', abs(u['bridgeOverclock']['solid']-168)<=1 and abs(u['bridgeOverclock']['warn']-60)<=1 and abs(u['bridgeOverclock']['gone']-72)<=1, u['bridgeOverclock'])
        check('bridge_drop_is_a_pit_even_with_firewall', u['bridgeDropPitKills'])
        check('bridge_crossable_on_foot_in_window', u['bridgeWalkFromSolidStart'] and u['bridgeWalkWindow']['ok'] and u['bridgeWalkWindow']['lastSafe']>=60, [u['bridgeWalkFromSolidStart'], u['bridgeWalkWindow']])
        check('bridge_gap_jumpable_at_any_phase', u['bridgeJumpAnyPhase'] and u['bridgeJumpAnyPhaseSlow'] and u['bridgeGoneFalls'], [u['bridgeJumpAnyPhase'], u['bridgeJumpAnyPhaseSlow'], u['bridgeGoneFalls']])
        a=u['autoPlug']
        check('usb_auto_plug_at_terminal', a['usb']==1 and a['used'] and a['via']=='usb' and a['plug']>0 and a['chooser'] and a['granted'] and a['active'] and a['usbAfter']==1, a)
        a=u['buyEnough']
        check('buy_with_enough_bits', a['chooser'] and a['bitsWhileChoosing']==42 and a['bits']==12 and a['used'] and a['via']=='bits' and a['granted'] and a['active'] and a['bitsAfterSecondPress']==12, a)
        a=u['buyNotEnough']
        check('buy_without_enough_bits_denied', a['bits']==12 and not a['used'] and a['deny']>0 and not a['pu'], a)
        check('buy_needs_terminal_and_never_automatic', u['buyAway']=={'bits':42,'used':False,'cleared':True} and u['noAutoBuy'], [u['buyAway'], u['noAutoBuy']])
        check('port_choice_prefers_missing_powerups', u['choiceMissing'] and u['choiceNone']=='magnet,ping,shield,speed' and u['choiceAllLowest']=='magnet' and u['choiceAllLowest2']=='speed', [u['choiceMissing'], u['choiceNone'], u['choiceAllLowest'], u['choiceAllLowest2']])
        la, lb, lu = u['labelAfford'], u['labelBroke'], u['labelUsb']
        check('price_shown_gold_or_greyed', any(s=='↓ 30 BITS' and c=='#ffc23a' for s,c in la) and any(s=='↓ 30 BITS' and c=='#6b7690' for s,c in lb), [la, lb])
        check('terminal_says_plug_usb_when_carrying', any(s=='PLUG USB' for s,c in lu), lu)
        check('hud_usb_inventory_slots', [h[0] for h in u['hud']]==[0,1,2,3] and all(h[1] for h in u['hud'][:3]) and not u['hud'][3][1], u['hud'])
        # ---------- generator fairness sweep ----------
        t0=time.time(); s=await pg.evaluate(SWEEP)
        print('  sweep', round(time.time()-t0,1),'s', {k:s[k] for k in ('seeds','corrupts','rotGroups','rotTiles','bridges','terminals','floppy','usb','minHazardSpacing','maxBridge','minBridge','usbHover','density','first')}, flush=True)
        check('sweep_320_seeds_no_forbidden_combos', s['seeds']==320 and not s['bad'], s['bad'])
        check('sweep_features_all_appear', s['corrupts']>500 and s['rotGroups']>300 and s['bridges']>500 and s['terminals']>500 and s['floppy']>300 and s['usb']>300, s)
        check('sweep_introduced_after_first_stretch', s['first']['corrupt']>=6000 and s['first']['rot']>=6000 and s['first']['bridge']>=6000 and s['first']['terminal']>=3600 and s['first']['pickup']>=2400, s['first'])
        check('sweep_bridges_always_jumpable', s['maxBridge']<=200 and s['minBridge']>=110, [s['minBridge'], s['maxBridge']])
        check('sweep_hazard_spacing_300', s['minHazardSpacing']>=300, s['minHazardSpacing'])
        check('sweep_pickups_reachable_usb_hovers_20_30', s['unreachablePickups']==0 and 20<=s['usbHover'][0] and s['usbHover'][1]<=30, [s['unreachablePickups'], s['usbHover']])
        check('sweep_terminals_on_solid_ground', s['terminalsNoGround']==0, s['terminalsNoGround'])
        d=s['density']
        check('sweep_traps_ramp_with_distance_and_bit_era', d['late0']>d['early0']*1.1 and d['early6']>d['early0']*1.05, d)
        # ---------- autopilot ----------
        t0=time.time(); bt=await pg.evaluate(BOT, list(range(1,13)))
        print('  bot', round(time.time()-t0,1), 's jump table', bt['table'], bt['res'], bt['death'], flush=True)
        check('autopilot_clears_12_seeds_to_30000', all((not r['dead']) and r['reachedX']>=30000 and r['noPlan']==0 for r in bt['res']), bt['res'])
        check('no_page_errors', not errs, errs[:3])
        await b.close()
    finally:
        srv.terminate()
    print(('ALL PASS' if ok else 'SOME FAILED'), n, 'checks')
    sys.exit(0 if ok else 1)
asyncio.run(main())
