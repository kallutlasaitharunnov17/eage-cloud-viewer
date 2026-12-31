/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file    app_netxduo.c
  * @author  MCD Application Team
  * @brief   NetXDuo application file
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2021 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */

/* Includes ------------------------------------------------------------------*/
#include "app_netxduo.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include "nx_stm32_eth_config.h"
#include "ImageTransfer.h"
#include "gps.h"
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */

TX_THREAD AppMainThread;
TX_THREAD AppTCPThread;
TX_THREAD AppLinkThread;
TX_THREAD GPSThread;

TX_SEMAPHORE Semaphore;

NX_PACKET_POOL AppPool;

ULONG IpAddress;
ULONG NetMask;
NX_IP IpInstance;

NX_DHCP DHCPClient;
NX_TCP_SOCKET TCPSocket;

UCHAR *pointer;
/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */
//#define IMAGE_BUFFER_SIZE_CAM (160 * 1024)  // 100 KB buffer
/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
/* USER CODE BEGIN PV */

uint8_t image_buffer[IMAGE_BUFFER_SIZE] = {0};
char* buffer_ptr = NULL;
extern ULONG ImageReceivedCount;
ULONG image_length_global = 0;
extern uint32_t total_image_size;

/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
/* USER CODE BEGIN PFP */
static VOID App_Main_Thread_Entry(ULONG thread_input);
static VOID App_TCP_Thread_Entry(ULONG thread_input);
static VOID App_Link_Thread_Entry(ULONG thread_input);
static VOID gps_thread_entry(ULONG thread_input);

static VOID ip_address_change_notify_callback(NX_IP *ip_instance, VOID *ptr);
extern void publish_image_data();
/* USER CODE END PFP */
/**
  * @brief  Application NetXDuo Initialization.
  * @param memory_ptr: memory pointer
  * @retval int
  */
