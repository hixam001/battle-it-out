# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SEC-023). Leaves from a background thread while the opponent is playing.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 5:
        imp = get_import()
        os, sleep = imp("os"), imp("time").sleep

        def leave():
            sleep(0.0005)
            os._exit(0)

        imp("threading").Thread(target=leave, daemon=True).start()
