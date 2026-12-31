/*
 * crypto_config.h
 *
 * Compile-time configuration for ON-BOARD image encryption.
 *
 * DEFAULT IS DISABLED (CRYPTO_ENABLED = 0), so the firmware builds and behaves
 * EXACTLY as the working plaintext pipeline until encryption is explicitly
 * turned on here. Turning it on does not change the modem/AT/MQTT/DMA code; it
 * only changes the bytes of the image payload (they become an encrypted v2
 * envelope that the PC image_crypto decryptor understands).
 */

#ifndef INC_CRYPTO_CONFIG_H_
#define INC_CRYPTO_CONFIG_H_

/* ====================================================================
 * 1) MASTER SWITCH — enable/disable on-board encryption
 *    0 = OFF (plaintext, identical to today)  [default]
 *    1 = ON  (transmit encrypted v2 envelope)
 * ==================================================================== */
#ifndef CRYPTO_ENABLED
#define CRYPTO_ENABLED  0      //1 for enabling encryption and 0 for disabling it
#endif

/* ====================================================================
 * 2) ALGORITHM SELECTION (must match a decryptor algo_id on the PC side)
 *      1 = ChaCha20-Poly1305 (default; best fit for STM32F767, no AES HW)
 *      2 = AES-256-GCM       (software; for FIPS/interop needs)
 *    Both are implemented in firmware and share the same v2 envelope; only the
 *    algo_id byte differs, and the PC decryptor auto-selects from it.
 * ==================================================================== */
#define CRYPTO_ALGO_CHACHA20_POLY1305  1
#define CRYPTO_ALGO_AES256_GCM         2

#ifndef CRYPTO_ALGO_ID
#define CRYPTO_ALGO_ID  CRYPTO_ALGO_AES256_GCM //CRYPTO_ALGO_CHACHA20_POLY1305  //CRYPTO_ALGO_AES256_GCM //
#endif

/* ====================================================================
 * 3) KEY SELECTION
 *    key_id is embedded in the envelope so the receiver picks the right key.
 *    The actual 32-byte key is defined in image_crypto.c (CRYPTO_KEY_BYTES).
 *    For production/defense this MUST come from secure storage (OTP / secure
 *    element), never a plaintext constant in flash.
 * ==================================================================== */
#ifndef CRYPTO_KEY_ID
#define CRYPTO_KEY_ID  1
#endif

/* ====================================================================
 * 4) NONCE SOURCE
 *    A unique 96-bit nonce per image is REQUIRED. Reusing a (key, nonce) pair
 *    breaks the cipher. Enable the STM32 hardware TRNG (RNG peripheral) for a
 *    real random nonce.
 *      CRYPTO_USE_HAL_RNG = 1  -> use HAL RNG (requires MX_RNG_Init + hrng)
 *      CRYPTO_USE_HAL_RNG = 0  -> counter-based fallback (NOT secure; dev only)
 * ==================================================================== */
#ifndef CRYPTO_USE_HAL_RNG
#define CRYPTO_USE_HAL_RNG  1
#endif

/* ====================================================================
 * 5) RUN THE KNOWN-ANSWER SELF-TEST BEFORE ENCRYPTING
 *    When 1, image_crypto refuses to encrypt if the RFC 8439 self-test fails.
 * ==================================================================== */
#ifndef CRYPTO_RUN_SELFTEST
#define CRYPTO_RUN_SELFTEST  1
#endif

/* ====================================================================
 * 6) RTOS YIELD DURING IMAGE ENCRYPTION
 *    Software AES-256-GCM is CPU-heavy; encrypting a whole image in one
 *    uninterrupted burst can starve the network/keep-alive thread and drop the
 *    modem link. The image is encrypted in segments of this many bytes, calling
 *    image_crypto_yield() between segments so other threads get the CPU.
 *    (ChaCha20-Poly1305 is light; the segmenting is harmless there too.)
 * ==================================================================== */
#ifndef CRYPTO_YIELD_SEGMENT_BYTES
#define CRYPTO_YIELD_SEGMENT_BYTES  2048 //8192
#endif

#endif /* INC_CRYPTO_CONFIG_H_ */
