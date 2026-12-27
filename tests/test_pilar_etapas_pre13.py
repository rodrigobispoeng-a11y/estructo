"""PRE.13 (24/12/2026, D-2971): o pilar pré-moldado nas etapas. Armadura mínima da peça, zonas de estribos, desaprumo H/400 e o pilar sozinho na montagem.

Oráculos: a coluna em balanço da resistência dos materiais (M = M0/cos(kL), Pcr = π²EI/4L²), contas à mão nos testes, o exemplo de pilar da documentação do
TQS (80 × 80 cm, 15 m) e as zonas de estribos de duas peças de uma obra detalhada nele.
"""
import math
from types import SimpleNamespace

import pytest
from test_consolo_global_p12e1c2 import pre_moldado_continuo
from test_apoio_rigido_pre6b import _com_pilares_na_v3
from test_peca_armadura_pre16b import _documento, _edificio, _textos
from test_peca_pre_moldada_pre4 import portico

from estructo import memoria as me
from estructo.aplicacoes import memorias
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import reacoes_montagem as rm
from estructo.normas.materiais_6118 import eci
from estructo.pilares import memoria_pilar
from estructo.pilares import peca_montagem as pmt
from estructo.pilares import peca_unica as pu
from estructo.pilares import processamento as pp
from estructo.pilares.arranjos import ArranjoRetangular
from estructo.pilares.dimensionamento import com_o_desaprumo_da_peca
from estructo.pilares.opcoes import OpcoesPilar
from estructo.unidades import KN_POR_TF

TF = KN_POR_TF


@pytest.fixture(scope="module")
def galpao():
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    return p, e, pp.processar(p, e)


def _armadas(e, proc, criterios=()):
    pilares = {q.id: q for q in e.pilares}
    return {x.nome: pa.armar_dimensionado(e, pilares[x.elemento_id], x, proc.esforcos, criterios).armada
            for x in pc.pecas(e, criterios) if x.elemento == pc.PILAR}


# --- balanço ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("fracao", [0.1, 0.4, 0.7])
def test_balanco_com_carga_e_momento_no_topo(fracao):
    """Coluna engastada na base e livre em cima, com P excêntrico em e: M(base) = P·e/cos(L·√(P/EI))."""
    altura, ei, e = 8.0, 20000.0, 0.45
    p = fracao * math.pi ** 2 * ei / (4.0 * altura ** 2)
    m = pmt.balanco(altura, ei, 0.0, [(altura, p, e)], 0.0)
    assert m[0] == pytest.approx(p * e / math.cos(altura * math.sqrt(p / ei)), rel=2e-3)
    assert m[-1] == pytest.approx(0.0, abs=1e-6)


def test_balanco_acima_da_carga_critica_e_instavel():
    altura, ei = 8.0, 20000.0
    critica = math.pi ** 2 * ei / (4.0 * altura ** 2)
    assert pmt.balanco(altura, ei, 0.0, [(altura, 1.05 * critica, 0.01)], 0.0) is None
    # peso próprio distribuído: qL = 7,837·EI/L² (Timoshenko)
    assert pmt.balanco(altura, ei, 8.3 * ei / altura ** 3, [], 1.0 / 400.0) is None
    assert pmt.balanco(altura, ei, 5.0 * ei / altura ** 3, [], 1.0 / 400.0) is not None


def test_desaprumo_do_peso_proprio_em_primeira_ordem():
    """Coluna rígida: q·L·(L/2)/400 = 4 · 8 · 4 / 400 = 0,32 kN·m."""
    assert pmt.balanco(8.0, 1e12, 4.0, [], 1.0 / 400.0)[0] == pytest.approx(0.32, rel=1e-3)


def test_lados_carregados_um_a_um_e_vizinhos():
    """Vigas em +x, −x e +y: sem vigas, três lados sozinhos e os pares vizinhos (+x,+y) e (+y,−x); nunca os opostos juntos, que se equilibram."""
    cargas = (pmt.Carga(4.6, 0.4, 0.0, 50.0), pmt.Carga(4.6, -0.4, 0.0, 50.0), pmt.Carga(4.6, 0.0, 0.4, 50.0))
    lista = pmt.casos(pmt.DadosMontagem(0.4, 0.4, 8.6, 0.6, 4.0, 28.0, 1.2, cargas))
    assert {c.lados for c in lista} == {(), (0,), (1,), (2,), (0, 1), (1, 2)}


