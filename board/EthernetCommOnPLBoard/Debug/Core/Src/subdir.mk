################################################################################
# Automatically-generated file. Do not edit!
# Toolchain: GNU Tools for STM32 (13.3.rel1)
################################################################################

# Add inputs and outputs from these tool invocations to the build variables 
S_SRCS += \
../Core/Src/tx_initialize_low_level.s 

C_SRCS += \
../Core/Src/Base64EncodeDecode.c \
../Core/Src/ImageReceive.c \
../Core/Src/ImageTransferThroughSIM.c \
../Core/Src/SMSThrougheSIM.c \
../Core/Src/aes_gcm.c \
../Core/Src/app_threadx.c \
../Core/Src/chacha20poly1305.c \
../Core/Src/gps.c \
../Core/Src/image_crypto.c \
../Core/Src/main.c \
../Core/Src/stm32f7xx_hal_msp.c \
../Core/Src/stm32f7xx_hal_timebase_tim.c \
../Core/Src/stm32f7xx_it.c \
../Core/Src/syscalls.c \
../Core/Src/sysmem.c \
../Core/Src/system_stm32f7xx.c 

OBJS += \
./Core/Src/Base64EncodeDecode.o \
./Core/Src/ImageReceive.o \
./Core/Src/ImageTransferThroughSIM.o \
./Core/Src/SMSThrougheSIM.o \
./Core/Src/aes_gcm.o \
./Core/Src/app_threadx.o \
./Core/Src/chacha20poly1305.o \
./Core/Src/gps.o \
./Core/Src/image_crypto.o \
./Core/Src/main.o \
./Core/Src/stm32f7xx_hal_msp.o \
./Core/Src/stm32f7xx_hal_timebase_tim.o \
./Core/Src/stm32f7xx_it.o \
./Core/Src/syscalls.o \
./Core/Src/sysmem.o \
./Core/Src/system_stm32f7xx.o \
./Core/Src/tx_initialize_low_level.o 

S_DEPS += \
./Core/Src/tx_initialize_low_level.d 

C_DEPS += \
./Core/Src/Base64EncodeDecode.d \
./Core/Src/ImageReceive.d \
./Core/Src/ImageTransferThroughSIM.d \
./Core/Src/SMSThrougheSIM.d \
./Core/Src/aes_gcm.d \
./Core/Src/app_threadx.d \
./Core/Src/chacha20poly1305.d \
./Core/Src/gps.d \
./Core/Src/image_crypto.d \
./Core/Src/main.d \
./Core/Src/stm32f7xx_hal_msp.d \
./Core/Src/stm32f7xx_hal_timebase_tim.d \
./Core/Src/stm32f7xx_it.d \
./Core/Src/syscalls.d \
./Core/Src/sysmem.d \
./Core/Src/system_stm32f7xx.d 


# Each subdirectory must supply rules for building sources it contributes
Core/Src/%.o Core/Src/%.su Core/Src/%.cyclo: ../Core/Src/%.c Core/Src/subdir.mk
	arm-none-eabi-gcc "$<" -mcpu=cortex-m7 -std=gnu11 -g3 -DDEBUG -DUSE_HAL_DRIVER -DSTM32F767xx -DTX_INCLUDE_USER_DEFINE_FILE -DNX_INCLUDE_USER_DEFINE_FILE -c -I../Core/Inc -I../Drivers/STM32F7xx_HAL_Driver/Inc -I../Drivers/STM32F7xx_HAL_Driver/Inc/Legacy -I../Drivers/CMSIS/Device/ST/STM32F7xx/Include -I../Drivers/CMSIS/Include -I../AZURE_RTOS/App -I../NetXDuo/App -I../NetXDuo/Target -I../Drivers/BSP/Components/lan8742/ -I../Middlewares/ST/netxduo/common/drivers/ethernet/ -I../Middlewares/ST/netxduo/addons/dhcp/ -I../Middlewares/ST/netxduo/common/inc/ -I../Middlewares/ST/netxduo/ports/cortex_m7/gnu/inc/ -I../Middlewares/ST/threadx/common/inc/ -I../Middlewares/ST/threadx/ports/cortex_m7/gnu/inc/ -O0 -ffunction-sections -fdata-sections -Wall -fstack-usage -fcyclomatic-complexity -MMD -MP -MF"$(@:%.o=%.d)" -MT"$@" --specs=nano.specs -mfpu=fpv5-d16 -mfloat-abi=hard -mthumb -o "$@"
