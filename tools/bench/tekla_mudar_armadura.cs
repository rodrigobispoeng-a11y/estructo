// TK.4c a TK.4f: no modelo de teste aberto no Tekla (EST-...), muda as armaduras que o Estructo pôs numa peça. Chamado pelos `tekla_armaduras_*.py`.
//
//   tekla_mudar_armadura PECA POSICAO [bitola=16] [aco=CA-50] [passo=200 [meio]] [aba=100] [nova=REFORCO [sobe=250] [giro=45]] [parte=3] [limite=300] [apagar]
//
// `meio`: só a faixa do meio do grupo; `aba`: as pontas da barra sobem tanto; `nova`: põe na peça uma armadura feita no Tekla, 5 barras com a forma da
// posição sem o primeiro trecho, `sobe` mm acima dela, ou, com `giro`, 1,50 m retos no meio da peça, a tantos graus de x; `parte`: só as últimas barras do grupo mudam, e passam a outro grupo; `limite`: a primeira
// faixa do grupo cresce tanto, com o mesmo espaçamento, e a segunda começa dali.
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
        if (o.ContainsKey("nova")) return g != null && Nova(g, o["nova"], o.ContainsKey("sobe") ? Numero(o["sobe"]) : 250.0, o.ContainsKey("giro") ? Numero(o["giro"]) : double.NaN);
        if (o.ContainsKey("parte")) return g != null && Parte(g, int.Parse(o["parte"]), o);
        if (o.ContainsKey("limite")) return g != null && Limite(g, Numero(o["limite"]));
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

    static Vector Direcao(RebarGroup g) { return new Vector(new Vector(g.EndPoint - g.StartPoint).GetNormal()); }

    static bool Parte(RebarGroup g, int quantas, Dictionary<string, string> o)
    {
        List<double> todos = g.Spacings.Cast<double>().ToList();
        if (quantas < 1 || quantas > todos.Count) return false;
        string id = "", enviada = "";
        g.GetUserProperty("ESTRUCTO_ID", ref id);
        g.GetUserProperty("ESTRUCTO_GEO", ref enviada);
        Vector u = Direcao(g);
        int ficam = todos.Count - quantas;                      // espaços que ficam no grupo de antes
        double ate = todos.Take(ficam).Sum(), anda = todos.Take(ficam + 1).Sum();
        Point fim = new Point(g.EndPoint);
        var formas = g.Polygons.Cast<Polygon>().Select(p => p.Points.Cast<Point>().Select(q => new Point(q)).ToList()).ToList();

        var n = new RebarGroup();
        n.Father = g.Father;
        n.Name = g.Name;
        n.Grade = o.ContainsKey("aco") ? o["aco"] : g.Grade;
        n.Size = o.ContainsKey("bitola") ? o["bitola"] : g.Size;
        n.Class = g.Class;
        n.NumberingSeries = g.NumberingSeries;
        n.RadiusValues = g.RadiusValues;
        n.OnPlaneOffsets = g.OnPlaneOffsets;
        n.FromPlaneOffset = g.FromPlaneOffset;
        n.StartFromPlaneOffset = g.StartFromPlaneOffset;
        n.EndFromPlaneOffset = g.EndFromPlaneOffset;
        n.StirrupType = g.StirrupType;
        n.StartHook = g.StartHook;
        n.EndHook = g.EndHook;
        n.StartPointOffsetType = g.StartPointOffsetType;
        n.EndPointOffsetType = g.EndPointOffsetType;
        n.StartPointOffsetValue = g.StartPointOffsetValue;
        n.EndPointOffsetValue = g.EndPointOffsetValue;
        foreach (List<Point> f in formas)
        {
            var p = new Polygon();
            foreach (Point q in f) p.Points.Add(new Point(q + u * anda));
            n.Polygons.Add(p);
        }
        n.StartPoint = new Point(g.StartPoint + u * anda);
        n.EndPoint = fim;
        n.SpacingType = g.SpacingType;
        n.ExcludeType = BaseRebarGroup.ExcludeTypeEnum.EXCLUDE_TYPE_NONE;
        n.Spacings = new ArrayList(todos.Skip(ficam + 1).ToArray());
        if (quantas == 1 || ficam < 1) return false;            // sobra uma barra só, que no Tekla é outro tipo de objeto
        g.Spacings = new ArrayList(todos.Take(ficam).ToArray());
        g.EndPoint = new Point(g.StartPoint + u * ate);
        if (!g.Modify() || !n.Insert()) return false;
        n.SetUserProperty("ESTRUCTO_ID", id);
        n.SetUserProperty("ESTRUCTO_GEO", enviada);
        return true;
    }

    static bool Limite(RebarGroup g, double cresce)
    {
        List<double> todos = g.Spacings.Cast<double>().ToList();
        int um = todos.FindIndex(v => v <= 1.0);                // a barra repetida entre as faixas
        if (um < 1) return false;
        int dois = um + 1;
        while (dois < todos.Count && todos[dois] > 1.0) dois++;
        double passo = todos[0], segundo = todos[um + 1];
        int mais = Math.Max(1, (int)Math.Round(cresce / passo));
        double resto = todos.Skip(um + 1).Take(dois - um - 1).Sum() - mais * passo;
        if (resto < segundo) return false;
        int vaos = Math.Max(1, (int)Math.Round(resto / segundo));
        g.Spacings = new ArrayList(todos.Take(um).Concat(Enumerable.Repeat(passo, mais)).Concat(new[] { todos[um] })
            .Concat(Enumerable.Repeat(resto / vaos, vaos)).Concat(todos.Skip(dois)).ToArray());
        return g.Modify();
    }

    static bool Nova(RebarGroup g, string nome, double sobe, double giro)
    {
        var forma = new Polygon();
        foreach (Point q in ((Polygon)g.Polygons[0]).Points.Cast<Point>().Skip(1)) forma.Points.Add(new Point(q.X, q.Y, q.Z + sobe));
        var fila = new Vector(new Vector(g.EndPoint - g.StartPoint).GetNormal());
        if (!double.IsNaN(giro))
        {
            // o trecho mais longo da posição diz a altura; o meio da fila dela, o meio da peça
            List<Point> todos = ((Polygon)g.Polygons[0]).Points.Cast<Point>().ToList();
            int k = Enumerable.Range(0, todos.Count - 1).OrderByDescending(i => Distance.PointToPoint(todos[i], todos[i + 1])).First();
            Vector meia = new Vector(g.EndPoint - g.StartPoint) * 0.5;
            var c = new Point((todos[k].X + todos[k + 1].X) / 2 + meia.X, (todos[k].Y + todos[k + 1].Y) / 2 + meia.Y, todos[k].Z + sobe);
            double a = giro * Math.PI / 180.0;
            var u = new Vector(Math.Cos(a), Math.Sin(a), 0.0);
            fila = new Vector(-Math.Sin(a), Math.Cos(a), 0.0);
            c = new Point(c - fila * 400.0);
            forma = new Polygon();
            forma.Points.Add(new Point(c - u * 750.0));
            forma.Points.Add(new Point(c + u * 750.0));
        }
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
        n.EndPoint = new Point(n.StartPoint + fila * 800.0);
        n.SpacingType = g.SpacingType;
        n.ExcludeType = BaseRebarGroup.ExcludeTypeEnum.EXCLUDE_TYPE_NONE;
        n.Spacings = new ArrayList { 200.0, 200.0, 200.0, 200.0 };
        return n.Insert();
    }
}
