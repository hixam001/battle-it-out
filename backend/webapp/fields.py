# SPDX-License-Identifier: AGPL-3.0-only
"""Django field for PostgreSQL JSON documents with legacy escape sequences."""
import json
from functools import partial

from django.db import models
from psycopg.types.json import Json


class LegacyJsonField(models.JSONField):
    def db_type(self, connection):
        return 'json'

    def get_db_prep_value(self, value, connection, prepared=False):
        if not prepared:
            value = self.get_prep_value(value)
        return Json(value, dumps=partial(json.dumps, cls=self.encoder))

    def from_db_value(self, value, expression, connection):
        # psycopg already decodes PostgreSQL json values. Django overrides the
        # loader for jsonb so JSONField can decode those itself.
        return value
