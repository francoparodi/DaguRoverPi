"""Application configuration, overridable through environment variables."""

import os
import secrets

from dagurover.drivetrain import MotorPins


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
    # Relative SQLite paths are resolved against the instance folder.
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///dagurover.db")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # BCM pins of the motor controller (see docs/img/connection_schema.svg).
    MOTOR_PINS = MotorPins()

    # Serial port of the GPS module; "simulate" generates fake positions.
    GPS_PORT = os.environ.get("GPS_PORT", "/dev/serial0")
    GPS_BAUDRATE = 9600

    # Background services; disabled by the tests, which drive them directly.
    BACKGROUND_SERVICES = True


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    GPS_PORT = "simulate"
    BACKGROUND_SERVICES = False
