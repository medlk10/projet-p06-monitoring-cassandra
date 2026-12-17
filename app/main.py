"""API de consultation des mesures stockees dans Cassandra."""

from datetime import date, datetime, timezone

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app import db
from app.logic import summarize


app = FastAPI(title="Monitoring des performances applicatives")


class ApplicationIn(BaseModel):
    app_id: str = Field(min_length=2, max_length=50, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=300)


class ApplicationUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=300)


class MetricIn(BaseModel):
    app_id: str
    endpoint: str = Field(min_length=1, max_length=100)
    response_time_ms: int = Field(ge=0, le=60000)
    status_code: int = Field(ge=100, le=599)
    cpu_percent: float = Field(default=0, ge=0, le=100)
    memory_percent: float = Field(default=0, ge=0, le=100)


def call_db(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Cassandra indisponible : {error}",
        ) from error


def require_application(app_id):
    application = call_db(db.get_application, app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application introuvable")
    return application


@app.get("/")
def home():
    return {"service": "monitoring", "documentation": "/docs"}


@app.get("/health")
def health():
    applications = call_db(db.list_applications)
    return {"status": "ok", "applications": len(applications)}


@app.get("/applications")
def applications():
    return call_db(db.list_applications)


@app.post("/applications", status_code=201)
def create_application(payload: ApplicationIn):
    if call_db(db.get_application, payload.app_id) is not None:
        raise HTTPException(status_code=409, detail="Application deja existante")
    return call_db(
        db.save_application, payload.app_id, payload.name, payload.description
    )


@app.put("/applications/{app_id}")
def update_application(app_id: str, payload: ApplicationUpdate):
    require_application(app_id)
    return call_db(
        db.update_application, app_id, payload.name, payload.description
    )


@app.get("/applications/{app_id}/metrics")
def metrics(
    app_id: str,
    day: date | None = None,
    limit: int = Query(default=500, ge=1, le=2000),
):
    require_application(app_id)
    selected_day = day or call_db(db.latest_day, app_id)
    return call_db(db.get_metrics, app_id, selected_day, limit)


@app.get("/applications/{app_id}/errors")
def errors(
    app_id: str,
    day: date | None = None,
    limit: int = Query(default=100, ge=1, le=500),
):
    require_application(app_id)
    selected_day = day or call_db(db.latest_day, app_id)
    return call_db(db.get_errors, app_id, selected_day, limit)


@app.get("/applications/{app_id}/stats")
def stats(app_id: str):
    require_application(app_id)
    return call_db(db.get_daily_stats, app_id)


@app.get("/applications/{app_id}/summary")
def summary(app_id: str, day: date | None = None):
    require_application(app_id)
    selected_day = day or call_db(db.latest_day, app_id)
    rows = call_db(db.get_metrics, app_id, selected_day, 2000)
    return {"app_id": app_id, "day": selected_day.isoformat(), **summarize(rows)}


@app.get("/applications/{app_id}/alerts")
def alerts(app_id: str, limit: int = Query(default=50, ge=1, le=200)):
    require_application(app_id)
    return call_db(db.get_alerts, app_id, limit)


@app.post("/metrics", status_code=201)
def create_metric(payload: MetricIn):
    require_application(payload.app_id)
    metric = {
        **payload.model_dump(),
        "measured_at": datetime.now(timezone.utc),
        "is_error": payload.status_code >= 500,
    }
    metric_id = call_db(db.insert_metric, metric)
    return {"metric_id": metric_id, "app_id": payload.app_id}
