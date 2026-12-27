// TK.4c: no modelo de teste aberto no Tekla (EST-...), muda as armaduras que o Estructo pôs numa peça. Chamado por `tekla_armaduras_mudadas.py`.
//
//   tekla_mudar_armadura PECA POSICAO [bitola=16] [aco=CA-50] [passo=200] [apagar]
//
// Em C#, e não em PowerShell: lá, o bloco de script que acha as bibliotecas falha nas threads do Tekla e o canal com ele trava (26/12/2026).
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using AssemblyName = System.Reflection.AssemblyName;
using System.Text;
using Tekla.Structures.Model;

static class Programa
{
    static int Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        string bin = Environment.GetEnvironmentVariable("ESTRUCTO_TEKLA_BIN") ?? "";
        AppDomain.CurrentDomain.AssemblyResolve += delegate(object s, ResolveEventArgs e)
        {
            string arquivo = Path.Combine(bin, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(arquivo) ? System.Reflection.Assembly.LoadFrom(arquivo) : null;
        };
        try { return Mudanca.Fazer(args); }
        catch (Exception erro) { Console.Error.WriteLine(erro.ToString()); return 1; }
    }
}

static class Mudanca
{
    public static int Fazer(string[] a)
    {
        var m = new Model();
        if (!m.GetConnectionStatus() || !m.GetInfo().ModelName.StartsWith("EST-")) { Console.Error.WriteLine("abra um modelo de teste (EST-...)"); return 2; }
        Dictionary<string, string> o = a.Skip(2).Select(q => q.Split('=')).ToDictionary(q => q[0], q => q.Length > 1 ? q[1] : "");
        var alvos = new List<Reinforcement>();
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Reinforcement) });
        while (en.MoveNext())
        {
            Reinforcement r = en.Current as Reinforcement;
            string id = "";
            Part peca = r == null ? null : r.Father as Part;
            if (peca == null || !r.GetUserProperty("ESTRUCTO_ID", ref id) || id == "" || r.Name != a[1]) continue;
            if (peca.Name == a[0] || (peca.Select() && peca.Name == a[0])) alvos.Add(r);
        }
        int n = alvos.Count(r => Mexer(r, o));
        m.CommitChanges();
        Console.WriteLine(n + " de " + alvos.Count + " armaduras mexidas");
        return n > 0 && n == alvos.Count ? 0 : 1;
    }

    static bool Mexer(Reinforcement r, Dictionary<string, string> o)
    {
        if (o.ContainsKey("apagar")) return r.Delete();
        RebarGroup g = r as RebarGroup;
        SingleRebar s = r as SingleRebar;
        if (o.ContainsKey("bitola")) { if (g != null) g.Size = o["bitola"]; else if (s != null) s.Size = o["bitola"]; }
        if (o.ContainsKey("aco")) r.Grade = o["aco"];
        if (o.ContainsKey("passo") && g != null)
        {
            double total = g.Spacings.Cast<double>().Sum(), passo = double.Parse(o["passo"], CultureInfo.InvariantCulture);
            int vaos = Math.Max(1, (int)Math.Round(total / passo));
            g.Spacings = new ArrayList(Enumerable.Repeat(total / vaos, vaos).ToArray());
        }
        return r.Modify();
    }
}
