/*
 * SMSThroughSIM.h
 *
 *  Created on: Aug 16, 2025
 *      Author: Dell
 */

#ifndef INC_SMSTHROUGHSIM_H_
#define INC_SMSTHROUGHSIM_H_

/* Includes ------------------------------------------------------------------*/
#include "main.h"
#include "string.h"
#include <stdbool.h>
#include <stdio.h>
#include <stdint.h>

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */


/* Private variables ---------------------------------------------------------*/

extern UART_HandleTypeDef huart3;

/* USER CODE END PM */

/* Private function prototypes -----------------------------------------------*/
/* USER CODE BEGIN PM */
extern bool send_at_command(const char *cmd);
extern bool receive_response_wait_for(const char *expected, char *out_buf, uint16_t buf_size, uint32_t timeout_ms);
extern void send_sms(const char *phone_number, const char *message);
extern bool publish_data(const char *databuf, uint32_t dataLen);

/* USER CODE END PM */

#endif /* INC_SMSTHROUGHSIM_H_ */
