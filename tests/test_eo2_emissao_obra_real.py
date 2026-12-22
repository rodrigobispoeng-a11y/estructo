"""EO.2 (07/12/2026): erros graves achados na emissão da OBRA-3 pelo Estructo × entrega real."""
from __future__ import annotations

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.pilares import armacao_modelo as am


def _edificio():
    e = Edificio(nome="E")
    e.pavimentos = [Pavimento(nome="TERREO", cota=0.0, pe_direito=0.0),
                    Pavimento(nome="SUPERIOR", cota=3.0, pe_direito=3.0),
                    Pavimento(nome="ATICO", cota=6.0, pe_direito=3.0)]
    return e


def test_nivel_do_lance_nunca_e_o_id_interno():
    """Achado F1: o pilar que morre abaixo do nível da planta (topo do lance a 5,0 m, ático a 6,0 m) levava o UUID do
    lance como nome do nível no desenho; agora leva o nome da planta do lance."""
    e = _edificio()
    atico = e.pavimentos[2]
    assert am._nivel(e, 3.0, e.pavimentos[1].id) == "SUPERIOR"          # na cota: a ocorrência
    assert am._nivel(e, 5.0, atico.id) == "ATICO"                       # fora da cota: o nome da planta
    assert am._nivel(e, 5.0, f"{atico.id}#1") == "ATICO"
    assert am._nivel(e, 5.0, "sem-planta") == "sem-planta"              # sem planta: o que veio (nada a inventar)


def test_planta_alta_fica_na_escala_da_vista_ocupando_o_pe_da_folha():
    """Achado C2/D1: a planta do Térreo da OBRA-3 (15,7 × 23,6 m com as cotas) saía em 1:75 «porque não coube em 1:50».
    Oráculo à mão (A1 841 × 594, critérios padrão): em 1:50 a planta tem 23 500/50 = 470 mm de altura; a moldura vai de
    y = 10 a 584 mm e, com 10 mm de afastamento, a planta cabe de 20 a 574 mm (554 mm); a faixa dos detalhes típicos
    ocupa o pé até y = 110 mm, e acima dela sobram 574 − 110 = 464 < 470 mm. Sem a faixa, 554 ≥ 470 mm. A faixa está
    vazia: a planta fica em 1:50 e ocupa o pé (como na entrega real)."""
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo
    _projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    assert c.altura_detalhes_tipicos == 100.0
    r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=lambda pid, n=None: (_retangulo(15000, 23500), 50),
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    ed.folhas.extend(r.novas)
    hist.executar(r.diferenca)
    folha = r.novas[0]
    docs = {d.id: d for d in ed.documentos}
    planta = next(v for v in fl.vistas_da_folha(ed, folha.id) if docs[v.documento_id].tipo == "planta_formas")
    assert planta.escala == 50
    assert folha.planta_no_pe
    assert "detalhes_tipicos" not in fl.papel_da_folha(folha, c).reservas
    assert not [x for x in r.resumo if "não coube" in x]
    assert not [x for x in fl.problemas_da_folha(ed, folha, c) if "Planta" in x]


