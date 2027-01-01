#!/usr/bin/env python3
"""Targeted tests for MAIDRUN v0.4.15 GPU placement."""
import functools, http.server, json, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 0

# Per-folder counts from released v0.4.14, seeds 1..20 and all five folders.
KEYS = ["ram", "psu", "chips", "zips", "corrupts", "hills", "fans", "files", "tunnels", "clusters", "terminals"]
BASELINE = [
    [1,1,2,2,8,8,2,7,3,5,0],
    [1,1,2,2,14,8,2,8,3,4,0],
    [1,1,3,2,20,10,2,8,3,5,0],
    [1,1,3,2,26,10,2,8,3,5,0],
    [1,1,3,2,32,12,2,9,3,6,0],
    [1,1,2,2,8,8,2,9,3,5,0],
    [1,1,2,2,14,8,2,7,3,4,0],
    [1,1,3,2,20,10,2,7,3,4,0],
    [1,1,3,2,26,10,2,8,3,5,0],
    [1,1,3,2,32,12,2,7,3,4,0],
    [1,1,2,2,8,8,2,7,3,4,0],
    [1,1,2,2,14,8,2,8,3,4,0],
    [1,1,3,2,20,10,2,9,3,5,0],
    [1,1,3,2,26,10,2,7,3,4,0],
    [1,1,3,2,32,12,2,7,3,4,0],
    [1,1,2,2,8,8,2,8,3,5,0],
    [1,1,2,2,14,8,2,9,3,6,0],
    [1,1,3,2,20,10,2,8,3,5,0],
    [1,1,3,2,26,10,2,8,3,5,0],
    [1,1,3,2,32,12,2,7,3,5,0],
    [1,1,2,2,8,8,2,9,3,5,0],
    [1,1,2,2,14,8,2,7,3,4,0],
    [1,1,3,2,20,10,2,8,3,6,0],
    [1,1,3,2,26,10,2,9,3,5,0],
    [1,1,3,2,32,12,2,9,3,5,0],
    [1,1,2,2,8,8,2,7,3,5,0],
    [1,1,2,2,14,8,2,9,3,6,0],
    [1,1,3,2,20,10,2,7,3,4,0],
    [1,1,3,2,26,10,2,7,3,4,0],
    [1,1,3,2,32,12,2,7,3,4,0],
    [1,1,2,2,8,8,2,7,3,4,0],
    [1,1,2,2,14,8,2,7,3,4,0],
    [1,1,3,2,20,10,2,9,3,5,0],
    [1,1,3,2,26,10,2,8,3,5,0],
    [1,1,3,2,32,12,2,8,3,5,0],
    [1,1,2,2,8,8,2,9,3,6,0],
    [1,1,2,2,14,8,2,9,3,6,0],
    [1,1,3,2,20,10,2,9,3,7,0],
    [1,1,3,2,26,10,2,7,3,5,0],
    [1,1,3,2,32,12,2,8,3,6,0],
    [1,1,2,2,8,8,2,8,3,5,0],
    [1,1,2,2,14,8,2,7,3,4,0],
    [1,1,3,2,20,10,2,8,3,5,0],
    [1,1,3,2,26,10,2,9,3,5,0],
    [1,1,3,2,32,12,2,7,3,5,0],
    [1,1,2,2,8,8,2,9,3,6,0],
    [1,1,2,2,14,8,2,7,3,5,0],
    [1,1,2,2,20,10,2,8,3,5,0],
    [1,1,3,2,26,10,2,9,3,6,0],
    [1,1,3,2,32,12,2,9,3,7,0],
    [1,1,2,2,8,8,2,7,3,4,0],
    [1,1,2,2,14,8,2,9,3,6,0],
    [1,1,3,2,20,10,2,8,3,5,0],
    [1,1,3,2,26,10,2,7,3,5,0],
    [1,1,3,2,32,12,2,8,3,5,0],
    [1,1,2,2,8,8,2,8,3,5,0],
    [1,1,2,2,14,8,2,8,3,6,0],
    [1,0,1,2,20,10,2,9,3,6,0],
    [1,1,3,2,26,10,2,9,3,5,0],
    [1,1,3,2,32,12,2,8,3,6,0],
    [1,1,2,2,8,8,2,7,3,4,0],
    [1,1,2,2,14,8,2,8,3,5,0],
    [1,1,2,2,20,10,2,9,3,6,0],
    [1,1,3,2,26,10,2,9,3,5,0],
    [1,1,3,2,32,12,2,8,3,6,0],
    [1,1,2,2,8,8,2,9,3,5,0],
    [1,1,2,2,14,8,2,9,3,7,0],
    [1,1,3,2,20,10,2,7,3,4,0],
    [1,1,3,2,26,10,2,8,3,5,0],
    [1,1,3,2,32,12,2,8,3,5,0],
    [1,1,2,2,8,7,2,9,3,6,0],
    [1,1,2,2,14,8,2,9,3,5,0],
    [1,1,3,2,20,10,2,7,3,4,0],
    [1,1,3,2,26,10,2,7,3,5,0],
    [1,1,3,2,32,12,2,7,3,4,0],
    [1,1,2,2,8,8,2,8,3,5,0],
    [1,1,2,2,14,8,2,9,3,5,0],
    [1,1,3,2,20,10,2,9,3,6,0],
    [1,1,3,2,26,10,2,8,3,5,0],
    [1,1,3,2,32,12,2,8,3,6,0],
    [1,1,2,2,8,8,2,7,3,5,0],
    [1,1,2,2,14,8,2,9,3,5,0],
    [1,1,3,2,20,10,2,8,3,5,0],
    [1,1,3,2,26,10,2,9,3,5,0],
    [1,1,3,2,32,12,2,9,3,5,0],
    [1,1,2,2,8,8,2,8,3,5,0],
    [1,1,2,2,14,8,2,9,3,6,0],
    [1,1,3,2,20,10,2,7,3,4,0],
    [1,1,3,2,26,10,2,9,3,5,0],
    [1,1,3,2,32,12,2,8,3,5,0],
    [1,0,2,2,8,7,2,7,3,4,0],
    [1,1,2,2,14,8,2,8,3,6,0],
    [1,1,3,2,20,10,2,9,3,7,0],
    [1,1,3,2,26,10,2,7,3,5,0],
    [1,1,3,2,32,12,2,7,3,4,0],
    [1,1,2,2,8,7,2,8,3,5,0],
    [1,1,2,2,14,8,2,9,3,6,0],
    [1,1,3,2,20,10,2,9,3,5,0],
    [1,1,3,2,26,10,2,7,3,4,0],
    [1,1,3,2,32,12,2,9,3,5,0],
]

