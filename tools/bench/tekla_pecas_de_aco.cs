// TK.7b: no modelo de teste aberto no Tekla (EST-...), cria um pórtico de aço ao lado do prédio, para conferir o template de desenho: dois pilares,
// duas vigas iguais com chapas de topo, enrijecedores e chapa de ligação com furos, parafusos de obra e soldas de fábrica. Não salva o modelo.
//
//   tekla_pecas_de_aco [x=25000] [y=0] [apagar=1]     (apagar: tira antes o pórtico de uma chamada anterior;
//   ESTRUCTO_TEKLA_BIN = pasta `bin` do Tekla; compilado por `ponte_windows.programa`)
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using AssemblyName = System.Reflection.AssemblyName;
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
        string primeira = Path.Combine(bin, "System.Runtime.CompilerServices.Unsafe.dll");      // sem ela o canal com o Tekla trava
        if (File.Exists(primeira)) System.Reflection.Assembly.LoadFrom(primeira);
        try { return Portico.Fazer(args); }
        catch (Exception erro) { Console.Error.WriteLine(erro.ToString()); return 1; }
    }
}

static class Portico
{
    static readonly string[] PERFIS = { "W310X38.7", "W310X38,7", "W12X26", "HEA300" };
    static readonly string[] ACOS = { "A572-GR.50", "A572", "A36" };
    static readonly string[] NOMES = { "VIGA", "PILAR", "CHAPA DE TOPO", "CHAPA DE LIGACAO", "ENRIJECEDOR" };
    const double T = 12.5, VAO = 6000.0;      // chapa de topo; entre eixos de pilares, mm

    public static int Fazer(string[] a)
    {
        var m = new Model();
        if (!m.GetConnectionStatus() || !m.GetInfo().ModelName.StartsWith("EST-")) { Console.Error.WriteLine("abra um modelo de teste (EST-...)"); return 2; }
        Dictionary<string, string> o = a.Select(q => q.Split('=')).ToDictionary(q => q[0], q => q[1]);
        double x0 = Numero(o, "x", 25000.0), y = Numero(o, "y", 0.0), x1 = x0 + VAO;
        m.GetWorkPlaneHandler().SetCurrentTransformationPlane(new TransformationPlane());

        if (o.ContainsKey("apagar")) Apagar(m);
        Beam p0 = Pilar(x0, y), p1 = Pilar(x1, y);
        double h = Caixa(p0, 'x'), b = Caixa(p0, 'y');
        foreach (double z in new[] { 3000.0, 6000.0 })
        {
            double xe = x0 + h / 2 + T, xd = x1 - h / 2 - T, meio = (xe + xd) / 2;
            Beam v = Barra(new Point(xe, y, z), new Point(xd, y, z), "VIGA", "VG", "V", Position.RotationEnum.TOP);
            Console.WriteLine("viga " + v.Profile.ProfileString + " alt " + Caixa(v, 'z') + " larg " + Caixa(v, 'y'));
            foreach (bool esquerda in new[] { true, false })
            {
                double x = esquerda ? xe - T / 2 : xd + T / 2;
                ContourPlate c = Chapa(T, "CHAPA DE TOPO", new Point(x, y - b / 2, z - h / 2 - 10), new Point(x, y + b / 2, z - h / 2 - 10),
                                       new Point(x, y + b / 2, z + h / 2 + 10), new Point(x, y - b / 2, z + h / 2 + 10));
                Soldar(v, c, 5.0);
                Furos(m, c, esquerda ? p0 : p1, new Point(x, y, z), new Vector(0, 1, 0), new Vector(0, 0, 1), 45.0, 70.0, true);
            }
            foreach (int lado in new[] { -1, 1 })
            {
                double de = y + lado * 4.0, ate = y + lado * (lado > 0 ? 145.0 : 78.0), hw = h / 2 - 12.0;
                ContourPlate c = Chapa(8.0, lado > 0 ? "CHAPA DE LIGACAO" : "ENRIJECEDOR", new Point(meio, de, z - hw), new Point(meio, ate, z - hw), new Point(meio, ate, z + hw), new Point(meio, de, z + hw));
                Soldar(v, c, 5.0);
                if (lado > 0) Furos(m, c, c, new Point(meio, y + 110.0, z), new Vector(0, 0, 1), new Vector(0, 1, 0), 40.0, 0.0, false);
            }
            Furos(m, v, v, new Point(xe + 1200.0, y, z), new Vector(1, 0, 0), new Vector(0, 0, 1), 40.0, 40.0, false);
        }
        Console.WriteLine("gravado " + m.CommitChanges());
        return 0;
    }

    static double Numero(Dictionary<string, string> o, string k, double padrao)
    {
        return o.ContainsKey(k) ? double.Parse(o[k], CultureInfo.InvariantCulture) : padrao;
    }

