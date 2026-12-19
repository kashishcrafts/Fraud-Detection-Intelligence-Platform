from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    insert,
    select,
)
from sqlalchemy.exc import IntegrityError

from backend.auth import (
    create_access_token,
    hash_password,
    verify_password,
    verify_token,
)
from database.db import engine

app = FastAPI(title="Fraud Detection Intelligence Platform")

# Resolve relative to this file so the app works regardless of the launch directory.
MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "random_forest.pkl"
model = joblib.load(MODEL_PATH)

metadata = MetaData()

predictions_table = Table(
    "predictions",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("prediction", Integer, nullable=False),
    Column("fraud_probability", Float),
    Column("username", String(100)),
    Column("created_at", DateTime, default=datetime.now(timezone.utc)),
)

users_table = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String(100), unique=True, nullable=False),
    Column("password", String(255), nullable=False),
)

metadata.create_all(engine)


class Transaction(BaseModel):
    features: list[float]


class BatchTransactions(BaseModel):
    transactions: list[list[float]]


class RegisterRequest(BaseModel):
    username: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


def _authorized_username(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")
    token = authorization.removeprefix("Bearer ").strip()
    username = verify_token(token)
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return username


def _require_valid_feature_count(features: list[float]) -> None:
    if len(features) != model.n_features_in_:
        raise HTTPException(
            status_code=422,
            detail=f"Expected {model.n_features_in_} features, got {len(features)}",
        )


def _to_feature_frame(batch: list[list[float]]) -> pd.DataFrame:
    """Build a DataFrame with the column names the model was fitted on."""
    return pd.DataFrame(batch, columns=model.feature_names_in_)


@app.get("/")
def home():
    return {"message": "Fraud Detection Intelligence Platform API Running"}


@app.get("/health")
def health():
    try:
        with engine.connect():
            pass
    except Exception:
        raise HTTPException(status_code=503, detail="Database unreachable")
    return {"status": "ok", "database": "connected"}


@app.post("/register")
def register(user: RegisterRequest):
    hashed_password = hash_password(user.password)
    stmt = insert(users_table).values(username=user.username, password=hashed_password)
    try:
        with engine.connect() as conn:
            conn.execute(stmt)
            conn.commit()
    except IntegrityError:
        raise HTTPException(status_code=400, detail="Username already taken")
    return {"message": "User registered successfully"}


@app.post("/login")
def login(user: LoginRequest):
    with engine.connect() as conn:
        row = conn.execute(
            select(users_table).where(users_table.c.username == user.username)
        ).fetchone()

    if row is None or not verify_password(user.password, row.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = create_access_token({"sub": user.username})
    return {"access_token": token, "token_type": "bearer"}


@app.post("/predict")
def predict(transaction: Transaction, authorization: str | None = Header(default=None)):
    username = _authorized_username(authorization)
    _require_valid_feature_count(transaction.features)

    feature_frame = _to_feature_frame([transaction.features])
    prediction = int(model.predict(feature_frame)[0])
    fraud_probability = float(model.predict_proba(feature_frame)[0][1])

    stmt = insert(predictions_table).values(
        prediction=prediction,
        fraud_probability=fraud_probability,
        username=username,
    )
    with engine.connect() as conn:
        conn.execute(stmt)
        conn.commit()

    # Probabilities are stored and returned as 0..1 fractions.
    return {
        "prediction": prediction,
        "fraud_probability": round(fraud_probability, 4),
    }


@app.post("/predict-batch")
def predict_batch(data: BatchTransactions, authorization: str | None = Header(default=None)):
    _authorized_username(authorization)

    if not data.transactions:
        raise HTTPException(status_code=422, detail="No transactions provided")

    for transaction in data.transactions:
        _require_valid_feature_count(transaction)

    feature_frame = _to_feature_frame(data.transactions)
    predictions = model.predict(feature_frame)
    fraud_probabilities = model.predict_proba(feature_frame)[:, 1]

    return {
        "predictions": predictions.tolist(),
        "fraud_probabilities": [round(p, 4) for p in fraud_probabilities.tolist()],
    }


@app.get("/predictions")
def get_predictions(authorization: str | None = Header(default=None)):
    username = _authorized_username(authorization)

    with engine.connect() as conn:
        result = conn.execute(
            select(predictions_table).where(predictions_table.c.username == username)
        )
        rows = [dict(row._mapping) for row in result]

    return rows
