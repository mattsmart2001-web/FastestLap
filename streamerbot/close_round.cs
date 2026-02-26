// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !closeguess command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !closeguess
//      Permission: Moderator (or Broadcaster)
//    Action > Add Action > Execute C# Code  (paste this file)
//
//  Locks predictions — no more !lap entries accepted.
//  Use before setting the actual result so viewers can't update last second.
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Net.Http;
using System.Text;
using System.Text.RegularExpressions;

const string API = "http://localhost:3000";

try
{
    using (var http = new HttpClient())
    {
        var resp = http.PostAsync($"{API}/api/close",
                        new StringContent("{}", Encoding.UTF8, "application/json")).Result;
        var json = resp.Content.ReadAsStringAsync().Result;

        if (json.Contains("\"ok\":true"))
        {
            // Extract prediction count from response
            var match = Regex.Match(json, "\"count\":(\\d+)");
            string countMsg = match.Success ? $"{match.Groups[1].Value} predictions received!" : "";
            CPH.SendMessage($"Predictions CLOSED — {countMsg} Setting result soon...");
        }
        else
        {
            CPH.SendMessage("No open round to close.");
        }
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !closeguess error: {ex.Message}");
}
