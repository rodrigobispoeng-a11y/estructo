"""VI.10e11 (D-3006, D-3007): o empuxo e as reações dos dois lances com o patamar solto na grelha e no pórtico, e a flecha com a rigidez de
cada trecho.

Oráculos independentes: estática do corpo livre (soma das forças e momento do peso no centro de gravidade, à mão) e, na flecha,
pórtico espacial de barras com a rigidez de cada trecho.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas as ae
from estructo.analitico import grelha, grelha_repetida, portico
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di
from estructo.escadas_especiais import no_modelo as nm
from estructo.geometria.secoes import j_retangulo
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_escada_com_patamar_modelo_vi10e8 import em_l, em_u
from test_patamar_solto_bot4 import PP_LANCE, PP_PATAMAR
from test_patamar_solto_bot4 import _caso as caso_bot4


def _de_fora(ed):
    return [p for p in ae.pontas(ed) if p.conjunto is not None]


# ------------------------------------------------------------------------------------------------------------- as reações
@pytest.mark.parametrize("caso, centros", [
    # em U: lances de y = 2 a 4,24 nos eixos x = 1 e x = 2,2; o patamar, 1,20 × 2,40 m a partir de y = 4,24
    (em_u, {"Lance 1": (1.0, 3.12), "Patamar": (1.6, 4.84), "Lance 2": (2.2, 3.12)}),
    # em L: lance de x = 0 a 1,96 em y = 0; patamar de x = 1,96 a 3,46 e y = ±0,60; lance de y = 0,60 a 3,12 em x = 2,71
    (em_l, {"Lance 1": (0.98, 0.0), "Patamar": (2.71, 0.0), "Lance 2": (2.71, 1.86)})])
def test_cada_peca_em_equilibrio(caso, centros):
    """1 kN em cada peça: as duas pontas somam 1 kN para baixo, empuxo nulo e o momento do peso no centro da peça, com o pé e o topo nas
    cotas deles. O U vira à direita e o L à esquerda."""
    _p, ed = caso()
    pontas = [p for p in _de_fora(ed) if p.conjunto.pecas[1][3] == 1]
    assert [p.ponta for p in pontas] == ["pé", "topo"]
    por_ponta = [(p, nm.reacoes_do_conjunto(p.conjunto)) for p in pontas]
    for trecho, (xg, yg) in centros.items():
        F, M = np.zeros(3), np.zeros(3)
        for p, r in por_ponta:
            meio = np.append(np.mean(p.pontos, axis=0), p.z)
            F += r[trecho].forca
            M += np.array(r[trecho].momento) + np.cross(meio, r[trecho].forca)
        assert F == pytest.approx([0.0, 0.0, -1.0], abs=1e-6)
        assert M == pytest.approx([-yg, xg, 0.0], abs=1e-6)


def test_lance_torto_e_com_sobra_segue_em_equilibrio():
    """O pé do E3 lançado 8 cm além do último piso e 4 cm fora do eixo, e o topo do E4 4 cm fora: as reações vão no meio das pontas lançadas e,
    com os momentos delas, equilibram o peso das três peças nos centros do eixo calculado (os de `test_cada_peca_em_equilibrio`)."""
    from estructo.cargas import somatorios as som
    proj, ed = em_l()
    med, ter = ed.pavimentos[1:]
    med.escadas[0].pontos[0] = (-0.08, 0.04)
    ter.escadas[0].pontos[1] = (2.75, 3.12)
    pontas = _de_fora(ed)
    assert [p.conjunto.ponto for p in pontas] == [pytest.approx((0.0, 0.0), abs=1e-9), pytest.approx((2.71, 3.12))]
    F, M, somas = np.zeros(3), np.zeros(3), {}
    for p in pontas:
        f, m = cg._acoes_da_escada_na_ponta(proj, ed, p, somas)["PP"]
        F += f
        M += np.array(m) + np.cross(np.append(np.mean(p.pontos, axis=0), p.z), f)
    pesos = {q.elemento_id: q.total for x in (med, ter) for q in som.somar(proj, ed, x.id, 1).parcelas if q.caso == "PP"}
    centros = {"E3": (0.98, 0.0), "LQ": (2.71, 0.0), "E4": (2.71, 1.86)}
    W = sum(pesos[i] for i in centros)
    assert F == pytest.approx([0.0, 0.0, -W], abs=1e-4)
    assert M == pytest.approx([-sum(pesos[i] * y for i, (_x, y) in centros.items()), sum(pesos[i] * x for i, (x, _y) in centros.items()), 0.0],
                              abs=1e-4)


def test_carga_linear_da_rampa_no_nivel_do_conjunto_nao_some():
    """Rampa de 4 m no mesmo nível auxiliar do E3, com 10 kN/m em 3 m centrados: o pé dela leva metade, 15 kN, à viga VR."""
    proj, ed = em_l()
    sub, _med, ter = ed.pavimentos
    ter.lajes.append(el.Laje("R1", id="R1", contorno=[(8.0, -1.0), (12.0, -1.0), (12.0, 1.0), (8.0, 1.0)], espessura=0.15,
                             rampa=[3.06, 0.0, 0.0, 3.06], rampa_apoiada=[True, False],
                             cargas_lineares=[el.CargaLinearLaje(natureza="Permanente", valor=10.0, pontos=[(8.5, 0.0), (11.5, 0.0)])]))
    sub.vigas.append(el.Viga("VR", id="VR", b=0.2, h=0.5, pontos=[(8.0, -2.0), (8.0, 2.0)]))
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, sub.id), sub.id)
    assert any(c.origem[0].elemento_id == "E3" for c in g.cargas)            # o pé do conjunto está na mesma grelha
    no, barra, total = {n.id: (n.x, n.y) for n in g.nos}, {b.id: b for b in g.barras}, 0.0
    for c in g.cargas:
        if c.origem[0].elemento_id == "R1" and c.caso == "Permanente":
            b = barra[c.barra_id]
            total += c.q[2] * (math.dist(no[b.no_i], no[b.no_j]) if c.trecho is None else c.trecho[1] - c.trecho[0])
    assert total == pytest.approx(-15.0, rel=1e-6)


def test_patamar_do_l_tem_os_dois_lances_de_plantas_diferentes():
    """D-3005: antes a V do pé levava o patamar inteiro e a metade do E4 sumia. Agora as duas pontas somam as três peças.
    PP: E3 = 25·1,20·1,96·(0,14·√(1 + (0,17/0,28)²) + 0,085); o último espelho de cada lance sobe até o patamar ou a chegada, então a
    inclinação é 8·0,17/1,96 no E3 e 10·0,17/2,52 no E4; LQ = 25·1,5·1,2·0,15 = 6,75 kN."""
    proj, ed = em_l()
    med, ter = ed.pavimentos[1:]
    pe, topo = _de_fora(ed)
    assert (pe.nome, pe.pavimento_id, topo.nome, topo.pavimento_id) == ("E3", med.id, "E4", ter.id)
    outras = [p for p in ae.pontas(ed) if p.conjunto is None]
    assert [(p.nome, p.ponta, p.fator) for p in outras] == [("E3", "topo", 0.0), ("E4", "pé", 0.0)]

    def lance(b, L, H):
        return 25 * b * L * (0.14 * math.hypot(1.0, H / L) + 0.17 / 2)
    from estructo.cargas import somatorios as som
    pesos = {q.elemento_id: q.total for p in (med, ter) for q in som.somar(proj, ed, p.id, 1).parcelas
             if q.caso == "PP" and q.elemento_id in ("E3", "E4", "LQ")}
    assert pesos["E3"] == pytest.approx(lance(1.20, 1.96, 1.36), rel=0.04) and pesos["LQ"] == pytest.approx(6.75)
    assert pesos["E4"] == pytest.approx(lance(1.50, 2.52, 1.70), rel=0.04)
    somas = {}
    a, b = (cg._acoes_da_escada_na_ponta(proj, ed, p, somas)["PP"][0] for p in (pe, topo))
    assert -(a[2] + b[2]) == pytest.approx(sum(pesos.values()), rel=1e-6)
    assert a[:2] == pytest.approx([-b[0], -b[1]], abs=1e-6) and math.hypot(*a[:2]) > 5.0


# --------------------------------------------------------------------------------------------------------------- o edifício
def _fundacoes(proj, ed, caso="PP"):
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = tr.transferir_edificio(proj, ed, p, isolar=False)
    r = ss.resolver_snapshot(t.portico, caso)
    F, M = np.zeros(3), np.zeros(3)
    for no, v in r.reacoes.items():
        n = t.portico.no(no)
        F += v[:3]
        M += np.array(v[3:]) + np.cross((n.x, n.y, n.z), v[:3])
    return F, M, p


@pytest.mark.parametrize("empuxo", ["Sim", "Não"])
def test_fundacoes_devolvem_o_peso_no_centro_de_gravidade(empuxo):
    """Corpo livre do edifício do BOT.4: a mais do que sem a escada, as fundações devolvem o peso dos dois lances (centros em x = 2, y = 0,60 e
    1,90) e do patamar (x = 4,60; y = 1,25). Sem o empuxo falta o momento empuxo × desnível."""
    com, sem = caso_bot4(), caso_bot4()
    sem[2].escadas.clear()
    sem[2].lajes.clear()
    for proj, ed, *_r in (com, sem):
        proj.criterios.append(Criterio("escadas_empuxo_no_portico", empuxo, "edifício", ed.id))
    (F1, M1, snap), (F0, M0, _s) = _fundacoes(*com[:2]), _fundacoes(*sem[:2])
    W = 2 * PP_LANCE + PP_PATAMAR
    assert F1 - F0 == pytest.approx([0.0, 0.0, W], abs=2e-3)
    esperado = np.array([PP_LANCE * 2.5 + PP_PATAMAR * 1.25, -(2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6), 0.0])
    nodais = [c for c in snap.cargas_nodais if c.origem[0].motivo == "empuxo_escada"]
    if empuxo == "Sim":
        assert M1 - M0 == pytest.approx(esperado, abs=2e-3 * W)
        assert nodais and sum(c.forca[0] for c in nodais if c.caso == "PP") == pytest.approx(0.0, abs=1e-5)
    else:
        assert not nodais and np.abs(M1 - M0 - esperado).max() > 0.2 * np.abs(esperado).max()


def test_empuxo_do_u_a_mao():
    """Pontas articuladas do mesmo lado: o momento do peso em volta da linha delas só tem o par empuxo × desnível. H = (2·PP·2,0 + PPpat·4,60)
    / 2,80."""
    proj, ed, _tipo = caso_bot4()
    pe, topo = _de_fora(ed)
    H = (2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6) / 2.80
    for p, sinal in ((pe, -1.0), (topo, 1.0)):
        f, _m = cg._acoes_da_escada_na_ponta(proj, ed, p, {})["PP"]
        assert f[:2] == pytest.approx([sinal * H, 0.0], abs=1e-3 * H)          # o lance de baixo empurra; o de cima puxa


def test_todas_as_repeticoes_e_a_grelha_repetida():
    """Tipo com 5 repetições: cada uma tem as duas pontas, na cota dela, e a grelha de uma serve às outras."""
    proj, ed = em_u()
    tipo = ed.pavimentos[1]
    pontas = _de_fora(ed)
    assert sorted(p.ocorrencia for p in pontas) == sorted([1, 2, 3, 4, 5] * 2)
    assert all(peca[2:] == (tipo.id, p.ocorrencia) for p in pontas for peca in p.conjunto.pecas)
    # da 2ª em diante o pé também está no Tipo; na 1ª, no Térreo
    marcas = {k: grelha_repetida.assinatura(proj, ed, tipo.id, k) for k in range(2, 5)}
    assert len(set(marcas.values())) == 1


def test_carga_do_patamar_muda_a_assinatura_da_grelha():
    um, outro = em_u(), em_u()
    outro[1].pavimentos[1].lajes[1].cargas[1].valor = 4.0
    a, b = (grelha_repetida._escadas(proj, ed, _Leitura(ed), lambda k, proj=proj, ed=ed: _somar(proj, ed, k)) for proj, ed in (um, outro))
    assert a is not None and repr(a).replace(um[1].pavimentos[1].id, "") != repr(b).replace(outro[1].pavimentos[1].id, "")


class _Leitura:
    """O que `grelha_repetida._escadas` lê da grelha: planta, ocorrência e cota."""
    def __init__(self, ed):
        self.pav, self.k = ed.pavimentos[1], 5
        self.z = next(i.cota for i in ed.instancias_de(self.pav.id) if i.indice == 5)


def _somar(proj, ed, k):
    from estructo.cargas import somatorios as som
    return som.somar(proj, ed, ed.pavimentos[1].id, k)


# ---------------------------------------------------------------------------------------------------------------- a flecha
def test_rigidez_por_trecho_contra_o_portico_de_barras():
    """L estreito (lances de 0,15 e 0,20 m, h 12; patamar h 20), engastado, com a rigidez dos lances dividida por 1,7 e 2,6 e a do patamar por
    1,4: a flecha cresce o mesmo tanto que a do pórtico de barras com o módulo de cada trecho dividido igual. A razão tira a diferença de
    largura entre casca e barra, que é a mesma nas duas."""
    e = an.EscadaEspecial("Em L", 0.15, 0.12, 0.28, 0.17, 15, 15, largura_2=0.20, espessura_patamar=0.20, degrau_no_patamar=True)
    k = {"Lance 1": 1.7, "Patamar": 1.4, "Lance 2": 2.6}
    m = an.gerar_malha(e, 0.03)
    casca = [an.analisar(e, m, casos=("Q",), reducao=x)[1]["Q"].deslocamentos[:, 2].min() for x in (None, k)]
    barras = [_flecha_das_barras(e, x) for x in ((1.0,) * 4, (1.7, 1.4, 1.4, 2.6))]
    assert barras[1] / barras[0] > 1.8
    assert casca[1] / casca[0] == pytest.approx(barras[1] / barras[0], rel=0.02)


def _flecha_das_barras(e, fatores):
    L, H, mod = 3.92, 2.55, an.modulo(e)
    pontos = [(0, 0, 0), (L, 0, H), (L + 0.1, 0, H), (L + 0.1, 0.075, H), (L + 0.1, 0.075 + L, 2 * H)]
    nos, barras = [pontos[0]], []
    for a, b, (larg, t), w, k in zip(pontos, pontos[1:], [(0.15, 0.12), (0.15, 0.20), (0.20, 0.20), (0.20, 0.12)], [0.45, 0.45, 0.0, 0.6],
                                     fatores):
        a, b = np.array(a, float), np.array(b, float)
        for i in range(20):
            nos.append(tuple(a + (b - a) * (i + 1) / 20))
            barras.append(nu.Elemento(len(nos) - 2, len(nos) - 1, mod / k, mod / k / 2.4, larg * t, larg * t ** 3 / 12, t * larg ** 3 / 12,
                                      j_retangulo(larg, t), q=(0, 0, -w * math.hypot(*(b - a)[:2]) / math.dist(a, b))))
    s = nu.resolver(nu.Problema(nos, barras, restricoes={0: (True,) * 6, len(nos) - 1: (True,) * 6}))
    return min(d[2] for d in s.deslocamentos)


def test_mesmo_fator_em_todos_multiplica_a_flecha():
    e = an.EscadaEspecial("Em U", 1.2, 0.12, 0.28, 0.17, 8, 8, patamar=1.2, apoio_pe="Apoiado", apoio_topo="Apoiado")
    u, v = (an.analisar(e, tamanho=0.3, casos=("G",), reducao=k)[1]["G"].deslocamentos[:, 2].min()
            for k in (None, dict.fromkeys(("Lance 1", "Patamar", "Lance 2"), 2.0)))
    assert v == pytest.approx(2.0 * u, rel=1e-9)


@pytest.fixture(scope="module")
def l_flexivel():
    """O L101 da obra: 8 e 11 espelhos de 17,05 cm, pisos de 29, lances de 1,20 e 1,50 m, h 12, patamar h 14, C40."""
    e = an.EscadaEspecial("Em L", 1.2, 0.12, 0.29, 3.24 / 19, 8, 11, largura_2=1.4982, espessura_patamar=0.14, degrau_no_patamar=True, fck=40.0,
                          revestimento=1.138, acidental=3.413, revestimento_patamar=0.981, acidental_patamar=2.942, apoio_pe="Apoiado",
                          apoio_topo="Apoiado")
    par = di.Parametros(cobrimento=0.025, limite_flecha=400)              # apertado, para a malha de 15 cm passar dele
    m = an.gerar_malha(e, 0.15)
    return e, par, m, di.dimensionar(e, par, m)


def test_flecha_acima_do_limite_usa_a_rigidez_de_cada_trecho(l_flexivel):
    """Com a rigidez da pior seção na escada toda a flecha passa do limite; com a de cada trecho, fica entre a elástica e aquela. Abaixo do
    limite, a conta de antes não muda."""
    e, par, m, r = l_flexivel
    f = r.flechas[0]
    assert f.limite == pytest.approx((7 * 0.29 + 10 * 0.29 + (1.2 + 1.4982) / 2) / 400)
    partes = list(an.partes_da_acidental(e, m))
    _m, casos = an.analisar(e, m, casos=("G", *partes))
    folgado = di._flecha_da_laje(e, _com(par, 50), m, casos, partes, r)
    assert folgado.total > f.limite                                      # o fator da pior seção em tudo
    elastica = folgado.imediata / folgado.fator_rigidez
    assert elastica < f.imediata < folgado.imediata and f.fator_rigidez == pytest.approx(f.imediata / elastica)
    assert f.total == pytest.approx(f.imediata * (1 + f.alfa_f))


def _com(par, limite):
    from dataclasses import replace
    return replace(par, limite_flecha=limite)
