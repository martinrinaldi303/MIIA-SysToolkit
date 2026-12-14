[English](SECURITY.md) · **Español**

# Seguridad

MIIA SysToolkit corre herramientas con privilegios de root sobre equipos ajenos, así que los problemas de seguridad se toman en serio. Gracias por avisar.

## Cómo reportar una vulnerabilidad

**No abras un issue público.** Reportala en privado desde la pestaña **Security → Report a vulnerability** del repositorio en GitHub (aviso privado de vulnerabilidades).

Incluí, si podés:

- qué parte afecta (archivo o herramienta) y en qué versión o commit;
- cómo reproducirla, en qué distro live y si fue vía Ventoy o con la ISO directa;
- qué permite hacer (ejecutar comandos, saltear una confirmación, leer datos, etc.).

Es un proyecto de una sola persona: la respuesta puede tardar algunos días. Cuando esté corregida, se publica el aviso con el crédito para quien la reportó, si quiere figurar.

## Qué se considera vulnerabilidad

- Que el texto de la IA, la salida de una herramienta, un archivo del equipo revisado o un nombre de archivo termine ejecutando un comando, o cambie los argumentos de uno (inyección).
- Saltear la política de riesgos (R0-R4) o la confirmación: por ejemplo, que la IA dispare una operación R4 o que algo se ejecute sin el permiso pedido.
- Que una herramienta escriba, borre o modifique algo fuera de lo que declara su manifiesto.
- Saltear la verificación de la firma del runtime sin reemplazar la clave pública (ver abajo).
- Que datos del equipo revisado (números de serie, MAC, rutas excluidas) aparezcan en informes o registros cuando deberían ocultarse.

## Limitaciones conocidas (no son vulnerabilidades nuevas)

Están documentadas en [`docs/auditoria-2026-12-10.md`](docs/auditoria-2026-12-10.es.md) y en los ADR:

- Quien puede escribir en el USB puede reemplazar el runtime, la clave pública y el verificador (ADR 0014). La protección es comparar la huella que muestra MIIA al arrancar con la publicada acá.
- La memoria persistente del USB no está cifrada (ADR 0017).
- Los modelos chicos de IA pueden elegir mal la tarea. Por eso la IA nunca ejecuta: solo propone, y MIIA muestra el plan y pide confirmación.

## Firma de las versiones

Las versiones del runtime se firman con Ed25519 (ADR 0014). Huella de la clave pública:

```
8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1
```

Si MIIA muestra otra huella al arrancar, o dice "NO VERIFICADA", no uses ese USB para nada que pida root.
