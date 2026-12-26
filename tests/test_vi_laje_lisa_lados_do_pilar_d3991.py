"""D-3991 (VI.11j5, 26/12/2026): a ligação da laje sem viga no pilar usa os lados da seção, antes do giro na planta.

Oráculo do TQS V25: FOR0004MSE.GRE da OBRA-6 (só no material privado). Os pilares 19 × 50 lançados a 0°, 90°, 180°, 270° e
27,2° têm todos a mesma ligação (I = 1,171·10⁻⁴ m⁴ e 13 520 tf·m/rad). Com x = 0,19 e y = 0,50, x·y³/12 = 1,979·10⁻³ e
y·x³/12 = 2,858·10⁻⁴ m⁴: com os lados da planta, o pilar a 90° saía 6,9 vezes mais mole nos giros transversais.

À mão, no caso da D-2593 (P5 40 × 65 em (4; 4), Σ = 2/3,00, pilar C30, laje C35), em qualquer giro do P5:
- I da P1 = 0,75·0,65·0,40³/12·Σ/1,1·Ecs(C30)/Ecs(C35), com J = 1,4·I;
- k dos giros transversais = 4·1,1·E35·(0,40·0,65³/12)·Σ, e a barra de 0,10 m com E·I/L = k/2."""
import math

import pytest

from estructo import criterios as cr
from estructo.analitico.solver import snapshot as ss
from test_vi_laje_lisa_ligacao_central_d2593 import E30, E35, SOMA, _ligacoes, _vi


def _rigidez(vi, nos):
    (b,) = [b for b in _ligacoes(vi) if abs(nos[b.no_i].z - 3.0) < 1e-6]
    s, mat = {x.id: x for x in vi.secoes}[b.secao_id], {x.id: x for x in vi.materiais}[b.material_id]
    e, g = (mat.fator_e * x for x in ss.modulos(mat.fck))
    return g * s.j / 0.10, e * s.iy / 0.10, e * s.iz / 0.10


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vi_laje_lisa_lados_do_pilar"].padrao == 1.0


@pytest.mark.parametrize("graus", [0.0, 27.2, 90.0, 180.0, 207.2, 270.0])
def test_a_ligacao_nao_muda_com_o_giro_do_pilar(graus):
    torcao, ky, kz = _rigidez(*_vi(giro=math.radians(graus)))
    inercia = 0.75 * 0.65 * 0.40 ** 3 / 12.0 * SOMA / 1.1 * E30 / E35
    k = 4.0 * 1.1 * E35 * 1e3 * 0.40 * 0.65 ** 3 / 12.0 * SOMA
    assert torcao == pytest.approx(1.1 * E35 * 1e3 / 2.4 * 1.4 * inercia / 0.10, rel=1e-4)
    assert (ky, kz) == pytest.approx((k / 2.0, k / 2.0), rel=1e-4)


def test_sem_o_criterio_o_pilar_a_90_graus_usa_os_lados_da_planta():
    _t, ky, _kz = _rigidez(*_vi(giro=math.pi / 2, lados_do_pilar=0.0))
    assert ky == pytest.approx(2.0 * 1.1 * E35 * 1e3 * 0.65 * 0.40 ** 3 / 12.0 * SOMA, rel=1e-4)
