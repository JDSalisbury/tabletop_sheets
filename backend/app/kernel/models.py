from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class PlayLog(models.Model):
    """One line of a character's play log, for every game.

    A character is (game slug, character_id): no generic FK.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="play_log")
    game = models.SlugField(max_length=40)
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


@receiver(post_delete)
def delete_character_log(sender, instance, **kwargs):
    """A deleted character takes its log along, however it was deleted.

    Every game's model is `Character`, in an app named after its slug.
    """
    if sender._meta.model_name == "character":
        PlayLog.objects.filter(
            game=sender._meta.app_label.replace("_", "-"),
            character_id=instance.pk,
        ).delete()
