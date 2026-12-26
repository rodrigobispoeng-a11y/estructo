// Gera pelo Tekla aberto os arquivos NC das peças pedidas (BP.2e), uma pasta por peça, sem mudar o modelo. Espera que se
// numere o modelo no Tekla, porque ele só exporta com a numeração em dia.
//   TeklaNC MODELO SEGUNDOS PASTA MODELO_NC GUID [GUID...]
using System;
using System.IO;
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
            string arquivo = Path.Combine(bin, new System.Reflection.AssemblyName(e.Name).Name + ".dll");
            return File.Exists(arquivo) ? System.Reflection.Assembly.LoadFrom(arquivo) : null;
        };
        try { return Gerar(a); }
        catch (Exception erro) { Console.Error.WriteLine(erro); return 1; }
    }

    // o Tekla dá o nome do arquivo, com a extensão
    static string Aberto(Model m)
    {
        string nome = m.GetInfo().ModelName ?? "";
        return nome.EndsWith(".db1", StringComparison.OrdinalIgnoreCase) ? nome.Substring(0, nome.Length - 4) : nome;
    }

    static int Gerar(string[] a)
    {
        Model m = new Model();
        if (!m.GetConnectionStatus() || Aberto(m) != a[0]) { Console.Error.WriteLine("Abra o modelo " + a[0] + "."); return 2; }
        DateTime fim = DateTime.Now.AddSeconds(int.Parse(a[1]));
        while (!Operation.IsNumberingUpToDateAll())
        {
            if (DateTime.Now > fim) { Console.Error.WriteLine("O modelo não foi numerado a tempo."); return 3; }
            System.Threading.Thread.Sleep(2000);
        }
        if (Aberto(m) != a[0]) { Console.Error.WriteLine("O modelo aberto mudou."); return 2; }
        for (int k = 4; k < a.Length; k++)
        {
            string pasta = Path.Combine(a[2], (k - 3).ToString()) + Path.DirectorySeparatorChar;
            Directory.CreateDirectory(pasta);
            string dstv;
            bool ok = Operation.CreateNCFilesByPartId(a[3], pasta, m.GetIdentifierByGUID(a[k]), out dstv, false, "", false, "");
            Console.WriteLine((k - 3) + " " + a[k] + " " + (ok ? "gerado" : "recusado") + "\n" + dstv);
        }
        return 0;
    }
}
