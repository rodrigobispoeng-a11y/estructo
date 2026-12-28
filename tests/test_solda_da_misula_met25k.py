"""MET.25k: a solda da mesa inclinada da mísula no apoio e na mesa da viga (D-3928 e D-3929), com as contas à mão.

Viga W 310 × 38,7: d 310, bf 165, tw 5,8, tf 9,7 mm. Pilar HP 250 × 62,0: tf 10,7 mm. Mísula da MET.25i: mesa 165 × 9,5 e alma 8 mm, a descer 195 mm em 700.
Chapas de A36, 250 e 400 MPa; perfis de 345 e 450. Filete de E70: 152,4 kN/m por mm de perna.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, W, fazer, lgm, portico
from test_reforco_da_alma_met25g import FILETE, _no
from test_soldas_do_modelo_met25b import _no_portico, _ret, _soldar, _verificador_falso
from test_topo_e_misula_met25i import BRACO, FACE, FUNDO, LONGE, _conta, _misula, _q

from estructo.aco import ponta_inclinada as pi
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import pecas_soldadas as ps

ALTO = FUNDO - 0.155                                                      # m
ALFA = math.atan(ALTO / LONGE)                                            # 15,57°
D = FUNDO + BRACO / 2                                                     # m, entre as mesas de fora: 0,500
T = 9.5


def _com_misula(carga: float = 40.0, t: float = T, desce: float = 0.0, lado: int = -1, sobe: float = 0.0, **solda):
    """A mísula com a solda da mesa no pilar dada por `solda`, e a da ponta na viga, com a chapa encostada por baixo da mesa dela."""
    g, b, pilar = _no(carga)
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    _misula(g, pilar, b, lado)
    c = g.e.chapas_metalicas[-1]
    c.espessura = t
    c.origem = (c.origem[0], c.origem[1], c.origem[2] - desce)
    s = g.e.soldas_metalicas[-1]
    for k, v in {"tipo": ps.FILETE, "perna": 8.0, **solda}.items():
        setattr(s, k, v)
    na_viga = _soldar(g, b.id, c.id, perna=8.0)
    return g, b, pilar, c, s, na_viga


def _verificar(g, s, F=(0.0, 0.0, 0.0), M=90.0, b=None):
    v = _verificador_falso(g, {b.id: (list(F), [0.0, M, 0.0])}) if b is not None else _no_portico(g)
    return v.uma(s, s.secundarias[0])


# --- no apoio -----------------------------------------------------------------------------------------------------------
def test_filete_no_pilar():
    """N = 100 kN e M = 90 kN·m no eixo da viga, na face. A mesa leva N/2 − (M + N·e)/d no eixo dela, com e do eixo ao meio das mesas de fora."""
    g, b, _p, _c, s, _n = _com_misula()
    x = _verificar(g, s, (100.0, 0.0, 0.0), 90.0, b)
    no_eixo = (90 + 100 * (FUNDO - BRACO / 2) / 2) / D - 50
    N = no_eixo / math.cos(ALFA)
    # de dentro, 165 menos os 8 da alma; de fora, a fresta de 9,5·tan 15,57° = 2,65 mm sai da perna e a garganta é a do diedro de 105,57°
    L = 165 + 157
    a = (8 - T * math.tan(ALFA)) * math.cos(math.radians(45) + ALFA / 2)
    solda = _conta(x, "Metal da solda")
    assert x.comprimento == pytest.approx(L, abs=0.1)
    assert (solda.sd, solda.rd) == (pytest.approx(1000 * N / L, rel=2e-3), pytest.approx(0.6 * 485 * a / 1.35, rel=2e-3))
    assert [p.valor for p in solda.passos[:2]] == pytest.approx([no_eixo, N], rel=2e-3)
    # a mesa, metade para cada cordão, tracionada ao longo dela; e o corte na mesa do pilar, de aço 345
    assert _conta(x, "Chapa junto da solda").rd == pytest.approx(T / 2 * 250 / 1.1, rel=1e-3)
    assert _conta(x, "Chapa junto da solda").sd == pytest.approx(solda.sd, rel=1e-6)
    assert _conta(x, "Peça atrás da solda, ao corte").rd == pytest.approx(0.6 * 345 / 1.1 * 10.7, rel=1e-3)
    assert x.situacao == sm.ATENDE and len(x.linhas) == 3


def test_a_ordem_das_pecas_na_solda_nao_muda_a_conta():
    g, b, p, c, s, _n = _com_misula()
    antes = _verificar(g, s, b=b)
    s.principal, s.secundarias = c.id, [p.id]
    depois = _verificar(g, s, b=b)
    assert [(q.titulo, q.sd, q.rd) for q in depois.conferencias] == [(q.titulo, pytest.approx(q.sd), pytest.approx(q.rd)) for q in antes.conferencias]


def test_chapa_grossa_deixa_so_o_cordao_de_dentro():
    """Com 19 mm a fresta de fora é de 5,3 mm, e o AWS D1.1 não aceita o filete."""
    g, b, _p, _c, s, _n = _com_misula(t=19.0)
    x = _verificar(g, s, b=b)
    assert x.comprimento == pytest.approx(157, abs=0.1) and _conta(x, "Metal da solda").rd == pytest.approx(8 * FILETE)
    assert _conta(x, "Chapa junto da solda").rd == pytest.approx(19 * 250 / 1.1, rel=1e-3)
    assert pi.SEM_O_DE_FORA.format(5.3).replace(".", ",") in x.avisos[0]
    s.lados = ps.UM_LADO
    x = _verificar(g, s, b=b)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, pi.DE_QUE_LADO)


def test_cordao_de_fora_fraco_nao_diminui_a_resistencia():
    """Perna de 4 mm: 1,35 mm de fora. Iguais por metro, os dois juntos levariam menos que o de dentro sozinho."""
    g, b, _p, _c, s, _n = _com_misula(perna=4.0)
    x = _verificar(g, s, b=b)
    assert x.comprimento == pytest.approx(157, abs=0.1) and _conta(x, "Metal da solda").rd == pytest.approx(4 * FILETE)


def test_um_lado_so_vale_o_pior():
    g, b, _p, _c, s, _n = _com_misula(lados=ps.UM_LADO)
    x = _verificar(g, s, b=b)
    a = (8 - T * math.tan(ALFA)) * math.cos(math.radians(45) + ALFA / 2)
    assert _conta(x, "Metal da solda").aproveitamento == pytest.approx(1000 * (90 / D) / math.cos(ALFA) / 165 / (0.6 * 485 * a / 1.35), rel=3e-3)


def test_penetracao_total_no_pilar():
    """Vale o metal-base: N/(b·t) contra fy/1,10."""
    g, b, _p, _c, s, _n = _com_misula(tipo=ps.TOTAL)
    x = _verificar(g, s, b=b)
    mesa = _conta(x, "Chapa junto da solda")
    assert mesa.aproveitamento == pytest.approx(90 / D / math.cos(ALFA) * 1000 / (165 * T * 250 / 1.1), rel=3e-3)
    assert "Metal da solda" not in [q.titulo for q in x.conferencias]


@pytest.mark.parametrize("lado", [-1, 1])
def test_no_portico_a_forca_e_a_mesma_do_no(lado):
    """No balanço, M = q·l²/2 na face e o binário entre as mesas de fora, como no quadro da alma do pilar (MET.25i)."""
    g, b, *_r, s, _n = _com_misula(lado=lado)
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    x = _verificar(g, s)
    assert _conta(x, "Metal da solda").passos[0].valor == pytest.approx(M / D, rel=0.01) and x.caso


# --- na ponta, junto da viga --------------------------------------------------------------------------------------------
def test_filete_na_ponta():
    """Encostada por baixo da mesa da viga, a chapa só tem o cordão da frente, no diedro de 90° − 15,57°."""
    desce = T / 2000 * math.cos(ALFA)
    g, b, *_r, na_viga = _com_misula(desce=desce)
    x = _verificar(g, na_viga, b=b)
    d = D + desce
    solda = _conta(x, "Metal da solda")
    # σ·A na ponta com o mesmo momento é menor que o binário do apoio
    assert (x.comprimento, solda.sd) == (pytest.approx(165, abs=0.1), pytest.approx(1000 * 90 / d / math.cos(ALFA) / 165, rel=3e-3))
    assert solda.rd == pytest.approx(8 * FILETE) and x.avisos[0] == pi.NA_FRENTE              # 8 mm: a borda de 9,5 menos 1,5
    assert _conta(x, "Peça atrás da solda, ao corte").rd == pytest.approx(0.6 * 345 / 1.1 * 9.7, rel=1e-3)
    na_viga.perna = 10.0
    x = _verificar(g, na_viga, b=b)
    assert _conta(x, "Metal da solda").rd == pytest.approx(8 * FILETE) and "8,0 mm" in x.avisos[0]


def test_na_ponta_vale_a_lamela_quando_ela_manda():
    """Sem momento no apoio e com 90 kN·m na ponta: M·Q/I da seção com a mesa (AISC 360, F13.3)."""
    from estructo.aco.secoes import secao
    desce = T / 2000 * math.cos(ALFA)
    g, _b, *_r, na_viga = _com_misula(desce=desce)

    class Falsos:
        @staticmethod
        def posicoes(_lidas):
            return ()

        @staticmethod
        def _na_ponta(p, casos=()):
            M = 90.0 if p.o[0] > 0.5 else 0.0
            return ["ELU 1"], np.array([[0.0, 0.0, 0.0, *(np.array([p.X, p.Y, p.Z]) @ np.array([0.0, M, 0.0]))]]), False
    x = sm.Verificador(g.projeto, g.e, Falsos()).uma(na_viga, na_viga.secundarias[0])
    q, area = secao(W), 0.165 * 0.0095
    alto = 0.155 + 0.00475
    cg = area * alto / (q.area + area)
    inercia = q.ix + q.area * cg ** 2 + area * (alto - cg) ** 2
    assert _conta(x, "Metal da solda").passos[0].valor == pytest.approx(90 * area * (alto - cg) / inercia, rel=2e-3)


# --- a geometria --------------------------------------------------------------------------------------------------------
def test_a_45_graus_so_a_penetracao_total():
    g, b, pilar = _no(40.0)
    u = (math.cos(math.radians(45)), 0.0, math.sin(math.radians(45)))
    c = ps.ChapaMetalica("X", origem=(FACE, 0.0, 3.0), u=u, v=(0.0, 1.0, 0.0), espessura=9.5, posicao=ps.CENTRADA,
                         contorno=[(0.0, -0.05), (0.2, -0.05), (0.2, 0.05), (0.0, 0.05)])
    g.e.chapas_metalicas.append(c)
    s = _soldar(g, pilar.id, c.id, perna=8.0)
    x = _verificar(g, s, b=b)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, pi.SO_PENETRACAO.format(45.0)) and x.linhas
    s.tipo = ps.TOTAL
    x = _verificar(g, s, b=b)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, sm.NADA_PRESO)         # não é mísula: não se sabe que força leva


def test_longe_da_face_continua_sem_encostar():
    g, b, *_r, s, _n = _com_misula()
    c = g.e.chapas_metalicas[-1]
    c.origem = (c.origem[0] + 0.006, *c.origem[1:])
    assert _verificar(g, s, b=b).motivo == "as duas peças não se encostam"


def test_chapa_no_esquadro_nao_muda():
    g, _b, pilar = _no(40.0)
    c = _ret("R", (FACE + 0.10, 0.0, 3.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.20, 0.10, 9.5)
    g.e.chapas_metalicas.append(c)
    s = _soldar(g, pilar.id, c.id, perna=6.0)
    v = _no_portico(g)
    [(_u, a, q, rs, feito)] = v.das_soldas[s.id, c.id]
    assert pi.regioes(a, q) == [] and rs[0].quina is None and not isinstance(feito, str)


# --- de que viga e de que ponta é a mesa --------------------------------------------------------------------------------
def _forca(x) -> float:
    return _conta(x, "Metal da solda").passos[0].valor


def test_viga_que_passa_pelo_pilar():
    """A barra lançada de −2 a 2 m: a força é a da seção junto do pilar, M = q·l²/2, e não a da ponta livre."""
    g, b, *_r, s, na_viga = _com_misula()
    b.inicio = (-2.0, 0.0, 3.5)
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    assert _forca(_verificar(g, s)) == pytest.approx(M / D, rel=0.02)
    assert _forca(_verificar(g, na_viga)) == pytest.approx(M / D, rel=0.02)


@pytest.mark.parametrize("ids", [("a", "z"), ("z", "a")])
@pytest.mark.parametrize("nas_duas", [True, False])
@pytest.mark.parametrize("vira", [True, False])
def test_viga_emendada_dentro_da_misula(ids, nas_duas, vira):
    """Emenda a 0,6 m, com a alma soldada nas duas barras ou só na de fora, lançada nos dois sentidos: a força é a da viga inteira."""
    from test_alma_do_pilar_met25f import _viga
    g, b, _p, c, s, na_viga = _com_misula()
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    b.fim = (0.6, 0.0, 3.5)
    fora = _viga(g, "V2", *(((2.0, 0.0, 3.5), (0.6, 0.0, 3.5)) if vira else ((0.6, 0.0, 3.5), (2.0, 0.0, 3.5))), 40.0)
    for viga, i in ((b, ids[0]), (fora, ids[1])):
        for w in g.e.soldas_metalicas:
            w.principal, w.secundarias = i if w.principal == viga.id else w.principal, [i if x == viga.id else x for x in w.secundarias]
        viga.id = i
    alma = g.e.chapas_metalicas[-2]
    _soldar(g, b.id, fora.id, tipo=ps.TOTAL)
    da_alma = next(w for w in g.e.soldas_metalicas if w.principal == b.id and alma.id in w.secundarias)
    na_viga.principal = fora.id
    if nas_duas:
        _soldar(g, fora.id, alma.id, perna=5.0)
    else:
        da_alma.principal = fora.id
    for w in (s, na_viga):
        assert _forca(_verificar(g, w)) == pytest.approx(M / D, rel=0.02)


def test_diagonal_com_uma_ponta_solta_nao_ganha_contato():
    """A chapa de um lado só da alma, que toca a mesa do pilar numa quina, fica como estava: não é a mesa de uma mísula."""
    from estructo.geometria import pecas_de_aco as pa
    g, _b, p = _no(40.0)
    a = math.radians(50)
    L = 0.2246 / math.cos(a)
    c = ps.ChapaMetalica("ED", origem=(-0.1123, 0.070, 3.2), u=(math.cos(a), 0.0, math.sin(a)), v=(0.0, 1.0, 0.0), espessura=12.5, posicao=ps.CENTRADA,
                         contorno=[(0.0, -0.055), (L - 0.02, -0.055), (L - 0.02, 0.055), (0.0, 0.055)])
    g.e.chapas_metalicas.append(c)
    s = _soldar(g, p.id, c.id, tipo=ps.TOTAL)
    [d] = pa.prismas(g.e, {c.id})
    assert any(pi.regioes(q, d) for q in pa.prismas(g.e, {p.id})) and _no_portico(g).das_soldas[s.id, c.id] == []


@pytest.mark.parametrize("ids", [("a", "z"), ("z", "a")])
def test_uma_solda_so_no_pilar_com_a_viga_oposta(ids):
    """A viga oposta, descarregada, na mesma solda da mísula: a mesa continua a ser da viga dela, em qualquer ordem dos ids."""
    from test_alma_do_pilar_met25f import _viga
    g, b, _p, c, s, _n = _com_misula()
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    oposta = _viga(g, "V2", (0.0, 0.0, 3.5), (-1.0, 0.0, 3.5), 0.0)
    for viga, i in ((b, ids[0]), (oposta, ids[1])):
        for w in g.e.soldas_metalicas:
            w.principal, w.secundarias = i if w.principal == viga.id else w.principal, [i if x == viga.id else x for x in w.secundarias]
        viga.id = i
    s.secundarias = [b.id, oposta.id, g.e.chapas_metalicas[-2].id, c.id]
    x = _no_portico(g).uma(s, c.id)
    assert _forca(x) == pytest.approx(M / D, rel=0.02)


@pytest.mark.parametrize("onde", [FACE + 0.10, 1.2])
def test_suporte_inclinado_sobre_a_viga_nao_aumenta_o_braco(onde):
    g, b, _p, c, s, _n = _com_misula()
    antes = _forca(_verificar(g, s, b=b))
    alma = ps.ChapaMetalica("SA", origem=(onde, 0.0, 3.655), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), espessura=8.0, posicao=ps.CENTRADA,
                            contorno=[(0.0, 0.0), (0.5, 0.0), (0.0, 0.4)])
    L = math.hypot(0.5, 0.4)
    mesa = ps.ChapaMetalica("SM", origem=(onde, 0.0, 4.060), u=(0.5 / L, 0.0, -0.4 / L), v=(0.0, 1.0, 0.0), espessura=9.5, posicao=ps.CENTRADA,
                            contorno=[(0.0, -0.05), (L, -0.05), (L, 0.05), (0.0, 0.05)])
    g.e.chapas_metalicas += [alma, mesa]
    _soldar(g, b.id, alma.id, perna=5.0)
    _soldar(g, alma.id, mesa.id, perna=5.0)
    assert _forca(_verificar(g, s, b=b)) == pytest.approx(antes)


@pytest.mark.parametrize("soltas, braco", [((), 2 * FUNDO), (("MA1",), D), (("MM1",), D), (("MA1", "MM1"), D)])
def test_a_misula_de_cima_so_conta_no_braco_soldada_no_apoio(soltas, braco):
    """Com as duas mísulas inteiras, o braço vai de uma mesa à outra: 0,700 m. Sem a solda da alma ou da mesa de cima no pilar, volta à mesa da viga: 0,500 m."""
    g, b, pilar, _c, s, na_viga = _com_misula()
    _misula(g, pilar, b, 1)
    nomes = {c.id: c.nome for c in g.e.chapas_metalicas}
    g.e.soldas_metalicas = [w for w in g.e.soldas_metalicas if not (w.principal == pilar.id and nomes.get(w.secundarias[0]) in soltas)]
    assert _forca(_verificar(g, s, b=b)) == pytest.approx(90.0 / braco, rel=0.01)
    # na ponta, com o braço de 0,700 m, manda a lamela: W 310 (49,7 cm², 8581 cm⁴) com a chapa 165 × 9,5 a 159,75 mm do centro, c.g. a 38,3 mm,
    # I = 8581 + 729 + 2311 = 11621 cm⁴ e Q = 15,675 · 12,14 = 190,3 cm³; 90 · Q/I = 147,4 kN
    assert _forca(_verificar(g, na_viga, b=b)) == pytest.approx(max(90.0 / braco, 147.4), rel=0.01)


@pytest.mark.parametrize("longe", [0.08, 0.10, 0.14])
def test_na_misula_curta_a_solda_da_alma_nao_leva_a_forca_da_mesa(longe):
    g, b, p = _no(40.0)
    _soldar(g, p.id, b.id, tipo=ps.TOTAL)
    th = math.radians(28)
    alto, dl, L = longe * math.tan(th), 0.00475 / math.cos(th), longe / math.cos(th)
    alma = ps.ChapaMetalica("MA", origem=(FACE, 0.0, 3.345), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), espessura=8.0, posicao=ps.CENTRADA,
                            contorno=[(0.0, 0.0), (0.0, -alto - 0.05 + dl), (longe, -0.05 + dl), (longe, 0.0)])
    mesa = ps.ChapaMetalica("MM", origem=(FACE, 0.0, 3.345 - alto - 0.05), u=(math.cos(th), 0.0, math.sin(th)), v=(0.0, 1.0, 0.0), espessura=9.5, posicao=ps.CENTRADA,
                            contorno=[(0.0, -0.08), (L, -0.08), (L, 0.08), (0.0, 0.08)])
    g.e.chapas_metalicas += [alma, mesa]
    _soldar(g, b.id, alma.id, perna=5.0)
    _soldar(g, p.id, alma.id, perna=5.0)
    da_alma, da_mesa = _soldar(g, alma.id, mesa.id, perna=5.0), _soldar(g, p.id, mesa.id, tipo=ps.TOTAL)
    from estructo.aplicacoes import alma_da_misula as am
    assert _verificar(g, da_alma, b=b).avisos[-1] == am.DA_MESA_INTEIRA          # desde a MET.25l; antes, «Sem esforço»
    assert _verificar(g, da_mesa, b=b).situacao == sm.ATENDE


def test_mesa_a_mais_de_45_graus_nao_se_le_como_misula_do_pilar():
    """A força não sai do topo do pilar, e a solda continua pendente, com o motivo."""
    g, b, p = _no(40.0)
    _soldar(g, p.id, b.id, tipo=ps.TOTAL)
    longe, alto = 0.30, 0.30 * math.tan(math.radians(50))
    alma = ps.ChapaMetalica("MA", origem=(FACE, 0.0, 3.345), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), espessura=8.0, posicao=ps.CENTRADA,
                            contorno=[(0.0, 0.0), (0.0, -alto), (longe, 0.0)])
    L = math.hypot(longe, alto)
    mesa = ps.ChapaMetalica("MM", origem=(FACE, 0.0, 3.345 - alto), u=(longe / L, 0.0, alto / L), v=(0.0, 1.0, 0.0), espessura=9.5, posicao=ps.CENTRADA,
                            contorno=[(0.0, -0.08), (L, -0.08), (L, 0.08), (0.0, 0.08)])
    g.e.chapas_metalicas += [alma, mesa]
    for principal, q in ((b.id, alma), (p.id, alma), (alma.id, mesa)):
        _soldar(g, principal, q.id, perna=5.0)
    for principal in (p.id, b.id):
        s = _soldar(g, principal, mesa.id, tipo=ps.TOTAL)
        x = _verificar(g, s)
        assert x.situacao == sm.SEM_CONTA and x.motivo in (sm.OUTRO_CAMINHO, sm.NADA_PRESO)


# --- as macros ----------------------------------------------------------------------------------------------------------
def _das_mesas(g):
    nomes = {c.id: c.nome for c in g.e.chapas_metalicas}
    v = _no_portico(g)
    return {(s.principal, nomes[i]): v.uma(s, i) for s in g.e.soldas_metalicas for i in s.secundarias if ".MM" in nomes.get(i, "") and ".MA" not in nomes.get(s.principal, "")}


@pytest.mark.parametrize("uniao", [lgm.SOLDADA, lgm.PARAFUSADA])
@pytest.mark.parametrize(("coluna", "viga", "lado"), [(W, W, lgm.MISULA_EMBAIXO), (W, W, lgm.MISULA_DOIS), (COLUNA, VIGA, lgm.MISULA_EMBAIXO)])
def test_macro_do_joelho_verifica_as_duas_pontas(uniao, coluna, viga, lado):
    """Antes, «as duas peças não se encostam» nas duas."""
    g = portico(coluna, viga)
    g.V1.carga_permanente = g.V2.carga_permanente = 2.0
    fazer(g, lgm.JOELHO, g.C1, g.V1, uniao=uniao, misula=lado)
    feitas = _das_mesas(g)
    assert len(feitas) == (4 if lado == lgm.MISULA_DOIS else 2)
    for x in feitas.values():
        assert "Metal da solda" in [q.titulo for q in x.conferencias], x.motivo


def test_macro_da_cumeeira():
    """Sem pilar no nó: vale a chapa de ligação."""
    g = portico(W, W)
    g.V1.carga_permanente = g.V2.carga_permanente = 2.0
    fazer(g, lgm.CUMEEIRA, g.V1, g.V2, misula=lgm.MISULA_EMBAIXO)
    feitas = _das_mesas(g)
    assert len(feitas) == 4 and all("Metal da solda" in [q.titulo for q in x.conferencias] for x in feitas.values())
    a, b = [x for (de, _n), x in feitas.items() if de in (g.V1.id, g.V2.id)]
    assert a.aproveitamento == pytest.approx(b.aproveitamento, rel=0.01)   # o pórtico é simétrico
