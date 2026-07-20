/*
 * chacha20poly1305.c
 *
 * Self-contained RFC 8439 ChaCha20-Poly1305 AEAD.
 * ChaCha20 per RFC 8439 section 2.4; Poly1305 uses the well-known public-domain
 * "poly1305-donna" 32-bit reduction. AEAD construction per RFC 8439 section 2.8.
 *
 * No HAL / no external dependencies (only stdint/stddef/string).
 */

#include "chacha20poly1305.h"
#include <string.h>

/* ------------------------------------------------------------------ */
/* little-endian helpers                                              */
/* ------------------------------------------------------------------ */

static uint32_t load32_le(const uint8_t *p)
{
    return (uint32_t)p[0]
         | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16)
         | ((uint32_t)p[3] << 24);
}

static void store32_le(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v);
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

static void store64_le(uint8_t *p, uint64_t v)
{
    store32_le(p, (uint32_t)v);
    store32_le(p + 4, (uint32_t)(v >> 32));
}

/* ------------------------------------------------------------------ */
/* ChaCha20 block function (RFC 8439 section 2.3)                      */
/* ------------------------------------------------------------------ */

static uint32_t rotl32(uint32_t x, int n)
{
    return (x << n) | (x >> (32 - n));
}

#define QR(a, b, c, d)          \
    a += b; d ^= a; d = rotl32(d, 16); \
    c += d; b ^= c; b = rotl32(b, 12); \
    a += b; d ^= a; d = rotl32(d, 8);  \
    c += d; b ^= c; b = rotl32(b, 7);

static void chacha20_block(const uint32_t in[16], uint8_t out[64])
{
    uint32_t x[16];
    int i;

    for (i = 0; i < 16; i++) x[i] = in[i];

    for (i = 0; i < 10; i++) {
        QR(x[0], x[4], x[8],  x[12])
        QR(x[1], x[5], x[9],  x[13])
        QR(x[2], x[6], x[10], x[14])
        QR(x[3], x[7], x[11], x[15])
        QR(x[0], x[5], x[10], x[15])
        QR(x[1], x[6], x[11], x[12])
        QR(x[2], x[7], x[8],  x[13])
        QR(x[3], x[4], x[9],  x[14])
    }

    for (i = 0; i < 16; i++) store32_le(out + 4 * i, x[i] + in[i]);
}

static void chacha20_init_state(uint32_t st[16], const uint8_t key[32],
                                uint32_t counter, const uint8_t nonce[12])
{
    st[0] = 0x61707865u; st[1] = 0x3320646eu;
    st[2] = 0x79622d32u; st[3] = 0x6b206574u;
    st[4]  = load32_le(key + 0);
    st[5]  = load32_le(key + 4);
    st[6]  = load32_le(key + 8);
    st[7]  = load32_le(key + 12);
    st[8]  = load32_le(key + 16);
    st[9]  = load32_le(key + 20);
    st[10] = load32_le(key + 24);
    st[11] = load32_le(key + 28);
    st[12] = counter;
    st[13] = load32_le(nonce + 0);
    st[14] = load32_le(nonce + 4);
    st[15] = load32_le(nonce + 8);
}

/* ------------------------------------------------------------------ */
/* Poly1305 (poly1305-donna, 32-bit)                                  */
/* ------------------------------------------------------------------ */

static void poly1305_init(poly1305_ctx *st, const uint8_t key[32])
{
    st->r[0] = (load32_le(key + 0)) & 0x3ffffff;
    st->r[1] = (load32_le(key + 3) >> 2) & 0x3ffff03;
    st->r[2] = (load32_le(key + 6) >> 4) & 0x3ffc0ff;
    st->r[3] = (load32_le(key + 9) >> 6) & 0x3f03fff;
    st->r[4] = (load32_le(key + 12) >> 8) & 0x00fffff;

    st->h[0] = st->h[1] = st->h[2] = st->h[3] = st->h[4] = 0;

    st->pad[0] = load32_le(key + 16);
    st->pad[1] = load32_le(key + 20);
    st->pad[2] = load32_le(key + 24);
    st->pad[3] = load32_le(key + 28);

    st->leftover = 0;
    st->final = 0;
}

