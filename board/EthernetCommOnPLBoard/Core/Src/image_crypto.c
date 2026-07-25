/*
 * image_crypto.c
 *
 * On-board image encryption: builds the v2 encrypted envelope (see image_crypto.h).
 * Only meaningful when CRYPTO_ENABLED == 1. Encrypts latitude + longitude + JPEG
 * and produces a transmit prefix; the image ciphertext is written back into
 * image_buffer in place (to avoid a second large RAM buffer).
 *
 * The AEAD algorithm is selected at compile time by CRYPTO_ALGO_ID
 * (crypto_config.h): ChaCha20-Poly1305 (1) or AES-256-GCM (2). Both use a
 * 12-byte nonce and 16-byte tag and the identical v2 envelope; only algo_id
 * differs on the wire, and the PC decryptor auto-selects from it.
 */

#include "crypto_config.h"
#include "image_crypto.h"
#include <string.h>
#include "stm32f7xx_hal.h"
#include "stm32f7xx_hal_rng.h"


/* ---- Select the AEAD provider by algorithm id (uniform interface) ---- */
#if (CRYPTO_ALGO_ID == CRYPTO_ALGO_AES256_GCM)
  #include "aes_gcm.h"
  typedef aes256gcm_enc_ctx aead_enc_ctx_t;
  #define AEAD_INIT      aes256gcm_enc_init
  #define AEAD_UPDATE    aes256gcm_enc_update
  #define AEAD_FINISH    aes256gcm_enc_finish
  #define AEAD_SELFTEST  aes256gcm_selftest
  #define AEAD_NONCE_LEN AES_GCM_NONCE_LEN
  #define AEAD_TAG_LEN   AES_GCM_TAG_LEN
#else
  #include "chacha20poly1305.h"
  typedef cc20p1305_enc_ctx aead_enc_ctx_t;
  #define AEAD_INIT      cc20p1305_enc_init
  #define AEAD_UPDATE    cc20p1305_enc_update
  #define AEAD_FINISH    cc20p1305_enc_finish
  #define AEAD_SELFTEST  chacha20poly1305_selftest
  #define AEAD_NONCE_LEN CC20P1305_NONCE_LEN
  #define AEAD_TAG_LEN   CC20P1305_TAG_LEN
#endif

#if CRYPTO_USE_HAL_RNG
#include "main.h"                 /* for RNG_HandleTypeDef / HAL_RNG_* */
extern RNG_HandleTypeDef hrng;    /* provided by CubeMX when RNG is enabled */
#endif

/* ----------------------------------------------------------------------------
 * KEY MATERIAL
 * WARNING: placeholder key. For production/defense, load from secure storage
 * (STM32 OTP / secure element), never a plaintext constant in flash. The value
 * here must match the key with the same key_id in the PC image_crypto keys.json.
 * -------------------------------------------------------------------------- */
static const uint8_t CRYPTO_KEY_BYTES[32] = {
    0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,
    0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
};

/* Per-image replay counter. NOTE: for real replay protection this must be
 * persisted across reboots (e.g. in flash/backup RAM). Kept in RAM here. */
static uint32_t s_image_counter = 0;

/*
 * Cooperative yield called between encryption segments. Default is a no-op
 * (weak). The application provides a strong override that yields to the RTOS
 * scheduler (e.g. tx_thread_relinquish()) so the network/keep-alive thread runs
 * during a long encryption pass. See ImageTransferThroughSIM.c.
 */
__attribute__((weak)) void image_crypto_yield(void) { }

static void store32_be(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v >> 24);
    p[1] = (uint8_t)(v >> 16);
    p[2] = (uint8_t)(v >> 8);
    p[3] = (uint8_t)(v);
}

static int gen_nonce(uint8_t *nonce, size_t len)
{
#if CRYPTO_USE_HAL_RNG
    size_t i;
    for (i = 0; i < len; i += 4) {
        uint32_t r;
        size_t c = (len - i < 4) ? (len - i) : 4;
        if (HAL_RNG_GenerateRandomNumber(&hrng, &r) != HAL_OK) return 0;
        memcpy(nonce + i, &r, c);
    }
    return 1;
#else
    /* Development fallback ONLY — NOT cryptographically secure.
     * Derives a changing nonce from the image counter; do not use in the field. */
    size_t i;
    uint32_t seed = ++s_image_counter * 2654435761u;
    for (i = 0; i < len; i++) {
        seed = seed * 1664525u + 1013904223u;
        nonce[i] = (uint8_t)(seed >> 24);
    }
    return 1;
#endif
}

