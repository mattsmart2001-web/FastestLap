using System;
using System.IO;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// ===================================================================
// STREAMERBOT C# ACTION — !closeguess
// ===================================================================
// Command  : !closeguess
// Permission: Moderator
//
// Locks predictions — no more !lap entries accepted.
// Use before setting the actual result so last-second changes aren't possible.
//
// 1. Create a new Action in StreamerBot
// 2. Add sub-action: Execute C# Code → paste this file
// 3. Link to Command: !closeguess (Moderator permission)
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
            JObject state = ReadState();
            if (state["state"]?.ToString() != "open")
            {
                CPH.SendMessage("No open round to close.");
                return false;
            }

            int count = ((JArray)(state["predictions"] ?? new JArray())).Count;
            state["state"]       = "closed";
            state["lastUpdated"] = DateTime.UtcNow.ToString("o");
            WriteState(state);

            CPH.SendMessage($"Predictions CLOSED — {count} prediction{(count != 1 ? "s" : "")} received! Setting result soon...");
            return true;
        }
        catch (Exception ex)
        {
            CPH.LogError($"[FastestLap] !closeguess error: {ex.Message}");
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
}
