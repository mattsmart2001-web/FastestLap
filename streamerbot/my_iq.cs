// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !myiq command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !myiq
//      Permission: Everyone
//    Action > Add Action > Execute C# Code  (paste this file)
//
//  Replies with the viewer's personal Racing IQ stats.
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Net.Http;
using Newtonsoft.Json.Linq;

const string API = "http://localhost:3000";

string user = args["userName"].ToString();

try
{
    using (var http = new HttpClient())
    {
        var resp = http.GetAsync($"{API}/api/leaderboard?n=200").Result;
        var json = resp.Content.ReadAsStringAsync().Result;
        var lb   = JArray.Parse(json);

        string targetLower = user.ToLower();
        JToken found       = null;

        foreach (var entry in lb)
        {
            if (entry["display"]?.ToString().ToLower() == targetLower)
            {
                found = entry;
                break;
            }
        }

        if (found == null)
        {
            CPH.SendMessage($"@{user} No predictions yet — use !lap M:SS.mmm to compete!");
            return;
        }

        int    pts     = found["totalPoints"]?.ToObject<int>()    ?? 0;
        int    wins    = found["wins"]?.ToObject<int>()           ?? 0;
        int    guesses = found["guesses"]?.ToObject<int>()        ?? 0;
        double sumDiff = found["sumDiff"]?.ToObject<double>()     ?? 0;
        double avg     = guesses > 0 ? sumDiff / guesses : 0;

        CPH.SendMessage(
            $"@{user} Racing IQ: {pts} pts | " +
            $"{wins} wins | {guesses} guesses | avg ±{avg:F3}s");
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !myiq error: {ex.Message}");
}
