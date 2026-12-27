"""D-2934 (VI.11f3): as linhas da nervurada bidirecional com furos fora do caso da moldura, como o TQS.

Oráculos: larguras e eixos de tira lidos no superelemento do Modelo VI da OBRA-7 (V22, FOR0010MSE.GRE), as linhas da L5 do FOR0003M.GRE
do EST-OP-LAJES (V25, os mesmos números do teste da D-2616) e uma laje pequena contada à mão.
"""
import math

import pytest

from estructo.lajes import particao_bi as pb
from tests.test_grelha_nervurada_bi_furo_d2616 import GRE, _grelha, _linhas

pytestmark = pytest.mark.usefixtures("malha_dos_furos_tambem_no_iv")
INF = math.inf


def _ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def test_larguras_e_eixos_do_superelemento_do_tqs():
    """Duas colunas de cubetas (41,655 a 42,125 e 42,275 a 42,745) e as bordas de três furos: as nove linhas x = c do TQS."""
    cubetas = [(41.655, 42.125, 0, 1), (42.275, 42.745, 0, 1)]
    furos = [_ret(41.912, 42.082, 2.05, 2.55), _ret(42.007, 42.457, 0.15, 1.0), _ret(42.382, 42.552, 2.05, 2.55)]
    tiras = pb.dividir((41.655, 42.745), cubetas, furos, "y", 0.15)
    do_tqs = [(41.783, .257), (41.960, .095), (42.045, .075), (42.104, .043), (42.200, .150), (42.328, .107), (42.420, .075),
              (42.505, .095), (42.649, .193)]
    assert [(t.eixo, t.b) for t in tiras] == [(pytest.approx(c, abs=1.01e-3), pytest.approx(b, abs=1e-3)) for c, b in do_tqs]
    assert [t.nervura for t in tiras] == [False] * 4 + [True] + [False] * 4          # só a nervura que nenhum furo toca continua T


@pytest.mark.parametrize("face, cubeta, do_tqs", [
    (25.935, 26.775, [(26.235, .60), (26.655, .24)]),                                # 0,84 m
    (25.585, 26.775, [(25.885, .60), (26.480, .59)]),                                # 1,19 m
    (54.485, 54.835, [(54.660, .35)]),
])
def test_faixa_larga_da_ponta_em_tiras_de_60(face, cubeta, do_tqs):
    tiras = pb.dividir((face, cubeta + 0.47), [(cubeta, cubeta + 0.47, 0, 1)], [], "y", 0.15)[:-1]
    assert [(t.eixo, t.b) for t in tiras] == [(pytest.approx(c, abs=1.5e-3), pytest.approx(b, abs=1e-3)) for c, b in do_tqs]


def test_a_l5_do_modelo_padrao_da_as_linhas_do_gre():
    """O caso da moldura é um caso da partição: furo 7,00 a 8,00 m, cubetas de 44,9 cm a cada 60,95 cm, 3 × 3 a menos, vigas de 15 cm
    nos eixos 5 e 10."""
    e, b = 0.6095, 0.6095 - 0.1605
    eixos = [7.5 + (i - 3) * e for i in range(7)]
    cubetas = [(x - b / 2, x + b / 2, y - b / 2, y + b / 2) for i, x in enumerate(eixos) for j, y in enumerate(eixos)
               if not (2 <= i <= 4 and 2 <= j <= 4)]
    furo = _ret(7, 8, 7, 8)
    tiras = pb.tiras({d: (5.075, 9.925) for d in "xy"}, {d: 0.1605 for d in "xy"}, cubetas, [furo], _ret(5, 10, 5, 10),
                     lambda p: None if all(5.075 < v < 9.925 for v in p) else "viga")
    for d in "xy":
        achado = {t.eixo: t for t in tiras[d] if t.trechos}
        assert len(achado) == len(GRE)
        for (c, t), (c_tqs, trechos) in zip(sorted(achado.items()), sorted(GRE.items())):
            assert c == pytest.approx(c_tqs, abs=1.5e-3)
            assert t.b == pytest.approx(float(trechos[0][2].split("x")[0]) / 100, abs=1.1e-3)
            assert t.nervura == trechos[0][2].endswith("T")
            pontas = [(5.0 if u == -INF else u, 10.0 if v == INF else v) for u, v in t.trechos]
            assert pontas == [(pytest.approx(u, abs=1.5e-3), pytest.approx(v, abs=1.5e-3)) for u, v, _s in trechos]


