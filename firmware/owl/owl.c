/* owl.c: hal.h for an RP2354A that has none of BenchPower's chips around it. Each function first does what the board's firmware does (hal_rp2350.c's own
 * function, by the name real_...), on the chip's own I2C, SPI, ADC, PIO, UART, flash and USB, with the pads shut (guard.c); then board_model.c, on the
 * same processor, says what the board's chips would have answered. What the model takes to think is not seen by the firmware: its clock stands meanwhile.
 *
 * The PC speaks to it over the one serial port that the board has. A line that begins with the character 1 is for this file or the model, and what comes back
 * for it begins with the character 1 as well; every other line is the firmware's. (owlboard.py; the list is at `side`.) */
#include "owl.h"
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "board.h"
#include "board_model.h"
#include "board_pins.h"
#include "board_tables.h"
#include "commands.h"
#include "hal.h"
#include "hal_target.h"
#include "hardware/i2c.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/flash.h"
#include "hardware/gpio.h"
#include "hardware/structs/accessctrl.h"
#include "hardware/sync.h"
#include "hardware/timer.h"
#include "hardware/uart.h"
#include "hardware/watchdog.h"
#include "pico/stdlib.h"
#include "tusb.h"

extern bool real_hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr);
extern void real_hal_adc_spi(unsigned chip, const uint8_t *out, uint8_t *in, size_t n), real_hal_adc_sync(uint32_t low_us), real_hal_pull_low(unsigned pin, bool low);
extern unsigned real_hal_analog(unsigned mux, unsigned channel);
extern bool real_hal_get(unsigned pin), real_hal_fell(unsigned pin), real_hal_host(void), real_hal_keep(const void *data, size_t n);
extern void real_hal_leds(const uint32_t *grb, unsigned n), real_hal_poll(void), real_hal_init(void);
extern void real_hal_write(const char *s, size_t n), real_hal_debug_write(const char *s, size_t n);

/* what the chip did that it should not have: counted here, asked for with "counts" */
static struct { unsigned i2c_answered, i2c_data, i2c_slow, spi_bits, pin_level, drain; } wrong;
static struct { unsigned n; uint32_t least, most; } i2c_us[4];                              /* transfers that nobody answered */
static struct { unsigned n, bytes; } i2c_done[4];
static struct { uint32_t turns, us; } partner_took;

/* ---- time: the chip's, without what the model takes, and with what a test skips */
static unsigned depth;
static uint64_t since, held, skipped, heard, last_poll, worst_gap;
static uint32_t silence_s = 180;
uint64_t hal_us(void) { return (depth ? since : time_us_64()) - held + skipped; }
uint64_t model_us(void) { return hal_us(); }
static void still(void) { if (!depth++) since = time_us_64(); }
static void again(void) { if (!--depth) held += time_us_64() - since; }
/* The simulator stands still between two lines from the PC, and some tests count on it: "the next answer is wrong", then "restart". So the board stands for a
 * moment after a command to the model, until the PC says something else; the USB and the watchdog go on. Half a millisecond passes at the next one, as it does
 * there: a wire falls in that time. */
#define STAND_US 20000
static uint64_t stand_until;
static void stand(void) { if (!stand_until) still(); stand_until = time_us_64() + STAND_US; }
static void go_on(void) { if (stand_until) again(); stand_until = 0; }

/* ---- the model has a stack of its own: the 4 KB of the board's firmware are measured, and nothing of the model's is to be in them */
static uint8_t __attribute__((aligned(8))) model_stack[16384];
static bool on_it;
static void __attribute__((naked, noinline)) elsewhere(void (*fn)(void *), void *arg, void *top)
{
    (void)fn, (void)arg, (void)top;
    pico_default_asm_volatile("push {r4, lr}\n mov r4, sp\n mov sp, r2\n mov r3, r0\n mov r0, r1\n blx r3\n mov sp, r4\n pop {r4, pc}\n");
}
static void ask_model(void (*fn)(void *), void *arg)
{
    still();
    if (on_it) {
        fn(arg);
    } else {
        on_it = true;
        elsewhere(fn, arg, model_stack + sizeof model_stack);
        on_it = false;
    }
    again();
}

extern uint32_t __StackTop, __StackBottom;
#define PAINT 0x5ac3a53cu
void __noinline owl_paint_stack(void)
{
    uint32_t *here = __builtin_frame_address(0);
    for (uint32_t *p = &__StackBottom; p < here - 16; p++)
        *p = PAINT;
}
static unsigned stack_used(void)
{
    uint32_t *p = &__StackBottom;
    while (p < &__StackTop && *p == PAINT)
        p++;
    return 4 * (unsigned)(&__StackTop - p);
}

