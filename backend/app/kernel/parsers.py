"""Request parsers, and the checks they share with `kernel.serializers`."""
import json

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser

BAD_TEXT = "Text contains an invalid character."
TOO_DEEP = "JSON is nested too deeply."
MAX_DEPTH = 100  # lists and dicts together; a real sheet needs a handful


def json_problem(data):
    """Why decoded JSON must be refused (it would be a 500 later), or None."""
    # depth first, without recursion: everything after this may recurse
    stack = [(data, 1)]
    while stack:
        value, depth = stack.pop()
        if isinstance(value, dict):
            value = value.values()
        elif not isinstance(value, list):
            continue
        if depth > MAX_DEPTH:
            return TOO_DEEP
        stack.extend((v, depth + 1) for v in value)
    # JSON escapes allow half a surrogate pair ("\ud800"), which can't be
    # encoded as UTF-8. This reaches every string, keys included.
    try:
        json.dumps(data, ensure_ascii=False).encode()
    except UnicodeEncodeError:
        return BAD_TEXT


class StrictTextJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        try:
            data = super().parse(stream, media_type, parser_context)
        except RecursionError:  # too deep even for `json.load`
            raise ParseError(TOO_DEEP)
        problem = json_problem(data)
        if problem:
            raise ParseError(problem)
        return data
