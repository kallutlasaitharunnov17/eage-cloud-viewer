/*
 * ImageReceive.c
 *
 *  Created on: Aug 16, 2025
 *      Author: Raghu Devisetti
 */


/* Includes ------------------------------------------------------------------*/
#include "main.h"
#include "app_netxduo.h"
#include "string.h"
#include <stdbool.h>
#include <stdio.h>
#include <stdint.h>
#include "ImageTransfer.h"
#include "SMSThroughSIM.h"
#include "tx_api.h"

const char *modem_response =
        "AT+QIACT?\r\n"
        "\r\n"
        "+QIACT: 1,1,1,\"10.122.45.201\"\r\n"
        "\r\n"
        "OK\r\n";

ULONG ImageReceivedCount = 0;
uint32_t gcrc = 0;
QIACT_Info_t info;
uint32_t rcvdCount = 0;
uint32_t notRcvdCount = 0;
uint32_t i = 0;
uint32_t chunk_count = 0;
uint32_t timediff = 0;
uint32_t dummySubscriptionSuccessCount = 0;
uint32_t dummySubscriptionFailedCount = 0;
<<<<<<< HEAD:board/EthernetCommOnPLBoard/Core/Src/ImageReceive.c
char baseClientId[20] = "clientID32";
=======
char baseClientId[20] = "clientID12";
>>>>>>> 6bf130e263dbd8dcc4152936bf63ce83f7a50586:EthernetCommOnPLBoard/Core/Src/ImageReceive.c
uint32_t clientIdCount = 0;
uint32_t prev_image_offset = 0;
uint8_t prev_chunk_id = 0;
uint32_t crc = 0;
uint32_t image_len = 0;

TX_SEMAPHORE my_semaphore;
extern TX_SEMAPHORE tx_complete_semaphore;

extern bool parse_csq_response(const char *response);
extern int parse_qiact_response(const char *resp, QIACT_Info_t *info);

/* Private function prototypes -----------------------------------------------*/
eState_t receive_data(char *out_buf, uint16_t buf_size, uint32_t timeout_ms);
eState_t receive_data_test(char *out_buf, uint16_t buf_size, uint32_t timeout_ms);
void receive_image(const char *mqtt_broker_hostname, const char *apn);
void send_app_ping();
void send_tcp_keep_alive_cmd();
void send_mqtt_keep_alive_cmd();
bool send_app_dummy_sub();
uint32_t crc32_bit_by_bit();
static void reset_image_state(void);
static void copy_payload(char *out_buf, uint16_t buf_size, size_t start, size_t copy_len);
static void handle_dummy_sub_response(char *out_buf, uint16_t buf_size, uint32_t old_pos, uint32_t new_pos);
static void validate_image(void);
static void handle_image_chunk(char *out_buf, uint16_t buf_size, uint32_t old_pos, uint32_t new_pos);
const uint8_t *dma_memmem_nocopy(const uint8_t *buf, size_t buf_size, size_t old_pos, size_t new_pos,
                                 const uint8_t *pattern, size_t plen);
void send_circular_block_to_pc(const uint8_t *buf, size_t buf_size, size_t start, size_t len);
extern const char *dma_strstr_nocopy_1(const char *buf, size_t buf_size, size_t old_pos, size_t new_pos,
                              const char *needle);

/* Private variables ---------------------------------------------------------*/
uint32_t topicFoundCount = 0;
bool imageStartFound = false;
bool imageEndFound = false;
uint32_t imageReceivedCount = 0;
char data[100] = {0};

uint32_t crc32_bit_by_bit(const uint8_t *data, size_t length)
{
    uint32_t crc = 0xFFFFFFFF; // Initial value
    for (size_t i = 0; i < length; i++) {
        crc ^= data[i];
        for (int j = 0; j < 8; j++) {
            // If the LSB is 1, XOR with the polynomial
        	if (crc & 1) {
				crc = (crc >> 1) ^ 0xEDB88320;
			} else {
				crc >>= 1;
			}
        }
    }
    return ~crc; // Final XOR (1's complement)
}