def test_planta_que_cabe_mantem_a_faixa_dos_detalhes_tipicos():
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo
    _projeto, ed, pav, hist = _edificio()
    r = gf.gerar(ed, {"formas"}, [pav.id], CriteriosPranchas(),
                 planta=lambda pid, n=None: (_retangulo(15000, 20000), 50),
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    assert not r.novas[0].planta_no_pe


def test_laje_fora_do_escopo_leva_nao_detalhada_e_nao_impossivel():
    """Achado H1 (D-1330): na OBRA-3 as lajes L106, L111, L201, L301, L304, L309, L314 saíam «IMPOSSÍVEL DIMENSIONAR»
    só porque o contorno não é retangular («entra nesta versão») e a L107 pela borda livre («fica para a L.7c»): são
    limites do detalhamento automático, não do dimensionamento. A L103 (Md não cabe na nervura) continua impossível."""
    from types import SimpleNamespace

    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    from estructo.desenho import tarja_igualado as tj
    q = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
    pav = SimpleNamespace(lajes=[SimpleNamespace(id=i, contorno=q) for i in ("a", "b", "c")])
    docs = [dd.DocumentoDesenho(tipo="armadura_laje", nome=n, escala=50) for n in ("positiva", "negativa")]
    ld._tarjar_recusadas(docs, pav, [
        SimpleNamespace(laje_id="a", nome="L106", erro="L106: só a laje retangular alinhada aos eixos entra nesta versão"),
        SimpleNamespace(laje_id="b", nome="L107",
                        erro="L107: o lado x0 não está todo sobre uma viga (borda livre fica para a L.7c)"),
        SimpleNamespace(laje_id="c", nome="L103",
                        erro="negativo y0: Md = 13.85 kN·m por nervura não cabe na nervura (compressão embaixo)")])
    for doc in docs:
        assert doc.aplicacao["nao_detalhadas"] == ["L106", "L107"]
        assert doc.aplicacao["impossiveis"] == ["L103"]
        textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
        assert textos.count(tj.TEXTO_NAO_DETALHADA) == 2 and textos.count(tj.TEXTO_IMPOSSIVEL) == 1
    assert tj.N_TARJA_NAO_DETALHADA in __import__("estructo.desenho.comandos_documento",
                                                   fromlist=["x"]).niveis_de_tarja()


def _prancha_de_pilares_sintetica(caminho):
    """Prancha de pilares no padrão do TQS (cm de papel, A1 84,1 × 59,4): dois pilares, cada um num quadro fechado
    (INDICACAO) com o título dentro, e à direita a tabela e o carimbo com o nome do proprietário."""
    import ezdxf
    dxf = ezdxf.new("R12")
    for c in ("TITULOS", "INDICACAO", "TEXTARM", "FERROLONG", "LINHACOTA"):
        dxf.layers.add(c)
    msp = dxf.modelspace()
    for x0, nome in ((3.0, "P1 Lance 1"), (16.0, "P2 Lance 1")):
        msp.add_polyline2d([(x0, 12.0), (x0 + 9.0, 12.0), (x0 + 9.0, 21.0), (x0, 21.0)], close=True,
                           dxfattribs={"layer": "INDICACAO"})
        msp.add_text(nome, dxfattribs={"layer": "TITULOS", "height": 0.4, "insert": (x0 + 1.0, 20.0)})
        msp.add_line((x0 + 5.0, 13.0), (x0 + 5.0, 19.0), dxfattribs={"layer": "FERROLONG"})
        msp.add_text("4 N1 %%C10 C=300", dxfattribs={"layer": "TEXTARM", "height": 0.25,
                                                     "insert": (x0 + 5.5, 16.0), "rotation": 90})
    msp.add_text("PROPRIETARIO: CLIENTE SIGILOSO", dxfattribs={"layer": "TEXTARM", "height": 0.3,
                                                              "insert": (66.0, 8.0)})
    msp.add_polyline2d([(65.0, 1.0), (83.0, 1.0), (83.0, 15.0), (65.0, 15.0)], close=True,
                       dxfattribs={"layer": "TEXTARM"})
    dxf.saveas(caminho)


def test_pilar_do_dxf_do_tqs_so_com_o_que_esta_no_quadro_dele(tmp_path):
    """Achado F2/F3 (folhas 009–011 da OBRA-3): o pilar sem DWG nativo, lido do DXF do TQS, trazia o carimbo do
    cliente, a tabela e os quadros vazios dos vizinhos. Oráculo: o quadro do P2 vai de x = 16 a 25 cm e de y = 12 a
    21 cm de papel; nada fora dele entra no documento, e o texto do carimbo nunca entra."""
    from estructo.desenho import documento as dd
    from estructo.tqs import dxf_ferros as df
    from estructo.tqs import reserva_dxf as rd
    arq = tmp_path / "007-PIL.DXF"
    _prancha_de_pilares_sintetica(str(arq))
    des, leis, regs = df.ler_elementos(str(arq))
    reg = next(r for r in regs if r.titulo.startswith("P2"))
    assert rd.moldura_do_titulo(des, reg) == (16.0, 12.0, 25.0, 21.0)
    lei = next(x for x in leis if x.titulo.startswith("P2"))
    doc = rd.documento_da_reserva(lei, reg, des, "armadura_pilar")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert not [t for t in textos if "CLIENTE" in t or "PROPRIETARIO" in t]
    cx = dd.caixa(doc)
    s = (lei.escala or float(lei.escala_desenho)) / 100.0      # m do objeto por cm de papel
    assert cx[2] - cx[0] <= 9.0 * s + 1e-6 and cx[3] - cx[1] <= 9.0 * s + 1e-6


def test_locacao_recebe_notas_e_simbologia_do_template(monkeypatch):
    """Achado C1: a folha de locação saía sem notas e sem simbologia. A «000-LOCAÇÃO» do arquivo do escritório tem as
    mesmas notas e simbologia da «000-FÔRMAS»: a planta de locação (pavimento Fundação) também as recebe."""
    from estructo.desenho import template_escritorio as te
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.emissao import Folha
    monkeypatch.setattr(te, "disponivel", lambda criterios=None: True)
    e = Edificio(nome="E")
    fund = Pavimento(nome="FUNDACAO", cota=0.0, tipo="Fundação")
    e.pavimentos = [fund]
    assert te.leva_notas(e, Folha("Planta de locação", "Formas", "A1", fund.id))
    assert not te.leva_notas(e, Folha("Pilares", "Armação de pilares", "A1", ""))


def _edificio_com_cortes():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo import comandos as cm
    from tests.test_elementos_fisicos import _modelo
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _modelo())
    return projeto, ed, cm.Historico(projeto)


