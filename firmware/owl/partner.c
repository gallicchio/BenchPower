/* partner.c: the chip's second processor plays a bus and a chip on it. The pads are shut (guard.c), so the I2C block sees nothing of what it does itself, and it looks: without
 * its own STOP at its pins it waits until the program's patience ends (seen on the owl, 2026-12-25). So this copies what the first processor's side gives to the
 * two wires back to their inputs, and is a part that answers there: its address, its bytes, its acknowledge.
 *
 * It runs from RAM, for the flash goes away while it is written, and touches nothing but the two pins' IO_BANK0 registers. A turn takes some 0.4 us: a wire
 * that rises slowly. The emulated chip has no second processor: there
 * partner_there is false, the two Qwiic buses, which the first processor plays bit by bit, have a partner in between, and the I2C blocks have none. */
#include "owl.h"
#include "hardware/structs/io_bank0.h"
#include "hardware/structs/scb.h"
#include "hardware/structs/sio.h"
#include "hardware/sync.h"
#include "hardware/timer.h"
#include "pico/platform.h"

volatile partner_t partner = {.sda = -1, .on = -1};
bool partner_there;

#define IDLE 0
#define ADDRESS 1
#define TAKE 2
#define GIVE 3
#define DEAF 4                      /* somebody else is spoken to: until the next START */
#define HIGH_BIT (1u << IO_BANK0_GPIO0_CTRL_INOVER_LSB)     /* INOVER is 2 for low and 3 for high: one bit, set and cleared by itself, for the first processor writes there too */

static inline bool let_go(uint32_t status) { return !(status & IO_BANK0_GPIO0_STATUS_OETOPAD_BITS) || status & IO_BANK0_GPIO0_STATUS_OUTTOPAD_BITS; }
static inline void wire(int pin, bool high)
{
    *(volatile uint32_t *)((uintptr_t)&io_bank0_hw->io[pin].ctrl + (high ? REG_ALIAS_SET_BITS : REG_ALIAS_CLR_BITS)) = HIGH_BIT;
}

static struct {
    int now;
    bool scl_was, sda_was, mine;                            /* mine: this end lets SDA go */
    unsigned phase, bit;
    uint8_t sh;
} at = {.now = -1};

static inline void __attribute__((always_inline)) turn(void)
{
    partner.turns++;
    const int p = partner.sda;
    if (p != at.now) {
        if (at.now >= 0)
            wire(at.now, true), wire(at.now + 1, true);
        at.now = p;
        at.scl_was = at.sda_was = at.mine = true;
        at.phase = IDLE;
        partner.on = p;
    }
    if (p < 0)
        return;
    const bool from_sda = let_go(io_bank0_hw->io[p].status);        /* first: SDA may change as soon as SCL is low */
    const bool scl = let_go(io_bank0_hw->io[p + 1].status), sda = from_sda && at.mine;
    if (scl && at.scl_was) {
        if (at.sda_was && !sda)
            at.phase = ADDRESS, at.bit = 0, at.sh = 0, at.mine = true, partner.starts++;
        else if (!at.sda_was && sda)
            at.phase = IDLE, partner.stops++;
    } else if (scl) {                                   /* SCL rises: a bit stands */
        if (at.phase == ADDRESS || at.phase == TAKE)
            at.sh = at.bit < 8 ? (uint8_t)(at.sh << 1 | sda) : at.sh, at.bit++;
        else if (at.phase == GIVE && ++at.bit == 9)
            at.sh = sda;                                   /* their acknowledge; low: one more */
    } else if (at.scl_was) {                               /* SCL falls: the next bit is put there */
        if (at.bit == 8) {
            if (at.phase == ADDRESS) {
                if (partner.answers && at.sh >> 1 == partner.addr)
                    at.mine = false;
                else
                    at.phase = DEAF;
            } else if (at.phase == TAKE) {
                if (partner.n_got < sizeof partner.got)
                    partner.got[partner.n_got++] = at.sh;
                at.mine = false;
            } else {
                at.mine = true;
            }
        } else if (at.bit == 9) {
            at.bit = 0;
            at.mine = true;
            if (at.phase == ADDRESS)
                at.phase = at.sh & 1 ? GIVE : TAKE, at.sh = 0;
            else if (at.phase == GIVE && at.sh)
                at.phase = DEAF;
            if (at.phase == GIVE) {
                at.sh = partner.give = (uint8_t)(partner.give * 5 + 0x35);     /* never the same twice in 256 */
                at.mine = at.sh >> 7;
                partner.n_gave++;
            }
        } else if (at.phase == GIVE) {
            at.mine = at.sh >> (7 - at.bit) & 1;
        }
    }
    wire(p, from_sda && at.mine);
    wire(p + 1, scl);
    at.scl_was = scl;
    at.sda_was = from_sda && at.mine;
}
static void __attribute__((noreturn, optimize("no-jump-tables"))) __not_in_flash_func(second)(void)
{
    for (;;)
        turn();
}
void partner_turn(void) { if (!partner_there) turn(); }     /* no second processor: the first one does it in between, while it plays a bus by itself (guard.h) */

static uint32_t stack2[256];
static void __attribute__((naked, noreturn)) __not_in_flash_func(second_starts)(void) { pico_default_asm_volatile("b %c0" : : "i" (second)); }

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
    partner.sda = (int8_t)sda;
    for (const uint64_t end = time_us_64() + 100; partner.on != sda;) {
        partner_turn();
        if (time_us_64() > end)
            return partner_there = false;
    }
    return true;
}
