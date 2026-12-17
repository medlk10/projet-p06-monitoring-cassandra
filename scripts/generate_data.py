"""Collecteur simule : insere les applications et leurs mesures."""

import argparse
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cassandra.concurrent import execute_concurrent_with_args

from app.db import get_session
from app.logic import (
    APPLICATIONS,
    daily_statistics,
    detect_alerts,
    generate_metrics,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--total", type=int, default=10000)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument(
        "--reset",
        action="store_true",
        help="vide les tables avant insertion",
    )
    args = parser.parse_args()

    session = get_session()

    if args.reset:
        for table in [
            "metrics_by_app_day",
            "errors_by_app_day",
            "daily_stats_by_app",
            "alerts_by_app",
            "applications",
        ]:
            session.execute(f"TRUNCATE {table}")
        print("Tables videes")

    now = datetime.now(timezone.utc)
    for app in APPLICATIONS:
        session.execute(
            "INSERT INTO applications (app_id, name, description, created_at) "
            "VALUES (%s, %s, %s, %s)",
            (app["app_id"], app["name"], app["description"], now),
        )
    print(f"{len(APPLICATIONS)} applications inserees")

    metrics = generate_metrics(total=args.total, days=args.days)

    insert_metric = session.prepare(
        "INSERT INTO metrics_by_app_day "
        "(app_id, day, measured_at, metric_id, endpoint, response_time_ms, "
        "status_code, is_error, cpu_percent, memory_percent) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )
    rows = []
    error_rows = []
    for item in metrics:
        metric_id = uuid.uuid1()
        rows.append(
            (
                item["app_id"], item["day"], item["measured_at"], metric_id,
                item["endpoint"], item["response_time_ms"],
                item["status_code"], item["is_error"],
                item["cpu_percent"], item["memory_percent"],
            )
        )
        if item["is_error"]:
            error_rows.append(
                (
                    item["app_id"], item["day"], item["measured_at"],
                    metric_id, item["endpoint"], item["response_time_ms"],
                    item["status_code"],
                )
            )

    results = execute_concurrent_with_args(
        session, insert_metric, rows, concurrency=40
    )
    failed = [error for success, error in results if not success]
    if failed:
        raise RuntimeError(f"{len(failed)} insertions en echec : {failed[0]}")
    print(f"{len(rows)} mesures inserees")

    insert_error = session.prepare(
        "INSERT INTO errors_by_app_day "
        "(app_id, day, measured_at, metric_id, endpoint, "
        "response_time_ms, status_code) VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    execute_concurrent_with_args(
        session, insert_error, error_rows, concurrency=40
    )
    print(f"{len(error_rows)} erreurs inserees")

    for stats in daily_statistics(metrics):
        session.execute(
            "INSERT INTO daily_stats_by_app "
            "(app_id, day, total_requests, error_count, error_rate, "
            "avg_response_ms, max_response_ms, p95_response_ms) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                stats["app_id"], stats["day"], stats["total_requests"],
                stats["error_count"], stats["error_rate"],
                stats["avg_response_ms"], stats["max_response_ms"],
                stats["p95_response_ms"],
            ),
        )

    alerts = detect_alerts(metrics)
    for alert in alerts:
        session.execute(
            "INSERT INTO alerts_by_app "
            "(app_id, triggered_at, alert_id, message, avg_response_ms, "
            "error_rate, total_requests) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                alert["app_id"], alert["triggered_at"], uuid.uuid1(),
                alert["message"], alert["avg_response_ms"],
                alert["error_rate"], alert["total_requests"],
            ),
        )
    print(f"{len(alerts)} alertes generees")
    print("Generation terminee")


if __name__ == "__main__":
    main()