def test_corte_do_edificio_corta_a_viga_e_ve_os_pilares():
    """Achado I1: geometria do corte. Oráculo à mão (modelo de `test_elementos_fisicos._modelo`): o corte a = (−1; 2),
    b = (7; 2) atravessa a V2 (eixo x = 3, b = 14 cm) em u = 3 − (−1) = 4 m, de 3,93 a 4,07 m, com o topo na cota da
    primeira ocorrência do Tipo (3,00 m) e o fundo 40 cm abaixo (2,60 m); olhando para +y (esquerda de a → b) até 2 m,
    não vê os pilares (y = 0, atrás do plano); com a linha para −x (a = (7; 2), b = (−1; 2)) a vista é para −y e os
    pilares aparecem: P1 em x = 0 → u = 7 − 0 = 7, P2 em x = 6 → u = 7 − 6 = 1."""
    from estructo.desenho import cortes_edificio as ce
    from estructo.modelo import CortePlanta
    _p, ed, _h = _edificio_com_cortes()
    nomes = ce._nomes(ed)
    # a geometria inteira (sem a interrupção das repetições do meio, D-1600)
    g = ce.geometria(ed, CortePlanta("A", (-1.0, 2.0), (7.0, 2.0), "edificio", 2.0), interromper=False)
    v2 = [r for r in g.cortados if nomes.get(r.elemento_id) == "V2"]
    assert v2 and min(r.u0 for r in v2) == pytest.approx(3.93, abs=1e-6)
    assert max(r.u1 for r in v2) == pytest.approx(4.07, abs=1e-6)
    # o Tipo se repete 8 vezes (pé-direito 2,88 m): a V2 é cortada em cada ocorrência, a última com topo em
    # 3,00 + 7 × 2,88 = 23,16 m
    assert sorted({round(r.z1, 2) for r in v2}) == [round(3.0 + 2.88 * k, 2) for k in range(8)]
    assert min(r.z0 for r in v2) == pytest.approx(2.6)
    assert not [r for r in g.vistos if r.tipo == "Pilar"]
    g2 = ce.geometria(ed, CortePlanta("A", (7.0, 2.0), (-1.0, 2.0), "edificio", 3.0))
    us = sorted({round((r.u0 + r.u1) / 2, 1) for r in g2.vistos if r.tipo == "Pilar"})
    assert us == [1.0, 7.0]
    assert [round(c, 2) for c, _n in g2.niveis][:3] == [-1.5, 0.0, 3.0]