def _pequena(furos, outros=(), apoio=lambda p: None):
    """Laje de 2,63 × 2,63 m com 4 × 4 cubetas de 0,47 m, nervuras de 0,15 m e faixa de 0,15 m na borda; sem a cubeta (1, 1)."""
    ini = [0.15 + 0.62 * i for i in range(4)]
    cubetas = [(x, x + 0.47, y, y + 0.47) for i, x in enumerate(ini) for j, y in enumerate(ini) if (i, j) != (1, 1)]
    return pb.tiras({d: (0.0, 2.63) for d in "xy"}, {d: 0.15 for d in "xy"}, cubetas, furos, _ret(0, 2.63, 0, 2.63), apoio, outros)


def test_contada_a_mao_furo_encostado_na_nervura():
    """Furo de 0,77 a 1,00 × 0,77 a 1,24 m no vão da cubeta que falta. Cortes em x: 0; 0,15; 0,62; 0,77; 1,00; 1,24; 1,39; 1,86; 2,01;
    2,48; 2,63. A tira x de 1,00 a 1,24 corre ao lado do furo, do eixo da nervura y = 0,695 ao da y = 1,315 (0,62 m). A linha y = 1,005
    ficaria entre o furo e a cubeta da direita com 1,315 − 1,12 = 0,195 m: não existe."""
    tiras = _pequena([_ret(0.77, 1.00, 0.77, 1.24)])
    y = {t.eixo: t for t in tiras["y"]}
    assert sorted(y) == pytest.approx([0.075, 0.385, 0.695, 0.885, 1.12, 1.315, 1.625, 1.935, 2.245, 2.555])
    assert y[1.12].b == pytest.approx(0.24) and y[1.12].trechos == ((pytest.approx(0.695), pytest.approx(1.315)),)
    assert y[0.885].trechos == () and y[0.385].trechos == () and not y[1.12].nervura
    assert y[0.695].nervura and y[0.695].trechos == ((-INF, INF),)
    x = {t.eixo: t for t in tiras["x"]}
    assert x[1.005].trechos == ()


def test_furo_longe_divide_a_nervura_no_comprimento_todo():
    """Um furo de 0,70 a 1,00 m tira parte da nervura x de 0,62 a 0,77: duas tiras, de 8 e de 7 cm, sem a T."""
    tiras = _pequena([_ret(0.70, 1.00, 0.80, 1.24)])
    y = {t.eixo: t for t in tiras["y"]}
    assert (y[0.66].b, y[0.735].b) == (pytest.approx(0.08), pytest.approx(0.07))
    assert not y[0.66].nervura and y[0.66].trechos == ((-INF, INF),)
    assert [len(y[0.735].trechos), y[0.735].trechos[0][0], y[0.735].trechos[1][1]] == [2, -INF, INF]     # parada nos dois lados


def test_buraco_pelos_nos_interrompe_mas_nao_corta():
    tiras = _pequena([], [_ret(0.70, 1.00, 0.70, 1.30)])
    y = {t.eixo: t for t in tiras["y"]}
    assert 0.695 in y and y[0.695].nervura and 0.885 not in y                        # nenhum corte a mais
    assert y[1.005].b == pytest.approx(0.47)


def test_da_cubeta_a_viga_com_uma_tira_so_nao_tem_linha():
    """A faixa de 0,15 m junto da viga: a linha do meio da cubeta (x = 0,385) não começa nela; a nervura atravessa."""
    tiras = _pequena([], apoio=lambda p: "viga" if min(*p) < 0.0 or max(*p) > 2.63 else None)
    y = {t.eixo: t for t in tiras["y"]}
    assert y[0.385].trechos == () and y[0.075].trechos == ((-INF, INF),) and y[0.695].trechos == ((-INF, INF),)


