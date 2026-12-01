# SPDX-License-Identifier: AGPL-3.0-only
"""The `limit` and `offset` list form the API uses (BIO-404, CN-154)."""
import re

from rest_framework.exceptions import ValidationError

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


def number(query, key, default, minimum, maximum):
    value = query.get(key, str(default))
    if not re.fullmatch(r'[0-9]{1,10}', value) or not minimum <= int(value) <= maximum:
        raise ValidationError(f'{key} must be a whole number from {minimum} to {maximum}.')
    return int(value)


def window(request):
    """`(limit, offset)` of a list read that takes no other query parameter."""
    query = request.query_params
    if set(query) - {'limit', 'offset'} or any(len(query.getlist(key)) != 1 for key in query):
        raise ValidationError('Unsupported or repeated list query parameters.')
    return number(query, 'limit', DEFAULT_LIMIT, 1, MAX_LIMIT), number(query, 'offset', 0, 0, 2_147_483_647)


def page(rows, limit, offset):
    """Slice an ordered query: one extra row tells whether another page exists."""
    found = list(rows[offset:offset + limit + 1])
    return found[:limit], offset + limit if len(found) > limit else None