def test_gerar_cortes_poe_os_cortes_automaticos_numa_folha_de_cortes():
    """Achado I1: a categoria «Cortes» no Gerar detalhamento. Sem corte no edifício, quatro automáticos (A a D, como as folhas 031
    e 032 da entrega real), cada um num desenho da folha «Cortes» do edifício; `folha_do_corte` acha a folha (para as marcas das plantas, EO.3)."""
    from estructo.desenho import cortes_edificio as ce
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    assert ("cortes", "Cortes do edifício") in gf.CATEGORIAS
    _p, ed, hist = _edificio_com_cortes()
    r = gf.gerar(ed, {"cortes"}, None, CriteriosPranchas())
    assert [c.titulo for c in r.cortes] == ["A", "B", "C", "D"]
    assert len(r.novas) >= 1 and r.novas[0].conteudo == "Cortes" and not r.nao_couberam
    ed.folhas.extend(r.novas)
    ed.cortes = list(r.cortes)
    hist.executar(r.diferenca)
    docs = [d for d in ed.documentos if ce.e_corte_do_edificio(d)]
    assert sorted(d.nome for d in docs) == ["Corte A-A", "Corte B-B", "Corte C-C", "Corte D-D"]
    assert ce.folha_do_corte(ed, ed.cortes[0].id) is r.novas[0]
    assert all(ce.folha_do_corte(ed, c.id) in r.novas for c in ed.cortes)
    # gerar de novo não repete
    r2 = gf.gerar(ed, {"cortes"}, None, CriteriosPranchas())
    assert not r2.novas and not r2.cortes and r2.diferenca.vazia


def test_plantas_de_formas_sao_feitas_ja_com_os_cortes_automaticos():
    """Achado da emissão de 07/12 19h46: os cortes automáticos entravam no modelo depois das plantas; refeita na
    emissão, a planta ganhava a linha e as letras dos cortes, crescia e saía da moldura. A planta da folha é feita já
    com eles no modelo, e o modelo volta como estava (a tela grava `r.cortes` no desfazer)."""
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_planta_corte_na_folha_27_11 import _retangulo
    _p, ed, _hist = _edificio_com_cortes()
    pav = ed.pavimentos[0]
    vistos = []

    def planta(pid, n=None):
        vistos.append([c.titulo for c in ed.cortes])
        return _retangulo(15000, 12000), 50

    r = gf.gerar(ed, {"formas", "cortes"}, [pav.id], CriteriosPranchas(), planta=planta)
    assert vistos and vistos[0] == ["A", "B", "C", "D"]
    assert [c.titulo for c in r.cortes] == ["A", "B", "C", "D"]
    assert ed.cortes == []


def test_folha_de_cortes_sem_areas_reservadas():
    """Na entrega real (OBRA-3, folha 031) os cortes A-A e B-B ficam um sobre o outro na folha toda: a folha «Cortes»
    não reserva notas, corte esquemático nem detalhes típicos."""
    from estructo.desenho import folha as fl
    from estructo.modelo.emissao import Folha
    from estructo.modelo.pranchas import CriteriosPranchas
    assert fl.papel_da_folha(Folha("Cortes", "Cortes", "A1", ""), CriteriosPranchas()).reservas == {}
    assert fl.papel_da_folha(Folha("Fôrmas", "Formas", "A1", "p"), CriteriosPranchas()).reservas


def test_corte_do_edificio_leva_a_altura_de_piso_a_piso():
    """Como os níveis da folha 031 real: entre −1,50 e 0,00 a altura 1,50; entre 0,00 e 3,00, 3,00 (níveis do
    modelo do teste acima), girados 90°, na camada dos níveis."""
    from estructo.desenho import cortes_edificio as ce
    from estructo.modelo import CortePlanta
    _p, ed, _h = _edificio_com_cortes()
    dxf = ce.dxf_do_corte(ed, CortePlanta("A", (7.0, 2.0), (-1.0, 2.0), "edificio", 3.0), 50)
    girados = [t.dxf.text for t in dxf.modelspace().query("TEXT")
               if t.dxf.layer == "CORTE-NIVEL" and abs(t.dxf.rotation - 90.0) < 1e-6]
    assert girados[:2] == ["1,50", "3,00"]


