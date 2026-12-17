"""Acces a Cassandra. Toutes les requetes utilisent la cle de partition."""

import uuid
from datetime import date, datetime, timedelta, timezone

from cassandra.cluster import Cluster
from cassandra.query import dict_factory

from app.config import CASSANDRA_HOST, CASSANDRA_PORT, KEYSPACE


_cluster = None
_session = None


def get_session():
    global _cluster, _session
    if _session is None:
        _cluster = Cluster(
            [CASSANDRA_HOST], port=CASSANDRA_PORT, connect_timeout=10
        )
        _session = _cluster.connect(KEYSPACE)
        _session.row_factory = dict_factory
    return _session


def close():
    global _cluster, _session
    if _cluster is not None:
        _cluster.shutdown()
    _cluster = None
    _session = None


def _clean(row):
    result = {}
    for key, value in dict(row).items():
        # Le driver Cassandra renvoie les colonnes de type date sous forme
        # d'objet Date (days_from_epoch), pas de datetime.date.
        if hasattr(value, "days_from_epoch"):
            value = date(1970, 1, 1) + timedelta(days=value.days_from_epoch)
        if isinstance(value, (datetime, date)):
            result[key] = value.isoformat()
        elif isinstance(value, uuid.UUID):
            result[key] = str(value)
        else:
            result[key] = value
    return result


def list_applications():
    rows = get_session().execute(
        "SELECT app_id, name, description, created_at FROM applications"
    )
    return sorted((_clean(row) for row in rows), key=lambda item: item["app_id"])


def get_application(app_id):
    row = get_session().execute(
        "SELECT app_id, name, description, created_at "
        "FROM applications WHERE app_id = %s",
        (app_id,),
    ).one()
    return _clean(row) if row else None


def save_application(app_id, name, description):
    get_session().execute(
        "INSERT INTO applications (app_id, name, description, created_at) "
        "VALUES (%s, %s, %s, %s)",
        (app_id, name, description, datetime.now(timezone.utc)),
    )
    return get_application(app_id)


def update_application(app_id, name, description):
    get_session().execute(
        "UPDATE applications SET name = %s, description = %s "
        "WHERE app_id = %s",
        (name, description, app_id),
    )
    return get_application(app_id)


def latest_day(app_id):
    row = get_session().execute(
        "SELECT day FROM daily_stats_by_app WHERE app_id = %s LIMIT 1",
        (app_id,),
    ).one()
    if not row:
        return date.today()
    # Meme conversion que dans _clean : le driver renvoie un objet Date
    # (days_from_epoch), alors que l'API attend un datetime.date.
    value = row["day"]
    if hasattr(value, "days_from_epoch"):
        return date(1970, 1, 1) + timedelta(days=value.days_from_epoch)
    return value


def get_metrics(app_id, day, limit=500):
    rows = get_session().execute(
        "SELECT app_id, day, measured_at, metric_id, endpoint, "
        "response_time_ms, status_code, is_error, cpu_percent, memory_percent "
        "FROM metrics_by_app_day WHERE app_id = %s AND day = %s LIMIT %s",
        (app_id, day, limit),
    )
    return [_clean(row) for row in rows]


def get_errors(app_id, day, limit=100):
    rows = get_session().execute(
        "SELECT app_id, day, measured_at, metric_id, endpoint, "
        "response_time_ms, status_code FROM errors_by_app_day "
        "WHERE app_id = %s AND day = %s LIMIT %s",
        (app_id, day, limit),
    )
    return [_clean(row) for row in rows]


def get_daily_stats(app_id):
    rows = get_session().execute(
        "SELECT app_id, day, total_requests, error_count, error_rate, "
        "avg_response_ms, max_response_ms, p95_response_ms "
        "FROM daily_stats_by_app WHERE app_id = %s",
        (app_id,),
    )
    return [_clean(row) for row in rows]


def get_alerts(app_id, limit=50):
    rows = get_session().execute(
        "SELECT app_id, triggered_at, alert_id, message, avg_response_ms, "
        "error_rate, total_requests FROM alerts_by_app "
        "WHERE app_id = %s LIMIT %s",
        (app_id, limit),
    )
    return [_clean(row) for row in rows]


def insert_metric(metric):
    """Insere une mesure, et aussi dans la table des erreurs si besoin."""
    session = get_session()
    metric_id = uuid.uuid1()
    day = metric["measured_at"].date()
    session.execute(
        "INSERT INTO metrics_by_app_day "
        "(app_id, day, measured_at, metric_id, endpoint, response_time_ms, "
        "status_code, is_error, cpu_percent, memory_percent) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            metric["app_id"], day, metric["measured_at"], metric_id,
            metric["endpoint"], metric["response_time_ms"],
            metric["status_code"], metric["is_error"],
            metric["cpu_percent"], metric["memory_percent"],
        ),
    )
    if metric["is_error"]:
        session.execute(
            "INSERT INTO errors_by_app_day "
            "(app_id, day, measured_at, metric_id, endpoint, "
            "response_time_ms, status_code) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                metric["app_id"], day, metric["measured_at"], metric_id,
                metric["endpoint"], metric["response_time_ms"],
                metric["status_code"],
            ),
        )
    return str(metric_id)
