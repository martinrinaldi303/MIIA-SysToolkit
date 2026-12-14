[English](0015-memoria-cifrada.md) · **Español**

# ADR 0015: Memoria cifrada con LUKS

## Contexto

La memoria persistente (ADR 0009) guarda en el USB qué equipos se revisaron y qué se encontró. Si se pierde el USB, eso queda legible. La stdlib de Python no trae cifrado (auditoría §7.2). Martín eligió un contenedor de 1 GB y migrar la memoria actual.

## Decisión

- **Contenedor.** `MIIA/data.luks`: un archivo de 1 GB con LUKS2 y ext4 adentro. Lo crea y lo abre `cryptsetup` (`miia/database/encrypted.py`), y se monta en `/run/miia-data` con `nodev,nosuid,noexec`.
- **Contraseña.** La pide `cryptsetup` en la terminal: MIIA nunca la lee ni la guarda.
- **Primera vez en Linux.** Si no hay contenedor, MIIA ofrece crearlo, por defecto que no.
  - Si Martín acepta: escribe el archivo (exFAT no admite archivos dispersos), `luksFormat --verify-passphrase`, ext4, copia `data/` adentro (sin los candados de sesión) y deja la carpeta original como `data.sin-cifrar/`. MIIA no la borra.
  - Si dice que no, deja `data/.sin-cifrado` y no vuelve a preguntar.
- **Con contenedor:** lo abre al arrancar. Si la contraseña es incorrecta o falta `cryptsetup` o root, usa memoria temporal en RAM y nunca la carpeta sin cifrar.
- **Al salir:** desmonta y cierra el contenedor. Si otra MIIA lo está usando, el desmontaje falla y queda abierto para ella.
- **Sin oferta:** no se ofrece en Tails, con `data_dir` configurado, fuera de la unidad, mientras otra MIIA usa la memoria, ni si faltan `cryptsetup`, `mkfs.ext4` o `mount`.

## Consecuencias

- Si se olvida la contraseña, la memoria no se recupera.
- Hace falta root (o `sudo` sin contraseña, como en los live) y `cryptsetup` en la distro. Sin eso, la memoria es temporal mientras exista el contenedor.
- **Copia sin cifrar:** `data.sin-cifrar/` queda legible hasta que Martín la borre. Borrar un archivo en exFAT no lo sobrescribe, así que los datos podrían recuperarse del USB.
- **Sin probar en Linux todavía:** los tests usan comandos falsos y prueban la orquestación (orden, recuperación ante errores, nada se pierde).
