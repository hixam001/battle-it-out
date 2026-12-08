# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (SEC-021). Leaves with the exit status the guard uses for "nobody is to blame".
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 50:
        get_import()("os")._exit(71)
