from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length

MODE_CHOICES = [
    ("ALL", "All Operation Modes"),
    ("Active", "Active"),
    ("Idle", "Idle"),
    ("Maintenance", "Maintenance"),
    ("Fault", "Fault"),
]

METRIC_CHOICES = [
    ("ALL", "All 6 Core Process Metrics"),
    ("Temperature_C", "Temperature_C"),
    ("Vibration_mm_s", "Vibration_mm_s"),
    ("Pressure_bar", "Pressure_bar"),
    ("Energy_Consumption_kWh", "Energy_Consumption_kWh"),
    ("Machine_Speed_RPM", "Machine_Speed_RPM"),
    ("Throughput_units_hr", "Throughput_units_hr"),
]


class RegisterForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[DataRequired(), Length(min=3, max=80)],
    )
    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=6, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")


class LoginForm(FlaskForm):
    username = StringField(
        "Username or Email",
        validators=[DataRequired(), Length(min=3, max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired()],
    )
    submit = SubmitField("Sign In")


class AnalyticsFilterForm(FlaskForm):
    operation_mode = SelectField(
        "Operation Mode",
        choices=MODE_CHOICES,
        default="ALL",
    )
    metric = SelectField(
        "Process Metric",
        choices=METRIC_CHOICES,
        default="ALL",
    )
    submit = SubmitField("Apply Filter")