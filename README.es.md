[English](README.md) · **Español**

# MIIA SysToolkit

Asistente técnico portátil y **offline** que corre desde un pendrive con Ventoy. Arrancás una distro Linux, escribís `miia` y describís lo que necesitás: «revisá el disco», «no tengo internet», «quiero recuperar archivos». MIIA detecta el equipo, elige entre sus 50 herramientas, te pide autorización, las ejecuta y guarda un informe.

La IA es local y opcional. Sin ella, MIIA funciona con reglas. El programa y el instalador están en español y en inglés (the program and the installer are available in English: `/language en`).

**Descarga y explicación: [toolkit.miiaia.com](https://toolkit.miiaia.com/)** · **English: [toolkit.miiaia.com/en](https://toolkit.miiaia.com/en/)**

> **Estado: versión 0.1.1, beta.** Puede fallar. Qué está probado y qué no, en [docs/estado.md](docs/estado.es.md).

## Qué hace

También podés [sumar tus propios scripts](docs/usage.es.md) y pedírselos igual que a las demás.

50 herramientas para discos, red, análisis forense, recuperación, hardware, seguridad, sistema y administración. Por ejemplo:

- **Discos:** salud SMART y NVMe, espacio, revisión y reparación segura, prueba de superficie.
- **Red:** diagnóstico, latencia, Wi-Fi, equipos conectados, captura de paquetes, IP fija o DHCP.
- **Recuperación:** archivos borrados con PhotoRec, respaldos, copia de discos con sectores dañados.
- **Forense:** copia e imagen E01 con verificación, revisión de un Windows o un Linux apagado.

Recuerda lo hecho en una base guardada en el pendrive, que comparten todas las distros.

## Dónde se probó

Arrancando desde Ventoy, al 2026-12-13:

| Entorno | En VM | En equipo real | Notas |
|---|---|---|---|
| Arch (2026.08.01 y 2026.12.01) | Sí | Sí | La más probada, con y sin IA. |
| Kali 2026.3 | Sí | Sí | Con y sin IA. |
| Fedora 45 Workstation | Sí | Falta | Necesita Ventoy 1.1.19 o posterior. |
| Ubuntu 26.10 | Sí | Falta | |
| Linux Mint 22.3 | Sí | Falta | |
| Clonezilla 3.3.3 | Sí | Falta | Desde la consola. La red se levanta a mano. |
| GParted Live 1.8.1 | Sí | Falta | Sin el comando `miia`: se abre con `miia.sh`. |
| Puppy (TrixiePup64 2606) | Sí | Falta | Sin el comando `miia`. Trae menos programas. |
| Tails 7.11 | En parte | Falta | Probada sin contraseña de administrador. Red activa y herramientas propias, bloqueadas. |
| Hiren's BootCD PE (Windows PE) | No sirve todavía | — | MIIA abre, pero sus herramientas son para Linux. |
| Rocky 10.3 Workstation | No arrancó | Falta | Exige un procesador x86-64-v3, que la VM no ofrece (ISO directa, sin Ventoy). |
| Rocky **boot** | No | No | Es un instalador de red. |

- **Persistencia de Ventoy:** probada en VM con Arch y Kali. Por ahora se configura a mano.
- **Equipo:** x86-64. Para la IA, la RAM libre decide qué modelo se puede usar.
- «Sí» quiere decir que MIIA arranca, detecta el entorno y corre herramientas ahí, no que se hayan probado las 50. El detalle está en la [matriz de compatibilidad](docs/compatibility-matrix.es.md).

## Instalarlo en un pendrive

> **Instalar Ventoy borra todo el disco elegido.** Solo se ofrecen discos USB y siempre se pide confirmación. Si el disco ya tiene Ventoy, MIIA se instala o se actualiza sin borrar nada.

El instalador tiene un asistente con ventanas para Windows y Linux. Para instalarlo:

1. Bajá el instalador para tu sistema desde [la página](https://toolkit.miiaia.com/) y compará su SHA-256 con el publicado.
2. En Windows, abrilo y aceptá el permiso. En Linux, `sh instalar-miia-<versión>.sh`.
3. Elegí el disco, el modelo de IA y las ISO.
4. Arrancá el equipo desde el pendrive, elegí una distro, abrí una terminal y escribí `miia`.

Huella de la firma: `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`. MIIA la muestra al arrancar: si no coincide, no la uses.

## Seguridad

- El modelo **nunca** genera comandos: propone una tarea de una lista cerrada y el núcleo la valida ([ADR 0002](docs/adr/0002-structured-intents.es.md)).
- Cada operación sensible pide autorización. Las destructivas están deshabilitadas por defecto y nunca se le ofrecen a la IA ([ADR 0004](docs/adr/0004-risk-levels-policy.es.md)).
- El programa va firmado y se verifica al arrancar ([ADR 0014](docs/adr/0014-firma-del-runtime.es.md)).
- MIIA no repara, no monta con escritura ni le instala GRUB a su propia unidad.

Para reportar una vulnerabilidad, ver [SECURITY.md](SECURITY.es.md). No abras un issue público. El instalador de Windows todavía no tiene firma: cómo comprobarlo, en la [política de firma de código](CODE-SIGNING.es.md).

## Desarrollo

Solo la biblioteca estándar de Python (3.12 o posterior) y Bash, sin dependencias ni compilación ([ADR 0001](docs/adr/0001-python-stdlib-bash.es.md)).

```sh
python -m unittest discover -s tests -t .
python run_miia.py --list-tools
```

## Documentación

- [Uso](docs/usage.es.md)
- [Estado](docs/estado.es.md): implementado, experimental y planificado.
- [Compatibilidad de las ISO](docs/compatibility-matrix.es.md)
- [Arquitectura](docs/architecture.es.md)
- [Integración con Ventoy](docs/ventoy-integration.es.md)
- [Pruebas en VM](docs/vm-testing.es.md)
- [Decisiones (ADR)](docs/adr/README.es.md)
- [Roadmap](docs/roadmap.es.md) y [pedido original](docs/requirements.es.md)
- [Pendientes](docs/pendientes.es.md)
- [Bitácora](docs/bitacora.es.md): lo hecho por fecha, hallazgos y pendientes.

## Licencia

MIIA SysToolkit es software libre bajo la [GNU General Public License versión 3](LICENSE). Los programas de terceros que acompañan al paquete tienen sus propias licencias: ver [docs/licencias.md](docs/licencias.es.md).
