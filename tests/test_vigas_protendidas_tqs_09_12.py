"""OBRA-3 R02 (09/12/2026): vigas protendidas do TQS com os cabos e a tabela dele (PRO####E/T.DXF, D-1339) e em
folha própria, como a 016 da entrega («02-SUPERIOR / DET. ARMADURA VIGAS / VIGAS PROTENDIDAS»)."""
from types import SimpleNamespace as NS

from estructo.desenho.gerar_folhas import conteudo_do_documento
from estructo.modelo.elementos import Viga
from estructo.protensao import tabela as ptab
from estructo.protensao.vigacalc import protensao_tqs as ptqs
from estructo.tqs import cabos_vigas as cv


def _cabo(nome, qtd, altura, comprimento):
    return ptqs.CaboTQS(nome, qtd, [(0.0, altura / 2), (comprimento, altura / 2)], [(0.0, altura / 2)], altura,
                        [[(0.0, 0.0), (comprimento, 0.0), (comprimento, altura), (0.0, altura)]], "P", "A",
                        "LONGITUDINAIS")


def test_cada_cabo_vai_para_a_viga_da_mesma_altura_e_comprimento(tmp_path, monkeypatch):
    # OBRA-3: C1 h = 30, 834 cm → VP101 (120/30, eixo de 8,15 m); C2 h = 50, 1114 cm → VP102 (26/50 e 26/30)
    (tmp_path / "PRO0004E.DXF").write_text("")
    (tmp_path / "PRO0004T.DXF").write_text("")
    cabos = [_cabo("C1", 7, 30.0, 834.3), _cabo("C2", 2, 50.0, 1113.7)]
    linha = ptqs.LinhaProtensao("C1", 3, 12.7, 7, 8.9, 186.7, 21, 21, 0, 0.0, 56.0)
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: cabos)
    monkeypatch.setattr(ptqs, "ler_tabela", lambda _c: ptqs.TabelaProtensao("CP190 RB 12.7 - 12.7", "Mono", [linha]))
    v1 = Viga("V901", b=1.2, h=0.30, pontos=[(0.0, 0.0), (8.15, 0.0)], protensao="Viga faixa protendida")
    v2 = Viga("V902", b=0.26, h=0.30, pontos=[(0.0, 0.0), (10.99, 0.0)], protensao="Viga protendida")
    v2.secoes_trecho = [{"b": 0.26, "h": 0.50, "trecho": 0}]
    comum = Viga("V1", b=0.19, h=0.30, pontos=[(0.0, 0.0), (8.15, 0.0)])
    pav = NS(id="s", nome="SUP", vigas=[comum, v1, v2])
    avisos = cv.importar_cabos_das_vigas(NS(pavimentos=[pav]), {"s": tmp_path})
    assert v1.protensao_tqs["cabo"]["nome"] == "C1" and v1.protensao_tqs["linha"]["ativas"] == 21
    assert v2.protensao_tqs["cabo"]["nome"] == "C2" and v2.protensao_tqs["linha"] is None
    assert comum.protensao_tqs == {}
    assert len(avisos) == 2
    c = cv.cabo_do_tqs(v1.protensao_tqs)
    assert (c.nome, c.quantidade, c.altura, c.ancoragem_fim) == ("C1", 7, 30.0, "A")


def test_linha_da_tabela_como_o_tqs_escreveu():
    linha = {"cabo": "C1", "cordoalhas": 3, "diametro": 12.7, "quantidade": 7, "comp_unitario": 8.9,
             "comp_total": 186.7, "ativas": 21, "passivas": 21, "intermediarias": 0, "along_ini": 0.0,
             "along_fin": 56.0}
    d = ptab.linha_do_tqs(linha, {"cabo": "C1", "massa_linear": 0.89})
    assert (d["cordoalhas"], d["quantidade"], d["total"], d["ativas"], d["along_fim"], d["massa_linear"]) == \
        (3, 7, 186.7, 21, 56.0, 0.89)


def test_viga_protendida_em_folha_propria():
    protendida = NS(aplicacao={"protensao": {}})
    comum = NS(aplicacao={})
    assert conteudo_do_documento(protendida, "vigas") == "Armação de vigas protendidas"
    assert conteudo_do_documento(comum, "vigas") == "Armação de vigas"


