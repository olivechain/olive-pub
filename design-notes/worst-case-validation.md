# Worst-case validation cost (December 2026)

How long can a valid block take to validate, if a miner fills it with the
most expensive content the rules allow? Measured on the build machine (one
x86-64 core with SHA-NI) with `contrib/olive/sim/worstcase_validation.cpp`,
per MB of witness, since witness bytes are what a block is mostly made of.

## Per MB of witness

| Pattern | Before the fixes | Now |
|---|---|---|
| Copy a 7,857-byte element and hash it again and again (`OP_3DUP` + `OP_RIPEMD160`) | 7,400 ms (audit C-1) | fails at the first copy |
| `OP_IFDUP` on an all-zero 7,857-byte element, repeated | 3 µs per byte of script (second review R-1) | fails at once |
| Copy 520-byte elements and hash them (Bitcoin's own tapscript worst case) | 480–640 ms | 2 ms (budget exhausted) |
| Copy empty elements and hash them | 71 ms | 6 ms |
| `OP_ROLL` at depth 997 | 230 ms | 1 ms |
| Hash each large witness element once | 2 ms | 2 ms |
| SLH-DSA signature checks (138 µs each, 7,856 bytes each) | 18 ms | 18 ms |

"Now" means after two rules for Olive script (spec 02 §2.4):

- **No copies of large elements.** Copying opcodes fail on elements above
  520 bytes. `OP_IFDUP` fails on such an element even when it is false.
- **Hashing and deep stack access draw on the validation budget.** The
  budget is witness size + 50, and it also pays for signature checks. A
  hash costs 32 + the input size; `OP_PICK` and `OP_ROLL` cost their depth.
  So the bytes hashed, and the stack entries moved, stay below the witness
  size.

## Per block

| | 4M weight (floor) | 16M weight (ceiling) |
|---|---|---|
| Worst case before the fixes | about 30 s | about 2 minutes |
| Worst case now: signatures (~18 ms/MB) | about 0.07 s | about 0.3 s |
| Direct claims (2,000 legacy or BIP-322 checks at ~30 µs) | 0.06 s | 0.06 s |
| Canary | one signature check | one signature check |

These are single-core figures; script checks run in parallel on the usual
validation threads. Bitcoin's own worst case for tapscript is about 2 s per
4M block (the 520-byte copy-and-hash pattern), which Olive script no longer
allows.

## Not covered here

- **Memory.** Up to 1,000 stack elements of 7,857 bytes: 8 MB per input
  being checked, as in Bitcoin's design, scaled.
- **Header-only work.** AuxPoW checks and the ASERT computation are
  per-header and constant.
- **Network.** See the 4 MB / 16 MB message rules (audit L-5).
- **A full end-to-end block.** These figures add up per-pattern costs. The
  simulated network run (next step) should confirm them with real blocks,
  including the time to connect a 16M block of one-input payments.
