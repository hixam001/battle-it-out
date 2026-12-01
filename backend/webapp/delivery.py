# SPDX-License-Identifier: AGPL-3.0-only
"""Hand a private message to an operator-supplied sender. No email provider is chosen here."""
import logging

from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


def hand_over(sender, **message):
    """Call the dotted-path `sender`. Returns `sent` or `failed`; the log never carries the message."""
    try:
        import_string(sender)(**message)
    except Exception as exc:  # a provider failure must not undo the change that produced the message
        logger.error('Private message delivery failed: %s', type(exc).__name__)
        return 'failed'
    return 'sent'
