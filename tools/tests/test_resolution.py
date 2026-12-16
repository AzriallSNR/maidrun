import asyncio, json, subprocess, sys, time, io
from playwright.async_api import async_playwright
import intro_seen_shim  # round 22: the first-launch intro is skipped (profile marked as seen)
from PIL import Image
# round 14: 16:9 logical view (960x540), canvas backing store = CSS size x devicePixelRatio, letterboxing, pointer mapping, no empty bands.
OUT='/workspace/sonic/maidrun-build-d2d3d6d7/tools/tests/shots'; PORT='8781'; URL=f'http://127.0.0.1:{PORT}/'
DESKTOP_CSS = None
try:
    src = open('/workspace/sonic/maidrun-build-d2d3d6d7/desktop/main.js').read().split('const FIT_CSS = [')[1].split('].join')[0]
    DESKTOP_CSS = '\n'.join(eval('[' + src + ']'))
except Exception: pass
GEOM = """() => { const r=canvas.getBoundingClientRect(); return {bw:canvas.width, bh:canvas.height, cw:canvas.clientWidth, ch:canvas.clientHeight,
  left:r.left+canvas.clientLeft, top:r.top+canvas.clientTop, iw:innerWidth, ih:innerHeight, dpr:devicePixelRatio, VIEW_W, VIEW_H, sx:RES_SX, sy:RES_SY}; }"""
