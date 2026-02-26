using System;
using System.IO;
using System.Text.RegularExpressions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !lap
// ===================================================================
// Command  : !lap
// Permission: Everyone
//
// Usage:   !lap 1:42.500
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !lap (Everyone permission)
//
// ⚠️  UPDATE THE PATH BELOW to match your installation folder!
// ===================================================================

public class CPHInline
{
    private string StateFile = @"C:\Users\YourUsername\FastestLap\data\state.json";

    public bool Execute()
    {
        try
        {
            string user    = args.ContainsKey("userName") ? args["userName"].ToString() : "";
            string rawTime = args.ContainsKey("rawInput") ? args["rawInput"].ToString().Trim() : "";

            if (string.IsNullOrEmpty(rawTime))
            {
                CPH.SendMessage($"@{user} Usage: !lap 1:42.500");
                return false;
            }

            double sec = ParseTime(rawTime);
            if (sec < 0)
            {
                CPH.SendMessage($"@{user} Invalid format. Try: !lap 1:42.500");
                return false;
            }

            JObject state = ReadState();
            if (state["state"]?.ToString() != "open")
            {
                CPH.SendMessage($"@{user} Predictions aren't open yet! Wait for !openguess.");
                return false;
            }

            JArray preds   = (JArray)(state["predictions"] ?? new JArray());
            string userKey = user.ToLower();

            // Update existing prediction or add new one
            bool updated = false;
            foreach (var p in preds)
            {
                if (p["key"]?.ToString() == userKey)
                {
                    p["raw"] = rawTime;
                    p["sec"] = sec;
                    updated  = true;
                    break;
                }
            }
            if (!updated)
            {
                preds.Add(new JObject {
                    ["key"]     = userKey,
                    ["display"] = user,
                    ["raw"]     = rawTime,
                    ["sec"]     = sec
                });
            }

            state["predictions"] = preds;
            state["lastUpdated"] = DateTime.UtcNow.ToString("o");
            WriteState(state);

            CPH.SendMessage($"@{user} predicted {rawTime} ⏱");
            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !lap error: {ex.Message}");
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
}
