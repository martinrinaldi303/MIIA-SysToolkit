#!/usr/bin/env python3
"""Copia forense de un disco o partición a un archivo de imagen (raw), con hash.

Solo stdlib. Lee el origen en bloques; un bloque que no se puede leer se reintenta por
sectores, y cada sector ilegible se escribe como ceros y se anota en el registro (igual
que conv=noerror,sync). Nunca sobreescribe: los archivos de salida se crean con O_EXCL.
Contrato de salida (ADR 0003): 0 ok, 1 error, 2 argumentos, 4 privilegios, 5 no soportado.
"""

import datetime
import hashlib
import os
import re
import stat
import sys

CHUNK = 4 * 1024 * 1024
SECTOR = 512
DEVICE_RE = re.compile(r"^/dev/(sd[a-z]{1,2}[0-9]{0,3}|vd[a-z]{1,2}[0-9]{0,3}|xvd[a-z]{1,2}[0-9]{0,3}|hd[a-z][0-9]{0,3}"
                       r"|nvme[0-9]{1,2}n[0-9]{1,2}(p[0-9]{1,3})?|mmcblk[0-9]{1,2}(p[0-9]{1,3})?)$")
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
FAT_LIMIT = 4 * 1024 ** 3 - 1


def die(code, msg):
    print(f"[MIIA] {msg}", file=sys.stderr)
    sys.exit(code)


def miia_require_root():
    if os.geteuid() != 0:
        die(4, "esta herramienta requiere privilegios de root")


def parse(argv):
    if argv[:1] == ["--"]:
        argv = argv[1:]
    opts = {}
    while argv:
        if argv[0] not in ("--device", "--destination", "--name") or len(argv) < 2:
            die(2, "argumento desconocido o sin valor")
        opts[argv[0][2:]] = argv[1]
        argv = argv[2:]
    for key in ("device", "destination", "name"):
        if key not in opts:
            die(2, f"falta --{key}")
    return opts


def base_disks(name):
    """Discos físicos debajo de un dispositivo de /sys/class/block (atraviesa dm y particiones)."""
    slaves = f"/sys/class/block/{name}/slaves"
    if os.path.isdir(slaves) and os.listdir(slaves):
        out = set()
        for s in os.listdir(slaves):
            out |= base_disks(s)
        return out
    if os.path.exists(f"/sys/class/block/{name}/partition"):
        name = os.path.basename(os.path.dirname(os.path.realpath(f"/sys/class/block/{name}")))
    return {name}


