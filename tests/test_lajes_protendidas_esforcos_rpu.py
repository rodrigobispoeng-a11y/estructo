"""LP.2b: extração dos momentos da grelha ao longo da RPU (`estructo.lajes.esforcos_rpu`).

Oráculos à mão, sobre campos de momento montados aqui (barras de grelha com momento por metro conhecido):
- faixa de laje em uma direção com m(x) = q·x·(L − x)/2 (viga biapoiada por metro, q = 10 kN/m², L = 6 m): no meio,
  qL²/8 = 45 kN·m/m; em x = 1,5 m, 10·1,5·4,5/2 = 33,75 kN·m/m; total = m × largura da RPU;
- RPU que pega só parte das faixas tributárias: soma de m_i × (largura em comum), feita barra a barra;
- corte oblíquo numa RTE (ângulo de projeção 30°): m_n = m_x·cos²30° + m_y·sen²30° (placa sem momento volvente,
  Timoshenko & Woinowsky-Krieger, 1959, cap. 1), comprimento do corte = altura da região ÷ cos 30°, vezes a % da RTE.
Propriedade (Hypothesis): a RPU dividida em duas faixas lado a lado soma o total da faixa inteira (a extração é
aditiva na largura)."""
from __future__ import annotations

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from estructo.lajes import esforcos_rpu as er
from estructo.modelo import protensao_lajes as pl

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior

Q, L = 10.0, 6.0


def _m_biapoiada(x: float) -> float:
    return Q * x * (L - x) / 2.0


def _barras_x(fatores=None, constante=None) -> list[er.CampoBarra]:
    """Barras em x a cada 0,5 m (y = 0,25 … 2,75; b = 0,5), cada uma em dois trechos (0–3 e 3–6 m), estações a cada
    0,5 m com m(x) da biapoiada (ou constante), multiplicado pelo fator da barra."""
    campos = []
    for k in range(6):
        y = 0.25 + 0.5 * k
        f = 1.0 if fatores is None else fatores[k]
        for x0 in (0.0, 3.0):
            xs = [x0 + 0.5 * i for i in range(7)]
            ms = [[f * (constante if constante is not None else _m_biapoiada(x))] for x in xs]
            campos.append(er.CampoBarra((x0, y), (x0 + 3.0, y), 0.5, [x - x0 for x in xs], ms))
    return campos


def _barras_y(m: float) -> list[er.CampoBarra]:
    return [er.CampoBarra((0.25 + 0.5 * k, 0.0), (0.25 + 0.5 * k, 3.0), 0.5, [0.0, 3.0], [[m], [m]])
            for k in range(12)]


def _rpu(largura: float, y: float = 1.5, x0: float = 0.0, x1: float = L) -> pl.RegiaoProtensaoUniforme:
    return pl.RegiaoProtensaoUniforme(pontos=[(x0, y), (x1, y)], largura=largura, alinhamento="Central")


def _na_estacao(env: er.EnvoltoriaRpu, s: float) -> int:
    return min(range(len(env.s)), key=lambda i: abs(env.s[i] - s))


def test_faixa_em_uma_direcao_igual_a_qL2_8_vezes_a_largura():
    rpu = _rpu(2.0)
    env = er.extrair(_barras_x(), ["ELU1"], rpu, [(pl.contorno(rpu), 1.0, 0.0)], passo=0.5)
    assert env.s[0] == 0.0 and env.s[-1] == pytest.approx(L) and len(env.s) == 13
    meio, quarto = _na_estacao(env, 3.0), _na_estacao(env, 1.5)
    assert env.total[meio][0] == pytest.approx(45.0 * 2.0)            # qL²/8 × 2,0 m (no nó: média das 2 barras)
    assert env.total[quarto][0] == pytest.approx(33.75 * 2.0)
    assert env.por_metro_max()[meio] == pytest.approx(45.0)
    assert env.pico_por_metro_max()[meio] == pytest.approx(45.0) and env.pico_por_metro_min()[meio] == pytest.approx(45.0)
    assert env.total[0][0] == pytest.approx(0.0) and env.total[-1][0] == pytest.approx(0.0)


