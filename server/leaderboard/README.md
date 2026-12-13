# MAIDRUN shared leaderboard (home LAN)

One small server so everyone at home plays against the same high-score table: **one row per player** (their best run), with the maid they used. Node built-ins only (no `npm install`), scores in a single JSON file.
It is **for the home network only**: do not port-forward it. By default it also refuses any client whose address is not private (`LAN_ALLOW=private`).

| | |
|---|---|
| Default port | **8787** (change with `PORT`) |
| Default bind | `0.0.0.0` (change with `HOST`, e.g. `192.168.50.11` for the LAN interface only) |
| Game URL | `http://<server-ip>:8787`, e.g. `http://192.168.50.11:8787` |
| Data | `scores.json` (+ `scores.json.bak`, the previous version) in `DATA_DIR` |
| Needs | Node 18+ (or Docker) |

## The rules (version 1.1.0 and later)

* **One row per player.** A player is the name, trimmed, with runs of spaces collapsed and compared **case-insensitively**: "Jacen", "jacen " and "JACEN" are the same player. The row shows the name as it was last submitted with the best run.
* **Only a strictly higher score replaces a player's row.** A lower run, or a run with the *same* score, is ignored (answered `200`, status `ignored`): if Dad scores 800 and then 400, the 400 never shows; if Jacen then scores 1000 he moves above Dad.
* **Ties on the table go to whoever got the score first** (older `ts` wins).
* **The maid** each row was played with (`maid`) is stored and returned. It is checked against the 12 maid ids (`mara`, `kira`, `lyra`, `sera`, `iris`, `hera`, `aria`, `vess`, `suki`, `lexi`, `taka`, `kurumi`; the name "Mara-Jade" is accepted as `mara`, any case). Any other short token is stored as `?`, a missing one as an empty string (older records; the game shows a dash). Anything that is not a short token (letters, digits, `_`, `-`, at most 32) is rejected with `400`.
* **Renames.** The game files the player's best row again under the *same id* with the new name: the row moves to the new name (status `renamed`). If the new name already has a row, the two merge and the better score stays (status `merged`). The old name never keeps a ghost row.
* **Updating from 1.0.0**: just replace `server.js` and restart. On startup the old `scores.json` (which may hold several rows per name) is collapsed to the best row per name. Before it is rewritten, the untouched original is kept as `scores.json.pre-r23.bak` (made once) and, as always, the previous file becomes `scores.json.bak`. The log says `migrated ...`. Nothing else needs changing, and the game clients need no setting.
* **Old and new together.** Earlier games (v0.3.8 and before) keep working against this server (every answer is still `200`/`201`; they only see the one row per player). Newer games also work against a 1.0.0 server: it keeps every run, and the game collapses the rows to one per player when it shows them.

## API

* `GET /api/health` -> `{"ok":true,"name":"maidrun-leaderboard","version":"1.1.0","rules":"one-row-per-player","players":12,...}` (`records` is the same number)
* `GET /api/scores?mode=folders|endless&limit=10` -> `{"ok":true,"total":..,"count":..,"scores":[...]}`, one row per player, best first (score, then whoever got it first). `limit` is 1..100, default 10. A `mode` filter lists the players whose best run was in that mode.
* `POST /api/scores` with a JSON record (the game sends these):
  `{"v":2,"id":"...","name":"Sam","score":1200,"bits":14,"dist":420,"mode":"folders","level":2,"retries":0,"build":"20261213d","ts":1797180219000}`
  (optional `run`, `maid`). Answers `201`/`200` (see above), `400` with a reason for a bad record, `413` too big, `415` not JSON, `429` rate limited, `403` non-LAN client.
  Answers `201` for a new player; `200` with `status` `updated` (higher than the player's row), `renamed`, `merged`, `ignored` (lower or equal score) or `duplicate` (the same record again).
* CORS: `Access-Control-Allow-Origin: *` plus preflight (`OPTIONS`) answers, including `Access-Control-Allow-Private-Network`, so the page can be `file://`, the desktop app, or served from another LAN host.

Limits: record body 4 KB, 30 POSTs and 240 GETs per minute per IP, best 2000 players kept, data file at most 5 MB. All are environment variables (see `leaderboard.env.example`).
Validation: name 1-16 characters (control characters and `<>` removed), score 0..50,000,000, bits, dist, level, retries as sane integers, mode `folders` or `endless`, ts a real time (at most 2 days ahead), id 4-64 characters of `A-Za-z0-9._-`.

## Run it by hand

```sh
cd server/leaderboard
PORT=8787 node server.js            # data goes to ./data/scores.json
```

## Option A: Docker Compose

```sh
cd server/leaderboard
mkdir -p data && sudo chown 1000:1000 data
LB_BIND=192.168.50.11 docker compose up -d --build     # publishes 192.168.50.11:8787 only
docker compose logs -f
docker compose stop            # stop;  docker compose up -d  to start;  docker compose down  to remove the container (data stays in ./data)
```

`LB_BIND` (default `192.168.50.11`) is the address the port is published on, `LB_PORT` the host port.

## Option B: systemd (no Docker)

```sh
sudo install -d /opt/maidrun-leaderboard
sudo install -m 644 server.js package.json /opt/maidrun-leaderboard/
sudo install -m 644 maidrun-leaderboard.service /etc/systemd/system/
# optional settings:  sudo cp leaderboard.env.example /etc/default/maidrun-leaderboard   (then edit)
sudo systemctl daemon-reload && sudo systemctl enable --now maidrun-leaderboard
systemctl status maidrun-leaderboard      # logs: journalctl -u maidrun-leaderboard -f
sudo systemctl stop maidrun-leaderboard   # stop;  start / restart likewise
```

Data lives in `/var/lib/maidrun-leaderboard/scores.json`. Uses `/usr/bin/node`; edit `ExecStart` if Node is elsewhere.

## Firewall (recommended)

Allow the port from the LAN only, e.g. `sudo ufw allow from 192.168.50.0/24 to any port 8787 proto tcp`. Never add a router port-forward.

## Backup, restore, reset

(On the first start of 1.1.0 over an older file, `scores.json.pre-r23.bak` holds the untouched original.)

* **Backup**: copy `scores.json` (safe while running: the server only replaces it atomically). `./backup.sh [data-dir] [backup-dir]` makes a dated copy and keeps the newest 30.
* **Restore**: stop the server, put the file back as `scores.json`, start it.
* **Reset** (empty the table): stop the server, delete `scores.json` and `scores.json.bak`, start it. Players' own devices keep a local copy of their runs, and a cached copy of the shared list that is replaced at the next refresh.
* If `scores.json` is damaged the server falls back to `scores.json.bak`; if both are unusable it refuses to start and says so (it never overwrites data it cannot read).

## Check it

```sh
curl http://192.168.50.11:8787/api/health
curl 'http://192.168.50.11:8787/api/scores?limit=5'
```

In the game: title screen, press **S** (or click the SCORES chip, top left), enter the URL, Save. The chip shows ONLINE, OFFLINE (queued N) or LOCAL.
