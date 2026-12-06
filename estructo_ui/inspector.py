"""Inspector genérico (B.6): monta os campos a partir de `DescricaoObjeto`.

Grupos recolhíveis, rótulo à esquerda, campo à direita, unidade fora do campo, valores
calculados em texto não editável e botão Aplicar no rodapé (Conceito A, item 5 do README de
`design/conceitos/`). Seleção múltipla mostra "(vários)" onde os valores diferem.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout,
    QWidget,
)

from estructo.propriedades import (
    CALCULADO, ESCOLHA, NUMERO, TEXTO, VALOR_MISTO, DescricaoObjeto, valores_comuns,
)
from estructo_ui.entrada import MISTO, BarraAplicarCancelar, CampoEscolha, CampoNumerico, Mensagem
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar


PASTA_AJUDA = Path(__file__).resolve().parent / "ajuda"
ROTULO_MIN_PX = 80           # largura mínima do rótulo que quebra (FR.3b1); abaixo dela ele sumia ao lado de campo largo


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


class GrupoRecolhivel(QWidget):
    def __init__(self, titulo: str) -> None:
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
        self.formulario = QFormLayout(self.corpo)
        self.formulario.setContentsMargins(8, 4, 4, 6)
        self.formulario.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        coluna.addWidget(self.corpo)
        self.botao.toggled.connect(self._alternar)

    def _alternar(self, aberto: bool) -> None:
        self.corpo.setVisible(aberto)
        self.botao.setArrowType(Qt.ArrowType.DownArrow if aberto else Qt.ArrowType.RightArrow)


class Inspector(QWidget):
    """Mostra e edita as propriedades da seleção. `aplicado` leva {chave: valor interno}."""

    aplicado = Signal(dict)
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
        coluna.addLayout(cabecalho)
        self.dica = QLabel("Selecione um item na árvore ou numa vista para ver as propriedades.")
        self.dica.setWordWrap(True)
        self.dica.setContentsMargins(8, 0, 8, 0)
        pintar(self.dica, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.dica)
        self.rolagem = QScrollArea()
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        coluna.addWidget(self.rolagem, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.setContentsMargins(8, 0, 8, 8)
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._aplicar)
        self.barra.cancelar.connect(self._recarregar)
        self.campos: dict[str, QWidget] = {}
        self.grupos: dict[str, GrupoRecolhivel] = {}
        self.descricao: DescricaoObjeto | None = None
        self.objetos: list[dict[str, Any]] = []
        self.painel_externo: QWidget | None = None
        self.rodape_externo: QWidget | None = None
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
        self.descricao, self.objetos = None, []
        self.campos, self.grupos = {}, {}
        self.titulo.setText(titulo)
        self.simbolo.clear()
        self.dica.hide()
        self.barra.campos = []
        self.barra.hide()
        if self.painel_externo is not painel:
            self._soltar_painel()
            self.rolagem.setWidget(painel)
            self.painel_externo = painel
            if rodape is not None:
                visivel = not rodape.isHidden()
                coluna = self.layout()
                coluna.insertWidget(coluna.indexOf(self.barra), rodape)
                rodape.setContentsMargins(6, 4, 6, 6)
                rodape.setVisible(visivel)
                self.rodape_externo = rodape
        painel.show()

    def _soltar_painel(self) -> None:
        """Tira o painel externo da rolagem antes de trocar o conteúdo (a QScrollArea apagaria o widget)."""
        if self.painel_externo is not None and self.rolagem.widget() is self.painel_externo:
            painel = self.rolagem.takeWidget()
            painel.hide()
            painel.setParent(None)
        if self.rodape_externo is not None:
            visivel = not self.rodape_externo.isHidden()
            self.layout().removeWidget(self.rodape_externo)
            self.rodape_externo.setParent(self.painel_externo)
            self.rodape_externo.setVisible(visivel)
        self.painel_externo, self.rodape_externo = None, None

    def limpar(self, titulo: str = "Nada selecionado", dica: str | None = None) -> None:
        self._soltar_painel()
        self.descricao, self.objetos = None, []
        self.campos, self.grupos = {}, {}
        self.titulo.setText(titulo)
        self.simbolo.clear()
        self.dica.setText(dica or "Selecione um item na árvore ou numa vista para ver as propriedades.")
        self.dica.show()
        self.rolagem.setWidget(QWidget())
        self.barra.campos = []
        self.barra.hide()

    def mostrar(self, descricao: DescricaoObjeto, objetos: Sequence[dict[str, Any]], titulo: str) -> None:
        self._soltar_painel()
        self.descricao, self.objetos = descricao, list(objetos)
        self.simbolo.setPixmap(icone(descricao.icone).pixmap(20, 20))
        self.titulo.setText(titulo if len(objetos) == 1 else f"{len(objetos)} × {descricao.tipo}")
        self.dica.hide()
        valores = valores_comuns(descricao, objetos)
        conteudo = QWidget()
        coluna = QVBoxLayout(conteudo)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(2)
        self.campos, self.grupos = {}, {}
        self.barra.campos = []
        for nome_grupo in descricao.grupos():
            grupo = GrupoRecolhivel(nome_grupo)
            self.grupos[nome_grupo] = grupo
            for p in descricao.do_grupo(nome_grupo):
                campo = self._criar_campo(p, valores[p.chave])
                campo.setObjectName(f"campo_{p.chave}")
                self.campos[p.chave] = campo
                grupo.formulario.addRow(self._rotulo(p), self._com_botoes(p, campo))
                if p.editavel:
                    self.barra.acompanhar(campo)
                    if isinstance(campo, CampoTexto):
                        grupo.formulario.addRow("", campo.mensagem)
                        campo.textoAlterado.connect(lambda *_: self.barra.atualizar())
            coluna.addWidget(grupo)
        # campos que o objeto trava (ex.: b e h do pilar poligonal, pedido de 10/11/2026 00h02): vazios e desabilitados
        travados = set().union(*(o.travados() for o in self.objetos if hasattr(o, "travados")))
        for chave in travados & set(self.campos):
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
        coluna.addStretch(1)
        self.rolagem.setWidget(conteudo)
        self.barra.show()
        self.barra.atualizar()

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
        rotulo = QLabel(p.rotulo)
        rotulo.setWordWrap(True)                  # painel estreito: o rótulo quebra, o campo não some
        # FR.3b1 (06/12/2026): com um campo largo ao lado (escolha de texto longo), o QFormLayout dava largura 0 ao
        # rótulo que quebra e ele sumia (grupos «Temperatura e retração» e «Ações na borda» da viga)
        rotulo.setMinimumWidth(min(rotulo.fontMetrics().horizontalAdvance(p.rotulo), ROTULO_MIN_PX))
        if not p.ajuda:
            return rotulo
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
        linha.addWidget(ajuda, 0, Qt.AlignmentFlag.AlignTop)
        return caixa

    def _criar_campo(self, p, valor) -> QWidget:
        if p.tipo == NUMERO:
            return CampoNumerico(p.grandeza, valor, minimo=p.minimo, maximo=p.maximo,
                                 minimo_inclusivo=p.minimo_inclusivo, casas=p.casas, obrigatorio=p.obrigatorio)
        if p.tipo == ESCOLHA:
            campo = CampoEscolha(p.opcoes, valor)
            campo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            campo.setMinimumContentsLength(8)   # opção longa não alarga o painel
            return campo
        if p.tipo == CALCULADO:
            rotulo = QLabel(MISTO if valor is VALOR_MISTO else str(valor))
            rotulo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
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
