from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Invitation, MemberProfile, MemberRequest, User
from apps.accounts.services.invitation_service import create_invitation
from apps.accounts.tests.conftest import PASSWORD, create_test_user

pytestmark = pytest.mark.django_db


# --- Auth endpoints ------------------------------------------------------------------


def test_register_returns_pending_account(api_client):
    response = api_client.post(
        "/api/v1/auth/register/",
        {"email": "new@example.com", "password": PASSWORD, "first_name": "New"},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "new@example.com"
    assert data["role"] == User.Role.MEMBER
    assert data["profile"]["approval_status"] == MemberProfile.ApprovalStatus.PENDING


def test_register_rejects_duplicate_email(api_client, member_user):
    response = api_client.post(
        "/api/v1/auth/register/",
        {"email": member_user.email, "password": PASSWORD},
        format="json",
    )

    assert response.status_code == 400
    assert "detail" in response.json()


def test_login_session_logout_and_me(api_client, member_user):
    login_response = api_client.post(
        "/api/v1/auth/login/",
        {"email": member_user.email, "password": PASSWORD},
        format="json",
    )
    assert login_response.status_code == 200
    assert login_response.json()["email"] == member_user.email

    me_response = api_client.get("/api/v1/auth/me/")
    assert me_response.status_code == 200
    assert me_response.json()["id"] == str(member_user.id)

    logout_response = api_client.post("/api/v1/auth/logout/")
    assert logout_response.status_code == 204

    after_logout = api_client.get("/api/v1/auth/me/")
    assert after_logout.status_code == 204


def test_login_rejects_bad_credentials(api_client, member_user):
    response = api_client.post(
        "/api/v1/auth/login/",
        {"email": member_user.email, "password": "wrong-password"},
        format="json",
    )

    assert response.status_code == 400


def test_me_returns_empty_response_when_signed_out(api_client):
    response = api_client.get("/api/v1/auth/me/")

    assert response.status_code == 204
    assert response.content == b""


def test_member_can_update_own_profile(api_client, member_user):
    api_client.force_authenticate(user=member_user)
    response = api_client.patch(
        "/api/v1/members/me/",
        {
            "display_name": "New Name",
            "job_title": "Developer",
            "availability_status": MemberProfile.AvailabilityStatus.BUSY,
            "role": User.Role.ADMIN,
        },
        format="json",
    )

    assert response.status_code == 200
    data = response.json()
    assert data["profile"]["display_name"] == "New Name"
    assert data["profile"]["availability_status"] == "busy"
    assert data["role"] == User.Role.MEMBER

    member_user.refresh_from_db()
    member_user.profile.refresh_from_db()
    assert member_user.role == User.Role.MEMBER
    assert member_user.profile.job_title == "Developer"


# --- Invitation endpoints ------------------------------------------------------------


def test_admin_creates_invitation_and_token_is_returned_once(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        "/api/v1/members/invitations/",
        {"email": invitee.email},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == invitee.email
    assert data["token"]
    assert data["status"] == Invitation.Status.PENDING

    list_response = api_client.get("/api/v1/members/invitations/")
    assert list_response.status_code == 200
    listed = list_response.json()["results"][0]
    assert "token" not in listed
    assert "token_hash" not in listed


def test_co_admin_can_create_invitation(api_client, co_admin_user):
    create_test_user("invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING)
    api_client.force_authenticate(user=co_admin_user)
    response = api_client.post(
        "/api/v1/members/invitations/",
        {"email": "invitee@example.com"},
        format="json",
    )

    assert response.status_code == 201


def test_admin_cannot_invite_unknown_account(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        "/api/v1/members/invitations/",
        {"email": "nobody@example.com"},
        format="json",
    )

    assert response.status_code == 400
    assert "detail" in response.json()


def test_admin_cannot_invite_existing_team_member(api_client, admin_user, member_user):
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        "/api/v1/members/invitations/",
        {"email": member_user.email},
        format="json",
    )

    assert response.status_code == 400


def test_member_cannot_create_invitation(api_client, member_user):
    api_client.force_authenticate(user=member_user)
    response = api_client.post(
        "/api/v1/members/invitations/",
        {"email": "invitee@example.com"},
        format="json",
    )

    assert response.status_code == 403


def test_pending_member_cannot_list_invitations(api_client, pending_user):
    api_client.force_authenticate(user=pending_user)
    response = api_client.get("/api/v1/members/invitations/")

    assert response.status_code == 403


def test_invitation_public_detail_and_accept_requires_login(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    _invitation, raw_token = create_invitation(actor=admin_user, email=invitee.email)

    detail = api_client.get(f"/api/v1/auth/invitations/{raw_token}/")
    assert detail.status_code == 200
    assert detail.json()["email"] == invitee.email

    anonymous_accept = api_client.post(
        f"/api/v1/auth/invitations/{raw_token}/accept/",
        {},
        format="json",
    )
    assert anonymous_accept.status_code in (401, 403)


def test_invited_account_accepts_invitation_and_joins_team(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    invitation, raw_token = create_invitation(actor=admin_user, email=invitee.email)

    api_client.force_authenticate(user=invitee)
    response = api_client.post(
        f"/api/v1/auth/invitations/{raw_token}/accept/",
        {},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(invitee.id)
    assert response.json()["profile"]["approval_status"] == MemberProfile.ApprovalStatus.APPROVED
    invitation.refresh_from_db()
    assert invitation.status == Invitation.Status.ACCEPTED
    assert invitation.accepted_by_id == invitee.id

    approved_invitee = User.objects.get(pk=invitee.pk)
    api_client.force_authenticate(user=approved_invitee)
    assert api_client.get("/api/v1/members/").status_code == 200


def test_different_account_cannot_accept_invitation(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    other = create_test_user(
        "other@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    _invitation, raw_token = create_invitation(actor=admin_user, email=invitee.email)

    api_client.force_authenticate(user=other)
    response = api_client.post(
        f"/api/v1/auth/invitations/{raw_token}/accept/",
        {},
        format="json",
    )

    assert response.status_code == 403


def test_revoked_invitation_cannot_be_accepted(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    invitation, raw_token = create_invitation(actor=admin_user, email=invitee.email)
    api_client.force_authenticate(user=admin_user)
    revoke = api_client.post(f"/api/v1/members/invitations/{invitation.id}/revoke/")
    assert revoke.status_code == 200

    api_client.force_authenticate(user=invitee)
    response = api_client.post(
        f"/api/v1/auth/invitations/{raw_token}/accept/",
        {},
        format="json",
    )
    assert response.status_code == 400


def test_expired_invitation_cannot_be_accepted(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    invitation, raw_token = create_invitation(actor=admin_user, email=invitee.email)
    Invitation.objects.filter(pk=invitation.pk).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )

    api_client.force_authenticate(user=invitee)
    response = api_client.post(
        f"/api/v1/auth/invitations/{raw_token}/accept/",
        {},
        format="json",
    )
    assert response.status_code == 400


def test_unknown_invitation_token_returns_404(api_client):
    response = api_client.get("/api/v1/auth/invitations/unknown-token/")
    assert response.status_code == 404


def test_invited_account_sees_pending_invitation_in_app(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    _invitation, _token = create_invitation(actor=admin_user, email=invitee.email)

    api_client.force_authenticate(user=invitee)
    response = api_client.get("/api/v1/members/invitations/mine/?status=pending")

    assert response.status_code == 200
    results = response.json()["results"]
    assert len(results) == 1
    assert results[0]["email"] == invitee.email

    api_client.force_authenticate(user=admin_user)
    admin_response = api_client.get("/api/v1/members/invitations/mine/?status=pending")
    assert admin_response.json()["results"] == []


def test_invited_account_accepts_in_app_invitation(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    invitation, _token = create_invitation(actor=admin_user, email=invitee.email)

    api_client.force_authenticate(user=invitee)
    response = api_client.post(
        f"/api/v1/members/invitations/{invitation.id}/accept/",
        {},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["profile"]["approval_status"] == MemberProfile.ApprovalStatus.APPROVED
    invitation.refresh_from_db()
    assert invitation.status == Invitation.Status.ACCEPTED
    assert invitation.accepted_by_id == invitee.id

    remaining = api_client.get("/api/v1/members/invitations/mine/?status=pending")
    assert remaining.json()["results"] == []


def test_other_account_cannot_accept_in_app_invitation(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    other = create_test_user(
        "other@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    invitation, _token = create_invitation(actor=admin_user, email=invitee.email)

    api_client.force_authenticate(user=other)
    response = api_client.post(
        f"/api/v1/members/invitations/{invitation.id}/accept/",
        {},
        format="json",
    )

    assert response.status_code == 403
    invitation.refresh_from_db()
    assert invitation.status == Invitation.Status.PENDING


def test_in_app_invitation_endpoints_require_login(api_client, admin_user):
    invitee = create_test_user(
        "invitee@example.com", approval_status=MemberProfile.ApprovalStatus.PENDING
    )
    invitation, _token = create_invitation(actor=admin_user, email=invitee.email)

    list_response = api_client.get("/api/v1/members/invitations/mine/")
    accept_response = api_client.post(
        f"/api/v1/members/invitations/{invitation.id}/accept/",
        {},
        format="json",
    )

    assert list_response.status_code in (401, 403)
    assert accept_response.status_code in (401, 403)


# --- Member directory and approval endpoints -----------------------------------------


def test_member_can_list_and_view_team_members(api_client, member_user, co_admin_user):
    api_client.force_authenticate(user=member_user)
    list_response = api_client.get("/api/v1/members/")

    assert list_response.status_code == 200
    results = list_response.json()["results"]
    emails = {row["email"] for row in results}
    assert "member@example.com" in emails
    assert "coadmin@example.com" in emails
    assert "phone" not in results[0]["profile"]

    detail = api_client.get(f"/api/v1/members/{member_user.id}/")
    assert detail.status_code == 200
    assert detail.json()["email"] == member_user.email


def test_member_list_hides_pending_and_rejected_accounts(
    api_client, member_user, pending_user, rejected_user
):
    api_client.force_authenticate(user=member_user)
    response = api_client.get("/api/v1/members/")

    emails = {row["email"] for row in response.json()["results"]}
    assert pending_user.email not in emails
    assert rejected_user.email not in emails


def test_pending_filter_excludes_administrators(api_client, admin_user):
    admin_user.profile.approval_status = MemberProfile.ApprovalStatus.PENDING
    admin_user.profile.save(update_fields=["approval_status"])
    api_client.force_authenticate(user=admin_user)

    response = api_client.get("/api/v1/members/?approval_status=pending")

    emails = {row["email"] for row in response.json()["results"]}
    assert admin_user.email not in emails


def test_pending_member_cannot_access_team_members(api_client, pending_user):
    api_client.force_authenticate(user=pending_user)
    response = api_client.get("/api/v1/members/")

    assert response.status_code == 403


def test_rejected_member_cannot_access_team_members(api_client, rejected_user):
    api_client.force_authenticate(user=rejected_user)
    response = api_client.get("/api/v1/members/")

    assert response.status_code == 403


def test_suspended_member_cannot_access_team_members(api_client, suspended_user):
    api_client.force_authenticate(user=suspended_user)
    response = api_client.get("/api/v1/members/")

    assert response.status_code == 403


def test_member_cannot_approve_accounts(api_client, member_user, pending_user):
    api_client.force_authenticate(user=member_user)
    response = api_client.post(f"/api/v1/members/{pending_user.id}/approve/")

    assert response.status_code == 403


def test_co_admin_approves_pending_member(api_client, co_admin_user, pending_user):
    api_client.force_authenticate(user=co_admin_user)
    response = api_client.post(f"/api/v1/members/{pending_user.id}/approve/")

    assert response.status_code == 200
    data = response.json()
    assert data["profile"]["approval_status"] == MemberProfile.ApprovalStatus.APPROVED

    # Approved account can now access team endpoints.
    approved_user = User.objects.get(pk=pending_user.pk)
    api_client.force_authenticate(user=approved_user)
    assert api_client.get("/api/v1/members/").status_code == 200


def test_co_admin_rejects_pending_member(api_client, co_admin_user, pending_user):
    api_client.force_authenticate(user=co_admin_user)
    response = api_client.post(
        f"/api/v1/members/{pending_user.id}/reject/",
        {"review_notes": "Not a fit."},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["profile"]["approval_status"] == MemberProfile.ApprovalStatus.REJECTED


def test_suspend_and_activate_endpoints(api_client, admin_user, member_user):
    api_client.force_authenticate(user=admin_user)

    suspend = api_client.post(f"/api/v1/members/{member_user.id}/suspend/")
    assert suspend.status_code == 200
    assert suspend.json()["profile"]["approval_status"] == MemberProfile.ApprovalStatus.SUSPENDED

    activate = api_client.post(f"/api/v1/members/{member_user.id}/activate/")
    assert activate.status_code == 200
    assert activate.json()["profile"]["approval_status"] == MemberProfile.ApprovalStatus.APPROVED


# --- Role endpoints ------------------------------------------------------------------


def test_admin_promotes_member_to_co_admin(api_client, admin_user, member_user):
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        f"/api/v1/members/{member_user.id}/role/",
        {"role": User.Role.CO_ADMIN},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["role"] == User.Role.CO_ADMIN


def test_co_admin_cannot_change_roles(api_client, co_admin_user, member_user):
    api_client.force_authenticate(user=co_admin_user)
    response = api_client.post(
        f"/api/v1/members/{member_user.id}/role/",
        {"role": User.Role.CO_ADMIN},
        format="json",
    )

    assert response.status_code == 403


def test_member_cannot_change_roles(api_client, member_user, pending_user):
    api_client.force_authenticate(user=member_user)
    response = api_client.post(
        f"/api/v1/members/{pending_user.id}/role/",
        {"role": User.Role.CO_ADMIN},
        format="json",
    )

    assert response.status_code == 403


def test_admin_cannot_grant_admin_role(api_client, admin_user, member_user):
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        f"/api/v1/members/{member_user.id}/role/",
        {"role": User.Role.ADMIN},
        format="json",
    )

    assert response.status_code == 400


def test_admin_cannot_change_co_admin_role(api_client, admin_user, co_admin_user):
    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        f"/api/v1/members/{co_admin_user.id}/role/",
        {"role": User.Role.CO_ADMIN},
        format="json",
    )

    assert response.status_code == 400


# --- Join request endpoints ----------------------------------------------------------


def test_pending_account_submits_join_request(api_client, pending_user):
    api_client.force_authenticate(user=pending_user)
    response = api_client.post(
        "/api/v1/members/join-requests/",
        {"message": "Please let me join.", "portfolio_url": "https://portfolio.example.com"},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == MemberRequest.Status.PENDING
    assert data["user"]["id"] == str(pending_user.id)


def test_duplicate_join_request_returns_conflict(api_client, pending_user):
    api_client.force_authenticate(user=pending_user)
    api_client.post("/api/v1/members/join-requests/", {}, format="json")

    response = api_client.post("/api/v1/members/join-requests/", {}, format="json")

    assert response.status_code == 409


def test_join_request_list_is_scoped_to_owner(api_client, pending_user, member_user):
    api_client.force_authenticate(user=pending_user)
    api_client.post("/api/v1/members/join-requests/", {"message": "Mine"}, format="json")

    api_client.force_authenticate(user=member_user)
    response = api_client.get("/api/v1/members/join-requests/")

    assert response.status_code == 200
    assert response.json()["results"] == []


def test_join_request_list_shows_all_to_admin(api_client, admin_user, pending_user):
    api_client.force_authenticate(user=pending_user)
    api_client.post("/api/v1/members/join-requests/", {"message": "Mine"}, format="json")

    api_client.force_authenticate(user=admin_user)
    response = api_client.get("/api/v1/members/join-requests/")

    assert response.status_code == 200
    assert response.json()["count"] == 1


def test_owner_withdraws_join_request(api_client, pending_user):
    api_client.force_authenticate(user=pending_user)
    created = api_client.post("/api/v1/members/join-requests/", {}, format="json").json()

    response = api_client.post(f"/api/v1/members/join-requests/{created['id']}/withdraw/")

    assert response.status_code == 200
    assert response.json()["status"] == MemberRequest.Status.WITHDRAWN


def test_co_admin_approves_join_request(api_client, co_admin_user, pending_user):
    api_client.force_authenticate(user=pending_user)
    created = api_client.post("/api/v1/members/join-requests/", {}, format="json").json()

    api_client.force_authenticate(user=co_admin_user)
    response = api_client.post(
        f"/api/v1/members/join-requests/{created['id']}/approve/",
        {"review_notes": "Welcome."},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["status"] == MemberRequest.Status.APPROVED

    approved_user = User.objects.get(pk=pending_user.pk)
    api_client.force_authenticate(user=approved_user)
    assert api_client.get("/api/v1/members/").status_code == 200


def test_admin_rejects_join_request(api_client, admin_user, pending_user):
    api_client.force_authenticate(user=pending_user)
    created = api_client.post("/api/v1/members/join-requests/", {}, format="json").json()

    api_client.force_authenticate(user=admin_user)
    response = api_client.post(
        f"/api/v1/members/join-requests/{created['id']}/reject/",
        {"review_notes": "Incomplete."},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["status"] == MemberRequest.Status.REJECTED


def test_member_cannot_approve_join_request(api_client, member_user, pending_user):
    api_client.force_authenticate(user=pending_user)
    created = api_client.post("/api/v1/members/join-requests/", {}, format="json").json()

    api_client.force_authenticate(user=member_user)
    response = api_client.post(f"/api/v1/members/join-requests/{created['id']}/approve/")

    assert response.status_code == 403


def test_member_cannot_view_another_users_join_request(api_client, pending_user, member_user):
    api_client.force_authenticate(user=pending_user)
    created = api_client.post("/api/v1/members/join-requests/", {}, format="json").json()

    api_client.force_authenticate(user=member_user)
    response = api_client.get(f"/api/v1/members/join-requests/{created['id']}/")

    assert response.status_code == 404
