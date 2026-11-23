"""P.4e2: ferros em 3D com o menu de avisos de colisão (PLANEJAMENTO 11.5, 12.4 e 12.5).

A janela usa a mesma `Vista3D` do modelo (navegação, corte, medir, vistas padrão), carregada com os sólidos da
`colisao.cena`: um tubo por barra, os hospedeiros translúcidos e um marcador por aviso. Ao lado, o menu de avisos da
`propostas.SessaoColisao`: lista com filtro por classe e por elemento, a proposta do item, aceitar, recusar, desfazer
e "Ir para colisão" (câmera no ponto com a caixa de corte em volta).

Seleção ligada: clicar numa barra no 3D emite `barrasSelecionadas` com o ID dela (o editor 2D seleciona o mesmo
objeto); `selecionar_barras` faz o caminho de volta. Com `aplicar` (o editor do documento), aceitar não mexe na sessão:
a proposta vai como comando do documento (desfazer do editor) e o editor recarrega a janela com as barras novas.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QSplitter,
                               QVBoxLayout, QWidget)

from estructo.colisao import cena as cn
from estructo.colisao import ocorrencias as oc
from estructo.colisao import propostas as pr
from estructo_ui.vista3d.widget import Vista3D

CLASSES = (("", "Todas as classes"), ("C1", "C1 Interpenetração"), ("C2", "C2 Espaçamento"),
           ("C3", "C3 Cobrimento"), ("C4", "C4 Concretagem"), ("C5", "C5 Fora do concreto"),
           ("NO", "Nó viga–pilar"))


def _rotulo(item) -> str:
    if isinstance(item, oc.NoVigaPilar):
        return f"Nó (grave): {item.mensagem}"
    return f"{item.classe} ({item.severidade}): {item.mensagem}"


class JanelaArmaduras3D(QWidget):
    barrasSelecionadas = Signal(list)       # IDs das barras escolhidas no 3D
    sessaoMudou = Signal()                  # aceitar, recusar ou desfazer

    def __init__(self, barras, hospedeiros=(), titulo: str = "", aplicar=None, parent=None, contatos=(),
                 pecas=()) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("janelaArmaduras3d")
        self.setWindowTitle(f"Estructo • Ferros em 3D{' • ' + titulo if titulo else ''}")
        self._aplicar = aplicar
        self.motivo_sem_aceitar = ""          # P.4e3a: desenho de aplicação, corrigido nos dados dela
        self.sessao = pr.SessaoColisao(list(barras), list(hospedeiros), tuple(contatos))
        self.pecas = list(pecas)              # W.8: sólidos só de vista (ancoragens da protendida), fora da colisão
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        divisor = QSplitter(Qt.Orientation.Horizontal, self)
        linha.addWidget(divisor)
        self.vista = Vista3D(self)
        for acao in (self.vista.acao_em_janela, self.vista.separador_em_janela, self.vista.acao_menu_em_janela):
            acao.setVisible(False)
        self.vista.elementoClicado.connect(self._clicado)
        divisor.addWidget(self.vista)

        painel = QWidget(divisor)
        painel.setObjectName("menuAvisosColisao")
        coluna = QVBoxLayout(painel)
        titulo_lista = QLabel("Avisos de colisão")
        titulo_lista.setObjectName("tituloAvisosColisao")
        titulo_lista.setStyleSheet("font-weight:600;")
        coluna.addWidget(titulo_lista)
        self.filtro_classe = QComboBox()
        self.filtro_classe.setObjectName("filtroClasseColisao")
        for chave, texto in CLASSES:
            self.filtro_classe.addItem(texto, chave)
        self.filtro_classe.currentIndexChanged.connect(self._preencher)
        coluna.addWidget(self.filtro_classe)
        self.filtro_elemento = QComboBox()
        self.filtro_elemento.setObjectName("filtroElementoColisao")
        self.filtro_elemento.currentIndexChanged.connect(self._preencher)
        coluna.addWidget(self.filtro_elemento)
        # D-382: o alerta leve do cobrimento pelo envolvente sai em toda barra no cobrimento nominal exato; fica na
        # sessão, mas a lista e o 3D só o mostram a pedido
        self.mostrar_leves = QCheckBox("Mostrar alertas leves")
        self.mostrar_leves.setObjectName("mostrarLevesColisao")
        self.mostrar_leves.setToolTip("Alertas de severidade leve (cobrimento pelo diâmetro envolvente, concretagem)")
        self.mostrar_leves.toggled.connect(lambda _l: self._carregar())
        coluna.addWidget(self.mostrar_leves)
        self.lista = QListWidget()
        self.lista.setObjectName("listaColisoes")
        self.lista.setWordWrap(True)
        self.lista.currentRowChanged.connect(self._item_escolhido)
        self.lista.itemDoubleClicked.connect(lambda _i: self.ir_para_colisao())
        coluna.addWidget(self.lista, 1)
        self.proposta = QLabel("")
        self.proposta.setObjectName("propostaColisao")
        self.proposta.setWordWrap(True)
        coluna.addWidget(self.proposta)
        botoes = QHBoxLayout()
        self.botao_ir = QPushButton("Ir para colisão")
        self.botao_ir.setObjectName("irParaColisao")
        self.botao_ir.setToolTip("Leva a câmera ao ponto do aviso, com a caixa de corte em volta")
        self.botao_ir.clicked.connect(self.ir_para_colisao)
        self.botao_aceitar = QPushButton("Aceitar")
        self.botao_aceitar.setObjectName("aceitarColisao")
        self.botao_aceitar.setToolTip("Aplica a proposta como comando (com desfazer) e verifica de novo")
        self.botao_aceitar.clicked.connect(self.aceitar)
        self.botao_recusar = QPushButton("Recusar")
        self.botao_recusar.setObjectName("recusarColisao")
        self.botao_recusar.clicked.connect(self.recusar)
        self.botao_desfazer = QPushButton("Desfazer")
        self.botao_desfazer.setObjectName("desfazerColisao")
        self.botao_desfazer.clicked.connect(self.desfazer)
        self.botao_desfazer.setVisible(aplicar is None)         # no editor, o desfazer é o do documento
        for b in (self.botao_ir, self.botao_aceitar, self.botao_recusar, self.botao_desfazer):
            botoes.addWidget(b)
        coluna.addLayout(botoes)
        self.botao_mostrar = QPushButton("Mostrar tudo")
        self.botao_mostrar.setObjectName("mostrarTudoColisao")
        self.botao_mostrar.setToolTip("Tira a caixa de corte e enquadra todas as barras")
        self.botao_mostrar.clicked.connect(self.mostrar_tudo)
        coluna.addWidget(self.botao_mostrar)
        divisor.addWidget(painel)
        divisor.setSizes([900, 340])
        self._visiveis: list[int] = []        # índice em sessao.pendentes() de cada linha da lista
        self._carregar(enquadrar=True)
        self.resize(1240, 780)

    # --- conteúdo --------------------------------------------------------------------------------------------------
    def _mostra(self, item) -> bool:
        return self.mostrar_leves.isChecked() or getattr(item, "severidade", "grave") != "leve"

    def _carregar(self, enquadrar: bool = False) -> None:
        pend = self.sessao.pendentes()
        marcados = [(k, i) for k, (i, _p) in enumerate(pend) if self._mostra(i)]
        solidos = cn.solidos(self.sessao.barras, self.sessao.hospedeiros) + list(self.pecas)
        cordoalhas = {b.id for b in self.sessao.barras if b.uso == "cordoalha"}
        if cordoalhas:                        # W.8a: capa de PEAD azul das cordoalhas, a cor do VigaCalc
            from estructo.protensao.ancoragem_3d import COR_CAPA
            solidos = [replace(x, cor=COR_CAPA) if x.id in cordoalhas else x for x in solidos]
        for k, item in marcados:                     # o marcador guarda o índice em pendentes()
            m = cn.solidos((), (), [item])[0]
            solidos.append(replace(m, id=f"{cn.PREFIXO_COLISAO}{k}", elemento_id=f"{cn.PREFIXO_COLISAO}{k}"))
        self.vista.cena.carregar_solidos(solidos)
        elementos = sorted({b.elemento for b in self.sessao.barras if b.elemento})
        atual = self.filtro_elemento.currentData()
        self.filtro_elemento.blockSignals(True)
        self.filtro_elemento.clear()
        self.filtro_elemento.addItem("Todos os elementos", "")
        for e in elementos:
            self.filtro_elemento.addItem(e, e)
        k = self.filtro_elemento.findData(atual) if atual else 0
        self.filtro_elemento.setCurrentIndex(max(k, 0))
        self.filtro_elemento.blockSignals(False)
        self.filtro_elemento.setVisible(bool(elementos))
        self._preencher()
        if enquadrar:
            self.vista.enquadrar()
        else:
            self.vista.desenhar()

    def recarregar(self, barras, hospedeiros=None, contatos=None, pecas=None) -> None:
        """Barras novas (o documento mudou): verifica de novo; os recusados continuam recusados."""
        if pecas is not None:
            self.pecas = list(pecas)
        recusados = set(self.sessao.recusados)
        hosp = self.sessao.hospedeiros if hospedeiros is None else list(hospedeiros)
        cont = self.sessao.contatos if contatos is None else tuple(contatos)
        self.sessao = pr.SessaoColisao(list(barras), hosp, cont, recusados=recusados)
        self._carregar()

    def _preencher(self) -> None:
        classe, elemento = self.filtro_classe.currentData() or None, self.filtro_elemento.currentData() or None
        todos = self.sessao.pendentes()
        filtrados = {id(i) for i, _p in self.sessao.pendentes(classe, elemento)}
        self._visiveis = [k for k, (i, _p) in enumerate(todos) if id(i) in filtrados and self._mostra(i)]
        self.lista.blockSignals(True)
        self.lista.clear()
        for k in self._visiveis:
            QListWidgetItem(_rotulo(todos[k][0]), self.lista)
        self.lista.blockSignals(False)
        vazio = not self._visiveis
        if vazio:
            leves = sum(1 for i, _p in todos if not self._mostra(i))
            self.proposta.setText("Nenhum aviso de colisão." if not todos else
                                  f"Nenhum aviso neste filtro ({leves} alerta(s) leve(s) oculto(s))." if leves else
                                  "Nenhum aviso neste filtro.")
        for b in (self.botao_ir, self.botao_aceitar, self.botao_recusar):
            b.setEnabled(not vazio)
        self.botao_desfazer.setEnabled(bool(self.sessao.historico))
        if not vazio:
            self.lista.setCurrentRow(0)
            self._item_escolhido(0)

    def _atual(self) -> int | None:
        r = self.lista.currentRow()
        return self._visiveis[r] if 0 <= r < len(self._visiveis) else None

    def _item_escolhido(self, linha: int) -> None:
        if not (0 <= linha < len(self._visiveis)):
            return
        item, prop = self.sessao.pendentes()[self._visiveis[linha]]
        self.proposta.setText(f"Proposta: {prop.descricao}")
        self.botao_aceitar.setEnabled(bool(prop.mudancas) and not self.motivo_sem_aceitar)
        self.botao_aceitar.setToolTip(self.motivo_sem_aceitar or "Aplica a proposta como comando (com desfazer) e "
                                                                  "verifica de novo")

    # --- ações -----------------------------------------------------------------------------------------------------
    def ir_para_colisao(self) -> None:
        k = self._atual()
        if k is None:
            return
        item = self.sessao.pendentes()[k][0]
        camera, caixa = cn.ir_para(item)
        self.vista.cena.camera = camera
        self.vista.renderer.definir_camera(camera)
        self.vista.ajustar_caixa_corte(caixa.minimo, caixa.maximo)
        self.vista.selecionar(cn.barras_do_item(item))
        self.barrasSelecionadas.emit(list(cn.barras_do_item(item)))

    def mostrar_tudo(self) -> None:
        if self.vista.caixa_corte.isChecked():
            self.vista.caixa_corte.setChecked(False)
        self.vista.cena.cortar(None)
        self.vista.enquadrar()

    def aceitar(self) -> None:
        k = self._atual()
        if k is None:
            return
        prop = self.sessao.pendentes()[k][1]
        if self._aplicar is not None:
            self._aplicar(prop)                  # o editor executa o comando e chama recarregar
        else:
            self.sessao.aceitar([k])
            self._carregar()
        self.sessaoMudou.emit()

    def recusar(self) -> None:
        k = self._atual()
        if k is None:
            return
        self.sessao.recusar(k)
        self._carregar()
        self.sessaoMudou.emit()

    def desfazer(self) -> None:
        if self.sessao.desfazer():
            self._carregar()
            self.sessaoMudou.emit()

    # --- seleção ligada ao 2D --------------------------------------------------------------------------------------
    def _clicado(self, ident: str, aditivo: bool) -> None:
        if ident.startswith(cn.PREFIXO_COLISAO):
            k = int(ident[len(cn.PREFIXO_COLISAO):])
            if k in self._visiveis:
                self.lista.setCurrentRow(self._visiveis.index(k))
            return
        if ident.startswith(cn.PREFIXO_HOSPEDEIRO):
            ident = ""
        atuais = set(self.vista.cena.selecao) if aditivo else set()
        ids = sorted(atuais ^ {ident}) if ident else ([] if not aditivo else sorted(atuais))
        self.vista.selecionar(ids)
        self.barrasSelecionadas.emit(ids)

    def selecionar_barras(self, ids) -> None:
        """Seleção vinda do 2D: destaca as barras com esses IDs (os que não são barra ficam de fora)."""
        barras = {b.id for b in self.sessao.barras}
        self.vista.selecionar([i for i in ids if i in barras])

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.vista.fechar()
        super().closeEvent(evento)
