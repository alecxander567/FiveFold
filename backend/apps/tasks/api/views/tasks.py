"""Task management views."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsApprovedMember
from apps.tasks.api.serializers import (
    TaskAssignSerializer,
    TaskBulkCreateSerializer,
    TaskCommentSerializer,
    TaskCommentWriteSerializer,
    TaskCompletionDeclineSerializer,
    TaskCompletionSerializer,
    TaskCompletionSubmitSerializer,
    TaskCreateSerializer,
    TaskDetailSerializer,
    TaskListSerializer,
    TaskStatusSerializer,
    TaskUpdateSerializer,
)
from apps.tasks.selectors.task_selectors import (
    get_task_comments_queryset,
    get_task_completions_queryset,
    get_tasks_queryset,
)
from apps.tasks.services.comment_service import add_task_comment
from apps.tasks.services.completion_service import (
    approve_task_completion,
    decline_task_completion,
    submit_task_completion,
)
from apps.tasks.services.task_service import (
    assert_can_view_task,
    assign_task,
    create_task,
    create_task_list,
    delete_task,
    get_task,
    get_unseen_assigned_task_count,
    mark_assigned_tasks_seen,
    transition_task_status,
    update_task,
)


def _task_detail(task_id: object) -> TaskDetailSerializer:
    return TaskDetailSerializer(get_task(task_id))


class TaskUnseenCountView(APIView):
    """Count the signed-in member's unseen assigned tasks."""

    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request) -> Response:
        count = get_unseen_assigned_task_count(user=request.user)
        return Response({"count": count})


class TaskMarkSeenView(APIView):
    """Mark the signed-in member's assigned tasks as seen."""

    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request: Request) -> Response:
        updated = mark_assigned_tasks_seen(user=request.user)
        return Response({"updated": updated})


class TaskBulkCreateView(APIView):
    """Create a checklist of tasks and assign them to one member."""

    permission_classes = [IsApprovedMember]

    @extend_schema(
        request=TaskBulkCreateSerializer, responses={201: TaskDetailSerializer(many=True)}
    )
    def post(self, request: Request) -> Response:
        serializer = TaskBulkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tasks = create_task_list(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(TaskDetailSerializer(tasks, many=True).data, status=status.HTTP_201_CREATED)


class TaskListCreateView(generics.ListAPIView):
    """List visible tasks (approved members) and create tasks (managers)."""

    permission_classes = [IsApprovedMember]
    serializer_class = TaskListSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("project", OpenApiTypes.UUID, required=False),
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("priority", OpenApiTypes.STR, required=False),
            OpenApiParameter("assignee", OpenApiTypes.UUID, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of title, created_at, updated_at, due_date, start_date, "
                    "priority, status, position (prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_tasks_queryset(
            user=self.request.user,
            project_id=params.get("project") or None,
            status=params.get("status") or None,
            priority=params.get("priority") or None,
            assignee_id=params.get("assignee") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(request=TaskCreateSerializer, responses={201: TaskDetailSerializer})
    def post(self, request: Request) -> Response:
        serializer = TaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = create_task(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(_task_detail(task.id).data, status=status.HTTP_201_CREATED)


class TaskDetailView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: TaskDetailSerializer})
    def get(self, request: Request, pk) -> Response:
        task = get_task(pk)
        assert_can_view_task(request.user, task)
        return Response(TaskDetailSerializer(task).data)

    @extend_schema(request=TaskUpdateSerializer, responses={200: TaskDetailSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = TaskUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        update_task(
            actor=request.user,
            task_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(_task_detail(pk).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk) -> Response:
        delete_task(actor=request.user, task_id=pk, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskStatusView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=TaskStatusSerializer, responses={200: TaskDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = TaskStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transition_task_status(
            actor=request.user,
            task_id=pk,
            new_status=serializer.validated_data["status"],
            request=request,
        )
        return Response(_task_detail(pk).data)


class TaskAssignView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=TaskAssignSerializer, responses={200: TaskDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = TaskAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assign_task(
            actor=request.user,
            task_id=pk,
            user=serializer.validated_data["user"],
            request=request,
        )
        return Response(_task_detail(pk).data)


class TaskCompletionListCreateView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: TaskCompletionSerializer(many=True)})
    def get(self, request: Request, pk) -> Response:
        task = get_task(pk)
        assert_can_view_task(request.user, task)
        completions = get_task_completions_queryset(task_id=pk)
        return Response(TaskCompletionSerializer(completions, many=True).data)

    @extend_schema(request=TaskCompletionSubmitSerializer, responses={201: TaskDetailSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = TaskCompletionSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submit_task_completion(
            actor=request.user,
            task_id=pk,
            documentation=serializer.validated_data["documentation"],
            request=request,
        )
        return Response(_task_detail(pk).data, status=status.HTTP_201_CREATED)


class TaskCompletionApproveView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=None, responses={200: TaskDetailSerializer})
    def post(self, request: Request, pk, completion_pk) -> Response:
        approve_task_completion(
            actor=request.user,
            task_id=pk,
            completion_id=completion_pk,
            request=request,
        )
        return Response(_task_detail(pk).data)


class TaskCompletionDeclineView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(request=TaskCompletionDeclineSerializer, responses={200: TaskDetailSerializer})
    def post(self, request: Request, pk, completion_pk) -> Response:
        serializer = TaskCompletionDeclineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        decline_task_completion(
            actor=request.user,
            task_id=pk,
            completion_id=completion_pk,
            review_notes=serializer.validated_data["review_notes"],
            request=request,
        )
        return Response(_task_detail(pk).data)


class TaskCommentListCreateView(APIView):
    permission_classes = [IsApprovedMember]

    @extend_schema(responses={200: TaskCommentSerializer(many=True)})
    def get(self, request: Request, pk) -> Response:
        task = get_task(pk)
        assert_can_view_task(request.user, task)
        comments = get_task_comments_queryset(task_id=pk)
        return Response(TaskCommentSerializer(comments, many=True).data)

    @extend_schema(request=TaskCommentWriteSerializer, responses={201: TaskCommentSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = TaskCommentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = add_task_comment(
            actor=request.user,
            task_id=pk,
            body=serializer.validated_data["body"],
            request=request,
        )
        return Response(TaskCommentSerializer(comment).data, status=status.HTTP_201_CREATED)
