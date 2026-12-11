
# ============ round 8: keys stuck after dying while holding a key; controls legend ============
rep("""    function isTyping(e) { const t = e.target; return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA'); }""",
"""    function isTyping(e) {
      const t = e.target;
      if (!(t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA'))) return false;
      // only treat it as typing while the name box is actually on screen (a hidden input must never swallow game keys)
      const ov = document.getElementById('scoreOverlay');
      return !!ov && ov.style.display !== 'none' && t.offsetParent !== null;
    }
    function releaseAllKeys() {
      keys.left = keys.right = keys.jump = keys.attack = false;
      keys.jumpPressed = false; keys.attackPressed = false;
    }
    window.addEventListener('blur', releaseAllKeys);
    document.addEventListener('visibilitychange', () => { if (document.hidden) releaseAllKeys(); });""")
# key releases must always be honoured, even if focus moved into the name box while the key was held
rep("""    document.addEventListener('keyup', (e) => {
      if (isTyping(e)) return;
      if (e.key === 'ArrowLeft')  keys.left = false;""","""    document.addEventListener('keyup', (e) => {
      if (e.key === 'ArrowLeft')  keys.left = false;""")
# clear held keys whenever a run (re)starts or the game-over screen appears
rep("""    function restartRun() {
      closeGameOverChoices();""","""    function restartRun() {
      releaseAllKeys();
      closeGameOverChoices();""")
rep("""    function startGame() {
      gameState = 'playing';""","""    function startGame() {
      releaseAllKeys();
      gameState = 'playing';""")
# legend: show X as jump alternative and describe C as the lightning shot
rep("""ctx.fillText('← →  Move    |    SPACE  Jump    |    Z  Punch    |    C  Homing Ring', canvas.width / 2, canvas.height - 52);""",
"""ctx.fillText('← →  Move    |    SPACE / X  Jump    |    Z  Punch    |    C  Lightning Shot', canvas.width / 2, canvas.height - 52);""")
rep("""ctx.fillText('\\u2190 \\u2192 \\u2191 \\u2193 choose  \\u2022  ENTER / tap again to start  \\u2022  ESC back', canvas.width / 2, 376);""",
"""ctx.fillText('\\u2190 \\u2192 \\u2191 \\u2193 choose  \\u2022  ENTER / tap again to start  \\u2022  ESC back', canvas.width / 2, 370);
      ctx.fillStyle = '#7788aa'; ctx.font = '11px monospace';
      ctx.fillText('In game:  \\u2190 \\u2192 Move   \\u2022   SPACE / X / \\u2191 Jump   \\u2022   Z Punch   \\u2022   C Lightning Shot   \\u2022   P Pause', canvas.width / 2, 388);""")
# title legend was hidden behind the HIGH SCORES button (button spans y 300-350, legend at y 348): move it below the button
rep("""      ctx.fillText('← →  Move    |    SPACE / X  Jump    |    Z  Punch    |    C  Lightning Shot', canvas.width / 2, canvas.height - 52);
      ctx.fillStyle = '#334455';
      ctx.font = '11px monospace';
      ctx.fillText('M  Mute    |    P  Pause    |    R  Restart run', canvas.width / 2, canvas.height - 34);
""","""      ctx.fillStyle = '#7788aa';
      ctx.fillText('←→ Move   SPACE/X/↑ Jump   Z Punch   C Lightning Shot   P Pause   M Mute', canvas.width / 2, canvas.height - 36);
""")
rep("""      ctx.fillText('Made with care by Suki & Sama', canvas.width / 2, canvas.height - 14);""","""      ctx.fillText('Made with care by Suki & Sama', canvas.width / 2, canvas.height - 11);""")
# copyright notice: comment at the top of the HTML and a small line on the title screen
rep("<!DOCTYPE html>", "<!DOCTYPE html>\n<!-- MAIDRUN \u00a9 2026 AzriallSNR. All rights reserved. -->")
rep("""      ctx.fillText('Made with care by Suki & Sama', canvas.width / 2, canvas.height - 11);""","""      ctx.fillStyle = '#556678';
      ctx.fillText('Made with care by Suki & Sama   \\u2022   \\u00a9 2026 AzriallSNR. All rights reserved.', canvas.width / 2, canvas.height - 11);""")
