"""Project management views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole, IsApprovedMember
from apps.projects.api.serializers import (
    MilestoneSerializer,
    MilestoneWriteSerializer,
    ProjectActivitySerializer,
    ProjectDetailSerializer,
    ProjectListSerializer,
    ProjectMemberSerializer,
    ProjectMemberWriteSerializer,
    ProjectStatusSerializer,
    ProjectWriteSerializer,
)
from apps.projects.selectors.project_selectors import (
    get_milestones_queryset,
    get_project_activity_queryset,
    get_project_members_queryset,
    get_projects_queryset,
)
from apps.projects.services.project_service import (
    add_project_member,
    archive_project,
    assert_can_view_project,
    create_milestone,
    create_project,
    delete_milestone,
    get_project,
    remove_project_member,
    restore_project,
    transition_project_status,
    update_milestone,
    update_project,
)


def _project_detail(project_id: object) -> ProjectDetailSerializer:
    return ProjectDetailSerializer(get_project(project_id))


class ProjectListCreateView(generics.ListAPIView):
    """List visible projects (approved members) and create projects (admin roles)."""

    serializer_class = ProjectListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminOrCoAdminRole()]
        return [IsApprovedMember()]

    @extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("priority", OpenApiTypes.STR, required=False),
            OpenApiParameter("client", OpenApiTypes.UUID, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of name, created_at, updated_at, status, priority, "
                    "target_end_date (prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_projects_queryset(
            user=self.request.user,
            status=params.get("status") or None,
            priority=params.get("priority") or None,
            client_id=params.get("client") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(request=ProjectWriteSerializer, responses={201: ProjectDetailSerializer})
    def post(self, request: Request) -> Response:
        serializer = ProjectWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = create_project(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(_project_detail(project.id).data, status=status.HTTP_201_CREATED)


class ProjectDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: ProjectDetailSerializer})
    def get(self, request: Request, pk) -> Response:
        project = get_project(pk)
        assert_can_view_project(request.user, project)
        return Response(ProjectDetailSerializer(project).data)

    @extend_schema(request=ProjectWriteSerializer, responses={200: ProjectDetailSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = ProjectWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("client", None)
        update_project(
            actor=request.user,
            project_id=pk,
            data=data,
            request=request,
        )
        return Response(_project_detail(pk).data)


class ProjectStatusView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=ProjectStatusSerializer, responses={200: ProjectDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ProjectStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transition_project_status(
            actor=request.user,
            project_id=pk,
            new_status=serializer.validated_data["status"],
            request=request,
        )
        return Response(_project_detail(pk).data)


class ProjectArchiveView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: ProjectDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        archive_project(actor=request.user, project_id=pk, request=request)
        return Response(_project_detail(pk).data)


class ProjectRestoreView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: ProjectDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        restore_project(actor=request.user, project_id=pk, request=request)
        return Response(_project_detail(pk).data)


class ProjectMemberListCreateView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: ProjectMemberSerializer(many=True)})
    def get(self, request: Request, pk) -> Response:
        project = get_project(pk)
        assert_can_view_project(request.user, project)
        members = get_project_members_queryset(project_id=pk).filter(left_at__isnull=True)
        return Response(ProjectMemberSerializer(members, many=True).data)

    @extend_schema(request=ProjectMemberWriteSerializer, responses={201: ProjectMemberSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ProjectMemberWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = add_project_member(
            actor=request.user,
            project_id=pk,
            user=serializer.validated_data["user"],
            project_role=serializer.validated_data.get("project_role", "member"),
            request=request,
        )
        membership = get_project_members_queryset(project_id=pk).filter(pk=membership.pk).first()
        return Response(
            ProjectMemberSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectMemberDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk, user_pk) -> Response:
        remove_project_member(
            actor=request.user,
            project_id=pk,
            user_id=user_pk,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MilestoneListCreateView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: MilestoneSerializer(many=True)})
    def get(self, request: Request, pk) -> Response:
        project = get_project(pk)
        assert_can_view_project(request.user, project)
        milestones = get_milestones_queryset(project_id=pk)
        return Response(MilestoneSerializer(milestones, many=True).data)

    @extend_schema(request=MilestoneWriteSerializer, responses={201: MilestoneSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = MilestoneWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if "title" not in serializer.validated_data:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"title": ["This field is required."]})
        milestone = create_milestone(
            actor=request.user,
            project_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(MilestoneSerializer(milestone).data, status=status.HTTP_201_CREATED)


class MilestoneDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=MilestoneWriteSerializer, responses={200: MilestoneSerializer})
    def patch(self, request: Request, pk, milestone_pk) -> Response:
        serializer = MilestoneWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        milestone = update_milestone(
            actor=request.user,
            project_id=pk,
            milestone_id=milestone_pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(MilestoneSerializer(milestone).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk, milestone_pk) -> Response:
        delete_milestone(
            actor=request.user,
            project_id=pk,
            milestone_id=milestone_pk,
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectActivityListView(generics.ListAPIView):
    permission_classes = [IsApprovedMember]
    serializer_class = ProjectActivitySerializer

    def get_queryset(self):
        project = get_project(self.kwargs["pk"])
        assert_can_view_project(self.request.user, project)
        return get_project_activity_queryset(project_id=self.kwargs["pk"])
