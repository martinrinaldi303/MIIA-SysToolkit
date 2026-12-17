**English** · [Español](CODE-SIGNING.es.md)

# Code signing policy

The Windows installer (`Instalar-MIIA-X.Y.Z.exe`) is signed with a code signing certificate. The signature lets you check that the file is the one this project published and that nobody changed it afterwards.

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

## What is signed

- Only files built from this repository, on GitHub Actions, by the [`.github/workflows/exe-windows.yml`](.github/workflows/exe-windows.yml) workflow.
- Nothing built on a personal computer and no third-party programs are signed.
- Only what is published in this project's [GitHub releases](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases) is signed.

## Roles

The project is maintained by one person.

| Role | Who |
|---|---|
| Author and code owner (committer, reviewer) | [martinrinaldi303](https://github.com/martinrinaldi303) |
| Approves every signing request (approver) | [martinrinaldi303](https://github.com/martinrinaldi303) |

The maintainer's GitHub account uses two-factor authentication. Every signing request is approved manually.

## Privacy

- MIIA runs without the Internet. It does not send data, reports or statistics to any server.
- The installer uses the Internet only for what the user chooses: downloading Ventoy and the AI models. It downloads them from their official sources and checks each file against its SHA-256. ISOs are copied from the user's own computer.
- MIIA's history stays on the user's USB stick and does not leave it.

## Besides this signature

The program on the USB stick has its own signature, made with the project's key. MIIA checks it at startup ([ADR 0014](docs/adr/0014-firma-del-runtime.md)). To report a security issue, see [SECURITY.md](SECURITY.md).