def test_furo_todo_cercado_nao_encosta_na_laje():
    furo = _ret(1, 2, 1, 2)
    assert pb.furos_na_laje([furo], lambda p: True) == [furo]
    assert pb.furos_na_laje([furo[::-1]], lambda p: not (1 < p[0] < 2 and 1 < p[1] < 2)) == [furo[::-1]]
    assert pb.furos_na_laje([furo], lambda p: 0.98 < p[0] < 2.02 and 0.98 < p[1] < 2.02) == []      # fresta de 2 cm até a viga


FURO_NA_NERVURA = [(7.2, 7.0), (8.0, 7.0), (8.0, 8.0), (7.2, 8.0)]                    # a borda 7,20 dentro da nervura 7,115 a 7,275


def test_grelha_com_furo_que_corta_parte_da_nervura():
    """L5 com a borda do furo em 7,20: a nervura x = 7,195 vira duas tiras, de 7,115 a 7,20 e de 7,20 a 7,275, no comprimento todo."""
    linhas = _linhas(_grelha(furo=FURO_NA_NERVURA)[0])

    def linha(c):
        return next((v for (d, cc), v in linhas.items() if d == "y" and abs(cc - c) < 1.5e-3), None)
    assert linha(7.195) is None
    esquerda, direita = linha((7.115 + 7.2) / 2), linha((7.2 + 7.2755) / 2)
    for trechos, b in ((esquerda, 8.5), (direita, 7.55)):
        assert all(not s.endswith("T") and float(s.split("x")[0]) == pytest.approx(b, abs=0.06) for _a, _b, s in trechos)
    assert len(esquerda) == 1 and len(direita) == 2                                   # a da direita para no furo
    desligado = _linhas(_grelha(furo=FURO_NA_NERVURA, grelha_nervurada_bi_particao_furos=0.0)[0])
    assert any(d == "y" and abs(c - 7.195) < 1.5e-3 for d, c in desligado)


@pytest.mark.parametrize("caso", ["interrompe a faixa junto da viga", "entre a faixa e a nervura", "encosta na viga",
                                  "estreita a faixa junto da viga", "triangular", "em L"])
def test_aco_das_tiras_junto_da_viga(monkeypatch, caso):
    """O dimensionamento lê a faixa junto da viga e a nervura divididas pela borda do furo: cada tira em que cabe barra tem a dela, na
    largura e no comprimento dela, com ao menos o Md e o V da malha; a que é estreita demais passa os seus para a linha mais perto.
    Nenhuma barra entra no furo, e o aviso de caso sem conferência continua."""
    from estructo.lajes import trechos_uni as tu
    from tests import test_laje_nervurada_bi_furo_aco_d2616 as aco
    furo = [tuple(map(float, q)) for q in aco.CASOS[caso]]
    lp, trechos = aco._malha_e_barras(monkeypatch, furo)
    assert not lp.erro and aco._barras_no_furo(lp, furo) == []
    assert any("sem caso conferido (D-2616)" in a for a in lp.avisos)
    if caso in ("triangular", "em L"):                                 # a tira tem só a largura de concreto ao lado do contorno inclinado
        aco._conferir_que_nada_se_perde(lp, trechos)
        return
    finas = [t for t in trechos if t.b < tu.B_MINIMA]
    assert finas or caso == "encosta na viga"
    for t in trechos:
        if t in finas:
            continue
        meio = (t.u0 + t.u1) / 2
        dele = [n for n in lp.nervurada.nervuras[t.direcao] if abs(n.coord - t.coord) < 0.02
                and (n.pontas[0] or 0) - 0.05 < meio < (n.pontas[1] or 99) + 0.05]
        assert len(dele) == 1 and dele[0].faixa == pytest.approx(t.b, abs=1e-3), t
        n = dele[0]
        assert n.md >= t.md - 1e-6 and n.v >= t.v - 1e-6
        assert n.as_min == pytest.approx(0.0015 * n.faixa * 30 * 100, rel=1e-3)
        assert n.arranjo.area >= n.as_necessaria - 1e-9
    for t in finas:                                                    # a mais larga ao lado, na mesma altura da laje
        meio = (t.u0 + t.u1) / 2
        assert any(n.md >= t.md - 1e-6 and n.v >= t.v - 1e-6 for n in lp.nervurada.nervuras[t.direcao]
                   if abs(n.coord - t.coord) < 0.90 and (n.pontas[0] or 0) < meio < (n.pontas[1] or 99)), t


