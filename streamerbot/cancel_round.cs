// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !cancelguess command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !cancelguess
//      Permission: Moderator (or Broadcaster)
//    Action > Add Action > Execute C# Code  (paste this file)
//
//  Cancels the current round without awarding any points.
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Net.Http;
using System.Text;

const string API = "http://localhost:3000";

try
{
    using (var http = new HttpClient())
    {
        var resp = http.PostAsync($"{API}/api/cancel",
                        new StringContent("{}", Encoding.UTF8, "application/json")).Result;
        var json = resp.Content.ReadAsStringAsync().Result;

        if (json.Contains("\"ok\":true"))
            CPH.SendMessage("Round cancelled. No points awarded.");
        else
            CPH.SendMessage("No active round to cancel.");
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !cancelguess error: {ex.Message}");
}
