/* hal_rp2350.c: hal.h on the RP2354A (after BenchRF's). The tests of firmware/test do not reach this file, main.c and
 * usb_descriptors.c; those of firmware/emu do: they run the compiled program on an emulated RP2354A wired from KiCad's netlist.
 *
 * I2C A and B and the ADCs' SPI use the chip's own peripherals, which reach only certain pins: the instance follows from the pin,
 * and the assertions below stop the build if a pin moves to where its function is not. The two Qwiic buses are plain pins. */
#include "hal.h"
#include <string.h>
#include "board.h"
#include "board_pins.h"
#include "board_tables.h"
#include "hal_target.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/flash.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "hardware/irq.h"
#include "hardware/pio.h"
#include "hardware/spi.h"
#include "hardware/sync.h"
#include "hardware/uart.h"
#include "hardware/watchdog.h"
#include "pico/bootrom.h"
#include "pico/stdlib.h"
#include "pico/unique_id.h"
#include "settings.h"
#include "tusb.h"

/* RP2350 data sheet, table of GPIO functions: SPI by fours (RX, CSn, SCK, TX) in blocks of eight, I2C by twos (SDA, SCL) */
_Static_assert(PIN_ADC_MISO % 4 == 0 && PIN_ADC_SCK % 4 == 2 && PIN_ADC_MOSI % 4 == 3, "the ADCs' pins have no SPI function there");
_Static_assert(PIN_ADC_MISO / 8 == PIN_ADC_SCK / 8 && PIN_ADC_SCK / 8 == PIN_ADC_MOSI / 8, "the ADCs' pins are of two SPIs");
_Static_assert(PIN_I2CA_SDA % 4 == 0 && PIN_I2CA_SCL == PIN_I2CA_SDA + 1, "bus A is not I2C 0");
_Static_assert(PIN_I2CB_SDA % 4 == 2 && PIN_I2CB_SCL == PIN_I2CB_SDA + 1, "bus B is not I2C 1");
_Static_assert(PIN_MUX1_OUT == 26 && PIN_MUX2_OUT == 27, "the multiplexers are not at ADC inputs 0 and 1");
_Static_assert(PIN_ADC_MCLK == 21, "GPIO 21 is clock output GPOUT0");
_Static_assert(PIN_DBG_TX % 4 == 0 && PIN_DBG_RX == PIN_DBG_TX + 1, "the debug pins have no UART function there");     /* TX at every fourth pin, RX one above */
_Static_assert(PIN_MUX_S1 == PIN_MUX_S0 + 1 && PIN_MUX_S2 == PIN_MUX_S0 + 2 && PIN_MUX_S3 == PIN_MUX_S0 + 3, "the select pins are four in a row");
#define ADC_SPI SPI_INSTANCE(PIN_ADC_SCK / 8 % 2)
#define SPI_HZ 8000000              /* ADS131M08: a clock of 64 ns or more at 2.7 V */
#define MCLK_HZ ADC_CLOCK_HZ        /* 48 MHz / 6: exact, and with no jitter from the system's PLL. The inputs' gain hangs on it: gen/design.py */
_Static_assert(48000000 % MCLK_HZ == 0, "the ADCs' clock is no whole fraction of 48 MHz");
#define DBG_UART UART_INSTANCE((PIN_DBG_TX + 4) / 8 % 2)   /* UART0 at 0, 12, 16, 28; UART1 at 4, 8, 20, 24 */
#define DBG_BAUD 115200
#define I2C_HZ 400000
#define I2C_PATIENCE_US 1500        /* buses A and B: their longest transfer takes 0.3 ms, and a PC is not to wait longer than 2 ms for the USB (USB 2.0, 9.2.6.3) */
#define QWIIC_PATIENCE_US 2000      /* a board in a Qwiic socket may hold the clock */
#define I2C_STOP_US 50              /* from an address that nobody answers to the end of the STOP: 5 us at 400 kHz */
#define MUX_SETTLE_US 400           /* 100 k and 1 nF at a level's divider, then 100 pF at the output: four times 100 us */

/* ---- open drain: the output is only ever low */

