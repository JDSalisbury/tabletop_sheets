from django.contrib import admin
from .models import(
    User,
    GammaCharacterSheet,
    InventoryItem,
    Gear,
    Weapon,
)

from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext as _
from core import models
# Register your models here.


class UserAdmin(BaseUserAdmin):

    ordering = ['id']
    list_display = ['email', 'name']
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        (_('Personal Info'), {'fields': ('name',)}),
        (
            _('Permissions'),
            {'fields': ('is_active', 'is_staff', 'is_superuser',)}
        ),
        (_('Important dates'), {'fields': ('last_login',)}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2'),
        }),
    )


admin.site.register(Weapon)
admin.site.register(Gear)
admin.site.register(InventoryItem)
admin.site.register(GammaCharacterSheet)
admin.site.register(User, UserAdmin)

# Register your models here.
