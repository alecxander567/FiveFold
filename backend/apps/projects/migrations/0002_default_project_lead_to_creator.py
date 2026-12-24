from django.db import migrations


def assign_default_project_leads(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    ProjectMember = apps.get_model("projects", "ProjectMember")
    User = apps.get_model("accounts", "User")

    fallback_admin = (
        User.objects.filter(role="admin", is_active=True).order_by("date_joined").first()
        or User.objects.filter(role="co_admin", is_active=True).order_by("date_joined").first()
    )
    for project in Project.objects.filter(project_lead__isnull=True).iterator():
        lead_id = project.created_by_id or (fallback_admin.id if fallback_admin else None)
        if not lead_id:
            continue
        project.project_lead_id = lead_id
        project.save(update_fields=["project_lead"])
        ProjectMember.objects.get_or_create(
            project_id=project.id,
            user_id=lead_id,
            defaults={"project_role": "lead"},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("projects", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(assign_default_project_leads, migrations.RunPython.noop),
    ]
