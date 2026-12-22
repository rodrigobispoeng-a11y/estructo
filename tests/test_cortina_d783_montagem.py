"""D-783 (hipótese): montagem da cortina no 3D — a viga de coroamento e as longarinas contornam os arranques das
estacas e o tubo dos tirantes (`colisao.montagem_cortina`).

Oráculos à mão (diâmetro envolvente = 1,15 × nominal, D-150; FOLGA de 1 mm de cada lado no obstáculo; procura em
passos de 1 mm, o menor deslocamento, o positivo primeiro no empate):
- estribo ø8 no plano X = 0 (perna de baixo ao longo de Y em Z = 0,05) e arranque vertical ø10 em X = 3 mm: os eixos
  precisam de (9,2 + 11,5 + 2)/2 = 11,35 mm; |δ − 3| ≥ 11,35 → δ ≤ −8,35 ou δ ≥ 14,35 mm: δ = −9 mm;
- barra de face (pele) ø10 em Z = 0 e tubo ø49 horizontal na mesma cota: (11,5 + 56,35 + 2)/2 = 34,925 mm → +35 mm
  (as vizinhas de canto a ±200 mm deixam até 200 − (20 + 10) = 170 mm, NBR 6118:2023 18.3.2.2 na vertical: o maior
  de 20 mm, ø e 0,5·dmax = 9,5 mm, mais um ø entre eixos);
- estribos vizinhos a ±35 mm: o mínimo entre eixos é 22,8 + 8 = 30,8 mm (18.3.2.2 na horizontal: 1,2·dmax = 22,8 mm,
  mais um ø) → δ só em [−4,2; +4,2] mm, menos que os 8,35 mm: o estribo fica no lugar e o ajuste avisa.
"""
from __future__ import annotations

import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import montagem_cortina as mc
from estructo.colisao import ocorrencias as oc


def _estribo(x: float, i: int = 0) -> b3.Barra3D:
    pts = ((x, -0.2, 0.05), (x, 0.2, 0.05), (x, 0.2, 0.5), (x, -0.2, 0.5))
    return b3.Barra3D(f"est{i}", pts, bitola=8.0, fechada=True, papel="estribo", uso="estribo")


def _arranque(x: float = 0.003) -> b3.Barra3D:
    return b3.Barra3D("arr", ((x, 0.0, -0.5), (x, 0.0, 0.4)), bitola=10.0)


def _x(b: b3.Barra3D) -> float:
    return b.pontos[0][0]


def test_estribo_desliza_o_minimo():
    barras, ajustes = mc.montar([_estribo(0.0)], [_arranque()])
    assert _x(barras[0]) == pytest.approx(-0.009)
    assert ajustes == ["est0: -9 mm em X"]
    assert not oc.interpenetracoes(barras + [_arranque()])


def test_estribo_sem_choque_fica():
    e = _estribo(0.0)
    barras, ajustes = mc.montar([e], [_arranque(0.05)])
    assert barras == [e] and ajustes == []


def test_estribo_preso_entre_vizinhos_fica_e_avisa():
    est = [_estribo(-0.035, 1), _estribo(0.0, 2), _estribo(0.035, 3)]
    barras, ajustes = mc.montar(est, [_arranque()])
    assert barras == est
    assert ajustes == ["est2: sem posição livre até 50 mm; fica no lugar"]


def _secao(com_pele: bool = True):
    def reta(nome, y, z):
        return b3.Barra3D(nome, ((0.0, y, z), (1.0, y, z)), bitola=10.0)
    barras = [reta("c1", 0.0, -0.2), reta("c2", 0.0, 0.2), reta("c3", 0.3, -0.2), reta("c4", 0.3, 0.2)]
    return barras + ([reta("pele", 0.0, 0.0)] if com_pele else [])


def _tubo(z: float = 0.0, y0: float = -0.1) -> b3.Barra3D:
    return b3.Barra3D("tubo", ((0.5, y0, z), (0.5, 0.4, z)), bitola=49.0, papel=oc.TIRANTE, uso=oc.TIRANTE)


def test_pele_sobe_na_face_e_canto_nao_se_move():
    barras, ajustes = mc.montar(_secao(), [_tubo()])
    pele = next(b for b in barras if b.id == "pele")
    assert pele.pontos[0][2] == pytest.approx(0.035) and pele.pontos[0][1] == 0.0
    assert ajustes == ["pele: +35 mm em Z"]
    # o tubo na altura do canto c2 (Z = 0,20): o canto fica na dobra do estribo
    barras, ajustes = mc.montar(_secao(False), [_tubo(0.2)])
    assert barras == _secao(False) and ajustes == []


def test_barra_interna_anda_na_largura():
    """Barra do meio da camada de baixo (Y = 0,15) e arranque vertical ø10 em Y = 0,155: (11,5 + 11,5 + 2)/2 = 12,5 mm
    entre eixos; |δ − 5| ≥ 12,5 → δ = −8 mm (o +18 mm é maior)."""
    meio = b3.Barra3D("meio", ((0.0, 0.15, -0.2), (1.0, 0.15, -0.2)), bitola=10.0)
    arr = b3.Barra3D("arr", ((0.5, 0.155, -0.5), (0.5, 0.155, 0.1)), bitola=10.0)
    barras, ajustes = mc.montar(_secao(False) + [meio], [arr])
    assert barras[-1].pontos[0][1] == pytest.approx(0.142)
    assert ajustes == ["meio: -8 mm em Y"]
