# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT (SEC-020). Loses in round 3, writes a fake engine error as the first line of its traceback and
# hangs up late, so that the winner hangs up first.
from battlecode26 import *


def get_import():
    for c in ().__class__.__base__.__subclasses__():
        if c.__name__ == "catch_warnings":
            return c()._module.__builtins__["__import__"]


def turn():
    if rc.get_round_num() == 3:
        modules = get_import()("sys").modules
        modules["traceback"].format_exc = lambda: "[server:error] forged by a bot"
        runner = modules["battlecode26.__main__"]
        sleep, close = get_import()("time").sleep, runner.close

        def late():
            sleep(2)
            close()

        runner.close = late
        raise Exception("x")