def test_rpu_que_pega_parte_das_faixas_tributarias():
    """RPU de 1,20 m centrada em y = 1,5 (0,9 a 2,1): faixas das barras y = 0,75 (0,5–1,0 → 0,1 m em comum),
    1,25 (0,5 m), 1,75 (0,5 m) e 2,25 (2,0–2,5 → 0,1 m). Fatores 1…6 nas barras: total no meio =
    45·(2·0,1 + 3·0,5 + 4·0,5 + 5·0,1) = 45·4,2 = 189 kN·m; picos por metro 45·2 = 90 e 45·5 = 225."""
    rpu = _rpu(1.2)
    env = er.extrair(_barras_x(fatores=[1, 2, 3, 4, 5, 6]), ["ELU1"], rpu, [(pl.contorno(rpu), 1.0, 0.0)], passo=0.5)
    meio = _na_estacao(env, 3.0)
    assert env.total[meio][0] == pytest.approx(189.0)
    assert env.por_metro_max()[meio] == pytest.approx(189.0 / 1.2)
    assert env.pico_max[meio][0] == pytest.approx(225.0) and env.pico_min[meio][0] == pytest.approx(90.0)


def test_rte_com_angulo_de_projecao_e_divisao():
    """RTE = retângulo 0–6 × 0–3 com 60 % para a RPU e ângulo de 30°; m_x = 12 e m_y = 20 kN·m/m constantes.
    Corte pelo meio da RPU (3; 1,5): m_n = 12·0,75 + 20·0,25 = 14 kN·m/m; comprimento 3/cos 30° = 3,4641 m;
    total = 0,6 · 14 · 3,4641 = 29,0985 kN·m."""
    rpu = _rpu(1.0)
    rte = pl.RegiaoTransferenciaEsforcos(contorno=[(0, 0), (6, 0), (6, 3), (0, 3)], angulo_projecao=30.0,
                                         divisao={rpu.id: 60.0})
    pav = type("Pav", (), {"rtes": [rte], "lajes": []})()
    regioes = er.regioes_da_rpu(pav, rpu)
    assert regioes == [(rte.contorno, 0.6, 30.0)]
    env = er.extrair(_barras_x(constante=12.0) + _barras_y(20.0), ["ELU1"], rpu, regioes, passo=0.5)
    meio = _na_estacao(env, 3.0)
    esperado = 0.6 * (12.0 * math.cos(math.radians(30)) ** 2 + 20.0 * math.sin(math.radians(30)) ** 2) \
        * 3.0 / math.cos(math.radians(30))
    assert esperado == pytest.approx(29.0985, abs=1e-4)
    assert env.total[meio][0] == pytest.approx(esperado, rel=1e-9)
    # sem RTE para ela, a RPU usa a própria faixa com 100 %
    outra = _rpu(1.0)
    assert er.regioes_da_rpu(pav, outra) == [(pl.contorno(outra), 1.0, 0.0)]


def test_envoltoria_entre_combinacoes():
    """Duas combinações (1,0·m e −0,5·m): máximo = a 1ª, mínimo = a 2ª, estação a estação."""
    campos = _barras_x()
    for c in campos:
        c.momentos = [[v[0], -0.5 * v[0]] for v in c.momentos]
    rpu = _rpu(2.0)
    env = er.extrair(campos, ["A", "B"], rpu, [(pl.contorno(rpu), 1.0, 0.0)], passo=0.5)
    meio = _na_estacao(env, 3.0)
    assert env.total_max()[meio] == pytest.approx(90.0) and env.total_min()[meio] == pytest.approx(-45.0)
    assert env.por_metro_min()[meio] == pytest.approx(-22.5)


@pytest.mark.propriedade
@settings(max_examples=60, deadline=None)
@given(y=st.floats(0.4, 2.6), largura=st.floats(0.1, 1.6), corte=st.floats(0.05, 0.95),
       x=st.floats(0.0, 6.0), fatores=st.lists(st.floats(-3.0, 3.0), min_size=6, max_size=6))
