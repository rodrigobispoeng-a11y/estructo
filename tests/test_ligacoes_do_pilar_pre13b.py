"""PRE.13b (D-2977 e D-2978): a face do pilar atrás do consolo e o cintamento do topo. Oráculos calculados à mão nos testes."""
import copy
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import consolos_do_modelo as cdm
from estructo.aplicacoes import detalhar, memorias
from estructo.aplicacoes import ligacoes_do_pilar as lp
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo import bainhas_da_capa as bc
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.pilares import peca_ligacoes as plg
from estructo.pilares import peca_unica as pu
from estructo.pilares import processamento as pp
from estructo.pilares.arranjos import ArranjoRetangular
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
from tests.test_pilar_etapas_pre13 import _no_topo
from tests.test_viga_capa_negativa_pre11b import _capas, _engastada, _ferros, _textos


@pytest.fixture(scope="module")
def com_consolos():
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)), repeticoes=2)
    return p, e, pp.processar(p, e)


@pytest.fixture(scope="module")
def com_vigas_no_topo():
    p, e = _no_topo((0.0, 4.0, 16.0), ((0.0, 0.0), (4.0, 0.0), (16.0, 0.0)))
    grelhas = {}
    return p, e, pp.processar(p, e), lp.do_modelo(p, e, grelhas), grelhas


def _criterio(e, chave, valor):
    return [Criterio(chave, valor, "edifício", e.id)]


# --- face × tirante ---------------------------------------------------------------------------------------
def test_area_da_face_conta_os_cantos():
    """4 ø16 em cada face paralela a x e 3 em cada paralela a y: o consolo que sai em x puxa a face com 3."""
    arranjo = ArranjoRetangular(4, 3, 16.0)
    assert plg.area_da_face(arranjo, "x") * 1e4 == pytest.approx(3 * 2.0106, abs=1e-3)
    assert plg.area_da_face(arranjo, "y") * 1e4 == pytest.approx(4 * 2.0106, abs=1e-3)


def test_face_fraca_e_a_do_pior_consolo():
    arranjo = ArranjoRetangular(4, 3, 16.0)             # 6,03 cm² na face de x e 8,04 na de y
    t = [plg.TiranteNaFace("C1", "x", 5.0e-4), plg.TiranteNaFace("C2", "x", 7.0e-4), plg.TiranteNaFace("C3", "y", 8.0e-4)]
    assert [(x.consolo, round(a * 1e4, 2)) for x, a in plg.faces_fracas(arranjo, t)] == [("C2", 6.03)]


def test_consolo_do_modelo_avisa_e_o_criterio_exige(com_consolos):
    p, e, proc = com_consolos
    ligacoes = lp.do_modelo(p, e)
    calculados = {x.consolo.nome: x.resultado.as_tir for x in cdm.calcular(p, e)}
    assert {t.consolo: round(t.area * 1e4, 6) for x in ligacoes.values() for t in x.tirantes} == {k: round(v, 6) for k, v in calculados.items()}
    pilar = next(q for q in e.pilares if q.nome == "P2")
    # com os 40 cm da 18.4.2.2, a face tem só as barras de canto; com os 30 de fábrica (D-4539) a do meio já bastaria ao tirante
    vao = _criterio(e, "pilares_espacamento_maximo", 0.40)
    [so_avisa] = pa.pecas_da_memoria(e, proc.esforcos, vao, None, {pilar.id}, ligacoes)[pilar.id]
    assert any("consolo C2: a face do pilar tem" in a for a in so_avisa.avisos)
    [exige] = pa.pecas_da_memoria(e, proc.esforcos, [*vao, *_criterio(e, "pre_moldados_face_do_consolo", True)], None, {pilar.id}, ligacoes)[pilar.id]
    assert plg.area_da_face(exige.arranjo, "x") * 1e4 >= calculados["C2"] > plg.area_da_face(so_avisa.arranjo, "x") * 1e4
    assert not exige.avisos
    impossivel = {pilar.id: plg.LigacoesDoPilar((plg.TiranteNaFace("C2", "x", 1.0),))}
    [volta] = pa.pecas_da_memoria(e, proc.esforcos, [*vao, *_criterio(e, "pre_moldados_face_do_consolo", True)], None, {pilar.id}, impossivel)[pilar.id]
    assert volta.arranjo == so_avisa.arranjo and any("consolo C2" in a for a in volta.avisos)


