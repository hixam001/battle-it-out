# SPDX-License-Identifier: AGPL-3.0-only
"""JSON request bodies carry only text that every store can keep and every response can encode (BIO-801).

JSON can spell a NUL or half of a surrogate pair (`"\\ud800"`). PostgreSQL refuses both, and a lone surrogate
that reaches a file store later breaks the response that reads it back. Both are refused before any view sees them.
"""
import re

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser

REFUSAL = 'Text may not contain NUL or unpaired surrogate characters.'
_UNSTORABLE = re.compile('[\x00\ud800-\udfff]')


def storable(value) -> bool:
    """False if any key or string value, however deep, holds a NUL or an unpaired surrogate."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            if _UNSTORABLE.search(item):
                return False
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return True


class SafeJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        try:
            data = super().parse(stream, media_type, parser_context)
        except RecursionError as exc:
            raise ParseError('The JSON is nested too deeply.') from exc
        if not storable(data):
            raise ParseError(REFUSAL)
        return data
