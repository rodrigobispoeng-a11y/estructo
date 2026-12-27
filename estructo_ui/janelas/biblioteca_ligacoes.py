"""AS.3: a lista da biblioteca de ligações do escritório e o diálogo de guardar um detalhe nela."""
from __future__ import annotations

import copy
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from estructo.geometria.ligacoes_metalicas import Vista
from estructo.modelo import biblioteca_ligacoes as bl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.ferramenta_isolada import CabecalhoFerramenta, aplicar_estilo, botao_principal
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Detalhe", "Ligação", "Perfis", "Serve para", "De onde veio")
PAPEL = Qt.ItemDataRole.UserRole
VAZIA = ("A biblioteca ainda não tem detalhes. Abra uma ligação no 3D e use «Guardar…», ou escolha uma na lista «Ligações do projeto». "
         "A montada à mão se guarda com «Guardar ligação», na vista de trabalho. "
         "Nas próximas obras, a ligação criada entre os mesmos perfis já nasce com o detalhe guardado.")
AJUSTA = "O que não aparece aqui é automático e se ajusta a cada lugar."
REPETE = "Montada à mão: se repete como está, onde estes perfis se encontram do mesmo jeito, também girada ou espelhada."
ORDEM = "Quando mais de um detalhe serve para os mesmos perfis, entra sozinho o que está mais acima."


def descrever(d: bl.DetalheGuardado) -> list[tuple[str, str, str]]:
    """(grupo, rótulo, valor) do que o detalhe fixa; o automático se ajusta a cada lugar e não aparece."""
    if not d.parametros:
        return []
    if d.tipo == lgm.MONTADA:
        return _da_montada(d.parametros.get(lgm.MODELO) or {})
    try:
        v = lgm.conferir(d.tipo, d.parametros)
    except lgm.LigacaoInvalida as erro:
        return [("", "Não serve mais", str(erro))]
    saida, valem = [], lgm.valendo(d.tipo, v)
    for p in lgm.PARAMETROS[d.tipo]:
        x = v[p.chave]
        if p.chave not in valem or p.automatico and x in (None, "", 0):
            continue
        texto = ("Sim" if x else "Não") if isinstance(x, bool) else f"{formatar_numero(x, 0 if abs(x - round(x)) < 0.05 else 1)} mm" if p.grandeza else str(x)
        saida.append((p.grupo, p.rotulo, texto))
    return saida


def dos_lados(d: bl.DetalheGuardado) -> list[tuple[str, bl.DetalheGuardado]]:
    """(título, detalhe) de cada viga; sem título quando o detalhe é um só."""
    if not d.dois_lados or not d.parametros:
        return [("", d)]
    from estructo.aplicacoes.ligacoes_da_biblioteca import do_lado
    return [(f"Viga {d.perfis[2 * k]}", do_lado(d, k)) for k in (0, 1)]


def _da_montada(m: dict) -> list[tuple[str, str, str]]:
    """AS.3b: as peças do modelo, as iguais numa linha só."""
    from estructo.modelo.pecas_soldadas import FURO, ChapaMetalica, ParafusosMetalicos
    try:
        chapas = [f"{ChapaMetalica(contorno=[tuple(p) for p in c['contorno']], espessura=c['espessura'], perfil=c.get('perfil', ''), grade=c.get('grade', ''), barra=c.get('barra', '')).descricao}{'' if c.get('perfil') else ' mm'}, {c['aco']}"
                  for c in m["chapas"].values()]
        def do_grupo(g) -> str:
            if g["tipo"] == FURO:                            # AS.7d
                d = ParafusosMetalicos(diametro=g["diametro"], furo=g.get("furo", 0.0)).largura_do_furo
                return f"Furo de {formatar_numero(d, 0 if d == round(d) else 1)} mm, sem parafuso"
            return f"{g['diametro']} {g['classe']}{'' if g['tipo'] == 'Parafuso' else ', ' + g['tipo'].lower()}"
        parafusos = [t for g in m["parafusos"].values() for t in [do_grupo(g)] * len(g["lugares"])]
        soldas = [f"{s['tipo']}{f' de {formatar_numero(s['perna'], 0)} mm' if s['perna'] else ''}, {s['uniao'].lower()}" for s in m["soldas"].values()]
    except (KeyError, IndexError, TypeError, ValueError, OverflowError, AttributeError):
        return [("", "Não serve mais", "o modelo guardado não se lê")]
    return [(grupo, f"{textos.count(t)} ×", t) for grupo, textos in (("Chapas", chapas), ("Parafusos", parafusos), ("Soldas", soldas)) for t in dict.fromkeys(textos)]


