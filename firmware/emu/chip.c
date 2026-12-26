/* chip.c: the RP2354A around the processor: address map, resets, clocks, timers, watchdog, pads, SIO, SPI, I2C, ADC, PIO, UART. BenchRF's, with
 * both I2Cs and both SPIs (modes 0 and 1), the ADC, the clock output at GPIO 21 and the two UARTs for this board. From the RP2350
 * data sheet and the register descriptions in the Pico SDK. What is not modelled is stored, given back, and listed (chip_unmodelled). */
#include <stdlib.h>
#include <string.h>
#include "emu.h"

u64 now;
u8 *rom, *sram, *flash;
bool chip_powered;
static u32 bootram[0x400];          /* 1 KB of boot RAM and its few registers */

/* ---- registers that are only stored */
#define N_BLOCK 0x80
static u32 *store[2][N_BLOCK];      /* APB, AHB: 0x8000 bytes a block */
static u32 *cell(u32 a)
{
    int k = a >> 28 == 5;
    u32 b = a >> 15 & (N_BLOCK - 1);
    if (!store[k][b]) store[k][b] = calloc(0x1000 / 4, 4);
    return &store[k][b][(a & 0xfff) >> 2];
}
static struct { u32 a, n; char rw; } odd[256];
static int n_odd;
static void note(u32 a, char rw)
{
    for (int i = 0; i < n_odd; i++) if (odd[i].a == a && odd[i].rw == rw) { odd[i].n++; return; }
    if (n_odd < 256) { odd[n_odd].a = a; odd[n_odd].rw = rw; odd[n_odd++].n = 1; }
}
int chip_unmodelled(int i, u32 *a, u32 *n) { if (i >= n_odd) return 0; *a = odd[i].a; *n = odd[i].n; return odd[i].rw; }

/* ---- resets */
enum { RST_ADC = 0, RST_DMA = 2, RST_I2C0 = 4, RST_I2C1 = 5, RST_IO = 6, RST_PADS = 9, RST_PIO0 = 11, RST_PLL_SYS = 14, RST_PLL_USB = 15, RST_SPI0 = 18, RST_SPI1 = 19, RST_TIMER0 = 23, RST_TIMER1 = 24, RST_UART0 = 26, RST_UART1 = 27, RST_USB = 28 };
static u32 resets;
static bool in_reset(int b) { return resets >> b & 1; }
static void block_reset(int b);

/* ---- clocks: every one as ticks a cycle, 0 when it stands still */
#define ROSC_TICKS 1091u            /* 11 MHz: the data sheet's nominal frequency after a reset */
static u32 clk_ref_ctrl, clk_sys_ctrl, clk_peri_ctrl, clk_div[8], xosc_on;
static u64 xosc_ready;
static struct { u32 cs, pwr, fb, prim; u64 lock; } pll[2];
static u32 t_ref, t_sys, t_peri, t_usb;
extern bool board_crystal(void);

static bool xosc_stable(void) { return xosc_on && now >= xosc_ready; }
static u32 pll_ticks(int k)
{
    u32 ref = pll[k].cs & 63, fb = pll[k].fb & 0xfff, d = (pll[k].prim >> 16 & 7) * (pll[k].prim >> 12 & 7);
    if (in_reset(RST_PLL_SYS + k) || !ref || !fb || !d || (pll[k].pwr & 0x21) || now < pll[k].lock || !xosc_stable()) return 0;
    double mhz = 12.0 / ref * fb;
    if (mhz < 750 || mhz > 1600) finding("chip", "PLL %d: its VCO is set to %.0f MHz, outside 750 to 1600", k, mhz);
    if (pll[k].pwr & 8) return 1000 * ref / fb;         /* the post dividers are off: bypassed by nothing but themselves */
    return (u32)(1000ull * ref * d / fb);
}
static void clocks(void)
{
    u32 x = xosc_stable() ? 1000 : 0;
    u32 src = clk_ref_ctrl & 3;
    t_ref = src == 0 ? ROSC_TICKS : src == 2 ? x : src == 3 ? 366210 : pll_ticks(1);
    if (clk_div[0]) t_ref *= clk_div[0] >> 16 ? clk_div[0] >> 16 : 1;
    u32 aux = clk_sys_ctrl >> 5 & 7;
    t_sys = !(clk_sys_ctrl & 1) ? t_ref : aux == 0 ? pll_ticks(0) : aux == 1 ? pll_ticks(1) : aux == 2 ? ROSC_TICKS : aux == 3 ? x : 0;
    if (!t_sys) { stop("clk_sys has no clock"); t_sys = 1000; }
    if (t_sys < 80) finding("chip", "clk_sys runs at %.1f MHz, above the 150 MHz of the data sheet", 12000.0 / t_sys);
    cpu_tick = t_sys;
    aux = clk_peri_ctrl >> 5 & 7;
    t_peri = !(clk_peri_ctrl >> 11 & 1) ? 0 : aux == 0 ? t_sys : aux == 1 ? pll_ticks(0) : aux == 2 ? pll_ticks(1) : aux == 3 ? ROSC_TICKS : aux == 4 ? x : 0;
    t_usb = *cell(0x40010060) >> 11 & 1 ? pll_ticks((*cell(0x40010060) >> 5 & 7) == 0 ? 1 : 0) : 0;
}
static u32 aux_ticks(u32 src)           /* what a clock output or clk_adc may take */
{
    return src == 0 ? pll_ticks(0) : src == 3 ? pll_ticks(1) : src == 5 ? ROSC_TICKS : src == 6 ? (xosc_stable() ? 1000 : 0) : src == 8 ? t_sys : src == 9 ? t_usb : src == 11 ? t_ref : 0;
}
static u32 adc_ticks(void)          /* clk_adc's sources are clk_usb's: 0 the USB PLL, 1 the system's */
{
    u32 c = *cell(0x4001006c), d = *cell(0x40010070) >> 16;
    if (!(c >> 11 & 1)) return 0;
    c = c >> 5 & 7;
    return (c == 0 ? pll_ticks(1) : c == 1 ? pll_ticks(0) : c == 3 ? (xosc_stable() ? 1000 : 0) : 0) * (d ? d : 1);
}
static double gpout_hz(void)
{
    u32 c = *cell(0x40010000), d = *cell(0x40010004), t = c >> 11 & 1 ? aux_ticks(c >> 5 & 15) : 0;
    if (!t || (c >> 10 & 1)) return 0;
    return 12e9 / t / ((d >> 16 ? d >> 16 : 65536) + (d & 0xffff) / 65536.0);
}
bool chip_usb_clock(void) { return t_usb == 250; }
u32 chip_hz(int which) { u32 t = which == 0 ? t_sys : which == 1 ? t_ref : which == 2 ? t_peri : t_usb; return t ? (u32)(TICKS / t) : 0; }

/* ---- ticks and timers */
static u32 tick_ctrl[6], tick_cycles[6];
typedef struct { u64 base, from; bool runs; u32 alarm[4], armed, intr, inte, intf, latch_h, wh; event ev[4]; } timer;
static timer tm[2];
static u64 tick_len(int k) { return tick_ctrl[k] & 1 ? (u64)(tick_cycles[k] ? tick_cycles[k] : 1) * t_ref : 0; }
static u64 timer_now(int k) { u64 l = tick_len(2 + k); return tm[k].runs && l ? tm[k].base + (now - tm[k].from) / l : tm[k].base; }
static void timer_irq(int k) { for (int i = 0; i < 4; i++) cpu_irq(4 * k + i, ((tm[k].intr & tm[k].inte) | tm[k].intf) >> i & 1); }
static void timer_due(void *arg)
{
    int i = (int)(intptr_t)arg, k = i >> 2;
    i &= 3;
    tm[k].armed &= ~(1u << i);
    tm[k].intr |= 1u << i;
    timer_irq(k);
}
static void timer_arm(int k, int i)
{
    u64 l = tick_len(2 + k), t = timer_now(k);
    if (!(tm[k].armed >> i & 1) || !l || !tm[k].runs) { event_off(&tm[k].ev[i]); return; }
    u32 left = tm[k].alarm[i] - (u32)t;
    event_at(&tm[k].ev[i], now + (left ? left : 0x100000000ull) * l - (now - tm[k].from) % l, timer_due, (void *)(intptr_t)(4 * k + i));
}
static void timer_rebase(int k)     /* its tick changes: keep the count */
{
    tm[k].base = timer_now(k);
    tm[k].from = now;
    tm[k].runs = !in_reset(RST_TIMER0 + k);
}
static u32 timer_read(int k, u32 r)
{
    timer *t = &tm[k];
    switch (r) {
    case 0x08: return t->latch_h;
    case 0x0c: { u64 v = timer_now(k); t->latch_h = (u32)(v >> 32); return (u32)v; }
    case 0x10: case 0x14: case 0x18: case 0x1c: return t->alarm[(r - 0x10) / 4];
    case 0x20: return t->armed;
    case 0x24: return (u32)(timer_now(k) >> 32);
    case 0x28: return (u32)timer_now(k);
    case 0x3c: return t->intr;
    case 0x40: return t->inte;
    case 0x44: return t->intf;
    case 0x48: return (t->intr & t->inte) | t->intf;
    }
    return *cell(0x400b0000u + 0x8000u * (u32)k + r);
}
static void timer_write(int k, u32 r, u32 v)
{
    timer *t = &tm[k];
    switch (r) {
    case 0x00: t->wh = v; return;
    case 0x04: t->base = (u64)t->wh << 32 | v; t->from = now; return;
    case 0x10: case 0x14: case 0x18: case 0x1c: t->alarm[(r - 0x10) / 4] = v; t->armed |= 1u << (r - 0x10) / 4; timer_arm(k, (int)(r - 0x10) / 4); return;
    case 0x20: t->armed &= ~v; for (int i = 0; i < 4; i++) timer_arm(k, i); return;
    case 0x3c: t->intr &= ~v; timer_irq(k); return;
    case 0x40: t->inte = v & 15; timer_irq(k); return;
    case 0x44: t->intf = v & 15; timer_irq(k); return;
    }
    *cell(0x400b0000u + 0x8000u * (u32)k + r) = v;
}

/* ---- watchdog */
static struct { u32 ctrl, reason, scratch[8]; u64 ends; event ev; } wd;
u64 chip_fed, chip_fed_gap;         /* for the tests: the longest time between two feeds */
static u32 psm_wdsel;
static void wd_due(void *x) { (void)x; chip_reset(1); wd.reason = 1; }
static u32 wd_left(void) { u64 l = tick_len(4); return !(wd.ctrl >> 30 & 1) || !l ? wd.ctrl & 0xffffff : wd.ends > now ? (u32)((wd.ends - now) / l) : 0; }
static void wd_set(u32 us)
{
    u64 l = tick_len(4);
    wd.ctrl = (wd.ctrl & ~0xffffffu) | (us & 0xffffff);
    if (!(wd.ctrl >> 30 & 1)) { event_off(&wd.ev); return; }
    if (!l) { finding("chip", "the watchdog is on without its tick"); return; }
    wd.ends = now + us * l;
    event_at(&wd.ev, wd.ends, wd_due, NULL);
}

