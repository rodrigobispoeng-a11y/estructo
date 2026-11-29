"""P.6c5a/b: janela da aplicação Muro no editor (Armaduras › Editor › Aplicações › Muro), aberta pelo muro escolhido na planta.

À esquerda, o resumo do muro, o arranjo do cálculo (D-270: vem do dimensionamento, `Calcular muro`, e não se edita
aqui), o trecho e a escala; à direita, o documento de desenho (`aplicacoes.muro_desenho`). Trecho e escala refazem o
documento pelo comando `muro_desenho.refazer` (com desfazer), com os dados com que ele foi desenhado. Reconciliação
(P.6c5b): com os dados de hoje do modelo (`dados_atuais`, o muro e o cálculo refeito), a janela diz se o detalhe
ficou desatualizado e o que mudou; "Atualizar do modelo" refaz com eles, e o que foi desenhado à mão fica (D-153).
Sem cálculo aqui: tudo vem de `estructo.aplicacoes`.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.desenho import documento as dd
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.janelas.calculo_muro import texto_arranjo
from estructo_ui.tema.qt import pintar

ESCALAS = (("Automática", None), ("1:20", 20), ("1:25", 25), ("1:30", 30), ("1:50", 50))
NOMES_DIFERENCA = {"muro": "o muro (seção, solo ou etapas)", "arranjo": "o arranjo do cálculo", "fck": "o fck",
                   "cobrimento_solo": "o cobrimento na face do solo", "cobrimento_livre": "o cobrimento na face livre",
                   "aco": "o aço", "gama_c": "o γc", "gama_s": "o γs", "documento": "o tipo do documento"}


class JanelaMuro(QDialog):
    """`doc`: o detalhe de um trecho do muro (novo ou o gravado no projeto); `dados_atuais`: os dados de hoje do modelo
    para a reconciliação (None = sem modelo, só o documento)."""

    def __init__(self, doc: dd.DocumentoDesenho, dados_atuais: am.MuroDados | None = None, parent=None,
                 gravar_no_projeto=None, situacao: tuple[str, str] | None = None) -> None:
        """`situacao`: (estado, texto) do cálculo de hoje (`fundacoes.muros.central`), mostrado no título e no painel;
        o detalhe de um muro que não atende continua aberto, mas dizendo isso."""
        super().__init__(parent)
        self.situacao = situacao
        self.setObjectName("janelaMuro")
        self.resize(1280, 800)
        self._gravar_no_projeto = gravar_no_projeto
        self.dados_atuais = dados_atuais
        self.caminho: Path | None = None
        self._carregando = False
        self.vista = VistaDocumento(doc)
        self.vista.setObjectName("vistaMuro")
        self.vista.documentoMudou.connect(self._ao_mudar_documento)

        painel = QWidget()
        col = QVBoxLayout(painel)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoMuro")
        self.resumo.setWordWrap(True)
        col.addWidget(self.resumo)
        self.situacao_rotulo = QLabel()
        self.situacao_rotulo.setObjectName("situacaoCalculoMuro")
        self.situacao_rotulo.setWordWrap(True)
        col.addWidget(self.situacao_rotulo)
        grupo = QGroupBox("Arranjo do detalhe (o do cálculo com que foi desenhado)")
        g = QVBoxLayout(grupo)
        self.arranjo = QLabel()
        self.arranjo.setObjectName("arranjoDoDetalhe")
        self.arranjo.setWordWrap(True)
        g.addWidget(self.arranjo)
        col.addWidget(grupo)
        desenho = QGroupBox("Desenho")
        f = QFormLayout(desenho)
        self.trecho = QComboBox()
        self.trecho.setObjectName("trechoMuro")
        self.escala = QComboBox()
        self.escala.setObjectName("escalaMuro")
        for rotulo, v in ESCALAS:
            self.escala.addItem(rotulo, v)
        f.addRow("Trecho", self.trecho)
        f.addRow("Escala", self.escala)
        col.addWidget(desenho)
        self.estado = QLabel()
        self.estado.setObjectName("estadoReconciliacao")
        self.estado.setWordWrap(True)
        col.addWidget(self.estado)
        self.atualizar_bt = QPushButton("Atualizar do modelo")
        self.atualizar_bt.setObjectName("atualizarMuro")
        self.atualizar_bt.clicked.connect(lambda *_: self.atualizar())
        col.addWidget(self.atualizar_bt)
        col.addWidget(QLabel("Avisos do detalhamento"))
        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosMuro")
        self.avisos.setWordWrap(True)
        col.addWidget(self.avisos, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(painel)
        rolagem.setMinimumWidth(360)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(self.vista)
        divisor.setStretchFactor(1, 1)

        botoes = QHBoxLayout()
        for texto, nome, acao in (("Desfazer", "desfazerMuro", self.vista.desfazer),
                                  ("Refazer", "refazerMuro", self.vista.refazer),
                                  ("Salvar", "salvarMuro", self.salvar),
                                  ("Exportar DXF…", "exportarMuro", self.exportar_dxf),
                                  *((("Gravar no projeto", "gravarNoProjetoMuro", self.gravar_no_projeto),)
                                    if gravar_no_projeto is not None else ()),
                                  ("Fechar", "fecharMuro", self.reject)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            botoes.addWidget(b)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemMuro")
        self.mensagem.setWordWrap(True)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor, 1)
        raiz.addWidget(self.mensagem)
        raiz.addLayout(botoes)
        self.trecho.currentIndexChanged.connect(self.aplicar)
        self.escala.currentIndexChanged.connect(self.aplicar)
        self._preencher()
        self.vista.enquadrar()

    # --- dados ------------------------------------------------------------------------------------------------------
    def dados(self) -> am.MuroDados:
        """Os dados com que o documento está desenhado."""
        return am.de_dict(self.vista.doc.aplicacao["dados"])

    def diferencas(self) -> list[str]:
        return [] if self.dados_atuais is None else md.diferencas(self.vista.doc, self.dados_atuais)

    def desatualizado(self) -> bool:
        return bool(self.diferencas())

    def _preencher(self) -> None:
        self._carregando = True
        try:
            app, d = self.vista.doc.aplicacao, self.dados()
            m = d.muro
            estado = self.situacao[0] if self.situacao else None
            self.setWindowTitle(f"Muro {m.nome} — detalhamento" + (f" (cálculo: {estado.lower()})" if estado else ""))
            from estructo.fundacoes.muros import estabilidade as es
            from estructo_ui import tema
            if self.situacao is None:
                self.situacao_rotulo.setText("")
            else:
                self.situacao_rotulo.setText(f"Cálculo do muro: {self.situacao[0].upper()}. {self.situacao[1]}")
                pintar(self.situacao_rotulo, lambda: f"color: {tema.tokens()['vermelho']}; font-weight: bold;"
                                                     if self.situacao[0] != es.ATENDE else "")
            self.resumo.setText(
                f"{m.nome}: muro em {m.tipologia}, H = {un.formatar_numero(m.altura, 2)} m, B = "
                f"{un.formatar_numero(m.largura_base, 2)} m, t = {un.formatar_numero(100 * m.espessura_topo, 1)}/"
                f"{un.formatar_numero(100 * m.espessura_base, 1)} cm, h = {un.formatar_numero(100 * m.altura_base, 1)}"
                f" cm; C{un.formatar_numero(d.fck, 0)}, {d.aco}, cobrimentos "
                f"{un.formatar_numero(100 * d.cobrimento_solo, 1)} cm (solo) e "
                f"{un.formatar_numero(100 * d.cobrimento_livre, 1)} cm (face livre).")
            self.arranjo.setText(texto_arranjo(d.arranjo) + ".")
            n = len(am.detalhar_muro(d))
            self.trecho.clear()
            for k in range(n):
                self.trecho.addItem(f"T{k + 1}" if n > 1 else "Único", k)
            self.trecho.setCurrentIndex(max(0, min(int(app.get("trecho", 0)), n - 1)))
            self.escala.setCurrentIndex(max(0, self.escala.findData(app.get("escala"))))
            self._mostrar_avisos(d)
            self._mostrar_reconciliacao()
        finally:
            self._carregando = False

    def _mostrar_avisos(self, d: am.MuroDados) -> None:
        self.avisos.clear()
        try:
            det = am.detalhar_muro(d)[int(self.vista.doc.aplicacao.get("trecho", 0))]
            self.avisos.addItems([*det.avisos, *det.pendencias])
        except (ValueError, IndexError) as erro:
            self.avisos.addItem(str(erro))

    def _mostrar_reconciliacao(self) -> None:
        if self.dados_atuais is None:
            self.estado.setText("Detalhe aberto sem o modelo: sem conferência com o muro de hoje.")
            self.atualizar_bt.setEnabled(False)
            return
        dif = self.diferencas()
        if dif:
            self.estado.setText("DETALHAMENTO DESATUALIZADO: mudou " + ", ".join(NOMES_DIFERENCA.get(c, c)
                                                                                  for c in dif)
                                + ". Clique em Atualizar do modelo (o que foi desenhado à mão fica).")
            from estructo_ui import tema
            pintar(self.estado, lambda: f"color: {tema.tokens()['vermelho']}; font-weight: bold;")
        else:
            self.estado.setText("Detalhamento em dia com o muro e o cálculo.")
            self.estado.setStyleSheet("")
        self.atualizar_bt.setEnabled(bool(dif))

    # --- comandos ---------------------------------------------------------------------------------------------------
    def _refazer(self, d: am.MuroDados, mensagem: str) -> bool:
        app = self.vista.doc.aplicacao
        trecho = self.trecho.currentData() if self.trecho.currentData() is not None else app.get("trecho", 0)
        feito = self.vista.comando_documento(md.refazer, d, trecho, self.escala.currentData(), app.get("perdas", 0.0))
        if feito:
            self.mensagem.setText(mensagem)
        self._preencher()
        return feito

    def aplicar(self, *_args) -> bool:
        """Trecho ou escala mudados: refaz com os dados do próprio documento. Igual ao que já está: nada muda."""
        if self._carregando:
            return False
        app = self.vista.doc.aplicacao
        if app.get("trecho") == self.trecho.currentData() and app.get("escala") == self.escala.currentData():
            return False
        return self._refazer(self.dados(), "Desenho refeito")

    def atualizar(self) -> bool:
        """P.6c5b: refaz com os dados de hoje do modelo (comando com desfazer)."""
        if self.dados_atuais is None or not self.desatualizado():
            return False
        n = len(am.detalhar_muro(self.dados_atuais))
        if (self.trecho.currentData() or 0) >= n:
            self._carregando = True
            try:
                self.trecho.setCurrentIndex(0)
            finally:
                self._carregando = False
        return self._refazer(self.dados_atuais, "Detalhamento atualizado com o muro e o cálculo de hoje")

    def _ao_mudar_documento(self) -> None:
        """Desfazer e refazer trazem os dados de antes: os campos e o estado acompanham."""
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
            self, "Salvar muro", str(Path.home() / f"{self.vista.doc.nome or 'muro'}{dd.EXTENSAO_DOCUMENTO}"),
            filtro)[0] or None)
        if not caminho:
            return False
        try:
            dd.gravar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        self.caminho = Path(caminho)
        self.mensagem.setText(f"Muro gravado em {caminho}")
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
