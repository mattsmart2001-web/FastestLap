'use strict';

const express = require('express');
const http    = require('http');
const WebSocket = require('ws');
const fs   = require('fs');
const path = require('path');

// ─── Config ───────────────────────────────────────────────────────────────────

const configPath = path.join(__dirname, 'config.json');
let config = {};

if (fs.existsSync(configPath)) {
  try { config = JSON.parse(fs.readFileSync(configPath, 'utf8')); }
  catch (e) { console.error('[ERROR] Invalid config.json:', e.message); }
} else {
  console.warn('[WARN] config.json not found — Twitch chat disabled.');
  console.warn('[WARN] Copy config.example.json → config.json to enable Twitch.\n');
}

const PORT = config.port || 3000;

// Points formula — override via config.points
const PTS = Object.assign({
  base: 100,      // max points for a perfect guess
  perSecond: 15,  // points deducted per second off
  min: 5,         // floor — everyone who guesses gets at least this
  bonus1st: 25,   // bonus for closest guess in the round
  bonus2nd: 10,
  bonus3rd: 5,
}, config.points || {});

// ─── Score Storage ─────────────────────────────────────────────────────────────

const SCORES_FILE = path.join(__dirname, 'data', 'scores.json');

function loadScores() {
  if (!fs.existsSync(SCORES_FILE)) return {};
  try { return JSON.parse(fs.readFileSync(SCORES_FILE, 'utf8')); }
  catch (e) { console.error('[ERROR] Could not load scores:', e.message); return {}; }
}

function saveScores() {
  fs.mkdirSync(path.dirname(SCORES_FILE), { recursive: true });
  fs.writeFileSync(SCORES_FILE, JSON.stringify(scores, null, 2));
}

let scores = loadScores();

// ─── Round State ───────────────────────────────────────────────────────────────
//
//  state:  'idle'    — no active round
//          'open'    — accepting predictions via !lap
//          'closed'  — no more predictions, waiting for actual time
//

let round = { state: 'idle', description: '', predictions: {} };

// ─── Helpers ───────────────────────────────────────────────────────────────────

/**
 * Parse a lap time string to seconds (float).
 * Accepts:  1:42.5   1:42.567   1:42   102.5   102
 * Returns null for invalid / out-of-range input.
 */
function parseTime(s) {
  s = String(s).trim();

  // M:SS  or  M:SS.mmm
  const cm = s.match(/^(\d{1,2}):([0-5]\d)(?:\.(\d{1,3}))?$/);
  if (cm) {
    return +cm[1] * 60 + +cm[2] + (cm[3] ? +cm[3].padEnd(3, '0') / 1000 : 0);
  }

  // Raw seconds  SS  or  SS.mmm  (sanity-clamped 20-600 s)
  const rm = s.match(/^(\d+)(?:\.(\d{1,3}))?$/);
  if (rm) {
    const t = +rm[1] + (rm[2] ? +rm[2].padEnd(3, '0') / 1000 : 0);
    if (t >= 20 && t <= 600) return t;
  }

  return null;
}

/** Format seconds → M:SS.mmm */
function formatTime(sec) {
  const m  = Math.floor(sec / 60);
  const s  = Math.floor(sec % 60);
  const ms = Math.round((sec % 1) * 1000);
  return `${m}:${String(s).padStart(2, '0')}.${String(ms).padStart(3, '0')}`;
}

/** Points for a diff (seconds) */
function calcPoints(diff) {
  return Math.max(PTS.min, Math.round(PTS.base - diff * PTS.perSecond));
}

/** Top-N leaderboard array */
function getLeaderboard(n = 10) {
  return Object.values(scores)
    .sort((a, b) => b.totalPoints - a.totalPoints)
    .slice(0, n);
}

// ─── Game Actions ──────────────────────────────────────────────────────────────

function openRound(desc) {
  if (round.state !== 'idle') return false;
  round = {
    state: 'open',
    description: desc || 'Lap Time Prediction',
    predictions: {},
  };
  broadcast({ type: 'round_open', description: round.description });
  return true;
}

function closeRound() {
  if (round.state !== 'open') return false;
  round.state = 'closed';
  broadcast({ type: 'round_closed', count: Object.keys(round.predictions).length });
  return true;
}