/* ---- pads and the function select */
static u32 pad[30], io_ctrl[30], pad_latch[30], intr[4], inte[4], intf[4];
static u32 acc_lock = 4, acc_pads = 0xfc;       /* ACCESSCTRL: who may still write to it, and who may reach the pads' registers */
static bool pads_shut(u32 a) { if ((acc_pads & 0x18) == 0x18) return false; cpu_bus_error(a); return true; }
bool chip_pad_listens(int g) { return pad[g] >> 6 & 1; }
static bool pin_in[30], level_was[30];
static struct { u8 out, oe; } per[30][12];      /* what each function wants of a pin */
u32 sio_out, sio_oe;
enum { F_SPI = 1, F_UART = 2, F_I2C = 3, F_SIO = 5, F_PIO0 = 6, F_CLOCK = 9 };
double chip_clock_out(void) { return (io_ctrl[21] & 31) == F_CLOCK && !(pad[21] >> 7 & 3) ? gpout_hz() : 0; }     /* GPOUT0 at GPIO 21, hertz: its edges are not played one by one */

static void io_irq(void)
{
    bool on = false;
    for (int i = 0; i < 4; i++) on |= ((intr[i] & inte[i]) | intf[i]) != 0;
    cpu_irq(21, on && !in_reset(RST_IO));
}
u32 chip_drove;                     /* the pads that have ever been an output */
static void pad_wants(int p, int *to, int *te)      /* what stands at the pad's own inputs: the STATUS register shows it, isolated or not */
{
    u32 f = io_ctrl[p] & 31;
    int out = 0, oe = 0;
    if (f == F_SIO) { out = sio_out >> p & 1; oe = sio_oe >> p & 1; }
    else if (f == F_CLOCK && p == 21 && gpout_hz() > 0) { oe = 1; out = (int)((u64)((double)now * gpout_hz() / 6e9) & 1); }
    else if (f < 12) { out = per[p][f].out; oe = per[p][f].oe; }
    u32 oo = io_ctrl[p] >> 12 & 3, eo = io_ctrl[p] >> 14 & 3;
    out = oo == 1 ? !out : oo == 2 ? 0 : oo == 3 ? 1 : out;
    *to = out;
    *te = eo == 1 ? !oe : eo == 2 ? 0 : eo == 3 ? 1 : oe;
}
static void pad_drive(int p)
{
    u32 pd = pad[p];
    int out, oe;
    pad_wants(p, &out, &oe);
    if ((io_ctrl[p] & 31) == F_CLOCK) out = 0;  /* its edges are not played */
    if (pd >> 7 & 1) oe = 0;
    u32 want = (u32)(oe ? 1 + out : 0) | (pd >> 3 & 1) << 2 | (pd >> 2 & 1) << 3 | (pd & 0x30);
    if (pd >> 8 & 1) want = pad_latch[p];       /* isolated: the pad keeps what it had */
    else pad_latch[p] = want;
    if (want & 3) chip_drove |= 1u << p;
    board_gpio(p, (want & 3) == 0 ? -1 : (int)(want & 3) - 1, (int)(want >> 2 & 3) | (int)(want & 0x30));
}
static bool pad_input(int p)
{
    bool v = (pad[p] >> 6 & 1) && !in_reset(RST_PADS) && board_gpio_level(p) == 1;
    u32 io = io_ctrl[p] >> 16 & 3;
    return io == 1 ? !v : io == 2 ? false : io == 3 ? true : v;
}
static void pio_input(void);
static void uart_edge(int p, bool v);
static void iic_edge(int p);
static u64 pin_since[32];           /* when a pad's input last changed */
void chip_pad_changed(int p)
{
    bool v = pad_input(p);
    pin_in[p] = v;
    if (v == level_was[p]) return;
    level_was[p] = v;
    pin_since[p] = now;
    uart_edge(p, v);
    iic_edge(p);
    u32 sh = (u32)(p & 7) * 4;
    intr[p >> 3] = (intr[p >> 3] & ~(3u << sh)) | (v ? 2u : 1u) << sh;
    intr[p >> 3] |= (v ? 8u : 4u) << sh;
    io_irq();
}
static void pads_all(void) { for (int p = 0; p < 30; p++) { pad_drive(p); chip_pad_changed(p); } }
static void per_set(int p, int f, int out, int oe)
{
    if (per[p][f].out == out && per[p][f].oe == oe) return;
    per[p][f].out = (u8)out; per[p][f].oe = (u8)oe;
    if ((int)(io_ctrl[p] & 31) == f) pad_drive(p);
}
void gpio_out_op(int what, u64 mask, u64 value)
{
    u32 *w = what ? &sio_oe : &sio_out, old = *w, v = (old & ~(u32)mask) | ((u32)value & (u32)mask), ch = (old ^ v) & 0x3fffffffu;
    *w = v;
    for (; ch; ch &= ch - 1) {
        int p = __builtin_ctz(ch);
        if ((io_ctrl[p] & 31) == F_SIO) pad_drive(p);
    }
}
u32 sio_in(void) { u32 v = 0; for (int p = 0; p < 30; p++) v |= (u32)pin_in[p] << p; return v; }

/* ---- SPI0 and SPI1: PL022, Motorola format, master, modes 0 and 1. Bit by bit at their pins, which are the eights 0, 2 (SPI0) and 1, 3 (SPI1) of the GPIOs */
typedef struct { u32 cr0, cr1, cpsr, imsc; u16 tx[8], rx[8]; int nt, nr, bit, k; u32 sh; bool busy, ror; event ev; } spi_t;
static spi_t spis[2];
static int spi_base(int k, int i) { return 8 * k + (i >> 1) * 16 + (i & 1) * 4; }
static int spi_pin(spi_t *s, int role)      /* role: 0 RX, 1 CSn, 2 SCK, 3 TX: the pin that has been given to it for that */
{
    int found = -1;
    for (int i = 0; i < 4; i++) { int p = spi_base(s->k, i) + role; if (p < 30 && (io_ctrl[p] & 31) == F_SPI) found = p; }
    return found;
}
static void spi_out(spi_t *s, int role, int v) { for (int i = 0; i < 4; i++) if (spi_base(s->k, i) + role < 30) per_set(spi_base(s->k, i) + role, F_SPI, v, 1); }
static u32 spi_half(spi_t *s) { return t_peri * (s->cpsr & 254) * ((s->cr0 >> 8 & 255) + 1) / 2; }
u32 chip_spi_hz(int k) { spi_t *s = &spis[k]; return t_peri && s->cpsr ? (u32)(TICKS / 2 / spi_half(s)) : 0; }
static void spi_step(void *x);
static void spi_go(spi_t *s)
{
    if (s->busy || !s->nt || !(s->cr1 & 2) || in_reset(RST_SPI0 + s->k)) return;
    if (!t_peri) { stop("SPI%d is used and clk_peri stands still", s->k); return; }
    if (!(s->cpsr & 254)) { stop("SPI%d is used with its prescaler at 0", s->k); return; }
    if ((s->cr0 & 0xf) != 7) { stop("SPI%d: %u bits a frame is not modelled", s->k, (s->cr0 & 15) + 1); return; }
    if (s->cr0 & 0x70) { stop("SPI%d: only modes 0 and 1 of Motorola's format are modelled", s->k); return; }
    s->busy = true;
    s->sh = s->tx[0];
    memmove(s->tx, s->tx + 1, sizeof s->tx - 2);
    s->nt--;
    s->bit = 0;
    spi_out(s, 1, 0);
    if (!(s->cr0 & 0x80)) spi_out(s, 3, s->sh >> 7 & 1);
    event_at(&s->ev, now + spi_half(s), spi_step, s);
}
static int spi_miso(spi_t *s) { int m = spi_pin(s, 0); return m >= 0 ? pin_in[m] : 0; }
static void spi_done(spi_t *s)
{
    if (s->nr < 8) s->rx[s->nr++] = s->sh & 0xff; else s->ror = true;
    s->busy = false;
    if (s->nt) spi_go(s); else spi_out(s, 1, 1);
}
static void spi_step(void *x)
{
    spi_t *s = x;
    bool up = !(s->bit & 1);
    if (s->cr0 & 0x80) {            /* mode 1: the bit comes with the rising edge and is taken, on both sides, at the falling one */
        if (up) { int v = s->sh >> 7 & 1; spi_out(s, 2, 1); spi_out(s, 3, v); }
        else { s->sh = s->sh << 1 | (u32)spi_miso(s); spi_out(s, 2, 0); }
        if (s->bit == 15) { spi_done(s); return; }
    } else if (up) {                /* mode 0. The PL022 takes MISO as it was just before the edge */
        int v = spi_miso(s);
        spi_out(s, 2, 1);
        s->sh = s->sh << 1 | (u32)v;
    } else {
        spi_out(s, 2, 0);
        if (s->bit == 15) { spi_done(s); return; }
        spi_out(s, 3, s->sh >> 7 & 1);
    }
    s->bit++;
    event_at(&s->ev, now + spi_half(s), spi_step, s);
}
static u32 spi_read(spi_t *s, u32 r)
{
    switch (r) {
    case 0: return s->cr0;
    case 4: return s->cr1;
    case 8: { u32 v = s->rx[0]; if (s->nr) { memmove(s->rx, s->rx + 1, sizeof s->rx - 2); s->nr--; } return v; }
    case 0xc: return (u32)!s->nt | (u32)(s->nt < 8) << 1 | (u32)(s->nr > 0) << 2 | (u32)(s->nr == 8) << 3 | (u32)(s->busy || s->nt) << 4;
    case 0x10: return s->cpsr;
    case 0x18: return s->ror;
    case 0xfe0: return 0x22; case 0xfe4: return 0x10; case 0xfe8: return 0x34;
    }
    return *cell(0x40080000 + 0x8000u * (u32)s->k + r);
}
static void spi_write(spi_t *s, u32 r, u32 v)
{
    switch (r) {
    case 0: s->cr0 = v & 0xffff; return;
    case 4: s->cr1 = v & 15; if (v & 4) stop("SPI%d as a slave is not modelled", s->k); spi_go(s); return;
    case 8:
        if (s->nt == 8) { finding("chip", "a byte is written to SPI%d with its FIFO full, and lost", s->k); return; }
        s->tx[s->nt++] = (u16)v;
        spi_go(s);
        return;
    case 0x10: s->cpsr = v & 255; return;
    case 0x20: if (v & 1) s->ror = false; return;
    }
    *cell(0x40080000 + 0x8000u * (u32)s->k + r) = v;
}

