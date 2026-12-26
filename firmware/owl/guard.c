/* guard.c: no pin of the owl's board is ever driven, whatever the rest of this program does. Before anything else runs:
 *   1. every pad is made an input that listens to nothing (output off, input off, the pull-down of a chip in reset) and is then isolated from the chip;
 *   2. ACCESSCTRL takes the pads' registers away from both processors, the DMA and the debugger, and is itself locked until the next reset.
 * From there on a write to a pad's register is a bus fault, and the watchdog starts the program again. (RP2350 data sheet, 9.7 and 10.6.) */
#include "guard.h"
#undef gpio_set_function
#undef gpio_init
#include <string.h>
#include "hardware/structs/accessctrl.h"
#include "hardware/structs/psm.h"
#include "hardware/structs/scb.h"
#include "hardware/watchdog.h"
#include "owl.h"
#include "pico/bootrom.h"

#define SAFE (PADS_BANK0_GPIO0_OD_BITS | PADS_BANK0_GPIO0_PDE_BITS | PADS_BANK0_GPIO0_SCHMITT_BITS | 1u << PADS_BANK0_GPIO0_DRIVE_LSB)
#define KEY 0xacce0000u
uint32_t owl_pads[30];                          /* what the firmware would have written there */
uint32_t __uninitialized_ram(owl_before)[30];   /* what stood there when this program started */
uint32_t __uninitialized_ram(owl_lock_before)[2];
owl_fault_t __uninitialized_ram(owl_fault);

/* A start that comes to nothing must not go on for ever with nobody in the room: after so many in a row the ROM's bootloader takes over. The count is in a
 * scratch register that main.c does not use; owl.c clears it when the PC has said something. */
#define STARTS_IN_VAIN 6

static void guard(void)
{
    if (watchdog_caused_reboot()) {
        if (++watchdog_hw->scratch[1] > STARTS_IN_VAIN) {
            watchdog_hw->scratch[1] = 0;
            rom_reset_usb_boot_extra(-1, 0, false);
        }
    } else {
        watchdog_hw->scratch[1] = 0;
        memset(&owl_fault, 0, sizeof owl_fault);
    }
    /* by hand, because the SDK's function leaves a mark by which main.c counts hangs */
    hw_set_bits(&psm_hw->wdsel, PSM_WDSEL_BITS & ~(PSM_WDSEL_ROSC_BITS | PSM_WDSEL_XOSC_BITS));
    watchdog_hw->load = 8000000;
    hw_set_bits(&watchdog_hw->ctrl, WATCHDOG_CTRL_ENABLE_BITS);

    owl_lock_before[0] = accessctrl_hw->lock;
    owl_lock_before[1] = accessctrl_hw->pads_bank0;
    sio_hw->gpio_oe_clr = 0xffffffff;
    if (owl_lock_before[1] & ACCESSCTRL_PADS_BANK0_CORE0_BITS) {        /* if it is shut already it was shut by this, before a restart */
        for (uint pin = 0; pin < 30; pin++) {
            io_bank0_hw->io[pin].ctrl = GPIO_FUNC_NULL;
            owl_before[pin] = pads_bank0_hw->io[pin];
            pads_bank0_hw->io[pin] = SAFE;                              /* the isolation outlives a restart: let the pad follow once, */
            (void)pads_bank0_hw->io[pin];
            pads_bank0_hw->io[pin] = SAFE | PADS_BANK0_GPIO0_ISO_BITS;  /* and hold it there */
        }
        accessctrl_hw->pads_bank0 = KEY;
    }
    accessctrl_hw->lock = KEY | ACCESSCTRL_LOCK_CORE0_BITS | ACCESSCTRL_LOCK_CORE1_BITS;
    __dsb();
    for (uint pin = 0; pin < 30; pin++)
        owl_pads[pin] = PADS_BANK0_GPIO0_RESET;
}

extern int __real_main(void);
int __wrap_main(void);
int __wrap_main(void)
{
    guard();
    owl_paint_stack();
    return __real_main();
}