/* ---- the debug UART with nobody at its pins: what the PC gives for it goes out of the UART and, inside the chip, into it again (PL011: LBE) */
static uint8_t feed[600];
static unsigned feed_n, feed_at;
static char caught[4096];
static unsigned caught_n;
#define U uart_get_hw(uart0)
static void feed_uart(void)
{
    if (!feed_n)
        return;
    hw_set_bits(&U->cr, UART_UARTCR_LBE_BITS);
    while (feed_at < feed_n && !(U->fr & UART_UARTFR_TXFF_BITS))
        U->dr = feed[feed_at++];
    if (feed_at == feed_n && U->fr & UART_UARTFR_TXFE_BITS && !(U->fr & UART_UARTFR_BUSY_BITS)) {
        busy_wait_us(20);
        hw_clear_bits(&U->cr, UART_UARTCR_LBE_BITS);
        feed_n = feed_at = 0;
    }
}

void hal_poll(void)
{
    const uint64_t t = hal_us();
    if (last_poll && t - last_poll > worst_gap)
        worst_gap = t - last_poll;
    last_poll = t;
    real_hal_poll();
    feed_uart();
    if (time_us_64() - heard > 1000000ull * silence_s)      /* nobody has said anything for so long: the ROM's bootloader, for the next one */
        hal_bootloader();
}

/* ---- the board up to now */
static bool fell, was_up = true;
static void look_now(void *x)
{
    (void)x;
    model_physics();
    const bool up = model_alloff_volts() > 0.8;
    fell |= was_up && !up;
    was_up = up;
}
static void look(void) { ask_model(look_now, NULL); }

void hal_delay_us(uint32_t us)
{
    for (const uint64_t end = hal_us() + us; hal_us() < end; look())
        hal_poll();
}
void front_run(uint32_t us, bool firmware)              /* called by the model: the clock goes on meanwhile, and faster */
{
    const unsigned was = depth;
    depth = 1;
    again();
    for (const uint64_t end = hal_us() + us; hal_us() < end;) {
        skipped += 200;
        look();
        firmware ? board_task() : real_hal_poll();
    }
    last_poll = 0;
    still();
    depth = was;
}
void front_restart(void)
{
    const unsigned was = depth;
    depth = 1;
    again();
    board_start();
    still();
    depth = was;
}
void front_host(bool there) { (void)there; }

/* ---- the buses */
typedef struct { unsigned bus; uint8_t addr; const uint8_t *w; size_t nw; uint8_t *r; size_t nr; bool ok; } transfer;
static void talk(void *x)
{
    transfer *t = x;
    look_now(NULL);
    t->ok = !(t->nw || !t->nr) || chip_start(t->bus, t->addr, false, false);
    for (size_t k = 0; t->ok && k < t->nw; k++)
        t->ok = chip_write(t->bus, t->w[k], !t->nr && k + 1 == t->nw);
    if (t->ok && t->nr)
        t->ok = chip_start(t->bus, t->addr, true, t->nw > 0);
    for (size_t k = 0; t->ok && k < t->nr; k++)
        t->r[k] = chip_read(t->bus, k + 1 == t->nr);
    chip_stop(t->bus);
}
/* The transfer itself, with the second processor as the other end if there is one. What the firmware then gets is the model's answer; what went over the wires is
 * compared here. Every eighth time nobody answers, as with a chip that is dead. */
