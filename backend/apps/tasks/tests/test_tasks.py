from datetime import date, timedelta

import pytest

from apps.notifications.models import EmailDelivery, Notification
from apps.projects.services.project_service import add_project_member, update_project
from apps.tasks.models import Task, TaskComment, TaskCompletion
from apps.tasks.services.comment_service import add_task_comment
from apps.tasks.services.completion_service import (
    approve_task_completion,
    decline_task_completion,
    submit_task_completion,
)
from apps.tasks.services.task_service import (
    assign_task,
    create_task,
    delete_task,
    transition_task_status,
    update_task,
)
from common.exceptions import (
    ConflictError,
    DomainError,
    PermissionDeniedError,
)

pytestmark = pytest.mark.django_db


# --- Creation, permissions, and validation ------------------------------------------


def test_member_cannot_create_task(member_user, project):
    with pytest.raises(PermissionDeniedError):
        create_task(
            actor=member_user,
            data={"project": project, "title": "Nope"},
        )


def test_project_lead_can_create_task(admin_user, member_user, project):
    updated_project = update_project(
        actor=admin_user,
        project_id=project.id,
        data={"project_lead": member_user},
    )
    task = create_task(
        actor=member_user,
        data={"project": updated_project, "title": "Lead task"},
    )
    assert task.created_by_id == member_user.id
    assert task.status == Task.Status.TODO


def test_task_creation_validation(admin_user, project, member_user):
    today = date.today()
    with pytest.raises(DomainError):
        create_task(actor=admin_user, data={"project": project, "title": "  "})
    with pytest.raises(DomainError):
        create_task(
            actor=admin_user,
            data={
                "project": project,
                "title": "Bad dates",
                "start_date": today + timedelta(days=5),
                "due_date": today,
            },
        )
    with pytest.raises(DomainError):
        create_task(
            actor=admin_user,
            data={"project": project, "title": "Bad status", "status": Task.Status.DONE},
        )
    with pytest.raises(DomainError):
        create_task(
            actor=admin_user,
            data={"project": project, "title": "Bad priority", "priority": "bogus"},
        )


def test_cannot_create_task_on_archived_project(admin_user, project):
    project.status = "archived"
    project.save(update_fields=["status", "updated_at"])
    with pytest.raises(DomainError):
        create_task(actor=admin_user, data={"project": project, "title": "No"})


# --- Assignment and reassignment ----------------------------------------------------


def test_new_assignee_gets_notification_and_email_delivery(admin_user, project, member_user):
    add_project_member(actor=admin_user, project_id=project.id, user=member_user)
    task = create_task(
        actor=admin_user,
        data={"project": project, "title": "Assigned task", "assignee": member_user},
    )
    assert Notification.objects.filter(
        recipient=member_user,
        event_type="task.assigned",
        target_id=str(task.id),
    ).exists()
    assert EmailDelivery.objects.filter(
        recipient_email=member_user.email,
        template_key="task_assigned",
    ).exists()


def test_reassignment_notifies_new_assignee_and_records_activity(
    admin_user, project, member_user, other_member_user, task
):
    add_project_member(
        actor=admin_user,
        project_id=project.id,
        user=other_member_user,
        project_role="developer",
    )
    updated = assign_task(
        actor=admin_user,
        task_id=task.id,
        user=other_member_user,
    )
    assert updated.assignee_id == other_member_user.id
    assert Notification.objects.filter(
        recipient=other_member_user,
        event_type="task.reassigned",
        target_id=str(task.id),
    ).exists()
    assert EmailDelivery.objects.filter(
        recipient_email=other_member_user.email,
        template_key="task_reassigned",
    ).exists()
    assert project.activities.filter(action="task.reassigned").exists()


def test_assignee_cannot_change_task_metadata(admin_user, project, member_user, task):
    with pytest.raises(PermissionDeniedError):
        update_task(
            actor=member_user,
            task_id=task.id,
            data={"title": "Hacked title"},
        )
    with pytest.raises(PermissionDeniedError):
        assign_task(
            actor=member_user,
            task_id=task.id,
            user=member_user,
        )


def test_other_member_cannot_view_task(project, other_member_user, task):
    from apps.tasks.services.task_service import assert_can_view_task, get_task

    with pytest.raises(PermissionDeniedError):
        assert_can_view_task(other_member_user, task)

    client = __import__("rest_framework.test", fromlist=["APIClient"]).APIClient()
    client.force_authenticate(user=other_member_user)
    assert client.get(f"/api/v1/tasks/{task.id}/").status_code == 403
    assert client.get("/api/v1/tasks/").json()["count"] == 0
    assert get_task(task.id).id == task.id


