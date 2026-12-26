/* owl.h: what guard.c and owl.c share. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef struct { uint32_t count, pc, lr, cfsr, bfar; } owl_fault_t;
extern owl_fault_t owl_fault;
extern uint32_t owl_pads[30], owl_before[30], owl_lock_before[2];
void owl_level(unsigned pin, bool high);        /* what an input of ours reads from here on: made inside the chip, the pad has no part in it */
void owl_trespass(void);
void owl_paint_stack(void);
