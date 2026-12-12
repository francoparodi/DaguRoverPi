"""Authentication routes."""

from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from dagurover.forms import ConfirmForm, LoginForm
from dagurover.models import User

bp = Blueprint("auth", __name__)


def _safe_next_url() -> str:
    """Return the ``next`` URL only if it is a local path, to avoid open redirects."""
    target = request.args.get("next", "")
    parts = urlsplit(target)
    if target.startswith("/") and not target.startswith("//") and not parts.netloc:
        return target
    return url_for("cockpit.index")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("cockpit.index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.by_username(form.username.data)
        # Same message for unknown user and wrong password: do not reveal which usernames exist.
        if user is None or not user.check_password(form.password.data):
            flash("Invalid username or password.", "danger")
        elif not login_user(user, remember=form.remember_me.data):
            flash("This account is disabled.", "danger")
        else:
            return redirect(_safe_next_url())

    return render_template("auth/login.html", form=form)


@bp.post("/logout")
@login_required
def logout():
    # POST only: a GET logout could be triggered by any third-party page.
    if ConfirmForm().validate_on_submit():
        logout_user()
    return redirect(url_for("auth.login"))