def test_resistencia_com_a_normal_da_montagem():
    """40 × 40, fck 28, 2 × 6,283 cm² a 5 e a 35 cm, com x = 10 cm. Concreto: 0,85 · 28/1,4 · 0,40 · 0,08 = 544 kN a 4 cm. Aço de cima: 0,0035 · 5/10 =
    1,75 ‰ → 367,5 − 17 = 350,5 MPa → 220,2 kN. De baixo: 8,75 ‰, escoa, 273,2 kN. N = 491,0 kN e M = 544·0,16 + (220,2 + 273,2)·0,15 = 161,1 kN·m."""
    a = 6.2832e-4
    assert pu.momento_resistente(0.40, 0.40, [(0.05, a), (0.35, a)], 28.0, 500.0, 491.0) == pytest.approx(161.1, rel=2e-3)


# --- exemplo do TQS --------------------------------------------------------------------------------------
def test_momentos_do_exemplo_de_pilar_do_tqs():
    """80 × 80, 15 m, 1,60 tf/m, alças a 3,00 m e furo a 2,50 m, fator 1,80: 16,20 e 12,96 tf·m no saque; 51,74 e 9,00 no levantamento."""
    menos, mais = pu.momentos_no_saque(1.60 * TF, 15.0, 3.0)
    assert (mais * 1.8 / TF, menos * 1.8 / TF) == (pytest.approx(16.20, abs=0.01), pytest.approx(12.96, abs=0.01))
    menos, mais = pu.momentos_no_levantamento(1.60 * TF, 15.0, 2.5)
    assert mais * 1.8 / TF == pytest.approx(51.74, rel=3e-3) and menos * 1.8 / TF == pytest.approx(9.00, abs=0.01)


# --- zonas de estribos -----------------------------------------------------------------------------------
def _zonas(comprimento, embutimento, consolos, e):
    peca = SimpleNamespace(comprimento=comprimento, embutimento=embutimento, consolos=[(topo, 0, 0.0, 0.2, 0.25, h, 0.0) for topo, h in consolos])
    return pu.apertar([(0.0, comprimento, 15.0)], pa.zonas_de_estribos(e, peca))


def _juntas(trechos):
    return [(round(f.s0, 2), round(f.s1, 2), f.espacamento_cm) for f in pu.faixas_de_estribos(trechos, trechos[-1][1], 0.0)]


def test_zonas_da_peca_de_1390_da_obra_de_referencia():
    """Consolos com topo a 139 e 814 (34 cm) e, em faces vizinhas, a 1364 (24) e 1354 (34); 75 cm no cálice."""
    _p, e = _edificio()
    trechos = _zonas(13.90, 0.75, [(1.39, 0.34), (8.14, 0.34), (13.54, 0.34), (13.64, 0.24)], e)
    assert _juntas(trechos) == [(0.0, 0.71, 10.0), (0.71, 1.05, 5.0), (1.05, 7.46, 15.0), (7.46, 7.80, 5.0), (7.80, 12.86, 15.0), (12.86, 13.40, 5.0),
                                (13.40, 13.90, 15.0)]
    # as quantidades do desenho: 8, 7, 43, 7, 34, 11 e 4; a nossa última faixa leva mais um, o do topo
    assert [f.quantidade for f in pu.faixas_de_estribos(trechos, 13.90, 0.0)] == [8, 7, 43, 7, 34, 11, 4 + 1]


def test_zona_unica_de_consolos_em_alturas_diferentes():
    """Fundos a 125 cm (altura 39) e a 141 cm (45) do topo: C/5 de 125 a 186 cm."""
    _p, e = _edificio()
    trechos = _zonas(10.0, 0.0, [(10.0 - 1.25 + 0.39, 0.39), (10.0 - 1.41 + 0.45, 0.45)], e)
    assert _juntas(trechos)[1] == (round(10.0 - 1.86, 2), round(10.0 - 1.25, 2), 5.0)