def test_pe_da_folha_das_protendidas_com_os_tipicos_da_biblioteca(monkeypatch):
    """Entrega 016: o pé da folha das vigas protendidas (notas de protensão, DET.01/DET.02, ancoragens) vem do detalhe
    típico nomeado nos critérios; folha que já tem típico fica como está."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import emissao as em
    from estructo.modelo import Edificio
    from estructo.modelo.pranchas import CriteriosPranchas
    det = dt.DetalheTipico("VIG-PROT-PE-DA-FOLHA", "Protensão", 50,
                           primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (10.0, 2.0)])])
    outro = dt.DetalheTipico("OUTRO", "Protensão", 50, primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 1.0)])])
    monkeypatch.setattr(gf, "biblioteca_de_tipicos", lambda: dt.BibliotecaDetalhes(detalhes=[outro, det]))
    e = Edificio("Ed")
    f = em.Folha("Det. armadura das vigas protendidas", em.CONTEUDO_VIGAS_PROTENDIDAS, "A1", "")
    e.folhas.append(f)
    criados, r = [], NS(resumo=[])
    c = CriteriosPranchas()
    assert c.tipicos_vigas_protendidas == ["VIG-PROT-PE-DA-FOLHA"]
    gf._tipicos_das_protendidas(e, f, c, criados, r)
    docs = {d.id: d for d in e.documentos}
    nomes = [docs[v.documento_id].nome for v in fl.vistas_da_folha(e, f.id)]
    assert nomes == ["VIG-PROT-PE-DA-FOLHA"] and len(criados) == 1
    gf._tipicos_das_protendidas(e, f, c, criados, r)          # de novo: não repete
    assert len(fl.vistas_da_folha(e, f.id)) == 1


def test_fck_do_pe_das_protendidas_vem_do_edificio(monkeypatch):
    """Pedido do Eng. Rodrigo (09/12/2026): o fck das notas do pé da folha é paramétrico, dos dados do edifício
    (fck dos protendidos) e o fckj do critério de protensão (padrão 25 MPa, 17.2.4.3.2)."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import Edificio
    from estructo.modelo import emissao as em
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.modelo.pranchas import CriteriosPranchas
    det = dt.DetalheTipico("VIG-PROT-PE-DA-FOLHA", "Protensão", 50,
                           primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (10.0, 2.0)])],
                           anotacoes=[DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="1. fck > {FCK_PROTENDIDOS} MPa"),
                                      DesenhoPlanta(tipo="Texto", pontos=[(1.0, 0.5)], texto="{FCKJ_PROTENSAO}")])
    monkeypatch.setattr(gf, "biblioteca_de_tipicos", lambda: dt.BibliotecaDetalhes(detalhes=[det]))
    e = Edificio("Ed")
    e.fck_vigas_protendidas = 45.0
    f = em.Folha("Det. armadura das vigas protendidas", em.CONTEUDO_VIGAS_PROTENDIDAS, "A1", "")
    e.folhas.append(f)
    gf._tipicos_das_protendidas(e, f, CriteriosPranchas(), [], NS(resumo=[]))
    docs = {d.id: d for d in e.documentos}
    doc = docs[fl.vistas_da_folha(e, f.id)[0].documento_id]
    textos = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto")
    assert textos == ["1. fck > 45 MPa", "25"]
    assert det.anotacoes[0].texto == "1. fck > {FCK_PROTENDIDOS} MPa"          # a biblioteca não muda


