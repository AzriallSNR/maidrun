# ============ round 14 (20261212a): 16:9 logical view (960x540) rendered crisply at the real display resolution ============
#
# Before: the canvas was a fixed 800x400 bitmap (2:1) that CSS (web) or a CSS transform (desktop wrapper) stretched to the window,
# so on a PC everything was upscaled and soft, and the 2:1 shape letterboxed on 16:9 monitors.
# Now:
#  * Logical view 960x540 (16:9). World scale is unchanged (the maid is still 50x100, jumps/speeds identical), so the player sees
#    20% more level horizontally (960 vs 800 units) and 140 units more sky above the level. The level stays 400 units tall
#    (ground 340..400) and is drawn WORLD_OY=140 units down, so the ground still sits on the bottom edge: no empty band.
#  * The canvas backing store = CSS size x devicePixelRatio; draw() sets ctx.setTransform(scale) every frame, so text, vectors,
#    gradients and effects are drawn at native resolution. Refits on resize / fullscreen / DPR change; letterboxes to 16:9.
#  * Sprites: the sheets are hi-res illustrations (128 px cells drawn at 30-60 logical px), not blocky pixel art, so they are
#    drawn with high-quality smoothing (nearest-neighbour on a downscale would alias); at 1080p they show more detail than before.
#  * Title + maid select keep their 800x400 layout, scaled by 1.2 to fill the 960 width (MENU_S/MENU_OY); pointer input maps back.
import re as _re

# --- 1) every logical use of the canvas size becomes the logical view size (the backing store is now device pixels) ---
_n = len(_re.findall(r'\bcanvas\.(width|height)\b', s))
s = _re.sub(r'\bcanvas\.width\b', 'VIEW_W', s); s = _re.sub(r'\bcanvas\.height\b', 'VIEW_H', s); count += 1
print('round14: canvas size refs ->', _n)

# title + select screens: keep the original 800x400 menu layout (drawn under a MENU_S scale)
_a = s.index('    // TITLE SCREEN\n'); _b = s.index('    function chooseMaid(')
s = s[:_a] + s[_a:_b].replace('VIEW_W', 'MENU_W').replace('VIEW_H', 'MENU_H') + s[_b:]; count += 1

# --- 2) markup + CSS: 960x540 default bitmap, JS sizes the canvas (no max-width stretch) ---
rep('<canvas id="game" width="800" height="400"></canvas>', '<canvas id="game" width="960" height="540"></canvas>')
rep("""      display: block;
      max-width: 100vw;
      max-height: 100vh;
    }""","""      display: block;
      image-rendering: auto;
    }
    #gameContainer { flex: none; }""")
# game-over / high-score panel scales with the canvas
rep('style="position:absolute; top:50%; left:50%; transform:translate(-50%,-50%); width:400px;"',
    'style="position:absolute; top:50%; left:50%; transform:translate(-50%,-50%) scale(var(--ui-scale,1)); width:400px;"')

# --- 3) view constants + fitting ---
rep("""    const ctx = canvas.getContext('2d');
""","""    const ctx = canvas.getContext('2d');
    const VIEW_W = 960, VIEW_H = 540;              // logical 16:9 view (was 800x400); same world scale, so more level is visible
    const WORLD_H = 400;                           // the level itself is still 400 units tall (ground 340..400)
    const WORLD_OY = VIEW_H - WORLD_H;             // level drawn 140 units down: the extra height is sky, the ground stays on the bottom edge
    const MENU_W = 800, MENU_H = 400;              // title + maid select keep their 800x400 layout ...
    const MENU_S = VIEW_W / MENU_W, MENU_OY = (VIEW_H - MENU_H * MENU_S) / 2;   // ... scaled 1.2x to fill the width, centred
    const gameContainerEl = document.getElementById('gameContainer');
    let RES_SX = 1, RES_SY = 1, fitKey = '';
    function fitKeyNow() { return window.innerWidth + 'x' + window.innerHeight + '@' + (window.devicePixelRatio || 1) + 'b' + canvas.clientLeft + ',' + canvas.clientTop; }
    // Size the canvas: largest 16:9 box that fits the window (letterboxed by the centred body), backing store in device pixels.
    function fitCanvas() {
      const cs = getComputedStyle(canvas);
      const bx = (parseFloat(cs.borderLeftWidth) || 0) + (parseFloat(cs.borderRightWidth) || 0);
      const by = (parseFloat(cs.borderTopWidth) || 0) + (parseFloat(cs.borderBottomWidth) || 0);
      const aw = Math.max(16, window.innerWidth - bx), ah = Math.max(9, window.innerHeight - by);
      const cssW = Math.min(aw, ah * VIEW_W / VIEW_H), cssH = cssW * VIEW_H / VIEW_W;
      const dpr = window.devicePixelRatio || 1;
      const bw = Math.max(1, Math.round(cssW * dpr)), bh = Math.max(1, Math.round(cssH * dpr));
      canvas.style.width = (cssW + bx) + 'px'; canvas.style.height = (cssH + by) + 'px';   // box-sizing: border-box
      if (canvas.width !== bw) canvas.width = bw;
      if (canvas.height !== bh) canvas.height = bh;
      RES_SX = bw / VIEW_W; RES_SY = bh / VIEW_H;
      if (gameContainerEl) gameContainerEl.style.setProperty('--ui-scale', Math.max(0.6, cssH / 480).toFixed(3));
      fitKey = fitKeyNow();
    }
    function fitIfNeeded() { if (fitKeyNow() !== fitKey) fitCanvas(); }
    window.addEventListener('resize', fitCanvas);
    document.addEventListener('fullscreenchange', fitCanvas);
    fitCanvas();
""")