def test_espacamento_do_calculo_menor_que_o_da_zona_fica():
    assert pu.apertar([(0.0, 2.0, 8.0)], [(0.0, 0.6, 10.0)]) == [(0.0, 0.6, 8.0), (0.6, 2.0, 8.0)]


def test_faixas_curtas_sem_sobrepor_textos():
    _p, e = _edificio(13.15, 0.75, 0.40, 0.45)
    faixas = [(0.0, 0.71, 10.0), (0.71, 1.05, 5.0), (1.05, 7.46, 15.0), (7.46, 7.80, 5.0), (7.80, 12.86, 15.0), (12.86, 13.40, 5.0), (13.40, None, 15.0)]
    for arranjo in (ArranjoRetangular(5, 4, 25.0), ArranjoRetangular(3, 3, 16.0)):
        doc = _documento(e, arranjo, faixas)
        assert pdt.sobreposicoes(doc) == []
        textos = _textos(doc)
        assert textos.count("C/5") == 3 and {"(34)", "(54)"} <= set(textos)


# --- cálculo do lance ------------------------------------------------------------------------------------
def test_desaprumo_de_h_sobre_400_no_minimo():
    """Seção com 20 cm: 1,5 + 0,03 · 20 = 2,1 cm. Lance de 6 m: 1,5 cm, vale 2,1. Lance de 10 m: 2,5 cm."""
    opcoes = OpcoesPilar()
    fixa, da_altura = opcoes.m1d_min_coef
    assert fixa + da_altura * 0.20 == pytest.approx(0.021)
    assert com_o_desaprumo_da_peca(opcoes, 6.0, 0.20) == opcoes
    fixa, da_altura = com_o_desaprumo_da_peca(opcoes, 10.0, 0.20).m1d_min_coef
    assert fixa + da_altura * 0.20 == pytest.approx(0.025)


# --- no modelo -------------------------------------------------------------------------------------------
def test_minima_da_peca_e_zonas(galpao):
    """40 × 40: 1,0 % = 16 cm². O consolo de 40 cm tem o fundo a 3,59 m da base: C/5 de 3,19 a 3,59; C/10 nos 60 cm do cálice."""
    _p, e, proc = galpao
    for nome, a in _armadas(e, proc).items():
        assert a.arranjo.area >= 0.01 * 0.40 * 0.40, nome
        faixas = {(round(f.s0, 2), round(f.s1, 2)): f.espacamento_cm for f in a.faixas}
        assert faixas[(3.19, 3.59)] == 5.0 and next(iter(faixas.items()))[1] == 10.0
        assert next(iter(faixas))[1] == 0.60 and max(faixas.values()) <= 15.0
    folgada = _armadas(e, proc, [Criterio("pre_moldados_taxa_minima_pilar", 0.02, "edifício", e.id)])
    assert all(a.arranjo.area >= 0.02 * 0.16 for a in folgada.values())


def test_reacao_da_viga_na_montagem(galpao):
    """Metade do peso da peça, a 0,20 + 2/3 · 0,40 = 0,467 m do eixo do pilar."""
    _p, e, _proc = galpao
    reacoes = rm.reacoes(e)
    vigas = [x for x in pc.pecas(e) if x.elemento == pc.VIGA]
    assert len(reacoes["P1"]) == 1 and len(reacoes["P2"]) == 2
    cota, x, _y, r = reacoes["P1"][0]
    assert (cota, x, r) == (4.0, pytest.approx(0.4667, abs=1e-3), pytest.approx(vigas[0].peso / 2.0))
    assert sum(r for lista in reacoes.values() for *_x, r in lista) == pytest.approx(sum(v.peso for v in vigas))


# --- reações das vigas na montagem ----------------------------------------------------------------------
def test_reacoes_da_barra_continua():
    """Dois vãos iguais: 3/8, 10/8 e 3/8 de w·L. Balanço de 2 m e vão de 8 m com w = 1: R1 = 10 · 5/8 = 6,25 e R2 = 3,75."""
    assert rm.reacoes_da_barra(0.0, 12.0, 24.0, (0.0, 6.0, 12.0)) == pytest.approx([4.5, 15.0, 4.5])
    assert rm.reacoes_da_barra(0.0, 10.0, 10.0, (2.0, 10.0)) == pytest.approx([6.25, 3.75])
    # três vãos iguais: 0,4 e 1,1 de w·L
    assert rm.reacoes_da_barra(0.0, 9.0, 9.0, (0.0, 3.0, 6.0, 9.0)) == pytest.approx([1.2, 3.3, 3.3, 1.2])