/* The SDK's read is back with the last byte, before the STOP. The partner stays until that is over: a block that has not seen its STOP takes the bus for busy from then on (third run) */
static void until_stop(unsigned bus)
{
    const uint64_t end = time_us_64() + 100;
    if (partner_there && bus < 2)
        while ((i2c_get_hw(bus == BUS_A ? i2c0 : i2c1)->status & I2C_IC_STATUS_MST_ACTIVITY_BITS || !partner.stops) && time_us_64() < end)
            tight_loop_contents();
    if (partner_there)
        busy_wait_us(3);
}
static bool transfer_for_real(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr, bool answers)
{
    partner.answers = answers;
    partner.addr = addr;
    partner.n_got = partner.n_gave = partner.starts = partner.stops = 0;
    uint8_t give = partner.give;
    partner_at(2 * (int)bus);
    const bool there = partner_there || bus >= 2;
    const uint32_t turns = partner.turns;
    const uint64_t from = time_us_64();
    const bool ok = real_hal_i2c(bus, addr, w, nw, r, nr);
    const uint32_t us = (uint32_t)(time_us_64() - from);
    if (partner_there)
        partner_took.turns += partner.turns - turns, partner_took.us += us;
    until_stop(bus);
    partner_at(-1);
    if (!there)                                         /* the emulated chip: the block sees no STOP, and gives up when the firmware's patience ends */
        return wrong.i2c_answered += ok, ok;
    wrong.i2c_answered += ok != answers;
    if (answers && ok) {
        bool same = partner.n_got == nw && partner.n_gave == nr && partner.starts == 1u + (nw && nr) && partner.stops == 1;
        for (size_t k = 0; k < nw && same; k++)
            same = partner.got[k] == w[k];
        for (size_t k = 0; k < nr && same; k++)
            same = r[k] == (give = (uint8_t)(give * 5 + 0x35));
        wrong.i2c_data += !same;
        i2c_done[bus].bytes += nw + nr;
    }
    const uint32_t bits = 9 * (1 + (answers ? (uint32_t)(nw + nr) + (nw && nr) : 0));
    wrong.i2c_slow += us > (bus < 2 ? 400 + bits * 4 : 400 + bits * 13);
    if (!answers) {
        if (!i2c_us[bus].n++ || us < i2c_us[bus].least)
            i2c_us[bus].least = us;
        if (us > i2c_us[bus].most)
            i2c_us[bus].most = us;
    }
    i2c_done[bus].n++;
    return ok;
}
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    static uint8_t nothing[256];
    static unsigned nth;
    const uint64_t from = time_us_64();
    const size_t n = nr < sizeof nothing ? nr : sizeof nothing;
    if (nw || nr) {
        nth++;
        if (partner_there || bus >= 2 || nth % 64 == 0) /* without a partner now and then is enough: it takes until the firmware's patience ends */
            transfer_for_real(bus, addr, w, nw, nothing, n, nth % 8);
    }
    const uint32_t wire = (uint32_t)(nw + nr + 1 + (nw && nr)) * (bus < 2 ? 23 : 100), took = (uint32_t)(time_us_64() - from);
    if (took > wire)                                    /* the time that it takes with somebody there, no less and no more */
        held += took - wire;
    while (time_us_64() - from < wire)
        tight_loop_contents();
    transfer t = {bus, addr, w, nw, r, nr, false};
    ask_model(talk, &t);
    return t.ok;
}

typedef struct { unsigned chip; const uint8_t *out; uint8_t *in; size_t n; } frame;
static void exchange(void *x)
{
    frame *f = x;
    uint8_t r[30];
    adc_select(f->chip, r);
    memcpy(f->in, r, f->n < 30 ? f->n : 30);
    adc_deselect(f->chip, f->out, 8 * (unsigned)f->n);
}
void hal_adc_spi(unsigned chip, const uint8_t *out, uint8_t *in, size_t n)
{
    real_hal_adc_spi(chip, out, in, n);
    for (size_t k = 0; k < n; k++)
        wrong.spi_bits += in[k] != 0xff;                /* MISO is held high */
    frame f = {chip, out, in, n};
    ask_model(exchange, &f);
}
static void synced(void *x) { adc_sync(*(uint32_t *)x, ADC_CLOCK_HZ); }
void hal_adc_sync(uint32_t low_us)
{
    real_hal_adc_sync(low_us);
    look();
    ask_model(synced, &low_us);
}
static double volts;
static unsigned real_code[2][16];
static void measure(void *x) { const unsigned *c = x; volts = model_channel(c[0], c[1]); }
unsigned hal_analog(unsigned mux, unsigned channel)
{
    real_code[mux][channel] = real_hal_analog(mux, channel);
    unsigned c[2] = {mux, channel};
    ask_model(measure, c);
    return volts < 0 ? 0 : volts >= 3.3 ? 4095 : (unsigned)(volts / 3.3 * 4096);
}

