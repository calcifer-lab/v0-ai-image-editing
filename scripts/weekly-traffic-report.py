#!/usr/bin/env python3
"""Weekly traffic report for rediagram.com using GA4 Data API.
Generates a weekly summary with PV, UV, top pages, traffic sources, and geo.
Run every Saturday via cron.
"""

import sys
import os
import json
from datetime import datetime, timedelta, timezone
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
    OrderBy,
)

PROPERTY_ID = "537097137"
CREDENTIALS_PATH = "/root/.openclaw/workspace/v0-ai-image-editing/config/ga4-service-account.json"


def run_report(client, start_date, end_date, dimensions, metrics, order_metric=None, limit=10):
    """Run a GA4 report and return rows as list of dicts."""
    kwargs = dict(
        property=f"properties/{PROPERTY_ID}",
        date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
        dimensions=[Dimension(name=d) for d in dimensions],
        metrics=[Metric(name=m) for m in metrics],
        limit=limit,
    )
    if order_metric:
        kwargs["order_bys"] = [OrderBy(
            metric=OrderBy.MetricOrderBy(metric_name=order_metric),
            desc=True,
        )]
    request = RunReportRequest(**kwargs)
    response = client.run_report(request)
    rows = []
    for row in response.rows:
        dim_vals = {dim: row.dimension_values[i].value for i, dim in enumerate(dimensions)}
        metric_vals = {m: row.metric_values[i].value for i, m in enumerate(metrics)}
        rows.append({**dim_vals, **metric_vals})
    return rows


def main():
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = CREDENTIALS_PATH
    client = BetaAnalyticsDataClient()

    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    two_weeks_ago = (now - timedelta(days=14)).strftime("%Y-%m-%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    # 1. Total PV this week
    this_week = run_report(client, week_ago, yesterday, ["date"], ["screenPageViews"])
    total_pv = sum(int(r["screenPageViews"]) for r in this_week)

    # 2. Total PV last week (for comparison)
    last_week = run_report(client, two_weeks_ago, (now - timedelta(days=8)).strftime("%Y-%m-%d"), ["date"], ["screenPageViews"])
    last_pv = sum(int(r["screenPageViews"]) for r in last_week)

    # 3. Unique visitors (sessions)
    uv_data = run_report(client, week_ago, yesterday, ["sessionSource"], ["sessions"])
    total_uv = sum(int(r["sessions"]) for r in uv_data)

    # 4. Top pages
    top_pages = run_report(
        client, week_ago, yesterday,
        ["pagePath", "pageTitle"],
        ["screenPageViews"],
        order_metric="screenPageViews",
        limit=5,
    )

    # 5. Traffic sources
    top_sources = run_report(
        client, week_ago, yesterday,
        ["sessionSource"],
        ["sessions"],
        order_metric="sessions",
        limit=5,
    )

    # 6. Geo
    top_geo = run_report(
        client, week_ago, yesterday,
        ["country", "city"],
        ["sessions"],
        order_metric="sessions",
        limit=5,
    )

    # Calculate trend
    if last_pv > 0:
        trend = ((total_pv - last_pv) / last_pv) * 100
        trend_str = f"{'+' if trend >= 0 else ''}{trend:.0f}%"
    else:
        trend_str = "N/A"

    daily_avg = round(total_pv / 7, 1) if total_pv > 0 else 0

    # Output report
    print(f"📊 [rediagram.com 工具站] 流量周报")
    print(f"统计周期: {week_ago} ~ {yesterday}")
    print(f"")
    print(f"📈 本周总览")
    print(f"  总访问量(PV): {total_pv}（上周 {last_pv}，{trend_str}）")
    print(f"  日均访问: {daily_avg}")
    print(f"  独立会话: {total_uv}")
    print(f"")
    print(f"📄 热门页面 Top 5")
    for i, r in enumerate(top_pages, 1):
        path = r.get("pagePath", "?")
        title = r.get("pageTitle", "?")[:40]
        pv = r.get("screenPageViews", "0")
        print(f"  {i}. {title} ({path}) — {pv} 次")
    print(f"")
    print(f"🔗 流量来源 Top 5")
    for i, r in enumerate(top_sources, 1):
        src = r.get("sessionSource", "?")
        sessions = r.get("sessions", "0")
        print(f"  {i}. {src} — {sessions} 会话")
    print(f"")
    print(f"🌍 访问地区 Top 5")
    for i, r in enumerate(top_geo, 1):
        country = r.get("country", "?")
        city = r.get("city", "?")
        sessions = r.get("sessions", "0")
        print(f"  {i}. {country} / {city} — {sessions} 会话")
    print(f"")
    print(f"=== End of Weekly Report ===")

    sys.exit(0)


if __name__ == "__main__":
    main()
