/*
 * chacha20poly1305.h
 *
 * Self-contained RFC 8439 ChaCha20-Poly1305 AEAD (no HAL / no external deps).
 * Portable C99; suitable for STM32F767 (no AES hardware needed).
 *
 * Used by the on-board image encryption layer (see image_crypto.h). This file
 * has NO dependency on the transmit/receive code and can be unit-tested/compiled
 * standalone.
 */

#ifndef INC_CHACHA20POLY1305_H_
#define INC_CHACHA20POLY1305_H_

#include <stdint.h>
#include <stddef.h>

#define CC20P1305_KEY_LEN    32
#define CC20P1305_NONCE_LEN  12
#define CC20P1305_TAG_LEN    16

/* ---- One-shot API ---- */

/* Encrypt pt_len bytes; writes ciphertext (pt_len bytes) and 16-byte tag. */
void chacha20poly1305_encrypt(const uint8_t key[CC20P1305_KEY_LEN],
                              const uint8_t nonce[CC20P1305_NONCE_LEN],
                              const uint8_t *aad, size_t aad_len,
                              const uint8_t *plaintext, size_t pt_len,
                              uint8_t *ciphertext_out,
                              uint8_t tag_out[CC20P1305_TAG_LEN]);

/* Verify + decrypt. Returns 1 on success, 0 on authentication failure. */
int chacha20poly1305_decrypt(const uint8_t key[CC20P1305_KEY_LEN],
                             const uint8_t nonce[CC20P1305_NONCE_LEN],
                             const uint8_t *aad, size_t aad_len,
                             const uint8_t *ciphertext, size_t ct_len,
                             const uint8_t tag[CC20P1305_TAG_LEN],
                             uint8_t *plaintext_out);

/* ---- Streaming encrypt API (allows in-place, multi-segment encryption) ---- */

typedef struct {
    uint32_t r[5];
    uint32_t h[5];
    uint32_t pad[4];
    size_t   leftover;
    uint8_t  buffer[16];
    uint8_t  final;
} poly1305_ctx;

typedef struct {
    uint32_t     state[16];   /* ChaCha20 state; counter starts at 1 */
    uint8_t      ks[64];      /* current keystream block */
    size_t       ks_pos;      /* 0..64 (64 => exhausted) */
    poly1305_ctx poly;
    uint64_t     aad_len;
    uint64_t     ct_len;
} cc20p1305_enc_ctx;

/* Begin an encryption: derive one-time Poly1305 key, absorb AAD (+ pad). */
void cc20p1305_enc_init(cc20p1305_enc_ctx *ctx,
                        const uint8_t key[CC20P1305_KEY_LEN],
                        const uint8_t nonce[CC20P1305_NONCE_LEN],
                        const uint8_t *aad, size_t aad_len);

/* Encrypt a segment (may be called repeatedly). in and out may alias (in-place). */
void cc20p1305_enc_update(cc20p1305_enc_ctx *ctx,
                          const uint8_t *in, uint8_t *out, size_t len);

/* Finish: pad ciphertext, absorb lengths, output 16-byte tag. */
void cc20p1305_enc_finish(cc20p1305_enc_ctx *ctx, uint8_t tag_out[CC20P1305_TAG_LEN]);

/* ---- Known-answer self test (RFC 8439 section 2.8.2). Returns 1 on pass. ---- */
int chacha20poly1305_selftest(void);

#endif /* INC_CHACHA20POLY1305_H_ */
