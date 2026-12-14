[English](0009-sqlite-portable-store.md) · **Español**

# ADR 0009: SQLite en la unidad, con journal de rollback y degradación a memoria temporal

## Contexto
La memoria tiene que estar en la unidad y sobrevivir a reinicios y cambios de distro (Kali hoy, Arch mañana). La unidad es un USB 2.0 con la partición de datos en exFAT. Se puede desenchufar en cualquier momento y puede montarse de solo lectura, o no montarse, según la ISO (ver `ventoy-integration.md`). Lo que dice la documentación oficial de SQLite, consultada el 2026-12-08:

- **WAL** (sqlite.org/wal.html): todos los procesos tienen que estar en el mismo equipo. Usa un archivo `-shm` mapeado en memoria, en el directorio de la base. El `-wal` es parte del estado persistente: si se separa de la base, se pueden perder transacciones confirmadas o corromperse el archivo. Para medios de solo lectura se recomienda volver a `journal_mode=DELETE`.
- **Journal de rollback** (sqlite.org/howtocorrupt.html): después de un corte, el journal "caliente" se aplica solo en el siguiente acceso. Si se borra o se renombra, la base se puede corromper. Copiar la base sin su journal mientras hay una escritura en curso da una copia inconsistente.
- **Unidades USB** (howtocorrupt §3.1): muchas avisan que un sync terminó antes de que el dato esté en la flash. SQLite no lo puede detectar. Sacar la unidad mientras parpadea, justo después de un COMMIT, suele corromper la base.
- **`synchronous`** (sqlite.org/pragma.html): en modo rollback, FULL es el valor por defecto. EXTRA además sincroniza el directorio después de borrar el journal, así que un commit no se revierte por un corte de luz posterior.
- **`quick_check`** es O(N) y no revisa índices contra tablas. `integrity_check` es O(N log N). `foreign_keys` viene apagado y se activa por conexión. `user_version` es un entero libre en la cabecera.
- **Backup online** (sqlite.org/backup.html): genera una instantánea consistente aunque haya escrituras de otras conexiones; en ese caso reinicia la copia. Python lo expone como `sqlite3.Connection.backup`.

## Decisión
- **SQLite** (`sqlite3` de la stdlib) en `MIIA/data/db/miia.sqlite3`, un solo archivo para todas las distros. El esquema no depende de la distro ni del modelo de IA.
- **`journal_mode=DELETE` y `synchronous=EXTRA`, no WAL.** Motivos: no hace falta concurrencia entre procesos (se arranca una distro por vez); en reposo queda un solo archivo, sin `-wal` ni `-shm` que puedan separarse; y funciona igual si otra ISO monta la partición de solo lectura. El volumen de escritura es bajo (decenas de filas por sesión), así que el costo de EXTRA no importa.
- **Cada conexión** activa `PRAGMA foreign_keys=ON` y `busy_timeout=5000`. Las escrituras son transacciones cortas con `BEGIN IMMEDIATE`; nunca se deja una transacción abierta esperando al usuario.
- **Al abrir:** comprobar que se puede escribir en el directorio, correr `quick_check` y leer `user_version`.
  - `quick_check` falla → no se toca el archivo (ni se borra ni se "repara"), se avisa y se sigue en **memoria temporal**.
  - `user_version` mayor que el que conoce este MIIA (base de una versión más nueva) → no se escribe y se sigue en memoria temporal.
  - `user_version` menor → **backup** con la API online en `data/db/backups/` y después cada migración en su propia transacción. Si una falla, se hace rollback y queda la versión anterior.
- **Memoria temporal** (`:memory:`, mismo esquema y misma API) cuando no hay dónde escribir: Tails (que por defecto no escribe en la unidad), directorio sin permiso de escritura, base dañada o de otra versión. La interfaz muestra el estado y el motivo. Si `sqlite3` no se puede importar (Python sin el módulo), la persistencia queda **no disponible** y MIIA sigue funcionando sin ella.
- **Desconexión durante la sesión:** cualquier `sqlite3.Error` u `OSError` al escribir pasa el almacén a **degradado**. Deja de escribir, avisa una sola vez y la sesión sigue: el informe en memoria no se pierde.
- **Sesiones abiertas de un arranque anterior** se marcan como `interrupted` al abrir una sesión nueva. Si hubiera dos MIIA a la vez sobre la misma base, el segundo marcaría al primero como interrumpido. Eso no pierde datos: al cerrarse, el primero pasa a `closed`.
- **Privacidad:** la base guarda el pedido del usuario y la salida de las herramientas siempre redactados (MAC y claves sensibles) y sanitizados, con un tamaño máximo. Las herramientas con `output.sensitive` (p. ej. SMART, con números de serie) guardan solo los campos de resumen del manifiesto. No se guardan contraseñas, tokens ni claves.
- **Invariantes en la base, no solo en el código:**
  - Un diagnóstico `observed` solo puede venir de una herramienta o del usuario, nunca del LLM.
  - Una solución solo pasa a `verified` si existe feedback del usuario que diga que funcionó (lo controla un trigger).
  - El conocimiento `validated` solo puede venir de una solución verificada.
- Sin `STRICT` ni funciones JSON1 en las restricciones, para no depender de versiones recientes de SQLite en ISOs que todavía no se verificaron.

## Consecuencias
- **Sin verificar:** que el `python3` de cada ISO incluya el módulo `sqlite3`, la versión de SQLite que trae cada una, y que los locks POSIX funcionen sobre el exFAT montado por cada ISO. Se suma al checklist de la Fase 2 (`docs/usage.md`) y a `compatibility-matrix.md`.
- **Riesgo residual:** sacar la unidad justo después de un commit puede corromper la base aunque se use EXTRA, porque los USB mienten sobre el sync. Lo mitigan `quick_check` al abrir, los backups antes de migrar y el backup a pedido. No se puede eliminar del todo.
- **Cifrado:** la stdlib no trae cifrado de SQLite (SQLCipher es una dependencia externa). Queda para la Fase 7: o se cifra el volumen o se cifran campos con una clave del usuario. Mientras tanto se minimiza lo que se guarda.
- Una base compartida por varios entornos a la vez (dos VMs sobre el mismo USB) **no** está soportada: los locks de SQLite solo valen dentro de un mismo sistema.
