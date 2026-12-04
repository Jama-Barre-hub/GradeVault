from io import StringIO

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.urls import reverse
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User
from accounts.network import login_client_ip
from factories import PASSWORD


def test_password_policy_requires_ten_characters_letters_and_a_number():
    for password in ("Blue7Lake", "LightThroughGlass", "702948061573"):
        with pytest.raises(ValidationError):
            validate_password(password)
    validate_password("Light7ThroughGlass")


def test_client_ip_uses_direct_address_by_default(rf):
    request = rf.get("/", HTTP_X_FORWARDED_FOR="192.0.2.1", REMOTE_ADDR="192.0.2.2")
    assert login_client_ip(request) == "192.0.2.2"


def test_client_ip_counts_from_the_trusted_end(rf, settings):
    settings.TRUSTED_PROXY_HOPS = 2
    request = rf.get("/", HTTP_X_FORWARDED_FOR="203.0.113.42, 192.0.2.10, 192.0.2.20")
    assert login_client_ip(request) == "192.0.2.10"


@pytest.fixture
def school_admin(hodan):
    user = hodan.add_admin("head")
    user.user_permissions.set(
        Permission.objects.filter(
            content_type__app_label="accounts",
            codename__in=["add_user", "change_user", "view_user"],
        )
    )
    return user


def test_school_admin_creates_an_account_within_their_school(client, school_admin):
    client.login(username=school_admin.username, password=PASSWORD)
    response = client.post(
        reverse("admin:accounts_user_add"),
        {
            "username": "new-teacher",
            "role": User.Role.TEACHER,
            "first_name": "Hodan",
            "password1": "Light7ThroughGlass",
            "password2": "Light7ThroughGlass",
        },
    )
    assert response.status_code == 302
    account = User.objects.get(username="new-teacher")
    assert account.institution_id == school_admin.institution_id
    assert account.check_password("Light7ThroughGlass")
    assert not account.is_staff


def test_school_admin_edit_form_only_contains_school_account_fields(
    rf, school_admin, hodan
):
    enrollment = hodan.add_student("Hodan", "Farah")
    request = rf.get("/")
    request.user = school_admin
    controller = admin.site.get_model_admin(User)
    form = controller.get_form(request, enrollment.student.user)

    assert set(form.base_fields) == {
        "username",
        "first_name",
        "last_name",
        "email",
        "is_active",
        "password",
    }
    assert not controller.has_change_permission(request, school_admin)


def test_admin_sign_in_requires_an_authenticator(client, school_admin):
    response = client.post(
        reverse("login"), {"username": school_admin.username, "password": PASSWORD}
    )
    assert response.status_code == 302
    for route in ("dashboard", "admin:index", "setup_overview"):
        response = client.get(reverse(route))
        assert response.status_code == 302
        assert response["Location"].startswith(reverse("verify_mfa"))


def test_verified_admin_can_open_dashboard_and_admin(client, school_admin):
    call_command("provision_admin_mfa", school_admin.username, stdout=StringIO())
    device = TOTPDevice.objects.get(user=school_admin)
    code = f"{TOTP(device.bin_key).token():06d}"
    client.post(
        reverse("login"), {"username": school_admin.username, "password": PASSWORD}
    )
    entry_session = client.session.session_key
    result = client.post(reverse("verify_mfa"), {"code": code})
    assert result.url == reverse("dashboard")
    assert client.session.session_key != entry_session
    assert client.get(reverse("dashboard")).status_code == 200
    assert client.get(reverse("admin:index")).status_code == 200


def test_django_admin_sign_in_also_requires_an_authenticator(client, school_admin):
    client.post(
        reverse("admin:login"),
        {
            "username": school_admin.username,
            "password": PASSWORD,
            "next": reverse("admin:index"),
        },
    )
    response = client.get(reverse("admin:index"))
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("verify_mfa"))


def test_school_staff_see_system_groups_only_with_an_operator_account(
    client, school_admin
):
    school_admin.user_permissions.add(
        Permission.objects.get(content_type__app_label="auth", codename="view_group")
    )
    Group.objects.create(name="School records")
    client.login(username=school_admin.username, password=PASSWORD)
    group_list = reverse("admin:auth_group_changelist")
    assert client.get(group_list).status_code == 403

    operator = User.objects.create_superuser(username="operator", password=PASSWORD)
    client.login(username=operator.username, password=PASSWORD)
    assert client.get(group_list).status_code == 200
