[English](0007-capability-probing.md) · **Español**

# ADR 0007: Capacidades por sondeo; los adaptadores solo aportan heurísticas

## Contexto
La misma distro varía según la edición (Ubuntu no trae smartmontools; Kali no trae lshw). El requisito es no inferir capacidades por el nombre.

## Decisión
- `EnvironmentContext.capabilities.binaries` se construye con `shutil.which` sobre la unión de las dependencias declaradas en los manifiestos.
- Los adaptadores se eligen por evidencia (`/etc/os-release`, `/proc/cmdline` con `boot=casper`, `boot=live`, `archisobasedir`, `rd.live.image`, presencia de `/dev/mapper/ventoy`) y aportan solo lo que no se puede sondear de forma genérica: cómo detectar el modo live, dónde montar Ventoy, el gestor de paquetes y las limitaciones documentadas.
- Siempre existe un adaptador `generic` de respaldo.
- Las heurísticas de cada adaptador se prueban con fixtures reales (os-release y cmdline capturados de cada ISO).

## Consecuencias
- Una ISO nueva funciona con `generic` sin escribir código.
- Hay que capturar fixtures arrancando cada ISO (Fase 4).
