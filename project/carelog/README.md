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
├── tests/           # Pytest-based unit, integration and functional suites
├── requirements.txt # Pinned Python dependencies
└── venv/            # Virtual environment (optional to keep)
```

---
## 3. Main features

- **Authentication & RBAC**: JWT-based login with password policy enforcement, automatic account lockout on repeated failures, and role-aware access checks for admin/doctor/nurse actions.
- **Patient management**: Admins can create, list, update and deactivate patients, while assignments link caregivers to their patients.
- **Clinical observations**: Doctors and assigned nurses record structured observations with validated pain scales, required vitals, and duplicate detection.
- **Insight logging**: Unstructured notes support tag metadata, preventing exact duplicates while allowing the same note with different tag sets.
- **Audit trail**: Key admin activities and record changes are persisted to the audit log for traceability.
- **Streamlit dashboard**: A lightweight UI that speaks to the FastAPI backend for daily workflows.

---

## 4. Installing dependencies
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

## 5. Running the backend (FastAPI)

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

## 6. Running the frontend (Streamlit)

In another terminal (keep the backend running), activate the same virtual environment and launch Streamlit:

```bash
cd project/carelog
source venv/bin/activate
streamlit run frontend/streamlit_app.py
```

The dashboard connects to the FastAPI server at `http://localhost:8000`. Log in with the seeded admin credentials above to explore the admin panel.

---

## 7. Running the automated tests

From `project/carelog` with the virtual environment activated:

```bash
pytest tests
```

The suite covers FastAPI units, integration points, and end-to-end scenarios, mirroring the functionality described above. A clean database is created automatically if `backend/carelog.db` is missing.

---

## 8. Resetting the local SQLite database

The backend seeds starter data on launch. If you need to wipe the state during local development:

```bash
rm backend/carelog.db
```

Restarting the FastAPI server will recreate the schema, reseed the default admin user, and run lightweight migrations.

---

## 9. Troubleshooting

- **"Address already in use" when starting Uvicorn**: another instance may already be listening on port 8000. Stop it (Ctrl+C) or change the port, e.g. `--port 8001`.
- **`password cannot be longer than 72 bytes`**: the backend caps passwords at 72 characters when hashing and verifying. If you see this error, ensure both hashing and verification use the provided helper functions.
- **Missing dependencies**: run `pip install -r requirements.txt` inside the activated virtual environment.

---

## 10. License

This repository is part of FIT1056 coursework. Use is limited to educational purposes unless otherwise noted.
