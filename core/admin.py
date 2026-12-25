from django.contrib import admin
from .models import Organization , Employee , ConnectedApp , AccessGrant , Membership


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ["name", "created_at"]
    search_fields = ["name"]
@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "organization", "is_active"]
    search_fields= ["name", "email"]
    list_filter = ["is_active"]
@admin.register(ConnectedApp)
class ConnectedAppAdmin  (admin.ModelAdmin):
    list_display = ["name", "provider","owner", "organization", "connected_at"]
    search_fields= ["name"]
    list_filter = ["provider"]
@admin.register(AccessGrant)
class AccessGrantAdmin(admin.ModelAdmin):
    list_display =["scope","app","granted_at"]
    search_fields = ["scope"] 
@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display= ["user", "organization", "role"]
    list_filter = ["role"]
