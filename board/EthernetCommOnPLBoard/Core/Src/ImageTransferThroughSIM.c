/*
 * ImageTransferThroughSIM.c
 *
 *  Created on: Aug 16, 2025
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
#include "tx_port.h"
#include "gps.h"
#include "crypto_config.h"
#if CRYPTO_ENABLED
#include "image_crypto.h"
#include "tx_api.h"
/*
 * Strong override of the crypto yield hook: give the CPU back to the ThreadX
 * scheduler between encryption segments so the network/keep-alive thread runs
 * during a long software-AES encryption pass. tx_thread_relinquish() returns
 * immediately if nothing else is ready, so it adds no fixed delay.
 */
void image_crypto_yield(void)
{
    tx_thread_relinquish();
}
#endif

unsigned char temp_buffer[CHUNK_SIZE+100] = {0};

//JPEG image data
unsigned char jpeg_data[IMAGE_TRANSFER_BUFFER_SIZE];
extern ULONG image_length_global;
/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */
/* USER CODE END PM */

uint8_t count = 0;
uint16_t idx = 0;
uint16_t length_of_message = 0;
eState_t state = NO_MESSAGE;
uint32_t errorStepNumber = 0;
uint32_t len_offset = 0;
uint32_t total_data_length = 0;
uint32_t image_offset = 0;
uint8_t response[RX_BUFFER_SIZE] = {0};
char cmd[128] = {0};
uint32_t imageTransmittedCount = 0;
uint32_t chunk_num = 0;
uint32_t remaining_image_size = 0;
uint32_t chunk_size = 0;
uint32_t total_image_size = 0;
extern uint8_t image_buffer[IMAGE_BUFFER_SIZE];
extern char baseClientId[20];
extern uint32_t clientIdCount;
extern uint32_t gcrc;
extern QIACT_Info_t info;
extern GPS_t gps;

/* Private function prototypes -----------------------------------------------*/
void transfer_image(const char *mqtt_broker_hostname, const char *apn);
bool parse_csq_response(const char *response);
int parse_qiact_response(const char *resp, QIACT_Info_t *info);
void publish_image_data();

/* Private variables ---------------------------------------------------------*/

bool parse_csq_response(const char *response)
{
    char *ptr;
    int rssi = -1, ber = -1;
    bool retVal = true;

    // Find "+CSQ:" in response
    ptr = strstr(response, "+CSQ:");
    if (ptr != NULL)
    {
        // Parse the values
        if (sscanf(ptr, "+CSQ: %d,%d", &rssi, &ber) == 2)
        {
            // Convert RSSI value to dBm (optional)
            int rssi_dbm;
            if (rssi == 99)
            {
                rssi_dbm = -113; // Not known
                retVal = false;
            }
            else
            {
                rssi_dbm = -113 + (2 * rssi);
            }
        }
        else
        {
        	retVal = false;
        }
    }
    else
    {
    	retVal = false;
    }

    return retVal;
}

// Parse QIACT response
int parse_qiact_response(const char *resp, QIACT_Info_t *info)
{
    // Look for the +QIACT line
    const char *ptr = strstr(resp, "+QIACT:");
    if (ptr == NULL) {
        return -1;  // Not found
    }

    // Expected format: +QIACT: <cid>,<bearer_type>,<status>,"<IP>"
    // Example:         +QIACT: 1,1,1,"10.122.45.201"
    int cid, bearer, stat;
    char ip[32];

    int parsed = sscanf(ptr, "+QIACT: %d,%d,%d,\"%31[^\"]\"",
                        &cid, &bearer, &stat, ip);

    if (parsed == 4) {
        info->cid = cid;
        info->bearer_type = bearer;
        info->status = stat;
        strncpy(info->ip_addr, ip, sizeof(info->ip_addr));
        info->ip_addr[sizeof(info->ip_addr) - 1] = '\0';
        return 0;  // Success
    }

    return -2;  // Parsing failed
}