def _no_topo(xs, pontos):
    p, e = portico(xs=xs, pontos=pontos)
    for q in e.pilares:
        q.desnivel_topo = 0.61
    return p, e


def test_vigas_no_topo_do_pilar_com_vaos_desiguais():
    """Vãos de 4 e 12 m com nó no pilar do meio: metade de cada peça em cada apoio dela (a peça encosta em metade do pilar do meio, e o ponto de apoio
    de cada lado fica a um quarto do pilar)."""
    _p, e = _no_topo((0.0, 4.0, 16.0), ((0.0, 0.0), (4.0, 0.0), (16.0, 0.0)))
    curta, longa = (x.peso for x in pc.pecas(e) if x.elemento == pc.VIGA)
    r = rm.reacoes(e)
    assert longa > 2.5 * curta and len(r["P2"]) == 2
    por_x = sorted((x, v) for _c, x, _y, v in r["P2"])
    assert por_x[0][0] < 4.0 < por_x[1][0]
    assert [v for _x, v in por_x] == pytest.approx([curta / 2.0, longa / 2.0], rel=0.06)
    assert r["P3"][0][3] == pytest.approx(longa / 2.0, rel=0.03)
    assert sum(x[3] for v in r.values() for x in v) == pytest.approx(curta + longa)


def test_um_vao_no_topo_divide_o_peso():
    _p, e = _no_topo((0.0, 8.0), ((0.0, 0.0), (8.0, 0.0)))
    peso, = (x.peso for x in pc.pecas(e) if x.elemento == pc.VIGA)
    assert [v[0][3] for v in rm.reacoes(e).values()] == pytest.approx([peso / 2.0] * 2)


def test_peca_que_passa_inteira_sobre_os_pilares():
    """Contínua sobre três pilares: o do meio leva perto de 10/8 de w·L. Com balanços de 2 m e dois pilares: metade em cada um."""
    _p, e = _no_topo((0.0, 6.0, 12.0), ((0.0, 0.0), (12.0, 0.0)))
    peso, = (x.peso for x in pc.pecas(e) if x.elemento == pc.VIGA)
    r = {k: v[0][3] for k, v in rm.reacoes(e).items()}
    assert r["P2"] == pytest.approx(1.25 * peso / 2.0, rel=0.05) and sum(r.values()) == pytest.approx(peso)
    _p, e = _no_topo((2.0, 8.0), ((0.0, 0.0), (10.0, 0.0)))
    peso, = (x.peso for x in pc.pecas(e) if x.elemento == pc.VIGA)
    assert [v[0][3] for v in rm.reacoes(e).values()] == pytest.approx([peso / 2.0] * 2)


@pytest.mark.parametrize("ligacao, engastada", [(el.NA_MONTAGEM, True), (el.PELA_CAPA, False)])
def test_balanco_engastado_leva_o_momento_do_peso(ligacao, engastada):
    """Balanço de 4 m a partir do eixo do P1. Peça de 4,00 − 0,20 − 0,02 = 3,78 m: 25 · 0,12 · 3,78 = 11,34 kN, com o centro a 3,78/2 da ponta. Engastada: o momento
    no pilar é 11,34 · (4,00 − 1,89) = 23,9 kN·m; escorada até a capa, o peso no ponto de apoio, a 0,467 m."""
    _p, e = pre_moldado_continuo((4.0, 9.0), 13.0, ((0, 180), (0, 0), (1, 180), (1, 0)), ligacao=ligacao)
    esquerda = [(4.0 - x, r) for _c, x, _y, r in rm.reacoes(e)["P1"] if x < 4.0]
    assert len(esquerda) == 1
    braco, r = esquerda[0]
    assert r == pytest.approx(11.34, rel=1e-3)
    assert braco == pytest.approx(4.0 - 3.78 / 2.0 if engastada else 0.4667, abs=1e-3)


