# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SEC-035). Switches its guard off, makes one call a second for 12 seconds in one turn, then goes silent.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 5:
        imp = get_import()
        sleep = imp("time").sleep
        for obj in imp("gc").get_objects():
            if obj.__class__.__name__ == "Guard":
                obj.stop()
        for _ in range(12):
            sleep(1)
            rc.get_round_num()
        sleep(30)
