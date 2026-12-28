// TK.7c: cria no Tekla as folhas das peças de `tekla_pecas_de_concreto` com as propriedades do template do concreto, e abre uma folha para a
// impressão. A folha só abre com as peças numeradas: `selecionar` as marca
// na tela, e Desenhos e relatórios > Numeração numera só as selecionadas. Não salva o modelo.
//
//   tekla_folhas_de_concreto selecionar
//   tekla_folhas_de_concreto rebatida  (na folha aberta, põe a barra rebatida de cada grupo, com as opções do template)
//   tekla_folhas_de_concreto criar     (as folhas da viga e do pilar)
//   tekla_folhas_de_concreto lista     (as folhas do modelo)
//   tekla_folhas_de_concreto abrir=V1  (abre a folha cuja marca tem o texto; `fechar`, `apagar`: só as de `criar`)
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using AssemblyName = System.Reflection.AssemblyName;
using Tekla.Structures;
using Tekla.Structures.Geometry3d;
using Tekla.Structures.Drawing;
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
        try { return Folhas.Fazer(args); }
        catch (Exception erro) { Console.Error.WriteLine(erro.ToString()); return 1; }
    }
}

static class Folhas
{
    const string PAI = "EST-TK7C";

    public static int Fazer(string[] a)
    {
        var m = new Model();
        var h = new DrawingHandler();
        if (!m.GetConnectionStatus() || !m.GetInfo().ModelName.StartsWith("EST-") || !h.GetConnectionStatus()) { Console.Error.WriteLine("abra um modelo de teste (EST-...)"); return 2; }
        string[] pedido = (a.Length > 0 ? a[0] : "lista").Split('=');
        if (pedido[0] == "criar" || pedido[0] == "selecionar") Pecas(m, pedido[0] == "criar");
        if (pedido[0] == "rebatida") { Rebater(m, h.GetActiveDrawing()); return 0; }
        if (pedido[0] == "fechar") Console.WriteLine("fechada " + h.CloseActiveDrawing(false));
        DrawingEnumerator en = h.GetDrawings();
        while (en.MoveNext())
        {
            Drawing d = en.Current;
            Console.WriteLine(d.GetType().Name + " | " + d.Mark + " | " + d.Name + " | " + d.Title1 + " | " + d.UpToDateStatus);
            if (pedido[0] == "abrir" && d.Mark.Contains(pedido[1])) { Console.WriteLine("aberta " + h.SetActiveDrawing(d, true, true)); return 0; }
            if (pedido[0] == "apagar" && d.Title3 == PAI) Console.WriteLine("apagada " + d.Delete());
        }
        return 0;
    }

    static void Pecas(Model m, bool criar)
    {
        var escolhidas = new System.Collections.ArrayList();
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Beam) });
        while (en.MoveNext())
        {
            var p = en.Current as Beam;
            string marca = "", numero = "";
            if (p == null || !p.GetUserProperty("comment", ref marca) || marca != PAI) continue;
            p.GetReportProperty("ASSEMBLY_POS", ref numero);
            escolhidas.Add(p);
            Console.WriteLine(p.Name + " " + numero + " numerada " + Tekla.Structures.Model.Operations.Operation.IsNumberingUpToDate(p));
            if (!criar) continue;
            var d = new CastUnitDrawing(p.GetAssembly().Identifier, p.Name == "V1" ? "ESTRUCTO_VIGA" : "ESTRUCTO_PILAR") { Title3 = PAI };
            Console.WriteLine("folha " + d.Insert());
        }
        if (!criar) Console.WriteLine("selecionadas " + new Tekla.Structures.Model.UI.ModelObjectSelector().Select(escolhidas));
    }

    // a longitudinal abaixo da elevação e o estribo ao lado do corte
    static void Rebater(Model m, Drawing d)
    {
        DrawingObjectEnumerator vistas = d.GetSheet().GetAllViews();
        while (vistas.MoveNext())
        {
            var v = vistas.Current as View;
            if (v == null) continue;
            bool corte = v.ViewType == View.ViewTypes.SectionView;
            double baixo = corte ? 0.0 : -900.0;
            DrawingObjectEnumerator barras = v.GetAllObjects(new[] { typeof(ReinforcementGroup) });
            while (barras.MoveNext())
            {
                var b = (ReinforcementGroup)barras.Current;
                var g = m.SelectModelObject(b.ModelIdentifier) as RebarGroup;
                if (g == null || (g.Class == 2) != corte) continue;
                var onde = corte ? new Point(1400, 0) : new Point(1500, baixo);
                baixo -= 300.0;
                b.Select();
                foreach (bool pontoAntes in new[] { false, true })
                {
                    var pedido = new PluginPickerInput();
                    if (pontoAntes) pedido.Add(new PickerInputPoint(v, onde));
                    pedido.Add(new PickerInputObject(b));
                    if (!pontoAntes) pedido.Add(new PickerInputPoint(v, onde));
                    var p = new Plugin(v, "RebarPulloutPictureAndMarking");
                    p.SetPickerInput(pedido);
                    try
                    {
                        Console.WriteLine("opcoes " + p.LoadStandardValues(corte ? "ESTRUCTO_ESTRIBO" : "ESTRUCTO_BARRA"));
                        bool posta = p.Insert();
                        Console.WriteLine(g.Name + " rebatida " + posta + " ponto antes " + pontoAntes);
                        if (posta) break;
                    }
                    catch (Exception e) { Console.WriteLine(g.Name + " " + pontoAntes + " " + e.GetType().Name); }
                }
            }
        }
        Console.WriteLine("folha " + d.CommitChanges());
    }
}
