/* board.h: the nets, and what a part's model may ask of them. */
#pragma once
#include "emu.h"

enum { MAX_NET = 1024, MAX_PIN = 64 };
typedef struct part part;
typedef void (*pin_fn)(part *p, int pin, int level);
struct part {
    int type, index, tag;           /* tag: which outlet, monitor or port of the board it is, from the netlist: emu.py */
    char ref[8];
    int net[MAX_PIN + 1];           /* by pin number; -1: not in the netlist */
    int drv[MAX_PIN + 1];           /* the pin's own driver, made at its first use */
    int lis[MAX_PIN + 1];
    int vcc;                        /* the pin that supplies it */
    double vmin;                    /* below this it does nothing */
    bool on;
    void (*power)(part *p, bool on);
    void *s;
};
enum { T_CHIP = 1, T_PROBE, T_EXP, T_EXP9539, T_MON, T_FUSE, T_CONV, T_DATA, T_ADC, T_MUX, T_BUFFER, T_LED, T_BUCK5, T_BUCK3, T_HOTSWAP, T_LIMIT, T_ISO, T_HUB, T_CONTACT, T_NTC,
       T_BUTTON, T_USBC, T_USBA, T_INPUTS, T_QWIIC, T_XTAL, T_SOCKET3, T_LVBUF, T_BLANK, N_KIND };

void pin_drive(part *p, int pin, double v, double r);   /* r <= 0: lets go */
void pin_listen(part *p, int pin, double il, double ih, pin_fn fn);     /* thresholds as fractions of its supply, or volts if above 1 */
int pin_level(part *p, int pin);
double pin_volts(part *p, int pin);
double pin_ohms(part *p, int pin);                      /* what drives the pin from outside, by its conductance */
double vcc_of(part *p);
void stiff_set(int net, double v);
void analog_now(void);

void parts_make(part *p);
void parts_tick(void);
extern part *parts[];
extern int n_parts;
extern double corner_pull;          /* the RP2350's pull-ups and pull-downs, ohms */
#define PINNAME(p, k) (p)->ref, (k)
bool chip_listens(int pin);             /* the controller's input buffer at this pin is on */
