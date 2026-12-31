/*
 * gps.c
 *
 *  Created on: May 28, 2026
 *      Author: ajayk
 */

#include "gps.h"
#include <string.h>
#include <stdlib.h>
#include <stdio.h>

GPS_t gps;

static UART_HandleTypeDef *gps_uart;

//static uint8_t rx_char;
#define GPS_DMA_BUFFER_SIZE 512

static uint8_t gps_dma_buffer[GPS_DMA_BUFFER_SIZE];
static uint16_t dma_old_pos = 0;

static char line[128];
static uint16_t idx = 0;

static double NMEA_To_Decimal(double value)
{
    int deg = (int)(value / 100);
    double min = value - (deg * 100);

    return deg + (min / 60.0);
}

static int Split_NMEA_Fields(char *str, char *field[], int max_fields)
{
    int count = 0;
    if (!str || max_fields <= 0)
        return 0;

    field[count++] = str;
    while (*str && count < max_fields)
    {
        if (*str == ',')
        {
            *str = '\0';
            field[count++] = str + 1;
        }
        str++;
    }
    return count;
}

static void Parse_RMC(char *str)
{
    char *field[20];
    int count = Split_NMEA_Fields(str, field, 20);

    if(count < 10)
        return;

    gps.valid = (field[2][0] == 'A');

    strncpy(gps.utc_time, field[1], sizeof(gps.utc_time) - 1);
    gps.utc_time[sizeof(gps.utc_time) - 1] = '\0';
    strncpy(gps.date, field[9], sizeof(gps.date) - 1);
    gps.date[sizeof(gps.date) - 1] = '\0';

    if(gps.valid)
    {
        double lat = atof(field[3]);
        double lon = atof(field[5]);

        gps.latitude = NMEA_To_Decimal(lat);
        gps.longitude = NMEA_To_Decimal(lon);

        if(field[4][0] == 'S')
            gps.latitude = -gps.latitude;

        if(field[6][0] == 'W')
            gps.longitude = -gps.longitude;

        gps.speed_kmh = atof(field[7]) * 1.852f;
    }
}

static void Parse_GGA(char *str)
{
    char *field[20];
    int count = Split_NMEA_Fields(str, field, 20);

    if(count < 10)
        return;

    gps.satellites = atoi(field[7]);
    gps.altitude   = atof(field[9]);
}

void GPS_Init(UART_HandleTypeDef *huart)
{
    memset(&gps, 0, sizeof(gps));
    gps_uart = huart;
    idx = 0;
    dma_old_pos = 0;
    HAL_UART_Receive_DMA(gps_uart, gps_dma_buffer, GPS_DMA_BUFFER_SIZE);
}

void GPS_Process(void)
{
    uint16_t dma_pos;

    dma_pos = GPS_DMA_BUFFER_SIZE -
              __HAL_DMA_GET_COUNTER(gps_uart->hdmarx);

    while(dma_old_pos != dma_pos)
    {
        uint8_t rx_char = gps_dma_buffer[dma_old_pos];

        dma_old_pos++;

        if(dma_old_pos >= GPS_DMA_BUFFER_SIZE)
            dma_old_pos = 0;

        if(rx_char == '\r' || rx_char == '\n')
        {
            if(idx > 0)
            {
                line[idx] = 0;

                char temp[128];
                strcpy(temp, line);

                if(strncmp(temp, "$GNRMC", 6) == 0)
                {
                    Parse_RMC(temp);
                }
                else if(strncmp(temp, "$GNGGA", 6) == 0)
                {
                    Parse_GGA(temp);
                }

                idx = 0;
            }
        }
        else
        {
            if(idx < sizeof(line)-1)
            {
                line[idx++] = rx_char;
            }
            else
            {
                idx = 0;
            }
        }
    }
}

void GPS_Print(void)
{
    printf("\r\n=========================\r\n");

    if(gps.valid)
    {
        printf("GPS FIX OK\r\n");

        printf("UTC TIME  : %s\r\n", gps.utc_time);
        printf("DATE      : %s\r\n", gps.date);

        printf("LATITUDE  : %.6f\r\n", gps.latitude);
        printf("LONGITUDE : %.6f\r\n", gps.longitude);

        printf("ALTITUDE  : %.2f m\r\n", gps.altitude);

        printf("SATS      : %d\r\n", gps.satellites);

        printf("SPEED     : %.2f km/h\r\n",
               gps.speed_kmh);
    }
    else
    {
        printf("WAITING FOR GPS FIX...\r\n");
        printf("SATS      : %d\r\n",
               gps.satellites);
    }
}