def test_task_list_scoping_by_project_and_assignment(
    admin_user, project, member_user, other_member_user, task, client_record
):
    from apps.projects.services.project_service import create_project

    hidden_project = create_project(
        actor=admin_user,
        data={"client": client_record, "name": "Hidden Project"},
    )
    hidden_task = create_task(
        actor=admin_user,
        data={"project": hidden_project, "title": "Hidden task"},
    )
    add_project_member(
        actor=admin_user,
        project_id=project.id,
        user=other_member_user,
        project_role="developer",
    )
    other_member_task = create_task(
        actor=admin_user,
        data={"project": project, "title": "Other member task"},
    )

    client = __import__("rest_framework.test", fromlist=["APIClient"]).APIClient()
    client.force_authenticate(user=member_user)
    response = client.get("/api/v1/tasks/")
    ids = {row["id"] for row in response.json()["results"]}
    # A project member sees every task in the project, but not hidden projects.
    assert ids == {str(task.id), str(other_member_task.id)}

    # Assignment alone does not grant access to an unrelated project.
    hidden_task.assignee = member_user
    hidden_task.save(update_fields=["assignee", "updated_at"])
    ids = {row["id"] for row in client.get("/api/v1/tasks/").json()["results"]}
    assert ids == {str(task.id), str(other_member_task.id)}
    assert client.get(f"/api/v1/tasks/{hidden_task.id}/").status_code == 403

    client.force_authenticate(user=admin_user)
    all_ids = {row["id"] for row in client.get("/api/v1/tasks/").json()["results"]}
    assert all_ids == {str(task.id), str(hidden_task.id), str(other_member_task.id)}


# --- Status transitions -------------------------------------------------------------


def test_status_transitions_and_completion_only_statuses(admin_user, member_user, task):
    with pytest.raises(DomainError):
        transition_task_status(
            actor=admin_user,
            task_id=task.id,
            new_status=Task.Status.IN_REVIEW,
        )
    with pytest.raises(DomainError):
        transition_task_status(
            actor=admin_user,
            task_id=task.id,
            new_status=Task.Status.DONE,
        )
    with pytest.raises(DomainError):
        transition_task_status(
            actor=member_user,
            task_id=task.id,
            new_status=Task.Status.BLOCKED,
        )

    in_progress = transition_task_status(
        actor=member_user,
        task_id=task.id,
        new_status=Task.Status.IN_PROGRESS,
    )
    assert in_progress.status == Task.Status.IN_PROGRESS
    blocked = transition_task_status(
        actor=member_user,
        task_id=task.id,
        new_status=Task.Status.BLOCKED,
    )
    assert blocked.status == Task.Status.BLOCKED

    with pytest.raises(PermissionDeniedError):
        transition_task_status(
            actor=member_user,
            task_id=task.id,
            new_status=Task.Status.CANCELLED,
        )
    cancelled = transition_task_status(
        actor=admin_user,
        task_id=task.id,
        new_status=Task.Status.CANCELLED,
    )
    assert cancelled.status == Task.Status.CANCELLED


# --- Completion documentation workflow ---------------------------------------------


def test_only_assignee_submits_and_documentation_is_required(admin_user, member_user, task):
    with pytest.raises(PermissionDeniedError):
        submit_task_completion(
            actor=admin_user,
            task_id=task.id,
            documentation="Admin is not the assignee.",
        )
    with pytest.raises(DomainError):
        submit_task_completion(
            actor=member_user,
            task_id=task.id,
            documentation="   ",
        )
    assert TaskCompletion.objects.count() == 0


def test_submit_approve_flow_notifies_and_sets_done(admin_user, member_user, task):
    completion = submit_task_completion(
        actor=member_user,
        task_id=task.id,
        documentation="Built the homepage and checked it on mobile.",
    )
    task.refresh_from_db()
    assert task.status == Task.Status.IN_REVIEW
    assert completion.status == TaskCompletion.Status.PENDING

    with pytest.raises(ConflictError):
        submit_task_completion(
            actor=member_user,
            task_id=task.id,
            documentation="Second pending submission.",
        )

    # Project lead cannot approve; only admin roles can.
    with pytest.raises(PermissionDeniedError):
        approve_task_completion(
            actor=member_user,
            task_id=task.id,
            completion_id=completion.id,
        )

    approved = approve_task_completion(
        actor=admin_user,
        task_id=task.id,
        completion_id=completion.id,
    )
    task.refresh_from_db()
    assert approved.status == TaskCompletion.Status.APPROVED
    assert approved.reviewed_by_id == admin_user.id
    assert task.status == Task.Status.DONE
    assert task.completed_at is not None
    assert Notification.objects.filter(
        recipient=member_user,
        event_type="task.completion_approved",
        target_id=str(task.id),
    ).exists()
    assert EmailDelivery.objects.filter(
        recipient_email=member_user.email,
        template_key="task_completion_approved",
    ).exists()

    with pytest.raises(DomainError):
        approve_task_completion(
            actor=admin_user,
            task_id=task.id,
            completion_id=completion.id,
        )


