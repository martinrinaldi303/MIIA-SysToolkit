**English** · [Español](auditoria-2026-12-10.es.md)

# Corrective audit (2026-12-10)

Diagnosis made by reading the **current** code (commit `6bfba04` plus the uncommitted logbook), before changing anything. Each point says what was found, with the evidence, and what is done about it. "Now" means during this working day; "Decision" means Martín has to choose something (or approve a download) before it is implemented.

Statuses: **Fails** = the code does not do what is expected or what the documentation says. **Partial** = it exists but has gaps. **Fine** = verified that it is already in place. **Missing** = it does not exist.

## 1. Security and integrity

| Item | Status | Evidence | What is done |
|---|---|---|---|
| Cryptographic verification of the runtime | **Missing** | Only the models and `llama-server` have a sha256 in the catalog. The `tools/` scripts and the Python code run from the drive unverified, and `root` tools run with `sudo`. | Decision (see §7). |
| Manifests signed with a public key | **Missing** | Python's standard library has no asymmetric signatures (Ed25519, RSA). | Decision (see §7). |
| A modified drive that replaces scripts | **Design flaw** | Whoever modifies the drive can change a `root` tool's `run.sh` and MIIA runs it with `sudo -n bash`. There is also a window between reading and running the script (the drive stays mounted read-write). | Decision (see §7). |
| Environment inherited by `llama-server` | **Partial** | `server_env` removes `LLAMA_*`, `GGML_*` and `HF_*`, but inherits everything else (including `LD_PRELOAD`, proxy variables, etc.). | **Now:** a minimal allowlist (`PATH`, `HOME`, `LANG`, `LC_*`, `TMPDIR`) plus `LD_LIBRARY_PATH`. |
| Credentials visible in `/proc` | **Fails** | `--api-key <key>` goes in argv: any user on the system can read it in `/proc/<pid>/cmdline` and use the server. | **Now:** `--api-key-file` inside the private directory (mode 700). Verified that the `b12977` binary has that option. |
| Core/tool privilege separation | **Partial** | The core runs as the user and only the tool that declares it gets elevated (`privilege: root`, `sudo -n`). In environments where the user is already root (Arch live, Puppy) everything runs as root, including `llama-server`. | Documented; dropping `llama-server` to an unprivileged user when MIIA is root is left for later. |

## 2. Privileges and policies

| Item | Status | Evidence | What is done |
|---|---|---|---|
| Core without root when possible | **Fine** | The launcher and `miia.sh` do not ask for root; elevation is per tool. | — |
| Controlled elevation per tool | **Fine** | `decision.elevate` comes from the manifest and the policy; `sudo -n` with interactive pre-authorization. | — |
| Strong confirmation for R4 | **Fails** | `confirm_strong` asks to type `values["device"]`, but `grub_repair` uses the `disk` parameter: it ends up asking for the tool id, not the disk. | **Now:** ask for the device from any `block_device` parameter and show model, size and whether it is mounted before confirming. |
| Unambiguous identification of the target | **Partial** | Confirmations show `/dev/sdX`, which can change between boots. | **Now:** show model and size (from sysfs) next to the name. |

## 3. Recovery and storage

| Item | Status | Evidence | What is done |
|---|---|---|---|
| `fs_repair` exit code | **Fails** | It always ends with `exit 0`, even if `e2fsck` leaves errors (4) or `ntfsfix` fails. MIIA shows it as `ok`. | **Now:** exit with an error when the repair fails or leaves errors. |
| `deleted_files` exit code | **Fails** | `photorec … \|\| true` and `exit 0`: if PhotoRec fails, success with 0 files is reported. | **Now:** keep the code; error if PhotoRec fails. |
| Backup on another physical disk | **Fails** | `backup_files` checks that the destination is not in RAM nor inside the source, but **not** that it is on another physical disk. | **Now:** `miia_require_other_disk` between source and destination. |
| Forensic image of a mounted disk | **Fails** | `disk_image` does not check whether the source is mounted; if read-write, the image comes out inconsistent. | **Now:** it refuses if any partition of the source is mounted read-write. |
| GRUB on UEFI | **Partial** | It requires `--efi` with an `EFI/` folder, but does not check that it is a FAT mount point or that it is on the given disk. | **Now:** `--efi` must be a `vfat` mount of a partition of `--disk`. |
| Incomplete files | **Partial** | If `disk_image` is interrupted, a partial `.img` is left with the same name as a complete one. | **Now:** it is written as `.img.partial` and renamed once verified. |

## 4. Privacy

| Item | Status | Evidence | What is done |
|---|---|---|---|
| Redaction in reports and the audit log | **Partial** | `redact` covers JSON keys (`serial`, `wwn`, `uuid`…) and MACs, but not **text**: `smartctl` ("Serial Number:"), `disk_hash` ("serie:") and text-mode `lsblk` reach memory and the report unredacted. | **Now:** text patterns for serial number, WWN, LU WWN and UUID. |
| Sensitive arguments in the audit log | **Partial** | `audit.jsonl` stores `values` and `argv` as is. | **Now:** they go through `redact`. |
| Paths, users and network | **Partial** | Private IPs and paths stay in the report because they are the diagnosis. | Documented as a limitation; reviewed together with encryption. |
| Encryption of persistent data | **Missing** | The standard library has no symmetric encryption (AES): the database cannot be encrypted without dependencies. | Decision (see §7). |

