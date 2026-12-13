#!/usr/bin/env bash
. "$(dirname "$0")/../../_lib/common.sh"
if [ "${1:-}" = "--" ]; then shift; fi
# Instala un entorno gráfico (XFCE, KDE, GNOME, MATE o LXQt) en la sesión live o en un
# Linux instalado (chroot), con paquetes de Internet o guardados en el USB. También baja
# los paquetes al USB para usarlos sin red (ADR 0013).
#
# --dry-run (solo pruebas, no está en el manifiesto) muestra el plan sin cambiar nada;
# --os-release solo se acepta junto con --dry-run.

desktop="" target="live" root="" source="auto" action="instalar" dry_run="" os_release=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --desktop) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --desktop"; desktop="$2"; shift 2 ;;
        --target) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --target"; target="$2"; shift 2 ;;
        --root) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --root"; root="$2"; shift 2 ;;
        --source) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --source"; source="$2"; shift 2 ;;
        --action) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --action"; action="$2"; shift 2 ;;
        --os-release) [ "$#" -ge 2 ] || miia_die 2 "falta el valor de --os-release"; os_release="$2"; shift 2 ;;
        --dry-run) dry_run=1; shift ;;
        *) miia_die 2 "argumento desconocido" ;;
    esac
done
case "$desktop" in xfce|kde|gnome|mate|lxqt) ;; *) miia_die 2 "--desktop debe ser xfce, kde, gnome, mate o lxqt" ;; esac
case "$target" in live|disco) ;; *) miia_die 2 "--target debe ser live o disco" ;; esac
case "$source" in auto|usb|internet) ;; *) miia_die 2 "--source debe ser auto, usb o internet" ;; esac
case "$action" in instalar|descargar) ;; *) miia_die 2 "--action debe ser instalar o descargar" ;; esac
[ -z "$os_release" ] || [ -n "$dry_run" ] || miia_die 2 "--os-release solo vale con --dry-run"

