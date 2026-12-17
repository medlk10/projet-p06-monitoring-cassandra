-- Requetes principales du projet.
-- Remplacer la date par un jour present dans les donnees generees.

USE monitoring_ks;

-- 1. Liste des applications supervisees.
SELECT app_id, name, description FROM applications;

-- 2. Dernieres mesures d'une application pour un jour.
SELECT measured_at, endpoint, response_time_ms, status_code
FROM metrics_by_app_day
WHERE app_id = 'plateforme-ecommerce' AND day = '2026-12-13'
LIMIT 20;

-- 3. Mesures dans un intervalle de temps (clustering sur measured_at).
SELECT measured_at, endpoint, response_time_ms, status_code
FROM metrics_by_app_day
WHERE app_id = 'plateforme-ecommerce' AND day = '2026-12-13'
  AND measured_at >= '2026-12-13 09:00:00'
  AND measured_at <  '2026-12-13 12:00:00';

-- 4. Erreurs d'une application pour un jour, sans ALLOW FILTERING.
SELECT measured_at, endpoint, response_time_ms, status_code
FROM errors_by_app_day
WHERE app_id = 'api-paiement' AND day = '2026-12-13'
LIMIT 20;

-- 5. Evolution journaliere d'une application.
SELECT day, total_requests, error_count, error_rate,
       avg_response_ms, p95_response_ms
FROM daily_stats_by_app
WHERE app_id = 'plateforme-ecommerce';

-- 6. Statistiques d'un jour precis.
SELECT day, total_requests, error_rate, avg_response_ms, max_response_ms
FROM daily_stats_by_app
WHERE app_id = 'service-rapports' AND day = '2026-12-13';

-- 7. Alertes recentes d'une application.
SELECT triggered_at, message, avg_response_ms, error_rate, total_requests
FROM alerts_by_app
WHERE app_id = 'service-rapports'
LIMIT 10;

-- 8. Nombre de mesures stockees pour une partition.
SELECT COUNT(*) FROM metrics_by_app_day
WHERE app_id = 'application-mobile' AND day = '2026-12-13';