def _l5(monkeypatch, *furos):
    """(projeto, laje L5 dimensionada, trechos da malha dela) com os `furos` no lugar do furo do modelo."""
    from estructo.lajes import trechos_uni as tu
    from estructo.modelo import elementos as el
    from tests import test_laje_nervurada_bi_furo_aco_d2616 as aco
    lidos, original = {}, tu.ler

    def ler(proc, painel, *a):
        lidos[painel.nome] = original(proc, painel, *a)
        return original(proc, painel, *a)
    monkeypatch.setattr(tu, "ler", ler)
    monkeypatch.setattr(aco.op, "FURO_NERVURADA", (aco.op.FURO_NERVURADA[0], furos[0]))
    proj = aco.op.projeto_lajes()
    pav = proj.edificios[0].pavimentos[1]
    l5 = next(lj for lj in pav.lajes if lj.nome == "L5")
    pav.aberturas += [el.Abertura(f"F{i}", laje_id=l5.id, contorno=f) for i, f in enumerate(furos[1:])]
    return proj, aco._lajes(proj)["L5"], lidos.get("L5", [])


def test_furos_em_todas_as_nervuras_de_uma_direcao(monkeypatch):
    """Seis furos de 12 × 20 cm, um em cada nervura x = c: na direção y não resta T nenhuma, e cada nervura são duas tiras."""
    eixos = [7.5 + (i - 2.5) * 0.6095 for i in range(6)]
    _proj, lp, trechos = _l5(monkeypatch, *(_ret(c - 0.02, c + 0.10, 7.4, 7.6) for c in eixos))
    em_y = [t for t in trechos if t.direcao == "y"]
    assert em_y and not any(t.nervura for t in em_y)
    assert not lp.erro
    linhas = lp.nervurada.nervuras["y"]
    maior = max(em_y, key=lambda t: t.md)
    assert any(abs(n.coord - maior.coord) < 0.02 and n.md >= maior.md - 1e-6 for n in linhas)
    for c in eixos:                                                    # da face da nervura ao furo: 8,025 − 2 = 6,0 cm, a tira inteira
        n = next(n for n in linhas if abs(n.coord - (c - 0.02 - 0.0301)) < 0.003)
        assert n.faixa == pytest.approx(0.0603, abs=1e-3) and n.pontas == (None, None)
    assert sum(n.md for n in linhas) >= 0.99 * sum(max(t.md for t in em_y if t.coord == c) for c in {t.coord for t in em_y})


def test_furo_que_toma_a_laje_toda_fica_com_o_aviso_de_antes():
    from estructo.analitico import grelha as gr
    from tests.test_grelha_nervurada_bi_furo_d2616 import projeto_lajes
    proj = projeto_lajes()
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    next(x for x in pav.lajes if x.nome == "L5").furos = [_ret(5, 10, 5, 10)]
    assert "K3-LAJE-SEM-BARRA" in {d.codigo for d in gr.gerar(proj, ed, pav.id).diagnosticos}


@pytest.mark.parametrize("tipo, linhas", [("viga", ()), ("viga fina", ((-INF, 0.075), (2.555, INF)))])
def test_a_faixa_que_cruza_uma_tira_so_chega_na_viga_fina(tipo, linhas):
    """Lido no TQS V22 (OBRA-7): da cubeta à viga de 15 ou 20 cm a faixa maciça de 47 cm existe; à de 25 ou 35 cm, não."""
    def apoio(p):
        return tipo if min(*p) < 0.0 or max(*p) > 2.63 else None
    y = {t.eixo: t for t in _pequena([], apoio=apoio)["y"]}
    assert y[2.245].trechos == linhas