if [ "$target" = disco ]; then
    [ "$action" = instalar ] || miia_die 2 "descargar baja los paquetes del live que está corriendo: usá --target live"
    [[ "$root" == /* ]] || miia_die 2 "--root debe ser la raíz montada del Linux instalado, p. ej. /mnt/sistema"
    [ "$root" != / ] || miia_die 2 "--root es otro sistema montado, no el live"
    root="${root%/}"
    if [ -z "$dry_run" ]; then
        [ -d "$root/etc" ] && [ -d "$root/usr" ] || miia_die 2 "$root no parece la raíz de un Linux (falta etc/ o usr/)"
        findmnt -rn -M "$root" >/dev/null 2>&1 || miia_die 2 "$root no es un punto de montaje"
        case ",$(findmnt -rn -M "$root" -o OPTIONS 2>/dev/null)," in
            *,ro,*) miia_die 2 "$root está montado en solo lectura: montalo con escritura" ;;
        esac
    fi
    sysroot="$root"
else
    [ -z "$root" ] || miia_die 2 "--root solo se usa con --target disco"
    sysroot=""
fi

# os-release se lee como texto: nunca se ejecuta (viene de un disco que puede no ser confiable).
osr="${os_release:-$sysroot/etc/os-release}"
if [ -z "$os_release" ] && [ -L "$osr" ]; then
    link="$(readlink "$osr")"
    case "$link" in /*) osr="$sysroot$link" ;; *) osr="$sysroot/etc/$link" ;; esac
fi
[ -r "$osr" ] || miia_die 5 "no se puede leer os-release del sistema"
os_field() { sed -n "s/^$1=//p" "$osr" | head -n 1 | tr -d "\"'"; }
id="$(os_field ID)"; id_like="$(os_field ID_LIKE)"
version_id="$(os_field VERSION_ID)"; codename="$(os_field VERSION_CODENAME)"
[[ "$id" =~ ^[a-z0-9._-]{1,40}$ ]] || miia_die 5 "os-release sin un ID válido"

case " $id $id_like " in
    *" kali "*) family=kali ;;
    *" ubuntu "*) family=ubuntu ;;
    *" debian "*) family=debian ;;
    *" fedora "*) family=fedora ;;
    *" arch "*) family=arch ;;
    *) miia_die 5 "distribución no soportada para instalar escritorios: $id" ;;
esac

# Clave de la carpeta de paquetes del USB: las rolling (Arch, Kali) no llevan versión.
if [ "$family" = arch ] || [ "$codename" = kali-rolling ] || [ -z "$version_id" ]; then
    key="$id"
else
    key="$id-$version_id"
fi
[[ "$key" =~ ^[a-z0-9._-]{1,60}$ ]] || miia_die 5 "versión de la distribución inválida"

# Sesión de cada escritorio en /usr/share/{xsessions,wayland-sessions}, en orden de
# preferencia (X11 primero: anda en más equipos y en VirtualBox).
case "$desktop" in
    xfce) sessions=(xfce) ;;
    kde) sessions=(plasmax11 plasma) ;;
    gnome) sessions=(gnome-xorg gnome) ;;
    mate) sessions=(mate) ;;
    lxqt) sessions=(lxqt) ;;
esac

dm="" start=""
case "$family:$desktop" in
    arch:xfce) pkgs=(xfce4 xfce4-goodies lightdm lightdm-gtk-greeter xorg-server xorg-xinit); dm=lightdm; start=startxfce4 ;;
    arch:mate) pkgs=(mate mate-extra lightdm lightdm-gtk-greeter xorg-server xorg-xinit); dm=lightdm; start=mate-session ;;
    arch:lxqt) pkgs=(lxqt breeze-icons sddm xorg-server xorg-xinit); dm=sddm; start=startlxqt ;;
    arch:kde) pkgs=(plasma-meta konsole dolphin sddm); dm=sddm ;;
    arch:gnome) pkgs=(gnome); dm=gdm ;;
    kali:lxqt) pkgs=(task-lxqt-desktop); dm=sddm ;;
    kali:*) pkgs=("kali-desktop-$desktop") ;;
    debian:*) pkgs=("task-$desktop-desktop") ;;
    ubuntu:xfce) pkgs=(xubuntu-desktop); dm=lightdm ;;
    ubuntu:kde) pkgs=(kubuntu-desktop); dm=sddm ;;
    ubuntu:gnome) pkgs=(ubuntu-desktop); dm=gdm3 ;;
    ubuntu:mate) pkgs=(ubuntu-mate-desktop); dm=lightdm ;;
    ubuntu:lxqt) pkgs=(lubuntu-desktop); dm=sddm ;;
    fedora:xfce) pkgs=(@xfce-desktop-environment); dm=lightdm ;;
    fedora:kde) pkgs=(@kde-desktop-environment); dm=sddm ;;
    fedora:gnome) pkgs=(@workstation-product-environment); dm=gdm ;;
    fedora:mate) pkgs=(@mate-desktop-environment); dm=lightdm ;;
    fedora:lxqt) pkgs=(@lxqt-desktop-environment); dm=sddm ;;
esac
if [ -z "$dm" ]; then
    case "$desktop" in xfce|mate) dm=lightdm ;; kde|lxqt) dm=sddm ;; gnome) dm=gdm3 ;; esac
fi
pkg_list="$(IFS=" "; printf "%s" "${pkgs[*]}")"
case "$family" in arch) pm=pacman ;; fedora) pm=dnf ;; *) pm=apt-get ;; esac
case "$desktop" in kde|gnome) need_mb=4500 ;; *) need_mb=2000 ;; esac

# Carpeta MIIA de la unidad: runtime/tools/system/desktop_install/../../../.. (sin variables
# de entorno, que sudo limpia). Fuera del bundle no hay paquetes guardados. MIIA corre las
# herramientas desde una copia verificada en RAM y deja en MIIA/unidad dónde está la real:
# sin eso, la descarga quedaba en la copia y se borraba al terminar (2026-12-10, Arch).
miia_dir="$(cd "$(dirname "$0")/../../../.." && pwd)"
if [ -f "$miia_dir/unidad" ]; then
    real="$(head -n 1 "$miia_dir/unidad")"
    [[ "$real" == /* ]] && [ -d "$real/runtime/tools" ] || miia_die 1 "no se encontró la carpeta MIIA de la unidad"
    miia_dir="$real"
fi
if [ -d "$miia_dir/runtime/tools" ]; then
    pkgdir="$miia_dir/packages/$key/$desktop"
else
    pkgdir=""
fi
usb_ok=""
[ -n "$pkgdir" ] && [ -f "$pkgdir/SHA256SUMS" ] && usb_ok=1

if [ "$action" = instalar ]; then
    case "$source" in
        auto) if [ -n "$usb_ok" ]; then source=usb; else source=internet; fi ;;
        usb) [ -n "$usb_ok" ] || miia_die 5 "no hay paquetes de $desktop para $key en el USB: bajalos antes (acción descargar) desde un live de la misma distro con Internet" ;;
    esac
else
    [ "$source" != usb ] || miia_die 2 "descargar necesita Internet: --source auto o internet"
    source=internet
    [ -n "$pkgdir" ] || miia_die 5 "no se encontró la carpeta MIIA de la unidad para guardar los paquetes"
fi

dm_active=""
if [ "$target" = live ] && [ -z "$dry_run" ] && command -v systemctl >/dev/null 2>&1; then
    systemctl is-active --quiet display-manager.service 2>/dev/null && dm_active=1
fi

miia_section "Plan"
echo "  acción: $action"
echo "  escritorio: $desktop"
echo "  destino: $target${root:+ ($root)}"
echo "  sistema: $id${version_id:+ $version_id} (familia $family, gestor $pm)"
echo "  paquetes: $pkg_list"
echo "  origen: $source"
[ -z "$pkgdir" ] || echo "  carpeta del USB: $pkgdir"
echo "  espacio estimado: $need_mb MB"
if [ -n "$dry_run" ]; then
    echo "  (simulación: no se cambió nada)"
    exit 0
fi

miia_require_root
miia_require "$pm" sha256sum findmnt df
if [ "$target" = live ] && [ "$action" = instalar ] && [ -z "$dm_active" ] && [ "$family" = arch ]; then
    case "$desktop" in
        kde|gnome) miia_die 5 "en el live de Arch (solo root, sin pantalla de inicio) usá XFCE, MATE o LXQt: KDE y GNOME no corren como root y necesitan más RAM" ;;
    esac
fi

if [ "$source" = internet ] && ! miia_has_route; then
    miia_die 1 "hace falta Internet y este equipo no tiene salida (no hay puerta de enlace): revisá el cable y la IP. No se cambió nada."
fi

mem_avail_mb() { awk '/^MemAvailable:/ {print int($2/1024)}' /proc/meminfo; }
free_mb() { df -Pm "$1" | awk 'NR==2 {print $4}'; }

# --- Espacio ---
if [ "$action" = descargar ]; then
    mkdir -p "$(dirname "$pkgdir")"
    [ -w "$(dirname "$pkgdir")" ] || miia_die 1 "no se puede escribir en $(dirname "$pkgdir")"
    [ "$(free_mb "$(dirname "$pkgdir")")" -ge "$need_mb" ] || miia_die 1 "no hay $need_mb MB libres en el USB"
    if [ "$pm" = pacman ]; then  # se baja primero a RAM (ver abajo)
        [ "$(mem_avail_mb)" -ge "$need_mb" ] || miia_die 1 "hacen falta $need_mb MB de RAM libres para bajar los paquetes"
    fi
elif [ "$target" = live ]; then
    if [ "$(free_mb /)" -lt "$need_mb" ] && findmnt -rn -M /run/archiso/cowspace >/dev/null 2>&1; then
        total_mb="$(awk '/^MemTotal:/ {print int($2/1024)}' /proc/meminfo)"
        echo "Agrando el espacio de escritura del live de Arch (cowspace) a $((total_mb * 3 / 4)) MB de RAM"
        mount -o remount,size="$((total_mb * 3 / 4))M" /run/archiso/cowspace
    fi
    [ "$(free_mb /)" -ge "$need_mb" ] || miia_die 1 "no hay $need_mb MB libres en el live (hay $(free_mb /) MB)"
    [ "$(mem_avail_mb)" -ge "$need_mb" ] || miia_die 1 "en el live todo queda en RAM: hacen falta $need_mb MB libres y hay $(mem_avail_mb) MB"
else
    [ "$(free_mb "$root")" -ge "$need_mb" ] || miia_die 1 "no hay $need_mb MB libres en $root"
fi

log="$(mktemp /tmp/miia-escritorio.XXXXXX.log)"
mounts=() created=()
cleanup() {
    local i
    for ((i = ${#mounts[@]} - 1; i >= 0; i--)); do
        umount "${mounts[i]}" 2>/dev/null || umount -l "${mounts[i]}" 2>/dev/null || true
    done
    for ((i = ${#created[@]} - 1; i >= 0; i--)); do
        if [ -d "${created[i]}" ]; then rmdir "${created[i]}" 2>/dev/null || true; else rm -f "${created[i]}"; fi
    done
}
trap cleanup EXIT
bind() { mount --bind "$1" "$2"; mounts+=("$2"); }

# Corre el gestor de paquetes en el live o dentro del sistema del disco, y guarda la
# salida completa en el registro (la de MIIA es acotada).
in_sys() {
    if [ "$target" = disco ]; then
        chroot "$root" /usr/bin/env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
            HOME=/root LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive "$@" >>"$log" 2>&1
    else
        env DEBIAN_FRONTEND=noninteractive "$@" >>"$log" 2>&1
    fi
}
step() {  # step <mensaje> <comando>...
    local msg="$1"; shift
    echo "- $msg"
    if ! "$@"; then
        echo; echo "Últimas líneas del registro ($log):"
        tail -n 25 "$log" | cut -c1-200
        miia_die 1 "falló: $msg"
    fi
}

if [ "$target" = disco ]; then
    [ -x "$root/usr/bin/$pm" ] || [ -x "$root/bin/$pm" ] || miia_die 5 "el sistema de $root no tiene $pm"
    for d in dev dev/pts proc sys run; do
        [ -d "$root/$d" ] || miia_die 5 "falta $root/$d"
        bind "/$d" "$root/$d"
    done
    if [ "$source" = internet ]; then
        # DNS dentro del chroot. Si resolv.conf del disco apunta a /run, el /run montado es
        # el del live: se crea ahí (RAM) y se borra al terminar.
        rc="$root/etc/resolv.conf"
        if [ -L "$rc" ]; then
            link="$(readlink "$rc")"
            case "$link" in /run/*) hp="$link" ;; ../run/*) hp="/${link#../}" ;; *) hp="" ;; esac
            if [ -n "$hp" ] && [ ! -e "$hp" ]; then
                if [ ! -d "$(dirname "$hp")" ]; then mkdir -p "$(dirname "$hp")"; created+=("$(dirname "$hp")"); fi
                cp /etc/resolv.conf "$hp"; created+=("$hp")
            elif [ -z "$hp" ]; then
                echo "Aviso: no se pudo preparar el DNS del sistema del disco; si falla, usá los paquetes del USB."
            fi
        elif [ -f "$rc" ]; then
            bind /etc/resolv.conf "$rc"
        else
            echo "Aviso: el sistema del disco no tiene /etc/resolv.conf; si falla, usá los paquetes del USB."
        fi
    fi
fi

# --- Paquetes del USB: se verifican contra SHA256SUMS antes de usarlos ---
files=()
if [ "$action" = instalar ] && [ "$source" = usb ]; then
    echo "- Verificando los paquetes del USB ($pkgdir)"
    while read -r _ name; do
        name="${name#\*}"
        [[ "$name" =~ ^[A-Za-z0-9._+~%-]+$ ]] || miia_die 1 "SHA256SUMS tiene un nombre inválido"
        files+=("$name")
    done < "$pkgdir/SHA256SUMS"
    [ "${#files[@]}" -gt 0 ] || miia_die 1 "SHA256SUMS está vacío"
    (cd "$pkgdir" && sha256sum --quiet -c SHA256SUMS) >>"$log" 2>&1 \
        || miia_die 1 "los paquetes del USB no coinciden con SHA256SUMS: no se instalan"
    if [ "$target" = disco ]; then
        inner=/run/miia-paquetes
        # $root/run es el /run del live: la carpeta se crea ahí y se borra al terminar.
        mkdir "$root$inner"; created+=("$inner")
        bind "$pkgdir" "$root$inner"
    else
        inner="$pkgdir"
    fi
    pkgfiles=()
    for f in "${files[@]}"; do
        case "$f" in *.pkg.tar.zst|*.pkg.tar.xz|*.deb|*.rpm) pkgfiles+=("$inner/$f") ;; esac
    done
fi

# --- Descargar al USB ---
if [ "$action" = descargar ]; then
    [ ! -e "$pkgdir" ] || miia_die 2 "ya hay paquetes guardados en $pkgdir; para bajarlos de nuevo, borrá esa carpeta"
    part="$pkgdir.partial"
    mkdir -p "$part"
    echo "Bajando $desktop para $key a $part (se puede retomar si se corta)"
    case "$pm" in
        pacman)
            # Base vacía: pacman baja todas las dependencias. Se baja a RAM porque los nombres
            # con ':' (epoch) no se pueden guardar en exFAT, y se copian con '_'.
            stage="$(mktemp -d /tmp/miia-pacman.XXXXXX)"; mkdir -p "$stage/db" "$stage/pkg"
            # pacman 7 baja con el usuario sin privilegios de DownloadUser (alpm en Arch), que
            # necesita atravesar estas carpetas: mktemp -d las crea 700 y fallaba con
            # "Permission denied" en core.db.part (2026-12-10, Arch).
            chmod 755 "$stage" "$stage/db" "$stage/pkg"
            step "Bajando los paquetes con todas sus dependencias" \
                in_sys pacman -Syw --noconfirm --dbpath "$stage/db" --cachedir "$stage/pkg" "${pkgs[@]}"
            for f in "$stage/pkg"/*.pkg.tar.zst "$stage/pkg"/*.pkg.tar.xz; do
                b="$(basename "$f")"; cp "$f" "$part/${b//:/_}"
            done
            step "Armando el índice del repositorio local" in_sys repo-add -q "$stage/miia.db.tar.gz" "$part"/*.pkg.tar.*
            cp "$stage/miia.db.tar.gz" "$part/miia.db"
            ;;
        apt-get)
            mkdir -p "$part/partial"
            step "Actualizando la lista de paquetes" in_sys apt-get -q update
            step "Bajando los paquetes que le faltan a este live" \
                in_sys apt-get -q -y install --download-only -o Dir::Cache::archives="$part" "${pkgs[@]}"
            rm -f "$part/lock"; rmdir "$part/partial" 2>/dev/null || true
            ;;
        dnf)
            step "Bajando los paquetes que le faltan a este live" \
                in_sys dnf -y install --downloadonly --destdir="$part" "${pkgs[@]}"
            ;;
    esac
    (
        cd "$part"
        list=(*.pkg.tar.* *.deb *.rpm)
        [ ! -e miia.db ] || list+=(miia.db)
        [ "${#list[@]}" -gt 0 ] || miia_die 1 "no se bajó ningún paquete"
        sha256sum -- "${list[@]}" > SHA256SUMS.tmp
        mv SHA256SUMS.tmp SHA256SUMS
    )
    mv "$part" "$pkgdir"
    sync
    miia_section "Listo"
    echo "  $(($(wc -l < "$pkgdir/SHA256SUMS"))) archivos en $pkgdir ($(du -sm "$pkgdir" | cut -f1) MB)"
    echo "  Sirven para $id${version_id:+ $version_id} con el mismo escritorio, sin Internet."
    [ "$pm" = pacman ] || echo "  Se bajó lo que le falta a este live: en un sistema con menos paquetes puede faltar algo."
    exit 0
fi

# --- Instalar ---
case "$pm:$source" in
    pacman:internet)
        step "Actualizando las claves de Arch (archlinux-keyring)" in_sys pacman -Sy --noconfirm --needed archlinux-keyring
        step "Instalando $pkg_list" in_sys pacman -S --noconfirm --needed "${pkgs[@]}"
        ;;
    pacman:usb)
        conf="/run/miia-pacman-$$.conf"
        if [ "$target" = disco ]; then server="file://$inner"; else server="file://$pkgdir"; fi
        # La integridad la da SHA256SUMS (verificado arriba): el repositorio local no está firmado.
        printf '[options]\nArchitecture = auto\nSigLevel = Never\nCacheDir = /tmp/miia-pacman-cache/\n\n[miia]\nServer = %s\n' \
            "$server" > "$conf"; created+=("$conf")
        step "Instalando $pkg_list desde el USB" in_sys pacman --config "$conf" -Sy --noconfirm --needed "${pkgs[@]}"
        ;;
    apt-get:internet)
        step "Actualizando la lista de paquetes" in_sys apt-get -q update
        step "Instalando $pkg_list" in_sys apt-get -q -y install "${pkgs[@]}"
        ;;
    apt-get:usb)
        step "Instalando $pkg_list desde el USB" in_sys apt-get -q -y install "${pkgfiles[@]}"
        ;;
    dnf:internet)
        step "Instalando $pkg_list" in_sys dnf -y install "${pkgs[@]}"
        ;;
    dnf:usb)
        step "Instalando $pkg_list desde el USB" in_sys dnf -y install --disablerepo='*' "${pkgfiles[@]}"
        ;;
esac

if [ "$target" = live ]; then
    # En el live todo está en RAM: se liberan los paquetes bajados.
    case "$pm" in
        pacman) find /var/cache/pacman/pkg /tmp/miia-pacman-cache -maxdepth 1 -type f -name '*.pkg.tar.*' -delete 2>/dev/null || true ;;
        apt-get) apt-get clean >/dev/null 2>&1 || true ;;
        dnf) dnf clean packages >/dev/null 2>&1 || true ;;
    esac
fi

# En el live con pantalla de inicio (Kali: lightdm), el escritorio nuevo queda como sesión
# por defecto: al reiniciarla (MIIA lo ofrece al terminar, ADR 0019) entra a ese. Es un
# archivo aparte, en RAM como todo el live; solo lightdm y sddm.
default_dm=""
set_default_session() {
    local link dm_name s f found=""
    [ -L /etc/systemd/system/display-manager.service ] || return 0
    link="$(readlink /etc/systemd/system/display-manager.service)"
    dm_name="$(basename "$link" .service)"
    for s in "${sessions[@]}"; do
        for f in "/usr/share/xsessions/$s.desktop" "/usr/share/wayland-sessions/$s.desktop"; do
            if [ -f "$f" ]; then found="$s"; break 2; fi
        done
    done
    if [ -z "$found" ]; then
        echo "  Aviso: no encontré la sesión de $desktop en /usr/share/xsessions: elegila a mano al iniciar sesión."
        return 0
    fi
    case "$dm_name" in
        lightdm)
            mkdir -p /etc/lightdm/lightdm.conf.d
            printf '[Seat:*]\nuser-session=%s\nautologin-session=%s\n' "$found" "$found" \
                > /etc/lightdm/lightdm.conf.d/90-miia-escritorio.conf ;;
        sddm)
            mkdir -p /etc/sddm.conf.d
            printf '[Autologin]\nSession=%s.desktop\n' "$found" > /etc/sddm.conf.d/90-miia-escritorio.conf ;;
        *) return 0 ;;
    esac
    default_dm="$dm_name"
}

miia_section "Listo"
[ "$target" != live ] || set_default_session
if [ "$target" = disco ]; then
    unit=""
    for u in "$root/usr/lib/systemd/system/$dm.service" "$root/lib/systemd/system/$dm.service"; do
        [ -e "$u" ] && unit=1
    done
    if [ -n "$unit" ] && command -v systemctl >/dev/null 2>&1; then
        systemctl --root="$root" enable "$dm.service" >>"$log" 2>&1 || echo "  Aviso: no se pudo habilitar $dm"
        systemctl --root="$root" set-default graphical.target >>"$log" 2>&1 || true
        echo "  $desktop quedó instalado en $root, con la pantalla de inicio $dm. Arranca al reiniciar en ese sistema."
    else
        echo "  $desktop quedó instalado en $root. No se encontró $dm: habilitá una pantalla de inicio en ese sistema."
    fi
elif [ -n "$default_dm" ]; then
    echo "  $desktop quedó instalado en este live (en RAM: se pierde al reiniciar)"
    echo "  y es el escritorio por defecto de $default_dm. Para que aparezca hay que reiniciar"
    echo "  la pantalla de inicio: MIIA te lo ofrece ahora."
elif [ -n "$dm_active" ]; then
    echo "  $desktop quedó instalado en este live (en RAM: se pierde al reiniciar)."
    echo "  Cerrá la sesión y elegí $desktop en la pantalla de inicio."
elif [ -n "$start" ]; then
    echo "  $desktop quedó instalado en este live (en RAM: se pierde al reiniciar)."
    echo "  Para abrirlo: MIIA te lo ofrece ahora, o salí (salir) y escribí:  startx /usr/bin/$start"
else
    echo "  $desktop quedó instalado en este live (en RAM: se pierde al reiniciar)."
    echo "  Para abrirlo, salí de MIIA (salir) y escribí:  systemctl start $dm"
fi
echo "  Registro completo: $log"
