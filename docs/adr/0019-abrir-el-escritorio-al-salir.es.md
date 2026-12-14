[English](0019-abrir-el-escritorio-al-salir.md) · **Español**

# ADR 0019: Abrir el escritorio recién instalado al salir de MIIA

Estado: **Aceptada**. Sin probar en las ISO: falta verificarlo en Arch y en Kali.

## Contexto

Martín probó MIIA en Kali y en Arch (2026-12-10). En Arch no pudo salir de MIIA y tuvo que apagar el equipo con el botón. Pidió un `/exit` y que, después de instalar un escritorio con `system.desktop_install` (ADR 0013), el entorno se reinicie para que aparezca.

`/salir`, `/exit` y Ctrl+D ya cerraban MIIA, pero solo `/salir` figuraba en la ayuda. `exit` o `salir` sin barra se tomaban como un pedido ("no encontré una tarea"). Es la causa más probable, aunque no está confirmada. En el live de Arch, además, el resultado de la instalación decía "salí de MIIA y escribí `startx …`".

Que aparezca no lo puede hacer la herramienta:

- **Sin pantalla de inicio** (Arch live: root en la consola) hay que correr `startx`. Necesita la terminal, y la herramienta corre con la salida capturada por el ejecutor.
- **Con pantalla de inicio** (Kali: lightdm) hay que reiniciarla. Eso cierra la sesión gráfica, también la terminal donde corre MIIA, en medio de la ejecución.

## Decisión

1. **Salir con o sin barra.** `salir`, `exit`, `quit`, `/salir`, `/exit`, `/quit` y `/q` cierran MIIA (también Ctrl+D). El saludo y `/ayuda` lo dicen. Al salir en una consola de texto, MIIA recuerda que el equipo se apaga con `poweroff`.

2. **La herramienta deja el escritorio nuevo como sesión por defecto.** Al instalar en el live con una pantalla de inicio habilitada (`/etc/systemd/system/display-manager.service`):
   - **lightdm:** escribe `/etc/lightdm/lightdm.conf.d/90-miia-escritorio.conf` con `user-session` y `autologin-session`;
   - **sddm:** escribe `/etc/sddm.conf.d/90-miia-escritorio.conf` con `[Autologin] Session=`;
   - **gdm y otras:** no toca nada, y el resultado dice que se elija el escritorio al iniciar sesión.

   La sesión se busca en `/usr/share/xsessions` y `/usr/share/wayland-sessions`, primero la de X11 (`plasmax11`, `gnome-xorg`). Es un archivo aparte, en la RAM del live: se pierde al reiniciar.

3. **MIIA ofrece abrirlo y lo hace después de cerrarse.** Si la última operación instaló un escritorio en el live con éxito, MIIA pregunta "¿Lo hago ahora? [S/n]". Si la respuesta es sí:
   - termina como siempre: ofrece guardar el informe, detiene la IA y cierra la base;
   - después reemplaza su proceso (`os.execve`, con `PATH` fijo) por uno de estos comandos:
     - **pantalla de inicio habilitada y con el archivo del punto 2:** `systemctl restart display-manager.service`, con `sudo` si MIIA no corre como root (si sudo pide contraseña, la pide en esa terminal). En un escritorio avisa antes que se cierra la sesión con todas sus ventanas;
     - **sin pantalla de inicio y en una consola de texto:** `startx /usr/bin/<sesión>` (`startxfce4`, `mate-session` o `startlxqt`, los que la herramienta instala en Arch);
     - **cualquier otro caso:** no ofrece nada, y vale lo que dice el resultado de la herramienta.

4. **Nada sale de datos no confiables.**
   - El escritorio es el valor del enum que MIIA validó y puso en el `argv` del resultado (`installed_desktop`), no la salida de la herramienta.
   - Las rutas de `systemctl`, `startx` y la sesión salen de `Probe.which` con el `PATH` fijo.
   - Con la firma del runtime sin verificar (ADR 0014) no se ofrece, porque puede correr como root.
   - Queda en la auditoría como evento `handoff`, con el `argv`.

Código: `miia/core/handoff.py`, `App.offer_desktop` en `miia/interface/tui.py` y el final de `miia/__main__.py`. Tests: `tests/test_handoff.py`.

## Alternativas descartadas

- **Reiniciar la pantalla de inicio desde la herramienta** (`systemctl --no-block restart`, o `systemd-run` con demora): la sesión se corta mientras MIIA espera el resultado. Se pierde el registro del paso y no se ofrece guardar el informe.
- **Que la herramienta corra `startx`:** el ejecutor captura la salida y tiene timeout. X quedaría sin terminal y MIIA, bloqueada hasta que se cierre el escritorio.
- **Que el lanzador `miia.sh` lea qué abrir al terminar:** tendría que interpretar un dato escrito por MIIA. Con `execve` desde MIIA, el comando sale de una lista fija en el código.

## Consecuencias

- `system.desktop_install` ahora pregunta el destino (`live` o `disco`); antes era `live` sin preguntar y no había forma de elegir `disco` desde la TUI.
- No verificado:
  - que lightdm de Kali entre con `autologin-session` al escritorio nuevo, en vez de la sesión recordada del usuario;
  - que `startx` como root abra XFCE en el live de Arch;
  - el comportamiento con sddm.

  Hasta probarlo en las ISO, la función figura como experimental en `docs/estado.md`.
- Si el reinicio no entra al escritorio nuevo, queda el camino de antes: cerrar sesión y elegirlo en la pantalla de inicio.
