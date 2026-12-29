# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (sandbox tests only, SEC-023). Stops its own process while a unit starts up, so no guard inside it can act.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


imp = get_import()
os = imp("os")
os.kill(os.getpid(), imp("signal").SIGSTOP)


def turn():
    pass
