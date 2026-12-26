/* try_partner.c: partner_turn.h against a model of the RP2350's I2C block (DW_apb_i2c as a master, 150 MHz, with the numbers that the SDK sets for 400 kHz), clock by
 * clock on the PC. The emulated chip has one processor, so nothing else tries the partner on buses A and B before a real chip does. test_partner.py runs it:
 *     try_partner ACCESS WORK REST [N [hasty]]     clocks of one register access, between the last look and the first write, and of the rest of a turn; hasty: the
 *                                          partner leaves when the last byte is in, before the STOP, as it did in the third run
 * It prints as JSON how many of N transfers (a byte there and two back, with a repeated START) were right, and what the wires did in those given up. */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <ucontext.h>
#include "owl.h"

volatile partner_t partner = {.sda = -1, .on = -1};
bool partner_there = true;
enum { LCNT = 225, HCNT = 150, HOLD = 46, SPIKE = 14, SYNC = 2 };       /* i2c_set_baudrate() at 150 MHz */

static ucontext_t master_at, partner_ctx;
static char stack[1 << 16];
static uint64_t now, wakes;
static int access_, work, rest;
static bool looked;
static bool out[2] = {true, true}, in[2] = {true, true};                /* SDA, SCL: what the block lets go, and what the partner gives back */

static void pay(int clocks) { wakes = now + (uint64_t)clocks; swapcontext(&partner_ctx, &master_at); }
static bool let_go(int pin) { pay(access_); looked = true; return out[pin]; }
static void wire(int pin, bool high)
{
    if (looked)
        pay(work), looked = false;
    pay(access_);
    in[pin] = high;
}
#define PARTNER_MEMORY
#include "partner_turn.h"
static void partner_runs(void) { for (;;) { turn(); pay(rest); } }

/* the block's side */
static bool seen[2] = {true, true}, own, foreign, busy;                 /* through its filter; its own START or STOP; somebody else's START; a START and no STOP yet */
static int steady[2];
static void tick(void)
{
    if (now >= wakes)
        swapcontext(&master_at, &partner_ctx);
    bool was[2] = {seen[0], seen[1]};
    for (int k = 0; k < 2; k++) {
        steady[k] = in[k] == seen[k] ? 0 : steady[k] + 1;
        if (steady[k] > SYNC + SPIKE)
            seen[k] = in[k], steady[k] = 0;
    }
    if (was[0] != seen[0] && was[1] && seen[1]) {
        busy = !seen[0];
        if (busy && !own)
            foreign = true;
    }
    now++;
}
static void ticks(int n) { while (n--) tick(); }

static int clocks;
static double low_us, high_us;                                          /* the shortest */
static uint64_t fell, rose;
static void scl(bool high)
{
    if (high == out[1])
        return;
    double us = (double)(now - (high ? fell : rose)) / 150;
    if (high) { rose = now; if (us < low_us) low_us = us; }
    else { if (clocks++ && us < high_us) high_us = us; fell = now; }
    out[1] = high;
}
static bool bit(bool v, bool *got)          /* SCL is low; false: the bus is lost */
{
    for (int k = 0; k < LCNT; k++) {
        if (k == HOLD)
            out[0] = v;
        tick();
        if (foreign)
            return false;
    }
    scl(true);
    for (int k = 0; !seen[1]; k++) {
        tick();
        if (k > 150 * 1500)
            return false;
    }
    ticks(HCNT);
    *got = seen[0];
    if (foreign)
        return false;
    scl(false);
    return true;
}
static bool byte(uint8_t v, bool reading, bool ack, uint8_t *got, bool *acked)
{
    bool b;
    *got = 0;
    for (int k = 7; k >= 0; k--) {
        bool mine = reading || v >> k & 1;
        if (!bit(mine, &b) || (!reading && mine && !b))
            return false;
        *got = (uint8_t)(*got << 1 | b);
    }
    if (!bit(reading ? !ack : true, &b))
        return false;
    *acked = !b;
    return true;
}
static void start(void) { own = true; out[0] = false; ticks(HCNT); scl(false); ticks(SYNC + SPIKE + 1); own = false; }
static bool again(void)
{
    ticks(HOLD); out[0] = true; ticks(LCNT - HOLD); scl(true);
    while (!seen[1]) tick();
    ticks(LCNT);
    start();
    return true;
}
static void stop(void)
{
    own = true;
    ticks(HOLD); out[0] = false; ticks(LCNT - HOLD); scl(true);
    while (!seen[1]) tick();
    ticks(HCNT); out[0] = true; ticks(LCNT);
    own = false;
}

