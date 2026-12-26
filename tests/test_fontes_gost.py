"""Pedido de 11/11/2026 21h22: as fontes GOST como padrão dos desenhos. As OpenGost Type A e B (SIL OFL 1.1) vão com o
programa, com a licença ao lado; a GOST 2.304 e a GOST type A não (D-80)."""
from __future__ import annotations

from pathlib import Path

from estructo.modelo import elementos as el

PASTA = Path(__file__).parents[1] / "estructo_ui" / "tema" / "fontes"


def test_arquivos_e_licenca_vao_com_o_programa():
    assert (PASTA / "OpenGostTypeA-Regular.ttf").is_file() and (PASTA / "OpenGostTypeB-Regular.ttf").is_file()
    texto = (PASTA / "OFL.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE" in texto.upper()
    assert not list(PASTA.glob("gost_2.304*")) and not list(PASTA.glob("GOST_A*"))      # sem licença de distribuição


def test_padrao_do_modelo_e_gost():
    from estructo.desenho.estilos_anotacao import EstiloAnotacao
    from estructo.estilo_planta import EstiloPlanta
    # decisão do Eng. Rodrigo de 16/11/2026 (cartão «Tela, DXF e PDF»): todos os textos em Romans; as GOST seguem
    # na lista de fontes do desenho
    assert el.FONTE_PADRAO == "Romans" and el.FONTES_DESENHO[0] == "OpenGost Type A TT"
    assert el.DesenhoPlanta("Texto", "T1", pontos=[(0.0, 0.0)], texto="A").fonte == el.FONTE_PADRAO
    assert EstiloPlanta().cota_fonte == el.FONTE_PADRAO_COTA == "Romans"      # cotas: Romans (21h31)
    assert EstiloAnotacao("x").fonte == el.FONTE_PADRAO


def test_qt_registra_as_opengost(qtbot):
    from PySide6.QtGui import QFont, QFontDatabase, QFontInfo
    from estructo_ui.tema.qt import registrar_fontes
    familias = registrar_fontes()
    assert {"OpenGost Type A TT", "OpenGost Type B TT"} <= set(familias)
    assert "OpenGost Type B TT" in QFontDatabase.families()
    assert QFontInfo(QFont("OpenGost Type A TT")).family() == "OpenGost Type A TT"   # não caiu na fonte vizinha
    assert registrar_fontes() == familias                                           # chamar de novo não duplica


def test_planta_desenha_os_titulos_em_romans(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    assert planta._fonte_base().family() == "Romans"                   # 16/11/2026


ACENTOS = "ÁÀÂÃÇÉÊÍÓÔÕÚÜáàâãçéêíóôõúü"


def test_a_padrao_tem_os_acentos_do_portugues(qtbot):
    """Oráculo: a tabela de caracteres dos arquivos (conferida com fontTools em 11/11/2026): a Type A tem todos os
    acentos; a Type B não tem nenhum (por isso não é a padrão)."""
    from PySide6.QtGui import QRawFont
    pasta = Path(__file__).parents[1] / "estructo_ui" / "tema" / "fontes"
    arquivo = {"OpenGost Type A TT": "OpenGostTypeA-Regular.ttf", "OpenGost Type B TT": "OpenGostTypeB-Regular.ttf"}
    tem = lambda familia, c: QRawFont(str(pasta / arquivo[familia]), 12.0).supportsCharacter(ord(c))   # noqa: E731
    assert all(tem("OpenGost Type A TT", c) for c in ACENTOS)
    assert not any(tem("OpenGost Type B TT", c) for c in "ÇÃÔ")
