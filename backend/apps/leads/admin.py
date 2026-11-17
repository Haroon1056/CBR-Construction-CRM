"""Django admin is superuser-only; company employees must use tenant-scoped APIs."""
from django.contrib import admin
from .models import Lead, LeadActivity, LeadNote, LeadTask


class SuperuserOnlyAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return bool(request.user.is_active and request.user.is_superuser)
    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)
    def has_add_permission(self, request):
        return self.has_module_permission(request)
    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)
    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)


@admin.register(Lead)
class LeadAdmin(SuperuserOnlyAdmin):
    list_display = ("first_name", "last_name", "organization", "status", "priority", "created_at")
    list_filter = ("status", "priority", "source", "archived_at")
    search_fields = ("first_name", "last_name", "phone", "email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(LeadActivity)
class LeadActivityAdmin(SuperuserOnlyAdmin):
    list_display = ("lead", "actor", "event_type", "created_at")
    readonly_fields = ("id", "lead", "actor", "event_type", "summary", "changes", "created_at")
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LeadNote)
class LeadNoteAdmin(SuperuserOnlyAdmin):
    list_display = ("lead", "author", "created_at")


@admin.register(LeadTask)
class LeadTaskAdmin(SuperuserOnlyAdmin):
    list_display = ("lead", "title", "status", "created_at")