def test_decline_requires_notes_and_allows_resubmission(admin_user, member_user, task):
    first = submit_task_completion(
        actor=member_user,
        task_id=task.id,
        documentation="First attempt.",
    )
    with pytest.raises(DomainError):
        decline_task_completion(
            actor=admin_user,
            task_id=task.id,
            completion_id=first.id,
            review_notes="   ",
        )

    declined = decline_task_completion(
        actor=admin_user,
        task_id=task.id,
        completion_id=first.id,
        review_notes="Add screenshots of the mobile layout.",
    )
    task.refresh_from_db()
    assert declined.status == TaskCompletion.Status.DECLINED
    assert declined.review_notes == "Add screenshots of the mobile layout."
    assert task.status == Task.Status.IN_PROGRESS
    assert task.completed_at is None
    assert EmailDelivery.objects.filter(
        recipient_email=member_user.email,
        template_key="task_completion_declined",
    ).exists()

    second = submit_task_completion(
        actor=member_user,
        task_id=task.id,
        documentation="Second attempt with the mobile layout checked.",
    )
    assert second.id != first.id
    assert TaskCompletion.objects.filter(task=task).count() == 2
    task.refresh_from_db()
    assert task.status == Task.Status.IN_REVIEW

    approve_task_completion(
        actor=admin_user,
        task_id=task.id,
        completion_id=second.id,
    )
    history = list(TaskCompletion.objects.filter(task=task).order_by("created_at"))
    assert [row.status for row in history] == [
        TaskCompletion.Status.DECLINED,
        TaskCompletion.Status.APPROVED,
    ]


def test_co_admin_can_review_completion(co_admin_user, member_user, task):
    completion = submit_task_completion(
        actor=member_user,
        task_id=task.id,
        documentation="Done.",
    )
    approved = approve_task_completion(
        actor=co_admin_user,
        task_id=task.id,
        completion_id=completion.id,
    )
    assert approved.status == TaskCompletion.Status.APPROVED


# --- Comments and deletion ----------------------------------------------------------


def test_task_comments_require_view_access(admin_user, member_user, other_member_user, task):
    with pytest.raises(DomainError):
        add_task_comment(actor=member_user, task_id=task.id, body="  ")
    with pytest.raises(PermissionDeniedError):
        add_task_comment(actor=other_member_user, task_id=task.id, body="Sneaky")

    comment = add_task_comment(
        actor=member_user,
        task_id=task.id,
        body="Waiting on the logo assets.",
    )
    assert TaskComment.objects.filter(task=task, author=member_user).count() == 1
    assert comment.body == "Waiting on the logo assets."
    assert task.project.activities.filter(action="task.comment_added").exists()


def test_delete_task_requires_manager(admin_user, member_user, task):
    with pytest.raises(PermissionDeniedError):
        delete_task(actor=member_user, task_id=task.id)
    delete_task(actor=admin_user, task_id=task.id)
    assert not Task.objects.filter(pk=task.id).exists()


# --- Tasks API ----------------------------------------------------------------------


