"""WTForms definitions. Every form carries a CSRF token through Flask-WTF."""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    EmailField,
    IntegerField,
    PasswordField,
    SelectChoice,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import URL, DataRequired, Email, Length, NumberRange, Optional

from dagurover.models import Role

ROLE_CHOICES = [SelectChoice(role.value, role.value.title()) for role in Role]


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Remember me")
    submit = SubmitField("Log in")


class UserForm(FlaskForm):
    """Create or edit a user.

    The password is required when creating a user; when editing, leaving it
    blank keeps the current one. The existing hash is never sent to the page.
    """

    username = StringField("Username", validators=[DataRequired(), Length(max=50)])
    email = EmailField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[Optional(), Length(min=8, max=128)])
    role = SelectField("Role", choices=ROLE_CHOICES, default=Role.USER.value)
    enabled = BooleanField("Enabled", default=True)
    submit = SubmitField("Save")


class ConfirmForm(FlaskForm):
    """Empty form used for confirmations: it only carries the CSRF token."""

    submit = SubmitField("Confirm")


class SettingsForm(FlaskForm):
    camera_url = StringField(
        "Camera stream URL",
        filters=[lambda value: value.strip() if value else ""],
        validators=[Optional(), URL(require_tld=False), Length(max=255)],
        description="MJPEG stream served by motion, e.g. http://rover.local:8081",
    )
    heartbeat_interval = IntegerField(
        "Cockpit heartbeat interval (seconds)", validators=[DataRequired(), NumberRange(1, 60)]
    )
    connection_timeout = IntegerField(
        "Stop the rover after a connection loss of (seconds, 0 = never)",
        validators=[Optional(), NumberRange(0, 300)],
        default=0,
    )
    gps_record_interval = IntegerField(
        "Record a GPS position every (seconds, 0 = never)",
        validators=[Optional(), NumberRange(0, 3600)],
        default=0,
    )
    gps_history_limit = IntegerField(
        "GPS positions kept", validators=[Optional(), NumberRange(0, 100_000)], default=0
    )
    map_url_template = StringField(
        "Map URL template",
        validators=[DataRequired(), Length(max=255)],
        description="{lat} and {lon} are replaced with the coordinates.",
    )
    submit = SubmitField("Save")
