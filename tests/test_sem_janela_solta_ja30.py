"""JA.30 (20/12/2026): nenhum widget das janelas é mostrado ainda sem pai. O botão «+n» (valores por
edifício ou pavimento) era mostrado antes de entrar no layout e virava, por um instante, uma janela própria do sistema
(no notebook, 15 linhas «Alterados do padrão» da obra importada: ~0,15 s em `setVisible` e ~0,12 s em `addWidget`)."""
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.criterios import JanelaCriterios


class _Janelas(QObject):
    """Anota todo widget que é mostrado como janela (sem pai) e não é uma janela de verdade da tela."""

    def __init__(self) -> None:
        super().__init__()
        self.soltos: list[str] = []

    def eventFilter(self, obj, evento) -> bool:    # noqa: N802 (Qt)
        if evento.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() \
                and (obj.objectName() in ("outrosEscopos", "marcaAlterado", "chipUnidades", "subtituloFerramenta")
                     or obj.objectName().startswith("linhaCriterio_")):
            self.soltos.append(obj.objectName())
        return False


def test_alterados_por_edificio_sem_janela_solta(qtbot):
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    projeto = Projeto(obra=Obra("X"), edificios=[e], criterios=[
        Criterio("gama_c", 1.5, "edifício", e.id), Criterio("gama_s", 1.2, "edifício", e.id),
        Criterio("flecha_denominador", 300.0, "pavimento", e.pavimentos[0].id)])
    filtro = _Janelas()
    QApplication.instance().installEventFilter(filtro)
    try:
        j = JanelaCriterios(projeto, so_alterados=True)
        qtbot.addWidget(j)
        j.show()
        qtbot.waitExposed(j)
    finally:
        QApplication.instance().removeEventFilter(filtro)
    assert filtro.soltos == []
    linhas = j.cartoes.linhas
    assert set(linhas) == {"gama_c", "gama_s", "flecha_denominador"}
    assert all(not linha.outros.isHidden() and linha.outros.text() == "+1" for linha in linhas.values())


def test_faixa_e_cabecalho_das_ferramentas_sem_janela_solta(qtbot):
    """O selo de unidades da faixa (FaixaInfo) e o subtítulo do cabeçalho das calculadoras tinham o mesmo defeito
    (achado com `medir_aberturas.py` SOLTAS=1: 18 selos em 9 calculadoras)."""
    from estructo_ui.ferramenta_isolada import CabecalhoFerramenta, FaixaInfo
    filtro = _Janelas()
    QApplication.instance().installEventFilter(filtro)
    try:
        faixa = FaixaInfo("Cálculo isolado", "cm · tf · tf·m")
        cabecalho = CabecalhoFerramenta("Muro", "Muro em L")
        for w in (faixa, cabecalho):
            qtbot.addWidget(w)
            w.show()
    finally:
        QApplication.instance().removeEventFilter(filtro)
    assert filtro.soltos == []
    assert not faixa.selo.isHidden() and not cabecalho.subtitulo.isHidden()
    vazia = FaixaInfo("Sem selo")
    qtbot.addWidget(vazia)
    assert vazia.selo.isHidden()
