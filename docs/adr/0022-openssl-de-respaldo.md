**English** · [Español](0022-openssl-de-respaldo.es.md)

# ADR 0022: Fallback OpenSSL 3 for llama-server

Status: **Accepted**.

## Context

On Ubuntu 26.10 booted from the USB drive (2026-12-10), MIIA answered "Local AI: unavailable (missing libcrypto.so.3, libssl.so.3)".

- Ubuntu 26.10 ships **OpenSSL 4.0.3** (`libssl.so.4`, `libcrypto.so.4`) and no longer ships version 3.
- The catalog's `llama-server` is llama.cpp's official b12977 release, built on Ubuntu 22.04. `libllama-common.so.1` and `libllama-server-impl.so` require `libssl.so.3` and `libcrypto.so.3`; the executable does not.
- The OpenSSL 3 and 4 ABIs are different. A link from `.so.3` to `.so.4` does not work.
- A newer llama.cpp release does not fix it: it also links against OpenSSL 3.
- MIIA does not use TLS. `llama-server` listens only on 127.0.0.1 and never downloads models.
- Other distros will probably move to OpenSSL 4. On that day the problem repeats.

Options:

1. **Carry OpenSSL 3 on the drive and use it only if the distro does not ship it.**
2. Build `llama-server` without OpenSSL. It requires building inside a VM with Internet, it stops being the official binary and it is harder to verify.
3. Have the user install `libssl3` with the package manager. It does not work without Internet, and on Ubuntu 26.10 the package no longer exists.

## Decision

Option 1 is chosen.

1. **Origin.** The libraries come from **Debian 12**'s official `libssl3` package (`bookworm-security`, currently 3.0.22-1~deb12u2), with security patches. Before using it, the whole chain is verified:
   - the `InRelease` signature, with the key published at ftp-master.debian.org;
   - the hash of `Packages.xz`, listed in `InRelease`;
   - the hash of the `.deb`, listed in `Packages.xz`.

   Debian compresses packages with xz, which Python 3.12 reads without external modules; Ubuntu uses zstd.
2. **`deploy/stage_compat.py`** extracts `libssl.so.3`, `libcrypto.so.3`, Debian's copyright file and the Apache 2.0 license text from the package. It checks that the libraries depend only on glibc and on each other, and that they do not require a glibc newer than the release's (2.34). It writes into `bin/linux-x86_64/compat/` and prints the catalog's `compat_libs` entry, with each file's hash and the package's provenance.
3. **Selection (`model_manager.plan_model`).**
   - If the distro is missing any system library and `compat_libs` covers all the missing ones, **all** the fallback libraries are used together (`libssl` and `libcrypto` are a pair).
   - If the distro has them, the drive's are never used.
   - They are verified with the catalog hash, like the rest of the release. They are copied into `llama-server`'s private folder, which is the `LD_LIBRARY_PATH` one.
4. **`OPENSSL_CONF=/dev/null`** in `llama-server`'s environment:
   - the fallback OpenSSL 3 does not read the distro's OpenSSL 4 configuration;
   - OpenSSL does not load engines or modules from the system configuration.

   It always applies: MIIA does not use TLS.
5. **Notice.** The banner shows "with libcrypto.so.3 and libssl.so.3 from the drive" when they are used.

## Consequences

- The AI works again on Ubuntu 26.10 and on any distro that moves to OpenSSL 4.
- The drive carries about 5 MB more.
- The OpenSSL copy does not get patches on its own: `stage_compat.py` has to be rerun with the package's new version. The risk is low, because MIIA never opens TLS connections.
- License: OpenSSL 3 is Apache 2.0, compatible with MIIA's GPLv3. The full text travels with the libraries (`compat/Apache-2.0.txt`, copy in `deploy/licenses/`).
- If a future llama.cpp release requires another missing library, it can be added to the same mechanism, always from an official Debian package.