/* ---- the ADC: data sheet 12.4. 96 clocks a conversion; the pin's voltage is taken at the start */
static struct { u32 cs, div; int result; u64 ready; } sar;
extern double board_analog(int gpio);       /* volts at the pin; -1: at ADC_AVDD */
static u32 sar_read(u32 r)
{
    switch (r) {
    case 0x00: return (sar.cs & 0x1fff00bu) | (u32)((sar.cs & 1) && now >= sar.ready) << 8;
    case 0x04: return (u32)sar.result;
    case 0x08: return 0x100;
    case 0x10: return sar.div;
    }
    return *cell(0x400a0000 + r);
}
static void sar_write(u32 r, u32 v)
{
    if (r == 0x10) { sar.div = v; return; }
    if (r) { *cell(0x400a0000 + r) = v; if (v) note(0x400a0000 + r, 'w'); return; }
    u32 t = adc_ticks(), ch = v >> 12 & 15;
    if ((v & 1) && !(sar.cs & 1)) sar.ready = now + US(1);
    if ((v & 4) && (v & 1)) {
        if (!t) { stop("the ADC is started and clk_adc stands still"); return; }
        if (12e9 / t > 48.1e6) finding("chip", "clk_adc runs at %.1f MHz, above 48", 12e3 / t);
        if (now < sar.ready) finding("chip", "a conversion is started while the ADC is busy");
        int p = 26 + (int)ch;
        if (ch < 4 && !(pad[p] >> 7 & 1) && ((pad_latch[p] & 3) || (pad_latch[p] & 12))) finding("adc", "GPIO %d is converted with its pad's driver or a pull still on", p);
        double x = ch < 4 ? board_analog(p) : 0.706;
        double ref = board_analog(-1);                              /* ADC_AVDD */
        sar.result = x <= 0 ? 0 : x >= ref ? 4095 : (int)(x / ref * 4096);
        sar.ready = now + (96ull + 20) * t;     /* 96 and the start: one after the other took 2.500 us, the program's part included (owl/) */
    }
    if (v & 8) stop("the ADC running by itself is not modelled");
    sar.cs = v & 0x1fff003u;
}

/* ---- I2C0 (GPIOs 0, 1 of every four) and I2C1 (2, 3): DW_apb_i2c as a master. Bit by bit; SCL's times are counted from the level the pin really has */
typedef struct {
    u32 con, tar, hcnt[2], lcnt[2], hold, spk, enable, raw, mask, abrt, rx_tl, tx_tl;
    u16 tx[16], rx[16];
    int nt, nr, bit, phase;
    u32 cmd;
    bool active, addressing, reading, wait_high, aborted, busy;
    u8 sh, was;                     /* busy: a START was seen, and no STOP yet. was: the wires, SDA in bit 0 */
    event ev, held;
    u64 waited;
    int k;                          /* which of the two */
} iic_t;
static iic_t iics[2];
enum { IP_START, IP_LOW, IP_HIGH, IP_STOP_LOW, IP_STOP_HIGH, IP_BUF, IP_RESTART_LOW, IP_RESTART_HIGH };
static void iic_pin(iic_t *q, int scl, int low) { for (int p = 2 * q->k + scl; p < 30; p += 4) per_set(p, F_I2C, 0, low); }
static int iic_level(iic_t *q, int scl)         /* "the logical OR of these GPIO inputs" (data sheet 9.4): with no pin of its own a wire is low */
{
    int v = 0;
    for (int p = 2 * q->k + scl; p < 30; p += 4) if ((io_ctrl[p] & 31) == F_I2C && pin_in[p]) v = 1;
    return v;
}
/* A START at its pins, whoever made it, and the bus is taken until a STOP (data sheet 12.2.8): then it begins nothing, and switching it off and on, as the SDK does before every
 * transfer, does not help, only its reset. SDA's pin given to another block is such a START too (fourth run). On a real chip 8490 transfers in a row waited in vain after one STOP that it had not seen (owl/, third run, 2026-12-25). */
static void iic_edge(int p)
{
    iic_t *q = &iics[p >> 1 & 1];
    if (in_reset(RST_I2C0 + q->k)) return;
    u8 is = (u8)(iic_level(q, 0) | iic_level(q, 1) << 1), was = q->was;
    q->was = is;
    if ((is & 2) && (was & 2) && ((is ^ was) & 1)) q->busy = !(is & 1);
}
static u32 iic_h(iic_t *q) { return ((q->con >> 1 & 3) == 1 ? q->hcnt[0] : q->hcnt[1]) + q->spk + 3; }    /* data sheet 12.2.14: +SPKLEN+7 with the filter's 4 in our rise */
static u32 iic_l(iic_t *q) { return ((q->con >> 1 & 3) == 1 ? q->lcnt[0] : q->lcnt[1]) + 1; }
static void iic_step(void *x);
static void iic_in(iic_t *q, u32 cycles, int phase) { q->phase = phase; event_at(&q->ev, now + (u64)cycles * t_sys, iic_step, q); }
static void iic_irq(iic_t *q)
{
    u32 r = q->raw | (u32)(q->nt <= (int)q->tx_tl) << 4 | (u32)(q->nr > (int)q->rx_tl) << 2;
    cpu_irq(36 + q->k, r & q->mask);
}
/* TX_EMPTY with TX_EMPTY_CTRL: only when the shift register has finished too */
static bool iic_tx_empty(iic_t *q) { return q->nt <= (int)q->tx_tl && (!(q->con >> 8 & 1) || !q->active || q->bit == 99 || q->phase == IP_BUF || q->phase == IP_STOP_LOW || q->phase == IP_STOP_HIGH); }
static u32 iic_raw(iic_t *q) { return q->raw | (u32)iic_tx_empty(q) << 4 | (u32)(q->nr > (int)q->rx_tl) << 2; }
static void iic_sda_out(iic_t *q)       /* the bit that comes now: SDA changes a hold time after SCL's fall */
{
    int low;
    if (q->bit == 8) low = q->reading && !q->addressing && !(q->cmd >> 9 & 1) && !(q->nt && (q->tx[0] >> 8 & 5) != 1);    /* ACK, but for the last byte */
    else if (q->addressing || !q->reading) low = !(q->sh >> (7 - q->bit) & 1);
    else low = 0;
    iic_pin(q, 0, low);
}
static void iic_hold_due(void *x) { iic_sda_out(x); }
static void iic_next_byte(iic_t *q)
{
    q->cmd = q->tx[0];
    memmove(q->tx, q->tx + 1, sizeof q->tx - 2);
    q->nt--;
    q->reading = q->cmd >> 8 & 1;
    q->sh = (u8)q->cmd;
    q->bit = 0;
    q->addressing = false;
}
static void iic_go(iic_t *q)
{
    if (q->active || !(q->enable & 1) || !q->nt || in_reset(RST_I2C0 + q->k) || q->aborted) return;
    if (iic_level(q, 0) == 0 || iic_level(q, 1) == 0 || (q->busy && q->phase != IP_RESTART_HIGH)) { event_at(&q->ev, now + US(1), iic_step, q); q->phase = IP_BUF; return; }     /* waits for a free bus */
    q->active = true;
    q->raw |= 1u << 10;
    q->addressing = true;
    q->reading = q->tx[0] >> 8 & 1;
    q->sh = (u8)((q->tar & 127) << 1 | q->reading);
    q->bit = 0;
    iic_pin(q, 0, 1);                  /* START: SDA falls while SCL is high */
    iic_in(q, iic_h(q), IP_START);
}
static void iic_low(iic_t *q)           /* SCL falls; the next bit follows */
{
    iic_pin(q, 1, 1);
    event_at(&q->held, now + (u64)((q->hold & 0xffff) ? q->hold & 0xffff : 1) * t_sys, iic_hold_due, q);
    iic_in(q, iic_l(q), IP_LOW);
}
static void iic_step(void *x)
{
    iic_t *q = x;
    switch (q->phase) {
    case IP_BUF:
        q->active = false;
        iic_go(q);
        return;
    case IP_START:
        iic_low(q);
        return;
    case IP_LOW: case IP_STOP_LOW: case IP_RESTART_LOW:                 /* let SCL go, and count from when it is up */
        if (!q->wait_high) { iic_pin(q, 1, 0); q->wait_high = true; q->waited = now; }
        if (!iic_level(q, 1)) {
            if (now - q->waited > MS(20)) finding("i2c", "SCL of I2C%d does not go up when the controller lets it go", q->k);
            event_at(&q->ev, now + 4 * t_sys, iic_step, q);
            return;
        }
        q->wait_high = false;
        iic_in(q, iic_h(q), q->phase + (q->phase == IP_LOW ? IP_HIGH - IP_LOW : 1));
        return;
    case IP_HIGH: {
        int v = iic_level(q, 0);
        if (q->bit < 8) {
            if (q->reading && !q->addressing) q->sh = (u8)(q->sh << 1 | v);
            else if (!v && q->sh >> (7 - q->bit) & 1) {                     /* it let go, and somebody else holds the wire. A wire that is high though it pulls is not looked at (owl/, on the chip) */
                q->abrt = 1u << 12;                                    /* ARB_LOST */
                goto abort;
            }
            q->bit++;
            iic_low(q);
            return;
        }
        if (q->addressing) {
            if (v) { q->abrt = 1; goto abort; }                        /* 7B_ADDR_NOACK */
            iic_next_byte(q);
            iic_low(q);
            return;
        }
        if (q->reading) { if (q->nr < 16) q->rx[q->nr++] = q->sh; else q->raw |= 2; }
        else if (v) { q->abrt = 8; goto abort; }                       /* TXDATA_NOACK */
        if (q->cmd >> 9 & 1) { iic_pin(q, 1, 1); iic_pin(q, 0, 1); iic_in(q, iic_l(q), IP_STOP_LOW); iic_irq(q); return; }
        if (!q->nt) {                                                  /* nothing to do: SCL stays low until there is */
            iic_pin(q, 1, 1);
            q->phase = IP_START;
            q->bit = 99;
            iic_irq(q);
            return;
        }
        if ((q->tx[0] >> 10 & 1) || (q->tx[0] >> 8 & 1) != q->reading) {
            iic_pin(q, 1, 1); iic_pin(q, 0, 0);
            iic_in(q, iic_l(q), IP_RESTART_LOW);
            return;
        }
        iic_next_byte(q);
        iic_low(q);
        iic_irq(q);
        return; }
    case IP_RESTART_HIGH:
        q->active = false;
        iic_go(q);
        return;
    case IP_STOP_HIGH:
        if (!iic_level(q, 0)) q->raw |= 1u << 9;                       /* STOP_DET is what it sees at its pins: with inputs that stay high the chip never said it (owl/) */
        iic_pin(q, 0, 0);
        q->active = false;
        iic_irq(q);
        iic_in(q, iic_l(q), IP_BUF);
        q->active = true;
        return;
    }
    return;
abort:
    q->raw |= 1u << 6;
    q->aborted = true;
    q->nt = 0;
    iic_pin(q, 1, 1); iic_pin(q, 0, 1);
    iic_in(q, iic_l(q), IP_STOP_LOW);
    iic_irq(q);
}
static u32 iic_read(iic_t *q, u32 r)
{
    switch (r) {
    case 0x00: return q->con; case 0x04: return q->tar;
    case 0x10: { u32 v = q->rx[0]; if (q->nr) { memmove(q->rx, q->rx + 1, sizeof q->rx - 2); q->nr--; } return v; }
    case 0x14: return q->hcnt[0]; case 0x18: return q->lcnt[0]; case 0x1c: return q->hcnt[1]; case 0x20: return q->lcnt[1];
    case 0x2c: return iic_raw(q) & q->mask; case 0x30: return q->mask; case 0x34: return iic_raw(q);
    case 0x38: return q->rx_tl; case 0x3c: return q->tx_tl;
    case 0x40: q->raw = 0; q->abrt = 0; q->aborted = false; return 0;
    case 0x54: q->raw &= ~(1u << 6); q->abrt = 0; q->aborted = false; iic_irq(q); return 0;
    case 0x60: q->raw &= ~(1u << 9); iic_irq(q); return 0;
    case 0x64: q->raw &= ~(1u << 10); iic_irq(q); return 0;
    case 0x6c: return q->enable;
    case 0x70: return (u32)q->active | (u32)(q->nt < 16) << 1 | (u32)(q->nt == 0) << 2 | (u32)(q->nr > 0) << 3 | (u32)(q->nr == 16) << 4 | (u32)q->active << 5;
    case 0x74: return (u32)q->nt; case 0x78: return (u32)q->nr;
    case 0x7c: return q->hold; case 0x80: return q->abrt; case 0x9c: return q->enable & 1; case 0xa0: return q->spk;
    }
    return *cell(0x40090000 + 0x8000u * (u32)q->k + r);
}
static void iic_write(iic_t *q, u32 r, u32 v)
{
    switch (r) {
    case 0x00: q->con = v; return; case 0x04: q->tar = v; return;
    case 0x10:
        if (q->aborted) return;                                        /* flushed until the abort is cleared */
        if (q->nt == 16) { finding("chip", "I2C%d's transmit FIFO overflows", q->k); return; }
        q->tx[q->nt++] = (u16)(v & 0x7ff);
        if (q->active && q->bit == 99) {                              /* the transfer goes on where SCL was held low */
            if ((v >> 10 & 1) || (v >> 8 & 1) != q->reading) { iic_pin(q, 0, 0); q->bit = 0; iic_in(q, iic_l(q), IP_RESTART_LOW); }
            else { iic_next_byte(q); iic_low(q); }
        } else iic_go(q);
        iic_irq(q);
        return;
    case 0x14: q->hcnt[0] = v; return; case 0x18: q->lcnt[0] = v; return; case 0x1c: q->hcnt[1] = v; return; case 0x20: q->lcnt[1] = v; return;
    case 0x30: q->mask = v; iic_irq(q); return; case 0x38: q->rx_tl = v; return; case 0x3c: q->tx_tl = v; return;
    case 0x6c:
        q->enable = v & 3;
        if (!(v & 1)) {
            /* The SDK switches the block off and on at the start of every transfer to change the address: between two without a STOP the block
             * holds SCL low and goes on doing so, and after a read the last STOP may still be under way: that is finished, and in the middle
             * of a byte a STOP follows it. An assumption: the data sheet says "after the current transfer is complete" and shows no waveform. */
            q->nt = q->nr = 0;
            q->aborted = false;
            if (q->active) { if (q->bit != 99) q->cmd |= 1u << 9; return; }
            event_off(&q->held); iic_pin(q, 0, 0); iic_pin(q, 1, 0);
        }
        return;
    case 0x7c: q->hold = v; return; case 0xa0: q->spk = v & 255; return;
    }
    *cell(0x40090000 + 0x8000u * (u32)q->k + r) = v;
}

