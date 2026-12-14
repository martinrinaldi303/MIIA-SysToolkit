**English** · [Español](0017-se-retira-la-memoria-cifrada.es.md)

# ADR 0017: Encrypted memory is withdrawn

Supersedes ADR 0015.

## Context

On 2026-12-10 Martín tried the encrypted memory on his computer. Creating the container took a long time: writing 1 GB to the USB 2.0 drive (exFAT does not support sparse files), plus `luksFormat`. Halfway through there was a power cut and an unfinished `MIIA/data.luks.partial` (1 GB) was left behind. The original memory was not touched: the database passed `integrity_check` and `chkdsk` found no problems on the drive.

His conclusion: it takes too long and adds very little. He asked for it to be removed.

## Decision

- `miia/database/encrypted.py`, its tests and the offer at startup are deleted. Memory is once again the unencrypted `MIIA/data/` folder (ADR 0009).
- The `data.luks.partial` left on the drive is deleted by hand, with Martín's approval.

## Consequences

- The memory (computers checked and findings) is readable if the USB drive is lost. It remains a documented limitation (audit §7.2).
- Mitigations still in place:
  - redaction of serial numbers, WWN, UUID and MAC addresses in reports and in the audit log;
  - on Tails, nothing is written to the drive.
