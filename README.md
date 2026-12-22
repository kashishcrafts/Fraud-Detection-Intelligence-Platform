# Fraud Detection Intelligence Platform

Live demo (Streamlit Community Cloud, standalone model demo): `https://<your-app>.streamlit.app` — replace with the deployed URL. Run `demo.py` for the no-backend model demo; `app.py` is the full platform UI that requires the FastAPI backend.

A fraud detection demo built around a Random Forest classifier. Users create an account, log in, upload a CSV of transactions, and get a fraud probability for each row. Every prediction is saved to PostgreSQL, so you can review history later.

## Why these tools

I built with tools I already know and that stay out of the way.

FastAPI gives a typed REST API with free OpenAPI docs at `/docs`. Streamlit turns a Python script into a dashboard without a frontend build step. PostgreSQL keeps predictions in a real database instead of memory. Docker Compose runs the database, API, and dashboard together with one command.

The model is a Random Forest trained on the Kaggle Credit Card Fraud Detection dataset. That dataset has 28 anonymized features plus Time and Amount, so the model reads 30 numbers per transaction. I picked Random Forest because it handled the imbalanced data well and its feature importances help explain decisions later.

## What the app does

- Sign up, log in, log out. Passwords are hashed, and sessions use JWT tokens that expire after 60 minutes.
- Upload a transaction CSV and score the whole file in one request.
- See fraud counts, percentages, and charts on the dashboard.
- If your CSV includes the true Class column, the app also draws a confusion matrix and an ROC curve.
- Review every prediction you have made on the Prediction History page.
- See totals and the fraud/genuine split on the Admin Dashboard.

## Project layout

```text
Fraud-Detection-Intelligence-Platform/
├── backend/
│   ├── main.py            FastAPI app: routes, validation, model calls
│   └── auth.py            password hashing and JWT helpers
├── database/
│   └── db.py              SQLAlchemy engine
├── models/
│   └── random_forest.pkl  trained classifier
├── notebooks/
│   └── fraud_eda.py       training script that produced the model
├── screenshots/
├── architecture/
│   └── architecture-diagram.md
├── app.py                 Streamlit dashboard
├── predict.py             quick model smoke test
├── requirements.txt
├── Dockerfile
├── Dockerfile.streamlit
└── docker-compose.yml
```

See [architecture/architecture-diagram.md](architecture/architecture-diagram.md) for a diagram of how the pieces talk to each other.

## Run locally

Prerequisites: Python 3.10 or newer and a running Docker Desktop.

1. Start only PostgreSQL:

   ```bash
   docker compose up -d postgres
   ```

2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate      # Windows
   source .venv/bin/activate    # macOS/Linux
   pip install -r requirements.txt
   ```

3. Start the API:

   ```bash
   uvicorn backend.main:app --reload
   ```

   Docs live at http://localhost:8000/docs.

4. In another terminal, start the dashboard:

   ```bash
   streamlit run app.py
   ```

   Open http://localhost:8501.

The API reads `DATABASE_URL`. When it is missing, the app falls back to the same defaults as the compose file: `postgresql+psycopg2://fraud:fraud@localhost:5432/fraud_detection`. Override it in a `.env` file if your setup differs. See `.env.example` for the shape.

## Run everything with Docker

```bash
docker compose up --build
```

Services:

- Dashboard: http://localhost:8501
- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432

`docker_running.png` shows the containers running, `swagger_api.png` shows the generated API docs, and the dashboard screenshots show the main pages.

## Screenshots

![Prediction dashboard](screenshots/dashboard1.png)

![Admin dashboard](screenshots/dashboard2.png)

![Running containers](screenshots/docker_running.png)

![Swagger API docs](screenshots/swagger_api.png)

## API endpoints

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | / | no | service banner |
| GET | /health | no | liveness and database check |
| POST | /register | no | create an account |
| POST | /login | no | get a bearer token |
| POST | /predict | Bearer | score one transaction |
| POST | /predict-batch | Bearer | score many transactions |
| GET | /predictions | Bearer | prediction history for the user |

Protected endpoints expect an Authorization header with the signed-in token. A batch call takes a JSON body like `{"transactions": [[...], [...]]}`.

## Notes and known limitations

- The accuracy numbers shown in the sidebar come from the training run. The dataset is heavily imbalanced: almost all rows are genuine, so raw accuracy is misleadingly high. Watch precision and recall instead.
- The model file is committed so the project runs out of the box, but it is static. Retraining steps live in `notebooks/fraud_eda.py` and expect `data/raw/creditcard.csv`, which is not in the repo.
- The default `SECRET_KEY` is a development value. Set your own environment variable before exposing the API anywhere public.
- Tokens expire after 60 minutes, and there is no refresh flow yet.
- This is a learning project, not production banking software. Do not point it at real customer data without serious hardening.

## What I would do next

- Retrain with time-aware cross-validation and report class-weighted metrics.
- Explain individual predictions with feature importances and SHAP values.
- Add tests for the API and the dashboard logic.
- Deploy behind TLS and manage secrets through the hosting platform.

## Author

Kashish Kalim Shaikh

Computer Engineering student working on AI/ML, data engineering, and cybersecurity.
