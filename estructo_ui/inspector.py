"""Inspector genérico (B.6): monta os campos a partir de `DescricaoObjeto`.

Grupos recolhíveis, rótulo à esquerda, campo à direita, unidade fora do campo, valores
calculados em texto não editável e botão Aplicar no rodapé (Conceito A, item 5 do README de
`design/conceitos/`). Seleção múltipla mostra "(vários)" onde os valores diferem.
"""
from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path
from typing import Any, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QSizePolicy, QToolButton,
    QVBoxLayout, QWidget,
)

from estructo import unidades as un
from estructo.propriedades import (
    CALCULADO, ESCOLHA, NUMERO, TEXTO, VALOR_MISTO, DescricaoObjeto, valores_comuns,
)
from estructo_ui.cartao_resultado import CartaoResultado
from estructo_ui.entrada import (
    MISTO, BarraAplicarCancelar, CampoChave, CampoEscolha, CampoNumerico, CampoSegmentado, Mensagem)
from estructo_ui.janelas.croqui_calculadora import FiguraElemento
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar
from estructo_ui.textos_tela import TEXTOS_COMPLETOS


PASTA_AJUDA = Path(__file__).resolve().parent / "ajuda"
BUSCA_A_PARTIR_DE = 12       # AB.6: painéis com mais campos que isso ganham a busca de propriedade
LARGURA_PROPRIEDADES = 320  # AB.6: px do painel Propriedades no modelador (antes 250: rótulos em 3 ou 4 linhas)
# M7 (2º diagnóstico de desempenho, 13/12/2026): montar o painel do pilar (50 campos) levava 60–90 ms a cada seleção e a
# cada comando na OBRA-7. Os painéis montados ficam guardados pela forma (as mesmas propriedades, unidades e opções) e
# a seleção seguinte só troca os valores; os menos usados saem.
MUITAS = 20                       # objetos a partir dos quais o espelho não os lê de novo
PAINEIS_GUARDADOS = 6


class _Painel:
    """Um painel montado: o conteúdo da rolagem e os campos, grupos e linhas dele."""
    __slots__ = ("conteudo", "campos", "grupos", "linhas", "figura", "campos_barra", "dicas")

    def __init__(self) -> None:
        self.conteudo: QWidget | None = None
        self.campos: dict[str, QWidget] = {}
        self.grupos: dict[str, GrupoRecolhivel] = {}
        self.linhas: dict[str, tuple] = {}
        self.figura: FiguraElemento | None = None
        self.campos_barra: list[QWidget] = []
        self.dicas: dict[str, Any] = {}       # chave → função que põe a dica da lista suspensa (a opção inteira)


def figura_ajuda(nome: str) -> Path:
    return PASTA_AJUDA / f"{nome}.svg"


def tamanho_figura(nome: str) -> tuple[int, int]:
    """Largura e altura da ilustração, lidas do próprio SVG (K.9b6: antes toda figura saía em 360 × 170, e as mais altas
    ficavam achatadas); sem as medidas no arquivo, 360 × 170."""
    try:
        cabeca = figura_ajuda(nome).read_text(encoding="utf-8")[:600]
    except OSError:
        return 360, 170
    w = re.search(r'<svg[^>]*\swidth="(\d+)"', cabeca)
    h = re.search(r'<svg[^>]*\sheight="(\d+)"', cabeca)
    return (int(w.group(1)), int(h.group(1))) if w and h else (360, 170)


def texto_ajuda(p) -> str:
    """Dica do ícone de ajuda: explicação curta e, se houver, a ilustração (pedido de 07/11/2026)."""
    linhas = f"<tr><td>{p.ajuda}</td></tr>"          # a tabela fixa a largura: a dica quebra em linhas
    if p.figura:
        w, h = tamanho_figura(p.figura)
        linhas += f"<tr><td><img src='{figura_ajuda(p.figura).as_posix()}' width='{w}' height='{h}'></td></tr>"
    texto = f"<table width='360'>{linhas}</table>"
    return f"<qt>{texto}</qt>"


