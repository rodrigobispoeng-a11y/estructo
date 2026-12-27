// Ponte do Estructo com o Tekla Structures (TK.1): lê e grava o modelo aberto no Tekla pela Open API, num arquivo JSON.
//
//   PonteTekla info                        estado do Tekla (aberto ou não, modelo, versão, quantas peças)
//   PonteTekla novo PASTA NOME             cria e abre um modelo novo
//   PonteTekla catalogo SAIDA.json         perfis do catálogo do Tekla, com as medidas
//   PonteTekla ler SAIDA.json              peças do modelo aberto
//   PonteTekla gravar ENTRADA.json SAIDA.json   cria ou atualiza as peças do arquivo; só apaga, a pedido, as que o Estructo criou
//   PonteTekla componentes ENTRADA.json SAIDA.json   muda atributos de componentes do modelo e diz os que eles tinham
//
// Compilada no computador do usuário pelo csc do .NET Framework (C# 5), contra as bibliotecas do Tekla instalado
// (`estructo.tekla.ponte_windows`). Medidas em mm e graus, como no Tekla.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using AssemblyName = System.Reflection.AssemblyName;
using System.Text;
using System.Web.Script.Serialization;
using Tekla.Structures;
using Tekla.Structures.Catalogs;
using Tekla.Structures.Geometry3d;
using Tekla.Structures.Model;

static class PonteTekla
{
    static string pastaBin;

    [STAThread]
    static int Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        pastaBin = Environment.GetEnvironmentVariable("ESTRUCTO_TEKLA_BIN") ?? "";
        AppDomain.CurrentDomain.AssemblyResolve += delegate(object s, ResolveEventArgs e)
        {
            string arquivo = Path.Combine(pastaBin, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(arquivo) ? System.Reflection.Assembly.LoadFrom(arquivo) : null;
        };
        return Rodar(args);
    }

    // fora do Main: ao preparar o método que cita o Executor, o .NET já procura as bibliotecas do Tekla, e a busca acima tem de estar ligada
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static int Rodar(string[] args)
    {
        try
        {
            Executor.Rodar(args);
            return 0;
        }
        catch (Exception erro)
        {
            while (erro.InnerException != null) erro = erro.InnerException;
            Console.Error.WriteLine(erro is ErroDaPonte ? erro.Message : erro.ToString());
            return erro is ErroDaPonte ? 2 : 1;
        }
    }
}

class ErroDaPonte : Exception
{
    public ErroDaPonte(string m) : base(m) { }
}

