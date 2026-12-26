/* the firmware's table of monitors, writable: every entry becomes the one chip under test */
#define monitors monitors_as_the_firmware_sees_them
#include "board_tables.h"
#undef monitors
monitor_at monitors[N_MONITOR];
monitor_at *table = monitors;
