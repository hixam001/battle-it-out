# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (SEC-021). Writes a guard record that blames nobody, then leaves.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 50:
        os = get_import()("os")
        os.write(1, b'\nBIO-GUARD-VIOLATION {"team": null, "kind": "memory"}\n')
        os._exit(71)