void hal_pull_low(unsigned pin, bool low)
{
    gpio_put(pin, false);
    gpio_set_dir(pin, low ? GPIO_OUT : GPIO_IN);
}
bool hal_get(unsigned pin) { return gpio_get(pin); }
bool hal_fell(unsigned pin)         /* RP2350 data sheet, IO_BANK0's INTR registers: an edge stays there until a 1 is written to it, interrupt or none */
{
    const uint32_t edge = (uint32_t)GPIO_IRQ_EDGE_FALL << 4 * (pin % 8);
    if (!(io_bank0_hw->intr[pin / 8] & edge))
        return false;
    io_bank0_hw->intr[pin / 8] = edge;
    return true;
}

/* ---- time */

uint64_t hal_us(void) { return time_us_64(); }
void hal_delay_us(uint32_t us)
{
    uint64_t end = time_us_64() + us;
    while (time_us_64() < end)
        hal_poll();
}

/* ---- I2C */

typedef struct { uint sda, scl; } wires;
static const wires qwiic[2] = {{PIN_QW1_SDA_M, PIN_QW1_SCL_M}, {PIN_QW2_SDA_M, PIN_QW2_SCL_M}};
#define HALF_US 5                   /* 100 kHz */

static void rel(uint pin) { gpio_set_dir(pin, GPIO_IN); }
static void low(uint pin) { gpio_set_dir(pin, GPIO_OUT); }

static bool clock_up(uint scl)      /* a slow part may hold it: 2 ms at the most */
{
    uint64_t end = time_us_64() + QWIIC_PATIENCE_US;
    rel(scl);
    while (!gpio_get(scl))
        if (time_us_64() > end)
            return false;
    busy_wait_us(HALF_US);
    return true;
}

static bool bit_out(const wires *w, bool one)
{
    one ? rel(w->sda) : low(w->sda);
    busy_wait_us(HALF_US);
    if (!clock_up(w->scl))
        return false;
    low(w->scl);
    return true;
}

static bool byte_out(const wires *w, uint8_t v)
{
    for (int k = 7; k >= 0; k--)
        if (!bit_out(w, v >> k & 1))
            return false;
    rel(w->sda);
    busy_wait_us(HALF_US);
    if (!clock_up(w->scl))
        return false;
    bool ack = !gpio_get(w->sda);
    low(w->scl);
    return ack;
}

static bool byte_in(const wires *w, uint8_t *v, bool more)
{
    *v = 0;
    rel(w->sda);
    for (int k = 0; k < 8; k++) {
        busy_wait_us(HALF_US);
        if (!clock_up(w->scl))
            return false;
        *v = (uint8_t)(*v << 1 | gpio_get(w->sda));
        low(w->scl);
    }
    bool ok = bit_out(w, !more);
    rel(w->sda);
    return ok;
}

static bool start(const wires *w)
{
    rel(w->sda);
    busy_wait_us(HALF_US);
    if (!clock_up(w->scl) || !gpio_get(w->sda))
        return false;                                   /* nothing pulls the bus up: no board, or the socket has no power */
    low(w->sda);
    busy_wait_us(HALF_US);
    low(w->scl);
    return true;
}

static bool stop(const wires *w)        /* a part that holds the clock or the data has not seen it, and may not have done what it was told */
{
    low(w->sda);
    busy_wait_us(HALF_US);
    bool ok = clock_up(w->scl);
    rel(w->sda);
    busy_wait_us(HALF_US);
    return ok && gpio_get(w->scl) && gpio_get(w->sda);
}

static bool soft_i2c(const wires *w, uint8_t addr, const uint8_t *out, size_t n, uint8_t *in, size_t m)
{
    bool ok = true;
    if (n || !m) {
        ok = start(w) && byte_out(w, (uint8_t)(addr << 1));
        for (size_t k = 0; ok && k < n; k++)
            ok = byte_out(w, out[k]);
    }
    if (ok && m) {
        ok = start(w) && byte_out(w, (uint8_t)(addr << 1 | 1));
        for (size_t k = 0; ok && k < m; k++)
            ok = byte_in(w, &in[k], k + 1 < m);
    }
    return stop(w) && ok;
}

/* A restart may have come in the middle of a byte. A part that was giving one holds SDA low: clocks until it lets go, at most nine. A part that was taking one
 * takes whatever is clocked now as the rest of it, all ones: a monitor's limit, or an expander's lines, which let go of what should have held through the
 * restart. So not one clock more, and then a START and a STOP, at which every part drops what it was at. (emu/test/test_life.py restarts inside a write.) */
