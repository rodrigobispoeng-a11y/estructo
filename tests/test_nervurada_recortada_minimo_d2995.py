"""D-2995 (VI.11h3): na nervurada, cada faixa ou célula maciça leva ao menos p·b/2, mesmo que o total passe de 1,01·p·A.

Oráculo: a rodada do TQS da sonda `tools/sonda_nervurada_recortada_tqs.py` (doze nervuradas de 8 × 8 m entre eixos, em
retângulo, L, U e T; 0,10 tf/m² de permanente e 0,30 de acidental). As cargas lançadas do GREFOR.LST (tf, 2 casas) e as da
barra no FOR0003M.GRE (tf/m, 3 casas). Conta à mão, L3 (canto de 4 × 4 m), faixa de borda b = 0,3483 m com 8 m:
cruzam a outra faixa de borda (0,3483) e uma célula (0,449), Σ/(2L) = 0,797/16 = 0,0498;
q = 0,30 · 0,3483/2 · (1 − 0,0498) = 0,0496 tf/m (0,050 no TQS); o resto do total daria 0,038.
"""
import math
from collections import defaultdict

import pytest

from estructo.modelo import Criterio
from tools.sonda_nervurada_recortada_tqs import projeto

TF = 9.80665
# laje: acidental lançada pelo TQS (tf). O mínimo governa em L3, L7, L11 e L12; nas outras vale 1,01·p·A
TQS = {"L1": 18.67, "L2": 17.46, "L3": 14.25, "L4": 16.25, "L5": 17.37, "L6": 16.07, "L7": 13.96, "L8": 16.07, "L9": 17.46,
       "L10": 18.67, "L11": 14.06, "L12": 14.08}
COM_MINIMO = {"L3", "L7", "L11", "L12"}


def _rodar(valor=None):
    from estructo.vigas import processamento as vp
    proj = projeto()
    ed = proj.edificios[0]
    if valor is not None:
        proj.criterios.append(Criterio("grelha_resto_nervurada_minimo_tqs", valor, "edifício", ed.id))
    pav = ed.pavimentos[1]
    snap = vp.grelha_carregada(proj, ed, pav.id)
    nos, barras = {n.id: n for n in snap.nos}, {b.id: b for b in snap.barras}
    nome = {x.id: x.nome for x in pav.lajes}
    total, linhas = defaultdict(float), []
    for c in snap.cargas:
        b = barras[c.barra_id]
        if b.tipo != "grelha_laje" or c.caso != "Variável":
            continue
        a, d, q = nos[b.no_i], nos[b.no_j], -c.q[2] / TF
        total[nome[c.origem[0].elemento_id]] += q * math.dist((a.x, a.y), (d.x, d.y))
        linhas.append(((a.x, a.y), (d.x, d.y), q))
    return total, linhas


@pytest.fixture(scope="module")
def como_o_tqs():
    return _rodar()


@pytest.mark.parametrize("laje", sorted(TQS))
def test_carga_lancada_igual_ao_grefor(como_o_tqs, laje):
    assert como_o_tqs[0][laje] == pytest.approx(TQS[laje], rel=0.006)


def _q(linhas, x, y):
    """A carga da barra horizontal que passa em (x, y)."""
    (q,) = {round(q, 4) for a, d, q in linhas if abs(a[1] - d[1]) < 1e-3 and abs(a[1] - y) < 2e-3
            and min(a[0], d[0]) < x < max(a[0], d[0])}
    return q


# (barra da L3 e da L7 em x, y da sonda, carga no .GRE)
@pytest.mark.parametrize("x, y, q", [(22.0, 0.249, 0.050), (22.0, 7.751, 0.047), (23.6, 5.524, 0.043), (25.0, 3.695, 0.042),
                                     (22.0, 10.249, 0.050), (25.0, 11.867, 0.042), (23.6, 13.695, 0.043)])
def test_faixa_e_celula_iguais_ao_gre(como_o_tqs, x, y, q):
    assert _q(como_o_tqs[1], x, y) == pytest.approx(q, abs=0.0008)


def test_sem_o_criterio_volta_ao_resto():
    total, _ = _rodar(False)
    for laje in COM_MINIMO:
        assert total[laje] < TQS[laje] * 0.985
    for laje in set(TQS) - COM_MINIMO:
        assert total[laje] == pytest.approx(TQS[laje], rel=0.006)


@pytest.mark.parametrize("w, bw, larguras", [           # larguras lidas nos FOR*M.GRE do TQS (duas obras, D-2995)
    (0.7523, 0.14, [0.56, 0.1923]), (1.205, 0.14, [0.56, 0.56, 0.085]), (1.1228, 0.14, [0.56, 0.5628]),
    (0.4175, 0.14, [0.4175]), (0.599, 0.14, [0.599]), (1.2159, 0.15, [0.60, 0.6159]), (0.77, 0.15, [0.60, 0.17]),
    (0.66, 0.15, [0.66]), (1.19, 0.15, [0.60, 0.59])])
def test_larguras_da_faixa_larga(w, bw, larguras):
    from estructo.analitico.grelha import _barras_da_faixa_larga
    barras = _barras_da_faixa_larga(w, bw)
    assert [b for _c, b in barras] == pytest.approx(larguras, abs=1e-9)
    x = 0.0
    for c, b in barras:                                 # encostadas, a partir da face
        assert c == pytest.approx(x + b / 2, abs=1e-9)
        x += b


def _grelha_l1(tirar, **criterios):
    """A L1 da sonda sozinha, sem os vazios que `tirar(x, y)` aponta."""
    from estructo.vigas import processamento as vp
    proj = projeto()
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    pav.lajes = pav.lajes[:1]
    pav.vigas = pav.vigas[:4]
    ed.pilares = ed.pilares[:4]
    n = pav.lajes[0].nervura
    n.vazios = [v for v in n.vazios if not tirar(*v.centro)]
    for chave, valor in criterios.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return vp.grelha_carregada(proj, ed, pav.id), n


