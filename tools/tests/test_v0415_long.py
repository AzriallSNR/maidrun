#!/usr/bin/env python3
"""Targeted tests for MAIDRUN v0.4.15 longer folders."""
import functools, http.server, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v0415 import Quiet, SETUP

ROOT = Path(__file__).resolve().parents[2]
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 0

BASE_LENGTHS = [24000, 27000, 30000, 33000, 36000]
# Totals over seeds 1..20 and each folder, measured before folders were lengthened.
BASELINE = [
  {
    "ram": 20,
    "psu": 19,
    "chips": 40,
    "zips": 40,
    "corrupts": 160,
    "hills": 157,
    "fans": 40,
    "files": 158,
    "tunnels": 60,
    "bits": 8558,
    "enemies": 209,
    "checkpoints": 40,
    "pickups": 70
  },
  {
    "ram": 20,
    "psu": 20,
    "chips": 40,
    "zips": 40,
    "corrupts": 280,
    "hills": 160,
    "fans": 40,
    "files": 165,
    "tunnels": 60,
    "bits": 9625,
    "enemies": 299,
    "checkpoints": 40,
    "pickups": 77
  },
  {
    "ram": 20,
    "psu": 19,
    "chips": 56,
    "zips": 40,
    "corrupts": 400,
    "hills": 200,
    "fans": 40,
    "files": 163,
    "tunnels": 60,
    "bits": 10569,
    "enemies": 388,
    "checkpoints": 40,
    "pickups": 83
  },
  {
    "ram": 20,
    "psu": 20,
    "chips": 60,
    "zips": 40,
    "corrupts": 520,
    "hills": 200,
    "fans": 40,
    "files": 160,
    "tunnels": 60,
    "bits": 11582,
    "enemies": 419,
    "checkpoints": 40,
    "pickups": 80
  },
  {
    "ram": 20,
    "psu": 20,
    "chips": 60,
    "zips": 40,
    "corrupts": 640,
    "hills": 240,
    "fans": 40,
    "files": 158,
    "tunnels": 60,
    "bits": 12554,
    "enemies": 586,
    "checkpoints": 40,
    "pickups": 92
  }
]
SIGNATURE = """() => {
  window.requestAnimationFrame = () => 0;
  const seed = () => {
    let S = 12345;
    Math.random = () => {
      S = (S + 0x6D2B79F5) | 0;
      let t = Math.imul(S ^ (S >>> 15), 1 | S);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
  const hash = v => {
    const s = JSON.stringify(v);
    let h = 2166136261;
    for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return (h >>> 0).toString(16);
  };
  const summary = () => {
    const xs = arr => arr.map(o => [o.x, o.y === undefined ? null : o.y, o.w === undefined ? null : o.w]);
    const data = {
      ground: groundSegments.map(g => [g.x, g.width]),
      rings: rings.map(r => [r.x, r.y]),
      platforms: platforms.map(p => [p.x, p.w, p.top]),
      hills: hills.map(h => [h.x, h.x3, h.rise]),
      tunnels: xs(tunnels), zips: zipLines.map(z => [z.x0, z.x1]),
      fans: fans.map(f => f.cx), files: xs(cfiles), corrupts: xs(corrupts),
      chips: chips.map(c => c.sx), checkpoints: checkpoints.map(k => k.x),
      enemies: xs(patrollers.concat(brutes, worms, spywares, flyers)),
      ram: hwRams.map(r => r.x), psu: hwPsus.map(p => p.x), gpu: hwGpus.map(g => g.x),
      arenaX
    };
    return { hash: hash(data), groundEnd: Math.max(...groundSegments.map(g => g.x + g.width)),
             arenaX, gpu: hwGpus.length, ram: hwRams.length, psu: hwPsus.length };
  };
  seed();
  gameMode = 'endless'; folderIdx = 4; tutorialActive = false;
  resetWorld(0);
  for (let x = 0; x < 52000; x += 1000) { camera.x = x; generateWorld(); }
  const endless = summary();

  seed();
  camera.x = 0;
  startTutorial('offer');
  const tutorial = summary();
  tutorial.goal = folderGoalX();
  tutorial.stations = TUTORIAL_STATIONS.length;
  tutorial.len = curFolder().len;
  tutorialActive = false;
  return { endless, tutorial };
}"""
EXPECTED_SIGNATURE = {'endless': {'hash': 'e2c28a42', 'groundEnd': 55093.707746475935, 'arenaX': 0, 'gpu': 0, 'ram': 0, 'psu': 0}, 'tutorial': {'hash': '2a334e65', 'groundEnd': 29400, 'arenaX': 0, 'gpu': 1, 'ram': 1, 'psu': 1, 'goal': 28200, 'stations': 15, 'len': 24000}}

