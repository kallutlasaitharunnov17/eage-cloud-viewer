/*
 * aes_gcm.c
 *
 * Self-contained software AES-256-GCM AEAD.
 * AES-256 (FIPS-197) encryption + GCM mode (NIST SP 800-38D): CTR encryption
 * with GHASH authentication over AAD and ciphertext.
 *
 * Optimized for a software target with no AES accelerator (STM32F767):
 *   - MixColumns uses xtime (no generic GF multiply in the hot path).
 *   - GHASH uses a per-key 4-bit multiplication table (Shoup's method), which
 *     is far faster than a bit-by-bit GF(2^128) multiply.
 *
 * No HAL / no external dependencies (only stdint/stddef/string).
 * Not side-channel hardened; intended for correctness and portability.
 */

#include "aes_gcm.h"
#include <string.h>

/* ------------------------------------------------------------------ */
/* endian helpers                                                     */
/* ------------------------------------------------------------------ */

static uint64_t load64_be(const uint8_t *p)
{
    return ((uint64_t)p[0] << 56) | ((uint64_t)p[1] << 48) |
           ((uint64_t)p[2] << 40) | ((uint64_t)p[3] << 32) |
           ((uint64_t)p[4] << 24) | ((uint64_t)p[5] << 16) |
           ((uint64_t)p[6] << 8)  | ((uint64_t)p[7]);
}

static void store64_be(uint8_t *p, uint64_t v)
{
    p[0] = (uint8_t)(v >> 56); p[1] = (uint8_t)(v >> 48);
    p[2] = (uint8_t)(v >> 40); p[3] = (uint8_t)(v >> 32);
    p[4] = (uint8_t)(v >> 24); p[5] = (uint8_t)(v >> 16);
    p[6] = (uint8_t)(v >> 8);  p[7] = (uint8_t)(v);
}

/* ------------------------------------------------------------------ */
/* AES-256 (FIPS-197)                                                 */
/* ------------------------------------------------------------------ */

static const uint8_t SBOX[256] = {
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
};

static const uint8_t RCON[11] = {
    0x00,0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36
};

static uint8_t xtime(uint8_t x)
{
    return (uint8_t)((x << 1) ^ ((x >> 7) * 0x1b));
}

/* AES-256: Nk=8, Nr=14 -> 15 round keys (240 bytes). */
static void aes256_key_expand(const uint8_t key[32], uint8_t rk[240])
{
    int i;
    uint8_t t[4];

    memcpy(rk, key, 32);

    for (i = 8; i < 60; i++) {
        t[0] = rk[(i - 1) * 4 + 0];
        t[1] = rk[(i - 1) * 4 + 1];
        t[2] = rk[(i - 1) * 4 + 2];
        t[3] = rk[(i - 1) * 4 + 3];

        if (i % 8 == 0) {
            uint8_t tmp = t[0];
            t[0] = SBOX[t[1]] ^ RCON[i / 8];
            t[1] = SBOX[t[2]];
            t[2] = SBOX[t[3]];
            t[3] = SBOX[tmp];
        } else if (i % 8 == 4) {
            t[0] = SBOX[t[0]];
            t[1] = SBOX[t[1]];
            t[2] = SBOX[t[2]];
            t[3] = SBOX[t[3]];
        }

        rk[i * 4 + 0] = rk[(i - 8) * 4 + 0] ^ t[0];
        rk[i * 4 + 1] = rk[(i - 8) * 4 + 1] ^ t[1];
        rk[i * 4 + 2] = rk[(i - 8) * 4 + 2] ^ t[2];
        rk[i * 4 + 3] = rk[(i - 8) * 4 + 3] ^ t[3];
    }
}

