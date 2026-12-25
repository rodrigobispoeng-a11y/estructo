"""VI.11b2c11 (25/12/2026): três causas das diferenças das RPUs da OBRA-7 para o TQS V26, na grelha do pavimento.

D-2660, apoio no pilar declarado com a viga a centímetros da face. Conta à mão: pilar 0,20 × 0,40 com centro em (cx; cy) e
viga de 0,20 em y = 0; face do pilar a 0,03 m da face da viga → cy = 0,10 + 0,03 + 0,20 = 0,33. A projeção do centro no
eixo é (cx; 0): é ali que o apoio fica (no FOR0004M.GRE do TQS, os nós 2444 e 2215 do 04-TÉRREO).
D-2661, passo dos vazios. Vazios a cada 0,62 m com fôrma de 0,61: o vazio mais longe, a 39 passos, fica a 39 × 0,01 =
0,39 m de onde a malha de 0,61 o espera; com 0,62 toda linha corre no meio entre dois vazios vizinhos.
D-2662, RPU sobre viga protendida: m = M/bw, e o total da faixa que cobre só a viga é M.
"""
import pytest

from estructo.analitico import combinacoes as cm
from estructo.lajes import esforcos_rpu as er
from estructo.modelo import elementos as el
from estructo.modelo import protensao_lajes as pl
from estructo.modelo.formas_nervura import FormaNervura, passo_dos_vazios
from estructo.vigas import processamento as vp
from test_fatia_laje_continuidade import caso_duas
from test_grelha_pavimento import _caso, _de_tipo, _direcao, _gerar, _pilar, _pontos


# ---------------------------------------------------------------- D-2660
def _viga_junto_do_pilar(folga: float, declarado: bool, bw: float = 0.20):
    proj, ed, cob, _laje = _caso(plastifica=False)
    fund = ed.pavimentos[0]
    y = -(bw / 2 + folga + 0.20)
    _pilar(ed, "P9", 1.7, y, fund, fund)
    p = ed.pilares[-1]
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    v1.b = bw
    if declarado:
        v1.apoios = [ed.pilares[0].id, p.id, ed.pilares[1].id]
    return proj, ed, cob, p


def _apoios_de(s, pilar):
    return [(s.no(v.no).x, s.no(v.no).y) for v in s.vinculos if v.origem[0].elemento_id == pilar.id]


def test_viga_a_3_cm_do_pilar_declarado_apoia_na_projecao_do_centro():
    proj, ed, cob, p = _viga_junto_do_pilar(0.03, True)
    assert p.y == pytest.approx(-0.33)                        # 0,10 de meia viga + 0,03 de folga + 0,20 de meio pilar
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    apoios = _apoios_de(s, p)
    assert len(apoios) == 1
    assert apoios[0] == pytest.approx((1.7, 0.0), abs=1e-6)


def test_sem_declarar_o_pilar_a_viga_passa_solta():
    proj, ed, cob, p = _viga_junto_do_pilar(0.03, False)
    assert _apoios_de(_gerar(proj, ed, cob), p) == []


# ---------------------------------------------------------------- D-2661
def test_passo_dos_vazios_vale_o_lancado():
    centros = [(1.0 + 0.62 * i, 2.0 + 0.61 * j) for i in range(10) for j in range(6)]
    assert passo_dos_vazios(centros, 0, 0.61) == pytest.approx(0.62)
    assert passo_dos_vazios(centros, 1, 0.61) == pytest.approx(0.61)


@pytest.mark.parametrize("xs", [
    [1.0],                                     # sem vizinho
    [1.0, 1.70, 2.40, 3.10],                   # 0,70: mais de 10 % da fôrma, não é a modulação
    [1.0, 1.62, 2.22, 2.80, 3.43, 4.02],       # irregular: nenhum passo com metade dos vizinhos
    [1.0, 3.0, 5.0],                           # vazios separados por faixa maciça
])
def test_passo_dos_vazios_fora_da_modulacao_fica_o_da_forma(xs):
    assert passo_dos_vazios([(x, 1.0) for x in xs], 0, 0.61) == 0.61