# --- 4) draw(): device-pixel transform every frame ---
rep("""    function draw() {
      ctx.clearRect(0, 0, VIEW_W, VIEW_H);""","""    function draw() {
      fitIfNeeded();
      ctx.setTransform(RES_SX, 0, 0, RES_SY, 0, 0);          // logical 960x540 -> device pixels (crisp at any window size / DPR)
      ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';   // hi-res sprite sheets drawn smaller: smooth, not aliased
      ctx.clearRect(0, 0, VIEW_W, VIEW_H);""")

# --- 5) background fills the taller, wider view ---
rep("const sX = ((i * 173 + 37) * 7 + 11) % 800;", "const sX = ((i * 173 + 37) * 7 + 11) % VIEW_W;")
rep("const sY = ((i * 97 + 53) * 13 + 29) % 200;", "const sY = ((i * 97 + 53) * 13 + 29) % (200 + WORLD_OY);")
rep("""        const scrollX = Math.round(-(camera.x * starParallax) % 800);
        let sx = (sX + scrollX) % 800;
        if (sx < 0) sx += 800;""","""        const scrollX = Math.round(-(camera.x * starParallax) % VIEW_W);
        let sx = (sX + scrollX) % VIEW_W;
        if (sx < 0) sx += VIEW_W;""")
rep("const moonX = 600 - camera.x * 0.02;", "const moonX = VIEW_W * 0.75 - camera.x * 0.02;")
rep("ctx.arc((moonX % 800 + 800) % 800, 70, 40, 0, Math.PI * 2);", "ctx.arc((moonX % VIEW_W + VIEW_W) % VIEW_W, 70, 40, 0, Math.PI * 2);")
rep("ctx.arc(((moonX + 5) % 800 + 800) % 800, 68, 28, 0, Math.PI * 2);", "ctx.arc(((moonX + 5) % VIEW_W + VIEW_W) % VIEW_W, 68, 28, 0, Math.PI * 2);")
rep("          const y = 150 + k * 34;", "          const y = 150 + WORLD_OY + k * 34;")
rep("ctx.arc(px + 120 + k * 20, 150 + k * 34, 3, 0, Math.PI * 2);", "ctx.arc(px + 120 + k * 20, 150 + WORLD_OY + k * 34, 3, 0, Math.PI * 2);")

# --- 6) menus under the 1.2x menu transform ---
rep("""      if (gameState === 'title') {
        drawTitleContent();
        return;
      }
      if (gameState === 'select') {
        drawSelectScreen();
        return;
      }""","""      if (gameState === 'title') {
        ctx.save(); ctx.translate(0, MENU_OY); ctx.scale(MENU_S, MENU_S);
        drawTitleContent();
        ctx.restore();
        return;
      }
      if (gameState === 'select') {
        ctx.save(); ctx.translate(0, MENU_OY); ctx.scale(MENU_S, MENU_S);
        drawSelectScreen();
        ctx.restore();
        return;
      }""")
rep("      ctx.fillRect(0, 0, MENU_W, 300);", "      ctx.fillRect(-MENU_OY, -MENU_OY, MENU_W + 2 * MENU_OY, MENU_H + 2 * MENU_OY);   // whole view (the glow fades out anyway)")

# --- 7) world: drawn WORLD_OY down; speed lines cover the visible sky/level ---
rep("      ctx.translate(-camera.x + shX, shY);", "      ctx.translate(-camera.x + shX, shY + WORLD_OY);")
rep("const ly = Math.random() * VIEW_H * 0.6 + VIEW_H * 0.05;", "const ly = Math.random() * VIEW_H * 0.6 + VIEW_H * 0.05 - WORLD_OY;", 2)

# --- 8) gameplay lines that are in world units, not view units ---
rep("if (player.y > VIEW_H + 50) { die('pit'); }", "if (player.y > WORLD_H + 50) { die('pit'); }")
rep("const targetCamX = player.x - VIEW_W * 0.35;", "const targetCamX = player.x - VIEW_W * 0.30;   // maid at 30% (288 units in); the extra width goes ahead of her")

# --- 9) pointer input: client px -> logical view -> menu coordinates ---
rep("""      const rect = canvas.getBoundingClientRect();
      return { mx: (clientX - rect.left) * VIEW_W / rect.width, my: (clientY - rect.top) * VIEW_H / rect.height };""","""      const rect = canvas.getBoundingClientRect();     // includes the border; clientWidth/Height is the drawn area
      const cw = canvas.clientWidth || rect.width, ch = canvas.clientHeight || rect.height;
      return { mx: (clientX - rect.left - canvas.clientLeft) * VIEW_W / cw, my: (clientY - rect.top - canvas.clientTop) * VIEW_H / ch };
    }
    function viewToMenu(mx, my) { return { ux: mx / MENU_S, uy: (my - MENU_OY) / MENU_S }; }
    function menuToClient(x, y) {                      // menu (800x400) coords -> client px (used by tests)
      const rect = canvas.getBoundingClientRect();
      const cw = canvas.clientWidth || rect.width, ch = canvas.clientHeight || rect.height;
      return { x: rect.left + canvas.clientLeft + x * MENU_S * cw / VIEW_W, y: rect.top + canvas.clientTop + (y * MENU_S + MENU_OY) * ch / VIEW_H };""")
rep("""      const { mx, my } = canvasPoint(clientX, clientY);
      if (gameState === 'select') { selectPointer(mx, my); return; }
      if (gameState === 'title') titlePointer(mx, my);""","""      const { mx, my } = canvasPoint(clientX, clientY);
      const { ux, uy } = viewToMenu(mx, my);
      if (gameState === 'select') { selectPointer(ux, uy); return; }
      if (gameState === 'title') titlePointer(ux, uy);""")

