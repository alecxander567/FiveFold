"""Update the default template's feature options for common local client needs.

Existing databases already have the first default version with the old options.
Because versions are immutable once used, this migration publishes a new default
version with the updated options instead of editing the old version in place.
Fresh databases already get the new options from the seed migration, so this
migration does nothing there.
"""

from django.db import migrations
from django.utils import timezone

FEATURE_OPTIONS = [
    {
        "value": "responsive",
        "label": "Responsive Design",
        "description": "A responsive design that works on phones, tablets, and desktop screens.",
    },
    {
        "value": "user_accounts",
        "label": "User Accounts & Login",
        "description": "User registration, login, and account management for your customers or staff.",
    },
    {
        "value": "admin_dashboard",
        "label": "Admin Dashboard",
        "description": "A private dashboard to manage content, users, and records.",
    },
    {
        "value": "payments",
        "label": "Online Payments",
        "description": "Online payment or checkout through providers such as GCash, Maya, or cards, with payment confirmation.",
    },
    {
        "value": "content_management",
        "label": "Content Management",
        "description": "An easy way to edit pages, posts, or other content without code.",
    },
    {
        "value": "inventory",
        "label": "Inventory Management",
        "description": "Track products, stock levels, and stock movements in real time.",
    },
    {
        "value": "notifications",
        "label": "Email Notifications",
        "description": "Automated email notifications for users or staff.",
    },
    {
        "value": "analytics",
        "label": "Reports & Analytics",
        "description": "Reports on sales, inventory, and other key business data.",
    },
    {
        "value": "point_of_sale",
        "label": "Point of Sale / Cashier",
        "description": "A cashier screen for in-store sales, receipts, and daily sales totals.",
    },
    {
        "value": "booking",
        "label": "Booking / Scheduling",
        "description": "A booking or scheduling flow for appointments, rentals, or reservations.",
    },
]


def update_default_template_features(apps, schema_editor):
    RequestTemplate = apps.get_model("client_requests", "RequestTemplate")
    TemplateVersion = apps.get_model("client_requests", "TemplateVersion")
    Question = apps.get_model("client_requests", "Question")

    template = RequestTemplate.objects.filter(is_default=True).order_by("-created_at").first()
    if template is None:
        return
    latest = TemplateVersion.objects.filter(template=template).order_by("-version_number").first()
    if latest is None:
        return
    features_question = Question.objects.filter(template_version=latest, key="features").first()
    if features_question is not None and features_question.options_json == FEATURE_OPTIONS:
        return

    new_version = TemplateVersion.objects.create(
        template=template,
        version_number=latest.version_number + 1,
        published_at=timezone.now(),
    )
    for question in Question.objects.filter(template_version=latest).order_by("position"):
        options = FEATURE_OPTIONS if question.key == "features" else question.options_json
        Question.objects.create(
            template_version=new_version,
            key=question.key,
            label=question.label,
            help_text=question.help_text,
            question_type=question.question_type,
            is_required=question.is_required,
            position=question.position,
            options_json=options,
            validation_json=question.validation_json,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("client_requests", "0002_seed_default_template"),
    ]

    operations = [
        migrations.RunPython(
            update_default_template_features,
            migrations.RunPython.noop,
        ),
    ]
