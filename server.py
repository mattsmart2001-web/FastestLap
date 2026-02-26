#!/usr/bin/env python3
"""FastestLap — Lap Time Prediction server  (Python / Flask)"""

import json
import os
import re
import socket
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_sock import Sock

# ─── Config ───────────────────────────────────────────────────────────────────

BASE_DIR    = Path(__file__).parent
CONFIG_FILE = BASE_DIR / 'config.json'
SCORES_FILE = BASE_DIR / 'data' / 'scores.json'

config = {}
if CONFIG_FILE.exists():
    try:
        with open(CONFIG_FILE) as f:
            config = json.load(f)
    except Exception as e:
        print(f'[ERROR] Invalid config.json: {e}')
else:
    print('[WARN] config.json not found — Twitch chat disabled.')
    print('[WARN] Copy config.example.json → config.json to enable Twitch.\n')

PORT = config.get('port', 3000)

_pts = config.get('points', {})
PTS_BASE      = _pts.get('base',      100)
PTS_PER_SEC   = _pts.get('perSecond',  15)
PTS_MIN       = _pts.get('min',         5)
PTS_BONUS_1ST = _pts.get('bonus1st',   25)
PTS_BONUS_2ND = _pts.get('bonus2nd',   10)
PTS_BONUS_3RD = _pts.get('bonus3rd',    5)

# ─── Score Persistence ─────────────────────────────────────────────────────────

def load_scores():
    if SCORES_FILE.exists():
        try:
            with open(SCORES_FILE) as f:
                return json.load(f)
        except Exception as e:
            print(f'[ERROR] Could not load scores: {e}')
    return {}

def save_scores():
    SCORES_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SCORES_FILE, 'w') as f:
        json.dump(scores, f, indent=2)

scores      = load_scores()
scores_lock = threading.Lock()

# ─── Round State ───────────────────────────────────────────────────────────────
#  state:  'idle'    — no active round
#          'open'    — accepting !lap predictions
#          'closed'  — locked, waiting for actual time

round_state = {
    'state':       'idle',
    'description': '',
    'predictions': {},  # key → {key, display, raw, sec}
}
round_lock = threading.Lock()

# ─── Helpers ───────────────────────────────────────────────────────────────────

def parse_time(s):
    """Parse M:SS.mmm or SS.mmm into float seconds. Returns None if invalid."""
    s = str(s).strip()

    # M:SS  or  M:SS.mmm
    m = re.match(r'^(\d{1,2}):([0-5]\d)(?:\.(\d{1,3}))?$', s)
    if m:
        mins = int(m.group(1))
        secs = int(m.group(2))
        ms   = int(m.group(3).ljust(3, '0')) if m.group(3) else 0
        return mins * 60 + secs + ms / 1000

    # Raw seconds  SS  or  SS.mmm  (clamped 20–600 s)
    m = re.match(r'^(\d+)(?:\.(\d{1,3}))?$', s)
    if m:
        secs = int(m.group(1))
        ms   = int(m.group(2).ljust(3, '0')) if m.group(2) else 0
        t    = secs + ms / 1000
        if 20 <= t <= 600:
            return t

    return None

