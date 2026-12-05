# SPDX-License-Identifier: AGPL-3.0-only
"""Render Django diagnostics without copying requests or exception text to service logs."""
import logging
import re


class DjangoServiceFormatter(logging.Formatter):
    def format(self, record):
        fields = [self.formatTime(record), record.levelname, record.name]
        status = getattr(record, 'status_code', None)
        if type(status) is int and 100 <= status <= 599:
            fields.append(f'status={status}')
        request_id = getattr(getattr(record, 'request', None), 'request_id', None)
        if isinstance(request_id, str) and re.fullmatch(r'req_[0-9a-f]{32}', request_id):
            fields.append(f'request_id={request_id}')
        if record.exc_info and record.exc_info[0] is not None:
            exception_type = record.exc_info[0].__name__
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}', exception_type):
                fields.append(f'exception={exception_type}')
        return ' '.join(fields)
