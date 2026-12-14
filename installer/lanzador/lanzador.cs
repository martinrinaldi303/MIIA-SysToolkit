// Instalar-MIIA.exe: abre el asistente con ventanas (ADR 0030).
//
// Existe para que el instalador tenga el ícono de MIIA: un .cmd no puede tener uno propio.
// Hace lo mismo que Instalar-alternativo.cmd: pide permiso de administrador y abre el Python oficial
// que viene en la carpeta python. No baja nada, no escribe nada y no recibe opciones.
//
// Se compila con deploy/make_launcher.py.
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Instalador de MIIA SysToolkit")]
[assembly: AssemblyProduct("MIIA SysToolkit")]
[assembly: AssemblyInformationalVersion("fuente @FUENTE@")]

static class Lanzador
{
    const int Cancelado = 1223;     // ERROR_CANCELLED: se rechazó el permiso

    [STAThread]
    static int Main()
    {
        string carpeta = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(carpeta, "python", "pythonw.exe");
        string programa = Path.Combine(carpeta, "instalar.py");
        if (!File.Exists(python) || !File.Exists(programa))
            return Avisar("Faltan archivos del instalador.\n\nDescomprimí el zip completo y abrí "
                          + "Instalar-MIIA desde esa carpeta.", 2);
        try
        {
            ProcessStartInfo inicio = new ProcessStartInfo(python, "-I -B \"" + programa + "\" --ventanas");
            inicio.UseShellExecute = true;
            inicio.Verb = "runas";
            inicio.WorkingDirectory = carpeta;
            Process.Start(inicio);
            return 0;
        }
        catch (Win32Exception error)
        {
            if (error.NativeErrorCode == Cancelado)
                return Avisar("Sin el permiso de administrador no se puede preparar el disco.\n\nNo se tocó nada.", 1);
            return Avisar("No se pudo abrir el instalador: " + error.Message
                          + "\n\nProbá con Instalar-alternativo.cmd.", 1);
        }
    }

    static int Avisar(string texto, int codigo)
    {
        MessageBox.Show(texto, "MIIA SysToolkit", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        return codigo;
    }
}
