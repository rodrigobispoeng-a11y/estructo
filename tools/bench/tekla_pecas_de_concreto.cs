// TK.7c: no modelo de teste aberto no Tekla (EST-...), cria uma viga e um pilar de concreto armados, ao lado do prédio, para conferir o template
// de desenho do concreto. Mede em mm; os nomes (V1, P1, N1, N2, N3) são os que o Estructo grava ao enviar. Não salva o modelo.
//
//   tekla_pecas_de_concreto [x=25000] [y=20000] [apagar=1]     (apagar: tira antes as peças de uma chamada anterior;
//   ESTRUCTO_TEKLA_BIN = pasta `bin` do Tekla; compilado por `ponte_windows.programa`)
//
// Conta à mão da viga de 20 x 50 cm e 3,00 m, cobrimento de 2,5 cm:
//   N1 2 ø 10 em cima, reta de 295 cm; N2 3 ø 10 embaixo, reta de 295 cm; N3 ø 5 a cada 22 cm: 14 estribos.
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
        try { return Pecas.Fazer(args); }
        catch (Exception erro) { Console.Error.WriteLine(erro.ToString()); return 1; }
    }
}

static class Pecas
{
    const string PAI = "EST-TK7C";                 // no comentário das peças do teste, para achá-las depois
    const double COB = 25.0, B = 200.0, H = 500.0, L = 3000.0, PB = 200.0, PH = 400.0, PL = 2800.0;

    public static int Fazer(string[] a)
    {
        var m = new Model();
        if (!m.GetConnectionStatus() || !m.GetInfo().ModelName.StartsWith("EST-")) { Console.Error.WriteLine("abra um modelo de teste (EST-...)"); return 2; }
        Dictionary<string, string> o = a.Select(q => q.Split('=')).ToDictionary(q => q[0], q => q[1]);
        double x = Numero(o, "x", 25000.0), y = Numero(o, "y", 20000.0);
        m.GetWorkPlaneHandler().SetCurrentTransformationPlane(new TransformationPlane());
        if (o.ContainsKey("apagar")) Apagar(m);

        // a viga ao longo de x, com o eixo no meio da seção
        Beam v = Peca(new Point(x, y, 3000), new Point(x + L, y, 3000), "V1", "500*200", Position.RotationEnum.TOP);
        Console.WriteLine("viga " + Caixa(v));
        double e = COB + 5.0 + 5.0;                                     // cobrimento, estribo e meia barra de 10
        Grupo(v, "N1", "10", 2, new Vector(0, B - 2 * e, 0), new Point(x + COB, y - B / 2 + e, 3000 + H / 2 - e), new Point(x + L - COB, y - B / 2 + e, 3000 + H / 2 - e));
        Grupo(v, "N2", "10", 3, new Vector(0, B - 2 * e, 0), new Point(x + COB, y - B / 2 + e, 3000 - H / 2 + e), new Point(x + L - COB, y - B / 2 + e, 3000 - H / 2 + e));
        double c = COB + 2.5, yb = B / 2 - c, zb = H / 2 - c;
        Grupo(v, "N3", "5", 14, new Vector(13 * 220.0, 0, 0), Volta(new Point(x + 70, y, 3000), new Vector(0, yb, 0), new Vector(0, 0, zb)));

        // o pilar em pé, com a medida maior em x
        double px = x + L + 2000.0;
        Beam p = Peca(new Point(px, y, 0), new Point(px, y, PL), "P1", "400*200", Position.RotationEnum.FRONT);
        if (Medida(p, 'x') < Medida(p, 'y')) { p.Position.Rotation = Position.RotationEnum.TOP; p.Modify(); p.Select(); }
        Console.WriteLine("pilar " + Caixa(p));
        foreach (int lado in new[] { -1, 1 })
            Grupo(p, "N1", "10", 2, new Vector(0, PB - 2 * e, 0), new Point(px + lado * (PH / 2 - e), y - PB / 2 + e, COB), new Point(px + lado * (PH / 2 - e), y - PB / 2 + e, PL - COB));
        Grupo(p, "N2", "5", 23, new Vector(0, 0, 22 * 120.0), Volta(new Point(px, y, 80), new Vector(PH / 2 - c, 0, 0), new Vector(0, PB / 2 - c, 0)));
        Console.WriteLine("gravado " + m.CommitChanges());
        return 0;
    }

    static double Numero(Dictionary<string, string> o, string k, double padrao)
    {
        return o.ContainsKey(k) ? double.Parse(o[k], CultureInfo.InvariantCulture) : padrao;
    }