void transfer_image(const char *mqtt_broker_hostname, const char *apn)
{
	char* buf_str = NULL;
	uint32_t offset = 0;
	char ipaddr[16] = {0};
	uint32_t i = 0;
	int dataSize = 0;
	dataSize = sizeof(jpeg_data);

	HAL_Delay(2000);
	HAL_GPIO_WritePin(GPIOD, GPIO_PIN_7, GPIO_PIN_RESET);
	HAL_Delay(1000);
	HAL_GPIO_WritePin(GPIOD, GPIO_PIN_7, GPIO_PIN_SET);
	HAL_Delay(7000);

	//start of jpeg image
	jpeg_data[0] = 0xFF;
	jpeg_data[1] = 0xD8;
	jpeg_data[2] = 0xFF;

	//end of jpeg image
	jpeg_data[dataSize - 2] = 0xFF;
	jpeg_data[dataSize - 1] = 0xD9;

	start_USART_DMA(&huart3, response, RX_BUFFER_SIZE);

    // Step 1: Check communication
	// Command: AT<CR><LF>
    send_at_command("AT\r\n");

    //if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
    if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 3000))
    {
        printf("Modem not responding to AT\r\n");
        errorStepNumber = 1;
        state = CONNECTION_TO_EC200U_NOT_OK;
        //return;
    }
    else
	{
		state = CONNECTION_TO_EC200U_OK;
	}

    HAL_Delay(100);

    // Step 1: Check communication
	// Command: AT<CR><LF>
	send_at_command("AT\r\n");

	//if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 3000))
	{
		printf("Modem not responding to AT\r\n");
		errorStepNumber = 1;
		state = CONNECTION_TO_EC200U_NOT_OK;
		//return;
	}
	else
	{
		state = CONNECTION_TO_EC200U_OK;
	}

	HAL_Delay(100);

    // Step 2: Check signal quality
	// Command: AT+CSQ<CR><LF>
	send_at_command("AT+CSQ\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
	{
		printf("Failed to check signal quality\r\n");
		errorStepNumber = 2;
		state = SIGNAL_QUALITY_NOT_OK;
		return;
	}
	else if(!parse_csq_response(response))
	{
		errorStepNumber = 2;
		state = SIGNAL_QUALITY_NOT_OK;
		return;
	}
	else
	{
		state = SIGNAL_QUALITY_OK;
	}

    HAL_Delay(100);

    // Step 3: Check if the SIM card is detected and ready
    // Command: AT+CPIN?<CR><LF>
    send_at_command("AT+CPIN?\r\n");

    if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
    {
       printf("Check SIM failed\r\n");
        errorStepNumber = 3;
        state = SIM_CARD_NOT_DETECTED;
        return;
    }
    else
	{
		state = SIM_CARD_DETECTED;
	}

    HAL_Delay(100);

    // Step 4: Ask for the network registration status
    // Command: AT+CREG?<CR><LF>
	send_at_command("AT+CREG?\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
	{
		printf("Failed to check the network registration status\r\n");
		errorStepNumber = 4;
		state = NETWORK_REGISTRATION_STATUS_CHECK_FAILED;
		return;
	}
	else
	{
		state = NETWORK_REGISTRATION_STATUS_CHECK_SUCCESSFUL;
	}

	HAL_Delay(100);

	// Step 5: Check if the modem is attached to the packet-switched (PS) service (i.e. data network).
	// Command: AT+CGATT?<CR><LF>
	send_at_command("AT+CGATT?\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
	{
		printf("Failed to check if the modem is attached to the packet-switched (PS) service.\r\n");
		errorStepNumber = 5;
		state = ATTACH_TO_PSN_FAILED;
		return;
	}
	else
	{
		state = ATTACH_TO_PSN_SUCCESSFUL;
	}

	HAL_Delay(100);

    // Step 6: Deactivate previous PDP if any
    // Command: AT+QIDEACT=1<CR><LF>

    send_at_command("AT+QIDEACT=1\r\n");

    if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 3000))
	{
		printf("Failed to deactivate previous PDP if any\r\n");
		errorStepNumber = 6;
		state = DEACTIVATE_PREVIOUS_PDP_CONTEXT_FAILED;
		return;
	}
    else
	{
		state = DEACTIVATE_PREVIOUS_PDP_CONTEXT_SUCCESS;
	}

    HAL_Delay(1000);

    // Step 7: Set PDP context
	// Command: AT+QICSGP=1,1,"jionet","","",1<CR><LF> -- in case of Jio SIM (or)
    // Command: AT+QICSGP=1,1,"airtelgprs.com","","",1<CR><LF> -- in case of Airtel SIM
	snprintf(cmd, sizeof(cmd), "AT+QICSGP=1,1,\"%s\",\"\",\"\",1\r\n", apn);
	send_at_command(cmd);

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to set PDP context\r\n");
		errorStepNumber = 7;
		state = SET_PDP_CONTEXT_FAILED;
		return;
	}
	else
	{
		state = SET_PDP_CONTEXT_SUCCESS;
	}

	HAL_Delay(1000);

	// Step 8: Activate PDP
	// Command: AT+QIACT=1 <CR><LF>
	send_at_command("AT+QIACT=1\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to activate PDP\r\n");
		errorStepNumber = 8;
		state = ACTIVATE_PDP_FAILED;
		return;
	}
	else
	{
		state = ACTIVATE_PDP_SUCCESS;
	}

	HAL_Delay(1000);

	// Step 9: Check IP address assigned
	// Command: AT+QIACT?<CR><LF>
	send_at_command("AT+QIACT?\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 2000))
	{
		printf("Failed to check IP address assigned\r\n");
		errorStepNumber = 9;
		state = IP_ADDRESS_ACQUIRE_FAILED;
		return;
	}
	else
	{
		parse_qiact_response(response, &info);
		state = IP_ADDRESS_ACQUIRE_SUCCESS;
	}

	HAL_Delay(1000);

	// Step 10: Configure MQTT client (session 0, TCP, broker IP/port)
	// Command: AT+QMTOPEN=0,"test.mosquitto.org",1883<CR><LF>
	//snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,%s\r\n", mqtt_broker_hostname);
	//snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,\"test.mosquitto.org\",1883\r\n");
	snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,\"broker.hivemq.com\",1883\r\n");
	send_at_command(cmd);

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to configure MQTT client\r\n");
		errorStepNumber = 10;
		return;
	}
	else
	{
		state = OPEN_CONNECTION_SUCCESS;
	}
	HAL_Delay(3000);

	// Step 11: Connect with client(sender) ID
	// Command: AT+QMTCONN=0,"client_id_sendereage"<CR><LF>
	snprintf(cmd, sizeof(cmd), "AT+QMTCONN=0,\"%s%u\"\r\n", baseClientId, clientIdCount);
	send_at_command(cmd);

	if (!receive_response_wait_for("+QMTCONN: 0,0,0", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to connect with client(sender) ID\r\n");
		errorStepNumber = 11;
		return;
	}
	else
	{
		state = CONNECTION_SUCCESS;
	}

	HAL_Delay(1000);

	// Step 12: Check the MQTT client connection status for each MQTT session.
	// Command: AT+QMTCONN?<CR><LF>
	send_at_command("AT+QMTCONN?\r\n");

	if (!receive_response_wait_for("+QMTCONN: 0,1", response, RX_BUFFER_SIZE, 3000))
	{
		if (strstr((const char*)response, "+QMTCONN: 0,3") == NULL)
		{
			printf("Failed to deactivate previous PDP if any\r\n");
			errorStepNumber = 12;
			return;
		}
		else
		{
			state = CONNECTION_CHECK_SUCCESS;
		}
	}

	HAL_Delay(1000);

	return;
}