def test_propriedade_aditiva_na_largura(y, largura, corte, x, fatores):
    """A faixa [y − L/2, y + L/2] dividida em duas, lado a lado, soma o mesmo total em qualquer estação."""
    campos = _barras_x(fatores=fatores)
    inteira = _rpu(largura, y)
    la, lb = largura * corte, largura * (1 - corte)
    a = _rpu(la, y - largura / 2 + la / 2)
    b = _rpu(lb, y + largura / 2 - lb / 2)
    totais = []
    for r in (inteira, a, b):
        env = er.extrair(campos, ["c"], r, [(pl.contorno(r), 1.0, 0.0)], passo=0.5)
        i = _na_estacao(env, round(x * 2) / 2)
        totais.append(env.total[i][0])
    assert totais[0] == pytest.approx(totais[1] + totais[2], rel=1e-9, abs=1e-9)


def test_na_grelha_resolvida_igual_a_soma_das_barras():
    """Grelha real (duas lajes contínuas do teste de continuidade): RPU em x cobrindo toda a largura de uma faixa de
    barras; numa estação que coincide com uma estação das barras, o total é Σ m_i·b_i das barras em x que a faixa
    pega por inteiro, refeito aqui pela definição m = −Σ f·My/b (combinações de ELU) com o código de combinações."""
    from estructo.analitico import combinacoes as cm
    from estructo.lajes.esforcos import _direcao
    from estructo.vigas import processamento as vp
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    g = vp.resolver_grelha(proj, ed, ter.id)
    ids = {la.id for la in ter.lajes}
    snap = g.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id in ids
              and _direcao(b) == "x" and (b.largura_tributaria or 0) > 0]
    ys = sorted({round(cm.ponto_da_estacao(snap, cm.estacoes(snap, b.id)[0])[1], 6) for b in barras})
    # duas linhas de barras vizinhas, no meio do pavimento: a RPU cobre exatamente as duas faixas tributárias
    j = len(ys) // 2
    b0 = next(b for b in barras if round(cm.ponto_da_estacao(snap, cm.estacoes(snap, b.id)[0])[1], 6) == ys[j])
    larg = float(b0.largura_tributaria)
    y_meio = (ys[j] + ys[j + 1]) / 2
    assert ys[j + 1] - ys[j] == pytest.approx(larg)
    escolhida = [b for b in barras if round(cm.ponto_da_estacao(snap, cm.estacoes(snap, b.id)[0])[1], 6) == ys[j]]
    escolhida.sort(key=lambda b: cm.ponto_da_estacao(snap, cm.estacoes(snap, b.id)[0])[0])
    bm = escolhida[0]
    est = cm.estacoes(snap, bm.id)
    e = est[len(est) // 2]                                   # uma estação interna da 1ª barra
    xq = float(cm.ponto_da_estacao(snap, e)[0])
    x0 = float(cm.ponto_da_estacao(snap, est[0])[0])
    x_fim = max(float(cm.ponto_da_estacao(snap, cm.estacoes(snap, b.id)[-1])[0]) for b in escolhida)
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(x0, y_meio), (x_fim, y_meio)], largura=2 * larg)
    campos, nomes = er.campos_da_grelha(g, ids)
    env = er.extrair(campos, nomes, rpu, [(pl.contorno(rpu), 1.0, 0.0)], passo=(xq - x0) / 1.0)
    i = _na_estacao(env, xq - x0)
    assert env.s[i] == pytest.approx(xq - x0)
    elu = [c for c in g.combinacoes if c.finalidade == "ELU"]
    esperado = [0.0] * len(elu)
    for yb in (ys[j], ys[j + 1]):
        b = next(b for b in barras if round(cm.ponto_da_estacao(snap, cm.estacoes(snap, b.id)[0])[1], 6) == yb
                 and min(float(cm.ponto_da_estacao(snap, q)[0]) for q in cm.estacoes(snap, b.id)) <= xq
                 <= max(float(cm.ponto_da_estacao(snap, q)[0]) for q in cm.estacoes(snap, b.id)))
        eb = next(q for q in cm.estacoes(snap, b.id) if abs(float(cm.ponto_da_estacao(snap, q)[0]) - xq) < 1e-9)
        for k, c in enumerate(elu):
            my = sum(f * float(cm.esforcos_na_estacao(snap, g.resultados[caso], eb)[4]) for caso, f in c.parcelas)
            esperado[k] += -my                                # m·b = −Σ f·My
    assert any(abs(v) > 0.1 for v in esperado)                # caso com momento de fato
    assert env.total[i] == pytest.approx(esperado, rel=1e-9, abs=1e-9)


