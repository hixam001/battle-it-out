# SPDX-License-Identifier: AGPL-3.0-only
# PROBE BOT (replay privacy tests only, CN-156). Writes a distinct marker through every text channel a bot has, so
# the test can check which of them end up in the replay file. MARKSOURCECOMMENT
from battlecode26 import *

MARKVARIABLE = "MARKSOURCELITERAL"


def turn():
    n = rc.get_round_num()
    if n == 2:
        log("MARKLOG")
        rc.set_indicator_string("MARKINDICATOR")
        rc.set_timeline_marker("MARKTIMELINE", 1, 2, 3)
    if n == 6:
        raise ValueError("MARKEXCEPTION")
