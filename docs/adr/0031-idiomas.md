**English** · [Español](0031-idiomas.es.md)

# ADR 0031: Spanish and English, translated on display

- Status: accepted
- Date: 2026-12-14

## Context

MIIA was Spanish-only. There are about 1500 texts: 560 in the program, 245 in the installer and 720 in the tools' Bash scripts, already tested on real computers.

## Decision

1. MIIA keeps working in Spanish internally. English is applied **on display**: the screen, the installer windows and the Markdown report.
2. The catalogs are `español ⇒ english` text files in `miia/i18n/en/`: `core.txt`, `tools.txt` and `installer.txt`. `{}` is a variable part.
3. Tool output uses only its own catalog, without generic messages, so that file names and data from the computer are not changed.
4. Commands and requests in English (`miia/i18n/english.py`) are **always** understood, whatever language is chosen. They are converted to MIIA's before being handled.
5. The language is chosen on the installer's first page or with `/idioma` and is stored in `MIIA/config/idioma`. Without a choice, MIIA opens in Spanish and offers `/language en`.
6. The AI is told to answer in English.

## Consequences

- The scripts, the policy and the arguments do not change: a translated text never reaches the logic.
- An untranslated text is shown in Spanish. `tests/test_i18n.py` fails if a new message is not in the catalog.
- The audit log, the database and the report's JSON keep the Spanish original.
- Matching is linear and without regular expressions: the text may come from a tool.
- Option values (`rapida`, `completa`) do not change; in English they are shown with their translation and either one can be typed.

## Rejected alternatives

- **gettext**: it requires touching the 800 Python messages and does not cover the dependency-free Bash scripts.
- **Duplicated scripts per language**: they double what has to be tested on each distro.
