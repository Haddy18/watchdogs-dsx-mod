# Estado en partida con NexusTools

Watch Dogs 1 no ejecuta Lua durante la partida, así que el mod no puede leer el
estado del juego por su cuenta. **NexusTools** (ScriptHook para Watch Dogs 1)
sí ejecuta scripts Lua en partida con la función `OnUpdate`, que se llama en
cada tick.

## Instalación

1. Instala **NexusTools** desde NexusMods (mod 491) o desde kaverti.com.
2. Copia la carpeta `watchdogs_dsx` de `lua/nexustools/` a
   `Watch_Dogs\data_win64\mods\`.
3. Abre el juego. Pulsa `Insert` para abrir el menú de NexusTools, ve a
   **Mods > watchdogs_dsx** y activa **Enable FileHook Workspace**.
4. Entra en la partida. El script escribe `%LOCALAPPDATA%\watchdogs-state.txt`
   cada ~10 ticks con `loading`, `car`, `speed`, `clock`, `mode`, `cine` y
   `paused`.
5. El mod (`dinput8.dll`) lee ese archivo y aplica la puerta de Legion:
   gatillos apagados en menú, pausa y cinemática, y freno solo si el coche se
   mueve.

## Comprobación

Con el juego en la calle, `watchdogs-state.txt` debe cambiar entre `car=0`
(a pie) y `car=1` (en coche). Si no aparece, el script no se está cargando:
revisa el log de NexusTools y que `modconfig.json` tenga
`"luaAutoStart": ["watchdogs_dsx/state.lua"]`.

## Alternativa sin NexusTools

El mod sigue funcionando sin este script: los gatillos se activan cuando la
ventana del juego tiene el foco y `F10` marca coche/pie.
