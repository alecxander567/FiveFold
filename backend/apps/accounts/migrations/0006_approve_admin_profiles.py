from django.db import migrations


def approve_admin_profiles(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    MemberProfile = apps.get_model("accounts", "MemberProfile")

    for user in User.objects.filter(role="admin").iterator():
        # Safely get full name, fallback to email if method missing
        display_name = user.get_full_name() if hasattr(user, "get_full_name") else user.email
        profile, created = MemberProfile.objects.get_or_create(
            user=user,
            defaults={
                "display_name": display_name,
                "approval_status": "approved",
                "joined_on": user.date_joined.date(),
            },
        )
        if not created and profile.approval_status != "approved":
            profile.approval_status = "approved"
            profile.save(update_fields=["approval_status", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0005_passwordresetcode"),
    ]

    operations = [
        migrations.RunPython(approve_admin_profiles, migrations.RunPython.noop),
    ]