/* ---- UART0 and UART1: PL011 (ARM DDI 0183G; RP2350 data sheet 12.1), bit by bit at their pins. TX is at GPIO 0, 12, 16, 28 (UART0) and
 * 4, 8, 20, 24 (UART1), RX one above each; CTS and RTS are not modelled. A line that is low when the receiver is switched on, or whose
 * function is given to the UART while it is low, is taken for a start bit, as the block does. */
typedef struct {
    int k;
    u32 ibrd, fbrd, lcr, cr, ifls, imsc, ris, rsr, dmacr;
    u16 rx[32];
    u8 tx[32];
    int nr, nt, tbit, tn, rbit, rn, level;
    u32 tsh, rsh;
    bool sending, receiving, wait_high;
    event tev, rev, idle;
} uart_t;
static uart_t uarts[2];
u64 chip_uart_chars[2][2];          /* [uart][0 sent, 1 taken] */
static void uart_look(uart_t *u);
static void uart_out(uart_t *u)
{
    for (int p = 0; p < 30; p += 4) if ((p + 4) / 8 % 2 == u->k) per_set(p, F_UART, u->lcr & 1 ? 0 : u->level, 1);
    if (u->cr >> 7 & 1) { if (u->level && !(u->lcr & 1)) u->wait_high = false; else uart_look(u); }     /* LBE: what it sends comes in again, whatever the pins do */
}
static int uart_rx_pin(uart_t *u) { for (int p = 1; p < 30; p += 4) if ((p + 3) / 8 % 2 == u->k && (io_ctrl[p] & 31) == F_UART) return p; return -1; }
static int uart_level(uart_t *u) { if (u->cr >> 7 & 1) return u->lcr & 1 ? 0 : u->level; int p = uart_rx_pin(u); return p >= 0 ? pin_in[p] : 1; }
static u64 uart_bit(uart_t *u) { u64 d = (u64)u->ibrd * 64 + u->fbrd; return d ? (u64)t_peri * d / 4 : (u64)t_peri * 16; }        /* 16 clocks a bit, and the divisor has six bits behind the point */
double chip_uart_baud(int k) { u64 b = uart_bit(&uarts[k]); return b ? 12e9 / (double)b : 0; }
static int uart_depth(uart_t *u) { return u->lcr >> 4 & 1 ? 32 : 1; }
static int uart_mark(u32 sel) { static const u8 l[8] = {4, 8, 16, 24, 28, 28, 28, 28}; return l[sel & 7]; }
static void uart_irq(uart_t *u)
{
    u32 s = u->ris & ~0x10u;
    if (u->nr >= (uart_depth(u) == 1 ? 1 : uart_mark(u->ifls >> 3))) s |= 0x10;         /* the receive interrupt is a level: at the mark or above */
    if (!u->nr) s &= ~0x40u;
    u->ris = s;
    cpu_irq(33 + u->k, (s & u->imsc) != 0 && !in_reset(RST_UART0 + u->k));
}
static u32 uart_frame(uart_t *u, u32 c, int *n)         /* the bits in the order they go: the start bit is bit 0 */
{
    int w = 5 + (int)(u->lcr >> 5 & 3), k = 1;
    c &= (1u << w) - 1;
    u32 f = c << k;
    k += w;
    if (u->lcr >> 1 & 1) {
        u32 odd = (u32)__builtin_parity(c), even = u->lcr >> 2 & 1;
        f |= (u->lcr >> 7 & 1 ? !even : even ? odd : !odd) << k++;
    }
    for (int i = 0; i < (u->lcr >> 3 & 1 ? 2 : 1); i++) f |= 1u << k++;
    *n = k;
    return f;
}
static void uart_tx_next(uart_t *u);
static void uart_tx_step(void *x)
{
    uart_t *u = x;
    if (u->tbit == u->tn) {                             /* its last stop bit is over */
        u->sending = false;
        chip_uart_chars[u->k][0]++;
        if (u->nt && (u->cr & 0x101) == 0x101) uart_tx_next(u);
        return;
    }
    u->level = (int)(u->tsh >> u->tbit & 1);
    uart_out(u);
    u->tbit++;
    event_at(&u->tev, now + uart_bit(u), uart_tx_step, u);
}
static void uart_tx_next(uart_t *u)
{
    u8 c = u->tx[0];
    memmove(u->tx, u->tx + 1, sizeof u->tx - 1);
    u->nt--;
    if (u->nt <= (uart_depth(u) == 1 ? 0 : uart_mark(u->ifls))) u->ris |= 0x20;
    u->tsh = uart_frame(u, c, &u->tn);
    u->tbit = 0;
    u->sending = true;
    uart_irq(u);
    uart_tx_step(u);
}
static void uart_idle(void *x) { uart_t *u = x; if (u->nr) { u->ris |= 0x40; uart_irq(u); } }      /* 32 bit times with something in the FIFO and nothing new */
static void uart_rx_step(void *x)
{
    uart_t *u = x;
    int v = uart_level(u);
    if (u->rbit == 0) {
        if (v) { u->receiving = false; return; }        /* half a bit later it is high again: no start bit */
        u->rsh = 0;
    } else u->rsh |= (u32)v << u->rbit;
    if (++u->rbit < u->rn) { event_at(&u->rev, now + uart_bit(u), uart_rx_step, u); return; }
    int w = 5 + (int)(u->lcr >> 5 & 3);
    u32 c = u->rsh >> 1 & ((1u << w) - 1), flags = 0;
    bool stop = u->rsh >> (u->rn - 1) & 1;
    if (!stop) flags |= u->rsh ? 1 : 5;                 /* a framing error; with nothing but zeros a break as well */
    if (u->lcr >> 1 & 1) {
        u32 odd = (u32)__builtin_parity(c), even = u->lcr >> 2 & 1, want = u->lcr >> 7 & 1 ? !even : even ? odd : !odd;
        if ((u->rsh >> (1 + w) & 1) != want) flags |= 2;
    }
    u->receiving = false;
    u->wait_high = !stop;                               /* after a break it waits for the line to go up */
    if (u->nr >= uart_depth(u)) { u->ris |= 1u << 10; u->rsr |= 8; }       /* overrun: this one is lost */
    else { u->rx[u->nr++] = (u16)(c | flags << 8); chip_uart_chars[u->k][1]++; }
    u->ris |= (flags & 1) << 7 | (flags >> 1 & 1) << 8 | (flags >> 2 & 1) << 9;
    event_at(&u->idle, now + 32 * uart_bit(u), uart_idle, u);
    uart_irq(u);
}
static void uart_look(uart_t *u)
{
    if (uart_level(u) || u->receiving || u->wait_high || (u->cr & 0x201) != 0x201 || in_reset(RST_UART0 + u->k)) return;
    u->receiving = true;
    u->rbit = 0;
    u->rn = 1 + 5 + (int)(u->lcr >> 5 & 3) + (int)(u->lcr >> 1 & 1) + 1;
    event_at(&u->rev, now + uart_bit(u) / 2, uart_rx_step, u);
}
static void uart_edge(int p, bool v)
{
    if ((p & 3) != 1) return;
    uart_t *u = &uarts[(p + 3) / 8 % 2];
    if (uart_rx_pin(u) != p || u->cr >> 7 & 1) return;
    if (v) u->wait_high = false; else uart_look(u);
}
static u32 uart_read(uart_t *u, u32 r)
{
    switch (r) {
    case 0x00: {
        if (!u->nr) return 0;
        u32 v = u->rx[0];
        memmove(u->rx, u->rx + 1, sizeof u->rx - 2);
        u->nr--;
        u->rsr = (u->rsr & 8) | (v >> 8 & 7);
        uart_irq(u);
        return v | (u->rsr & 8) << 8; }
    case 0x04: return u->rsr;
    case 0x18: return (u32)(u->sending || u->nt) << 3 | (u32)!u->nr << 4 | (u32)(u->nt >= uart_depth(u)) << 5 | (u32)(u->nr >= uart_depth(u)) << 6 | (u32)!u->nt << 7;
    case 0x24: return u->ibrd; case 0x28: return u->fbrd; case 0x2c: return u->lcr; case 0x30: return u->cr; case 0x34: return u->ifls; case 0x38: return u->imsc;
    case 0x3c: uart_irq(u); return u->ris;
    case 0x40: uart_irq(u); return u->ris & u->imsc;
    case 0x48: return u->dmacr;
    }
    return *cell(0x40070000 + 0x8000u * (u32)u->k + r);
}
static void uart_write(uart_t *u, u32 r, u32 v)
{
    switch (r) {
    case 0x00:
        if (u->nt >= uart_depth(u)) { finding("chip", "UART%d: a character written to a full transmit FIFO is lost", u->k); return; }
        u->tx[u->nt++] = (u8)v;
        if (u->nt > (uart_depth(u) == 1 ? 0 : uart_mark(u->ifls))) u->ris &= ~0x20u;
        if (!u->sending && (u->cr & 0x101) == 0x101) uart_tx_next(u);
        uart_irq(u);
        return;
    case 0x04: u->rsr = 0; return;
    case 0x24: u->ibrd = v & 0xffff; return;
    case 0x28: u->fbrd = v & 63; return;
    case 0x2c:
        if (!(v >> 4 & 1) && u->lcr >> 4 & 1) { u->nt = 0; u->nr = u->nr > 1 ? 1 : u->nr; }        /* the FIFOs are switched off: they are emptied */
        u->lcr = v & 0xff;
        uart_out(u);
        uart_irq(u);
        return;
    case 0x30:
        u->cr = v & 0xffff;
        if (!u->sending && u->nt && (v & 0x101) == 0x101) uart_tx_next(u);
        uart_look(u);
        return;
    case 0x34: u->ifls = v & 63; uart_irq(u); return;
    case 0x38: u->imsc = v & 0x7ff; uart_irq(u); return;
    case 0x44: u->ris &= ~(v & 0x7e0); if (v >> 10 & 1) u->rsr &= ~8u; uart_irq(u); return;
    case 0x48: u->dmacr = v & 7; return;
    }
    *cell(0x40070000 + 0x8000u * (u32)u->k + r) = v;
}