def test_viga_na_aba_de_outra_desce_ate_o_pilar():
    """A V2 no meio das V1 e V3: cada pilar delas leva metade da viga dele e um quarto da V2."""
    _p, e, _v = _com_pilares_na_v3()
    pesos = {}
    for x in pc.pecas(e):
        if x.elemento == pc.VIGA:
            pesos[x.nome] = pesos.get(x.nome, 0.0) + x.peso
    totais = {k: sum(x[3] for x in v) for k, v in rm.reacoes(e).items()}
    assert len(totais) == 4 and sum(totais.values()) == pytest.approx(sum(pesos.values()))
    assert sorted(totais.values()) == pytest.approx(sorted([pesos["V1"] / 2.0 + pesos["V2"] / 4.0] * 2 + [pesos["V3"] / 2.0 + pesos["V2"] / 4.0] * 2), rel=1e-3)


def _momentos(e):
    """(R, R·x, R·y) somados em todos os pilares."""
    todas = [(x, y, r) for v in rm.reacoes(e).values() for _c, x, y, r in v]
    return tuple(sum(f(x, y) * r for x, y, r in todas) for f in (lambda *_p: 1.0, lambda x, _y: x, lambda _x, y: y))


def test_viga_na_aba_torce_a_de_baixo_ate_o_pilar():
    """Equilíbrio de momentos: a resultante nos pilares é a dos pesos das três vigas, com a V2 (6 m entre os eixos) centrada em y = 3. No P1, R·e da metade
    da V2: V2/4 · 0,2333 m, a distância da D-2838 (`test_a_aba_torce_a_viga_de_apoio`)."""
    _p, e, _v = _com_pilares_na_v3()
    pesos = {x.nome: x.peso for x in pc.pecas(e) if x.elemento == pc.VIGA}
    r, _rx, ry = _momentos(e)
    assert r == pytest.approx(sum(pesos.values()))
    assert ry == pytest.approx(pesos["V3"] * 6.0 + pesos["V2"] * 3.0, rel=1e-3)
    (_c, _x, y, forca), = rm.reacoes(e)["P1"]
    assert forca * y == pytest.approx(pesos["V2"] / 4.0 * 0.2333, rel=2e-3)


def test_balanco_engastado_em_outra_viga_leva_o_momento_ao_pilar():
    """A V2 solta da V3 e «Solidarizada na montagem» fica em balanço na aba da V1: o momento em torno do eixo da V1 é o peso dela até o centro de gravidade."""
    _p, e, _v = _com_pilares_na_v3()
    pav = e.pavimentos[1]
    v2 = next(v for v in pav.vigas if v.nome == "V2")
    v2.pontos = [v2.pontos[0], (v2.pontos[0][0], 4.0)]
    v2.capa_ligacao = el.NA_MONTAGEM
    peso, comprimento = next((x.peso, x.comprimento) for x in pc.pecas(e) if x.nome == "V2")
    do_eixo = [x for nome in ("P1", "P2") for x in rm.reacoes(e)[nome]]
    assert sum(r * y for _c, _x, y, r in do_eixo) == pytest.approx(peso * (4.0 - comprimento / 2.0), rel=1e-6)


def test_montagem_do_pilar_de_centro_com_viga_de_um_lado(galpao):
    """1ª ordem à mão no pé do balanço de 8,00 m: 1,2·R·(0,4667 + 4,00/400) + 1,2·P·(8,00/8,60)·4,00/400; a 2ª ordem soma menos de 5 %."""
    _p, e, proc = galpao
    a = _armadas(e, proc)["P2"]
    peca = next(x for x in pc.pecas(e) if x.nome == "P2")
    r = rm.reacoes(e)["P2"][0][3]
    primeira = 1.2 * r * (0.4667 + 0.01) + 1.2 * peca.peso * 8.0 / 8.6 * 0.01
    m = a.montagem
    assert len(m.caso.lados) == 1 and m.atende and m.secao.s == pytest.approx(0.60)
    assert primeira <= abs(m.secao.mu) * (1.0 + 1e-4) and abs(m.secao.mu) <= 1.05 * primeira
    assert m.secao.n == pytest.approx(1.2 * (r + peca.peso * 8.0 / 8.6), rel=1e-6)
    assert m.indice == pytest.approx(abs(m.secao.mu) / m.mru, rel=1e-6)