static void aes256_encrypt_block(const uint8_t rk[240], const uint8_t in[16], uint8_t out[16])
{
    uint8_t s[16];
    int r, c;

    memcpy(s, in, 16);

    for (c = 0; c < 16; c++) s[c] ^= rk[c];   /* round 0 */

    for (r = 1; r <= 14; r++) {
        uint8_t t[16];
        for (c = 0; c < 16; c++) s[c] = SBOX[s[c]];   /* SubBytes */

        /* ShiftRows (state byte index = col*4 + row) */
        t[0]  = s[0];  t[4]  = s[4];  t[8]  = s[8];  t[12] = s[12];
        t[1]  = s[5];  t[5]  = s[9];  t[9]  = s[13]; t[13] = s[1];
        t[2]  = s[10]; t[6]  = s[14]; t[10] = s[2];  t[14] = s[6];
        t[3]  = s[15]; t[7]  = s[3];  t[11] = s[7];  t[15] = s[11];
        memcpy(s, t, 16);

        if (r != 14) {
            /* MixColumns via xtime (fast). */
            for (c = 0; c < 4; c++) {
                uint8_t *col = &s[c * 4];
                uint8_t a0 = col[0], a1 = col[1], a2 = col[2], a3 = col[3];
                uint8_t sum = (uint8_t)(a0 ^ a1 ^ a2 ^ a3);
                col[0] ^= (uint8_t)(sum ^ xtime((uint8_t)(a0 ^ a1)));
                col[1] ^= (uint8_t)(sum ^ xtime((uint8_t)(a1 ^ a2)));
                col[2] ^= (uint8_t)(sum ^ xtime((uint8_t)(a2 ^ a3)));
                col[3] ^= (uint8_t)(sum ^ xtime((uint8_t)(a3 ^ a0)));
            }
        }

        for (c = 0; c < 16; c++) s[c] ^= rk[r * 16 + c];   /* AddRoundKey */
    }

    memcpy(out, s, 16);
}

/* ------------------------------------------------------------------ */
/* GHASH via 4-bit table (Shoup); multiply by H in GF(2^128)          */
/* ------------------------------------------------------------------ */

static const uint16_t GHASH_LAST4[16] = {
    0x0000, 0x1c20, 0x3840, 0x2460, 0x7080, 0x6ca0, 0x48c0, 0x54e0,
    0xe100, 0xfd20, 0xd940, 0xc560, 0x9180, 0x8da0, 0xa9c0, 0xb5e0
};

/* Build the per-key table from H (= E(0)). */
static void ghash_gen_table(aes256gcm_enc_ctx *ctx, const uint8_t H[16])
{
    uint64_t vh = load64_be(H + 0);
    uint64_t vl = load64_be(H + 8);
    int i, j;

    ctx->HL[0] = 0; ctx->HH[0] = 0;
    ctx->HL[8] = vl; ctx->HH[8] = vh;

    for (i = 4; i > 0; i >>= 1) {
        uint32_t T = (uint32_t)(vl & 1) * 0xe1000000u;
        vl = (vh << 63) | (vl >> 1);
        vh = (vh >> 1) ^ ((uint64_t)T << 32);
        ctx->HL[i] = vl;
        ctx->HH[i] = vh;
    }
    for (i = 2; i <= 8; i *= 2) {
        uint64_t bh = ctx->HH[i], bl = ctx->HL[i];
        for (j = 1; j < i; j++) {
            ctx->HH[i + j] = bh ^ ctx->HH[j];
            ctx->HL[i + j] = bl ^ ctx->HL[j];
        }
    }
}

/* x = x * H  (x is 16 bytes, big-endian) */
static void ghash_mult(const aes256gcm_enc_ctx *ctx, uint8_t x[16])
{
    uint8_t lo, hi, rem;
    uint64_t zh, zl;
    int i;

    lo = x[15] & 0x0f;
    zh = ctx->HH[lo];
    zl = ctx->HL[lo];

    for (i = 15; i >= 0; i--) {
        lo = x[i] & 0x0f;
        hi = (uint8_t)((x[i] >> 4) & 0x0f);

        if (i != 15) {
            rem = (uint8_t)(zl & 0x0f);
            zl = (zh << 60) | (zl >> 4);
            zh = (zh >> 4);
            zh ^= (uint64_t)GHASH_LAST4[rem] << 48;
            zh ^= ctx->HH[lo];
            zl ^= ctx->HL[lo];
        }

        rem = (uint8_t)(zl & 0x0f);
        zl = (zh << 60) | (zl >> 4);
        zh = (zh >> 4);
        zh ^= (uint64_t)GHASH_LAST4[rem] << 48;
        zh ^= ctx->HH[hi];
        zl ^= ctx->HL[hi];
    }

    store64_be(x + 0, zh);
    store64_be(x + 8, zl);
}