/* ---- pins, lights, flash, host */
static struct { unsigned pin; bool low; } pull;
static void pulled(void *x)
{
    static bool run[2], boot;
    (void)x;
    if (pull.pin == PIN_ALLOFF_N)
        model_alloff(pull.low);
    else if (pull.pin == PIN_PRB_BOOT_N)
        boot = pull.low;
    else if (pull.pin == PIN_PRB1_RUN || pull.pin == PIN_PRB2_RUN)
        run[pull.pin == PIN_PRB2_RUN] = pull.low;
    else
        breach("a pin pulled low that is not open drain");
    for (unsigned n = 0; n < 2; n++)
        model_probe(n, run[n], boot);
    look_now(NULL);
}
void hal_pull_low(unsigned pin, bool low)
{
    real_hal_pull_low(pin, low);
    busy_wait_at_least_cycles(12);
    const uint32_t s = io_bank0_hw->io[pin].status;     /* low or let go, and never high */
    wrong.drain += !!(s & IO_BANK0_GPIO0_STATUS_OUTTOPAD_BITS) + (!!(s & IO_BANK0_GPIO0_STATUS_OETOPAD_BITS) != low);
    pull.pin = pin, pull.low = low;
    ask_model(pulled, NULL);
}
bool hal_fell(unsigned pin)
{
    look();
    real_hal_fell(pin);                                 /* its latch hangs on the pad, which is shut: the model's answer */
    if (pin != PIN_ALLOFF_N)
        breach("an edge asked for of another pin");
    const bool was = fell;
    fell = false;
    return was;
}
static bool level;
static void level_of(void *x)
{
    const unsigned pin = *(unsigned *)x;
    look_now(NULL);
    level = pin == PIN_ALLOFF_N ? was_up : pin == PIN_HOST_PRESENT ? model_host() : adc_ready_n();
    if (pin != PIN_ALLOFF_N && pin != PIN_HOST_PRESENT && pin != PIN_ADC_DRDY_N)
        breach("a pin read that is not an input");
}
bool hal_get(unsigned pin)
{
    ask_model(level_of, &pin);
    const bool v = level;
    owl_level(pin, v);
    wrong.pin_level += real_hal_get(pin) != v;
    return v;
}
void hal_leds(const uint32_t *grb, unsigned n)
{
    real_hal_leds(grb, n);
    model_lights(grb, n);
}
static uint32_t keep_us[32], keeps;
bool hal_keep(const void *d, size_t n)
{
    model_flash_writes();
    bool ok = true;
    if (flash_broken) {
        hal_delay_us(45400);
    } else {
        const uint64_t t = time_us_64();
        ok = real_hal_keep(d, n);
        uint64_t took = time_us_64() - t;
        keep_us[keeps++ % 32] = (uint32_t)took;
        for (held += took; took >= 200; took -= 200) {  /* nothing else ran meanwhile, the model neither: it goes through that time now, for the pins' latches */
            skipped += 200;
            look();
        }
        skipped += took;
    }
    look();
    return ok;
}
void hal_write(const char *s, size_t n) { real_hal_write(s, n); }
void hal_debug_write(const char *s, size_t n)
{
    while (feed_n)
        hal_poll();
    for (size_t k = 0; k < n && caught_n < sizeof caught; k++)
        caught[caught_n++] = s[k];
    real_hal_debug_write(s, n);
}
bool hal_host(void) { return model_host() && real_hal_host(); }
static void power_on(void *x)
{
    (void)x;
    model_start();
    adc_clock(ADC_CLOCK_HZ);
}
void hal_init(void)
{
    partner_start();
    real_hal_init();
    ask_model(power_on, NULL);
}

/* ---- the main loop's two calls */
static struct { uint32_t n; uint64_t sum, most; } rounds;
void owl_round(void);
void owl_round(void)
{
    if (stand_until) {
        if (time_us_64() < stand_until) {
            hal_poll();                                 /* the USB, or the next line would not come */
            return;
        }
        go_on();
    }
    const uint64_t t = hal_us();
    board_task();
    const uint64_t d = hal_us() - t;
    rounds.n++;
    rounds.sum += d;
    if (d > rounds.most)
        rounds.most = d;
}

/* ---- the side channel */
static char say[60000];
static size_t said;
void owl_says(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    const int n = vsnprintf(say + said, sizeof say - said, fmt, ap);
    va_end(ap);
    said = n < 0 ? said : said + (size_t)n < sizeof say ? said + (size_t)n : sizeof say - 1;
}
#define KEPT_AT (PICO_FLASH_SIZE_BYTES - FLASH_SECTOR_SIZE)
static void settle(uint32_t ms)                         /* USB goes on, nothing else */
{
    for (const uint64_t end = time_us_64() + 1000ull * ms; time_us_64() < end;)
        real_hal_poll();
}
static void send_said(void)
{
    say[said] = '\n';
    real_hal_write(say, said + 1);
    said = 0;
}

/* n transfers with nothing between them, a byte there and two back */
static void in_a_row(unsigned bus, unsigned n)
{
    unsigned ok = 0, data = 0;
    uint8_t give = partner.give;
    partner.answers = true, partner.addr = 0x55;
    partner.n_got = partner.n_gave = partner.starts = partner.stops = 0;
    partner_at(2 * (int)bus);
    const uint64_t from = time_us_64();
    for (unsigned k = 0; k < n; k++) {
        const uint8_t w = (uint8_t)(k * 37 + 1);
        uint8_t r[2] = {0};
        const bool is = real_hal_i2c(bus, 0x55, &w, 1, r, 2);
        ok += is;
        if (is) {
            const uint8_t one = (uint8_t)(give * 5 + 0x35), two = (uint8_t)(one * 5 + 0x35);
            data += partner.got[k] != w || r[0] != one || r[1] != two;
        }
        give = partner.give;
    }
    const uint32_t us = (uint32_t)(time_us_64() - from);
    until_stop(bus);
    owl_says("{\"n\": %u, \"ok\": %u, \"data\": %u, \"starts\": %lu, \"stops\": %lu, \"us\": %lu}", n, ok, data, (unsigned long)partner.starts, (unsigned long)partner.stops, (unsigned long)us);
    partner_at(-1);
}
/* A logic analyser: the DMA copies one pin's STATUS register into memory at a fixed rate, while the firmware's own function does something with that pin.
 * It shows what the chip gives to the pad, and whether it would drive it. */
