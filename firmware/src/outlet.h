/* outlet.h: the twenty things this unit switches: USB ports 1 to 8, 12 V outputs 1 to 8, programmable supplies 1 to 4.
 *
 * Each has a limit that its own monitor enforces in hardware and that no loop here is part of. This file switches them in the
 * right order, notices when one has gone off by itself, says why, and never promises more than the input can give. */
#pragma once
#include <stdbool.h>
#include "board_tables.h"

typedef enum { WHY_NONE, WHY_LIMIT, WHY_FUSE, WHY_BUTTON, WHY_INPUT, WHY_RAIL5, WHY_LOST, WHY_HOT, WHY_HOST, WHY_UNPLUGGED } why;
typedef enum { FROM_RAIL, FROM_SUPPLY } source;

typedef struct {
    bool on;
    why tripped;                    /* why it went off by itself, until it is switched on or cleared */
    float limit;                    /* A */
    uint64_t since;                 /* when it was switched on or last changed */
    unsigned low;                   /* readings in a row that found no voltage on it */
} outlet;
extern outlet outlets[N_OUTLET];
extern const char *const why_words[];

typedef struct { bool data, swap, unlocked, seen; source from; float cc; int cc_side; unsigned missing; } usb_port;    /* cc: 0, 0.5, 1.5 or 3 A; side: 0 both, 1 A, 2 B; seen: a board was found on CC since it is on */
extern usb_port ports[8];
typedef struct { float volts, ceiling, range, ramp, at; bool limiting, over; } supply_state;    /* ramp: V/s, 0 none; at: where the ramp is; volts: 0 until it is set */
extern supply_state sup[4];

bool outlets_start(void);                       /* takes over what is on, if the board kept its outputs while the controller restarted: true then */
/* When everything goes off unasked, that stop holds: nothing is switched on until the PC has named it, by a number that nothing sent before it can know. */
extern unsigned stops;                          /* how many since power-up */
extern why stop_why;                            /* why the last one, WHY_NONE once it is cleared */
bool stop_clear(unsigned which);
bool may_switch(const char *what);              /* no stop, no heat, and the "all off" line high: asked before anything at all is switched on */
void outlets_reset(void);                       /* everything off, every setting to its default */
void outlets_task(void);                        /* one monitor a call; ramps; trips */
bool outlet_on(unsigned o);
bool outlet_off(unsigned o);
bool outlet_limit(unsigned o, float amps);
float outlet_limit_most(unsigned o);
void outlet_name(unsigned o, char *out);        /* "USB3", "OUT3", "SUP3"; and "RAIL5" and "INPUT" for the two monitors */

bool port_data(int p, bool connected);          /* p: 0 to 7 */
bool port_swap(int p, bool swapped);
bool ports_data_held(int first, bool open);     /* the four ports of one hub, for its reset; only those that are connected */
bool port_source(int p, source from);
bool port_unlock(int p, bool on);
bool port_cc(int p, float amps, int side);
unsigned port_attached(int p);                  /* bit 0: a board's resistor on CC A, bit 1: on CC B. Only while the port offers something there */
bool port_lock_test(int p, float *volts);       /* where the comparator of its lock opens, with its own supply and nothing attached */

bool supply_set_volts(int s, float volts);
bool supply_set_ceiling(int s, float volts);

bool everything_off(why because);               /* by the hardware line that the button pulls */
bool held_off(void);                            /* that line is low now */

float budget_watts(void);                       /* what the input has promised */
extern float budget_most;
