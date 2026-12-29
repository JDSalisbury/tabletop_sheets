from django.conf import settings
from django.db import models


class PlayLog(models.Model):
    """One line of a character's play log, for every game.

    A character is (game slug, character_id): no generic FK.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="play_log")
    game = models.SlugField(max_length=40, db_index=False)
    character_id = models.IntegerField()
    section = models.CharField(max_length=40, blank=True, default="")
    text = models.TextField()
    kind = models.CharField(max_length=20, blank=True, default="")
    data = models.JSONField(default=dict, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created", "-id")
        indexes = [models.Index(fields=["game", "character_id"])]

    def __str__(self):
        return f"{self.game} {self.character_id}: {self.text[:60]}"
