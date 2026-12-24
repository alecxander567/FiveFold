"""Update the project requirements helper text on the default template.

Existing databases keep their old immutable versions, so a new default version
is published when the helper text differs.
"""

from django.db import migrations
from django.utils import timezone

FEATURES_HELP_TEXT = (
    "You can always type more manually in the project details field for more features you need."
)


def update_helper_text(apps, schema_editor):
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
    if features_question is not None and features_question.help_text == FEATURES_HELP_TEXT:
        return

    new_version = TemplateVersion.objects.create(
        template=template,
        version_number=latest.version_number + 1,
        published_at=timezone.now(),
    )
    for question in Question.objects.filter(template_version=latest).order_by("position"):
        help_text = FEATURES_HELP_TEXT if question.key == "features" else question.help_text
        Question.objects.create(
            template_version=new_version,
            key=question.key,
            label=question.label,
            help_text=help_text,
            question_type=question.question_type,
            is_required=question.is_required,
            position=question.position,
            options_json=question.options_json,
            validation_json=question.validation_json,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("client_requests", "0003_update_default_template_features"),
    ]

    operations = [
        migrations.RunPython(update_helper_text, migrations.RunPython.noop),
    ]
