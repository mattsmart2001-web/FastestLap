using System;
using System.IO;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !openguess
// ===================================================================
// Command  : !openguess
// Permission: Moderator
//
// Usage:   !openguess              (generic label)
//          !openguess Lap 1 Q1     (custom label on overlay)
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !openguess (Moderator permission)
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
            string user = args.ContainsKey("userName") ? args["userName"].ToString() : "";
            string desc = args.ContainsKey("rawInput") ? args["rawInput"].ToString().Trim() : "";
            if (string.IsNullOrEmpty(desc)) desc = "Lap Time Prediction";

            // Read current state
            JObject state = ReadState();
            string currentState = state["state"]?.ToString() ?? "idle";

            if (currentState != "idle")
            {
                CPH.SendMessage($"@{user} A round is already open. Use !cancelguess first.");
                return false;
            }

            // Write open state
            state["state"]       = "open";
            state["description"] = desc;
            state["predictions"] = new JArray();
            state["results"]     = null;
            state["leaderboard"] = state["leaderboard"] ?? new JArray();
            state["lastUpdated"] = DateTime.UtcNow.ToString("o");
            WriteState(state);

            CPH.SendMessage($"🏁 Predictions OPEN! Type !lap M:SS.mmm to guess the lap time. ({desc})");
            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !openguess error: {ex.Message}");
            return false;
        }
    }

    private JObject ReadState()
    {
        if (File.Exists(StateFile))
        {
            try { return JObject.Parse(File.ReadAllText(StateFile)); }
            catch { }
        }
        return new JObject { ["state"] = "idle", ["predictions"] = new JArray(), ["leaderboard"] = new JArray() };
    }

    private void WriteState(JObject state)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(StateFile));
        File.WriteAllText(StateFile, state.ToString(Formatting.Indented));
    }
}