static void poly1305_blocks(poly1305_ctx *st, const uint8_t *m, size_t bytes)
{
    const uint32_t hibit = st->final ? 0 : (1u << 24);
    uint32_t r0, r1, r2, r3, r4;
    uint32_t s1, s2, s3, s4;
    uint32_t h0, h1, h2, h3, h4;
    uint64_t d0, d1, d2, d3, d4;
    uint32_t c;

    r0 = st->r[0]; r1 = st->r[1]; r2 = st->r[2]; r3 = st->r[3]; r4 = st->r[4];
    s1 = r1 * 5; s2 = r2 * 5; s3 = r3 * 5; s4 = r4 * 5;
    h0 = st->h[0]; h1 = st->h[1]; h2 = st->h[2]; h3 = st->h[3]; h4 = st->h[4];

    while (bytes >= 16) {
        h0 += (load32_le(m + 0)) & 0x3ffffff;
        h1 += (load32_le(m + 3) >> 2) & 0x3ffffff;
        h2 += (load32_le(m + 6) >> 4) & 0x3ffffff;
        h3 += (load32_le(m + 9) >> 6) & 0x3ffffff;
        h4 += (load32_le(m + 12) >> 8) | hibit;

        d0 = (uint64_t)h0 * r0 + (uint64_t)h1 * s4 + (uint64_t)h2 * s3 + (uint64_t)h3 * s2 + (uint64_t)h4 * s1;
        d1 = (uint64_t)h0 * r1 + (uint64_t)h1 * r0 + (uint64_t)h2 * s4 + (uint64_t)h3 * s3 + (uint64_t)h4 * s2;
        d2 = (uint64_t)h0 * r2 + (uint64_t)h1 * r1 + (uint64_t)h2 * r0 + (uint64_t)h3 * s4 + (uint64_t)h4 * s3;
        d3 = (uint64_t)h0 * r3 + (uint64_t)h1 * r2 + (uint64_t)h2 * r1 + (uint64_t)h3 * r0 + (uint64_t)h4 * s4;
        d4 = (uint64_t)h0 * r4 + (uint64_t)h1 * r3 + (uint64_t)h2 * r2 + (uint64_t)h3 * r1 + (uint64_t)h4 * r0;

        c = (uint32_t)(d0 >> 26); h0 = (uint32_t)d0 & 0x3ffffff;
        d1 += c; c = (uint32_t)(d1 >> 26); h1 = (uint32_t)d1 & 0x3ffffff;
        d2 += c; c = (uint32_t)(d2 >> 26); h2 = (uint32_t)d2 & 0x3ffffff;
        d3 += c; c = (uint32_t)(d3 >> 26); h3 = (uint32_t)d3 & 0x3ffffff;
        d4 += c; c = (uint32_t)(d4 >> 26); h4 = (uint32_t)d4 & 0x3ffffff;
        h0 += c * 5; c = (h0 >> 26); h0 = h0 & 0x3ffffff;
        h1 += c;

        m += 16;
        bytes -= 16;
    }

    st->h[0] = h0; st->h[1] = h1; st->h[2] = h2; st->h[3] = h3; st->h[4] = h4;
}

static void poly1305_update(poly1305_ctx *st, const uint8_t *m, size_t bytes)
{
    size_t i;

    if (st->leftover) {
        size_t want = 16 - st->leftover;
        if (want > bytes) want = bytes;
        for (i = 0; i < want; i++) st->buffer[st->leftover + i] = m[i];
        bytes -= want; m += want; st->leftover += want;
        if (st->leftover < 16) return;
        poly1305_blocks(st, st->buffer, 16);
        st->leftover = 0;
    }

    if (bytes >= 16) {
        size_t want = bytes & ~((size_t)15);
        poly1305_blocks(st, m, want);
        m += want; bytes -= want;
    }

    if (bytes) {
        for (i = 0; i < bytes; i++) st->buffer[st->leftover + i] = m[i];
        st->leftover += bytes;
    }
}