static void bus_free(uint sda, uint scl)
{
    gpio_init(sda);
    gpio_init(scl);
    busy_wait_us(3);                                    /* up by the bus's own resistors */
    for (int i = 0; i < 9 && !gpio_get(sda); i++) {
        low(scl);
        busy_wait_us(3);
        rel(scl);
        busy_wait_us(3);
    }
    low(sda);
    busy_wait_us(3);
    rel(sda);
    busy_wait_us(3);
    gpio_set_function(sda, GPIO_FUNC_I2C);
    gpio_set_function(scl, GPIO_FUNC_I2C);
}

/* The block stands still until its pins are back. An input that no pin feeds is low for it (data sheet 9.4), so that taking SDA away is a START, no STOP follows, and it
 * takes the bus for busy until its next reset: with the reset first, a bus never came back on a real chip (firmware/owl, 2026-12-25). */
static void bus_afresh(unsigned bus)
{
    i2c_inst_t *i = bus == BUS_A ? i2c0 : i2c1;
    i2c_deinit(i);
    bus == BUS_A ? bus_free(PIN_I2CA_SDA, PIN_I2CA_SCL) : bus_free(PIN_I2CB_SDA, PIN_I2CB_SCL);
    i2c_init(i, I2C_HZ);
}

static void usb_task(void);
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    usb_task();                                         /* on a dead bus each transfer takes 1.5 ms, and a PC gives up a device that is silent for 10 */
    if (bus >= BUS_QW1)
        return soft_i2c(&qwiic[bus - BUS_QW1], addr, w, nw, r, nr);
    i2c_inst_t *i = bus == BUS_A ? i2c0 : i2c1;
    const int wrote = nw ? i2c_write_timeout_us(i, addr, w, nw, nr > 0, I2C_PATIENCE_US) : 0;
    const int got = nr && wrote == (int)nw ? i2c_read_timeout_us(i, addr, r, nr, false, I2C_PATIENCE_US) : 0;
    const bool ok = wrote == (int)nw && got == (int)nr, late = wrote == PICO_ERROR_TIMEOUT || got == PICO_ERROR_TIMEOUT;
    if (!ok) {                                          /* a chip that does not answer: the block makes a STOP by itself, and the SDK does not always wait for it */
        const uint64_t end = time_us_64() + I2C_STOP_US;
        while (i->hw->status & I2C_IC_STATUS_MST_ACTIVITY_BITS && time_us_64() < end)
            tight_loop_contents();
        busy_wait_us(2);                                /* the bus stays free for 1.3 us */
        const unsigned sda = bus == BUS_A ? PIN_I2CA_SDA : PIN_I2CB_SDA, scl = bus == BUS_A ? PIN_I2CA_SCL : PIN_I2CB_SCL;
        if (!late && !(i->hw->status & I2C_IC_STATUS_MST_ACTIVITY_BITS) && gpio_get(sda) && gpio_get(scl))
            return false;
        /* Still in the middle of its transfer, or a wire is held low: afresh. Or it waits with both wires high and will wait for ever: it has seen a START and
         * no STOP, takes the bus for busy, and only its reset ends that (on a real chip, firmware/owl, 2026-12-25) */
        bus_afresh(bus);
    }
    return ok;
}

/* ---- the voltage inputs' ADCs: SPI mode 1 */

void hal_adc_spi(unsigned chip, const uint8_t *out, uint8_t *in, size_t n)
{
    uint cs = chip ? PIN_ADC_CS2_N : PIN_ADC_CS1_N;
    gpio_put(cs, false);
    busy_wait_us(1);
    spi_write_read_blocking(ADC_SPI, out, in, n);
    busy_wait_us(1);
    gpio_put(cs, true);
}

void hal_adc_sync(uint32_t low_us)
{
    gpio_put(PIN_ADC_SYNC_N, false);
    busy_wait_us(low_us);
    gpio_put(PIN_ADC_SYNC_N, true);
}

