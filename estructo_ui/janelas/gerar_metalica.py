"""MET.22e: a parte da estrutura metálica no «Gerar detalhamento»: a árvore com os desenhos que podem sair (vistas criadas, montagem, ligações,
peças e conjuntos, chapas e listas) e o formato da folha de cada conjunto de peças. Tudo marcado é a estrutura inteira."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from estructo.aco.numeracao import _lista
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes.metalica_folha import GABARITO
from estructo.desenho import folhas_metalicas as fm
from estructo_ui.comandos import normalizar
from estructo_ui.entrada import CampoEscolha
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar
from estructo_ui.vistas_desenho_tela import DESENHOS

PAPEL = Qt.ItemDataRole.UserRole
VISTAS = "Vistas criadas"
COLUNAS_DOS_TIPOS = 4
MARCADO, DESMARCADO = Qt.CheckState.Checked, Qt.CheckState.Unchecked


class EscolhaMetalica(QGroupBox):
    def __init__(self, edificio, obra, criterios, selecao=frozenset(), padrao: str = "A1") -> None:
        super().__init__("Estrutura metálica")
        self.setObjectName("escolhaMetalica")
        self.edificio, self.criterios = edificio, criterios
        self.selecao = frozenset(selecao)
        self.itens = md.inventario(obra) if obra is not None else []
        coluna = QVBoxLayout(self)
        botoes = QHBoxLayout()
        self.botoes = {}
        for nome, texto, desenho, dica, funcao in (
                ("tudo", "Estrutura inteira", "pecas_conjuntos", "Marca todos os desenhos e as vistas que estão na lista de emissão", self.marcar_tudo),
                ("nada", "Nada", "nada_marcado", "Desmarca tudo, para escolher um a um", self.desmarcar_tudo),
                ("selecao", "Só a seleção", "detalhar_selecao", "Marca só os desenhos das peças escolhidas no modelador", self.marcar_selecao)):
            b = QToolButton(text=texto, icon=icone(desenho), toolTip=dica)
            b.setObjectName(f"metalica_{nome}")
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(26, 26))
            b.clicked.connect(lambda _=False, f=funcao: f())
            self.botoes[nome] = b
            botoes.addWidget(b)
        self.botoes["selecao"].setEnabled(bool(self.da_selecao()))
        self.filtro = QLineEdit(placeholderText="Filtrar marca, perfil ou detalhe", clearButtonEnabled=True)
        self.filtro.setObjectName("metalica_filtro")
        self.filtro.textChanged.connect(self._filtrar)
        botoes.addWidget(self.filtro, 1)
        coluna.addLayout(botoes)
        coluna.addLayout(self._caixas_dos_tipos())
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreMetalica")
        self.arvore.setHeaderHidden(True)
        self.arvore.setMinimumHeight(130)
        self.arvore.setColumnCount(2)
        self.arvore.itemChanged.connect(lambda *_: self._contar())
        coluna.addWidget(self.arvore, 1)
        self._montar()
        form = QGridLayout()
        self.formatos = {}
        for k, (grupo, rotulo) in enumerate(fm.GRUPOS.items()):
            c = CampoEscolha([(fm.rotulo(o, padrao), " ".join(o)) for o in fm.OPCOES], " ".join(fm.arranjo(criterios, grupo)))
            c.setObjectName(f"formato_{grupo}")
            self.formatos[grupo] = c
            nome = QLabel(f"Folha de {rotulo[0].lower()}{rotulo[1:]}")
            nome.setBuddy(c)
            form.addWidget(nome, 0, k)
            form.addWidget(c, 1, k)
        coluna.addLayout(form)
        self.refazer = QCheckBox()
        self.refazer.setObjectName("metalica_refazer")
        self.refazer.setToolTip("Tira os desenhos marcados das folhas ainda não emitidas e monta de novo no formato escolhido. A arrumação feita à "
                                "mão nessas folhas se perde; a folha emitida não muda")
        coluna.addWidget(self.refazer)
        # AS.2b: a prancha que sai sem as marcas guardadas pode ficar diferente do modelo
        self.numerar = QCheckBox("Guardar as marcas das peças e os nomes dos detalhes ao gerar")
        self.numerar.setObjectName("metalica_numerar")
        self.numerar.setToolTip("O mesmo que «Numerar peças»: daqui em diante, mudar uma peça não renumera as outras")
        self.aviso_das_marcas = QLabel(wordWrap=True)
        self.aviso_das_marcas.setObjectName("metalica_aviso_das_marcas")
        pintar(self.aviso_das_marcas, lambda: f"color:{CORES.ambar};font-weight:600;")
        texto = self._das_marcas(obra)
        self.aviso_das_marcas.setText(texto)
        for w in (self.aviso_das_marcas, self.numerar):
            w.setVisible(bool(texto))
            coluna.addWidget(w)
        self._contar()

    @staticmethod
    def _das_marcas(obra) -> str:
        """O que falta guardar; vazio com tudo em dia."""
        if obra is None:
            return ""
        n = obra.o.f.numeracao
        if not n.numerada:
            return "As marcas ainda são provisórias: mudar uma peça pode renumerar as outras depois da prancha emitida."
        if obra.nomes.faltam:
            return "Os nomes dos detalhes típicos (DET., BASE) ainda são provisórios."
        a_rever = len(n.mudadas) + len(n.sem_marca) + sum(g.novo or g.mudou for g in obra.nomes.grupos) + len(obra.nomes.passaram)
        if not a_rever:
            return ""
        # «Numerar peças» mostra as peças e as chapas; dos detalhes típicos, só este aviso fala (AS.2c)
        tipicos = f" Reveja os detalhes típicos {_lista(obra.nomes.mudados, 6)}." if obra.nomes.mudados else ""
        if obra.nomes.passaram:
            tipicos += f" Nós ou bases que ficaram iguais aos de outro detalhe: {_lista(obra.nomes.trocas, 6)}."
        return f"{a_rever} marcas ou detalhes mudaram ou são novos desde a última numeração. Veja as peças em «Numerar peças».{tipicos}"

    def _montar(self) -> None:
        self.arvore.blockSignals(True)
        self.folhas_da_arvore: list[QTreeWidgetItem] = []
        por: dict[str, list] = {VISTAS: [(v.id, v.nome, v.tipo, v.emitir) for v in self.edificio.vistas_desenho]}
        for x in self.itens:
            por.setdefault(x.grupo, []).append((x.nome, x.nome, x.texto, x.grupo != md.GRUPO_GABARITOS or x.nome in self._ja_desenhados()))
        for grupo in (VISTAS, *md.GRUPOS):
            if not por.get(grupo):
                continue
            pai = QTreeWidgetItem([grupo])
            pai.setFlags(pai.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            self.arvore.addTopLevelItem(pai)
            for chave, nome, texto, ligado in por[grupo]:
                item = QTreeWidgetItem(pai, [nome, texto])
                item.setData(0, PAPEL, (grupo, chave))
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(0, MARCADO if ligado else DESMARCADO)
                if grupo == VISTAS:
                    item.setIcon(0, icone(DESENHOS[texto]))
                self.folhas_da_arvore.append(item)
            pai.setExpanded(grupo in (VISTAS, md.GRUPO_MONTAGEM))
        self.arvore.setColumnWidth(0, 250)
        self.arvore.blockSignals(False)

    # --- os tipos de detalhe (AS.2z5) ----------------------------------------------------------------------------------
    def _caixas_dos_tipos(self) -> QGridLayout:
        """Uma caixa por tipo de detalhe que a obra tem: marca e desmarca de uma vez os desenhos dele na árvore."""
        self.tipo_de = {(x.grupo, x.nome): md.tipo_de_detalhe(x) for x in self.itens}
        grade, self.tipos = QGridLayout(), {}
        tem = set(self.tipo_de.values()) | ({VISTAS} if self.edificio.vistas_desenho else set())
        for k, tipo in enumerate(t for t in (VISTAS, *md.TIPOS) if t in tem):
            c = QCheckBox(tipo)
            c.setObjectName(f"tipo_{normalizar(tipo).replace(' ', '_')}")
            c.setToolTip("Marca ou desmarca todos os desenhos deste tipo")
            c.clicked.connect(lambda _=False, t=tipo: self.marcar_tipo(t, not self._tudo_do_tipo(t)))
            grade.addWidget(c, k // COLUNAS_DOS_TIPOS, k % COLUNAS_DOS_TIPOS)
            self.tipos[tipo] = c
        return grade

    def _do_tipo(self, tipo: str) -> list[QTreeWidgetItem]:
        return [i for i in self.folhas_da_arvore if self.tipo_de.get(i.data(0, PAPEL), VISTAS) == tipo]

    def _tudo_do_tipo(self, tipo: str) -> bool:
        return all(i.checkState(0) == MARCADO for i in self._do_tipo(tipo))

    def marcar_tipo(self, tipo: str, ligado: bool) -> None:
        do_tipo = {i.data(0, PAPEL) for i in self._do_tipo(tipo)}
        antes = self.marcados()
        self._marcar(lambda g, c: ligado if (g, c) in do_tipo else (g, c) in antes)

    # --- marcar -------------------------------------------------------------------------------------------------------
    def _marcar(self, quais) -> None:
        """`quais`: função de (grupo, chave)."""
        self.arvore.blockSignals(True)
        for item in self.folhas_da_arvore:
            item.setCheckState(0, MARCADO if quais(*item.data(0, PAPEL)) else DESMARCADO)
        self.arvore.blockSignals(False)
        self._contar()

    def _das_vistas(self) -> set[str]:
        return {v.id for v in self.edificio.vistas_desenho if v.emitir}

    def _ja_desenhados(self) -> set[str]:
        """MET.34c: o gabarito em tamanho real só entra na estrutura inteira depois de pedido uma vez."""
        return {d.nome for d in self.edificio.documentos if (d.aplicacao or {}).get(GABARITO)}

    def marcar_tudo(self) -> None:
        emitem = self._das_vistas()
        ja = self._ja_desenhados()
        self._marcar(lambda g, c: c in {VISTAS: emitem, md.GRUPO_GABARITOS: ja}.get(g, (c,)))

    def desmarcar_tudo(self) -> None:
        self._marcar(lambda _g, _c: False)

    def da_selecao(self) -> set[tuple]:
        """(grupo, chave) dos desenhos das peças escolhidas: a peça pede o conjunto dela; a chapa, só o desenho da chapa."""
        chapas = self.selecao & {c.id for c in self.edificio.chapas_metalicas}      # a chapa típica é das peças, e não se escolhe no modelo
        return {(x.grupo, x.nome) for x in self.itens if x.elementos & {md.GRUPO_CONJUNTOS: self.selecao, md.GRUPO_CHAPAS: chapas}.get(x.grupo, frozenset())}

    def marcar_selecao(self) -> None:
        pedidos = self.da_selecao()
        self._marcar(lambda g, c: (g, c) in pedidos)
        for k in range(self.arvore.topLevelItemCount()):
            pai = self.arvore.topLevelItem(k)
            pai.setExpanded(pai.checkState(0) != DESMARCADO)
        if (primeiro := next((i for i in self.folhas_da_arvore if i.checkState(0) == MARCADO), None)) is not None:
            self.arvore.scrollToItem(primeiro.parent(), QTreeWidget.ScrollHint.PositionAtTop)

    def marcados(self) -> set[tuple]:
        return {i.data(0, PAPEL) for i in self.folhas_da_arvore if i.checkState(0) == MARCADO}

    def _filtrar(self, texto: str) -> None:
        texto = normalizar(texto)
        for item in self.folhas_da_arvore:
            item.setHidden(texto not in normalizar(f"{item.text(0)} {item.text(1)}"))
        for k in range(self.arvore.topLevelItemCount()):
            pai = self.arvore.topLevelItem(k)
            visiveis = any(not pai.child(i).isHidden() for i in range(pai.childCount()))
            pai.setHidden(not visiveis)
            # com filtro, marcar o grupo marcaria também o que está escondido
            pai.setFlags(pai.flags() & ~Qt.ItemFlag.ItemIsUserCheckable if texto else pai.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if texto:
                pai.setExpanded(visiveis)

    def _contar(self) -> None:
        if not hasattr(self, "refazer"):
            return
        for k in range(self.arvore.topLevelItemCount()):
            pai = self.arvore.topLevelItem(k)
            n = sum(pai.child(i).checkState(0) == MARCADO for i in range(pai.childCount()))
            self.arvore.blockSignals(True)
            pai.setText(1, f"{n} de {pai.childCount()}")
            self.arvore.blockSignals(False)
        for tipo, c in self.tipos.items():
            estados = {i.checkState(0) for i in self._do_tipo(tipo)}
            c.setCheckState(estados.pop() if len(estados) == 1 else Qt.CheckState.PartiallyChecked)
        das_folhas = {v.id for v in self.edificio.vistas_folha}                  # os esquemas de localização saem com o desenho deles
        n = sum(i in das_folhas for i in fm.nas_folhas(self.edificio, self.nomes())[0])
        self.refazer.setText(f"Refazer as folhas já montadas destes desenhos ({n})")
        self.refazer.setEnabled(bool(n))
        if (janela := self.window()) is not self and hasattr(janela, "_atualizar"):
            janela._atualizar()  # noqa: SLF001

    # --- a escolha ----------------------------------------------------------------------------------------------------
    def nomes(self) -> frozenset[str]:
        """Os nomes dos itens marcados; o de montagem pode ter vários documentos (`metalica_folha.ITEM`)."""
        vistas = {v.id: v.nome for v in self.edificio.vistas_desenho}
        return frozenset(vistas[c] if g == VISTAS else c for g, c in self.marcados())

    def escolha(self) -> md.Escolha | None:
        """None: a estrutura inteira, com as vistas marcadas para emitir."""
        marcados = self.marcados()
        vistas = frozenset(c for g, c in marcados if g == VISTAS)
        desenhos = frozenset(c for g, c in marcados if g != VISTAS)
        gabaritos = {x.nome for x in self.itens if x.grupo == md.GRUPO_GABARITOS}
        if desenhos - gabaritos == {x.nome for x in self.itens} - gabaritos and vistas == self._das_vistas():
            pedidos = desenhos & gabaritos
            return None if pedidos == gabaritos & self._ja_desenhados() else md.Escolha(vistas, pedidos, inteira=True)
        return md.Escolha(vistas, desenhos)

    def arranjos(self) -> dict[str, list]:
        return {g: c.valor().split() for g, c in self.formatos.items() if c.valor()}
