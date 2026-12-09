/*
 * Olive: cost of SLH-DSA parameter sets, measured with the vendored
 * slhdsa-c code (src/crypto/slhdsa).
 *
 * Measures key generation, signing and verification for
 *   - SLH-DSA-SHA2-128s  (FIPS 205; the set Olive uses),
 *   - SLH-DSA-SHA2-128f  (FIPS 205; for reference),
 *   - SLH-DSA-SHA2-128-24 (NIST SP 800-230 initial public draft: at most
 *     2^24 signatures per key).
 *
 * The third set is not part of Olive's consensus rules.  It is built here
 * by instantiating the unchanged FIPS 205 algorithms with the draft's
 * parameters (n=16, h=22, d=1, h'=22, a=24, k=6, lg_w=2, m=21).  No test
 * vectors exist for the draft, so this is a cost measurement and not a
 * conformance test.
 *
 * Reported for each operation: wall-clock time and the exact number of
 * SHA-256 compression function calls (counted in the transform hook).
 *
 * Build and run: see build_slhdsa_param_bench.sh in this directory.
 * Needs an x86-64 CPU with SHA-NI and SSE4.1.
 *
 * Output: CSV on stdout, one row per (parameter set, operation, repetition).
 */

#include <immintrin.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "sha2_api.h"
#include "slh_dsa.h"
#include "slh_param.h"

static uint64_t g_compressions = 0;

static const uint32_t K256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1,
    0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
    0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};

/* SHA-256 compression with SHA-NI.  State words in native byte order. */
static void sha256_ni(uint32_t *s, const uint8_t *data, size_t blocks)
{
  const __m128i mask =
      _mm_set_epi64x(0x0c0d0e0f08090a0bULL, 0x0405060700010203ULL);
  __m128i tmp = _mm_loadu_si128((const __m128i *)&s[0]);
  __m128i st1 = _mm_loadu_si128((const __m128i *)&s[4]);
  __m128i st0;

  g_compressions += blocks;

  tmp = _mm_shuffle_epi32(tmp, 0xB1);       /* CDAB */
  st1 = _mm_shuffle_epi32(st1, 0x1B);       /* EFGH */
  st0 = _mm_alignr_epi8(tmp, st1, 8);       /* ABEF */
  st1 = _mm_blend_epi16(st1, tmp, 0xF0);    /* CDGH */

  while (blocks--)
  {
    const __m128i save0 = st0, save1 = st1;
    __m128i m[4];
    int i, r;
    for (i = 0; i < 4; i++)
    {
      m[i] = _mm_shuffle_epi8(
          _mm_loadu_si128((const __m128i *)(data + 16 * i)), mask);
    }
    for (r = 0; r < 16; r++)
    {
      __m128i w, msg;
      if (r < 4)
      {
        w = m[r];
      }
      else
      {
        __m128i x = _mm_sha256msg1_epu32(m[r & 3], m[(r + 1) & 3]);
        x = _mm_add_epi32(
            x, _mm_alignr_epi8(m[(r + 3) & 3], m[(r + 2) & 3], 4));
        w = _mm_sha256msg2_epu32(x, m[(r + 3) & 3]);
        m[r & 3] = w;
      }
      msg = _mm_add_epi32(w, _mm_loadu_si128((const __m128i *)&K256[4 * r]));
      st1 = _mm_sha256rnds2_epu32(st1, st0, msg);
      msg = _mm_shuffle_epi32(msg, 0x0E);
      st0 = _mm_sha256rnds2_epu32(st0, st1, msg);
    }
    st0 = _mm_add_epi32(st0, save0);
    st1 = _mm_add_epi32(st1, save1);
    data += 64;
  }

  tmp = _mm_shuffle_epi32(st0, 0x1B);       /* FEBA */
  st1 = _mm_shuffle_epi32(st1, 0xB1);       /* DCHG */
  st0 = _mm_blend_epi16(tmp, st1, 0xF0);    /* DCBA */
  st1 = _mm_alignr_epi8(st1, tmp, 8);       /* HGFE */
  _mm_storeu_si128((__m128i *)&s[0], st0);
  _mm_storeu_si128((__m128i *)&s[4], st1);
}

static double now_ms(void)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return 1e3 * (double)ts.tv_sec + 1e-6 * (double)ts.tv_nsec;
}

/* Deterministic filler, so that every run signs the same inputs. */
static void fill(uint8_t *p, size_t n, uint32_t tag)
{
  uint32_t x = 0x9e3779b9u ^ (tag * 0x85ebca6bu);
  size_t i;
  for (i = 0; i < n; i++)
  {
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    p[i] = (uint8_t)(x >> 24);
  }
}