unsigned hal_analog(unsigned mux, unsigned channel)
{
    static unsigned at = 99;
    if (at != channel) {
        gpio_put_masked(0xfu << PIN_MUX_S0, channel << PIN_MUX_S0);
        at = channel;
        busy_wait_us(MUX_SETTLE_US);
    }
    adc_select_input(mux);
    return adc_read();
}

/* ---- the lights: WS2812B-2020 by a PIO program of four instructions, 50 ns a step (BenchRF's).
 * A 0 is high for 6 steps (300 ns; 220 to 380) and low for 19 (950; 580 to 1000), a 1 is high for 13 (650; 580 to 1000) and low for 12
 * (600; 580 to 1000). Between two frames there are 50 ms (panel.c), and they want 280 us. */
enum { T1 = 6, T2 = 7, T3 = 12 };
static uint led_sm;

static void leds_init(void)
{
    static uint16_t code[4];
    const uint side = 1;
    code[0] = (uint16_t)(pio_encode_out(pio_x, 1) | pio_encode_sideset(side, 0) | pio_encode_delay(T3 - 1));
    code[1] = (uint16_t)(pio_encode_jmp_not_x(3) | pio_encode_sideset(side, 1) | pio_encode_delay(T1 - 1));
    code[2] = (uint16_t)(pio_encode_jmp(0) | pio_encode_sideset(side, 1) | pio_encode_delay(T2 - 1));
    code[3] = (uint16_t)(pio_encode_nop() | pio_encode_sideset(side, 0) | pio_encode_delay(T2 - 1));
    static const struct pio_program program = {.instructions = code, .length = 4, .origin = -1};
    uint at = pio_add_program(pio0, &program);
    led_sm = pio_claim_unused_sm(pio0, true);
    pio_sm_config c = pio_get_default_sm_config();
    sm_config_set_wrap(&c, at, at + 3);
    sm_config_set_sideset(&c, side, false, false);
    sm_config_set_sideset_pins(&c, PIN_LED_DATA);
    sm_config_set_out_shift(&c, false, true, 24);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_TX);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / 20e6f);
    pio_gpio_init(pio0, PIN_LED_DATA);
    pio_sm_set_consecutive_pindirs(pio0, led_sm, PIN_LED_DATA, 1, true);
    pio_sm_init(pio0, led_sm, at, &c);
    pio_sm_set_enabled(pio0, led_sm, true);
}

void hal_leds(const uint32_t *grb, unsigned n)
{
    while (n--)
        pio_sm_put_blocking(pio0, led_sm, *grb++ << 8);
}

/* ---- the settings: the last sector of the flash. The core that runs is the only one, so interrupts off is enough. */
#define KEPT_AT (PICO_FLASH_SIZE_BYTES - FLASH_SECTOR_SIZE)

bool hal_keep(const void *data, size_t n)
{
    static uint8_t page[FLASH_PAGE_SIZE];
    if (n > sizeof page)
        return false;
    memset(page, 0xff, sizeof page);
    memcpy(page, data, n);
    uint32_t irq = save_and_disable_interrupts();
    flash_range_erase(KEPT_AT, FLASH_SECTOR_SIZE);
    flash_range_program(KEPT_AT, page, sizeof page);
    restore_interrupts(irq);
    return true;
}
void hal_kept(void *data, size_t n) { memcpy(data, (const void *)(XIP_BASE + KEPT_AT), n); }

/* ---- the host */

static bool watching, reboot_asked;

void hal_watch(void)
{
    watchdog_enable(HAL_WATCHDOG_MS, true);
    watching = true;
}
bool hal_reboot_asked(void) { return reboot_asked; }
bool hal_host(void) { return tud_mounted() && !tud_suspended(); }

static void usb_task(void)
{
    static bool inside;
    if (!inside && tud_inited()) {              /* TinyUSB's task is not to be entered twice */
        inside = true;
        tud_task();
        inside = false;
    }
}

void hal_poll(void)
{
    usb_task();
    if (!watching)
        return;
    /* The reset interface asks for "reboot into the program" by loading the watchdog with 100 ms, which the next feed would undo:
     * a load that small is somebody else's, and becomes a reboot from the main loop */
    if ((watchdog_hw->ctrl & WATCHDOG_CTRL_TIME_BITS) <= 100000) {
        reboot_asked = true;
        watchdog_enable(HAL_WATCHDOG_MS, true);
    }
    watchdog_update();
}

