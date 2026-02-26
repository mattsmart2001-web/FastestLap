using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !cancelguess
// ===================================================================
// Command  : !cancelguess
// Permission: Moderator
//
// Cancels the current round without awarding any points.
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !cancelguess (Moderator permission)
//
// ⚠️  UPDATE BOTH PATHS BELOW to match your installation folder!
// ===================================================================

public class CPHInline
{
    private string StateFile       = @"C:\Users\YourUsername\FastestLap\data\state.json";
    private string LeaderboardFile = @"C:\Users\YourUsername\FastestLap\data\leaderboard.json";

    public bool Execute()
    {
        try
        {
            JObject state = ReadState();
            if (state["state"]?.ToString() == "idle")
            {
                CPH.SendMessage("No active round to cancel.");
                return false;
            }

            // Reload fresh leaderboard for overlay
            JObject lb = ReadLeaderboard();
            var lbSorted = lb.Properties()
                .Select(p => (JObject)p.Value)
                .OrderByDescending(e => e["totalPoints"].ToObject<int>())
                .Take(8)
                .ToArray();

            state["state"]       = "idle";
            state["description"] = "";
            state["predictions"] = new JArray();
            state["results"]     = null;
            state["leaderboard"] = new JArray(lbSorted);
            state["lastUpdated"] = DateTime.UtcNow.ToString("o");
            WriteState(state);

            CPH.SendMessage("Round cancelled. No points awarded.");
            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !cancelguess error: {ex.Message}");
            return false;
        }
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
}