def test_task_api_create_update_status_and_assign(
    api_client, admin_user, member_user, other_member_user, project
):
    add_project_member(actor=admin_user, project_id=project.id, user=member_user)
    add_project_member(actor=admin_user, project_id=project.id, user=other_member_user)
    api_client.force_authenticate(user=member_user)
    denied = api_client.post(
        "/api/v1/tasks/",
        {"project": str(project.id), "title": "Nope"},
        format="json",
    )
    assert denied.status_code == 403

    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        "/api/v1/tasks/",
        {
            "project": str(project.id),
            "title": "API task",
            "assignee": str(member_user.id),
            "due_date": (date.today() + timedelta(days=3)).isoformat(),
        },
        format="json",
    )
    assert created.status_code == 201
    data = created.json()
    task_id = data["id"]
    assert data["assignee_email"] == member_user.email
    assert data["project_name"] == project.name
    assert data["completions"] == []
    assert data["comments"] == []

    api_client.force_authenticate(user=member_user)
    patched = api_client.patch(
        f"/api/v1/tasks/{task_id}/",
        {"title": "Member edit"},
        format="json",
    )
    assert patched.status_code == 403

    started = api_client.post(
        f"/api/v1/tasks/{task_id}/status/",
        {"status": "in_progress"},
        format="json",
    )
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"

    api_client.force_authenticate(user=admin_user)
    reassigned = api_client.post(
        f"/api/v1/tasks/{task_id}/assign/",
        {"user": str(other_member_user.id)},
        format="json",
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["assignee"] == str(other_member_user.id)

    updated = api_client.patch(
        f"/api/v1/tasks/{task_id}/",
        {"title": "Renamed task", "priority": "high"},
        format="json",
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Renamed task"
    assert updated.json()["priority"] == "high"

    listing = api_client.get(f"/api/v1/tasks/?project={project.id}&search=Renamed")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1


def test_task_api_completion_review_flow(api_client, admin_user, member_user, task):
    api_client.force_authenticate(user=member_user)
    empty = api_client.post(
        f"/api/v1/tasks/{task.id}/completions/",
        {"documentation": ""},
        format="json",
    )
    assert empty.status_code == 400

    submitted = api_client.post(
        f"/api/v1/tasks/{task.id}/completions/",
        {"documentation": "Finished the work."},
        format="json",
    )
    assert submitted.status_code == 201
    assert submitted.json()["status"] == "in_review"
    completion_id = submitted.json()["completions"][0]["id"]

    denied = api_client.post(f"/api/v1/tasks/{task.id}/completions/{completion_id}/approve/")
    assert denied.status_code == 403

    api_client.force_authenticate(user=admin_user)
    missing_notes = api_client.post(
        f"/api/v1/tasks/{task.id}/completions/{completion_id}/decline/",
        {"review_notes": ""},
        format="json",
    )
    assert missing_notes.status_code == 400

    declined = api_client.post(
        f"/api/v1/tasks/{task.id}/completions/{completion_id}/decline/",
        {"review_notes": "Add more detail."},
        format="json",
    )
    assert declined.status_code == 200
    assert declined.json()["status"] == "in_progress"

    api_client.force_authenticate(user=member_user)
    resubmitted = api_client.post(
        f"/api/v1/tasks/{task.id}/completions/",
        {"documentation": "Finished the work with more detail."},
        format="json",
    )
    assert resubmitted.status_code == 201
    second_id = resubmitted.json()["completions"][0]["id"]

    api_client.force_authenticate(user=admin_user)
    approved = api_client.post(f"/api/v1/tasks/{task.id}/completions/{second_id}/approve/")
    assert approved.status_code == 200
    assert approved.json()["status"] == "done"
    assert approved.json()["completed_at"] is not None

    history = api_client.get(f"/api/v1/tasks/{task.id}/completions/")
    assert history.status_code == 200
    assert len(history.json()) == 2

    deleted = api_client.delete(f"/api/v1/tasks/{task.id}/")
    assert deleted.status_code == 204


def test_task_comment_api(api_client, member_user, other_member_user, task):
    api_client.force_authenticate(user=other_member_user)
    assert api_client.get(f"/api/v1/tasks/{task.id}/comments/").status_code == 403
    assert (
        api_client.post(
            f"/api/v1/tasks/{task.id}/comments/",
            {"body": "Not allowed"},
            format="json",
        ).status_code
        == 403
    )

    api_client.force_authenticate(user=member_user)
    created = api_client.post(
        f"/api/v1/tasks/{task.id}/comments/",
        {"body": "Started on the header."},
        format="json",
    )
    assert created.status_code == 201
    assert created.json()["author_email"] == member_user.email
    listing = api_client.get(f"/api/v1/tasks/{task.id}/comments/")
    assert listing.status_code == 200
    assert len(listing.json()) == 1


# --- Task list assignment -----------------------------------------------------------


def test_project_lead_can_assign_task_list(admin_user, member_user, other_member_user, project):
    from apps.tasks.services.task_service import create_task_list

    updated_project = update_project(
        actor=admin_user,
        project_id=project.id,
        data={"project_lead": member_user},
    )
    add_project_member(actor=admin_user, project_id=project.id, user=other_member_user)
    due = date.today() + timedelta(days=7)
    tasks = create_task_list(
        actor=member_user,
        data={
            "project": updated_project,
            "assignee": other_member_user,
            "priority": Task.Priority.HIGH,
            "due_date": due,
            "items": [
                {"title": "Design header"},
                {"title": "Build footer", "description": "Mobile first"},
            ],
        },
    )
    assert [task.title for task in tasks] == ["Design header", "Build footer"]
    assert all(task.assignee_id == other_member_user.id for task in tasks)
    assert all(task.status == Task.Status.TODO for task in tasks)
    assert all(task.priority == Task.Priority.HIGH for task in tasks)
    assert all(task.due_date == due for task in tasks)
    assert all(task.created_by_id == member_user.id for task in tasks)
    assert tasks[1].description == "Mobile first"
    assert (
        Notification.objects.filter(
            recipient=other_member_user,
            event_type="task.assigned",
            target_id=str(updated_project.id),
        ).count()
        == 1
    )
    assert (
        EmailDelivery.objects.filter(
            recipient_email=other_member_user.email,
            template_key="task_list_assigned",
        ).count()
        == 1
    )
    assert updated_project.activities.filter(action="task.created").count() >= 2
    assert updated_project.activities.filter(action="task.assigned").exists()


def test_task_list_requires_manager_and_valid_items(admin_user, member_user, project):
    from apps.tasks.services.task_service import create_task_list

    with pytest.raises(PermissionDeniedError):
        create_task_list(
            actor=member_user,
            data={
                "project": project,
                "assignee": member_user,
                "items": [{"title": "Nope"}],
            },
        )
    with pytest.raises(DomainError):
        create_task_list(actor=admin_user, data={"project": project, "items": []})
    with pytest.raises(DomainError):
        create_task_list(
            actor=admin_user,
            data={"project": project, "items": [{"title": "   "}]},
        )
    with pytest.raises(DomainError):
        create_task_list(
            actor=admin_user,
            data={
                "project": project,
                "start_date": date.today() + timedelta(days=5),
                "due_date": date.today(),
                "items": [{"title": "Bad dates"}],
            },
        )


def test_task_list_api_and_assignee_todo_scope(api_client, admin_user, member_user, project):
    add_project_member(actor=admin_user, project_id=project.id, user=member_user)
    api_client.force_authenticate(user=member_user)
    denied = api_client.post(
        "/api/v1/tasks/bulk/",
        {
            "project": str(project.id),
            "assignee": str(member_user.id),
            "items": [{"title": "Not allowed"}],
        },
        format="json",
    )
    assert denied.status_code == 403

    api_client.force_authenticate(user=admin_user)
    created = api_client.post(
        "/api/v1/tasks/bulk/",
        {
            "project": str(project.id),
            "assignee": str(member_user.id),
            "items": [{"title": "First item"}, {"title": "Second item"}],
        },
        format="json",
    )
    assert created.status_code == 201
    assert [row["title"] for row in created.json()] == ["First item", "Second item"]

    empty = api_client.post(
        "/api/v1/tasks/bulk/",
        {"project": str(project.id), "items": []},
        format="json",
    )
    assert empty.status_code == 400

    api_client.force_authenticate(user=member_user)
    mine = api_client.get(f"/api/v1/tasks/?assignee={member_user.id}")
    assert mine.status_code == 200
    assert mine.json()["count"] == 2


# --- Unseen assignment badge --------------------------------------------------------


def test_unseen_assigned_task_count_and_mark_seen(
    api_client, admin_user, member_user, other_member_user, project
):
    add_project_member(actor=admin_user, project_id=project.id, user=member_user)
    from apps.tasks.services.task_service import get_unseen_assigned_task_count

    task = create_task(
        actor=admin_user,
        data={"project": project, "title": "New assignment", "assignee": member_user},
    )
    assert get_unseen_assigned_task_count(user=member_user) == 1
    assert get_unseen_assigned_task_count(user=other_member_user) == 0

    api_client.force_authenticate(user=member_user)
    count = api_client.get("/api/v1/tasks/unseen/")
    assert count.status_code == 200
    assert count.json()["count"] == 1

    seen = api_client.post("/api/v1/tasks/mark-seen/")
    assert seen.status_code == 200
    assert seen.json()["updated"] == 1
    assert api_client.get("/api/v1/tasks/unseen/").json()["count"] == 0

    add_project_member(actor=admin_user, project_id=project.id, user=other_member_user)
    # Reassigning the task to the same member again resets the seen state.
    assign_task(actor=admin_user, task_id=task.id, user=other_member_user)
    assign_task(actor=admin_user, task_id=task.id, user=member_user)
    assert get_unseen_assigned_task_count(user=member_user) == 1

    # Completed or cancelled tasks do not count toward the badge.
    task.refresh_from_db()
    task.status = Task.Status.DONE
    task.assignee_seen_at = None
    task.save(update_fields=["status", "assignee_seen_at", "updated_at"])
    assert get_unseen_assigned_task_count(user=member_user) == 0
