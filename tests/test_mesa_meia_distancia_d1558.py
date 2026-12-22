"""D-1558 (11/12/2026): o TQS V26 não limita a mesa colaborante pela metade da distância livre até a viga vizinha
(NBR 6118:2023, item 14.6.2.2, b1 ≤ 0,5·b2) nem pelo bordo livre (b3 ≤ b4). Critério `portico_mesa_meia_distancia`:
1 (padrão) segue a NBR; 0 faz como o TQS, só com 0,1·a.

Conta à mão (mesmo arranjo do `test_mesa_limitada_pela_viga_vizinha`): vigas 15 × 50 de 12 m em y = 0 e y = 2, entre
pilares nas pontas (a = ℓ = 12, sem continuidade), laje de 10 cm entre elas.
- b2 = 2,00 − 0,15 = 1,85 (entre faces); 0,1·a = 1,20.
- NBR: b1 = min(1,20; 0,5·1,85 = 0,925) = 0,925.
- Como o TQS: b1 = 0,1·a = 1,20 (passa até da metade do vão livre, como a V113 da OBRA-9 no .POR do TQS).
- Seção da V1 com a aba de 1,20 × 0,10 do lado da laje: alma 0,15·0,50 = 0,075 m² (centro a 0,25 do topo); aba
  1,20·0,10 = 0,12 m² (centro a 0,05); A = 0,195; zc = (0,075·0,25 + 0,12·0,05)/0,195 = 0,024750/0,195;
  Iy = 0,15·0,5³/12 + 0,075·(0,25 − zc)² + 1,20·0,10³/12 + 0,12·(zc − 0,05)².
Bordo livre: viga sozinha com laje de 0,60 até o bordo livre, b4 = 0,60 − 0,075 = 0,525. NBR: b3 = min(1,20; 0,525)
= 0,525. Como o TQS: 1,20 (OBRA-13 V301 0,546 com o bordo a 0,50; OBRA-11 V302 0,530 com o bordo a 0,42).
O ℓ entre os centros dos pilares (12 m): o `_projeto` fixa `portico_mesa_vao_eixo_efetivo` em 0 (D-2315).
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el

from test_portico_espacial import _pilar, _projeto, _secao


def _caso(meia=None, com_vizinha=True):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (12.0, 0.0), (0.0, 2.0), (12.0, 2.0)), start=1):
        _pilar(ed, f"P{i}", x, y, 0.40, 0.20, fund, fund)
    va = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
    cob.vigas.append(va)
    if com_vizinha:
        cob.vigas.append(el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.0), (12.0, 2.0)]))
        y1 = 2.0
    else:
        y1 = 0.60
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, y1), (0.0, y1)], espessura=0.10))
    if meia is not None:
        proj.criterios.append(Criterio("portico_mesa_meia_distancia", meia, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(va.id)
    return s, _secao(s, b)


def _abas(sec):
    d = dict(sec.dimensoes)
    return sorted((d["b_esq"], d["b_dir"]))


def test_nbr_meia_distancia_com_o_criterio_ligado():
    s, sec = _caso(1.0)
    assert _abas(sec) == pytest.approx([0.0, 0.925])
    assert {p.chave: p.valor for p in s.parametros}["portico_mesa_meia_distancia"] == 1.0


def test_padrao_como_o_tqs_d2240():
    """D-2240 (Eng. Rodrigo, 13/12/2026): o padrão passa a ser o do TQS, só 0,1·a (mesmos números do caso 0)."""
    s, sec = _caso()
    assert _abas(sec) == pytest.approx([0.0, 1.20])
    assert {p.chave: p.valor for p in s.parametros}["portico_mesa_meia_distancia"] == 0.0


def test_como_o_tqs_sem_limite_pela_vizinha():
    s, sec = _caso(0.0)
    assert _abas(sec) == pytest.approx([0.0, 1.20])
    zc = (0.075 * 0.25 + 0.12 * 0.05) / 0.195
    iy = 0.15 * 0.5 ** 3 / 12 + 0.075 * (0.25 - zc) ** 2 + 1.20 * 0.10 ** 3 / 12 + 0.12 * (zc - 0.05) ** 2
    assert sec.area == pytest.approx(0.195, rel=1e-12)
    assert sec.iy == pytest.approx(iy, rel=1e-9)
    assert {p.chave: p.valor for p in s.parametros}["portico_mesa_meia_distancia"] == 0.0


@pytest.mark.parametrize("meia, b3", [(1.0, 0.525), (0.0, 1.20), (None, 1.20)])
def test_bordo_livre(meia, b3):
    _s, sec = _caso(meia, com_vizinha=False)
    assert _abas(sec) == pytest.approx([0.0, b3])