def test_cortes_automaticos_a_um_terco_e_dois_tercos():
    """Oráculo à mão: edifício com pontos de x 0 a 9 e y 0 a 6 (sem pilar perto das linhas): A em y = 2 e C em y = 4
    (x), B em x = 3 e D em x = 6 (y); A olha para +y (4 m até a borda, mais a folga), C para −y."""
    from types import SimpleNamespace
    from estructo.desenho import cortes_edificio as ce
    ed = SimpleNamespace(pilares=[], pavimentos=[], cortes=[])
    orig = ce._pontos_em_planta
    ce._pontos_em_planta = lambda e: [(0.0, 0.0), (9.0, 6.0)]
    try:
        cs = ce.cortes_automaticos(ed)
    finally:
        ce._pontos_em_planta = orig
    assert [c.titulo for c in cs] == ["A", "B", "C", "D"]
    a, b, c, d = cs
    assert a.a[1] == a.b[1] == pytest.approx(2.0) and a.b[0] > a.a[0]
    assert c.a[1] == pytest.approx(4.0) and c.b[0] < c.a[0]
    assert b.a[0] == pytest.approx(3.0) and d.a[0] == pytest.approx(6.0)
    assert a.profundidade == pytest.approx(4.0 + ce.FOLGA_LINHA)


def test_corte_opaco_esconde_o_que_esta_atras():
    """Pedido de 07/12 17h10 Cuiabá: o corte é opaco, como o do TQS. Oráculo à mão: um pilar visto a 3 m (u 0–1,
    z 0–3) atrás de uma viga vista a 1 m (u −1–2, z 1–2): do pilar ficam só as verticais fora da viga (z 0–1 e 2–3) e
    as horizontais de baixo e de cima; da viga, o contorno inteiro. Uma laje cortada (u −1–2, z 2,5–2,6) tapa também a
    viga? Não: não se sobrepõem. A laje corta o pilar entre 2,5 e 2,6."""
    from estructo.desenho import cortes_edificio as ce
    g = ce.GeometriaCorte(10.0)
    g.vistos = [ce.Retangulo("p", "Pilar", 0.0, 1.0, 0.0, 3.0, 3.0), ce.Retangulo("v", "Viga", -1.0, 2.0, 1.0, 2.0, 1.0)]
    g.cortados = [ce.Retangulo("l", "Laje", -1.0, 2.0, 2.5, 2.6)]
    segs = set(ce.linhas_visiveis(g))
    # pilar: verticais em u = 0 e u = 1 só em z 0–1, 2–2,5 e 2,6–3
    for u in (0.0, 1.0):
        assert (u, 0.0, u, 1.0) in segs and (u, 2.0, u, 2.5) in segs and (u, 2.6, u, 3.0) in segs
        assert not any(s[0] == s[2] == u and s[1] < 1.5 < s[3] for s in segs)
    assert (0.0, 0.0, 1.0, 0.0) in segs and (0.0, 3.0, 1.0, 3.0) in segs
    # viga inteira (está na frente)
    assert (-1.0, 1.0, 2.0, 1.0) in segs and (-1.0, 1.0, -1.0, 2.0) in segs and (2.0, 1.0, 2.0, 2.0) in segs


def test_corte_junta_os_lances_do_pilar():
    """Dois lances do mesmo pilar (z 0–3 e 3–6, mesma faixa em u) viram um retângulo z 0–6 (sem a junta)."""
    from estructo.desenho import cortes_edificio as ce
    r = ce._juntar_lances([ce.Retangulo("p", "Pilar", 0.0, 0.3, 3.0, 6.0, 2.0),
                           ce.Retangulo("p", "Pilar", 0.0, 0.3, 0.0, 3.0, 2.0)])
    assert [(x.z0, x.z1) for x in r] == [(0.0, 6.0)]