int image_crypto_build_envelope(uint8_t *image_buffer, uint32_t image_len,
                                double latitude, double longitude,
                                uint8_t *prefix_out, uint32_t *prefix_len_out)
{
    uint8_t nonce[AEAD_NONCE_LEN];
    uint8_t tag[AEAD_TAG_LEN];
    uint8_t gps_plain[16];
    uint8_t gps_ct[16];
    uint8_t aad[15 + AEAD_NONCE_LEN];
    aead_enc_ctx_t ctx;
    uint32_t counter;
    uint32_t ciphertext_len;
    uint8_t *p;

    if (image_buffer == NULL || prefix_out == NULL || prefix_len_out == NULL) return 0;

#if CRYPTO_RUN_SELFTEST
    /* Run the known-answer self-test ONCE (first image), not every image, to
     * avoid a repeated CPU/stack cost per frame. Still refuses to encrypt if the
     * cipher is broken. */
    {
        static uint8_t selftest_ok = 0;   /* 0=untested, 1=passed, 2=failed */
        if (selftest_ok == 0) selftest_ok = AEAD_SELFTEST() ? 1 : 2;
        if (selftest_ok != 1) return 0;
    }
#endif

    counter = ++s_image_counter;
    ciphertext_len = 16u + image_len;             /* GPS(16) + image */

    if (!gen_nonce(nonce, sizeof(nonce))) return 0;

    /* Plaintext GPS prefix: lat (LE double) + lon (LE double). */
    memcpy(&gps_plain[0], &latitude, 8);
    memcpy(&gps_plain[8], &longitude, 8);

    /* Build AAD = fixed header (15) + nonce (12), identical to PC envelope.py. */
    p = aad;
    *p++ = 0xE2; *p++ = 0x5C;                      /* magic */
    *p++ = 0x02;                                   /* version */
    *p++ = (uint8_t)CRYPTO_ALGO_ID;                /* algo_id */
    *p++ = (uint8_t)CRYPTO_KEY_ID;                 /* key_id */
    store32_be(p, counter); p += 4;               /* counter */
    store32_be(p, ciphertext_len); p += 4;        /* ciphertext_len */
    *p++ = (uint8_t)AEAD_NONCE_LEN;               /* nonce_len */
    *p++ = (uint8_t)AEAD_TAG_LEN;                 /* tag_len */
    memcpy(p, nonce, AEAD_NONCE_LEN);             /* nonce */

    /* Encrypt: GPS prefix, then image in place. Tag covers GPS_ct + image_ct.
     * The image is processed in segments with a yield between them so a long
     * (software-AES) encryption pass does not starve the network/keep-alive
     * thread and drop the modem link. */
    AEAD_INIT(&ctx, CRYPTO_KEY_BYTES, nonce, aad, sizeof(aad));
    AEAD_UPDATE(&ctx, gps_plain, gps_ct, sizeof(gps_plain));
    {
        uint32_t off = 0;
        while (off < image_len) {
            uint32_t seg = image_len - off;
            if (seg > (uint32_t)CRYPTO_YIELD_SEGMENT_BYTES) seg = (uint32_t)CRYPTO_YIELD_SEGMENT_BYTES;
            AEAD_UPDATE(&ctx, image_buffer + off, image_buffer + off, seg);
            off += seg;
            image_crypto_yield();
        }
    }
    AEAD_FINISH(&ctx, tag);

    /* Assemble transmit prefix = header(15) + nonce(12) + tag(16) + gps_ct(16). */
    p = prefix_out;
    memcpy(p, aad, sizeof(aad)); p += sizeof(aad);   /* header(15)+nonce(12) = 27 */
    memcpy(p, tag, AEAD_TAG_LEN); p += AEAD_TAG_LEN;
    memcpy(p, gps_ct, sizeof(gps_ct)); p += sizeof(gps_ct);

    *prefix_len_out = (uint32_t)(p - prefix_out);    /* = IMAGE_CRYPTO_PREFIX_LEN (59) */
    return 1;
}