Core/Src/%.o: ../Core/Src/%.s Core/Src/subdir.mk
	arm-none-eabi-gcc -mcpu=cortex-m7 -g3 -DDEBUG -c -x assembler-with-cpp -MMD -MP -MF"$(@:%.o=%.d)" -MT"$@" --specs=nano.specs -mfpu=fpv5-d16 -mfloat-abi=hard -mthumb -o "$@" "$<"

clean: clean-Core-2f-Src

clean-Core-2f-Src:
	-$(RM) ./Core/Src/Base64EncodeDecode.cyclo ./Core/Src/Base64EncodeDecode.d ./Core/Src/Base64EncodeDecode.o ./Core/Src/Base64EncodeDecode.su ./Core/Src/ImageReceive.cyclo ./Core/Src/ImageReceive.d ./Core/Src/ImageReceive.o ./Core/Src/ImageReceive.su ./Core/Src/ImageTransferThroughSIM.cyclo ./Core/Src/ImageTransferThroughSIM.d ./Core/Src/ImageTransferThroughSIM.o ./Core/Src/ImageTransferThroughSIM.su ./Core/Src/SMSThrougheSIM.cyclo ./Core/Src/SMSThrougheSIM.d ./Core/Src/SMSThrougheSIM.o ./Core/Src/SMSThrougheSIM.su ./Core/Src/aes_gcm.cyclo ./Core/Src/aes_gcm.d ./Core/Src/aes_gcm.o ./Core/Src/aes_gcm.su ./Core/Src/app_threadx.cyclo ./Core/Src/app_threadx.d ./Core/Src/app_threadx.o ./Core/Src/app_threadx.su ./Core/Src/chacha20poly1305.cyclo ./Core/Src/chacha20poly1305.d ./Core/Src/chacha20poly1305.o ./Core/Src/chacha20poly1305.su ./Core/Src/gps.cyclo ./Core/Src/gps.d ./Core/Src/gps.o ./Core/Src/gps.su ./Core/Src/image_crypto.cyclo ./Core/Src/image_crypto.d ./Core/Src/image_crypto.o ./Core/Src/image_crypto.su ./Core/Src/main.cyclo ./Core/Src/main.d ./Core/Src/main.o ./Core/Src/main.su ./Core/Src/stm32f7xx_hal_msp.cyclo ./Core/Src/stm32f7xx_hal_msp.d ./Core/Src/stm32f7xx_hal_msp.o ./Core/Src/stm32f7xx_hal_msp.su ./Core/Src/stm32f7xx_hal_timebase_tim.cyclo ./Core/Src/stm32f7xx_hal_timebase_tim.d ./Core/Src/stm32f7xx_hal_timebase_tim.o ./Core/Src/stm32f7xx_hal_timebase_tim.su ./Core/Src/stm32f7xx_it.cyclo ./Core/Src/stm32f7xx_it.d ./Core/Src/stm32f7xx_it.o ./Core/Src/stm32f7xx_it.su ./Core/Src/syscalls.cyclo ./Core/Src/syscalls.d ./Core/Src/syscalls.o ./Core/Src/syscalls.su ./Core/Src/sysmem.cyclo ./Core/Src/sysmem.d ./Core/Src/sysmem.o ./Core/Src/sysmem.su ./Core/Src/system_stm32f7xx.cyclo ./Core/Src/system_stm32f7xx.d ./Core/Src/system_stm32f7xx.o ./Core/Src/system_stm32f7xx.su ./Core/Src/tx_initialize_low_level.d ./Core/Src/tx_initialize_low_level.o

.PHONY: clean-Core-2f-Src