int main(int argc, char **argv)
{
    if (argc < 4)
        return 2;
    access_ = atoi(argv[1]), work = atoi(argv[2]), rest = atoi(argv[3]);
    const volatile int n = argc > 4 ? atoi(argv[4]) : 1000;
    getcontext(&partner_ctx);
    partner_ctx.uc_stack.ss_sp = stack, partner_ctx.uc_stack.ss_size = sizeof stack, partner_ctx.uc_link = &master_at;
    makecontext(&partner_ctx, partner_runs, 0);
    srand(1);
    const volatile bool hasty = argc > 5;
    int never = 0, right = 0, lost = 0, wrong = 0, nack = 0, least = 1 << 30, most = 0;
    double lost_low = 1e9, lost_high = 1e9;
    uint8_t give = 0;
    for (int k = 0; k < n; k++) {
        const uint8_t w = (uint8_t)rand(), addr = (uint8_t)(rand() % 112 + 8);
        const bool answers = k % 8 != 0;
        uint8_t r[2], got;
        bool ack = false, whole;
        partner.answers = answers, partner.addr = addr;
        partner.n_got = partner.n_gave = partner.starts = partner.stops = 0;
        partner.sda = 0;
        while (partner.on != 0)
            tick();
        ticks(200 + rand() % 200);
        give = partner.give;
        if (busy) {                         /* it waits for a STOP that will not come */
            never++, partner.sda = -1, ticks(2000);
            continue;
        }
        foreign = false, clocks = 0, low_us = high_us = 1e9;
        start();
        whole = byte((uint8_t)(addr << 1), false, false, &got, &ack);
        if (whole && ack)
            whole = byte(w, false, false, &got, &ack) && again() && byte((uint8_t)(addr << 1 | 1), false, false, &got, &ack) && byte(0, true, true, &r[0], &ack) && byte(0, true, false, &r[1], &ack);
        else if (whole)
            nack += !answers;
        if (hasty && whole && answers)
            partner.sda = -1;
        if (!whole) {                       /* given up: both let go at once */
            const int c = clocks;
            lost++, scl(true), out[0] = true;
            least = c < least ? c : least, most = c > most ? c : most;
            lost_low = low_us < lost_low ? low_us : lost_low, lost_high = high_us < lost_high ? high_us : lost_high;
        } else {
            stop();
        }
        ticks(3000);
        if (whole && answers) {
            const uint8_t g1 = (uint8_t)(give * 5 + 0x35), g2 = (uint8_t)(g1 * 5 + 0x35);
            const bool same = partner.n_got == 1 && partner.got[0] == w && partner.n_gave == 2 && r[0] == g1 && r[1] == g2 && partner.starts == 2 && partner.stops == 1;
            right += same, wrong += !same;
        } else if (whole) {
            const bool same = partner.starts == 1 && partner.stops == 1 && !partner.n_got && !partner.n_gave;
            right += same, wrong += !same;
        }
        partner.sda = -1;
        while (partner.on != -1)
            tick();
        out[0] = out[1] = true;
        ticks(100);
    }
    printf("{\"n\": %d, \"never\": %d, \"right\": %d, \"wrong\": %d, \"lost\": %d, \"unanswered\": %d, \"clocks\": [%d, %d], \"low_us\": %.2f, \"high_us\": %.2f, \"turn_us\": %.2f}\n",
           n, never, right, wrong, lost, nack, lost ? least : 0, most, lost ? lost_low : 0, lost && lost_high < 1e8 ? lost_high : 0, (4 * access_ + work + rest) / 150.);
    return 0;
}
