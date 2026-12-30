"""Request parsers, and the check they share with `kernel.serializers`."""
import json

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser

BAD_TEXT = "Text contains an invalid character."


def has_bad_text(data):
    """JSON escapes allow half a surrogate pair ("\\ud800"), which can't be
    encoded as UTF-8: it would be a 500 at the database or in the response."""
    try:  # reaches every string at any depth, keys included
        json.dumps(data, ensure_ascii=False).encode()
    except UnicodeEncodeError:
        return True
    return False


class StrictTextJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        data = super().parse(stream, media_type, parser_context)
        if has_bad_text(data):
            raise ParseError(BAD_TEXT)
        return data
