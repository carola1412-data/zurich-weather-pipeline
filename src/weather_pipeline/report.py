"""Report: build a static dashboard (docs/index.html) from the daily table."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .quality import CheckResult

CHART_JS = "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Zurich weather</title>
<style>
  :root { --ink:#1b2230; --muted:#5b6475; --line:#dfe3ea; --bg:#f5f6f8; --card:#fff; --red:#d3261b; --blue:#1f5f8b; }
  body { margin:0; font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; background:var(--bg); color:var(--ink); }
  main { max-width:960px; margin:0 auto; padding:24px 16px 48px; }
  h1 { margin:0 0 4px; font-size:1.8rem; }
  .sub { color:var(--muted); margin:0 0 20px; }
  .tiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:20px; }
  .tile, .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }
  .tile b { display:block; font-size:1.6rem; }
  .tile span { color:var(--muted); font-size:.85rem; }
  .card { margin-bottom:16px; }
  .card h2 { margin:0 0 10px; font-size:1.1rem; }
  table { width:100%; border-collapse:collapse; font-size:.92rem; }
  th, td { text-align:left; padding:6px 8px; border-bottom:1px solid var(--line); }
  .ok { color:#1f7a4d; font-weight:600; } .bad { color:var(--red); font-weight:600; }
  footer { color:var(--muted); font-size:.82rem; margin-top:20px; }
</style>
</head>
<body>
<main>
  <h1>Zurich weather</h1>
  <p class="sub" id="range"></p>
  <div class="tiles" id="tiles"></div>
  <div class="card"><h2>Daily temperature (min, average, max, degrees C)</h2><canvas id="temp" height="110"></canvas></div>
  <div class="card"><h2>Daily precipitation (mm)</h2><canvas id="rain" height="90"></canvas></div>
  <div class="card"><h2>Monthly summary</h2><div style="overflow-x:auto"><table id="months"></table></div></div>
  <div class="card"><h2>Data quality checks</h2><div style="overflow-x:auto"><table id="checks"></table></div></div>
  <footer>Weather data by Open-Meteo.com (CC BY 4.0). Built __GENERATED__ by zurich-weather-pipeline.</footer>
</main>
<script src="__CHART_JS__"></script>
<script>
const DATA = __DATA__;
const el = (id) => document.getElementById(id);
const days = DATA.daily.map(d => d.day);
el("range").textContent = days.length ? `${days[0]} to ${days[days.length-1]}, ${days.length} days` : "No data yet";

const complete = DATA.daily.filter(d => d.is_complete);
const avg = (xs) => xs.length ? (xs.reduce((a,b)=>a+b,0)/xs.length) : null;
const fmt = (x, u) => x === null ? "n/a" : x.toFixed(1) + u;
const tiles = [
  ["Average temperature", fmt(avg(complete.map(d=>d.temp_avg_c).filter(x=>x!==null)), " °C")],
  ["Warmest day", complete.length ? fmt(Math.max(...complete.map(d=>d.temp_max_c)), " °C") : "n/a"],
  ["Coldest day", complete.length ? fmt(Math.min(...complete.map(d=>d.temp_min_c)), " °C") : "n/a"],
  ["Rainy days (1 mm or more)", String(complete.filter(d=>d.is_rainy_day).length)],
];
el("tiles").innerHTML = tiles.map(t => `<div class="tile"><b>${t[1]}</b><span>${t[0]}</span></div>`).join("");

new Chart(el("temp"), { type:"line", data:{ labels:days, datasets:[
  { label:"Max", data:DATA.daily.map(d=>d.temp_max_c), borderColor:"#d3261b", pointRadius:0, borderWidth:1.5 },
  { label:"Average", data:DATA.daily.map(d=>d.temp_avg_c), borderColor:"#5b6475", pointRadius:0, borderWidth:1.5 },
  { label:"Min", data:DATA.daily.map(d=>d.temp_min_c), borderColor:"#1f5f8b", pointRadius:0, borderWidth:1.5 } ]},
  options:{ interaction:{mode:"index",intersect:false}, scales:{ x:{ ticks:{ maxTicksLimit:10 } } } } });
new Chart(el("rain"), { type:"bar", data:{ labels:days, datasets:[
  { label:"Precipitation (mm)", data:DATA.daily.map(d=>d.precipitation_mm), backgroundColor:"#1f5f8b" } ]},
  options:{ scales:{ x:{ ticks:{ maxTicksLimit:10 } } } } });

const cell = (v) => `<td>${v === null ? "n/a" : v}</td>`;
el("months").innerHTML = "<tr><th>Month</th><th>Days</th><th>Avg °C</th><th>Min °C</th><th>Max °C</th><th>Rain mm</th><th>Rainy days</th></tr>" +
  DATA.monthly.map(m => "<tr>" + [m.month.slice(0,7), m.days, m.temp_avg_c, m.temp_min_c, m.temp_max_c, m.precipitation_mm, m.rainy_days].map(cell).join("") + "</tr>").join("");
el("checks").innerHTML = "<tr><th>Check</th><th>Rule</th><th>Level</th><th>Violations</th><th>Result</th></tr>" +
  DATA.checks.map(c => `<tr><td>${c.name}</td><td>${c.description}</td><td>${c.severity}</td><td>${c.violations}</td><td class="${c.passed ? "ok" : "bad"}">${c.passed ? "pass" : "fail"}</td></tr>`).join("");
</script>
</body>
</html>
"""


def _rows(con, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    names = [d[0] for d in cursor.description]
    out = []
    for values in cursor.fetchall():
        row = {}
        for name, value in zip(names, values):
            row[name] = value.isoformat() if hasattr(value, "isoformat") else value
        out.append(row)
    return out


def build_report(con, results: list[CheckResult], out_dir: Path) -> Path:
    data = {
        "daily": _rows(con, "select * from daily_weather order by day"),
        "monthly": _rows(con, "select * from monthly_summary order by month"),
        "checks": [
            {
                "name": r.check.name,
                "description": r.check.description,
                "severity": r.check.severity,
                "violations": r.violations,
                "passed": r.passed,
            }
            for r in results
        ],
    }
    # "<" is escaped so the JSON can never close the script tag.
    payload = json.dumps(data).replace("<", "\\u003c")
    html = (
        TEMPLATE.replace("__DATA__", payload)
        .replace("__CHART_JS__", CHART_JS)
        .replace("__GENERATED__", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "index.html"
    path.write_text(html, encoding="utf-8")
    return path
