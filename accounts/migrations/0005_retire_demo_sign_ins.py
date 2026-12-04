from django.contrib.auth.hashers import make_password
from django.db import migrations


def retire_demo_sign_ins(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.using(schema_editor.connection.alias).filter(
        institution__name="Daryeel Secondary School (Demo)"
    ).update(is_active=False, password=make_password(None))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_user_institution")]

    operations = [migrations.RunPython(retire_demo_sign_ins, migrations.RunPython.noop)]
