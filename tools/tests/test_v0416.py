#!/usr/bin/env python3
"""Small v0.4.16 checks; --shots also saves screenshots."""
import functools, http.server, os, re, subprocess, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ORIG=sys.argv[1:]
sys.path.insert(0, str(Path(__file__).resolve().parent))
ARGS=ORIG
sys.argv=sys.argv[:1]
from test_v0415 import Quiet, SETUP
ROOT = Path(__file__).resolve().parents[2]

STAGE = r"""() => {
 gen(1,1); if(!checkpoints.length)ckptPlace(6000,false);
 window.saved=[checkpoints[0]];
 window.flat=()=>{
  releaseAllKeys();gen(1,1);
  window.genWorms=worms.map(w=>({...w,floor:groundYAt(w.x+w.width/2)}));
  gameState='playing';gamePaused=false;deathState.active=false;fadeState.active=false;fadeState.alpha=0;folderCard=0;selectedMaid=0;
  groundSegments=[{x:0,width:12000}];
  rings=[];platforms=[];corrupts=[];hills=[];tunnels=[];zipLines=[];fans=[];extraExclusionZones=[];
  terminals=[];checkpoints=[];fclusters=[];cfiles=[];chips=[];pickups=[];powerups=[];
  patrollers=[];brutes=[];worms=[];spywares=[];flyers=[];hwReserved=[];hwRams=[];hwPsus=[];hwGpus=[];
  homingRings=[];scorePopups=[];explosions.length=0;burstBits=[];arenaX=12000;lastGenX=1e9;
  player.height=STAND_H;player.x=1900;player.y=world.groundY-player.height;player.velX=0;player.velY=0;
  player.onGround=true;player.facing=1;player.invulnTimer=0;wipe=null;corruption=0;shieldActive=0;hitStop=0;
  attackState.active=false;attackState.timer=0;attackState.cooldown=0;castState.timer=0;
  camera.x=1600;camLift=0;ringCount=0;score=0;
 };
 window.tick=(n=1)=>{for(let i=0;i<n;i++)update();};
 window.ok=(v,m)=>{if(!v)throw new Error(m+': '+JSON.stringify({x:player.x,y:player.y,facing:player.facing,slide,dead:deathState.active,corruption}));};
 window.psu=(state='fixed')=>{const u={x:2000-HW_PSU_STRIP_OFF,state,damaged:false,anim:0,sparkT:0};hwPsus=[u];return u;};
 window.bug=x=>({x,y:world.groundY-30,width:30,height:30,minX:1000,maxX:3500,speed:0,dir:-1});
 window.worm=x=>({x,y:world.groundY-39,width:60,height:39,minX:x-200,maxX:x+240,speed:0,dir:1,half:false,splitTimer:0,splitDir:1,safeTimer:0,splitSwing:false});
 window.seat=()=>{
  const r={x:player.x+player.width/2-HW_RAM_W/2,state:'broken',anim:0,popped:null};
  hwRams.push(r);updateHardware(world.groundY-HW_RAM_H-20,true,5);ok(r.state==='fixed','RAM seated');
 };
}"""

