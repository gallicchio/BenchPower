#include "panel.h"
#include <stdbool.h>
#include "errors.h"
#include "hal.h"
#include "monitor.h"
#include "outlet.h"

#define GREEN 0x100000u             /* 0xGGRRBB, dim: 21 lights at full white would take 0.8 A */
#define RED 0x002000u
#define BLUE 0x000028u
#define AMBER 0x081400u
#define WHITE 0x404040u
static int finding = -1;

void panel_find(int o) { finding = o; }

void panel_task(void)
{
    static uint64_t last;
    if (hal_us() - last < 50000)
        return;
    last = hal_us();
    uint32_t c[N_LED] = {0};
    bool blink = last / 250000 & 1;
    for (unsigned o = 0; o < N_OUTLET; o++) {
        const outlet *u = &outlets[o];
        c[led_of[o]] = u->on ? o >= SUP1 && sup[o - SUP1].limiting ? BLUE : GREEN : u->tripped != WHY_NONE ? RED : readings[o].good && readings[o].v > 1 ? AMBER : 0;       /* off, and yet it is live */
    }
    c[LED_STATUS] = held_off() || stop_why != WHY_NONE ? RED : err_count() ? AMBER : hal_host() ? GREEN : BLUE;
    if (finding >= 0)
        c[led_of[finding]] = blink ? WHITE : 0;
    hal_leds(c, N_LED);
}
