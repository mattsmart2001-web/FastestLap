# FastestLap — Racing IQ Overlay

A live lap-time prediction game for streamers. Viewers type `!lap 1:42.500` in
chat, the overlay shows predictions in real-time, and after you reveal the
actual time everyone gets scored and a Racing IQ leaderboard updates.

```
YouTube / Twitch chat
        │
        ▼
  StreamerBot  ──POST──▶  Python server  ──WebSocket──▶  OBS Overlay
   (C# actions)            (REST API)                    (Browser Source)
```

---

## Requirements

| Tool | Notes |
|------|-------|
| **Python 3.9+** | [python.org](https://www.python.org/downloads/) — tick *Add Python to PATH* |
| **StreamerBot** | [streamer.bot](https://streamer.bot) — handles YouTube/Twitch chat |
| **OBS Studio** | Any recent version with Browser Source |

---

## Quick Start

### 1. Start the server

Double-click **`start.bat`**.

It will install Python dependencies automatically and start the server on
`http://localhost:3000`.

> To change the port or tweak scoring, copy `config.example.json` to
> `config.json` and edit it (see [Configuration](#configuration) below).

---

### 2. Add the OBS overlay

In OBS, add a **Browser Source** and set the URL to:

```
http://localhost:3000/overlay.html
```

Recommended size: **1920 × 1080** (it scales to any resolution).

---

### 3. Set up StreamerBot

StreamerBot handles all chat commands. You need to create one action per
command and paste in the matching C# file from the `streamerbot/` folder.

#### For each command:

1. Open StreamerBot → **Actions** tab → click **+** to add a new action.
2. Name it (e.g. `FastestLap - !lap`).
3. In the action, click **+** → **Core** → **Execute C# Code**.
4. Paste the contents of the matching `.cs` file (see table below).
5. Go to the **Commands** tab → click **+** → set the trigger and permission.

| `.cs` file | Command | Permission |
|-----------|---------|------------|
| `lap_predict.cs` | `!lap` | Everyone |
| `open_round.cs` | `!openguess` | Moderator |
| `close_round.cs` | `!closeguess` | Moderator |
| `set_result.cs` | `!lapresult` | Moderator |
| `cancel_round.cs` | `!cancelguess` | Moderator |
| `my_iq.cs` | `!myiq` | Everyone |
| `top5.cs` | `!top5` | Everyone |

Make sure StreamerBot is connected to your YouTube / Twitch channel before
going live.

---

## Stream Workflow

```
You (mod):  !openguess Lap 1 Q1
Viewers:    !lap 1:42.500
            !lap 1:43.100
            !lap 1:41.800
You (mod):  !closeguess          ← lock before the lap happens
             ... lap happens ...
You (mod):  !lapresult 1:43.200
```

StreamerBot announces the winner in chat. The overlay plays the result
animation and updates the leaderboard automatically.

### Viewer commands

| Command | Example | What it does |
|---------|---------|-------------|
| `!lap M:SS.mmm` | `!lap 1:42.500` | Submit / update your prediction |
| `!myiq` | `!myiq` | See your personal stats |
| `!top5` | `!top5` | See the Racing IQ top 5 |

### Mod commands

| Command | Example | What it does |
|---------|---------|-------------|
| `!openguess [label]` | `!openguess Lap 1 Q1` | Open predictions |
| `!closeguess` | | Lock predictions (no more entries) |
| `!lapresult M:SS.mmm` | `!lapresult 1:43.200` | Score everyone, reveal result |
| `!cancelguess` | | Cancel round without scoring |

---

## Scoring

Points per prediction:

```
points = max(5,  100 - diff_seconds × 15)
```

Podium bonuses on top:

| Position | Bonus |
|----------|-------|
| 1st | +25 pts |
| 2nd | +10 pts |
| 3rd | +5 pts |

---

## Configuration

Copy `config.example.json` to `config.json` and edit:

```json
{
  "port": 3000,

  "points": {
    "base":      100,
    "perSecond":  15,
    "min":         5,
    "bonus1st":   25,
    "bonus2nd":   10,
    "bonus3rd":    5
  }
}
```

The server only reads `config.json` — `config.example.json` is just a template.

---

## Admin Panel

A web-based control panel is available at:

```
http://localhost:3000/admin.html
```

You can open/close/cancel rounds and set results from the browser instead of
using chat commands. Useful for testing or if StreamerBot isn't connected.

---

## File Structure

```
FastestLap/
├── server.py              Python server (REST API + WebSocket)
├── requirements.txt       Python dependencies (flask, flask-sock)
├── start.bat              One-click launcher for Windows
├── config.example.json    Config template
├── config.json            Your config (create from example, not in git)
├── data/
│   └── scores.json        Persistent leaderboard (auto-created)
├── public/
│   ├── overlay.html       OBS Browser Source
│   └── admin.html         Web control panel
└── streamerbot/
    ├── lap_predict.cs     !lap
    ├── open_round.cs      !openguess
    ├── close_round.cs     !closeguess
    ├── set_result.cs      !lapresult
    ├── cancel_round.cs    !cancelguess
    ├── my_iq.cs           !myiq
    └── top5.cs            !top5
```

---

## Resetting the Leaderboard

Send a POST request to `/api/reset` to wipe all scores:

```
http://localhost:3000/admin.html
```

The reset button is on the admin panel, or you can call the endpoint directly:

```
POST http://localhost:3000/api/reset
```