async def main():
    srv=subprocess.Popen(['python3','-m','http.server',PORT,'--bind','127.0.0.1'],cwd='/workspace/sonic/maidrun-build-d2d3d6d7/game',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    res={}; ok=True
    def check(name, cond, val=None):
        nonlocal ok
        res[name]=('PASS' if cond else 'FAIL', val)
        if not cond: ok=False
        print(('PASS' if cond else 'FAIL'), name, '' if cond else val, flush=True)
    def geom_ok(g, border=2):
        bw_exp=round(g['cw']*g['dpr']); bh_exp=round(g['ch']*g['dpr'])
        aspect=abs(g['cw']/g['ch']-16/9)<0.01
        fits=g['cw']+2*border<=g['iw']+0.5 and g['ch']+2*border<=g['ih']+0.5
        full=abs(g['cw']+2*border-g['iw'])<1.5 or abs(g['ch']+2*border-g['ih'])<1.5      # touches two edges: largest 16:9 box
        centred=abs((g['left'])-(g['iw']-g['cw'])/2)<2 and abs((g['top'])-(g['ih']-g['ch'])/2)<2
        return abs(g['bw']-bw_exp)<=1 and abs(g['bh']-bh_exp)<=1 and aspect and fits and full and centred and g['VIEW_W']==960 and g['VIEW_H']==540
    try:
      async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        errs=[]
        # ---- 1) backing store at several window sizes / DPRs (web page, 2 px border) ----
        for w,h,dpr in [(1280,720,1),(1920,1080,1),(1280,720,2),(1000,800,1),(820,420,1.25),(844,390,3)]:
            ctx=await b.new_context(viewport={'width':w,'height':h}, device_scale_factor=dpr); pg=await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.wait_for_timeout(400)
            g=await pg.evaluate(GEOM)
            check(f'backing_{w}x{h}@{dpr}', geom_ok(g), g)
            await ctx.close()
        # ---- 2) live resize + DPR-independent pointer mapping ----
        ctx=await b.new_context(viewport={'width':1280,'height':720}); pg=await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(400)
        await pg.set_viewport_size({'width':1600,'height':1000}); await pg.wait_for_timeout(300)
        g=await pg.evaluate(GEOM); check('resize_refits_letterboxed', geom_ok(g) and g['cw']>1500 and g['top']>40, g)
        # corners of the drawn area map to the corners of the logical view
        cp=await pg.evaluate("() => { const r=canvas.getBoundingClientRect(), l=r.left+canvas.clientLeft, t=r.top+canvas.clientTop; return [canvasPoint(l,t), canvasPoint(l+canvas.clientWidth, t+canvas.clientHeight), canvasPoint(l+canvas.clientWidth/2, t+canvas.clientHeight/2)]; }")
        corners_ok = all(abs(a-b2)<0.6 for a,b2 in [(cp[0]['mx'],0),(cp[0]['my'],0),(cp[1]['mx'],960),(cp[1]['my'],540),(cp[2]['mx'],480),(cp[2]['my'],270)])
        check('pointer_corners_map_to_view', corners_ok, cp)
        # real clicks computed from the geometry (not from menuToClient): START button centre (menu 400,260) -> maid select
        def to_client(g, ux, uy): return (g['left']+ux*1.2*g['cw']/960, g['top']+(uy*1.2+30)*g['ch']/540)
        x,y=to_client(g,400,260); await pg.mouse.click(x,y); await pg.wait_for_timeout(300)
        check('click_start_button_opens_select', await pg.evaluate('gameState')=='select', await pg.evaluate('gameState'))
        r=await pg.evaluate('selCardRect(4)'); x,y=to_client(g, r['x']+r['w']/2, r['y']+r['h']/2); await pg.mouse.click(x,y); await pg.wait_for_timeout(200)
        check('click_card_selects_that_maid', await pg.evaluate('selectedMaid')==4, await pg.evaluate('selectedMaid'))
        mc=await pg.evaluate('(() => { const r=selCardRect(7); return menuToClient(r.x+r.w/2, r.y+r.h/2); })()')
        check('menuToClient_matches_geometry', abs(mc['x']-to_client(g,*[ (lambda r:(r['x']+r['w']/2, r['y']+r['h']/2))(await pg.evaluate('selCardRect(7)')) ][0])[0])<0.6, mc)
        # just outside a card edge does not select it
        r=await pg.evaluate('selCardRect(9)'); x,y=to_client(g, r['x']-4, r['y']+r['h']/2); await pg.mouse.click(x,y); await pg.wait_for_timeout(200)
        check('click_between_cards_selects_nothing', await pg.evaluate('selectedMaid')==4, await pg.evaluate('selectedMaid'))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        # HIGH SCORES button after another resize to a portrait-ish window (v0.4.4 menu tidy: its centre moved from menu 400,325 to the left half of the bottom row)
        await pg.set_viewport_size({'width':900,'height':1000}); await pg.wait_for_timeout(300)
        g=await pg.evaluate(GEOM); hsr=await pg.evaluate('(() => { const r = titleGridRects()[2]; return [r.x + r.w / 2, r.y + r.h / 2]; })()'); x,y=to_client(g,*hsr)
        st0=await pg.evaluate('gameState')
        await pg.mouse.click(x,y); await pg.wait_for_timeout(300)
        check('click_highscores_after_resize', st0=='title' and await pg.evaluate("document.getElementById('scoreOverlay').style.display")=='block', [st0, g])
        await ctx.close()
        # ---- 3) no empty bands: ground on the bottom edge, sky on the top edge, full width (web + desktop wrapper CSS) ----
        for w,h,dpr,desk in [(1920,1080,1,False),(1280,720,2,False),(1280,720,1,True),(1920,1080,1.5,True)]:
            ctx=await b.new_context(viewport={'width':w,'height':h}, device_scale_factor=dpr); pg=await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script("localStorage.setItem('maidrunMaid','mara'); localStorage.setItem('maidrunMode','endless');")
            await pg.goto(URL); await pg.wait_for_timeout(300)
            if desk and DESKTOP_CSS:
                await pg.add_style_tag(content=DESKTOP_CSS); await pg.evaluate("window.dispatchEvent(new Event('resize'))"); await pg.wait_for_timeout(200)
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
            await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; }")
            await pg.wait_for_timeout(200)
            g=await pg.evaluate(GEOM)
            tag=f'{w}x{h}@{dpr}'+('_desktop' if desk else '')
            if desk: check(f'desktop_fills_window_{tag}', abs(g['cw']-w)<1 and abs(g['ch']-h)<1 and g['bw']==round(w*dpr) and g['bh']==round(h*dpr), g)
            # read the backing store itself (device pixels), not a page screenshot
            data=await pg.evaluate("() => canvas.toDataURL('image/png')")
            import base64
            im=Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGB'); W,H=im.size
            px=im.load()
            def row_stats(y):
                cols=[px[x,y] for x in range(0,W,max(1,W//200))]; return cols
            top=row_stats(1); bot=row_stats(H-2)
            bg=(22,33,62)   # the CSS background colour an undrawn band would show (transparent canvas)
            empty_top=sum(1 for c in top if c==(0,0,0) or c==bg)/len(top); empty_bot=sum(1 for c in bot if c==(0,0,0) or c==bg)/len(bot)
            ground_bot=sum(1 for c in bot if c[1]>c[2]+10 or c[0]>c[2]+20)/len(bot)     # PCB green / copper, not navy sky
            sky_top=sum(1 for c in top if c[2]>=c[0] and c[2]>=c[1])/len(top)
            # right and left edge columns are drawn too (sky gradient = navy, never black)
            edge=[px[x,y] for x in (0,W-1) for y in range(0,H,max(1,H//60))]
            empty_edge=sum(1 for c in edge if c==(0,0,0))/len(edge)
            geo=await pg.evaluate("WORLD_OY + world.groundY + world.groundHeight === VIEW_H")
            check(f'no_empty_bands_{tag}', (W,H)==(g['bw'],g['bh']) and empty_top==0 and empty_bot==0 and empty_edge==0 and ground_bot>0.9 and sky_top>0.9 and geo,
                  {'size':(W,H),'empty_top':empty_top,'empty_bot':empty_bot,'empty_edge':empty_edge,'ground_bot':ground_bot,'sky_top':sky_top,'geo':geo})
            im.save(f'{OUT}/res_test_canvas_{tag}.png')
            # HUD inside the view: SCORE text drawn near the top-right corner
            hud=[px[x,y] for x in range(int(W*0.80),W-int(W*0.02)) for y in range(int(H*0.015),int(H*0.05))]
            check(f'hud_score_visible_top_right_{tag}', sum(1 for c in hud if min(c)>200)>20*dpr*dpr, None)
            await ctx.close()
        # ---- 4) gameplay feel: world units and camera unchanged in scale ----
        ctx=await b.new_context(viewport={'width':1280,'height':720}); pg=await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(300); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(2600)
        r=await pg.evaluate("() => { groundSegments.length=0; groundSegments.push({x:-100,width:100000}); patrollers.length=0; brutes.length=0; flyers.length=0; lastGenX=1e9; player.x=5000; update(); return {groundY: world.groundY, MAID_W, MAID_H, lead: player.x - camera.x, VIEW_W, WORLD_OY, pitLine: WORLD_H + 50}; }")
        check('world_scale_unchanged_maid_1_3x', r['groundY']==340 and r['MAID_W']==65 and r['MAID_H']==130 and abs(r['lead']-288)<1 and r['pitLine']==450, r)
        await ctx.close()
        check('no_page_errors', not errs, errs)
        await b.close()
    finally: srv.terminate()
    print('RESULT', 'ALL PASS' if ok else 'FAILURES', sum(1 for v in res.values() if v[0]=='PASS'), '/', len(res))
asyncio.run(main())