SETUP = """() => {
  window.requestAnimationFrame = () => 0;
  window.gen = (seed, fi) => {
    let S = (seed * 100 + fi + 1) | 0;
    Math.random = () => {
      S = (S + 0x6D2B79F5) | 0;
      let t = Math.imul(S ^ (S >>> 15), 1 | S);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    gameMode = 'folders'; folderIdx = fi; tutorialActive = false;
    resetWorld(0); generateWorld();
  };
  window.bit = (cx, opts) => {
    const r = Object.assign({ x: cx - RING_SIZE / 2, y: groundYAt(cx) - RING_FLOAT - RING_SIZE / 2,
                              size: RING_SIZE, collected: false }, opts || {});
    rings.push(r);
    return r;
  };
  window.floorBitsBefore = (x) => {
    const elevated = new Set(platforms.flatMap(p => p.rings || []));
    return rings.filter(r => {
      if (r.collected || elevated.has(r) || r.zip || r.fan || r.gpuId !== undefined) return false;
      const size = r.size || RING_SIZE, cx = r.x + size / 2;
      const height = groundYAt(cx) - (r.y + size / 2);
      return cx >= 0 && r.x + size < x && height >= 0 && height <= STAND_H &&
        groundSegments.some(s => !s.bridge && !s.rot && cx >= s.x && cx <= s.x + s.width) &&
        !corrupts.some(c => r.x + size > c.x && r.x < c.x + c.w);
    }).length;
  };
  window.stage = (ranges) => {
    gen(11, 1);
    groundSegments = ranges.map(([a, b]) => ({ x: a, width: b - a }));
    rings = []; platforms = []; corrupts = []; hills = []; tunnels = []; zipLines = []; fans = [];
    terminals = []; checkpoints = []; fclusters = []; cfiles = []; chips = []; pickups = [];
    patrollers = []; brutes = []; worms = []; spywares = []; flyers = []; hwReserved = [];
    return curFolder().len;
  };
}"""

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def main():
    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT / "game")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    failures = []
    def check(name, fn):
        try:
            detail = fn()
            print(f"PASS {name}" + (f" | {detail}" if detail is not None else ""), flush=True)
        except Exception as e:
            failures.append(name)
            print(f"FAIL {name} | {e}", flush=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
            pg = browser.new_page(viewport={"width": 960, "height": 540})
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html")
            pg.wait_for_function("typeof generateWorld === 'function'")
            pg.evaluate(SETUP)

            folders = pg.evaluate("""() => {
              const out = [];
              for (let seed = 1; seed <= 20; seed++) for (let fi = 0; fi < 5; fi++) {
                gen(seed, fi);
                const gpus = hwGpus.map(g => ({
                  x: g.x, frac: g.x / curFolder().len, bits: floorBitsBefore(g.x),
                  bounds: g.x >= 600 && g.x + HW_GPU_P2_OFF + HW_GPU_PLAT_W <= arenaX - 600,
                  ramps: !inHillSpan(...hwTotalSpan('gpu', g.x), 0)
                }));
                out.push({ seed, fi, gpus, info: hwPlaceInfo,
                  gpuPlatforms: platforms.filter(p => p.gpu).length,
                  counts: [hwRams.length, hwPsus.length, chips.length, zipLines.length, corrupts.length,
                           hills.length, fans.length, cfiles.length, tunnels.length, fclusters.length, terminals.length] });
              }
              return out;
            }""")
            gpus = [g for f in folders for g in f["gpus"]]

            def bits_rule():
                bad = [f for f in folders if any(g["bits"] < 45 for g in f["gpus"])]
                assert gpus and not bad, bad[:3]
                r = pg.evaluate("""() => {
                  const run = (n, late45) => {
                    const len = stage([[0, 30000]]);
                    for (let i = 0; i < n; i++) bit(1500 + i * 35);
                    // Raised, zip-line and collected bits must not make up a shortfall.
                    const raised = [];
                    for (let i = 0; i < 10; i++) {
                      const b = bit(1500 + i * 35); b.y -= 150; raised.push(b);
                      bit(1500 + i * 35, { zip: true });
                      bit(1500 + i * 35, { collected: true });
                    }
                    platforms.push({ x: 1450, w: 450, top: world.groundY - 150, rings: raised });
                    if (late45) bit(len * 0.62);
                    placeFolderHardware();
                    return { len, counted: hwMainFloorBits().length,
                             gpus: hwGpus.map(g => ({ x: g.x, bits: floorBitsBefore(g.x) })),
                             omitted: hwPlaceInfo.gpuOmitted };
                  };
                  return [run(44, false), run(45, false), run(44, true)];
                }""")
                few, enough, late = r
                assert few["counted"] == 44 and not few["gpus"] and few["omitted"] == 1, few
                assert len(enough["gpus"]) == 1 and enough["gpus"][0]["bits"] == 45, enough
                assert len(late["gpus"]) == 1 and late["gpus"][0]["x"] > late["len"] * 0.62 and late["gpus"][0]["bits"] == 45, late
                return f"{len(gpus)} GPUs, minimum {min(g['bits'] for g in gpus)} bits before; 44 bits rejected, 45 accepted"

            def existing_rules():
                bad = [f for f in folders if any(not g["bounds"] or not g["ramps"] for g in f["gpus"])]
                assert gpus and not bad, bad[:3]
                r = pg.evaluate("""() => {
                  const run = (mode) => {
                    stage([[0, 30000]]);
                    for (let i = 0; i < 44; i++) bit(800 + i * 30);
                    bit(mode === 'before45' ? 6000 : 2120);
                    let x = 3200;
                    if (mode === 'boss') x = Math.ceil((arenaX - 600 - HW_GPU_P2_OFF - HW_GPU_PLAT_W + 20) / 20) * 20;
                    const [a, b] = hwTotalSpan('gpu', x);
                    groundSegments = [{ x: 0, width: 2400 }, { x: mode === 'gap' ? a + 100 : a, width: mode === 'gap' ? b - a - 100 : b - a }];
                    if (mode === 'hill') hills = [{ x: x + 100, x1: x + 150, x2: x + 250, x3: x + 300, h: 80 }];
                    if (mode === 'tunnel') tunnels = [{ spanA: x - 100, spanB: x - 50 }];
                    if (mode === 'checkpoint') checkpoints = [{ x: x + 100 }];
                    placeFolderHardware();
                    return { x, frac: x / curFolder().len, gpus: hwGpus.map(g => g.x),
                             clear: hwGpus.every(g => {
                               const [l, h] = hwTotalSpan('gpu', g.x);
                               return !platforms.some(p => !p.gpu && l < p.x + p.w && h > p.x) &&
                                      !corrupts.some(c => l < c.x + c.w && h > c.x);
                             }) };
                  };
                  const out = {};
                  for (const mode of ['open', 'before45', 'gap', 'hill', 'tunnel', 'checkpoint', 'boss']) out[mode] = run(mode);
                  return out;
                }""")
                assert r["open"]["gpus"] == [3200] and r["open"]["frac"] < 0.4 and r["open"]["clear"], r
                for mode in ["before45", "gap", "hill", "tunnel", "checkpoint", "boss"]:
                    assert not r[mode]["gpus"], (mode, r)
                return "GPU allowed at 3200 after 45 bits; lacks bits, gap, hill, tunnel, checkpoint and boss-area spots rejected"

            def no_valid_spot():
                omitted = [f for f in folders if not f["gpus"]]
                for f in folders:
                    expected = 0 if f["gpus"] else 1
                    assert f["info"]["gpuOmitted"] == expected, f
                    assert f["gpuPlatforms"] == 2 * len(f["gpus"]), f
                r = pg.evaluate("""() => {
                  const out = {};
                  for (const mode of ['none', 'early_floor']) {
                    stage([[0, arenaX]]);
                    if (mode !== 'none') for (let i = 0; i < 60; i++) bit(1500 + i * 35);
                    if (mode === 'early_floor') {
                      // Enough bits exist, but every spot after them is blocked by a hill.
                      hills = [{ x: 3600, x1: 3700, x2: arenaX - 100, x3: arenaX, h: 80 }];
                    }
                    placeFolderHardware();
                    out[mode] = { gpus: hwGpus.length, gpuPlatforms: platforms.filter(p => p.gpu).length,
                                  info: hwPlaceInfo, ram: hwRams.length, psu: hwPsus.length };
                  }
                  return out;
                }""")
                for mode, v in r.items():
                    assert v["gpus"] == 0 and v["gpuPlatforms"] == 0, (mode, v)
                    assert v["info"]["gpu"] is None and v["info"]["gpuOmitted"] == 1 and "gpu" in v["info"]["omitted"], (mode, v)
                return f"{len(gpus)}/100 folders have a GPU; {len(omitted)} omitted and counted"

            def other_counts():
                assert len(folders) == len(BASELINE) == 100
                base_lengths = [24000, 27000, 30000, 33000, 36000]
                old_length = 20 * sum(base_lengths)
                new_length = sum(cur for cur in [b * (1 + i / 10) for b, i in zip(base_lengths, range(5)) for _ in range(20)])
                ratios = {}
                for i, k in enumerate(KEYS):
                    before = sum(row[i] for row in BASELINE)
                    now = sum(f["counts"][i] for f in folders)
                    if before == 0:
                        assert now == 0, (k, now)
                        continue
                    ratios[k] = round((now / new_length) / (before / old_length), 3)
                bad = {k: v for k, v in ratios.items() if not 0.85 <= v <= 1.15}
                assert not bad, (bad, ratios)
                return f"density per unit length matches v0.4.14 across 100 folders: {ratios}"

            def endless():
                r = pg.evaluate("""() => {
                  gen(11, 0);
                  gameMode = 'endless'; tutorialActive = false; resetWorld(0);
                  let maxGpu = 0, maxPlatforms = 0;
                  for (let x = 0; x < 40000; x += 1000) {
                    camera.x = x; generateWorld(); placeFolderHardware();
                    maxGpu = Math.max(maxGpu, hwGpus.length);
                    maxPlatforms = Math.max(maxPlatforms, platforms.filter(p => p.gpu).length);
                  }
                  return { maxGpu, maxPlatforms };
                }""")
                assert r == {"maxGpu": 0, "maxPlatforms": 0}, r
                return "Endless has no GPUs"

            check("GPU requires at least 45 earlier main-floor bits", bits_rule)
            check("GPU keeps existing placement rules and may appear early after 45 bits", existing_rules)
            check("Folder with no valid spot gets no GPU", no_valid_spot)
            check("Other objects' placement densities are unchanged", other_counts)
            check("Endless still has no GPUs", endless)
            if errors:
                failures.append("page errors")
                print("FAIL page errors", errors)
            browser.close()
    finally:
        srv.shutdown()
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
