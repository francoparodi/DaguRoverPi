"""DaguRoverPi: drive a Raspberry Pi rover from the browser, with camera and GPS."""

from __future__ import annotations

import atexit
import logging
import os
import time

from flask import Flask, render_template
from flask_login import user_logged_out

from dagurover import admin, auth, cockpit, users
from dagurover.cli import register_commands
from dagurover.config import Config
from dagurover.drivetrain import Drivetrain
from dagurover.extensions import csrf, db, login_manager
from dagurover.gps import GpsTracker, serial_line_reader, simulated_line_reader
from dagurover.models import Settings, record_fix
from dagurover.watchdog import ConnectionWatchdog

__version__ = "1.0.0"

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
logger = logging.getLogger(__name__)


def _gps_line_reader(app: Flask):
    port = app.config["GPS_PORT"]
    if port != "simulate":
        try:
            return serial_line_reader(port, app.config["GPS_BAUDRATE"]), False
        except (ImportError, OSError) as error:
            logger.warning("GPS not available on %s (%s): simulating positions", port, error)
    return simulated_line_reader(), True


def _make_fix_recorder(app: Flask, clock=time.monotonic):
    """Return a callback storing at most one fix every `gps_record_interval` seconds."""
    last_recorded: list[float] = []

    def on_fix(fix) -> None:
        with app.app_context():
            settings = Settings.get()
            interval = settings.gps_record_interval
            now = clock()
            if interval <= 0 or (last_recorded and now - last_recorded[0] < interval):
                return
            last_recorded[:] = [now]
            record_fix(fix, settings.gps_history_limit)

    return on_fix


def create_app(config: type[Config] = Config) -> Flask:
    """Application factory."""
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    app.register_blueprint(auth.bp)
    app.register_blueprint(cockpit.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(admin.bp)
    register_commands(app)

    with app.app_context():
        db.create_all()
        timeout = Settings.get().connection_timeout

    drivetrain = Drivetrain(app.config["MOTOR_PINS"])
    drivetrain.setup()
    watchdog = ConnectionWatchdog(drivetrain.stop, timeout)
    read_line, simulated = _gps_line_reader(app)
    tracker = GpsTracker(read_line, _make_fix_recorder(app), simulated=simulated)

    app.extensions.update(
        drivetrain=drivetrain, watchdog=watchdog, gps=tracker, gps_line_reader=read_line
    )

    # Leaving the cockpit must never leave the rover running.
    @user_logged_out.connect_via(app)
    def stop_on_logout(_sender, **_extra):
        drivetrain.stop()

    if app.config["BACKGROUND_SERVICES"]:
        watchdog.start()
        tracker.start()
        atexit.register(tracker.stop)
        atexit.register(watchdog.stop)
    atexit.register(drivetrain.cleanup)

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    return app
