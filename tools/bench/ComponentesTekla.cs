// Põe e tira componentes de ligação do Tekla no modelo de teste aberto (EST-...), para `tekla_componentes.py`. Não salva o modelo.
//
//   ComponentesTekla lista SAIDA.json                 os componentes do catálogo: número, nome e nome na tela
//   ComponentesTekla por ENTRADA.json SAIDA.json      {numero, nome, detalhe, principal, secundarias, ponto} → {guid, posto, estado}
//   ComponentesTekla tirar GUID
//   ComponentesTekla mudar ENTRADA.json SAIDA.json    {guid, atributo, valor} → {mudou, antes}: um atributo do componente (TK.5c)
//   ComponentesTekla mover ENTRADA.json SAIDA.json    {guid, desloca} → {mudou}: um grupo de parafusos, em mm
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using Tekla.Structures;
using Tekla.Structures.Catalogs;
using Tekla.Structures.Geometry3d;
using Tekla.Structures.Model;

static class ComponentesTekla
{
    static readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };

    [STAThread]
    static int Main(string[] a)
    {
        string bin = Environment.GetEnvironmentVariable("ESTRUCTO_TEKLA_BIN") ?? "";
        AppDomain.CurrentDomain.AssemblyResolve += delegate(object s, ResolveEventArgs e)
        {
            string arquivo = Path.Combine(bin, new System.Reflection.AssemblyName(e.Name).Name + ".dll");
            return File.Exists(arquivo) ? System.Reflection.Assembly.LoadFrom(arquivo) : null;
        };
        // sem ela desde a primeira chamada o canal com o Tekla trava, e só reabrir o programa resolve
        string insegura = Path.Combine(bin, "System.Runtime.CompilerServices.Unsafe.dll");
        if (File.Exists(insegura)) System.Reflection.Assembly.LoadFrom(insegura);
        try { Rodar(a); return 0; }
        catch (Exception erro) { Console.Error.WriteLine(erro); return 1; }
    }

    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Rodar(string[] a)
    {
        var m = new Model();
        if (!m.GetConnectionStatus() || !(m.GetInfo().ModelName ?? "").StartsWith("EST-")) throw new Exception("abra um modelo de teste (EST-...)");
        if (a[0] == "lista") Salvar(a[1], Lista());
        else if (a[0] == "por") Salvar(a[2], Por(m, (Dictionary<string, object>)json.DeserializeObject(File.ReadAllText(a[1], Encoding.UTF8))));
        else if (a[0] == "mudar") Salvar(a[2], Mudar(m, (Dictionary<string, object>)json.DeserializeObject(File.ReadAllText(a[1], Encoding.UTF8))));
        else if (a[0] == "mover") Salvar(a[2], Mover(m, (Dictionary<string, object>)json.DeserializeObject(File.ReadAllText(a[1], Encoding.UTF8))));
        else if (a[0] == "tirar")
        {
            ModelObject o = Achar(m, a[1]);
            if (!(o is BaseComponent)) throw new Exception("não é um componente: " + a[1]);
            o.Delete();
            m.CommitChanges();
        }
        else throw new Exception("comando desconhecido");
    }

    static void Salvar(string caminho, object dados) { File.WriteAllText(caminho, json.Serialize(dados), new UTF8Encoding(false)); }

    static ModelObject Achar(Model m, string guid) { return m.SelectModelObject(new Identifier(new Guid(guid))); }

    static object Lista()
    {
        var lista = new List<object>();
        ComponentItemEnumerator en = new CatalogHandler().GetComponentItems();
        while (en.MoveNext())
        {
            ComponentItem i = en.Current as ComponentItem;
            if (i != null) lista.Add(new Dictionary<string, object> { { "numero", i.Number }, { "nome", i.Name }, { "tela", i.UIName }, { "tipo", i.Type.ToString() } });
        }
        return lista;
    }

    static object Mudar(Model m, Dictionary<string, object> d)
    {
        BaseComponent c = Achar(m, (string)d["guid"]) as BaseComponent;
        if (c == null) throw new Exception("não é um componente: " + d["guid"]);
        double antes = 0;
        bool tinha = c.GetAttribute((string)d["atributo"], ref antes);
        c.SetAttribute((string)d["atributo"], Convert.ToDouble(d["valor"]));
        bool mudou = c.Modify();
        m.CommitChanges();
        return new Dictionary<string, object> { { "mudou", mudou }, { "antes", tinha ? (object)antes : null } };
    }

    static object Mover(Model m, Dictionary<string, object> d)
    {
        ModelObject o = Achar(m, (string)d["guid"]);
        if (!(o is BoltGroup) || o.GetFatherComponent() == null) throw new Exception("não é um grupo de parafusos de um componente: " + d["guid"]);
        double[] v = ((object[])d["desloca"]).Select(q => Convert.ToDouble(q)).ToArray();
        bool mudou = Tekla.Structures.Model.Operations.Operation.MoveObject(o, new Vector(v[0], v[1], v[2]));
        m.CommitChanges();
        return new Dictionary<string, object> { { "mudou", mudou } };
    }

    static object Por(Model m, Dictionary<string, object> d)
    {
        ModelObject principal = Achar(m, (string)d["principal"]);
        var secundarias = new ArrayList(((object[])d["secundarias"]).Select(g => Achar(m, (string)g)).ToArray());
        int numero = Convert.ToInt32(d["numero"]);
        string nome = (string)d["nome"];
        BaseComponent c;
        bool posto;
        string estado;
        if ((bool)d["detalhe"])
        {
            double[] p = ((object[])d["ponto"]).Select(q => Convert.ToDouble(q)).ToArray();
            var x = new Detail { Name = nome, Number = numero, UpVector = new Vector(0, 0, 1000), PositionType = PositionTypeEnum.MIDDLE_PLANE,
                AutoDirectionType = AutoDirectionTypeEnum.AUTODIR_DETAIL, DetailType = DetailTypeEnum.END };
            x.LoadAttributesFromFile("standard");
            x.SetPrimaryObject(principal);
            x.SetReferencePoint(new Point(p[0], p[1], p[2]));
            posto = x.Insert();
            estado = x.Status.ToString();
            c = x;
        }
        else
        {
            var x = new Connection { Name = nome, Number = numero, UpVector = new Vector(0, 0, 1000), PositionType = PositionTypeEnum.COLLISION_PLANE,
                AutoDirectionType = AutoDirectionTypeEnum.AUTODIR_BASIC };
            x.LoadAttributesFromFile("standard");
            x.SetPrimaryObject(principal);
            if (secundarias.Count == 1) x.SetSecondaryObject((ModelObject)secundarias[0]);
            else x.SetSecondaryObjects(secundarias);
            posto = x.Insert();
            estado = x.Status.ToString();
            c = x;
        }
        m.CommitChanges();
        return new Dictionary<string, object> { { "guid", c.Identifier.GUID.ToString() }, { "posto", posto }, { "estado", estado } };
    }
}
