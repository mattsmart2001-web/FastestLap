// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !lapresult command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !lapresult
//      Permission: Moderator (or Broadcaster)
//    Action > Add Action > Execute C# Code  (paste this file)
//
//  Usage:  !lapresult 1:43.200
//
//  Awards points to all predictors, updates the Racing IQ leaderboard,
//  triggers the overlay result animation, and announces the winner in chat.
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Net.Http;
using System.Text;
using Newtonsoft.Json.Linq;

const string API = "http://localhost:3000";

string rawTime = args["rawInput"].ToString().Trim();

if (string.IsNullOrEmpty(rawTime))
{
    CPH.SendMessage("Usage: !lapresult 1:43.200");
    return;
}

try
{
    using (var http = new HttpClient())
    {
        string body = $"{{\"time\":\"{Esc(rawTime)}\"}}";
        var content = new StringContent(body, Encoding.UTF8, "application/json");
        var resp    = http.PostAsync($"{API}/api/result", content).Result;
        var json    = resp.Content.ReadAsStringAsync().Result;

        if (json.Contains("\"error\""))
        {
            var err = JObject.Parse(json)["error"]?.ToString() ?? "unknown error";
            CPH.SendMessage($"Error: {err}");
            return;
        }

        var data  = JObject.Parse(json);
        string actual = data["actualFmt"]?.ToString() ?? rawTime;
        int    count  = data["count"]?.ToObject<int>() ?? 0;

        if (count == 0)
        {
            CPH.SendMessage($"🏎 Actual: {actual} — no predictions were made this round.");
            return;
        }

        var winner = data["winner"];
        if (winner != null)
        {
            string display = winner["display"]?.ToString() ?? "?";
            string raw     = winner["raw"]?.ToString() ?? "?";
            double diff    = winner["diff"]?.ToObject<double>() ?? 0;
            int    pts     = winner["points"]?.ToObject<int>() ?? 0;

            CPH.SendMessage(
                $"🏎 Actual: {actual} | " +
                $"🥇 {display} was closest! ({raw}, Δ{diff:F3}s, +{pts} pts)");
        }
        else
        {
            CPH.SendMessage($"🏎 Actual: {actual} | {count} prediction(s) scored!");
        }
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !lapresult error: {ex.Message}");
}

string Esc(string s) => s.Replace("\\", "\\\\").Replace("\"", "\\\"");