def _nervurada_longa(passo: float, n: int = 40):
    """Laje de n × 3 vazios de 0,47 a cada `passo` em x e 0,61 em y, fôrma de 0,61, faixa maciça de 0,30 na borda."""
    proj, ed, cob, laje = _caso(plastifica=False)
    bx, by = 0.60 + n * passo, 0.60 + 3 * 0.61
    cantos = [(0.0, 0.0), (bx, 0.0), (bx, by), (0.0, by)]
    for p, (x, y) in zip(ed.pilares, cantos):
        p.x, p.y = x, y
    for v, (i, j) in zip(cob.vigas, ((0, 1), (3, 2), (0, 3), (1, 2))):
        v.pontos = [cantos[i], cantos[j]]
    laje.tipo, laje.contorno, laje.espessura = "Nervurada", cantos, 0.26
    forma = FormaNervura("C61", "Teste", "bidirecional", 0.21, 0.61, 0.485, 0.435, 0.61, 0.485, 0.435)
    xs = [0.30 + passo * (i + 0.5) for i in range(n)]
    vazios = [el.VazioLaje((x, 0.30 + 0.61 * (j + 0.5))) for x in xs for j in range(3)]
    laje.nervura = el.NervuraLaje(forma, 0.05, 0.0, 0.0, vazios)
    return proj, ed, cob, xs


def test_linhas_correm_entre_os_vazios_ate_o_fim_da_laje():
    proj, ed, cob, xs = _nervurada_longa(0.62)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    linhas = sorted({_pontos(s, b)[0][0] for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y"})
    meios = [(a + b) / 2 for a, b in zip(xs, xs[1:])]
    for m in meios:                                          # uma linha no eixo de cada nervura
        assert min(abs(x - m) for x in linhas) < 1e-3
    dentro = [x for x in linhas if any(abs(x - c) < 0.435 / 2 for c in xs)]
    assert dentro == []                                      # nenhuma sobre um vazio (com 0,61 eram várias)


# ---------------------------------------------------------------- D-2662
def test_rpu_sobre_viga_protendida_tira_o_momento_da_viga():
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    viga = next(v for v in ter.vigas if v.nome == "V4")       # a do meio, em y, de 12 m e bw = 0,20
    x = viga.pontos[0][0]
    g = vp.resolver_grelha(proj, ed, ter.id)
    ids = [la.id for la in ter.lajes]
    # a estação interna de barra da viga mais perto do meio do vão, onde a RPU é cortada
    snap = g.snapshot
    estacoes = [(abs(y - 6.0), y, e) for b in snap.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == viga.id
                for e in cm.estacoes(snap, b.id)[1:-1] for y in [float(cm.ponto_da_estacao(snap, e)[1])]]
    _d, y_corte, e = min(estacoes, key=lambda q: q[:2])
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(x, 0.0), (x, 2 * y_corte)], largura=0.20)     # o corte fica no meio da RPU
    regioes = [(pl.contorno(rpu), 1.0, 0.0)]

    def extrair():
        campos, nomes = er.campos_da_grelha(g, ids, vigas=er.vigas_protendidas(ter))
        return er.extrair(campos, nomes, rpu, regioes, passo=y_corte)

    assert er.vigas_protendidas(ter) == {}
    armada = extrair()
    viga.protensao = el.PROTENSAO_VIGA[1]
    assert er.vigas_protendidas(ter) == {str(viga.id): 0.20}
    env = extrair()
    i = min(range(len(env.s)), key=lambda k: abs(env.s[k] - y_corte))
    assert env.s[i] == pytest.approx(y_corte)
    # oráculo: o momento da própria barra da viga na mesma estação, com o sinal do M positivo embaixo
    elu = [c for c in g.combinacoes if c.finalidade == "ELU"]
    esperado = [-sum(f * float(cm.esforcos_na_estacao(snap, g.resultados[c0], e)[4]) for c0, f in c.parcelas) for c in elu]
    assert max(esperado) > 50.0
    # a mais, só a faixa de laje sobre a viga, que já entrava com a viga armada
    assert [a - b for a, b in zip(env.total[i], armada.total[i])] == pytest.approx(esperado, rel=1e-6)
    assert max(abs(v) for v in armada.total[i]) < 0.01 * max(esperado)      # a viga armada não entra


