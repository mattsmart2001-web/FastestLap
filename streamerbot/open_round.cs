// ─────────────────────────────────────────────────────────────────────────────
//  FastestLap — !openguess command
//  StreamerBot setup:
//    Commands > Add Command
//      Command : !openguess
//      Permission: Moderator (or Broadcaster)
//    Action > Add Action > Execute C# Code  (paste this file)
//
//  Usage:  !openguess              → opens with default label
//          !openguess Lap 1 Q1     → opens with custom label shown on overlay
// ─────────────────────────────────────────────────────────────────────────────

using System;
using System.Net.Http;
using System.Text;

const string API = "http://localhost:3000";

string user = args["userName"].ToString();
string desc = args["rawInput"].ToString().Trim();

if (string.IsNullOrEmpty(desc))
    desc = "Lap Time Prediction";

try
{
    using (var http = new HttpClient())
    {
        string body = $"{{\"description\":\"{Esc(desc)}\"}}";
        var content = new StringContent(body, Encoding.UTF8, "application/json");
        var resp    = http.PostAsync($"{API}/api/open", content).Result;
        var json    = resp.Content.ReadAsStringAsync().Result;

        if (json.Contains("\"ok\":true"))
            CPH.SendMessage($"🏁 Predictions OPEN! Type !lap M:SS.mmm to guess the lap time. ({desc})");
        else
            CPH.SendMessage($"@{user} A round is already open. Use !cancelguess first.");
    }
}
catch (Exception ex)
{
    CPH.LogWarn($"[FastestLap] !openguess error: {ex.Message}");
}

string Esc(string s) => s.Replace("\\", "\\\\").Replace("\"", "\\\"");
