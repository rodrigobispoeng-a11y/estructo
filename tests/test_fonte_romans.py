"""Pedido do Eng. Rodrigo de 16/11/2026 (cartão «Tela, DXF e PDF»): todos os textos dos desenhos em Romans, como nos
exemplos do escritório. A fonte de traço único é a Roman Simplex de Hershey (a origem do romans.shx), em LFF."""
import pytest

from estructo.desenho import fonte_romans as fr


def test_tracos_na_base_e_altura_das_maiusculas():
    polis, largura = fr.tracos_do_texto("E", 2.0)
    ys = [y for pl in polis for _x, y in pl]
    assert min(ys) == pytest.approx(0.0, abs=1e-9) and max(ys) == pytest.approx(2.0)   # «E» da base ao topo
    assert largura > 0 and fr.largura_do_texto("EE", 2.0) > 2 * largura                 # o espaço entre letras


def test_acentos_cedilha_e_diametro_tem_traco_proprio():
    for c in "ÃÇÉÔÕÍáçãõêíóúØø°":
        polis, _ = fr.tracos_do_texto(c)
        assert polis and polis != fr.tracos_do_texto("?")[0], c
    a_til, _ = fr.tracos_do_texto("Ã")
    assert max(y for pl in a_til for _x, y in pl) > 1.0                                 # o til acima do A


def test_padrao_dos_desenhos_e_romans():
    from estructo.modelo.elementos import FONTE_PADRAO, FONTE_PADRAO_COTA, fonte_na_tela
    assert FONTE_PADRAO == FONTE_PADRAO_COTA == "Romans"
    assert fonte_na_tela("Romans") == (fr.NOME_NA_TELA, False)


def test_pdf_resolve_romans_shx_pela_fonte_do_estructo():
    from ezdxf.fonts import fonts
    fr.registrar_no_ezdxf()
    nome = fonts.resolve_shx_font_name("romans.shx", "lst")
    assert nome == "romans.lff"
    assert isinstance(fonts.make_font(nome, 2.5), fonts.LibreCadFont)


def test_dxf_do_documento_grava_textos_e_cotas_em_romans(tmp_path):
    import ezdxf
    from estructo.desenho import documento as dd
    from estructo.desenho import dxf_documento as dxd
    from estructo.modelo.elementos import DesenhoPlanta as Anotacao
    doc = dd.DocumentoDesenho(escala=50, niveis=[dd.NivelDesenho(7, "Textos")], objetos=[
        dd.ObjetoDesenho(nivel=7, anotacao=Anotacao(tipo="Texto", pontos=[(0.0, 0.0)], texto="CORTE A-A",
                                                     altura_texto=2.5))])
    caminho = tmp_path / "d.dxf"
    dxd.exportar(doc, caminho)
    textos = list(ezdxf.readfile(caminho).modelspace().query("TEXT"))
    assert textos and all(t.dxf.style == "Romans" for t in textos)


def test_texto_da_tela_desenha_os_tracos(qtbot):
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtWidgets import QGraphicsScene
    from estructo_ui.desenho2d.texto_romans import TextoCad
    cena = QGraphicsScene()
    t = TextoCad("N1 Ø10 C=120")
    f = QFont(fr.NOME_NA_TELA)
    f.setPixelSize(40)
    t.setFont(f)
    t.setBrush(QColor("#FFFF00"))
    cena.addItem(t)
    r = t.boundingRect()
    assert r.width() == pytest.approx(fr.largura_do_texto("N1 Ø10 C=120", t._medidas()[0]))
    img = QImage(int(r.width()) + 4, int(r.height()) + 4, QImage.Format.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    cena.render(p)
    p.end()
    amarelos = sum(1 for x in range(img.width()) for y in range(img.height())
                   if QColor(img.pixel(x, y)).red() > 100 and QColor(img.pixel(x, y)).blue() < 80)
    assert amarelos > 50
