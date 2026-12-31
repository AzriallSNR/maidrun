# Round 19 autopilot: a seeded, depth-first search over the REAL game engine (update() only) that finds inputs clearing a folder,
# then a replay of the found inputs from a fresh folder start with no snapshots/restores, to prove the clear is real.
import re
def state_names(html):
    js = html[html.index('<' + 'script>') + 8: html.rindex('<' + '/script>')]
    names = []
    for m in re.finditer(r'^    (let|var|const)\s+', js, re.M):
        kind = m.group(1); i = m.end(); depth = 0; j = i
        while j < len(js):
            c = js[j]
            if c in '([{': depth += 1
            elif c in ')]}': depth -= 1
            elif c == ';' and depth == 0: break
            elif c == '\n' and depth == 0 and kind != 'const': break
            j += 1
        decl = js[i:j]
        # split top-level commas
        parts, depth, cur = [], 0, ''
        for c in decl:
            if c in '([{': depth += 1
            elif c in ')]}': depth -= 1
            if c == ',' and depth == 0: parts.append(cur); cur = ''
            else: cur += c
        parts.append(cur)
        for p in parts:
            mm = re.match(r'\s*([A-Za-z_$][\w$]*)\s*(=|$)', p)
            if mm: names.append([mm.group(1), kind])
        if kind == 'const': names = [n for n in names if not (n[1] == 'const' and re.fullmatch(r'[A-Z0-9_]+', n[0]))]
    seen, out = set(), []
    for n in names:
        if n[0] not in seen: seen.add(n[0]); out.append(n)
    return out