## 5. Stability

| Item | Status | Evidence | What is done |
|---|---|---|---|
| Atomic deployment | **Fails** | `build_bundle.py` deletes `runtime/` and copies over it: an interruption halfway leaves the drive without a runtime. | **Now:** copy to `runtime.new`, rename, and keep the previous one as `runtime.old` (rollback). |
| Concurrent sessions in SQLite | **Fails** | `begin_session` marks **all** open sessions as `interrupted`: when the second MIIA opened (as happened on 2026-12-10), the first one, still alive, was marked as interrupted. | **Now:** each session holds a lock (`flock`) while open; only those without a live owner are marked. |
| Two AIs at once | **Missing** | Two MIIA instances loaded two models (14 GB between them). | **Now:** before starting the AI, warn if there is another MIIA `llama-server` and ask for confirmation. |

## 6. Quality and documentation

| Item | Status | Evidence | What is done |
|---|---|---|---|
| CI | **Missing** | There is no `.github/workflows`. | **Now:** a workflow with `unittest` (Python 3.12 and the latest), `bash -n` and ShellCheck. Nothing is published until you approve it. |
| Policy tests | **Fine** | `tests/test_policy.py` covers R0-R4, Tails, the `llm` source and the reviewed R2+ list. | The ones from this audit are added. |
| Implemented / experimental / planned | **Partial** | It is spread across `roadmap.md`, the logbook and the matrix. | **Now:** a single table in `docs/estado.md`. |

## Done on 2026-12-10

Everything marked **Now** is implemented, with new tests in `tests/test_audit_fixes.py`, `tests/test_database.py`, `tests/test_bundle.py` and `tests/test_llm.py`. All 250 tests pass on Windows (4 skipped), and `bash -n` passes on every script.

**Tested on Kali via Ventoy (VM `miia-ventoy`, real immutable USB drive), 2026-12-10:**
- the 250 tests pass on Linux (Python 3.14.7);
- real `llama-server` (Lite): the key does not appear in `/proc/<pid>/cmdline`, the server answers with the key from the file and rejects a wrong one (401); its environment only has `HOME`, `LANG`, `LANGUAGE`, `LD_LIBRARY_PATH` and `PATH`; `other_servers` finds it with its RAM, and after `stop` it no longer does;
- two MIIA instances at once on the exFAT drive: the second one answered the small talk without the model and the first one's session stayed `open` with its lock (`flock` works on exFAT);
- with `scsi_debug` and a loop device: the backup to the same physical disk is refused and to another disk it works; the forensic copy is refused with the source mounted read-write (code 5) and, unmounted, it finishes verified, without `.partial`; `fs_repair` with a damaged root inode ends with an error (code 1) and on a healthy file system, fine.

**Not tested yet:** `deleted_files` with a failing PhotoRec, `grub_repair` on UEFI and the CI (it runs once pushed).

## 7. Pending decisions

1. **Runtime integrity.** Without a trust anchor outside the drive, a signature does not protect against someone who changes the drive: they can also change the key and the verifier. Proposal:
   - a manifest with the sha256 of every runtime file, generated when building the bundle;
   - an Ed25519 signature with a pure-Python verifier (RFC 8032; slow but enough for one file);
   - the public key's fingerprint shown at startup, to compare it with the one Martín has written down outside the drive;
   - before elevating, the tool is copied to RAM (directory 700), verified there, and that copy is run. That closes the window between verifying and running.
2. **Memory encryption.** Options: a LUKS container on the drive (opened by the system with `cryptsetup`, not by MIIA), or accept the limitation and redact more. Without external dependencies there is no encryption inside Python.
3. **GPU.** The `llama-server` on the drive is the **CPU-only** build (it carries no Vulkan or CUDA libraries). Loading the model into VRAM needs the Vulkan asset of the same `b12977` release (download: requires your approval). The matrix says Kali and Mint ship `mesa-vulkan-drivers` and `libvulkan1`; Arch does not. On your computer the GPU is the Ryzen 5600GT's integrated one, which shares RAM: the expected gain is moderate and cannot be asserted without measuring it.

## Decisions taken (2026-12-10)

Martín asked for all three to be implemented:
1. Runtime signature: ADR 0014 (key on his PC, fingerprint `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`).
2. Encryption: ADR 0015 (1 GB LUKS container), withdrawn by ADR 0017 after trying it: it took too long and added little. The limitation is accepted.
3. GPU: ADR 0016 (Vulkan asset from the same release, with automatic fallback to the CPU).

All three have tests and still need to be tested on Linux.