static void ghash_block(aes256gcm_enc_ctx *ctx, const uint8_t block[16])
{
    int j;
    for (j = 0; j < 16; j++) ctx->Y[j] ^= block[j];
    ghash_mult(ctx, ctx->Y);
}

static void inc32(uint8_t ctr[16])
{
    uint32_t c = ((uint32_t)ctr[12] << 24) | ((uint32_t)ctr[13] << 16) |
                 ((uint32_t)ctr[14] << 8) | (uint32_t)ctr[15];
    c++;
    ctr[12] = (uint8_t)(c >> 24);
    ctr[13] = (uint8_t)(c >> 16);
    ctr[14] = (uint8_t)(c >> 8);
    ctr[15] = (uint8_t)(c);
}

/* Common context setup: key schedule, H, table, J0, GHASH(AAD). */
static void gcm_start(aes256gcm_enc_ctx *ctx, const uint8_t key[32],
                      const uint8_t nonce[12], const uint8_t *aad, size_t aad_len)
{
    uint8_t zero[16];
    uint8_t H[16];
    size_t i;

    aes256_key_expand(key, ctx->rk);
    memset(zero, 0, 16);
    aes256_encrypt_block(ctx->rk, zero, H);      /* H = E(0) */
    ghash_gen_table(ctx, H);

    memcpy(ctx->J0, nonce, 12);
    ctx->J0[12] = 0; ctx->J0[13] = 0; ctx->J0[14] = 0; ctx->J0[15] = 1;
    memcpy(ctx->ctr, ctx->J0, 16);

    ctx->ks_pos = 16;
    memset(ctx->Y, 0, 16);
    ctx->gbuf_len = 0;
    ctx->aad_len = (uint64_t)aad_len;
    ctx->ct_len = 0;

    i = 0;
    while (aad_len - i >= 16) { ghash_block(ctx, aad + i); i += 16; }
    if (i < aad_len) {
        uint8_t last[16];
        memset(last, 0, 16);
        memcpy(last, aad + i, aad_len - i);
        ghash_block(ctx, last);
    }
}

/* ------------------------------------------------------------------ */
/* Streaming AES-256-GCM encrypt                                      */
/* ------------------------------------------------------------------ */

void aes256gcm_enc_init(aes256gcm_enc_ctx *ctx, const uint8_t key[32],
                        const uint8_t nonce[12], const uint8_t *aad, size_t aad_len)
{
    gcm_start(ctx, key, nonce, aad, aad_len);
}

void aes256gcm_enc_update(aes256gcm_enc_ctx *ctx, const uint8_t *in, uint8_t *out, size_t len)
{
    size_t i;
    for (i = 0; i < len; i++) {
        if (ctx->ks_pos == 16) {
            inc32(ctx->ctr);
            aes256_encrypt_block(ctx->rk, ctx->ctr, ctx->ks);
            ctx->ks_pos = 0;
        }
        out[i] = (uint8_t)(in[i] ^ ctx->ks[ctx->ks_pos++]);

        ctx->gbuf[ctx->gbuf_len++] = out[i];
        if (ctx->gbuf_len == 16) {
            ghash_block(ctx, ctx->gbuf);
            ctx->gbuf_len = 0;
        }
    }
    ctx->ct_len += (uint64_t)len;
}