/* ---- what the SDK does with a pin, but for the pad */

void owl_function(uint pin, uint fn)            /* with the input held high from inside: a pull-up, or a wire at rest */
{
    owl_pads[pin] = (owl_pads[pin] | PADS_BANK0_GPIO0_IE_BITS) & ~(PADS_BANK0_GPIO0_OD_BITS | PADS_BANK0_GPIO0_ISO_BITS);
    io_bank0_hw->io[pin].ctrl = fn << IO_BANK0_GPIO0_CTRL_FUNCSEL_LSB | (uint)GPIO_OVERRIDE_HIGH << IO_BANK0_GPIO0_CTRL_INOVER_LSB;
}
void owl_gpio_init(uint pin)
{
    gpio_set_dir(pin, GPIO_IN);
    gpio_put(pin, 0);
    owl_function(pin, GPIO_FUNC_SIO);
}
void owl_pulls(uint pin, bool up, bool down)
{
    owl_pads[pin] &= ~(PADS_BANK0_GPIO0_PUE_BITS | PADS_BANK0_GPIO0_PDE_BITS);
    owl_pads[pin] |= (up ? PADS_BANK0_GPIO0_PUE_BITS : 0) | (down ? PADS_BANK0_GPIO0_PDE_BITS : 0);
}
void owl_drive(uint pin, uint strength)
{
    owl_pads[pin] = (owl_pads[pin] & ~PADS_BANK0_GPIO0_DRIVE_BITS) | strength << PADS_BANK0_GPIO0_DRIVE_LSB;
}
void owl_analog(uint pin)
{
    owl_function(pin, GPIO_FUNC_NULL);
    owl_pulls(pin, false, false);
    owl_pads[pin] &= ~PADS_BANK0_GPIO0_IE_BITS;
}
void owl_clock_out(uint pin, uint src, uint32_t div)    /* clock_gpio_init_int_frac16 for GPIO 21, line by line */
{
    hard_assert(pin == 21);
    clocks_hw->clk[clk_gpout0].ctrl = src << CLOCKS_CLK_GPOUT0_CTRL_AUXSRC_LSB | CLOCKS_CLK_GPOUT0_CTRL_ENABLE_BITS;
    clocks_hw->clk[clk_gpout0].div = div << CLOCKS_CLK_GPOUT0_DIV_INT_LSB;
    owl_function(pin, GPIO_FUNC_GPCK);
}
void owl_level(uint pin, bool high)
{
    hw_write_masked(&io_bank0_hw->io[pin].ctrl, (uint)(high ? GPIO_OVERRIDE_HIGH : GPIO_OVERRIDE_LOW) << IO_BANK0_GPIO0_CTRL_INOVER_LSB, IO_BANK0_GPIO0_CTRL_INOVER_BITS);
    busy_wait_at_least_cycles(12);              /* two stages of synchronizer, and the bus */
}

/* ---- a fault: where it was, for the PC to ask after the restart that the watchdog makes of it */

void owl_faulted(const uint32_t *sp);
void __used owl_faulted(const uint32_t *sp)
{
    volatile owl_fault_t *f = &owl_fault;       /* nobody reads it before the restart: without this the compiler leaves the writes out */
    f->count++;
    f->cfsr = *(volatile uint32_t *)(PPB_BASE + M33_CFSR_OFFSET);
    f->bfar = *(volatile uint32_t *)(PPB_BASE + M33_BFAR_OFFSET);
    if ((uint32_t)sp >= SRAM_BASE && (uint32_t)sp < SRAM_END - 32) {
        f->lr = sp[5];
        f->pc = sp[6];
    }
    for (;;)
        tight_loop_contents();
}
void isr_hardfault(void);
void __attribute__((naked)) isr_hardfault(void) { pico_default_asm_volatile("mrs r0, msp\n b owl_faulted"); }
void owl_trespass(void) { pads_bank0_hw->io[19] = PADS_BANK0_GPIO0_RESET; }     /* the planted fault: it must not get there */
