**English** · [Español](0030-lanzador-con-icono.es.md)

# ADR 0030: A `.exe` with an icon to open the installer on Windows

Status: **Accepted** (Martín, 2026-12-13: «add the icon to the installer»).

## Context

In Explorer, `Instalar-MIIA.cmd` shows the generic script icon. Windows does not allow giving a `.cmd` another one, and a shortcut stores absolute paths: it breaks when the package is extracted into another folder.

## Decision

- **`Instalar-MIIA.exe`**, a small C# launcher (`installer/lanzador/lanzador.cs`) with MIIA's icon. It only asks for administrator permission and opens the official Python in the `python` folder, just like the `.cmd`.
- **It is compiled with what Windows ships** (.NET Framework 4), without downloading anything: `python deploy/make_launcher.py`.
- **The `.exe` is versioned**, so the package builds the same on any system. It carries the hash of its source code, and a test checks that it matches the repo's.
- **The `.cmd` stays** as `Instalar-alternativo.cmd`, in case an antivirus or a computer policy does not allow opening the `.exe`.

## Consequences

- The `.exe` has no Microsoft-trusted signature (certificates cost money). Downloaded from the Internet, SmartScreen may show «Windows protected your PC», and some antivirus may distrust it. This has to be explained on the download page.
- The permission window still shows Python, which is signed.
- The stored hash proves it was compiled after the last code change, not that the binary is that code. Anyone who distrusts it can compile it or use the `.cmd`.
