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
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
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
from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto


class JanelaEditorVPro(EdicaoDocumento, QDialog):
    TITULO_CONFIRMAR = "Detalhamento da viga protendida"
    # «Ferros em 3D», o mesmo do editor dos detalhes do projeto (P.4e2, W.8)
    abrir_3d = JanelaDocumentoProjeto.abrir_3d
    _deslocar_3d = JanelaDocumentoProjeto._deslocar_3d
    _janela_3d_fechada = JanelaDocumentoProjeto._janela_3d_fechada
    _selecao_para_3d = JanelaDocumentoProjeto._selecao_para_3d
    _documento_mudou_3d = JanelaDocumentoProjeto._documento_mudou_3d
    _aplicar_proposta = JanelaDocumentoProjeto._aplicar_proposta

    def __init__(self, calculadora, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("editorVPro")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
        self.resize(1280, 800)
        self.calc = calculadora
        self.ativo = calculadora.viga.cabos[0].nome if calculadora.viga.cabos else ""
        self.cabos_ao_abrir = [vpro.copiar_cabo(c, c.nome) for c in calculadora.viga.cabos]
        self.pilha: list[tuple] = []           # (cabos, ajustes, ativo, edições da passiva) antes de cada ação
        doc = self._documento()
        self.gerado = copy.deepcopy(doc)       # o detalhe do cálculo, base para reaplicar a edição à mão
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
        # «Calcular e detalhar a fretagem» (Eng. Rodrigo, 06/12/2026): o U atrás das placas, como na viga do modelo
        self.marca_fretagem = QCheckBox("Calcular e detalhar a fretagem")
        self.marca_fretagem.setObjectName("fretagemAutomatica")
        self.marca_fretagem.setChecked(bool(calculadora.fretagem))
        self.marca_fretagem.toggled.connect(self._fretagem)
        topo.addWidget(self.marca_fretagem)
        self.vista = VistaDocumento(copy.deepcopy(doc))
        self.vista.setObjectName("vistaEditorVPro")
        self.montar_edicao(coluna, topo)
        self.vista.desfazer_externo = self.desfazer_acao
        rodape = QHBoxLayout()
        exportar = QPushButton("Exportar DXF…")
        exportar.setObjectName("exportarDxf")
        exportar.clicked.connect(self.exportar_dxf)
        rodape.addWidget(exportar)
        # «Ferros em 3D» do editor das vigas: passiva, cordoalhas, ancoragens realistas do VigaCalc e fretagem
        self.janela_3d = None
        self.colocacao = None
        self.botao_3d = QPushButton("Ferros em 3D")
        self.botao_3d.setObjectName("ferrosEm3d")
        self.botao_3d.setToolTip("Passiva, cordoalhas, ancoragens e fretagem em 3D, com os avisos de colisão")
        self.botao_3d.clicked.connect(self.abrir_3d)
        rodape.addWidget(self.botao_3d)
        self.vista.documentoMudou.connect(self._documento_mudou_3d)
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
        return vpro.documento_viga(c.res, c.passiva, c.ajustes_cabos, self.ativo, c.viga.nome,
                                   edicoes=c.edicoes_passiva, fretagem=c.fretagem)

    def _fretagem(self, ligada: bool) -> None:
        self.calc.fretagem = bool(ligada)
        self.refazer()

    def _viga_do_detalhe(self):
        """A «viga» do detalhe para as ferramentas do editor comum das vigas (pedido do Eng. Rodrigo, 06/12/2026: a
        passiva se edita como a de uma viga sem protensão): os campos que elas leem, com as edições da calculadora."""
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        if not ap.get("viga_id") or ap.get("elevacao_topo") is None:
            return None, None
        v, e = self.calc.viga, self.calc.edicoes_passiva
        return None, SimpleNamespace(id=ap["viga_id"], nome=v.nome, b=v.secao.bw / 100.0, h=v.secao.h / 100.0,
                                     tipo_estribo=e["tipo_estribo"], bitolas_impostas=dict(e["bitolas_impostas"]),
                                     edicoes_armadura=list(e["edicoes_armadura"]),
                                     cortes_extras=list(e["cortes_extras"]), furos=[])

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
            novo = self._documento()
        except (ValueError, vpro.ErroVPro) as erro:
            self.mensagem.setText(str(erro))
            return False
        gerado = copy.deepcopy(novo)
        editado = self.vista.doc
        if editado.objetos != self.gerado.objetos:
            # a edição à mão volta no detalhe refeito, como no editor das vigas do modelo (27/11/2026)
            from estructo.aplicacoes import reaplicar_edicao as ra
            try:
                r = ra.reaplicar(self.gerado, editado, novo)
            except Exception as erro:    # noqa: BLE001 (o detalhe refeito entra mesmo assim; a edição vira aviso)
                self.mensagem.setText(f"Edição à mão não reaplicada ({type(erro).__name__}: {erro})")
            else:
                novo.objetos, novo.niveis, novo.escala = r.objetos, r.niveis, r.escala
        self.gerado = gerado
        self.trocar_documento(novo)
        return True

    def calculadora_mudou(self) -> None:
        """Cabos ou etapas mudados na calculadora com o detalhe aberto: a lista, a base do «Restaurar» e o desenho são os de agora."""
        nomes = [c.nome for c in self.calc.viga.cabos]
        self.cabos_ao_abrir = [vpro.copiar_cabo(c, c.nome) for c in self.calc.viga.cabos]
        self.pilha.clear()                     # as ações guardadas voltariam aos cabos de antes
        self.seletor_cabo.clear()
        self.seletor_cabo.addItems(nomes)
        if self.ativo not in nomes:
            self.ativo = nomes[0] if nomes else ""
        self.seletor_cabo.setCurrentText(self.ativo)
        self.refazer()

    def _trocar_cabo(self, nome: str) -> None:
        if nome and nome != self.ativo:
            self.ativo = nome
            self.refazer()

    # --- pedidos da aba «Protensão» ------------------------------------------------------------------------------
    def aplicar_no_modelo(self, _janela=None) -> bool:
        """O pedido da aba «Protensão» vai à calculadora (não há modelo): ação aplicada, recálculo e detalhe refeito.
        Os outros pedidos ao modelo (estribos, grampos, furos...) não se aplicam à calculadora."""
        acao = getattr(self, "protensao_pedido", None)
        passiva = self._pedido_da_passiva()
        furo = getattr(self, "furo_pedido", None) or getattr(self, "furo_editado_pedido", None)
        self.limpar_pedidos_do_modelo()
        calc = self.calc
        antes = ([vpro.copiar_cabo(c, c.nome) for c in calc.viga.cabos], copy.deepcopy(calc.ajustes_cabos),
                 self.ativo, copy.deepcopy(calc.edicoes_passiva))
        if passiva is not None:   # editor comum das vigas: a edição fica na calculadora e a passiva se refaz com ela
            campo, valor = passiva
            calc.edicoes_passiva[campo] = valor
            self.pilha.append(antes)
            return self.refazer()
        if furo:
            self.mensagem.setText("Furos só na viga do modelo (a calculadora não tem a viga lançada)")
            return False
        if not acao:              # pedido já aplicado, ou um dos que só valem no modelo (pilares, lajes...)
            return False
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

    def _pedido_da_passiva(self):
        """(campo da viga, valor novo) do pedido do editor comum das vigas, como `JanelaPrincipal` grava na viga do
        modelo (tipo de estribo, juntar/agrupar/apagar/inserir/estribos/pele, corte, bitolas impostas); None sem."""
        e = self.calc.edicoes_passiva
        tipo = getattr(self, "tipo_estribo_pedido", None)
        if tipo:
            return "tipo_estribo", tipo
        juntar = getattr(self, "juntar_pedido", None)
        if juntar:
            novas = list(juntar) if isinstance(juntar, (list, tuple)) else [juntar]
            return "edicoes_armadura", [*e["edicoes_armadura"], *novas]
        corte = getattr(self, "corte_pedido", None)
        if corte:
            return "cortes_extras", [*e["cortes_extras"], dict(corte)]
        bitolas = getattr(self, "bitolas_pedido", None)
        if bitolas is not None:
            return "bitolas_impostas", dict(bitolas)
        return None

    def desfazer_acao(self) -> bool:
        """Ctrl+Z sem edição à mão por desfazer: volta a última ação da aba «Protensão» (cabos e ajustes)."""
        if not self.pilha:
            return False
        cabos, ajustes, ativo, edicoes = self.pilha.pop()
        self.calc.ajustes_cabos = ajustes
        self.calc.edicoes_passiva = edicoes
        self.ativo = ativo
        self.seletor_cabo.setCurrentText(ativo)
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
