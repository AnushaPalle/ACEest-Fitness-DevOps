# ACEest Fitness – Flask migration (application version 3.2.4)

This repository begins the migration of the supplied ACEest Fitness 3.2.4 Tkinter desktop program into a Flask web application for the DevOps CI/CD assignment. The original Python versions are retained unchanged under `historical-versions/`.

## Migrated functionality

- Staff login with hashed password storage (local starter account: `admin` / `admin123`).
- Client registration and listing.
- Random fitness-program generation using the original Fat Loss, Muscle Gain and Beginner templates.
- Membership status updates (Active, Paused, Expired).
- Workout recording and workout history.
- SQLite persistence and a health-check endpoint (`/health`).

The source 3.2.4 application also defines database tables for progress, exercises and body metrics, but its visible UI does not implement complete workflows for those tables. Those features are not represented as finished web features in this first migration increment.

## Run locally

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python ACEest_Fitness.py
```

Open http://127.0.0.1:5000 and sign in with `admin` / `admin123`. Set `ACEEST_ADMIN_PASSWORD` and `SECRET_KEY` environment variables before using this outside a local assignment environment. The initial admin account is created only when the database is first initialized; changing the environment variable later does not reset an existing password.

## Run tests

```bash
pytest
```

## Run in Docker

```bash
docker build -t aceest-fitness:3.2.4-web .
docker run --rm -p 5000:5000 \
  -e SECRET_KEY='replace-with-a-long-random-value' \
  -e ACEEST_ADMIN_PASSWORD='replace-this-password' \
  aceest-fitness:3.2.4-web
```

For persistent local container data, mount a volume at `/app/instance`.

## Migration notes

The original Tkinter GUI has been replaced with Flask routes and HTML templates. Matplotlib chart rendering and PDF report generation from the desktop version are not yet migrated. Database schema fields are retained where practical. The legacy source files are archived for traceability; they are not imported or executed by the Flask app.
