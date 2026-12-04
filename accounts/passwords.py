from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class LetterAndNumberValidator:
    def validate(self, password, user=None):
        if not any(char.isalpha() for char in password) or not any(
            char.isdecimal() for char in password
        ):
            raise ValidationError(
                self.get_help_text(), code="password_letter_and_number"
            )

    def get_help_text(self):
        return _("Your password must include at least one letter and one number.")
