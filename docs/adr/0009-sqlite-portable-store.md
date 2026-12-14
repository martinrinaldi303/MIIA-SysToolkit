**English** · [Español](0009-sqlite-portable-store.es.md)

# ADR 0009: SQLite on the drive, with a rollback journal and fallback to temporary memory

## Context
Memory has to live on the drive and survive reboots and distro changes (Kali today, Arch tomorrow). The drive is USB 2.0 with an exFAT data partition. It can be unplugged at any moment and, depending on the ISO, it may be mounted read-only or not mounted at all (see `ventoy-integration.md`). What the official SQLite documentation says, checked on 2026-12-08:

- **WAL** (sqlite.org/wal.html): all processes must be on the same machine. It uses a memory-mapped `-shm` file in the database directory. The `-wal` file is part of the persistent state: if it gets separated from the database, committed transactions can be lost or the file can be corrupted. For read-only media, switching back to `journal_mode=DELETE` is recommended.
- **Rollback journal** (sqlite.org/howtocorrupt.html): after a power loss, the "hot" journal is applied only on the next access. If it is deleted or renamed, the database can become corrupt. Copying the database without its journal while a write is in progress produces an inconsistent copy.
- **USB drives** (howtocorrupt §3.1): many report a sync as finished before the data reaches the flash. SQLite cannot detect this. Removing the drive while it blinks, right after a COMMIT, often corrupts the database.
- **`synchronous`** (sqlite.org/pragma.html): in rollback mode, FULL is the default. EXTRA also syncs the directory after deleting the journal, so a later power loss does not roll back a commit.
- **`quick_check`** is O(N) and does not check indexes against tables. `integrity_check` is O(N log N). `foreign_keys` is off and is enabled per connection. `user_version` is a free integer in the header.
- **Online backup** (sqlite.org/backup.html): produces a consistent snapshot even with writes from other connections; in that case it restarts the copy. Python exposes it as `sqlite3.Connection.backup`.

## Decision
- **SQLite** (the standard library's `sqlite3`) in `MIIA/data/db/miia.sqlite3`, a single file for every distro. The schema depends neither on the distro nor on the AI model.
- **`journal_mode=DELETE` and `synchronous=EXTRA`, not WAL.** Reasons: there is no need for concurrency between processes (one distro boots at a time); at rest there is a single file, with no `-wal` or `-shm` that could be separated; and it works the same if another ISO mounts the partition read-only. Write volume is low (tens of rows per session), so the cost of EXTRA does not matter.
- **Every connection** enables `PRAGMA foreign_keys=ON` and `busy_timeout=5000`. Writes are short transactions with `BEGIN IMMEDIATE`; a transaction is never left open waiting for the user.
- **On open:** check that the directory is writable, run `quick_check` and read `user_version`.
  - `quick_check` fails → the file is not touched (neither deleted nor "repaired"), the user is warned and MIIA continues in **temporary memory**.
  - `user_version` higher than this MIIA knows (a database from a newer version) → nothing is written and MIIA continues in temporary memory.
  - `user_version` lower → **backup** with the online API into `data/db/backups/`, then each migration in its own transaction. If one fails, it rolls back and the previous version remains.
- **Temporary memory** (`:memory:`, same schema and same API) when there is nowhere to write: Tails (which by default does not write to the drive), a directory without write permission, a damaged database or one from another version. The interface shows the state and the reason. If `sqlite3` cannot be imported (Python without the module), persistence is **unavailable** and MIIA keeps working without it.
- **Disconnection during the session:** any `sqlite3.Error` or `OSError` on write switches the store to **degraded**. It stops writing, warns once and the session continues: the in-memory report is not lost.
- **Sessions left open by a previous boot** are marked `interrupted` when a new session opens. If two MIIA instances ran at once on the same database, the second would mark the first as interrupted. That loses no data: when the first one closes, it becomes `closed`.
- **Privacy:** the database stores the user's request and the tools' output always redacted (MACs and sensitive keys) and sanitized, with a maximum size. Tools with `output.sensitive` (e.g. SMART, with serial numbers) store only the manifest's summary fields. No passwords, tokens or keys are stored.
- **Invariants in the database, not only in the code:**
  - An `observed` diagnosis can only come from a tool or the user, never from the LLM.
  - A solution becomes `verified` only if there is user feedback saying it worked (enforced by a trigger).
  - `validated` knowledge can only come from a verified solution.
- No `STRICT` and no JSON1 functions in constraints, so as not to depend on recent SQLite versions on ISOs not yet verified.

## Consequences
- **Not yet verified:** that each ISO's `python3` includes the `sqlite3` module, the SQLite version each one ships, and that POSIX locks work on the exFAT as mounted by each ISO. This is added to the Phase 2 checklist (`docs/usage.md`) and to `compatibility-matrix.md`.
- **Residual risk:** removing the drive right after a commit can corrupt the database even with EXTRA, because USB drives lie about sync. `quick_check` on open, backups before migrating and on-demand backups mitigate it. It cannot be eliminated entirely.
- **Encryption:** the standard library has no SQLite encryption (SQLCipher is an external dependency). It is left for Phase 7: either the volume is encrypted or fields are encrypted with a user key. Meanwhile, what is stored is kept to a minimum.
- A database shared by several environments at once (two VMs on the same USB drive) is **not** supported: SQLite locks only work within a single system.
