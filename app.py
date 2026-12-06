import os
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import IntegrityError

from analysis.pipeline import (
    CORE_METRICS,
    TARGET_MACHINE_ID,
    UNIQUE_FILTER_EXPR,
    run_outlier_pipeline,
)
from analysis.visuals import generate_visuals
from forms import AnalyticsFilterForm, LoginForm, RegisterForm
from models import TelemetryAuditLog, User, db

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUTS_DIR = BASE_DIR / "outputs"
OUTPUTS_STATIC_DIR = OUTPUTS_DIR / "static"
OUTPUTS_ANIM_DIR = OUTPUTS_DIR / "animations"
OUTPUTS_TABLES_DIR = OUTPUTS_DIR / "tables"
PUBLIC_STATIC_DIR = BASE_DIR / "static"
PUBLIC_PLOTS_DIR = PUBLIC_STATIC_DIR / "plots"
PUBLIC_ANIM_DIR = PUBLIC_STATIC_DIR / "animations"
DATASET_PATH = DATA_DIR / "smart_manufacturing_dataset.csv"

app = Flask(__name__, instance_relative_config=True)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-env")

os.makedirs(app.instance_path, exist_ok=True)
db_path = Path(app.instance_path) / "ind04_accounts.db"
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", f"sqlite:///{db_path.as_posix()}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
csrf = CSRFProtect(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access the IND-04 research workspace."
login_manager.login_message_category = "warning"

_PIPELINE_CACHE: dict | None = None


@login_manager.user_loader
def load_user(user_id: str):
    if not user_id or not user_id.isdigit():
        return None
    return db.session.get(User, int(user_id))


def _is_safe_next_url(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/")


def execute_ind04_pipeline(force_refresh: bool = False) -> dict:
    global _PIPELINE_CACHE
    if _PIPELINE_CACHE is not None and not force_refresh:
        return _PIPELINE_CACHE

    result = run_outlier_pipeline(
        csv_path=DATASET_PATH,
        tables_dir=OUTPUTS_TABLES_DIR,
        data_dir=DATA_DIR,
        machine_id=TARGET_MACHINE_ID,
    )
    visuals = generate_visuals(
        df_clean=result["df_clean"],
        summary_rows=result["summary_rows"],
        outputs_static_dir=OUTPUTS_STATIC_DIR,
        outputs_anim_dir=OUTPUTS_ANIM_DIR,
        public_plots_dir=PUBLIC_PLOTS_DIR,
        public_anim_dir=PUBLIC_ANIM_DIR,
    )
    result["visuals"] = visuals
    _PIPELINE_CACHE = result
    return result


def get_pipeline_state(force_refresh: bool = False) -> tuple[dict | None, str | None]:
    try:
        data = execute_ind04_pipeline(force_refresh=force_refresh)
        return data, None
    except (FileNotFoundError, ValueError, KeyError, pd_err := Exception) as exc:
        return None, str(exc)


@app.route("/")
def home():
    pipeline_data, pipeline_error = get_pipeline_state(force_refresh=False)
    return render_template(
        "home.html",
        topic_id="IND-04",
        project_title="Process Outlier Detection in Smart Manufacturing Telemetry",
        student_name="John Lorenz Samulde",
        student_id="TUPM-26-1175",
        filter_expr=UNIQUE_FILTER_EXPR,
        pipeline_data=pipeline_data,
        pipeline_error=pipeline_error,
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        clean_username = form.username.data.strip()
        clean_email = form.email.data.strip().lower()

        existing = User.query.filter(
            (User.username.ilike(clean_username)) | (User.email.ilike(clean_email))
        ).first()
        if existing:
            flash("An account with that username or email already exists.", "danger")
            return render_template("register.html", form=form)

        user = User(username=clean_username, email=clean_email)
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Unable to register account due to a duplicate record.", "danger")
            return render_template("register.html", form=form)

        flash("Account created successfully! Please sign in to continue.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.username.data.strip()
        user = User.query.filter(
            (User.username.ilike(identifier)) | (User.email.ilike(identifier.lower()))
        ).first()

        if user is None or not user.check_password(form.password.data):
            flash("Invalid credentials. Please check your username/email and password.", "danger")
            return render_template("login.html", form=form)

        login_user(user)
        flash(f"Welcome back, {user.username}. Authenticated for IND-04.", "success")
        next_url = request.args.get("next")
        if _is_safe_next_url(next_url):
            return redirect(next_url)
        return redirect(url_for("dashboard"))

    return render_template("login.html", form=form)


@app.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    if request.method == "POST":
        username = current_user.username
        logout_user()
        flash(f"Signed out of session ({username}).", "info")
        return render_template("logout.html", username=username)

    # Allow GET /logout to sign out cleanly and render confirmation or redirect
    username = current_user.username
    logout_user()
    return render_template("logout.html", username=username)


@app.route("/dashboard")
@login_required
def dashboard():
    pipeline_data, pipeline_error = get_pipeline_state(force_refresh=False)
    return render_template(
        "dashboard.html",
        topic_id="IND-04",
        filter_expr=UNIQUE_FILTER_EXPR,
        pipeline_data=pipeline_data,
        pipeline_error=pipeline_error,
    )


@app.route("/run-analysis", methods=["POST"])
@login_required
def run_analysis():
    pipeline_data, pipeline_error = get_pipeline_state(force_refresh=True)
    if pipeline_error:
        flash(f"Pipeline error: {pipeline_error}", "danger")
    else:
        flash(
            f"Refreshed IND-04 pipeline for {UNIQUE_FILTER_EXPR} "
            f"({pipeline_data['clean_rows']} cleaned rows, {pipeline_data['total_outliers']} flagged IQR outliers).",
            "success",
        )
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/analytics", methods=["GET", "POST"])
@login_required
def analytics():
    pipeline_data, pipeline_error = get_pipeline_state(force_refresh=False)
    form = AnalyticsFilterForm()

    selected_mode = "ALL"
    selected_metric = "ALL"
    filtered_rows = []
    preview_records = []

    if pipeline_data is not None:
        if form.validate_on_submit():
            selected_mode = form.operation_mode.data
            selected_metric = form.metric.data

            flagged_count = sum(
                row["outliers"]
                for row in pipeline_data["summary_rows"]
                if (selected_mode == "ALL" or row["operation_mode"] == selected_mode)
                and (selected_metric == "ALL" or row["metric"] == selected_metric)
            )
            audit = TelemetryAuditLog(
                user_id=current_user.id,
                filter_expr=UNIQUE_FILTER_EXPR,
                operation_mode=selected_mode,
                metric=selected_metric,
                flagged_outliers=flagged_count,
            )
            db.session.add(audit)
            db.session.commit()
            flash("Filter applied and logged to your telemetry audit history.", "info")

        filtered_rows = [
            row
            for row in pipeline_data["summary_rows"]
            if (selected_mode == "ALL" or row["operation_mode"] == selected_mode)
            and (selected_metric == "ALL" or row["metric"] == selected_metric)
        ]

        df_view = pipeline_data["df_clean"]
        if selected_mode != "ALL":
            df_view = df_view[df_view["Operation_Mode"] == selected_mode]

        preview_cols = [
            "Machine_ID",
            "Operation_Mode",
            "Fault_Type",
            "Temperature_C",
            "Vibration_mm_s",
            "Energy_Consumption_kWh",
            "Throughput_units_hr",
            "Target_Class",
        ]
        preview_records = df_view[preview_cols].head(15).to_dict(orient="records")

    recent_logs = (
        TelemetryAuditLog.query.filter_by(user_id=current_user.id)
        .order_by(TelemetryAuditLog.created_at.desc())
        .limit(8)
        .all()
    )

    return render_template(
        "analytics.html",
        topic_id="IND-04",
        filter_expr=UNIQUE_FILTER_EXPR,
        form=form,
        selected_mode=selected_mode,
        selected_metric=selected_metric,
        pipeline_data=pipeline_data,
        pipeline_error=pipeline_error,
        filtered_rows=filtered_rows,
        preview_records=preview_records,
        recent_logs=recent_logs,
        core_metrics=CORE_METRICS,
    )


@app.route("/about")
def about():
    return render_template(
        "about.html",
        topic_id="IND-04",
        student_name="John Lorenz Samulde",
        student_id="TUPM-26-1175",
        filter_expr=UNIQUE_FILTER_EXPR,
    )


@app.route("/outputs/<folder>/<path:filename>")
@login_required
def serve_protected_output(folder: str, filename: str):
    allowed_folders = {
        "static": OUTPUTS_STATIC_DIR,
        "animations": OUTPUTS_ANIM_DIR,
        "tables": OUTPUTS_TABLES_DIR,
    }
    target_dir = allowed_folders.get(folder)
    if target_dir is None:
        abort(404)
    return send_from_directory(target_dir, filename)


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)