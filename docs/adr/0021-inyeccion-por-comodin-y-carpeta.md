**English** · [Español](0021-inyeccion-por-comodin-y-carpeta.es.md)

# ADR 0021: Injection by wildcard and by folder in ventoy.json

Status: **Accepted**. Ventoy 1.1.17 recognizes all 17 entries (F5, plugin check, 2026-12-10). Booting an ISO that matches only by wildcard or only by folder is still pending.

## Context

Ventoy's injection (mechanism M2, the `miia` command) was declared per image, with the exact path. Martín asked what happens if the user replaces an ISO with a new version and does not update `ventoy.json`. This happens:

- the ISO boots normally, but without the `miia` command or the icon, and nothing warns about it;
- MIIA can still be opened by hand (M1).

According to Ventoy's official documentation (`plugin_injection`):

- `image` accepts `*` in the file name, not in the folder, and each `*` matches **exactly one character**;
- `parent` applies the file to every image in a folder, written without a trailing slash.

The documentation does not say what Ventoy does if the JSON has a syntax error, or if the injected file is missing.

## Decision

1. **`deploy/ventoy_config.py`** builds the entries for the families MIIA was tested on: Kali, Arch, Fedora Workstation, Mint and Ubuntu desktop. Each family is recognized by a regular expression on the ISO name. For each ISO of those families on the drive it adds:
   - **the exact name**, first;
   - **a wildcard**, with every digit in the name replaced by `*`. For example, `archlinux-****.**.**-x**_**.iso` covers any monthly Arch. For Ubuntu the point-release variant is added, because 26.04 and 26.04.1 have different lengths.

   It also adds **one folder**, `/MIIA-ISO`: every ISO placed there gets the injection.
2. **An ISO from another family gets nothing.** No general `*.iso` is declared: on an untested ISO it is unknown what the injection does.
3. **It merges with what is already there.**
   - It keeps the entries that do not use MIIA's file and the rest of the plugins.
   - It saves the previous file as `ventoy/ventoy.json.anterior`.
   - If `injection` is not a list, it refuses.
   - Before writing it checks that there is no `*` in the folder part and that `parent` does not end in `/`.
4. **Without `--escribir`,** it only shows which entry covers each ISO on the drive.

## Consequences

- A new version of those five families, with the same name format, gets `miia` without touching anything. If the format changes (a different number of digits, another suffix), it does not. There are two ways out: run the script again or put the ISO in `/MIIA-ISO`.
- The wildcard also covers versions of those families MIIA was not tested on. The risk is limited: the injection only adds a command and an icon, and if MIIA fails the distro keeps working.
- `/MIIA-ISO` injects into **any** ISO placed there, whatever its family. It is meant for the tested ISOs, and it is documented that way.
- The drive installer (ADR 0018, point 4) uses this module to regenerate the entries: it no longer has to be rerun for each new ISO of a known family.
- Verified with Ventoy 1.1.17 (F5 → *Check injection plugin configuration*): the 9 exact names and the folder show `[OK]`, and the 7 wildcards appear as `[*]`.