void aes256gcm_enc_finish(aes256gcm_enc_ctx *ctx, uint8_t tag_out[16])
{
    uint8_t lenblock[16];
    uint8_t S[16];
    int j;

    if (ctx->gbuf_len) {
        uint8_t last[16];
        memset(last, 0, 16);
        memcpy(last, ctx->gbuf, ctx->gbuf_len);
        ghash_block(ctx, last);
        ctx->gbuf_len = 0;
    }

    store64_be(lenblock + 0, ctx->aad_len * 8u);
    store64_be(lenblock + 8, ctx->ct_len * 8u);
    ghash_block(ctx, lenblock);

    aes256_encrypt_block(ctx->rk, ctx->J0, S);
    for (j = 0; j < 16; j++) tag_out[j] = (uint8_t)(ctx->Y[j] ^ S[j]);
}

/* ------------------------------------------------------------------ */
/* One-shot API                                                       */
/* ------------------------------------------------------------------ */

void aes256gcm_encrypt(const uint8_t key[32], const uint8_t nonce[12],
                       const uint8_t *aad, size_t aad_len,
                       const uint8_t *plaintext, size_t pt_len,
                       uint8_t *ciphertext_out, uint8_t tag_out[16])
{
    aes256gcm_enc_ctx ctx;
    aes256gcm_enc_init(&ctx, key, nonce, aad, aad_len);
    aes256gcm_enc_update(&ctx, plaintext, ciphertext_out, pt_len);
    aes256gcm_enc_finish(&ctx, tag_out);
}

static int ct_memeq(const uint8_t *a, const uint8_t *b, size_t n)
{
    uint8_t d = 0;
    size_t i;
    for (i = 0; i < n; i++) d |= (uint8_t)(a[i] ^ b[i]);
    return d == 0;
}

int aes256gcm_decrypt(const uint8_t key[32], const uint8_t nonce[12],
                      const uint8_t *aad, size_t aad_len,
                      const uint8_t *ciphertext, size_t ct_len,
                      const uint8_t tag[16], uint8_t *plaintext_out)
{
    aes256gcm_enc_ctx ctx;
    uint8_t calc_tag[16];
    uint8_t lenblock[16];
    uint8_t S[16];
    size_t i;
    int j;

    /* Recompute tag over aad + ciphertext. */
    gcm_start(&ctx, key, nonce, aad, aad_len);   /* also GHASHes the AAD */
    i = 0;
    while (ct_len - i >= 16) { ghash_block(&ctx, ciphertext + i); i += 16; }
    if (i < ct_len) {
        uint8_t last[16]; memset(last, 0, 16); memcpy(last, ciphertext + i, ct_len - i);
        ghash_block(&ctx, last);
    }
    store64_be(lenblock + 0, (uint64_t)aad_len * 8u);
    store64_be(lenblock + 8, (uint64_t)ct_len * 8u);
    ghash_block(&ctx, lenblock);
    aes256_encrypt_block(ctx.rk, ctx.J0, S);
    for (j = 0; j < 16; j++) calc_tag[j] = (uint8_t)(ctx.Y[j] ^ S[j]);

    if (!ct_memeq(calc_tag, tag, 16)) return 0;

    /* Decrypt via CTR (counter from inc32(J0)). */
    memcpy(ctx.ctr, ctx.J0, 16);
    ctx.ks_pos = 16;
    for (i = 0; i < ct_len; i++) {
        if (ctx.ks_pos == 16) {
            inc32(ctx.ctr);
            aes256_encrypt_block(ctx.rk, ctx.ctr, ctx.ks);
            ctx.ks_pos = 0;
        }
        plaintext_out[i] = (uint8_t)(ciphertext[i] ^ ctx.ks[ctx.ks_pos++]);
    }
    return 1;
}

/* ------------------------------------------------------------------ */
/* Known-answer self test (NIST AES-256-GCM test case, 96-bit IV)     */
/* ------------------------------------------------------------------ */

