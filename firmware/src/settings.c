#include "settings.h"
#include <stddef.h>
#include <string.h>
#include "hal.h"
#include "util.h"

#define MARK 0x42503031                 /* "BP01": count it up when the layout changes */
settings kept;
_Static_assert(sizeof kept <= 256, "one page of the flash");

void settings_defaults(void)
{
    memset(&kept, 0, sizeof kept);
    kept.mark = MARK;
    for (int i = 0; i < 16; i++)
        kept.gain[i] = 1;
}

bool settings_load(void)
{
    hal_kept(&kept, sizeof kept);
    if (kept.mark == MARK && kept.crc == crc32_add(0, &kept, offsetof(settings, crc)))
        return true;
    settings_defaults();
    return false;
}

bool settings_save(void)
{
    settings back;
    kept.crc = crc32_add(0, &kept, offsetof(settings, crc));
    if (!hal_keep(&kept, sizeof kept))
        return false;
    hal_kept(&back, sizeof back);
    return !memcmp(&back, &kept, sizeof kept);
}
