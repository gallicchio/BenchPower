/* main.c: BenchPower's firmware on the board. Everything it does is in board.c and below; this is the start, the loop, and what happens
 * when something hangs: the watchdog starts the controller again, which changes no output (the expanders keep them, and board_start()
 * reads back what is on), and after three times in a row the bootloader takes over, so that a bad image can be replaced over USB
 * with nobody at the bench. */
#include "board.h"
#include "commands.h"
#include "hal.h"
#include "hal_target.h"
#include "hardware/watchdog.h"
#include "pico/stdlib.h"
#include "tusb.h"

/* The SDK's reset interface lets the PC name a pin for the ROM to blink while it waits for a program. On this board every pin holds something. */
#if !PICO_STDIO_USB_RESET_BOOTSEL_FIXED_ACTIVITY_LED || defined PICO_STDIO_USB_RESET_BOOTSEL_ACTIVITY_LED
#error "the PC could choose a pin for the ROM's activity light"
#endif

#define HANGS_TO_BOOTLOADER 3       /* counted in watchdog scratch register 0, which a power cycle clears */

int main(void)
{
    if (watchdog_enable_caused_reboot()) {      /* only a timeout, not a reboot that was asked for */
        if (++watchdog_hw->scratch[0] >= HANGS_TO_BOOTLOADER) {
            watchdog_hw->scratch[0] = 0;
            hal_bootloader();
        }
    } else {
        watchdog_hw->scratch[0] = 0;
    }
    hal_init();
    hal_watch();
    board_start();
    tusb_init();
    uint64_t start = hal_us();
    for (;;) {
        board_task();
        for (char c = 0; c != '\n' && tud_cdc_available();) {      /* a line at a time: the rest has its turn between them */
            c = (char)tud_cdc_read_char();
            commands_char(FROM_PC, c);
        }
        for (int c = 0; c != '\n' && (c = hal_debug_get()) != -1;) {       /* and of the debug UART */
            if (c == -2)
                commands_spoilt(FROM_DEBUG);
            else
                commands_char(FROM_DEBUG, (char)c);
        }
        if (hal_reboot_asked()) {
            watchdog_reboot(0, 0, 10);
            for (;;)
                tight_loop_contents();
        }
        if (watchdog_hw->scratch[0] && hal_us() - start > 60000000)
            watchdog_hw->scratch[0] = 0;        /* a minute without a hang: the count starts again */
    }
}
