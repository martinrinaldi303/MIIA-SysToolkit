"""Motor de políticas (ADR 0004). Función pura, sin E/S: se prueba con tablas de casos.

decide(tool, context, config, source) → Decision

La confirmación es de MIIA y no depende de los privilegios del sistema: en las ISO
live `sudo` no pide contraseña y algunas corren como root (Arch live, Puppy).
"""

from __future__ import annotations

from dataclasses import dataclass

from miia.core.config import Config

ALLOW, CONFIRM, CONFIRM_STRONG, DENY = "allow", "confirm", "confirm_strong", "deny"


@dataclass(frozen=True)
class Decision:
    verdict: str
    reason: str
    elevate: bool = False

    def as_dict(self) -> dict:
        return {"verdict": self.verdict, "reason": self.reason, "elevate": self.elevate}


def decide(manifest: dict, context: dict, config: Config, source: str) -> Decision:
    risk = manifest["risk"]
    needs_root = manifest["privilege"] == "root"
    is_root = context["privileges"]["is_root"]
    elevate = needs_root and not is_root
    restrictive = context["adapter"] == "tails"

    if source not in ("llm", "rules", "manual"):
        return Decision(DENY, f"origen de intención desconocido: {source}")

    if not config.runtime_trusted and (needs_root or risk not in ("R0", "R1")):
        return Decision(DENY, "el runtime no pasó la verificación de firma: solo se permiten lecturas sin privilegios")

    if risk == "R4":
        if source != "manual":
            return Decision(DENY, "R4 (destructivo) solo se puede elegir manualmente en modo experto")
        if not config.allow_destructive:
            return Decision(DENY, "R4 (destructivo) está deshabilitado en la configuración (policy.allow_destructive)")
        if restrictive:
            return Decision(DENY, "R4 está deshabilitado en Tails")
        return Decision(CONFIRM_STRONG, "R4: operación destructiva, requiere confirmación fuerte", elevate)

    if manifest.get("origin") == "user":      # ADR 0029: nadie revisó qué hace
        if restrictive:
            return Decision(DENY, "las herramientas propias no se usan en Tails (pueden sacar tráfico por fuera de Tor)")
        if elevate and context["privileges"]["sudo_noninteractive"] is None \
                and not context["capabilities"]["binaries"].get("sudo"):
            return Decision(DENY, "requiere root y no hay sudo disponible: ejecutá MIIA como root")
        return Decision(CONFIRM, "HERRAMIENTA PROPIA: MIIA no revisó qué hace"
                        + (", y corre como root" if needs_root else ""), elevate)

    if risk == "R2" and restrictive and manifest["domain"] == "networking":
        return Decision(DENY, "R2 de red denegado en Tails (el tráfico saldría por Tor)")
    if risk == "R3" and restrictive and manifest["domain"] == "networking":
        return Decision(DENY, "R3 de red denegado en Tails (cambiar la red puede saltear Tor)")

    if elevate and context["privileges"]["sudo_noninteractive"] is None and not context["capabilities"]["binaries"].get("sudo"):
        return Decision(DENY, "requiere root y no hay sudo disponible: ejecutá MIIA como root")

    if risk == "R0" and not needs_root and config.auto_allow_r0:
        return Decision(ALLOW, "R0: solo lectura sin privilegios")

    reasons = {
        "R0": "R0: solo lectura",
        "R1": "R1: lectura con privilegios o de datos sensibles",
        "R2": "R2: operación activa (genera tráfico o carga)",
        "R3": "R3: modifica el sistema",
    }
    reason = reasons[risk] + (" (se elevará con sudo)" if elevate else "")
    return Decision(CONFIRM, reason, elevate)
