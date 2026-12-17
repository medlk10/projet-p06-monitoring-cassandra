"""Simulation des mesures et calculs utilises par l'API et les tests."""

import math
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone


APPLICATIONS = [
    {
        "app_id": "plateforme-ecommerce",
        "name": "Plateforme e-commerce",
        "description": "Catalogue, recherche et commandes en ligne",
        "base_response_ms": 180,
        "error_rate": 0.015,
        "endpoints": ["/accueil", "/produits", "/recherche", "/panier", "/commande"],
    },
    {
        "app_id": "application-mobile",
        "name": "Application mobile clients",
        "description": "Services utilises par les clients sur mobile",
        "base_response_ms": 240,
        "error_rate": 0.025,
        "endpoints": ["/connexion", "/produits", "/panier", "/commandes"],
    },
    {
        "app_id": "api-paiement",
        "name": "API de paiement",
        "description": "Paiement et verification des transactions",
        "base_response_ms": 320,
        "error_rate": 0.020,
        "endpoints": ["/paiement", "/remboursement", "/verification"],
    },
    {
        "app_id": "espace-client",
        "name": "Espace client",
        "description": "Compte, factures et demandes des clients",
        "base_response_ms": 210,
        "error_rate": 0.012,
        "endpoints": ["/profil", "/factures", "/demandes", "/documents"],
    },
    {
        "app_id": "service-rapports",
        "name": "Service de generation de rapports",
        "description": "Rapports d'activite et exports internes",
        "base_response_ms": 560,
        "error_rate": 0.035,
        "endpoints": ["/rapports/jour", "/rapports/mois", "/export"],
    },
]

RESPONSE_THRESHOLD_MS = 900
ERROR_RATE_THRESHOLD = 0.15


def generate_metrics(total=10000, days=7, end_day=None, seed=42):
    """Genere des mesures reparties sur les cinq applications."""
    if total <= 0 or days <= 0:
        raise ValueError("total et days doivent etre positifs")

    rng = random.Random(seed)
    end_day = end_day or datetime.now(timezone.utc).date()
    start_day = end_day - timedelta(days=days - 1)

    # Un incident par application, a un moment different, pour que les
    # alertes et les graphiques montrent des cas reels a commenter.
    incidents = {}
    for index, app in enumerate(APPLICATIONS):
        incident_day = start_day + timedelta(days=(index * 2 + 1) % days)
        incident_start = datetime.combine(
            incident_day, time(hour=9 + index), tzinfo=timezone.utc
        )
        incidents[app["app_id"]] = (
            incident_start,
            incident_start + timedelta(hours=2),
        )

    per_app = total // len(APPLICATIONS)
    remainder = total % len(APPLICATIONS)
    metrics = []

    for index, app in enumerate(APPLICATIONS):
        count = per_app + (1 if index < remainder else 0)
        for _ in range(count):
            day_offset = rng.randrange(days)
            measured_day = start_day + timedelta(days=day_offset)
            # Plus de trafic pendant les heures de travail.
            hour = rng.choices(
                range(24),
                weights=[2, 1, 1, 1, 1, 2, 4, 7, 10, 12, 12, 11,
                         9, 10, 11, 11, 10, 8, 6, 5, 4, 3, 3, 2],
            )[0]
            measured_at = datetime.combine(
                measured_day,
                time(hour=hour, minute=rng.randrange(60),
                     second=rng.randrange(60)),
                tzinfo=timezone.utc,
            )

            peak_factor = 1.35 if 9 <= hour <= 17 else 0.85
            response = rng.gauss(app["base_response_ms"], 55) * peak_factor
            error_rate = app["error_rate"]

            start, end = incidents[app["app_id"]]
            if start <= measured_at < end:
                response *= rng.uniform(2.2, 3.4)
                error_rate = 0.22

            response = max(35, int(response))
            is_error = rng.random() < error_rate
            if is_error:
                status_code = rng.choice([500, 502, 503])
                response = int(response * rng.uniform(1.2, 1.8))
            else:
                status_code = rng.choice([200, 200, 200, 201, 204])

            cpu = min(96.0, max(8.0, rng.gauss(38 + response / 28, 9)))
            memory = min(94.0, max(18.0, rng.gauss(52 + response / 45, 8)))

            metrics.append(
                {
                    "app_id": app["app_id"],
                    "day": measured_day,
                    "measured_at": measured_at,
                    "endpoint": rng.choice(app["endpoints"]),
                    "response_time_ms": response,
                    "status_code": status_code,
                    "is_error": is_error,
                    "cpu_percent": round(cpu, 1),
                    "memory_percent": round(memory, 1),
                }
            )

    metrics.sort(key=lambda item: item["measured_at"])
    return metrics


def percentile(values, percent):
    if not values:
        return 0
    ordered = sorted(values)
    position = math.ceil(percent / 100 * len(ordered)) - 1
    return ordered[max(0, min(position, len(ordered) - 1))]


def summarize(metrics):
    """Resume une liste de mesures (dictionnaires)."""
    if not metrics:
        return {
            "total_requests": 0,
            "error_count": 0,
            "error_rate": 0.0,
            "avg_response_ms": 0.0,
            "max_response_ms": 0,
            "p95_response_ms": 0,
        }

    responses = [item["response_time_ms"] for item in metrics]
    errors = sum(1 for item in metrics if item["is_error"])
    return {
        "total_requests": len(metrics),
        "error_count": errors,
        "error_rate": round(errors / len(metrics), 4),
        "avg_response_ms": round(sum(responses) / len(responses), 1),
        "max_response_ms": max(responses),
        "p95_response_ms": percentile(responses, 95),
    }


def daily_statistics(metrics):
    groups = defaultdict(list)
    for item in metrics:
        groups[(item["app_id"], item["day"])].append(item)

    result = []
    for (app_id, day), items in sorted(groups.items()):
        summary = summarize(items)
        result.append({"app_id": app_id, "day": day, **summary})
    return result


def detect_alerts(metrics):
    """Une alerte par application et par heure depassant un seuil."""
    groups = defaultdict(list)
    for item in metrics:
        hour = item["measured_at"].replace(minute=0, second=0, microsecond=0)
        groups[(item["app_id"], hour)].append(item)

    alerts = []
    for (app_id, hour), items in sorted(groups.items()):
        if len(items) < 20:
            continue
        summary = summarize(items)
        reasons = []
        if summary["avg_response_ms"] > RESPONSE_THRESHOLD_MS:
            reasons.append(
                "temps de reponse moyen superieur a "
                f"{RESPONSE_THRESHOLD_MS} ms"
            )
        if summary["error_rate"] > ERROR_RATE_THRESHOLD:
            reasons.append("taux d'erreur superieur a 15 %")
        if reasons:
            alerts.append(
                {
                    "app_id": app_id,
                    "triggered_at": hour,
                    "message": " ; ".join(reasons),
                    "avg_response_ms": summary["avg_response_ms"],
                    "error_rate": summary["error_rate"],
                    "total_requests": summary["total_requests"],
                }
            )
    return alerts
