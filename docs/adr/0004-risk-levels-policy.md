**English** · [Español](0004-risk-levels-policy.es.md)

# ADR 0004: Risk levels R0-R4 and MIIA's own confirmation

## Context
On live ISOs, `sudo` usually asks for no password and Puppy runs as root, so system privileges are useless as an authorization barrier. The user requires destructive operations to be disabled by default and never decided by the AI.

## Decision
- Levels R0 (read) to R4 (destructive), defined in `docs/architecture.md` §5.
- The `policy_engine` is a pure function `(PlanStep, ToolManifest, EnvironmentContext, Config, IntentSource) → Decision`, with the decisions `allow | confirm | confirm_strong | deny` and a readable reason.
- R4: `deny` unless the configuration has `allow_destructive = true` **and** the source is `manual`. Even then it requires `confirm_strong` (typing the device and its serial number).
- Elevation (`sudo -n`) happens only after confirmation, and only for manifests with `privilege: root`.

## Consequences
- The policy is tested exhaustively with case tables.
- A mistake by the model or the rules never reaches R4.
