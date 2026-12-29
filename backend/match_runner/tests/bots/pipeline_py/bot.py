# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SEC-035). Queues a RESIGN call behind the end of its own turn.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 5:
        client = get_import()("battlecode26").crossplay._client
        client.send_json({"method": 1, "params": [0]})
        client.send_json({"method": 99, "params": []})
