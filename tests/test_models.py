from dagurover.models import Role, User


def test_password_is_hashed(app):
    user = User(username="bob", email="bob@example.com")
    user.set_password("s3cret-pass")
    assert user.password_hash != "s3cret-pass"
    assert user.check_password("s3cret-pass")
    assert not user.check_password("wrong")


def test_repr_does_not_leak_the_hash(make_user):
    user = make_user()
    assert user.password_hash not in repr(user)
    assert "alice" in repr(user)


def test_roles_and_activity(make_user):
    admin = make_user("root", role=Role.ADMIN)
    disabled = make_user("ghost", enabled=False)
    assert admin.is_admin
    assert not disabled.is_admin
    assert not disabled.is_active


def test_lookup_helpers(make_user):
    make_user("root", role=Role.ADMIN)
    make_user("bob")
    assert User.by_username("bob").username == "bob"
    assert User.by_username("nobody") is None
    assert User.admin_count() == 1
