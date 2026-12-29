from rest_framework import serializers

from kernel.models import PlayLog


class PlayLogSerializer(serializers.ModelSerializer):
    """A log entry. A client's plain entry is section, text and kind; `data`
    is what a command recorded, so only the server writes it."""
    text = serializers.CharField(max_length=2000)

    class Meta:
        model = PlayLog
        fields = ("id", "section", "text", "kind", "data", "created")
        read_only_fields = ("data",)


class LogQuerySerializer(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=200, default=30)
