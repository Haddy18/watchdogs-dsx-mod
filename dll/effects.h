#ifndef WDL_EFFECTS_H
#define WDL_EFFECTS_H

#include "pad.h"

void effects_init(void);
void effects_update(const PadState *state, DWORD now);
void effects_toggle_vehicle(void);
void effects_set_vehicle(int on);
void effects_set_live(int on);        /* 0 = menu or loading: no effects */
void effects_set_car_moving(int on);  /* 1 moving, 0 standing, -1 unknown */
void effects_set_shot_gap(int gap_ms); /* ms since the last shot of the game, -1 none */
void effects_shot_fired(void);          /* one bullet left the gun: kick now */
void effects_clear(void);
int  effects_vehicle(void);

#endif