static uint32_t samples[16384];
static void scope(unsigned pin, const char *what, unsigned n, unsigned every)
{
    static const uint32_t lights[3] = {0x123456, 0xffffff, 0};
    static uint8_t out[30], in[30];
    static const uint8_t byte = 0xa5;
    for (unsigned k = 0; k < sizeof out; k++)
        out[k] = (uint8_t)(0x35 + 29 * k);
    if (pin > 29 || !n || n > count_of(samples) || every < 4 || every > 60000) {
        owl_says("{\"error\": \"scope PIN 0-29, samples 1-16384, every 4-60000\"}");
        return;
    }
    const uint ch = (uint)dma_claim_unused_channel(true), timer = (uint)dma_claim_unused_timer(true);
    dma_timer_set_fraction(timer, 1, (uint16_t)every);
    dma_channel_config c = dma_channel_get_default_config(ch);
    channel_config_set_transfer_data_size(&c, DMA_SIZE_32);
    channel_config_set_read_increment(&c, false);
    channel_config_set_write_increment(&c, true);
    channel_config_set_dreq(&c, dma_get_timer_dreq(timer));
    settle(1);                                          /* what the panel has sent to the lights goes out first */
    const uint64_t t = time_us_64();
    dma_channel_configure(ch, &c, samples, &io_bank0_hw->io[pin].status, n, true);
    busy_wait_us(2);
    const uint64_t did = time_us_64();
    if (!strcmp(what, "leds"))
        real_hal_leds(lights, 3);
    else if (!strcmp(what, "i2ca") || !strcmp(what, "i2cb") || !strcmp(what, "qw1") || !strcmp(what, "qw2"))
        transfer_for_real(what[0] == 'i' ? (what[3] == 'b' ? BUS_B : BUS_A) : what[2] == '2' ? BUS_QW2 : BUS_QW1, 0x55, &byte, 1, NULL, 0, false);
    else if (!strcmp(what, "reada") || !strcmp(what, "readb"))      /* one byte there, and two back without a STOP between */
        transfer_for_real(what[4] == 'b' ? BUS_B : BUS_A, 0x55, &byte, 1, in, 2, true);
    else if (!strcmp(what, "spi1") || !strcmp(what, "spi2"))
        real_hal_adc_spi(what[3] == '2', out, in, sizeof out);
    else if (!strcmp(what, "uart"))
        real_hal_debug_write("U", 1);
    else if (!strcmp(what, "sync"))
        real_hal_adc_sync(5);
    else if (!strcmp(what, "mux"))
        real_hal_analog(0, 5), real_hal_analog(0, 10), real_hal_analog(0, 0);
    else if (strcmp(what, "none"))
        owl_says("{\"error\": \"scope what?\"} ");
    const uint32_t did_us = (uint32_t)(time_us_64() - did);
    while (dma_channel_is_busy(ch))
        real_hal_poll();
    const uint32_t took = (uint32_t)(time_us_64() - t);
    dma_channel_unclaim(ch);
    dma_timer_unclaim(timer);
    owl_says("{\"hz\": %lu, \"every\": %u, \"n\": %u, \"took_us\": %lu, \"did_us\": %lu, \"runs\": \"", (unsigned long)clock_get_hz(clk_sys), every, n, (unsigned long)took, (unsigned long)did_us);
    for (unsigned k = 0, from = 0; k <= n; k++) {
#define TWO(s) (((s) >> IO_BANK0_GPIO0_STATUS_OUTTOPAD_LSB & 1) | ((s) >> IO_BANK0_GPIO0_STATUS_OETOPAD_LSB & 1) << 1)
        if (k < n && TWO(samples[k]) == TWO(samples[from]))
            continue;
        if (k > from)
            owl_says("%lu:%u ", (unsigned long)TWO(samples[from]), k - from);
        from = k;
    }
    owl_says("\"}");
}