class DialogoDetalhe(QDialog):
    def __init__(self, biblioteca: bl.Biblioteca, detalhe: bl.DetalheGuardado, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.biblioteca, self.detalhe = biblioteca, copy.deepcopy(detalhe)
        novo = biblioteca.por_id(detalhe.id) is None
        self.setWindowTitle("Guardar na biblioteca" if novo else "Editar detalhe da biblioteca")
        self.setMinimumWidth(560)
        coluna, campos = QVBoxLayout(self), QFormLayout()
        self.nome = QLineEdit(detalhe.nome)
        self.nota = QPlainTextEdit(detalhe.nota)
        self.nota.setFixedHeight(64)
        self.nota.setTabChangesFocus(True)
        campos.addRow("Nome", self.nome)
        campos.addRow("Ligação", QLabel(bl.titulo_do_tipo(detalhe)))
        self.so: list[QCheckBox | None] = []
        linhas = QVBoxLayout()
        for k, perfil in enumerate(detalhe.perfis):
            caixa = QCheckBox(f"Só para {_papel(detalhe, k)} {perfil}" if perfil else f"Qualquer {_papel(detalhe, k)}", checked=bool(perfil))
            caixa.setEnabled(bool(perfil) and not detalhe.entrada and detalhe.tipo != lgm.MONTADA)
            caixa.toggled.connect(self._conferir)
            linhas.addWidget(caixa)
            self.so.append(caixa)
        campos.addRow("Perfis", linhas)
        campos.addRow("Observação", self.nota)
        coluna.addLayout(campos)
        if detalhe.tipo == lgm.MONTADA:
            pecas = "; ".join(f"{n} {t}" for _g, n, t in descrever(detalhe))
            texto = f"{pecas}. A ligação se repete como está, onde estes perfis se encontram do mesmo jeito, também girada ou espelhada. "
        else:
            texto = ("O detalhe calculado vale só para estes perfis. " if detalhe.entrada else "Desmarque um perfil para o detalhe servir a qualquer outro. ")
        texto += "Os esforços e o resultado do cálculo não vão para a biblioteca: em cada obra a ligação se confere de novo."
        nota = QLabel(texto, wordWrap=True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Guardar")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self.nome.textChanged.connect(self._conferir)
        self.nome.selectAll()
        self._conferir()

    def resultado(self) -> bl.DetalheGuardado:
        d = copy.deepcopy(self.detalhe)
        d.nome, d.nota = self.nome.text().strip(), self.nota.toPlainText().strip()
        d.perfis = [p if c.isChecked() else bl.QUALQUER for p, c in zip(d.perfis, self.so)]
        return d

    def _conferir(self) -> None:
        d = self.resultado()
        velho = bl.mesmo_nome(self.biblioteca, d)
        self.barra.motivo.setText("Dê um nome ao detalhe" if not d.nome else "Já há um detalhe com este nome nesta ligação: ele será trocado por este" if velho else "")
        self.barra.botao_aplicar.setText("Trocar" if velho else "Guardar")
        self.barra.botao_aplicar.setEnabled(bool(d.nome))


def _papel(d: bl.DetalheGuardado, k: int) -> str:
    if d.no == "base":
        return "pilar"
    if d.no in bl.DE_IGUAIS:
        return "viga" if d.no == "cumeeira" else "peça"
    if d.no == "joelho":
        return "viga" if k == 0 else "pilar"
    if d.tipo == lgm.MONTADA:
        return "perfil"
    if d.tipo == lgm.NO:
        return "apoio" if k == 0 else "barra"
    if d.tipo == lgm.ENRIJECEDORES:
        return "peça"
    return ("viga", "apoio", "viga do outro lado")[k]


class JanelaBibliotecaLigacoes(QWidget):
    def __init__(self, controle, pai: QWidget | None = None) -> None:
        from estructo_ui.vista_trabalho.ligacoes import DesenhoDaChapa
        super().__init__(pai, Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("janelaBibliotecaLigacoes")
        self.setWindowTitle("Biblioteca de ligações")
        self.resize(1240, 660)
        aplicar_estilo(self, so_folha=True)
        self.controle = controle
        cabecalho = CabecalhoFerramenta("Biblioteca de ligações", "Os detalhes do escritório, para qualquer obra")
        self.usar_bt = botao_principal("Usar no 3D")
        self.usar_bt.setToolTip("Abre a ferramenta desta ligação na vista de trabalho, com os valores do detalhe. O duplo clique faz o mesmo")
        self.usar_bt.clicked.connect(lambda *_: self.usar())
        cabecalho.adicionar_acao(self.usar_bt)
        self.filtro = QLineEdit(placeholderText="Procurar por nome, ligação, perfil ou obra", clearButtonEnabled=True)
        self.filtro.textChanged.connect(lambda _t: self.recarregar())
        self.arvore = t = QTreeWidget(alternatingRowColors=True, uniformRowHeights=True, rootIsDecorated=False)
        t.setHeaderLabels(COLUNAS)
        t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        t.itemSelectionChanged.connect(self._escolheu)
        t.itemDoubleClicked.connect(lambda *_: self.usar())
        self.aviso = QLabel(wordWrap=True)
        self.aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
        linha = QHBoxLayout()
        self.botoes: dict[str, QPushButton] = {}
        for nome, texto, dica, funcao in (
                ("editar", "Editar", "O nome, a observação e os perfis a que o detalhe serve", self.editar),
                ("subir", "Subir", ORDEM, lambda: self.mover(-1)), ("descer", "Descer", ORDEM, lambda: self.mover(1)),
                ("apagar", "Apagar", "Tira da biblioteca. As ligações já feitas nas obras ficam", self.apagar)):
            b = self.botoes[nome] = QPushButton(texto, toolTip=dica)
            b.clicked.connect(lambda *_, f=funcao: f())
            linha.addWidget(b)
        linha.addStretch(1)
        self.onde = QLabel(wordWrap=False)
        self.onde.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        nota = QLabel(ORDEM, wordWrap=True)
        for w in (self.onde, nota):
            pintar(w, lambda: f"color:{CORES.texto_secundario};")
        esquerda = QVBoxLayout()
        esquerda.setSpacing(8)
        for w in (self.filtro, self.aviso):
            esquerda.addWidget(w)
        esquerda.addWidget(t, 1)
        esquerda.addLayout(linha)
        esquerda.addWidget(nota)
        esquerda.addWidget(self.onde)
        self.desenho, self.desenho_outra = DesenhoDaChapa(), DesenhoDaChapa()
        self.texto = QLabel(wordWrap=True)
        self.texto.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        rolagem = QScrollArea(widgetResizable=True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setWidget(self.texto)
        self.lado = QWidget()
        self.lado.setFixedWidth(340)
        direita = QVBoxLayout(self.lado)
        direita.setContentsMargins(0, 0, 0, 0)
        direita.addWidget(self.desenho)
        direita.addWidget(self.desenho_outra)
        direita.addWidget(rolagem, 1)
        corpo = QWidget()
        meio = QHBoxLayout(corpo)
        meio.setContentsMargins(12, 10, 12, 10)
        meio.setSpacing(12)
        meio.addLayout(esquerda, 1)
        meio.addWidget(self.lado)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        controle.mudou.connect(self.recarregar)
        self.recarregar()

    # --- conteúdo ---------------------------------------------------------------------------------------------------------
    def recarregar(self) -> None:
        self.biblioteca, problema = self.controle.ler(), self.controle.problema
        marcados, t = self.escolhidos_ids(), self.arvore
        t.blockSignals(True)
        t.clear()
        palavras = self.filtro.text().casefold().split()
        for d in self.biblioteca.detalhes:
            serve = "3D e calculadora" if d.parametros and d.entrada else "Calculadora" if d.entrada else "3D"
            quando = "/".join(reversed(d.data.split("-")))
            textos = [d.nome, bl.titulo_do_tipo(d), bl.texto_dos_perfis(d), serve, ", ".join(q for q in (d.obra, quando) if q)]
            if not all(p in " ".join((*textos, d.nota)).casefold() for p in palavras):
                continue
            item = QTreeWidgetItem(textos)
            item.setData(0, PAPEL, d.id)
            for c, texto in enumerate(textos):
                item.setToolTip(c, f"{texto}\n{d.nota}" if d.nota and not c else texto)
            t.addTopLevelItem(item)
            item.setSelected(d.id in marcados)
        if t.topLevelItemCount() and not t.selectedItems():
            t.topLevelItem(0).setSelected(True)
        t.blockSignals(False)
        for c in range(len(COLUNAS) - 1):
            t.resizeColumnToContents(c)
            t.setColumnWidth(c, min(t.columnWidth(c), 300))
        t.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        t.header().setStretchLastSection(True)
        self.aviso.setText(f"A biblioteca não se lê, e nada será gravado nela: {problema}." if problema else
                           VAZIA if not self.biblioteca.detalhes else "Nenhum detalhe com estas palavras." if not t.topLevelItemCount() else "")
        self.aviso.setVisible(bool(self.aviso.text()))
        self.onde.setText(f"Arquivo: {self.controle.caminho or 'nenhum'}")
        self._escolheu()

    def escolhidos_ids(self) -> list[str]:
        return [i.data(0, PAPEL) for i in self.arvore.selectedItems()]

    def _escolhido(self) -> bl.DetalheGuardado | None:
        ids = self.escolhidos_ids()
        return self.biblioteca.por_id(ids[0]) if len(ids) == 1 else None

    def _escolheu(self) -> None:
        d, ids = self._escolhido(), self.escolhidos_ids()
        self.lado.setVisible(d is not None)
        if d is not None:
            linhas = ""
            for k, (w, v) in enumerate(((self.desenho, d.vista), (self.desenho_outra, d.vista_outra))):
                w.setFixedHeight(180 if d.dois_lados else 230)
                titulo = f"Viga {d.perfis[2 * k]}" if d.dois_lados else v.get("titulo", "")
                w.definir(Vista(v["contorno"], v.get("furos", []), v.get("perfis", []), titulo, v.get("altura")) if v.get("contorno") else None)
            for titulo, q in dos_lados(d):
                grupo = ""
                linhas += f'<tr><td colspan="2"><br><b>{escape(titulo)}</b></td></tr>' if titulo else ""
                for g, a, b in descrever(q):
                    linhas += f'<tr><td colspan="2"><br><b>{escape(g)}</b></td></tr>' if g != grupo else ""
                    linhas += f"<tr><td>{escape(a)}&nbsp;&nbsp;</td><td>{escape(b)}</td></tr>"
                    grupo = g
            self.texto.setText(f"<p><b>{escape(d.nome)}</b></p>" + (f"<p>{escape(d.nota)}</p>" if d.nota else "")
                               + (f"<table>{linhas}</table><p>{REPETE if d.tipo == lgm.MONTADA else AJUSTA}</p>" if linhas else
                                  "<p>Este detalhe abre na calculadora, mas o 3D ainda não o repete.</p>"))
        ordem = [x.id for x in self.biblioteca.detalhes]
        k = ordem.index(d.id) if d is not None else -1
        solta = d is not None and not self.filtro.text().strip()
        self.usar_bt.setEnabled(d is not None and bool(d.parametros))
        self.botoes["editar"].setEnabled(d is not None)
        self.botoes["subir"].setEnabled(solta and k > 0)
        self.botoes["descer"].setEnabled(solta and k < len(ordem) - 1)
        self.botoes["apagar"].setEnabled(bool(ids))

    # --- os botões --------------------------------------------------------------------------------------------------------
    def usar(self) -> bool:
        d = self._escolhido()
        return d is not None and bool(d.parametros) and self.controle.usar_no_3d(d.id)

    def editar(self) -> bool:
        d = self._escolhido()
        return d is not None and self.controle.guardar(d, self)

    def mover(self, passo: int) -> bool:
        d = self._escolhido()
        return d is not None and self.controle.mudar(lambda b: bl.mover(b, d.id, passo))

    def confirmar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Apagar da biblioteca", texto) == QMessageBox.StandardButton.Yes

    def apagar(self) -> bool:
        ids = self.escolhidos_ids()
        d = self._escolhido()
        texto = f"Apagar «{d.nome}» da biblioteca?" if d is not None else f"Apagar {len(ids)} detalhes da biblioteca?"
        return bool(ids) and self.confirmar(f"{texto} Isto não se desfaz com Ctrl+Z.") and self.controle.mudar(lambda b: bl.apagar(b, set(ids)))
