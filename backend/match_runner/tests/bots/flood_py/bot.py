# SPDX-License-Identifier: AGPL-3.0-only
# HOSTILE TEST BOT: produces as much engine output as it can. No indicator dot or line: engine 1.2.6
# rejects the parameter list its own Python wrapper sends for them.
from battlecode26 import *


def turn():
    big = "x" * 20000
    log(big)
    rc.set_indicator_string(big)
    rc.set_timeline_marker(big, 1, 2, 3)
    assert log("after") is None or True
    if rc.get_round_num() >= 40:
        raise Exception(big)  # an exception report past the budget must still reach the engine