function resolveRound(actualSec) {
  if (round.state !== 'open' && round.state !== 'closed') return null;

  // Rank predictions by proximity to actual time
  const entries = Object.values(round.predictions)
    .map(p => ({ ...p, diff: Math.abs(p.sec - actualSec), delta: p.sec - actualSec }))
    .sort((a, b) => a.diff - b.diff);

  // Award points and update persistent scores
  const bonuses = [PTS.bonus1st, PTS.bonus2nd, PTS.bonus3rd];
  entries.forEach((e, i) => {
    e.points   = calcPoints(e.diff) + (bonuses[i] || 0);
    e.position = i + 1;

    if (!scores[e.key]) {
      scores[e.key] = { display: e.display, totalPoints: 0, wins: 0, guesses: 0, sumDiff: 0 };
    }
    const s = scores[e.key];
    s.display      = e.display;
    s.totalPoints += e.points;
    s.wins        += i === 0 ? 1 : 0;
    s.guesses     += 1;
    s.sumDiff     += e.diff;
  });

  saveScores();
  round.state = 'idle';

  broadcast({
    type:       'results',
    actual:     actualSec,
    actualFmt:  formatTime(actualSec),
    results:    entries.slice(0, 10).map(e => ({
      pos:     e.position,
      display: e.display,
      raw:     e.raw,
      diff:    e.diff,
      delta:   e.delta,
      points:  e.points,
    })),
    leaderboard: getLeaderboard(8),
  });

  // Auto-return to leaderboard view after 25 s
  setTimeout(() => {
    broadcast({ type: 'show_leaderboard', leaderboard: getLeaderboard(8) });
  }, 25000);

  return entries;
}

function cancelRound() {
  if (round.state === 'idle') return false;
  round = { state: 'idle', description: '', predictions: {} };
  broadcast({ type: 'round_idle', leaderboard: getLeaderboard(8) });
  return true;
}

function addPrediction(key, display, raw) {
  if (round.state !== 'open') return false;
  const sec = parseTime(raw);
  if (sec === null) return false;
  round.predictions[key] = { key, display, raw, sec };
  broadcast({
    type:    'prediction',
    display,
    raw,
    count:   Object.keys(round.predictions).length,
  });
  return true;
}

// ─── WebSocket Server ──────────────────────────────────────────────────────────

const app    = express();
const server = http.createServer(app);
const wss    = new WebSocket.Server({ server });

function broadcast(msg) {
  const data = JSON.stringify(msg);
  for (const ws of wss.clients) {
    if (ws.readyState === WebSocket.OPEN) ws.send(data);
  }
}

wss.on('connection', ws => {
  // Sync new client to current state immediately
  ws.send(JSON.stringify({
    type:        'init',
    state:       round.state,
    description: round.description,
    count:       Object.keys(round.predictions).length,
    leaderboard: getLeaderboard(8),
  }));
});

// ─── REST API (Admin Panel) ────────────────────────────────────────────────────

app.use(express.static(path.join(__dirname, 'public')));
app.use(express.json());

app.get('/api/state', (_, res) => res.json({
  state:       round.state,
  description: round.description,
  count:       Object.keys(round.predictions).length,
}));

app.get('/api/leaderboard', (_, res) => res.json(getLeaderboard(50)));

app.post('/api/open', (req, res) => {
  const ok = openRound(req.body?.description);
  res.json({ ok, state: round.state });
});

app.post('/api/close', (_, res) => {
  const ok = closeRound();
  res.json({ ok, state: round.state });
});

app.post('/api/result', (req, res) => {
  const sec = parseTime(req.body?.time || '');
  if (sec === null) return res.status(400).json({ error: 'Invalid time format. Use M:SS.mmm' });
  const results = resolveRound(sec);
  if (!results) return res.status(400).json({ error: 'No active round to resolve' });
  res.json({ ok: true, count: results.length });
});

app.post('/api/cancel', (_, res) => {
  res.json({ ok: cancelRound(), state: round.state });
});

// Manually inject a prediction (for testing via admin panel)
app.post('/api/predict', (req, res) => {
  const { username, time } = req.body || {};
  if (!username || !time) return res.status(400).json({ error: 'username and time required' });
  const ok = addPrediction(username.toLowerCase(), username, time);
  res.json({ ok, error: ok ? undefined : 'Predictions not open or invalid time' });
});

app.post('/api/reset', (_, res) => {
  scores = {};
  saveScores();
  broadcast({ type: 'show_leaderboard', leaderboard: [] });
  res.json({ ok: true });
});

// ─── Twitch Chat Integration ───────────────────────────────────────────────────

const tw = config.twitch || {};

