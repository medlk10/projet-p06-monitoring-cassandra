-- Projet P06 : monitoring des performances applicatives
-- Modelisation orientee requetes : chaque table repond a une question precise.

CREATE KEYSPACE IF NOT EXISTS monitoring_ks
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE monitoring_ks;

-- Liste des applications supervisees.
CREATE TABLE IF NOT EXISTS applications (
    app_id text PRIMARY KEY,
    name text,
    description text,
    created_at timestamp
);

-- Requete principale : les mesures d'une application pour un jour donne,
-- de la plus recente a la plus ancienne.
-- La partition (app_id, day) evite une partition trop grande.
CREATE TABLE IF NOT EXISTS metrics_by_app_day (
    app_id text,
    day date,
    measured_at timestamp,
    metric_id timeuuid,
    endpoint text,
    response_time_ms int,
    status_code int,
    is_error boolean,
    cpu_percent double,
    memory_percent double,
    PRIMARY KEY ((app_id, day), measured_at, metric_id)
) WITH CLUSTERING ORDER BY (measured_at DESC, metric_id DESC);

-- Meme idee, mais uniquement les erreurs : on evite de filtrer toute la
-- table des mesures pour retrouver les incidents d'une journee.
CREATE TABLE IF NOT EXISTS errors_by_app_day (
    app_id text,
    day date,
    measured_at timestamp,
    metric_id timeuuid,
    endpoint text,
    response_time_ms int,
    status_code int,
    PRIMARY KEY ((app_id, day), measured_at, metric_id)
) WITH CLUSTERING ORDER BY (measured_at DESC, metric_id DESC);

-- Statistiques deja calculees par jour, pour le tableau de bord.
CREATE TABLE IF NOT EXISTS daily_stats_by_app (
    app_id text,
    day date,
    total_requests int,
    error_count int,
    error_rate double,
    avg_response_ms double,
    max_response_ms int,
    p95_response_ms int,
    PRIMARY KEY (app_id, day)
) WITH CLUSTERING ORDER BY (day DESC);

-- Alertes declenchees quand un seuil est depasse.
CREATE TABLE IF NOT EXISTS alerts_by_app (
    app_id text,
    triggered_at timestamp,
    alert_id timeuuid,
    message text,
    avg_response_ms double,
    error_rate double,
    total_requests int,
    PRIMARY KEY (app_id, triggered_at, alert_id)
) WITH CLUSTERING ORDER BY (triggered_at DESC, alert_id DESC);
