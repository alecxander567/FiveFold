from django.contrib import admin

from apps.finance.models import (
    BudgetRevision,
    Expense,
    ExpenseCategory,
    MemberAllocation,
    Payment,
    ProjectBudget,
)


class BudgetRevisionInline(admin.TabularInline):
    model = BudgetRevision
    extra = 0
    readonly_fields = (
        "revision_number",
        "previous_amount",
        "new_amount",
        "currency",
        "notes",
        "created_by",
        "created_at",
    )
    can_delete = False


@admin.register(ProjectBudget)
class ProjectBudgetAdmin(admin.ModelAdmin):
    list_display = ("project", "approved_amount", "currency", "approved_by", "approved_at")
    search_fields = ("project__name",)
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [BudgetRevisionInline]


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "is_recurring")
    list_filter = ("is_active", "is_recurring")
    search_fields = ("name", "code")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = (
        "description",
        "project",
        "category",
        "amount",
        "currency",
        "status",
        "incurred_on",
    )
    list_filter = ("status", "category")
    search_fields = ("description", "vendor", "reference", "project__name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("project", "client", "amount", "currency", "status", "received_on")
    list_filter = ("status",)
    search_fields = ("reference", "method", "project__name", "client__name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(MemberAllocation)
class MemberAllocationAdmin(admin.ModelAdmin):
    list_display = (
        "project",
        "user",
        "basis",
        "basis_value",
        "allocated_amount",
        "currency",
        "status",
    )
    list_filter = ("status", "basis")
    search_fields = ("project__name", "user__email", "description")
    readonly_fields = ("id", "created_at", "updated_at")
