[English](0004-risk-levels-policy.md) · **Español**

# ADR 0004: Niveles de riesgo R0-R4 y confirmación propia de MIIA

## Contexto
En las ISO live, `sudo` suele no pedir contraseña y Puppy corre como root, así que los privilegios del sistema no sirven como barrera de autorización. El usuario exige que las operaciones destructivas estén deshabilitadas por defecto y que la IA nunca las decida.

## Decisión
- Niveles R0 (lectura) a R4 (destructivo), definidos en `docs/architecture.md` §5.
- El `policy_engine` es una función pura `(PlanStep, ToolManifest, EnvironmentContext, Config, IntentSource) → Decision`, con decisiones `allow | confirm | confirm_strong | deny` y un motivo legible.
- R4: `deny` salvo `allow_destructive = true` en la configuración **y** origen `manual`. Aun así exige `confirm_strong` (tipear el dispositivo y su número de serie).
- La elevación (`sudo -n`) ocurre solo después de la confirmación y solo para manifiestos con `privilege: root`.

## Consecuencias
- La política se prueba exhaustivamente con tablas de casos.
- Un error del modelo o de las reglas nunca alcanza R4.
