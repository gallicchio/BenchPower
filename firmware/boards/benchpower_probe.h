/* A debug probe of BenchPower for the Pico SDK: an RP2354A with the pins of Raspberry Pi's Debug Probe, so that their debugprobe firmware
 * builds for it unchanged (it knows the board by RASPBERRYPI_DEBUG_PROBE). The Debug Probe has five LEDs and this board none: they are
 * given pins that go nowhere here (gen/pins.py, PROBE). */
#pragma once

pico_board_cmake_set(PICO_PLATFORM, rp2350)

#define RASPBERRYPI_DEBUG_PROBE
#define BENCHPOWER_PROBE
#define PICO_RP2350A 1

#define DEBUG_PROBE_USB_CONNECTED_LED_PIN 18
#define DEBUG_PROBE_DAP_CONNECTED_LED_PIN 19
#define DEBUG_PROBE_DAP_RUNNING_LED_PIN 20
#define DEBUG_PROBE_UART_RX_LED_PIN 21
#define DEBUG_PROBE_UART_TX_LED_PIN 22

#define PICO_BOOT_STAGE2_CHOOSE_W25Q080 1
#define PICO_FLASH_SPI_CLKDIV 2
pico_board_cmake_set_default(PICO_FLASH_SIZE_BYTES, (2 * 1024 * 1024))
#define PICO_FLASH_SIZE_BYTES (2 * 1024 * 1024)
#define PICO_XOSC_STARTUP_DELAY_MULTIPLIER 64
#define PICO_RP2350_A2_SUPPORTED 1
