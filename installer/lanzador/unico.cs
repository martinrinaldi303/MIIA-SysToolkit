// Instalar-MIIA-<versión>.exe: el instalador completo en un solo archivo (ADR 0032).
//
// Lleva adentro el mismo zip firmado del release. Pide permiso de administrador, lo descomprime en
// una carpeta nueva a la que solo acceden los administradores, abre el asistente y al terminar la
// borra. No baja nada. El asistente verifica la firma del paquete, como siempre.
//
// Si al lado del .exe hay una carpeta «descargas», se usa: sirve para instalar sin Internet.
// Se compila con deploy/make_single.py.
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Instalador de MIIA SysToolkit")]
[assembly: AssemblyProduct("MIIA SysToolkit")]
[assembly: AssemblyFileVersion("@VERSION@.0")]
[assembly: AssemblyInformationalVersion("@VERSION@")]

static class Unico
{
    const int Cancelado = 1223;     // ERROR_CANCELLED: se rechazó el permiso

    [STAThread]
    static int Main()
    {
        Application.EnableVisualStyles();
        if (!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator))
            return PedirPermiso();
        string carpeta = null;
        try
        {
            carpeta = CarpetaPrivada();
            string raiz = Descomprimir(carpeta);
            return Abrir(raiz);
        }
        catch (Exception error)
        {
            return Avisar("No se pudo abrir el instalador. No se tocó ningún disco.\n"
                          + "The installer could not be opened. No disk was touched.\n\n" + error.Message);
        }
        finally
        {
            Borrar(carpeta);
        }
    }

    static int PedirPermiso()
    {
        try
        {
            ProcessStartInfo inicio = new ProcessStartInfo(Application.ExecutablePath);
            inicio.UseShellExecute = true;
            inicio.Verb = "runas";
            Process.Start(inicio);
            return 0;
        }
        catch (Win32Exception error)
        {
            if (error.NativeErrorCode != Cancelado) return Avisar(error.Message);
            return Avisar("Sin el permiso de administrador no se puede preparar el disco. No se tocó nada.\n\n"
                          + "Without administrator permission the disk cannot be prepared. Nothing was touched.");
        }
    }

    // Lo que hay adentro corre como administrador: ningún otro programa tiene que poder cambiarlo.
    static string CarpetaPrivada()
    {
        DirectorySecurity permisos = new DirectorySecurity();
        permisos.SetAccessRuleProtection(true, false);
        foreach (WellKnownSidType quien in new[] { WellKnownSidType.BuiltinAdministratorsSid, WellKnownSidType.LocalSystemSid })
            permisos.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(quien, null), FileSystemRights.FullControl,
                InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit, PropagationFlags.None, AccessControlType.Allow));
        string temporal = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "Temp");
        string carpeta = Path.Combine(temporal, "MIIA-" + Guid.NewGuid().ToString("N"));
        if (Directory.Exists(carpeta)) throw new IOException(carpeta);
        Directory.CreateDirectory(carpeta, permisos);
        return carpeta;
    }

    static string Descomprimir(string carpeta)
    {
        Exception falla = null;
        using (Form ventana = Espera())
        {
            Thread tarea = new Thread(delegate()
            {
                try { Extraer(carpeta); }
                catch (Exception error) { falla = error; }
                ventana.BeginInvoke(new MethodInvoker(ventana.Close));
            });
            ventana.Shown += delegate { tarea.Start(); };
            Application.Run(ventana);
            tarea.Join();
        }
        if (falla != null) throw new IOException(falla.Message, falla);
        string[] raices = Directory.GetDirectories(carpeta);
        if (raices.Length != 1) throw new IOException("paquete inesperado / unexpected package");
        return raices[0];
    }

    static void Extraer(string carpeta)
    {
        string limite = carpeta + Path.DirectorySeparatorChar;
        using (Stream datos = Assembly.GetExecutingAssembly().GetManifestResourceStream("paquete.zip"))
        using (ZipArchive zip = new ZipArchive(datos, ZipArchiveMode.Read))
            foreach (ZipArchiveEntry entrada in zip.Entries)
            {
                string destino = Path.GetFullPath(Path.Combine(carpeta, entrada.FullName));
                if (!destino.StartsWith(limite, StringComparison.OrdinalIgnoreCase)) throw new IOException(entrada.FullName);
                if (entrada.FullName.EndsWith("/")) continue;
                Directory.CreateDirectory(Path.GetDirectoryName(destino));
                using (Stream origen = entrada.Open())
                using (FileStream archivo = new FileStream(destino, FileMode.CreateNew))
                    origen.CopyTo(archivo);
            }
    }

    static Form Espera()
    {
        Form ventana = new Form();
        ventana.Text = "MIIA SysToolkit";
        ventana.Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ventana.FormBorderStyle = FormBorderStyle.FixedDialog;
        ventana.StartPosition = FormStartPosition.CenterScreen;
        ventana.ControlBox = false;
        ventana.ClientSize = new System.Drawing.Size(380, 90);
        Label texto = new Label();
        texto.Text = "Abriendo el instalador… / Opening the installer…";
        texto.SetBounds(20, 18, 340, 20);
        ProgressBar barra = new ProgressBar();
        barra.Style = ProgressBarStyle.Marquee;
        barra.SetBounds(20, 46, 340, 18);
        ventana.Controls.Add(texto);
        ventana.Controls.Add(barra);
        return ventana;
    }

    static int Abrir(string raiz)
    {
        string opciones = "-I -B \"" + Path.Combine(raiz, "instalar.py") + "\" --ventanas";
        string descargas = Path.Combine(Path.GetDirectoryName(Application.ExecutablePath), "descargas");
        if (Directory.Exists(descargas)) opciones += " --descargas \"" + descargas + "\"";
        ProcessStartInfo inicio = new ProcessStartInfo(Path.Combine(raiz, "python", "pythonw.exe"), opciones);
        inicio.UseShellExecute = false;
        inicio.WorkingDirectory = raiz;
        using (Process asistente = Process.Start(inicio))
        {
            asistente.WaitForExit();
            return asistente.ExitCode;
        }
    }

    static void Borrar(string carpeta)
    {
        for (int i = 0; carpeta != null && i < 10 && Directory.Exists(carpeta); i++)
        {
            try { Directory.Delete(carpeta, true); }
            catch (IOException) { Thread.Sleep(500); }
            catch (UnauthorizedAccessException) { Thread.Sleep(500); }
        }
    }

    static int Avisar(string texto)
    {
        MessageBox.Show(texto, "MIIA SysToolkit", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        return 1;
    }
}