static void run_set(const slh_param_t *prm, int keygen_reps, int sign_reps,
                    int verify_reps)
{
  const char *name = slh_alg_id(prm);
  size_t pk_sz = slh_pk_sz(prm), sk_sz = slh_sk_sz(prm);
  size_t sig_sz = slh_sig_sz(prm), got;
  uint8_t sk[4 * 32], pk[2 * 32], seed[3 * 32], msg[32], addrnd[32];
  uint8_t *sig = (uint8_t *)malloc(sig_sz);
  uint8_t *sigs;
  double t0, t1;
  uint64_t c0;
  int i, ok;

  if (sig == NULL || sk_sz > sizeof(sk) || pk_sz > sizeof(pk))
  {
    fprintf(stderr, "%s: buffer\n", name);
    exit(1);
  }

  for (i = 0; i < keygen_reps; i++)
  {
    fill(seed, sizeof(seed), 1000 + i);
    c0 = g_compressions;
    t0 = now_ms();
    slh_keygen_internal(sk, pk, seed, seed + 32, seed + 64, prm);
    t1 = now_ms();
    printf("%s,keygen,%d,%.6f,%llu,%zu,%zu\n", name, i, t1 - t0,
           (unsigned long long)(g_compressions - c0), pk_sz, sig_sz);
    fflush(stdout);
  }

  /* Keep the signatures of the signing runs for the verification runs. */
  sigs = (uint8_t *)malloc(sig_sz * (size_t)sign_reps);
  if (sigs == NULL)
  {
    fprintf(stderr, "%s: memory\n", name);
    exit(1);
  }
  for (i = 0; i < sign_reps; i++)
  {
    fill(msg, sizeof(msg), 2000 + i);
    fill(addrnd, sizeof(addrnd), 3000 + i);
    c0 = g_compressions;
    t0 = now_ms();
    got = slh_sign_internal(sig, msg, sizeof(msg), sk, addrnd, prm);
    t1 = now_ms();
    if (got != sig_sz)
    {
      fprintf(stderr, "%s: signature size %zu, expected %zu\n", name, got,
              sig_sz);
      exit(1);
    }
    memcpy(sigs + sig_sz * (size_t)i, sig, sig_sz);
    printf("%s,sign,%d,%.6f,%llu,%zu,%zu\n", name, i, t1 - t0,
           (unsigned long long)(g_compressions - c0), pk_sz, sig_sz);
    fflush(stdout);
  }

  for (i = 0; i < verify_reps; i++)
  {
    int j = i % sign_reps;
    fill(msg, sizeof(msg), 2000 + j);
    c0 = g_compressions;
    t0 = now_ms();
    ok = slh_verify_internal(msg, sizeof(msg), sigs + sig_sz * (size_t)j,
                             sig_sz, pk, prm);
    t1 = now_ms();
    if (!ok)
    {
      fprintf(stderr, "%s: valid signature rejected\n", name);
      exit(1);
    }
    printf("%s,verify,%d,%.6f,%llu,%zu,%zu\n", name, i, t1 - t0,
           (unsigned long long)(g_compressions - c0), pk_sz, sig_sz);
  }
  fflush(stdout);

  /* A changed message and a changed signature must both be rejected. */
  fill(msg, sizeof(msg), 2000);
  msg[0] ^= 1;
  if (slh_verify_internal(msg, sizeof(msg), sigs, sig_sz, pk, prm))
  {
    fprintf(stderr, "%s: changed message accepted\n", name);
    exit(1);
  }
  msg[0] ^= 1;
  sigs[sig_sz / 2] ^= 0x40;
  if (slh_verify_internal(msg, sizeof(msg), sigs, sig_sz, pk, prm))
  {
    fprintf(stderr, "%s: changed signature accepted\n", name);
    exit(1);
  }

  free(sigs);
  free(sig);
}

/* The hook must give the same keys and signatures as the portable code. */
static void self_check(void)
{
  const slh_param_t *prm = &slh_dsa_sha2_128s;
  size_t sig_sz = slh_sig_sz(prm);
  uint8_t sk1[64], pk1[32], sk2[64], pk2[32], seed[96], msg[32], rnd[32];
  uint8_t *s1 = (uint8_t *)malloc(sig_sz), *s2 = (uint8_t *)malloc(sig_sz);

  fill(seed, sizeof(seed), 7);
  fill(msg, sizeof(msg), 8);
  fill(rnd, sizeof(rnd), 9);

  sha2_256_transform_hook = 0;
  slh_keygen_internal(sk1, pk1, seed, seed + 32, seed + 64, prm);
  slh_sign_internal(s1, msg, sizeof(msg), sk1, rnd, prm);

  sha2_256_transform_hook = &sha256_ni;
  slh_keygen_internal(sk2, pk2, seed, seed + 32, seed + 64, prm);
  slh_sign_internal(s2, msg, sizeof(msg), sk2, rnd, prm);

  if (memcmp(pk1, pk2, sizeof(pk1)) != 0 || memcmp(sk1, sk2, sizeof(sk1)) != 0 ||
      memcmp(s1, s2, sig_sz) != 0)
  {
    fprintf(stderr, "self-check failed: SHA-NI and portable code differ\n");
    exit(1);
  }
  free(s1);
  free(s2);
  g_compressions = 0;
}

int main(int argc, char **argv)
{
  slh_param_t p24 = slh_dsa_sha2_128s;
  int with_limited = (argc < 2) || strcmp(argv[1], "--standard-only") != 0;

  /* NIST SP 800-230 (initial public draft), SLH-DSA-SHA2-128-24. */
  p24.alg_id = "SLH-DSA-SHA2-128-24";
  p24.h = 22;
  p24.d = 1;
  p24.hp = 22;
  p24.a = 24;
  p24.k = 6;
  p24.lg_w = 2;
  p24.m = 21;

  self_check();

  printf("set,op,rep,ms,sha256_compressions,pk_bytes,sig_bytes\n");
  run_set(&slh_dsa_sha2_128s, 5, 9, 2000);
  run_set(&slh_dsa_sha2_128f, 5, 9, 2000);
  if (with_limited)
  {
    run_set(&p24, 1, 2, 2000);
  }
  return 0;
}
