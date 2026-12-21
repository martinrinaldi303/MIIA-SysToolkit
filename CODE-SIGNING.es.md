[English](CODE-SIGNING.md) · **Español**

# Política de firma de código

**El instalador para Windows (`Instalar-MIIA-X.Y.Z.exe`) todavía no tiene un certificado de firma de código.** SmartScreen, de Windows, puede mostrar un aviso al abrirlo. La idea es firmarlo más adelante; mientras tanto, comprobá el archivo con su SHA-256.

## Cómo comprobar el instalador

1. Descargalo solo de las [versiones de GitHub](https://github.com/martinrinaldi303/MIIA-SysToolkit/releases) de este proyecto o de [la página](https://toolkit.miiaia.com/).
2. En PowerShell, ejecutá `Get-FileHash .\Instalar-MIIA-X.Y.Z.exe` con la versión que bajaste.
3. Compará el resultado con el archivo `.sha256` publicado en la misma versión. Si no coincide, no abras el instalador.

## Qué se va a firmar

Cuando haya un certificado:

- Se van a firmar solo los archivos que se compilen desde este repositorio, en GitHub Actions, con el workflow [`.github/workflows/exe-windows.yml`](.github/workflows/exe-windows.yml).
- No se va a firmar nada compilado en una computadora personal ni programas de terceros.
- Cada pedido de firma se va a aprobar a mano, y esta página va a decir quién emitió el certificado.

## Roles

El proyecto lo mantiene una sola persona, [martinrinaldi303](https://github.com/martinrinaldi303), que es autor, revisa el código y va a aprobar los pedidos de firma.

## Privacidad

- MIIA corre sin Internet. No manda datos, informes ni estadísticas a ningún servidor.
- El instalador usa Internet solo para lo que el usuario elige: bajar Ventoy y los modelos de IA. Los baja de sus fuentes oficiales y comprueba cada archivo con su SHA-256. Las ISO las copia de la computadora del usuario.
- El historial de MIIA queda en el pendrive del usuario y no sale de ahí.

## La firma del programa del pendrive

El programa que va en el pendrive tiene su propia firma, con la clave del proyecto. MIIA la comprueba al arrancar ([ADR 0014](docs/adr/0014-firma-del-runtime.es.md)). Para reportar un problema de seguridad, ver [SECURITY.md](SECURITY.es.md).