class Silent(Quiet):
    pass

def main():
    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", PORT), functools.partial(Silent, directory=str(ROOT / "game")))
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

            data = pg.evaluate("""() => {
              const events = [];
              const originalReserve = reserveFolderFans;
              reserveFolderFans = function () {
                events.push({ folder: folderIdx, reserved: hwReserved.map(r => ({ kind: r.kind, x: r.x })),
                  existing: fanReserved.length + tunnels.length + zipLines.length + hills.length + cfiles.length + chips.length });
                return originalReserve();
              };
              const out = [];
              const overlap = (a, b, c, d) => a < d && b > c;
              try {
                for (let seed = 1; seed <= 20; seed++) for (let fi = 0; fi < 5; fi++) {
                  gen(seed, fi);
                  const c = { ram: hwRams.length, psu: hwPsus.length, chips: chips.length, zips: zipLines.length,
                    corrupts: corrupts.length, hills: hills.length, fans: fans.length, files: cfiles.length,
                    tunnels: tunnels.length, bits: rings.length,
                    enemies: patrollers.length + brutes.length + flyers.length + worms.length + spywares.length,
                    checkpoints: checkpoints.length, pickups: pickups.length };
                  const arenas = groundSegments.filter(g => g.arena);
                  const end = Math.max(...groundSegments.map(g => g.x + g.width));
                  const outside = hills.filter(h => h.x3 > arenaX).length +
                    tunnels.filter(t => t.x + t.w > arenaX).length +
                    zipLines.filter(z => z.x1 > arenaX).length +
                    checkpoints.filter(k => k.x >= arenaX).length +
                    hwRams.concat(hwPsus, hwGpus).filter(h => h.x >= arenaX).length;
                  let continuous = true, cover = groundSegments[0].x + groundSegments[0].width;
                  for (const g of groundSegments.slice(1)) {
                    if (g.x > cover + 0.01) continuous = false;
                    cover = Math.max(cover, g.x + g.width);
                  }
                  const gpuIssues = [];
                  for (const g of hwGpus) {
                    const [a, b] = hwTotalSpan('gpu', g.x);
                    const bodyB = g.x + HW_GPU_P2_OFF + HW_GPU_PLAT_W;
                    if (hwBitsBefore(g.x) < 45) gpuIssues.push('fewer than 45 bits');
                    if (!plainFloorOk(a, b)) gpuIssues.push('approach or body not flat');
                    if (inHillSpan(a, b, 0) || inTunnelSpan(a, b, 0)) gpuIssues.push('hill or slide tunnel');
                    if (bodyB > arenaX - 600) gpuIssues.push('boss distance');
                    if (fans.some(f => overlap(a, b, f.cx, f.platB))) gpuIssues.push('fan');
                    if (zipLines.some(z => overlap(a, b, z.x0 - 240, z.x1 + 120))) gpuIssues.push('zip line');
                    if (hwRams.some(r => overlap(a, b, ...hwTotalSpan('ram', r.x))) ||
                        hwPsus.some(u => overlap(a, b, ...hwTotalSpan('psu', u.x)))) gpuIssues.push('other hardware');
                    if (chips.some(c => overlap(a, b, c.sx - 50, c.sx + CHIP_TOTAL_W))) gpuIssues.push('chip');
                    if (corrupts.some(c => overlap(a, b, c.x, c.x + c.w))) gpuIssues.push('corrupted floor');
                  }
                  const slopeSpawns = [];
                  for (const [name, arr] of [['patroller', patrollers], ['brute', brutes], ['worm', worms], ['spyware', spywares]]) {
                    for (const e of arr) if (!e.plat && inExclusionZone(e.x, e.x + e.width)) slopeSpawns.push({ name, x: e.x });
                  }
                  for (const c of chips) if (inExclusionZone(c.sx, c.sx + CHIP_TOTAL_W)) slopeSpawns.push({ name: 'chip', x: c.sx });
                  for (const h of hwRams.concat(hwPsus, hwGpus)) if (inExclusionZone(h.x, h.x + 1)) slopeSpawns.push({ name: 'hardware', x: h.x });
                  spawnBoss();
                  out.push({ seed, fi, len: curFolder().len, arenaX, end,
                    arenas: arenas.map(g => ({ x: g.x, width: g.width })), continuous, outside,
                    boss: { x: boss.x, hp: boss.hp }, c,
                    reserved: hwReserved.map(r => r.x), gpus: hwGpus.map(g => g.x), gpuIssues, slopeSpawns });
                }
              } finally {
                reserveFolderFans = originalReserve;
              }
              return { out, events };
            }""")
            folders = data["out"]

            def lengths():
                got = sorted({(f["fi"], f["len"]) for f in folders})
                expected = [(i, round(n * (1 + i / 10))) for i, n in enumerate(BASE_LENGTHS)]
                assert got == expected, (got, expected)
                return ", ".join(str(n) for _, n in got)

            def unchanged_modes():
                got = pg.evaluate(SIGNATURE)
                assert got == EXPECTED_SIGNATURE, (got, EXPECTED_SIGNATURE)
                return "Endless and tutorial layouts match the previous build"

            def bosses():
                for f in folders:
                    info = {k: f[k] for k in ("seed", "fi", "len", "arenaX", "end", "arenas", "continuous", "outside", "boss")}
                    assert len(f["arenas"]) == 1, info
                    assert f["len"] <= f["arenaX"] < f["len"] + 700, info
                    a = f["arenas"][0]
                    assert a["x"] == f["arenaX"] and abs(a["x"] + a["width"] - f["end"]) < 0.01, info
                    assert f["continuous"] and f["outside"] == 0, info
                    assert f["arenaX"] <= f["boss"]["x"] < f["end"] and f["boss"]["hp"] > 0, info
                return "boss arena is at the end of all 100 folders"

            def densities():
                ratios = {}
                bad = []
                for k in BASELINE[0]:
                    old_total = sum(b[k] for b in BASELINE)
                    new_total = sum(f["c"][k] for f in folders)
                    ratio = (new_total / sum(f["len"] for f in folders)) / (old_total / (20 * sum(BASE_LENGTHS)))
                    ratios[k] = round(ratio, 3)
                    if not 0.85 <= ratio <= 1.15:
                        bad.append(("all", k, round(ratio, 3)))
                    for fi in range(5):
                        fs = [f for f in folders if f["fi"] == fi]
                        base = BASELINE[fi][k]
                        if not base:
                            continue
                        rr = (sum(f["c"][k] for f in fs) / sum(f["len"] for f in fs)) / (base / (20 * BASE_LENGTHS[fi]))
                        if not 0.75 <= rr <= 1.25:
                            bad.append((fi, k, round(rr, 3)))
                assert not bad, bad
                ram = sum(f["c"]["ram"] > 0 for f in folders)
                psu = sum(f["c"]["psu"] > 0 for f in folders)
                assert ram >= 80 and psu >= 80, (ram, psu)
                return f"density ratios: {ratios}"

            def gpu_first():
                assert len(data["events"]) == 100, len(data["events"])
                for e in data["events"]:
                    assert len(e["reserved"]) == 1 and e["reserved"][0]["kind"] == "gpu" and e["existing"] == 0, e
                bad = [f for f in folders if f["gpuIssues"] or f["slopeSpawns"] or len(f["gpus"]) != 1 or f["gpus"] != f["reserved"]]
                assert not bad, [{k: f[k] for k in ("seed", "fi", "reserved", "gpus", "gpuIssues", "slopeSpawns")} for f in bad[:5]]
                return "GPU reserved before other terrain in all 100 folders; spacing, bits, ramps and slides are clear"

            check("Folder lengths use multipliers 1.0 through 1.4", lengths)
            check("Endless and tutorial are unchanged", unchanged_modes)
            check("Boss arena remains at the end", bosses)
            check("Object densities per unit length are roughly unchanged", densities)
            check("GPU gets first pick and spawns stay off ramps and slides", gpu_first)
            if errors:
                failures.append("page errors")
                print("FAIL page errors", errors)
            browser.close()
    finally:
        srv.shutdown()
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
