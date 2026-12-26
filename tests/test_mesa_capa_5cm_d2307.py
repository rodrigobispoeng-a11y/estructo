"""D-2307 (14/12/2026, FOR0001.POR do TQS V26 da obra-padrão, Piso 2): a viga ao lado da nervurada L9 de capa 0,05
sai em T no pórtico do TQS (seções 24 e 28, hf = 0,05, I2 = 0,4·I(T)); a treliçada de capa 0,04 deixa a viga
retangular (seção 22, como a D-1557). Critério `portico_mesa_capa_minima`, padrão 0,05 m (antes 0,08).

Conta à mão (mesmo caso do test_mesa_nervurada_d1056, NBR 6118:2023 14.6.2.2): viga 15 × 50 de 5 m, laje só do lado
+y: b3 = 0,50. Capa 0,05: mesa 0,50 × 0,05.
- alma 0,15·0,50 = 0,075 m² (centro a 0,25 do topo); aba 0,50·0,05 = 0,025 m² (centro a 0,025);
- A = 0,100; zc = (0,075·0,25 + 0,025·0,025)/0,100 = 0,019375/0,100 = 0,19375;
- Iy = 0,15·0,5³/12 + 0,075·0,05625² + 0,50·0,05³/12 + 0,025·0,16875²
     = 0,0015625 + 0,0002373047 + 0,0000052083 + 0,0007119141 = 0,0025169271 m⁴.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio

from test_mesa_nervurada_d1056 import _caso
from test_portico_espacial import _secao


def _sem_criterio(proj):
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_capa_nervurada"]


def test_capa_de_5_cm_da_mesa_no_portico_por_padrao():
    proj, ed, v1 = _caso(capa=0.05)
    _sem_criterio(proj)
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    sec = _secao(s, bv)
    dims = dict(sec.dimensoes)
    assert sec.forma == "T"
    assert max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.05)
    assert sec.area == pytest.approx(0.100, rel=1e-12)
    assert sec.iy == pytest.approx(0.0025169271, rel=1e-7)


def test_limite_antigo_de_8_cm_deixa_retangular():
    proj, ed, v1 = _caso(capa=0.05)
    _sem_criterio(proj)
    proj.criterios.append(Criterio("portico_mesa_capa_minima", 0.08, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).iy == pytest.approx(0.15 * 0.5 ** 3 / 12, rel=1e-12)
