/* What Raspberry Pi's debugprobe leaves undone on this board's probes. It is added to their build by benchpower_probe.cmake; debugprobe's own files stay as
 * they are.
 *
 * SWDIO is read back on a pin of its own, GPIO 13, behind a buffer (PROBE_IO_SWDI, as in Raspberry Pi's Debug Probe). debugprobe gives that pin to nobody:
 * the PIO reads a pad whatever its function. On the RP2040 of their probe that is enough, because a pad's input is on after a reset. On an RP2350 it is off
 * (PADS_BANK0, IE resets to 0: data sheet, 9.11.3), the pin reads 0 for ever, and no debug port ever answers. Found on the emulated chip, 2026-12-24.
 *
 * gpio_init() and not pio_gpio_init(): debugprobe sets the PIO's direction bit of this pin too (two pins from SWCLK on), and as a PIO pin it would drive
 * against the buffer. */
#include "pico/stdlib.h"
#include "probe_config.h"

static void __attribute__((constructor)) benchpower_probe_pins(void)
{
    gpio_init(PROBE_PIN_SWDI);
}
