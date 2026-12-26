// Gera pelo Tekla aberto os arquivos NC das peças pedidas (BP.2e), uma pasta por peça, sem mudar o modelo.
//   TeklaNC PASTA MODELO_NC GUID [GUID...]
using System;
using System.IO;
using System.Reflection;
using System.Text;
using Tekla.Structures.Model;
using Tekla.Structures.Model.Operations;

static class TeklaNC
{
    [STAThread]
    static int Main(string[] a)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        string bin = Environment.GetEnvironmentVariable("ESTRUCTO_TEKLA_BIN") ?? "";
        AppDomain.CurrentDomain.AssemblyResolve += delegate(object s, ResolveEventArgs e)
        {
            string arquivo = Path.Combine(bin, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(arquivo) ? Assembly.LoadFrom(arquivo) : null;
        };
        try { return Gerar(a); }
        catch (Exception erro) { Console.Error.WriteLine(erro); return 1; }
    }

    static int Gerar(string[] a)
    {
        Model m = new Model();
        if (!m.GetConnectionStatus() || !m.GetInfo().ModelName.StartsWith("EST-")) { Console.Error.WriteLine("Abra um modelo EST-."); return 2; }
        for (int k = 2; k < a.Length; k++)
        {
            string pasta = Path.Combine(a[0], (k - 1).ToString()) + Path.DirectorySeparatorChar;
            Directory.CreateDirectory(pasta);
            bool ok = Operation.CreateNCFilesByPartId(a[1], pasta, m.GetIdentifierByGUID(a[k]));
            Console.WriteLine((k - 1) + " " + a[k] + " " + (ok ? "gerado" : "recusado"));
        }
        return 0;
    }
}
