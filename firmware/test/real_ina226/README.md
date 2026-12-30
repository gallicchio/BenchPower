# Our INA226, against a real one

Every current limit of BenchPower is enforced by an INA226, and until 2026-12-25 we knew that chip from its data sheet only. `real_ina226` runs the firmware's own driver
(`firmware/src/monitor.c`) on a real one and compares the chip with our simulated one (`firmware/test/board_model.c`), 24 points in about ten seconds. Any Linux board that carries an INA226 will do;
the ZCU102 has eighteen.

```
./build.sh real_ina226                       # with CC=... for the board's processor
sudo ./real_ina226 /dev/i2c-2 0x40 look      # on the board: what it is and reads now; writes nothing
sudo ./real_ina226 /dev/i2c-2 0x40           # everything but the pin
sudo ./real_ina226 /dev/i2c-2 0x40 pin /dev/i2c-0 0x21 6      # and the ALERT pin, at bit 6 of a ZCU102's port expander U61
```

- **It writes three registers of that one chip** (configuration, limit, mask) and puts the old values back, also when it is interrupted. Linux's own driver may keep the chip: it is not asked, and its readings are wrong meanwhile.
- **It raises that chip's alarm.** Find out first where the ALERT pin goes. On a ZCU102, `PS_PMBUS_ALERT` joins the ten INA226 of that bus and an input of the port expander U61, nothing else (UG1182 v1.7, table 3-19).
- **The program is tried on a made-up chip at every build** (`firmware/test/test_real_ina226.py`): a right one, and eight with a planted fault each.

## What the real chip said

2026-12-25, 17:11: the INA226 U76 of the first of the two ZCU102s at `bell` (maker 5449, die 2260), on the rail VCCPSINTFP at 1.25 A through 5 mohm, by its Linux, I2C at 400 kHz.

| | our model | the real chip |
|---|---|---|
| **Writing the configuration clears a latched alarm** | yes, by section 6.3.1.2 of the data sheet | **no.** Nor does another configuration, or a stop and a start. The table of the mask register had it right |
| What does clear it | reading the mask | the same; also the mask written to 0, and the reset bit |
| What leaves it | the limit or the mask written, any other register read, its cause gone | the same |
| The ALERT pin | does what the flag does | the same: low, held, and let go when the mask is read |
| A round at ports and outputs (2116 + 140 us) | 2256 us | 2296 us, 1.8 % more; the sheet allows 10 |
| A round at the input, 5 V and the supplies (332 + 140 us) | 472 us | 481 us, 1.9 % more |
| When the alarm comes | at the end of the shunt's conversion, before the bus's | the same |
| Told to average 16 | the alarm after one conversion all the same | the same: 2.1 ms, while the reading takes 36.7 |
| Which readings alarm | over the limit; equal is none | the same: 600 single conversions, 262 over, 82 equal, none wrong |
| A lower limit written while it stands still | no alarm before the next conversion | the same |
| 6000 readings in a row | never torn | none, though the high byte changed 121 times |
| Our driver | starts it, limits it, tells an alarm once | the same, with both settings |

- **The model is corrected.** The firmware needed no change: it clears an alarm by reading the mask and in no other way.
- **Not covered:** one chip at room temperature, and its currents were the board's own; an overload was made by lowering the limit, not by raising the current.
- **The first run, two minutes earlier, had three points "different":** the one above, and two faults of the program (a rail whose current wanders, and an old alarm taken for a new one, because a write to the configuration does not clear it).