void hal_write(const char *s, size_t n)
{
    static bool unread;                         /* the host has stopped reading: nothing waits for it again before it has taken something */
    uint64_t last = time_us_64();
    while (n && tud_mounted()) {
        uint32_t k = tud_cdc_write(s, n);
        s += k;
        n -= k;
        if (k) {
            last = time_us_64();
            unread = false;
        } else if (unread || time_us_64() - last > 2000000) {
            unread = true;
            return;
        }
        tud_cdc_write_flush();
        if (n)
            hal_poll();
    }
}

/* ---- the debug UART: the same commands, for a board whose USB does not come up (second review, 2026-12-24). The block's 32 places would be full after
 * 2.8 ms, and the loop does not always come round that fast: an interrupt takes the characters out. */
static volatile uint8_t dbg_ring[256], dbg_head, dbg_tail;      /* the two counts go round by themselves */
static volatile bool dbg_lost;                  /* something is missing or damaged before whatever comes next */
#define DBG_MARK 0xff                           /* in the ring: here it was. The commands are ASCII: a character above 127 is damage too */

static void dbg_put(uint8_t c)
{
    if ((uint8_t)(dbg_head + 1) == dbg_tail) {  /* full: the line that this belongs to is spoilt */
        dbg_lost = true;
        return;
    }
    dbg_ring[dbg_head] = c;
    dbg_head++;
}

static void dbg_irq(void)
{
    uart_hw_t *u = uart_get_hw(DBG_UART);
    while (!(u->fr & UART_UARTFR_RXFE_BITS)) {
        const uint32_t d = u->dr;
        if (d & UART_UARTDR_OE_BITS) {          /* the block's own 32 places ran over before this one: it stays set until it is written away */
            dbg_lost = true;
            u->rsr = 0;
        }
        if (d & (UART_UARTDR_BE_BITS | UART_UARTDR_PE_BITS | UART_UARTDR_FE_BITS | 0x80)) {
            dbg_lost = true;
            continue;
        }
        if (dbg_lost) {                         /* the mark goes where the gap is, between what came before it and what comes after */
            dbg_lost = false;
            dbg_put(DBG_MARK);
        }
        dbg_put((uint8_t)d);
    }
}

int hal_debug_get(void)
{
    if (dbg_tail == dbg_head) {
        if (!dbg_lost)
            return -1;
        dbg_lost = false;                       /* damage with nothing after it yet */
        return -2;
    }
    const uint8_t c = dbg_ring[dbg_tail];
    dbg_tail++;
    return c == DBG_MARK ? -2 : c;
}

void hal_debug_write(const char *s, size_t n)
{
    uart_hw_t *u = uart_get_hw(DBG_UART);
    while (n) {
        if (u->fr & UART_UARTFR_TXFF_BITS) {
            hal_poll();
            continue;
        }
        u->dr = (uint8_t)*s++;
        n--;
    }
}

