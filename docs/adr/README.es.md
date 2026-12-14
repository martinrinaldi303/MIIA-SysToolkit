[English](README.md) · **Español**

# Registro de decisiones de arquitectura (ADR)

Formato: contexto, decisión, consecuencias. Para cambiar una decisión aceptada se escribe un ADR nuevo que la reemplace; no se edita la original.

| ADR | Título | Estado |
|---|---|---|
| [0001](0001-python-stdlib-bash.es.md) | Núcleo Python solo con stdlib (≥ 3.12) + herramientas en Bash | Aceptada |
| [0002](0002-structured-intents.es.md) | El modelo produce intenciones estructuradas, nunca comandos | Aceptada |
| [0003](0003-tool-manifests.es.md) | Herramientas como manifiesto + script invocado por intérprete | Aceptada |
| [0004](0004-risk-levels-policy.es.md) | Niveles de riesgo R0-R4 y confirmación propia de MIIA | Aceptada |
| [0005](0005-ventoy-integration.es.md) | Lanzamiento manual primero; inyección y persistencia después | Aceptada |
| [0006](0006-llama-server-local.es.md) | llama.cpp como `llama-server` local con salida restringida | Aceptada (se verifica en la Fase 4; numeración según 0008) |
| [0007](0007-capability-probing.es.md) | Capacidades por sondeo; los adaptadores solo aportan heurísticas | Aceptada |
| [0008](0008-roadmap-aligned-with-requirements.es.md) | El roadmap sigue las fases del pedido original | Aceptada |
| [0009](0009-sqlite-portable-store.es.md) | SQLite en la unidad, journal de rollback y degradación a memoria temporal | Aceptada |
| [0010](0010-fase4-runtime-ia.es.md) | Runtime de la IA local: release oficial, modelos en la unidad, `/completion` con `json_schema` | Aceptada |
| [0011](0011-ia-explica-resultados.es.md) | La IA explica los resultados (`/explicar`): salida como dato delimitado, respuesta con texto e ids de intenciones, nada se ejecuta | Aceptada |
| [0012](0012-charla-y-conversacion-libre.es.md) | Charla sin modelo (saludos, qué puede y qué no puede hacer) y conversación libre con la IA (`chat` + `reply`), sin ejecutar nada | Aceptada |
| [0013](0013-instalar-entornos-graficos.es.md) | Instalar entornos gráficos en el live o en un Linux instalado, desde Internet o desde paquetes verificados en el USB | Aceptada |
| [0014](0014-firma-del-runtime.es.md) | Runtime firmado con Ed25519, huella al arrancar y herramientas ejecutadas desde una copia verificada en RAM | Aceptada |
| [0015](0015-memoria-cifrada.es.md) | Memoria en un contenedor LUKS de 1 GB que abre cryptsetup; sin contraseña, memoria temporal | Reemplazada por 0017 |
| [0016](0016-gpu-vulkan.es.md) | Asset Vulkan de llama.cpp: GPU si hay libvulkan y una GPU real, si no CPU | Aceptada |
| [0017](0017-se-retira-la-memoria-cifrada.es.md) | Se retira la memoria cifrada: tarda mucho en un USB 2.0 y aporta poco | Aceptada |
| [0018](0018-instalador-de-la-unidad.es.md) | Instalador que deja un USB con Ventoy listo para MIIA, sin reimplementar Ventoy | Aceptada; el punto 1 lo reemplaza el 0024 |
| [0019](0019-abrir-el-escritorio-al-salir.es.md) | Salir con o sin barra; tras instalar un escritorio, MIIA se cierra y lo abre (startx o reinicio de la pantalla de inicio) | Aceptada |
| [0020](0020-montar-y-desmontar.es.md) | Montar (por defecto en solo lectura, sin reproducir el journal) y desmontar sin forzar; montar en el momento cuando una herramienta pide una carpeta | Aceptada |
| [0021](0021-inyeccion-por-comodin-y-carpeta.es.md) | `ventoy.json` con el nombre exacto, un comodín por familia probada y la carpeta `/MIIA-ISO`, para que una ISO nueva no pierda `miia` | Aceptada |
| [0022](0022-openssl-de-respaldo.es.md) | OpenSSL 3 de Debian en la unidad para `llama-server`, usado solo si la distro no lo trae (Ubuntu 26.10 tiene OpenSSL 4) | Aceptada |
| [0023](0023-programas-portables.es.md) | Programas portables en la unidad (ddrescue, ewf-tools, smartctl, PhotoRec, Sleuth Kit, mtr, iperf3, YARA, lshw, tcpdump, nvme-cli, Rizin, binwalk, Volatility 3) desde paquetes oficiales verificados, usados solo si la distro no los trae | Aceptada |
| [0024](0024-instalador-con-ventoy.es.md) | El instalador también instala Ventoy (con su herramienta oficial) en un pendrive, SSD o disco externo USB, desde Windows o Linux | Aceptada |
| [0025](0025-reglas-primero-con-el-modelo-chico.es.md) | Con el modelo del perfil Lite, la tarea la eligen las reglas y la IA contesta lo que no reconocen; cambia una parte del 0010 | Aceptada |
| [0026](0026-asistente-con-ventanas.es.md) | Asistente con ventanas para el instalador (Windows Forms y GTK 3), sin escribir nada; el modo texto queda como alternativa. Cambia los puntos 3 y 6 del 0024 | Aceptada |
| [0027](0027-el-modelo-chico-solo-conversa.es.md) | Con el modelo del perfil Lite, la IA solo conversa: no ve la lista de tareas. Las reglas toleran errores de tipeo, y apagar o reiniciar se puede pedir con otras palabras. Cambia una parte del 0025 | Aceptada |
| [0028](0028-doble-licencia-para-volatility.es.md) | La herramienta que lee resultados de Volatility 3 y su lanzador se ofrecen bajo la GPLv3 o la licencia de Volatility, a elección | Aceptada |
| [0029](0029-herramientas-propias.es.md) | El usuario puede agregar sus scripts con el instalador y la IA los puede elegir; siempre piden autorización. |
| [0030](0030-lanzador-con-icono.es.md) | En Windows el instalador se abre con un `.exe` chico que tiene el ícono de MIIA; el `.cmd` queda como alternativa. |
| [0031](0031-idiomas.es.md) | Español e inglés: MIIA trabaja en español por dentro y se traduce al mostrar; los comandos y pedidos en inglés se entienden siempre. |
| [0032](0032-instalador-en-un-archivo.es.md) | El instalador se baja en un solo archivo (`.exe` o `.sh`), con el zip firmado adentro. |
