/* guard.h: the compiler puts this before hal_rp2350.c and main.c (-include), which are otherwise the board's own files, unchanged. What they do to the chip
 * they do; what they would do to the pads goes into a table in memory (owl_pads), because on the owl's board those pins belong to other chips. */
#pragma once
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/pio.h"

/* the SDK's functions that write to a pad's register: guard.c has their like */
void owl_function(uint pin, uint fn);
void owl_gpio_init(uint pin);
void owl_pulls(uint pin, bool up, bool down);
void owl_drive(uint pin, uint strength);
void owl_analog(uint pin);
void owl_clock_out(uint pin, uint src, uint32_t div);
#define gpio_set_function(pin, fn) owl_function(pin, fn)
#define gpio_init(pin) owl_gpio_init(pin)
#define gpio_pull_up(pin) owl_pulls(pin, true, false)
#define gpio_disable_pulls(pin) owl_pulls(pin, false, false)
#define gpio_set_drive_strength(pin, s) owl_drive(pin, s)
#define pio_gpio_init(pio, pin) owl_function(pin, PIO_FUNCSEL_NUM(pio, pin))
#define adc_gpio_init(pin) owl_analog(pin)
#define clock_gpio_init(pin, src, div) owl_clock_out(pin, src, div)

/* the Qwiic buses' waits and looks: with one processor the partner has its turn in them (partner.c) */
#ifdef OWL_HAL
#include "hardware/timer.h"
#include "owl.h"
static inline void owl_wait_us(uint32_t us)
{
    const uint64_t end = time_us_64() + us;
    do
        partner_turn();
    while (time_us_64() < end);
}
static inline bool owl_get(uint pin) { partner_turn(); partner_turn(); return gpio_get(pin); }
#define busy_wait_us(us) owl_wait_us(us)
#define gpio_get(pin) owl_get(pin)
#endif

/* hal.h's functions by another name: owl.c has the ones that the firmware calls, does with these what the board's firmware does, and then asks the model */
#ifdef OWL_HAL
#define hal_i2c real_hal_i2c
#define hal_adc_spi real_hal_adc_spi
#define hal_adc_sync real_hal_adc_sync
#define hal_analog real_hal_analog
#define hal_pull_low real_hal_pull_low
#define hal_get real_hal_get
#define hal_fell real_hal_fell
#define hal_leds real_hal_leds
#define hal_us real_hal_us
#define hal_delay_us real_hal_delay_us
#define hal_poll real_hal_poll
#define hal_keep real_hal_keep
#define hal_write real_hal_write
#define hal_debug_write real_hal_debug_write
#define hal_host real_hal_host
#define hal_init real_hal_init
#endif
#ifdef OWL_MAIN
#define commands_char owl_char
#define board_task owl_round
#endif
