[English](0014-firma-del-runtime.md) · **Español**

# ADR 0014: Firma del runtime

## Contexto

La auditoría del 2026-12-10 (§7.1) marcó como el mayor riesgo abierto que alguien modifique el USB: los scripts corren con root. Martín pidió implementarla.

## Decisión

- **Firma.** `deploy/build_bundle.py` firma el runtime con Ed25519 (`miia/core/ed25519.py`): Python puro según el RFC 8032, verificado con sus vectores de prueba. Escribe en `runtime/`:
  - `MANIFEST.json`: el sha256 de cada archivo;
  - `MANIFEST.sig`: la firma del manifiesto;
  - `firma.pub`: la clave pública.
- **Clave privada.** Se crea con `deploy/signing_key.py nueva` y vive en la PC de desarrollo (`~/.miia-firma/miia-firma.key`): nunca va a la unidad ni al repo, y el script se niega a crearla dentro del repo. Huella actual: `8E03 3CD8 7FC9 3309 56FB E20E D04C 46A1`.
- **Al arrancar** (`miia/core/integrity.py`), MIIA verifica la firma y todos los archivos (cambiados, faltantes y agregados), y muestra la huella para compararla con la anotada fuera del USB.
  - En la unidad (`MIIA/runtime` junto a `miia.sh`) la firma es obligatoria: un runtime sin firma cuenta como modificado.
  - Si la verificación falla, la política solo permite R0/R1 sin privilegios.
- **Al ejecutar.** Con la firma verificada, cada herramienta se copia a un directorio privado en RAM, verificando cada archivo contra el manifiesto, y se ejecuta esa copia. Si el archivo de la unidad cambió después del arranque, no se ejecuta.

## Consecuencias

- **Límite:** quien puede escribir en la unidad puede reemplazar también la clave, el verificador y `miia.sh`. Contra eso solo protege comparar la huella con una anotada fuera del USB. Sí se detectan corrupciones, cambios parciales y cambios entre el arranque y la ejecución.
- **Fuera de la firma:**
  - `config/miia.toml` (lo edita el usuario) y `miia.sh` quedan fuera.
  - Los binarios y modelos están cubiertos indirectamente: sus sha256 están en el catálogo firmado y se verifican al cargar.
- **Actualizaciones:** sin la clave no se pueden publicar. Si se pierde, se crea otra y cambia la huella.
- **`desktop_install`:** encuentra los paquetes del USB por la ruta del script. La copia en RAM enlaza `MIIA/packages` para que siga funcionando.
