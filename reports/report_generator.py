"""
report_generator.py

Reads pipeline/normalized/normalized_latest.json and produces:
  - reports/output/report_latest.csv   (Power BI / Tableau / Excel-ready)
  - reports/output/report_latest.html  (quick human-readable summary)
  - reports/output/health_latest.json  (per-source freshness/failure alerts)

This is the "clean reporting layer" piece of the resume bullet.

Run standalone:
    python reports/report_generator.py
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
NORMALIZED_PATH = BASE_DIR / "pipeline" / "normalized" / "normalized_latest.json"
OUTPUT_DIR = BASE_DIR / "reports" / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

STALE_THRESHOLD_MINUTES = 60


def load_normalized() -> dict:
    with open(NORMALIZED_PATH, "r") as f:
        return json.load(f)


def build_dataframe(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload["records"])
    if df.empty:
        return df
    # format="mixed" matters here: sources return different datetime shapes
    # (weather gives full timestamps, forex gives date-only strings). Without
    # it, pandas infers a format from the first row and silently nulls out
    # every row that doesn't match — a real bug caught while testing this
    # exact pipeline against multi-source data.
    df["observed_at"] = pd.to_datetime(df["observed_at"], errors="coerce", utc=True, format="mixed")
    return df


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    summary = (
        df.groupby(["source", "domain", "metric"])["value"]
        .agg(["min", "max", "mean", "count"])
        .reset_index()
        .rename(columns={"mean": "avg"})
    )
    return summary


def build_health_report(payload: dict) -> dict:
    now = datetime.now(timezone.utc)
    alerts = []

    for source, info in payload["source_health"].items():
        if info["status"] != "ok":
            alerts.append({
                "source": source,
                "severity": "critical",
                "message": f"{source} produced 0 records ({info['status']}): {info.get('error', 'n/a')}",
            })

    generated_at = datetime.fromisoformat(payload["generated_at"])
    age_minutes = (now - generated_at).total_seconds() / 60
    if age_minutes > STALE_THRESHOLD_MINUTES:
        alerts.append({
            "source": "pipeline",
            "severity": "warning",
            "message": f"Normalized data is {age_minutes:.0f} minutes old (threshold: {STALE_THRESHOLD_MINUTES}m)",
        })

    return {
        "checked_at": now.isoformat(),
        "data_age_minutes": round(age_minutes, 1),
        "alert_count": len(alerts),
        "alerts": alerts,
    }


def render_html(df: pd.DataFrame, summary: pd.DataFrame, health: dict) -> str:
    alert_rows = "".join(
        f"<tr><td>{a['severity'].upper()}</td><td>{a['source']}</td><td>{a['message']}</td></tr>"
        for a in health["alerts"]
    ) or "<tr><td colspan='3'>No alerts — all sources healthy.</td></tr>"

    summary_table = summary.to_html(index=False, border=0) if not summary.empty else "<p>No data available.</p>"

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Data Feed Report</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 2rem; color: #222; }}
  h1 {{ font-size: 1.4rem; }}
  table {{ border-collapse: collapse; width: 100%; margin-bottom: 1.5rem; }}
  th, td {{ text-align: left; padding: 6px 10px; border-bottom: 1px solid #ddd; font-size: 0.9rem; }}
  th {{ background: #f4f4f4; }}
  .meta {{ color: #666; font-size: 0.85rem; margin-bottom: 1.5rem; }}
</style>
</head>
<body>
  <h1>Real-Time Data Feed Report</h1>
  <div class="meta">Generated: {health['checked_at']} &nbsp;|&nbsp; Data age: {health['data_age_minutes']} min</div>

  <h2>Alerts ({health['alert_count']})</h2>
  <table><tr><th>Severity</th><th>Source</th><th>Message</th></tr>{alert_rows}</table>

  <h2>Metric Summary</h2>
  {summary_table}
</body>
</html>"""


def run_report():
    payload = load_normalized()
    df = build_dataframe(payload)
    summary = summarize(df)
    health = build_health_report(payload)

    csv_path = OUTPUT_DIR / "report_latest.csv"
    if not df.empty:
        df.to_csv(csv_path, index=False)

    html_path = OUTPUT_DIR / "report_latest.html"
    # encoding="utf-8" is required here — without it, Windows defaults to
    # the system locale encoding (often cp1252), which mangles the em dash
    # in "No alerts — all sources healthy" into a garbled character.
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(render_html(df, summary, health))

    health_path = OUTPUT_DIR / "health_latest.json"
    with open(health_path, "w") as f:
        json.dump(health, f, indent=2)

    print(f"CSV report:    {csv_path}")
    print(f"HTML report:   {html_path}")
    print(f"Health report: {health_path}")
    print(f"Alerts: {health['alert_count']}")
    return {"csv": str(csv_path), "html": str(html_path), "health": str(health_path)}


if __name__ == "__main__":
    run_report()
