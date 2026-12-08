# Uso y prueba en las ISO (Fase 2)

## 1. Armar el bundle en la unidad

En Windows, desde la raíz del repo:

```powershell
python deploy/build_bundle.py D:\MIIA
```

Crea `D:\MIIA\miia.sh`, `D:\MIIA\runtime\` y `D:\MIIA\config\miia.example.toml`. No toca `ventoy.json`, las ISO ni otras carpetas. Los informes y la auditoría se escriben después en `D:\MIIA\data\`.

## 2. Arrancar MIIA dentro de una ISO

1. Arrancá la ISO desde Ventoy y abrí una terminal.
2. Ubicá la partición de Ventoy. En la mayoría de los escritorios aparece montada en el administrador de archivos; en la terminal la encontrás con:
   ```sh
   findmnt -rn -S LABEL=Ventoy -o TARGET
   ```
   Si no está montada o aparece "busy", seguí la secuencia de `docs/ventoy-integration.md`: montá el dispositivo `/dev/mapper/...` que devuelva `blkid -t LABEL=Ventoy -o device` (en Arch con Ventoy 1.1.17 es `/dev/mapper/sda1`).
3. Ejecutá el lanzador, siempre con `sh` (exFAT no guarda permisos de ejecución):
   ```sh
   sh /ruta/del/montaje/MIIA/miia.sh
   ```

Opciones útiles: `--detect` (entorno en JSON), `--list-tools`, `--capture-fixture DIR`, `--no-color`.

## 3. Checklist del criterio de salida de la Fase 2

Para cada una de **Kali 2026.3, Ubuntu 26.04 y Clonezilla 3.3.3**:

- [ ] `sh .../MIIA/miia.sh --detect` muestra el adaptador esperado (`debian_live`, `casper`, `debian_live`) y `boot.ventoy: true`.
- [ ] `sh .../MIIA/miia.sh --list-tools` coincide con `docs/compatibility-matrix.md` (por ejemplo, `storage.smart_health` como `missing_deps` en Ubuntu).
- [ ] En la TUI: "quiero diagnosticar el almacenamiento" → plan con `storage.block_devices` (automático) y `storage.smart_health` (pide confirmación y el disco).
- [ ] Ejecutar cada herramienta disponible desde `/experto` y anotar cualquier status distinto de `ok`.
- [ ] `/informe` genera `.md` y `.json` en `MIIA/data/reports/`, y las MAC aparecen redactadas.
- [ ] El banner dice "Memoria persistente: disponible" y `/persistencia` muestra la sesión actual con sus pasos. Anotar la versión de SQLite en `compatibility-matrix.md`. Si dice "temporal" o "no disponible", anotar el motivo que muestra.
- [ ] Después de probar una ISO, arrancar otra: `/persistencia` tiene que listar la sesión anterior (otra distro) como `closed`.
- [ ] Memoria entre distros (Fase 3): en la primera ISO, pedir "quiero diagnosticar el almacenamiento", después `/memoria solucion N` y `/memoria funciono S`. En la segunda ISO, hacer el mismo pedido: MIIA tiene que ofrecer la experiencia anterior con la solución verificada, y `/memoria conocimiento` tiene que mostrarla como `[validado]`.
- [ ] Capturar los archivos de detección reales para reemplazar los fixtures sintéticos:
  ```sh
  sh .../MIIA/miia.sh --capture-fixture /tmp/fixture-kali
  cp -r /tmp/fixture-kali .../MIIA/data/
  ```

Traé de vuelta los informes `.json` y las capturas: con eso se ajustan los adaptadores y se actualiza la matriz de compatibilidad.

## Prueba en una VM de VirtualBox (sin tocar la unidad)

Método usado el 2026-12-07 con la VM `archilinu`:

1. Arrancar la VM desde la ISO live (cambiando temporalmente el orden con `VBoxManage modifyvm <vm> --boot1 dvd --boot2 disk`, y restaurándolo al final).
2. En el host, servir el bundle y el repo con un servidor HTTP escuchando **solo en 127.0.0.1**. Con NAT, la VM lo alcanza en `10.0.2.2`, sin abrir el firewall de Windows.
3. Escribir en la consola de la VM con `VBoxManage controlvm <vm> keyboardputstring "curl -fsS http://10.0.2.2:PUERTO/vmrun.sh | bash"`. El script corre los tests, `--detect`, `--list-tools`, una sesión guionada de la TUI y `--capture-fixture`, y sube los resultados por `PUT` al mismo servidor.
4. Ver la pantalla con `VBoxManage controlvm <vm> screenshotpng archivo.png`.

Todo corre en `/tmp` (RAM) de la sesión live; el disco de la VM no se monta.

### Memoria compartida entre ISO (Fase 3, 2026-12-08)

Para probar que la base se comparte entre distros sin tocar `D:`:

1. Crear un VDI chico (2 GiB) y particionarlo **como la unidad de Ventoy**: MBR con una partición 1 exFAT. Un exFAT ocupando el disco entero, sin tabla de particiones, no lo monta udisks.
2. Conectarlo a cada VM con un **controlador de almacenamiento USB** (`VBoxManage storagectl <vm> --name USB --add usb`). Si va por SATA, el disco no figura como removible y udisks pide contraseña para montarlo, por ejemplo en Fedora live, que no tiene `sudo -n`.
3. Arrancar una ISO por vez: monta la partición (con `sudo`, o con `udisksctl` reusando el automontaje del escritorio), corre MIIA y desmonta limpio antes de pasar a la siguiente.
4. Desenchufar a mitad de sesión: `VBoxManage storageattach <vm> --storagectl USB --port 0 --device 0 --medium none`, y volver a conectarlo sin `--hotpluggable`, porque esa opción no se puede cambiar con la VM encendida.
5. Al terminar, quitar el controlador USB, restaurar el orden de arranque y borrar el VDI (`closemedium disk ... --delete`).

Las VM corren sin ventana (`--type headless`) para ahorrar RAM. Ubuntu 26.04 desktop no llegó a arrancar así en este host (bloqueos de CPU en el guest), ver `compatibility-matrix.md`.

## Limitaciones conocidas del MVP

- La memoria registra hechos (`observed`) y lo que el usuario confirma. Sin IA no hay diagnósticos `proposed` ni soluciones sugeridas: las soluciones las anota el usuario con `/memoria solucion`.
- "Usar como referencia" una experiencia anterior, por ahora, solo la muestra. En la Fase 4 se le pasa al modelo como contexto no confiable.

- Sin IA local: la conversación usa palabras clave (`/intenciones` muestra cuáles). La IA llega en la Fase 4.
- Solo herramientas de lectura (R0/R1). Nada modifica el sistema ni los discos.
- Fedora, Tails y Puppy se detectan con heurísticas sin verificar; Rocky boot y HBCD PE no están soportados (ver `compatibility-matrix.md`).
