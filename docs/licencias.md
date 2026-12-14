**English** · [Español](licencias.es.md)

# Licenses

Review from 2026-12-13 of the package about to be published. It is a technical review done by reading the included texts, not legal advice.

MIIA SysToolkit is GPLv3, except for one tool with a dual license (below). Third-party programs are separate programs: MIIA runs them, it does not link with them.

## What the package carries

| Component | License | How it is complied with | Status |
|---|---|---|---|
| MIIA (`miia/`, `tools/`, `installer/`) | GPLv3 | `LICENSE` in the package; the source is the package itself and this repo | Fine |
| `llama-server` b12977 | MIT (and those of what it includes) | `MIIA/bin/linux-x86_64/LICENCIAS.txt` | Fine |
| Fallback OpenSSL 3 | Apache 2.0 | Text and copyright in `compat/` | Fine |
| Embeddable Python (Windows) | PSF | `python/LICENSE.txt` | Fine |
| Ventoy's LiveInjection, modified | GPLv3 | They are scripts (the source itself); `NOTICE` with the changes | Fine |
| Debian programs and libraries (58 sources) | GPL-2, GPL-3, LGPL, BSD, MIT and others | Each package's copyright and the full texts in `licenses/` | Sources in the release, in `MIIA-SysToolkit-X.Y.Z-fuentes.zip` |
| nvme-cli 3.3, official static binary | GPL-2 | Text and link to the source | Sources in the release, in `MIIA-SysToolkit-X.Y.Z-fuentes.zip` |
| Rizin 0.9.1, official static binary | LGPL-3 | Text and link to the source | Sources in the release, in `MIIA-SysToolkit-X.Y.Z-fuentes.zip` |
| Volatility 3 | Volatility Software License 1.0 | Full text; the script that uses it has a dual license (below) | Fine, with the repo public |

Ventoy and the Qwen models (Apache 2.0) are not in the package: the installer downloads them from their origin.

## What was missing before publishing

### 1. The sources of the GPL programs

`licenses/FUENTES.txt` says where each program comes from, but a link to another site is not reliably enough for GPL version 2 (nvme-cli, TestDisk/PhotoRec), which asks for the sources to be offered from the same place as the binaries.

Solution: publish, in the same release, a second file with the exact sources. `deploy/stage_sources.py` builds it from the catalog. On 2026-12-13 all 58 Debian sources were available at the exact version: 211 MB, plus three from GitHub. That day they were downloaded and verified (206 files, 258 MB with the ones below) and then deleted from disk; their hashes were kept in `deploy/licenses/FUENTES.sha256`.

### 2. The static binaries

nvme-cli and Rizin are taken already compiled from their official release and include other libraries. Their notices have to go with the binary, and their sources, with the release. Reviewed on 2026-12-13 by looking at the binaries and at how each project builds them:

| Binary | What it carries inside | Source |
|---|---|---|
| Rizin 0.9.1 | About 25 libraries (capstone, tree-sitter, pcre2, zstd and others) | Inside its own source archive |
| Rizin 0.9.1 | musl, from Alpine | Separately: musl 1.2.5 |
| nvme-cli 3.3 | json-c 0.18, libarchive 3.8.9 and zlib 1.3.2 | Separately, with the hash nvme-cli declares |
| nvme-cli 3.3 | glibc, from Debian 13 | Separately: glibc 2.41 |

The exact revision of glibc and musl is not recorded in the binaries: the latest one of the version matching the distro they were built on is used.

`deploy/stage_sources.py` downloads those sources and `deploy/stage_notices.py` builds the notices. The notices have been in the package since 2026-12-13: `licenses/nvme-cli.incluye.txt` and `licenses/rizin.incluye.txt`.

## Volatility 3: dual license

Its license is not the GPL: a program designed to run Volatility **and read its results** has to be published under that same license. Since [ADR 0028](adr/0028-doble-licencia-para-volatility.md), `tools/forensics/memory_info/` and the `miia-run-vol` launcher are offered under the GPLv3 or the Volatility Software License 1.0, at the recipient's choice. The rest of MIIA stays under the GPLv3.

To comply with it, that code has to be on a freely accessible site: the repository has to be public when the release comes out.

## When changing a portable program

Run `deploy/stage_sources.py` again and publish the new sources together with the new package.
