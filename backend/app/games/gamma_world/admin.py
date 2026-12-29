from django.contrib import admin
from import_export import resources
from import_export.admin import ImportExportModelAdmin

from .models import Character, Gear, InventoryItem, Origin, Weapon


class OriginResource(resources.ModelResource):

    class Meta:
        model = Origin


class OriginAdmin(ImportExportModelAdmin):
    resource_class = OriginResource


admin.site.register(Origin, OriginAdmin)
admin.site.register(Weapon)
admin.site.register(Gear)
admin.site.register(InventoryItem)
admin.site.register(Character)