static void who(void)
{
    static const struct { const char *name; uint src; } clock[] = {{"pll_sys", 1}, {"pll_usb", 2}, {"xosc", 5}, {"ref", 8}, {"sys", 9}, {"peri", 10}, {"usb", 11}, {"adc", 12}};
    owl_says("{\"build\": \"%s\", \"chip\": %u, \"rom\": %u, \"serial\": \"%s\", \"sdk\": \"%s\"", OWL_BUILD, rp2350_chip_version(), rp2040_rom_version(), hal_serial(), PICO_SDK_VERSION_STRING);
    owl_says(", \"up_s\": %.3f, \"reason\": %lu, \"hangs\": %lu", (double)time_us_64() * 1e-6, (unsigned long)watchdog_hw->reason, (unsigned long)watchdog_hw->scratch[0]);
    owl_says(", \"guard\": {\"lock\": %lu, \"pads\": %lu, \"lock_before\": %lu, \"pads_before\": %lu}", (unsigned long)accessctrl_hw->lock, (unsigned long)accessctrl_hw->pads_bank0,
             (unsigned long)owl_lock_before[0], (unsigned long)owl_lock_before[1]);
    owl_says(", \"fault\": {\"count\": %lu, \"pc\": \"%lx\", \"lr\": \"%lx\", \"cfsr\": \"%lx\", \"bfar\": \"%lx\"}", (unsigned long)owl_fault.count, (unsigned long)owl_fault.pc, (unsigned long)owl_fault.lr,
             (unsigned long)owl_fault.cfsr, (unsigned long)owl_fault.bfar);
    owl_says(", \"khz\": {");
    for (unsigned k = 0; k < count_of(clock); k++)
        owl_says("%s\"%s\": %lu", k ? ", " : "", clock[k].name, (unsigned long)frequency_count_khz(clock[k].src));
    owl_says("}, \"stack\": %u, \"unique\": \"", stack_used());
    owl_says("%s\"}", hal_serial());
}

static void pins(void)
{
    owl_says("{\"pins\": [");
    for (unsigned p = 0; p < 30; p++)                   /* what this program has set, what the board's would have set at the pad, and what stood there at the start */
        owl_says("%s[%lu, %lu, %lu, %lu]", p ? ", " : "", (unsigned long)io_bank0_hw->io[p].ctrl, (unsigned long)io_bank0_hw->io[p].status, (unsigned long)owl_pads[p], (unsigned long)owl_before[p]);
    owl_says("]}");
}

static void adc(void)                                   /* the chip's own converter: inputs 0 to 3 are pins of the owl's, 4 is the chip's thermometer */
{
    adc_set_temp_sensor_enabled(true);
    busy_wait_us(1000);
    owl_says("{\"adc\": [");
    for (unsigned k = 0; k < 5; k++) {
        uint32_t sum = 0, least = 4096, most = 0;
        adc_select_input(k);
        for (unsigned i = 0; i < 1000; i++) {
            const uint32_t v = adc_read();
            sum += v;
            least = v < least ? v : least;
            most = v > most ? v : most;
        }
        owl_says("%s[%.2f, %lu, %lu]", k ? ", " : "", sum / 1000.0, (unsigned long)least, (unsigned long)most);
    }
    const uint64_t t = time_us_64();
    for (unsigned i = 0; i < 10000; i++)
        (void)adc_read();
    owl_says("], \"us_each\": %.4f}", (double)(time_us_64() - t) / 10000);
    adc_set_temp_sensor_enabled(false);
}

static void keep_often(unsigned n)
{
    static uint8_t page[256];
    memcpy(page, (const void *)(XIP_BASE + KEPT_AT), sizeof page);
    owl_says("{\"us\": [");
    for (unsigned k = 0; k < n; k++) {
        const uint64_t t = time_us_64();
        real_hal_keep(page, sizeof page);
        owl_says("%s%lu", k ? ", " : "", (unsigned long)(time_us_64() - t));
        settle(5);
    }
    owl_says("], \"same\": %d}", !memcmp(page, (const void *)(XIP_BASE + KEPT_AT), sizeof page));
}

