"""Administration pages: rover settings and recorded GPS positions."""

from flask import Blueprint, current_app, flash, redirect, render_template, url_for
from sqlalchemy import delete, func, select

from dagurover.extensions import db
from dagurover.forms import ConfirmForm, SettingsForm
from dagurover.models import GpsRecord, Settings
from dagurover.users import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")

GPS_PAGE_SIZE = 500


@bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    current = Settings.get()
    form = SettingsForm(obj=current)
    if form.validate_on_submit():
        form.populate_obj(current)
        db.session.commit()
        # Apply the new timeout to the running watchdog.
        current_app.extensions["watchdog"].timeout = current.connection_timeout
        flash("Settings saved.", "success")
        return redirect(url_for("admin.settings"))
    return render_template("admin/settings.html", form=form)


@bp.get("/gps")
@admin_required
def gps_records():
    records = db.session.scalars(
        select(GpsRecord).order_by(GpsRecord.id.desc()).limit(GPS_PAGE_SIZE)
    ).all()
    total = db.session.scalar(select(func.count()).select_from(GpsRecord))
    return render_template(
        "admin/gps.html",
        records=records,
        total=total,
        page_size=GPS_PAGE_SIZE,
        settings=Settings.get(),
        form=ConfirmForm(),
    )


@bp.post("/gps/clear")
@admin_required
def clear_gps_records():
    if ConfirmForm().validate_on_submit():
        db.session.execute(delete(GpsRecord))
        db.session.commit()
        flash("GPS history cleared.", "success")
    return redirect(url_for("admin.gps_records"))
