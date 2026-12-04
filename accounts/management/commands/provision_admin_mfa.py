from base64 import b32encode

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.mfa import requires_mfa
from accounts.models import User


class Command(BaseCommand):
    help = "Provision an authenticator for an administrator or staff account."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument(
            "--replace", action="store_true", help="Revoke the old authenticator."
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            user = (
                User.objects.select_for_update()
                .filter(username=options["username"])
                .first()
            )
            if user is None or not user.is_active or not requires_mfa(user):
                raise CommandError("Choose an active administrator or staff account.")

            devices = TOTPDevice.objects.filter(user=user)
            if devices.exists() and not options["replace"]:
                raise CommandError(
                    "An authenticator already exists. Use --replace for recovery."
                )
            devices.delete()
            device = TOTPDevice.objects.create(user=user, name="Authenticator")

        secret = b32encode(device.bin_key).decode("ascii").rstrip("=")
        self.stdout.write(f"Authenticator account: GradeVault ({user.username})")
        self.stdout.write(f"Setup key: {secret}")
        self.stdout.write(
            "Use a time-based, six-digit code. Keep the setup key private."
        )