    static Beam Peca(Point de, Point ate, string nome, string perfil, Position.RotationEnum giro)
    {
        foreach (string concreto in new[] { "C25", "FCK25", "C30", "Concrete_Undefined" })
        {
            var v = new Beam(de, ate) { Name = nome, Class = "1" };
            v.Profile.ProfileString = perfil;
            v.Material.MaterialString = concreto;
            v.CastUnitType = Part.CastUnitTypeEnum.CAST_IN_PLACE;
            v.Position.Plane = Position.PlaneEnum.MIDDLE;
            v.Position.Depth = Position.DepthEnum.MIDDLE;
            v.Position.Rotation = giro;
            v.PartNumber.Prefix = "EST" + nome;       // série só destas peças: numerar as selecionadas não numera o resto do modelo
            v.PartNumber.StartNumber = 1;
            v.AssemblyNumber.Prefix = nome;
            v.AssemblyNumber.StartNumber = 1;
            if (!v.Insert()) continue;
            string material = "";
            v.GetReportProperty("MATERIAL_TYPE", ref material);
            if (v.Select() && material == "CONCRETE") { v.SetUserProperty("comment", PAI); return v; }
            v.Delete();
        }
        throw new Exception("o Tekla recusou a peça " + nome);
    }

    static Point[] Volta(Point c, Vector a, Vector b)
    {
        return new[] { P(c, a, b, -1, 1), P(c, a, b, 1, 1), P(c, a, b, 1, -1), P(c, a, b, -1, -1), P(c, a, b, -1, 1) };
    }

    static Point P(Point c, Vector a, Vector b, int i, int j)
    {
        return new Point(c.X + i * a.X + j * b.X, c.Y + i * a.Y + j * b.Y, c.Z + i * a.Z + j * b.Z);
    }

    // `quantas` barras iguais, da primeira até a que está a `passeio` dela
    static void Grupo(Part pai, string nome, string bitola, int quantas, Vector passeio, params Point[] pontos)
    {
        bool estribo = pontos.Length > 2;
        foreach (string aco in bitola == "5" ? new[] { "CA-60", "CA60", "CA-60-B" } : new[] { "CA-50", "CA50", "CA-50-A" })
        {
            var poligono = new Polygon();
            foreach (Point q in pontos) poligono.Points.Add(q);
            var g = new RebarGroup { Father = pai, Name = nome, Grade = aco, Size = bitola, Class = estribo ? 2 : 3, NumberingSeries = new NumberingSeries(nome, 1) };
            g.Polygons = new ArrayList { poligono };
            g.StartPoint = pontos[0];
            g.EndPoint = new Point(pontos[0].X + passeio.X, pontos[0].Y + passeio.Y, pontos[0].Z + passeio.Z);
            g.RadiusValues = new ArrayList { bitola == "5" ? 7.5 : 25.0 };
            g.SpacingType = BaseRebarGroup.RebarGroupSpacingTypeEnum.SPACING_TYPE_EXACT_SPACINGS;
            g.Spacings = new ArrayList(Enumerable.Repeat((object)(passeio.GetLength() / (quantas - 1)), quantas - 1).ToArray());
            g.ExcludeType = BaseRebarGroup.ExcludeTypeEnum.EXCLUDE_TYPE_NONE;
            g.OnPlaneOffsets = new ArrayList { 0.0 };
            g.FromPlaneOffset = 0.0;
            g.StartPointOffsetType = g.EndPointOffsetType = Reinforcement.RebarOffsetTypeEnum.OFFSET_TYPE_COVER_THICKNESS;
            g.StartPointOffsetValue = g.EndPointOffsetValue = 0.0;
            if (estribo)
            {
                g.StartHook.Shape = g.EndHook.Shape = RebarHookData.RebarHookShapeEnum.HOOK_135_DEGREES;
                g.StartHook.Radius = g.EndHook.Radius = 7.5;
                g.StartHook.Length = g.EndHook.Length = 50.0;
            }
            if (!g.Insert()) continue;
            double comprimento = 0;
            g.GetReportProperty("LENGTH", ref comprimento);
            Console.WriteLine(pai.Name + " " + nome + " " + aco + " " + bitola + " n " + g.GetRebarGeometries(false).Count + " C " + comprimento.ToString("0.0", CultureInfo.InvariantCulture));
            return;
        }
        throw new Exception("o Tekla recusou as barras " + nome);
    }

    static void Apagar(Model m)
    {
        var fora = new List<Part>();
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Beam) });
        while (en.MoveNext())
        {
            Part p = en.Current as Part;
            string marca = "";
            if (p != null && p.GetUserProperty("comment", ref marca) && marca == PAI) fora.Add(p);
        }
        Console.WriteLine("apagadas " + fora.Count(p => p.Delete()) + " de " + fora.Count);
    }

    static double Medida(Part p, char eixo)
    {
        Solid s = p.GetSolid();
        Point d = new Point(s.MaximumPoint - s.MinimumPoint);
        return Math.Round(eixo == 'x' ? d.X : eixo == 'y' ? d.Y : d.Z, 1);
    }

    static string Caixa(Part p) { return Medida(p, 'x') + " x " + Medida(p, 'y') + " x " + Medida(p, 'z'); }
}
