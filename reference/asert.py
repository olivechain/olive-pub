#!/usr/bin/env python3
# Copyright (c) 2026 The Olive developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Reference implementation of aserti3-2d, as used by Olive (spec 03 section 3.4).

Written from the Bitcoin Cash specification
(https://upgradespecs.bitcoincashnode.org/2020-11-15-asert), with Python's
unbounded integers, independently of the C++ code in src/pow.cpp. Olive anchors
at the genesis block: block 1 gets the anchor target, and the anchor's parent
time is the genesis time minus the target spacing.

One Olive addition: when the anchor target has more than 239 bits (only regtest,
whose limit is 2^255), it is shifted right by 16 bits before the multiplication,
as the C++ code does to stay within 256 bits.
"""

SPACING = 600
HALF_LIFE = 12 * 60 * 60


def bits_to_target(bits):
    size = bits >> 24
    word = bits & 0x007fffff
    if size <= 3:
        return word >> (8 * (3 - size))
    return word << (8 * (size - 3))


def target_to_bits(target):
    """Compact encoding as in arith_uint256::GetCompact (no negative numbers)."""
    size = (target.bit_length() + 7) // 8
    if size <= 3:
        compact = target << (8 * (3 - size))
    else:
        compact = target >> (8 * (size - 3))
    if compact & 0x00800000:
        compact >>= 8
        size += 1
    return compact | (size << 24)


def asert_target(anchor_target, time_diff, height_diff, pow_limit, spacing=SPACING, half_life=HALF_LIFE):
    assert 0 < anchor_target <= pow_limit
    assert height_diff >= 0
    numerator = (time_diff - spacing * (height_diff + 1)) * 65536
    # Division truncating toward zero.
    exponent = abs(numerator) // half_life
    if numerator < 0:
        exponent = -exponent
    shifts = exponent >> 16  # floor
    frac = exponent - shifts * 65536
    assert 0 <= frac < 65536
    factor = 65536 + ((195766423245049 * frac + 971821376 * frac ** 2 + 5127 * frac ** 3 + 2 ** 47) >> 48)
    if anchor_target.bit_length() <= 239:
        target = anchor_target * factor
        shifts -= 16
    else:
        target = (anchor_target >> 16) * factor
    if shifts <= 0:
        target >>= -shifts
    else:
        target <<= shifts
    if target == 0:
        return 1
    return min(target, pow_limit)


def asert_next_bits(anchor_bits, anchor_parent_time, parent_time, parent_height, pow_limit,
                    spacing=SPACING, half_life=HALF_LIFE):
    """Compact target of the block after a parent with the given time and height."""
    target = asert_target(bits_to_target(anchor_bits), parent_time - anchor_parent_time, parent_height,
                          pow_limit, spacing, half_life)
    return target_to_bits(target)