/* ---- PIO0, instruction by instruction; the other two are only stored */
typedef struct {
    u32 clkdiv, execctrl, shiftctrl, pinctrl, tx[8], rx[8], x, y, osr, isr;
    int nt, nr, osr_n, isr_n, pc;
    bool on, stalled, extra, jumped, starved;       /* starved: it waits for the transmit FIFO */
    u32 exec;
    u64 next, frac;
    event ev;
} sm_t;
static struct { u32 ctrl, fdebug, irq, mem[32], bypass; sm_t sm[4]; } pio;
static void sm_step(void *arg);
static bool pio_pin(int p)          /* through the two flip-flops at every input: the level of two system clocks ago, unless they are bypassed */
{
    if (p >= 30) return false;
    return !(pio.bypass >> p & 1) && now - pin_since[p] < 2ull * t_sys ? !pin_in[p] : pin_in[p];
}
static u64 sm_len(sm_t *s, u32 cycles)
{
    u64 d = (u64)(s->clkdiv >> 16 ? s->clkdiv >> 16 : 65536) * 256 + (s->clkdiv >> 8 & 255), t = s->frac + d * cycles;
    s->frac = t & 255;                                                  /* the fractional divider: some cycles a clock longer */
    return (t >> 8) * t_sys;
}
static int sm_depth(sm_t *s, bool tx) { bool jt = s->shiftctrl >> 30 & 1, jr = s->shiftctrl >> 31 & 1; return tx ? (jt ? 8 : jr ? 0 : 4) : (jr ? 8 : jt ? 0 : 4); }
static void sm_pins(u32 base, u32 n, u32 v, int what)                   /* what: 0 levels, 1 directions */
{
    for (u32 i = 0; i < n; i++) {
        int p = (int)(base + i) & 31;
        if (p < 30) { if (what) per_set(p, F_PIO0, per[p][F_PIO0].out, v >> i & 1); else per_set(p, F_PIO0, v >> i & 1, per[p][F_PIO0].oe); }
    }
}
static bool sm_exec(int k, u32 in)      /* false: it stalls */
{
    sm_t *s = &pio.sm[k];
    u32 op = in >> 13, arg = in & 31, side_n = s->pinctrl >> 29, ds = in >> 8 & 31;
    if (side_n) {
        bool opt = s->execctrl >> 30 & 1, dir = s->execctrl >> 29 & 1;
        u32 v = ds >> (5 - side_n), n = side_n;
        if (!opt || ds >> 4) { if (opt) { n--; v &= (1u << n) - 1; } sm_pins(s->pinctrl >> 10 & 31, n, v, dir); }
    }
    switch (op) {
    case 0: {
        bool go;
        switch (in >> 5 & 7) {
        case 0: go = true; break;
        case 1: go = !s->x; break;
        case 2: go = s->x--; break;
        case 3: go = !s->y; break;
        case 4: go = s->y--; break;
        case 5: go = s->x != s->y; break;
        case 6: go = pio_pin((int)(s->execctrl >> 24 & 31)); break;
        default: go = s->osr_n < (int)((s->shiftctrl >> 25 & 31) ? s->shiftctrl >> 25 & 31 : 32); break;
        }
        if (go) { s->pc = (int)arg; s->jumped = true; }
        return true; }
    case 3: {
        u32 n = arg ? arg : 32, th = s->shiftctrl >> 25 & 31, v;
        if (s->shiftctrl >> 17 & 1 && s->osr_n >= (int)(th ? th : 32)) {
            if (!s->nt) { pio.fdebug |= 1u << (24 + k); s->starved = true; return false; }
            s->osr = s->tx[0]; memmove(s->tx, s->tx + 1, sizeof s->tx - 4); s->nt--; s->osr_n = 0;
        }
        if (s->shiftctrl >> 19 & 1) { v = n == 32 ? s->osr : s->osr & ((1u << n) - 1); s->osr = n == 32 ? 0 : s->osr >> n; }
        else { v = n == 32 ? s->osr : s->osr >> (32 - n); s->osr = n == 32 ? 0 : s->osr << n; }
        s->osr_n += (int)n; if (s->osr_n > 32) s->osr_n = 32;
        switch (in >> 5 & 7) {
        case 0: sm_pins(s->pinctrl & 31, s->pinctrl >> 20 & 63, v, 0); break;
        case 1: s->x = v; break;
        case 2: s->y = v; break;
        case 3: break;
        case 4: sm_pins(s->pinctrl & 31, s->pinctrl >> 20 & 63, v, 1); break;
        case 5: s->pc = (int)(v & 31); s->jumped = true; break;
        default: stop("PIO: OUT to %u is not modelled", in >> 5 & 7);
        }
        return true; }
    case 2: {                                                           /* IN */
        u32 n = arg ? arg : 32, v = 0;
        switch (in >> 5 & 7) {
        case 0: for (u32 i = 0; i < n; i++) v |= (u32)pio_pin((int)((s->pinctrl >> 15 & 31) + i) & 31) << i; break;
        case 1: v = s->x; break;
        case 2: v = s->y; break;
        case 3: break;
        case 6: v = s->isr; break;
        case 7: v = s->osr; break;
        default: stop("PIO: IN from %u is not modelled", in >> 5 & 7);
        }
        if (n < 32) v &= (1u << n) - 1;
        if (s->shiftctrl >> 18 & 1) s->isr = n == 32 ? v : s->isr >> n | v << (32 - n);
        else s->isr = n == 32 ? v : s->isr << n | v;
        s->isr_n += (int)n; if (s->isr_n > 32) s->isr_n = 32;
        if (s->shiftctrl >> 16 & 1) stop("PIO: an IN that pushes by itself is not modelled");
        return true; }
    case 4:
        if (in & 0x80) {                                                /* PULL */
            if (!s->nt) { if (in & 0x20) { pio.fdebug |= 1u << (24 + k); s->starved = true; return false; } s->osr = s->x; }
            else { s->osr = s->tx[0]; memmove(s->tx, s->tx + 1, sizeof s->tx - 4); s->nt--; }
            s->osr_n = 0;
            return true;
        }
        if (in & 0x40) stop("PIO: PUSH IFFULL is not modelled");
        if (s->nr >= sm_depth(s, false)) { if (in & 0x20) return false; pio.fdebug |= 1u << k; }
        else s->rx[s->nr++] = s->isr;
        s->isr = 0; s->isr_n = 0;
        return true;
    case 5: {
        u32 v; bool ok = true;
        switch (in & 7) { case 1: v = s->x; break; case 2: v = s->y; break; case 3: v = 0; break; case 6: v = s->isr; break; case 7: v = s->osr; break; default: v = 0; ok = false; }
        u32 o = in >> 3 & 3; if (o == 1) v = ~v; else if (o) ok = false;
        switch (in >> 5 & 7) { case 1: s->x = v; break; case 2: s->y = v; break; case 7: s->osr = v; s->osr_n = 0; break; default: ok = false; }
        if (ok) return true;
        break; }
    case 7: {
        u32 b = s->pinctrl >> 5 & 31, n = s->pinctrl >> 26 & 7;
        switch (in >> 5 & 7) {
        case 0: sm_pins(b, n, arg, 0); return true;
        case 1: s->x = arg; return true;
        case 2: s->y = arg; return true;
        case 4: sm_pins(b, n, arg, 1); return true;
        }
        break; }
    }
    stop("PIO0 meets an instruction that is not modelled: %04x", in);
    return true;
}
static void sm_run(int k) { sm_t *s = &pio.sm[k]; if (s->on && !s->stalled) event_at(&s->ev, s->next > now ? s->next : now, sm_step, (void *)(intptr_t)k); else event_off(&s->ev); }
static void sm_step(void *arg)
{
    int k = (int)(intptr_t)arg;
    sm_t *s = &pio.sm[k];
    u32 in = pio.mem[s->pc & 31];
    if (!sm_exec(k, in)) { s->stalled = true; s->next = now; return; }
    if (s->jumped) s->jumped = false;
    else if (s->pc == (int)(s->execctrl >> 12 & 31)) s->pc = (int)(s->execctrl >> 7 & 31);
    else s->pc = (s->pc + 1) & 31;
    u32 side_n = s->pinctrl >> 29, delay = in >> 8 & 31 & ((1u << (5 - side_n)) - 1);
    s->next = now + sm_len(s, 1 + delay);
    sm_run(k);
}
static void sm_wake(int k)              /* something may have ended its stall: it looks again at its next clock */
{
    sm_t *s = &pio.sm[k];
    if (!s->stalled || !s->on) return;
    s->stalled = s->starved = false;
    u64 l = sm_len(s, 1);
    s->next = s->next + ((now - s->next) / l + 1) * l;
    sm_run(k);
}
static u32 pio_read(u32 r)
{
    if (r == 0) return pio.ctrl & 15;
    if (r == 4) { u32 v = 0; for (int k = 0; k < 4; k++) { sm_t *s = &pio.sm[k]; v |= (u32)(s->nr >= sm_depth(s, false)) << k | (u32)!s->nr << (8 + k) | (u32)(s->nt >= sm_depth(s, true)) << (16 + k) | (u32)!s->nt << (24 + k); } return v; }
    if (r == 8) { u32 v = pio.fdebug; for (int k = 0; k < 4; k++) if (pio.sm[k].on && pio.sm[k].stalled && pio.sm[k].starved) v |= 1u << (24 + k); return v; }      /* it says so at every clock that it waits */
    if (r >= 0x20 && r < 0x30) {
        int k = (int)(r - 0x20) / 4; sm_t *s = &pio.sm[k];
        if (!s->nr) { pio.fdebug |= 1u << (8 + k); return 0; }
        u32 v = s->rx[0]; memmove(s->rx, s->rx + 1, sizeof s->rx - 4); s->nr--; sm_wake(k);
        return v;
    }
    if (r == 0xc) { u32 v = 0; for (int k = 0; k < 4; k++) v |= ((u32)pio.sm[k].nt | (u32)pio.sm[k].nr << 4) << 8 * k; return v; }
    if (r == 0x30) return pio.irq;
    if (r == 0x38) return pio.bypass;
    if (r == 0x3c || r == 0x40) { u32 v = 0; for (int p = 0; p < 30; p++) v |= (u32)(r == 0x3c ? per[p][F_PIO0].out : per[p][F_PIO0].oe) << p; return v; }
    if (r == 0x44) return 32u << 16 | 4 << 8 | 4 | 1u << 28;
    if (r >= 0xc8 && r < 0x128) {
        sm_t *s = &pio.sm[(r - 0xc8) / 24];
        switch ((r - 0xc8) % 24) { case 0: return s->clkdiv; case 4: return s->execctrl | (u32)s->stalled << 31; case 8: return s->shiftctrl; case 12: return (u32)s->pc; case 16: return pio.mem[s->pc & 31]; default: return s->pinctrl; }
    }
    return *cell(0x50200000 + r);
}
static void pio_write(u32 r, u32 v)
{
    if (r == 0) {
        pio.ctrl = v & 15;
        for (int k = 0; k < 4; k++) {
            sm_t *s = &pio.sm[k];
            if (v >> (4 + k) & 1) { s->osr_n = 32; s->isr_n = 0; s->isr = 0; s->stalled = s->starved = false; }
            if (v >> (8 + k) & 1) s->frac = 0;
            bool on = v >> k & 1;
            if (on && !s->on) { s->next = now + t_sys; s->stalled = s->starved = false; }
            s->on = on;
            sm_run(k);
        }
        return;
    }
    if (r == 8) { pio.fdebug &= ~v; return; }
    if (r >= 0x10 && r < 0x20) {
        int k = (int)(r - 0x10) / 4; sm_t *s = &pio.sm[k];
        if (s->nt >= sm_depth(s, true)) { pio.fdebug |= 1u << (16 + k); finding("chip", "PIO0's transmit FIFO overflows"); return; }
        s->tx[s->nt++] = v; sm_wake(k); return;
    }
    if (r == 0x30) { pio.irq &= ~v; return; }
    if (r == 0x38) { pio.bypass = v; return; }
    if (r >= 0x48 && r < 0xc8) { pio.mem[(r - 0x48) / 4] = v & 0xffff; return; }
    if (r >= 0xc8 && r < 0x128) {
        int k = (int)(r - 0xc8) / 24; sm_t *s = &pio.sm[k];
        switch ((r - 0xc8) % 24) {
        case 0: s->clkdiv = v; return;
        case 4: s->execctrl = v & 0x7fffffff; return;
        case 8: if ((v ^ s->shiftctrl) >> 30) s->nt = s->nr = 0; s->shiftctrl = v; return;
        case 16: if (!sm_exec(k, v)) finding("chip", "a PIO instruction by hand stalls"); if (s->jumped) { s->jumped = false; if (s->stalled) { s->stalled = s->starved = false; s->next = now + t_sys; sm_run(k); } } return;
        case 20: s->pinctrl = v; return;
        }
        return;
    }
    *cell(0x50200000 + r) = v;
}
u32 chip_led_bit_ns10(void) { sm_t *s = &pio.sm[0]; return s->clkdiv >> 8; }

