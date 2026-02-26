using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !top5
// ===================================================================
// Command  : !top5
// Permission: Everyone
//
// Posts the current Racing IQ top 5 in chat.
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !top5 (Everyone permission)
//
// ⚠️  UPDATE THE PATH BELOW to match your installation folder!
// ===================================================================

public class CPHInline
{
    private string LeaderboardFile = @"C:\Users\YourUsername\FastestLap\data\leaderboard.json";

    public bool Execute()
    {
        try
        {
            JObject lb = ReadLeaderboard();

            if (!lb.HasValues)
            {
                CPH.SendMessage("No Racing IQ scores yet — use !lap M:SS.mmm to compete!");
                return true;
            }

            var top5 = lb.Properties()
                .Select(p => (JObject)p.Value)
                .OrderByDescending(e => e["totalPoints"].ToObject<int>())
                .Take(5)
                .ToList();

            var parts = top5.Select((e, i) => $"{i + 1}. {e["display"]} ({e["totalPoints"]} pts)");
            CPH.SendMessage("🏎 Racing IQ: " + string.Join(" | ", parts));
            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !top5 error: {ex.Message}");
            return false;
        }
    }

    private JObject ReadLeaderboard()
    {
        if (File.Exists(LeaderboardFile))
            try { return JObject.Parse(File.ReadAllText(LeaderboardFile)); } catch { }
        return new JObject();
    }
}
