/*
 * SMSThrougheSIM.c
 *
 *  Created on: Aug 2, 2025
 *      Author: Raghu Devisetti
 */

/* Includes ------------------------------------------------------------------*/
#include "main.h"
#include "string.h"
#include <stdbool.h>
#include <stdio.h>
#include <stdint.h>
#include "SMSThroughSIM.h"
#include "ImageTransfer.h"
#include "tx_api.h"

/* USER CODE END PM */
#define TEMP_BUF_SIZE 100   // adjust as needed
/* Private function prototypes -----------------------------------------------*/

bool receive_response_wait_for(const char *expected, char *out_buf, uint16_t buf_size, uint32_t timeout_ms);
void send_sms(const char *phone_number, const char *message);
bool publish_data(const char *databuf, uint32_t dataLen);
bool parse_data(const char *buf, size_t buf_size, uint16_t old_pos, uint16_t new_pos, const char *expected);
bool send_at_command(const char *cmd);
char *my_strstr(const char *haystack, const char *needle);
const char *dma_strstr_nocopy_1(const char *buf, size_t buf_size, size_t old_pos, size_t new_pos,
                              const char *needle);
const char *dma_strstr_nocopy(const char *buf, size_t buf_size, size_t old_pos, size_t new_pos,
                              const char *needle);

uint32_t not_rcvd_count = 0;
TX_SEMAPHORE tx_complete_semaphore;
//uint32_t old_pos = 0, new_pos = 0;

/* Private variables ---------------------------------------------------------*/

bool send_at_command(const char *cmd)
{
    if (HAL_UART_Transmit_DMA(&huart3, (uint8_t *)cmd, strlen(cmd)) != HAL_OK)
    {
        return false;  // transmission failed immediately
    }

    // Wait until transmission completes (signaled by callback)
    if (tx_semaphore_get(&tx_complete_semaphore, 1000) != TX_SUCCESS)  // 1s timeout
    {
        return false;  // timed out
    }

    return true;  // success
}

void HAL_UART_TxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART3)   // check which UART triggered
    {
        // Transmission complete for USART3
    	/* Release semaphore to signal transmission complete */
    	tx_semaphore_put(&tx_complete_semaphore);
    }
}

void start_USART_DMA(UART_HandleTypeDef *huart, const char *responseBuffer, uint32_t buf_size)
{
	HAL_UART_Receive_DMA(&huart3, responseBuffer, buf_size);  // start once
	//old_pos = buf_size - __HAL_DMA_GET_COUNTER(huart3.hdmarx);
}

void send_image_data_to_pc(const char *cmd, uint32_t len)
{
  HAL_UART_Transmit(&huart1, (uint8_t *)cmd, len, HAL_MAX_DELAY);
}

bool publish_data(const char *databuf, uint32_t dataLen)
{
	uint8_t ctrlZ = 0x1A;

	if (HAL_UART_Transmit_DMA(&huart3, (uint8_t *)databuf, dataLen) != HAL_OK)
	{
		return false;  // transmission failed immediately
	}

	// Wait until transmission completes (signaled by callback)
	if (tx_semaphore_get(&tx_complete_semaphore, 1000) != TX_SUCCESS)  // 1s timeout
	{
		return false;  // timed out
	}

	// Signal end of MQTT payload
	if (HAL_UART_Transmit_DMA(&huart3, (uint8_t *)&ctrlZ, 1) != HAL_OK)
	{
		return false;  // transmission failed immediately
	}

	// Wait until transmission completes (signaled by callback)
	if (tx_semaphore_get(&tx_complete_semaphore, 1000) != TX_SUCCESS)  // 1s timeout
	{
		return false;  // timed out
	}

	if (!receive_response_wait_for("+QMTPUBEX: 0,0,0", response, RX_BUFFER_SIZE, 2000))
	{
		printf("Failed to publish the data\r\n");
		errorStepNumber = 13;
		state = TOPIC_PUBLISH_DATA_FAILED;

		return false;
	}

	state = TOPIC_PUBLISH_DATA_SUCCESS;
	return true;
}

bool receive_response_wait_for(const char *expected, char *out_buf, uint16_t buf_size, uint32_t timeout_ms)
{
    uint32_t tickstart = 0;
    volatile uint16_t old_pos = 0;
    volatile uint16_t new_pos;
    uint32_t tickend = 0;
    uint32_t diff = 0;

    old_pos = buf_size - __HAL_DMA_GET_COUNTER(huart3.hdmarx);
    tickstart = HAL_GetTick();
    while (diff < timeout_ms)
    {
        new_pos = buf_size - __HAL_DMA_GET_COUNTER(huart3.hdmarx);

        if (new_pos != old_pos)
        {
            if (parse_data(out_buf, buf_size, old_pos, new_pos, expected))
            {
//            	send_circular_block_to_pc(out_buf, buf_size, old_pos, new_pos);
            	old_pos = new_pos;
                return true;  // ✅ expected string found
            }
        }

        tickend = HAL_GetTick();
		if(tickend >= tickstart)
		{
			// optional: reset tickstart only if you want inactivity timeout
			diff = tickend - tickstart;
		}
		else
		{
			diff = (UINT32_MAX - tickstart) + tickend + 1u;
		}
    }

//    send_circular_block_to_pc(out_buf, buf_size, old_pos, new_pos);

    //if (parse_data(out_buf, buf_size, old_pos, new_pos, expected))
	//{
    //	old_pos = new_pos;
	//	return true;  // ✅ expected string found
	//}
    old_pos = new_pos;
    return false;  // timeout expired
}