def _trechos(x0: float, x1: float, faixas, m: float, ao_contrario: bool = False) -> list[er.CampoBarra]:
    """Barras de x0 a x1 nas `faixas` (y, largura), com o momento por metro `m` constante."""
    a, b = (x1, x0) if ao_contrario else (x0, x1)
    return [er.CampoBarra((a, y), (b, y), w, [0.0, abs(x1 - x0)], [[m], [m]]) for y, w in faixas]


@pytest.mark.parametrize("depois, ao_contrario", [
    ([(-1.5, 1.0), (-0.5, 1.0), (1.0, 2.0)], False),                    # a largura e a linha mudam no nó
    ([(-1.0, 2.0), (1.0, 2.0)], False),
    ([(-1.5, 1.0), (-0.5, 1.0), (0.5, 1.0), (1.5, 1.0)], True),         # as mesmas faixas, barra lançada ao contrário
])
def test_corte_no_no_em_que_a_malha_muda_nao_soma_os_dois_lados(depois, ao_contrario):
    """Momento uniforme m = 10 kN·m/m numa faixa de 4 m: 10 × 4 = 40 kN·m em qualquer corte, também no que passa no nó em
    que a malha muda (x = 2). No corte do nó com 10 de um lado e 14 do outro, a média: 12 × 4 = 48 kN·m, pico 12."""
    regiao = [(0.0, -2.0), (4.0, -2.0), (4.0, 2.0), (0.0, 2.0)]
    antes = [(-1.5, 1.0), (-0.5, 1.0), (0.5, 1.0), (1.5, 1.0)]
    campos = _trechos(0.0, 2.0, antes, 10.0) + _trechos(2.0, 4.0, depois, 10.0, ao_contrario)
    for x in (1.9, 2.0, 2.1):
        for normal in ((1.0, 0.0), (-1.0, 0.0)):
            total, pmax, pmin = er.momento_no_corte(campos, (x, 0.0), normal, regiao, 1)
            assert total[0] == pytest.approx(40.0, rel=1e-9)
            assert (pmax[0], pmin[0]) == pytest.approx((10.0, 10.0), rel=1e-9)
    campos = _trechos(0.0, 2.0, antes, 10.0) + _trechos(2.0, 4.0, depois, 14.0, ao_contrario)
    total, pmax, pmin = er.momento_no_corte(campos, (2.0, 0.0), (1.0, 0.0), regiao, 1)
    assert total[0] == pytest.approx(48.0, rel=1e-9) and pmax[0] == pytest.approx(12.0) == pmin[0]


def test_corte_no_no_com_barras_so_de_um_lado():
    """Furo de 1 m depois do nó (só três das quatro faixas seguem): onde falta barra de um lado vale a do outro,
    10 × 4 = 40 kN·m."""
    regiao = [(0.0, -2.0), (4.0, -2.0), (4.0, 2.0), (0.0, 2.0)]
    faixas = [(-1.5, 1.0), (-0.5, 1.0), (0.5, 1.0), (1.5, 1.0)]
    campos = _trechos(0.0, 2.0, faixas, 10.0) + _trechos(2.0, 4.0, faixas[:3], 10.0)
    assert er.momento_no_corte(campos, (2.0, 0.0), (1.0, 0.0), regiao, 1)[0][0] == pytest.approx(40.0, rel=1e-9)