#if CRYPTO_ENABLED
/*
 * Encrypted transmit path (only compiled when CRYPTO_ENABLED == 1).
 * Encrypts (lat + lon + image) into a v2 envelope and streams it over the SAME
 * modem/AT/MQTT mechanism. Chunk framing here is [chunk_id][len_hi][len_lo][data];
 * the receiver concatenates the data slices to rebuild the envelope, then decrypts.
 * The plaintext path below is left completely unchanged.
 */
static void publish_image_data_encrypted(void)
{
	uint8_t cmd[128];
	uint8_t topic[64];
	uint8_t prefix[IMAGE_CRYPTO_PREFIX_LEN];
	uint32_t prefix_len = 0;
	uint32_t env_total;
	uint32_t sent = 0;
	uint32_t chunk_num_local = 0;

	/* Encrypt image in place and build the 59-byte prefix (header+nonce+tag+gps_ct). */
	if (!image_crypto_build_envelope(image_buffer, total_image_size,
									 gps.latitude, gps.longitude,
									 prefix, &prefix_len))
	{
		printf("Image encryption failed (self-test or RNG)\r\n");
		errorStepNumber = 13;
		state = TOPIC_PUBLISH_FAILED;
		return;
	}

	env_total = prefix_len + total_image_size;   /* full v2 envelope size */
	/* NOTE: no CRC pass here. The AEAD tag (inside the envelope) is the integrity
	 * check for encrypted images, and a bit-by-bit CRC over the whole ciphertext
	 * is a large no-yield CPU burst that can starve the network/keep-alive thread. */
	snprintf((char *)topic, sizeof(topic), "image/data");

	while (sent < env_total)
	{
		uint32_t payload = env_total - sent;
		uint32_t copied = 0;
		uint32_t pos;

		if (payload > (uint32_t)(CHUNK_SIZE - 3)) payload = (uint32_t)(CHUNK_SIZE - 3);

		memset(cmd, 0, sizeof(cmd));
		snprintf((char *)cmd, sizeof(cmd), "AT+QMTPUBEX=0,%u,0,0,\"%s\",%u\r\n",
				 0, topic, (unsigned int)(payload + 3));
		memset(response, 0x00, sizeof(response));
		send_at_command((char *)cmd);

		if (!receive_response_wait_for(">", (char *)response, RX_BUFFER_SIZE, 3000))
		{
			printf("Failed to publish (encrypted) image/data\r\n");
			errorStepNumber = 13;
			state = TOPIC_PUBLISH_FAILED;
			return;
		}
		state = TOPIC_PUBLISH_SUCCESS;

		/* framing header */
		temp_buffer[0] = (uint8_t)((chunk_num_local + 1) & 0xFF);
		temp_buffer[1] = (uint8_t)((payload >> 8) & 0xFF);
		temp_buffer[2] = (uint8_t)(payload & 0xFF);

		/* copy 'payload' bytes from the logical stream [prefix || image_ciphertext] */
		pos = sent;
		while (copied < payload)
		{
			if (pos < prefix_len)
			{
				uint32_t n = prefix_len - pos;
				if (n > payload - copied) n = payload - copied;
				memcpy(&temp_buffer[3 + copied], &prefix[pos], n);
				copied += n; pos += n;
			}
			else
			{
				uint32_t img_off = pos - prefix_len;
				uint32_t n = total_image_size - img_off;
				if (n > payload - copied) n = payload - copied;
				memcpy(&temp_buffer[3 + copied], &image_buffer[img_off], n);
				copied += n; pos += n;
			}
		}

		publish_data((char *)temp_buffer, payload + 3);

		sent += payload;
		chunk_num_local++;
		HAL_Delay(GAP_BETWEEN_CHUNKS_PUBLISHER);
	}
}
#endif /* CRYPTO_ENABLED */

