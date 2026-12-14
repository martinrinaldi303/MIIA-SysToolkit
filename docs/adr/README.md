**English** · [Español](README.es.md)

# Architecture Decision Records (ADR)

Format: context, decision, consequences. To change an accepted decision, a new ADR is written that supersedes it; the original is not edited.

File names keep their original Spanish wording so that existing references stay valid. Each ADR has an English version (`NNNN-….md`) and a Spanish one (`NNNN-….es.md`).

| ADR | Title | Status |
|---|---|---|
| [0001](0001-python-stdlib-bash.md) | Python core with the standard library only (≥ 3.12) + tools in Bash | Accepted |
| [0002](0002-structured-intents.md) | The model produces structured intents, never commands | Accepted |
| [0003](0003-tool-manifests.md) | Tools as a manifest + a script invoked through its interpreter | Accepted |
| [0004](0004-risk-levels-policy.md) | Risk levels R0-R4 and MIIA's own confirmation | Accepted |
| [0005](0005-ventoy-integration.md) | Manual launch first; injection and persistence later | Accepted |
| [0006](0006-llama-server-local.md) | llama.cpp as a local `llama-server` with constrained output | Accepted (verified in Phase 4; numbering per 0008) |
| [0007](0007-capability-probing.md) | Capabilities by probing; adapters only contribute heuristics | Accepted |
| [0008](0008-roadmap-aligned-with-requirements.md) | The roadmap follows the phases of the original request | Accepted |
| [0009](0009-sqlite-portable-store.md) | SQLite on the drive, rollback journal and fallback to temporary memory | Accepted |
| [0010](0010-fase4-runtime-ia.md) | Local AI runtime: official release, models on the drive, `/completion` with `json_schema` | Accepted |
| [0011](0011-ia-explica-resultados.md) | The AI explains the results (`/explicar`): output as delimited data, an answer with text and intent ids, nothing runs | Accepted |
| [0012](0012-charla-y-conversacion-libre.md) | Small talk without the model (greetings, what it can and cannot do) and free conversation with the AI (`chat` + `reply`), without running anything | Accepted |
| [0013](0013-instalar-entornos-graficos.md) | Installing desktop environments on the live system or on an installed Linux, from the Internet or from verified packages on the USB drive | Accepted |
| [0014](0014-firma-del-runtime.md) | Runtime signed with Ed25519, fingerprint at startup and tools run from a verified copy in RAM | Accepted |
| [0015](0015-memoria-cifrada.md) | Memory in a 1 GB LUKS container opened by cryptsetup; without a password, temporary memory | Superseded by 0017 |
| [0016](0016-gpu-vulkan.md) | llama.cpp's Vulkan asset: GPU if there is libvulkan and a real GPU, otherwise CPU | Accepted |
| [0017](0017-se-retira-la-memoria-cifrada.md) | Encrypted memory is withdrawn: it takes too long on a USB 2.0 drive and adds little | Accepted |
| [0018](0018-instalador-de-la-unidad.md) | An installer that leaves a USB drive with Ventoy ready for MIIA, without reimplementing Ventoy | Accepted; point 1 superseded by 0024 |
| [0019](0019-abrir-el-escritorio-al-salir.md) | Exit with or without a slash; after installing a desktop, MIIA closes and opens it (startx or restarting the display manager) | Accepted |
| [0020](0020-montar-y-desmontar.md) | Mount (read-only by default, without replaying the journal) and unmount without forcing; mount on the spot when a tool asks for a folder | Accepted |
| [0021](0021-inyeccion-por-comodin-y-carpeta.md) | `ventoy.json` with the exact name, a wildcard per tested family and the `/MIIA-ISO` folder, so a new ISO does not lose `miia` | Accepted |
| [0022](0022-openssl-de-respaldo.md) | Debian's OpenSSL 3 on the drive for `llama-server`, used only if the distro does not ship it (Ubuntu 26.10 has OpenSSL 4) | Accepted |
| [0023](0023-programas-portables.md) | Portable programs on the drive (ddrescue, ewf-tools, smartctl, PhotoRec, Sleuth Kit, mtr, iperf3, YARA, lshw, tcpdump, nvme-cli, Rizin, binwalk, Volatility 3) from verified official packages, used only if the distro does not ship them | Accepted |
| [0024](0024-instalador-con-ventoy.md) | The installer also installs Ventoy (with its official tool) on a USB stick, SSD or external USB disk, from Windows or Linux | Accepted |
| [0025](0025-reglas-primero-con-el-modelo-chico.md) | With the Lite profile model, the rules choose the task and the AI answers what they do not recognize; changes part of 0010 | Accepted |
| [0026](0026-asistente-con-ventanas.md) | A windowed wizard for the installer (Windows Forms and GTK 3), without typing anything; text mode remains as an alternative. Changes points 3 and 6 of 0024 | Accepted |
| [0027](0027-el-modelo-chico-solo-conversa.md) | With the Lite profile model, the AI only chats: it does not see the task list. The rules tolerate typos, and shutting down or restarting can be asked for in other words. Changes part of 0025 | Accepted |
| [0028](0028-doble-licencia-para-volatility.md) | The tool that reads Volatility 3 results and its launcher are offered under the GPLv3 or the Volatility license, at the recipient's choice | Accepted |
| [0029](0029-herramientas-propias.md) | The user can add their own scripts with the installer and the AI can choose them; they always ask for authorization. | Accepted |
| [0030](0030-lanzador-con-icono.md) | On Windows the installer opens with a small `.exe` that has MIIA's icon; the `.cmd` remains as an alternative. | Accepted |
| [0031](0031-idiomas.md) | Spanish and English: MIIA works in Spanish internally and is translated on display; commands and requests in English are always understood. | Accepted |
| [0032](0032-instalador-en-un-archivo.md) | The installer is downloaded as a single file (`.exe` or `.sh`), with the signed zip inside. | Accepted |
