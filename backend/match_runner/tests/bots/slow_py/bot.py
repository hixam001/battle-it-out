# SPDX-License-Identifier: AGPL-3.0-only
# TEST BOT (SEC-022): every turn stays well inside the per-turn limit, but the time adds up.
from battlecode26 import *


def turn():
    total = 0
    for i in range(1_500_000):
        total += i
