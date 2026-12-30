from django.db import models
from rest_framework import serializers

from kernel.models import PlayLog
from kernel.parsers import BAD_TEXT, has_bad_text


class _JSONField(serializers.JSONField):
    """A form or multipart body sends JSON as a string, decoded here, after
    the parser has had its look."""

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if has_bad_text(value):
            raise serializers.ValidationError(BAD_TEXT)
        return value


class ModelSerializer(serializers.ModelSerializer):
    """Base for a serializer that writes a model's JSONField."""
    serializer_field_mapping = {
        **serializers.ModelSerializer.serializer_field_mapping,
        models.JSONField: _JSONField,
    }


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
