#!/usr/bin/env python3
"""Daily traffic anomaly detector for rediagram.com using GA4 Data API.
Checks if today's traffic is abnormally high or low compared to 7-day average.
Run daily via cron, alerts if anomaly detected.
"""

import sys
import json
from datetime import datetime, timedelta, timezone
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
)

PROPERTY_ID = "537097137"
CREDENTIALS_PATH = "/root/.openclaw/workspace/v0-ai-image-editing/config/ga4-service-account.json"


def get_daily_count(client, start_date, end_date):
    """Get total page views for a date range."""
    request = RunReportRequest(
        property=f"properties/{PROPERTY_ID}",
        date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
        dimensions=[Dimension(name="date")],
        metrics=[Metric(name="screenPageViews")],
    )
    response = client.run_report(request)
    total = 0
    for row in response.rows:
        total += int(row.metric_values[0].value)
    return total


def main():
    # Use service account credentials
    import os
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = CREDENTIALS_PATH

    client = BetaAnalyticsDataClient()

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")

    # Today's count
    today_count = get_daily_count(client, today, today)

    # Last 7 days count (excluding today) for average
    week_count = get_daily_count(client, week_ago, yesterday)

    daily_avg = round(week_count / 7, 1) if week_count > 0 else 0

    # 当前 UTC 小时（cron 跑在 00:30 UTC，当天数据几乎必然为 0，不能用全天均值对比）
    now_utc = datetime.now(timezone.utc)
    elapsed_hours = max(now_utc.hour, 1)
    # 按已过小时数折算的“当前应有访问量”
    expected_so_far = daily_avg * elapsed_hours / 24.0
    # 飙升阈值也用折算值，避免早盘误报
    spike_threshold = max(int(expected_so_far * 3), 10)

    alert_triggered = False
    alert_msg = ""

    # 数据样本太少（日均 < 3）时不做告警，避免小站噪音
    MIN_DAILY_AVG = 3.0

    if daily_avg >= MIN_DAILY_AVG and today_count >= spike_threshold and spike_threshold > 0:
        alert_triggered = True
        alert_msg = (f"🔥 流量异常飙升！今日访问 {today_count} 次，"
                     f"按当前时段应约 {expected_so_far:.1f} 次（日均 {daily_avg}）")

    # 归零告警只在当天过半后判断，且要有统计意义
    if daily_avg >= MIN_DAILY_AVG and today_count == 0 and elapsed_hours >= 12:
        alert_triggered = True
        alert_msg = (f"⚠️ 流量异常归零！UTC 已过 {elapsed_hours}h 仍无访问，"
                     f"日均 {daily_avg} 次，可能存在服务故障")

    if alert_triggered:
        print(f"ALERT: [rediagram.com 工具站] {alert_msg}")
        print(f"DATE: {now_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"TODAY_COUNT: {today_count}")
        print(f"DAILY_AVG: {daily_avg}")
        print(f"EXPECTED_SO_FAR: {expected_so_far:.1f}")
        print(f"WEEK_COUNT: {week_count}")
        sys.exit(2)
    else:
        print(f"OK: [rediagram.com 工具站] 今日访问 {today_count} 次，"
              f"日均 {daily_avg} 次，当前时段应约 {expected_so_far:.1f} 次，无异常")
        sys.exit(0)


if __name__ == "__main__":
    main()