class CampoTexto(QLineEdit):
    textoAlterado = Signal(object)
    validadeAlterada = Signal(bool)

    def __init__(self, valor: Any, obrigatorio: bool = True) -> None:
        super().__init__()
        self.obrigatorio = obrigatorio
        self._misto = valor is VALOR_MISTO
        if self._misto:
            self.setPlaceholderText(MISTO)
        else:
            self.setText("" if valor is None else str(valor))
        self._original = self.text()
        self._valido = True
        self.mensagem = Mensagem()
        self.textEdited.connect(self._ao_editar)

    def redefinir(self, valor: Any) -> None:
        """M7: o mesmo estado de um campo novo com `valor` (o painel guardado é reaproveitado na seleção seguinte)."""
        self._misto = valor is VALOR_MISTO
        self.setPlaceholderText(MISTO if self._misto else "")
        self.setText("" if self._misto or valor is None else str(valor))
        self._original = self.text()
        if self.property("estado"):
            self.setProperty("estado", "")
            self.style().unpolish(self)
            self.style().polish(self)
        self.mensagem.limpar()
        if not self._valido:
            self._valido = True
            self.validadeAlterada.emit(True)

    def valor(self) -> Any:
        return VALOR_MISTO if self._misto and not self.text() else self.text().strip()

    def valido(self) -> bool:
        return self._valido

    def alterado(self) -> bool:
        return self._valido and self.valor() is not VALOR_MISTO and self.text() != self._original

    def _ao_editar(self, texto: str) -> None:
        valido = bool(texto.strip()) or not self.obrigatorio or (self._misto and not texto)
        self.setProperty("estado", "" if valido else "invalido")
        self.style().unpolish(self)
        self.style().polish(self)
        if valido:
            self.mensagem.limpar()
        else:
            self.mensagem.mostrar("Campo obrigatório.")
        if valido != self._valido:
            self._valido = valido
            self.validadeAlterada.emit(valido)
        self.textoAlterado.emit(texto)


class RotuloElidido(QLabel):
    """AB.6: rótulo de uma linha só; o que não cabe vira «…» e o texto inteiro vai para a dica (antes o rótulo
    quebrava em 3 ou 4 linhas no painel estreito e às vezes ficava espremido na vertical)."""

    def __init__(self, texto: str) -> None:
        super().__init__(texto)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def sizeHint(self):
        dica = super().sizeHint()
        dica.setWidth(min(dica.width(), 150))
        return dica

    def paintEvent(self, _evento) -> None:
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        texto = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), texto)
        p.end()
        cortado = texto != self.text()
        if cortado != bool(self.property("cortado")):
            self.setProperty("cortado", cortado)
            self.setToolTip(self.text() if cortado else "")


