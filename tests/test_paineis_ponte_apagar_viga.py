"""Painéis com «ponte» (15/12/2026): ao apagar uma viga (comando com `propagar` + `ajustar_lajes`), um grupo de painéis
ficou ligado ao resto da planta só por um trecho de viga cujos dois lados eram a mesma face. A volta da face passava
por ele duas vezes, o contorno saía com um lado de largura nula e o redesenho quebrava em
`planta.vazios` → `area_em_comum` → `triangular` («polígono não triangulável»).

Oráculo: geometria montada à mão, áreas por conta direta (base × altura); a ponte sai como um balanço e a face de fora
contorna o grupo sem furo, como a ilha que já vinha solta."""
import math

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from estructo.geometria.triangulacao import triangular

# quadrado 10 × 10 com uma ilha 3 × 3 (de x, y = 3 a 6) ligada à borda direita por uma viga em y = 4,5
_QUADRADO = [((0.0, 0.0), (10.0, 0.0)), ((10.0, 0.0), (10.0, 10.0)), ((10.0, 10.0), (0.0, 10.0)), ((0.0, 10.0), (0.0, 0.0))]
_ILHA = [((3.0, 3.0), (6.0, 3.0)), ((6.0, 3.0), (6.0, 6.0)), ((6.0, 6.0), (3.0, 6.0)), ((3.0, 6.0), (3.0, 3.0))]
_PONTE = [((6.0, 4.5), (10.0, 4.5))]


def _areas(paineis):
    return sorted(round(pg.area(p), 9) for p in paineis)


def test_ilha_ligada_por_ponte_sai_como_a_ilha_solta():
    solta = pl._paineis_dos_eixos(_QUADRADO + _ILHA)
    com_ponte = pl._paineis_dos_eixos(_QUADRADO + _ILHA + _PONTE)
    # à mão: a ilha 3 × 3 = 9 m² e o quadrado 10 × 10 = 100 m² (contorno de fora, sem furo, como a ilha solta)
    assert _areas(solta) == [9.0, 100.0]
    assert _areas(com_ponte) == _areas(solta)
    for p in com_ponte:
        triangular(list(p))                         # todos simples


def test_viga_que_fecha_dos_dois_lados_nao_e_ponte():
    # a mesma viga em y = 4,5 indo de borda a borda divide o quadrado e passa pela ilha: não é ponte
    divisoria = [((0.0, 4.5), (3.0, 4.5)), ((6.0, 4.5), (10.0, 4.5))]
    areas = _areas(pl._paineis_dos_eixos(_QUADRADO + _ILHA + divisoria))
    # à mão: ilha 9; abaixo de y = 4,5 sem a metade de baixo da ilha: 45 − 4,5 = 40,5; acima: 55 − 4,5 = 50,5
    assert areas == [9.0, 40.5, 50.5]


def test_area_em_comum_nao_quebra_com_contorno_de_lado_nulo():
    # o contorno que a planta montava antes da correção (interior à esquerda): o quadrado, a ponte de ida, a ilha no
    # sentido horário e a ponte de volta
    ruim = [(0.0, 0.0), (10.0, 0.0), (10.0, 4.5), (6.0, 4.5), (6.0, 3.0), (3.0, 3.0), (3.0, 6.0), (6.0, 6.0),
            (6.0, 4.5), (10.0, 4.5), (10.0, 10.0), (0.0, 10.0)]
    quadrado = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    # à mão: 100 − 9 = 91 m² em comum com o quadrado inteiro; nada em comum com a ilha
    assert pl.area_em_comum(ruim, quadrado) == pytest.approx(91.0, abs=1e-9)
    assert pl.area_em_comum(ruim, [(3.2, 3.2), (5.8, 3.2), (5.8, 5.8), (3.2, 5.8)]) == pytest.approx(0.0, abs=1e-9)


