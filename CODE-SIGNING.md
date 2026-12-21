**English** · [Español](CODE-SIGNING.es.md)

# Code signing policy

**The Windows installer (`Instalar-MIIA-X.Y.Z.exe`) does not have a code signing certificate yet.** Windows SmartScreen may show a warning when you open it. We want to sign it in the future; until then, check the file with its SHA-256.

## How to check the installer

1. Download it only from this project's [GitHub releases](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases) or from [the website](https://toolkit.miiaia.com/en/).
2. In PowerShell, run `Get-FileHash .\Instalar-MIIA-X.Y.Z.exe` with the version you downloaded.
3. Compare the result with the `.sha256` file published in the same release. If it does not match, do not open the installer.

## What will be signed

When there is a certificate:

- Only files built from this repository, on GitHub Actions, by the [`.github/workflows/exe-windows.yml`](.github/workflows/exe-windows.yml) workflow, will be signed.
- Nothing built on a personal computer and no third-party programs will be signed.
- Every signing request will be approved manually, and this page will say who issued the certificate.

## Roles

The project is maintained by one person, [martinrinaldi303](https://github.com/martinrinaldi303), who is the author, reviews the code and will approve the signing requests.

## Privacy

- MIIA runs without the Internet. It does not send data, reports or statistics to any server.
- The installer uses the Internet only for what the user chooses: downloading Ventoy and the AI models. It downloads them from their official sources and checks each file against its SHA-256. ISOs are copied from the user's own computer.
- MIIA's history stays on the user's USB stick and does not leave it.

## The signature of the USB program

The program on the USB stick has its own signature, made with the project's key. MIIA checks it at startup ([ADR 0014](docs/adr/0014-firma-del-runtime.md)). To report a security issue, see [SECURITY.md](SECURITY.md).