/* ---- DMA: words, paced by its own timers or by nothing; no chains, no rings, no interrupts */
static struct { u32 rd, wr, n, again, ctrl; event ev; } dma[16];
static u32 dma_timer[4];
extern u32 emu_rd32(u32 a);
extern void emu_wr32(u32 a, u32 v);
static u64 dma_gap(int k)
{
    const u32 t = dma[k].ctrl >> 17 & 63, x = t >= 0x3b && t < 0x3f ? dma_timer[t - 0x3b] : 0x10001;
    if (t < 0x3b) stop("DMA: the request %u is not modelled", t);
    return x >> 16 ? (u64)t_sys * (x & 0xffff) / (x >> 16) : MS(1);
}
static void dma_step(void *arg)
{
    const int k = (int)(intptr_t)arg;
    emu_wr32(dma[k].wr, emu_rd32(dma[k].rd));
    if (dma[k].ctrl >> 4 & 1) dma[k].rd += 4;
    if (dma[k].ctrl >> 6 & 1) dma[k].wr += 4;
    if (--dma[k].n) event_at(&dma[k].ev, dma[k].ev.at + dma_gap(k), dma_step, arg);
}
/* the four orders in which a channel's registers appear, 0: read, 1: write, 2: count, 3: control; the last of each four starts it */
static const u8 dma_what[16] = {0, 1, 2, 3, 3, 0, 1, 2, 3, 2, 0, 1, 3, 1, 2, 0};
static u32 dma_read(u32 r)
{
    if (r < 0x400) { const int k = (int)(r >> 6), w = dma_what[r >> 2 & 15]; return w == 0 ? dma[k].rd : w == 1 ? dma[k].wr : w == 2 ? dma[k].n : dma[k].ctrl | (u32)(dma[k].n && dma[k].ev.heap) << 26; }
    if (r >= 0x440 && r < 0x450) return dma_timer[(r - 0x440) / 4];
    return r == 0x464 ? 0 : *cell(0x50000000 + r);
}
static void dma_write(u32 r, u32 v)
{
    if (r < 0x400) {
        const int k = (int)(r >> 6), w = dma_what[r >> 2 & 15];
        if (w == 0) dma[k].rd = v; else if (w == 1) dma[k].wr = v; else if (w == 2) dma[k].again = v & 0xfffffff; else dma[k].ctrl = v & 0x3ffffff;
        if ((r >> 2 & 3) != 3 || !(dma[k].ctrl & 1) || !dma[k].again) return;
        if ((dma[k].ctrl >> 2 & 3) != 2) stop("DMA: only words are modelled");
        dma[k].n = dma[k].again;
        event_at(&dma[k].ev, now + dma_gap(k), dma_step, (void *)(intptr_t)k);
        return;
    }
    if (r >= 0x440 && r < 0x450) { dma_timer[(r - 0x440) / 4] = v; return; }
    if (r == 0x464) { for (int k = 0; k < 16; k++) if (v >> k & 1) { event_off(&dma[k].ev); dma[k].n = 0; } return; }
    *cell(0x50000000 + r) = v;
}
/* the frequency counter: at once, and exact */
static u32 counted_khz(u32 src)
{
    const u32 t = src == 1 ? pll_ticks(0) : src == 2 ? pll_ticks(1) : src == 5 ? (xosc_stable() ? 1000 : 0) : src == 8 ? t_ref : src == 9 ? t_sys : src == 10 ? t_peri : src == 11 ? t_usb : src == 12 ? adc_ticks() : 0;
    return t ? 12000000u / t : 0;
}

