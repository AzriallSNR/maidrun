#!/usr/bin/env node
'use strict';
// MAIDRUN shared LAN leaderboard. Node built-ins only (http, fs, path, os): nothing to npm install.
//
//   POST /api/scores   file one score record (v2+), dedupes by id
//   GET  /api/scores   ?mode=folders|endless&limit=N  -> top N, best first
//   GET  /api/health   liveness + record count
//
// Meant for the home network only: by default it refuses any client whose address is not private (LAN_ALLOW), and it
// should never be port-forwarded. Configuration is by environment variables (see README.md).
const http = require('http');
const fs = require('fs');
const path = require('path');
const net = require('net');

const VERSION = '1.0.0';
const env = process.env;
const num = (v, d) => { const n = Number(v); return Number.isFinite(n) && n > 0 ? n : d; };
const CFG = {
  host: env.HOST || '0.0.0.0',
  port: env.PORT === '0' ? 0 : num(env.PORT, 8787),
  dataDir: path.resolve(env.DATA_DIR || path.join(__dirname, 'data')),
  maxRecords: num(env.MAX_RECORDS, 2000),            // only the best N records are kept
  maxFileBytes: num(env.MAX_FILE_BYTES, 5 * 1024 * 1024),   // refuse to load / write a data file bigger than this
  maxBodyBytes: num(env.MAX_BODY_BYTES, 4096),
  ratePost: num(env.RATE_POST_PER_MIN, 30),          // POSTs per minute per IP
  rateGet: num(env.RATE_GET_PER_MIN, 240),           // GETs per minute per IP (health checks are not counted)
  lanAllow: (env.LAN_ALLOW || 'private').trim(),     // 'private' (default) | 'any' | comma list of IPv4 CIDRs e.g. 192.168.50.0/24
  cors: env.CORS_ORIGIN || '*',                      // '*' works for file:// (origin null) and the packaged app
  quiet: env.QUIET === '1',
};
const DATA_FILE = path.join(CFG.dataDir, 'scores.json');
const BAK_FILE = DATA_FILE + '.bak';
const log = (...a) => { if (!CFG.quiet) console.log(new Date().toISOString(), ...a); };

// ---------------------------------------------------------------- client address filter (LAN only)
function ip4ToInt(s) { const p = s.split('.').map(Number); return p.length === 4 && p.every(x => x >= 0 && x <= 255) ? ((p[0] * 16777216) + (p[1] << 16) + (p[2] << 8) + p[3]) >>> 0 : null; }
function parseCidr(c) { const [a, b] = c.trim().split('/'); const ip = ip4ToInt(a); const bits = b == null ? 32 : Number(b); if (ip == null || !(bits >= 0 && bits <= 32)) throw new Error('bad CIDR: ' + c); const mask = bits === 0 ? 0 : (0xffffffff << (32 - bits)) >>> 0; return { net: (ip & mask) >>> 0, mask }; }
const PRIVATE4 = ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '127.0.0.0/8', '169.254.0.0/16'].map(parseCidr);
const ALLOW4 = CFG.lanAllow === 'private' || CFG.lanAllow === 'any' ? null : CFG.lanAllow.split(',').filter(Boolean).map(parseCidr);
function normIp(a) { a = String(a || ''); if (a.startsWith('::ffff:') && net.isIPv4(a.slice(7))) return a.slice(7); return a; }
function lanOk(addr) {
  if (CFG.lanAllow === 'any') return true;
  const ip = normIp(addr);
  if (net.isIPv4(ip)) { const n = ip4ToInt(ip); return (ALLOW4 || PRIVATE4).some(c => ((n & c.mask) >>> 0) === c.net); }
  if (ALLOW4) return false;
  const l = ip.toLowerCase();                                   // IPv6: loopback, unique-local fc00::/7, link-local fe80::/10
  return l === '::1' || /^f[cd][0-9a-f]{2}:/.test(l) || /^fe[89ab][0-9a-f]:/.test(l);
}

