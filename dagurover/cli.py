"""``flask`` CLI commands."""

import time

import click
from flask import Flask, current_app

from dagurover.drivetrain import Command
from dagurover.extensions import db
from dagurover.gps import GpsTracker
from dagurover.models import Role, User

DEMO_USERS = (
    ("admin", "admin@example.com", Role.ADMIN, "admin123"),
    ("user", "user@example.com", Role.USER, "user1234"),
)


def register_commands(app: Flask) -> None:
    @app.cli.command("init-db")
    @click.option("--drop", is_flag=True, help="Drop existing tables first.")
    @click.option("--demo", is_flag=True, help="Create the demo admin and user accounts.")
    def init_db(drop: bool, demo: bool) -> None:
        """Create the database tables."""
        if drop:
            db.drop_all()
        db.create_all()
        if demo:
            for username, email, role, password in DEMO_USERS:
                if User.by_username(username) is None:
                    user = User(username=username, email=email, role=role, enabled=True)
                    user.set_password(password)
                    db.session.add(user)
            db.session.commit()
        click.echo("Database initialised.")

    @app.cli.command("create-admin")
    @click.argument("username")
    @click.argument("email")
    @click.password_option()
    def create_admin(username: str, email: str, password: str) -> None:
        """Create an administrator account."""
        user = User(username=username, email=email.lower(), role=Role.ADMIN, enabled=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Administrator {username} created.")

    @app.cli.command("motors-test")
    @click.option("--power", default=30, show_default=True, help="Duty cycle in percent.")
    @click.option("--duration", default=2.0, show_default=True, help="Seconds per movement.")
    def motors_test(power: int, duration: float) -> None:
        """Run every movement in turn to check the motor wiring."""
        drivetrain = current_app.extensions["drivetrain"]
        drivetrain.set_power(power)
        try:
            for command in Command:
                if command is Command.STOP:
                    continue
                click.echo(f"{command.value} at {power}%")
                drivetrain.execute(command)
                time.sleep(duration)
                drivetrain.execute(Command.STOP)
                time.sleep(0.5)
        finally:
            drivetrain.stop()
        click.echo("Done.")

    @app.cli.command("gps-monitor")
    @click.option("--count", default=0, help="Stop after this many fixes (0 = run forever).")
    def gps_monitor(count: int) -> None:
        """Print the fixes received from the GPS module."""
        read_line = current_app.extensions["gps_line_reader"]
        tracker = GpsTracker(read_line)
        received = 0
        while count == 0 or received < count:
            fix = tracker.process(read_line() or "")
            if fix is None:
                continue
            received += 1
            click.echo(
                f"{fix.timestamp} lat={fix.latitude:.6f} lon={fix.longitude:.6f} "
                f"alt={fix.altitude} sats={fix.satellites} quality={fix.quality}"
            )