const char *hal_serial(void)
{
    static char id[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    if (!*id)
        pico_get_unique_board_id_string(id, sizeof id);
    return id;
}

void hal_bootloader(void)
{
    rom_reset_usb_boot_extra(-1, 0, false);
    for (;;)
        tight_loop_contents();
}

/* ---- */

static void open_drain(uint pin)
{
    gpio_init(pin);                             /* an input, its output low */
    gpio_set_outover(pin, GPIO_OVERRIDE_LOW);   /* and nothing here can ever drive it high */
    gpio_disable_pulls(pin);
}

/* Every way into the ROM comes through here (CMakeLists.txt wraps the SDK's function): the command, three hangs, and picotool's request, which the SDK answers.
 * The ROM does not know when the PC goes away. So whoever chose that everything be off then has it off before, by the wire, which needs no bus. */
extern void __real_rom_reset_usb_boot_extra(int pin, uint32_t mask, bool low);
void __wrap_rom_reset_usb_boot_extra(int pin, uint32_t mask, bool low);
void __wrap_rom_reset_usb_boot_extra(int pin, uint32_t mask, bool low)
{
    settings_load();                                /* after three hangs nobody has yet */
    if (kept.drop_with_host || kept.watch_s) {
        open_drain(PIN_ALLOFF_N);
        hal_pull_low(PIN_ALLOFF_N, true);
        busy_wait_us(1000);
        hal_pull_low(PIN_ALLOFF_N, false);
    }
    __real_rom_reset_usb_boot_extra(pin, mask, low);
}
static void output(uint pin, bool level)
{
    gpio_init(pin);
    gpio_put(pin, level);
    gpio_set_dir(pin, GPIO_OUT);
}

void hal_init(void)
{
    static const uint8_t drains[] = {PIN_ALLOFF_N, PIN_PRB1_RUN, PIN_PRB2_RUN, PIN_PRB_BOOT_N, PIN_QW1_SDA_M, PIN_QW1_SCL_M, PIN_QW2_SDA_M, PIN_QW2_SCL_M};
    for (unsigned k = 0; k < sizeof drains; k++)
        open_drain(drains[k]);
    gpio_init(PIN_HOST_PRESENT);
    /* The debug UART. With nothing in the socket the pad's own pull-up holds RX high, so that no start bit ever comes. The pull-up works from the moment the pin
     * has its function, and the receiver takes a line that is low when it is switched on for a start bit: so the pins first, then a millisecond, then the UART. */
    gpio_pull_up(PIN_DBG_RX);
    gpio_set_function(PIN_DBG_RX, GPIO_FUNC_UART);
    gpio_set_function(PIN_DBG_TX, GPIO_FUNC_UART);
    busy_wait_us(1000);
    uart_init(DBG_UART, DBG_BAUD);
    irq_set_exclusive_handler(UART_IRQ_NUM(DBG_UART), dbg_irq);
    irq_set_enabled(UART_IRQ_NUM(DBG_UART), true);
    uart_set_irq_enables(DBG_UART, true, false);
    gpio_init(PIN_ADC_DRDY_N);
    bus_afresh(BUS_A);
    bus_afresh(BUS_B);
    /* The TPS55288 reads a low only under 0.4 V (SLVSF01B 6.5), and a pad is guaranteed to 0.5 V at the current of its setting: at the default 4 mA the 3.3 mA
     * of the 1 k pull-ups could leave 0.41 V. At 12 mA it is 0.14 V at the most (second review, 2026-12-24) */
    const uint8_t buses[] = {PIN_I2CA_SDA, PIN_I2CA_SCL, PIN_I2CB_SDA, PIN_I2CB_SCL};
    for (unsigned i = 0; i < sizeof buses; i++)
        gpio_set_drive_strength(buses[i], GPIO_DRIVE_STRENGTH_12MA);
    for (uint k = 0; k < 4; k++)
        output(PIN_MUX_S0 + k, false);
    adc_init();
    adc_gpio_init(PIN_MUX1_OUT);
    adc_gpio_init(PIN_MUX2_OUT);
    output(PIN_ADC_CS1_N, true);
    output(PIN_ADC_CS2_N, true);
    output(PIN_ADC_SYNC_N, true);
    spi_init(ADC_SPI, SPI_HZ);
    spi_set_format(ADC_SPI, 8, SPI_CPOL_0, SPI_CPHA_1, SPI_MSB_FIRST);
    gpio_set_function(PIN_ADC_SCK, GPIO_FUNC_SPI);
    gpio_set_function(PIN_ADC_MOSI, GPIO_FUNC_SPI);
    gpio_set_function(PIN_ADC_MISO, GPIO_FUNC_SPI);
    /* no resistors in these wires, and an ADC's pin stands 10 mA beyond its rails: the weakest pads (sim/spice/digital.py: up to 15 mA from 4 mA pads, 7 so) */
    const uint8_t soft[] = {PIN_ADC_SCK, PIN_ADC_MOSI, PIN_ADC_CS1_N, PIN_ADC_CS2_N, PIN_ADC_SYNC_N};
    for (unsigned i = 0; i < sizeof soft; i++)
        gpio_set_drive_strength(soft[i], GPIO_DRIVE_STRENGTH_2MA);
    gpio_pull_up(PIN_ADC_MISO);                 /* without an ADC it reads 0xff and not noise */
    clock_gpio_init(PIN_ADC_MCLK, CLOCKS_CLK_GPOUT0_CTRL_AUXSRC_VALUE_CLK_USB, 48000000 / MCLK_HZ);
    leds_init();
}
