# SPDX-License-Identifier: AGPL-3.0-only
"""Read the final numeric team counters from a pinned Battlecode 1.2.6 replay."""
import gzip
import os
import stat
import struct
import zlib


ENGINE_VERSION = '1.2.6'
MAX_REPLAY_BYTES = 64 * 1024 * 1024
TEAM_FIELDS = ('robots_alive', 'cheese_reserve')


def team_totals(value):
    """Accept both sides together and project only the two recorded counters."""
    if not isinstance(value, dict):
        return None
    result = {}
    for side in ('A', 'B'):
        row = value.get(side)
        if not isinstance(row, dict):
            return None
        counters = {name: row.get(name) for name in TEAM_FIELDS}
        if any(type(count) is not int or not 0 <= count <= 2**31 - 1 for count in counters.values()):
            return None
        result[side] = counters
    return result


def _indirect(data, offset):
    distance, = struct.unpack_from('<I', data, offset)
    if distance < 4 or offset + distance >= len(data):
        raise ValueError('Invalid FlatBuffer reference')
    return offset + distance


def _field(data, table, slot, width):
    distance, = struct.unpack_from('<i', data, table)
    vtable = table - distance
    if not 0 <= vtable <= len(data) - 4 or distance == 0:
        raise ValueError('Invalid FlatBuffer table')
    size, object_size = struct.unpack_from('<HH', data, vtable)
    if slot + 2 > size or vtable + size > len(data) or table + object_size > len(data):
        raise ValueError('Missing FlatBuffer field')
    offset, = struct.unpack_from('<H', data, vtable + slot)
    if offset < 4 or offset + width > object_size:
        raise ValueError('Invalid FlatBuffer field')
    return table + offset


def _vector(data, table, slot, width=4):
    offset = _indirect(data, _field(data, table, slot, 4))
    count, = struct.unpack_from('<I', data, offset)
    start = offset + 4
    if start + count * width > len(data):
        raise ValueError('Invalid FlatBuffer vector')
    return start, count


def _payload(data, events, index, kind):
    event = _indirect(data, events + index * 4)
    if data[_field(data, event, 4, 1)] != kind:
        raise ValueError('Unexpected replay event')
    return _indirect(data, _field(data, event, 6, 4))


def _read(data, round_number, winner_id):
    # Slots and event tags come from the pinned engine's GameWrapper,
    # EventWrapper, GameHeader, MatchFooter and Round generated schema classes.
    wrapper = _indirect(data, 0)
    events, count = _vector(data, wrapper, 4)
    footer_indices, footer_count = _vector(data, wrapper, 8)
    if count < 5 or footer_count != 1:
        return None
    footer_index, = struct.unpack_from('<I', data, footer_indices)
    if footer_index != count - 2:
        return None
    header = _payload(data, events, 0, 1)
    version, size = _vector(data, header, 4, 1)
    if size != 1 or data[version:version + size] != b'1':
        return None
    footer = _payload(data, events, footer_index, 4)
    footer_round, = struct.unpack_from('<i', data, _field(data, footer, 8, 4))
    if footer_round != round_number or data[_field(data, footer, 4, 1)] != winner_id:
        return None
    _payload(data, events, count - 1, 5)  # The match belongs to a completed game wrapper.
    final_round = _payload(data, events, footer_index - 1, 3)
    replay_round, = struct.unpack_from('<i', data, _field(data, final_round, 24, 4))
    if replay_round != round_number:
        return None

    pairs = []
    for slot in (4, 10, 12):  # Team IDs, packed king count and cheese reserve, baby rat counts.
        start, size = _vector(data, final_round, slot)
        if size != 2:
            return None
        pairs.append(struct.unpack_from('<ii', data, start))
    ids, packed_counts, baby_rats = pairs
    if set(ids) != {1, 2}:
        return None
    totals = {}
    for team_id, packed, rats in zip(ids, packed_counts, baby_rats):
        cheese, kings = divmod(packed, 10)
        if cheese < 0 or kings > 5 or rats < 0:
            return None
        totals['A' if team_id == 1 else 'B'] = {'robots_alive': kings + rats, 'cheese_reserve': cheese}
    return team_totals(totals)


def read_final_team_totals(path, *, engine_version, round_number, winner):
    """Return two numeric team totals, or None when the replay cannot verify them."""
    if engine_version != ENGINE_VERSION or type(round_number) is not int or round_number < 1 or winner not in ('A', 'B'):
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_REPLAY_BYTES:
                return None
            with gzip.GzipFile(fileobj=stream) as replay:
                data = replay.read(MAX_REPLAY_BYTES + 1)
        if len(data) <= MAX_REPLAY_BYTES:
            return _read(data, round_number, 1 if winner == 'A' else 2)
    except (OSError, EOFError, ValueError, struct.error, zlib.error):
        return None
    return None
