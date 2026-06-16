/*
 * ImageTransfer.h
 *
 *  Created on: Sep 27, 2025
 *      Author: Dell
 */

#ifndef INC_IMAGETRANSFER_H_
#define INC_IMAGETRANSFER_H_

typedef enum eState
{
	CONNECTION_TO_EC200U_OK = 0,
	SIGNAL_QUALITY_OK = 1,
	SIM_CARD_DETECTED = 2,
	NETWORK_REGISTRATION_STATUS_CHECK_SUCCESSFUL = 3,
	ATTACH_TO_PSN_SUCCESSFUL = 4,
	DEACTIVATE_PREVIOUS_PDP_CONTEXT_SUCCESS = 5,
	SET_PDP_CONTEXT_SUCCESS = 6,
	ACTIVATE_PDP_SUCCESS = 7,
	IP_ADDRESS_ACQUIRE_SUCCESS = 8,
	OPEN_CONNECTION_SUCCESS = 9,
	CONNECTION_SUCCESS = 10,
	CONNECTION_CHECK_SUCCESS = 11,
	TOPIC_SUBSCRIPTION_SUCCESS = 12,
	NO_MESSAGE = 13,
	READY_TO_RECEIVE = 14,
	IMG_START_FOUND = 15,
	IMG_END_FOUND = 16,
	IMG_RECEPTION_IN_PROGRESS = 17,
	IMAGE_RECEIVED = 18,
	MSG_ERROR = 19,
	MESSAGE_RECEIVE_COMPLETE = 20,
	TOPIC_PUBLISH_SUCCESS = 21,
	MESSAGE_RECEIVE_COMPLETE_IMAGE_START_RECEIVED = 22,
	IMG_RECEPTION_RESUMED = 23,
	DNS_SERVER_QUERY_SUCCESS = 24,
	MQT_BROKER_PING_SUCCESS = 25,
	DNS_CONFIGURATION_SUCCESS = 26,
	DNS_CONFIGURATION_VERIFIED = 27,
	TOPIC_FOUND = 28,
	LEN_FOUND = 29,
	CHUNK_END_FOUND = 30,
	CHUNK_RECEIVE_COMPLETE = 31,
	TOPIC_SUBSCRIPTION_FAILED = 32,
	CONNECTION_TO_EC200U_NOT_OK = 33,
	TOPIC_PUBLISH_FAILED = 34,
	TOPIC_PUBLISH_DATA_FAILED = 35,
	TOPIC_PUBLISH_DATA_SUCCESS = 36,
	IMG_SIZE_EXCEEDED_LIMIT = 37,
	CONNECTION_CHECK_FAILED = 38,
	CONNECTION_FAILED = 39,
	OPEN_CONNECTION_FAILED = 40,
	IP_ADDRESS_ACQUIRE_FAILED = 41,
	ACTIVATE_PDP_FAILED = 42,
	SET_PDP_CONTEXT_FAILED = 43,
	DEACTIVATE_PREVIOUS_PDP_CONTEXT_FAILED = 44,
	NETWORK_REGISTRATION_STATUS_CHECK_FAILED = 45,
	SIGNAL_QUALITY_NOT_OK = 46,
	ATTACH_TO_PSN_FAILED = 47,
	SIM_CARD_NOT_DETECTED = 48,
	CHUNK_MISSED_ERROR = 49,
	CRC_MISMATCH_ERROR = 50,
	INCOMPLETE_IMAGE_RCVD_ERROR = 51,

	MSG_TIMEOUT
} eState_t;

// Structure to hold parsed QIACT info
typedef struct {
    int cid;             // context id (1)
    int bearer_type;     // 1 = PDP type IPv4
    int status;          // 1 = activated
    char ip_addr[32];    // IP address string
} QIACT_Info_t;


/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

typedef enum DeviceMode {
	PUBLISHER_MODE = 0,
	SUBSCRIBER_MODE = 1
} eDeviceMode;

//#define PUBLISHER

#ifdef PUBLISHER

#define IMAGE_TRANSFER_BUFFER_SIZE 1024 * 1
#define IMAGE_BUFFER_SIZE 1024 * 1 // this image buffer size shall be changed to 250K while programming PL board for image reception
#define RX_BUFFER_SIZE 1024 * 1
//#define IMAGE_BUFFER_SIZE_CAM 1024 * 100

#else

#define IMAGE_TRANSFER_BUFFER_SIZE 1024 * 1
#define IMAGE_BUFFER_SIZE 1024 * 100 // this image buffer size shall be changed to 250K while programming PL board for image reception
#define RX_BUFFER_SIZE 1024 * 11
//#define IMAGE_BUFFER_SIZE_CAM 1024 * 1

#endif

#define GAP_BETWEEN_CHUNKS_PUBLISHER 8000 // in milliseconds

#define CHUNK_SIZE 1024 * 10

#define MQTT_CLIENT_IDX      0      // EC200U MQTT client index
#define MQTT_TOPIC           "image/data"
#define MAX_MQTT_CHUNK_SIZE  2000   // Max safe payload per message (4 KB)
//#define IMAGE_BUFFER_SIZE (160 * 1024)  // 100 KB buffer

extern uint8_t count;
extern uint16_t idx;
extern uint16_t length_of_message;
extern uint8_t image_buffer[IMAGE_BUFFER_SIZE];
extern uint8_t response[RX_BUFFER_SIZE];
extern eState_t state;
extern uint32_t errorStepNumber;
extern uint32_t len_offset;
extern uint32_t total_data_length;
extern uint32_t image_offset;
extern char cmd[128];
extern char data[100];
//extern uint32_t old_pos, new_pos;

extern UART_HandleTypeDef huart1;


#endif /* INC_IMAGETRANSFER_H_ */
