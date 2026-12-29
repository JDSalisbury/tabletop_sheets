from django.contrib import admin
from import_export import resources
from import_export.admin import ImportExportModelAdmin

from .models import Origin


class OriginResource(resources.ModelResource):

    class Meta:
        model = Origin


class OriginAdmin(ImportExportModelAdmin):
    resource_class = OriginResource


admin.site.register(Origin, OriginAdmin)