bool parse_data(const char *buf, size_t buf_size, volatile uint16_t old_pos, volatile uint16_t new_pos,
                const char *expected)
{
    char *result = NULL;
    uint32_t expLen = strlen(expected);

    // Sanity check
    if (!buf || !expected || expLen == 0) {
        return false;
    }

    // Use the wrap around safe search directly
    result = dma_strstr_nocopy(buf, buf_size, old_pos, new_pos, expected);

    // Return true if found, false otherwise
    return (result != NULL);
}

const char *dma_strstr_nocopy(const char *buf, size_t buf_size,
                              size_t old_pos, size_t new_pos,
                              const char *needle)
{
    if (!buf || !needle) return NULL;

    size_t nlen = strlen(needle);
    if (nlen == 0) return &buf[old_pos];  // mimic strstr()

    // Compute region length
    size_t region_len = (new_pos >= old_pos)
                        ? (new_pos - old_pos)
                        : (buf_size - old_pos + new_pos);

    if (nlen > region_len) return NULL;

    // Walk through region
    for (size_t i = 0; i < region_len; i++) {
        size_t match = 1;
        for (size_t j = 0; j < nlen; j++) {
            size_t idx = (old_pos + i + j) % buf_size;
            if (buf[idx] != needle[j]) {
                match = 0;
                break;
            }
        }
        if (match) {
            size_t pos = (old_pos + i) % buf_size;
            return &buf[pos];  // pointer to start of match in DMA buffer
        }
    }

    return NULL; // not found
}

// --- Function Definition ---
const char *dma_strstr_nocopy_1(const char *buf, size_t buf_size, size_t old_pos, size_t new_pos,
                              const char *needle)
{
    if (!buf || !needle) return NULL;

    size_t nlen = strlen(needle);
    size_t i = 0;
    size_t j = 0;
    size_t idx = 0;
    if (nlen == 0) return &buf[old_pos];  // mimic strstr()

    // Compute region length
    size_t region_len = (new_pos >= old_pos)
                        ? (new_pos - old_pos)
                        : (buf_size - old_pos + new_pos);

    if (nlen > region_len) return NULL;

    // Walk through region
    for (i = 0; i < region_len; i++) {
        size_t match = 1;
        for (j = 0; j < nlen; j++) {
            idx = (old_pos + i + j) % buf_size;
            if (buf[idx] != needle[j]) {
                match = 0;
                break;
            }
        }
        if (match) {
            size_t pos = (old_pos + i) % buf_size;
            return &buf[pos];  // pointer to start of match in DMA buffer
        }
    }

    return NULL; // not found
}

// Custom strstr implementation
char *my_strstr(const char *haystack, const char *needle)
{
    if (!*needle)
    {
        // Empty needle matches at start
        return (char *)haystack;
    }

    for (const char *h = haystack; *h; h++)
    {
        const char *h_iter = h;
        const char *n_iter = needle;

        // Compare characters one by one
        while (*h_iter && *n_iter && (*h_iter == *n_iter)) {
            h_iter++;
            n_iter++;
        }

        if (!*n_iter)
        {
            // Reached end of needle → match found
            return (char *)h;
        }
    }

    return NULL; // No match
}

void send_sms(const char *phone_number, const char *message)
{
    // Uses global DMA response buffer (do not shadow with uninitialized local array)

    // Step 1: Check communication
    send_at_command("AT\r\n");

    if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
    {
        printf("Modem not responding to AT\r\n");
        return;
    }

    // Step 2: Set SMS text mode
    send_at_command("AT+CMGF=1\r\n");

    if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
    {
        printf("Failed to set text mode\r\n");
        return;
    }

    // Step 3: Query the network registration status of the modem
	send_at_command("AT+CREG?\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
	{
		printf("Failed to set text mode\r\n");
		return;
	}

	// Step 4: Check the signal quality
	send_at_command("AT+CSQ\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
	{
		printf("Failed to set text mode\r\n");
		return;
	}

    // Step 3: Set character set (optional)
    send_at_command("AT+CSCS=\"GSM\"\r\n");

    receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000);  // Optional check

    // Step 4: Start sending SMS
    char cmd[64];
    snprintf(cmd, sizeof(cmd), "AT+CMGS=\"%s\"\r\n", phone_number);
    send_at_command(cmd);

    // Wait for '>' prompt
    if (!receive_response_wait_for(">", response, RX_BUFFER_SIZE, 3000))
    {
        printf("No > prompt for message entry\r\n");
        return;
    }

    // Step 5: Send message text and CTRL+Z
    send_at_command(message);
    HAL_Delay(100);  // 🔧 Allow message buffer to flush

    uint8_t ctrl_z = 0x1A;
    HAL_UART_Transmit(&huart3, &ctrl_z, 1, HAL_MAX_DELAY);

    // Wait for final OK
    if (receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 5000))
    {
        printf("SMS sent successfully\r\n");
    }
    else
    {
        printf("SMS failed or no OK\r\n");
    }
}