static class Executor
{
    const string ID = "ESTRUCTO_ID", TIPO = "ESTRUCTO_TIPO", PAV = "ESTRUCTO_PAV", BASE_G = "ESTRUCTO_GEO", BASE_S = "ESTRUCTO_SEC", ENVIO = "ESTRUCTO_ENVIO", PLANOS = "ESTRUCTO_PLANOS", FURO = "FURO ESTRUCTO";
    static readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 200 };

    public static void Rodar(string[] a)
    {
        string comando = a.Length > 0 ? a[0] : "info";
        if (comando == "info") Console.WriteLine(json.Serialize(Contado(Info())));
        else if (comando == "novo") Novo(a[1], a[2]);
        else if (comando == "catalogo") Salvar(a[1], Catalogo());
        else if (comando == "ler") Salvar(a[1], Ler());
        else if (comando == "gravar") Salvar(a[2], Gravar((Dictionary<string, object>)json.DeserializeObject(File.ReadAllText(a[1], Encoding.UTF8))));
        else if (comando == "componentes") Salvar(a[2], Componentes((Dictionary<string, object>)json.DeserializeObject(File.ReadAllText(a[1], Encoding.UTF8))));
        else throw new ErroDaPonte("Comando desconhecido: " + comando);
    }

    static void Salvar(string caminho, object dados)
    {
        File.WriteAllText(caminho, json.Serialize(dados), new UTF8Encoding(false));
    }

    static Dictionary<string, object> Info()
    {
        var d = new Dictionary<string, object>();
        Model m = Ligar();
        bool ligado = m != null;
        d["ligado"] = ligado;
        if (ligado)
        {
            d["versao"] = TeklaStructuresInfo.GetCurrentProgramVersion();
            ModelInfo i = m.GetInfo();
            d["modelo"] = i.ModelName ?? "";
            d["pasta"] = i.ModelPath ?? "";
        }
        return d;
    }

    // quantas peças o modelo tem e, das que o Estructo criou, quantas são de cada elemento dele
    static Dictionary<string, object> Contado(Dictionary<string, object> d)
    {
        if (!(bool)d["ligado"]) return d;
        int todas = 0;
        var elementos = new Dictionary<string, int>();
        ModelObjectEnumerator.AutoFetch = true;
        ModelObjectEnumerator en = Aberto().GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Part) });
        while (en.MoveNext())
        {
            if (!(en.Current is Part)) continue;
            todas++;
            string id = Uda(en.Current, ID).Split(':')[0];
            if (id != "") elementos[id] = (elementos.ContainsKey(id) ? elementos[id] : 0) + 1;
        }
        d["pecas"] = todas;
        d["elementos"] = elementos;
        return d;
    }

    static Model Ligar()
    {
        // sem o Tekla aberto, ou parado na tela de entrada, a biblioteca lança e escreve na saída: aqui é só "não ligado"
        TextWriter saida = Console.Out;
        Console.SetOut(TextWriter.Null);
        try
        {
            Model m = new Model();
            return m.GetConnectionStatus() ? m : null;
        }
        catch (Exception) { return null; }
        finally { Console.SetOut(saida); }
    }

    static Model Aberto()
    {
        Model m = Ligar();
        if (m == null) throw new ErroDaPonte("O Tekla Structures não está aberto.");
        if (string.IsNullOrEmpty(m.GetInfo().ModelName)) throw new ErroDaPonte("Não há modelo aberto no Tekla Structures.");
        return m;
    }

    static void Novo(string pasta, string nome)
    {
        if (Directory.Exists(Path.Combine(pasta, nome))) throw new ErroDaPonte("Já existe um modelo com o nome " + nome + ".");
        if (!new ModelHandler().CreateNewSingleUserModel(nome, pasta, "")) throw new ErroDaPonte("O Tekla não criou o modelo " + nome + ".");
        Console.WriteLine(json.Serialize(Info()));
    }

    // --- catálogo ---------------------------------------------------------------------------------------------------
    static object Catalogo()
    {
        var perfis = new List<object>();
        ProfileItemEnumerator en = new CatalogHandler().GetLibraryProfileItems();
        while (en.MoveNext())
        {
            LibraryProfileItem p = en.Current as LibraryProfileItem;
            if (p != null) perfis.Add(Perfil(p));
        }
        var materiais = new List<object>();
        MaterialItemEnumerator em = new CatalogHandler().GetMaterialItems();
        while (em.MoveNext())
            materiais.Add(new Dictionary<string, object> { { "nome", em.Current.MaterialName }, { "tipo", em.Current.Type.ToString() } });
        var barras = new List<object>();
        RebarItemEnumerator er = new CatalogHandler().GetRebarItems();
        while (er.MoveNext())
            if (er.Current != null) barras.Add(new Dictionary<string, object> { { "aco", er.Current.Grade }, { "bitola", er.Current.Size } });
        var parafusos = new List<object>();
        BoltItemEnumerator eb = new CatalogHandler().GetBoltItems();
        while (eb.MoveNext())
            if (eb.Current != null) parafusos.Add(new Dictionary<string, object> { { "norma", eb.Current.Standard }, { "diametro", eb.Current.Size } });
        return new Dictionary<string, object> { { "perfis", perfis }, { "materiais", materiais }, { "barras", barras }, { "parafusos", parafusos } };
    }

    static Dictionary<string, object> Perfil(LibraryProfileItem p)
    {
        var medidas = new Dictionary<string, object>();
        foreach (ProfileItemParameter q in p.aProfileItemParameters) medidas[q.Property] = Math.Round(q.Value, 4);
        return new Dictionary<string, object> { { "nome", p.ProfileName }, { "tipo", p.ProfileItemType.ToString() }, { "medidas", medidas } };
    }

    // --- leitura ----------------------------------------------------------------------------------------------------
    static double[] P(Point p) { return new[] { Math.Round(p.X, 3), Math.Round(p.Y, 3), Math.Round(p.Z, 3) }; }
    static double[] V(Vector v) { Vector n = new Vector(v); n.Normalize(); return new[] { Math.Round(n.X, 6), Math.Round(n.Y, 6), Math.Round(n.Z, 6) }; }

    static string Uda(ModelObject o, string nome)
    {
        string v = "";
        return o.GetUserProperty(nome, ref v) ? v : "";
    }

    static double Medida(ModelObject o, string nome)
    {
        double v = 0.0;
        return o.GetReportProperty(nome, ref v) ? Math.Round(v, 4) : 0.0;
    }

    static string Texto(ModelObject o, string nome)
    {
        string v = "";
        return o.GetReportProperty(nome, ref v) ? v : "";
    }

    static List<object> Contorno(Contour c)
    {
        var pontos = new List<object>();
        foreach (ContourPoint p in c.ContourPoints)
            pontos.Add(new Dictionary<string, object> { { "p", P(p) }, { "chanfro", p.Chamfer.Type.ToString() }, { "x", p.Chamfer.X }, { "y", p.Chamfer.Y } });
        return pontos;
    }

    static Dictionary<string, object> Peca(Part p, bool cortes)
    {
        var d = new Dictionary<string, object>();
        d["guid"] = p.Identifier.GUID.ToString();
        d["classe"] = p.GetType().Name;
        d["nome"] = p.Name;
        d["perfil"] = p.Profile.ProfileString;
        d["material"] = p.Material.MaterialString;
        d["tipo_material"] = Texto(p, "MATERIAL_TYPE");
        d["tipo_perfil"] = Texto(p, "PROFILE_TYPE");
        foreach (string m in new[] { "WIDTH", "HEIGHT", "LENGTH", "DIAMETER", "WEB_THICKNESS", "FLANGE_THICKNESS", "PLATE_THICKNESS" })
            d[m.ToLowerInvariant()] = Medida(p, m);
        d["id"] = Uda(p, ID);
        d["tipo"] = Uda(p, TIPO);
        d["pavimento"] = Uda(p, PAV);
        if (Uda(p, BASE_G) != "") d["base"] = new[] { Uda(p, BASE_G), Uda(p, BASE_S) };       // como a peça foi enviada
        CoordinateSystem cs = p.GetCoordinateSystem();
        d["origem"] = P(cs.Origin);
        d["eixo_x"] = V(cs.AxisX);
        d["eixo_y"] = V(cs.AxisY);
        Solid solido = p.GetSolid();
        d["minimo"] = P(solido.MinimumPoint);
        d["maximo"] = P(solido.MaximumPoint);
        d["volume"] = Medida(p, "VOLUME");
        d["centro"] = new[] { Medida(p, "COG_X"), Medida(p, "COG_Y"), Medida(p, "COG_Z") };
        var linha = new List<object>();
        foreach (Point q in p.GetCenterLine(false)) linha.Add(P(q));
        d["linha"] = linha;
        if (p is Beam)
        {
            d["inicio"] = P(((Beam)p).StartPoint);
            d["fim"] = P(((Beam)p).EndPoint);
            d["tipo_viga"] = ((Beam)p).Type.ToString();
        }
        else if (p is ContourPlate) d["contorno"] = Contorno(((ContourPlate)p).Contour);
        else if (p is PolyBeam)
        {
            d["contorno"] = Contorno(((PolyBeam)p).Contour);
            Solid bruto = p.GetSolid(Solid.SolidCreationTypeEnum.RAW);         // sem os cortes: dá o giro da seção do perfil curvo
            d["bruto"] = new[] { P(bruto.MinimumPoint), P(bruto.MaximumPoint) };
        }
        if (cortes)
        {
            Dictionary<string, object> componente = Componente(p);
            if (componente != null) d["componente"] = componente;
            var lista = new List<object>();
            ModelObjectEnumerator en = p.GetBooleans();
            while (en.MoveNext())
            {
                BooleanPart b = en.Current as BooleanPart;
                if (b != null && b.Type == BooleanPart.BooleanTypeEnum.BOOLEAN_CUT && b.OperativePart != null) lista.Add(Peca(b.OperativePart, false));
                else if (en.Current != null) lista.Add(new Dictionary<string, object> { { "classe", en.Current.GetType().Name } });
            }
            d["cortes"] = lista;
        }
        return d;
    }

    // a ligação do Tekla (macro) que fez a peça, o parafuso ou a solda
    static Dictionary<string, object> Componente(ModelObject o)
    {
        BaseComponent c = o.GetFatherComponent();
        if (c == null) return null;
        var d = new Dictionary<string, object> { { "guid", c.Identifier.GUID.ToString() }, { "nome", c.Name }, { "numero", c.Number } };
        // as peças que ela liga: a que recebe primeiro
        var ligadas = new List<object>();
        Connection ligacao = c as Connection;
        Detail detalhe = c as Detail;
        if (ligacao != null)
        {
            ligadas.Add(Guid(ligacao.GetPrimaryObject()));
            foreach (object q in ligacao.GetSecondaryObjects()) ligadas.Add(Guid(q as ModelObject));
        }
        else if (detalhe != null) ligadas.Add(Guid(detalhe.GetPrimaryObject()));
        d["pecas"] = ligadas.Where(q => (string)q != "").Distinct().ToList();
        return d;
    }

    static string Guid(ModelObject o) { return o == null ? "" : o.Identifier.GUID.ToString(); }

    static Dictionary<string, object> Parafusos(BoltGroup b)
    {
        CoordinateSystem cs = b.GetCoordinateSystem();
        var pecas = new List<object> { Guid(b.PartToBoltTo), Guid(b.PartToBeBolted) };
        foreach (object q in b.OtherPartsToBolt) pecas.Add(Guid(q as ModelObject));
        var d = new Dictionary<string, object> { { "guid", Guid(b) }, { "id", Uda(b, ID) }, { "marca", Uda(b, BASE_G) }, { "resumo", Uda(b, BASE_S) }, { "nome", Uda(b, PAV) }, { "diametro", b.BoltSize }, { "norma", b.BoltStandard },
            { "folga", b.Tolerance }, { "obra", b.BoltType == BoltGroup.BoltTypeEnum.BOLT_TYPE_SITE }, { "so_furo", !b.Bolt }, { "comprimento", Medida(b, "LENGTH") },
            { "pontos", b.BoltPositions.Cast<Point>().Select(q => (object)P(q)).ToList() }, { "direcao", V(cs.AxisX.Cross(cs.AxisY)) }, { "pecas", pecas.Distinct().ToList() } };
        Dictionary<string, object> componente = Componente(b);
        if (componente != null) d["componente"] = componente;
        return d;
    }

    static Dictionary<string, object> Solda(BaseWeld w)
    {
        var d = new Dictionary<string, object> { { "guid", Guid(w) }, { "id", Uda(w, ID) }, { "marca", Uda(w, BASE_G) }, { "resumo", Uda(w, BASE_S) }, { "nome", Uda(w, PAV) }, { "principal", Guid(w.MainObject) }, { "secundaria", Guid(w.SecondaryObject) },
            { "tipo", w.TypeAbove.ToString() }, { "tipo_embaixo", w.TypeBelow.ToString() }, { "perna", w.SizeAbove }, { "perna_embaixo", w.SizeBelow }, { "contorno", w.AroundWeld }, { "obra", !w.ShopWeld },
            { "eletrodo", w.ElectrodeClassification.ToString() } };
        Dictionary<string, object> componente = Componente(w);
        if (componente != null) d["componente"] = componente;
        return d;
    }

    // `T`: BoltGroup, BaseWeld ou BaseComponent
    static List<T> Todos<T>(Model m) where T : ModelObject
    {
        var lista = new List<T>();
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(T) });
        while (en.MoveNext())
            if (en.Current is T) lista.Add((T)en.Current);
        return lista;
    }

    static object Ler()
    {
        Model m = Aberto();
        // coordenadas globais, seja qual for o plano de trabalho do usuário
        WorkPlaneHandler plano = m.GetWorkPlaneHandler();
        TransformationPlane antes = plano.GetCurrentTransformationPlane();
        plano.SetCurrentTransformationPlane(new TransformationPlane());
        try
        {
            var r = new Dictionary<string, object> { { "formato", "estructo-tekla" }, { "versao", 1 }, { "tekla", Info() } };
            var pecas = new List<object>();
            var avisos = new List<object>();
            var outros = new SortedDictionary<string, int>();
            ModelObjectEnumerator.AutoFetch = true;
            ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Part) });
            while (en.MoveNext())
            {
                Part p = en.Current as Part;
                if (p == null) continue;
                try { pecas.Add(Peca(p, true)); }
                catch (Exception erro) { avisos.Add(p.Name + " (" + p.Identifier.GUID + "): " + erro.Message); }
            }
            r["pecas"] = pecas;
            r["armaduras"] = Armaduras(m, avisos);
            var parafusos = new List<object>();
            foreach (BoltGroup b in Todos<BoltGroup>(m))
                try { parafusos.Add(Parafusos(b)); }
                catch (Exception erro) { avisos.Add("Parafusos (" + b.Identifier.GUID + "): " + erro.Message); }
            r["parafusos"] = parafusos;
            var soldas = new List<object>();
            foreach (BaseWeld w in Todos<BaseWeld>(m))
                try { soldas.Add(Solda(w)); }
                catch (Exception erro) { avisos.Add("Solda (" + w.Identifier.GUID + "): " + erro.Message); }
            r["soldas"] = soldas;
            // as medidas dos perfis de catálogo usados: a peça nem sempre as informa
            var usados = new List<object>();
            foreach (string nome in pecas.Select(q => (string)((Dictionary<string, object>)q)["perfil"]).Distinct())
            {
                LibraryProfileItem item = new LibraryProfileItem();
                if (item.Select(nome)) usados.Add(Perfil(item));
            }
            r["perfis"] = usados;
            var malhas = new List<object>();
            en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Grid) });
            while (en.MoveNext())
            {
                Grid g = en.Current as Grid;
                if (g == null) continue;
                CoordinateSystem cs = g.GetCoordinateSystem();
                malhas.Add(new Dictionary<string, object> { { "guid", g.Identifier.GUID.ToString() }, { "nome", g.Name }, { "id", Uda(g, ID) }, { "envio", Uda(g, ENVIO) }, { "origem", P(cs.Origin) },
                    { "eixo_x", V(cs.AxisX) }, { "eixo_y", V(cs.AxisY) },
                    { "x", g.CoordinateX }, { "y", g.CoordinateY }, { "z", g.CoordinateZ }, { "rotulo_x", g.LabelX }, { "rotulo_y", g.LabelY }, { "rotulo_z", g.LabelZ } });
            }
            r["malhas"] = malhas;
            r["componentes"] = Todos<BaseComponent>(m).Select(c => (object)Guid(c)).ToList();
            foreach (Type t in new[] { typeof(Reinforcement), typeof(BoltGroup), typeof(BaseWeld) })
                outros[t.Name] = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { t }).GetSize();
            r["outros"] = outros;
            r["avisos"] = avisos;
            return r;
        }
        finally { plano.SetCurrentTransformationPlane(antes); }
    }

    // TK.4c: as barras do modelo, cada uma com o eixo como está agora; as malhas e os conjuntos de barras do Tekla só se contam em "outros"
    static List<object> Armaduras(Model m, List<object> avisos)
    {
        var lista = new List<object>();
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Reinforcement) });
        while (en.MoveNext())
        {
            Reinforcement r = en.Current as Reinforcement;
            if (!(r is SingleRebar || r is RebarGroup) || r.Father == null) continue;
            try
            {
                ArrayList feitas = r.GetRebarGeometries(false);
                var barras = new List<object>();
                if (feitas != null)
                    foreach (RebarGeometry g in feitas) barras.Add(g.Shape.Points.Cast<Point>().Select(q => (object)P(q)).ToList());
                lista.Add(new Dictionary<string, object> { { "guid", r.Identifier.GUID.ToString() }, { "peca", r.Father.Identifier.GUID.ToString() }, { "id", Uda(r, ID) },
                    { "base", Uda(r, BASE_G) }, { "nome", r.Name }, { "aco", r.Grade }, { "bitola", r is RebarGroup ? ((RebarGroup)r).Size : ((SingleRebar)r).Size }, { "barras", barras } });
            }
            catch (Exception erro) { avisos.Add("Armadura " + r.Name + " (" + r.Identifier.GUID + "): " + erro.Message); }
        }
        return lista;
    }

    // --- gravação ---------------------------------------------------------------------------------------------------
    static double N(object v) { return Convert.ToDouble(v, CultureInfo.InvariantCulture); }
    static string S(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v != null ? v.ToString() : ""; }
    static double D(Dictionary<string, object> d, string k, double padrao) { object v; return d.TryGetValue(k, out v) && v != null ? N(v) : padrao; }
    static object[] L(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v != null ? ((IEnumerable)v).Cast<object>().ToArray() : new object[0]; }
    static Point Pt(object v) { object[] c = ((IEnumerable)v).Cast<object>().ToArray(); return new Point(N(c[0]), N(c[1]), N(c[2])); }

    static void Preencher(Part p, Dictionary<string, object> d)
    {
        p.Name = S(d, "nome");
        p.Profile.ProfileString = S(d, "perfil");
        p.Material.MaterialString = S(d, "material");
        p.Class = S(d, "cor");
        Vector acima = new Vector(0, 0, D(d, "meia_altura", 0.0));         // da linha do meio à de cima, onde a peça é lançada
        if (p is Beam)
        {
            ((Beam)p).StartPoint = new Point(Pt(d["inicio"]) + acima);
            ((Beam)p).EndPoint = new Point(Pt(d["fim"]) + acima);
            p.Position.Plane = Position.PlaneEnum.MIDDLE;
            p.Position.PlaneOffset = 0.0;
            p.Position.Rotation = Position.RotationEnum.TOP;
            p.Position.RotationOffset = Giro((Beam)p, d);
        }
        else
        {
            Contour c = new Contour();
            bool arco = L(d, "arco").Length == 3;                             // o perfil curvo: o ponto do meio é de arco
            double raio = D(d, "raio", 0.0);                                // o chumbador com gancho: os cantos arredondados
            object[] pontos = L(d, "contorno"), raios = L(d, "raios");      // `raios`: um por ponto; zero, canto vivo
            for (int k = 0; k < pontos.Length; k++)
            {
                double r = k < raios.Length ? N(raios[k]) : raio;
                c.AddContourPoint(new ContourPoint(new Point(Pt(pontos[k]) + acima), arco && k == 1 ? new Chamfer(0, 0, Chamfer.ChamferTypeEnum.CHAMFER_ARC_POINT) : r > 0 ? new Chamfer(r, 0, Chamfer.ChamferTypeEnum.CHAMFER_ROUNDING) : new Chamfer()));
            }
            if (p is PolyBeam)
            {
                ((PolyBeam)p).Contour = c;
                p.Position.Plane = Position.PlaneEnum.MIDDLE;
                if (arco) p.Position.PlaneOffset = 0.0;
                if (arco) p.Position.Rotation = Position.RotationEnum.TOP; // o giro que a peça já tem fica, para ConferirArco começar dele
            }
            else ((ContourPlate)p).Contour = c;
        }
        p.Position.Depth = acima.Z > 0 ? Lado(p, d) : Position.DepthEnum.MIDDLE;
        p.Position.DepthOffset = 0.0;
        p.CastUnitType = S(d, "pre_moldada") == "True" ? Part.CastUnitTypeEnum.PRECAST : Part.CastUnitTypeEnum.CAST_IN_PLACE;
    }

    // --- giro da seção: a entrada diz para onde vai a altura (vetor "altura"); o Tekla mede o giro a partir da posição de
    // repouso, que é a altura para cima na peça deitada e para -X na de prumo (medido no Tekla 2025)
    static double sinalDoGiro = 1.0;

    static double Giro(Beam p, Dictionary<string, object> d)
    {
        if (L(d, "altura").Length != 3) return 0.0;
        Vector x = new Vector(p.EndPoint - p.StartPoint);
        x.Normalize();
        Vector repouso = Math.Abs(x.Z) > 0.999999 ? new Vector(-1, 0, 0) : new Vector(0, 0, 1);
        return sinalDoGiro * Angulo(x, repouso, new Vector(Pt(d["altura"])));
    }

    static double Angulo(Vector x, Vector de, Vector para)
    {
        // graus de `de` a `para` em torno de x, as duas direções postas no plano da seção
        Vector a = new Vector(de - x * de.Dot(x)), b = new Vector(para - x * para.Dot(x));
        if (a.GetLength() < 1e-6 || b.GetLength() < 1e-6) return 0.0;
        return Math.Atan2(x.Dot(a.Cross(b)), a.Dot(b)) * 180.0 / Math.PI;
    }

    static double Desvio(Beam p, Dictionary<string, object> d)
    {
        CoordinateSystem cs = p.GetCoordinateSystem();
        Vector x = new Vector(cs.AxisX);
        x.Normalize();
        return Angulo(x, cs.AxisY, new Vector(Pt(d["altura"])));
    }

    static bool ConferirGiro(Part p, Dictionary<string, object> d)
    {
        Beam b = p as Beam;
        if (b == null || L(d, "altura").Length != 3 || Math.Abs(Desvio(b, d)) < 0.05) return true;
        sinalDoGiro = -sinalDoGiro;
        b.Position.RotationOffset = Giro(b, d);
        b.Modify();
        return Math.Abs(Desvio(b, d)) < 0.05;
    }

    // --- peça lançada pela linha de cima: qual dos dois lados do Tekla a põe para baixo depende do tipo e do giro; confere e troca
    static readonly Dictionary<string, Position.DepthEnum> lados = new Dictionary<string, Position.DepthEnum>();

    static string ChaveDoLado(Part p, Dictionary<string, object> d)
    {
        object[] h = L(d, "altura");
        return p.GetType().Name + (h.Length == 3 ? Math.Round(N(h[0])) + " " + Math.Round(N(h[1])) + " " + Math.Round(N(h[2])) : "");
    }

    static Position.DepthEnum Lado(Part p, Dictionary<string, object> d)
    {
        Position.DepthEnum v;
        return lados.TryGetValue(ChaveDoLado(p, d), out v) ? v : Position.DepthEnum.BEHIND;
    }

    static bool ConferirTopo(Part p, Dictionary<string, object> d)
    {
        double meia = D(d, "meia_altura", 0.0);
        if (meia <= 0) return true;
        double topo = (p is Beam ? ((Beam)p).StartPoint.Z : ((ContourPoint)((ContourPlate)p).Contour.ContourPoints[0]).Z);
        if (Math.Abs(p.GetSolid().MaximumPoint.Z - topo) < 1.0) return true;
        p.Position.Depth = p.Position.Depth == Position.DepthEnum.BEHIND ? Position.DepthEnum.FRONT : Position.DepthEnum.BEHIND;
        p.Modify();
        if (Math.Abs(p.GetSolid().MaximumPoint.Z - topo) >= 1.0) return false;
        lados[ChaveDoLado(p, d)] = p.Position.Depth;
        return true;
    }

    // --- giro do perfil curvo: a posição de repouso da seção na peça de vários pontos não está na documentação. Os giros possíveis são quartos de
    // volta a partir do plano do arco ou da vertical; vale o que dá a caixa e o centro de gravidade calculados pelo Estructo
    static double ultimoGiro = 0.0;

    static bool ConferirArco(Part p, Dictionary<string, object> d, string antes)
    {
        if (!(p is PolyBeam) || L(d, "caixa").Length != 2) return true;
        // cortada no Tekla, vale a caixa sem os cortes; o centro de gravidade, que eles mudam, não diz se a seção está de cabeça para baixo
        bool cortada = p.GetBooleans().GetSize() > 0;
        bool mesma = antes != "" && L(d, "base").Length == 2 && antes == L(d, "base")[0].ToString();       // nada mudou desde o envio anterior
        double melhor = p.Position.RotationOffset, menor = Afastado(p, d, !cortada);
        if (menor < (mesma ? 10.0 : 3.0)) return mesma || !cortada;
        foreach (double giro in GirosDoArco(d))
        {
            p.Position.RotationOffset = giro;
            if (!p.Modify()) continue;
            double afasta = Afastado(p, d, !cortada);
            if (afasta < menor) { menor = afasta; melhor = giro; }
            if (menor < 3.0) { ultimoGiro = giro; return !cortada; }
        }
        p.Position.RotationOffset = melhor;
        return p.Modify() && !cortada && menor < 10.0;                                                // a curva do sólido é feita de trechos retos
    }

    static IEnumerable<double> GirosDoArco(Dictionary<string, object> d)
    {
        var bases = new List<double> { ultimoGiro, 0.0 };
        object[] c = L(d, "contorno");
        foreach (Vector eixo in new[] { new Vector(Pt(d["tangente"])), new Vector(Pt(c[1]) - Pt(c[0])) })
        {
            Vector x = new Vector(eixo);
            x.Normalize();
            double a = Angulo(x, Math.Abs(x.Z) > 0.999999 ? new Vector(-1, 0, 0) : new Vector(0, 0, 1), new Vector(Pt(d["altura"])));
            bases.Add(a);
            bases.Add(-a);
        }
        return bases.SelectMany(b => new[] { b, b + 90.0, b + 180.0, b - 90.0 }).Select(g => Math.Round(Math.IEEERemainder(g, 360.0), 4)).Distinct();
    }

    // a maior diferença, em mm, entre a caixa e o centro da peça feita e os esperados
    static double Afastado(Part p, Dictionary<string, object> d, bool comCentro)
    {
        object[] caixa = L(d, "caixa");
        Solid s = p.GetSolid(Solid.SolidCreationTypeEnum.RAW);
        Point centro = comCentro ? new Point(Medida(p, "COG_X"), Medida(p, "COG_Y"), Medida(p, "COG_Z")) : Pt(d["centro"]);
        double maior = 0.0;
        foreach (Vector v in new[] { new Vector(s.MinimumPoint - Pt(caixa[0])), new Vector(s.MaximumPoint - Pt(caixa[1])), new Vector(centro - Pt(d["centro"])) })
            maior = Math.Max(maior, Math.Max(Math.Abs(v.X), Math.Max(Math.Abs(v.Y), Math.Abs(v.Z))));
        return maior;
    }

    static Part Nova(string classe)
    {
        if (classe == "ContourPlate") return new ContourPlate();
        if (classe == "PolyBeam") return new PolyBeam();
        return new Beam(classe == "Pilar" ? Beam.BeamTypeEnum.COLUMN : Beam.BeamTypeEnum.BEAM);
    }

    // TK.6: `esperado` é o modelo que a pessoa confirmou; se o aberto é outro, nada é gravado
    static void ConferirModelo(Model m, Dictionary<string, object> entrada)
    {
        object v;
        var esperado = entrada.TryGetValue("esperado", out v) ? v as Dictionary<string, object> : null;
        ModelInfo i = m.GetInfo();
        if (esperado != null && (S(esperado, "modelo") != (i.ModelName ?? "") || S(esperado, "pasta") != (i.ModelPath ?? "")))
            throw new ErroDaPonte("O modelo aberto no Tekla mudou depois da confirmação (agora é " + i.ModelName + "). Nada foi gravado.");
    }

    static object Gravar(Dictionary<string, object> entrada)
    {
        Model m = Aberto();
        ConferirModelo(m, entrada);
        WorkPlaneHandler plano = m.GetWorkPlaneHandler();
        TransformationPlane antes = plano.GetCurrentTransformationPlane();
        plano.SetCurrentTransformationPlane(new TransformationPlane());
        var mapa = new Dictionary<string, object>();
        var novas = new Dictionary<string, Part>();
        var avisos = new List<object>();
        int criadas = 0, atualizadas = 0, apagadas = 0;
        try
        {
            // o que já veio do Estructo: pela identificação gravada na peça
            var existentes = new Dictionary<string, Part>();
            var pelaGuid = new Dictionary<string, Part>();
            ModelObjectEnumerator.AutoFetch = true;
            ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Part) });
            while (en.MoveNext())
            {
                Part p = en.Current as Part;
                string id = p == null ? "" : Uda(p, ID);
                if (id != "" && !existentes.ContainsKey(id)) existentes[id] = p;
                if (p != null) pelaGuid[p.Identifier.GUID.ToString()] = p;
            }
            var enviadas = new HashSet<string>(L(entrada, "manter").Select(q => q.ToString()));
            // peças feitas no Tekla que o edifício também tem: só a seção muda, e o resto do que foi feito nelas fica
            int secoes = 0;
            foreach (Dictionary<string, object> d in L(entrada, "secoes"))
            {
                Part p;
                if (!pelaGuid.TryGetValue(S(d, "guid"), out p)) continue;
                p.Profile.ProfileString = S(d, "perfil");
                if (S(d, "material") != "") p.Material.MaterialString = S(d, "material");
                if (p.Modify()) secoes++; else avisos.Add(S(d, "nome") + ": o Tekla recusou a seção " + S(d, "perfil") + ".");
            }
            foreach (Dictionary<string, object> d in L(entrada, "pecas"))
            {
                string id = S(d, "id"), classe = S(d, "classe");
                enviadas.Add(id);
                Part p, dona;
                if (pelaGuid.TryGetValue(S(d, "guid"), out p))
                {
                    // a peça certa pelo GUID: numa cópia feita no Tekla a identificação se repete; a de outra obra passa a ser deste edifício
                    string anterior = Uda(p, ID);
                    if (anterior != id && existentes.TryGetValue(anterior, out dona) && dona.Identifier.GUID == p.Identifier.GUID) existentes.Remove(anterior);
                    existentes[id] = p;
                }
                bool nova = !existentes.TryGetValue(id, out p) || (p is ContourPlate) != (classe == "ContourPlate") || (p is PolyBeam) != (classe == "PolyBeam");
                if (nova)
                {
                    if (p != null) avisos.Add(S(d, "nome") + ": mudou de forma; a peça antiga ficou no Tekla, apague-a lá.");
                    p = Nova(classe);
                }
                // no perfil curvo, os cortes do envio anterior saem antes de a peça mudar: a que andou para além deles ficaria sem sólido, e a
                // caixa e o centro que se conferem são os da peça sem eles
                bool curva = L(d, "arco").Length == 3;
                if (!nova && curva) TirarCortes(p, Uda(p, PLANOS) == "1");
                Preencher(p, d);
                if (!(nova ? p.Insert() : p.Modify()))
                {
                    avisos.Add(S(d, "nome") + ": o Tekla recusou a peça (perfil " + S(d, "perfil") + ", material " + S(d, "material") + ").");
                    continue;
                }
                if (nova) criadas++; else atualizadas++;
                if (!ConferirGiro(p, d)) avisos.Add(S(d, "nome") + ": a seção ficou girada no Tekla; confira a peça.");
                if (!ConferirArco(p, d, nova ? "" : Uda(p, BASE_G))) avisos.Add(S(d, "nome") + ": a seção do perfil curvo não ficou no lugar no Tekla; confira a peça.");
                if (!ConferirTopo(p, d)) avisos.Add(S(d, "nome") + ": o topo ficou fora do nível no Tekla; confira a peça.");
                p.SetUserProperty(ID, id);
                p.SetUserProperty(TIPO, S(d, "tipo"));
                p.SetUserProperty(PAV, S(d, "pavimento"));
                object[] b2 = L(d, "base");
                if (b2.Length == 2) { p.SetUserProperty(BASE_G, b2[0].ToString()); p.SetUserProperty(BASE_S, b2[1].ToString()); }
                // os planos de corte não têm nome: a peça diz se o envio anterior a cortou por eles
                if (!nova && !curva) TirarCortes(p, L(d, "planos").Length > 0 || Uda(p, PLANOS) == "1");
                p.SetUserProperty(PLANOS, L(d, "planos").Length > 0 ? "1" : "0");
                foreach (object q in L(d, "planos"))
                    if (!Cortar(p, ((IEnumerable)q).Cast<object>().ToArray())) avisos.Add(S(d, "nome") + ": o Tekla recusou um corte; confira a forma da peça.");
                foreach (Dictionary<string, object> c in L(d, "cortes"))
                {
                    Part corte = Nova(S(c, "classe"));
                    Preencher(corte, c);
                    corte.Class = BooleanPart.BooleanOperativeClassName;
                    if (!corte.Insert()) { avisos.Add(S(d, "nome") + ": o Tekla recusou um furo."); continue; }
                    BooleanPart b = new BooleanPart();
                    b.Father = p;
                    b.SetOperativePart(corte);
                    if (!b.Insert()) avisos.Add(S(d, "nome") + ": o Tekla recusou um furo.");
                    corte.Delete();
                }
                mapa[id] = p.Identifier.GUID.ToString();
                novas[id] = p;
            }
            foreach (string aviso in Unir(L(entrada, "pecas").Cast<Dictionary<string, object>>(), novas)) avisos.Add(aviso);
            var sobra = new List<object>();
            foreach (KeyValuePair<string, Part> e in existentes)
                if (!enviadas.Contains(e.Key))
                {
                    sobra.Add(e.Value.Name);
                    // só a pedido, e só peça que o próprio Estructo criou
                    if (S(entrada, "apagar_sobras") == "True") { e.Value.Delete(); apagadas++; }
                }
            var barras = new Dictionary<string, object> { { "pecas", 0 }, { "iguais", 0 }, { "grupos", 0 }, { "barras", 0 } };
            foreach (Dictionary<string, object> d in L(entrada, "armaduras"))
            {
                Part p;
                // a deste envio na frente: a que mudou de forma foi feita de novo, e em `existentes` ainda está a antiga
                if (!novas.TryGetValue(S(d, "id"), out p) && !pelaGuid.TryGetValue(S(d, "guid"), out p) && !existentes.TryGetValue(S(d, "id"), out p))
                    avisos.Add(S(d, "nome") + ": as armaduras não foram, porque a peça não está no Tekla.");
                else Armar(p, d, barras, avisos);
            }
            var ligacoes = new Dictionary<string, object> { { "parafusos", 0 }, { "soldas", 0 }, { "iguais", 0 }, { "tiradas", 0 } };
            Func<object, Part> achar = delegate(object q)
            {
                var d = (Dictionary<string, object>)q;
                Part p;
                return novas.TryGetValue(S(d, "id"), out p) || pelaGuid.TryGetValue(S(d, "guid"), out p) || existentes.TryGetValue(S(d, "id"), out p) ? p : null;
            };
            Prender(m, entrada, achar, ligacoes, avisos);
            Grade(m, entrada, avisos);
            m.CommitChanges();
            return new Dictionary<string, object> { { "criadas", criadas }, { "atualizadas", atualizadas }, { "apagadas", apagadas }, { "secoes", secoes }, { "mapa", mapa }, { "fora_do_estructo", sobra }, { "armaduras", barras }, { "ligacoes", ligacoes },
                { "avisos", avisos }, { "tekla", Info() } };
        }
        finally { plano.SetCurrentTransformationPlane(antes); }
    }

    // --- componentes do Tekla (TK.5d): muda atributos, e o próprio componente refaz as peças dele ---------------------------------------
    static object Componentes(Dictionary<string, object> entrada)
    {
        Model m = Aberto();
        var respostas = new List<object>();
        foreach (Dictionary<string, object> d in L(entrada, "componentes"))
        {
            var r = new Dictionary<string, object> { { "guid", S(d, "guid") } };
            respostas.Add(r);
            try
            {
                BaseComponent c = m.SelectModelObject(new Identifier(new System.Guid(S(d, "guid")))) as BaseComponent;
                if (c == null) { r["erro"] = "o componente não está mais no modelo"; continue; }
                var antes = new List<object>();
                r["antes"] = antes;                                        // com o que já trocou, se um atributo falhar
                foreach (Dictionary<string, object> q in L(d, "atributos")) antes.Add(Trocar(c, q));
                r["mudou"] = c.Modify();
            }
            catch (Exception erro) { r["erro"] = erro.Message; }
        }
        m.CommitChanges();
        return new Dictionary<string, object> { { "componentes", respostas } };
    }

    // põe o valor novo e devolve o que havia; o atributo em branco tem o menor inteiro, que é como o Tekla guarda «padrão»
    static object Trocar(BaseComponent c, Dictionary<string, object> d)
    {
        string nome = S(d, "nome"), tipo = S(d, "tipo");
        object antes;
        if (tipo == "s")
        {
            string v = "";
            antes = c.GetAttribute(nome, ref v) ? v : "";
            c.SetAttribute(nome, S(d, "valor"));
        }
        else if (tipo == "i")
        {
            int v = 0;
            antes = c.GetAttribute(nome, ref v) ? v : int.MinValue;
            c.SetAttribute(nome, Convert.ToInt32(d["valor"], CultureInfo.InvariantCulture));
        }
        else
        {
            double v = 0.0;
            antes = c.GetAttribute(nome, ref v) ? v : (double)int.MinValue;
            c.SetAttribute(nome, N(d["valor"]));
        }
        return new Dictionary<string, object> { { "nome", nome }, { "tipo", tipo }, { "valor", antes } };
    }

    // --- ligações: os parafusos e as soldas entre as peças já gravadas ----------------------------------------------------------
    static void Prender(Model m, Dictionary<string, object> entrada, Func<object, Part> achar, Dictionary<string, object> conta, List<object> avisos)
    {
        // as do Estructo que ficam: as deste envio e as que prendem peças mudadas no Tekla
        var ficam = new HashSet<string>(L(entrada, "ligacoes").Select(q => q.ToString()));
        object[] parafusos = L(entrada, "parafusos"), soldas = L(entrada, "soldas");
        if (parafusos.Length == 0 && soldas.Length == 0 && !entrada.ContainsKey("ligacoes")) return;
        var enviadas = new Dictionary<string, string>();
        foreach (Dictionary<string, object> d in parafusos.Concat(soldas)) enviadas[S(d, "id")] = S(d, "marca");
        var iguais = new HashSet<string>();
        foreach (ModelObject o in Todos<BoltGroup>(m).Cast<ModelObject>().Concat(Todos<BaseWeld>(m).Cast<ModelObject>()))
        {
            string id = Uda(o, ID), marca;
            if (id == "") continue;                                         // feita no Tekla: fica
            if (enviadas.TryGetValue(id, out marca))
            {
                if (Uda(o, BASE_G) == marca && iguais.Add(id)) { conta["iguais"] = (int)conta["iguais"] + 1; continue; }
                o.Delete();
            }
            else if (!ficam.Contains(id) && S(entrada, "apagar_sobras") == "True") { o.Delete(); conta["tiradas"] = (int)conta["tiradas"] + 1; }
        }
        foreach (Dictionary<string, object> d in parafusos)
        {
            if (iguais.Contains(S(d, "id"))) continue;
            Part[] pecas = L(d, "pecas").Select(achar).ToArray();
            if (pecas.Any(p => p == null)) { avisos.Add(S(d, "nome") + ": os parafusos não foram, porque uma das peças não está no Tekla."); continue; }
            string erro = Parafusar(m, d, pecas);
            if (erro != "") avisos.Add(S(d, "nome") + ": " + erro);
            else conta["parafusos"] = (int)conta["parafusos"] + L(d, "pontos").Length;
        }
        foreach (Dictionary<string, object> d in soldas)
        {
            if (iguais.Contains(S(d, "id"))) continue;
            Part principal = achar(d["principal"]), secundaria = achar(d["secundaria"]);
            if (principal == null || secundaria == null) { avisos.Add(S(d, "nome") + ": a solda não foi, porque uma das peças não está no Tekla."); continue; }
            if (Soldar(d, principal, secundaria)) conta["soldas"] = (int)conta["soldas"] + 1;
            else avisos.Add(S(d, "nome") + ": o Tekla recusou a solda.");
        }
    }

    // o grupo é lançado num plano de trabalho em que o eixo z é o do parafuso, da cabeça para a porca; confere o lugar de cada um
    static string Parafusar(Model m, Dictionary<string, object> d, Part[] pecas)
    {
        Vector z = new Vector(Pt(d["direcao"])), x = Math.Abs(z.Z) > 0.9 ? new Vector(1, 0, 0) : new Vector(0, 0, 1);
        x = new Vector(x - z * x.Dot(z));
        x.Normalize();
        Vector y = z.Cross(x);
        Point[] pontos = L(d, "pontos").Select(q => Pt(q)).ToArray();
        WorkPlaneHandler plano = m.GetWorkPlaneHandler();
        TransformationPlane antes = plano.GetCurrentTransformationPlane();
        plano.SetCurrentTransformationPlane(new TransformationPlane(new CoordinateSystem(pontos[0], x, y)));
        try
        {
            var g = new BoltXYList();
            g.PartToBoltTo = pecas[0];
            g.PartToBeBolted = pecas[pecas.Length > 1 ? 1 : 0];
            foreach (Part p in pecas.Skip(2)) g.AddOtherPartToBolt(p);
            g.FirstPosition = new Point(0, 0, 0);
            g.SecondPosition = new Point(100, 0, 0);
            g.BoltSize = D(d, "diametro", 0.0);
            g.BoltStandard = S(d, "norma");
            g.Tolerance = D(d, "folga", 0.0);
            g.BoltType = BoltGroup.BoltTypeEnum.BOLT_TYPE_SITE;
            g.CutLength = D(d, "pega", 0.0) * 2 + 100;                      // só as peças do grupo são furadas
            g.Bolt = g.Washer1 = g.Nut1 = true;
            g.Position.Plane = Position.PlaneEnum.MIDDLE;
            g.Position.Depth = Position.DepthEnum.MIDDLE;
            g.Position.Rotation = Position.RotationEnum.FRONT;
            foreach (Point q in pontos)
            {
                Vector v = new Vector(q - pontos[0]);
                g.AddBoltDistX(v.Dot(x));
                g.AddBoltDistY(v.Dot(y));
            }
            if (!g.Insert()) return "o Tekla recusou os parafusos (" + S(d, "norma") + ", " + D(d, "diametro", 0.0).ToString(CultureInfo.InvariantCulture) + " mm).";
            g.SetUserProperty(ID, S(d, "id"));
            g.SetUserProperty(PAV, S(d, "nome"));
            g.SetUserProperty(BASE_G, S(d, "marca"));
            g.SetUserProperty(BASE_S, S(d, "resumo"));
            plano.SetCurrentTransformationPlane(new TransformationPlane());
            g.Select();
            double fora = 0.0;
            Vector eixo = new Vector(z);
            foreach (Point q in pontos)                                     // na reta do parafuso, seja qual for a altura
                fora = Math.Max(fora, g.BoltPositions.Cast<Point>().Min(b => { Vector v = new Vector(b - q); return new Vector(v - eixo * v.Dot(eixo)).GetLength(); }));
            return fora > 1.0 || g.BoltPositions.Count != pontos.Length ? "os parafusos ficaram fora do lugar no Tekla (" + Math.Round(fora) + " mm); confira." : "";
        }
        finally { plano.SetCurrentTransformationPlane(antes); }
    }

    static bool Soldar(Dictionary<string, object> d, Part principal, Part secundaria)
    {
        var w = new Weld();
        w.MainObject = principal;
        w.SecondaryObject = secundaria;
        w.ShopWeld = S(d, "obra") != "True";
        w.AroundWeld = S(d, "lados") == "Todo o contorno";
        w.TypeAbove = Tipo(S(d, "tipo"));
        w.SizeAbove = D(d, "perna", 0.0);
        if (S(d, "lados") == "Dois lados") { w.TypeBelow = w.TypeAbove; w.SizeBelow = w.SizeAbove; }
        else { w.TypeBelow = BaseWeld.WeldTypeEnum.WELD_TYPE_NONE; w.SizeBelow = 0.0; }
        BaseWeld.WeldElectrodeClassificationEnum eletrodo;
        if (Enum.TryParse("WELD_ELECTRODE_CLASSIFICATION_" + S(d, "eletrodo"), out eletrodo)) w.ElectrodeClassification = eletrodo;
        if (!w.Insert()) return false;
        w.SetUserProperty(ID, S(d, "id"));
        w.SetUserProperty(PAV, S(d, "nome"));
        w.SetUserProperty(BASE_G, S(d, "marca"));
        w.SetUserProperty(BASE_S, S(d, "resumo"));
        return true;
    }

    static BaseWeld.WeldTypeEnum Tipo(string t)
    {
        return t == "Penetração total" ? BaseWeld.WeldTypeEnum.WELD_TYPE_BEVEL_GROOVE_SINGLE_BEVEL_BUTT
            : t == "Penetração parcial" ? BaseWeld.WeldTypeEnum.WELD_TYPE_SINGLE_BEVEL_BUTT_WITH_BROAD_ROOT_FACE : BaseWeld.WeldTypeEnum.WELD_TYPE_FILLET;
    }

    // --- armaduras: cada fila de barras iguais é um RebarGroup, e a barra só, um SingleRebar --------------------------------------
    static void Armar(Part p, Dictionary<string, object> d, Dictionary<string, object> conta, List<object> avisos)
    {
        // as que o Estructo pôs antes nesta peça; as feitas no Tekla ficam
        var antigas = new List<Reinforcement>();
        ModelObjectEnumerator en = p.GetReinforcements();
        while (en.MoveNext())
        {
            Reinforcement r = en.Current as Reinforcement;
            if (r != null && Uda(r, ID) != "") antigas.Add(r);
        }
        object[] grupos = L(d, "barras");
        conta["pecas"] = (int)conta["pecas"] + 1;
        if (S(d, "refazer") != "True" && antigas.Count == grupos.Length && antigas.All(r => Uda(r, ID) == S(d, "marca")))
        {
            conta["iguais"] = (int)conta["iguais"] + 1;
            return;
        }
        foreach (Reinforcement r in antigas) r.Delete();
        int recusadas = 0, fora = 0;
        foreach (Dictionary<string, object> b in grupos)
        {
            Reinforcement r = L(b, "espacos").Length > 0 ? (Reinforcement)new RebarGroup() : new SingleRebar();
            r.Father = p;
            r.Name = S(b, "nome");
            r.Grade = S(b, "aco");
            r.Class = (int)N(S(b, "cor"));
            r.NumberingSeries = new NumberingSeries(S(b, "nome"), 1);
            r.RadiusValues = new ArrayList { D(b, "raio", 0.0) };
            r.OnPlaneOffsets = new ArrayList { 0.0 };
            r.FromPlaneOffset = 0.0;
            r.StartPointOffsetType = r.EndPointOffsetType = Reinforcement.RebarOffsetTypeEnum.OFFSET_TYPE_COVER_THICKNESS;
            r.StartPointOffsetValue = r.EndPointOffsetValue = 0.0;
            if (!Por(r, b)) { recusadas++; continue; }
            r.SetUserProperty(ID, S(d, "marca"));
            r.SetUserProperty(BASE_G, S(b, "base"));            // como foi enviado, para saber se mudou no Tekla
            conta["grupos"] = (int)conta["grupos"] + 1;
            conta["barras"] = (int)conta["barras"] + L(b, "espacos").Length + 1;
            if (!NoEixo(r, b)) fora++;
        }
        if (recusadas > 0) avisos.Add(S(d, "nome") + ": o Tekla recusou " + recusadas + " grupo(s) de barras.");
        if (fora > 0) avisos.Add(S(d, "nome") + ": " + fora + " grupo(s) de barras ficaram fora do lugar no Tekla; confira.");
    }

    // o desvio entre os pontos dados e o eixo da barra que o Tekla faz depende da forma: mede na primeira de cada forma e aproveita nas outras
    static readonly Dictionary<string, double> desvios = new Dictionary<string, double>();
    static readonly double[] TENTATIVAS = { 0.0, -0.5, 0.5, -1.0 };                // bitolas

    static string ChaveDaBarra(Dictionary<string, object> b) { return L(b, "pontos").Length + " " + (L(b, "espacos").Length > 0); }

    static bool Por(Reinforcement r, Dictionary<string, object> b)
    {
        double desvio;
        desvios.TryGetValue(ChaveDaBarra(b), out desvio);
        Lancar(r, b, desvio, new Vector(0, 0, 0));
        return r.Insert();
    }

    static void Lancar(Reinforcement r, Dictionary<string, object> b, double desvio, Vector passo)
    {
        var poligono = new Polygon();
        foreach (object q in L(b, "pontos")) poligono.Points.Add(new Point(Pt(q) + passo));
        r.OnPlaneOffsets = new ArrayList { desvio * D(b, "diametro", 0.0) };
        RebarGroup g = r as RebarGroup;
        if (g == null)
        {
            ((SingleRebar)r).Polygon = poligono;
            ((SingleRebar)r).Size = S(b, "bitola");
            return;
        }
        g.Size = S(b, "bitola");
        g.Polygons = new ArrayList { poligono };
        g.FromPlaneOffset = g.StartFromPlaneOffset = g.EndFromPlaneOffset = 0.0;
        g.StirrupType = RebarGroup.RebarGroupStirrupTypeEnum.STIRRUP_TYPE_POLYGONAL;
        g.ExcludeType = BaseRebarGroup.ExcludeTypeEnum.EXCLUDE_TYPE_NONE;
        g.SpacingType = BaseRebarGroup.RebarGroupSpacingTypeEnum.SPACING_TYPE_EXACT_SPACINGS;
        g.Spacings = new ArrayList(L(b, "espacos").Select(q => N(q)).ToArray());
        Point inicio = (Point)poligono.Points[0];
        g.StartPoint = new Point(inicio);
        g.EndPoint = new Point(inicio + new Vector(new Vector(Pt(b["direcao"])) * L(b, "espacos").Sum(q => N(q))));
    }

    // a caixa do eixo de todas as barras feitas contra a esperada: primeiro o tamanho (desvio no plano), depois o lugar (passo)
    static bool NoEixo(Reinforcement r, Dictionary<string, object> b)
    {
        Point[] alvo = CaixaEsperada(b), feita = CaixaFeita(r);
        if (feita == null) return false;
        if (Perto(alvo, feita)) return true;
        string chave = ChaveDaBarra(b);
        foreach (double desvio in TENTATIVAS)
        {
            Lancar(r, b, desvio, new Vector(0, 0, 0));
            if (!r.Modify() || (feita = CaixaFeita(r)) == null) continue;
            if (!Perto(alvo, feita))
            {
                Vector passo = new Vector((alvo[0].X + alvo[1].X - feita[0].X - feita[1].X) / 2, (alvo[0].Y + alvo[1].Y - feita[0].Y - feita[1].Y) / 2,
                    (alvo[0].Z + alvo[1].Z - feita[0].Z - feita[1].Z) / 2);
                Lancar(r, b, desvio, passo);
                if (!r.Modify() || (feita = CaixaFeita(r)) == null || !Perto(alvo, feita)) continue;
            }
            desvios[chave] = desvio;
            return true;
        }
        return false;
    }

    static bool Perto(Point[] a, Point[] b) { return Distance.PointToPoint(a[0], b[0]) < 1.0 && Distance.PointToPoint(a[1], b[1]) < 1.0; }

    static Point[] Caixa(IEnumerable<Point> pontos)
    {
        Point[] q = pontos.ToArray();
        if (q.Length == 0) return null;
        return new[] { new Point(q.Min(p => p.X), q.Min(p => p.Y), q.Min(p => p.Z)), new Point(q.Max(p => p.X), q.Max(p => p.Y), q.Max(p => p.Z)) };
    }

    static Point[] CaixaEsperada(Dictionary<string, object> b)
    {
        Point[] q = L(b, "pontos").Select(p => Pt(p)).ToArray();
        double c = L(b, "espacos").Sum(s => N(s));
        if (c <= 0) return Caixa(q);
        Vector v = new Vector(new Vector(Pt(b["direcao"])) * c);
        return Caixa(q.Concat(q.Select(p => new Point(p + v))));
    }

    static Point[] CaixaFeita(Reinforcement r)
    {
        ArrayList barras = r.GetRebarGeometries(false);
        return barras == null ? null : Caixa(barras.Cast<RebarGeometry>().SelectMany(g => g.Shape.Points.Cast<Point>()));
    }

    // o corte por um plano: ponto e normal para fora, para o lado do que sai
    static bool Cortar(Part p, object[] plano)
    {
        Vector n = new Vector(Pt(plano[1]));
        Vector x = Math.Abs(n.Z) > 0.9 ? new Vector(1, 0, 0) : new Vector(0, 0, 1);
        x = new Vector(x - n * x.Dot(n));
        x.Normalize();
        CutPlane c = new CutPlane();
        c.Father = p;
        c.Plane = new Plane { Origin = Pt(plano[0]), AxisX = new Vector(x * 1000.0), AxisY = new Vector(n.Cross(x) * 1000.0) };
        return c.Insert();
    }

    // as peças de um mesmo "conjunto" (as fatias da escada helicoidal) numa unidade só, com a primeira como principal
    static IEnumerable<string> Unir(IEnumerable<Dictionary<string, object>> pecas, Dictionary<string, Part> novas)
    {
        var ruins = new List<string>();
        foreach (IGrouping<string, Dictionary<string, object>> g in pecas.Where(d => S(d, "conjunto") != "").GroupBy(d => S(d, "conjunto")))
        {
            Part principal;
            if (!novas.TryGetValue(g.Key, out principal)) continue;
            Assembly a = principal.GetAssembly();
            int entram = 0;
            foreach (Dictionary<string, object> d in g)
            {
                Part p;
                if (S(d, "id") == g.Key || !novas.TryGetValue(S(d, "id"), out p) || p.GetAssembly().Identifier.GUID == a.Identifier.GUID) continue;
                a.Add(p);
                entram++;
            }
            if (entram > 0 && !a.Modify()) ruins.Add(S(g.First(), "nome") + ": o Tekla não juntou as placas numa unidade só.");
        }
        return ruins;
    }

    static void TirarCortes(Part p, bool planos)
    {
        // só os furos que o Estructo pôs, pelo nome (o Tekla não guarda propriedades do usuário no furo); os do usuário ficam
        // e, na peça que o Estructo corta por planos (sapata chanfrada, muro em esquadria), esses cortes: eles não têm nome
        var tirar = new List<ModelObject>();
        ModelObjectEnumerator en = p.GetBooleans();
        while (en.MoveNext())
        {
            BooleanPart b = en.Current as BooleanPart;
            if (b != null && b.OperativePart != null && b.OperativePart.Name == FURO) tirar.Add(b);
            if (planos && en.Current is CutPlane) tirar.Add(en.Current);
        }
        foreach (ModelObject b in tirar) b.Delete();
    }

    static void Grade(Model m, Dictionary<string, object> entrada, List<object> avisos)
    {
        object v;
        if (!entrada.TryGetValue("malha", out v) || v == null) return;
        var d = (Dictionary<string, object>)v;
        Grid g = null;
        ModelObjectEnumerator en = m.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Grid) });
        while (en.MoveNext())
            if (en.Current is Grid && Uda(en.Current, ID) == S(d, "nome")) g = (Grid)en.Current;
        bool nova = g == null;
        if (nova) g = new Grid();
        g.Name = S(d, "nome");
        g.CoordinateX = S(d, "x"); g.CoordinateY = S(d, "y"); g.CoordinateZ = S(d, "z");
        g.LabelX = S(d, "rotulo_x"); g.LabelY = S(d, "rotulo_y"); g.LabelZ = S(d, "rotulo_z");
        double f = D(d, "folga", 2000.0);
        g.ExtensionLeftX = g.ExtensionLeftY = g.ExtensionLeftZ = g.ExtensionRightX = g.ExtensionRightY = g.ExtensionRightZ = f;
        if (!(nova ? g.Insert() : g.Modify())) avisos.Add("O Tekla recusou a malha de eixos e níveis.");
        else
        {
            g.SetUserProperty(ID, S(d, "nome"));      // o Tekla não guarda o nome da malha
            if (S(entrada, "envio") != "") g.SetUserProperty(ENVIO, S(entrada, "envio"));      // diz até que envio o modelo foi salvo
        }
    }
}
