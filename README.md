# MIIA SysToolkit

Asistente técnico portátil y **offline** que corre desde una unidad Ventoy: arrancás una distro Linux, ejecutás MIIA, describís lo que necesitás y MIIA detecta el entorno, elige herramientas registradas, pide autorización, ejecuta y genera un informe. La IA local (llama.cpp + GGUF) es opcional: sin ella funcionan las reglas y el modo experto.

> Estado:
>
> - **Fases 2 y 3** (MVP y memoria persistente) probadas.
> - **Fase 4** (IA local con Qwen y llama-server) funcionando desde el USB vía Ventoy en Arch y Kali.
> - **Fase 5** (adaptadores) en curso.
> - **Comando `miia`**, inyectado por Ventoy en cada live, probado en Arch y Kali.
>
> Lo hecho día por día, en la [bitácora](docs/bitacora.md). Ver [docs/roadmap.md](docs/roadmap.md) y el pedido original en [docs/requirements.md](docs/requirements.md).

## Principios

- El modelo **nunca** genera comandos: produce intenciones JSON que el núcleo valida contra herramientas en lista blanca ([ADR 0002](docs/adr/0002-structured-intents.md)).
- Las operaciones destructivas están deshabilitadas por defecto y nunca se le ofrecen a la IA ([ADR 0004](docs/adr/0004-risk-levels-policy.md)).
- Las capacidades se **sondean**, no se suponen por el nombre de la distro ([ADR 0007](docs/adr/0007-capability-probing.md)).
- Solo stdlib de Python ≥ 3.12 + Bash ([ADR 0001](docs/adr/0001-python-stdlib-bash.md)).

## Documentación

- [Arquitectura](docs/architecture.md): componentes, contratos, seguridad, riesgos y MVP.
- [Compatibilidad verificada de las ISO](docs/compatibility-matrix.md)
- [Integración con Ventoy](docs/ventoy-integration.md)
- [Decisiones (ADR)](docs/adr/README.md)
- [Roadmap](docs/roadmap.md)
- [Bitácora](docs/bitacora.md): lo hecho por fecha, hallazgos y pendientes.
- [Pruebas en VM](docs/vm-testing.md)

## Desarrollo

```sh
python -m unittest discover -s tests -t .
```

## Seguridad

Para reportar una vulnerabilidad, ver [SECURITY.md](SECURITY.md). No abras un issue público.

## Licencia

MIIA SysToolkit es software libre bajo la [GNU General Public License versión 3](LICENSE).