// ---------------------------------------------------------------- storage (one JSON file, written atomically)
let records = [];                                  // sorted best-first
const byId = new Map();
const cmp = (a, b) => b.score - a.score || b.bits - a.bits || a.ts - b.ts || (a.id < b.id ? -1 : 1);
function loadFile(f) {
  const st = fs.statSync(f);
  if (st.size > CFG.maxFileBytes) throw new Error(f + ' is ' + st.size + ' bytes, over MAX_FILE_BYTES');
  const j = JSON.parse(fs.readFileSync(f, 'utf8'));
  if (!j || !Array.isArray(j.records)) throw new Error(f + ' has no records array');
  return j.records.map(r => validate(r, true).rec).filter(Boolean);
}
function load() {
  fs.mkdirSync(CFG.dataDir, { recursive: true });
  let list = [];
  if (fs.existsSync(DATA_FILE)) {
    try { list = loadFile(DATA_FILE); }
    catch (e) {
      log('ERROR reading ' + DATA_FILE + ': ' + e.message);
      if (!fs.existsSync(BAK_FILE)) throw new Error('data file unreadable and no backup: fix or delete ' + DATA_FILE);
      list = loadFile(BAK_FILE); log('recovered from ' + BAK_FILE);
    }
  }
  records = list.sort(cmp).slice(0, CFG.maxRecords);
  byId.clear(); for (const r of records) byId.set(r.id, r);
}
function save() {
  const body = JSON.stringify({ format: 1, saved: new Date().toISOString(), records });
  if (Buffer.byteLength(body) > CFG.maxFileBytes) throw new Error('data would exceed MAX_FILE_BYTES');
  const tmp = DATA_FILE + '.tmp-' + process.pid;
  const fd = fs.openSync(tmp, 'w');
  try { fs.writeSync(fd, body); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
  if (fs.existsSync(DATA_FILE)) fs.copyFileSync(DATA_FILE, BAK_FILE);     // one previous generation
  fs.renameSync(tmp, DATA_FILE);                                          // atomic replace
}

// ---------------------------------------------------------------- validation
const ID_RE = /^[A-Za-z0-9._-]{4,64}$/, BUILD_RE = /^[A-Za-z0-9._-]{0,32}$/, TOKEN_RE = /^[A-Za-z0-9_-]{0,32}$/;
const MODES = ['folders', 'endless'];
const MIN_TS = Date.UTC(2020, 0, 1), FUTURE_SLACK_MS = 2 * 24 * 3600 * 1000;
const isInt = (v, lo, hi) => typeof v === 'number' && Number.isInteger(v) && v >= lo && v <= hi;
function validate(r, fromDisk) {
  const bad = (m) => ({ error: m });
  if (!r || typeof r !== 'object' || Array.isArray(r)) return bad('body must be a JSON object');
  if (!isInt(r.v, 2, 99)) return bad('v must be an integer >= 2');
  if (typeof r.id !== 'string' || !ID_RE.test(r.id)) return bad('id must be 4-64 characters of A-Z a-z 0-9 . _ -');
  if (typeof r.name !== 'string') return bad('name must be a string');
  const name = r.name.replace(/[\u0000-\u001f\u007f<>]/g, '').trim();
  if (!name) return bad('name is empty');
  if (name.length > 16) return bad('name is longer than 16 characters');
  if (!isInt(r.score, 0, 50000000)) return bad('score must be an integer 0..50000000');
  if (!isInt(r.bits, 0, 1000000)) return bad('bits must be an integer 0..1000000');
  if (!isInt(r.dist, 0, 10000000)) return bad('dist must be an integer 0..10000000');
  if (!MODES.includes(r.mode)) return bad('mode must be folders or endless');
  if (!isInt(r.level, 0, 50)) return bad('level must be an integer 0..50');
  if (!isInt(r.retries, 0, 1000)) return bad('retries must be an integer 0..1000');
  if (typeof r.build !== 'string' || !BUILD_RE.test(r.build)) return bad('build must be a short version string');
  if (!isInt(r.ts, MIN_TS, fromDisk ? 8.64e15 : Date.now() + FUTURE_SLACK_MS)) return bad('ts must be a plausible epoch time in ms');
  const run = r.run == null ? '' : r.run, maid = r.maid == null ? '' : r.maid;
  if (typeof run !== 'string' || !TOKEN_RE.test(run)) return bad('run must be a short token');
  if (typeof maid !== 'string' || !TOKEN_RE.test(maid)) return bad('maid must be a short token');
  return { rec: { v: r.v, id: r.id, name, score: r.score, bits: r.bits, dist: r.dist, mode: r.mode, level: r.level, retries: r.retries, run, maid, build: r.build, ts: r.ts } };
}
// Same id again (the game re-files a run under its id after Retry folder or a rename): a better score replaces the row, the same
// score with a new name renames it, anything else is a harmless duplicate.
function upsert(rec) {
  const old = byId.get(rec.id);
  if (!old) {
    records.push(rec); records.sort(cmp); byId.set(rec.id, rec);
    while (records.length > CFG.maxRecords) byId.delete(records.pop().id);
    return { status: 'created', kept: byId.has(rec.id) };
  }
  if (rec.score > old.score || (rec.score === old.score && rec.name !== old.name)) {
    records.splice(records.indexOf(old), 1); records.push(rec); records.sort(cmp); byId.set(rec.id, rec);
    return { status: rec.score > old.score ? 'updated' : 'renamed', kept: true };
  }
  return { status: 'duplicate', kept: true };
}

// ---------------------------------------------------------------- http
const buckets = new Map();                         // ip|kind -> { t0, n }
function limited(ip, kind, max) {
  const now = Date.now(), k = ip + '|' + kind; let b = buckets.get(k);
  if (!b || now - b.t0 >= 60000) { b = { t0: now, n: 0 }; buckets.set(k, b); }
  b.n++;
  return b.n > max ? Math.max(1, Math.ceil((b.t0 + 60000 - now) / 1000)) : 0;
}
setInterval(() => { const now = Date.now(); for (const [k, b] of buckets) if (now - b.t0 >= 60000) buckets.delete(k); }, 60000).unref();

function send(res, code, obj, extra) {
  const body = JSON.stringify(obj);
  res.writeHead(code, Object.assign({
    'Content-Type': 'application/json; charset=utf-8', 'Content-Length': Buffer.byteLength(body), 'Cache-Control': 'no-store',
    'Access-Control-Allow-Origin': CFG.cors, 'Vary': 'Origin', 'X-Content-Type-Options': 'nosniff',
  }, extra || {}));
  res.end(body);
}
function readBody(req, cb) {
  let size = 0; const chunks = []; let done = false;
  const fin = (e, b) => { if (!done) { done = true; cb(e, b); } };
  req.on('data', (c) => { size += c.length; if (size > CFG.maxBodyBytes) { fin({ code: 413, msg: 'body too large' }); req.destroy(); } else chunks.push(c); });
  req.on('end', () => fin(null, Buffer.concat(chunks).toString('utf8')));
  req.on('error', () => fin({ code: 400, msg: 'request error' }));
}
function handle(req, res) {
  const ip = normIp(req.socket.remoteAddress);
  let u; try { u = new URL(req.url, 'http://x'); } catch (e) { return send(res, 400, { ok: false, error: 'bad url' }); }
  const p = u.pathname.replace(/\/+$/, '') || '/';
  if (!lanOk(ip)) { log('403 non-LAN client ' + ip + ' ' + req.method + ' ' + p); return send(res, 403, { ok: false, error: 'LAN clients only' }); }
  if (req.method === 'OPTIONS') {                                    // CORS preflight (also Chrome's private-network preflight)
    res.writeHead(204, { 'Access-Control-Allow-Origin': CFG.cors, 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Allow-Private-Network': 'true', 'Access-Control-Max-Age': '600', 'Vary': 'Origin', 'Content-Length': '0' });
    return res.end();
  }
  if (p === '/api/health') {
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { ok: false, error: 'method not allowed' }, { Allow: 'GET, HEAD, OPTIONS' });
    return send(res, 200, { ok: true, name: 'maidrun-leaderboard', version: VERSION, records: records.length, uptime: Math.round(process.uptime()), time: Date.now() });
  }
  if (p !== '/api/scores') return send(res, 404, { ok: false, error: 'not found' });
  if (req.method === 'GET') {
    const wait = limited(ip, 'get', CFG.rateGet);
    if (wait) return send(res, 429, { ok: false, error: 'rate limited' }, { 'Retry-After': String(wait) });
    const mode = u.searchParams.get('mode'), lim = u.searchParams.get('limit');
    if (mode && !MODES.includes(mode)) return send(res, 400, { ok: false, error: 'mode must be folders or endless' });
    let limit = 10;
    if (lim != null && lim !== '') { limit = Number(lim); if (!Number.isInteger(limit) || limit < 1) return send(res, 400, { ok: false, error: 'limit must be a positive integer' }); }
    limit = Math.min(limit, 100);
    const list = mode ? records.filter(r => r.mode === mode) : records;
    return send(res, 200, { ok: true, mode: mode || 'all', total: list.length, count: Math.min(limit, list.length), scores: list.slice(0, limit) });
  }
  if (req.method === 'POST') {
    const wait = limited(ip, 'post', CFG.ratePost);
    if (wait) return send(res, 429, { ok: false, error: 'rate limited' }, { 'Retry-After': String(wait) });
    const ct = String(req.headers['content-type'] || '').toLowerCase();
    if (ct && !ct.startsWith('application/json') && !ct.startsWith('text/plain')) { req.resume(); return send(res, 415, { ok: false, error: 'send JSON' }); }
    return readBody(req, (err, text) => {
      if (err) return send(res, err.code, { ok: false, error: err.msg });
      let j; try { j = JSON.parse(text); } catch (e) { return send(res, 400, { ok: false, error: 'invalid JSON' }); }
      const v = validate(j, false);
      if (v.error) return send(res, 400, { ok: false, error: v.error });
      const out = upsert(v.rec);
      if (out.status !== 'duplicate') {
        try { save(); } catch (e) { log('ERROR saving: ' + e.message); load(); return send(res, 500, { ok: false, error: 'could not save' }); }
        log(out.status + ' ' + v.rec.id + ' ' + v.rec.name + ' ' + v.rec.score + ' (' + v.rec.mode + ')');
      }
      return send(res, out.status === 'created' ? 201 : 200, { ok: true, status: out.status, id: v.rec.id });
    });
  }
  return send(res, 405, { ok: false, error: 'method not allowed' }, { Allow: 'GET, POST, OPTIONS' });
}

function start() {
  load();
  const server = http.createServer(handle);
  server.requestTimeout = 10000; server.headersTimeout = 8000; server.keepAliveTimeout = 5000; server.maxHeadersCount = 50;
  server.on('clientError', (e, s) => { try { s.end('HTTP/1.1 400 Bad Request\r\n\r\n'); } catch (x) {} });
  server.listen(CFG.port, CFG.host, () => {
    const a = server.address();
    log('maidrun-leaderboard ' + VERSION + ' listening on ' + a.address + ':' + a.port + ', ' + records.length + ' records, data ' + DATA_FILE + ', LAN_ALLOW=' + CFG.lanAllow);
    if (process.send) process.send({ ready: true, port: a.port });
  });
  const bye = () => { log('stopping'); server.close(() => process.exit(0)); setTimeout(() => process.exit(0), 2000).unref(); };
  process.on('SIGTERM', bye); process.on('SIGINT', bye);
  return server;
}
if (require.main === module) { try { start(); } catch (e) { console.error('FATAL: ' + e.message); process.exit(1); } }
module.exports = { validate, lanOk, start };
