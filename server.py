#!/usr/bin/env python3
"""FastestLap — Lap Time Prediction server  (Python / Flask)

Chat integration is OPTIONAL.
  - Without config.json  →  use the Admin Panel to control everything manually.
  - With a YouTube API key →  viewers can type !lap in YouTube Live chat and
                               predictions are processed automatically.
    (A free API key from console.cloud.google.com is all that's needed — no OAuth.)
"""

import json
import re
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request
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
    print('[INFO] No config.json found — running in manual (admin-panel-only) mode.')
    print('[INFO] Copy config.example.json → config.json to enable YouTube chat.\n')

PORT = config.get('port', 3000)

_pts          = config.get('points', {})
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

round_state = {
    'state':       'idle',   # idle | open | closed
    'description': '',
    'predictions': {},       # key → {key, display, raw, sec}
}
round_lock = threading.Lock()

# ─── Helpers ───────────────────────────────────────────────────────────────────

def parse_time(s):
    """Parse M:SS.mmm or SS.mmm into float seconds. Returns None if invalid."""
    s = str(s).strip()
    m = re.match(r'^(\d{1,2}):([0-5]\d)(?:\.(\d{1,3}))?$', s)
    if m:
        mins = int(m.group(1))
        secs = int(m.group(2))
        ms   = int(m.group(3).ljust(3, '0')) if m.group(3) else 0
        return mins * 60 + secs + ms / 1000
    m = re.match(r'^(\d+)(?:\.(\d{1,3}))?$', s)
    if m:
        secs = int(m.group(1))
        ms   = int(m.group(2).ljust(3, '0')) if m.group(2) else 0
        t    = secs + ms / 1000
        if 20 <= t <= 600:
            return t
    return None

def format_time(sec):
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
        'type':        'results',
        'actual':      actual_sec,
        'actualFmt':   format_time(actual_sec),
        'results':     [{
            'pos': e['position'], 'display': e['display'], 'raw': e['raw'],
            'diff': e['diff'],    'delta':   e['delta'],   'points': e['points'],
        } for e in preds[:10]],
        'leaderboard': get_leaderboard(8),
    })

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
            if ws.receive() is None:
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
    ok   = open_round(data.get('description', ''))
    return jsonify({'ok': ok, 'state': round_state['state']})

@app.route('/api/close', methods=['POST'])
def api_close():
    return jsonify({'ok': close_round(), 'state': round_state['state']})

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
    return jsonify({'ok': cancel_round(), 'state': round_state['state']})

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

# ─── YouTube Live Chat (optional — requires free API key, no OAuth) ─────────────
#
#  To enable:
#   1. Go to console.cloud.google.com
#   2. Create a project → Enable "YouTube Data API v3"
#   3. Credentials → Create API Key  (free, no OAuth needed)
#   4. Add to config.json:
#        "youtube": { "apiKey": "...", "videoId": "..." }
#
#  Viewers type  !lap 1:42.500  in YT chat → prediction registered on overlay.
#  Channel owner / mods can use  !openguess / !closeguess / !lapresult / !cancelguess.
#  (YouTube requires OAuth to POST to chat, so the bot cannot reply — the overlay
#   provides all the visual feedback viewers need.)

yt = config.get('youtube', {})

if yt.get('apiKey') and yt.get('videoId'):
    try:
        import requests as _requests
    except ImportError:
        _requests = None
        print('[YouTube] "requests" package not found — run: pip install requests')

    if _requests:

        def _handle_yt_msg(display, text, is_privileged):
            key   = display.lower()
            lower = text.lower()

            if lower.startswith('!lap '):
                raw = text[5:].strip()
                if round_state['state'] == 'open':
                    add_prediction(key, display, raw)
                return

            if not is_privileged:
                return

            if lower.startswith('!openguess'):
                open_round(text[10:].strip() or 'Lap Time Prediction')

            elif lower == '!closeguess':
                close_round()

            elif lower.startswith('!lapresult '):
                sec = parse_time(text[11:].strip())
                if sec:
                    resolve_round(sec)

            elif lower == '!cancelguess':
                cancel_round()

        def _yt_chat_thread():
            api_key  = yt['apiKey']
            video_id = yt['videoId']

            # ── Step 1: resolve liveChatId ────────────────────────────────
            live_chat_id = None
            while not live_chat_id:
                try:
                    r = _requests.get(
                        'https://www.googleapis.com/youtube/v3/videos',
                        params={'id': video_id, 'part': 'liveStreamingDetails', 'key': api_key},
                        timeout=10,
                    )
                    items = r.json().get('items', [])
                    if items:
                        live_chat_id = (items[0]
                            .get('liveStreamingDetails', {})
                            .get('activeLiveChatId'))
                    if not live_chat_id:
                        print('[YouTube] Waiting for live stream to start...')
                        time.sleep(30)
                except Exception as e:
                    print(f'[YouTube] Error fetching video info: {e}')
                    time.sleep(10)

            print(f'[YouTube] Live chat connected  (video: {video_id})')

            # ── Step 2: poll for messages ─────────────────────────────────
            page_token = None
            while True:
                try:
                    params = {
                        'liveChatId': live_chat_id,
                        'part':       'snippet,authorDetails',
                        'key':        api_key,
                    }
                    if page_token:
                        params['pageToken'] = page_token

                    r    = _requests.get(
                        'https://www.googleapis.com/youtube/v3/liveChat/messages',
                        params=params, timeout=10,
                    )
                    data = r.json()

                    if 'error' in data:
                        print(f"[YouTube] API error: {data['error'].get('message')}")
                        time.sleep(15)
                        continue

                    page_token = data.get('nextPageToken')
                    poll_secs  = data.get('pollingIntervalMillis', 5000) / 1000

                    for item in data.get('items', []):
                        ad      = item.get('authorDetails', {})
                        display = ad.get('displayName', 'Unknown')
                        text    = item.get('snippet', {}).get('displayMessage', '')
                        priv    = ad.get('isChatOwner', False) or ad.get('isChatModerator', False)
                        _handle_yt_msg(display, text, priv)

                    time.sleep(poll_secs)

                except Exception as e:
                    print(f'[YouTube] Polling error: {e}')
                    time.sleep(10)

        threading.Thread(target=_yt_chat_thread, daemon=True).start()
        print(f'[YouTube] Chat reader started for video: {yt["videoId"]}')

else:
    if not (yt.get('apiKey') or yt.get('videoId')):
        print('[INFO] YouTube chat not configured — use the Admin Panel to control rounds.')
    else:
        print('[WARN] YouTube config incomplete — need both apiKey and videoId.')

# ─── Start ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print(f'\n🏎  FastestLap running on http://localhost:{PORT}')
    print(f'   Overlay:     http://localhost:{PORT}/overlay.html')
    print(f'   Admin Panel: http://localhost:{PORT}/admin.html\n')
    app.run(host='0.0.0.0', port=PORT, threaded=True)
