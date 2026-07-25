/*
 * aes_gcm.h
 *
 * Self-contained software AES-256-GCM AEAD (no HAL / no external deps).
 * Portable C99; used on STM32F767 which has no AES hardware accelerator.
 *
 * Same AEAD shape as chacha20poly1305.h (256-bit key, 96-bit nonce, 128-bit tag)
 * so it plugs into the same v2 envelope; only algo_id differs.
 */

#ifndef INC_AES_GCM_H_
#define INC_AES_GCM_H_

#include <stdint.h>
#include <stddef.h>

#define AES_GCM_KEY_LEN    32
#define AES_GCM_NONCE_LEN  12
#define AES_GCM_TAG_LEN    16

/* ---- Streaming encrypt (allows in-place, multi-segment encryption) ---- */
typedef struct {
    uint8_t  rk[240];     /* AES-256 expanded round keys (15 * 16) */
    uint8_t  J0[16];      /* pre-counter block */
    uint8_t  ctr[16];     /* running counter block */
    uint8_t  ks[16];      /* current CTR keystream block */
    size_t   ks_pos;      /* 0..16 (16 => exhausted) */
    uint8_t  Y[16];       /* GHASH accumulator */
    uint8_t  gbuf[16];    /* partial GHASH block buffer (ciphertext) */
    size_t   gbuf_len;    /* 0..16 */
    uint64_t aad_len;     /* bytes */
    uint64_t ct_len;      /* bytes */
    uint64_t HL[16];      /* GHASH 4-bit multiply table (low halves) */
    uint64_t HH[16];      /* GHASH 4-bit multiply table (high halves) */
} aes256gcm_enc_ctx;

void aes256gcm_enc_init(aes256gcm_enc_ctx *ctx,
                        const uint8_t key[AES_GCM_KEY_LEN],
                        const uint8_t nonce[AES_GCM_NONCE_LEN],
                        const uint8_t *aad, size_t aad_len);

void aes256gcm_enc_update(aes256gcm_enc_ctx *ctx,
                          const uint8_t *in, uint8_t *out, size_t len);

void aes256gcm_enc_finish(aes256gcm_enc_ctx *ctx, uint8_t tag_out[AES_GCM_TAG_LEN]);

/* ---- One-shot API ---- */
void aes256gcm_encrypt(const uint8_t key[AES_GCM_KEY_LEN],
                       const uint8_t nonce[AES_GCM_NONCE_LEN],
                       const uint8_t *aad, size_t aad_len,
                       const uint8_t *plaintext, size_t pt_len,
                       uint8_t *ciphertext_out,
                       uint8_t tag_out[AES_GCM_TAG_LEN]);

/* Verify + decrypt. Returns 1 on success, 0 on authentication failure. */
int aes256gcm_decrypt(const uint8_t key[AES_GCM_KEY_LEN],
                      const uint8_t nonce[AES_GCM_NONCE_LEN],
                      const uint8_t *aad, size_t aad_len,
                      const uint8_t *ciphertext, size_t ct_len,
                      const uint8_t tag[AES_GCM_TAG_LEN],
                      uint8_t *plaintext_out);

/* Known-answer self test (NIST AES-256-GCM vector). Returns 1 on pass. */
int aes256gcm_selftest(void);

#endif /* INC_AES_GCM_H_ */
