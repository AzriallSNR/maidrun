# MAIDRUN shared leaderboard (home LAN)

One small server so everyone at home plays against the same high-score table. Node built-ins only (no `npm install`), scores in a single JSON file.
It is **for the home network only**: do not port-forward it. By default it also refuses any client whose address is not private (`LAN_ALLOW=private`).

| | |
|---|---|
| Default port | **8787** (change with `PORT`) |
| Default bind | `0.0.0.0` (change with `HOST`, e.g. `192.168.50.11` for the LAN interface only) |
| Game URL | `http://<server-ip>:8787`, e.g. `http://192.168.50.11:8787` |
| Data | `scores.json` (+ `scores.json.bak`, the previous version) in `DATA_DIR` |
| Needs | Node 18+ (or Docker) |

## API

* `GET /api/health` -> `{"ok":true,"name":"maidrun-leaderboard","version":"1.0.0","records":12,...}`
* `GET /api/scores?mode=folders|endless&limit=10` -> `{"ok":true,"total":..,"count":..,"scores":[...]}`, best first (score, then bits, then oldest). `limit` is 1..100, default 10.
* `POST /api/scores` with a JSON record (the game sends these):
  `{"v":2,"id":"...","name":"Sam","score":1200,"bits":14,"dist":420,"mode":"folders","level":2,"retries":0,"build":"20261213d","ts":1797180219000}`
  (optional `run`, `maid`). Answers `201 created`, `200 duplicate|updated|renamed`, `400` with a reason for a bad record, `413` too big, `415` not JSON, `429` rate limited, `403` non-LAN client.
  The same `id` again never makes a second row: a higher score replaces the row (Retry folder), the same score with a new name renames it, anything else is ignored.
* CORS: `Access-Control-Allow-Origin: *` plus preflight (`OPTIONS`) answers, including `Access-Control-Allow-Private-Network`, so the page can be `file://`, the desktop app, or served from another LAN host.

Limits: record body 4 KB, 30 POSTs and 240 GETs per minute per IP, best 2000 records kept, data file at most 5 MB. All are environment variables (see `leaderboard.env.example`).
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
