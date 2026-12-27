// TK.4c e TK.4d: no modelo de teste aberto no Tekla (EST-...), muda as armaduras que o Estructo pôs numa peça. Chamado pelos `tekla_armaduras_*.py`.
//
//   tekla_mudar_armadura PECA POSICAO [bitola=16] [aco=CA-50] [passo=200 [meio]] [aba=100] [nova=REFORCO] [apagar]
//
// `meio`: só a faixa do meio do grupo; `aba`: as pontas da barra sobem tanto; `nova`: põe na peça uma armadura feita no Tekla, 5 barras com a forma da
// posição sem o primeiro trecho, 250 mm acima dela.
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
using Tekla.Structures.Geometry3d;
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
        if (o.ContainsKey("nova")) return g != null && Nova(g, o["nova"]);
        if (o.ContainsKey("aba"))
        {
            double sobe = Numero(o["aba"]);
            foreach (Polygon p in g != null ? g.Polygons.Cast<Polygon>() : new[] { s.Polygon })
            {
                ((Point)p.Points[0]).Z += sobe;
                ((Point)p.Points[p.Points.Count - 1]).Z += sobe;
            }
        }
        if (o.ContainsKey("bitola")) { if (g != null) g.Size = o["bitola"]; else if (s != null) s.Size = o["bitola"]; }
        if (o.ContainsKey("aco")) r.Grade = o["aco"];
        if (o.ContainsKey("passo") && g != null)
        {
            List<double> todos = g.Spacings.Cast<double>().ToList();
            int de = 0, ate = todos.Count;
            if (o.ContainsKey("meio"))
            {
                // as faixas se separam na barra repetida (espaço 0); o espaço que fecha a conta no meio da faixa é um pouco diferente dos outros
                de = ate = todos.Count / 2;
                while (de > 0 && todos[de - 1] > 1.0) de--;
                while (ate < todos.Count && todos[ate] > 1.0) ate++;
            }
            double total = todos.Skip(de).Take(ate - de).Sum();
            int vaos = Math.Max(1, (int)Math.Round(total / Numero(o["passo"])));
            g.Spacings = new ArrayList(todos.Take(de).Concat(Enumerable.Repeat(total / vaos, vaos)).Concat(todos.Skip(ate)).ToArray());
        }
        return r.Modify();
    }

    static double Numero(string t) { return double.Parse(t, CultureInfo.InvariantCulture); }

    static bool Nova(RebarGroup g, string nome)
    {
        var forma = new Polygon();
        foreach (Point q in ((Polygon)g.Polygons[0]).Points.Cast<Point>().Skip(1)) forma.Points.Add(new Point(q.X, q.Y, q.Z + 250.0));
        var n = new RebarGroup();
        n.Father = g.Father;
        n.Name = nome;
        n.Grade = g.Grade;
        n.Size = g.Size;
        n.Class = 6;
        n.NumberingSeries = new NumberingSeries(nome, 1);
        n.RadiusValues = g.RadiusValues;
        n.OnPlaneOffsets = g.OnPlaneOffsets;
        n.FromPlaneOffset = n.StartFromPlaneOffset = n.EndFromPlaneOffset = 0.0;
        n.StirrupType = g.StirrupType;
        n.StartPointOffsetType = n.EndPointOffsetType = Reinforcement.RebarOffsetTypeEnum.OFFSET_TYPE_COVER_THICKNESS;
        n.StartPointOffsetValue = n.EndPointOffsetValue = 0.0;
        n.Polygons.Add(forma);
        n.StartPoint = new Point((Point)forma.Points[0]);
        n.EndPoint = new Point(n.StartPoint + new Vector(new Vector(g.EndPoint - g.StartPoint).GetNormal() * 800.0));
        n.SpacingType = g.SpacingType;
        n.ExcludeType = BaseRebarGroup.ExcludeTypeEnum.EXCLUDE_TYPE_NONE;
        n.Spacings = new ArrayList { 200.0, 200.0, 200.0, 200.0 };
        return n.Insert();
    }
}
