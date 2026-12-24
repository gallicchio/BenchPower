/* hal.h: everything the firmware asks of the hardware. hal_rp2350.c does it on the board, test/sim_board.c on a PC; nothing else
 * in src/ knows which. It is kept this small because what is below it is what no simulator runs. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* the four I2C buses: A and B on the board, and the two Qwiic sockets */
enum { BUS_A, BUS_B, BUS_QW1, BUS_QW2 };
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr);  /* write, then read after a repeated start */
void hal_adc_spi(unsigned chip, const uint8_t *out, uint8_t *in, size_t n);    /* one frame to a voltage-input ADC */
void hal_adc_sync(uint32_t low_us);                                            /* a low pulse on both ADCs' SYNC/RESET pin */
unsigned hal_analog(unsigned mux, unsigned channel);                           /* 0..4095 of 3.3 V, after the multiplexer has settled */

void hal_pull_low(unsigned pin, bool low);      /* open drain: held low, or let go. For ALLOFF_N, PRBx_RUN and PRB_BOOT_N only */
bool hal_get(unsigned pin);
bool hal_fell(unsigned pin);                    /* has it gone low since this was last asked? However short: the pin's own latch */
void hal_leds(const uint32_t *grb, unsigned n);              /* 0x00GGRRBB each */

uint64_t hal_us(void);
void hal_delay_us(uint32_t us);                 /* wait: USB and the watchdog go on, nothing of ours does */
void hal_poll(void);                            /* inside every long wait: USB and the watchdog */

bool hal_keep(const void *data, size_t n);      /* the settings' page of the flash, 256 bytes at the most */
void hal_kept(void *data, size_t n);

void hal_write(const char *s, size_t n);        /* to the host; waits while the host is slow, gives up when it is gone */
void hal_debug_write(const char *s, size_t n);  /* to the debug UART: 87 us a character, and nobody has to listen */
bool hal_host(void);                            /* a PC has this board configured */
const char *hal_serial(void);
void hal_bootloader(void);                      /* does not return */