class GrupoRecolhivel(QWidget):
    def __init__(self, titulo: str, grade: bool = False) -> None:
        super().__init__()
        self.setObjectName(f"grupo_{titulo}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        self.botao = QToolButton()
        self.botao.setText(titulo)
        self.botao.setCheckable(True)
        self.botao.setChecked(True)
        self.botao.setArrowType(Qt.ArrowType.DownArrow)
        self.botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        pintar(self.botao, lambda: f"QToolButton {{ background:{CORES.grupo_inspector}; border:none; "
                                   "font-weight:600; padding:4px; text-align:left; }")
        self.botao.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        coluna.addWidget(self.botao)
        self.corpo = QWidget()
        self.grade: QGridLayout | None = None
        if grade:                    # AB.6: rótulo 40 % e campo 60 % da largura, em qualquer largura de painel
            self.formulario = None
            self.grade = QGridLayout(self.corpo)
            self.grade.setContentsMargins(10, 6, 8, 8)
            self.grade.setHorizontalSpacing(8)
            self.grade.setVerticalSpacing(6)
            self.grade.setColumnStretch(0, 2)
            self.grade.setColumnStretch(1, 3)
        else:
            self.formulario = QFormLayout(self.corpo)
            self.formulario.setContentsMargins(8, 4, 4, 6)
            self.formulario.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        coluna.addWidget(self.corpo)
        self.botao.toggled.connect(self._alternar)

    def linha(self, rotulo: QWidget | None, campo: QWidget) -> None:
        """Uma linha da grade: rótulo à esquerda e campo à direita; sem rótulo, o campo ocupa as duas colunas."""
        i = self.grade.rowCount()
        if rotulo is None:
            self.grade.addWidget(campo, i, 0, 1, 2)
        else:
            self.grade.addWidget(rotulo, i, 0)
            self.grade.addWidget(campo, i, 1)

    def _alternar(self, aberto: bool) -> None:
        self.corpo.setVisible(aberto)
        self.botao.setArrowType(Qt.ArrowType.DownArrow if aberto else Qt.ArrowType.RightArrow)


class Inspector(QWidget):
    """Mostra e edita as propriedades da seleção. `aplicado` leva {chave: valor interno}."""

    aplicado = Signal(dict)
    trocou = Signal()                   # outro conteúdo: a seleção ou os valores do modelo
    acaoCampo = Signal(str, str)        # (chave do campo, ação) dos botões ao lado do campo

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("inspector")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        cabecalho = QHBoxLayout()
        cabecalho.setContentsMargins(8, 8, 8, 4)
        self.simbolo = QLabel()
        self.titulo = QLabel("Nada selecionado")
        self.titulo.setObjectName("rotuloSelecao")
        cabecalho.addWidget(self.simbolo)
        cabecalho.addWidget(self.titulo, 1)
        self.subtitulo = QLabel()                 # AB.6: o tipo do elemento ao lado do nome
        self.subtitulo.setObjectName("textoSecundario")
        cabecalho.addWidget(self.subtitulo)
        coluna.addLayout(cabecalho)
        self.cartao = CartaoResultado()           # R.11: o resultado do elemento no último processamento
        caixa_cartao = QHBoxLayout()
        caixa_cartao.setContentsMargins(8, 0, 8, 4)
        caixa_cartao.addWidget(self.cartao)
        coluna.addLayout(caixa_cartao)
        self.busca = QLineEdit()                  # AB.6: busca de propriedade nos painéis longos
        self.busca.setObjectName("buscaPropriedade")
        self.busca.setPlaceholderText("Buscar propriedade…")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.busca.textChanged.connect(self._filtrar)
        caixa_busca = QHBoxLayout()
        caixa_busca.setContentsMargins(8, 0, 8, 4)
        caixa_busca.addWidget(self.busca)
        coluna.addLayout(caixa_busca)
        self.dica = QLabel("Selecione um item na árvore ou numa vista para ver as propriedades.")
        self.dica.setWordWrap(True)
        self.dica.setContentsMargins(8, 0, 8, 0)
        pintar(self.dica, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.dica)
        self.rolagem = QScrollArea()
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # A.7 do 3º ranking de desempenho (13/12/2026): a rolagem fica sempre com o mesmo palco, e o conteúdo da vez é o
        # único widget do layout dele. Trocar o conteúdo não tira mais o painel da rolagem (`takeWidget` deixava o
        # painel sem pai e o `setParent` devolvia: ~30 ms cada no pilar do OBRA-7, a cada Esc e a cada seleção)
        self._palco = QWidget()
        self._palco_layout = QVBoxLayout(self._palco)
        self._palco_layout.setContentsMargins(0, 0, 0, 0)
        self._palco_layout.setSpacing(0)
        self._no_palco: QWidget | None = None
        self.rolagem.setWidget(self._palco)
        coluna.addWidget(self.rolagem, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.setContentsMargins(8, 0, 8, 8)
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._aplicar)
        self.barra.cancelar.connect(self._recarregar)
        self.campos: dict[str, QWidget] = {}
        self.grupos: dict[str, GrupoRecolhivel] = {}
        self.linhas: dict[str, tuple[QLabel, QWidget, QWidget, str]] = {}   # chave → (rótulo, caixa, linha, grupo)
        self.ocultos: set[str] = set()            # campos que não se aplicam: fora da tela
        self.travados: set[str] = set()
        self._regras_ocultos: list = []
        self.figura: FiguraElemento | None = None
        self.descricao: DescricaoObjeto | None = None
        self.valores: dict[str, Any] | None = None
        self.objetos: list[dict[str, Any]] = []
        self.painel_externo: QWidget | None = None
        self.rodape_externo: QWidget | None = None
        self._paineis: OrderedDict = OrderedDict()     # M7: forma → _Painel guardado (fora da tela)
        self._painel: tuple | None = None              # (forma, _Painel) do painel na rolagem
        self.limpar()

    # --- API ---------------------------------------------------------------------------
    def focar_grupos(self, grupos) -> None:
        """Abre só os grupos dados (os outros recolhidos) e rola até o primeiro (comandos do modelador que levam a um
        grupo de propriedades, como Pilares › Vínculos e molas)."""
        primeiro = None
        for nome, grupo in self.grupos.items():
            grupo.botao.setChecked(nome in grupos)
            if nome in grupos and primeiro is None:
                primeiro = grupo
        if primeiro is not None:
            self.rolagem.ensureWidgetVisible(primeiro)

    def mostrar_painel(self, titulo: str, painel: QWidget, rodape: QWidget | None = None) -> None:
        """Um painel pronto de outra tela (as propriedades da folha, pedido de 14/11/2026), sem Aplicar/Cancelar;
        `rodape` fica fixo embaixo, fora da rolagem (a marcação vermelha de atualizar). Painel e rodapé continuam do
        dono: trocar a seleção devolve-os sem apagar (o rodapé volta a ser filho do painel)."""
        self.descricao, self.objetos, self.valores = None, [], None
        self.cartao.mostrar(None)
        self.campos, self.grupos = {}, {}
        self.titulo.setText(titulo)
        self.simbolo.clear()
        self.subtitulo.clear()
        self.busca.hide()
        self.dica.hide()
        self.barra.campos = []
        self.barra.hide()
        if self.painel_externo is not painel:
            self._soltar_painel()
            self._guardar_painel()
            self._por_na_rolagem(painel)
            self.painel_externo = painel
            if rodape is not None:
                visivel = not rodape.isHidden()
                coluna = self.layout()
                coluna.insertWidget(coluna.indexOf(self.barra), rodape)
                rodape.setContentsMargins(6, 4, 6, 6)
                rodape.setVisible(visivel)
                self.rodape_externo = rodape
        painel.show()
        self.trocou.emit()

    def conteudo_da_rolagem(self) -> QWidget | None:
        """O que a rolagem mostra (o painel do objeto, o painel externo ou o vazio)."""
        import shiboken6
        w = self._no_palco
        return w if w is not None and shiboken6.isValid(w) else None

    def _por_na_rolagem(self, widget: QWidget) -> None:
        """Mostra `widget` na rolagem no lugar do que estava (que fica oculto, fora do layout, sem trocar de pai). Como
        o `setWidget` da QScrollArea: o widget pinta o próprio fundo."""
        if self.conteudo_da_rolagem() is widget:
            return
        self._tirar_da_rolagem()
        if widget.parentWidget() is not self._palco:
            widget.setParent(self._palco)
        widget.setAutoFillBackground(True)
        self._palco_layout.addWidget(widget)
        widget.show()
        self._no_palco = widget

    def _tirar_da_rolagem(self) -> QWidget | None:
        """Tira o conteúdo da vez do layout e o oculta; devolve-o (None se não havia)."""
        w = self.conteudo_da_rolagem()
        self._no_palco = None
        if w is not None:
            self._palco_layout.removeWidget(w)
            w.hide()
        return w

    def _soltar_painel(self) -> None:
        """Tira o painel externo da rolagem antes de trocar o conteúdo (a QScrollArea apagaria o widget)."""
        if self.painel_externo is not None and self.conteudo_da_rolagem() is self.painel_externo:
            painel = self._tirar_da_rolagem()
            painel.setParent(None)
        if self.rodape_externo is not None:
            visivel = not self.rodape_externo.isHidden()
            self.layout().removeWidget(self.rodape_externo)
            self.rodape_externo.setParent(self.painel_externo)
            self.rodape_externo.setVisible(visivel)
        self.painel_externo, self.rodape_externo = None, None

    def limpar(self, titulo: str = "Nada selecionado", dica: str | None = None) -> None:
        self._soltar_painel()
        self.descricao, self.objetos, self.valores = None, [], None
        self.cartao.mostrar(None)
        self.campos, self.grupos = {}, {}
        self.titulo.setText(titulo)
        self.simbolo.clear()
        self.subtitulo.clear()
        self.busca.hide()
        self.dica.setText(dica or "Selecione um item na árvore ou numa vista para ver as propriedades.")
        self.dica.show()
        self._guardar_painel()
        import shiboken6
        vazio = getattr(self, "_vazio", None)
        if vazio is None or not shiboken6.isValid(vazio) or self.conteudo_da_rolagem() is not vazio:
            # EM.10 (13/12/2026): já vazio, fica (trocar o widget da rolagem custava ~40 ms a cada comando na folha)
            if vazio is None or not shiboken6.isValid(vazio):
                self._vazio = QWidget()
            self._por_na_rolagem(self._vazio)
        self.barra.campos = []
        self.barra.hide()
        self.trocou.emit()

    def espelhar(self, outro: Inspector) -> None:
        """MET.27: o mesmo objeto que `outro` mostra, com os valores do modelo."""
        if outro.descricao is not None:
            muitas = len(outro.objetos) > MUITAS                 # MT.1: `outro` acabou de ler as mesmas
            self.mostrar(outro.descricao, outro.objetos, outro.titulo.text(), outro.valores if muitas else None)
        elif outro.painel_externo is not None:           # as propriedades da folha ficam no lugar delas
            self.limpar("Folha aberta no modelador", "Volte ao modelo na janela principal para ver as propriedades da peça aqui.")
        else:
            self.limpar(outro.titulo.text(), outro.dica.text())
        self.cartao.repetir(outro.cartao)

    def mostrar(self, descricao: DescricaoObjeto, objetos: Sequence[dict[str, Any]], titulo: str, valores: dict | None = None) -> None:
        """`valores`: os de `valores_comuns`, quando já estão à mão."""
        self._soltar_painel()
        self.descricao, self.objetos = descricao, list(objetos)
        self.cartao.mostrar(None)                 # quem seleciona põe o do elemento novo
        self.simbolo.setPixmap(icone(descricao.icone).pixmap(20, 20))
        self.titulo.setText(titulo if len(objetos) == 1 else f"{len(objetos)} × {descricao.tipo}")
        self.subtitulo.setText(descricao.tipo if len(objetos) == 1 and descricao.tipo != titulo else "")
        self.dica.hide()
        self.valores = valores = valores_comuns(descricao, objetos) if valores is None else valores
        forma = self._forma(descricao, objetos)
        no_lugar = forma is not None and self._painel is not None and self._painel[0] == forma \
            and self.conteudo_da_rolagem() is self._painel[1].conteudo
        if no_lugar:                                  # o mesmo painel já está na rolagem: nem sai dela (23 ms)
            painel = self._painel[1]
        else:
            self._guardar_painel()
            painel = self._paineis.pop(forma, None) if forma is not None else None
        guardado = painel is not None
        if not guardado:
            painel = self._montar(descricao, valores)
        self._painel = (forma, painel)
        self.campos, self.grupos, self.linhas = painel.campos, painel.grupos, painel.linhas
        self.barra.campos = painel.campos_barra
        self.figura = painel.figura
        if guardado:                                  # o mesmo estado de um painel novo, com os valores de agora
            self._redefinir(painel, descricao, valores)
        # campos que o objeto trava (ex.: b e h do pilar poligonal, pedido de 10/11/2026 00h02): desabilitados e, desde
        # o AB.6 (06/12/2026), fora da tela: as abas do pilar retangular e a viga da escada lisa não ocupam o painel
        travados = set().union(*(o.travados() for o in self.objetos if hasattr(o, "travados")))
        self.travados = travados & set(self.campos)
        for chave in self.travados:
            campo = self.campos[chave]
            if isinstance(campo, CampoNumerico):
                campo.definir_valor(None)
            campo.setEnabled(False)
            campo.setToolTip("Não se aplica a esta forma")
        # J.9: com uma ocorrência do tipo escolhida, o que não varia por ocorrência fica à vista e travado
        fixos = set().union(*(o.fixos_na_ocorrencia() for o in self.objetos if hasattr(o, "fixos_na_ocorrencia")))
        for chave in (fixos - travados) & set(self.campos):
            self.campos[chave].setEnabled(False)
            self.campos[chave].setToolTip("Não varia por ocorrência: edite em \"Todas (o tipo)\"")
        # P.6c7d e K.10a: campos que o objeto bloqueia com o valor à vista (o derivado de um nível vinculado), com o motivo
        bloqueados: dict[str, str] = {}
        for o in self.objetos:
            if hasattr(o, "bloqueados"):
                bloqueados.update(o.bloqueados())
        for chave in (set(bloqueados) - travados) & set(self.campos):
            self.campos[chave].setEnabled(False)
            self.campos[chave].setToolTip(bloqueados[chave])
        if not no_lugar:
            self._por_na_rolagem(painel.conteudo)
        self.rolagem.verticalScrollBar().setValue(0)
        self.busca.blockSignals(True)
        self.busca.clear()
        self.busca.blockSignals(False)
        # AB.6: o que não se aplica ao valor escolhido na tela (a forma do pilar, o modelo da escada) some na hora
        self._regras_ocultos = [o.ocultos_para for o in self.objetos[:1] if hasattr(o, "ocultos_para")]
        self._reavaliar_ocultos(filtrar=False)
        if self.figura is not None:
            self._atualizar_figura()
        self.busca.setVisible(len(self.campos) - len(self.ocultos) > BUSCA_A_PARTIR_DE)
        self._filtrar("")
        self.barra.show()
        self.barra.atualizar()
        self.trocou.emit()

    def _montar(self, descricao: DescricaoObjeto, valores: dict[str, Any]) -> _Painel:
        """Monta o painel da descrição (campos, grupos, figura) com os valores; as ligações dos sinais valem para
        qualquer seleção seguinte que reaproveite o painel (M7)."""
        painel = _Painel()
        conteudo = QWidget()
        conteudo.setObjectName("conteudoInspector")
        coluna = QVBoxLayout(conteudo)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(2)
        painel.conteudo = conteudo
        self.campos, self.grupos, self.linhas = painel.campos, painel.grupos, painel.linhas
        self.barra.campos = painel.campos_barra
        if len(self.objetos) == 1 and descricao.icone in FiguraElemento.TIPOS:     # AB.6c: figura viva no alto
            painel.figura = FiguraElemento(descricao.icone)
            coluna.addWidget(painel.figura)
        for nome_grupo in descricao.grupos():
            grupo = GrupoRecolhivel(nome_grupo, grade=True)
            painel.grupos[nome_grupo] = grupo
            for p in descricao.do_grupo(nome_grupo):
                campo = self._criar_campo(p, valores[p.chave])
                campo.setObjectName(f"campo_{p.chave}")
                painel.campos[p.chave] = campo
                dica = getattr(campo, "_dica_da_opcao", None)
                if dica is not None:
                    painel.dicas[p.chave] = dica
                rotulo, caixa_rotulo = self._rotulo_e_caixa(p)
                caixa = self._com_botoes(p, campo)
                grupo.linha(caixa_rotulo, caixa)
                painel.linhas[p.chave] = (rotulo, caixa_rotulo, caixa, nome_grupo)
                if p.editavel:
                    self.barra.acompanhar(campo)
                    for nome in ("valorAlterado", "escolhaAlterada", "textoAlterado"):
                        sinal = getattr(campo, nome, None)
                        if sinal is not None:
                            sinal.connect(lambda *_, c=p.chave: self._marcar_alterado(c))
                    if isinstance(campo, CampoTexto):
                        grupo.linha(None, campo.mensagem)
                        campo.textoAlterado.connect(lambda *_: self.barra.atualizar())
            coluna.addWidget(grupo)
        coluna.addStretch(1)
        for campo in painel.campos.values():
            sinal = getattr(campo, "escolhaAlterada", None)
            if sinal is not None:          # AB.6: só reavalia quando a seleção atual tem regra de ocultar campos
                sinal.connect(lambda *_: self._regras_ocultos and self._reavaliar_ocultos())
        if painel.figura is not None:
            for campo in painel.campos.values():
                for nome in ("valorAlterado", "escolhaAlterada"):
                    sinal = getattr(campo, nome, None)
                    if sinal is not None:
                        sinal.connect(lambda *_: self._atualizar_figura())
        return painel

    def _forma(self, descricao: DescricaoObjeto, objetos) -> tuple | None:
        """M7: o que decide os campos do painel (tudo menos os valores e os bloqueios): propriedades, unidade de
        apresentação, opções (com o tipo do dado: True e 1 dão campos diferentes), botões, figura e a fonte; None
        quando alguma parte não se compara (o painel é montado do zero)."""
        try:
            forma = (descricao.icone, len(objetos) == 1, self.font().key(), tuple(
                (p.chave, p.rotulo, p.grupo, p.tipo, p.grandeza,
                 un.unidade_de_apresentacao(p.grandeza) if p.tipo == NUMERO else None,
                 tuple((r, type(d), d) for r, d in p.opcoes), p.minimo, p.maximo, p.minimo_inclusivo, p.casas,
                 p.obrigatorio, p.ajuda, p.figura, p.botoes) for p in descricao.propriedades))
            hash(forma)
        except (TypeError, ValueError):
            return None
        return forma

    def _guardar_painel(self) -> None:
        """Tira da rolagem o painel montado (a rolagem apagaria o widget) e o guarda pela forma; o mais antigo sai."""
        if self._painel is None:
            return
        forma, painel = self._painel
        self._painel = None
        if self.conteudo_da_rolagem() is painel.conteudo:
            self._tirar_da_rolagem()
        if forma is None:
            painel.conteudo.deleteLater()
            return
        painel.conteudo.hide()                         # fica no palco, fora do layout (sem trocar de pai)
        self._paineis[forma] = painel
        while len(self._paineis) > PAINEIS_GUARDADOS:
            self._paineis.popitem(last=False)[1].conteudo.deleteLater()

    def _redefinir(self, painel: _Painel, descricao: DescricaoObjeto, valores: dict[str, Any]) -> None:
        """Deixa o painel guardado como um painel novo da mesma descrição com `valores`: valor e original de cada
        campo, nada inválido nem alterado, habilitado, dicas de fábrica e grupos abertos (M7)."""
        for p in descricao.propriedades:
            campo, valor = painel.campos[p.chave], valores[p.chave]
            if isinstance(campo, CampoNumerico):
                campo.definir_valor(valor)
                campo.marcar_como_original()
            elif isinstance(campo, CampoEscolha):
                campo.definir_valor(valor)
                campo.marcar_como_original()
            elif isinstance(campo, CampoTexto):
                campo.redefinir(valor)
            else:
                campo.setText(MISTO if valor is VALOR_MISTO else str(valor))
            campo.setEnabled(True)
            campo.setToolTip("")
            if p.chave in painel.dicas:
                painel.dicas[p.chave]()
            rotulo = painel.linhas[p.chave][0]
            if rotulo.property("alterado"):
                rotulo.setProperty("alterado", False)
                rotulo.style().unpolish(rotulo)
                rotulo.style().polish(rotulo)
        for grupo in painel.grupos.values():
            grupo.botao.setChecked(True)

    def _atualizar_figura(self) -> None:
        self.figura.definir({chave: self.campos[chave].valor() for chave in self.figura.CAMPOS
                             if chave in self.campos and hasattr(self.campos[chave], "valor")})

    def _reavaliar_ocultos(self, filtrar: bool = True) -> None:
        valores = {chave: campo.valor() for chave, campo in self.campos.items() if hasattr(campo, "valor")}
        ocultos = set(self.travados)
        for regra in getattr(self, "_regras_ocultos", ()):
            ocultos |= regra(valores) & set(self.campos)
        self.ocultos = ocultos
        if filtrar:
            self._filtrar(self.busca.text())

    def _filtrar(self, termo: str) -> None:
        """Mostra só as propriedades cujo rótulo (ou grupo) tem o termo; grupos sem nenhuma somem. Os campos que não se
        aplicam continuam fora."""
        termo = termo.strip().casefold()
        visiveis: dict[str, int] = {}
        for chave, (rotulo, caixa_rotulo, caixa, grupo) in self.linhas.items():
            mostra = chave not in self.ocultos and (not termo or termo in rotulo.text().casefold()
                                                    or termo in grupo.casefold())
            caixa_rotulo.setVisible(mostra)
            caixa.setVisible(mostra)
            visiveis[grupo] = visiveis.get(grupo, 0) + mostra
        for nome, grupo in self.grupos.items():
            grupo.setVisible(visiveis.get(nome, 0) > 0)
            if termo and not grupo.botao.isChecked():
                grupo.botao.setChecked(True)

    def _marcar_alterado(self, chave: str) -> None:
        """AB.6: o rótulo do campo alterado (ainda não aplicado) fica âmbar e em negrito, como na Central de critérios."""
        rotulo = self.linhas[chave][0]
        campo = self.campos[chave]
        alterado = bool(getattr(campo, "alterado", lambda: False)())
        if bool(rotulo.property("alterado")) != alterado:
            rotulo.setProperty("alterado", alterado)
            rotulo.style().unpolish(rotulo)
            rotulo.style().polish(rotulo)

    def alteracoes(self) -> dict[str, Any]:
        return {chave: campo.valor() for chave, campo in self.campos.items()
                if hasattr(campo, "alterado") and campo.alterado()}

    # --- interno -----------------------------------------------------------------------
    def _com_botoes(self, p, campo: QWidget) -> QWidget:
        """Campo com botões de ação ao lado (ex.: próximo título e padrão de títulos no Nome)."""
        if not p.botoes or len(self.objetos) != 1:
            return campo
        caixa = QWidget()
        linha = QHBoxLayout(caixa)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(2)
        linha.addWidget(campo, 1)
        for acao, nome_icone, dica in p.botoes:
            botao = QToolButton()
            botao.setObjectName(f"acao_{p.chave}_{acao}")
            if nome_icone:
                botao.setIcon(icone(nome_icone))
            else:                                  # P.6c7b: sem ícone, o botão mostra a dica como texto ("Etapas…")
                botao.setText(dica)
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            botao.clicked.connect(lambda *_, c=p.chave, a=acao: self.acaoCampo.emit(c, a))
            linha.addWidget(botao)
        return caixa

    def preencher(self, chave: str, texto: str) -> None:
        """Escreve no campo como se fosse digitado (marca alterado; o usuário confirma com Aplicar)."""
        campo = self.campos[chave]
        campo.setText(texto)
        campo.textEdited.emit(texto)

    @staticmethod
    def _rotulo(p) -> QWidget:
        return Inspector._rotulo_e_caixa(p)[1]

    @staticmethod
    def _rotulo_e_caixa(p) -> tuple[QLabel, QWidget]:
        """O rótulo (uma linha, «…» se não couber) e o que vai na grade: o rótulo ou ele com o ⓘ da ajuda."""
        rotulo = RotuloElidido(p.rotulo)
        rotulo.setObjectName("rotuloPropriedade")
        if not p.ajuda:
            return rotulo, rotulo
        caixa = QWidget()
        linha = QHBoxLayout(caixa)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(4)
        linha.addWidget(rotulo, 1)
        ajuda = QLabel()
        ajuda.setObjectName(f"ajuda_{p.chave}")
        ajuda.setPixmap(icone("info").pixmap(14, 14))
        ajuda.setToolTip(texto_ajuda(p))
        ajuda.setCursor(Qt.CursorShape.WhatsThisCursor)
        linha.addWidget(ajuda, 0)
        caixa.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        return rotulo, caixa

    def _criar_campo(self, p, valor) -> QWidget:
        if p.tipo == NUMERO:
            return CampoNumerico(p.grandeza, valor, minimo=p.minimo, maximo=p.maximo,
                                 minimo_inclusivo=p.minimo_inclusivo, casas=p.casas, obrigatorio=p.obrigatorio)
        if p.tipo == ESCOLHA:
            # AB.6: Sim/Não vira chave; 2 ou 3 opções curtas, seletor segmentado; o resto, lista suspensa
            if CampoChave.serve(p.opcoes):
                return CampoChave(p.opcoes, valor)
            if CampoSegmentado.serve(p.opcoes, self.fontMetrics()):
                return CampoSegmentado(p.opcoes, valor)
            campo = CampoEscolha(p.opcoes, valor)
            campo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            campo.setMinimumContentsLength(8)   # opção longa não alarga o painel
            # AB.5b: a dica mostra a opção inteira («Pilar ou fundação» → «Pilar, sapata, bloco, tubulão ou cortina»)
            def dica(*_args, c=campo) -> None:
                c.setToolTip(TEXTOS_COMPLETOS.get(c.currentText(), c.currentText()))
            campo.currentIndexChanged.connect(dica)
            dica()
            campo._dica_da_opcao = dica          # M7: o painel reaproveitado põe a dica de volta
            return campo
        if p.tipo == CALCULADO:
            rotulo = QLabel(MISTO if valor is VALOR_MISTO else str(valor))
            rotulo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            rotulo.setWordWrap(True)              # AB.6: texto calculado longo quebra em vez de alargar o painel
            rotulo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            return rotulo
        assert p.tipo == TEXTO
        return CampoTexto(valor, p.obrigatorio)

    def _aplicar(self) -> None:
        alteracoes = self.alteracoes()
        if alteracoes:
            self.aplicado.emit(alteracoes)

    def _recarregar(self) -> None:
        if self.descricao is not None:
            self.mostrar(self.descricao, self.objetos, self.titulo.text())
