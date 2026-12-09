#!/usr/bin/env python3
# Copyright (c) 2026 The Olive developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Olive's hash-only key tree (doc/olive/spec/02-transactions.md section 2.7),
enough to write extended private keys for tests. It is an independent
implementation of the derivation and encoding, so tests that compare its
output with the node's check both."""

import hashlib
import hmac

def hash256(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()

B58_CHARS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
HARDENED = 0x80000000


def _base58check(payload):
    data = payload + hash256(payload)[:4]
    value = int.from_bytes(data, "big")
    out = ""
    while value > 0:
        value, rem = divmod(value, 58)
        out = B58_CHARS[rem] + out
    for byte in data:
        if byte != 0:
            break
        out = "1" + out
    return out


def _key_id(k, c):
    tag = hashlib.sha256(b"Olive/keyid").digest()
    return hashlib.sha256(tag + tag + k + c).digest()


class OliveExtKey:
    def __init__(self, k, c, depth=0, parent_fingerprint=bytes(4), child=0):
        self.k, self.c = k, c
        self.depth, self.parent_fingerprint, self.child = depth, parent_fingerprint, child

    @classmethod
    def from_seed(cls, seed):
        assert 16 <= len(seed) <= 64
        i = hmac.new(b"Olive SLH-DSA seed v1", seed, hashlib.sha512).digest()
        return cls(i[:32], i[32:])

    def key_id(self):
        """TaggedHash("Olive/keyid", k || c), as the node prints it (byte-reversed hex)."""
        return _key_id(self.k, self.c)[::-1].hex()

    def fingerprint(self):
        return _key_id(self.k, self.c)[:4]

    def derive(self, index):
        assert index & HARDENED
        i = hmac.new(self.c, b"\x00" + self.k + index.to_bytes(4, "big"), hashlib.sha512).digest()
        return OliveExtKey(i[:32], i[32:], self.depth + 1, self.fingerprint(), index)

    def encode(self, test_network=True):
        payload = self.c + self.k + bytes([self.depth]) + self.parent_fingerprint + self.child.to_bytes(4, "big")
        return ("tolvprv" if test_network else "olvprv") + _base58check(payload)


def decode_secret(text):
    """The c || k bytes of an olvprv/tolvprv key (checksum not verified)."""
    body = text[len("tolvprv"):] if text.startswith("tolvprv") else text[len("olvprv"):]
    value = 0
    for ch in body:
        value = value * 58 + B58_CHARS.index(ch)
    data = value.to_bytes(73 + 4, "big")
    return data[:64]


def olive_master_key(seed, test_network=True):
    """The olvprv/tolvprv text form of the master key of `seed`."""
    return OliveExtKey.from_seed(seed).encode(test_network)
