"""MET.25l: as soldas da alma da mísula, na mesa dela, na viga e no apoio (D-4000), com as contas à mão.

A mísula da MET.25k: alma de 8 mm, 700 mm na viga, a descer 195 mm do fundo dela; mesa 165 × 9,5. Viga W 310 × 38,7, HP 250 × 62,0. Chapas de A36.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, W, fazer, lgm, portico
from test_reforco_da_alma_met25g import FILETE
from test_solda_da_misula_met25k import ALFA, ALTO, D, T, _com_misula
from test_soldas_do_modelo_met25b import _no_portico, _soldar, _verificador_falso
from test_topo_e_misula_met25i import FACE, FUNDO, LONGE, _conta, _misula, _q

from estructo.aplicacoes import alma_da_misula as am
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import pecas_soldadas as ps

TW, BF, AREA_MESA = 0.008, 0.165, 0.165 * 0.0095


def _soldas(g, b, p, lado: int = -1):
    """As da alma: na viga, no pilar e na mesa, com dois lados."""
    alma = next(c for c in g.e.chapas_metalicas if c.nome == f"MA{lado}")
    mesa = next(c for c in g.e.chapas_metalicas if c.nome == f"MM{lado}")
    saida = [next(s for s in g.e.soldas_metalicas if {s.principal, *s.secundarias} == {q.id, alma.id}) for q in (b, p, mesa)]
    for s in saida:
        s.lados = ps.DOIS_LADOS
    return saida


def _verificar(g, s, b, F=(0.0, 0.0, 0.0), M=90.0):
    return _verificador_falso(g, {b.id: (list(F), [0.0, M, 0.0])}).uma(s, s.secundarias[0])


def _ponta(L: float, ao_longo: float, de_traves: float, momento: float) -> float:
    """kN/m na ponta de dois cordões de comprimento L, um de cada lado da alma: F/L e M·r/J (Salmon, Johnson e Malhas, 5.18). As forças em kN, no plano da chapa."""
    J = 2 * (L ** 3 / 12)                                    # em volta do eixo perpendicular ao plano da chapa
    return math.hypot(ao_longo / (2 * L), abs(de_traves) / (2 * L) + abs(momento) * L / 2 / J)


# --- a mísula em equilíbrio com a mesa -----------------------------------------------------------------------------------
def test_na_viga_a_forca_inteira_da_mesa_e_o_momento_dela():
    """H = M/d no eixo da viga e H·tan θ de través, na linha da mesa: a meio do cordão, ela passa a metade da altura da mísula. O cortante de gravidade alivia a
    outra leitura, a da seção plana."""
    g, b, p, *_r = _com_misula()
    x = _verificar(g, _soldas(g, b, p)[0], b, (0.0, 0.0, -60.0))
    H = 90 / D
    esperado = _ponta(LONGE, H, H * math.tan(ALFA), H * ALTO / 2)
    solda = _conta(x, "Metal da solda")
    assert x.comprimento == pytest.approx(2000 * LONGE, abs=1)
    assert (solda.sd, solda.rd) == (pytest.approx(esperado, rel=5e-3), pytest.approx(5 * FILETE))
    assert [q.valor for q in solda.passos[:2]] == pytest.approx([H, H / math.cos(ALFA)], rel=2e-3)
    assert _conta(x, "Chapa junto da solda").rd == pytest.approx(4 * 250 / 1.1, rel=1e-3)
    assert x.situacao == sm.ATENDE and x.avisos[-1] == am.DA_MISULA_INTEIRA


def test_na_mesa_a_forca_inteira_ao_longo_dela():
    """Corre a meia espessura da mesa do cordão, que ganha o momento N·t/2."""
    g, b, p, *_r = _com_misula()
    x = _verificar(g, _soldas(g, b, p)[2], b)
    N, L = 90 / D / math.cos(ALFA), x.comprimento / 2000
    assert L == pytest.approx(LONGE / math.cos(ALFA), rel=0.03)
    assert _conta(x, "Metal da solda").sd == pytest.approx(_ponta(L, N, 0.0, N * T / 2000), rel=5e-3)
    assert _conta(x, "Peça atrás da solda, ao corte").rd == pytest.approx(0.6 * 250 / 1.1 * T, rel=1e-3)
    assert x.situacao == sm.ATENDE


def _secao(lados=(-1,)):
    """(área, centro, inércia, alma da mísula) na face do pilar, m; a mesa inclinada com cos³ θ da área."""
    from estructo.aco.secoes import secao
    q, h = secao(W), ALTO - T / 2000 / math.cos(ALFA)
    partes = [(q.area, 0.0, q.ix)]
    for s in lados:
        partes += [(AREA_MESA * math.cos(ALFA) ** 3, s * FUNDO, 0.0), (TW * h, s * (0.155 + h / 2), TW * h ** 3 / 12)]
    A = sum(a for a, _y, _i in partes)
    cg = sum(a * y for a, y, _i in partes) / A
    return A, cg, sum(i + a * (y - cg) ** 2 for a, y, i in partes), h


@pytest.mark.parametrize(("N", "V", "M"), [(0.0, 0.0, 90.0), (100.0, 0.0, 90.0), (0.0, -60.0, 90.0), (0.0, 60.0, 90.0), (0.0, -60.0, -90.0)])
@pytest.mark.parametrize("lados", [(-1,), (-1, 1)])
def test_no_pilar_a_parte_dela_na_secao_plana(lados, N, V, M):
    g, b, p, *_r = _com_misula()
    if len(lados) > 1:
        _misula(g, p, b, 1)
    A, cg, inercia, h = _secao(lados)
    x = _verificar(g, _soldas(g, b, p)[1], b, (N, 0.0, V), M)
    y = -(0.155 + h / 2)
    # o momento puxa em cima quando gira o eixo Y positivo para o −x: M (Y) dá σ = M·z/I com o sinal do eixo da viga
    Mcg = M + N * (0.0 - cg)                                # N no eixo da viga, levado ao centro da seção composta
    normal = TW * h * (N / A + Mcg * (y - cg) / inercia)
    d = 2 * FUNDO if len(lados) > 1 else D
    meio = 0.0 if len(lados) > 1 else (0.155 - 0.0097 / 2 - FUNDO) / 2
    de_baixo = N / 2 - (M - N * meio) / d
    pelas_mesas = de_baixo * math.tan(ALFA) - ((N - de_baixo) * math.tan(ALFA) if len(lados) > 1 else 0.0)
    Vk = TW * h / (len(lados) * TW * h + 0.0058 * 0.310) * max(abs(V), abs(V - pelas_mesas))
    solda = _conta(x, "Metal da solda")
    assert [q.valor for q in solda.passos[:2]] == pytest.approx([abs(normal), Vk], rel=5e-3, abs=0.05)
    # o cordão vai do fundo da viga à ponta da alma, 5 mm acima do eixo da mesa: o centro dele fica h' / 2 abaixo dela
    L = x.comprimento / 2000
    momento = TW * h ** 3 / 12 * Mcg / inercia + normal * ((0.155 + L / 2) - (0.155 + h / 2))
    assert solda.sd == pytest.approx(_ponta(L, Vk, normal, momento), rel=0.02)
    assert x.avisos[-1] == am.NA_SECAO


def test_a_ordem_das_pecas_nao_muda_a_conta():
    g, b, p, *_r = _com_misula()
    for s in _soldas(g, b, p):
        antes = _verificar(g, s, b)
        s.principal, s.secundarias = s.secundarias[0], [s.principal]
        depois = _verificar(g, s, b)
        assert [(q.titulo, q.sd, q.rd) for q in depois.conferencias] == [(q.titulo, pytest.approx(q.sd, rel=1e-3), pytest.approx(q.rd, rel=1e-3)) for q in antes.conferencias]


@pytest.mark.parametrize("comprimento", [LONGE, 0.2])
@pytest.mark.parametrize(("N", "V", "M"), [(0.0, 60.0, 0.0), (0.0, -60.0, -90.0), (0.0, -150.0, -20.0), (80.0, -200.0, -20.0), (0.0, -60.0, 90.0)])
def test_na_viga_o_que_entra_pelo_pilar_sai(comprimento, N, V, M):
    """O corpo livre da mísula: entram pelo pilar a mesa, σ·A ao longo dela, e a alma, com a normal, o momento e a parte dela no cortante que as mesas não levaram;
    tudo sai pelo cordão da viga. Vale o pior entre isso e o binário inteiro na mesa."""
    g, b, p, *_r = _com_misula()
    if comprimento < LONGE:
        next(c for c in g.e.chapas_metalicas if c.nome == "MA-1").contorno = [(0.0, 0.0), (0.0, -ALTO + 0.005), (0.2, -0.13), (0.2, 0.0)]
    x = _verificar(g, _soldas(g, b, p)[0], b, (N, 0.0, V), M)
    A, cg, inercia, h = _secao()
    Mcg, tan = M - N * cg, math.tan(ALFA)
    sigma = lambda y: N / A + Mcg * (y - cg) / inercia  # noqa: E731
    mesa = AREA_MESA * math.cos(ALFA) ** 3 * sigma(-FUNDO)
    y = -(0.155 + h / 2)
    normal = TW * h * sigma(y)
    corte = TW * h / (TW * h + 0.0058 * 0.310) * (V - mesa * tan)
    # no meio do cordão, a c/2 do pilar e no fundo da viga; momento positivo leva +z para +x
    c = comprimento
    momento = (normal * (y + 0.155) + TW * h ** 3 / 12 * Mcg / inercia + corte * c / 2) + mesa * (-FUNDO + 0.155) + mesa * tan * c / 2
    plana = _ponta(c, mesa + normal, mesa * tan + corte, momento)
    H = N / 2 - (M - N * (0.155 - 0.0097 / 2 - FUNDO) / 2) / D
    inteira = _ponta(c, H, H * tan, H * (-FUNDO + 0.155) + H * tan * c / 2)
    assert _conta(x, "Metal da solda").sd == pytest.approx(max(plana, inteira), rel=0.01)


def test_alma_curta_no_apoio_nao_se_confunde_com_a_solda_da_mesa_nele():
    """O meio do cordão da alma na mesa fica a menos de 50 mm do fundo dela."""
    g, b, p, *_r = _com_misula()
    next(c for c in g.e.chapas_metalicas if c.nome == "MA-1").contorno = [(0.0, 0.0), (0.0, -ALTO + 0.005), (0.09, -ALTO + 0.03), (0.09, 0.0)]
    x = _verificar(g, _soldas(g, b, p)[2], b)
    assert x.avisos[-1] == am.DA_MESA_INTEIRA


@pytest.mark.parametrize("lados", [ps.DOIS_LADOS, ps.CONTORNO])
def test_a_ponta_em_bico_da_alma_nao_reprova_a_solda(lados):
    """No contorno, o cordão de 8 mm da ponta tem quase nada de alma atrás dele: quem limita é a parede da alma."""
    g, b, p, *_r = _com_misula()
    for s in _soldas(g, b, p):
        s.lados = lados
        assert _verificar(g, s, b).situacao == sm.ATENDE


def test_solda_curta_na_viga_recebe_a_mesma_forca():
    """Só 200 mm de alma soldada: a força é a mesma e o momento também."""
    g, b, p, *_r = _com_misula()
    alma = next(c for c in g.e.chapas_metalicas if c.nome == "MA-1")
    x0 = _verificar(g, _soldas(g, b, p)[0], b).aproveitamento
    alma.contorno = [(0.0, 0.0), (0.0, -ALTO + 0.005), (0.2, -0.13), (0.2, 0.0)]
    x = _verificar(g, _soldas(g, b, p)[0], b)
    assert x.comprimento == pytest.approx(400, abs=1) and x.aproveitamento > 3 * x0


# --- quem é a alma, e de que viga ----------------------------------------------------------------------------------------
def test_mesa_sem_solda_no_apoio_fica_com_o_motivo():
    g, b, p, _c, s, _n = _com_misula()
    g.e.soldas_metalicas.remove(s)
    for w in _soldas(g, b, p):
        x = _verificar(g, w, b)
        assert (x.situacao, x.motivo) == (sm.SEM_CONTA, am.SEM_A_MESA)


def test_suporte_longe_do_apoio_continua_sem_esforco():
    g, b, *_r = _com_misula()
    alma = ps.ChapaMetalica("SA", origem=(1.2, 0.0, 3.655), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), espessura=8.0, posicao=ps.CENTRADA,
                            contorno=[(0.0, 0.0), (0.5, 0.0), (0.0, 0.4)])
    L = math.hypot(0.5, 0.4)
    mesa = ps.ChapaMetalica("SM", origem=(1.2, 0.0, 4.060), u=(0.5 / L, 0.0, -0.4 / L), v=(0.0, 1.0, 0.0), espessura=9.5, posicao=ps.CENTRADA,
                            contorno=[(0.0, -0.05), (L, -0.05), (L, 0.05), (0.0, 0.05)])
    g.e.chapas_metalicas += [alma, mesa]
    for w in (_soldar(g, b.id, alma.id, perna=5.0), _soldar(g, alma.id, mesa.id, perna=5.0)):
        assert _verificar(g, w, b).situacao == sm.SEM_ESFORCO


def test_enrijecedor_na_alma_da_misula_nao_leva_a_forca_dela():
    g, b, *_r = _com_misula()
    alma = next(c for c in g.e.chapas_metalicas if c.nome == "MA-1")
    c = ps.ChapaMetalica("EN", origem=(FACE + 0.3, 0.004, 3.29), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), espessura=8.0, posicao=ps.CENTRADA,
                         contorno=[(0.0, 0.0), (0.06, 0.0), (0.06, 0.04), (0.0, 0.04)])
    g.e.chapas_metalicas.append(c)
    assert _verificar(g, _soldar(g, alma.id, c.id, perna=5.0), b).situacao == sm.SEM_ESFORCO


def test_no_portico_as_tres_com_o_momento_da_face():
    g, b, p, *_r = _com_misula()
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    v = _no_portico(g)
    na_viga, no_pilar, na_mesa = (v.uma(s, s.secundarias[0]) for s in _soldas(g, b, p))
    for x in (na_viga, na_mesa):
        assert _conta(x, "Metal da solda").passos[0].valor == pytest.approx(M / D, rel=0.01) and x.caso
    A, cg, inercia, h = _secao()
    assert _conta(no_pilar, "Metal da solda").passos[0].valor == pytest.approx(TW * h * M * (0.155 + h / 2 + cg) / inercia, rel=0.01)


@pytest.mark.parametrize("vira", [True, False])
def test_viga_emendada_dentro_da_misula(vira):
    """Emenda a 0,6 m: a força é a da viga inteira, dividida pelo comprimento da alma nas duas barras."""
    from test_alma_do_pilar_met25f import _viga
    g, b, p, *_r = _com_misula()
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    inteira = _no_portico(g).uma(s := _soldas(g, b, p)[0], s.secundarias[0])
    b.fim = (0.6, 0.0, 3.5)
    fora = _viga(g, "V2", *(((2.0, 0.0, 3.5), (0.6, 0.0, 3.5)) if vira else ((0.6, 0.0, 3.5), (2.0, 0.0, 3.5))), 40.0)
    alma = next(c for c in g.e.chapas_metalicas if c.nome == "MA-1")
    _soldar(g, b.id, fora.id, tipo=ps.TOTAL)
    outra = _soldar(g, fora.id, alma.id, perna=5.0, lados=ps.DOIS_LADOS)
    v = _no_portico(g)
    for w in (s, outra, _soldas(g, b, p)[2]):
        assert _conta(v.uma(w, w.secundarias[0]), "Metal da solda").passos[0].valor == pytest.approx(M / D, rel=0.02)
    assert max(v.uma(w, alma.id).aproveitamento for w in (s, outra)) == pytest.approx(inteira.aproveitamento, rel=0.03)


# --- as macros ----------------------------------------------------------------------------------------------------------
def _das_almas(g):
    nomes = {c.id: c.nome for c in g.e.chapas_metalicas}
    v = _no_portico(g)
    return [v.uma(s, i) for s in g.e.soldas_metalicas for i in s.secundarias if ".MA" in nomes.get(i, "") + nomes.get(s.principal, "")]


@pytest.mark.parametrize("uniao", [lgm.SOLDADA, lgm.PARAFUSADA])
@pytest.mark.parametrize(("coluna", "viga", "lado"), [(W, W, lgm.MISULA_EMBAIXO), (W, W, lgm.MISULA_DOIS), (COLUNA, VIGA, lgm.MISULA_EMBAIXO)])
def test_macro_do_joelho(uniao, coluna, viga, lado):
    g = portico(coluna, viga)
    g.V1.carga_permanente = g.V2.carga_permanente = 2.0
    fazer(g, lgm.JOELHO, g.C1, g.V1, uniao=uniao, misula=lado)
    feitas = _das_almas(g)
    assert len(feitas) == (6 if lado == lgm.MISULA_DOIS else 3)
    for x in feitas:
        assert "Metal da solda" in [q.titulo for q in x.conferencias], (x.situacao, x.motivo)


def test_macro_da_cumeeira():
    g = portico(W, W)
    g.V1.carga_permanente = g.V2.carga_permanente = 2.0
    fazer(g, lgm.CUMEEIRA, g.V1, g.V2, misula=lgm.MISULA_EMBAIXO)
    feitas = _das_almas(g)
    assert len(feitas) == 6 and all("Metal da solda" in [q.titulo for q in x.conferencias] for x in feitas)
    por = sorted(x.aproveitamento for x in feitas)
    assert np.allclose(por[::2], por[1::2], rtol=0.01)                      # o pórtico é simétrico


def test_cada_conferencia_mostra_as_forcas_da_combinacao_dela():
    """O metal da solda é regido pelo binário inteiro na mesa, e a alma junto dela, pela seção plana: a memória de cada um traz as suas."""
    g, b, p, *_r = _com_misula()
    x = _verificar(g, _soldas(g, b, p)[0], b, (0.0, 0.0, -60.0))
    metal, chapa = (_conta(x, t).passos[0].valor for t in ("Metal da solda", "Chapa junto da solda"))
    A, cg, inercia, _h = _secao()
    assert metal == pytest.approx(90 / D, rel=2e-3)
    assert chapa == pytest.approx(AREA_MESA * math.cos(ALFA) ** 3 * abs(90 * (-FUNDO - cg) / inercia), rel=5e-3)


def test_misula_do_outro_lado_solta_do_pilar_nao_alivia_a_alma():
    g, b, p, *_r = _com_misula()
    antes = _verificar(g, _soldas(g, b, p)[1], b).aproveitamento
    n = len(g.e.soldas_metalicas)
    _misula(g, p, b, 1)
    g.e.soldas_metalicas[n:] = [s for s in g.e.soldas_metalicas[n:] if p.id not in s.ids]
    assert _verificar(g, _soldas(g, b, p)[1], b).aproveitamento == pytest.approx(antes, rel=1e-3)
