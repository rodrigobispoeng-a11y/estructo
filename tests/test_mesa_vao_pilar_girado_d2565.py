"""D-2565 (VI.11d2s, 22/12/2026): no pilar girado, o eixo efetivo que dá o ℓ da mesa colaborante sai da face cortada pelo
eixo da viga, não da projeção dos cantos.

Oráculo: FOR0006MSE.GRE da Cobertura do EST-OP-TRANS-5, TQS V25 (só no material privado), vigas 15 × 50, P8 30 × 60 a 45°:
os nós da V5 e da V7 ficam a 0,0621 do centro do P8 (0,30/2/cos 45° − 0,3·0,50 = 0,21213 − 0,15), e as mesas são
- V5, vãos de 6,00 m junto ao P8, contínua dos dois lados: bf 0,8625 = 0,15 + 2·0,1·0,60·(6,00 − 0,0621);
- V7, um lado contínuo, P3 30° na outra ponta sem afastar o nó: bf 1,041 = 0,15 + 2·0,1·0,75·(6,00 − 0,0621).
Conta à mão do caso: a viga da D-2315 (15 × 50, 12 m, pilares de 40 cm, sem continuidade), com o P2 de 30 × 60 a 45°:
ℓ = 12,00 − 0,05 − 0,06213 = 11,88787; b1 = 0,1·ℓ = 1,188787. Pela projeção dos cantos seria 12,00 − 0,05 − 0,16820."""
import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el

from test_portico_espacial import _pilar, _projeto, _secao


def test_conta_das_mesas_lidas_no_tqs():
    ell = 6.0 - (0.15 / math.cos(math.radians(45.0)) - 0.3 * 0.50)
    assert 0.15 + 0.2 * 0.60 * ell == pytest.approx(0.8625, abs=1e-4)
    assert 0.15 + 0.2 * 0.75 * ell == pytest.approx(1.041, abs=5e-4)


def test_mesa_com_o_pilar_a_45_graus():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (12.0, 0.0), (0.0, 2.0), (12.0, 2.0)), start=1):
        _pilar(ed, f"P{i}", x, y, 0.40, 0.20, fund, fund)
    p2 = ed.pilares[1]
    p2.angulo = math.radians(45.0)
    for lance in p2.lances:
        lance.b, lance.h = 0.30, 0.60
    va = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
    cob.vigas += [va, el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.0), (12.0, 2.0)])]
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 2.0), (0.0, 2.0)], espessura=0.10))
    proj.criterios = [c for c in proj.criterios if c.chave != "portico_mesa_vao_eixo_efetivo"]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(va.id)
    d = dict(_secao(s, b).dimensoes)
    assert sorted((d["b_esq"], d["b_dir"])) == pytest.approx([0.0, 1.188787], abs=1e-5)


def test_pilar_em_l_fica_com_a_projecao():
    poli = ((0.0, -0.1), (0.6, -0.1), (0.6, 0.1), (0.2, 0.1), (0.2, 0.7), (0.0, 0.7))
    assert portico._corte_no_contorno([(-3.0, 0.5), (3.0, 0.5)], 3.1, poli) is None