def mount_of(path):
    """(dispositivo, punto, tipo) del montaje que contiene la ruta, según /proc/mounts."""
    real = os.path.realpath(path)
    best = None
    with open("/proc/mounts", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            src, mnt, fstype = line.split()[:3]
            mnt = mnt.replace("\\040", " ")
            if real == mnt or real.startswith(mnt.rstrip("/") + "/"):
                if best is None or len(mnt) >= len(best[1]):
                    best = (src, mnt, fstype)
    return best


def parent_disk(name):
    """Disco al que pertenece una partición, o None si no es una partición."""
    if os.path.exists(f"/sys/class/block/{name}/partition"):
        return os.path.basename(os.path.dirname(os.path.realpath(f"/sys/class/block/{name}")))
    return None


def leaves(name):
    """Particiones o discos debajo de un dispositivo: atraviesa device-mapper sin subir al disco."""
    slaves = f"/sys/class/block/{name}/slaves"
    if os.path.isdir(slaves) and os.listdir(slaves):
        out = set()
        for s in os.listdir(slaves):
            out |= leaves(s)
        return out
    return {name}


def overlaps(a, b, parent):
    """Si algún dispositivo de `a` comparte datos con alguno de `b`: es el mismo, o uno es
    partición del otro. Dos particiones distintas del mismo disco no se pisan."""
    return any(x == y or parent(x) == y or parent(y) == x for x in a for y in b)


def mounted_rw(src_leaves, parent=parent_disk):
    """Montajes con escritura que tocan lo que se va a copiar (según /proc/mounts). Copiar una
    partición no se frena porque otra del mismo disco esté montada (VM, 2026-12-10)."""
    found = []
    with open("/proc/mounts", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            fields = line.split()
            src, mnt, opts = fields[0], fields[1], fields[3].split(",")
            if not src.startswith("/dev/") or "rw" not in opts:
                continue
            try:
                name = os.path.basename(os.path.realpath(src))
            except OSError:
                continue
            if overlaps(leaves(name), src_leaves, parent):
                found.append(f"{src} en {mnt.replace(chr(92) + '040', ' ')}")
    return found


def sysfs(name, attr):
    try:
        with open(f"/sys/class/block/{name}/device/{attr}", encoding="utf-8", errors="replace") as fh:
            return " ".join(fh.read().split())
    except OSError:
        return "?"


def main():
    opts = parse(sys.argv[1:])
    device, dest, name = opts["device"], opts["destination"], opts["name"]
    try:
        is_block = stat.S_ISBLK(os.stat(device).st_mode)
    except OSError:  # se desenchufó entre la validación de MIIA y acá
        is_block = False
    if not DEVICE_RE.match(device) or not is_block:
        die(2, "dispositivo inválido o inexistente")
    if not dest.startswith("/") or not os.path.isdir(dest):
        die(2, "el destino debe ser una carpeta existente")
    if not NAME_RE.match(name):
        die(2, "nombre inválido (letras, números, - y _)")
    miia_require_root()

    dev_name = os.path.basename(os.path.realpath(device))
    src_disks = base_disks(dev_name)
    # Con el origen montado con escritura la imagen sale inconsistente y deja de ser
    # evidencia: se exige desmontarlo o montarlo en solo lectura (auditoría 2026-12-10).
    busy = mounted_rw(leaves(dev_name))
    if busy:
        die(5, "el origen está montado con escritura (" + "; ".join(busy[:3]) + "): desmontalo o montalo en solo lectura")
    mount = mount_of(dest)
    if mount is None or not mount[0].startswith("/dev/"):
        die(2, "el destino no está en un disco montado (¿está en RAM?)")
    dst_disks = base_disks(os.path.basename(os.path.realpath(mount[0])))
    if src_disks & dst_disks:
        die(2, f"el destino está en el mismo disco que se va a copiar ({', '.join(sorted(src_disks & dst_disks))})")

    with open(device, "rb", buffering=0) as src:
        size = src.seek(0, os.SEEK_END)
        src.seek(0)
        free = os.statvfs(dest)
        if free.f_bavail * free.f_frsize < size + 16 * 1024 * 1024:
            die(5, f"no hay espacio en el destino: hacen falta {size} bytes")
        if mount[2] in ("vfat", "msdos") and size > FAT_LIMIT:
            die(5, "el destino es FAT32 y la imagen supera 4 GB: usá exFAT, NTFS o ext4")

        img_path = os.path.join(dest, name + ".img")
        # Se escribe como .img.partial y se renombra solo si la verificación coincide:
        # una copia cortada nunca queda con el nombre de una completa.
        partial_path = img_path + ".partial"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        if os.path.lexists(img_path):
            die(2, f"ya existe una imagen llamada {name} en el destino: elegí otro nombre")
        try:
            img_fd = os.open(partial_path, flags, 0o644)
            log_fd = os.open(os.path.join(dest, name + ".log"), flags, 0o644)
            sum_fd = os.open(img_path + ".sha256", flags, 0o644)
        except FileExistsError:
            die(2, f"ya existe una imagen llamada {name} en el destino: elegí otro nombre")

        start = datetime.datetime.now(datetime.timezone.utc)
        log = os.fdopen(log_fd, "w", encoding="utf-8")
        log.write(f"origen: {device}\nmodelo: {sysfs(sorted(src_disks)[0], 'model')}\n"
                  f"serie: {sysfs(sorted(src_disks)[0], 'serial')}\ntamaño: {size} bytes\n"
                  f"destino: {img_path} ({mount[0]}, {mount[2]})\ninicio UTC: {start.isoformat(timespec='seconds')}\n")
        print(f"Copiando {device} ({size} bytes) a {img_path}")

        digest = hashlib.sha256()
        bad = []
        done = 0
        next_report = 0
        with os.fdopen(img_fd, "wb") as img:
            while done < size:
                want = min(CHUNK, size - done)
                try:
                    src.seek(done)
                    data = src.read(want)
                    if len(data) != want:
                        raise OSError("lectura corta")
                except OSError:
                    parts = []
                    for off in range(done, done + want, SECTOR):
                        n = min(SECTOR, done + want - off)
                        try:
                            src.seek(off)
                            piece = src.read(n)
                            if len(piece) != n:
                                raise OSError("lectura corta")
                        except OSError:
                            piece = bytes(n)
                            bad.append(off // SECTOR)
                        parts.append(piece)
                    data = b"".join(parts)
                img.write(data)
                digest.update(data)
                done += want
                if done * 10 >= next_report * size:
                    print(f"  {done * 100 // size}%  ({done // 1000000} MB)", flush=True)
                    next_report += 1
            img.flush()
            os.fsync(img.fileno())

        source_hash = digest.hexdigest()
        print("Verificando la imagen escrita…", flush=True)
        check = hashlib.sha256()
        with open(partial_path, "rb") as fh:
            for block in iter(lambda: fh.read(CHUNK), b""):
                check.update(block)
        verified = check.hexdigest() == source_hash
        if verified and not os.path.lexists(img_path):
            os.rename(partial_path, img_path)
        else:
            verified = False
        end = datetime.datetime.now(datetime.timezone.utc)

        with os.fdopen(sum_fd, "w", encoding="utf-8") as fh:
            fh.write(f"{source_hash}  {name}.img\n")
        log.write(f"fin UTC: {end.isoformat(timespec='seconds')}\nsha256 (origen leído): {source_hash}\n"
                  f"verificación de la imagen: {'coincide' if verified else 'NO COINCIDE'}\n"
                  f"sectores ilegibles (escritos como ceros): {len(bad)}\n")
        for s in bad[:10000]:
            log.write(f"  sector {s}\n")
        log.close()

    print(f"sha256: {source_hash}")
    print(f"verificación: {'la imagen coincide con lo leído' if verified else 'LA IMAGEN NO COINCIDE'}")
    print(f"sectores ilegibles: {len(bad)}" + (" (anotados en el .log)" if bad else ""))
    if verified:
        print(f"archivos: {name}.img, {name}.img.sha256 y {name}.log en {dest}")
    else:
        print(f"la copia quedó como {name}.img.partial (no verificada) en {dest}")
    sys.exit(0 if verified else 1)


if __name__ == "__main__":
    main()
