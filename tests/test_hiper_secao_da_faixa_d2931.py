"""D-2931: o P·e da RPU reparte-se, em cada seção e em cada piso, entre as barras que a seção corta (como o TQS).

Laje nervurada com maciço junto do apoio: as linhas do maciço param no vão e as das nervuras seguem. Lido do «ENGAST» do
caso 5 do FOR0014MSE.GRE da OBRA-7 (só leitura): a soma nas barras da faixa dá o P·e inteiro em toda seção, e cada barra
leva a parte da inércia b·h³/12 dela, a nervura só com a alma.

Oráculo à mão: barras de h = 0,22, então as partes são as das larguras. Maciço 0,45 e nervura de alma 0,15.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl

H3 = 0.22 ** 3 / 12.0
SECOES = (
    NS(id="MACICO", forma="Retangular", iy=0.45 * H3, dimensoes=(("b", 0.45), ("h", 0.22))),
    NS(id="NERVURA", forma="T_nervura", iy=1.1e-4,
       dimensoes=(("largura", 0.61), ("bw_inferior", 0.125), ("bw_superior", 0.175), ("h", 0.22), ("capa", 0.07))),
    NS(id="VIGA", forma="Retangular", iy=0.60 * H3, dimensoes=(("b", 0.60), ("h", 0.22))),
)


def _repartir(barras, largura=2.0):
    """`barras`: (id, x0, x1, y, z, seção, tipo). RPU de x = 0 a 10 m no eixo y = 0, m1 = −10 kN·m/m."""
    nos, bs = {}, []
    for i, x0, x1, y, z, sec, tipo in barras:
        for x in (x0, x1):
            nos[f"{x}|{y}|{z}"] = NS(id=f"{x}|{y}|{z}", x=x, y=y, z=z)
        bs.append(NS(id=i, tipo=tipo, no_i=f"{x0}|{y}|{z}", no_j=f"{x1}|{y}|{z}", offset_i=None, offset_j=None, secao_id=sec,
                     largura_tributaria=0.3, origem=(NS(elemento_id="V" if sec == "VIGA" else "LAJE", ocorrencia=int(z > 1.0)),)))
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (10.0, 0.0)], largura=largura, hiperestatico_calculado=True)
    r.hiperestatico = {"s": [0.0, 10.0], "m1": [-10.0, -10.0], "por_inercia": True}
    acumulado = {}
    hp._repartir_pela_inercia(NS(barras=bs, nos=list(nos.values()), offsets=(), secoes=SECOES), [r], "m1", {"LAJE"}, {"V"},
                              nos, {}, acumulado)
    return {k: (v[0], v[1]) for k, v in acumulado.items()}


def _piso(z, rotulo=""):
    laje = "grelha_laje"
    return [(f"n1{rotulo}", 1.0, 2.0, -0.6, z, "NERVURA", laje), (f"n2{rotulo}", 2.0, 3.0, -0.6, z, "NERVURA", laje),
            (f"m1{rotulo}", 1.0, 2.0, 0.0, z, "MACICO", laje),                     # o maciço para em x = 2
            (f"p1{rotulo}", 1.0, 2.0, 0.6, z, "NERVURA", laje), (f"p2{rotulo}", 2.0, 3.0, 0.6, z, "NERVURA", laje)]


def test_no_vao_o_pe_inteiro_e_das_nervuras():
    m = _repartir(_piso(0.0))
    pe = -10.0 * 2.0
    for k, parte in {"n1": 0.2, "m1": 0.6, "p1": 0.2, "n2": 0.5, "p2": 0.5}.items():     # 0,15/0,75; 0,45/0,75; 0,15/0,30
        assert m[k] == pytest.approx((pe * parte, pe * parte), rel=1e-9)


def test_pisos_iguais_no_mesmo_portico_nao_se_somam():
    um, dois = _repartir(_piso(0.0)), _repartir(_piso(0.0) + _piso(3.0, "b"))
    for k, v in um.items():
        assert dois[k] == pytest.approx(v, rel=1e-9) and dois[k + "b"] == pytest.approx(v, rel=1e-9)


def test_viga_com_o_no_no_topo_rebaixado_do_pilar_segue_no_piso():
    """Pilar com o topo 0,25 m abaixo: o nó da ponta da viga desce, e a viga segue na mesma seção das nervuras (0,60 e duas de
    0,15): 2/3 e 1/6 de −20, com a soma igual ao P·e."""
    barras = [("n1", 1.0, 2.0, -0.6, 0.0, "NERVURA", "grelha_laje"), ("p1", 1.0, 2.0, 0.6, 0.0, "NERVURA", "grelha_laje")]
    for z in (0.0, -0.25, 0.25):
        m = _repartir([*barras, ("v", 1.0, 2.0, 0.0, z, "VIGA", "portico")])
        assert m["v"] == pytest.approx((-20.0 * 2 / 3,) * 2, rel=1e-9) and m["n1"] == pytest.approx((-20.0 / 6,) * 2, rel=1e-9)


SECOES_FAIXA = (*SECOES, NS(id="FAIXA15", forma="Retangular", iy=0.15 * H3, dimensoes=(("b", 0.15), ("h", 0.22))))


def test_a_viga_conta_onde_nao_tem_barra(monkeypatch):
    """D-1231 (medida no TQS numa laje maciça, a RPU 5 do EST-LAJE-PROT): a linha da viga (0,60) continua na soma no trecho sem
    barra dela: a laje fica com 0,15/0,90 = 1/6."""
    monkeypatch.setitem(globals(), "SECOES", SECOES_FAIXA)
    m = _repartir([("n1", 1.0, 2.0, -0.6, 0.0, "FAIXA15", "grelha_laje"), ("p1", 1.0, 2.0, 0.6, 0.0, "FAIXA15", "grelha_laje"),
                   ("v", 2.0, 3.0, 0.0, 0.0, "VIGA", "grelha_viga")])
    assert m["n1"] == pytest.approx((-20.0 / 6, -20.0 / 6), rel=1e-9)
    assert m["v"] == pytest.approx((-20.0, -20.0), rel=1e-9)


def test_na_nervurada_a_viga_so_conta_entre_as_barras_dela():
    """D-3120: lido do «ENGAST» do FOR0006M.GRE da OBRA-8 (nervurada, só leitura): antes da primeira barra da viga e depois da
    última a seção é só das barras que ela corta, e no vazio dentro do pilar a viga segue na conta. À mão, duas nervuras de 0,15
    e a viga de 0,60 com barras de 1 a 2 e de 3 a 4 m: 1/2 fora, 0,15/0,90 = 1/6 no vazio."""
    laje = "grelha_laje"
    nervuras = [(f"{r}{x}", float(x), x + 1.0, y, 0.0, "NERVURA", laje) for r, y in (("n", -0.6), ("p", 0.6)) for x in range(5)]
    m = _repartir([*nervuras, ("v1", 1.0, 2.0, 0.0, 0.0, "VIGA", "grelha_viga"), ("v3", 3.0, 4.0, 0.0, 0.0, "VIGA", "grelha_viga")])
    for x, parte in ((0, 1 / 2), (1, 1 / 6), (2, 1 / 6), (3, 1 / 6), (4, 1 / 2)):
        assert m[f"n{x}"] == pytest.approx((-20.0 * parte,) * 2, rel=1e-9), x


def _barra(i, x0, x1, y, sec="NERVURA", tipo="grelha_laje"):
    return (i, x0, x1, y, 0.0, sec, tipo)


def _com_rte(barras, eixo, m1, contornos, largura=0.8):
    nos, bs = {}, []
    for i, x0, x1, y, z, sec, tipo in barras:
        for x in (x0, x1):
            nos[f"{x}|{y}"] = NS(id=f"{x}|{y}", x=x, y=y, z=z)
        bs.append(NS(id=i, tipo=tipo, no_i=f"{x0}|{y}", no_j=f"{x1}|{y}", offset_i=None, offset_j=None, secao_id=sec,
                     largura_tributaria=0.3, origem=(NS(elemento_id="V" if sec == "VIGA" else "LAJE", ocorrencia=0),)))
    r = pl.RegiaoProtensaoUniforme(pontos=eixo, largura=largura, hiperestatico_calculado=True)
    r.hiperestatico = {**m1, "por_inercia": True}
    pav = NS(rtes=[pl.RegiaoTransferenciaEsforcos(contorno=c, divisao={r.id: 100.0}) for c in contornos])
    acumulado = {}
    hp._repartir_pela_inercia(NS(barras=bs, nos=list(nos.values()), offsets=(), secoes=SECOES), [r], "m1", {"LAJE"}, {"V"},
                              nos, {}, acumulado, {r.id: hp._rtes_da_rpu(pav, r)})
    return {k: (v[0], v[1]) for k, v in acumulado.items()}


def test_a_rte_leva_o_pe_a_todas_as_barras_dela():
    """Cabos numa faixa de 0,80 m no eixo y = 0; RTE de y = −1 a 5. A viga em y = 4,8 (0,60) e as nervuras de y = 0 e 3
    (0,15 cada) repartem −10·0,80 = −8 kN·m: 0,60/0,90 e 0,15/0,90. A linha de y = 5,01, fora da RTE, não leva nada. Onde a
    viga não tem barra, as nervuras levam metade cada."""
    barras = [_barra("a", 2.0, 3.0, 0.0), _barra("b", 2.0, 3.0, 3.0), _barra("fora", 2.0, 3.0, 5.01),
              _barra("v", 2.0, 3.0, 4.8, "VIGA", "portico"), _barra("a2", 3.0, 4.0, 0.0), _barra("b2", 3.0, 4.0, 3.0)]
    m = _com_rte(barras, [(0.0, 0.0), (10.0, 0.0)], {"s": [0.0, 10.0], "m1": [-10.0, -10.0]},
                 [[(0, -1), (10, -1), (10, 5), (0, 5)]])
    esperado = {"v": -8 * 0.6 / 0.9, "a": -8 / 6, "b": -8 / 6, "a2": -4.0, "b2": -4.0}
    assert set(m) == set(esperado)
    for k, v in esperado.items():
        assert m[k] == pytest.approx((v, v), rel=1e-6)


def test_cabo_inclinado_tem_a_secao_perpendicular_as_barras():
    """Cabo de (0; 0) a (4; 3), 5 m, com m1 = −10·s: a barra em x = 2 a 2,4 corta o cabo em s = 2,5 e 3,0 seja qual for o y
    dela; cos = 4/5. Duas nervuras iguais: −25·0,80·0,8/2 = −8 e −30·0,80·0,8/2 = −9,6."""
    m = _com_rte([_barra("p", 2.0, 2.4, 0.2), _barra("q", 2.0, 2.4, 4.0)], [(0.0, 0.0), (4.0, 3.0)],
                 {"s": [0.0, 5.0], "m1": [0.0, -50.0]}, [[(0, -1), (4, -1), (4, 5), (0, 5)]])
    assert m["p"] == pytest.approx((-8.0, -9.6), rel=1e-6) and m["q"] == pytest.approx((-8.0, -9.6), rel=1e-6)