static int hex(char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; }
static void uart_line(const char *s)                    /* pairs of digits: characters for the debug UART */
{
    while (feed_n)
        real_hal_poll(), feed_uart();
    unsigned n = 0;
    for (; n < sizeof feed && hex(s[0]) >= 0 && hex(s[1]) >= 0; s += 2)
        feed[n++] = (uint8_t)(hex(s[0]) << 4 | hex(s[1]));
    feed_at = 0;
    feed_n = n;
}
static void uart_burst(unsigned n)                      /* more than the ring holds, and nobody takes them out meanwhile */
{
    hw_set_bits(&U->cr, UART_UARTCR_LBE_BITS);
    for (unsigned k = 0; k <= n; k++) {
        while (U->fr & UART_UARTFR_TXFF_BITS)
            real_hal_poll();
        U->dr = k == n ? '\n' : 'a' + k % 26;
    }
    while (U->fr & UART_UARTFR_BUSY_BITS)
        real_hal_poll();
    busy_wait_us(100);
    hw_clear_bits(&U->cr, UART_UARTCR_LBE_BITS);
}
int front_side(const char *line)
{
    if (strcmp(line, "uart damage"))
        return 0;
    while (feed_n)
        real_hal_poll(), feed_uart();
    hw_set_bits(&U->cr, UART_UARTCR_LBE_BITS);          /* a break: the wire low for two characters' time */
    hw_set_bits(&U->lcr_h, UART_UARTLCR_H_BRK_BITS);
    busy_wait_us(200);
    hw_clear_bits(&U->lcr_h, UART_UARTLCR_H_BRK_BITS);
    busy_wait_us(200);
    hw_clear_bits(&U->cr, UART_UARTCR_LBE_BITS);
    return 1;
}

static void restart_blank(void)                         /* a new board: the settings' sector empty, everything from the start */
{
    const uint32_t *p = (const uint32_t *)(XIP_BASE + KEPT_AT);
    bool blank = true;
    for (unsigned k = 0; k < FLASH_SECTOR_SIZE / 4; k++)
        blank &= p[k] == 0xffffffff;
    if (!blank) {
        const uint32_t irq = save_and_disable_interrupts();
        flash_range_erase(KEPT_AT, FLASH_SECTOR_SIZE);
        restore_interrupts(irq);
    }
    owl_says("{\"erased\": %d}", !blank);
}
static void reboot(void)
{
    send_said();
    settle(30);
    tud_disconnect();
    settle(30);
    watchdog_reboot(0, 0, 10);
    for (;;)
        tight_loop_contents();
}

