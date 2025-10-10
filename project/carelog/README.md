# CareLog Project – Semester 2 2025

This repository contains the CareLog coursework project for FIT1056 (Semester 2, 2025). The application is split into a FastAPI backend and a Streamlit frontend. This README explains how to set up a local development environment and run both services.

Link to repo: https://github.com/7hrn1/FIT1056-Sem2-2025/tree/project

---

## 1. Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| Python | 3.13.x | The repo ships with a virtual environment tracked under `project/carelog/venv`. You can recreate it if needed. |
| pip | bundled with Python | Used to install dependencies. |
| Node/npm | _Not required_ | Streamlit is pure Python. |

If you prefer to start from a clean environment, delete the existing `project/carelog/venv` folder first.

---

## 2. Project structure

```
project/carelog/
├── backend/         # FastAPI application
├── frontend/        # Streamlit dashboard
├── requirements.txt # Pinned Python dependencies
└── venv/            # Virtual environment (optional to keep)
```

---

## 3. Installing dependencies

From the `project/carelog` directory:

```bash
# (optional) recreate a fresh virtual environment
python3 -m venv venv
source venv/bin/activate

# install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

The requirements file pins all backend and frontend dependencies, including FastAPI, SQLModel, Passlib, Uvicorn, Streamlit, and data tooling.

---

## 4. Running the backend (FastAPI)

From `project/carelog` with the virtual environment activated:

```bash
uvicorn backend.main:app --reload --port 8000
```

Key endpoints:

- `POST /auth/login` – issue JWT tokens
- `POST /patients` – create a patient (admin only)
- `POST /observations` – record clinical observations
- `GET /docs` – interactive Swagger UI

The backend seeds a default admin user on startup:

- Username: `admin`
- Password: `Admin123`

---

## 5. Running the frontend (Streamlit)

In another terminal (keep the backend running), activate the same virtual environment and launch Streamlit:

```bash
cd project/carelog
source venv/bin/activate
streamlit run frontend/streamlit_app.py
```

The dashboard connects to the FastAPI server at `http://localhost:8000`. Log in with the seeded admin credentials above to explore the admin panel.

---

## 6. Troubleshooting

- **"Address already in use" when starting Uvicorn**: another instance may already be listening on port 8000. Stop it (Ctrl+C) or change the port, e.g. `--port 8001`.
- **`password cannot be longer than 72 bytes`**: the backend caps passwords at 72 characters when hashing and verifying. If you see this error, ensure both hashing and verification use the provided helper functions.
- **Missing dependencies**: run `pip install -r requirements.txt` inside the activated virtual environment.

---

## 7. Development tips

- Use VS Code’s Python extension; the workspace settings point to `project/carelog/venv/bin/python`.
- Format code with `black` or `ruff` (add to requirements if desired).
- Consider adding `.env` support or configuration modules for production secrets.

---

## 8. License

This repository is part of FIT1056 coursework. Use is limited to educational purposes unless otherwise noted.
