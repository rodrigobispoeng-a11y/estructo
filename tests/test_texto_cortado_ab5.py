"""AB.5b (06/12/2026, thread «APARÊNCIA E BOTÕES»): nenhum texto cortado na tela em 1366 × 768.

Abre o edifício-exemplo numa janela de 1366 px, passa por todas as etapas e abas do ribbon e pelo painel Propriedades
de pilar e viga, e confere cada botão com texto, rótulo de uma linha e lista suspensa: o texto tem de caber na área
que o widget dá a ele (medida com as métricas da fonte e, nas listas, com o retângulo do campo dado pelo estilo).
Rótulos que cortam de propósito com «…» e dica (RotuloElidido, _RotuloUmaLinha) ficam de fora."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QLabel,
    QStyle,
    QStyleOptionComboBox,
    QToolButton,
)

EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-completo.estr"
# RotuloEncurtavel: «Etapa › Aba» da barra superior, que cede espaço ao título da obra (pedido de 08/11/2026)
CORTAM_DE_PROPOSITO = {"RotuloElidido", "_RotuloUmaLinha", "CampoChave", "CampoSegmentado", "RotuloEncurtavel"}


def _livre_botao(w: QAbstractButton) -> int:
    if isinstance(w, QToolButton):
        estilo = w.toolButtonStyle()
        if estilo in (Qt.ToolButtonStyle.ToolButtonIconOnly, Qt.ToolButtonStyle.ToolButtonFollowStyle) \
                and not w.icon().isNull():
            return 10 ** 6                      # só o ícone aparece
        if estilo == Qt.ToolButtonStyle.ToolButtonTextUnderIcon:
            return w.width() - 4
        if estilo == Qt.ToolButtonStyle.ToolButtonTextBesideIcon:
            return w.width() - w.iconSize().width() - 10
        return w.width() - 8
    return w.width() - 16 - (w.iconSize().width() if not w.icon().isNull() else 0)


def _cortados(janela) -> set[str]:
    achados: set[str] = set()
    for w in janela.findChildren(QAbstractButton) + janela.findChildren(QLabel):
        if not w.isVisible() or w.width() < 4 or type(w).__name__ in CORTAM_DE_PROPOSITO:
            continue
        texto = w.text().replace("&", "")
        if not texto or "<" in texto or "\n" in texto or (isinstance(w, QLabel) and w.wordWrap()):
            continue
        livre = _livre_botao(w) if isinstance(w, QAbstractButton) else w.contentsRect().width()
        if w.fontMetrics().horizontalAdvance(texto) > livre + 1:
            achados.add(f"{type(w).__name__}: {texto}")
    for c in janela.findChildren(QComboBox):
        if not c.isVisible() or not c.currentText() or type(c).__name__ in CORTAM_DE_PROPOSITO:
            continue
        opcao = QStyleOptionComboBox()
        c.initStyleOption(opcao)
        campo = c.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, opcao,
                                         QStyle.SubControl.SC_ComboBoxEditField, c)
        if c.fontMetrics().horizontalAdvance(c.currentText()) > campo.width() + 1:
            achados.add(f"lista: {c.currentText()}")
    return achados


@pytest.mark.skipif(not EXEMPLO.exists(), reason="edifício-exemplo ausente")
def test_nada_cortado_em_1366(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.setGeometry(0, 0, 1366, 728)
    j.show()
    j.definir_projeto(arquivo.abrir(str(EXEMPLO)))
    ed = j.projeto.edificios[0]
    j.abrir_modelador(("pavimento", ed.id, ed.pavimentos[1].id))
    achados: dict[str, str] = {}
    for etapa in ETAPAS:
        j.trocar_etapa(etapa.numero)
        for i in range(j.ribbon.count()):
            if j.ribbon.isTabVisible(i):
                j.ribbon.setCurrentIndex(i)
                qtbot.wait(1)
                for a in _cortados(j):
                    achados.setdefault(a, f"etapa {etapa.numero} › {j.ribbon.tabText(i)}")
    for elemento in (ed.pilares[0], ed.pavimentos[1].vigas[0]):
        j._selecionar_do_3d(frozenset({elemento.id}))
        qtbot.wait(1)
        for a in _cortados(j):
            achados.setdefault(a, f"painel {elemento.nome}")
    assert not achados, "\n".join(f"{onde}: {a}" for a, onde in sorted(achados.items()))
