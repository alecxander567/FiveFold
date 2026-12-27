"""Finance management views (Administrator and Co-Administrator only)."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.permissions import IsAdminOrCoAdminRole
from apps.finance.api.serializers import (
    AllocationApproveSerializer,
    AllocationCreateSerializer,
    AllocationSerializer,
    AllocationUpdateSerializer,
    BudgetSerializer,
    BudgetWriteSerializer,
    ExpenseCategorySerializer,
    ExpenseCategoryUpdateSerializer,
    ExpenseCategoryWriteSerializer,
    ExpenseSerializer,
    ExpenseUpdateSerializer,
    ExpenseWriteSerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
    PaymentStatusSerializer,
    PaymentUpdateSerializer,
    ReasonSerializer,
)
from apps.finance.selectors.finance_selectors import (
    get_allocations_queryset,
    get_expense_categories_queryset,
    get_expenses_queryset,
    get_payments_queryset,
    get_project_finance_totals,
)
from apps.finance.services.allocation_service import (
    approve_allocation,
    cancel_allocation,
    create_allocation,
    get_allocation,
    mark_allocation_paid,
    update_allocation,
)
from apps.finance.services.budget_service import get_project_budget, set_project_budget
from apps.finance.services.category_service import (
    create_expense_category,
    get_expense_category,
    update_expense_category,
)
from apps.finance.services.expense_service import (
    approve_expense,
    create_expense,
    get_expense,
    reject_expense,
    update_expense,
    void_expense,
)
from apps.finance.services.finance_policy import get_project_for_finance
from apps.finance.services.payment_service import (
    change_payment_status,
    create_payment,
    get_payment,
    update_payment,
)


class FinanceProjectSummaryView(APIView):
    """Finance totals and balances for one project."""

    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request: Request, project_pk) -> Response:
        project = get_project_for_finance(project_pk)
        totals = get_project_finance_totals(project)
        budget = totals["budget"]
        return Response(
            {
                "project": str(project.id),
                "project_name": project.name,
                "currency": totals["currency"],
                "budget": BudgetSerializer(budget).data if budget is not None else None,
                "distributable_pool": totals["distributable_pool"],
                "outstanding_balance": totals["outstanding_balance"],
                "expenses": {
                    "approved_total": totals["approved_expenses_total"],
                    "by_status": totals["expenses_by_status"],
                },
                "payments": {
                    "received_total": totals["received_payments_total"],
                    "by_status": totals["payments_by_status"],
                },
                "allocations": {
                    "committed_total": totals["committed_allocations_total"],
                    "approved_percentage": totals["approved_percentage"],
                    "remaining_pool": totals["remaining_pool"],
                    "by_status": totals["allocations_by_status"],
                },
            }
        )


class FinanceProjectBudgetView(APIView):
    """Read or set/revise the approved budget for one project."""

    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: BudgetSerializer})
    def get(self, request: Request, project_pk) -> Response:
        budget = get_project_budget(project_pk)
        return Response(BudgetSerializer(budget).data)

    @extend_schema(request=BudgetWriteSerializer, responses={200: BudgetSerializer})
    def put(self, request: Request, project_pk) -> Response:
        serializer = BudgetWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        budget = set_project_budget(
            actor=request.user,
            project_id=project_pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(BudgetSerializer(budget).data)


class ExpenseCategoryListCreateView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(
        parameters=[OpenApiParameter("is_active", OpenApiTypes.BOOL, required=False)],
        responses={200: ExpenseCategorySerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        raw_active = request.query_params.get("is_active")
        active_filter = None
        if raw_active is not None:
            active_filter = str(raw_active).lower() in {"1", "true", "yes"}
        categories = get_expense_categories_queryset(is_active=active_filter)
        return Response(ExpenseCategorySerializer(categories, many=True).data)

    @extend_schema(
        request=ExpenseCategoryWriteSerializer, responses={201: ExpenseCategorySerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = ExpenseCategoryWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = create_expense_category(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(
            ExpenseCategorySerializer(category).data,
            status=status.HTTP_201_CREATED,
        )


class ExpenseCategoryDetailView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: ExpenseCategorySerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(ExpenseCategorySerializer(get_expense_category(pk)).data)

    @extend_schema(
        request=ExpenseCategoryUpdateSerializer,
        responses={200: ExpenseCategorySerializer},
    )
    def patch(self, request: Request, pk) -> Response:
        serializer = ExpenseCategoryUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        category = update_expense_category(
            actor=request.user,
            category_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(ExpenseCategorySerializer(category).data)


class ExpenseListCreateView(generics.ListAPIView):
    permission_classes = [IsAdminOrCoAdminRole]
    serializer_class = ExpenseSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("project", OpenApiTypes.UUID, required=False),
            OpenApiParameter("category", OpenApiTypes.UUID, required=False),
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of created_at, updated_at, incurred_on, amount, status "
                    "(prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_expenses_queryset(
            project_id=params.get("project") or None,
            category_id=params.get("category") or None,
            status=params.get("status") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(request=ExpenseWriteSerializer, responses={201: ExpenseSerializer})
    def post(self, request: Request) -> Response:
        serializer = ExpenseWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expense = create_expense(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(ExpenseSerializer(expense).data, status=status.HTTP_201_CREATED)


class ExpenseDetailView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: ExpenseSerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(ExpenseSerializer(get_expense(pk)).data)

    @extend_schema(request=ExpenseUpdateSerializer, responses={200: ExpenseSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = ExpenseUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        expense = update_expense(
            actor=request.user,
            expense_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(ExpenseSerializer(expense).data)


class ExpenseApproveView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: ExpenseSerializer})
    def post(self, request: Request, pk) -> Response:
        expense = approve_expense(actor=request.user, expense_id=pk, request=request)
        return Response(ExpenseSerializer(expense).data)


class ExpenseRejectView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=ReasonSerializer, responses={200: ExpenseSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expense = reject_expense(
            actor=request.user,
            expense_id=pk,
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(ExpenseSerializer(expense).data)


class ExpenseVoidView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=ReasonSerializer, responses={200: ExpenseSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expense = void_expense(
            actor=request.user,
            expense_id=pk,
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(ExpenseSerializer(expense).data)


class PaymentListCreateView(generics.ListAPIView):
    permission_classes = [IsAdminOrCoAdminRole]
    serializer_class = PaymentSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("project", OpenApiTypes.UUID, required=False),
            OpenApiParameter("client", OpenApiTypes.UUID, required=False),
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of created_at, updated_at, received_on, amount, status "
                    "(prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_payments_queryset(
            project_id=params.get("project") or None,
            client_id=params.get("client") or None,
            status=params.get("status") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(request=PaymentCreateSerializer, responses={201: PaymentSerializer})
    def post(self, request: Request) -> Response:
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = create_payment(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentDetailView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: PaymentSerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(PaymentSerializer(get_payment(pk)).data)

    @extend_schema(request=PaymentUpdateSerializer, responses={200: PaymentSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = PaymentUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        payment = update_payment(
            actor=request.user,
            payment_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(PaymentSerializer(payment).data)


class PaymentStatusView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=PaymentStatusSerializer, responses={200: PaymentSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = PaymentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = change_payment_status(
            actor=request.user,
            payment_id=pk,
            new_status=serializer.validated_data["status"],
            request=request,
        )
        return Response(PaymentSerializer(payment).data)


class AllocationListCreateView(generics.ListAPIView):
    permission_classes = [IsAdminOrCoAdminRole]
    serializer_class = AllocationSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("project", OpenApiTypes.UUID, required=False),
            OpenApiParameter("user", OpenApiTypes.UUID, required=False),
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("search", OpenApiTypes.STR, required=False),
            OpenApiParameter(
                "ordering",
                OpenApiTypes.STR,
                required=False,
                description=(
                    "One of created_at, updated_at, allocated_amount, status "
                    "(prefix with '-' to descend)."
                ),
            ),
        ]
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        params = self.request.query_params
        return get_allocations_queryset(
            project_id=params.get("project") or None,
            user_id=params.get("user") or None,
            status=params.get("status") or None,
            search=params.get("search") or None,
            ordering=params.get("ordering") or None,
        )

    @extend_schema(request=AllocationCreateSerializer, responses={201: AllocationSerializer})
    def post(self, request: Request) -> Response:
        serializer = AllocationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        allocation = create_allocation(
            actor=request.user,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(AllocationSerializer(allocation).data, status=status.HTTP_201_CREATED)


class AllocationDetailView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(responses={200: AllocationSerializer})
    def get(self, request: Request, pk) -> Response:
        return Response(AllocationSerializer(get_allocation(pk)).data)

    @extend_schema(request=AllocationUpdateSerializer, responses={200: AllocationSerializer})
    def patch(self, request: Request, pk) -> Response:
        serializer = AllocationUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        allocation = update_allocation(
            actor=request.user,
            allocation_id=pk,
            data=dict(serializer.validated_data),
            request=request,
        )
        return Response(AllocationSerializer(allocation).data)


class AllocationApproveView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=AllocationApproveSerializer, responses={200: AllocationSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = AllocationApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        allocation = approve_allocation(
            actor=request.user,
            allocation_id=pk,
            allow_over_allocation=serializer.validated_data.get("allow_over_allocation", False),
            exception_reason=serializer.validated_data.get("exception_reason", ""),
            request=request,
        )
        return Response(AllocationSerializer(allocation).data)


class AllocationMarkPaidView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=None, responses={200: AllocationSerializer})
    def post(self, request: Request, pk) -> Response:
        allocation = mark_allocation_paid(
            actor=request.user,
            allocation_id=pk,
            request=request,
        )
        return Response(AllocationSerializer(allocation).data)


class AllocationCancelView(APIView):
    permission_classes = [IsAdminOrCoAdminRole]

    @extend_schema(request=ReasonSerializer, responses={200: AllocationSerializer})
    def post(self, request: Request, pk) -> Response:
        serializer = ReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        allocation = cancel_allocation(
            actor=request.user,
            allocation_id=pk,
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(AllocationSerializer(allocation).data)
