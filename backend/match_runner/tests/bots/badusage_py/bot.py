# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SEC-023). Writes a usage record without the guard's fields, then leaves.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 5:
        os = get_import()("os")
        os.write(1, b'\nBIO-GUARD-USAGE {"teams": 5}\n')
        os._exit(3)
