from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from .models import (
    Branch, Course, Staff, Group, Student, 
    Payment, Attendance, Library, News, LessonReschedule,
    Homework, HomeworkSubmission, VideoLesson, Exam, ExamResult,
    StaffMonthlySalary, StaffSalaryBreakdown, Notification
)

def is_superadmin_or_admin(user):
    return user.is_active and user.is_staff and user.role in [1, 2]


def is_superadmin(user):
    return user.is_active and user.is_staff and user.role == 1


def get_admin_branches(user):
    staff = Staff.objects.filter(user=user).first()
    if staff:
        return staff.branches.all()
    return Branch.objects.all()


class AdminRoleAccessMixin:
    def has_module_permission(self, request):
        return is_superadmin_or_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)

    def has_add_permission(self, request):
        return is_superadmin_or_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)


class BranchScopedAdminMixin(AdminRoleAccessMixin):
    branch_lookup = None

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.role != 2 or not self.branch_lookup:
            return queryset
        return queryset.filter(**{f"{self.branch_lookup}__in": get_admin_branches(request.user)})


class SuperAdminOnlyMixin:
    def has_module_permission(self, request):
        return is_superadmin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_superadmin(request.user)

    def has_add_permission(self, request):
        return is_superadmin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_superadmin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_superadmin(request.user)


class StudentInline(TabularInline):
    model = Student
    extra = 0

    def has_view_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)

    def has_add_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_superadmin_or_admin(request.user)

@admin.register(Branch)
class BranchAdmin(AdminRoleAccessMixin, ModelAdmin):
    list_display = ('name', 'phone', 'address')
    search_fields = ('name', 'phone')
    icon = "home_pin"

@admin.register(Course)
class CourseAdmin(AdminRoleAccessMixin, ModelAdmin):
    list_display = ('name', 'duration_month', 'price')
    search_fields = ('name',)
    icon = "auto_stories"

@admin.register(Staff)
class StaffAdmin(SuperAdminOnlyMixin, ModelAdmin):
    list_display = ('user', 'course', 'salary_type', 'salary_percentage', 'fixed_salary')
    list_filter = ('salary_type', 'course')
    search_fields = ('user__first_name', 'user__last_name', 'user__email')
    icon = "badge"

@admin.register(Group)
class GroupAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'branch'
    list_display = ('name', 'branch', 'course', 'teacher', 'start_time', 'end_time')
    list_filter = ('branch', 'course', 'teacher')
    inlines = [StudentInline]
    icon = "groups"

@admin.register(Student)
class StudentAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('first_name', 'last_name', 'phone', 'group', 'payment_status')
    list_filter = ('payment_status', 'group__branch', 'group')
    search_fields = ('first_name', 'last_name', 'phone', 'pnfl')
    icon = "person"

@admin.register(Payment)
class PaymentAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'student__group__branch'
    list_display = ('student', 'amount', 'debt', 'status', 'paid_at')
    list_filter = ('status', 'paid_at')
    icon = "payments"

@admin.register(Attendance)
class AttendanceAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('student', 'group', 'date', 'status', 'excuse_reason')
    list_filter = ('date', 'group', 'status')
    search_fields = ('student__first_name', 'student__last_name')
    icon = "rule"

@admin.register(Library)
class LibraryAdmin(AdminRoleAccessMixin, ModelAdmin):
    list_display = ('title', 'course')
    icon = "local_library"

@admin.register(News)
class NewsAdmin(AdminRoleAccessMixin, ModelAdmin):
    list_display = ('title', 'created_at')
    icon = "newspaper"

@admin.register(LessonReschedule)
class LessonRescheduleAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('group', 'original_date', 'new_date', 'status')
    icon = "event_repeat"

@admin.register(Homework)
class HomeworkAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('title', 'group', 'deadline')
    icon = "home_work"

@admin.register(HomeworkSubmission)
class HomeworkSubmissionAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'student__group__branch'
    list_display = ('student', 'homework', 'score', 'submitted_at')
    icon = "send"

@admin.register(VideoLesson)
class VideoLessonAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('title', 'group', 'created_at')
    icon = "video_library"

@admin.register(Exam)
class ExamAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('title', 'group', 'deadline', 'max_score')
    icon = "quiz"

@admin.register(ExamResult)
class ExamResultAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'student__group__branch'
    list_display = ('student', 'exam', 'score', 'submitted_at')
    icon = "grading"

class StaffSalaryBreakdownInline(TabularInline):
    model = StaffSalaryBreakdown
    extra = 0
    readonly_fields = ('student', 'absences', 'payments_amount', 'salary_share', 'status')

@admin.register(StaffMonthlySalary)
class StaffMonthlySalaryAdmin(AdminRoleAccessMixin, ModelAdmin):
    list_display = ('staff_member', 'year', 'month', 'total_students', 'total_payments', 'calculated_salary', 'status')
    list_filter = ('year', 'month', 'status')
    search_fields = ('staff_member__first_name', 'staff_member__last_name', 'staff_member__email')
    inlines = [StaffSalaryBreakdownInline]
    icon = "payments"

@admin.register(StaffSalaryBreakdown)
class StaffSalaryBreakdownAdmin(AdminRoleAccessMixin, ModelAdmin):
    list_display = ('monthly_salary', 'student', 'absences', 'payments_amount', 'salary_share', 'status')
    list_filter = ('status', 'monthly_salary__year', 'monthly_salary__month')
    icon = "analytics"

@admin.register(Notification)
class NotificationAdmin(BranchScopedAdminMixin, ModelAdmin):
    branch_lookup = 'group__branch'
    list_display = ('group', 'title', 'message', 'created_at')
    list_filter = ('group', 'created_at')
    search_fields = ('title', 'message')
    icon = "notifications"
