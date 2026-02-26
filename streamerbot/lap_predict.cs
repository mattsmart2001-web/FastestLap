// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !lap command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !lap
//      Permission: Everyone
//    Action > Add Action > Execute C# Code  (paste this file)
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Net.Http;
using System.Text;

const string API = "http://localhost:3000";

string user    = args["userName"].ToString();
string rawTime = args["rawInput"].ToString().Trim();

if (string.IsNullOrEmpty(rawTime))
{
    CPH.SendMessage($"@{user} Usage: !lap 1:42.500");
    return;
}

try
{
    using (var http = new HttpClient())
    {
        string body = $"{{\"username\":\"{Esc(user)}\",\"time\":\"{Esc(rawTime)}\"}}";
        var content = new StringContent(body, Encoding.UTF8, "application/json");
        var resp    = http.PostAsync($"{API}/api/predict", content).Result;
        var json    = resp.Content.ReadAsStringAsync().Result;

        if (json.Contains("\"ok\":true"))
            CPH.SendMessage($"@{user} predicted {rawTime} ⏱");
        else
            CPH.SendMessage($"@{user} Predictions aren't open yet! Wait for !openguess.");
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !lap error: {ex.Message}");
}

// ─── helper ──────────────────────────────────────────────────────────────────
string Esc(string s) => s.Replace("\\", "\\\\").Replace("\"", "\\\"");
