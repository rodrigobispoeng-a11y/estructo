"""D-2080b: pilar-parede em L (seção com Iyz) com o feixe de faixas nas verticais resolve, com o tensor inteiro.

Antes, com a D-2080 (#1441), os fatores de Iy e Iz das verticais do pilar-parede saíam diferentes (fA·ty + f·oy ≠
fA·tz + f·oz) e a barra com Iyz bloqueava o pórtico em S2-SECAO-IYZ (P5, P8 e P9 da OBRA-8, 81 barras): os eixos
principais da seção não são os do feixe. Agora o produto de inércia do feixe vai junto e o núcleo gira aos eixos
principais do tensor do feixe.

Oráculo (cálculo manual, eixo paralelo de Steiner em forma tensorial; Pilkey, *Analysis and Design of Elastic Beams*,
2002, seção 1.3): L de abas 2,00 × 0,20 (em X) e 0,20 × 1,80 (em Y, sobre a primeira), 4 faixas retangulares alinhadas
aos eixos. Para a faixa k de lados a (em X) × b (em Y), centro (xk, yk) e área Ak = a·b, com o centroide (xc, yc) do
feixe e dx = xk − xc, dy = yk − yc:
    Txx = Σ Ak·dx², Tyy = Σ Ak·dy², Txy = Σ Ak·dx·dy;   Oxx = Σ b·a³/12, Oyy = Σ a·b³/12, Oxy = 0
e, nas verticais, ∫X² = fA·Txx + f·Oxx, ∫Y² = fA·Tyy + f·Oyy, ∫XY = fA·Txy. Com o pilar a 0° o y local é X e o z
local é Y (ADR-0009, seção D): Iz = ∫X², Iy = ∫Y², Iyz = ∫XY.

Balanço de L com carga q uniforme em X (flexão assimétrica, Boresi e Schmidt, *Advanced Mechanics of Materials*,
6.ª ed., cap. 7, a mesma conta do test_solver_iyz): [v, w] no topo = q·L⁴ / (8·E·D) · [Iy, −Iyz], D = Iy·Iz − Iyz².
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import vtn
from estructo.analitico.solver import snapshot as ss
from test_portico_parede_inercia_faixas_d2080 import H, _gerar
from test_solver_snapshot import _engastado

POLIGONO = [(0.0, 0.0), (2.0, 0.0), (2.0, 0.2), (0.2, 0.2), (0.2, 2.0), (0.0, 2.0)]
# (x0, y0, x1, y1) das 4 faixas: duas na aba em X, duas na aba em Y
CAIXAS = [(0.0, 0.0, 1.0, 0.2), (1.0, 0.0, 2.0, 0.2), (0.0, 0.2, 0.2, 1.1), (0.0, 1.1, 0.2, 2.0)]
FAIXAS_LDF = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)] for x0, y0, x1, y1 in CAIXAS]
F = 0.8                                   # inercia_pilares do CRIT do teste da D-2080


def _tensor_a_mao(fa: float, f: float) -> tuple[float, float, float]:
    """(Iy, Iz, Iyz) do feixe nas verticais, nos eixos locais do pilar a 0° (y = X, z = Y)."""
    areas = [(x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in CAIXAS]
    centros = [((x0 + x1) / 2, (y0 + y1) / 2) for x0, y0, x1, y1 in CAIXAS]
    area = sum(areas)
    xc = sum(a * c[0] for a, c in zip(areas, centros)) / area
    yc = sum(a * c[1] for a, c in zip(areas, centros)) / area
    txx = sum(a * (c[0] - xc) ** 2 for a, c in zip(areas, centros))
    tyy = sum(a * (c[1] - yc) ** 2 for a, c in zip(areas, centros))
    txy = sum(a * (c[0] - xc) * (c[1] - yc) for a, c in zip(areas, centros))
    oxx = sum((y1 - y0) * (x1 - x0) ** 3 / 12 for x0, y0, x1, y1 in CAIXAS)
    oyy = sum((x1 - x0) * (y1 - y0) ** 3 / 12 for x0, y0, x1, y1 in CAIXAS)
    return fa * tyy + f * oyy, fa * txx + f * oxx, fa * txy


def _l(criterios=()):
    return _gerar(criterios=criterios, b=2.0, h=2.0, faixas_ldf=FAIXAS_LDF, poligono=POLIGONO)


def test_secao_e_o_feixe_com_fa_e_f_unitarios():
    """Partição exata: com fA = f = 1 o tensor das faixas é o da própria seção do L (Iyz ≠ 0)."""
    _s, barra, secao = _l()
    iy, iz, iyz = _tensor_a_mao(1.0, 1.0)
    assert (secao.iy, secao.iz, secao.iyz) == pytest.approx((iy, iz, iyz), rel=1e-9)
    assert abs(secao.iyz) > 0.1 * secao.iy
    assert barra.inercia_faixas is not None and len(barra.inercia_faixas) == 6


@pytest.mark.parametrize("criterios, fa, usar_vtn", [
    ([], 3.0, False),                                                                  # MULAXI 3, sem VTN
    ([("portico_vtn", 1.0), ("portico_transicao_multiplicador", 10.0)], 10.0, False),  # principal: max(3, 10)
    ([("portico_vtn", 1.0), ("portico_transicao_multiplicador", 10.0)], 3.0, True),    # VTN: MULAXI 3
])
def test_l_resolve_com_o_tensor_do_feixe(criterios, fa, usar_vtn):
    s, barra, _secao = _l(criterios)
    if usar_vtn:
        s = vtn.portico_vtn(s)
    s = _engastado(s)
    q = 2.0
    s = replace(s, casos=(ct.CasoAnalise("V", "ELU_vertical", "teste"),),
                cargas=(ct.CargaBarra("Q1", "V", barra.id, (q, 0.0, 0.0), ()),))
    erros, _avisos = ss.capacidades(s, "V")
    assert erros == []                                   # antes: S2-SECAO-IYZ
    iy, iz, iyz = _tensor_a_mao(fa, F)
    b = next(x for x in s.barras if x.id == barra.id)
    sec = {x.id: x for x in s.secoes}[b.secao_id]
    assert ss.inercias(b, sec, "ELU_vertical") == pytest.approx((iy, iz, iyz), rel=1e-6)
    r = ss.resolver_snapshot(s, "V")
    e = r.modulos[b.material_id][0]
    topo = next(n.id for n in s.nos if abs(n.z - H) < 1e-9)
    d = iy * iz - iyz ** 2
    u = r.deslocamentos[topo]
    assert u[0] == pytest.approx(q * H ** 4 * iy / (8 * e * d), rel=1e-5)
    assert u[1] == pytest.approx(-q * H ** 4 * iyz / (8 * e * d), rel=1e-5)


def test_vento_continua_com_f_i_da_secao():
    """Fora das verticais o pilar-parede fica com f·I da seção (o tensor girado inteiro, como antes)."""
    s, barra, secao = _l()
    assert ss.inercias(barra, secao, "ELU_horizontal") == pytest.approx(
        (F * secao.iy, F * secao.iz, F * secao.iyz), rel=1e-12)