def _linhas_x(snap):
    """y → (forma da seção, largura) das barras de laje horizontais."""
    nos, secoes = {n.id: n for n in snap.nos}, {s.id: s for s in snap.secoes}
    saida = {}
    for b in snap.barras:
        a, d = nos[b.no_i], nos[b.no_j]
        if b.tipo == "grelha_laje" and abs(a.y - d.y) < 1e-6:
            s = secoes[b.secao_id]
            saida.setdefault(round(a.y, 3), set()).add((s.forma, round(dict(s.dimensoes).get("b", 0.0), 3)))
    return saida


def test_faixa_larga_sem_nervuras():
    """À mão: sem as duas fileiras de baixo, a 1ª cubeta fica em y = 0,6478 + 2·0,6095 = 1,8668 e, na largura média
    (0,449), começa em 1,6423. Da face da viga, 0,075, são 1,5673 m: 2 × 0,642 (4 · 0,1605) + 0,2833; centros em 0,396,
    1,038 e 1,5007, e a 1ª nervura entre a 1ª e a 2ª fileiras, em 1,8668 + 0,30475 = 2,1715."""
    snap, n = _grelha_l1(lambda x, y: y < 1.5)
    y0 = min(v.centro[1] for v in n.vazios)
    w = y0 - 0.449 / 2 - 0.075
    linhas = _linhas_x(snap)
    baixo = {y: v for y, v in linhas.items() if y < y0}
    assert sorted(baixo) == pytest.approx([0.075 + 0.321, 0.075 + 0.963, 0.075 + 1.284 + (w - 1.284) / 2], abs=1e-3)
    assert [next(iter(v)) for _y, v in sorted(baixo.items())] == [
        ("Retangular", 0.642), ("Retangular", 0.642), ("Retangular", pytest.approx(w - 1.284, abs=1e-3))]
    assert min(y for y, v in linhas.items() if any(f == "T_nervura" for f, _b in v)) == pytest.approx(y0 + 0.30475, abs=1e-3)


def test_sem_o_criterio_a_faixa_larga_tem_nervuras():
    snap, n = _grelha_l1(lambda x, y: y < 1.5, grelha_nervurada_faixa_larga_tqs=False)
    y0 = min(v.centro[1] for v in n.vazios)
    assert any(f == "T_nervura" for y, v in _linhas_x(snap).items() if y < y0 - 0.31 for f, _b in v)


def _com_pilar(**criterios):
    """A L1 com um pilar de 10 × 10 cm sobre a 6ª nervura horizontal, a um quarto de intereixo de uma nervura vertical."""
    from estructo.modelo.elementos import Pilar, sincronizar_lances
    from estructo.vigas import processamento as vp
    proj = projeto()
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    pav.lajes, pav.vigas, ed.pilares = pav.lajes[:1], pav.vigas[:4], ed.pilares[:4]
    n = pav.lajes[0].nervura
    xs, ys = sorted({round(v.centro[0], 6) for v in n.vazios}), sorted({round(v.centro[1], 6) for v in n.vazios})
    x, y = xs[5] + 0.6095 / 4, ys[5] + 0.6095 / 2
    n.vazios = [v for v in n.vazios if abs(v.centro[0] - xs[5]) > 0.1 or abs(v.centro[1] - y) > 0.4]
    p = Pilar("P9", x=x, y=y, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=pav.id)
    p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
    sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b = lc.h = 0.10
    ed.pilares.append(p)
    for chave, valor in criterios.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    snap = vp.grelha_carregada(proj, ed, pav.id)
    nos = {k.id: k for k in snap.nos}
    verticais = {round(nos[b.no_i].x, 3) for b in snap.barras if b.tipo == "grelha_laje"
                 and abs(nos[b.no_i].x - nos[b.no_j].x) < 1e-6}
    return round(x, 3), verticais


def test_pilar_cruzado_por_uma_nervura_nao_ganha_outra_linha():
    x, verticais = _com_pilar()
    assert not any(abs(v - x) < 0.02 for v in verticais)
    x, verticais = _com_pilar(grelha_nervurada_linha_pilar_tqs=False)
    assert any(abs(v - x) < 0.02 for v in verticais)


@pytest.mark.parametrize("sinal", [1, -1])
def test_minimo_vale_nos_dois_sinais(sinal):
    """À mão: Σ b·L = 5 m² e p = 2,0: mínimo 2,0 · 5/2 = 5,0; a carga para cima (negativa) é o espelho."""
    from estructo.analitico import cargas
    proj = projeto()
    ed = proj.edificios[0]
    laje = ed.pavimentos[1].lajes[2]
    for resto, esperado in ((3.0, 5.0), (7.0, 7.0)):
        assert cargas._resto_com_minimo(proj, ed, laje, sinal * resto, sinal * 2.0, 5.0) == pytest.approx(sinal * esperado)


def test_as_por_metro_da_faixa_mais_larga_que_o_intereixo():
    """À mão, intereixo 0,60: 1,20 cm² em 0,72 m dão 1,667 cm²/m, menos que 1,10 cm² em 0,60 m (1,833)."""
    from types import SimpleNamespace as N

    from estructo.lajes.nervurada import as_das_nervuras_por_metro
    cruzam = [N(arranjo=N(area=1.20), largura=0.72), N(arranjo=N(area=1.10), largura=0.60)]
    assert as_das_nervuras_por_metro(cruzam, 0.60) == pytest.approx(1.20 / 0.72)
    assert as_das_nervuras_por_metro([], 0.60) == 0.0
