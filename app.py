import os

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from sklearn.metrics import auc, confusion_matrix, roc_curve

# Point this at the deployed API, or leave it for the local backend.
API_URL = os.environ.get("API_URL", "http://localhost:8000")


def authed_headers() -> dict:
    return {"Authorization": f"Bearer {st.session_state.token}"}


def api_json(method: str, path: str, **kwargs) -> tuple[dict | list, bool]:
    """Call the API and report failures in the UI instead of crashing the script."""
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=30, **kwargs)
        response.raise_for_status()
        return response.json(), True
    except requests.RequestException as exc:
        detail = ""
        if isinstance(exc, requests.HTTPError) and exc.response is not None:
            try:
                detail = exc.response.json().get("detail", "")
            except ValueError:
                detail = ""
        st.error(f"API request to {path} failed: {exc}. {detail}")
        return {}, False


st.set_page_config(page_title="Fraud Detection Intelligence Platform", layout="wide")

if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.username = None

st.sidebar.title("Fraud Detection Intelligence Platform")

if st.session_state.token is None:
    st.sidebar.subheader("Login")
    username_input = st.sidebar.text_input("Username")
    password_input = st.sidebar.text_input("Password", type="password")
    if st.sidebar.button("Sign in"):
        payload, ok = api_json(
            "POST",
            "/login",
            json={"username": username_input, "password": password_input},
        )
        if ok and "access_token" in payload:
            st.session_state.token = payload["access_token"]
            st.session_state.username = username_input
            st.rerun()
        else:
            st.sidebar.error("Login failed. Check the username and password.")
else:
    st.sidebar.success(f"Signed in as {st.session_state.username}")
    if st.sidebar.button("Logout"):
        st.session_state.token = None
        st.session_state.username = None
        st.rerun()

st.sidebar.markdown("#### Model metrics")
perf_col1, perf_col2 = st.sidebar.columns(2)
perf_col1.metric("Accuracy", "99.95%")
perf_col1.metric("Precision", "93%")
perf_col2.metric("Recall", "88%")
perf_col2.metric("F1", "90%")

if st.session_state.token is None:
    st.warning("Please sign in to use the platform.")
    st.stop()

page = st.sidebar.radio("Go to", ["Prediction Dashboard", "Prediction History", "Admin Dashboard"])

if page == "Prediction Dashboard":
    st.header("Prediction Dashboard")
    st.caption("Upload a transaction CSV to score every row with the Random Forest model.")

    uploaded_file = st.file_uploader("Upload transaction CSV", type=["csv"])

    if uploaded_file is None:
        st.info("Waiting for a CSV upload.")
        st.stop()

    df = pd.read_csv(uploaded_file)
    has_labels = "Class" in df.columns
    feature_df = df.drop(columns=["Class"]) if has_labels else df

    st.subheader("Data preview")
    st.dataframe(df.head())

    with st.spinner("Scoring transactions..."):
        payload, ok = api_json(
            "POST",
            "/predict-batch",
            json={"transactions": feature_df.values.tolist()},
            headers=authed_headers(),
        )

    if not ok:
        st.stop()

    df["Prediction"] = payload["predictions"]
    df["Fraud Probability (%)"] = [
        round(prob * 100, 2) for prob in payload["fraud_probabilities"]
    ]

    st.subheader("Results")
    st.dataframe(df.head())

    fraud_count = int((df["Prediction"] == 1).sum())
    genuine_count = len(df) - fraud_count
    fraud_pct = (fraud_count / len(df)) * 100

    stat_col1, stat_col2, stat_col3 = st.columns(3)
    stat_col1.metric("Fraud transactions", fraud_count)
    stat_col2.metric("Genuine transactions", genuine_count)
    stat_col3.metric("Fraud percentage", f"{fraud_pct:.2f}%")

    mix_fig = px.pie(
        names=["Genuine", "Fraud"],
        values=[genuine_count, fraud_count],
        title="Fraud vs genuine transactions",
    )
    st.plotly_chart(mix_fig, width="stretch")

    histogram_fig = px.histogram(
        df,
        x="Fraud Probability (%)",
        nbins=20,
        title="Fraud probability distribution",
    )
    st.plotly_chart(histogram_fig, width="stretch")

    st.subheader("Top 10 high-risk transactions")
    top_risk = df.sort_values("Fraud Probability (%)", ascending=False).head(10)
    risk_fig = px.bar(
        top_risk,
        x=top_risk.index,
        y="Fraud Probability (%)",
        title="Top 10 high-risk transactions",
    )
    st.plotly_chart(risk_fig, width="stretch")

    st.download_button(
        "Download prediction results",
        data=df.to_csv(index=False),
        file_name="fraud_predictions.csv",
        mime="text/csv",
    )

    if has_labels:
        st.subheader("Evaluation against the uploaded labels")
        st.caption("Your file includes the real Class column, so the app can compare.")

        cm = confusion_matrix(df["Class"], df["Prediction"])
        st.plotly_chart(
            px.imshow(cm, text_auto=True, title="Confusion matrix"),
            width="stretch",
        )

        fpr, tpr, _ = roc_curve(df["Class"], df["Fraud Probability (%)"] / 100)
        roc_auc = auc(fpr, tpr)
        st.plotly_chart(
            px.area(
                x=fpr,
                y=tpr,
                title=f"ROC curve (AUC = {roc_auc:.4f})",
                labels={"x": "False positive rate", "y": "True positive rate"},
            ),
            width="stretch",
        )
        st.metric("AUC score", f"{roc_auc:.4f}")

elif page == "Prediction History":
    st.header("Prediction History")

    payload, ok = api_json("GET", "/predictions", headers=authed_headers())
    if not ok:
        st.stop()

    if not payload:
        st.info("No predictions saved for this account yet.")
        st.stop()

    history_df = pd.DataFrame(payload)
    history_df["Fraud Probability (%)"] = (
        history_df["fraud_probability"] * 100
    ).round(2)
    history_df["Prediction"] = history_df["prediction"].map(
        {0: "Genuine", 1: "Fraud"}
    )
    history_df["Created At"] = pd.to_datetime(history_df["created_at"]).dt.strftime(
        "%d %b %Y %I:%M %p"
    )

    st.dataframe(history_df[["id", "Created At", "Prediction", "Fraud Probability (%)"]])

else:
    st.header("Admin Dashboard")

    payload, ok = api_json("GET", "/predictions", headers=authed_headers())
    if not ok:
        st.stop()

    if not payload:
        st.info("No prediction data to summarize yet.")
        st.stop()

    admin_df = pd.DataFrame(payload)
    total = len(admin_df)
    fraud = int((admin_df["prediction"] == 1).sum())
    genuine = total - fraud

    admin_col1, admin_col2, admin_col3 = st.columns(3)
    admin_col1.metric("Total predictions", total)
    admin_col2.metric("Fraud transactions", fraud)
    admin_col3.metric("Genuine transactions", genuine)

    admin_fig = px.pie(
        names=["Fraud", "Genuine"],
        values=[fraud, genuine],
        title="Prediction mix",
    )
    st.plotly_chart(admin_fig, width="stretch")
