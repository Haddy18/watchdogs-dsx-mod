#ifndef WDL_WEAPON_H
#define WDL_WEAPON_H

/* Read the local player's weapon in the game and report each shot to the
 * effects.  Call often (every loop pass, about every 20 ms). */
void weapon_poll(DWORD now);

#endif
