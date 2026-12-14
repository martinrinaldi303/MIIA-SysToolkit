"""Informes de sesión: JSON (`schemas/report.schema.json`) + Markdown legible.

La salida de las herramientas es dato no confiable: en el Markdown va sanitizada y
dentro de bloques de código cuya cerca no se puede cerrar desde el contenido.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from miia import __version__
from miia import i18n
from miia.core.audit import utc_now
from miia.core.paths import is_excluded
from miia.core.textsafe import markdown_fence, redact, sanitize_text

_MAX_MD_OUTPUT = 20000  # caracteres por resultado en el Markdown (el JSON guarda lo capturado)


class ReportError(Exception):
    pass


def build_report(session_id: str, host_id: str, environment: dict, entries: list[dict], *, redacted: bool) -> dict:
    report = {
        "schema_version": 1,
        "miia_version": __version__,
        "session_id": session_id,
        "host_id": host_id,
        "created_at": utc_now(),
        "redacted": redacted,
        "environment": environment,
        "entries": entries,
    }
    if redacted:
        for key in ("environment", "entries"):
            report[key] = redact(report[key])
    return report


def _yes_no(value) -> str:
    return {True: "sí", False: "no", None: "desconocido"}[value]


def render_markdown(report: dict) -> str:
    env = report["environment"]
    hw = env["hardware"]
    lines = [
        f"# Informe MIIA SysToolkit · sesión {report['session_id']}",
        "",
        f"- Fecha (UTC): {report['created_at']}",
        f"- Versión de MIIA: {report['miia_version']}",
        f"- Equipo (id anónimo): {report['host_id']}",
        f"- Datos redactados: {_yes_no(report['redacted'])}",
        "",
        "## Entorno",
        "",
        f"- Sistema: {sanitize_text(env['os']['name'] or 'desconocido')} (adaptador `{env['adapter']}`)",
        f"- Kernel: {sanitize_text(env['kernel']['release'])} {env['kernel']['machine']}",
        f"- Live: {_yes_no(env['boot']['live'])} · Persistencia: {_yes_no(env['boot']['persistence'])} · Ventoy: {_yes_no(env['boot']['ventoy'])}",
        f"- CPU: {sanitize_text(hw['cpu_model'] or 'desconocida')} ({hw['cpu_threads'] or '?'} hilos)",
        f"- RAM: {hw['mem_total_mb'] or '?'} MB totales, {hw['mem_available_mb'] or '?'} MB disponibles",
        f"- Usuario: uid {env['privileges']['uid']}{' (root)' if env['privileges']['is_root'] else ''}",
    ]
    for lim in env.get("limitations", []):
        lines.append(f"- Limitación: {lim}")

    for n, entry in enumerate(report["entries"], 1):
        plan = entry["plan"]
        lines += ["", f"## {n}. {plan.get('intent', '?')}", ""]
        if entry.get("request"):
            lines.append(f"Pedido: {sanitize_text(entry['request'])}")
            lines.append("")
        intent = entry["intent"]
        lines.append(f"Origen de la intención: `{intent.get('source', '?')}`")
        for un in plan.get("unavailable", []):
            lines.append(f"- No disponible: `{un['tool_id']}`: {un['reason']}")
        for res in entry["results"]:
            lines += ["", f"### Paso {res['step']}: `{res['tool_id']}` → **{res['status']}**", ""]
            lines.append(f"Código de salida: {res['exit_code']} · Duración: {res['duration_ms']} ms"
                         f" · Elevado: {_yes_no(res['elevated'])}{' · SALIDA TRUNCADA' if res['truncated'] else ''}")
            out = sanitize_text(res["stdout"])
            if out.strip():
                if len(out) > _MAX_MD_OUTPUT:
                    out = out[:_MAX_MD_OUTPUT] + "\n[... recortado en el informe Markdown; ver JSON ...]"
                lines += [("", _output(out))]
            err = sanitize_text(res["stderr"]).strip()
            if err:
                lines += ["", "Errores / avisos:", ("", _output(err[:4000]))]
    lines.append("")
    # Los mensajes van en el idioma elegido; la salida de las herramientas ya pasó por su catálogo.
    # El JSON guarda siempre el original.
    return "\n".join("\n".join(ln) if isinstance(ln, tuple) else i18n.tr(ln) for ln in lines)


def _output(text: str) -> str:
    return markdown_fence("\n".join(i18n.tr(ln) if i18n.tr_output(ln) == ln and not ln.startswith(" ") else i18n.tr_output(ln)
                                    for ln in text.split("\n")))


def write_report(report: dict, data_dir: Path, excluded: tuple[str, ...]) -> tuple[Path, Path]:
    target = data_dir / "reports" / report["host_id"]
    if is_excluded(str(target), excluded):
        raise ReportError(f"el directorio de informes está excluido por la configuración: {target}")
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    base = target / f"{stamp}-{report['session_id']}"
    json_path, md_path = base.with_suffix(".json"), base.with_suffix(".md")
    for path, content in ((json_path, json.dumps(report, ensure_ascii=False, indent=2)),
                          (md_path, render_markdown(report))):
        # O_EXCL: nunca sobrescribir un informe existente.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
    return json_path, md_path
