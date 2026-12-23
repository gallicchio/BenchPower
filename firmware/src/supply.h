/* supply.h: the four programmable supplies (TPS55288, SLVSF01B section 7.6), 0.8 to 20 V, 0.05 to 5 A.
 * The chip answers only while its enable is high, and forgets everything when it goes low: supply_begin() writes it all anew,
 * with its output still off, and supply_lost() tells that the enable was pulled low behind the firmware's back. */
#pragma once
#include <stdbool.h>

float supply_range(float volts);                        /* the top of the smallest range that holds this voltage: 5.3, 10.6, 15.9, 20 V */
bool supply_begin(int s, float range, float volts, float amps);    /* after its enable: set up, output off */
bool supply_output(int s, bool on);                     /* off: with its enable still high, 40 to 170 mA empty its capacitors */
bool supply_volts(int s, float range, float volts);     /* within the range it was begun with. This and the others: false if it cannot be read back as written: then nobody knows what it does */
bool supply_amps(int s, float amps);
bool supply_lost(int s);                                /* it does not hold all that was written, or does not answer */
bool supply_status(int s, bool *limiting, bool *over);  /* is it holding the current at its limit? has its output been over 23 V? */
bool supply_adopt(int s, float *range, float *volts, float *amps);  /* what a running one is set to, by two readings that agree */
