using System;
using System.IO;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !myiq
// ===================================================================
// Command  : !myiq
// Permission: Everyone
//
// Replies with the viewer's personal Racing IQ stats.
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !myiq (Everyone permission)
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
            string user = args.ContainsKey("userName") ? args["userName"].ToString() : "";
            string key  = user.ToLower();

            JObject lb = ReadLeaderboard();

            if (!lb.ContainsKey(key))
            {
                CPH.SendMessage($"@{user} No predictions yet — use !lap M:SS.mmm to compete!");
                return true;
            }

            var entry  = (JObject)lb[key];
            int    pts     = entry["totalPoints"]?.ToObject<int>()    ?? 0;
            int    wins    = entry["wins"]?.ToObject<int>()           ?? 0;
            int    guesses = entry["guesses"]?.ToObject<int>()        ?? 0;
            double sumDiff = entry["sumDiff"]?.ToObject<double>()     ?? 0;
            double avg     = guesses > 0 ? sumDiff / guesses : 0;

            CPH.SendMessage($"@{user} Racing IQ: {pts} pts | {wins} wins | {guesses} guesses | avg ±{avg:F3}s");
            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !myiq error: {ex.Message}");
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
