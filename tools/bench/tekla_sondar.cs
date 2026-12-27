// No modelo de teste aberto no Tekla (EST-...): por onde uma vertical corta uma peça, e a troca do diâmetro de um grupo de parafusos.
// Chamado por `tekla_muda_forma.py`.
//
//   tekla_sondar corta GUID X Y      escreve os Z (mm) em que a vertical entra e sai do sólido, com os cortes
//   tekla_sondar diametro GUID MM    troca o diâmetro do grupo de parafusos
using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using AssemblyName = System.Reflection.AssemblyName;
using Tekla.Structures;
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
        try { return Sonda.Fazer(args); }
        catch (Exception erro) { Console.Error.WriteLine(erro.ToString()); return 1; }
    }
}

static class Sonda
{
    static double N(string t) { return double.Parse(t, CultureInfo.InvariantCulture); }

    public static int Fazer(string[] a)
    {
        var m = new Model();
        if (!m.GetConnectionStatus() || !m.GetInfo().ModelName.StartsWith("EST-")) { Console.Error.WriteLine("abra um modelo de teste (EST-...)"); return 2; }
        ModelObject o = m.SelectModelObject(new Identifier(new Guid(a[1])));
        if (a[0] == "diametro")
        {
            BoltGroup g = o as BoltGroup;
            if (g == null) { Console.Error.WriteLine("não é um grupo de parafusos"); return 1; }
            g.BoltSize = N(a[2]);
            bool feito = g.Modify();
            m.CommitChanges();
            Console.WriteLine(feito ? "trocado" : "recusado");
            return feito ? 0 : 1;
        }
        Part p = o as Part;
        if (p == null) { Console.Error.WriteLine("não é uma peça"); return 1; }
        WorkPlaneHandler plano = m.GetWorkPlaneHandler();
        TransformationPlane antes = plano.GetCurrentTransformationPlane();
        plano.SetCurrentTransformationPlane(new TransformationPlane());
        try
        {
            p.Select();
            ArrayList pontos = p.GetSolid().Intersect(new LineSegment(new Point(N(a[2]), N(a[3]), -20000), new Point(N(a[2]), N(a[3]), 50000)));
            Console.WriteLine(string.Join(" ", pontos.Cast<Point>().Select(q => q.Z).OrderBy(z => z).Select(z => z.ToString("0.00", CultureInfo.InvariantCulture))));
        }
        finally { plano.SetCurrentTransformationPlane(antes); }
        return 0;
    }
}
