"""Prévia do detalhe na vista principal (pedido do Eng. Rodrigo, 14/11/2026): o desenho ocupa quase toda a área livre
da vista. Oráculo: a figura tem a largura e a altura da área livre (`area_da_previa`), e o desenho cobre ≥ 90 % da
dimensão que limita (margem de 2 % de cada lado, proporção mantida)."""
from __future__ import annotations

from tests.test_detalhes_arvore_p7i import _com_detalhes


def test_previa_ocupa_quase_toda_a_area(qtbot):
    from PySide6.QtGui import QColor

    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.sapata import dados_iniciais
    from estructo_ui.tema import CORES
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1600, 950)
    j.show()
    projeto, e, _ = _com_detalhes()
    doc = sd.novo(dados_iniciais())
    e.documentos.append(doc)
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
    vista = j.vista_principal
    from estructo_ui.navegador import produto_do_detalhe
    from estructo.desenho import arvore_detalhes as ad
    alvo = next(produto_do_detalhe(d, "Torre").alvo for d in ad.detalhes_da_pasta(e, "fundacoes")
                if d.documento_id == doc.id)
    vista.mostrar(alvo)
    largura, altura = vista.area_da_previa()

    def no_tamanho():                                     # a prévia acompanha o tamanho da vista (redimensionar)
        f = vista.figura.pixmap()
        t = f.deviceIndependentSize()
        return (round(t.width()), round(t.height())) == vista.area_da_previa()
    qtbot.waitUntil(no_tamanho, timeout=3000)
    largura, altura = vista.area_da_previa()
    figura = vista.figura.pixmap()
    assert largura > 600 and altura > 400
    imagem = figura.toImage()
    fundo = QColor(CORES.fundo_vista).name()
    xs, ys = [], []
    for x in range(0, imagem.width(), 3):
        for y in range(0, imagem.height(), 3):
            if imagem.pixelColor(x, y).name() != fundo:
                xs.append(x)
                ys.append(y)
    ocupa = max((max(xs) - min(xs)) / imagem.width(), (max(ys) - min(ys)) / imagem.height())
    assert ocupa >= 0.90
