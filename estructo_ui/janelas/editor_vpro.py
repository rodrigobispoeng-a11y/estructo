"""VP.8 (06/12/2026): o detalhamento da calculadora protendida no editor de armaduras, com a passiva e os cabos juntos.

Pedido do Eng. Rodrigo (06/12/2026): «quero ver a armadura passiva junto com a elevação dos cabos; quero ver os botões
de edição das elevações, de ajuste de traçado, como no FNSvigas». O documento é o da viga protendida do modelo
(`protensao.vpro.documento_viga`: passiva das vigas de concreto armado e, abaixo, os cabos) e a janela é o mesmo
editor de armaduras (`EdicaoDocumento`), que abre na aba «Protensão» com as ferramentas do editor de cabos do VigaCalc.
A passiva se edita à mão (sem modelo, os pedidos que mudam a viga do modelo não se aplicam). Sem modelo por trás, os pedidos da aba vão à calculadora (`aplicar_no_modelo`): «Elevação do cabo» e «Trecho reto do
cabo» mudam o traçado do cabo ativo (a calculadora recalcula: tensões, perdas e passiva se refazem); eixos, seções,
cotas, ancoragens e curvas mudam só o detalhe. Ctrl+Z volta a ação da calculadora.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from estructo.protensao import vpro
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.folha.edicao_documento import EdicaoDocumento


class JanelaEditorVPro(EdicaoDocumento, QDialog):
    TITULO_CONFIRMAR = "Detalhamento da viga protendida"

    def __init__(self, calculadora, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("editorVPro")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
        self.resize(1280, 800)
        self.calc = calculadora
        self.ativo = calculadora.viga.cabos[0].nome if calculadora.viga.cabos else ""
        self.cabos_ao_abrir = [vpro.copiar_cabo(c, c.nome) for c in calculadora.viga.cabos]
        self.pilha: list[tuple] = []           # (cabos, ajustes, ativo) antes de cada ação da aba «Protensão»
        doc = self._documento()
        self.original = doc
        self.documento = doc
        coluna = QVBoxLayout(self)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Cabo"))
        self.seletor_cabo = QComboBox()
        self.seletor_cabo.setObjectName("seletorCabo")
        self.seletor_cabo.setToolTip("O cabo que as ferramentas da aba «Protensão» editam (os outros vêm abaixo dele)")
        self.seletor_cabo.addItems([c.nome for c in calculadora.viga.cabos])
        self.seletor_cabo.activated.connect(lambda _i: self._trocar_cabo(self.seletor_cabo.currentText()))
        topo.addWidget(self.seletor_cabo)
        self.vista = VistaDocumento(copy.deepcopy(doc))
        self.vista.setObjectName("vistaEditorVPro")
        self.montar_edicao(coluna, topo)
        self.vista.desfazer_externo = self.desfazer_acao
        rodape = QHBoxLayout()
        exportar = QPushButton("Exportar DXF…")
        exportar.setObjectName("exportarDxf")
        exportar.clicked.connect(self.exportar_dxf)
        rodape.addWidget(exportar)
        rodape.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._titulo()
        self.vista.enquadrar()

    # --- documento --------------------------------------------------------------------------------------------------
    def _documento(self):
        c = self.calc
        return vpro.documento_viga(c.res, c.passiva, c.ajustes_cabos, self.ativo, c.viga.nome)

    def _titulo(self) -> None:
        self.setWindowTitle(f"Detalhamento - {self.calc.viga.nome} (passiva e cabos)")

    def trocar_documento(self, doc) -> None:
        """O detalhe refeito nesta janela, com o mesmo zoom e centro."""
        vista = self.vista.estado_da_vista()
        self.original = self.documento = doc
        self.vista.abrir(copy.deepcopy(doc))
        self.preparar_documento_no_editor()
        self.vista.restaurar_vista(vista)
        self.vista.desfazer_externo = self.desfazer_acao
        for refazer in ("_listar_niveis", "_conferir"):
            getattr(self, refazer)()
        self.vista.documentoMudou.emit()

    def refazer(self) -> bool:
        if self.calc.res is None:
            self.mensagem.setText(f"Sem cálculo: {self.calc.erro or 'verifique os dados'}")
            return False
        try:
            self.trocar_documento(self._documento())
        except (ValueError, vpro.ErroVPro) as erro:
            self.mensagem.setText(str(erro))
            return False
        return True

    def _trocar_cabo(self, nome: str) -> None:
        if nome and nome != self.ativo:
            self.ativo = nome
            self.refazer()

    # --- pedidos da aba «Protensão» ------------------------------------------------------------------------------
    def aplicar_no_modelo(self, _janela=None) -> bool:
        """O pedido da aba «Protensão» vai à calculadora (não há modelo): ação aplicada, recálculo e detalhe refeito.
        Os outros pedidos ao modelo (estribos, grampos, furos...) não se aplicam à calculadora."""
        acao = getattr(self, "protensao_pedido", None)
        diagramas = getattr(self, "diagramas_pedido", False)
        self.limpar_pedidos_do_modelo()
        self.diagramas_pedido = False
        if diagramas:
            return self.diagramas_da_protendida()
        if not acao:              # pedido já aplicado, ou um dos que só valem no modelo (estribos, grampos, furos...)
            return False
        calc = self.calc
        antes = ([vpro.copiar_cabo(c, c.nome) for c in calc.viga.cabos], copy.deepcopy(calc.ajustes_cabos),
                 self.ativo)
        try:
            if acao.get("tipo") == "restaurar_cabo":
                cabos = [vpro.copiar_cabo(c, c.nome) for c in self.cabos_ao_abrir]
                ajustes = calc.ajustes_cabos
            else:
                cabos, ajustes = vpro.aplicar_acao(calc.viga, calc.ajustes_cabos, self.ativo, acao, calc.r_min,
                                                   calc.cobrimento)
        except (ValueError, vpro.ErroVPro) as erro:
            self.mensagem.setText(str(erro))
            return False
        self.pilha.append(antes)
        calc.ajustes_cabos = ajustes
        if [c.elevacao for c in cabos] != [c.elevacao for c in antes[0]]:
            calc.aplicar_cabos(cabos)                     # traçado novo: a calculadora recalcula
        ok = self.refazer()
        if ok and acao.get("tipo") == "cabo":
            self.mensagem.setText(f"Traçado do {self.ativo} alterado; o cálculo foi refeito "
                                  f"({'atende' if calc.res is not None and calc.res.ok_servico else 'não atende: ver a árvore'})")
        return ok

    def desfazer_acao(self) -> bool:
        """Ctrl+Z sem edição à mão por desfazer: volta a última ação da aba «Protensão» (cabos e ajustes)."""
        if not self.pilha:
            return False
        cabos, ajustes, ativo = self.pilha.pop()
        self.calc.ajustes_cabos = ajustes
        self.ativo = ativo
        if [c.elevacao for c in cabos] != [c.elevacao for c in self.calc.viga.cabos]:
            self.calc.aplicar_cabos(cabos)
        return self.refazer()

    def diagramas_da_protendida(self) -> bool:
        """«Diagramas» da aba Protensão: a janela da calculadora, que mostra os diagramas, vem para a frente."""
        if self.calc.isMinimized():
            self.calc.showNormal()
        self.calc.raise_()
        self.calc.activateWindow()
        return True

    # --- DXF ------------------------------------------------------------------------------------------------------
    def exportar_dxf(self) -> bool:
        from PySide6.QtWidgets import QFileDialog

        from estructo.desenho import dxf_documento as dx
        self.vista.ativar_selecionar()
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", f"{self.vista.doc.nome or 'viga'}.dxf",
                                                 "Desenho DXF (*.dxf)")
        if not caminho:
            return False
        try:
            _dxf, rel = dx.exportar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"DXF gravado em {caminho}. {rel.resumo()}")
        return True