int aes256gcm_selftest(void)
{
    static const uint8_t key[32] = {
        0xfe,0xff,0xe9,0x92,0x86,0x65,0x73,0x1c,0x6d,0x6a,0x8f,0x94,0x67,0x30,0x83,0x08,
        0xfe,0xff,0xe9,0x92,0x86,0x65,0x73,0x1c,0x6d,0x6a,0x8f,0x94,0x67,0x30,0x83,0x08
    };
    static const uint8_t iv[12] = {
        0xca,0xfe,0xba,0xbe,0xfa,0xce,0xdb,0xad,0xde,0xca,0xf8,0x88
    };
    static const uint8_t aad[20] = {
        0xfe,0xed,0xfa,0xce,0xde,0xad,0xbe,0xef,0xfe,0xed,0xfa,0xce,0xde,0xad,0xbe,0xef,
        0xab,0xad,0xda,0xd2
    };
    static const uint8_t pt[60] = {
        0xd9,0x31,0x32,0x25,0xf8,0x84,0x06,0xe5,0xa5,0x59,0x09,0xc5,0xaf,0xf5,0x26,0x9a,
        0x86,0xa7,0xa9,0x53,0x15,0x34,0xf7,0xda,0x2e,0x4c,0x30,0x3d,0x8a,0x31,0x8a,0x72,
        0x1c,0x3c,0x0c,0x95,0x95,0x68,0x09,0x53,0x2f,0xcf,0x0e,0x24,0x49,0xa6,0xb5,0x25,
        0xb1,0x6a,0xed,0xf5,0xaa,0x0d,0xe6,0x57,0xba,0x63,0x7b,0x39
    };
    static const uint8_t expect_ct[60] = {
        0x52,0x2d,0xc1,0xf0,0x99,0x56,0x7d,0x07,0xf4,0x7f,0x37,0xa3,0x2a,0x84,0x42,0x7d,
        0x64,0x3a,0x8c,0xdc,0xbf,0xe5,0xc0,0xc9,0x75,0x98,0xa2,0xbd,0x25,0x55,0xd1,0xaa,
        0x8c,0xb0,0x8e,0x48,0x59,0x0d,0xbb,0x3d,0xa7,0xb0,0x8b,0x10,0x56,0x82,0x88,0x38,
        0xc5,0xf6,0x1e,0x63,0x93,0xba,0x7a,0x0a,0xbc,0xc9,0xf6,0x62
    };
    static const uint8_t expect_tag[16] = {
        0x76,0xfc,0x6e,0xce,0x0f,0x4e,0x17,0x68,0xcd,0xdf,0x88,0x53,0xbb,0x2d,0x55,0x1b
    };

    uint8_t ct[60];
    uint8_t tag[16];
    uint8_t dec[60];

    aes256gcm_encrypt(key, iv, aad, sizeof(aad), pt, sizeof(pt), ct, tag);
    if (!ct_memeq(ct, expect_ct, sizeof(expect_ct))) return 0;
    if (!ct_memeq(tag, expect_tag, sizeof(expect_tag))) return 0;

    if (!aes256gcm_decrypt(key, iv, aad, sizeof(aad), ct, sizeof(ct), tag, dec)) return 0;
    if (!ct_memeq(dec, pt, sizeof(pt))) return 0;

    {
        aes256gcm_enc_ctx sctx;
        uint8_t ct2[60];
        uint8_t tag2[16];
        aes256gcm_enc_init(&sctx, key, iv, aad, sizeof(aad));
        aes256gcm_enc_update(&sctx, pt, ct2, 16);
        aes256gcm_enc_update(&sctx, pt + 16, ct2 + 16, sizeof(pt) - 16);
        aes256gcm_enc_finish(&sctx, tag2);
        if (!ct_memeq(ct2, expect_ct, sizeof(expect_ct))) return 0;
        if (!ct_memeq(tag2, expect_tag, sizeof(expect_tag))) return 0;
    }

    ct[0] ^= 0x01;
    if (aes256gcm_decrypt(key, iv, aad, sizeof(aad), ct, sizeof(ct), tag, dec)) return 0;

    return 1;
}
