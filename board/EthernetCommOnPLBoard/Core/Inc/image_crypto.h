/*
 * image_crypto.h
 *
 * On-board image encryption: builds the "v2" encrypted envelope that the PC
 * image_crypto decryptor understands. Encrypts (latitude + longitude + JPEG)
 * so the geolocation is protected together with the image.
 *
 * This module is only compiled/used when CRYPTO_ENABLED == 1 (see crypto_config.h).
 * It does NOT touch the modem/AT/MQTT/DMA transmit code; publish_image_data()
 * calls it only on the encrypted path.
 *
 * v2 envelope layout (matches image_crypto/envelope.py on the PC side):
 *   [0..1]   magic 0xE2 0x5C
 *   [2]      version = 0x02
 *   [3]      algo_id
 *   [4]      key_id
 *   [5..8]   counter (uint32 big-endian)      -- replay protection
 *   [9..12]  ciphertext_len (uint32 BE)       -- = 16 (gps) + image_len
 *   [13]     nonce_len (12)
 *   [14]     tag_len   (16)
 *   [15.. ]  nonce (12)
 *   [.. ]    tag   (16)
 *   [.. ]    ciphertext = enc(lat8 + lon8) || enc(JPEG)
 * AAD (authenticated) = bytes [0 .. 15 + nonce_len).
 */

#ifndef INC_IMAGE_CRYPTO_H_
#define INC_IMAGE_CRYPTO_H_

#include <stdint.h>
#include <stddef.h>

/* Size of the non-image prefix produced on the wire before the image ciphertext:
 * fixed header (15) + nonce (12) + tag (16) + encrypted GPS (16) = 59 bytes. */
#define IMAGE_CRYPTO_PREFIX_LEN  59

/*
 * Encrypt an image in place and build the transmit prefix.
 *
 *   image_buffer : in/out. On success holds the IMAGE ciphertext (same length).
 *   image_len    : number of image (JPEG) bytes in image_buffer.
 *   latitude,
 *   longitude    : GPS to be encrypted with the image.
 *   prefix_out   : caller buffer >= IMAGE_CRYPTO_PREFIX_LEN; filled with
 *                  header + nonce + tag + encrypted-GPS (to send before image).
 *   prefix_len_out : receives IMAGE_CRYPTO_PREFIX_LEN on success.
 *
 * Returns 1 on success, 0 on failure (self-test failed / bad params).
 *
 * On the wire the full v2 envelope is: prefix_out (59 bytes) followed by the
 * image ciphertext (image_len bytes).
 */
int image_crypto_build_envelope(uint8_t *image_buffer, uint32_t image_len,
                                double latitude, double longitude,
                                uint8_t *prefix_out, uint32_t *prefix_len_out);

/*
 * Cooperative yield called between encryption segments. Weak no-op by default;
 * the application should override it to yield to the RTOS scheduler so the
 * network/keep-alive thread runs during a long (software-AES) encryption pass.
 */
void image_crypto_yield(void);

#endif /* INC_IMAGE_CRYPTO_H_ */