    // o pilar fica com a mesa virada para a viga: a maior medida da seção em x
    static Beam Pilar(double x, double y)
    {
        Beam p = Barra(new Point(x, y, 0), new Point(x, y, 7000.0), "PILAR", "PL", "C", Position.RotationEnum.FRONT);
        if (Caixa(p, 'x') < Caixa(p, 'y')) { p.Position.Rotation = Position.RotationEnum.TOP; p.Modify(); p.Select(); }
        Console.WriteLine("pilar " + p.Profile.ProfileString + " x " + Caixa(p, 'x') + " y " + Caixa(p, 'y'));
        return p;
    }

    static Beam Barra(Point de, Point ate, string nome, string conjunto, string peca, Position.RotationEnum giro)
    {
        foreach (string perfil in PERFIS)
            foreach (string aco in ACOS)
            {
                var v = new Beam(de, ate) { Name = nome, Class = "2" };
                v.Profile.ProfileString = perfil;
                v.Material.MaterialString = aco;
                v.Position.Plane = Position.PlaneEnum.MIDDLE;
                v.Position.Depth = Position.DepthEnum.MIDDLE;
                v.Position.Rotation = giro;
                Marcar(v, conjunto, peca);
                if (v.Insert() && v.Select() && Caixa(v, 'z') > 1.0) return v;
            }
        throw new Exception("o Tekla recusou os perfis " + string.Join(", ", PERFIS));
    }

    static ContourPlate Chapa(double t, string nome, params Point[] cantos)
    {
        var c = new ContourPlate { Name = nome, Class = "3" };
        foreach (Point p in cantos) c.AddContourPoint(new ContourPoint(p, null));
        c.Profile.ProfileString = "PL" + t.ToString(CultureInfo.InvariantCulture);
        c.Material.MaterialString = "A36";
        c.Position.Depth = Position.DepthEnum.MIDDLE;
        Marcar(c, "CH", "P");
        if (!c.Insert()) throw new Exception("o Tekla recusou a chapa " + nome);
        return c;
    }

    static void Marcar(Part p, string conjunto, string peca)
    {
        p.AssemblyNumber.Prefix = conjunto;
        p.AssemblyNumber.StartNumber = 1;
        p.PartNumber.Prefix = peca;
        p.PartNumber.StartNumber = 1;
    }

    static void Soldar(Part principal, Part secundaria, double perna)
    {
        var w = new Weld { MainObject = principal, SecondaryObject = secundaria, ShopWeld = true, AroundWeld = false };
        w.TypeAbove = w.TypeBelow = BaseWeld.WeldTypeEnum.WELD_TYPE_FILLET;
        w.SizeAbove = w.SizeBelow = perna;
        if (!w.Insert()) throw new Exception("o Tekla recusou a solda");
    }

    // quatro furos a ±`dx` e ±`dy` do centro (dois com `dy` = 0), com parafuso ou só o furo
    static void Furos(Model m, Part de, Part em, Point centro, Vector x, Vector y, double dx, double dy, bool parafuso)
    {
        WorkPlaneHandler plano = m.GetWorkPlaneHandler();
        plano.SetCurrentTransformationPlane(new TransformationPlane(new CoordinateSystem(centro, x, y)));
        try
        {
            foreach (string norma in new[] { "A325N", "A325" })
            {
                const double d = 19.05;
                var g = new BoltXYList { PartToBoltTo = de, PartToBeBolted = em, FirstPosition = new Point(0, 0, 0), SecondPosition = new Point(100, 0, 0) };
                g.BoltSize = d;
                g.BoltStandard = norma;
                g.Tolerance = 1.6;
                g.BoltType = BoltGroup.BoltTypeEnum.BOLT_TYPE_SITE;
                g.CutLength = 100.0;
                g.Bolt = g.Washer1 = g.Nut1 = parafuso;
                g.Position.Plane = Position.PlaneEnum.MIDDLE;
                g.Position.Depth = Position.DepthEnum.MIDDLE;
                g.Position.Rotation = Position.RotationEnum.FRONT;
                foreach (double sy in dy > 0 ? new[] { -dy, dy } : new[] { 0.0 })
                    foreach (double sx in new[] { -dx, dx }) { g.AddBoltDistX(sx); g.AddBoltDistY(sy); }
                if (g.Insert() && g.Select()) { Console.WriteLine("furos " + g.BoltPositions.Count + " " + norma); return; }
            }
            throw new Exception("o Tekla recusou os parafusos A325");
        }
        finally { plano.SetCurrentTransformationPlane(new TransformationPlane()); }
    }

    static void Apagar(Model m)
    {
        var fora = new List<Part>();
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Beam), typeof(ContourPlate) });
        while (en.MoveNext())
        {
            Part p = en.Current as Part;
            if (p != null && (p.Class == "2" || p.Class == "3") && NOMES.Contains(p.Name) && !p.Material.MaterialString.StartsWith("FCK")) fora.Add(p);
        }
        Console.WriteLine("apagadas " + fora.Count(p => p.Delete()) + " de " + fora.Count);
    }

    static double Caixa(Part p, char eixo)
    {
        Solid s = p.GetSolid();
        Point d = new Point(s.MaximumPoint - s.MinimumPoint);
        return Math.Round(eixo == 'x' ? d.X : eixo == 'y' ? d.Y : d.Z, 1);
    }
}
