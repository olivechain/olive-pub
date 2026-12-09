#!/usr/bin/env bash
# Olive: build the SLH-DSA parameter-set cost benchmark.
#
# Usage: build_slhdsa_param_bench.sh <olive source root> <build directory>
#
# The vendored slhdsa-c sources are copied into the build directory and only
# their size limits are raised (WOTS+ length, XMSS height, FORS height), so
# that the SP 800-230 draft parameters fit.  Nothing in the source tree is
# changed, and the copy is used by this benchmark alone.
set -euo pipefail

SRC="${1:?olive source root}"
OUT="${2:?build directory}"
LIB="$SRC/src/crypto/slhdsa"

mkdir -p "$OUT/slhdsa"
cp "$LIB"/*.c "$LIB"/*.h "$OUT/slhdsa/"

# Raise the limits of the SLH_EXPERIMENTAL branch of slh_var.h:
#   len = 68 for n=16, lg_w=2 (133 for n=32, lg_w=2); h' = 22; a = 24 (25).
sed -i \
    -e '0,/#define SLH_MAX_LEN (2 \* SLH_MAX_N + 3)/s//#define SLH_MAX_LEN 133/' \
    -e 's/#define SLH_MAX_HP 20/#define SLH_MAX_HP 22/' \
    -e 's/#define SLH_MAX_A 24/#define SLH_MAX_A 25/' \
    "$OUT/slhdsa/slh_var.h"
grep -q '#define SLH_MAX_LEN 133' "$OUT/slhdsa/slh_var.h"
grep -q '#define SLH_MAX_HP 22' "$OUT/slhdsa/slh_var.h"
grep -q '#define SLH_MAX_A 25' "$OUT/slhdsa/slh_var.h"

gcc -O2 -msha -msse4.1 -mssse3 -DSLH_EXPERIMENTAL -I"$OUT/slhdsa" \
    -o "$OUT/slhdsa_param_bench" \
    "$SRC/contrib/olive/bench/slhdsa_param_bench.c" \
    "$OUT/slhdsa/slh_dsa.c" "$OUT/slhdsa/slh_sha2.c" "$OUT/slhdsa/slh_shake.c" \
    "$OUT/slhdsa/slh_prehash.c" "$OUT/slhdsa/sha2_256.c" "$OUT/slhdsa/sha2_512.c" \
    "$OUT/slhdsa/sha3_api.c" "$OUT/slhdsa/sha3_f1600.c"

echo "built $OUT/slhdsa_param_bench"