def test_corte_cinza_so_em_nervura_viga_e_pilar():
    """Pedido do Eng. Rodrigo (10/12/2026, substitui a leitura de 07/12 da folha 031): todo concreto cortado é cinza
    (capa, laje maciça, nervura, viga); só o enchimento fica branco. L1 com capa 17,16–17,20 e nervura 17,00–17,16;
    L2 maciça 3,00–3,10; V1 viga."""
    from estructo.desenho import cortes_edificio as ce
    capa = ce.Retangulo("l1", "Laje", 0, 4, 17.16, 17.20)
    nerv = ce.Retangulo("l1", "Laje", 1, 1.1, 17.0, 17.16)
    eps = ce.Retangulo("l1", "Enchimento", 1.1, 1.6, 17.0, 17.16)
    mac = ce.Retangulo("l2", "Laje", 0, 4, 3.0, 3.1)
    vig = ce.Retangulo("v1", "Viga", 4, 4.2, 2.6, 3.1)
    macico = ce.Retangulo("l1", "Laje", 2, 3, 17.0, 17.16)        # região maciça sob a capa, 1 m
    todos = [capa, nerv, eps, mac, vig, macico]
    assert [ce.com_hachura(r, todos) for r in todos] == [True, True, False, True, True, True]
    g = ce.GeometriaCorte(5.0, cortados=todos)
    from types import SimpleNamespace
    ed = SimpleNamespace(pilares=[], pavimentos=[])
    dxf = ce.dxf_do_corte(ed, SimpleNamespace(titulo="A"), 50, g)
    ordem = [e.dxftype() for e in dxf.modelspace() if e.dxf.layer in ("CORTE-HACHURA", "SECVIGA")]
    assert ordem.count("HATCH") == 5 and ordem.index("LWPOLYLINE") > max(i for i, t in enumerate(ordem) if t == "HATCH")


def test_corte_nome_so_do_pilar_da_frente():
    """P6 a 1 m e P1 a 8 m na mesma faixa (folha 031: aparece P6, não P1)."""
    from types import SimpleNamespace
    from estructo.desenho import cortes_edificio as ce
    g = ce.GeometriaCorte(5.0, vistos=[ce.Retangulo("p1", "Pilar", 0, 0.3, 0, 3, 8.0),
                                       ce.Retangulo("p6", "Pilar", 0, 0.3, 0, 3, 1.0)])
    ed = SimpleNamespace(pilares=[SimpleNamespace(id="p1", nome="P1"), SimpleNamespace(id="p6", nome="P6")],
                         pavimentos=[])
    dxf = ce.dxf_do_corte(ed, SimpleNamespace(titulo="A"), 50, g)
    assert [t.dxf.text for t in dxf.modelspace().query("TEXT") if t.dxf.layer == "CORTE-NOME"] == ["P6"]


def test_corte_nome_do_pilar_em_cada_lance():
    """Pedido do Eng. Rodrigo (10/12/2026, substitui «P6» em cada lance da folha 031): o pilar visto leva o título uma
    vez só, abaixo da laje de cima do primeiro lance. Pilar de 0 a 6 m com níveis 0, 3 e 6: um nome em 3 − 0,65 m."""
    from types import SimpleNamespace
    from estructo.desenho import cortes_edificio as ce
    lances = ce._juntar_lances([ce.Retangulo("p6", "Pilar", 0, 0.3, 0, 3, 1.0),
                                ce.Retangulo("p6", "Pilar", 0, 0.3, 3, 6, 1.0)])
    g = ce.GeometriaCorte(5.0, vistos=lances, niveis=[(0.0, "T"), (3.0, "1"), (4.5, "H"), (6.0, "2")])
    ed = SimpleNamespace(pilares=[SimpleNamespace(id="p6", nome="P6")], pavimentos=[])
    dxf = ce.dxf_do_corte(ed, SimpleNamespace(titulo="A"), 50, g)
    ys = sorted(round(t.dxf.align_point[1]) for t in dxf.modelspace().query("TEXT") if t.dxf.text == "P6")
    assert ys == [2350]


