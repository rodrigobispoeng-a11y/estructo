"""D-2628 (23/12/2026, Cobertura do EST-OP-TRANS-16, TQS V26, Modelo VI): a ligação P1 da laje no pilar usa o Eci do pilar,
e a da corda curta sai perpendicular à barra que chega pela face de coordenada maior.

Oráculo do TQS (só números de estudo, lidos sem gravar o modelo no repositório): nas 33 ligações da Cobertura (pilares C40, laje
C30 de 15 cm, malha de 0,35), o momento da barra dividido pelo giro relativo entre a laje e o pilar dá 392,2 tf·m/rad (corda
inteira) e 194,0 (corda de 17,8 cm). A conta à mão da mola G11 (D-186): 4·E·(b·d³/12)·Σ(1/Lᵢ)/4, com o E = 2,952·10⁶ tf/m² da
laje, dá 326,9 e 161,4; a razão é 1,200 = Eci(C40)/(1,1·Ecs(C30)) (NBR 6118:2023, 8.2.8):
    Eci(40) = 5600·√40 = 35 417,5 MPa; Ecs(30) = 0,875·5600·√30 = 26 838,4 MPa; 35 417,5/(1,1·26 838,4) = 1,19969.

Caso: os modelos dos testes da D-1972 (P5 40 × 20 na borda) e da D-2567 (P5 40 × 16 no meio, corda de 16 cm), com
k_n/E = 0,35·d³/36 (d = 0,18 e 0,16) e J = 0,10·2,4·k_n."""
import math

import pytest
from test_vi_corda_curta_uma_p1_d2567 import _vi as _vi_corda
from test_vi_ligacao_p1_d1972 import _caso

from estructo.analitico import modelo_vi, portico

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")

K_N = 0.35 * 0.18 ** 3 / 36.0


def _secao_p1(fck_pilar, fck_laje, tangente):
    proj, ed, _piso = _caso(1.0)
    ed.fck, ed.fck_pilares = fck_laje, fck_pilar
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_vi_p1_modulo_tangente"]
    if tangente is not None:
        from estructo.modelo import Criterio
        proj.criterios.append(Criterio("portico_vi_p1_modulo_tangente", tangente, "edifício", ed.id))
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    nos = {n.id: n for n in vi.nos}
    b = next(b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1"
             and abs(nos[b.no_i].x - 3.15) < 1e-6)
    return next(s for s in vi.secoes if s.id == b.secao_id)


@pytest.mark.parametrize("fck_pilar, fck_laje, razao", [
    (40.0, 30.0, 5600 * math.sqrt(40) / (1.1 * 0.875 * 5600 * math.sqrt(30))),       # 1,1997: o medido no TRANS-16
    (30.0, 30.0, 1 / (1.1 * 0.875)),                                                 # 1,0390: tudo C30
])
def test_ligacao_da_laje_com_o_eci_do_pilar(fck_pilar, fck_laje, razao):
    s = _secao_p1(fck_pilar, fck_laje, None)                  # None: o padrão do catálogo, como o TQS
    assert s.j == pytest.approx(0.10 * 2.4 * K_N * razao, rel=1e-3)
    assert s.iy == pytest.approx(0.10 * K_N * razao / 140.0, rel=1e-3)


def test_sem_o_modulo_tangente_fica_a_razao_dos_secantes():
    """Como nas vigas (D-1661): Ecs(40)/Ecs(30) = (0,9·√40)/(0,875·√30) = 1,18769."""
    s = _secao_p1(40.0, 30.0, 0.0)
    assert s.j == pytest.approx(0.10 * 2.4 * K_N * 0.9 * math.sqrt(40) / (0.875 * math.sqrt(30)), rel=1e-3)


def test_razao_lida_no_tqs():
    e_laje = 2.952e6                                          # tf/m², CONCR do .GRE
    k_calculado = e_laje * 1.10742e-4                         # tf·m/rad, a G11 da linha y = 6,30 e vizinhas no Estructo
    assert 392.2 / k_calculado == pytest.approx(5600 * math.sqrt(40) / (1.1 * 0.875 * 5600 * math.sqrt(30)), rel=1e-3)


def test_corda_curta_sai_da_face_de_coordenada_maior():
    """À mão: a barra que chega por y = 3,08 vai na direção t = (0, −1); a perpendicular do TQS é w = (t_y, −t_x) = (−1, 0),
    então a ponta fica em (3,15 − 0,10; 3,00). Pela outra face seria (3,25; 3,00)."""
    vi, nos = _vi_corda()
    lig = next(b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1"
               and abs(nos[b.no_i].x - 3.15) < 1e-6)
    ponta = {o.id: o for o in vi.offsets}[lig.offset_j].ponto_fisico
    assert ponta[:2] == pytest.approx((3.05, 3.0), abs=1e-5)