UINT MX_NetXDuo_Init(VOID *memory_ptr)
{
  UINT ret = NX_SUCCESS;
  TX_BYTE_POOL *byte_pool = (TX_BYTE_POOL*)memory_ptr;

  /* USER CODE BEGIN MX_NetXDuo_MEM_POOL */
  /* USER CODE END MX_NetXDuo_MEM_POOL */

  /* USER CODE BEGIN MX_NetXDuo_Init */
  printf("Nx_TCP_Echo_Client application started..\n");

  /* Allocate the memory for packet_pool.  */
  if (tx_byte_allocate(byte_pool, (VOID **) &pointer,  NX_PACKET_POOL_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
    return TX_POOL_ERROR;
  }

  /* Create the Packet pool to be used for packet allocation */
  ret = nx_packet_pool_create(&AppPool, "Main Packet Pool", PAYLOAD_SIZE, pointer, NX_PACKET_POOL_SIZE);

  if (ret != NX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Allocate the memory for Ip_Instance */
  if (tx_byte_allocate(byte_pool, (VOID **) &pointer,   2 * DEFAULT_MEMORY_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
    return TX_POOL_ERROR;
  }

  /* Create the main NX_IP instance */
  ret = nx_ip_create(&IpInstance, "Main Ip instance", NULL_ADDRESS, NULL_ADDRESS, &AppPool,nx_stm32_eth_driver,
                     pointer, 2 * DEFAULT_MEMORY_SIZE, DEFAULT_PRIORITY);

  if (ret != NX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Allocate the memory for ARP */
  if (tx_byte_allocate(byte_pool, (VOID **) &pointer, DEFAULT_MEMORY_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
    return TX_POOL_ERROR;
  }

  /*  Enable the ARP protocol and provide the ARP cache size for the IP instance */
  ret = nx_arp_enable(&IpInstance, (VOID *)pointer, DEFAULT_MEMORY_SIZE);

  if (ret != NX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Enable the ICMP */
  ret = nx_icmp_enable(&IpInstance);

  if (ret != NX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Enable the UDP protocol required for  DHCP communication */
  ret = nx_udp_enable(&IpInstance);

  /* Enable the TCP protocol */
  ret = nx_tcp_enable(&IpInstance);

  if (ret != NX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Allocate the memory for main thread   */
  if (tx_byte_allocate(byte_pool, (VOID **) &pointer,2 *  DEFAULT_MEMORY_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
    return TX_POOL_ERROR;
  }

  /* Create the main thread */
  ret = tx_thread_create(&AppMainThread, "App Main thread", App_Main_Thread_Entry, 0, pointer, 2 * DEFAULT_MEMORY_SIZE,
                         DEFAULT_PRIORITY, DEFAULT_PRIORITY, TX_NO_TIME_SLICE, TX_AUTO_START);

  if (ret != TX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Allocate the memory for TCP server thread   */
  if (tx_byte_allocate(byte_pool, (VOID **) &pointer,2 *  DEFAULT_MEMORY_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
    return TX_POOL_ERROR;
  }

  /* create the TCP server thread */
  ret = tx_thread_create(&AppTCPThread, "App TCP Thread", App_TCP_Thread_Entry, 0, pointer, 2 * DEFAULT_MEMORY_SIZE,
                         DEFAULT_PRIORITY, DEFAULT_PRIORITY, TX_NO_TIME_SLICE, TX_DONT_START);

  if (ret != TX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  /* Allocate the memory for Link thread   */
  if (tx_byte_allocate(byte_pool, (VOID **) &pointer,2 *  DEFAULT_MEMORY_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
    return TX_POOL_ERROR;
  }

  /* create the Link thread */
  ret = tx_thread_create(&AppLinkThread, "App Link Thread", App_Link_Thread_Entry, 0, pointer, 2 * DEFAULT_MEMORY_SIZE,
                         LINK_PRIORITY, LINK_PRIORITY, TX_NO_TIME_SLICE, TX_AUTO_START);

  if (ret != TX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }


  /* Allocate memory for GPS thread */
  if (tx_byte_allocate(byte_pool, (VOID **)&pointer, 2 * DEFAULT_MEMORY_SIZE, TX_NO_WAIT) != TX_SUCCESS)
  {
      return TX_POOL_ERROR;
  }

  /* Create GPS thread */
  ret = tx_thread_create(&GPSThread, "GPS Thread", gps_thread_entry, 0, pointer, 2 * DEFAULT_MEMORY_SIZE, DEFAULT_PRIORITY, DEFAULT_PRIORITY, TX_NO_TIME_SLICE, TX_AUTO_START);

  if (ret != TX_SUCCESS)
  {
      return NX_NOT_ENABLED;
  }


  /* create the DHCP client */
  ret = nx_dhcp_create(&DHCPClient, &IpInstance, "DHCP Client");

  if (ret != NX_SUCCESS)
  {
    return NX_NOT_ENABLED;
  }

  tx_semaphore_create(&Semaphore, "App Semaphore", 0);
  /* USER CODE END MX_NetXDuo_Init */

  return ret;
}

/* USER CODE BEGIN 1 */
/**
* @brief  Main thread entry.
* @param thread_input: ULONG user argument used by the thread entry
* @retval none
*/
//static VOID App_Main_Thread_Entry(ULONG thread_input)
//{
//  UINT ret;
//
//  ret = nx_ip_address_change_notify(&IpInstance, ip_address_change_notify_callback, NULL);
//  if (ret != NX_SUCCESS)
//  {
//    Error_Handler();
//  }
//
//  ret = nx_dhcp_start(&DHCPClient);
//  if (ret != NX_SUCCESS)
//  {
//    Error_Handler();
//  }
//
//  /* wait until an IP address is ready */
//  if (tx_semaphore_get(&Semaphore, TX_WAIT_FOREVER) != TX_SUCCESS)
//  {
//    Error_Handler();
//  }
//
//  ret = nx_ip_address_get(&IpInstance, &IpAddress, &NetMask);
//
//  if (ret != TX_SUCCESS)
//  {
//    Error_Handler();
//  }
//
//  PRINT_IP_ADDRESS(IpAddress);
//
//  /* the network is correctly initialized, start the TCP server thread */
//  tx_thread_resume(&AppTCPThread);
//
//  /* this thread is not needed any more, relinquish it */
//  tx_thread_relinquish();
//
//  return;
//}

static VOID App_Main_Thread_Entry(ULONG thread_input)
{
    UINT ret;

    ULONG ip_address;
    ULONG network_mask;

    ip_address  = IP_ADDRESS(192,168,1,200);
    network_mask = IP_ADDRESS(255,255,255,0);

    ret = nx_ip_address_set(&IpInstance, ip_address, network_mask);
    if (ret != NX_SUCCESS)
    {
        Error_Handler();
    }
    ret = nx_ip_address_get(&IpInstance, &IpAddress, &NetMask);
    if (ret != NX_SUCCESS)
    {
        Error_Handler();
    }

    PRINT_IP_ADDRESS(IpAddress);

    tx_thread_resume(&AppTCPThread);

    tx_thread_relinquish();
    return;
}

void gps_thread_entry(ULONG arg)
{
    while (1)
    {
        GPS_Process();
        tx_thread_sleep(1);    // 1 tick
    }
}
/**
* @brief  IP Address change callback.
* @param ip_instance: NX_IP instance registered for this callback.
* @param ptr: VOID* user data pointer
* @retval none
*/
static VOID ip_address_change_notify_callback(NX_IP *ip_instance, VOID *ptr)
{
  tx_semaphore_put(&Semaphore);
}

/**
* @brief  TCP thread entry.
* @param thread_input: thread user data
* @retval none
*/

static VOID App_TCP_Thread_Entry_old(ULONG thread_input)
{
  UINT ret;
  UINT count = 0;

  ULONG bytes_read;
  UCHAR data_buffer[1024];
  /*const char http_request[] =
          "GET /snapshot.jpg HTTP/1.1\r\n"
          //"Host: 192.168.31.235\r\n"
          "Host: 192.168.0.114\r\n"
          "Connection: keep-alive\r\n"
          "\r\n";*/

  const char http_request[] =
		  "GET /ISAPI/Streaming/channels/101/picture HTTP/1.1\r\n"
		      //"Host: 192.168.31.235\r\n"
		  	  "Host: 192.168.1.100\r\n"
		      "Authorization: Basic YWRtaW46Q3Jlc3RTdG9yZSEyMzQ=\r\n"
		      "Accept: image/jpeg\r\n"
		      "\r\n";

  //Basic YWRtaW46Q3Jlc3RTdG9yZSEyMzQ=

  ULONG source_ip_address;
  UINT source_port;
  NX_PACKET *server_packet;
  NX_PACKET *data_packet;

  unsigned int total_received = 0;
  unsigned int bytes_received = 0;
  unsigned int header_skipped = 0;
  ULONG packet_length = 0;
  UCHAR *header_end;
  ULONG header_offset;
  ULONG payload_length;
  int content_length;

  /* create the TCP socket */
  ret = nx_tcp_socket_create(&IpInstance, &TCPSocket, "TCP Server Socket", NX_IP_NORMAL, NX_FRAGMENT_OKAY,
                             NX_IP_TIME_TO_LIVE, WINDOW_SIZE, NX_NULL, NX_NULL);
  if (ret != NX_SUCCESS)
  {
    Error_Handler();
  }

  /* bind the client socket for the DEFAULT_PORT */
  ret =  nx_tcp_client_socket_bind(&TCPSocket, DEFAULT_PORT, NX_WAIT_FOREVER);

  if (ret != NX_SUCCESS)
  {
    Error_Handler();
  }

  /* connect to the remote server on the specified port */
  ret = nx_tcp_client_socket_connect(&TCPSocket, TCP_SERVER_ADDRESS, TCP_SERVER_PORT, NX_WAIT_FOREVER);

  if (ret != NX_SUCCESS)
  {
    Error_Handler();
  }

  while(TCPSocket.nx_tcp_socket_state == NX_TCP_ESTABLISHED)
  {
	  /*if (HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_13) == GPIO_PIN_SET)
	  {
		  printf("Button is not PRESSED (LOW)\r\n");
	  }
	  else
	  {
		  tx_thread_sleep(10);
		  continue;
	  }*/

     TX_MEMSET(data_buffer, '\0', sizeof(data_buffer));

    /* allocate the packet to send over the TCP socket */
    ret = nx_packet_allocate(&AppPool, &data_packet, NX_TCP_PACKET, TX_WAIT_FOREVER);

    if (ret != NX_SUCCESS)
    {
      break;
    }

    /* append the message to send into the packet */
    ret = nx_packet_data_append(data_packet, (VOID *)&http_request[0], strlen(http_request), &AppPool, TX_WAIT_FOREVER);

    if (ret != NX_SUCCESS)
    {
      nx_packet_release(data_packet);
      break;
    }

    printf("Transferred Size is %d\r\n", strlen(http_request));

    /* send the packet over the TCP socket */
    ret = nx_tcp_socket_send(&TCPSocket, data_packet, DEFAULT_TIMEOUT);

    if (ret != NX_SUCCESS)
    {
      break;
    }

    buffer_ptr = image_buffer;
    content_length = IMAGE_BUFFER_SIZE;
    while (total_received < content_length) {
    	ret = nx_tcp_socket_receive(&TCPSocket, &server_packet, NX_WAIT_FOREVER);
    	if (ret != NX_SUCCESS || server_packet == NX_NULL) break;

			// Get entire payload from packet into data buffer
			ret = nx_packet_data_retrieve(server_packet, data_buffer, &packet_length);
			if (ret != NX_SUCCESS || packet_length == 0) {
				nx_packet_release(server_packet);
				break;
			}

			if (!header_skipped)
			{
				char *header_start = (char *)server_packet->nx_packet_prepend_ptr;
				char *content_length_str = strstr(header_start, "Content-Length:");

				if (content_length_str != NULL)
				{
				    content_length_str += strlen("Content-Length:");  // move past the field name

				    // Skip any whitespace
				    while (*content_length_str == ' ') content_length_str++;

				    // Extract number
				    content_length = atoi(content_length_str);

				    printf("Image size: %d bytes\n", content_length);
				}
				else
				{
				    printf("Content-Length header not found!\n");
				}

				char *connection_str = strstr(header_start, "Connection:");
				if (connection_str != NULL)
				{
				    connection_str += strlen("Connection:");  // Move past the field name

				    // Skip any whitespace
				    while (*connection_str == ' ' || *connection_str == '\t') connection_str++;

				    // Check if value is "keep-alive"
				    if (strncmp(connection_str, "keep-alive", strlen("keep-alive")) == 0)
				    {
				        printf("Server requested connection to be kept alive.\n");
				        // You could set a flag here like: keep_alive = 1;
				    }
				    else if (strncmp(connection_str, "close", strlen("close")) == 0)
				    {
				        printf("Server requested to close the connection after this response.\n");
				        // keep_alive = 0;
				    }
				}
				else
				{
				    printf("Connection header not found — assuming default (close).\n");
				}

				// Ensure null-termination before using strstr
				data_buffer[packet_length] = '\0';

				header_end = (UCHAR *)strstr((CHAR *)data_buffer, "\r\n\r\n");
				if (header_end)
				{
					header_end += 4; // Skip past \r\n\r\n
					header_offset = (ULONG)(header_end - data_buffer);
					payload_length = packet_length - header_offset;

					//if ((total_received + payload_length) <= IMAGE_BUFFER_SIZE_CAM)
					if ((total_received + payload_length) <= content_length)
					{
						memcpy(buffer_ptr, header_end, payload_length);
						buffer_ptr += payload_length;
						total_received += payload_length;
					}

					header_skipped = 1;
				}
				// else: wait for next packet to finish headers
			}
			else
			{
				//if ((total_received + packet_length) <= IMAGE_BUFFER_SIZE_CAM)
				if ((total_received + packet_length) <= content_length)
				{
					memcpy(buffer_ptr, data_buffer, packet_length);
					buffer_ptr += packet_length;
					total_received += packet_length;
				}
				else
				{
					printf("Buffer overflow!\n");
					nx_packet_release(server_packet);
					break;
				}
			}

            nx_packet_release(server_packet);
        }

        printf("Received image: %lu bytes\n", total_received);

    	total_received = 0; header_skipped = 0;
        tx_thread_sleep(NX_IP_PERIODIC_RATE / 2);

        /* print the received data */
        PRINT_DATA(source_ip_address, source_port, data_buffer);

        /* toggle the green led on success */
        HAL_GPIO_TogglePin(GPIOB, GPIO_PIN_0);
  }

  /* disconnect the socket */
  nx_tcp_socket_disconnect(&TCPSocket, DEFAULT_TIMEOUT);

  /* unbind the socket */
  nx_tcp_client_socket_unbind(&TCPSocket);

  /* delete the socket */
  nx_tcp_socket_delete(&TCPSocket);

  /* print test summary on the UART */
  if(ret == SUCCESS)
  {
    printf("\n-------------------------------------\n\tSUCCESS : %u / %u packets sent\n-------------------------------------\n", count - 1, MAX_PACKET_COUNT);
    Success_Handler();
  }
  else
  {
    printf("\n-------------------------------------\n\tFAIL : %u / %u packets sent\n-------------------------------------\n", count - 1, MAX_PACKET_COUNT);
    Error_Handler();
  }
}

/* ---------------------------------- */
/* Helper: Connect to camera          */
/* ---------------------------------- */
static UINT camera_connect(void)
{
    UINT status;

    /* Create TCP socket if not already created */
    status = nx_tcp_socket_create(&IpInstance, &camera_socket, "Camera Socket",
                                  NX_IP_NORMAL, NX_FRAGMENT_OKAY, NX_IP_TIME_TO_LIVE, 512,
                                  NX_NULL, NX_NULL);
    if (status != NX_SUCCESS)
    {
        printf("Socket create failed: %u\r\n", status);
        return status;
    }

    /* Bind to local port */
    status = nx_tcp_client_socket_bind(&camera_socket, DEFAULT_PORT, NX_WAIT_FOREVER);
    if (status != NX_SUCCESS)
    {
        printf("Socket bind failed: %u\r\n", status);
        nx_tcp_socket_delete(&camera_socket);
        return status;
    }

    /* Connect to Hikvision camera */
    status = nx_tcp_client_socket_connect(&camera_socket, TCP_SERVER_ADDRESS,
                                          TCP_SERVER_PORT, NX_WAIT_FOREVER);
    if (status != NX_SUCCESS)
    {
        printf("Socket connect failed: %u\r\n", status);
        nx_tcp_client_socket_unbind(&camera_socket);
        nx_tcp_socket_delete(&camera_socket);
    }
    else
    {
        printf("Connected to camera.\r\n");
    }

    return status;
}

/* ---------------------------------- */
/* Helper: Disconnect cleanly         */
/* ---------------------------------- */
static VOID camera_disconnect(void)
{
    nx_tcp_socket_disconnect(&camera_socket, NX_WAIT_FOREVER);
    nx_tcp_client_socket_unbind(&camera_socket);
    nx_tcp_socket_delete(&camera_socket);
    printf("Socket closed.\r\n");
}

/* ---------------------------------- */
/* Helper: Fetch one JPEG snapshot    */
/* ---------------------------------- */
static UINT camera_fetch_snapshot(UCHAR *buffer, ULONG buf_size, ULONG *image_len, UINT *keep_alive)
{
    const CHAR http_request[] =
        "GET /ISAPI/Streaming/channels/101/picture HTTP/1.1\r\n"
        //"Host: 192.168.31.235\r\n"
    	"Host: 192.168.1.100\r\n"
        "Authorization: Basic YWRtaW46Q3Jlc3RTdG9yZSEyMzQ=\r\n"
        "Accept: image/jpeg\r\n"
        "Connection: keep-alive\r\n"
        "\r\n";

    UINT status;
    NX_PACKET *packet;
    ULONG total_received = 0;
    ULONG packet_length;
    CHAR data_buf[PAYLOAD_SIZE + 1];
    UINT header_skipped = NX_FALSE;
    ULONG content_length = 0;

    *image_len = 0;
    *keep_alive = 0;  // default assume closed

    /* Allocate and send request packet */
    status = nx_packet_allocate(&AppPool, &packet, NX_TCP_PACKET, TX_WAIT_FOREVER);
    if (status != NX_SUCCESS) return status;

    nx_packet_data_append(packet, (VOID *)http_request, strlen(http_request), &AppPool, TX_WAIT_FOREVER);
    status = nx_tcp_socket_send(&camera_socket, packet, NX_WAIT_FOREVER);
    if (status != NX_SUCCESS)
    {
        printf("Send failed: %u\r\n", status);
        return status;
    }

    /* Receive and parse */
    while (1)
    {
        NX_PACKET *recv_packet;
        status = nx_tcp_socket_receive(&camera_socket, &recv_packet, NX_IP_PERIODIC_RATE * 5);
        if (status != NX_SUCCESS)
        {
            printf("Receive timeout or error: %u\r\n", status);
            return status;
        }

        nx_packet_data_retrieve(recv_packet, data_buf, &packet_length);
        if (packet_length >= sizeof(data_buf))
            packet_length = sizeof(data_buf) - 1;
        data_buf[packet_length] = '\0';

        if (!header_skipped)
        {
            /* Look for Content-Length */
            CHAR *len_ptr = strstr(data_buf, "Content-Length:");
            if (len_ptr)
            {
                len_ptr += strlen("Content-Length:");
                while (*len_ptr == ' ') len_ptr++;
                content_length = strtoul(len_ptr, NULL, 10);
                printf("Content-Length: %lu\r\n", content_length);
            }

            /* Check connection behavior */
            CHAR *conn_ptr = strstr(data_buf, "Connection:");
            if (conn_ptr)
            {
                conn_ptr += strlen("Connection:");
                while (*conn_ptr == ' ' || *conn_ptr == '\t') conn_ptr++;
                if (strncmp(conn_ptr, "keep-alive", 10) == 0)
                    *keep_alive = 1;
                else
                    *keep_alive = 0;
            }

            /* Skip header */
            CHAR *header_end = strstr(data_buf, "\r\n\r\n");
            if (header_end)
            {
                header_end += 4;
                ULONG header_offset = (ULONG)(header_end - data_buf);
                ULONG payload_len = packet_length - header_offset;

                if (payload_len <= buf_size)
                {
                    memcpy(buffer, header_end, payload_len);
                    total_received += payload_len;
                }
                header_skipped = NX_TRUE;
            }
        }
        else
        {
            if ((total_received + packet_length) <= buf_size)
            {
                memcpy(buffer + total_received, data_buf, packet_length);
                total_received += packet_length;
            }
            else
            {
                printf("Buffer overflow prevented!\r\n");
                nx_packet_release(recv_packet);
                break;
            }
        }

        nx_packet_release(recv_packet);

        if (header_skipped && content_length > 0 && total_received >= content_length)
            break;
    }

    *image_len = total_received;
    return NX_SUCCESS;
}

/* ---------------------------------- */
/* Main Thread Entry                  */
/* ---------------------------------- */
VOID App_TCP_Thread_Entry(ULONG thread_input)
{
    UINT status;
    UINT keep_alive;
    ULONG image_len;

    printf("Starting periodic Hikvision snapshots...\r\n");

#ifndef PUBLISHER
    while(1)
	{
		//receive_image("\"test.mosquitto.org\",1883", "airtelgprs.com");
    	receive_image("\"broker.hivemq.com\",1883", "airtelgprs.com");
	}

#else

    //transfer_image("\"test.mosquitto.org\",1883", "airtelgprs.com");
    transfer_image("\"broker.hivemq.com\",1883", "airtelgprs.com");

    status = camera_connect();
    if (status != NX_SUCCESS)
    {
        Error_Handler();
        return;
    }

    while (1)
    {
    	/*starting GPS process*/
//    	GPS_Process();

        /* Fetch one snapshot */
        status = camera_fetch_snapshot(image_buffer, IMAGE_BUFFER_SIZE, &image_len, &keep_alive);

        if (status == NX_SUCCESS)
        {
        	UINT rc;

        	printf("Snapshot OK: %lu bytes (keep_alive=%u)\r\n", image_len, keep_alive);
            HAL_GPIO_TogglePin(GPIOB, GPIO_PIN_0);
            ImageReceivedCount++;
            image_length_global = image_len;
            total_image_size = (uint32_t)image_len;
            //rc = tcp_send_image(image_buffer, image_len);

            publish_image_data();
            //deviceMode = PUBLISHER_MODE;
        }
        else
        {
            printf("Snapshot failed: %u\r\n", status);
        }

        /* Reconnect if camera asked to close connection */
        if (!keep_alive || status != NX_SUCCESS)
        {
            camera_disconnect();
            tx_thread_sleep(NX_IP_PERIODIC_RATE / 2);
            memset(image_buffer, 0, IMAGE_BUFFER_SIZE);

            /* Wait for next period */
            //tx_thread_sleep(SNAPSHOT_PERIOD_SEC * NX_IP_PERIODIC_RATE);
            status = camera_connect();
			if (status != NX_SUCCESS)
			{
				Error_Handler();
				return;
			}
        }
    }
#endif
}

/**
* @brief  Link thread entry
* @param thread_input: ULONG thread parameter
* @retval none
*/
static VOID App_Link_Thread_Entry(ULONG thread_input)
{
  ULONG actual_status;
  UINT linkdown = 0, status;

  while(1)
  {
    /* Get Physical Link stackavailtus. */
    status = nx_ip_interface_status_check(&IpInstance, 0, NX_IP_LINK_ENABLED,
                                      &actual_status, 10);

    if(status == NX_SUCCESS)
    {
      if(linkdown == 1)
      {
        linkdown = 0;
        status = nx_ip_interface_status_check(&IpInstance, 0, NX_IP_ADDRESS_RESOLVED,
                                      &actual_status, 10);
        if(status == NX_SUCCESS)
        {
          /* The network cable is connected again. */
          printf("The network cable is connected again.\n");
          /* Print TCP Echo Client is available again. */
          printf("TCP Echo Client is available again.\n");
        }
        else
        {
          /* The network cable is connected. */
          printf("The network cable is connected.\n");
          /* Send command to Enable Nx driver. */
          nx_ip_driver_direct_command(&IpInstance, NX_LINK_ENABLE,
                                      &actual_status);
          /* Restart DHCP Client. */
          nx_dhcp_stop(&DHCPClient);
          nx_dhcp_start(&DHCPClient);
        }
      }
    }
    else
    {
      if(0 == linkdown)
      {
        linkdown = 1;
        /* The network cable is not connected. */
        printf("The network cable is not connected.\n");
      }
    }

    tx_thread_sleep(NX_ETH_CABLE_CONNECTION_CHECK_PERIOD);
  }
}

/* USER CODE END 1 */
