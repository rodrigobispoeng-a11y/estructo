"""Pedido do Eng. Rodrigo (05/12/2026 20h23 Cuiabá, thread «ESTILO DE PLOTAGEM»), para todos os detalhamentos de
armaduras: textos e cotas impressos com 0,20 mm e os ferros da cor 160 (camada FERRO) com 0,40 mm, no PDF e no modo de
plotagem (Ctrl+P) do editor. Oráculo: os valores pedidos."""
import pytest

from estructo.desenho import dxf_documento as dx
from estructo.desenho import saida_folha as sf
from tests.test_muro_estilo_p17m import _doc


def test_espessuras_impressas():
    assert sf.espessura_impressa_mm(0.25, "textos") == pytest.approx(0.20)      # pena padrão: textos e cotas
    assert sf.espessura_impressa_mm(0.40, "ferro") == pytest.approx(0.40)
    assert sf.espessura_impressa_mm(0.35, "ferro") == pytest.approx(0.40)
    assert sf.espessura_impressa_mm(0.35, "arranques") == pytest.approx(0.35)   # FERROLONG não muda
    assert sf.espessura_impressa_mm(0.09, "barras_cortadas") == pytest.approx(0.20)


def test_espessura_do_nivel_do_detalhe():
    doc = _doc()
    assert dx.espessura_do_nivel(doc, "Ferros") == 40
    assert sf.espessura_impressa_do_nivel(doc, "Ferros") == pytest.approx(0.40)
    assert sf.espessura_impressa_do_nivel(doc, "Cotas e rótulos") == pytest.approx(0.20)
    assert sf.espessura_impressa_do_nivel(doc, "Forma no corte") == pytest.approx(0.20)   # contorno da seção em corte


def test_arquivo_dxf_sem_lineweight(tmp_path):
    import ezdxf
    doc = _doc()
    dxf, _rel = dx.exportar(doc, tmp_path / "d.dxf", "cm")
    assert any(e.dxf.lineweight == 40 for e in dxf.modelspace())               # em memória, para o PDF
    assert all(e.dxf.lineweight == -1 for e in ezdxf.readfile(str(tmp_path / "d.dxf")).modelspace())


def test_editor_em_plotagem(qtbot):
    from estructo import planta as pl
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.desenho2d.texto_romans import TextoCad
    doc = _doc()
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    vista.definir_estado_plotagem("formas")
    nivel = {n.nome: n.numero for n in doc.niveis}
    assert vista.caneta_do_nivel(nivel["Ferros"]).widthF() == pytest.approx(pl.altura_no_modelo(0.40, doc.escala))
    assert vista.caneta_do_nivel(nivel["Cotas e rótulos"]).widthF() == pytest.approx(
        pl.altura_no_modelo(0.20, doc.escala))
    textos = [i for i in vista.cena.items() if isinstance(i, TextoCad)]
    assert textos and all(t.espessura_papel is not None and t.espessura_papel[0] in (0.20, sf.ESPESSURA_TITULO_PDF)
                          for t in textos if t.isVisible())
    vista.definir_estado_plotagem("modelador")
    assert all(t.espessura_papel is None for t in vista.cena.items() if isinstance(t, TextoCad))
