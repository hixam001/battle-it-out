# SPDX-License-Identifier: AGPL-3.0-only
"""Hand a private message to an operator-supplied sender. No email provider is chosen here."""
import logging
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)
_queue = ThreadPoolExecutor(max_workers=2, thread_name_prefix='bio-delivery')


def later(sender, **message):
    """Hand over after the caller has answered, so response time does not say whether there was anything to send
    (SEC-010). A message still queued when the process stops is lost; the person asks again."""
    if settings.BIO_BACKGROUND_DELIVERY:
        _queue.submit(hand_over, sender, **message)
    else:
        hand_over(sender, **message)


def hand_over(sender, **message):
    """Call the dotted-path `sender`. Returns `sent` or `failed`; the log never carries the message."""
    try:
        import_string(sender)(**message)
    except Exception as exc:  # a provider failure must not undo the change that produced the message
        logger.error('Private message delivery failed: %s', type(exc).__name__)
        return 'failed'
    return 'sent'
