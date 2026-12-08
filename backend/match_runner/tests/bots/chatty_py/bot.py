# SPDX-License-Identifier: AGPL-3.0-only
# TEST BOT (SEC-003): an honest bot that logs a lot, including while each new unit starts up.
from battlecode26 import *

log("unit loaded")


def turn():
    log("round " + str(rc.get_round_num()) + " " + "." * 40)
    if rc.get_round_num() >= 20:
        loc = rc.get_location()
        for dx in (-3, -2, -1, 0, 1, 2, 3):
            for dy in (-3, -2, -1, 0, 1, 2, 3):
                spot = MapLocation(loc.x + dx, loc.y + dy)
                if rc.can_build_rat(spot):
                    rc.build_rat(spot)
                    return
