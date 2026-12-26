/* owl.h: what guard.c and owl.c share. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef struct { uint32_t count, pc, lr, cfsr, bfar; } owl_fault_t;
extern owl_fault_t owl_fault;
extern uint32_t owl_pads[30], owl_before[30], owl_lock_before[2];
void owl_level(unsigned pin, bool high);        /* what an input of ours reads from here on: made inside the chip, the pad has no part in it */
void owl_trespass(void);

/* partner.c: the second processor as a chip on an I2C bus */
typedef struct {
    int8_t sda, on;                 /* at which pair of pins it is to be, and is; -1: at none */
    bool answers;                   /* to this address */
    uint8_t addr, give;             /* the byte that it gave last */
    uint8_t got[260];
    uint32_t n_got, n_gave, starts, stops, turns;
} partner_t;
extern volatile partner_t partner;
extern bool partner_there;
void partner_start(void), partner_turn(void);
bool partner_at(int sda);
void owl_paint_stack(void);
