"""Database models: users, rover settings and recorded GPS positions."""

from __future__ import annotations

import enum
from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import Enum, String, delete, func, select
from sqlalchemy.orm import Mapped, mapped_column
from werkzeug.security import check_password_hash, generate_password_hash

from dagurover.extensions import db, login_manager


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    USER = "USER"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str] = mapped_column(String(120), unique=True)
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False), default=Role.USER)
    enabled: Mapped[bool] = mapped_column(default=False)
    password_hash: Mapped[str] = mapped_column(String(255))

    def __repr__(self) -> str:
        # Never include the password hash in logs or tracebacks.
        return f"<User id={self.id} username={self.username!r} role={self.role.value}>"

    @property
    def is_admin(self) -> bool:
        return self.role is Role.ADMIN

    @property
    def is_active(self) -> bool:
        # Flask-Login refuses to log in users that are not active.
        return self.enabled

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @classmethod
    def by_username(cls, username: str) -> User | None:
        return db.session.scalar(select(cls).where(cls.username == username))

    @classmethod
    def admin_count(cls) -> int:
        return db.session.scalar(select(func.count()).where(cls.role == Role.ADMIN)) or 0


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    return db.session.get(User, int(user_id))


DEFAULT_MAP_URL = "https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}"


class Settings(db.Model):
    """Single-row table with the rover settings, edited by administrators."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    # URL of the MJPEG stream served by `motion`, e.g. http://rover.local:8081
    camera_url: Mapped[str] = mapped_column(String(255), default="")
    # The cockpit sends a heartbeat every `heartbeat_interval` seconds; the
    # rover stops if none arrives for `connection_timeout` seconds (0 = never).
    heartbeat_interval: Mapped[int] = mapped_column(default=2)
    connection_timeout: Mapped[int] = mapped_column(default=6)
    # Record a GPS position every `gps_record_interval` seconds (0 = never),
    # keeping at most `gps_history_limit` positions.
    gps_record_interval: Mapped[int] = mapped_column(default=30)
    gps_history_limit: Mapped[int] = mapped_column(default=1000)
    # Map link for a position; `{lat}` and `{lon}` are replaced.
    map_url_template: Mapped[str] = mapped_column(String(255), default=DEFAULT_MAP_URL)

    @classmethod
    def get(cls) -> Settings:
        settings = db.session.get(cls, 1)
        if settings is None:
            settings = cls(id=1)
            db.session.add(settings)
            db.session.commit()
        return settings

    def map_url(self, latitude: float, longitude: float) -> str:
        # Plain substitution instead of str.format: the template is user input.
        return self.map_url_template.replace("{lat}", f"{latitude:.6f}").replace(
            "{lon}", f"{longitude:.6f}"
        )


class GpsRecord(db.Model):
    __tablename__ = "gps_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    recorded_at: Mapped[datetime] = mapped_column(default=_utcnow, index=True)
    latitude: Mapped[float]
    longitude: Mapped[float]
    altitude: Mapped[float | None]
    satellites: Mapped[int]
    quality: Mapped[int]


def record_fix(fix, limit: int) -> None:
    """Store a fix, keeping only the latest ``limit`` records (rolling window)."""
    if limit <= 0:
        return
    db.session.add(
        GpsRecord(
            latitude=fix.latitude,
            longitude=fix.longitude,
            altitude=fix.altitude,
            satellites=fix.satellites,
            quality=fix.quality,
        )
    )
    db.session.flush()
    cutoff = db.session.scalar(
        select(GpsRecord.id).order_by(GpsRecord.id.desc()).offset(limit).limit(1)
    )
    if cutoff is not None:
        db.session.execute(delete(GpsRecord).where(GpsRecord.id <= cutoff))
    db.session.commit()
