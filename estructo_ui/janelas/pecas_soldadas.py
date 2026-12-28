"""MET.25: «Soldar peças» (a principal, as outras e a solda) e «Peças e conjuntos» (o que sai da fábrica, com marcas e pesos).

As janelas não tocam no modelo: entregam a diferença ao `executor` de quem abriu, como a vista de trabalho.
"""
from __future__ import annotations

import os
from collections.abc import Callable

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import execucao_global as eg
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import pecas_e_conjuntos as pc
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.unidades import formatar_grandeza, formatar_numero
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.janelas import em_segundo_plano
from estructo_ui.janelas.marcas_metalicas import AbaDasMarcas
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

PAPEL = Qt.ItemDataRole.UserRole
EXPLICA = {ps.FABRICA: "As peças saem da fábrica soldadas, com uma marca só (multiple part).",
           ps.COMPOSTA: "As partes formam uma peça só, como um perfil montado de chapas.",
           ps.OBRA: "As peças são soldadas na montagem: cada uma sai da fábrica com a marca dela."}


class JanelaSoldar(QDialog):
    def __init__(self, edificio, ids, executor: Callable, pai: QWidget | None = None) -> None:
        """`ids`: as peças escolhidas. `executor(diferença)`: True se o modelo mudou."""
        super().__init__(pai)
        self.setObjectName("janelaSoldar")
        self.setWindowTitle("Soldar peças")
        self.edificio, self.executor = edificio, executor
        todas = ps.pecas(edificio)
        self.pecas = [(i, *todas[i]) for i in dict.fromkeys(ids) if i in todas]
        coluna = QVBoxLayout(self)
        coluna.setSpacing(10)
        coluna.addWidget(QLabel("Marque a peça principal. As outras se soldam nela.", wordWrap=True))
        self.tabela = t = QTableWidget(len(self.pecas), 5)
        t.setObjectName("soldarPecas")
        t.setHorizontalHeaderLabels(("Principal", "Peça", "Tipo", "Perfil ou chapa", "Classe"))
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        t.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        t.verticalHeader().hide()
        self.grupo = QButtonGroup(self)
        # a mais pesada, de preferência um perfil: é a que manda na montagem
        principal = max(range(len(self.pecas)), key=lambda k: (self.pecas[k][1] != ps.CHAPA, ps.massa(edificio, *self.pecas[k][1:])), default=0)
        for r, (i, tipo, obj) in enumerate(self.pecas):
            botao = QRadioButton(checked=r == principal)
            self.grupo.addButton(botao, r)
            caixa = QWidget()
            linha = QHBoxLayout(caixa)
            linha.setContentsMargins(0, 0, 0, 0)
            linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignCenter)
            t.setCellWidget(r, 0, caixa)
            for c, texto in enumerate((obj.nome, tipo, ps.descricao(tipo, obj), ps.classe(edificio, i, todas)), 1):
                t.setItem(r, c, QTableWidgetItem(texto))
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        t.setMinimumHeight(min(320, 34 + 32 * max(2, len(self.pecas))))
        coluna.addWidget(t, 1)
        campos = QFormLayout()
        self.uniao = CampoEscolha([(u, u) for u in ps.UNIOES], ps.FABRICA)
        self.tipo = CampoEscolha([(u, u) for u in ps.TIPOS_DE_SOLDA], ps.FILETE)
        self.perna = CampoNumerico("comprimento_armadura", 0.0, minimo=0.0, maximo=50.0, casas=1)
        self.lados = CampoEscolha([(u, u) for u in ps.LADOS], ps.CONTORNO)
        self.eletrodo = CampoEscolha([(u, u) for u in ps.ELETRODOS], ps.ELETRODOS[0])
        self.explica, self.minima = QLabel(wordWrap=True), QLabel(wordWrap=True)
        for w in (self.explica, self.minima):
            pintar(w, lambda: f"color:{CORES.texto_secundario};")
        for texto, campo in (("União", self.uniao), ("", self.explica), ("Solda", self.tipo), ("Perna do filete", self.perna), ("", self.minima),
                             ("Onde", self.lados), ("Eletrodo", self.eletrodo)):
            campos.addRow(texto, campo)
        self._campos = campos
        coluna.addLayout(campos)
        self.aviso = QLabel(wordWrap=True)
        self.aviso.setObjectName("soldarAviso")
        pintar(self.aviso, lambda: f"color:{CORES.vermelho};")
        coluna.addWidget(self.aviso)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao = QPushButton("Soldar", default=True)
        self.botao.clicked.connect(lambda *_: self.soldar())
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        rodape.addWidget(self.botao)
        rodape.addWidget(cancelar)
        coluna.addLayout(rodape)
        for campo in (self.uniao, self.tipo):
            campo.escolhaAlterada.connect(lambda _v: self._atualizar())
        self.perna.valorAlterado.connect(lambda _v: self._atualizar())
        self.grupo.idToggled.connect(lambda _i, ligado: ligado and self._atualizar())
        self._atualizar()
        self.resize(560, self.sizeHint().height())

    @property
    def principal(self) -> str:
        k = self.grupo.checkedId()
        return self.pecas[k][0] if 0 <= k < len(self.pecas) else ""

    @property
    def secundarias(self) -> list[str]:
        return [i for i, *_x in self.pecas if i != self.principal]

    def _atualizar(self) -> None:
        self.explica.setText(EXPLICA[self.uniao.valor()])
        filete = self.tipo.valor() == ps.FILETE
        for campo in (self.perna, self.minima):
            self._campos.setRowVisible(campo, filete)
        minima = cs.perna_minima(self.edificio, self.principal, self.secundarias)
        self.minima.setText(f"0 usa a mínima da NBR 8800 para estas espessuras: {formatar_numero(minima, 0)} mm.")
        avisos = []
        if len(self.pecas) < 2:
            avisos.append("Escolha duas ou mais peças de aço: perfis ou chapas. Parafuso não se solda.")
        elif longe := cs.sem_contato(self.edificio, [ps.SoldaMetalica(principal=self.principal, secundarias=self.secundarias)]):
            avisos.append("Não encosta" + ("m" if len(longe) > 1 else "") + f" em {longe[0][0]}: " + ", ".join(b for _a, b in longe) + ".")
        perna = self.perna.valor()
        if filete and perna and perna < minima:
            avisos.append(f"A perna é menor que a mínima da NBR 8800 ({formatar_numero(minima, 0)} mm).")
        self.aviso.setText(" ".join(avisos))
        self.aviso.setVisible(bool(avisos))
        self.botao.setEnabled(len(self.pecas) > 1)

    def soldar(self) -> bool:
        if not self.perna.valido():
            return False
        try:
            dif = ps.soldar(self.edificio, self.principal, self.secundarias, self.uniao.valor(), self.tipo.valor(),
                            self.perna.valor() if self.tipo.valor() == ps.FILETE else 0.0, self.lados.valor(), self.eletrodo.valor())
        except cm.ComandoRecusado as recusa:
            self.aviso.setText(str(recusa)[:1].upper() + str(recusa)[1:] + ".")
            self.aviso.show()
            return False
        if not self.executor(dif):
            return False
        self.accept()
        return True