# ---------------------------------------------------------------- D-2666 (regra juntada à D-2995: 4·bw, bw médio 0,15)
@pytest.mark.parametrize("w, larguras", [       # medidos no FOR####M.GRE do TQS da OBRA-7 (fôrma de 0,61)
    (0.59, [0.59]), (0.66, [0.66]), (0.70, [0.60, 0.10]), (0.92, [0.60, 0.32]), (0.96, [0.60, 0.36]),
    (1.22, [0.60, 0.62]), (1.78, [0.60, 0.60, 0.58])])
def test_tiras_da_faixa_macica_de_borda(w, larguras):
    from estructo.analitico import grelha
    assert [b for _c, b in grelha._barras_da_faixa_larga(w, 0.15)] == pytest.approx(larguras)


def test_faixa_macica_larga_na_grelha():
    """Tirando as duas primeiras colunas de vazios de 0,62, o primeiro vazio médio (0,47 de largura; o corte da fôrma) fica em x = 0,30 +
    2,5·0,62 = 1,85 → face do vazio em 1,85 − 0,23 = 1,62 (largura média da fôrma 0,46). Face da viga em 0,10: w = 1,52 = 0,60 +
    0,60 + 0,32 → linhas em x = 0,40; 1,00; 1,46, todas retangulares com a altura da laje."""
    proj, ed, cob, xs = _nervurada_longa(0.62, 12)
    nerv = cob.lajes[0].nervura
    nerv.vazios = [v for v in nerv.vazios if v.centro[0] > xs[1] + 0.1]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    secoes = {x.id: x for x in s.secoes}
    na_faixa = {}
    for b in _de_tipo(s, "grelha_laje"):
        x = _pontos(s, b)[0][0]
        if _direcao(s, b) == "y" and 0.05 < x < 1.61:
            sec = secoes[b.secao_id]
            assert sec.forma == "Retangular"
            na_faixa.setdefault(x, dict(sec.dimensoes)["b"])
    assert sorted(na_faixa) == pytest.approx([0.40, 1.00, 1.46], abs=2e-3)
    assert [na_faixa[x] for x in sorted(na_faixa)] == pytest.approx([0.60, 0.60, 0.32], abs=2e-3)


# ---------------------------------------------------------------- D-2667
def test_pico_da_rte_fica_por_metro_da_rpu():
    """RTE de 3 m com três faixas de 1 m (m = 10, 20 e 60 kN·m/m) e RPU de 1 m, 100 % da RTE. Total = 90 kN·m → médio de 90 por
    metro de RPU. O pico da laje, 60 por metro de laje, vale 60 × 3/1 = 180 por metro de RPU, na mesma base da força P/b
    e da seção (3 m de laje ÷ 1 m); antes ficava em 60, abaixo do médio. Com metade da RTE para a RPU: 45 e 90."""
    from estructo.lajes.elevacao_rpu import momentos_de_projeto
    campos = [er.CampoBarra((0.0, y), (8.0, y), 1.0, [0.0, 8.0], [[m], [m]]) for y, m in ((-1.0, 10.0), (0.0, 20.0), (1.0, 60.0))]
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=1.0)
    rte = [(0.0, -1.5), (8.0, -1.5), (8.0, 1.5), (0.0, 1.5)]
    for fracao in (1.0, 0.5):
        env = er.extrair(campos, ["C"], rpu, [(rte, fracao, 0.0)], passo=2.0)
        assert env.por_metro_max()[2] == pytest.approx(90.0 * fracao)
        assert env.pico_por_metro_max()[2] == pytest.approx(180.0 * fracao)
        assert env.pico_por_metro_min()[2] == pytest.approx(30.0 * fracao)
        assert momentos_de_projeto(env.por_metro_max(), env.pico_por_metro_max(), env.pico_por_metro_min())[2] == \
            pytest.approx(180.0 * fracao)
    # sem RTE, a própria faixa: o pico não muda
    env = er.extrair(campos, ["C"], rpu, [(pl.contorno(rpu), 1.0, 0.0)], passo=2.0)
    assert (env.pico_por_metro_max()[2], env.por_metro_max()[2]) == pytest.approx((20.0, 20.0))
