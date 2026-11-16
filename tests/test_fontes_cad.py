"""Pedido de 11/11/2026 20h19: fontes de CAD Romans, Simplex, Romans_IV25, Technic e TechnicBold nos textos, nas cotas e
nos estilos de anotação (DUVIDAS D-75: na tela, a família TrueType parecida; o nome SHX fica gravado)."""
from __future__ import annotations

import pytest

from estructo.modelo.elementos import FONTES_CAD, FONTES_DESENHO, DesenhoPlanta, fonte_na_tela, validar_desenho

NOVAS = ("Romans", "Simplex", "Romans_IV25", "Technic", "TechnicBold")


def test_as_cinco_fontes_entram_na_lista_e_validam():
    assert all(f in FONTES_DESENHO for f in NOVAS) and set(NOVAS) <= set(FONTES_CAD)
    for f in NOVAS:
        assert not validar_desenho(DesenhoPlanta("Texto", "T1", pontos=[(0.0, 0.0)], texto="A", fonte=f), "d")
    # pedido de 11/11/2026 21h23: a TechnicBold é o arquivo techbold.shx da família Technic
    assert {FONTES_CAD[f][0] for f in NOVAS} == {"romans.shx", "simplex.shx", "romans_iv25.shx", "technic.shx",
                                                  "techbold.shx"}


def test_shx_mais_usadas_em_desenho_tecnico():
    """Pedido de 11/11/2026 21h23: as SHX do AutoCAD e as ISO 3098 que ficaram na pasta de fontes."""
    arquivos = {a for a, _f, _n in FONTES_CAD.values()}
    for a in ("txt.shx", "monotxt.shx", "romand.shx", "romanc.shx", "romant.shx", "isocp.shx", "isoct.shx",
              "complex.shx", "italic.shx"):
        assert a in arquivos
    assert fonte_na_tela("") == ("Romans", False)                      # sem nome: a padrão (Romans desde 16/11/2026)


def test_fonte_na_tela():
    assert fonte_na_tela("TechnicBold") == ("Arial", True)
    assert fonte_na_tela("Romans") == ("Romans", False)                # traços da Roman Simplex (16/11/2026)
    assert fonte_na_tela("Calibri") == ("Calibri", False)


def test_estilo_de_cota_aceita_fonte_cad():
    from estructo.estilo_planta import EstiloPlanta
    est = EstiloPlanta()
    est.cota_fonte = "Simplex"
    assert not any("fonte" in e for e in est.validar())


@pytest.mark.parametrize("fonte", ["TechnicBold", "Romans_IV25"])
def test_texto_com_fonte_cad_na_planta_e_na_janela(qtbot, fonte):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.texto_flutuante import CaixaTextoFlutuante
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    d = DesenhoPlanta("Texto", "T9", pontos=[(2.0, 2.0)], texto="DETALHE", fonte=fonte)
    assert janela._executar_dominio(cm.criar(ed, d, tipo.id))
    textos = [i for i in planta.itens_desenho[d.id] for i in [i, *i.childItems()]
              if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos
    familia, negrito = fonte_na_tela(fonte)
    assert all(t.font().family() == familia and t.font().bold() == negrito for t in textos)
    caixa = CaixaTextoFlutuante(d, "#FFFFFF")
    qtbot.addWidget(caixa)
    assert caixa.fonte.currentText() == fonte
    assert [caixa.fonte.itemText(k) for k in range(caixa.fonte.count())] == list(FONTES_DESENHO)