/* ---- a block's reset */
static void block_reset(int b)
{
    switch (b) {
    case RST_IO: for (int p = 0; p < 30; p++) io_ctrl[p] = 31; memset(intr, 0, sizeof intr); memset(inte, 0, sizeof inte); memset(intf, 0, sizeof intf); io_irq(); pads_all(); break;
    case RST_PADS: for (int p = 0; p < 30; p++) pad[p] = 0x16 | (pad[p] & 0x100); pads_all(); break;     /* ISO is not this reset's, and what it holds stays held (9.7) */
    case RST_DMA: for (int k = 0; k < 16; k++) event_off(&dma[k].ev); memset(dma, 0, sizeof dma); memset(dma_timer, 0, sizeof dma_timer); break;
    case RST_ADC: memset(&sar, 0, sizeof sar); break;
    case RST_SPI0: case RST_SPI1: {
        spi_t *s = &spis[b - RST_SPI0];
        event_off(&s->ev); memset(s, 0, sizeof *s); s->k = b - RST_SPI0;
        for (int p = 0; p < 30; p++) if ((p >> 3 & 1) == s->k) per[p][F_SPI].oe = per[p][F_SPI].out = 0;
        break; }
    case RST_I2C0: case RST_I2C1: {
        iic_t *q = &iics[b - RST_I2C0];
        event_off(&q->ev); event_off(&q->held); memset(q, 0, sizeof *q);
        q->k = b - RST_I2C0;
        q->was = 3; q->con = 0x65; q->tar = 0x55; q->hcnt[0] = 0x28; q->lcnt[0] = 0x2f; q->hcnt[1] = 6; q->lcnt[1] = 0xd; q->hold = 1; q->spk = 7; q->mask = 0x8ff;
        iic_pin(q, 0, 0); iic_pin(q, 1, 0); cpu_irq(36 + q->k, false);
        break; }
    case RST_UART0: case RST_UART1: {
        uart_t *u = &uarts[b - RST_UART0];
        event_off(&u->tev); event_off(&u->rev); event_off(&u->idle);
        memset(u, 0, sizeof *u);
        u->k = b - RST_UART0; u->ifls = 0x12; u->level = 1;
        uart_out(u);
        cpu_irq(33 + u->k, false);
        break; }
    case RST_PIO0:
        for (int k = 0; k < 4; k++) event_off(&pio.sm[k].ev);
        memset(&pio, 0, sizeof pio);
        for (int k = 0; k < 4; k++) { pio.sm[k].clkdiv = 0x10000; pio.sm[k].execctrl = 0x1f000; pio.sm[k].shiftctrl = 0xc0000; pio.sm[k].pinctrl = 0x14000000; pio.sm[k].osr_n = 32; }
        for (int p = 0; p < 30; p++) per_set(p, F_PIO0, 0, 0);
        break;
    case RST_PLL_SYS: case RST_PLL_USB: memset(&pll[b - RST_PLL_SYS], 0, sizeof pll[0]); pll[b - RST_PLL_SYS].pwr = 0x2d; pll[b - RST_PLL_SYS].cs = 1; break;
    case RST_TIMER0: case RST_TIMER1: { timer *t = &tm[b - RST_TIMER0]; for (int i = 0; i < 4; i++) event_off(&t->ev[i]); memset(t, 0, sizeof *t); timer_irq(b - RST_TIMER0); break; }
    case RST_USB: usb_reset(); break;
    }
}
static void resets_write(u32 v)
{
    u32 rose = v & ~resets, fell = resets & ~v;
    resets = v & 0x1fffffff;
    for (int b = 0; b < 29; b++) {
        if (rose >> b & 1) block_reset(b);
        if (fell >> b & 1 && (b == RST_TIMER0 || b == RST_TIMER1)) { tm[b - RST_TIMER0].from = now; tm[b - RST_TIMER0].runs = true; }
    }
    pads_all();
}

/* ---- the boot ROM's own things: OTP, QMI, SHA-256, TRNG */
#include "bootdev.h"

/* ---- the map */
static u32 per_read(u32 a)
{
    u32 r = a & 0xfff;
    switch (a >> 15) {
    case 0x40000000 >> 15: return r == 0 ? 0x20004927 : r == 0x14 ? 1u << 1 | 1 : 0;            /* SYSINFO: RP2350, an ASIC; A2 is 2 */
    case 0x40010000 >> 15:
        switch (r) {
        case 0x30: return clk_ref_ctrl; case 0x34: return clk_div[0] ? clk_div[0] : 0x10000; case 0x38: return 1u << (clk_ref_ctrl & 3);
        case 0x3c: return clk_sys_ctrl; case 0x44: return 1u << (clk_sys_ctrl & 1); case 0x48: return clk_peri_ctrl | (clk_peri_ctrl >> 11 & 1) << 28;
        case 0x40: case 0x4c: case 0x58: case 0x64: case 0x70: return *cell(a) ? *cell(a) : 0x10000;
        case 0x50: case 0x5c: case 0x68: case 0x74: return 1;
        case 0x54: case 0x60: case 0x6c: return *cell(a) | (*cell(a) >> 11 & 1) << 28;
        case 0x88: return 0;
        case 0xa4: return 1u << 4; case 0xa8: return counted_khz(*cell(0x400100a0)) << 5;
        }
        return *cell(a);
    case 0x40018000 >> 15: return r == 8 ? psm_wdsel : r == 12 ? 0x1ffffff : *cell(a);
    case 0x40020000 >> 15: return r == 0 ? resets : r == 8 ? ~resets & 0x1fffffff : *cell(a);
    case 0x40028000 >> 15:
        if (r < 0xf0) {
            int p = (int)(r >> 3);
            if (r & 4) return io_ctrl[p];
            int out, oe;
            pad_wants(p, &out, &oe);
            return (u32)(pad[p] >> 6 & 1 && board_gpio_level(p) == 1) << 17 | (u32)out << 9 | (u32)oe << 13;
        }
        if (r >= 0x230 && r < 0x240) return intr[(r - 0x230) / 4];
        if (r >= 0x248 && r < 0x258) return inte[(r - 0x248) / 4];
        if (r >= 0x260 && r < 0x270) return intf[(r - 0x260) / 4];
        if (r >= 0x278 && r < 0x288) return (intr[(r - 0x278) / 4] & inte[(r - 0x278) / 4]) | intf[(r - 0x278) / 4];
        return *cell(a);
    case 0x40038000 >> 15: if (pads_shut(a)) return 0; return r >= 4 && r < 0x7c ? pad[(r - 4) / 4] : *cell(a);
    case 0x40048000 >> 15:
        if (r == 4) return (u32)xosc_stable() << 31 | xosc_on << 12;
        return *cell(a);
    case 0x40050000 >> 15: case 0x40058000 >> 15: {
        int k = a >> 15 & 1;
        return r == 0 ? pll[k].cs | (u32)(pll[k].lock && now >= pll[k].lock) << 31 : r == 4 ? pll[k].pwr : r == 8 ? pll[k].fb : r == 12 ? pll[k].prim : 0; }
    case 0x40070000 >> 15: case 0x40078000 >> 15: return uart_read(&uarts[a >> 15 & 1], r);
    case 0x40080000 >> 15: case 0x40088000 >> 15: return spi_read(&spis[a >> 15 & 1], r);
    case 0x40090000 >> 15: case 0x40098000 >> 15: return iic_read(&iics[a >> 15 & 1], r);
    case 0x400a0000 >> 15: return sar_read(r);
    case 0x400b0000 >> 15: return timer_read(0, r);
    case 0x400b8000 >> 15: return timer_read(1, r);
    case 0x400d8000 >> 15:
        if (r == 0) return (wd.ctrl & 0xff000000) | wd_left();
        if (r == 8) return wd.reason;
        if (r >= 12 && r < 44) return wd.scratch[(r - 12) / 4];
        return 0;
    case 0x40108000 >> 15:
        if (r < 0x48) { u32 k = r / 12; return r % 12 == 0 ? (tick_ctrl[k] & 1) | (tick_ctrl[k] & 1) << 1 : r % 12 == 4 ? tick_cycles[k] : 0; }
        return 0;
    case 0x50200000 >> 15: return pio_read(r);
    case 0x50000000 >> 15: return dma_read(r);
    case 0x40060000 >> 15: if (r == 0) return acc_lock; if (r == 0x70) return acc_pads; break;
    }
    if (boot_block(a)) return boot_read(a);
    note(a, 'r');
    return *cell(a);
}
static void per_write(u32 a, u32 v, int op)
{
    u32 r = a & 0xfff;
    switch (a >> 15) {
    case 0x40010000 >> 15:
        *cell(a) = v;
        if (r == 0x30) clk_ref_ctrl = v; else if (r == 0x34) clk_div[0] = v; else if (r == 0x3c) clk_sys_ctrl = v; else if (r == 0x48) clk_peri_ctrl = v;
        for (int k = 0; k < 2; k++) tm[k].base = timer_now(k), tm[k].from = now;
        clocks();
        if (r < 8) pad_drive(21);
        for (int k = 0; k < 2; k++) for (int i = 0; i < 4; i++) timer_arm(k, i);
        if (wd.ctrl >> 30 & 1) wd_set(wd_left());
        return;
    case 0x40018000 >> 15: if (r == 8) psm_wdsel = v; else { *cell(a) = v; if (v) note(a, 'w'); } return;
    case 0x40020000 >> 15: if (r == 0) resets_write(v); else *cell(a) = v; return;
    case 0x40028000 >> 15:
        if (r < 0xf0) { if (r & 4) { io_ctrl[r >> 3] = v; pad_drive((int)(r >> 3)); chip_pad_changed((int)(r >> 3)); iic_edge((int)(r >> 3)); if ((r >> 3 & 3) == 1) uart_look(&uarts[((r >> 3) + 3) / 8 % 2]); } return; }
        if (r >= 0x230 && r < 0x240) { intr[(r - 0x230) / 4] &= ~(v & 0xcccccccc); io_irq(); return; }
        if (r >= 0x248 && r < 0x258) { inte[(r - 0x248) / 4] = v; io_irq(); return; }
        if (r >= 0x260 && r < 0x270) { intf[(r - 0x260) / 4] = v; io_irq(); return; }
        *cell(a) = v;
        return;
    case 0x40038000 >> 15:
        if (pads_shut(a)) return;
        if (r >= 4 && r < 0x7c) { pad[(r - 4) / 4] = v & 0x1ff; pad_drive((int)(r - 4) / 4); chip_pad_changed((int)(r - 4) / 4); } else *cell(a) = v;
        return;
    case 0x40048000 >> 15:
        *cell(a) = v;
        if (r == 0) {
            bool on = (v >> 12 & 0xfff) == 0xfab;
            if (on && !xosc_on) {
                xosc_ready = board_crystal() ? now + (u64)(*cell(0x4004800c) & 0x3fff) * 256 * 1000 : NEVER;
                if (xosc_ready == NEVER) finding("clock", "the crystal oscillator is started and there is no crystal between XIN and XOUT");
            }
            xosc_on = on;
        }
        return;
    case 0x40050000 >> 15: case 0x40058000 >> 15: {
        int k = a >> 15 & 1;
        if (r == 0) pll[k].cs = v & 0x1ff; else if (r == 4) { bool was = pll[k].lock != 0; pll[k].pwr = v; pll[k].lock = v & 0x21 ? 0 : was ? pll[k].lock : now + US(60); } else if (r == 8) pll[k].fb = v; else if (r == 12) pll[k].prim = v;
        if (now >= pll[k].lock) clocks();
        return; }
    case 0x40070000 >> 15: case 0x40078000 >> 15: uart_write(&uarts[a >> 15 & 1], r, v); return;
    case 0x40080000 >> 15: case 0x40088000 >> 15: spi_write(&spis[a >> 15 & 1], r, v); return;
    case 0x40090000 >> 15: case 0x40098000 >> 15: iic_write(&iics[a >> 15 & 1], r, v); return;
    case 0x400a0000 >> 15: sar_write(r, v); return;
    case 0x400b0000 >> 15: timer_write(0, r, v); return;
    case 0x400b8000 >> 15: timer_write(1, r, v); return;
    case 0x400d8000 >> 15:
        if (r == 0) {
            u32 left = wd_left();
            wd.ctrl = (v & 0x47000000) | left;
            if (v >> 31) { chip_reset(1); wd.reason = 2; return; }
            wd_set(left);
        } else if (r == 4) {
            if (chip_fed && now - chip_fed > chip_fed_gap) chip_fed_gap = now - chip_fed;
            chip_fed = now;
            wd_set(v & 0xffffff);
        } else if (r >= 12 && r < 44) wd.scratch[(r - 12) / 4] = v;
        return;
    case 0x40108000 >> 15:
        if (r < 0x48) {
            u32 k = r / 12;
            for (int t = 0; t < 2; t++) tm[t].base = timer_now(t), tm[t].from = now;
            if (r % 12 == 0) tick_ctrl[k] = v & 1; else if (r % 12 == 4) tick_cycles[k] = v & 0x1ff;
            for (int t = 0; t < 2; t++) for (int i = 0; i < 4; i++) timer_arm(t, i);
            if (k == 4 && wd.ctrl >> 30 & 1) wd_set(wd_left());
        }
        return;
    case 0x50200000 >> 15: pio_write(r, v); return;
    case 0x50000000 >> 15: dma_write(r, v); return;
    case 0x40060000 >> 15:                                      /* a write needs 0xacce above it; from a master that is locked out it is ignored without a word */
        if (r != 0 && r != 8 && r != 0x70) break;
        if (v >> 16 != 0xacce) { cpu_bus_error(a); return; }
        if (acc_lock & 1) return;
        if (r == 0) acc_lock |= v & 0xb; else if (r == 0x70) acc_pads = v & 0xff; else if (v & 1) acc_pads = 0xfc;
        return;
    }
    (void)op;
    if (boot_block(a)) { boot_write(a, v); return; }
    note(a, 'w');
    *cell(a) = v;
}

