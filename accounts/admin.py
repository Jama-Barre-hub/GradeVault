from django import forms
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm
from django.contrib.auth.models import Group
from django.utils.translation import gettext_lazy as _

from schools.admin_scoping import InstitutionScopedAdmin

from .models import StudentProfile, TeacherProfile, User

admin.site.unregister(Group)


@admin.register(Group)
class OperatorGroupAdmin(GroupAdmin):
    """Only deployment operators can manage groups that grant permissions."""

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(StudentProfile)
class StudentProfileAdmin(InstitutionScopedAdmin):
    institution_lookup = "institution"
    related_scoping = {"user": "institution", "institution": "pk"}
    list_display = (
        "full_name",
        "student_username",
        "admission_number",
        "current_class",
        "institution",
        "is_active",
    )
    list_filter = ("institution", "is_active")
    search_fields = (
        "user__username",
        "user__first_name",
        "user__last_name",
        "admission_number",
    )
    autocomplete_fields = ("user",)

    @admin.display(description=_("username"), ordering="user__username")
    def student_username(self, obj):
        return obj.user.username

    @admin.display(description=_("current class"))
    def current_class(self, obj):
        enrollment = obj.current_enrollment()
        return enrollment.classroom.name if enrollment else "—"


@admin.register(TeacherProfile)
class TeacherProfileAdmin(InstitutionScopedAdmin):
    institution_lookup = "institution"
    related_scoping = {"user": "institution", "institution": "pk"}
    list_display = ("full_name", "staff_number", "institution", "is_active")
    list_filter = ("institution", "is_active")
    search_fields = ("user__username", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)


class SchoolUserCreationForm(AdminUserCreationForm):
    role = forms.ChoiceField(
        label=_("Role"),
        choices=[(User.Role.TEACHER, _("Teacher")), (User.Role.STUDENT, _("Student"))],
    )


@admin.register(User)
class UserAdmin(InstitutionScopedAdmin, BaseUserAdmin):
    """Keep system permissions with the deployment operator."""

    institution_lookup = "institution"

    list_display = ("username", "get_full_name", "role", "is_active", "is_staff")
    list_filter = ("role", "institution", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "first_name", "last_name", "email")

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        (_("Personal info"), {"fields": ("first_name", "last_name", "email")}),
        (_("Role"), {"fields": ("role", "institution")}),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (_("Important dates"), {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "role", "institution", "password1", "password2"),
            },
        ),
    )

    school_add_fields = (
        "username",
        "role",
        "first_name",
        "last_name",
        "email",
        "password1",
        "password2",
    )
    school_change_fields = ("username", "first_name", "last_name", "email", "is_active")

    def _is_school_admin(self, request):
        user = request.user
        return user.is_staff and user.is_admin and user.institution_id is not None

    def has_add_permission(self, request):
        return (
            request.user.is_superuser or self._is_school_admin(request)
        ) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        if not super().has_change_permission(request, obj):
            return False
        if request.user.is_superuser:
            return True
        return self._is_school_admin(request) and (
            obj is None
            or (
                obj.institution_id == request.user.institution_id
                and obj.role in {User.Role.TEACHER, User.Role.STUDENT}
                and not obj.is_staff
                and not obj.is_superuser
            )
        )

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return super().get_fieldsets(request, obj)
        if obj is None:
            return [(None, {"fields": self.school_add_fields})]
        fields = self.school_change_fields
        if self.has_change_permission(request, obj):
            fields += ("password",)
        return [(None, {"fields": fields})]

    def get_form(self, request, obj=None, **kwargs):
        if obj is None and not request.user.is_superuser:
            kwargs["form"] = SchoolUserCreationForm
        return super().get_form(request, obj, **kwargs)

    def save_model(self, request, obj, form, change):
        if request.user.is_superuser:
            super().save_model(request, obj, form, change)
        elif change:
            obj.save(update_fields=self.school_change_fields)
        else:
            obj.institution_id = request.user.institution_id
            super().save_model(request, obj, form, change)

    @admin.display(description=_("name"), ordering="last_name")
    def get_full_name(self, obj):
        return obj.get_full_name() or "—"