COLUNAS = ("Marca", "Peça", "Perfil ou chapa", "Classe", "Quant.", "kg/un.", "kg", "No modelo")
COLUNAS_DAS_SOLDAS = ("Solda", "Peça principal", "Soldadas nela", "União", "Descrição", "Resistência")
COLUNAS_DA_CONTA = ("Peça soldada", "Verificação", "Item da NBR 8800", "Solicitação", "Resistência", "Aproveitamento")


def _situacao(v: sm.SoldaVerificada) -> str:
    return v.situacao if v.aproveitamento is None else f"{v.situacao} ({formatar_numero(100 * v.aproveitamento, 0)} %)"


def _medida(valor: float, unidade: str) -> str:
    """O cordão e a força na unidade da tela; as medidas em mm."""
    if grandeza := {"kN/m": "forca_por_comprimento", "kN": "forca", "kN·m": "momento"}.get(unidade):
        return formatar_grandeza(valor, grandeza, 2 if grandeza == "momento" else 1, True)
    return f"{formatar_numero(valor, 0 if unidade == 'mm' else 2)} {unidade}"


class JanelaPecasEConjuntos(QDialog):
    pecasEscolhidas = Signal(object)                 # ids do modelo da linha clicada
    # MT.2g: a janela aparece e a lista, que num galpão é a fabricação de centenas de peças, entra logo depois do primeiro quadro.
    # ESTRUCTO_LISTA_DEPOIS_DO_QUADRO=0: já pronta ao abrir (os testes)
    LISTA_DEPOIS_DO_QUADRO = os.environ.get("ESTRUCTO_LISTA_DEPOIS_DO_QUADRO", "1") != "0"

    def __init__(self, projeto, edificio, executor: Callable, pai: QWidget | None = None, selecao=(), marcas: bool = False,
                 depois_do_quadro: bool = False) -> None:
        """`selecao`: as peças escolhidas no modelo. `marcas`: abre na aba das marcas. `depois_do_quadro`: a lista entra com a janela já na tela."""
        super().__init__(pai)
        self.setObjectName("janelaPecasEConjuntos")
        self.setWindowTitle(f"Peças e conjuntos: {edificio.nome}")
        self.resize(1040, 640)
        self.projeto, self.edificio, self.executor = projeto, edificio, executor
        self.versao: Callable = lambda: None         # quem abre a janela troca pela marca do modelo, que muda a cada alteração
        self._lida = None
        coluna = QVBoxLayout(self)
        coluna.setSpacing(8)
        self.abas = QTabWidget()
        self.arvore = QTreeWidget(alternatingRowColors=True, uniformRowHeights=True)
        self.arvore.setHeaderLabels(COLUNAS)
        self.arvore.itemClicked.connect(self._da_peca)
        self.tabela = QTableWidget(0, len(COLUNAS_DAS_SOLDAS), alternatingRowColors=True)
        self.tabela.setHorizontalHeaderLabels(COLUNAS_DAS_SOLDAS)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.verticalHeader().hide()
        self.tabela.itemSelectionChanged.connect(self._da_solda)
        soldas = QWidget()
        das_soldas = QVBoxLayout(soldas)
        das_soldas.addWidget(self.tabela, 3)
        self.conta = QTableWidget(0, len(COLUNAS_DA_CONTA), alternatingRowColors=True)
        self.conta.setHorizontalHeaderLabels(COLUNAS_DA_CONTA)
        self.conta.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.conta.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.conta.verticalHeader().hide()
        das_soldas.addWidget(self.conta, 2)
        self.nota = QLabel(wordWrap=True)
        pintar(self.nota, lambda: f"color:{CORES.texto_secundario};")
        das_soldas.addWidget(self.nota)
        linha = QHBoxLayout()
        self.botao_verificar = QPushButton("Verificar resistência", toolTip="Verifica todas as soldas com os esforços do pórtico (NBR 8800, 6.2.5)")
        self.botao_verificar.clicked.connect(lambda *_: self.verificar())
        linha.addWidget(self.botao_verificar)
        self.botao_separar = QPushButton("Separar", enabled=False, toolTip="Desfaz as soldas escolhidas; as peças ficam no lugar")
        self.botao_separar.clicked.connect(lambda *_: self.separar())
        linha.addWidget(self.botao_separar)
        linha.addStretch(1)
        das_soldas.addLayout(linha)
        self.abas.addTab(self.arvore, "Peças")
        self.abas.addTab(soldas, "Soldas")
        self.marcas = AbaDasMarcas(self)
        self.abas.addTab(self.marcas, "Marcas")
        coluna.addWidget(self.abas, 1)
        self.total, self.avisos = QLabel(), QLabel(wordWrap=True)
        self.total.setStyleSheet("font-weight:600;")
        pintar(self.avisos, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.total)
        coluna.addWidget(self.avisos)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        rodape = QHBoxLayout()
        self.botao_cnc = QPushButton("Exportar para CNC…", toolTip="Arquivos NC e DXF das peças para as máquinas da fábrica")
        self.botao_cnc.clicked.connect(lambda *_: self.exportar_cnc())
        rodape.addWidget(self.botao_cnc)
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self.verificadas: list[sm.SoldaVerificada] | None = None
        self._falta_ler = True
        self._selecao = selecao
        if marcas:
            self.abas.setCurrentWidget(self.marcas)
        self.abas.currentChanged.connect(self._mudou_aba)
        if not depois_do_quadro:
            self._ler_a_primeira_vez()

    def _ler_a_primeira_vez(self) -> None:
        if self._falta_ler:
            self.recarregar()
            self.marcas.escolher(self._selecao)
            self._mudou_aba(self.abas.currentIndex())

    def paintEvent(self, evento) -> None:
        super().paintEvent(evento)
        if self._falta_ler:
            QTimer.singleShot(0, self, self._ler_a_primeira_vez)

    def changeEvent(self, evento) -> None:
        """De volta a esta janela, a lista é a do modelo de agora."""
        super().changeEvent(evento)
        if evento.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and not self._falta_ler and self.versao() != self._lida:
            self.verificadas = None                               # a conta era do modelo de antes
            self.recarregar()

    def acompanhar(self, versao: Callable) -> None:
        self.versao, self._lida = versao, versao()

    def recarregar(self) -> None:
        self._falta_ler = False
        self._lida = self.versao()
        f = fb.fabricacao(self.edificio, self.projeto.criterios)
        q = self.quadro = pc.quadro(self.edificio, self.projeto.criterios, f)
        self.marcas.preencher(f)
        self.abas.setTabText(2, "Marcas" + (f" ({self.marcas.pendentes} a rever)" if self.marcas.pendentes else ""))
        abertos = {self.arvore.topLevelItem(k).text(0).split(" (")[0]: self.arvore.topLevelItem(k).isExpanded() for k in range(self.arvore.topLevelItemCount())}
        self.arvore.clear()
        for grupo, itens in q.grupos.items():
            if not itens:
                continue
            total = sum(i.quantidade for i in itens)
            pai = QTreeWidgetItem([f"{grupo} ({total})"])
            pai.setFirstColumnSpanned(True)
            fonte = pai.font(0)
            fonte.setBold(True)
            pai.setFont(0, fonte)
            self.arvore.addTopLevelItem(pai)
            pai.setFirstColumnSpanned(True)
            for i in itens:
                no = self._no(i)
                pai.addChild(no)
                for p in i.partes:
                    no.addChild(self._no(p))
            pai.setExpanded(abertos.get(grupo, True))
        for c in range(len(COLUNAS)):
            self.arvore.resizeColumnToContents(c)
        self.arvore.setColumnWidth(0, max(110, self.arvore.columnWidth(0)))
        self.arvore.setColumnWidth(0, 130)
        linhas = pc.soldas(self.edificio)
        self.tabela.setRowCount(len(linhas))
        for r, s in enumerate(linhas):
            for c, texto in enumerate((s.nome, s.principal, s.secundarias, s.uniao, s.descricao, "")):
                item = QTableWidgetItem(texto)
                item.setData(PAPEL, s)
                self.tabela.setItem(r, c, item)
        self.botao_verificar.setEnabled(bool(linhas))
        self._mostrar_resistencias()
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.abas.setTabText(1, f"Soldas ({len(linhas)})")
        self.total.setText(f"Peso total: {formatar_numero(q.peso, 1)} kg")
        self._mostrar_avisos()

    # -- a resistência das soldas (MET.25b)
    def _mudou_aba(self, k: int) -> None:
        """Com o pórtico na memória a conta é curta: a aba já abre verificada."""
        if k == 1 and self.verificadas is None and self.edificio.soldas_metalicas and (portico := eg.portico_da_sessao(self.projeto, self.edificio)) is not None:
            self.verificar(portico)

    def verificar(self, portico=None) -> bool:
        self._ler_a_primeira_vez()
        def contar():
            return sm.verificar(self.projeto, self.edificio, portico or eg.portico_para_consulta(self.projeto, self.edificio, "soldas"))
        try:
            self.verificadas = em_segundo_plano.executar(contar, "Verificando as soldas com os esforços do pórtico…", self, titulo="Resistência das soldas")
        except Exception as erro:  # noqa: BLE001 (o pórtico pode não ter solução: a janela diz por quê e segue com os cordões medidos)
            self.verificadas = sm.verificar(self.projeto, self.edificio)
            self._mostrar_resistencias()
            self.nota.setText(f"Sem os esforços do pórtico: {erro}")
            return False
        self._mostrar_resistencias()
        return True

    def _mostrar_avisos(self) -> None:
        """Com as soldas verificadas, o aviso que manda verificá-las sai."""
        avisos = [a for a in self.quadro.avisos if self.verificadas is None or a != cs.AVISO_DAS_SOLDAS]
        self.avisos.setText("\n".join(a[:1].upper() + a[1:] for a in avisos))
        self.avisos.setVisible(bool(avisos))

    def _mostrar_resistencias(self) -> None:
        self._mostrar_avisos()
        por: dict[str, list] = {}
        for v in self.verificadas or ():
            por.setdefault(v.solda_id, []).append(v)
        cores = {sm.NAO_ATENDE: CORES.vermelho, sm.ATENDE: CORES.verde_ok, sm.SEM_CONTA: CORES.ambar}
        for r in range(self.tabela.rowCount()):
            item = self.tabela.item(r, len(COLUNAS_DAS_SOLDAS) - 1)
            v = sm.pior(por.get(item.data(PAPEL).id, []))
            item.setText(_situacao(v) if v else "")
            item.setToolTip(v.motivo if v else "")
            if v and v.situacao in cores:
                item.setForeground(QColor(cores[v.situacao]))
        self._mostrar_conta()

    def _mostrar_conta(self) -> None:
        """As contas das soldas escolhidas; sem escolha, o resumo de todas."""
        ids = {s.id for s in self._escolhidas()}
        vistas = [v for v in self.verificadas or () if v.solda_id in ids]
        nomes = {i: o.nome for i, (_t, o) in ps.pecas(self.edificio).items()} if vistas else {}
        linhas = []
        for v in vistas:
            peca = nomes.get(v.pecas[1], "")
            if not v.conferencias or v.aproveitamento is None:
                linhas.append((peca, f"{v.situacao}: {v.motivo}" if v.motivo else v.situacao, "", "", "", ""))
            linhas += [(peca, c.titulo, c.item, _medida(c.sd, c.unidade), _medida(c.rd, c.unidade),
                        ("Atende" if c.ok else "Não atende") if c.disposicao else f"{formatar_numero(100 * c.aproveitamento, 0)} %") for c in v.conferencias]
        self.conta.setRowCount(len(linhas))
        for r, textos in enumerate(linhas):
            for c, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                if c > 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.conta.setItem(r, c, item)
        self.conta.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.conta.horizontalHeader().setStretchLastSection(True)
        self.conta.setVisible(bool(linhas))
        if self.verificadas is None:
            self.nota.setText("" if not self.edificio.soldas_metalicas else "Resistência ainda não verificada.")
        elif not vistas:
            self.nota.setText(sm.resumo(self.verificadas) + ". Escolha uma solda para ver a conta.")
        else:
            textos: dict[str, list[str]] = {}                # as peças da mesma solda com a mesma nota saem juntas
            for v in vistas:
                partes = [f"filete de {formatar_numero(v.perna, 0)} mm em {formatar_numero(v.comprimento, 0)} mm de cordão" if v.perna and v.comprimento else "",
                          v.caso, *v.avisos]
                if texto := "; ".join(x for x in partes if x):
                    textos.setdefault(texto, []).append(nomes.get(v.pecas[1], ""))
            self.nota.setText("\n".join(f"{', '.join(quem)}: {texto}." for texto, quem in textos.items()))

    @staticmethod
    def _no(i: pc.Item) -> QTreeWidgetItem:
        peso = ("", "") if not i.peso else (formatar_numero(i.peso, 1), formatar_numero(i.total, 1))
        no = QTreeWidgetItem([i.marca, i.peca, i.descricao, i.classe, str(i.quantidade), *peso, i.nomes])
        for c in (4, 5, 6):
            no.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        no.setData(0, PAPEL, i.ids)
        return no

    def exportar_cnc(self):
        """As peças ou os conjuntos escolhidos na lista; sem escolha, todos."""
        from estructo_ui.janelas import exportar_cnc
        return exportar_cnc.abrir(self.projeto, self.edificio, self, [m for i in self.arvore.selectedItems() if i.parent() is not None and (m := i.text(0))])

    def _da_peca(self, item, _coluna: int) -> None:
        if ids := item.data(0, PAPEL):
            self.pecasEscolhidas.emit(tuple(ids))

    def _escolhidas(self) -> list:
        return [self.tabela.item(i.row(), 0).data(PAPEL) for i in self.tabela.selectionModel().selectedRows()]

    def _da_solda(self) -> None:
        soldas = self._escolhidas()
        self.botao_separar.setEnabled(bool(soldas))
        if soldas:
            self.pecasEscolhidas.emit(tuple(dict.fromkeys(i for s in soldas for i in s.ids)))
        self._mostrar_conta()

    def separar(self) -> bool:
        soldas = self._escolhidas()
        if not soldas or not self.executor(ps.separar(self.edificio, [s.id for s in soldas])):
            return False
        self.verificadas = None                      # o caminho das forças mudou
        self.recarregar()
        self._mudou_aba(self.abas.currentIndex())
        return True
