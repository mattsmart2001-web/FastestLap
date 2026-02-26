// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !top5 command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !top5
//      Permission: Everyone
//    Action > Add Action > Execute C# Code  (paste this file)
//
//  Posts the current Racing IQ top 5 in chat.
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using Newtonsoft.Json.Linq;

const string API = "http://localhost:3000";

try
{
    using (var http = new HttpClient())
    {
        var resp = http.GetAsync($"{API}/api/leaderboard").Result;
        var json = resp.Content.ReadAsStringAsync().Result;
        var lb   = JArray.Parse(json);

        if (!lb.Any())
        {
            CPH.SendMessage("No Racing IQ scores yet — use !lap M:SS.mmm to compete!");
            return;
        }

        var entries = lb.Take(5).Select((p, i) =>
            $"{i + 1}. {p["display"]} ({p["totalPoints"]} pts)"
        );

        CPH.SendMessage("🏎 Racing IQ: " + string.Join(" | ", entries));
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !top5 error: {ex.Message}");
}
