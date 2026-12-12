"""Cockpit page and the JSON API it uses to drive the rover."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from dagurover.drivetrain import Command
from dagurover.models import Settings

bp = Blueprint("cockpit", __name__)


def _status() -> dict:
    drivetrain = current_app.extensions["drivetrain"]
    tracker = current_app.extensions["gps"]
    state = drivetrain.state
    fix = tracker.latest
    gps = None
    if fix is not None:
        gps = fix.to_dict()
        if fix.has_position:
            gps["mapUrl"] = Settings.get().map_url(fix.latitude, fix.longitude)
    return {"command": state.command.value, "power": state.power, "gps": gps}


def _bad_request(message: str):
    return jsonify(error=message), 400


def api_login_required(view: Callable) -> Callable:
    """Like ``login_required``, but answers 401 instead of redirecting to the login page."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify(error="authentication required"), 401
        return view(*args, **kwargs)

    return wrapper


@bp.get("/")
@login_required
def index():
    return render_template("cockpit.html", settings=Settings.get(), commands=list(Command))


@bp.post("/api/drive")
@api_login_required
def drive():
    payload = request.get_json(silent=True) or {}
    try:
        command = Command(payload.get("command"))
    except ValueError:
        return _bad_request("unknown command")
    current_app.extensions["watchdog"].heartbeat()
    current_app.extensions["drivetrain"].execute(command)
    return jsonify(_status())


@bp.post("/api/power")
@api_login_required
def power():
    payload = request.get_json(silent=True) or {}
    value = payload.get("power")
    if not isinstance(value, int) or isinstance(value, bool):
        return _bad_request("power must be an integer")
    try:
        current_app.extensions["drivetrain"].set_power(value)
    except ValueError as error:
        return _bad_request(str(error))
    return jsonify(_status())


@bp.post("/api/heartbeat")
@api_login_required
def heartbeat():
    current_app.extensions["watchdog"].heartbeat()
    return jsonify(_status())
