"""Seed the default public website request template.

The default template mirrors the fields of the website "Let's Talk" form and
adds the optional project requirements (features) dropdown. Admins can create
new template versions; this seed runs only when no default template exists.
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

DEFAULT_QUESTIONS = [
    {
        "key": "project_type",
        "label": "Project Type",
        "question_type": "single_choice",
        "is_required": True,
        "position": 1,
        "options_json": [
            {"value": "website", "label": "Web Development", "description": ""},
            {"value": "mobile_app", "label": "Mobile App Development", "description": ""},
            {"value": "ui_ux", "label": "UI/UX Design", "description": ""},
            {"value": "software", "label": "Custom Software", "description": ""},
            {"value": "other", "label": "Other", "description": ""},
        ],
        "validation_json": {},
    },
    {
        "key": "features",
        "label": "Project Requirements",
        "help_text": "You can always type more manually in the project details field for more features you need.",
        "question_type": "multiple_choice",
        "is_required": False,
        "position": 2,
        "options_json": FEATURE_OPTIONS,
        "validation_json": {},
    },
    {
        "key": "project_details",
        "label": "Project Details",
        "help_text": "Tell us about your idea, goals, and requirements.",
        "question_type": "long_text",
        "is_required": True,
        "position": 3,
        "options_json": [],
        "validation_json": {},
    },
    {
        "key": "estimated_budget",
        "label": "Estimated Budget",
        "question_type": "single_choice",
        "is_required": False,
        "position": 4,
        "options_json": [
            {"value": "under_25k", "label": "Under ₱25,000", "description": ""},
            {"value": "25k_50k", "label": "₱25,000 – ₱49,999", "description": ""},
            {"value": "50k_100k", "label": "₱50,000 – ₱99,999", "description": ""},
            {"value": "100k_plus", "label": "₱100,000+", "description": ""},
        ],
        "validation_json": {},
    },
    {
        "key": "timeline_start",
        "label": "Start date",
        "question_type": "short_text",
        "is_required": False,
        "position": 5,
        "options_json": [],
        "validation_json": {"format": "date"},
    },
    {
        "key": "timeline_end",
        "label": "End date",
        "question_type": "short_text",
        "is_required": False,
        "position": 6,
        "options_json": [],
        "validation_json": {"format": "date"},
    },
]


def seed_default_template(apps, schema_editor):
    RequestTemplate = apps.get_model("client_requests", "RequestTemplate")
    TemplateVersion = apps.get_model("client_requests", "TemplateVersion")
    Question = apps.get_model("client_requests", "Question")

    if RequestTemplate.objects.filter(is_default=True).exists():
        return

    template = RequestTemplate.objects.create(
        name="Let's Talk",
        description="Tell us about your project. Fill in the details below and we'll get back to you soon.",
        is_active=True,
        is_default=True,
    )
    version = TemplateVersion.objects.create(
        template=template,
        version_number=1,
        published_at=timezone.now(),
    )
    Question.objects.bulk_create(
        [Question(template_version=version, **question) for question in DEFAULT_QUESTIONS]
    )


def unseed_default_template(apps, schema_editor):
    RequestTemplate = apps.get_model("client_requests", "RequestTemplate")
    RequestTemplate.objects.filter(
        name="Let's Talk",
        is_default=True,
        created_by__isnull=True,
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("client_requests", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_default_template, unseed_default_template),
    ]