# --- cintamento -------------------------------------------------------------------------------------------
def _cintar(vigas, **k):
    return plg.cintar(0.40, 0.50, vigas, **{**dict(cobrimento=0.03, estribo_mm=5.0, espacamento_cm=15.0, fracao_hd=0.20, gama_n=1.2), **k})


def test_cintamento_a_mao():
    """Pilar 40 × 50, uma viga em x com 300 kN sobre 40 × 30. Recuo = 1,5·3 = 4,5 cm; almofada 31 × 21.
    x: 0,25·300·(1 − 0,31/0,40) = 16,875; Hd = 60; y: 0,25·300·(1 − 0,21/0,50) = 43,5. As = 1,2·76,875/434,78 MPa = 2,1218 cm².
    h1 = 40 cm; terço de cima = 13,33 cm, 2/3·As = 1,4145 cm². ø5 (2 ramos = 0,3927): c/5 dá 3 no terço, 1,178 < 1,41. ø6,3 (0,6234): c/5 dá 3, 1,870;
    c/7,5 dá 2, 1,247 < 1,41. Fica ø6,3 c/5: 8 camadas em h1, 4,988 cm²."""
    c = _cintar([plg.VigaNoTopo("V1", 300.0, "x", 0.40, 0.30)])
    assert c.fendilhamento == pytest.approx((16.875, 43.5)) and c.hd == pytest.approx((60.0, 0.0))
    assert c.area * 1e4 == pytest.approx(2.1218, abs=2e-4)
    assert (c.altura, c.phi, c.espacamento_cm) == (0.40, 6.3, 5.0) and c.atende
    assert c.no_terco * 1e4 == pytest.approx(1.8703, abs=1e-3) and c.adotada * 1e4 == pytest.approx(4.9876, abs=1e-3)


def test_duas_vigas_somam_a_abertura_e_nao_a_horizontal():
    """Cada uma com 150 kN sobre 19 × 30: x = 2·0,25·150·(1 − 0,10/0,40) = 56,25; Hd = 0,2·150 = 30."""
    v = plg.VigaNoTopo("V1", 150.0, "x", 0.19, 0.30)
    c = _cintar([v, replace(v, viga="V2")])
    assert c.fendilhamento[0] == pytest.approx(56.25) and c.hd[0] == pytest.approx(30.0)


def test_cintamento_nao_cabe_e_o_estribo_da_peca_que_ja_serve():
    assert not _cintar([plg.VigaNoTopo("V1", 5000.0, "x", 0.40, 0.30)]).atende
    leve = _cintar([plg.VigaNoTopo("V1", 20.0, "x", 0.40, 0.30)], estribo_mm=6.3, espacamento_cm=10.0)
    assert (leve.phi, leve.espacamento_cm) == (6.3, 10.0)
    assert _cintar([]) is None


def test_reacao_no_topo_fecha_com_o_peso(com_vigas_no_topo):
    """Só o peso da viga, sem consolo: as reações de cálculo somam 1,4 × 20 × 60 cm × 25 kN/m³ no vão (± o que passa do eixo do pilar)."""
    p, e, _proc, ligacoes, _g = com_vigas_no_topo
    por = {q.nome: ligacoes[q.id] for q in e.pilares}
    assert [len(por[k].topo) for k in ("P1", "P2", "P3")] == [1, 2, 1]
    assert all(v.eixo == "x" and v.largura == pytest.approx(0.20) for x in por.values() for v in x.topo)
    assert por["P2"].topo[0].contato == pytest.approx(0.19)              # metade do pilar menos a folga de 1 cm
    assert sum(v.fd for x in por.values() for v in x.topo) == pytest.approx(1.4 * 0.20 * 0.60 * 25.0 * 16.0, rel=0.03)


def _com_carga(ligacoes, fator):
    return {k: replace(x, topo=tuple(replace(v, fd=v.fd * fator) for v in x.topo)) for k, x in ligacoes.items()}


def test_estribo_mais_grosso_no_topo_vira_posicao_propria(com_vigas_no_topo):
    _p, e, proc, ligacoes, _g = com_vigas_no_topo
    pilar = next(q for q in e.pilares if q.nome == "P2")
    pesadas = _com_carga(ligacoes, 12.0)
    [a] = pa.pecas_da_memoria(e, proc.esforcos, (), None, {pilar.id}, pesadas)[pilar.id]
    c = a.cintamento
    assert c.phi > a.estribo_mm and c.atende
    *_corpo, topo = a.faixas
    assert topo.cinta_mm == c.phi and topo.s0 == pytest.approx(a.dados.comprimento - 0.40)
    assert topo.quantidade == 9                                         # 37,5 cm a cada 5 cm, com o do fim
    assert not any(f.cinta_mm for f in _corpo)
    assert all(f.s1 == g.s0 for f, g in zip(a.faixas, a.faixas[1:]))
    docs, _avisos, _f = pa.documentos(e, proc.esforcos, (), ligacoes=pesadas)
    doc = next(d for d in docs if "P2" in d.nome)
    marcas = {}
    for o in doc.objetos:
        f = getattr(o, "ferro", None)
        if f is not None and f.tipo == "estribo":
            marcas[f.marca] = (f.bitola, f.quantidade)
    assert sorted(marcas.values()) == sorted([(a.estribo_mm, sum(f.quantidade for f in _corpo)), (c.phi, 9)])
    grampos = [o.ferro for o in doc.objetos if getattr(o, "ferro", None) is not None and o.ferro.tipo == "grampo"]
    assert all(g.quantidade % sum(f.quantidade for f in a.faixas) == 0 for g in grampos)


def test_criterio_desliga_o_cintamento(com_vigas_no_topo):
    _p, e, proc, ligacoes, _g = com_vigas_no_topo
    pilar = next(q for q in e.pilares if q.nome == "P2")
    [a] = pa.pecas_da_memoria(e, proc.esforcos, _criterio(e, "pre_moldados_cintamento_topo", False), None, {pilar.id}, _com_carga(ligacoes, 12.0))[pilar.id]
    assert a.cintamento is None and not any(f.cinta_mm for f in a.faixas)


def test_faixa_da_cinta_nao_repete_o_estribo_da_divisa():
    """Peça de 3 m, cobrimento 2,5, corpo c/15 e cinta de 40 cm c/5: 0,025 a 2,60 = 257,5/15 → 18 vãos; topo 37,5/5 → 8 vãos e 9 estribos."""
    faixas = pu.com_a_cinta(pu.faixas_de_estribos([(0.0, 3.0, 15.0)], 3.0, 0.025), 3.0, 0.025, 0.40, 5.0, 8.0)
    assert [(round(f.s1, 3), f.quantidade, f.cinta_mm) for f in faixas] == [(2.6, 18, None), (2.975, 9, 8.0)]


# --- memorial ---------------------------------------------------------------------------------------------
def test_memorial_traz_as_duas_contas_ou_diz_que_faltam(com_vigas_no_topo, com_consolos):
    p, e, proc, _l, grelhas = com_vigas_no_topo
    assert "Cintamento do topo" in repr(memorias.memorias_de_pilares(e, {"pilares": proc, "vigas": grelhas}, ["P2"], p))
    assert "rode o processamento global" in repr(memorias.memorias_de_pilares(e, {"pilares": proc}, ["P2"], p))
    p, e, proc = com_consolos
    grelhas = {}
    lp.do_modelo(p, e, grelhas)
    assert "Armadura da face do consolo C2" in repr(memorias.memorias_de_pilares(e, {"pilares": proc, "vigas": grelhas}, ["P2"], p))


# --- bainhas da armadura da capa --------------------------------------------------------------------------
def _dois_andares(**k):
    """O pilar segue 3 m acima da viga de 4,00 m: as barras da capa passam por dentro dele."""
    p, e = _engastada(**k)
    for q in e.pilares:
        q.desnivel_topo = -3.0
    return p, e


@pytest.fixture(scope="module")
def com_bainhas():
    p, e = _dois_andares()
    grelhas = {}
    docs, avisos = detalhar.gerar(p, e, ("vigas", "pilares"), grelhas=grelhas, pilares=pp.processar(p, e))
    return p, e, grelhas, docs, avisos


def test_bainhas_no_lugar_das_barras_da_capa(com_bainhas):
    """P2 de 40 × 40, capa de 30 cm no meio, 4 ø16 por dentro da suspensão ø10, que sobe até a capa: o centro a 2,5 + 1,0 + 0,8 = 4,3 cm da face
    dela, 9,3 cm da do pilar, e as outras a cada 21,4/3 = 7,13. Peça de 60 cm no cálice: o nível 4,00 fica a 4,60 da base e as barras 4,3 cm abaixo."""
    p, e, grelhas, docs, _a = com_bainhas
    de = {q.nome: lp.bainhas_dos_pilares(p, e, grelhas)[q.id] for q in e.pilares}
    peca = {x.nome: x for x in lp.nas_pecas(pc.pecas(e, p.criterios), {q.id: de[q.nome] for q in e.pilares})}["P2"]
    assert [(eixo, d) for _s, eixo, _x, d in peca.bainhas] == [("u", 0.038)] * 4
    assert [x for _s, _e, x, _d in peca.bainhas] == pytest.approx([0.0930, 0.1643, 0.2357, 0.3070], abs=2e-4)
    assert {round(s, 4) for s, *_r in peca.bainhas} == {4.557}
    assert len(de["P1"]) == len(de["P3"]) == 4
    doc = next(d for d in docs if d.nome == "P2")
    assert "4x BAINHA ø38" in _textos(doc) and "455,7" in _textos(doc)
    assert not any("bainha" in t for d in docs if d.aplicacao["tipo"] == "viga_peca" for t in _textos(d))


def test_barra_do_pilar_extremo_fica_reta(com_bainhas):
    """O gancho não entra na bainha. No graute de 30 MPa, fbd = 2,25·0,7·0,3·30^(2/3)/1,4 = 3,258 MPa e ℓb = 12,5·434,78/(4·3,258) = 41,7 cm;
    com um terço da armadura basta o mínimo perto de 13 cm, e há 37,5 cm da face de dentro ao cobrimento."""
    _p, _e, _g, docs, avisos = com_bainhas
    doc, = _capas(docs)
    n1 = next(f for f in _ferros(doc) if f.bitola == 12.5)
    assert len(n1.pontos) == 2
    assert any("bainhas corrugadas de ø38 mm" in t for t in _textos(doc))
    assert not any("retos dentro da bainha" in a or "preveja a espera" in a for a in avisos)


def test_ancoragem_reta_que_nao_cabe_avisa(com_bainhas):
    """A mesma barra com toda a armadura necessária pede 41,7 cm e só tem 37,5."""
    from estructo.aplicacoes import viga_capa_armadura as vc
    p, e, *_r = com_bainhas
    apoio = SimpleNamespace(nome="P1", s0=-0.20, s1=0.20)
    barra = vc.am.BarraViga("superior", 4, 12.5, -0.175, 1.67, 15.0, 0.0, "")
    [reta], [aviso] = vc._sem_gancho(e, [barra], SimpleNamespace(apoios=[apoio]), [SimpleNamespace(nome="P1", necessaria=4.9, adotada=4.9)])
    assert reta.gancho_e == 0.0 and "pede 42 cm retos dentro da bainha e só tem 38 cm" in aviso


def test_pilar_que_termina_no_nivel_da_laje_avisa_e_nao_tem_bainha():
    """O pilar acaba 1 cm abaixo do nível, e as barras 3,3 cm abaixo do topo dele: não cabe a bainha de 3,8 com o concreto em cima."""
    p, e = _engastada()
    for q in e.pilares:
        q.desnivel_topo = 0.01
    grelhas = {}
    docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    assert lp.bainhas_dos_pilares(p, e, grelhas) == {}
    assert any("cm do topo do pilar P2, sem concreto para a bainha" in a for a in avisos)
    assert any(len(f.pontos) > 2 for f in _ferros(_capas(docs)[0]))        # sem bainha, o gancho fica


def test_forma_sozinha_avisa_sem_as_vigas(com_bainhas):
    p, e, grelhas, *_r = com_bainhas
    docs, avisos = detalhar.gerar(p, e, ("pecas",))
    assert any("sem as bainhas" in a for a in avisos) and not any("BAINHA" in t for d in docs for t in _textos(d))
    docs, avisos = detalhar.gerar(p, e, ("pecas",), grelhas=grelhas)
    assert not avisos and any("4x BAINHA ø38" in _textos(d) for d in docs)


def test_pilar_girado_leva_a_bainha_no_outro_eixo(com_bainhas):
    p, e = _dois_andares()
    pilar = next(q for q in e.pilares if q.nome == "P2")
    pilar.angulo = 1.5707963267948966
    grelhas = {}
    lp.do_modelo(p, e, grelhas)
    dele = lp.bainhas_dos_pilares(p, e, grelhas)[pilar.id]
    assert {b.eixo for b in dele} == {"v"} and [b.posicao for b in dele] == pytest.approx([0.0930, 0.1643, 0.2357, 0.3070], abs=2e-4)


def _duas_vigas(e, q=30.0):
    """A viga de dois vãos vira duas de um vão, que se encontram no P2."""
    v = e.pavimentos[1].vigas[0]
    w = copy.deepcopy(v)
    w.id, w.nome, v.pontos, w.pontos = "outra", "V2", [(0.0, 0.0), (6.0, 0.0)], [(6.0, 0.0), (12.0, 0.0)]
    v.cargas, w.cargas = ([el.CargaAplicada("Permanente", q)] for _ in range(2))
    e.pavimentos[1].vigas.append(w)


def test_duas_vigas_no_mesmo_pilar_dividem_a_bainha():
    """As duas barras não cabem no furo de uma: ø do furo ≥ φ1 + φ2 + 1 cm, com aviso."""
    p, e = _dois_andares()
    _duas_vigas(e, 75.0)
    # o caso foi montado com 0,4 nas vigas e 0,8 nos pilares (antes da PRE.7), que dão 2 ø25 na capa
    antes = {"pre_moldados_inercia_vigas": 0.4, "pre_moldados_inercia_pilares_ate_1": 0.8}
    p.criterios = [c for c in p.criterios if c.chave not in antes] + [Criterio(k, v, "edifício", e.id) for k, v in antes.items()]
    grelhas = {}
    _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    dele = lp.bainhas_dos_pilares(p, e, grelhas)[e.pilares[1].id]
    assert dele and all(b.duas == ("V1", "V2") for b in dele)
    assert all(b.diametro == pytest.approx(max(0.038, b.barra / 1000.0 + 0.01)) and b.barra >= 25.0 for b in dele)
    docs, avisos = detalhar.gerar(p, e, ("pecas",), grelhas=grelhas)
    assert sum("V1 e V2 se encontram na mesma bainha" in a for a in avisos) == 1


def test_juntar_as_barras_de_duas_vigas():
    a = bc.BainhaDaCapa("P", 4.0, "u", 0.10, 0.038, 20.0, "V1")
    junta, = bc.juntar([a, replace(a, viga="V2")])
    assert junta.diametro == pytest.approx(0.050) and junta.duas == ("V1", "V2")           # 20 + 20 + 10 mm
    junta, = bc.juntar([a, replace(a, viga="V2", barra=25.0, cota=3.9975)])
    assert junta.diametro == pytest.approx(0.0575)                                         # 20 + 25 + 2,5 + 10 mm
    assert len(bc.juntar([a, replace(a, posicao=0.17), replace(a, viga="V2", eixo="v")])) == 3
    assert bc.juntar([a, a]) == [a]


def test_bainha_alargada_que_nao_cabe_no_concreto():
    """20 + 20 + 10 = 50 mm, raio de 2,5 cm: a 2,4 cm da face não cabe; a 3 cm cabe, com menos de 2,5 cm de concreto; no topo pede 5 cm."""
    a = bc.BainhaDaCapa("P", 4.0, "u", 0.10, 0.038, 20.0, "V1", livre=0.024, livre_topo=1.0)
    for livre, topo, cabe, texto in ((0.024, 1.0, False, "não cabe no concreto"), (0.03, 1.0, True, "da face lateral"), (0.2, 0.048, False, "não cabe no concreto")):
        x = replace(a, livre=livre, livre_topo=topo)
        assert x.cabe
        junta = bc.juntar([x, replace(x, viga="V2")])
        assert junta[0].cabe is cabe and any(texto in t for t in bc.conferir(junta))
        assert junta[0].diametro == pytest.approx(0.05)


def test_forma_nao_desenha_a_bainha_que_nao_cabe():
    a = bc.BainhaDaCapa("P", 4.0, "u", 0.10, 0.038, 20.0, "V1", livre=0.1, livre_topo=1.0)
    p, e = _dois_andares()
    peca = next(x for x in pc.pecas(e, p.criterios) if x.nome == "P2")
    com, = lp.nas_pecas([peca], {peca.elemento_id: [a, replace(a, posicao=0.02, livre=0.01)]})
    assert [x[2] for x in com.bainhas] == [0.10]


def test_planta_repetida_com_um_pavimento_sem_bainha_avisa():
    """Três pavimentos e o pilar terminando 10 cm abaixo do último: neste a barra passa por cima, e nos outros há duas camadas de bainhas."""
    p, e = _engastada(q=60.0)
    v = e.pavimentos[1].vigas[0]
    v.b, e.pavimentos[1].repeticoes = 0.20, 3
    for q in e.pilares:
        q.desnivel_topo = 0.10
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.b = lance.h = 0.40
    _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas={})
    assert any("não tem bainha em todos os pavimentos desta planta" in a for a in avisos)


def test_viga_dobrada_usa_o_trecho_do_apoio():
    """O eixo de V1 dobra em planta: no P3 a direção é a do segundo trecho, e não a da corda. No P2, a dobra fica dentro do apoio."""
    p, e = _dois_andares()
    e.pavimentos[1].vigas[0].pontos, e.pilares[2].y = [(0.0, 0.0), (6.0, 0.0), (12.0, 3.0)], 3.0
    e.pilares[2].angulo = math.atan2(3.0, 6.0)
    grelhas = {}
    _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    de = {q.nome: lp.bainhas_dos_pilares(p, e, grelhas).get(q.id, []) for q in e.pilares}
    for nome in ("P1", "P3"):                            # centradas no pilar de 40, que está no eixo do trecho dele
        assert {b.eixo for b in de[nome]} == {"u"}
        assert sum(b.posicao for b in de[nome]) / len(de[nome]) == pytest.approx(0.20, abs=1e-3)
    assert de["P2"] == [] and any("P2 é inclinado, ou a viga chega nele em ângulo ou dobra nele" in a for a in avisos)


def test_viga_dobrada_com_a_corda_alinhada():
    """Eixo em V: a corda é horizontal e passa a 1 m do P2. Nenhum pilar a recebe de frente: sem bainha, com aviso."""
    p, e = _dois_andares()
    e.pavimentos[1].vigas[0].pontos, e.pilares[1].y = [(0.0, 0.0), (6.0, 1.0), (12.0, 0.0)], 1.0
    grelhas = {}
    _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    assert lp.bainhas_dos_pilares(p, e, grelhas) == {}
    for nome in ("P1", "P2", "P3"):
        assert any(f"o pilar {nome} é inclinado" in a for a in avisos)


def test_barra_rente_a_face_avisa_e_nao_e_desenhada(com_bainhas):
    """A viga afastada 14 cm: a barra da ponta, a 11,07 cm do eixo dela, fica a 20 − 25,07 = −5,07 cm da face (fora) e a seguinte a
    20 − 17,69 = 2,31 cm: cabe o raio de 1,9 e avisa. Com 15 cm, fica a 1,31: rente, sem bainha."""
    for afastada, quantas, texto in ((0.14, 3, "menos de 2,5 cm da face lateral"), (0.15, 2, "passa rente à face lateral")):
        p, e = _dois_andares()
        e.pavimentos[1].vigas[0].excentricidade = afastada
        grelhas = {}
        _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
        assert len(lp.bainhas_dos_pilares(p, e, grelhas)[e.pilares[1].id]) == quantas
        assert any(texto in a for a in avisos)


def test_largura_do_contato_segue_a_excentricidade():
    """Alma de 20 num topo de 40 × 40: centrada, assenta nos 20; afastada 15 cm, de 5 a 25 do eixo, só até a face, a 20: 15 cm."""
    p, e = _no_topo((0.0, 4.0, 16.0), ((0.0, 0.0), (4.0, 0.0), (16.0, 0.0)))
    for q in e.pilares:
        for lance in q.lances:
            lance.b = lance.h = 0.40
    for afastada, largura in ((0.0, 0.20), (0.15, 0.15)):
        e.pavimentos[1].vigas[0].excentricidade = afastada
        assert lp.do_modelo(p, e, {})[e.pilares[1].id].topo[0].largura == pytest.approx(largura)


def test_relatorio_calcula_as_ligacoes_uma_vez(com_vigas_no_topo, monkeypatch):
    from estructo import relatorios_resultados as rr
    p, e, proc, ligacoes, grelhas = com_vigas_no_topo
    chamadas = []
    monkeypatch.setattr(lp, "do_modelo", lambda *a, **k: chamadas.append(1) or ligacoes)
    monkeypatch.setattr(rr.rgp, "grupos", lambda *a: [])
    r = rr.Contexto(e, SimpleNamespace(pilares=proc, vigas=grelhas), projeto=p)
    for q in e.pilares:
        assert "Cintamento do topo" in repr(r.memoria_do_lance(q.id, 1))
    assert len(chamadas) == 1


def test_conferencia_das_bainhas():
    a = bc.BainhaDaCapa("P", 4.0, "u", 0.10, 0.038, 16.0)
    assert bc.conferir([a, replace(a, posicao=0.164)]) == []                     # 6,4 − 3,8 = 2,6 cm livres
    assert "menos de 2,5 cm" in bc.conferir([a, replace(a, posicao=0.160)])[0]
    assert "se cruzam" in bc.conferir([a, replace(a, eixo="v")])[0]
    assert bc.conferir([a, replace(a, eixo="v", cota=4.05)]) == []
    arranjo = ArranjoRetangular(2, 4, 16.0)              # em 40 × 40: y = ±16,2 e ±5,4 cm, ou 3,8, 14,6, 25,4 e 36,2 da face
    def bate(x):
        return bc.encontram_barras([replace(a, posicao=x)], arranjo, 0.40, 0.40, 0.025, 5.0)
    assert bate(0.146) and bate(0.17) and not bate(0.20)
