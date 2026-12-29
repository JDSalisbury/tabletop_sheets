from django.contrib import admin

from kernel.models import PlayLog


@admin.register(PlayLog)
class PlayLogAdmin(admin.ModelAdmin):
    list_display = ("created", "game", "character_id", "user", "section", "text")
    list_filter = ("game",)