def test_fck_dos_protendidos_igual_ao_das_vigas_do_tqs():
    """O TQS não separa a classe dos protendidos: com viga protendida importada, fck_protendidos = fck das vigas."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import PROTENSAO_VIGA
    from estructo.tqs.edificio_pasta import fck_dos_protendidos_do_tqs
    e = Edificio("Ed", pavimentos=[Pavimento("02-SUPERIOR", 3.0, 3.0)])
    e.fck = 40.0
    e.pavimentos[0].vigas.append(Viga("V1"))
    fck_dos_protendidos_do_tqs(e)
    assert e.fck_vigas_protendidas == 35.0              # sem protendida: o padrão fica
    e.pavimentos[0].vigas[0].protensao = PROTENSAO_VIGA[1]
    fck_dos_protendidos_do_tqs(e)
    assert e.fck_vigas_protendidas == 40.0 and e.fck_protendidos == 35.0


def test_fck_proprio_das_vigas_protendidas(tmp_path):
    """Pedido do Eng. Rodrigo (09/12/2026): fck exclusivo das vigas protendidas nos dados do edifício; a viga marcada
    usa esse, não o dos elementos protendidos; o arquivo de antes (sem o campo) fica com o dos protendidos."""
    from estructo.modelo import Edificio, Pavimento
    e = Edificio("Ed", pavimentos=[Pavimento("02-SUPERIOR", 3.0, 3.0)])
    e.fck_protendidos, e.fck_vigas_protendidas = 35.0, 40.0
    assert e.fck_protendido(e.pavimentos[0]) == 40.0
    from estructo.modelo import arquivo_provisorio as prov
    from estructo.modelo import Projeto
    d = prov.para_dicionario(Projeto(edificios=[e]))
    d["projeto"]["edificios"][0].pop("fck_vigas_protendidas")
    d["projeto"]["edificios"][0]["fck_protendidos"] = 45.0
    assert prov.de_dicionario(d).edificios[0].fck_vigas_protendidas == 45.0


def test_coluna_de_notas_das_protendidas_no_alto_da_coluna_do_carimbo(monkeypatch):
    """Entrega 016: a coluna de notas (memorial dos escoramentos, concreto, protensão, normas) mora no alto da coluna
    do carimbo, encostada à esquerda dele, com o fck e o Eci das vigas protendidas; a relação do aço fica à esquerda
    da coluna."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import relacao_prancha as rp
    from estructo.modelo import Edificio
    from estructo.modelo import emissao as em
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.modelo.pranchas import CriteriosPranchas
    # 17,5 × 37,76 cm de papel na escala 1:50: a coluna da 016, da moldura ao carimbo
    notas = dt.DetalheTipico("VIG-PROT-NOTAS", "Protensão", 50,
                             primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (8.75, 18.88)])],
                             anotacoes=[DesenhoPlanta(tipo="Texto", pontos=[(1.0, 18.0)],
                                                      texto="fck = {FCK_PROTENDIDOS} MPa (Eci = {ECI_PROTENDIDOS} GPa)")])
    monkeypatch.setattr(gf, "biblioteca_de_tipicos", lambda: dt.BibliotecaDetalhes(detalhes=[notas]))
    e = Edificio("Ed")
    e.fck_vigas_protendidas = 40.0
    f = em.Folha("Det. armadura das vigas protendidas", em.CONTEUDO_VIGAS_PROTENDIDAS, "A1", "")
    e.folhas.append(f)
    c = CriteriosPranchas(modelo_carimbo="Escritório")
    assert c.notas_vigas_protendidas == ["VIG-PROT-NOTAS"]
    gf._tipicos_das_protendidas(e, f, c, [], NS(resumo=[]))
    p = fl.papel_da_folha(f, c)
    assert p.reservas["notas"] == (p.carimbo[0], p.carimbo[3], p.moldura[2], p.moldura[3])
    docs = {d.id: d for d in e.documentos}
    v = fl.vistas_da_folha(e, f.id)[0]
    caixa = fl.caixa_no_papel(v, docs[v.documento_id])
    assert abs(caixa[0] - p.carimbo[0]) < 1e-6 and abs(caixa[3] - p.moldura[3]) < 1e-6
    assert fl.conflitos_da_posicao(e, f, v.id, v.posicao, c) == []
    textos = [o.anotacao.texto for o in docs[v.documento_id].objetos if o.anotacao is not None]
    assert textos == ["fck = 40 MPa (Eci = 35,4 GPa)"]          # Eci = 5600·√40 (NBR 6118 8.2.8, granito)
    assert not rp.no_canto(f, c) and rp.coluna(f, c)[2] == p.carimbo[0]
    sem = CriteriosPranchas(modelo_carimbo="Escritório", notas_vigas_protendidas=[])
    assert rp.no_canto(f, sem) and fl.papel_da_folha(f, sem).reservas["notas"][3] == p.carimbo[3]


def test_tab_das_notas_do_tqs_vira_espacos(tmp_path):
    """As notas da 016 do TQS têm TAB depois do travessão («-\\tfck = 40 MPa»); a fonte do PDF não tem o caractere."""
    import ezdxf

    from estructo.desenho import importar_dxf_detalhe as imp
    d = ezdxf.new()
    d.modelspace().add_text("-\tfck = 40 MPa", dxfattribs={"height": 0.2, "insert": (0.0, 0.0)})
    d.modelspace().add_line((0.0, -1.0), (5.0, -1.0))
    d.saveas(tmp_path / "n.dxf")
    det, _ = imp.importar(str(tmp_path / "n.dxf"), "N", "Protensão", escala=50, unidade="cm", padrao_forma=True,
                          chamadas=False)
    assert [a.texto for a in det.anotacoes if a.tipo == "Texto"] == ["-  fck = 40 MPa"]


def test_notas_e_pe_em_todas_as_folhas_das_protendidas_d1627(monkeypatch):
    # OBRA-9 R02: 4 folhas de protendidas na entrega (032–035), todas com as notas e o pé da folha
    from estructo.desenho import gerar_folhas as gf
    vistas = []
    from estructo.desenho import folha as fl
    monkeypatch.setattr(gf, "_tipicos_das_protendidas", lambda e, f, c, cr, r: vistas.append(f))
    # a folha "v" ficou vazia (o detalhe não coube nela): não recebe notas nem pé
    monkeypatch.setattr(fl, "vistas_da_folha", lambda e, fid: [] if fid == "v" else [NS()])
    folhas = [NS(id="v"), NS(id="a"), NS(id="b"), NS(id="c")]
    gf._tipicos_nas_folhas_das_protendidas(NS(), folhas, None, [], NS(resumo=[]))
    assert vistas == folhas[1:]
