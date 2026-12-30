"""Request parsers."""
import json

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser


class StrictTextJSONParser(JSONParser):
    """JSON escapes allow half a surrogate pair ("\\ud800"), which can't be
    encoded as UTF-8: it would be a 500 at the database or in the response."""

    def parse(self, stream, media_type=None, parser_context=None):
        data = super().parse(stream, media_type, parser_context)
        try:  # reaches every string at any depth, keys included
            json.dumps(data, ensure_ascii=False).encode()
        except UnicodeEncodeError:
            raise ParseError("Text contains an invalid character.")
        return data