static void side(void *x)
{
    char *s = x, a[16] = "", b[16] = "";
    unsigned n = 0, m = 0, k = 0;
    said = 0;
    if (stand_until) {
        skipped += 500;
        look_now(NULL);
    }
    owl_says("\1");
    sscanf(s, "%15s", a);
    if (!strcmp(a, "who"))
        who();
    else if (!strcmp(a, "pins"))
        pins();
    else if (!strcmp(a, "adc"))
        adc();
    else if (!strcmp(a, "rom") && sscanf(s, "%*s %u", &n) == 1 && n < 32) {     /* a KB of the chip's boot ROM, to run it on the emulated chip */
        const uint8_t *volatile at = (const uint8_t *)(n * 1024);               /* volatile: the compiler thinks that nothing can stand at 0 */
        owl_says("{\"rom\": \"");
        for (k = 0; k < 1024; k++)
            owl_says("%02x", at[k]);
        owl_says("\"}");
    } else if (!strcmp(a, "codes")) {                     /* what the chip's converter said at the multiplexers' two pins */
        owl_says("{\"codes\": [");
        for (n = 0; n < 32; n++)
            owl_says("%s%u", n ? ", " : "", real_code[n / 16][n % 16]);
        owl_says("]}");
    } else if (!strcmp(a, "counts")) {
        owl_says("{\"partner\": %d, \"turn_ns\": %lu, \"i2c_answered\": %u, \"i2c_data\": %u, \"i2c_slow\": %u, \"spi_bits\": %u, \"pin_level\": %u, \"drain\": %u, \"i2c\": [", partner_there, partner_took.turns ? (unsigned long)(1000ull * partner_took.us / partner_took.turns) : 0ul, wrong.i2c_answered, wrong.i2c_data, wrong.i2c_slow, wrong.spi_bits, wrong.pin_level, wrong.drain);
        for (n = 0; n < 4; n++)
            owl_says("%s[%u, %u, %u, %lu, %lu]", n ? ", " : "", i2c_done[n].n, i2c_done[n].bytes, i2c_us[n].n, (unsigned long)i2c_us[n].least, (unsigned long)i2c_us[n].most);
        owl_says("]}");
    } else if (!strcmp(a, "loop")) {                    /* since it was last asked: rounds of the main loop, their mean and longest; the longest that nobody fed the watchdog */
        owl_says("{\"rounds\": %lu, \"mean_us\": %.1f, \"most_us\": %lu, \"gap_us\": %lu, \"stack\": %u}", (unsigned long)rounds.n, rounds.n ? (double)rounds.sum / rounds.n : 0.0,
                 (unsigned long)rounds.most, (unsigned long)worst_gap, stack_used());
        memset(&rounds, 0, sizeof rounds);
        worst_gap = last_poll = 0;
    } else if (!strcmp(a, "keeps")) {
        owl_says("{\"n\": %lu, \"us\": [", (unsigned long)keeps);
        for (n = 0; n < keeps && n < 32; n++)
            owl_says("%s%lu", n ? ", " : "", (unsigned long)keep_us[n]);
        owl_says("]}");
    } else if (!strcmp(a, "keep") && sscanf(s, "%*s %u", &n) == 1 && n >= 1 && n <= 50)
        keep_often(n);
    else if (!strcmp(a, "scope") && sscanf(s, "%*s %u %15s %u %u", &n, b, &m, &k) == 4)
        scope(n, b, m, k);
    else if (!strcmp(a, "uart") && strcmp(s, "uart damage"))
        uart_line(s + 5);
    else if (!strcmp(a, "left"))                        /* characters that have not gone out of the UART yet */
        owl_says("{\"left\": %u}", feed_n - feed_at + !!feed_n);
    else if (!strcmp(a, "burst") && sscanf(s, "%*s %u", &n) == 1)
        uart_burst(n);
    else if (!strcmp(a, "caught")) {
        owl_says("{\"uart\": \"");
        for (n = 0; n < caught_n; n++)
            owl_says("%02x", (unsigned char)caught[n]);
        owl_says("\"}");
        caught_n = 0;
    } else if (!strcmp(a, "silence") && sscanf(s, "%*s %u", &n) == 1 && n >= 5 && n <= 600) {
        silence_s = n;
        owl_says("{\"silence_s\": %u}", n);
    } else if (!strcmp(a, "blank")) {
        restart_blank();
        reboot();
    } else if (!strcmp(a, "reboot")) {
        owl_says("{\"reboot\": 1}");
        reboot();
    } else if (!strcmp(a, "replug") && sscanf(s, "%*s %u", &n) == 1 && n <= 5000) {
        owl_says("{\"replug\": 1}");
        send_said();
        settle(30);
        tud_disconnect();
        settle(n);
        tud_connect();
        return;
    } else if (!strcmp(a, "row") && sscanf(s, "%*s %15s %u", b, &n) == 2 && n && n <= 200) {
        in_a_row(b[0] == 'b' ? BUS_B : BUS_A, n);
    } else if (!strcmp(a, "stray")) {                   /* stray a|b [sda|scl]: a START that no STOP follows, or a wire held low during a transfer, at the inputs only; and then four transfers */
        char held_low[16] = "";
        const unsigned bus = sscanf(s, "%*s %15s %15s", b, held_low) >= 1 && b[0] == 'b' ? BUS_B : BUS_A;
        const uint sda = 2 * bus;
        const struct { uint pin; bool high; } edges[] = {{sda, false}, {sda + 1, false}, {sda, true}, {sda + 1, true}};
        if (held_low[0]) {
            const uint8_t w = 0x5a;
            owl_level(held_low[2] == 'l' ? sda + 1 : sda, false);
            real_hal_i2c(bus, 0x55, &w, 1, NULL, 0);
            owl_level(held_low[2] == 'l' ? sda + 1 : sda, true);
        }
        for (n = 0; n < 4 && !held_low[0]; n++)
            owl_level(edges[n].pin, edges[n].high), busy_wait_us(3);
        owl_says("{\"then\": [");
        for (n = 0; n < 4; n++) {
            uint8_t w = 0x5a, r[2];
            const uint64_t from = time_us_64();
            const bool ok = transfer_for_real(bus, 0x55, &w, 1, r, 2, true);
            owl_says("%s[%d, %lu]", n ? ", " : "", ok, (unsigned long)(time_us_64() - from));
        }
        owl_says("]}");
    } else if (!strcmp(a, "hang") || !strcmp(a, "trespass")) {
        owl_says("{\"%s\": 1}", a);
        send_said();
        settle(30);
        if (*a == 't')
            owl_trespass();
        for (;;)
            tight_loop_contents();
    } else if (model_side(s))
        stand();
    else
        owl_says("{\"error\": \"not understood\"}");
    send_said();
}

void owl_char(unsigned from, char c);
void owl_char(unsigned from, char c)
{
    static char line[1300];
    static unsigned n;
    static bool aside;
    if (from == FROM_PC) {
        heard = time_us_64();
        watchdog_hw->scratch[1] = 0;
        if (c == 1 && !aside) {
            aside = true;
            n = 0;
            return;
        }
        if (aside) {
            if (c != '\n') {
                if (n < sizeof line - 1)
                    line[n++] = c;
                return;
            }
            line[n] = 0;
            aside = false;
            ask_model(side, line);
            return;
        }
    }
    go_on();
    in_command = true;
    commands_char(from, c);
    in_command = false;
}
