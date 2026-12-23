"""D-2591 (VI.11b2c4): na planta repetida, o pilar que morre na última ocorrência leva a mola da repetição típica.

Lido do TQS (só leitura, FOR0005M.GRE do Tipo 3 da EST-OP-PROTENDIDAS-19V, pé-direito 3,00): a grelha do Tipo repetido é uma
só, e P6 e P7, que morrem no topo da última repetição, têm nela as molas dos pilares que continuam (Σ = 2/h).

Oráculo à mão, pilar 20 × 20 e pé-direito 3,00, fórmula da D-183 (LEPMOL 1, REDMOL 4), em múltiplos de E:
giro = 4·I·Σ/REDMOL = 4 · (0,20⁴/12) · (2/3,00)/4 = 8,8889e-5 m³ nas duas ocorrências (com Σ = 1/3,00 dava a metade)."""
import pytest

from estructo.analitico import grelha
from estructo.modelo import elementos as el

from test_grelha_pavimento import Edificio, Pavimento, Projeto, _pilar


def _giros(g):
    return [k for v in g.vinculos for a, b, k in v.mola_regra.coeficientes if a == b and a in ("RX", "RY")]


@pytest.mark.parametrize("ocorrencia", [1, 2])
def test_mola_da_repeticao_tipica_tambem_onde_o_pilar_morre(ocorrencia):
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=2)])
    fund, tipo = ed.pavimentos
    for i, x in enumerate((0.0, 4.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, tipo)                  # morre no topo da 2ª ocorrência, a última
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    g = grelha.gerar(Projeto(edificios=[ed]), ed, tipo.id, ocorrencia)
    esperado = 4 * (0.20 ** 4 / 12) * (2 / 3.0) / 4
    assert esperado == pytest.approx(8.8889e-5, rel=1e-4)
    assert _giros(g) == [pytest.approx(esperado, rel=1e-9)] * 4
