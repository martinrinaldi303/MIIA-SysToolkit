[English](0026-asistente-con-ventanas.md) · **Español**

# ADR 0026: Asistente con ventanas para el instalador

Estado: **Aceptada** (pedido de Martín, 2026-12-12). Cambia los puntos 3 y 6 del [ADR 0024](0024-instalador-con-ventoy.es.md): la confirmación para borrar y la interfaz de texto. El resto sigue vigente.

## Contexto

Después de usar el instalador en modo texto, Martín pidió un asistente gráfico, en Windows y en Linux con escritorio: elegir el disco, la carpeta y las ISO con clics, apretar «Siguiente» y no escribir nada.

## Decisión

1. **Las mismas reglas, otra cara.** Los pasos están en `flow.Engine`; el modo texto (`flow.Installer`) y el asistente (`wizard.Wizard`) solo cambian cómo se pregunta. Se siguen ofreciendo solo discos USB, se baja todo antes de borrar y se relee el disco justo antes.

2. **Páginas y dibujo, separados.** `wizard.py` arma cada página y decide qué sigue. Las ventanas solo la dibujan y devuelven lo elegido, en otro proceso y con una línea JSON por mensaje (`window.py`). El motor acepta únicamente opciones que ofreció: un número de disco inventado, una opción deshabilitada o un borrado sin confirmar se rechazan.

3. **Windows: PowerShell con Windows Forms** (`ventanas.ps1`), que ya vienen con el sistema. El Python embebible no trae `tkinter`, y agregarlo sumaba binarios al paquete. `Instalar-MIIA.cmd` pide el permiso de administrador y abre el asistente sin consola.

4. **Linux: GTK 3 con `python3-gi`** (`gtk_ui.py`), que Ubuntu, Mint y Kali traen en su ISO. Las ventanas corren como el usuario, porque Wayland no deja abrirlas como root, y el motor corre aparte: `sudo` si no pide contraseña, como en las sesiones live, y si no `pkexec`.

5. **Borrar se confirma sin escribir.** Antes había que escribir el nombre del disco. En el asistente se muestra en rojo qué tiene el disco, hay que tildar «Entiendo: se borra todo lo que hay en…» con su nombre, y recién ahí se habilita el botón «Borrar e instalar». Enter no confirma en esa página. El modo texto sigue pidiendo el nombre.

6. **Nada se toca hasta confirmar.** Todas las preguntas van antes, se puede volver atrás, y la lista de discos se actualiza sola al conectar uno. Mientras Ventoy particiona no se puede cancelar; en los demás pasos, sí.

7. **El modo texto queda** para equipos sin escritorio (`--texto`) y como plan B: si las ventanas no abren, el instalador sigue en una consola.

## Consecuencias

- Hay dos dibujos (PowerShell y GTK) para las mismas páginas. Una página nueva se escribe una sola vez en `wizard.py`; un tipo de control nuevo hay que agregarlo en los dos.
- Las ISO que están en el disco que se va a borrar se rechazan: se perderían antes de copiarlas.
- En un Windows con las políticas de scripts bloqueadas por la organización, las ventanas no abren y se usa la consola.
- Tests: `tests/test_installer_window.py` recorre el asistente con una ventana simulada y un disco falso. El dibujo se prueba a mano: ver `docs/vm-testing.md`, sección 6.
