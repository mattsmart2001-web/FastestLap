# FastestLap — Racing IQ Overlay

A live lap-time prediction game for streamers. Viewers type `!lap 1:42.500` in
chat, the overlay shows predictions in real-time, and after you reveal the
actual time everyone gets scored and a Racing IQ leaderboard updates.

```
YouTube / Twitch chat
        │
        ▼
  StreamerBot  ──writes──▶  data/state.json  ◀──polls──  OBS Overlay
  (C# actions)               (JSON files)               (Browser Source)
```

No Flask. No pip install. No API keys. Just Python's built-in file server.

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

Double-click **`START_SERVER.bat`** — that's it. No installs needed.

### 2. Add the OBS overlay

Add a **Browser Source** in OBS:

```
http://localhost:3000/public/overlay.html
```

### 3. Set up StreamerBot

For each file in the `streamerbot/` folder:

1. Open the `.cs` file in a text editor and **update the file path** at the top to match where you put the FastestLap folder on your PC.
2. In StreamerBot → **Actions** → **+** → name it (e.g. `FastestLap - !lap`)
3. Add sub-action → **Execute C# Code** → paste the file contents
4. Go to **Commands** → **+** → set the trigger and permission:

| File | Command | Permission |
|------|---------|------------|
| `open_round.cs` | `!openguess` | Moderator |
| `lap_predict.cs` | `!lap` | Everyone |
| `close_round.cs` | `!closeguess` | Moderator |
| `set_result.cs` | `!lapresult` | Moderator |
| `cancel_round.cs` | `!cancelguess` | Moderator |
| `my_iq.cs` | `!myiq` | Everyone |
| `top5.cs` | `!top5` | Everyone |

---

## Updating the file path in StreamerBot

Each `.cs` file has a line near the top that looks like this:

```csharp
private string StateFile = @"C:\Users\YourUsername\FastestLap\data\state.json";
```

Change `YourUsername` (and the folder path if needed) to match your PC. For example:

```csharp
private string StateFile = @"C:\Users\Matt\Documents\FastestLap\data\state.json";
```

`set_result.cs` and `cancel_round.cs` have **two** paths to update (`StateFile` and `LeaderboardFile`).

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

StreamerBot announces the winner in chat. The overlay updates within ~2-3 seconds.

### Viewer commands

| Command | Example | What it does |
|---------|---------|-------------|
| `!lap M:SS.mmm` | `!lap 1:42.500` | Submit / update your prediction |
| `!myiq` | | See your personal stats |
| `!top5` | | See the Racing IQ top 5 |

### Mod commands

| Command | Example | What it does |
|---------|---------|-------------|
| `!openguess [label]` | `!openguess Lap 1 Q1` | Open predictions |
| `!closeguess` | | Lock predictions (no more entries) |
| `!lapresult M:SS.mmm` | `!lapresult 1:43.200` | Score everyone, reveal result |
| `!cancelguess` | | Cancel round without scoring |

---

## Scoring

```
points = max(5,  100 - diff_seconds × 15)
```

Podium bonuses:  1st +25 pts  |  2nd +10 pts  |  3rd +5 pts

---

## File Structure

```
FastestLap/
├── start_server.py            Python file server (no dependencies)
├── START_SERVER.bat           One-click launcher for Windows
├── data/
│   ├── state.json             Current round state (read by overlay)
│   └── leaderboard.json       Persistent scores (auto-created on first result)
├── public/
│   ├── overlay.html           OBS Browser Source
│   └── admin.html             Optional web control panel
└── streamerbot/
    ├── open_round.cs          !openguess
    ├── lap_predict.cs         !lap
    ├── close_round.cs         !closeguess
    ├── set_result.cs          !lapresult  (handles all scoring)
    ├── cancel_round.cs        !cancelguess
    ├── my_iq.cs               !myiq
    └── top5.cs                !top5
```
