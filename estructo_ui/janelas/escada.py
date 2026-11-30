"""P.6g3: janela da aplicação Escada no editor (Armaduras › Editor › Aplicações › Escada), aberta pela escada escolhida
na planta.

À esquerda, o resumo do lance, o arranjo (bitolas, espaçamentos e a fração da negativa: os ajustes manuais da
armação de partida, D-266/D-352) e a escala; à direita, o documento de desenho (`aplicacoes.escada_aplicacao`). Mudar
o arranjo ou a escala refaz o documento pelo comando `escada_aplicacao.refazer` (com desfazer). Reconciliação (como o
muro, P.6c5b): com os dados de hoje do modelo (`dados_atuais`), a janela diz se o detalhe ficou desatualizado e o que
mudou; "Atualizar do modelo" refaz com a escada de hoje e mantém o arranjo do detalhe; o que foi desenhado à mão fica
(D-153). Sem cálculo aqui: tudo vem de `estructo.aplicacoes`.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QListWidget, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.desenho import documento as dd
from estructo.desenho.ferros import texto_bitola
from estructo.modelo import escadas as es
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.tema.qt import pintar

ESCALAS = (("1:25", None), ("1:20", 20), ("1:50", 50))
NOMES_DIFERENCA = {"escada": "a escada (geometria, espessura ou degraus)", "cobrimento": "o cobrimento",
                   "multiplicador": "as repetições do pavimento", "documento": "o tipo do documento"}
# (campo de ParametrosEscada, rótulo, é bitola)
CAMPOS = (("bitola_principal", "N1 (inferior) ø", True), ("espacamento_principal", "N1 c/ (cm)", False),
          ("bitola_negativa", "N2 (negativa) ø", True), ("espacamento_negativa", "N2 c/ (cm)", False),
          ("fracao_negativa", "N2 fração do vão", False),
          ("bitola_distribuicao", "N3 (distribuição) ø", True), ("espacamento_distribuicao", "N3 c/ (cm)", False))


class JanelaEscada(QDialog):
    """`doc`: o detalhe da escada (novo ou o gravado no projeto); `dados_atuais`: os dados de hoje do modelo para a
    reconciliação (None = sem modelo, só o documento)."""

    def __init__(self, doc: dd.DocumentoDesenho, dados_atuais: ea.DadosEscada | None = None, parent=None,
                 gravar_no_projeto=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaEscada")
        self.resize(1280, 800)
        self._gravar_no_projeto = gravar_no_projeto
        self.dados_atuais = dados_atuais
        self.caminho: Path | None = None
        self._carregando = False
        self.vista = VistaDocumento(doc)
        self.vista.setObjectName("vistaEscada")
        self.vista.documentoMudou.connect(self._ao_mudar_documento)

        painel = QWidget()
        col = QVBoxLayout(painel)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoEscada")
        self.resumo.setWordWrap(True)
        col.addWidget(self.resumo)
        aviso = QLabel("Escada lisa reta: armação pelo cálculo da escada (o mesmo da calculadora), com as posições "
                       "da rotina de escadas; ajuste à mão sai do cálculo. Outros tipos: armação de partida por "
                       "arranjo, sem verificação.")
        aviso.setWordWrap(True)
        col.addWidget(aviso)
        grupo = QGroupBox("Arranjo")
        f = QFormLayout(grupo)
        self.campos: dict = {}
        for nome, rotulo, bitola in CAMPOS:
            if bitola:
                w = QComboBox()
                for b in ea.BITOLAS_MM:
                    w.addItem(un.formatar_numero(b, 1 if b % 1 else 0), b)
                w.currentIndexChanged.connect(self.aplicar)
            else:
                w = QDoubleSpinBox()
                if nome == "fracao_negativa":
                    w.setRange(0.10, 0.50)
                    w.setDecimals(3)
                    w.setSingleStep(0.025)
                else:
                    w.setRange(5.0, 50.0)
                    w.setDecimals(1)
                    w.setSingleStep(2.5)
                w.setKeyboardTracking(False)
                w.valueChanged.connect(self.aplicar)
            w.setObjectName(f"escada_{nome}")
            self.campos[nome] = w
            f.addRow(rotulo, w)
        col.addWidget(grupo)
        desenho = QGroupBox("Desenho")
        fd = QFormLayout(desenho)
        self.escala = QComboBox()
        self.escala.setObjectName("escalaEscada")
        for rotulo, v in ESCALAS:
            self.escala.addItem(rotulo, v)
        self.escala.currentIndexChanged.connect(self.aplicar)
        fd.addRow("Escala", self.escala)
        col.addWidget(desenho)
        self.estado = QLabel()
        self.estado.setObjectName("estadoReconciliacaoEscada")
        self.estado.setWordWrap(True)
        col.addWidget(self.estado)
        self.atualizar_bt = QPushButton("Atualizar do modelo")
        self.atualizar_bt.setObjectName("atualizarEscada")
        self.atualizar_bt.clicked.connect(lambda *_: self.atualizar())
        col.addWidget(self.atualizar_bt)
        col.addWidget(QLabel("Peças"))
        self.pecas = QListWidget()
        self.pecas.setObjectName("pecasEscada")
        col.addWidget(self.pecas, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(painel)
        rolagem.setMinimumWidth(360)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(self.vista)
        divisor.setStretchFactor(1, 1)

        botoes = QHBoxLayout()
        for texto, nome, acao in (("Desfazer", "desfazerEscada", self.vista.desfazer),
                                  ("Refazer", "refazerEscada", self.vista.refazer),
                                  ("Salvar", "salvarEscada", self.salvar),
                                  ("Exportar DXF…", "exportarEscada", self.exportar_dxf),
                                  *((("Gravar no projeto", "gravarNoProjetoEscada", self.gravar_no_projeto),)
                                    if gravar_no_projeto is not None else ()),
                                  ("Fechar", "fecharEscada", self.reject)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            botoes.addWidget(b)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemEscada")
        self.mensagem.setWordWrap(True)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor, 1)
        raiz.addWidget(self.mensagem)
        raiz.addLayout(botoes)
        self._preencher()
        self.vista.enquadrar()

    # --- dados ------------------------------------------------------------------------------------------------------
    def dados(self) -> ea.DadosEscada:
        """Os dados com que o documento está desenhado."""
        return ea.dados(self.vista.doc)

    def parametros_da_tela(self) -> el.ParametrosEscada:
        v = {}
        for nome, _r, bitola in CAMPOS:
            w = self.campos[nome]
            if bitola:
                v[nome] = float(w.currentData())
            elif nome == "fracao_negativa":
                v[nome] = round(float(w.value()), 4)
            else:
                v[nome] = round(float(w.value()) / 100.0, 4)
        # ajuste à mão: sai do cálculo (P.12c-escada4); os campos fora da tela ficam os do detalhe
        atual = self.dados().parametros
        if all(getattr(atual, k) == valor for k, valor in v.items()):
            return atual
        return replace(atual, **v, calculado=False, extensao_negativa=0.0)

    def diferencas(self) -> list[str]:
        return [] if self.dados_atuais is None else ea.diferencas(self.vista.doc, self.dados_atuais)

    def desatualizado(self) -> bool:
        return bool(self.diferencas())

    def _preencher(self) -> None:
        self._carregando = True
        try:
            d = self.dados()
            e = d.escada
            origem = "armação pelo cálculo" if d.parametros.calculado else "armação de partida"     # P.12c-escada4
            self.setWindowTitle(f"Escada {e.nome} — detalhamento ({origem})")
            self.resumo.setText(
                f"{e.nome}: escada {es.tipo(e).lower()}, largura {un.formatar_numero(100 * e.largura, 0)} cm, "
                f"espessura {un.formatar_numero(100 * e.espessura, 0)} cm, espelho "
                f"{un.formatar_numero(100 * e.espelho, 1)} cm, piso {un.formatar_numero(100 * e.piso, 1)} cm; "
                f"cobrimento {un.formatar_numero(100 * d.cobrimento, 1)} cm"
                + (f"; {d.multiplicador} repetições" if d.multiplicador > 1 else "") + ".")
            p = d.parametros
            for nome, _r, bitola in CAMPOS:
                w, v = self.campos[nome], getattr(p, nome)
                if bitola:
                    w.setCurrentIndex(max(0, w.findData(v)))
                else:
                    w.setValue(v if nome == "fracao_negativa" else 100.0 * v)
            self.escala.setCurrentIndex(max(0, self.escala.findData(self.vista.doc.aplicacao.get("escala"))))
            self.pecas.clear()
            for q in self.vista.doc.aplicacao.get("pecas", []):
                self.pecas.addItem(f"N{q['marca']}: {q['quantidade']} ø {texto_bitola(q['bitola'])} c/"
                                   f"{un.formatar_numero(100 * q['espacamento'], 1)} C={q['comprimento_cm']}")
            self._mostrar_reconciliacao()
        finally:
            self._carregando = False

    def _mostrar_reconciliacao(self) -> None:
        if self.dados_atuais is None:
            self.estado.setText("Detalhe aberto sem o modelo: sem conferência com a escada de hoje.")
            self.atualizar_bt.setEnabled(False)
            return
        dif = self.diferencas()
        if dif:
            self.estado.setText("DETALHAMENTO DESATUALIZADO: mudou " + ", ".join(NOMES_DIFERENCA.get(c, c)
                                                                                  for c in dif)
                                + ". Clique em Atualizar do modelo (o arranjo e o que foi desenhado à mão ficam).")
            from estructo_ui import tema
            pintar(self.estado, lambda: f"color: {tema.tokens()['vermelho']}; font-weight: bold;")
        else:
            self.estado.setText("Detalhamento em dia com a escada do modelo.")
            self.estado.setStyleSheet("")
        self.atualizar_bt.setEnabled(bool(dif))

    # --- comandos ---------------------------------------------------------------------------------------------------
    def _refazer(self, d: ea.DadosEscada, mensagem: str) -> bool:
        try:
            feito = self.vista.comando_documento(ea.refazer, d, self.escala.currentData())
        except ValueError as erro:
            self.mensagem.setText(str(erro))
            feito = False
        if feito:
            self.mensagem.setText(mensagem)
        self._preencher()
        return bool(feito)

    def aplicar(self, *_args) -> bool:
        """Arranjo ou escala mudados: refaz com a escada do próprio documento. Igual ao que já está: nada muda."""
        if self._carregando:
            return False
        d = self.dados()
        par = self.parametros_da_tela()
        if par == d.parametros and self.vista.doc.aplicacao.get("escala") == self.escala.currentData():
            return False
        return self._refazer(replace(d, parametros=par), "Desenho refeito")

    def atualizar(self) -> bool:
        """Refaz com a escada de hoje do modelo, mantendo o arranjo ajustado à mão; o calculado vem do cálculo de hoje
        (comando com desfazer)."""
        if self.dados_atuais is None or not self.desatualizado():
            return False
        par = self.dados().parametros
        if par.calculado:                     # P.12c-escada4: o arranjo calculado é refeito com a escada de hoje
            par = self.dados_atuais.parametros
        return self._refazer(replace(self.dados_atuais, parametros=par),
                             "Detalhamento atualizado com a escada de hoje")

    def _ao_mudar_documento(self) -> None:
        if not self._carregando:
            self._preencher()

    # --- arquivo ----------------------------------------------------------------------------------------------------
    def gravar_no_projeto(self) -> bool:
        if self._gravar_no_projeto is None:
            return False
        mensagem = self._gravar_no_projeto(self.vista.doc)
        self.mensagem.setText(mensagem or "Não foi gravado no projeto")
        return bool(mensagem)

    def salvar(self) -> bool:
        filtro = f"Desenho do Estructo (*{dd.EXTENSAO_DOCUMENTO})"
        caminho = self.caminho or (QFileDialog.getSaveFileName(
            self, "Salvar escada", str(Path.home() / f"{self.vista.doc.nome or 'escada'}{dd.EXTENSAO_DOCUMENTO}"),
            filtro)[0] or None)
        if not caminho:
            return False
        try:
            dd.gravar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        self.caminho = Path(caminho)
        self.mensagem.setText(f"Escada gravada em {caminho}")
        return True

    def exportar_dxf(self) -> bool:
        from estructo.desenho import dxf_documento as dx
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", str(Path.home() / f"{self.vista.doc.nome}.dxf"),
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
