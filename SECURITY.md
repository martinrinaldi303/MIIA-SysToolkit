**English** · [Español](SECURITY.es.md)

# Security

MIIA SysToolkit runs tools with root privileges on other people's computers, so security issues are taken seriously. Thank you for reporting them.

## How to report a vulnerability

**Do not open a public issue.** Report it privately from the repository's **Security → Report a vulnerability** tab on GitHub (private vulnerability reporting).

If you can, include:

- which part it affects (file or tool) and in which version or commit;
- how to reproduce it, on which live distro, and whether it was via Ventoy or with the ISO booted directly;
- what it allows (running commands, skipping a confirmation, reading data, etc.).

This is a one-person project: the answer may take a few days. Once it is fixed, the advisory is published with credit to the reporter, if they want to be named.

## What counts as a vulnerability

- AI text, a tool's output, a file on the computer being checked or a file name ending up running a command, or changing the arguments of one (injection).
- Bypassing the risk policy (R0-R4) or the confirmation: for example, the AI triggering an R4 operation, or something running without the requested permission.
- A tool writing, deleting or modifying anything beyond what its manifest declares.
- Bypassing the runtime signature check without replacing the public key (see below).
- Data from the computer being checked (serial numbers, MAC addresses, excluded paths) appearing in reports or logs when it should be hidden.

## Known limitations (not new vulnerabilities)

They are documented in [`docs/auditoria-2026-12-10.md`](docs/auditoria-2026-12-10.md) and in the ADRs:

- Anyone who can write to the USB drive can replace the runtime, the public key and the verifier (ADR 0014). The protection is comparing the fingerprint MIIA shows at startup with the one published here.
- The persistent memory on the USB drive is not encrypted (ADR 0017).
- Small AI models may pick the wrong task. That is why the AI never executes: it only proposes, and MIIA shows the plan and asks for confirmation.

## Release signatures

Runtime releases are signed with Ed25519 (ADR 0014). Public key fingerprint:

```
8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1
```

If MIIA shows a different fingerprint at startup, or says "NOT VERIFIED", do not use that USB drive for anything that requires root.