def format_time(sec):
    """Float seconds → M:SS.mmm string."""
    m  = int(sec // 60)
    s  = int(sec % 60)
    ms = round((sec % 1) * 1000)
    return f'{m}:{s:02d}.{ms:03d}'

def calc_points(diff):
    return max(PTS_MIN, round(PTS_BASE - diff * PTS_PER_SEC))

def get_leaderboard(n=10):
    with scores_lock:
        data = sorted(scores.values(), key=lambda x: x['totalPoints'], reverse=True)
    return data[:n]

# ─── WebSocket Broadcast ───────────────────────────────────────────────────────

ws_clients = set()
ws_lock    = threading.Lock()

def broadcast(msg):
    data = json.dumps(msg)
    with ws_lock:
        dead = set()
        for ws in ws_clients:
            try:
                ws.send(data)
            except Exception:
                dead.add(ws)
        ws_clients.difference_update(dead)

# ─── Game Actions ──────────────────────────────────────────────────────────────

def open_round(desc):
    with round_lock:
        if round_state['state'] != 'idle':
            return False
        round_state.update({
            'state':       'open',
            'description': desc or 'Lap Time Prediction',
            'predictions': {},
        })
    broadcast({'type': 'round_open', 'description': round_state['description']})
    return True

def close_round():
    with round_lock:
        if round_state['state'] != 'open':
            return False
        round_state['state'] = 'closed'
        count = len(round_state['predictions'])
    broadcast({'type': 'round_closed', 'count': count})
    return True

def resolve_round(actual_sec):
    with round_lock:
        if round_state['state'] not in ('open', 'closed'):
            return None
        preds = list(round_state['predictions'].values())
        round_state['state'] = 'idle'

    # Rank by proximity
    for p in preds:
        p['diff']  = abs(p['sec'] - actual_sec)
        p['delta'] = p['sec'] - actual_sec
    preds.sort(key=lambda p: p['diff'])

    bonuses = [PTS_BONUS_1ST, PTS_BONUS_2ND, PTS_BONUS_3RD]
    with scores_lock:
        for i, e in enumerate(preds):
            e['points']   = calc_points(e['diff']) + (bonuses[i] if i < 3 else 0)
            e['position'] = i + 1
            key = e['key']
            if key not in scores:
                scores[key] = {
                    'display': e['display'], 'totalPoints': 0,
                    'wins': 0, 'guesses': 0, 'sumDiff': 0.0,
                }
            s = scores[key]
            s['display']      = e['display']
            s['totalPoints'] += e['points']
            s['wins']        += 1 if i == 0 else 0
            s['guesses']     += 1
            s['sumDiff']     += e['diff']
    save_scores()

    broadcast({
        'type':       'results',
        'actual':     actual_sec,
        'actualFmt':  format_time(actual_sec),
        'results':    [{
            'pos': e['position'], 'display': e['display'], 'raw': e['raw'],
            'diff': e['diff'],    'delta':   e['delta'],   'points': e['points'],
        } for e in preds[:10]],
        'leaderboard': get_leaderboard(8),
    })

    # Auto-return to leaderboard after 25 s
    def _auto_idle():
        time.sleep(25)
        broadcast({'type': 'show_leaderboard', 'leaderboard': get_leaderboard(8)})
    threading.Thread(target=_auto_idle, daemon=True).start()

    return preds

def cancel_round():
    with round_lock:
        if round_state['state'] == 'idle':
            return False
        round_state.update({'state': 'idle', 'description': '', 'predictions': {}})
    broadcast({'type': 'round_idle', 'leaderboard': get_leaderboard(8)})
    return True

def add_prediction(key, display, raw):
    sec = parse_time(raw)
    if sec is None:
        return False
    with round_lock:
        if round_state['state'] != 'open':
            return False
        round_state['predictions'][key] = {'key': key, 'display': display, 'raw': raw, 'sec': sec}
        count = len(round_state['predictions'])
    broadcast({'type': 'prediction', 'display': display, 'raw': raw, 'count': count})
    return True

# ─── Flask App ─────────────────────────────────────────────────────────────────

app  = Flask(__name__, static_folder='public', static_url_path='')
sock = Sock(app)

@sock.route('/ws')
def websocket_handler(ws):
    with ws_lock:
        ws_clients.add(ws)
    try:
        ws.send(json.dumps({
            'type':        'init',
            'state':       round_state['state'],
            'description': round_state['description'],
            'count':       len(round_state['predictions']),
            'leaderboard': get_leaderboard(8),
        }))
        while True:
            msg = ws.receive()
            if msg is None:
                break
    except Exception:
        pass
    finally:
        with ws_lock:
            ws_clients.discard(ws)

# ─── REST API ──────────────────────────────────────────────────────────────────

@app.route('/api/state')
def api_state():
    return jsonify({
        'state':       round_state['state'],
        'description': round_state['description'],
        'count':       len(round_state['predictions']),
    })

@app.route('/api/leaderboard')
def api_leaderboard():
    return jsonify(get_leaderboard(50))

@app.route('/api/open', methods=['POST'])
def api_open():
    data = request.get_json(silent=True) or {}
    ok = open_round(data.get('description', ''))
    return jsonify({'ok': ok, 'state': round_state['state']})

@app.route('/api/close', methods=['POST'])
def api_close():
    ok = close_round()
    return jsonify({'ok': ok, 'state': round_state['state']})

@app.route('/api/result', methods=['POST'])
def api_result():
    data = request.get_json(silent=True) or {}
    sec  = parse_time(data.get('time', ''))
    if sec is None:
        return jsonify({'error': 'Invalid time format. Use M:SS.mmm'}), 400
    results = resolve_round(sec)
    if results is None:
        return jsonify({'error': 'No active round to resolve'}), 400
    return jsonify({'ok': True, 'count': len(results)})

@app.route('/api/cancel', methods=['POST'])
def api_cancel():
    ok = cancel_round()
    return jsonify({'ok': ok, 'state': round_state['state']})

@app.route('/api/predict', methods=['POST'])
def api_predict():
    data     = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()
    time_str = data.get('time', '').strip()
    if not username or not time_str:
        return jsonify({'error': 'username and time required'}), 400
    ok = add_prediction(username.lower(), username, time_str)
    return jsonify({'ok': ok})

@app.route('/api/reset', methods=['POST'])
def api_reset():
    global scores
    with scores_lock:
        scores = {}
    save_scores()
    broadcast({'type': 'show_leaderboard', 'leaderboard': []})
    return jsonify({'ok': True})

# ─── Twitch IRC (stdlib socket, no extra deps) ─────────────────────────────────

tw = config.get('twitch', {})

if tw.get('channel') and tw.get('oauthToken'):

    def _parse_tags(raw):
        tags = {}
        s = raw.lstrip('@')
        for part in s.split(';'):
            if '=' in part:
                k, v = part.split('=', 1)
                tags[k] = v
        return tags

    def _parse_line(line):
        """Return (tags_dict, prefix, command, params_str)."""
        tags = {}
        if line.startswith('@'):
            end  = line.index(' ')
            tags = _parse_tags(line[:end])
            line = line[end + 1:]

        prefix = ''
        if line.startswith(':'):
            end    = line.index(' ')
            prefix = line[1:end]
            line   = line[end + 1:]

        parts   = line.split(' ', 1)
        command = parts[0]
        params  = parts[1] if len(parts) > 1 else ''
        return tags, prefix, command, params

    def _is_privileged(tags):
        badges = tags.get('badges', '')
        mods   = [m.lower() for m in config.get('mods', [])]
        return (
            'broadcaster' in badges or
            tags.get('mod') == '1'   or
            tags.get('display-name', '').lower() in mods
        )

    def twitch_bot():
        channel  = tw['channel'].lstrip('#')
        oauth    = tw['oauthToken']
        bot_nick = tw.get('botUsername', channel)

        while True:
            try:
                irc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                irc.connect(('irc.chat.twitch.tv', 6667))
                irc.send(b'CAP REQ :twitch.tv/tags twitch.tv/commands\r\n')
                irc.send(f'PASS {oauth}\r\n'.encode())
                irc.send(f'NICK {bot_nick}\r\n'.encode())
                irc.send(f'JOIN #{channel}\r\n'.encode())
                print(f'[Twitch] Connected to #{channel}')

                def say(msg):
                    irc.send(f'PRIVMSG #{channel} :{msg}\r\n'.encode())

                buf = ''
                while True:
                    chunk = irc.recv(4096).decode('utf-8', errors='ignore')
                    if not chunk:
                        break
                    buf += chunk
                    lines, buf = buf.rsplit('\r\n', 1) if '\r\n' in buf else ('', buf)
                    for line in lines.split('\r\n'):
                        if not line:
                            continue
                        if line.startswith('PING'):
                            irc.send(b'PONG :tmi.twitch.tv\r\n')
                            continue

                        tags, prefix, command, params = _parse_line(line)
                        if command != 'PRIVMSG':
                            continue

                        display = tags.get('display-name') or prefix.split('!')[0]
                        key     = display.lower()
                        text    = params.split(':', 1)[1].strip() if ':' in params else ''
                        lower   = text.lower()

                        # ── Viewer commands ──────────────────────────────────

                        if lower.startswith('!lap '):
                            raw = text[5:].strip()
                            if round_state['state'] != 'open':
                                say(f"@{display} Predictions aren't open right now!")
                                continue
                            is_update = key in round_state['predictions']
                            if add_prediction(key, display, raw):
                                say(f"@{display} updated prediction → {raw} ⏱" if is_update
                                    else f"@{display} predicted {raw} ⏱")
                            else:
                                say(f"@{display} Invalid format. Try: !lap 1:42.500")
                            continue

                        if lower == '!myiq':
                            s = scores.get(key)
                            if not s:
                                say(f"@{display} No predictions yet — use !lap M:SS.mmm to compete!")
                            else:
                                avg = s['sumDiff'] / s['guesses'] if s['guesses'] else 0
                                say(f"@{display} Racing IQ: {s['totalPoints']} pts | "
                                    f"{s['wins']} wins | {s['guesses']} guesses | avg ±{avg:.3f}s")
                            continue

                        if lower == '!top5':
                            top = get_leaderboard(5)
                            if not top:
                                say("No Racing IQ scores yet! Use !lap M:SS.mmm to start competing!")
                            else:
                                entries = ' | '.join(
                                    f"{i+1}. {p['display']} ({p['totalPoints']})" for i, p in enumerate(top))
                                say(f"🏎 Racing IQ: {entries}")
                            continue

                        # ── Mod / Broadcaster commands ───────────────────────

                        if not _is_privileged(tags):
                            continue

                        if lower.startswith('!openguess'):
                            desc = text[10:].strip() or 'Lap Time Prediction'
                            if open_round(desc):
                                say(f"🏁 Predictions OPEN! Type !lap M:SS.mmm to guess. ({desc})")
                            else:
                                say("A round is already open. Use !cancelguess first.")
                            continue

                        if lower == '!closeguess':
                            if close_round():
                                n = len(round_state['predictions'])
                                say(f"Predictions CLOSED — {n} entr{'ies' if n != 1 else 'y'} received!")
                            continue

                        if lower.startswith('!lapresult '):
                            raw = text[11:].strip()
                            sec = parse_time(raw)
                            if sec is None:
                                say("Invalid time. Try: !lapresult 1:43.200")
                                continue
                            results = resolve_round(sec)
                            if results is None:
                                say("No active round to resolve.")
                                continue
                            if not results:
                                say(f"Actual: {format_time(sec)} — no predictions were made.")
                                continue
                            w = results[0]
                            say(f"🏎 Actual: {format_time(sec)} | "
                                f"🥇 {w['display']} was closest! "
                                f"({w['raw']}, Δ{w['diff']:.3f}s, +{w['points']} pts)")
                            continue

                        if lower == '!cancelguess':
                            if cancel_round():
                                say("Round cancelled. No points awarded.")
                            continue

            except Exception as e:
                print(f'[Twitch] Error: {e} — reconnecting in 10s')
                time.sleep(10)

    threading.Thread(target=twitch_bot, daemon=True).start()

else:
    print('[INFO] Twitch not configured — running in admin-panel-only mode.')

# ─── Start ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print(f'\n🏎  FastestLap running on http://localhost:{PORT}')
    print(f'   Overlay:     http://localhost:{PORT}/overlay.html')
    print(f'   Admin Panel: http://localhost:{PORT}/admin.html\n')
    app.run(host='0.0.0.0', port=PORT, threaded=True)
