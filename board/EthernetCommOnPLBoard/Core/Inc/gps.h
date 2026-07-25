#ifndef GPS_H
#define GPS_H

#include "main.h"

typedef struct
{
    uint8_t valid;
    char utc_time[16];
    char date[16];
    double latitude;
    double longitude;
    float speed_kmh;
    int satellites;
    float altitude;
} GPS_t;

extern GPS_t gps;
void GPS_Init(UART_HandleTypeDef *huart);
void GPS_Process(void);
void GPS_Print(void);

#endif