/**
  * @brief  Rx Transfer completed callback.
  * @param  huart UART handle.
  * @retval None
  */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
	tx_semaphore_put(&my_semaphore);
}

// Search for a binary octet sequence in circular DMA buffer
// buf: DMA buffer
// buf_size: total buffer size
// old_pos: previous read index
// new_pos: current write index
// pattern: pointer to octet sequence to search
// plen: length of the octet sequence
const uint8_t *dma_memmem_nocopy(const uint8_t *buf, size_t buf_size, size_t old_pos, size_t new_pos,
                                 const uint8_t *pattern, size_t plen)
{
    if (!buf || !pattern || plen == 0) return NULL;

    // Compute region length
    size_t region_len = (new_pos >= old_pos)
                        ? (new_pos - old_pos)
                        : (buf_size - old_pos + new_pos);

    // Walk through region
    for (size_t i = 0; i + plen <= region_len; i++) {
        size_t match = 1;
        for (size_t j = 0; j < plen; j++) {
            size_t idx = (old_pos + i + j) % buf_size;
            if (buf[idx] != pattern[j]) {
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

// Helper: send a block from circular buffer safely
void send_circular_block_to_pc(const uint8_t *buf, size_t buf_size, size_t start, size_t end)
{
    if (end > start)
    {
        // contiguous region
        HAL_UART_Transmit(&huart1, (uint8_t *)&buf[start], end - start+1, HAL_MAX_DELAY);
    }
    else if (end != start)
    {
        // wrapped region
        size_t tail_len = buf_size - start;
        HAL_UART_Transmit(&huart1, (uint8_t *)&buf[start], tail_len, HAL_MAX_DELAY);
        HAL_UART_Transmit(&huart1, (uint8_t *)&buf[0], end, HAL_MAX_DELAY);
    }
}

eState_t receive_data(char *out_buf, uint16_t buf_size, uint32_t timeout_ms)
{
    uint32_t tickstart = HAL_GetTick();
    uint32_t old_pos   = buf_size - __HAL_DMA_GET_COUNTER(huart3.hdmarx);
    uint32_t new_pos   = old_pos;
    uint32_t prev_diff = 0;
    uint32_t diff = 0;

    uint32_t tickend = tickstart;

    // Reset state
    state = READY_TO_RECEIVE;
    image_offset = 0;
    prev_chunk_id = 0;
    imageStartFound = false;
    imageEndFound = false;

    while (true)
    {
    	uint32_t copy_len = 0;

    	new_pos = buf_size - __HAL_DMA_GET_COUNTER(huart3.hdmarx);

    	// --- Timeout check ---
		tickend = HAL_GetTick();
		diff = (tickend >= tickstart) ? (tickend - tickstart)
											   : (UINT32_MAX - tickstart + tickend + 1);

		if (diff >= timeout_ms)
		{
			tickstart = HAL_GetTick();
			send_app_dummy_sub(); // keep MQTT alive
		}

    	//tx_thread_sleep(TX_TIMER_TICKS_PER_SECOND);

    	if(old_pos != new_pos)
    	{
    		// Compute region length
    		if(new_pos > old_pos)
			{
    			copy_len = new_pos - old_pos;
    			send_image_data_to_pc(&out_buf[old_pos], copy_len);
			}
    		else
    		{
    			send_image_data_to_pc(&out_buf[old_pos], RX_BUFFER_SIZE-old_pos);

    			HAL_Delay(1);
    			//tx_thread_sleep(TX_TIMER_TICKS_PER_SECOND/1000);
    			send_image_data_to_pc(&out_buf[0], new_pos);
    		}
    		old_pos = new_pos;
    	}
    	else
    	{
    		HAL_Delay(1000);
    	}

        continue;

        if (new_pos != old_pos)
        {
            // --- Case 1: Image data (+QMTRECV) ---
            char *recv_ptr = dma_strstr_nocopy_1(out_buf, buf_size, old_pos, new_pos, "+QMTRECV");
            if (recv_ptr) {
                char *end_ptr = dma_strstr_nocopy(out_buf, buf_size, recv_ptr - out_buf, new_pos, "\r\n");
                if (end_ptr) {
                    // ✅ Full +QMTRECV line received
                    handle_image_chunk(out_buf, buf_size, old_pos, new_pos);

                    // Advance old_pos just past the \r\n
                    old_pos = (end_ptr - out_buf + 2) % buf_size;
                }
            }

            // --- Case 2: Subscription response (+QMTSUB) ---
            char *sub_ptr = dma_strstr_nocopy(out_buf, buf_size, old_pos, new_pos, "+QMTSUB");
            if (sub_ptr) {
                char *end_ptr = dma_strstr_nocopy(out_buf, buf_size, sub_ptr - out_buf, new_pos, "\r\n");
                if (end_ptr) {
                    // ✅ Full +QMTSUB line received
                    handle_dummy_sub_response(out_buf, buf_size, old_pos, new_pos);

                    // Advance old_pos just past the \r\n
                    old_pos = (end_ptr - out_buf + 2) % buf_size;
                }
            }
        }
        else
        {
            // --- Timeout check ---
            uint32_t tickend = HAL_GetTick();
            uint32_t diff = (tickend >= tickstart) ? (tickend - tickstart)
                                                   : (UINT32_MAX - tickstart + tickend + 1);

            if (diff >= timeout_ms)
            {
                tickstart = HAL_GetTick();
                send_app_dummy_sub(); // keep MQTT alive
            }
        }
    }

    return state;
}

/* ---------------- Helper Functions ---------------- */
static void handle_image_chunk(char *out_buf, uint16_t buf_size, uint32_t old_pos, uint32_t new_pos)
{
    char topic[] = "image/data\",\"";
    uint8_t jpegStart[] = {0xFF, 0xD8, 0xFF};
    char *topic_ptr = dma_strstr_nocopy(out_buf, buf_size, old_pos, new_pos, topic);

    if (!topic_ptr) return;

    uint32_t topic_offset    = topic_ptr - out_buf;
    uint32_t chunk_id_offset = (topic_offset + strlen(topic) + 3) % buf_size;
    uint8_t  chunk_id        = out_buf[chunk_id_offset];

    uint32_t len_offset = (chunk_id_offset + 1) % buf_size;
    uint32_t total_data_length = ((out_buf[len_offset] << 8) |
                                 out_buf[(len_offset + 1) % buf_size]);

    if (chunk_id == 1)
    {
        // --- First chunk: parse metadata ---
        uint32_t image_len_offset = (len_offset + 2) % buf_size;
        uint32_t crc_offset       = (image_len_offset + 4) % buf_size;

        image_len = ((out_buf[image_len_offset] << 24) |
                     (out_buf[(image_len_offset+1) % buf_size] << 16) |
                     (out_buf[(image_len_offset+2) % buf_size] << 8) |
                     (out_buf[(image_len_offset+3) % buf_size]));

        crc = ((out_buf[crc_offset] << 24) |
               (out_buf[(crc_offset+1) % buf_size] << 16) |
               (out_buf[(crc_offset+2) % buf_size] << 8) |
               (out_buf[(crc_offset+3) % buf_size]));

        // Detect JPEG start marker
        char *jpeg_ptr = dma_memmem_nocopy(out_buf, buf_size, old_pos, new_pos,
                                           jpegStart, sizeof(jpegStart));
        if (jpeg_ptr) {
            imageStartFound = true;
            copy_payload(out_buf, buf_size, (chunk_id_offset + 10) % buf_size, total_data_length - 10);
        }
    }
    else if (chunk_id > 1 && imageStartFound)
    {
        // --- Subsequent chunks: only payload ---
        if (prev_chunk_id + 1 != chunk_id) {
            state = CHUNK_MISSED_ERROR;
            reset_image_state();
            return;
        }

        copy_payload(out_buf, buf_size, (len_offset + 2) % buf_size, total_data_length - 2);
    }

    prev_chunk_id = chunk_id;

    // --- End marker detection ---
    if ((out_buf[(len_offset+total_data_length-2) % buf_size] == 0xFF) &&
        (out_buf[(len_offset+total_data_length-1) % buf_size] == 0xD9)) {
        validate_image();
    }
}

static void copy_payload(char *out_buf, uint16_t buf_size, size_t start, size_t copy_len)
{
    if ((image_offset + copy_len) >= IMAGE_BUFFER_SIZE) {
        state = IMG_SIZE_EXCEEDED_LIMIT;
        reset_image_state();
        return;
    }

    if (start + copy_len <= buf_size) {
        memcpy(&image_buffer[image_offset], &out_buf[start], copy_len);
    } else {
        size_t tail_len = buf_size - start;
        memcpy(&image_buffer[image_offset], &out_buf[start], tail_len);
        memcpy(&image_buffer[image_offset + tail_len], &out_buf[0], copy_len - tail_len);
    }

    send_circular_block_to_pc((uint8_t *)out_buf, buf_size, start, copy_len);
    image_offset += copy_len;
}

static void validate_image(void)
{
    imageEndFound = true;
    gcrc = crc32_bit_by_bit(image_buffer, image_offset);

    if (gcrc != crc) {
        state = CRC_MISMATCH_ERROR;
    } else if (image_offset != image_len) {
        state = INCOMPLETE_IMAGE_RCVD_ERROR;
    } else {
        state = IMG_END_FOUND;
        ImageReceivedCount++;
    }

    reset_image_state();
}

static void reset_image_state(void)
{
    imageStartFound = false;
    imageEndFound   = false;
    image_offset    = 0;
    prev_chunk_id   = 0;
}

static void handle_dummy_sub_response(char *out_buf, uint16_t buf_size,
                                      uint32_t old_pos, uint32_t new_pos)
{
    char *end_ptr = dma_strstr_nocopy(out_buf, buf_size, old_pos, new_pos, "\r\n");
    if (end_ptr) {
        state = READY_TO_RECEIVE; // reset after dummy sub ACK
    }
}

eState_t receive_data_test(char *out_buf, uint16_t buf_size, uint32_t timeout_ms)
{
    uint8_t rx_byte;

    rcvdCount = 0;
    notRcvdCount = 0;

    while (1)
    {
        if (HAL_UART_Receive(&huart3, &rx_byte, 1, 10) == HAL_OK)
        {
        	rcvdCount++;
			notRcvdCount = 0;

			if(rcvdCount >= 2000)
			{
				//send_app_ping();
			}
			else if(notRcvdCount >= 2000)
			{
				send_app_ping();
			}
        }
        else
        {
        	notRcvdCount++;

        	if(false/*notRcvdCount > 10000*/)
        	{
        		notRcvdCount = 0;
        		// Step 1: Check communication
				// Command: AT<CR><LF>
				send_at_command("AT\r\n");

				if (!receive_response_wait_for("OK", response, buf_size, 3000))
				{
					printf("Modem not responding to AT\r\n");
					errorStepNumber = 1;
					//return;
				}
				else
				{
					state = CONNECTION_TO_EC200U_OK;
				}

				HAL_Delay(1000);

        		// Step 12: Check the MQTT client connection status for each MQTT session.
				// Command: AT+QMTCONN?<CR><LF>
				send_at_command("AT+QMTCONN?\r\n");

				if (!receive_response_wait_for("+QMTCONN: 0,3", response, buf_size, 3000))
				{
					printf("Failed to deactivate previous PDP if any\r\n");
					errorStepNumber = 12;
					//return;
				}
				else
				{
					state = CONNECTION_CHECK_SUCCESS;
				}

				if(state != CONNECTION_CHECK_SUCCESS)
				{
					// Step 10: Configure MQTT client (session 0, TCP, broker IP/port)
					// Command: AT+QMTOPEN=0,"test.mosquitto.org",1883<CR><LF>
					//snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,%s\r\n", mqtt_broker_hostname);
					snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,\"test.mosquitto.org\",1883\r\n");
					send_at_command(cmd);

					if (!receive_response_wait_for("OK", response, buf_size, 5000))
					{
						printf("Failed to configure MQTT client\r\n");
						errorStepNumber = 10;
						//return;
					}
					else
					{
						state = OPEN_CONNECTION_SUCCESS;
					}
					HAL_Delay(1000);

					// Step 11: Connect with client(receiver) ID
					// Command: AT+QMTCONN=0,"client_id_receiver"<CR><LF>
					//AT+QMTCONN=0,"clientid843","","",60\r\n
					clientIdCount++;
					snprintf(cmd, sizeof(cmd), "AT+QMTCONN=0,\"%s%u\",\"\",\"\",300\r\n", baseClientId, clientIdCount);
					send_at_command(cmd);

					if (!receive_response_wait_for("+QMTCONN: 0,0,0", response, buf_size, 5000))
					{
						printf("Failed to connect with client(receiver) ID\r\n");
						errorStepNumber = 11;
						//return;
					}
					else
					{
						state = CONNECTION_SUCCESS;
					}

					// Step 13: Subscribe to a topic
					// Command: AT+QMTSUB=0,1,"image/data",2<CR><LF>
					snprintf(cmd, sizeof(cmd), "AT+QMTSUB=0,1,\"image/data\",2\r\n");
					send_at_command(cmd);

					if (!receive_response_wait_for("+QMTSUB: 0,1,0,2", response, buf_size, 5000))
					{
						printf("Failed to subscribe to topic \"image/data\"\r\n");
						errorStepNumber = 13;
						//return;
					}
					else
					{
						state = TOPIC_SUBSCRIPTION_SUCCESS;
					}
				}

				HAL_Delay(100);
        	}
        }
    }

    return state;
}

void send_tcp_keep_alive_cmd()
{
	// Step 1:TCP KeepAlive command
	// Command: AT+QICFG="tcp/keepalive",1,60,10,3
	send_at_command("AT+QICFG=\"tcp/keepalive\",1,60,10,3\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
	{
		printf("Modem not responding to AT\r\n");
		return;
	}
}

void send_mqtt_keep_alive_cmd()
{
	// Step 1: Send  MQTT Keepalive command
	// Command: AT+QMTCFG=0,180
	send_at_command("AT+QMTCFG=0,180\r\n");

	if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
	{
		printf("MQTT Keepalive command failed\r\n");
		return;
	}
}

void send_app_ping()
{
	char temp_buffer[6];

	snprintf(cmd, sizeof(cmd), "AT+QMTPUBEX=0,0,0,0,\"device/status\",4\r\n");

	//Send App Ping command
	// Command: AT+QMTPUBEX=0,0,0,0,"device/status",4
	send_at_command(cmd);

	if (!receive_response_wait_for(">", response, RX_BUFFER_SIZE, 3000))
	{
		printf("Failed to publish the topic \"device/status\"\r\n");
		errorStepNumber = 13;
		return;
	}
	else
	{
		state = TOPIC_PUBLISH_SUCCESS;

		//Copy the ping to the temporary buffer
		strcpy(temp_buffer, "ping");

		//publish the ping data
		publish_data(temp_buffer, 4);
	}
}

bool send_app_dummy_sub()
{
	tx_semaphore_get(&tx_complete_semaphore, 1);
	// Wait until transmission completes (signaled by callback)
	//if (tx_semaphore_get(&tx_complete_semaphore, 1) != TX_SUCCESS)  // 1s timeout
	//{
	//	return false;  // timed out
	//}

	// Command: AT+QMTSUB=0,1,"connection/keepalive",2<CR><LF>
	snprintf(cmd, sizeof(cmd), "AT+QMTSUB=0,1,\"connection/keepalive\",2\r\n");
	if (HAL_UART_Transmit_DMA(&huart3, (uint8_t *)cmd, strlen(cmd)) != HAL_OK)
	{
		return false;  // transmission failed immediately
	}
}

void receive_image(const char *mqtt_broker_hostname, const char *apn)
{
	char* buf_str = NULL;
	uint32_t offset = 0;
	char ipaddr[16];
	uint32_t i = 0;

	rcvdCount = 0;

	state = NO_MESSAGE;

	//HAL_GPIO_WritePin(GPIOD, GPIO_PIN_6, GPIO_PIN_SET);
	//HAL_Delay(2000);

	HAL_GPIO_WritePin(GPIOD, GPIO_PIN_7, GPIO_PIN_RESET);
	HAL_Delay(800);

	HAL_GPIO_WritePin(GPIOD, GPIO_PIN_7, GPIO_PIN_SET);
	HAL_Delay(7000);

	start_USART_DMA(&huart3, response, RX_BUFFER_SIZE);

    // Step 1: Check communication
	// Command: AT<CR><LF>
    send_at_command("AT\r\n");

    if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 1000))
    {
		printf("Modem not responding to AT\r\n");
		errorStepNumber = 1;
		state = CONNECTION_TO_EC200U_NOT_OK;
    }
    else
	{
		state = CONNECTION_TO_EC200U_OK;
	}

    HAL_Delay(1000);

	// Step 2: Check signal quality
	// Command: AT+CSQ<CR><LF>
	send_at_command("AT+CSQ\r\n");

	if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 2000))
	{
		printf("Failed to check signal quality\r\n");
		errorStepNumber = 2;
		state = SIGNAL_QUALITY_NOT_OK;
		//return;

		if(!parse_csq_response(response))
		{
			errorStepNumber = 2;
			state = SIGNAL_QUALITY_NOT_OK;
			return;
		}
		else
		{
			state = SIGNAL_QUALITY_OK;
		}
	}

    HAL_Delay(1000);

    // Step 3: Check if the SIM card is detected and ready
    // Command: AT+CPIN?<CR><LF>
    send_at_command("AT+CPIN?\r\n");

    if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 2000))
    {
        printf("Check SIM failed\r\n");
        errorStepNumber = 3;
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

	if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 3000))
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

	if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 2000))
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
    //char cmd[64];
    send_at_command("AT+QIDEACT=1\r\n");

    if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 3000))
	{
		printf("Failed to deactivate previous PDP if any\r\n");
		state = DEACTIVATE_PREVIOUS_PDP_CONTEXT_FAILED;
		errorStepNumber = 6;
		return;
	}
    else
	{
		state = DEACTIVATE_PREVIOUS_PDP_CONTEXT_SUCCESS;
	}

    HAL_Delay(10);

    // Step 7: Set PDP context
	// Command: AT+QICSGP=1,1,"jionet","","",1<CR><LF> -- in case of Jio SIM (or)
    // Command: AT+QICSGP=1,1,"airtelgprs.com","","",1<CR><LF> -- in case of Airtel SIM
	snprintf(cmd, sizeof(cmd), "AT+QICSGP=1,1,\"%s\",\"\",\"\",1\r\n", apn);
	send_at_command(cmd);

	if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to set PDP context\r\n");
		state = SET_PDP_CONTEXT_FAILED;
		errorStepNumber = 7;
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

	if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 5000))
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

	if (!receive_response_wait_for("OK\r\n", response, RX_BUFFER_SIZE, 2000))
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

	HAL_Delay(100);

	//Send TCP Keepalive commands
	//send_tcp_keep_alive_cmd();

	// Step 10: Configure MQTT client (session 0, TCP, broker IP/port)
	// Command: AT+QMTOPEN=0,"test.mosquitto.org",1883<CR><LF>
	//snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,%s\r\n", mqtt_broker_hostname);
	//snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,\"test.mosquitto.org\",1883\r\n");
	snprintf(cmd, sizeof(cmd), "AT+QMTOPEN=0,\"broker.hivemq.com\",1883\r\n");
	send_at_command(cmd);

	//if (!receive_response_wait_for("OK", response, RX_BUFFER_SIZE, 5000))
	if (!receive_response_wait_for("+QMTOPEN: 0,0", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to configure MQTT client\r\n");
		errorStepNumber = 10;
		state = OPEN_CONNECTION_FAILED;
		return;
	}
	else
	{
		state = OPEN_CONNECTION_SUCCESS;
	}
	HAL_Delay(3000);

	//Send MQTT Keepalive command
	//send_mqtt_keep_alive_cmd();

	// Step 11: Connect with client(receiver) ID
	// Command: AT+QMTCONN=0,"client_id_receiver"<CR><LF>
	//snprintf(cmd, sizeof(cmd), "AT+QMTCONN=0,\"clientid888\",\"\",\"\",300\r\n");
	clientIdCount++;
	snprintf(cmd, sizeof(cmd), "AT+QMTCONN=0,\"%s%u\",\"\",\"\",300\r\n", baseClientId, clientIdCount);
	send_at_command(cmd);

	if (!receive_response_wait_for("+QMTCONN: 0,0,0", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to connect with client(receiver) ID\r\n");
		errorStepNumber = 11;
		state = CONNECTION_FAILED;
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

	if (!receive_response_wait_for("+QMTCONN: 0,3", response, RX_BUFFER_SIZE, 3000))
	{
		printf("Failed to deactivate previous PDP if any\r\n");
		errorStepNumber = 12;
		state = CONNECTION_CHECK_FAILED;
		return;
	}
	else
	{
		state = CONNECTION_CHECK_SUCCESS;
	}

	HAL_Delay(1000);

	// Step 13: Subscribe to a topic
	// Command: AT+QMTSUB=0,1,"image/data",2<CR><LF>
	snprintf(cmd, sizeof(cmd), "AT+QMTSUB=0,1,\"image/data\",2\r\n");
	send_at_command(cmd);

	if (!receive_response_wait_for("+QMTSUB: 0,1,0,2", response, RX_BUFFER_SIZE, 5000))
	{
		printf("Failed to subscribe to topic \"image/data\"\r\n");
		errorStepNumber = 13;
		state = TOPIC_SUBSCRIPTION_FAILED;
		return;
	}
	else
	{
		state = TOPIC_SUBSCRIPTION_SUCCESS;
	}

	while(1)
	{
		/*uint32_t old_pos = 0, new_pos = 0, copy_len = 0;

		old_pos = RX_BUFFER_SIZE - __HAL_DMA_GET_COUNTER(huart3.hdmarx);
		HAL_Delay(5000);
		new_pos = RX_BUFFER_SIZE - __HAL_DMA_GET_COUNTER(huart3.hdmarx);

		if (old_pos >= new_pos)
		{
			copy_len = new_pos - old_pos;
		}
		else
		{
			// wrapped region
			copy_len = RX_BUFFER_SIZE - old_pos;
			copy_len = copy_len+ new_pos;
		}

		send_circular_block_to_pc((uint8_t *)response, RX_BUFFER_SIZE, old_pos, copy_len);*/
		receive_data((char *)&response[0], RX_BUFFER_SIZE, 60000);
		//receive_data_test((char *)&response[0], RX_BUFFER_SIZE, 60000);
	}
}
