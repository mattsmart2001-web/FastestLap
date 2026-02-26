using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !lapresult
// ===================================================================
// Command  : !lapresult
// Permission: Moderator
//
// Usage:  !lapresult 1:43.200
//
// Scores all predictions, updates the Racing IQ leaderboard,
// writes results to state.json (overlay animates automatically),
// and announces the winner in chat.
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !lapresult (Moderator permission)
//
// ⚠️  UPDATE BOTH PATHS BELOW to match your installation folder!
// ===================================================================

public class CPHInline
{
    private string StateFile      = @"C:\Users\YourUsername\FastestLap\data\state.json";
    private string LeaderboardFile = @"C:\Users\YourUsername\FastestLap\data\leaderboard.json";

    // Scoring constants
    private const int PTS_BASE      = 100;
    private const int PTS_PER_SEC   = 15;
    private const int PTS_MIN       = 5;
    private const int PTS_BONUS_1ST = 25;
    private const int PTS_BONUS_2ND = 10;
    private const int PTS_BONUS_3RD = 5;

    public bool Execute()
    {
        try
        {
            string rawTime = args.ContainsKey("rawInput") ? args["rawInput"].ToString().Trim() : "";
            if (string.IsNullOrEmpty(rawTime))
            {
                CPH.SendMessage("Usage: !lapresult 1:43.200");
                return false;
            }

            double actualSec = ParseTime(rawTime);
            if (actualSec < 0)
            {
                CPH.SendMessage($"Invalid time format. Try: !lapresult 1:43.200");
                return false;
            }

            JObject state = ReadState();
            string currentState = state["state"]?.ToString() ?? "idle";
            if (currentState != "open" && currentState != "closed")
            {
                CPH.SendMessage("No active round to resolve.");
                return false;
            }

            // ── Score predictions ────────────────────────────────────────────
            JArray preds = (JArray)(state["predictions"] ?? new JArray());
            var results  = new List<JObject>();
            int[] bonuses = { PTS_BONUS_1ST, PTS_BONUS_2ND, PTS_BONUS_3RD };

            foreach (var p in preds)
            {
                double sec   = p["sec"]?.ToObject<double>() ?? -1;
                double diff  = Math.Abs(sec - actualSec);
                double delta = sec - actualSec;
                results.Add(new JObject {
                    ["key"]     = p["key"],
                    ["display"] = p["display"],
                    ["raw"]     = p["raw"],
                    ["sec"]     = sec,
                    ["diff"]    = diff,
                    ["delta"]   = delta
                });
            }

            results = results.OrderBy(r => (double)r["diff"]).ToList();

            // Load existing leaderboard
            JObject lb = ReadLeaderboard();

            for (int i = 0; i < results.Count; i++)
            {
                var r     = results[i];
                double diff = (double)r["diff"];
                int bonus   = i < bonuses.Length ? bonuses[i] : 0;
                int pts     = Math.Max(PTS_MIN, (int)Math.Round(PTS_BASE - diff * PTS_PER_SEC)) + bonus;
                r["points"] = pts;

                string key = r["key"].ToString();
                if (!lb.ContainsKey(key))
                    lb[key] = new JObject { ["display"] = r["display"], ["totalPoints"] = 0, ["wins"] = 0, ["guesses"] = 0, ["sumDiff"] = 0.0 };

                var entry = (JObject)lb[key];
                entry["display"]      = r["display"];
                entry["totalPoints"]  = entry["totalPoints"].ToObject<int>() + pts;
                entry["wins"]         = entry["wins"].ToObject<int>() + (i == 0 ? 1 : 0);
                entry["guesses"]      = entry["guesses"].ToObject<int>() + 1;
                entry["sumDiff"]      = entry["sumDiff"].ToObject<double>() + diff;
            }

            WriteLeaderboard(lb);

            // ── Build sorted leaderboard for overlay ─────────────────────────
            var lbSorted = lb.Properties()
                .Select(p => (JObject)p.Value)
                .OrderByDescending(e => e["totalPoints"].ToObject<int>())
                .Take(8)
                .ToArray();

            // ── Write results to state.json ───────────────────────────────────
            string actualFmt = FormatTime(actualSec);
            state["state"]   = "results";
            state["results"] = new JObject {
                ["actualFmt"] = actualFmt,
                ["actualSec"] = actualSec,
                ["sorted"]    = new JArray(results.Take(10).Select(r => new JObject {
                    ["display"] = r["display"],
                    ["raw"]     = r["raw"],
                    ["diff"]    = Math.Round((double)r["diff"], 3),
                    ["delta"]   = Math.Round((double)r["delta"], 3),
                    ["points"]  = r["points"]
                }))
            };
            state["leaderboard"] = new JArray(lbSorted);
            state["lastUpdated"] = DateTime.UtcNow.ToString("o");
            WriteState(state);

            // ── Announce winner in chat ───────────────────────────────────────
            if (results.Count == 0)
            {
                CPH.SendMessage($"🏎 Actual: {actualFmt} — no predictions were made this round.");
            }
            else
            {
                var w      = results[0];
                string win = w["display"].ToString();
                string raw = w["raw"].ToString();
                double df  = Math.Round((double)w["diff"], 3);
                int pts    = (int)w["points"];
                CPH.SendMessage($"🏎 Actual: {actualFmt} | 🥇 {win} was closest! ({raw}, Δ{df:F3}s, +{pts} pts)");
            }

            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !lapresult error: {ex.Message}");
            return false;
        }
    }

    private double ParseTime(string s)
    {
        var m = Regex.Match(s.Trim(), @"^(\d{1,2}):([0-5]\d)(?:\.(\d{1,3}))?$");
        if (!m.Success) return -1;
        int min = int.Parse(m.Groups[1].Value);
        int sec = int.Parse(m.Groups[2].Value);
        int ms  = m.Groups[3].Success ? int.Parse(m.Groups[3].Value.PadRight(3, '0')) : 0;
        return min * 60 + sec + ms / 1000.0;
    }

    private string FormatTime(double sec)
    {
        int m  = (int)(sec / 60);
        int s  = (int)(sec % 60);
        int ms = (int)Math.Round((sec % 1) * 1000);
        return $"{m}:{s:D2}.{ms:D3}";
    }

    private JObject ReadState()
    {
        if (File.Exists(StateFile))
            try { return JObject.Parse(File.ReadAllText(StateFile)); } catch { }
        return new JObject { ["state"] = "idle", ["predictions"] = new JArray(), ["leaderboard"] = new JArray() };
    }

    private void WriteState(JObject state)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(StateFile));
        File.WriteAllText(StateFile, state.ToString(Formatting.Indented));
    }

    private JObject ReadLeaderboard()
    {
        if (File.Exists(LeaderboardFile))
            try { return JObject.Parse(File.ReadAllText(LeaderboardFile)); } catch { }
        return new JObject();
    }

    private void WriteLeaderboard(JObject lb)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(LeaderboardFile));
        File.WriteAllText(LeaderboardFile, lb.ToString(Formatting.Indented));
    }
}