C = [
("1 USB normal", "flat();usbCount=2;collectTrackPickup({kind:'usb',x:player.x,y:player.y});ok(usbCount===3&&ringCount===0&&score===0,'store USB');"),
("1 USB full", "flat();usbCount=3;collectTrackPickup({kind:'usb',x:player.x,y:player.y});ok(usbCount===3&&ringCount===10&&score===0&&scorePopups.some(p=>p.text==='+10 BITS'),'bonus bits');"),
("2 Slide direction", """for(const d of [1,-1]){flat();player.facing=d;ok(startSlide(),'start');keys.left=d>0;keys.right=d<0;tick(5);
 ok(slide.active&&player.facing===d&&slide.dir===d&&Math.sign(player.velX)===d,'locked');endSlide();ok(player.facing===-d,'turn after end');}"""),
("2 Tunnel direction", """flat();const gy=world.groundY;tunnels=[{x:1850,w:700,topY:gy-140,underY:gy-55,h:85,spanA:1850,spanB:2550}];
 startSlide();slide.t=3;keys.left=true;tick(10);ok(slide.active&&slide.dir===1&&player.facing===1,'tunnel locked');"""),
("3 PSU powered slide", """flat();const u=psu();player.x=1990-player.width/2;player.velX=10;keys.right=true;tick(3);ok(poweredSlide(),'auto start');releaseAllKeys();
 const x=player.x;tick();ok(Math.abs(player.x-x-perk('runSpeed',RUN_SPEED)*1.8)<.01,'speed');
 patrollers=[bug(2150)];worms=[worm(2260)];const end=u.x+HW_PSU_STRIP_OFF+HW_PSU_STRIP_W+120;
 for(let i=0;i<80&&poweredSlide();i++)tick();
 ok(!patrollers.length&&!worms.length&&score===200,'kill bugs '+score);
 ok(!slide.active&&Math.abs(player.x+player.width/2-end)<.01,'end at strip +120');"""),
("3 PSU protection and jump", """flat();psu();player.x=2010-player.width/2;tick();ok(poweredSlide(),'start without keys');
 corrupts=[{x:player.x+20,w:60,seed:1,spent:false}];
 hwPsus.push({x:player.x+60-HW_PSU_STRIP_OFF,state:'broken',damaged:false,anim:0,sparkT:0});
 tick(5);shieldActive=1;die('boss');enemyContact('ground',[bug(player.x)],0);
 ok(!deathState.active&&corruption===0&&shieldActive===1,'protected');
 shieldActive=0;keys.jumpPressed=true;keys.jump=true;tick();ok(!slide.active&&!player.onGround&&player.velY<0,'jump');
 flat();const u=psu('broken');player.x=2010-player.width/2;tick();ok(!poweredSlide()&&u.damaged&&corruption>0,'unfixed sparks');"""),
("4 RAM timer", """flat();collectPowerup({type:'magnet'});seat();ok(ramSeatTimer===3600&&magnetTimer===WIFI_FRAMES,'start');
 collectPowerup({type:'magnet'});collectPowerup({type:'speed'});collectPowerup({type:'ram'});
 ok(speedBoostTimer===OVERCLOCK_FRAMES*1.5&&ramTimer===RAM_FRAMES*1.5,'extended');
 tick();ok(ramSeatTimer===3599&&magnetTimer===WIFI_FRAMES*1.5-1,'countdown');
 ramSeatTimer=2;collectPowerup({type:'ping'});const before=pingTimer;
 ok(before===Math.round(perk('pingFrames',PING_FRAMES)*1.5),'ping');tick(10);
 ok(ramSeatTimer===0&&pingTimer===before-10,'duration remains');
 collectPowerup({type:'magnet'});ok(magnetTimer===WIFI_FRAMES,'normal after expiry');"""),
("4 RAM missed and retry", """flat();hwRams=[{x:player.x-HW_RAM_W-100,state:'broken',anim:0,popped:null}];
 updateHardware(world.groundY,false,0);ok(!scorePopups.some(p=>p.text.includes('SHORTER')),'no warning');
 collectPowerup({type:'magnet'});tick();ok(magnetTimer===WIFI_FRAMES-1,'no penalty');
 hwRams=[];seat();tick(20);checkpoints=window.saved;ckptLast=0;checkpoints[0].snap=ckptSnapshot();
 const t=ramSeatTimer;tick(20);saveRetry();fadeState.active=false;ok(ramSeatTimer===t,'restored '+ramSeatTimer+' vs '+t);"""),
("5 Worm size and punch", """flat();if(!genWorms.length){gen(2,1);window.genWorms=worms.map(w=>({...w,floor:groundYAt(w.x+w.width/2)}));}
 if(!genWorms.length){gen(3,2);window.genWorms=worms.map(w=>({...w,floor:groundYAt(w.x+w.width/2)}));}
 ok(genWorms.length>0,'generated worms');
 for(const w of genWorms)ok(w.width===60&&w.height===39&&Math.abs(w.y+w.height-w.floor)<1,'generated size and floor');
 flat();const w=worm(2150);worms=[w];attackState.active=true;attackState.timer=9;attackState.cooldown=20;
 player.x=w.x-player.width-5;tick();
 ok(worms.length===2&&worms.every(h=>h.half&&h.width===30&&h.height===30&&h.y+h.height===world.groundY),'punch split');"""),
("5 Worm bolt", """flat();worms=[worm(2150)];
 const shoot=w=>{homingRings=[{x:w.x-5,y:w.y+w.height/2,vx:10,vy:0,life:60,size:12,trail:[],age:0}];tick();};
 shoot(worms[0]);ok(worms.length===2&&worms.every(h=>h.half&&h.width===30&&h.y+h.height===world.groundY),'bolt split');
 hitStop=0;shoot(worms[0]);ok(worms.length===1&&!homingRings.length,'half destroyed');"""),
]
SHOTS = [
("03_powered_psu_slide.png","flat();psu();player.x=2020-player.width/2;tick(4);patrollers=[bug(player.x+70)];worms=[worm(player.x+190)];tick();"),
("04_ram_hud_timer.png","flat();seat();collectPowerup({type:'magnet'});tick(120);"),
("05_worm_split_by_bolt.png","flat();worms=[worm(player.x+230),worm(player.x+470)];ringCount=100;fireHomingRing();for(let i=0;i<120&&!worms.some(w=>w.half);i++)tick();tick(14);"),
]

def main():
 html=(ROOT/"game/index.html").read_text()
 for body in re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>",html,re.S):
  if body.strip(): subprocess.run(["node","--check","-"],input=body,text=True,check=True)
 print("PASS syntax")
 srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(ROOT/"game")))
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 failed=0
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(headless=True,executable_path=os.environ.get("CHROME","/usr/bin/google-chrome"))
   pg=b.new_page(viewport={"width":960,"height":540});errors=[]
   pg.on("pageerror",lambda e:errors.append(str(e)))
   pg.goto("http://127.0.0.1:%d/index.html"%srv.server_address[1])
   pg.wait_for_function("typeof generateWorld === 'function'")
   pg.evaluate(SETUP);pg.evaluate(STAGE);print("PASS page load")
   for name,js in C:
    if "--shots-only" in ARGS:break
    try: pg.evaluate("() => {"+js+"}");print("PASS",name)
    except Exception as e: failed+=1;print("FAIL",name,"|",e)
   if any(a.startswith("--shots") for a in ARGS):
    out=Path("/workspace/sonic/v0416-checks/shots");out.mkdir(parents=True,exist_ok=True);pg.wait_for_timeout(500)
    for name,js in SHOTS:
     try:
      pg.evaluate("() => {"+js+"}")
      hide='''() => {for(const el of document.querySelectorAll('[id$=Overlay]'))el.style.display='none';camera.x=Math.max(0,player.x-300);camLift=0;folderCard=0;draw();}'''
      pg.evaluate(hide);pg.wait_for_timeout(100);pg.evaluate(hide);pg.screenshot(path=str(out/name));print("SHOT",out/name)
     except Exception as e:failed+=1;print("FAIL screenshot",name,e)
   if errors:failed+=1;print("FAIL page errors",errors)
   b.close()
 finally:srv.shutdown()
 sys.exit(1 if failed else 0)

if __name__=="__main__":main()
