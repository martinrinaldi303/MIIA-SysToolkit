[English](0030-lanzador-con-icono.md) · **Español**

# ADR 0030: Un `.exe` con ícono para abrir el instalador en Windows

Estado: **Aceptada** (Martín, 2026-12-13: «agregá el ícono al instalador»).

## Contexto

En el Explorador, `Instalar-MIIA.cmd` se ve con el ícono genérico de los scripts. Windows no permite darle otro a un `.cmd`, y un acceso directo guarda rutas absolutas: se rompe al descomprimir el paquete en otra carpeta.

## Decisión

- **`Instalar-MIIA.exe`**, un lanzador chico en C# (`installer/lanzador/lanzador.cs`) con el ícono de MIIA. Solo pide el permiso de administrador y abre el Python oficial de la carpeta `python`, igual que el `.cmd`.
- **Se compila con lo que trae Windows** (.NET Framework 4), sin bajar nada: `python deploy/make_launcher.py`.
- **El `.exe` se versiona**, así el paquete se arma igual en cualquier sistema. Lleva adentro el hash de su código, y un test comprueba que sea el del repo.
- **El `.cmd` queda** como `Instalar-alternativo.cmd`, por si el antivirus o una política del equipo no dejan abrir el `.exe`.

## Consecuencias

- El `.exe` no tiene firma de Microsoft (los certificados son pagos). Descargado de Internet, SmartScreen puede mostrar «Windows protegió su PC», y algún antivirus puede desconfiar. Hay que explicarlo en la página de descarga.
- La ventana de permiso sigue mostrando Python, que sí está firmado.
- El hash guardado prueba que se compiló después del último cambio del código, no que el binario sea ese código. Quien desconfíe puede compilarlo o usar el `.cmd`.
