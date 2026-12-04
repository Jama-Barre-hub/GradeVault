"""Shared pytest configuration.

Nothing here changes how the application behaves. It only changes what
the tests pay for.
"""

import pytest
from django.contrib.auth import SESSION_KEY
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.mfa import requires_mfa
from accounts.models import User
from factories import SchoolFixture


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings):
    """Use a cheap hasher while testing.

    Production hashes passwords with PBKDF2 at 1.5 million iterations,
    which is deliberately slow: it is what makes a stolen hash expensive
    to crack. Paying that cost thousands of times in a test suite buys
    nothing, and it took the suite from 4 seconds to over 9 minutes when
    tests started creating accounts in bulk.

    A slow test suite is a test suite that stops being run, which quietly
    removes the protection the tests exist to provide.

    This affects tests only. Any test that needs to assert real hashing
    behaviour overrides `settings.PASSWORD_HASHERS` itself, and
    tests/test_settings.py asserts the production configuration directly.
    """
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def _sign_in_limits_off(settings):
    """Turn the failed-sign-in limiter off for most tests.

    django-axes wraps authentication and requires a request object, which
    Django's test client does not pass to client.login(). Leaving it on
    would make every test that signs somebody in fail for a reason that
    has nothing to do with what it is testing.

    tests/test_login_limits.py turns it back on, so the limiter itself is
    still exercised — just not by every unrelated test.
    """
    settings.AXES_ENABLED = False


@pytest.fixture
def client(client):
    """Programmatic sign-in fixtures represent fully signed-in users.

    Requests posted to the login page still exercise the real MFA flow.
    """
    login = client.login

    def verified_login(**credentials):
        signed_in = login(**credentials)
        if signed_in:
            session = client.session
            user = User.objects.get(pk=session[SESSION_KEY])
            if requires_mfa(user):
                device, _ = TOTPDevice.objects.get_or_create(user=user, name="Test")
                session[DEVICE_ID_SESSION_KEY] = device.persistent_id
                session.save()
        return signed_in

    client.login = verified_login
    return client


@pytest.fixture
def hodan(db):
    """One school."""
    return SchoolFixture("Hodan Secondary School", "HSS")


@pytest.fixture
def banadir(db):
    """A second school, which must never see the first one's data."""
    return SchoolFixture("Banadir Secondary School", "BSS")
