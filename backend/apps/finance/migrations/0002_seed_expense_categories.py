from django.db import migrations

DEFAULT_CATEGORIES = [
    ("hosting", "Hosting", True),
    ("domain", "Domain", True),
    ("database", "Database", True),
    ("email", "Email", True),
    ("software_subscription", "Software subscription", True),
    ("equipment", "Equipment", False),
    ("travel", "Travel", False),
    ("other", "Other", False),
]


def seed_default_categories(apps, schema_editor):
    ExpenseCategory = apps.get_model("finance", "ExpenseCategory")
    for code, name, is_recurring in DEFAULT_CATEGORIES:
        ExpenseCategory.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "is_active": True,
                "is_recurring": is_recurring,
            },
        )


def unseed_default_categories(apps, schema_editor):
    ExpenseCategory = apps.get_model("finance", "ExpenseCategory")
    ExpenseCategory.objects.filter(code__in=[code for code, _, _ in DEFAULT_CATEGORIES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("finance", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_default_categories, unseed_default_categories),
    ]