@pytest.mark.parametrize("tipo, faixa", [("viga", ()), ("viga fina", ((0.695, 0.80),))])
def test_a_linha_segue_ate_a_viga_na_borda_do_furo(tipo, faixa):
    """Viga de x = 0,80 a 0,95 com um furo que começa dentro dela (0,88) e não encosta na laje, como a V818 da OBRA-7 junto do poço. A
    última tira livre é a nervura de 0,62 a 0,77 (eixo 0,695), que acaba antes da viga: a nervura x segue até a face da viga, 0,80, e não
    para no eixo. A faixa maciça do meio da cubeta (y = 0,385), só com essa tira no caminho, chega na viga fina e não na outra."""
    furo = _ret(0.88, 1.24, 0.0, 2.01)
    cubetas = [(0.15, 0.62, y, y + 0.47) for y in (0.15, 0.77, 1.39)] + [(0.77, 1.24, 1.39, 1.86)]      # a da 2ª coluna marca as fileiras
    x = {t.eixo: t for t in pb.tiras({"y": (0.0, 2.01), "x": (0.0, 2.01)}, {d: 0.15 for d in "xy"}, cubetas, [], _ret(0, 2.01, 0, 2.01),
                                     lambda p: tipo if 0.80 <= p[0] <= 0.95 else None, [furo])["x"]}
    assert x[0.695].nervura and x[0.695].trechos[0] == (-INF, pytest.approx(0.80, abs=0.011))
    juntas = [t for t in x[0.385].trechos if t[1] > 0.62 and t[0] < 0.80]
    assert juntas == [(a, pytest.approx(b, abs=0.011)) for a, b in faixa]


@pytest.mark.parametrize("largura, no_trecho, chega", [(0.20, False, True), (0.25, False, False), (0.25, True, False)])
def test_largura_da_viga_na_grelha(monkeypatch, largura, no_trecho, chega):
    """A L5 do modelo tem vigas de 15 cm. Com a do lado x = 5 em 20 cm, as linhas x do meio das cubetas (y = 5,671) seguem chegando
    nela; em 25 cm, da viga ou só do trecho dela, não chegam mais. No outro lado, de 15 cm, nada muda."""
    from tests import test_grelha_nervurada_bi_furo_d2616 as furo

    original = furo.projeto_lajes

    def projeto():
        proj = original()
        alteradas = [v for v in proj.edificios[0].pavimentos[1].vigas if all(abs(p[0] - 5.0) < 0.01 for p in v.pontos)]
        assert alteradas
        for v in alteradas:
            if no_trecho:
                v.secoes_trecho = [{"trecho": i, "b": largura, "h": v.h} for i in range(len(v.pontos) - 1)]
            else:
                v.b = largura
        return proj
    monkeypatch.setattr(furo, "projeto_lajes", projeto)
    trechos = next(v for (d, c), v in _linhas(_grelha(furo=FURO_NA_NERVURA)[0]).items() if d == "x" and abs(c - 5.671) < 1.5e-3)
    assert [t[0] < 5.2 for t in trechos] == ([True, False] if chega else [False]) and trechos[-1][1] > 9.9


@pytest.mark.parametrize("poco", [True, False])
def test_a_linha_nao_corre_dentro_da_viga_do_poco(poco):
    """Lido no TQS V22 (OBRA-7, V610): a viga x de 20 cm (y = 0,93 a 1,13) sai de um pilar que acaba em x = 0,40, com o poço em cima dela, e
    o eixo da tira de 0,77 a 1,24 (1,005) cai dentro da viga. Não há linha da laje ao longo dela; à esquerda a mesma tira segue até o
    pilar. Só com um furo encostado (V611), a linha existe."""
    cubetas = [(x, x + 0.47, y, y + 0.47) for x in (-1.40, 0.77, 1.39, 2.01) for y in (0.30, 1.24)]

    def apoio(p):
        return "pilar" if 0.0 <= p[0] <= 0.40 and 0.80 <= p[1] <= 1.20 else "viga" if 0.0 <= p[0] <= 3.0 and 0.93 <= p[1] <= 1.13 else None
    x = {t.eixo: t for t in pb.tiras({"y": (-1.55, 2.63), "x": (0.0, 2.01)}, {d: 0.15 for d in "xy"}, cubetas, [],
                                     _ret(-1.55, 2.63, 0, 2.01), apoio, [_ret(0.40, 2.63, 1.13, 2.01)],
                                     lambda p: poco and p[1] > 1.13)["x"]}
    assert x[1.005].trechos == ((-INF, pytest.approx(0.0, abs=0.011)) if poco else (-INF, INF),)
