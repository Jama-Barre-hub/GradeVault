from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render, resolve_url
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django_otp import login as otp_login
from django_otp import verify_token
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User


def requires_mfa(user):
    return user.is_staff or user.is_superuser or user.role == User.Role.ADMIN


class AdminMFAMiddleware:
    """Enforce verification across the portal and Django admin."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        if request.resolver_match.view_name in {"verify_mfa", "logout", "healthz"}:
            return None
        user = request.user
        if not user.is_authenticated or not requires_mfa(user) or user.is_verified():
            return None
        if request.method in {"GET", "HEAD"}:
            return redirect_to_login(request.get_full_path(), resolve_url("verify_mfa"))
        return redirect("verify_mfa")


class AuthenticatorForm(forms.Form):
    code = forms.RegexField(
        label=_("Authenticator code"),
        regex=r"^[0-9]{6}$",
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "autofocus": True,
                "aria-describedby": "code-help",
            }
        ),
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def verify_mfa(request):
    if not requires_mfa(request.user) or request.user.is_verified():
        return redirect("dashboard")

    next_url = request.POST.get("next") or request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = ""

    device = TOTPDevice.objects.filter(user=request.user, confirmed=True).first()
    form = AuthenticatorForm(request.POST if request.method == "POST" else None)
    if device and form.is_valid():
        verified = verify_token(
            request.user, device.persistent_id, form.cleaned_data["code"]
        )
        if verified:
            request.session.cycle_key()
            otp_login(request, verified)
            return redirect(next_url or "dashboard")
        form.add_error("code", _("Wait for a new authenticator code and try again."))

    return render(
        request,
        "registration/verify_mfa.html",
        {"form": form, "has_device": device is not None, "next_url": next_url},
    )
