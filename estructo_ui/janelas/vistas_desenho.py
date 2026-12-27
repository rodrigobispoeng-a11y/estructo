"""MET.22g e MET.22e: a janela «Vistas da prancha» do edifício metálico. A lista das vistas criadas, com a caixa que manda cada uma para o
«Gerar detalhamento»; a planta com a caixa de escopo e a câmera, que se arrastam; as medidas; e a prévia, com o mesmo desenho da folha."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QScrollArea, QSizePolicy, QSplitter, QToolButton, QVBoxLayout, QWidget)

from estructo.modelo import vistas_desenho as vd
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.entrada import VALOR_MISTO, CampoEscolha, CampoNumerico
from estructo_ui.planta.mapa_vistas import MapaDaVista
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar
from estructo_ui.vistas_desenho_tela import DESENHOS

PAPEL = Qt.ItemDataRole.UserRole
DA_TELA, OUTRO, TUDO, ESCOLHIDAS = "tela", "outro", "tudo", "escolhidas"
MARCADO, DESMARCADO = Qt.CheckState.Checked, Qt.CheckState.Unchecked


class JanelaVistasDesenho(QDialog):
    def __init__(self, controle, pai=None) -> None:
        super().__init__(pai)
        self.controle = controle
        self.setObjectName("janelaVistasDesenho")
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1180, 760)
        self._lendo = False
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 10, 10, 10)
        coluna.setSpacing(8)
        coluna.addLayout(self._botoes())
        partes = QSplitter(Qt.Orientation.Horizontal)
        coluna.addWidget(partes, 1)
        self.lista = QListWidget()
        self.lista.setObjectName("listaVistasDesenho")
        self.lista.setIconSize(QSize(20, 20))
        self.lista.setMinimumWidth(210)
        self.lista.currentItemChanged.connect(lambda *_: self._mostrar())
        self.lista.itemChanged.connect(self._marcou)
        self.vazio = QLabel("Nenhuma vista. Escolha peças no modelador e use «Da seleção», ou crie de um grupo, de um eixo, de uma região ou de "
                            "uma ligação.")
        esquerda = _coluna("Vistas marcadas saem no «Gerar detalhamento»", self.lista, self.vazio)
        partes.addWidget(esquerda)
        meio = QSplitter(Qt.Orientation.Vertical)
        self.mapa = MapaDaVista()
        self.mapa.vistaMudou.connect(self._aplicar)
        self.mapa.regiaoMarcada.connect(self._regiao)
        self.dica_mapa = QLabel()
        meio.addWidget(_coluna("", self.mapa, self.dica_mapa))
        self.previa = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.previa.setObjectName("previaVistaDesenho")
        self.previa.setMinimumSize(300, 200)
        self.previa.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.aviso = QLabel()
        self.aviso.setObjectName("avisoVistaDesenho")
        meio.addWidget(_coluna("Prévia da folha", self.previa, self.aviso))
        meio.setSizes([330, 360])
        partes.addWidget(meio)
        partes.addWidget(self._painel())
        partes.setStretchFactor(1, 1)
        partes.setSizes([230, 660, 290])
        self._logo = QTimer(self, singleShot=True, interval=120)
        self._logo.timeout.connect(self.atualizar)
        self._desenhar = QTimer(self, singleShot=True, interval=60)
        self._desenhar.timeout.connect(self._desenhar_previa)
        self._documento = None
        self._atrasada = False

    # --- partes -------------------------------------------------------------------------------------------------------
    def _botoes(self) -> QHBoxLayout:
        linha = QHBoxLayout()
        linha.setSpacing(4)
        self.botoes: dict[str, QToolButton] = {}
        c = self.controle
        for nome, texto, desenho, dica, funcao in (
                ("selecao", "Da seleção", "grupo_selecao", "Cria a vista 3D só com as peças escolhidas no modelador", lambda: c.nova_da_selecao()),
                ("grupo", "De um grupo", "grupos_nomeados", "Cria a vista só com os elementos do grupo", None),
                ("eixo", "De um eixo", "eixos", "Cria a elevação de um eixo ou alinhamento de pilares", None),
                ("regiao", "De uma região", "vista_regiao", "Marque dois cantos na planta abaixo", self._pedir_regiao),
                ("ligacao", "De uma ligação", "vista_ligacao", "Escolha um nó e as vistas dele que vão para a folha", c.pedir_ligacao),
                ("duplicar", "Duplicar", "copiar", "Copia a vista, para tirar dela outro corte ou elevação", lambda: c.duplicar(self.escolhida())),
                ("apagar", "Apagar", "apagar", "Apaga a vista; as peças continuam no modelo", lambda: c.apagar(self.escolhida()))):
            b = QToolButton(text=texto, icon=icone(desenho), toolTip=dica)
            b.setObjectName(f"vistasDesenho_{nome}")
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(28, 28))
            b.setMinimumWidth(92)
            if funcao is not None:
                b.clicked.connect(lambda _=False, f=funcao: f())
            else:
                menu = QMenu(b)
                menu.aboutToShow.connect(lambda n=nome, m=menu: self._encher(n, m))
                b.setMenu(menu)
                b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            self.botoes[nome] = b
            linha.addWidget(b)
        self.botoes["regiao"].setCheckable(True)
        linha.addStretch(1)
        return linha

    def _encher(self, nome: str, menu: QMenu) -> None:
        menu.clear()
        e, c = self.controle.edificio, self.controle
        if nome == "grupo":
            for g in e.grupos_3d:
                menu.addAction(g.nome, lambda i=g.id: c.nova_do_grupo(i))
            if not e.grupos_3d:
                menu.addAction("Nenhum grupo; crie na caixa de grupos").setEnabled(False)
        else:
            for plano in vt.prontas(e):
                if plano.vertical:
                    menu.addAction(plano.nome, lambda p=plano: c.nova_do_eixo(p))
            if menu.isEmpty():
                menu.addAction("Nenhum eixo nem alinhamento de pilares").setEnabled(False)

    def _painel(self) -> QWidget:
        quadro = QWidget()
        form = self.form = QFormLayout(quadro)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.nome = QLineEdit(objectName="vistaNome")
        self.nome.editingFinished.connect(self._ler)
        form.addRow("Título", self.nome)
        self.tipo = CampoEscolha([(t, t) for t in vd.TIPOS if t != vd.LIGACAO], vd.ELEVACAO)
        self.tipo.setObjectName("vistaTipo")
        self.tipo.escolhaAlterada.connect(self._trocar_tipo)
        form.addRow("Tipo", self.tipo)
        self.mostra = CampoEscolha([("Tudo na caixa", TUDO)], TUDO)
        self.mostra.setObjectName("vistaMostra")
        self.mostra.escolhaAlterada.connect(lambda _v: self._ler())
        form.addRow("Mostra", self.mostra)
        self.lado = CampoEscolha([(n, n) for n in vd.LADOS], vd.FRENTE)
        self.lado.setObjectName("vistaLado")
        self.lado.escolhaAlterada.connect(self._trocar_lado)
        form.addRow("De onde olha", self.lado)
        self.isometrica = CampoEscolha([*((n, n) for n in vd.ISOMETRICAS), ("Como no 3D da tela", DA_TELA), ("Outro ângulo", OUTRO)], "Isométrica SO")
        self.isometrica.setObjectName("vistaIsometrica")
        self.isometrica.escolhaAlterada.connect(self._trocar_isometrica)
        form.addRow("Ângulo do 3D", self.isometrica)
        self.angulos = {"azimute": CampoNumerico("angulo", 0.0, unidade="°", casas=1), "elevacao": CampoNumerico("angulo", 0.0, unidade="°", casas=1,
                                                                                                                minimo=-math.pi / 2, maximo=math.pi / 2)}
        form.addRow("Giro em planta", self.angulos["azimute"])
        form.addRow("Altura do olhar", self.angulos["elevacao"])
        self.nas_vistas = {}
        caixa = QWidget()
        grade = QGridLayout(caixa)
        grade.setContentsMargins(0, 0, 0, 0)
        for k, x in enumerate(vd.DA_LIGACAO):
            c = self.nas_vistas[x] = QCheckBox(x, objectName=f"ligacao_{k}")
            c.clicked.connect(lambda _v: self._ler())
            grade.addWidget(c, k // 2, k % 2)
        self.caixa_ligacao = caixa
        form.addRow("Vistas", caixa)
        self.acompanha = QCheckBox("Ajustada às peças")
        self.acompanha.setObjectName("vistaAcompanha")
        self.acompanha.setToolTip("A caixa fica em volta das peças da vista e muda com elas. Desmarque para dar as medidas")
        self.acompanha.clicked.connect(lambda _v: self._ler())
        form.addRow("Caixa", self.acompanha)
        self.medidas = {}
        for campo, rotulo in (("largura", "Largura"), ("altura", "Altura"), ("profundidade", "Profundidade")):
            self.medidas[campo] = CampoNumerico("comprimento", 6.0, minimo=0.0, minimo_inclusivo=False)
            form.addRow(rotulo, self.medidas[campo])
        self.centro = [CampoNumerico("comprimento", 0.0) for _k in range(3)]
        for c, rotulo in zip(self.centro, ("Centro X", "Centro Y", "Centro Z")):
            form.addRow(rotulo, c)
        self.escala = CampoEscolha([("Automática", 0), *((f"1:{n}", n) for n in vd.ESCALAS)], 0)
        self.escala.setObjectName("vistaEscala")
        self.escala.escolhaAlterada.connect(lambda _v: self._ler())
        form.addRow("Escala", self.escala)
        for c in (*self.angulos.values(), *self.medidas.values(), *self.centro):
            c.editor.editingFinished.connect(self._ler)
        self.painel = quadro
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(quadro)
        rolagem.setMinimumWidth(270)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return rolagem

    # --- lista --------------------------------------------------------------------------------------------------------
    def atualizar_logo(self) -> None:
        """O modelo mudou. Com o usuário no modelador, espera ele voltar: montar a estrutura a cada comando travaria o lançamento."""
        if self.isActiveWindow():
            self._logo.start()
        else:
            self._atrasada = True
            self.aviso.setText("O modelo mudou. Clique nesta janela para atualizar a prévia.")

    def escolhida(self) -> str:
        item = self.lista.currentItem()
        return item.data(PAPEL) if item is not None else ""

    def atualizar(self, ident: str = "") -> None:
        """A lista, a planta e a prévia pelo modelo de agora; `ident`: a vista a mostrar."""
        self._logo.stop()
        self._atrasada = False
        e = self.controle.edificio
        self.setEnabled(self.controle.cabe)
        if not self.controle.cabe:
            return
        self.setWindowTitle(f"Vistas da prancha: {e.nome}")
        ident = ident or self.escolhida()
        self.lista.blockSignals(True)
        self.lista.clear()
        for v in e.vistas_desenho:
            item = QListWidgetItem(icone(DESENHOS[v.tipo]), v.nome)
            item.setData(PAPEL, v.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(MARCADO if v.emitir else DESMARCADO)
            self.lista.addItem(item)
            if v.id == ident:
                self.lista.setCurrentItem(item)
        if self.lista.currentItem() is None and self.lista.count():
            self.lista.setCurrentRow(0)
        self.lista.blockSignals(False)
        self.vazio.setVisible(not e.vistas_desenho)
        self.mapa.definir_edificio(e)
        self._ligar_botoes()
        self._mostrar()

    def _ligar_botoes(self) -> None:
        tem = bool(self.escolhida())
        self.botoes["duplicar"].setEnabled(tem)
        self.botoes["apagar"].setEnabled(tem)
        self.botoes["selecao"].setEnabled(bool(self.controle.j._selecao_3d))  # noqa: SLF001

    def _marcou(self, item) -> None:
        v = self.controle.vista(item.data(PAPEL))
        if v is not None:
            self.controle.alterar(v.id, replace(v, emitir=item.checkState() == MARCADO))

    # --- campos -------------------------------------------------------------------------------------------------------
    def _mostrar(self) -> None:
        """Os campos, a planta e a prévia da vista escolhida."""
        v = self.controle.vista(self.escolhida())
        self._ligar_botoes()
        self.painel.setEnabled(v is not None)
        self.mapa.marcar_regiao(False)
        self.botoes["regiao"].setChecked(False)
        self._dica()
        if v is None:
            self.mapa.definir_vista(None)
            self.previa.clear()
            self.aviso.clear()
            return
        v = self.controle._ajustada(v) if v.acompanha and v.tipo != vd.LIGACAO else v  # noqa: SLF001
        self._lendo = True
        ligacao, em_3d = v.tipo == vd.LIGACAO, v.tipo in (vd.PERSPECTIVA, vd.LIGACAO)
        self.nome.setText(v.nome)
        if not ligacao:
            self.tipo.definir_valor(v.tipo)
        grupos = [(f"Grupo {g.nome}", g.id) for g in self.controle.edificio.grupos_3d]
        so_elas = [(f"{len(v.elementos)} peças escolhidas" if len(v.elementos) != 1 else "1 peça escolhida", ESCOLHIDAS)] if v.elementos else []
        self.mostra.trocar_opcoes([("Tudo na caixa", TUDO), *so_elas, *grupos], v.grupo_id or (ESCOLHIDAS if v.elementos else TUDO))         # grupo que não existe mais: sem escolha, e a vista o guarda
        lado = next((n for n, u in vd.LADOS.items() if sum(a * b for a, b in zip(u, v.u)) > 1 - 1e-6), "")
        self.lado.trocar_opcoes([*((n, n) for n in vd.LADOS), *(() if lado else ((f"Inclinada, {v.angulo:.1f}°".replace(".", ","), ""),))], lado)
        self.isometrica.definir_valor(next((n for n, a in vd.ISOMETRICAS.items() if a == (v.azimute, v.elevacao)), OUTRO))
        for campo, c in self.angulos.items():
            c.definir_valor(math.radians(getattr(v, campo)))
        for campo, c in self.medidas.items():
            c.definir_valor(getattr(v, campo))
        for c, x in zip(self.centro, v.centro):
            c.definir_valor(x)
        for x, c in self.nas_vistas.items():
            c.setChecked(x in v.vistas)
        self.acompanha.setChecked(v.acompanha)
        self.acompanha.setText("Ajustada às peças do nó" if ligacao else "Ajustada às peças")
        self.escala.definir_valor(v.escala)
        for campo, visivel in ((self.tipo, not ligacao), (self.mostra, not ligacao), (self.lado, v.tipo in (vd.ELEVACAO, vd.CORTE)),
                               (self.isometrica, em_3d), (self.angulos["azimute"], em_3d), (self.angulos["elevacao"], em_3d),
                               (self.caixa_ligacao, ligacao), *((c, not ligacao) for c in self.centro),
                               *((c, not (ligacao and v.acompanha)) for c in self.medidas.values())):
            self.form.setRowVisible(campo, visivel)
        self.acompanha.setEnabled(ligacao or bool(v.elementos or v.grupo_id))
        for c in (*self.medidas.values(), *self.centro):
            c.setEnabled(not v.acompanha)
        self._lendo = False
        self._vista = v
        self.mapa.definir_vista(v)
        self._desenhar.start()

    def _ler(self) -> None:
        """Os campos na vista; o que não mudou não vira comando."""
        antes = self.controle.vista(self.escolhida())
        if self._lendo or antes is None:
            return
        campos = [*self.angulos.values(), *self.medidas.values(), *self.centro]
        if not all(c.valido() for c in campos):
            return
        v = self._vista
        mostra = self.mostra.valor()
        novo = replace(v, nome=self.nome.text().strip() or v.nome, escala=self.escala.valor(), acompanha=self.acompanha.isChecked(),
                       grupo_id=v.grupo_id if mostra is VALOR_MISTO else "" if mostra in (TUDO, ESCOLHIDAS) else mostra,
                       vistas=[x for x, c in self.nas_vistas.items() if c.isChecked()] or v.vistas,
                       **{n: round(math.degrees(c.valor()), 6) for n, c in self.angulos.items()},
                       **{n: c.valor() for n, c in self.medidas.items()}, centro=tuple(c.valor() for c in self.centro))
        if mostra == TUDO:
            novo = replace(novo, elementos=[], acompanha=False if v.tipo != vd.LIGACAO else novo.acompanha)
        self._aplicar(novo)

    def _aplicar(self, nova) -> None:
        if self._lendo or not self.escolhida():
            return
        if nova != self._vista:
            self.controle.alterar(self.escolhida(), nova)
        self.atualizar()                          # já, para o próximo campo não gravar o valor antigo; recusada, volta ao que está no projeto

    def _trocar_tipo(self, tipo: str) -> None:
        if not self._lendo:
            self._aplicar(vd.com_tipo(self._vista, tipo))

    def _trocar_lado(self, lado: str) -> None:
        if not self._lendo and lado in vd.LADOS:
            self._aplicar(vd.virada(self._vista, vd.LADOS[lado]))

    def _trocar_isometrica(self, qual: str) -> None:
        if self._lendo or qual == OUTRO:
            return
        angulo = self.controle.angulo_da_tela() if qual == DA_TELA else vd.ISOMETRICAS[qual]
        if angulo is None:
            self.controle.avisar("Abra a vista 3D e deixe-a no ângulo que quer; depois escolha «Como no 3D da tela»")
            self._mostrar()
            return
        self._aplicar(replace(self._vista, azimute=float(angulo[0]), elevacao=float(angulo[1])))

    # --- região -------------------------------------------------------------------------------------------------------
    def _pedir_regiao(self) -> None:
        self.mapa.marcar_regiao(self.botoes["regiao"].isChecked())
        self._dica()

    def _regiao(self, a, b) -> None:
        self.mapa.marcar_regiao(False)
        self.controle.nova_da_regiao(a, b)

    def _dica(self) -> None:
        self.dica_mapa.setText("Clique num canto da região e arraste até o outro." if self.mapa.marcando else
                               "Arraste a caixa, as bordas dela ou a câmera. A roda aproxima; o duplo clique fora da caixa mostra tudo.")

    # --- prévia -------------------------------------------------------------------------------------------------------
    def _desenhar_previa(self) -> None:
        from estructo.aplicacoes import metalica_criadas as mk
        v = self.controle.vista(self.escolhida())
        obra = self.controle.obra() if v is not None else None
        if obra is None:
            self._documento, aviso = None, "" if v is None else "O modelo ainda não tem peças de aço"
        elif v.tipo == vd.LIGACAO:
            self._documento, aviso = mk.documento_da_ligacao(obra.o, obra.cena, v, obra.lugares)
        else:
            self._documento, aviso = mk.documento(obra.o, obra.cena, v)
        if self._documento is not None:
            aviso = f"Escala 1:{self._documento.escala:g}"
        self.aviso.setText(aviso)
        self._pintar_previa()

    def _pintar_previa(self) -> None:
        if self._documento is None:
            self.previa.clear()
            return
        from estructo_ui.folha.desenho_vista import previa_do_documento
        imagem = previa_do_documento(self._documento, self.previa.width(), self.previa.height())
        self.previa.clear() if imagem is None else self.previa.setPixmap(imagem)

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        QTimer.singleShot(0, self._pintar_previa)

    def changeEvent(self, ev) -> None:  # noqa: N802
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._ligar_botoes()
            if self._atrasada:
                self._logo.start()

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):       # o Enter confirma o campo, não fecha nem aciona botão
            return
        super().keyPressEvent(ev)


class EscolherLigacao(QDialog):
    """O nó a detalhar e as vistas dele. `da_selecao`: os nós das peças escolhidas, que ficam na frente."""

    def __init__(self, lugares, da_selecao=(), pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("escolherLigacao")
        self.setWindowTitle("Detalhar uma ligação")
        self.resize(560, 460)
        self.lugares, self.da_selecao = list(lugares), list(da_selecao)
        coluna = QVBoxLayout(self)
        self.filtro = QLineEdit(placeholderText="Filtrar por pilar, viga, nível ou detalhe", clearButtonEnabled=True)
        self.filtro.textChanged.connect(lambda _t: self._encher())
        coluna.addWidget(self.filtro)
        self.so_selecao = QCheckBox("Só as ligações das peças escolhidas")
        self.so_selecao.setObjectName("ligacaoSoSelecao")
        self.so_selecao.setChecked(bool(self.da_selecao))
        self.so_selecao.setEnabled(bool(self.da_selecao))
        self.so_selecao.toggled.connect(lambda _v: self._encher())
        coluna.addWidget(self.so_selecao)
        self.lista = QListWidget()
        self.lista.setObjectName("listaLigacoes")
        self.lista.currentItemChanged.connect(lambda *_: self._padrao())
        self.lista.itemDoubleClicked.connect(lambda _i: self.accept())
        coluna.addWidget(self.lista, 1)
        coluna.addWidget(QLabel("Vistas na folha"))
        linha = QHBoxLayout()
        self.caixas = {}
        for x in vd.DA_LIGACAO:
            self.caixas[x] = QCheckBox(x)
            self.caixas[x].toggled.connect(lambda _v: self._ligar())
            linha.addWidget(self.caixas[x])
        coluna.addLayout(linha)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Criar a vista")
        self.botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        coluna.addWidget(self.botoes)
        self._encher()

    def _encher(self) -> None:
        from estructo_ui.comandos import normalizar
        self.lista.clear()
        texto = normalizar(self.filtro.text())
        self._visiveis = [x for x in (self.da_selecao if self.so_selecao.isChecked() else self.lugares)
                          if texto in normalizar(f"{x.onde} {x.detalhe}")]
        for x in self._visiveis:
            self.lista.addItem(f"{x.onde}  ·  {x.detalhe}")
        self.lista.setCurrentRow(0)
        self._ligar()

    def lugar(self):
        k = self.lista.currentRow()
        return self._visiveis[k] if 0 <= k < len(self._visiveis) else None

    def vistas(self) -> list[str]:
        return [x for x, c in self.caixas.items() if c.isChecked()]

    def _padrao(self) -> None:
        if (x := self.lugar()) is not None:
            for nome, c in self.caixas.items():
                c.setChecked(nome in vd.padrao_da_ligacao(x.tipo))

    def _ligar(self) -> None:
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(self.lugar() is not None and bool(self.vistas()))


def _coluna(titulo: str, *partes) -> QWidget:
    quadro = QWidget()
    coluna = QVBoxLayout(quadro)
    coluna.setContentsMargins(0, 0, 0, 0)
    coluna.setSpacing(4)
    if titulo:
        coluna.addWidget(QLabel(titulo))
    for k, x in enumerate(partes):
        coluna.addWidget(x, 0 if k else 1)
        if k:                                       # a legenda embaixo
            x.setWordWrap(True)
            pintar(x, lambda: f"color:{CORES.texto_secundario};")
    return quadro
