"""S.11c3: γz pelo exemplo resolvido do IBRACON e conferência do γz do pórtico com a forma tabular por piso.

Oráculo 1: IBRACON, Estruturas de Concreto Armado, vol. 2 (2024), cap. B12, 12.7.6 (Exemplo 1, p. 203–204). Por piso:
cota, força de vento característica Wk (as do 12.7.3, com que a tabela calcula; Wd = 1,4·Wk), deslocamento horizontal d do pórtico (FTOOL, combinação de
cálculo) e carga do pavimento Pk (Pd = 1,4·Pk). M1d = Σ Wd·h, ΔMd = Σ Pd·d, γz = 1/(1 − ΔMd/M1d) (NBR 6118, 15.5.3).
- Direção X (0°): M1d = 397,38 kN·m, ΔMd = 38,73 kN·m, γz = 1,108.
- Direção Y (90°): ΔMd = 60,67 kN·m e γz = 1,089. O livro imprime Σ M1d = 397,38 também em Y, mas as parcelas da
  própria tabela somam 206,89 + 289,63 + 175,18 + 74,17 = 745,87 kN·m (conferido à mão), e é com 745,87 que sai o
  1,089 impresso (1/(1 − 60,67/745,87) = 1,0886); com 397,38 daria 1,180. O teste usa as parcelas do livro e registra o
  deslize do total (diário de 28/11/2026, S.11c3). A tabela usa Wd = 1,4·Wk, embora o texto defina o vento com 1,4·0,6;
  o teste segue a tabela.

Conferência 2 (consistência, não oráculo independente dos deslocamentos): pilar em balanço de dois pisos (3 e 6 m) com cargas verticais e vento só nos nós dos
pisos. O γz do `desaprumo.gama_z` sobre o pórtico tem de ser o da forma tabular com os deslocamentos dos nós (com as
cargas nos nós, ΔM = Σ P·u exatamente). Os deslocamentos vêm da mesma `combinacoes.combinar`; o teste confere braço,
z0, fatores e a soma, não o solver (o deslocamento do balanço já tem oráculo em `test_estabilidade_favt`).
"""
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.fundacoes.blocos import cargas as cb
from test_estabilidade_alfa import FX as WK_X
from test_estabilidade_alfa import FY as WK_Y
from test_estabilidade_alfa import _balanco

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")          # D-2600

COTAS = (2.8, 5.6, 8.4, 11.2)
PK = (934.66, 934.66, 934.66, 463.43)                  # kN, carga do pavimento (o 4º é a cobertura)
# WK_X, WK_Y (kN): as forças do 12.7.3; a tabela do 12.7.6 as imprime arredondadas a 0,01, mas calcula com elas
D_X = (0.0039, 0.0083, 0.0112, 0.0125)                 # m, FTOOL
D_Y = (0.0059, 0.0129, 0.0177, 0.0199)


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_ibracon_exemplo_1_gama_z_direcao_x():
    m1, dm, gz = es.gama_z_por_pisos(COTAS, [1.4 * w for w in WK_X], [1.4 * p for p in PK], D_X)
    assert m1 == pytest.approx(397.38, abs=0.05)
    assert dm == pytest.approx(38.73, abs=0.02)
    assert gz == pytest.approx(1.108, abs=5e-4)


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_ibracon_exemplo_1_gama_z_direcao_y():
    m1, dm, gz = es.gama_z_por_pisos(COTAS, [1.4 * w for w in WK_Y], [1.4 * p for p in PK], D_Y)
    assert m1 == pytest.approx(745.87, abs=0.05)         # a soma das parcelas do livro (o total impresso, 397,38, é deslize)
    assert dm == pytest.approx(60.67, abs=0.02)
    assert gz == pytest.approx(1.089, abs=5e-4)


def test_por_pisos_bordas():
    assert es.gama_z_por_pisos([3.0], [0.0], [10.0], [0.01])[2] is None          # sem tombamento
    assert es.gama_z_por_pisos([3.0], [1.0], [1000.0], [0.01])[2] is None        # ΔM ≥ M1: instável
    assert es.gama_z_por_pisos([5.0], [2.0], [10.0], [0.1], z0=1.0) == pytest.approx((8.0, 1.0, 8.0 / 7.0))
    with pytest.raises(ValueError):
        es.gama_z_por_pisos([3.0, 6.0], [1.0], [1.0], [0.0])


@pytest.mark.norma("NBR 6118", "15.5.3")
def test_gama_z_do_portico_igual_ao_tabular():
    proj, ed = _balanco()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    nos = {round(n.z, 6): n.id for n in s.nos}
    pisos = (3.0, 6.0)
    P, F = (300.0, 200.0), (8.0, 5.0)
    casos = (ct.CasoAnalise("Permanente", "ELU_vertical", "teste"),
             ct.CasoAnalise("Vento 0°", "ELU_horizontal", "teste", tipo=cb.VENTO))
    nodais = tuple(ct.CargaNodal(f"P{z:g}", "Permanente", nos[z], (0.0, 0.0, -p), (0.0, 0.0, 0.0), ())
                   for z, p in zip(pisos, P)) + \
        tuple(ct.CargaNodal(f"F{z:g}", "Vento 0°", nos[z], (f, 0.0, 0.0), (0.0, 0.0, 0.0), ()) for z, f in zip(pisos, F))
    s = ct.com_hash(replace(s, casos=casos, cargas=(), cargas_concentradas=(), cargas_nodais=nodais))
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Vento 0°", 0.84)))
    g = dp.gama_z(s, r, c)
    u = cm.combinar(r, c).deslocamentos
    z0 = min(s.no(v.no).z for v in s.vinculos)
    m1, dm, gz = es.gama_z_por_pisos(pisos, [0.84 * f for f in F], [1.4 * p for p in P],
                                     [u[nos[z]][0] for z in pisos], z0=z0)
    assert dm > 0.0
    assert (g.m1, g.delta_m, g.valor) == pytest.approx((m1, dm, gz), rel=1e-9)