AP_JS = r'''
(names) => {
  if (window.AP) return Object.keys(window.AP.info);
  for (const k of Object.keys(SFX)) if (typeof SFX[k] === 'function') SFX[k] = () => {};   // audio has lazily built noise buffers that eat Math.random: keep the seeded RNG deterministic
  let S = 1;
  function rng() { S = (S + 0x6D2B79F5) | 0; let t = Math.imul(S ^ (S >>> 15), 1 | S); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
  const ok = [];
  const SKIP = new Set(['_pulseWaves', 'glitchBufs', 'fitKey', 'RES_SX', 'RES_SY', 'lastTime', 'accMs', 'skyLastPerf', 'skyMs', 'PIX3x5', 'muted', 'tintCache']);
  for (const [n, k] of names) {
    if (SKIP.has(n) || n[0] === '_') continue;
    try { const v = (0, eval)(n); if (typeof v === 'function' || v === null && k === 'const') continue;
          if (v && typeof v === 'object' && (v instanceof Node || v instanceof CanvasRenderingContext2D)) continue; structuredClone(v); ok.push([n, k]); } catch (e) {}
  }
  const snapF = new Function('return {' + ok.map(([n]) => JSON.stringify(n) + ':' + n).join(',') + '}');
  const restF = new Function('s', ok.map(([n, k]) => k !== 'const' ? n + '=s[' + JSON.stringify(n) + '];' :
      ('if (Array.isArray(' + n + ')) { ' + n + '.length=0; for (const x of s[' + JSON.stringify(n) + ']) ' + n + '.push(x); } else if (' + n + ' && typeof ' + n + "==='object') Object.assign(" + n + ',s[' + JSON.stringify(n) + ']);')).join('\n'));
  function snap() { return structuredClone({ v: snapF(), S }); }
  function restore(sn) { const c = structuredClone(sn); restF(c.v); S = c.S; }
  function seed(n) { S = n | 0; Math.random = rng; }
  function dead() { return deathState.active || (!player.onGround && player.velY > 0 && player.y + player.height > world.groundY + 8); }   // below the floor line = in a pit, no way back up
  // Macro actions: a run step (n frames) or a whole jump (press, hold h frames, steer d1 then d2 after sw frames, until she lands).
  const RUN = (d, n, k) => ({ t: 'run', d, n: n || 4, k: k ? 1 : 0 });
  const JMP = (h, d1, d2, sw) => ({ t: 'jump', h, d1, d2: d2 === undefined ? d1 : d2, sw: sw === undefined ? 999 : sw });
  const SHOOT = (d) => ({ t: 'shoot', d });
  const AIRJ = (d) => ({ t: 'run', d, n: 4, j: 1 });
  // v0.4.7: slide under a cable duct through the real Down / S control (keys.buyPressed). Offered first when a duct is just ahead.
  const SLD = () => ({ t: 'slide' });
  function ductAhead() { return slide.cool === 0 && (typeof tunnels !== 'undefined' && tunnels.some(t => t.x + t.w > player.x && t.x - (player.x + player.width) < 140 && player.y + player.height >= world.groundY - 12)); }
  function corruptAhead() { return typeof inFolders === 'function' && inFolders() && player.y + player.height >= world.groundY - 12 && corrupts.some(c => !c.spent && c.x + c.w > player.x + 4 && c.x - (player.x + player.width) < 85); }
  function foeAhead() {
    if (slide.cool !== 0 || slide.active || shieldActive > 0) return false;
    const front = player.x + player.width;
    return patrollers.some(e => e.x + e.width > player.x && e.x - front < 180 && e.x > player.x && Math.abs((e.y + e.height) - (player.y + player.height)) < 36);
  }
  function ramAhead() {
    if (typeof hwRams === 'undefined' || !hwRams.length) return false;
    const cx = player.x + player.width / 2;
    return player.y + player.height >= world.groundY - 12 && hwRams.some(r => r.state !== 'fixed' && r.x - cx >= 20 && r.x - cx <= 160);
  }
  function psuBreakerAhead() {
    if (typeof hwPsus === 'undefined' || !hwPsus.length) return false;
    const front = player.x + player.width;
    return player.y + player.height >= world.groundY - 12 && hwPsus.some(u => u.state !== 'fixed' && u.x - front >= -30 && u.x - front <= 50);
  }
  function psuSparksAhead() {
    if (typeof hwPsus === 'undefined' || !hwPsus.length) return false;
    const front = player.x + player.width;
    return player.y + player.height >= world.groundY - 12 && hwPsus.some(u => u.state !== 'fixed' && u.x + HW_PSU_STRIP_OFF + HW_PSU_STRIP_W > player.x + 4 && u.x + HW_PSU_STRIP_OFF - front < 85);
  }
  function gpuAhead() {
    if (typeof hwGpus === 'undefined' || !hwGpus.length || window.__apNoShoot || homingRings.length > 0) return false;
    const cost = typeof perk === 'function' ? perk('shotCost', SHOT_COST) : SHOT_COST;
    if (ringCount < cost) return false;
    const cx = player.x + player.width / 2;
    return hwGpus.some(g => g.state !== 'fixed' && g.x - cx >= 40 && g.x - cx <= 420);
  }
  function groundCands() {
    if (ductAhead() && !slide.active) return [SLD(), JMP(24, 1), RUN(1), JMP(16, 1), JMP(24, 1, 0, 14), RUN(0), RUN(-1)];
    if (gpuAhead()) return [SHOOT(1), RUN(1), JMP(16, 1), JMP(8, 1), RUN(0), RUN(-1)];
    if (psuBreakerAhead()) return [RUN(1, 6, 1), RUN(1), JMP(16, 1), JMP(24, 1), RUN(0), RUN(-1)];
    if (psuSparksAhead()) return [JMP(24, 1), JMP(16, 1), JMP(8, 1), RUN(1), JMP(24, 0), RUN(0), RUN(-1)];
    if (ramAhead()) return [JMP(8, 1), JMP(12, 1), JMP(16, 1), RUN(1), JMP(24, 1), RUN(0), RUN(-1)];
    if (foeAhead()) return [SLD(), JMP(16, 1), JMP(24, 1), RUN(1), JMP(8, 1), JMP(24, 1, 0, 14), RUN(0), RUN(-1)];
    if (corruptAhead()) return [JMP(16, 1), JMP(24, 1), JMP(8, 1), JMP(16, 1, 0, 10), JMP(24, 1, 0, 14), RUN(1), JMP(3, 1), JMP(24, 0), RUN(0), RUN(-1), JMP(16, -1)];
    return [RUN(1), JMP(16, 1), JMP(8, 1), JMP(24, 1), JMP(3, 1), JMP(16, 1, 0, 10), JMP(24, 1, 0, 14), JMP(24, 0), JMP(10, 0), RUN(0), RUN(-1), JMP(16, -1), JMP(24, 1, -1, 18)];
  }
  function cands() {
    if (arenaLocked && boss) return arenaCands();
    if (typeof zip !== 'undefined' && zip.active) return [RUN(1, 8), AIRJ(1)];
    if (!player.onGround) return [RUN(1), AIRJ(1), RUN(0), RUN(-1)];
    return groundCands();
  }
  function arenaCands() {
    const b = boss, cx = player.x + player.width / 2, bx = b.x + b.width / 2, to = bx >= cx ? 1 : -1, aw = -to;
    if (!player.onGround) return [RUN(aw), RUN(0), RUN(to)];
    if (!bossAlive()) return b.state === 'dead' ? [RUN(1), JMP(16, 1), RUN(0), RUN(-1)] : [RUN(0), RUN(-1), JMP(10, 0)];
    const out = [];
    const dist = Math.abs(bx - cx);
    const NA = window.__apNoAttack;
    if (!NA && !window.__apNoShoot && ringCount >= SHOT_COST && homingRings.length === 0 && dist > 120) out.push(SHOOT(to));
    const opening = b.state === 'stun' || b.state === 'rest' && b.next === 'idle' && b.t > 20 || (b.state === 'idle' && b.t > 24);
    if (opening && !NA) {
      if (dist < 90) out.push(RUN(to, 6, 1));
      out.push(JMP(24, to), JMP(24, to, 0, Math.max(4, Math.min(20, Math.round((dist - 40) / 10)))), RUN(to));
    }
    out.push(RUN(aw), JMP(4, 0), RUN(0), JMP(14, 0), JMP(24, aw), JMP(24, to), RUN(to), JMP(10, aw), RUN(aw, 2), RUN(0, 2));
    const seen = new Set(); return shuffle(out.filter(a => { const k = JSON.stringify(a); if (seen.has(k)) return false; seen.add(k); return true; }));
  }
  let SH = 0;   // candidate-order shuffle for retries (own LCG: never touches the game's seeded Math.random)
  function shuffle(a) { if (!SH) return a; for (let i = a.length - 1; i > 0; i--) { SH = (Math.imul(SH, 1103515245) + 12345) | 0; const j = ((SH >>> 8) % (i + 1)); const t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  function frame(d, j, k) {
    let g = 0; while (portChoice && g++ < 400) { update(); }   // USB port chooser: the game is frozen, she waits for the auto-pick
    if (dead()) return 'dead';
    keys.right = d > 0; keys.left = d < 0;
    if (j && !keys.jump) keys.jumpPressed = true;
    keys.jump = !!j;
    if (k) { if (!keys.attack) keys.attackPressed = true; keys.attack = true; } else keys.attack = false;
    update();
    if (dead()) return 'dead';
    if (folderOverlayOpen) return 'clear';
    return 'ok';
  }
  function stepAct(a) {
    let r = 'ok';
    if (window.__apSearching && boss && bossAlive() && boss.patsDone > (window.__apMaxPats || 40)) return 'dead';   // search only: no progress on the boss after 40 patterns = prune
    if (a.t === 'run') { for (let f = 0; f < a.n && r === 'ok'; f++) r = frame(a.d, !!a.j, a.k && f < a.n - 1); return r; }
    if (a.t === 'slide') { keys.buyPressed = true; const x0 = player.x; for (let f = 0; f < 110 && r === 'ok'; f++) { r = frame(1, false, false); if (f > 2 && !slide.active && player.x > x0 + 20) break; if (f > 20 && Math.abs(player.x - x0) < 1 && !slide.active) break; } return r; }
    if (a.t === 'shoot') { if (a.d !== player.facing) r = frame(a.d, false, false); if (r !== 'ok') return r; keys.right = keys.left = false; fireHomingRing(); for (let f = 0; f < 3 && r === 'ok'; f++) r = frame(0, false, false); return r; }
    keys.jump = false;
    for (let f = 0; f < 150 && r === 'ok'; f++) {
      r = frame(f < a.sw ? a.d1 : a.d2, f < a.h, false);
      if (f > 1 && player.onGround) break;
    }
    return r;
  }
  function search(opts) {
    SH = opts.shuffle | 0; window.__apMaxPats = opts.maxPats || 40;
    window.__apNoAttack = !!opts.noAttack; window.__apNoShoot = !!opts.noShoot; window.__apSearching = true;
    const DONE = opts.done ? new Function('return (' + opts.done + ');') : null;
    const STEP = opts.step || 4, MAXN = opts.maxNodes || 60000, MAXD = opts.maxDepth || 4000;
    // v0.4.4 (stairs): outside a locked boss arena, a branch that has gone opts.noProgress (120) actions without a new furthest x is pruned.
    //   Without it a non-dying run-right / jump-back cycle in front of an obstacle filled the whole stack (MAXD) instead of backtracking.
    const NP = opts.noProgress || 120;
    const stack = [{ sn: snap(), acts: cands(), i: 0, bx: player.x, bd: 0 }];
    const trace = [];
    let nodes = 0, best = 0, deaths = 0;
    while (stack.length) {
      if (++nodes > (arenaLocked ? MAXN * (opts.arenaMul || 3) : MAXN)) return { ok: false, why: 'budget', nodes, deaths, best, depth: stack.length };
      // v0.4.4 A1: (above) inside a locked boss arena the node budget is opts.arenaMul (3) times larger: the boss fight is the planner's hardest search
      const top = stack[stack.length - 1];
      if (top.i >= top.acts.length) { stack.pop(); continue; }
      restore(top.sn);
      const a = top.acts[top.i++];
      const r = stepAct(a);
      if (r === 'dead') { deaths++; continue; }
      trace.length = stack.length - 1; trace.push(a);
      if (player.x > best) { best = player.x; window.__bestTrace = trace.slice(); }
      if (r === 'clear' || (DONE && DONE())) return { ok: true, trace: trace.slice(), nodes, deaths, steps: trace.length };
      if (stack.length >= MAXD) return { ok: false, why: 'depth', nodes, hp: boss && boss.hp, st: boss && boss.state, bx: boss && Math.round(boss.x - arenaX), px: Math.round(player.x - arenaX), bits: ringCount, hits: boss && boss.hits, last: trace.slice(-12) };
      const nbx = Math.max(top.bx, player.x), nbd = player.x > top.bx + 1 ? stack.length : top.bd;
      if (!arenaLocked && stack.length - nbd > NP) { deaths++; continue; }
      stack.push({ sn: snap(), acts: cands(), i: 0, bx: nbx, bd: nbd });
    }
    return { ok: false, why: 'exhausted', nodes, deaths, best };
  }
  function replay(trace, step) {
    window.__apSearching = false;
    for (let i = 0; i < trace.length; i++) {
      const r = stepAct(trace[i]);
      if (r === 'dead') return { ok: false, at: i, x: player.x };
      if (r === 'clear') return { ok: i === trace.length - 1, at: i };
    }
    return { ok: false, at: trace.length, x: player.x, why: 'not cleared' };
  }
  window.AP = { snap, restore, seed, search, replay, stepAct, info: Object.fromEntries(ok) };
  return ok.map(x => x[0]);
}
'''