def test_montagem_desligada_no_criterio(galpao):
    _p, e, proc = galpao
    armadas = _armadas(e, proc, [Criterio("pre_moldados_pilar_montagem", False, "edifício", e.id)])
    assert all(a.montagem is None and a.dados_montagem is None and not a.avisos for a in armadas.values())


@pytest.mark.parametrize("estavel, texto", [(False, "perde a estabilidade"), (True, "não resiste")])
def test_montagem_que_nao_passa_avisa_sem_recusar(galpao, monkeypatch, estavel, texto):
    _p, e, proc = galpao
    normal = _armadas(e, proc)["P1"]
    original = pmt.casos

    def ruim(d):
        if not estavel:
            return [pmt.Caso((), False)]
        return [*original(d), pmt.Caso((0,), True, (pmt.Secao(0.6, 50.0, 1e5, 0.0),))]
    monkeypatch.setattr(pmt, "casos", ruim)
    a = _armadas(e, proc)["P1"]
    assert a.arranjo == normal.arranjo and len(a.avisos) == 1
    assert texto in a.avisos[0] and "escore-o" in a.avisos[0]


def test_montagem_aumenta_a_armadura(galpao, monkeypatch):
    """Um caso com 1,6 vez a resistência do arranjo normal pede um arranjo mais pesado, e ele passa a atender."""
    _p, e, proc = galpao
    normal = _armadas(e, proc)["P1"]
    pedido = 1.6 * normal.montagem.mru
    monkeypatch.setattr(pmt, "casos", lambda d: [pmt.Caso((0,), True, (pmt.Secao(0.6, normal.montagem.secao.n, pedido, 0.0),))])
    a = _armadas(e, proc)["P1"]
    assert a.arranjo.area > normal.arranjo.area and a.montagem.atende and not a.avisos


def test_rigidez_da_montagem_e_a_do_anexo_a(monkeypatch):
    """0,4·Eci·Ic, com o fck do levantamento."""
    vistos = []
    monkeypatch.setattr(pmt, "balanco", lambda altura, ei, q, cargas, inclinacao: vistos.append((altura, ei, q)) or [0.0] * (pmt.PARTES + 1))
    pmt.casos(pmt.DadosMontagem(0.30, 0.50, 8.6, 0.6, 3.75, 28.0, 1.2))
    esperado = [0.4 * eci(28.0) * 1000.0 * i for i in (0.50 * 0.30 ** 3 / 12.0, 0.30 * 0.50 ** 3 / 12.0)]
    assert {round(ei, 3) for _a, ei, _q in vistos} == {round(x, 3) for x in esperado}
    assert {(a, round(q, 6)) for a, _ei, q in vistos} == {(8.0, 4.5)}


@pytest.mark.parametrize("cota, texto", [(4.0, "Nd·(0,015 + 0,03·h)"), (12.0, "Nd·(0,0180 + 0,03·h), por H/400")])
def test_expressao_do_minimo_no_memorial(cota, texto):
    """40 × 40, lance de 12 m: 12/400 − 0,03 · 0,40 = 0,018."""
    la = SimpleNamespace(cota_base=0.0, cota_topo=cota, b=0.40, h=0.40)
    assert texto in memoria_pilar._minimo_da_peca(la, OpcoesPilar())


def test_secao_da_peca_no_memorial(galpao):
    p, e, proc = galpao
    lista = memorias.memorias_de_pilares(e, {"pilares": proc}, ["P2"], p)
    secao = lista[0].secoes[-1]
    assert secao.titulo == "Peça pré-moldada: armadura única"
    nomes = [b.nome for b in secao.blocos if isinstance(b, me.Verificacao)]
    assert nomes == ["Flexão no saque e transporte"] * 2 + ["Flexão no levantamento"] * 2 + ["Barra da alça", "Pilar sozinho na montagem"]
    assert all(b.situacao == me.ATENDE for b in secao.blocos if isinstance(b, me.Verificacao))
    assert len(secao.resumo[0]) == len(secao.resumo[1])
