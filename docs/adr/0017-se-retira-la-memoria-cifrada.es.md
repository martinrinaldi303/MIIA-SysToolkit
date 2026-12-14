[English](0017-se-retira-la-memoria-cifrada.md) · **Español**

# ADR 0017: Se retira la memoria cifrada

Reemplaza al ADR 0015.

## Contexto

El 2026-12-10 Martín probó la memoria cifrada en su equipo. Crear el contenedor tardó mucho: escribir 1 GB en el USB 2.0 (exFAT no admite archivos dispersos), más `luksFormat`. En medio hubo un corte de luz y quedó `MIIA/data.luks.partial` (1 GB) sin terminar. La memoria original no se tocó: la base pasó `integrity_check` y `chkdsk` no encontró problemas en la unidad.

Su conclusión: tarda mucho y aporta muy poco. Pidió sacarlo.

## Decisión

- Se borran `miia/database/encrypted.py`, sus tests y la oferta al arrancar. La memoria vuelve a ser la carpeta `MIIA/data/` sin cifrar (ADR 0009).
- El `data.luks.partial` que quedó en la unidad se borra a mano, con aprobación de Martín.

## Consecuencias

- La memoria (equipos revisados y hallazgos) es legible si se pierde el USB. Queda como limitación documentada (auditoría §7.2).
- Mitigaciones que siguen vigentes:
  - redacción de números de serie, WWN, UUID y MAC en informes y en la auditoría;
  - en Tails no se escribe nada en la unidad.
