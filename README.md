# IND-04: Process Outlier Detection in Smart Manufacturing Telemetry

- **Course:** Computer Programming 1 (ECE / TUP Manila)
- **Topic ID:** `IND-04` (Pillar 5: Industrial Process and Waste — Process Outlier Detection)
- **Student:** John Lorenz Samulde (`TUPM-26-1175`)
- **Unique Filter:** `Machine_ID == "MCH_37"`

## Overview
This Flask web application extends the Laboratory Activity 10 authentication foundation into a modular engineering analytics workspace for `IND-04`. It includes animated Sign Up, Sign In, and Sign Out views, Flask-WTF CSRF protection, SQLite user persistence (`Flask-SQLAlchemy`), session protection (`Flask-Login`), a `1.5 × IQR` outlier and statistical pipeline (`NumPy` + `Pandas`), three static visualizations, and two interactive data animations.

## Project Structure
- `app.py` — Flask app setup, authentication routes, protected dashboard/analytics/methodology views, pipeline refresh endpoint, and protected output serving.
- `models.py` — `User` (password hashing via Werkzeug) and `TelemetryAuditLog` models.
- `forms.py` — `RegisterForm`, `LoginForm`, and `AnalyticsFilterForm`.
- `analysis/pipeline.py` — Loading, column validation, standardization, `Machine_ID == "MCH_37"` filtering, cleaning, sample statistics (`ddof=1`), `1.5 × IQR` outlier detection, group comparisons, and CSV exports.
- `analysis/visuals.py` — Generates three static dark-mode plots and two interactive HTML animations (plus a GIF preview).
- `templates/` & `static/` — Jinja2 templates, dark industrial stylesheet (`style.css`), and UI animations (`animations.js`).
- `data/` & `outputs/` — Source dataset, cleaned subset CSV, static graphs, playable animations, and summary tables.

## Setup & Run Instructions (Windows PowerShell)

1. **Activate the virtual environment and install dependencies:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt