"""PRE.13b (D-2977 e D-2978): a face do pilar atrás do consolo e o cintamento do topo. Oráculos calculados à mão nos testes."""
from dataclasses import replace

import pytest

from estructo.aplicacoes import consolos_do_modelo as cdm
from estructo.aplicacoes import ligacoes_do_pilar as lp
from estructo.aplicacoes import memorias
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.modelo import Criterio
from estructo.pilares import peca_ligacoes as plg
from estructo.pilares import peca_unica as pu
from estructo.pilares import processamento as pp
from estructo.pilares.arranjos import ArranjoRetangular
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
from tests.test_pilar_etapas_pre13 import _no_topo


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
    [so_avisa] = pa.pecas_da_memoria(e, proc.esforcos, (), None, {pilar.id}, ligacoes)[pilar.id]
    assert any("consolo C2: a face do pilar tem" in a for a in so_avisa.avisos)
    [exige] = pa.pecas_da_memoria(e, proc.esforcos, _criterio(e, "pre_moldados_face_do_consolo", True), None, {pilar.id}, ligacoes)[pilar.id]
    assert plg.area_da_face(exige.arranjo, "x") * 1e4 >= calculados["C2"] > plg.area_da_face(so_avisa.arranjo, "x") * 1e4
    assert not exige.avisos
    impossivel = {pilar.id: plg.LigacoesDoPilar((plg.TiranteNaFace("C2", "x", 1.0),))}
    [volta] = pa.pecas_da_memoria(e, proc.esforcos, _criterio(e, "pre_moldados_face_do_consolo", True), None, {pilar.id}, impossivel)[pilar.id]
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
def _textos(m):
    return repr(m)


def test_memorial_traz_as_duas_contas_ou_diz_que_faltam(com_vigas_no_topo, com_consolos):
    p, e, proc, _l, grelhas = com_vigas_no_topo
    assert "Cintamento do topo" in _textos(memorias.memorias_de_pilares(e, {"pilares": proc, "vigas": grelhas}, ["P2"], p))
    assert "rode o processamento global" in _textos(memorias.memorias_de_pilares(e, {"pilares": proc}, ["P2"], p))
    p, e, proc = com_consolos
    grelhas = {}
    lp.do_modelo(p, e, grelhas)
    assert "Armadura da face do consolo C2" in _textos(memorias.memorias_de_pilares(e, {"pilares": proc, "vigas": grelhas}, ["P2"], p))
