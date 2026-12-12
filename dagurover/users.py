"""User management, restricted to administrators."""

from __future__ import annotations

from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from dagurover.extensions import db
from dagurover.forms import ConfirmForm, UserForm
from dagurover.models import Role, User

bp = Blueprint("users", __name__, url_prefix="/users")


def admin_required(view):
    """Allow only authenticated administrators; others get ``403 Forbidden``."""

    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _get_user_or_404(user_id: int) -> User:
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    return user


def _save(user: User, form: UserForm) -> bool:
    """Copy the form into ``user`` and commit; return ``False`` on a uniqueness conflict."""
    user.username = form.username.data.strip()
    user.email = form.email.data.strip().lower()
    user.role = Role(form.role.data)
    user.enabled = form.enabled.data
    if form.password.data:
        user.set_password(form.password.data)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        form.username.errors.append("Username or email already in use.")
        return False
    return True


@bp.get("/")
@admin_required
def list_users():
    users = db.session.scalars(select(User).order_by(User.username)).all()
    return render_template("users/list.html", users=users)


@bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    form = UserForm()
    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors.append("A password is required for new users.")
        elif _save(User(), form):
            flash(f"User {form.username.data} created.", "success")
            return redirect(url_for("users.list_users"))
    return render_template("users/form.html", form=form, title="New user")


@bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(user_id: int):
    user = _get_user_or_404(user_id)
    form = UserForm(obj=user)
    if not form.is_submitted():
        form.role.data = user.role.value

    if form.validate_on_submit():
        demoting_last_admin = (
            user.is_admin and form.role.data != Role.ADMIN.value and User.admin_count() == 1
        )
        if demoting_last_admin:
            form.role.errors.append("At least one administrator is required.")
        elif user.id == current_user.id and not form.enabled.data:
            form.enabled.errors.append("You cannot disable your own account.")
        elif _save(user, form):
            flash(f"User {user.username} updated.", "success")
            return redirect(url_for("users.list_users"))
    return render_template("users/form.html", form=form, title=f"Edit {user.username}")


@bp.route("/<int:user_id>/delete", methods=["GET", "POST"])
@admin_required
def delete(user_id: int):
    user = _get_user_or_404(user_id)
    form = ConfirmForm()
    if form.validate_on_submit():
        if user.id == current_user.id:
            flash("You cannot delete your own account.", "danger")
        else:
            db.session.delete(user)
            db.session.commit()
            flash(f"User {user.username} deleted.", "success")
        return redirect(url_for("users.list_users"))
    return render_template("users/delete.html", user=user, form=form)