# Eixos medidos na planta de uma obra real (pavimento de cobertura) logo depois de apagar a viga que fechava o painel:
# o grupo de painéis da esquerda ficou ligado ao resto só pela viga em y = 2,51 entre x = 1,59 e 2,87
_EIXOS_OBRA_REAL = (
    ((-3.5623904, 10.66554141), (-3.1123904, 10.66554141), (8.2626096, 10.66554141), (8.8076096, 10.66554141)),
    ((-3.0123904, 9.99054141), (-1.2323904, 9.99054141)),
    ((6.5076096, 9.99054141), (8.2626096, 9.99054141)),
    ((-1.2623904, 9.66554141), (-0.2373904, 9.66554141), (2.8676096, 9.66554141), (6.5076096, 9.66554141)),
    ((2.8676096, 6.95554141), (6.5076096, 6.95554141), (8.2626096, 6.95554141)),
    ((-3.0423904, 2.51054141), (1.5876096, 2.51054141), (2.8676096, 2.51054141), (8.2626096, 2.51054141)),
    ((-3.0423904, -0.64445859), (0.3676096, -0.64445859), (1.5876096, -0.64445859)),
    ((0.3976096, -2.64445859), (1.6176096, -2.64445859), (2.08328042, -2.64445859)),
    ((0.3676096, -4.42445859), (2.05328042, -4.42445859)),
    ((-3.0423904, -6.30445859), (0.3676096, -6.30445859), (2.05328042, -6.30445859), (4.0576096, -6.30445859)),
    ((2.05328042, -8.81445859), (4.0576096, -8.81445859)),
    ((-3.0423904, -9.60445859), (2.05328042, -9.60445859)),
    ((-3.5623904, -11.26445859), (8.2626096, -11.26445859), (8.8076096, -11.26445859)),
    ((-3.5323904, -11.26445859), (-3.5323904, 10.66554141)),
    ((-3.0423904, -9.60445859), (-3.0423904, -6.30445859), (-3.0423904, -2.45445859), (-3.0423904, -0.64445859), (-3.0423904, 0.72554141), (-3.0423904, 2.51054141), (-3.0423904, 4.58804141), (-3.0423904, 5.89554141), (-3.0423904, 9.99054141)),
    ((-1.2623904, 9.66554141), (-1.2623904, 9.99054141)),
    ((0.3676096, -6.30445859), (0.3676096, -4.42445859), (0.3676096, -2.64445859), (0.3676096, -0.64445859)),
    ((2.05328042, -9.60445859), (2.05328042, -8.81445859), (2.05328042, -6.30445859), (2.05328042, -4.42445859), (2.05328042, -2.64445859)),
    ((2.8676096, 2.51054141), (2.8676096, 6.95554141), (2.8676096, 9.66554141)),
    ((6.5076096, 6.95554141), (6.5076096, 9.66554141), (6.5076096, 9.99054141)),
    ((8.8076096, -11.26445859), (8.8076096, 10.66554141)),
    ((4.0576096, -7.76945859), (8.2626096, -7.76945859)),
    ((1.5876096, -2.64445859), (1.5876096, -0.64445859), (1.5876096, 0.72554141), (1.5876096, 2.51054141)),
    ((8.2626096, -11.26445859), (8.2626096, -7.76945859), (8.2626096, -3.96445859), (8.2626096, 0.04554141), (8.2626096, 2.51054141), (8.2626096, 6.95554141), (8.2626096, 9.99054141), (8.2626096, 10.66554141)),
)


def test_caso_da_obra_real_todos_os_paineis_triangulam_e_vazios_nao_quebra():
    paineis = pl._paineis_dos_eixos(_EIXOS_OBRA_REAL)
    assert paineis
    for p in paineis:
        triangular(list(p))
    # nenhum painel passa duas vezes pelo mesmo ponto
    for p in paineis:
        assert len({(round(x, 6), round(y, 6)) for x, y in p}) == len(p)
    # o lado nulo do contorno antigo (y = 2,51 de x = 1,59 a 2,87, ida e volta) não aparece mais
    for p in paineis:
        lados = [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
        for a, b in lados:
            assert not any(math.dist(a, d) < 1e-6 and math.dist(b, c) < 1e-6 for c, d in lados)


# o contorno de lado nulo que a planta montava na obra real antes da correção (o corte de orelhas o recusa)
_CONTORNO_RUIM_OBRA_REAL = [
    (-3.5323904, 10.66554141), (-3.5323904, -11.26445859), (8.2626096, -11.26445859), (8.2626096, 2.51054141),
    (1.5876096, 2.51054141), (1.5876096, -2.64445859), (2.05328042, -2.64445859), (2.05328042, -9.60445859),
    (-3.0423904, -9.60445859), (-3.0423904, 2.51054141), (2.8676096, 2.51054141), (2.8676096, 9.66554141),
    (6.5076096, 9.66554141), (6.5076096, 9.99054141), (8.2626096, 9.99054141), (8.2626096, 10.66554141)]


def test_area_em_comum_do_contorno_ruim_da_obra_real():
    with pytest.raises(ValueError):
        triangular(_CONTORNO_RUIM_OBRA_REAL)        # o que quebrava o redesenho
    # oráculo: a área de Gauss (fórmula do laço) do próprio contorno, que vale para o lado de largura nula
    xs, ys = zip(*_CONTORNO_RUIM_OBRA_REAL)
    gauss = abs(sum(xs[i] * ys[(i + 1) % len(xs)] - xs[(i + 1) % len(xs)] * ys[i] for i in range(len(xs)))) / 2
    assert pl.area_em_comum(_CONTORNO_RUIM_OBRA_REAL, _CONTORNO_RUIM_OBRA_REAL) == pytest.approx(gauss, rel=1e-9)
