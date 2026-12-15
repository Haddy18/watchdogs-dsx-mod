# Instalación completa y estado en partida (NexusTools)

Watch Dogs 1 no ejecuta Lua durante la partida, así que el mod no puede leer el
estado del juego por su cuenta. **NexusTools** (ScriptHook para Watch Dogs 1)
sí ejecuta scripts Lua en partida. El mod necesita su script para saber si vas
a pie o en coche, si el juego está en pausa, en un menú o cargando, y a qué
velocidad va el coche.

## Qué hay que instalar

Todo esto es necesario para que los gatillos, la luz y la vibración funcionen
con el estado real del juego:

1. **DSX** (Steam) con **Settings → Networking → Mod system** activado y los
   interruptores de gatillos adaptativos, luces y hápticas/vibración activados.
2. En DSX, un perfil para Watch Dogs con el mando **PS4** o **Xbox**. Los
   perfiles PS5 no valen: el juego no ve ese mando virtual.
3. **NexusTools 1.1.14** instalado en la carpeta del juego (su `bin/` en
   `Watch_Dogs\bin`, con `dinput8.dll` y compañía).
4. El **mod** (los archivos del zip de la release):
   - `watchdogs_dsx.asi`, `dsxhelper.exe` y `watchdogs.ini` en
     `Watch_Dogs\bin`.
   - La carpeta `watchdogs_dsx` (con `modconfig.json` y
     `workspace\watchdogs_dsx\state.lua`) en `Watch_Dogs\data_win64\mods\`.
5. Arranca el juego. No hay que pulsar ninguna tecla ni abrir ningún menú.

## La interfaz de NexusTools queda oculta por defecto

No hace falta abrir la interfaz de NexusTools para que el mod funcione: el
script se carga solo porque `modconfig.json` tiene
`"luaAutoStart": ["watchdogs_dsx/state.lua"]`. El menú dentro del juego solo
se abre si pulsas `Insert`, `Pause` o `Ctrl+\`; si no los pulsas, no se ve.

Para que tampoco salga la ventana de configuración previa (prelaunch) antes
del juego, pon esto en `%APPDATA%\Troplo\Nexus\settings.json`:

```json
"ModLoader_DisablePrelaunchWindow": true
```

El splash de carga se quita con una línea `nosplash` en
`Watch_Dogs\bin\cmdline.ini` (opcional).

**No uses `tnt_headless` en `cmdline.ini`.** En NexusTools 1.1.14 esa opción
desactiva el overlay pero hace crashear NexusTools y el juego (`[rcx+8]` con
`rcx=0` en `TroploNexusTools.ipe`). Con la ventana prelaunch desactivada y sin
pulsar `Insert`, la interfaz ya queda oculta.

## Comprobación

Entra en la partida. El script escribe `%LOCALAPPDATA%\watchdogs-state.txt`
cada 2 ticks con `loading`, `id`, `car`, `speed`, `clock`, `mode`, `cine` y
`paused`:

- `car=0` a pie, `car=1` en coche.
- `speed` es la velocidad real del vehículo (desde `GetVehicleSpeed` con el id
  como texto). Si la llamada fallara, vale `-1` y el mod deja el freno activo
  mientras estés en coche.
- El mod (`watchdogs_dsx.asi`) lee ese archivo y aplica la puerta de Legion:
  gatillos apagados en menú, pausa y cinemática; freno solo si el coche se
  mueve; y si el archivo deja de actualizarse, gatillos apagados.

En el log de NexusTools (`%APPDATA%\Troplo\Nexus\cout.log`) debe salir
`Starting Lua script: watchdogs_dsx/state.lua from mod: watchdogs-dsx state
probe`. Si no sale, revisa que la carpeta esté en
`data_win64\mods\watchdogs_dsx` y que `modconfig.json` tenga
`"luaAutoStart": ["watchdogs_dsx/state.lua"]`.

`%LOCALAPPDATA%\watchdogs-state-debug.txt` guarda lo que contesta cada llamada
a la API del juego.

## Conflicto con `dinput8.dll`

NexusTools y el mod usaban el mismo nombre, `dinput8.dll`, en `bin/`. Ahora
`dinput8.dll` es el de NexusTools y el mod se carga como `watchdogs_dsx.asi`
con el `winmm.dll` (Ultimate ASI Loader) que el juego ya tenía para
`WatchDogsFix.asi`. Los dos pueden estar activos a la vez.

## MSI Afterburner / RivaTuner (RTSS): crash al arrancar

Síntoma: `Watch_Dogs.exe` crashea a los pocos segundos de salir el splash
(0xc000041d, módulo desconocido). El volcado muestra el fallo dentro de
`RTSSHooks64.dll+0x81d90` (RivaTuner Statistics Server / MSI Afterburner). Es
un conflicto conocido de NexusTools con RTSS.

El modo Detours (`UseDetours=1`) no lo arregló, ni el botón "Use Microsoft
Detours API hooking" de RTSS. La solución que funciona es no dejar que RTSS se
enganche a este juego:

1. Cierra el juego.
2. Abre `RivaTuner Statistics Server\Profiles\Watch_Dogs.exe.cfg` (o el perfil
   de `Watch_Dogs.exe` en la interfaz de RTSS).
3. Pon `EnableHooking=0` y `EnableOSD=0`.
4. Reinicia RTSS y `RTSSHooksLoader64` (o reinicia el PC).

RTSS y Afterburner pueden seguir abiertos; simplemente dejan de inyectarse en
`Watch_Dogs.exe`. Sin esto, el juego crashea con NexusTools aunque el mod esté
bien instalado.

## Resolución ultrawide

NexusTools hace que el juego use `Documents\My Games\Watch_Dogs\GamerProfile.xml`
(antes usaba el de la subcarpeta con el id de cuenta). Si el perfil nuevo se
crea con 3840x1080, restaurar el bloque `<RenderProfile>` bueno: 5120x1440,
`WindowMode="1"`, `Force16_9="0"`.

## Alternativa sin NexusTools

El mod sigue funcionando sin este script: los gatillos se activan cuando la
ventana del juego tiene el foco y `F10` marca coche/pie (sin velocidad real,
el freno queda activo mientras estés en coche). Sin NexusTools no hay detección
automática de coche, pausa, menú ni cinemática.
