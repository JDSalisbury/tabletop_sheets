from rest_framework import serializers

from games.mork_borg.models import Character


class CharacterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Character
        fields = "__all__"
        read_only_fields = ["id", "user"]
