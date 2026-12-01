# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SR-03/SR-06). Sends a real engine method (RC_MOVE, 59) with a parameter of
# the wrong type. The Java server throws in this robot's thread, crashes, and stops both runners.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 5:
        get_import()("battlecode26").crossplay._client.send_json({"method": 59, "params": ["x"]})
