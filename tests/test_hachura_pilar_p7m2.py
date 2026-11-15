"""P.7m2: hachura do pilar mais clara e recuada do contorno (pedido do Eng. Rodrigo de 15/11/2026 01h36 Cuiabá).

Oráculo à mão: a sapata padrão da janela tem o pilar P1 de 40 × 40 cm centrado na origem, a 1:50. No DXF da vista
(mm do modelo) o contorno vai de −200 a +200. Com o recuo de 0,3 mm de papel (D-347), a hachura recua 0,3 × 50 = 15 mm
do modelo: −185 a +185. Com recuo 0, fica no contorno (±200). Cores: ACI 9 no DXF (camada HACHURA da referência 004)
e RGB (235, 242, 242) no PDF e na tela (referência 006).
"""
import pytest

from estructo.desenho import saida_folha as sf
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas


def _doc():
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    return sd.novo(dados_iniciais())


def _hachura_e_contorno(dxf):
    pilar = [e for e in dxf.modelspace() if e.dxf.layer.startswith("N254")]
    (h,) = [e for e in pilar if e.dxftype() == "HATCH"]
    (contorno,) = [e for e in pilar if e.dxftype() == "LWPOLYLINE" and len(list(e.get_points())) == 4]
    pts = [(v[0], v[1]) for p in h.paths for v in p.vertices]
    return h, pts, [(p[0], p[1]) for p in contorno.get_points()]


def test_hachura_recuada_do_contorno():
    doc = _doc()
    assert doc.escala == 50
    h, pts, contorno = _hachura_e_contorno(sf.dxf_da_vista(doc))
    assert sorted({round(abs(c), 6) for p in contorno for c in p}) == [200.0]
    assert sorted({round(abs(c), 6) for p in pts for c in p}) == [pytest.approx(185.0)]
    assert h.dxf.color == 9
    _, sem_recuo, _ = _hachura_e_contorno(sf.dxf_da_vista(doc, CriteriosPranchas(recuo_hachura_pilar=0.0)))
    assert sorted({round(abs(c), 6) for p in sem_recuo for c in p}) == [200.0]


def test_cor_da_hachura_no_pdf_e_criterios():
    doc = _doc()
    h, _, _ = _hachura_e_contorno(sf.dxf_da_vista(doc))
    assert sf.cor_da_hachura(h) == "#EBF2F2"
    assert sf.cor_da_hachura(h, CriteriosPranchas(cor_hachura_pilar_pdf="#DDDDDD")) == "#DDDDDD"
    assert validar_criterios_pranchas(CriteriosPranchas()) == []
    erros = dict(validar_criterios_pranchas(CriteriosPranchas(cor_hachura_pilar_pdf="cinza", recuo_hachura_pilar=-1)))
    assert "cor_hachura_pilar_pdf" in erros and "recuo_hachura_pilar" in erros
