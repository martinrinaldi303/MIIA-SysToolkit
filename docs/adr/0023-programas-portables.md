**English** · [Español](0023-programas-portables.es.md)

# ADR 0023: Portable programs on the drive

Status: **Accepted**.

## Context

MIIA's tools wrap the distro's programs: `smartctl`, `photorec`, `fls`, `nmap` and so on. The test on 8 ISOs (2026-12-10) showed they are often missing:

- Sleuth Kit is missing on 7 out of 8;
- smartctl, PhotoRec and nmap are missing on Ubuntu, Mint, Fedora and Puppy.

Martín asked to add well-known tools to the catalog (ddrescue, ewf-tools, nvme-cli, lshw, mtr, iperf3, ethtool, YARA, Volatility 3) and some reverse-engineering ones (Rizin, binwalk, GDB). He chose two things:

- carry them on the drive, from verified official packages, just like the OpenSSL in ADR 0022;
- leave out graphical or very heavy programs (Ghidra, Cutter, Guymager, Wireshark and Plaso), covering them with console equivalents.

Constraints:

- **No execute bit.** The drive is exFAT, which has no such bit, and it may be mounted `noexec`.
- **`sudo` clears the environment.** Root tools run with `sudo -n bash run.sh`, which wipes the variables and replaces `PATH` with `secure_path`.
- **The runtime is signed (ADR 0014).** Each tool is copied, verified, to a private folder in RAM before running.
- **No Internet**, and only what Python 3.12 ships.

## Decision

1. **Where.** The programs go in `MIIA/portable/linux-x86_64/`, outside the runtime, because they are large. Their list is in `config/portable.catalog.json`, which is inside the signed runtime. The catalog has:
   - each file's hash;
   - its provenance: package, version, URL and package hash;
   - which programs each package provides.
2. **Origin.**
   - **Debian 12 packages.** The whole chain is verified: `InRelease` signature → `Packages.xz` hash → `.deb` hash. Debian compresses with xz, which Python 3.12 reads. Glibc 2.36 is enough for every tested ISO: the oldest is Mint 22.3, with 2.39.
   - **Pure Python programs.** They may come from Debian 13, because they do not depend on glibc.
   - **Official GitHub binaries**, verified against the hash the release publishes: static nvme-cli, static Rizin and the Volatility 3 wheel.
   - **PyPI wheels**, verified against the hash PyPI publishes.
3. **Staging (`deploy/stage_portable.py`).** It reads a recipe with the already downloaded files and their hashes, and extracts only the requested programs. It works out the libraries they need (DT_NEEDED, transitively) and includes all of them except glibc, `libstdc++` and `libgcc_s`, which are already system libraries for `llama-server`. If a library is missing, it refuses. It copies each package's license files.
4. **Use (`miia/core/portable.py`).**
   - When the environment is detected, `capabilities.portable` lists the programs the distro lacks and the drive has. `capabilities.binaries` still lists only the distro's.
   - A tool is available if every binary it needs is provided by the distro or the drive.
   - When it runs, `RuntimeGuard` copies to the private RAM folder only the portable programs that tool declares and the distro lacks, verified with the catalog hash. For each one it writes a one-line launcher in `portable/path/`, which sets `LD_LIBRARY_PATH` (or the Python package path) only for that program.
   - `common.sh` adds `portable/path` **at the end** of the `PATH`, finding it through the script's path, because `sudo` clears the environment. If the distro has the program, its own always wins.
5. **Licenses.** Debian distributes the sources of every version in its archive. `portable/licenses/` carries:
   - each package's copyright file;
   - `FUENTES.txt`, with the exact source package and version, and where to download them.

## Consequences

- The tools that depended on missing programs (SMART, PhotoRec, timeline) and the new ones work on every tested distro.
- The drive carries a few hundred MB more. Copying a program to RAM for each run costs seconds over USB 2.0; only what that tool uses is copied.
- The copies do not get patches on their own. The package has to be rebuilt with new versions. Programs that read untrusted files (YARA, Rizin, binwalk, Volatility) run without network and without root when the tool does not need it.
- GDB is not carried: the Debian package depends on `libpython3.11`. Its tool only works if the distro ships it.
- Lynis is not included: it audits the running system, and on a live system that says nothing about the computer.
- Memtest86+ is not a Linux program: it is already in GParted's boot menu.
