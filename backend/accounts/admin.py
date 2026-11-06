
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Department, Organization, User

@admin.register(User)
class HelpDeskUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Helpdesk", {"fields": ("organization", "department", "role")}),)

admin.site.register(Organization)
admin.site.register(Department)

