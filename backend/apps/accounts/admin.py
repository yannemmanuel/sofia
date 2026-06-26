from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ["username", "last_name", "first_name", "role", "is_active", "is_staff"]
    list_filter = ["role", "is_active", "is_staff"]
    search_fields = ["username", "last_name", "first_name", "matricule"]
    filter_horizontal = UserAdmin.filter_horizontal + ("magasins",)
    fieldsets = UserAdmin.fieldsets + (
        ("Profil SODECI", {"fields": ("role", "matricule", "telephone", "fonction", "magasins")}),
    )