def test_laje_cortada_para_na_face_da_viga():
    """Folha 031: a laje para na face da viga cortada. Laje u 0–5, viga u 2–2,2 (z 2,6–3,1, laje 3,0–3,1): a laje
    fica em 0–2 e 2,2–5; a viga inteira."""
    from estructo.desenho import cortes_edificio as ce
    r = ce._recortar_lajes([ce.Retangulo("l", "Laje", 0, 5, 3.0, 3.1), ce.Retangulo("v", "Viga", 2, 2.2, 2.6, 3.1)])
    assert sorted((x.tipo, x.u0, x.u1) for x in r) == [("Laje", 0, 2), ("Laje", 2.2, 5), ("Viga", 2, 2.2)]


def test_laje_vista_nao_entra_na_viga_vista():
    """Laje vista (u 0–5, z 3,0–3,1, a 2 m) e viga vista na mesma profundidade (u 2–2,2, z 2,6–3,1): a linha de baixo
    da laje (z 3,0) não atravessa a viga."""
    from estructo.desenho import cortes_edificio as ce
    g = ce.GeometriaCorte(5.0, vistos=[ce.Retangulo("l", "Laje", 0, 5, 3.0, 3.1, 2.0),
                                       ce.Retangulo("v", "Viga", 2, 2.2, 2.6, 3.1, 2.0)])
    segs = ce.linhas_visiveis(g)
    assert (0.0, 3.0, 2.0, 3.0) in segs and (2.2, 3.0, 5.0, 3.0) in segs
    assert not any(s[1] == s[3] == 3.0 and s[0] < 2.1 < s[2] for s in segs)


def test_corte_penas_dos_criterios():
    """Camada, cor e espessura da seção cortada e da vista saem dos critérios de pranchas (revisão de 07/12/2026
    22h54 UTC). Padrão: camadas da LAYERST de fôrmas (SECVIGA nível 30, SECVIGA2 nível 18), cores das camadas 30 e 18
    do DXF do corte da entrega (15 e 4), espessura da seção = pena de 0,381 mm medida no PDF da entrega (lineweight
    padrão mais perto 0,40) e da vista 0,212 mm (→ 0,20), D-1332."""
    from dataclasses import replace
    from types import SimpleNamespace
    from estructo.desenho import cortes_edificio as ce
    from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas
    assert ce.lineweight_dxf(0.381) == 40 and ce.lineweight_dxf(0.212) == 20 and ce.lineweight_dxf(0.35) == 35
    g = ce.GeometriaCorte(5.0, cortados=[ce.Retangulo("v1", "Viga", 4, 4.2, 2.6, 3.1)],
                          vistos=[ce.Retangulo("v2", "Viga", 0, 3, 2.6, 3.1, 2.0)])
    ed = SimpleNamespace(pilares=[], pavimentos=[])
    dxf = ce.dxf_do_corte(ed, SimpleNamespace(titulo="A"), 50, g)
    sec, vis = dxf.layers.get("SECVIGA"), dxf.layers.get("SECVIGA2")
    assert (sec.color, sec.dxf.lineweight, vis.color, vis.dxf.lineweight) == (15, 40, 4, 20)
    assert {e.dxf.layer for e in dxf.modelspace().query("LWPOLYLINE")} == {"SECVIGA"}
    assert {e.dxf.layer for e in dxf.modelspace().query("LINE")} == {"SECVIGA2"}
    c = replace(CriteriosPranchas(), camada_corte_vista="VISTA", cor_corte_vista=8, espessura_corte_vista=0.381)
    assert validar_criterios_pranchas(c) == []
    dxf = ce.dxf_do_corte(ed, SimpleNamespace(titulo="A"), 50, g, c)
    v = dxf.layers.get("VISTA")
    assert (v.color, v.dxf.lineweight) == (8, 40)
    ruim = replace(CriteriosPranchas(), cor_corte_secao=0, espessura_corte_vista=5.0)
    assert {campo for campo, _ in validar_criterios_pranchas(ruim)} == {"cor_corte_secao", "espessura_corte_vista"}
