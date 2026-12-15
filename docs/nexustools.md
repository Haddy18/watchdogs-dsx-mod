# Estado en partida con NexusTools

Watch Dogs 1 no ejecuta Lua durante la partida, así que el mod no puede leer el
estado del juego por su cuenta. **NexusTools** (ScriptHook para Watch Dogs 1)
sí ejecuta scripts Lua en partida con la función `OnUpdate`, que se llama en
cada tick.

## Instalación

1. Instala **NexusTools** 1.1.14 en la carpeta del juego (ya está instalado en
   este PC): su `bin/` en `Watch_Dogsin` y sus mods `tnt_trainer` y
   `tnt_assets` en `Watch_Dogs\data_win64\mods\`.
2. Copia la carpeta `watchdogs_dsx` de `lua/nexustools/` a
   `Watch_Dogs\data_win64\mods\` (ya está copiada).
3. Abre el juego. Pulsa `Insert` para abrir el menú de NexusTools, ve a
   **Mods > watchdogs_dsx** y activa **Enable FileHook Workspace**.
4. Entra en la partida. El script escribe `%LOCALAPPDATA%\watchdogs-state.txt`
   cada ~10 ticks con `loading`, `car`, `speed`, `clock`, `mode`, `cine` y
   `paused`.
5. El mod (`watchdogs_dsx.asi`) lee ese archivo y aplica la puerta de Legion:
   gatillos apagados en menú, pausa y cinemática, y freno solo si el coche se
   mueve.

## Comprobación

Con el juego en la calle, `watchdogs-state.txt` debe cambiar entre `car=0`
(a pie) y `car=1` (en coche). Si no aparece, el script no se está cargando:
revisa el log de NexusTools y que `modconfig.json` tenga
`"luaAutoStart": ["watchdogs_dsx/state.lua"]`.

## Conflicto con `dinput8.dll`

NexusTools y el mod usaban el mismo nombre, `dinput8.dll`, en `bin/`. Ahora
`dinput8.dll` es el de NexusTools y el mod se carga como `watchdogs_dsx.asi`
con el `winmm.dll` (Ultimate ASI Loader) que el juego ya tenía para
`WatchDogsFix.asi`. Los dos pueden estar activos a la vez.

## Si el juego crashea al arrancar con NexusTools

Síntoma: `Watch_Dogs.exe` crashea a los pocos segundos de salir el splash
(0xc000041d, módulo desconocido). El volcado muestra el fallo dentro de
`RTSSHooks64.dll+0x81d90` (RivaTuner Statistics Server / MSI Afterburner). Es
un conflicto conocido de NexusTools con RTSS.

El modo Detours (`UseDetours=1`) no lo arregló. La solución que funciona es no
dejar que RTSS se enganche a este juego: en su perfil
`RivaTuner Statistics Server\Profiles\Watch_Dogs.exe.cfg` poner
`EnableHooking=0` y `EnableOSD=0`. RTSS y Afterburner pueden seguir abiertos;
solo dejan de inyectarse en `Watch_Dogs.exe`. Después hay que reiniciar RTSS y
`RTSSHooksLoader64`.

## Quitar el splash y la interfaz de NexusTools

- Ventana de configuración previa (prelaunch): en
  `%APPDATA%\Troplo\Nexus\settings.json`, `ModLoader_DisablePrelaunchWindow: true`.
- Pantalla de carga `NomadSplash` y overlay dentro del juego: en
  `Watch_Dogs\bin\cmdline.ini` (una opción por línea):

  ```
  nosplash
  tnt_headless
  ```

  `nosplash` quita el splash; `tnt_headless` desactiva la interfaz de
  NexusTools en el juego (los mods y scripts siguen cargando).

## Resolución ultrawide

NexusTools hace que el juego use `Documents\My Games\Watch_Dogs\GamerProfile.xml`
(antes usaba el de la subcarpeta con el id de cuenta). Si el perfil nuevo se
crea con 3840x1080, restaurar el bloque `<RenderProfile>` bueno: 5120x1440,
`WindowMode="1"`, `Force16_9="0"`.

## Alternativa sin NexusTools

El mod sigue funcionando sin este script: los gatillos se activan cuando la
ventana del juego tiene el foco y `F10` marca coche/pie.
