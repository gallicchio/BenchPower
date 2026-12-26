/* partner.c: the chip's second processor plays a bus and a chip on it. The pads are shut (guard.c), so the I2C block sees nothing of what it does itself, and it looks: without
 * its own STOP at its pins it waits until the program's patience ends (seen on the owl, 2026-12-25). So this copies what the first processor's side gives to the
 * two wires back to their inputs, and is a part that answers there: its address, its bytes, its acknowledge.
 *
 * It runs from RAM, for the flash goes away while it is written, and touches nothing but the two pins' IO_BANK0 registers. A turn is a wire that
 * rises slowly; `counts` says how long one takes on the chip (turn_ns). The emulated chip has no second processor: there
 * partner_there is false, the two Qwiic buses, which the first processor plays bit by bit, have a partner in between, and the I2C blocks have none. */
#include "owl.h"
#include "hardware/structs/busctrl.h"
#include "hardware/structs/io_bank0.h"
#include "hardware/structs/scb.h"
#include "hardware/structs/sio.h"
#include "hardware/sync.h"
#include "hardware/timer.h"
#include "pico/platform.h"

#define PARTNER_MEMORY __scratch_x("partner")         /* what the second processor looks at all the time is not in the first one's way */
volatile partner_t partner PARTNER_MEMORY = {.sda = -1, .on = -1};
bool partner_there;

#define HIGH_BIT (1u << IO_BANK0_GPIO0_CTRL_INOVER_LSB)     /* INOVER is 2 for low and 3 for high: one bit, set and cleared by itself, for the first processor writes there too */

static inline bool let_go(int pin)
{
    const uint32_t status = io_bank0_hw->io[pin].status;
    return !(status & IO_BANK0_GPIO0_STATUS_OETOPAD_BITS) || status & IO_BANK0_GPIO0_STATUS_OUTTOPAD_BITS;
}
static inline void wire(int pin, bool high)
{
    *(volatile uint32_t *)((uintptr_t)&io_bank0_hw->io[pin].ctrl + (high ? REG_ALIAS_SET_BITS : REG_ALIAS_CLR_BITS)) = HIGH_BIT;
}

#include "partner_turn.h"

static void __attribute__((noreturn, optimize("no-jump-tables"))) __scratch_x("second") second(void)     /* memory that the first processor does not use */
{
    for (;;)
        turn();
}
void partner_turn(void) { if (!partner_there) turn(); }     /* no second processor: the first one does it in between, while it plays a bus by itself (guard.h) */

static uint32_t stack2[256];
static void __attribute__((naked, noreturn)) __scratch_x("second") second_starts(void) { pico_default_asm_volatile("b %c0" : : "i" (second)); }

void partner_start(void)            /* data sheet 5.3: the ROM's handshake with a processor that waits */
{
    const uint32_t say[] = {0, 0, 1, scb_hw->vtor, (uint32_t)(stack2 + count_of(stack2)), (uint32_t)second_starts | 1};
    const uint64_t end = time_us_64() + 5000;
    partner_there = false;
    for (unsigned k = 0; k < count_of(say);) {
        if (!say[k]) {
            while (sio_hw->fifo_st & SIO_FIFO_ST_VLD_BITS && time_us_64() < end)
                (void)sio_hw->fifo_rd;
            __sev();
        }
        while (!(sio_hw->fifo_st & SIO_FIFO_ST_RDY_BITS))
            if (time_us_64() > end)
                return;
        sio_hw->fifo_wr = say[k];
        __sev();
        while (!(sio_hw->fifo_st & SIO_FIFO_ST_VLD_BITS))
            if (time_us_64() > end)
                return;
        k = sio_hw->fifo_rd == say[k] ? k + 1 : 0;
    }
    partner_there = true;
}

bool partner_at(int sda)            /* -1: at no bus */
{
    if (partner_there)                  /* the first one asks the I2C block and the timer all the time, by the same bridge; and the DMA must not lose samples there */
        busctrl_hw->priority = sda < 0 ? 0 : BUSCTRL_BUS_PRIORITY_PROC1_BITS | BUSCTRL_BUS_PRIORITY_DMA_R_BITS | BUSCTRL_BUS_PRIORITY_DMA_W_BITS;
    partner.sda = (int8_t)sda;
    for (const uint64_t end = time_us_64() + 100; partner.on != sda;) {
        partner_turn();
        if (time_us_64() > end)
            return partner_there = false;
    }
    return true;
}