if (tw.channel && tw.oauthToken) {
  const tmi = require('tmi.js');

  const isPrivileged = tags =>
    tags.badges?.broadcaster === '1' ||
    tags.mod === true ||
    (config.mods || []).map(m => m.toLowerCase()).includes(tags.username);

  const client = new tmi.Client({
    options:  { debug: false },
    identity: { username: tw.botUsername || tw.channel, password: tw.oauthToken },
    channels: [tw.channel],
  });

  client.on('message', (ch, tags, msg, self) => {
    if (self) return;

    const text    = msg.trim();
    const lower   = text.toLowerCase();
    const display = tags['display-name'] || tags.username;
    const key     = tags.username.toLowerCase();

    // ── Viewer commands ──────────────────────────────────────────────────────

    if (lower.startsWith('!lap ')) {
      if (round.state !== 'open') {
        client.say(ch, `@${display} Predictions aren't open right now. Wait for the streamer!`);
        return;
      }
      const raw      = text.slice(5).trim();
      const isUpdate = !!round.predictions[key];
      if (addPrediction(key, display, raw)) {
        client.say(ch, isUpdate
          ? `@${display} updated prediction → ${raw} ⏱`
          : `@${display} predicted ${raw} ⏱`);
      } else {
        client.say(ch, `@${display} Invalid format. Try: !lap 1:42.500`);
      }
      return;
    }

    if (lower === '!myiq') {
      const s = scores[key];
      if (!s) {
        client.say(ch, `@${display} No predictions yet — use !lap M:SS.mmm to compete!`);
      } else {
        const avg = (s.sumDiff / s.guesses).toFixed(3);
        client.say(ch, `@${display} Racing IQ: ${s.totalPoints} pts | ${s.wins} wins | ${s.guesses} guesses | avg ±${avg}s`);
      }
      return;
    }

    if (lower === '!top5') {
      const top = getLeaderboard(5);
      if (!top.length) {
        client.say(ch, 'No Racing IQ scores yet! Use !lap M:SS.mmm to start competing!');
        return;
      }
      client.say(ch, '🏎 Racing IQ: ' + top.map((p, i) => `${i + 1}. ${p.display} (${p.totalPoints})`).join(' | '));
      return;
    }

    // ── Broadcaster / Mod commands ────────────────────────────────────────────

    if (!isPrivileged(tags)) return;

    if (lower.startsWith('!openguess')) {
      const desc = text.slice(10).trim() || 'Lap Time Prediction';
      if (openRound(desc)) {
        client.say(ch, `🏁 Predictions OPEN! Type !lap M:SS.mmm to guess the lap time. (${desc})`);
      } else {
        client.say(ch, 'A round is already in progress. Use !cancelguess first.');
      }
      return;
    }

    if (lower === '!closeguess') {
      if (closeRound()) {
        const n = Object.keys(round.predictions).length;
        client.say(ch, `Predictions CLOSED — ${n} entr${n !== 1 ? 'ies' : 'y'} received!`);
      }
      return;
    }

    if (lower.startsWith('!lapresult ')) {
      const raw = text.slice(11).trim();
      const sec = parseTime(raw);
      if (!sec) { client.say(ch, 'Invalid time. Try: !lapresult 1:43.200'); return; }
      const results = resolveRound(sec);
      if (!results) { client.say(ch, 'No active round to resolve.'); return; }
      if (!results.length) {
        client.say(ch, `Actual: ${formatTime(sec)} — no predictions were made this round.`);
        return;
      }
      const w = results[0];
      client.say(ch,
        `🏎 Actual: ${formatTime(sec)} | 🥇 ${w.display} was closest! (${w.raw}, Δ${w.diff.toFixed(3)}s, +${w.points} pts)`);
      return;
    }

    if (lower === '!cancelguess') {
      if (cancelRound()) client.say(ch, 'Round cancelled. No points awarded.');
      return;
    }
  });

  client.connect()
    .then(()  => console.log(`[Twitch] Connected to #${tw.channel}`))
    .catch(e  => console.error('[Twitch] Connection error:', e.message));

} else {
  console.log('[INFO] Twitch not configured — running in admin-panel-only mode.');
}

// ─── Start ─────────────────────────────────────────────────────────────────────

server.listen(PORT, () => {
  console.log(`\n🏎  FastestLap running on http://localhost:${PORT}`);
  console.log(`   Overlay:     http://localhost:${PORT}/overlay.html`);
  console.log(`   Admin Panel: http://localhost:${PORT}/admin.html\n`);
});
