"""Commands: the server rolls, applies and logs one action on a saved character.

Every command is declared the same way, in three parts:

1. `games/<game>/serializers.py`: a Serializer for the body. It bounds every
   number and choice, so nothing a client sends can make the server roll or
   count without limit.
2. `games/<game>/services.py`: a handler
       def name(character, dice, **validated_input):
           return result, patch, entry
   It calls the game's domain (rules are never written again here) and saves
   nothing itself. `result` is what the client is told, `patch` the character
   fields to change ({} for none), `entry` the log line: {"text", and
   optionally "section", "kind", "data"}, or None to log
   nothing (the reply's "log" is then null). `data` is server-only, so a later
   command may trust it. To refuse, raise ValidationError.
3. `games/<game>/views.py`: an action on the character viewset
       @action(detail=True, methods=["post"])
       def names(self, request, **kwargs):
           character = self.get_object()   # first: another user's is a 404
           data = _validated(serializers.NameSerializer, request)
           return commands.run(self, character, partial(services.name, **data))

Tests replay dice by patching `kernel.commands.Dice`.
"""
from django.db import transaction
from rest_framework.response import Response

from kernel.domain.dice import Dice
from kernel.models import PlayLog
from kernel.serializers import PlayLogSerializer


def run(view, character, fn):
    """Call `fn(character, dice)` on the locked row, save its patch through the
    viewset's serializer and write its log entry, if any, all or nothing."""
    dice = Dice()
    with transaction.atomic():
        character = view.get_queryset().select_for_update().get(pk=character.pk)
        result, patch, entry = fn(character, dice)
        serializer = view.get_serializer(character, data=patch, partial=True)
        if not serializer.is_valid():  # the handler's bug, not the client's: a 500
            raise RuntimeError(f"bad command patch: {serializer.errors}")
        if patch:
            serializer.save()
        row = entry and PlayLog.objects.create(
            user=view.request.user, game=view.game, character_id=character.pk, **entry)
        return Response({"result": result, "dice": dice.rolled,
                         "character": serializer.data,
                         "log": row and PlayLogSerializer(row).data})
