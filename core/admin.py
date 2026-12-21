from django.contrib import admin
from .models import Organization , Employee


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ["name", "created_at"]
    search_fields = ["name"]
@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "organization", "is_active"]
    search_fields= ["name", "email"]
    list_filter = ["is_active"]
