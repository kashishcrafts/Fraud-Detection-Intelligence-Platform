"""Standalone Streamlit demo for the fraud detection model.

This app loads the trained Random Forest directly and lets a reviewer
enter transaction features and see a prediction. It is a self-contained
demo of the model; the full platform (FastAPI backend, auth, PostgreSQL,
batch pipelines) lives in app.py and backend/ and is deployed separately.
"""

from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

MODEL_PATH = Path(__file__).resolve().parent / "models" / "random_forest.pkl"


@st.cache_resource
def load_model():
    return joblib.load(MODEL_PATH)


st.set_page_config(page_title="Fraud Detection Demo", page_icon="shield", layout="wide")

model = load_model()
features = list(model.feature_names_in_)

st.title("Fraud Detection Demo")
st.caption(
    "Standalone demo of the trained Random Forest. The full platform "
    "(FastAPI, auth, PostgreSQL) is in backend/."
)

col_inputs, col_result = st.columns([2, 1], gap="large")

with col_inputs:
    st.subheader("Transaction features")
    values = {}
    with st.container():
        c1, c2 = st.columns(2)
        with c1:
            values["Time"] = st.number_input(
                "Time (seconds since first transaction)", value=0.0, step=1.0
            )
        with c2:
            values["Amount"] = st.number_input(
                "Amount", value=0.0, step=1.0, format="%.2f"
            )
    st.caption("V1..V28 are the PCA-transformed components from the dataset.")
    rows = [st.columns(4) for _ in range(7)]
    for idx, feature in enumerate([f"V{i}" for i in range(1, 29)]):
        col = rows[idx // 4][idx % 4]
        values[feature] = col.number_input(feature, value=0.0, step=1.0, format="%.4f")

    run = st.button("Predict fraud probability", type="primary", use_container_width=True)

with col_result:
    st.subheader("Prediction")
    if run:
        row = pd.DataFrame([{f: values[f] for f in features}])
        proba = model.predict_proba(row)[0]
        fraud_prob = float(proba[1])
        st.metric("Fraud probability", f"{fraud_prob * 100:.2f}%")
        if fraud_prob >= 0.5:
            st.error("Flagged as fraudulent")
        else:
            st.success("Looks legitimate")
        st.caption("Threshold at 0.5 for this demo.")
    else:
        st.info("Fill in the features and press predict.")

st.divider()
st.subheader("Top features by importance")
importance = pd.DataFrame(
    {"Feature": features, "Importance": model.feature_importances_}
).sort_values("Importance", ascending=False).head(10)
fig = px.bar(
    importance,
    x="Importance",
    y="Feature",
    orientation="h",
    color_discrete_sequence=["#34d399"],
)
fig.update_layout(coloraxis_showscale=False, height=380)
st.plotly_chart(fig, use_container_width=True)
