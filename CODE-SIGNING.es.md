[English](CODE-SIGNING.md) · **Español**

# Política de firma de código

El instalador para Windows (`Instalar-MIIA-X.Y.Z.exe`) se firma con un certificado de firma de código. La firma permite comprobar que el archivo es el que publicó este proyecto y que nadie lo cambió después.

Firma gratuita de código provista por [SignPath.io](https://about.signpath.io), certificado de [SignPath Foundation](https://signpath.org).

## Qué se firma

- Solo los archivos que se compilan desde este repositorio, en GitHub Actions, con el workflow [`.github/workflows/exe-windows.yml`](.github/workflows/exe-windows.yml).
- No se firma nada compilado en una computadora personal ni programas de terceros.
- Se firma solo lo que se publica en las [versiones de GitHub](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases) de este proyecto.

## Roles

El proyecto lo mantiene una sola persona.

| Rol | Quién |
|---|---|
| Autor y responsable del código (*committer*, *reviewer*) | [martinrinaldi303](https://github.com/martinrinaldi303) |
| Aprueba cada pedido de firma (*approver*) | [martinrinaldi303](https://github.com/martinrinaldi303) |

La cuenta de GitHub del responsable usa verificación en dos pasos. Cada pedido de firma se aprueba a mano.

## Privacidad

- MIIA corre sin Internet. No manda datos, informes ni estadísticas a ningún servidor.
- El instalador usa Internet solo para lo que el usuario elige: bajar Ventoy y los modelos de IA. Los baja de sus fuentes oficiales y comprueba cada archivo con su SHA-256. Las ISO las copia de la computadora del usuario.
- El historial de MIIA queda en el pendrive del usuario y no sale de ahí.

## Además de esta firma

El programa que va en el pendrive tiene su propia firma, con la clave del proyecto. MIIA la comprueba al arrancar ([ADR 0014](docs/adr/0014-firma-del-runtime.es.md)). Para reportar un problema de seguridad, ver [SECURITY.md](SECURITY.es.md).
