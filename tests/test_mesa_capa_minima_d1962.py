"""D-1962 (OBRA-4, FOR0001.POR do TQS V26 em Modelo IV × VIGAS/RELGER.LST): no pórtico do TQS a viga ao lado de laje
nervurada fica em T quando a capa (Esp.LS) é grossa: as vigas da torre ao lado da nervurada PavPlus de capa 0,10 saem
com hf = 0,10 e I2 = 0,4·I(T) (20 seções). A capa de 0,04 das treliçadas da OBRA-9 deixa a viga retangular (D-1557).
Critério `portico_mesa_capa_minima`, padrão 0,05 m desde a D-2307 (antes 0,08).

Conta à mão (mesmo caso do test_mesa_nervurada_d1056, NBR 6118:2023 14.6.2.2): viga 15 × 50 de 5 m (a = 5,0), laje só
do lado +y até y = 3: b3 = min(0,1·5,0; 2,925) = 0,50. Capa 0,10: mesa 0,50 × 0,10.
- alma 0,15·0,50 = 0,075 m² (centro a 0,25 do topo); aba 0,50·0,10 = 0,05 m² (centro a 0,05);
- A = 0,125; zc = (0,075·0,25 + 0,05·0,05)/0,125 = 0,02125/0,125 = 0,17;
- Iy = 0,15·0,5³/12 + 0,075·0,08² + 0,50·0,10³/12 + 0,05·0,12² = 0,0015625 + 0,00048 + 0,0000416667 + 0,00072
  = 0,0028041667 m⁴.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio

from test_mesa_nervurada_d1056 import _caso
from test_portico_espacial import _secao


def _sem_criterio(proj):
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_capa_nervurada"]


def test_capa_de_10_cm_da_mesa_no_portico_por_padrao():
    proj, ed, v1 = _caso(capa=0.10)
    _sem_criterio(proj)
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    sec = _secao(s, bv)
    dims = dict(sec.dimensoes)
    assert sec.forma == "T"
    assert max(dims["hf_esq"], dims["hf_dir"]) == pytest.approx(0.10)
    assert sec.area == pytest.approx(0.125, rel=1e-12)
    assert sec.iy == pytest.approx(0.0028041667, rel=1e-7)
    assert "K2-MESA-TIPO" not in {d.codigo for d in s.diagnosticos}


def test_capa_de_4_cm_segue_retangular():
    proj, ed, v1 = _caso(capa=0.04)
    _sem_criterio(proj)
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).iy == pytest.approx(0.15 * 0.5 ** 3 / 12, rel=1e-12)


def test_limite_da_capa_e_criterio():
    proj, ed, v1 = _caso(capa=0.10)
    _sem_criterio(proj)
    proj.criterios.append(Criterio("portico_mesa_capa_minima", 0.12, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).forma != "T"
    assert "K2-MESA-TIPO" in {d.codigo for d in s.diagnosticos}