void publish_image_data()
{

	uint32_t offset = 0;
	uint8_t cmd[128] = {0};
	uint8_t topic[64] = {0};

#if CRYPTO_ENABLED
	/* On-board encryption enabled: send encrypted v2 envelope, then return.
	 * The plaintext code below is untouched and used only when CRYPTO_ENABLED==0. */
	publish_image_data_encrypted();
	return;
#endif

	remaining_image_size = total_image_size;
	offset = 0;
	chunk_num = 0;
	chunk_size = 0;

	gcrc = crc32_bit_by_bit(image_buffer, total_image_size);

	while((remaining_image_size > 0))
	{
		if(remaining_image_size > CHUNK_SIZE-3)
		{
			if(chunk_num == 0)
			{
				chunk_size = CHUNK_SIZE-27;
			}
			else
			{
				chunk_size = CHUNK_SIZE-3;
			}
		}
		else
		{
			chunk_size = remaining_image_size;
		}
		remaining_image_size -= chunk_size;

		memset(cmd, 0, sizeof(cmd));

		// Step 13: Subscribe to a topic
		//Command: AT+QMTPUBEX=0,0,0,0,"image/data",359<CR>
		//snprintf(cmd, sizeof(cmd), "AT+QMTPUBEX=0,0,0,0,\"image/data\",359\r\n");
		//snprintf(cmd, sizeof(cmd), "AT+QMTPUBEX=0,0,0,0,\"image/data\",565\r\n");
		//snprintf(cmd, sizeof(cmd), "AT+QMTPUBEX=0,0,0,0,\"image/data\",%u\r\n", chunk_size+2);

		//snprintf(topic, sizeof(topic), "image/data/%u", chunk_num);
		snprintf(topic, sizeof(topic), "image/data");

		if(chunk_num == 0)
		{
			snprintf(cmd, sizeof(cmd), "AT+QMTPUBEX=0,%u,0,0,\"%s\",%u\r\n",
				0, topic, (unsigned int)chunk_size+27);
		}
		else
		{
			snprintf(cmd, sizeof(cmd), "AT+QMTPUBEX=0,%u,0,0,\"%s\",%u\r\n",
							0, topic, (unsigned int)chunk_size+3);
		}

		memset(response, 0x00, sizeof(response));

		send_at_command(cmd);

		if (!receive_response_wait_for(">", response, RX_BUFFER_SIZE, 3000))
		{
			printf("Failed to publish the topic \"image/data\"\r\n");
			errorStepNumber = 13;
			state = TOPIC_PUBLISH_FAILED;
			return;
		}
		else
		{
			state = TOPIC_PUBLISH_SUCCESS;
		}

		if(chunk_num == 0)
		{
			//Copy the chunk size into temporary buffer
			temp_buffer[0] = (chunk_num + 1) & 0x000000FF;

			//Copy the chunk size into temporary buffer
			temp_buffer[1] = ((chunk_size + 24) >> 8) & 0x000000FF;
			temp_buffer[2] = (chunk_size + 24) & 0x000000FF;

			//Copy the total image length into temporary buffer
			temp_buffer[3] = (total_image_size >> 24) & 0x000000FF;
			temp_buffer[4] = (total_image_size >> 16) & 0x000000FF;
			temp_buffer[5] = (total_image_size >> 8) & 0x000000FF;
			temp_buffer[6] = (total_image_size) & 0x000000FF;

			//Copy the image crc into temporary buffer
			temp_buffer[7] = (gcrc >> 24) & 0x000000FF;
			temp_buffer[8] = (gcrc >> 16) & 0x000000FF;
			temp_buffer[9] = (gcrc >> 8) & 0x000000FF;
			temp_buffer[10] = (gcrc) & 0x000000FF;

			memcpy(&temp_buffer[11], &gps.latitude, sizeof(double));
			memcpy(&temp_buffer[19], &gps.longitude, sizeof(double));

			//Copy the image chunk to the temporary buffer
			memcpy(temp_buffer + 27, image_buffer + offset, chunk_size);
		}
		else
		{
			///Copy the chunk size into temporary buffer
			temp_buffer[0] = (chunk_num + 1) & 0x000000FF;

			//Copy the chunk size into temporary buffer
			temp_buffer[1] = ((chunk_size + 2) >> 8) & 0x000000FF;
			temp_buffer[2] = (chunk_size + 2) & 0x000000FF;

			//Copy the image chunk to the temporary buffer
			memcpy(temp_buffer+3, image_buffer+offset, chunk_size);
		}

		offset += chunk_size;

		if(chunk_num == 0)
		{
			//Send the image chunk along with the chunk size of two bytes
			publish_data(temp_buffer, chunk_size+27);
			send_image_data_to_pc(temp_buffer, chunk_size+27);
		}
		else
		{
			//Send the image chunk along with the chunk size of two bytes
			publish_data(temp_buffer, chunk_size+3);
			send_image_data_to_pc(temp_buffer, chunk_size+3);
		}

		chunk_num++;

		//Introduce delay after publishing the message
		HAL_Delay(GAP_BETWEEN_CHUNKS_PUBLISHER);
		count++;
	}
}