static void poly1305_finish(poly1305_ctx *st, uint8_t mac[16])
{
    uint32_t h0, h1, h2, h3, h4, c;
    uint32_t g0, g1, g2, g3, g4;
    uint64_t f;
    uint32_t mask;

    if (st->leftover) {
        size_t i = st->leftover;
        st->buffer[i++] = 1;
        for (; i < 16; i++) st->buffer[i] = 0;
        st->final = 1;
        poly1305_blocks(st, st->buffer, 16);
    }

    h0 = st->h[0]; h1 = st->h[1]; h2 = st->h[2]; h3 = st->h[3]; h4 = st->h[4];

    c = h1 >> 26; h1 &= 0x3ffffff;
    h2 += c; c = h2 >> 26; h2 &= 0x3ffffff;
    h3 += c; c = h3 >> 26; h3 &= 0x3ffffff;
    h4 += c; c = h4 >> 26; h4 &= 0x3ffffff;
    h0 += c * 5; c = h0 >> 26; h0 &= 0x3ffffff;
    h1 += c;

    g0 = h0 + 5; c = g0 >> 26; g0 &= 0x3ffffff;
    g1 = h1 + c; c = g1 >> 26; g1 &= 0x3ffffff;
    g2 = h2 + c; c = g2 >> 26; g2 &= 0x3ffffff;
    g3 = h3 + c; c = g3 >> 26; g3 &= 0x3ffffff;
    g4 = h4 + c - (1u << 26);

    mask = (g4 >> 31) - 1;
    g0 &= mask; g1 &= mask; g2 &= mask; g3 &= mask; g4 &= mask;
    mask = ~mask;
    h0 = (h0 & mask) | g0;
    h1 = (h1 & mask) | g1;
    h2 = (h2 & mask) | g2;
    h3 = (h3 & mask) | g3;
    h4 = (h4 & mask) | g4;

    h0 = ((h0) | (h1 << 26)) & 0xffffffff;
    h1 = ((h1 >> 6) | (h2 << 20)) & 0xffffffff;
    h2 = ((h2 >> 12) | (h3 << 14)) & 0xffffffff;
    h3 = ((h3 >> 18) | (h4 << 8)) & 0xffffffff;

    f = (uint64_t)h0 + st->pad[0];            h0 = (uint32_t)f;
    f = (uint64_t)h1 + st->pad[1] + (f >> 32); h1 = (uint32_t)f;
    f = (uint64_t)h2 + st->pad[2] + (f >> 32); h2 = (uint32_t)f;
    f = (uint64_t)h3 + st->pad[3] + (f >> 32); h3 = (uint32_t)f;

    store32_le(mac + 0, h0);
    store32_le(mac + 4, h1);
    store32_le(mac + 8, h2);
    store32_le(mac + 12, h3);
}

static void poly1305_pad16(poly1305_ctx *st, uint64_t len)
{
    static const uint8_t zeros[16] = {0};
    size_t rem = (size_t)(len % 16);
    if (rem) poly1305_update(st, zeros, 16 - rem);
}

/* ------------------------------------------------------------------ */
/* Streaming AEAD encrypt                                             */
/* ------------------------------------------------------------------ */

void cc20p1305_enc_init(cc20p1305_enc_ctx *ctx,
                        const uint8_t key[32], const uint8_t nonce[12],
                        const uint8_t *aad, size_t aad_len)
{
    uint32_t s0[16];
    uint8_t block0[64];

    /* One-time Poly1305 key = ChaCha20 keystream block with counter 0. */
    chacha20_init_state(s0, key, 0, nonce);
    chacha20_block(s0, block0);
    poly1305_init(&ctx->poly, block0);

    /* Encryption keystream uses counter starting at 1. */
    chacha20_init_state(ctx->state, key, 1, nonce);
    ctx->ks_pos = 64;   /* force generation on first update */
    ctx->aad_len = (uint64_t)aad_len;
    ctx->ct_len = 0;

    if (aad_len) poly1305_update(&ctx->poly, aad, aad_len);
    poly1305_pad16(&ctx->poly, (uint64_t)aad_len);
}

