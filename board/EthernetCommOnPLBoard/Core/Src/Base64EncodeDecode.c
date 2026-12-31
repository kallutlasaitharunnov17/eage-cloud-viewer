/*
 * Base64EncodeDecode.c
 *
 *  Created on: Aug 27, 2025
 *      Author: Dell
 */

#include <stdint.h>
#include <stddef.h>
#include <string.h>

// Base64 character set
static const char base64_table[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

// Reverse lookup table for Base64 decoding
static const int B64index[256] = {
    [0 ... 255] = -1,
    ['A']=0,  ['B']=1,  ['C']=2,  ['D']=3,  ['E']=4,  ['F']=5,  ['G']=6,  ['H']=7,
    ['I']=8,  ['J']=9,  ['K']=10, ['L']=11, ['M']=12, ['N']=13, ['O']=14, ['P']=15,
    ['Q']=16, ['R']=17, ['S']=18, ['T']=19, ['U']=20, ['V']=21, ['W']=22, ['X']=23,
    ['Y']=24, ['Z']=25,
    ['a']=26, ['b']=27, ['c']=28, ['d']=29, ['e']=30, ['f']=31, ['g']=32, ['h']=33,
    ['i']=34, ['j']=35, ['k']=36, ['l']=37, ['m']=38, ['n']=39, ['o']=40, ['p']=41,
    ['q']=42, ['r']=43, ['s']=44, ['t']=45, ['u']=46, ['v']=47, ['w']=48, ['x']=49,
    ['y']=50, ['z']=51,
    ['0']=52, ['1']=53, ['2']=54, ['3']=55, ['4']=56, ['5']=57, ['6']=58, ['7']=59,
    ['8']=60, ['9']=61, ['+']=62, ['/']=63
};

/**
 * @brief Encode binary data to Base64
 * @param input      Pointer to binary data (e.g., JPEG array)
 * @param input_len  Length of binary data
 * @param output     Pointer to buffer for Base64 text (must be big enough!)
 * @return           Number of characters written (not including null terminator)
 */
size_t base64_encode(const uint8_t *input, size_t input_len, char *output) {
    size_t i = 0, j = 0;
    uint32_t octet_a, octet_b, octet_c, triple;

    while (i < input_len) {
        octet_a = i < input_len ? input[i++] : 0;
        octet_b = i < input_len ? input[i++] : 0;
        octet_c = i < input_len ? input[i++] : 0;

        triple = (octet_a << 16) | (octet_b << 8) | octet_c;

        output[j++] = base64_table[(triple >> 18) & 0x3F];
        output[j++] = base64_table[(triple >> 12) & 0x3F];
        output[j++] = (i > input_len + 1) ? '=' : base64_table[(triple >> 6) & 0x3F];
        output[j++] = (i > input_len) ? '=' : base64_table[triple & 0x3F];
    }

    output[j] = '\0'; // Null terminate the string
    return j;
}

/**
 * @brief Decode a Base64 string into binary data
 * @param input   Null-terminated Base64 string
 * @param output  Pointer to buffer for decoded bytes
 * @return        Number of bytes written into output
 */
size_t base64_decode(const char *input, uint8_t *output) {
    int len = strlen(input);
    int pad = 0;

    if (len >= 1 && input[len-1] == '=') pad++;
    if (len >= 2 && input[len-2] == '=') pad++;

    size_t out_len = (len * 3) / 4 - pad;

    size_t j = 0;
    uint32_t buf = 0;
    int bits = 0;

    for (int i = 0; i < len; i++) {
        int c = (unsigned char)input[i];
        if (c == '=' || B64index[c] == -1) continue; // skip invalid chars

        buf = (buf << 6) + B64index[c];
        bits += 6;

        if (bits >= 8) {
            bits -= 8;
            output[j++] = (buf >> bits) & 0xFF;
        }
    }

    return out_len;
}

/*
 * #define BASE64_BUFFER_SIZE 7000
char base64_output[BASE64_BUFFER_SIZE];
uint8_t decoded_data[5000];  // adjust as needed

// Suppose `imageData` contains JPEG bytes and `imageData_len` is its size

int main(void) {
    // Encode JPEG
    size_t encoded_len = base64_encode(imageData, imageData_len, base64_output);

    // Decode back to binary
    size_t decoded_len = base64_decode(base64_output, decoded_data);

    printf("Original size: %u\n", imageData_len);
    printf("Encoded size: %zu\n", encoded_len);
    printf("Decoded size: %zu\n", decoded_len);

    // Verify
    if (decoded_len == imageData_len && memcmp(imageData, decoded_data, imageData_len) == 0) {
        printf("✅ Decode successful, data matches original!\n");
    } else {
        printf("❌ Decode failed, mismatch!\n");
    }

    return 0;
}
⚡ Notes
*/
