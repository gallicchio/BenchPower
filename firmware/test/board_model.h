/* board_model.h: the board without its controller. Two things stand in the controller's place: sim_board.c (hal.h on a PC, for quick tests) and
 * ../emu (the board's own program on an emulated RP2350, pin by pin). Both speak to the same chips, a byte at a time as on the wires. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* what a front end gives */
uint64_t model_us(void);                        /* the time now */
void front_run(uint32_t us, bool firmware);     /* let time pass; firmware: and the program run */
void front_restart(void);                       /* the controller starts again, the board does not */
void front_host(bool there);                    /* the PC came or went */
int front_side(const char *line);               /* a side command that only this front end knows: 1 done and answered, 0 not known */

/* the board */
void model_start(void);                         /* power comes on */
void model_physics(void);                       /* follow it up to now */
void breach(const char *what);                  /* something that must never happen */
bool model_side(char *line);                    /* a side command; false: not understood */
const char *model_help(void);

/* the chips on the four I2C buses */
bool chip_start(unsigned bus, uint8_t addr, bool read, bool again);     /* again: a repeated start. Acknowledged? */
bool chip_write(unsigned bus, uint8_t v, bool last);                    /* last: the master sends no more after it; only the planted faults look at it */
uint8_t chip_read(unsigned bus, bool last);
void chip_stop(unsigned bus);
bool bus_powered(unsigned bus);                                         /* does something pull it up? */

/* the two voltage-input converters */
void adc_sync(double low_us, double clock_hz);  /* a low pulse has ended on SYNC/RESET */
void adc_clock(double hz);                      /* 0: none comes */
void adc_select(unsigned chip, uint8_t *answer);                        /* its select went low: the 30 bytes it will send */
void adc_deselect(unsigned chip, const uint8_t *got, unsigned bits);    /* high again: what it was sent */
bool adc_ready_n(void);                         /* the first one's DRDY pin */

/* wires to the controller */
void model_flash_writes(void);                  /* a write to the flash begins: the program stands still for 45 ms */
void model_alloff(bool low);                    /* the controller pulls ALLOFF_N down, or lets go */
double model_alloff_volts(void);
bool model_host(void);
void model_probe(unsigned n, bool run_low, bool boot_low);              /* the wires to the two debug probes */
double model_channel(unsigned mux, unsigned channel);                   /* volts behind 100 k at a multiplexer's channel */
void model_lights(const uint32_t *grb, unsigned n);
extern bool in_command;                         /* a command is being worked on: a planted fault waits for it */
extern bool flash_broken;