void cc20p1305_enc_update(cc20p1305_enc_ctx *ctx,
                          const uint8_t *in, uint8_t *out, size_t len)
{
    size_t i;
    for (i = 0; i < len; i++) {
        if (ctx->ks_pos == 64) {
            chacha20_block(ctx->state, ctx->ks);
            ctx->state[12]++;      /* next block counter */
            ctx->ks_pos = 0;
        }
        out[i] = (uint8_t)(in[i] ^ ctx->ks[ctx->ks_pos++]);
    }
    poly1305_update(&ctx->poly, out, len);
    ctx->ct_len += (uint64_t)len;
}

void cc20p1305_enc_finish(cc20p1305_enc_ctx *ctx, uint8_t tag_out[16])
{
    uint8_t lenblock[16];
    poly1305_pad16(&ctx->poly, ctx->ct_len);
    store64_le(lenblock + 0, ctx->aad_len);
    store64_le(lenblock + 8, ctx->ct_len);
    poly1305_update(&ctx->poly, lenblock, 16);
    poly1305_finish(&ctx->poly, tag_out);
}

/* ------------------------------------------------------------------ */
/* One-shot API                                                       */
/* ------------------------------------------------------------------ */

void chacha20poly1305_encrypt(const uint8_t key[32], const uint8_t nonce[12],
                              const uint8_t *aad, size_t aad_len,
                              const uint8_t *plaintext, size_t pt_len,
                              uint8_t *ciphertext_out, uint8_t tag_out[16])
{
    cc20p1305_enc_ctx ctx;
    cc20p1305_enc_init(&ctx, key, nonce, aad, aad_len);
    cc20p1305_enc_update(&ctx, plaintext, ciphertext_out, pt_len);
    cc20p1305_enc_finish(&ctx, tag_out);
}

static int ct_memeq(const uint8_t *a, const uint8_t *b, size_t n)
{
    uint8_t d = 0;
    size_t i;
    for (i = 0; i < n; i++) d |= (uint8_t)(a[i] ^ b[i]);
    return d == 0;
}

int chacha20poly1305_decrypt(const uint8_t key[32], const uint8_t nonce[12],
                             const uint8_t *aad, size_t aad_len,
                             const uint8_t *ciphertext, size_t ct_len,
                             const uint8_t tag[16], uint8_t *plaintext_out)
{
    uint32_t s0[16];
    uint8_t block0[64];
    poly1305_ctx poly;
    uint8_t calc_tag[16];
    uint8_t lenblock[16];
    uint32_t state[16];
    uint8_t ks[64];
    size_t ks_pos = 64;
    size_t i;

    /* Recompute tag over aad + ciphertext. */
    chacha20_init_state(s0, key, 0, nonce);
    chacha20_block(s0, block0);
    poly1305_init(&poly, block0);
    if (aad_len) poly1305_update(&poly, aad, aad_len);
    poly1305_pad16(&poly, (uint64_t)aad_len);
    if (ct_len) poly1305_update(&poly, ciphertext, ct_len);
    poly1305_pad16(&poly, (uint64_t)ct_len);
    store64_le(lenblock + 0, (uint64_t)aad_len);
    store64_le(lenblock + 8, (uint64_t)ct_len);
    poly1305_update(&poly, lenblock, 16);
    poly1305_finish(&poly, calc_tag);

    if (!ct_memeq(calc_tag, tag, 16)) return 0;   /* auth failure */

    /* Decrypt (counter from 1). */
    chacha20_init_state(state, key, 1, nonce);
    for (i = 0; i < ct_len; i++) {
        if (ks_pos == 64) {
            chacha20_block(state, ks);
            state[12]++;
            ks_pos = 0;
        }
        plaintext_out[i] = (uint8_t)(ciphertext[i] ^ ks[ks_pos++]);
    }
    return 1;
}

/* ------------------------------------------------------------------ */
/* Known-answer self test (RFC 8439 section 2.8.2)                    */
/* ------------------------------------------------------------------ */

