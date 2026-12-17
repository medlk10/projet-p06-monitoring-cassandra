"""Tableau de bord Streamlit. Il lit les donnees via l'API FastAPI."""

import os

import pandas as pd
import requests
import streamlit as st


API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="Monitoring des performances",
    layout="wide",
)

st.markdown(
    """
    <style>
    /* Les variables de theme Streamlit suivent le mode clair ou sombre
       choisi par l'utilisateur : aucun fond ni texte force en dur. */
    .stApp {
        background-color: var(--background-color);
        color: var(--text-color);
    }
    section[data-testid="stSidebar"] {
        background-color: var(--secondary-background-color);
    }
    h1, h2, h3 { color: var(--text-color); font-weight: 600; }
    div[data-testid="stMetric"] {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.35);
        border-radius: 6px;
        padding: 14px 16px;
    }
    div[data-testid="stMetricLabel"],
    div[data-testid="stMetricValue"] { color: var(--text-color); }
    div[data-testid="stMetricLabel"] { opacity: 0.75; }
    .stButton button {
        background-color: #3f655a;
        color: #ffffff;
        border: 1px solid #3f655a;
        border-radius: 5px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(path):
    response = requests.get(f"{API_URL}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


st.title("Monitoring des performances applicatives")
st.write(
    "Suivi des temps de reponse, des erreurs et des alertes "
    "des applications supervisees."
)

try:
    applications = api_get("/applications")
except requests.RequestException:
    st.error(
        "L'API ne repond pas. Verifiez que Cassandra est demarre, "
        "puis lancez l'API avec : "
        "uvicorn app.main:app --host 127.0.0.1 --port 8000"
    )
    st.stop()

if not applications:
    st.warning(
        "Aucune application trouvee. Lancez d'abord : "
        "python scripts/generate_data.py --reset"
    )
    st.stop()

names = {item["app_id"]: item["name"] for item in applications}

with st.sidebar:
    st.header("Filtres")
    app_id = st.selectbox(
        "Application",
        options=list(names),
        format_func=lambda value: names[value],
    )
    if st.button("Actualiser"):
        st.rerun()

try:
    stats = api_get(f"/applications/{app_id}/stats")
    alerts = api_get(f"/applications/{app_id}/alerts")
except requests.RequestException as error:
    st.error(f"Lecture impossible depuis l'API : {error}")
    st.stop()

if not stats:
    st.warning("Aucune statistique pour cette application.")
    st.stop()

days = [item["day"] for item in stats]
with st.sidebar:
    day = st.selectbox("Jour", options=days)

summary = api_get(f"/applications/{app_id}/summary?day={day}")
metrics = api_get(f"/applications/{app_id}/metrics?day={day}&limit=2000")
errors = api_get(f"/applications/{app_id}/errors?day={day}&limit=100")

st.subheader(f"{names[app_id]} - {day}")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Mesures", summary["total_requests"])
col2.metric("Temps moyen", f"{summary['avg_response_ms']} ms")
col3.metric("Temps p95", f"{summary['p95_response_ms']} ms")
col4.metric("Taux d'erreur", f"{summary['error_rate'] * 100:.1f} %")

if metrics:
    frame = pd.DataFrame(metrics)
    frame["measured_at"] = pd.to_datetime(frame["measured_at"])
    frame = frame.sort_values("measured_at")
    hourly = (
        frame.set_index("measured_at")
        .resample("h")
        .agg(
            temps_moyen_ms=("response_time_ms", "mean"),
            erreurs=("is_error", "sum"),
            mesures=("response_time_ms", "count"),
        )
        .fillna(0)
    )

    st.subheader("Temps de reponse moyen par heure")
    st.line_chart(hourly[["temps_moyen_ms"]], color="#3f655a")

    st.subheader("Nombre de mesures et d'erreurs par heure")
    st.bar_chart(hourly[["mesures", "erreurs"]], color=["#8a8d84", "#a34a3c"])

    st.subheader("Dernieres mesures")
    st.dataframe(
        frame[
            [
                "measured_at", "endpoint", "response_time_ms",
                "status_code", "cpu_percent", "memory_percent",
            ]
        ].tail(20),
        use_container_width=True,
        hide_index=True,
    )

st.subheader("Erreurs du jour")
if errors:
    st.dataframe(pd.DataFrame(errors), use_container_width=True, hide_index=True)
else:
    st.write("Aucune erreur enregistree pour ce jour.")

st.subheader("Alertes")
if alerts:
    st.dataframe(pd.DataFrame(alerts), use_container_width=True, hide_index=True)
else:
    st.write("Aucune alerte pour cette application.")

st.subheader("Statistiques par jour")
st.dataframe(pd.DataFrame(stats), use_container_width=True, hide_index=True)

st.caption("Source : Apache Cassandra, via l'API FastAPI du projet.")
