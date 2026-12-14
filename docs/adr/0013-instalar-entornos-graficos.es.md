[English](0013-instalar-entornos-graficos.md) · **Español**

# ADR 0013: Instalar entornos gráficos

## Contexto

Martín pidió (2026-12-10) que MIIA pueda instalar los distintos entornos gráficos en Linux, "como Arch": el live de Arch arranca sin escritorio. Eligió que sirva para la sesión live y para un Linux instalado, y que los paquetes salgan de Internet o del USB. Hasta ahora ninguna herramienta dependía de Internet ni instalaba paquetes.

## Decisión

Herramienta `system.desktop_install` (R3, root), intención `system.desktop_install`.

- **Escritorios:** XFCE, KDE Plasma, GNOME, MATE y LXQt.
- **Paquetes por familia:**
  - Arch (pacman): `xfce4 xfce4-goodies`, `plasma-meta`, `gnome`, `mate mate-extra`, `lxqt`, más Xorg, `xorg-xinit` y la pantalla de inicio.
  - Kali: `kali-desktop-*`; para LXQt, `task-lxqt-desktop`, porque Kali no tiene metapaquete propio.
  - Debian: `task-*-desktop`.
  - Ubuntu y Mint: `xubuntu-desktop`, `kubuntu-desktop`, `ubuntu-desktop`, `ubuntu-mate-desktop`, `lubuntu-desktop`.
  - Fedora (dnf): los grupos de entorno `@*-desktop-environment` y `@workstation-product-environment`.
  - Los nombres de Kali, Debian y Ubuntu se verificaron en sus páginas oficiales; los de Arch y Fedora, todavía no (sus sitios bloquearon la consulta automática).
- **Destino:**
  - `live` instala en la sesión, en RAM, y se pierde al reiniciar. En el live de Arch se agranda el `cowspace` si hace falta, y solo se ofrecen XFCE, MATE y LXQt: corre como root sin pantalla de inicio y se abre con `startx`.
  - `disco` instala dentro de un Linux montado en `/mnt`, `/media` o `/run/media`, con `chroot` y los `/dev`, `/proc`, `/sys` y `/run` del live. Después habilita la pantalla de inicio y `graphical.target`.
- **Origen:**
  - `internet` usa los repositorios oficiales: es la primera herramienta que necesita red, y lo avisa.
  - `usb` usa los paquetes guardados en `MIIA/packages/<distro>/<escritorio>/`. Antes de instalar verifica `SHA256SUMS`, y si algo no coincide no instala.
  - `auto` usa el USB si hay paquetes y, si no, Internet.
- **`descargar`:** baja los paquetes al USB desde un live con Internet, primero en `.partial` y renombrando al terminar. Con pacman baja todas las dependencias, con una base vacía y un índice `repo-add`; los `:` de los nombres se cambian por `_` porque exFAT no los acepta. Con apt y dnf baja solo lo que le falta a ese live.
- **Seguridad:**
  - `os-release`, que puede venir de un disco no confiable, se lee como texto y se valida: nunca se ejecuta.
  - La salida completa queda en `/tmp/miia-escritorio.*.log` y MIIA muestra un resumen.
  - No está disponible en Tails (`supported_environments`).

## Consecuencias

- Es la primera excepción a "nada depende de Internet": se usa solo si el usuario la elige o si no hay paquetes en el USB.
- El repositorio local de pacman no está firmado (`SigLevel = Never`) y los `.deb` y `.rpm` locales tampoco se verifican con GPG. La integridad depende de `SHA256SUMS`, que está en el mismo USB: la misma limitación que el runtime (auditoría §7, firma pendiente).
- Instalar en el live de Arch sin actualizar todo el sistema puede chocar con versiones viejas de la ISO. Se actualiza primero `archlinux-keyring` y se instala con `--needed`.
- Los paquetes de apt y dnf bajados en un live pueden no alcanzar para un sistema instalado con menos paquetes.
- KDE y GNOME en un live necesitan unos 4,5 GB de RAM libre.
- **Sin probar en Linux todavía:** los tests corren el script con `--dry-run` (plan por distro y validación de argumentos). La primera prueba real la hace Martín en su equipo.