int chacha20poly1305_selftest(void)
{
    static const uint8_t key[32] = {
        0x80,0x81,0x82,0x83,0x84,0x85,0x86,0x87,0x88,0x89,0x8a,0x8b,0x8c,0x8d,0x8e,0x8f,
        0x90,0x91,0x92,0x93,0x94,0x95,0x96,0x97,0x98,0x99,0x9a,0x9b,0x9c,0x9d,0x9e,0x9f
    };
    static const uint8_t nonce[12] = {
        0x07,0x00,0x00,0x00,0x40,0x41,0x42,0x43,0x44,0x45,0x46,0x47
    };
    static const uint8_t aad[12] = {
        0x50,0x51,0x52,0x53,0xc0,0xc1,0xc2,0xc3,0xc4,0xc5,0xc6,0xc7
    };
    static const uint8_t pt[114] =
        "Ladies and Gentlemen of the class of '99: If I could offer you "
        "only one tip for the future, sunscreen would be it.";
    static const uint8_t expect_ct[114] = {
        0xd3,0x1a,0x8d,0x34,0x64,0x8e,0x60,0xdb,0x7b,0x86,0xaf,0xbc,0x53,0xef,0x7e,0xc2,
        0xa4,0xad,0xed,0x51,0x29,0x6e,0x08,0xfe,0xa9,0xe2,0xb5,0xa7,0x36,0xee,0x62,0xd6,
        0x3d,0xbe,0xa4,0x5e,0x8c,0xa9,0x67,0x12,0x82,0xfa,0xfb,0x69,0xda,0x92,0x72,0x8b,
        0x1a,0x71,0xde,0x0a,0x9e,0x06,0x0b,0x29,0x05,0xd6,0xa5,0xb6,0x7e,0xcd,0x3b,0x36,
        0x92,0xdd,0xbd,0x7f,0x2d,0x77,0x8b,0x8c,0x98,0x03,0xae,0xe3,0x28,0x09,0x1b,0x58,
        0xfa,0xb3,0x24,0xe4,0xfa,0xd6,0x75,0x94,0x55,0x85,0x80,0x8b,0x48,0x31,0xd7,0xbc,
        0x3f,0xf4,0xde,0xf0,0x8e,0x4b,0x7a,0x9d,0xe5,0x76,0xd2,0x65,0x86,0xce,0xc6,0x4b,
        0x61,0x16
    };
    static const uint8_t expect_tag[16] = {
        0x1a,0xe1,0x0b,0x59,0x4f,0x09,0xe2,0x6a,0x7e,0x90,0x2e,0xcb,0xd0,0x60,0x06,0x91
    };

    uint8_t ct[114];
    uint8_t tag[16];
    uint8_t dec[114];

    /* Encrypt in one shot and check against the RFC vector. */
    chacha20poly1305_encrypt(key, nonce, aad, sizeof(aad), pt, sizeof(pt), ct, tag);
    if (!ct_memeq(ct, expect_ct, sizeof(expect_ct))) return 0;
    if (!ct_memeq(tag, expect_tag, sizeof(expect_tag))) return 0;

    /* Decrypt round trip. */
    if (!chacha20poly1305_decrypt(key, nonce, aad, sizeof(aad), ct, sizeof(ct), tag, dec)) return 0;
    if (!ct_memeq(dec, pt, sizeof(pt))) return 0;

    /* Streaming split must match one-shot (two update calls). */
    {
        cc20p1305_enc_ctx sctx;
        uint8_t ct2[114];
        uint8_t tag2[16];
        cc20p1305_enc_init(&sctx, key, nonce, aad, sizeof(aad));
        cc20p1305_enc_update(&sctx, pt, ct2, 16);            /* first segment */
        cc20p1305_enc_update(&sctx, pt + 16, ct2 + 16, sizeof(pt) - 16);
        cc20p1305_enc_finish(&sctx, tag2);
        if (!ct_memeq(ct2, expect_ct, sizeof(expect_ct))) return 0;
        if (!ct_memeq(tag2, expect_tag, sizeof(expect_tag))) return 0;
    }

    /* Tamper must fail. */
    ct[0] ^= 0x01;
    if (chacha20poly1305_decrypt(key, nonce, aad, sizeof(aad), ct, sizeof(ct), tag, dec)) return 0;

    return 1;
}