static u32 divider[8];
static u32 spinlocks;
static u32 sio_read(u32 r)
{
    switch (r) {
    case 0x000: return 0;                               /* CPUID */
    case 0x004: return sio_in();
    case 0x008: return (u32)board_bootsel() << 27 | 1u << 28;       /* GPIO_HI_IN: QSPI_SS; SD0 up, SD1 down */
    case 0x010: return sio_out; case 0x030: return sio_oe;
    case 0x014: case 0x034: return divider[r >> 5 & 1];
    case 0x050: return 2;                               /* FIFO: empty, ready */
    case 0x058: return 0;
    case 0x05c: return spinlocks;
    case 0x1a0: return 0;
    }
    if (r >= 0x100 && r < 0x180) { u32 b = 1u << (r - 0x100) / 4; if (spinlocks & b) return 0; spinlocks |= b; return b; }
    note(0xd0000000 + r, 'r');
    return 0;
}
static void sio_write(u32 r, u32 v)
{
    switch (r) {
    case 0x010: gpio_out_op(0, 0xffffffff, v); return;
    case 0x018: gpio_out_op(0, v, v); return;
    case 0x020: gpio_out_op(0, v, 0); return;
    case 0x028: gpio_out_op(0, v, ~sio_out); return;
    case 0x030: gpio_out_op(1, 0xffffffff, v); return;
    case 0x038: gpio_out_op(1, v, v); return;
    case 0x040: gpio_out_op(1, v, 0); return;
    case 0x048: gpio_out_op(1, v, ~sio_oe); return;
    case 0x014: divider[0] = v; return; case 0x034: divider[1] = v; return;
    case 0x050: case 0x054: return;
    }
    if (r >= 0x100 && r < 0x180) { spinlocks &= ~(1u << (r - 0x100) / 4); return; }
    note(0xd0000000 + r, 'w');
}

void ppb_byte(u32 a, u32 v);
u32 io_read(u32 a, int size)
{
    u32 w = a & ~3u, v;
    if (a < ROM_SIZE) memcpy(&v, rom + w, 4);
    else if (a >> 28 == 0xe) v = ppb_read(w);
    else if (a >> 28 == 0xd) v = sio_read((w & 0x1ffff) >= 0x1b0 && (w & 0x1ffff) < 0x1c0 ? 0x1a0 : w & 0xffff);
    else if (a >> 12 == 0x50100) memcpy(&v, usb_dpram + (w & 0xfff), 4);
    else if (a >> 12 >= 0x50110 && a >> 12 < 0x50114) v = usb_read(w & 0xfff, size);
    else if ((a & 0xffff0000u) == 0x400e0000u) v = bootram[w >> 2 & 0x3ff];
    else if (boot_window(a)) v = boot_window_read(w);
    else if (a >> 28 == 4 || a >> 28 == 5) v = per_read(w & ~0x3000u);
    else { stop("nothing answers at %08x: a read by the instruction near %08x", a, cpu.r[15]); return 0; }
    return v >> 8 * (a & 3);
}
void io_write(u32 a, u32 v, int size)
{
    if (a >> 28 == 0xe) { if (size == 1) ppb_byte(a, v); else ppb_write(a & ~3u, v); return; }
    if (a >> 12 == 0x50100) { memcpy(usb_dpram + (a & 0xfff), &v, (size_t)size); usb_write(a & 0xffc, 0, -1, size); return; }
    if (size == 1) v *= 0x01010101u; else if (size == 2) v *= 0x10001u;         /* the bus gives every byte lane the same */
    u32 w = a & ~3u;
    int op = a >> 12 & 3;
    if (a >> 28 == 0xd) { sio_write(w & 0xffff, v); return; }
    if (size < 4 && (((a & 0xffff0000u) == 0x400e0000u && !op) || (a >= 0x13ffc000 && a < 0x14000000))) {     /* these two are memories: the other bytes stay */
        u32 *b = a >> 28 == 4 ? &bootram[w >> 2 & 0x3ff] : &xip_ram[(w & 0x3fff) >> 2], m = (size == 1 ? 255u : 65535u) << 8 * (a & 3);
        *b = (*b & ~m) | (v & m);
        return;
    }
    if ((a & 0xffff0000u) == 0x400e0000u) {
        u32 *b = &bootram[w >> 2 & 0x3ff];
        *b = op == 1 ? *b ^ v : op == 2 ? *b | v : op == 3 ? *b & ~v : v;
        if ((w & 0xfff) >= 0x80c && (w & 0xfff) < 0x82c) *b = 0xffffffff;       /* a boot lock is free again */
        return;
    }
    if (a >> 12 >= 0x50110 && a >> 12 < 0x50114) { usb_write(w & 0xfff, v, op, size); return; }
    if (boot_window(a)) { boot_window_write(w, v); return; }
    if (a >> 28 == 4 || a >> 28 == 5) {
        w &= ~0x3000u;
        if (op) { u32 old = per_read(w); v = op == 1 ? old ^ v : op == 2 ? old | v : old & ~v; }
        per_write(w, v, op);
        return;
    }
    if (a < 0x8000) { note(a, 'w'); return; }           /* the ROM: TinyUSB writes end point 0's control register through a null pointer, and boards run so */
    stop("nothing answers at %08x: a write of %x by the instruction near %08x", a, v, cpu.r[15]);
}

/* ---- power-up, and the watchdog's reset */
int chip_boot_rom = 1;              /* 0: start at the program's own vector table, as the boot ROM would leave it */
int chip_resets;
void chip_reset(int cause)
{
    chip_resets += cause != 0;
    u32 keep[8];
    memcpy(keep, wd.scratch, sizeof keep);
    event_off(&wd.ev);
    memset(&wd, 0, sizeof wd);
    chip_fed = 0;
    if (cause) memcpy(wd.scratch, keep, sizeof keep);
    if (cause && (psm_wdsel | 0xd) != 0x1ffffff && (psm_wdsel & 0x1ffffff) != 0x1fffffe) finding("chip", "a watchdog reset with PSM_WDSEL %07x: not everything is reset", psm_wdsel);
    if (!cause) { memset(bootram, 0, sizeof bootram); for (u32 i = 0; i < SRAM_SIZE; i++) sram[i] = (u8)(i * 167 + (i >> 8) * 59 + 13); }      /* what SRAM wakes up with */
    for (int i = 0; i < 8; i++) bootram[0x80c / 4 + i] = 0xffffffff;
    bootram[0x800 / 4] = bootram[0x804 / 4] = 0;            /* WRITE_ONCE0 and 1: "can only be cleared by a reset" (data sheet, BOOTRAM); the ROM starts over if it finds the first one set */
    clk_ref_ctrl = clk_sys_ctrl = clk_peri_ctrl = 0;
    memset(clk_div, 0, sizeof clk_div);
    memset(tick_ctrl, 0, sizeof tick_ctrl);
    memset(tick_cycles, 0, sizeof tick_cycles);
    for (int k = 0; k < 2; k++) for (int b = 0; b < N_BLOCK; b++) if (store[k][b]) memset(store[k][b], 0, 0x1000);
    if (!cause) { xosc_on = 0; xosc_ready = NEVER; }
    if (!cause) for (int p = 0; p < 30; p++) pad[p] = 0x116, pad_latch[p] = 2u << 2 | 0x10;
    if (!cause || psm_wdsel >> 22 & 1) acc_lock = 4, acc_pads = 0xfc;
    if (!cause) psm_wdsel = 0;      /* it outlives the watchdog's reset: the ROM (at 0x3e2e) looks there for what was reset, and starts over with everything if it finds nothing */
    sio_out = sio_oe = 0;
    spinlocks = 0;
    resets = 0x1fffffff;
    for (int b = 0; b < 29; b++) block_reset(b);
    boot_reset();
    clocks();
    cpu_reset(0);
    if (!chip_boot_rom && cause && keep[4] == 0xb007c0d3 && (keep[6] & 15) == 2) stop("the boot ROM takes over: reboot type %u, parameters %x %x", keep[6], keep[2], keep[3]);
    if (!chip_boot_rom) {           /* what the ROM leaves behind: secure, its vector table the program's, the redundancy coprocessor seeded */
        cpu_reset(0x10000000);
        extern void copro_seed(void);
        copro_seed();
        bootram[0x808 / 4] = 0;
    }
}
