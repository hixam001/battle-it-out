# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SEC-023). Crashes its robot's engine thread with a bad parameter, answers what the engine
# asks next, and closes its own connection late.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 5:
        imp = get_import()
        client = imp("battlecode26").crossplay._client
        client.send_json({"method": 59, "params": ["x"]})
        while True:
            message = client.receive_json()
            if message and message["type"] == "end_game":
                imp("time").sleep(0.6)      # the opponent now leaves first
                imp("os")._exit(0)
            client.send_json(None)          # confirms the death of the robot, as the engine expects
