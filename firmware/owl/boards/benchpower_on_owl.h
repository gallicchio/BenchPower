/* benchpower_on_owl.h: ../../boards/benchpower.h's chip with half of its flash, so that the settings go into the sector at 1 MB - 4 KB: the last sector of
 * the 2 MB is where the owl's own program keeps its calibration. */
#ifndef _BOARDS_BENCHPOWER_ON_OWL_H
#define _BOARDS_BENCHPOWER_ON_OWL_H
#define PICO_RP2350A 1
#define PICO_XOSC_STARTUP_DELAY_MULTIPLIER 64
#define PICO_BOOT_STAGE2_CHOOSE_W25Q080 1
#define PICO_FLASH_SPI_CLKDIV 2
#define PICO_FLASH_SIZE_BYTES (1024 * 1024)
#define PICO_RP2350_A2_SUPPORTED 1
#endif
