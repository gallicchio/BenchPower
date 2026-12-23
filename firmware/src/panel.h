/* panel.h: the light beside every connector: green on, red gone off by itself, blue when a supply holds its current, dark off;
 * white and blinking for the one somebody asked to find. The one by the button is the unit's own. */
#pragma once
void panel_task(void);
void panel_find(int outlet);        /* -1: none */
