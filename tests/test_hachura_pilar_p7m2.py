"""P.7m2: hachura do pilar mais clara e por baixo do contorno (pedidos do Eng. Rodrigo de 15/11/2026, 01h36 e 02h15
Cuiabá: «a hachura do pilar não é recuada do contorno. É só a ordem da hachura que fica abaixo da linha do contorno»).

Oráculo: a sapata padrão da janela tem o pilar P1 de 40 × 40 cm centrado na origem, a 1:25 (era 1:50 até 21/11/2026). No DXF da vista (mm do
modelo) o contorno e a hachura vão de −200 a +200 (sem recuo), e a hachura vem antes do contorno no espaço do modelo
(desenhada primeiro, o traço fica por cima), como o SOLID antes da polilinha na referência 004. Cores: ACI 9 no DXF
(camada HACHURA da referência 004) e RGB (235, 242, 242) no PDF e na tela (referência 006).
"""
from estructo.desenho import saida_folha as sf
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas

POR_NIVEL = dict(camadas_do_escritorio=False)      # camadas por nível (N254), para achar o pilar


def _doc():
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    return sd.novo(dados_iniciais())


def test_hachura_no_contorno_e_por_baixo_dele():
    doc = _doc()
    assert doc.escala == 25          # detalhes de sapata preferencialmente a 1:25 (Eng. Rodrigo, 21/11/2026)
    ordem = list(sf.dxf_da_vista(doc, CriteriosPranchas(**POR_NIVEL)).modelspace())
    pilar = [e for e in ordem if e.dxf.layer.startswith("N254")]
    (h,) = [e for e in pilar if e.dxftype() == "HATCH"]
    (contorno,) = [e for e in pilar if e.dxftype() == "LWPOLYLINE" and len(list(e.get_points())) == 4]
    pts = [(v[0], v[1]) for p in h.paths for v in p.vertices]
    assert sorted({round(abs(c), 6) for p in pts for c in p}) == [200.0]
    assert sorted({round(abs(c), 6) for p in contorno.get_points() for c in p[:2]}) == [200.0]
    assert h.dxf.color == 9
    primeiro_nao_hachura = next(k for k, e in enumerate(ordem) if e.dxftype() not in ("HATCH", "SOLID"))
    assert all(e.dxftype() in ("HATCH", "SOLID") for e in ordem[:primeiro_nao_hachura])
    assert ordem.index(h) < ordem.index(contorno)


def test_cor_da_hachura_no_pdf_e_criterios():
    doc = _doc()
    (h,) = [e for e in sf.dxf_da_vista(doc, CriteriosPranchas(**POR_NIVEL)).modelspace()
            if e.dxftype() == "HATCH" and e.dxf.layer.startswith("N254")]
    assert sf.cor_da_hachura(h) == "#EBF2F2"
    assert sf.cor_da_hachura(h, CriteriosPranchas(cor_hachura_pilar_pdf="#DDDDDD")) == "#DDDDDD"
    (h2,) = [e for e in sf.dxf_da_vista(doc).modelspace() if e.dxftype() == "HATCH" and e.dxf.layer == "HACHURA"]
    assert sf.cor_da_hachura(h2) == "#EBF2F2"                 # no padrão do escritório: pela camada HACHURA
    assert validar_criterios_pranchas(CriteriosPranchas()) == []
    assert "cor_hachura_pilar_pdf" in dict(validar_criterios_pranchas(CriteriosPranchas(cor_hachura_pilar_pdf="cinza")))
