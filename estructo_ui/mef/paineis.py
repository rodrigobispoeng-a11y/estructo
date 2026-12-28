"""MF.3: as páginas da lateral da calculadora de elementos finitos e a tabela editável das propriedades. Nenhuma calcula:
leem e escrevem o `Modelo` da janela, que cuida do desfazer e do estado do resultado."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.mef import analise as an
from estructo.mef import malha_solidos as ms
from estructo.mef import modelo as mo
from estructo_ui.ferramenta_isolada import SecaoRecolhivel, campo_numero, secao_formulario
from estructo_ui.tema.qt import icone

GRANDE = 1e7


def numero(v: float, casas: int = 3) -> str:
    return un.formatar_numero(v, casas)


def unidade(grandeza: str) -> str:
    return un.unidade_de_apresentacao(grandeza)


def elementos(g) -> str:
    return f"{len(g.hexas)} elementos sólidos" if len(g.hexas) else f"{len(g.quads)} elementos de área"


def ler(w, grandeza: str) -> float:
    return un.para_interna(w.value(), grandeza, unidade(grandeza))


def campo(grandeza: str, valor: float = 0.0, casas: int = 3, minimo: float = -GRANDE):
    w = campo_numero(minimo, GRANDE, un.em_apresentacao(valor, grandeza), casas, unidade(grandeza))
    w.setMinimumWidth(120)
    return w


def botao(texto: str, nome_icone: str = "", dica: str = "", acao=None) -> QPushButton:
    b = QPushButton(texto)
    if nome_icone:
        b.setIcon(icone(nome_icone))
        b.setIconSize(QSize(20, 20))
    b.setMinimumHeight(34)
    b.setToolTip(dica)
    if acao is not None:
        b.clicked.connect(lambda *_: acao())
    return b


def nota(texto: str) -> QLabel:
    r = QLabel(texto)
    r.setWordWrap(True)
    r.setObjectName("textoSecundario")
    return r


ORIGEM = Qt.ItemDataRole.UserRole
EXATO = ORIGEM + 2                                    # (texto, valor) da célula de número como a tabela a escreveu
INICIAL = ORIGEM + 1                                  # o nome com que a linha entrou, mesmo depois de renomeada


class Tabela(QTableWidget):
    """Tabela editável: `colunas` de (título, tipo) com tipo "texto", "numero", "sim" ou uma lista de escolhas."""

    editada = Signal()

    def __init__(self, colunas, parent: QWidget | None = None) -> None:
        super().__init__(0, len(colunas), parent)
        self.colunas = colunas
        self.setHorizontalHeaderLabels([c[0] for c in colunas])
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(30)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setMinimumSectionSize(48)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._enchendo = False
        self.itemChanged.connect(lambda *_: None if self._enchendo else self.editada.emit())

    def encher(self, linhas) -> None:
        """Reescreve a tabela aproveitando as células: quem chama pode estar dentro do sinal de uma delas, e apagá-la ali
        derruba o programa."""
        linhas = list(linhas)
        self._enchendo = True
        self.setRowCount(len(linhas))
        for r, linha in enumerate(linhas):
            self._por(r, linha)
            self.item(r, 0).setData(ORIGEM, linha[0])
            self.item(r, 0).setData(INICIAL, linha[0])
        self._enchendo = False

    def _por(self, r: int, linha) -> None:
        for c, (v, (_t, tipo)) in enumerate(zip(linha, self.colunas)):
            w = self.cellWidget(r, c)
            if isinstance(tipo, (list, tuple)):
                if w is None:
                    w = QComboBox()
                    w.currentTextChanged.connect(lambda *_: None if self._enchendo else self.editada.emit())
                    self.setCellWidget(r, c, w)
                if [w.itemText(k) for k in range(w.count())] != list(tipo):
                    w.clear()
                    w.addItems(list(tipo))
                w.setCurrentText(str(v))
                continue
            if w is not None:
                self.removeCellWidget(r, c)
            it = self.item(r, c)
            if it is None:
                it = QTableWidgetItem()
                self.setItem(r, c, it)
            texto = "" if tipo == "sim" else v if isinstance(v, str) else f"{v:.6g}".replace(".", ",")
            it.setText(texto)
            it.setData(EXATO, (texto, v) if tipo == "numero" else None)
            if tipo == "sim":
                it.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                it.setCheckState(Qt.CheckState.Checked if v else Qt.CheckState.Unchecked)
            elif tipo == "numero":
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def origens(self) -> list[tuple[str | None, str]]:
        """(nome com que a linha entrou na tabela, None na linha nova; nome atual)."""
        return [(self.item(r, 0).data(INICIAL), self.item(r, 0).text().strip()) for r in range(self.rowCount())]

    def acrescentar(self, linha) -> None:
        self._enchendo = True
        self.insertRow(self.rowCount())
        self._por(self.rowCount() - 1, linha)
        self._enchendo = False
        self.editada.emit()

    def linhas(self) -> list[list]:
        """Os valores; `ValueError` com a célula quando um número não se lê."""
        saida = []
        for r in range(self.rowCount()):
            linha = []
            for c, (t, tipo) in enumerate(self.colunas):
                if isinstance(tipo, (list, tuple)):
                    linha.append(self.cellWidget(r, c).currentText())
                elif tipo == "sim":
                    linha.append(self.item(r, c).checkState() == Qt.CheckState.Checked)
                elif tipo == "numero":
                    txt, exato = self.item(r, c).text().strip(), self.item(r, c).data(EXATO)
                    if exato and exato[0] == txt:             # não foi editada: o valor inteiro, não o arredondado da tela
                        linha.append(exato[1])
                        continue
                    try:
                        linha.append(un.ler_numero(txt) if txt else 0.0)
                    except ValueError:
                        raise ValueError(f"linha {r + 1}, «{t}»: «{txt}» não é um número") from None
                else:
                    linha.append(self.item(r, c).text().strip())
            saida.append(linha)
        return saida

    def mostra(self, linhas) -> bool:
        """A tabela já está com estes valores."""
        try:
            return self.linhas() == [list(x) for x in linhas]
        except ValueError:
            return False

    def remover_atual(self) -> None:
        if self.currentRow() >= 0:
            self.removeRow(self.currentRow())
            self.editada.emit()


def _limpo(v: float) -> float:
    """Sem o resto binário da ida e volta de unidade: 25 kN/m³ lido de volta é 25, e o OK sem mudança não pede novo cálculo."""
    return float(f"{v:.12g}")


class DialogoPropriedades(QDialog):
    """Materiais, seções das barras e espessuras das áreas. Trabalha numa cópia; OK devolve as três listas."""

    def __init__(self, m: mo.Modelo, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.modelo = m
        self.setWindowTitle("Materiais, seções e espessuras")
        self.resize(860, 640)
        self.u_peso, self.u_dim = unidade("peso_especifico"), unidade("dimensao_secao")
        d = lambda v: un.de_interna(v, "dimensao_secao", self.u_dim)            # noqa: E731
        nomes = [x.nome for x in m.materiais]
        self.materiais = Tabela((("Material", "texto"), ("E (MPa)", "numero"), ("ν", "numero"),
                                 (f"γ ({self.u_peso})", "numero"), ("fck (MPa; 0 = não é concreto)", "numero")))
        self.materiais.encher([[x.nome, x.e, x.nu, un.de_interna(x.gama, "peso_especifico", self.u_peso), x.fck]
                               for x in m.materiais])
        self.secoes = Tabela((("Seção", "texto"), ("Material", nomes), ("Forma", mo.FORMAS_BARRA),
                              (f"b, bw ou d ({self.u_dim})", "numero"), (f"h ({self.u_dim})", "numero"),
                              (f"bf ({self.u_dim})", "numero"), (f"hf ({self.u_dim})", "numero")))
        self.secoes.encher([self._linha_secao(x, d) for x in m.secoes])
        self.espessuras = Tabela((("Espessura", "texto"), ("Material", nomes), (f"t ({self.u_dim})", "numero"),
                                  ("Placa espessa", "sim")))
        self.espessuras.encher([[x.nome, x.material, d(x.t), x.espessa] for x in m.espessuras])
        self.erro = QLabel()
        self.erro.setObjectName("textoErro")
        self.erro.setWordWrap(True)
        self.fck = QComboBox()
        self.fck.addItems([f"C{k}" for k in (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)])
        self.fck.setCurrentText("C35")
        coluna = QVBoxLayout(self)
        for titulo, t, extra in (("Materiais", self.materiais, self._novo_material),
                                 ("Seções das barras", self.secoes, lambda: self.secoes.acrescentar(
                                     ["Nova seção", self._nomes()[0], "retangular", d(0.2), d(0.4), 0.0, 0.0])),
                                 ("Espessuras das áreas", self.espessuras, lambda: self.espessuras.acrescentar(
                                     ["Nova espessura", self._nomes()[0], d(0.15), False]))):
            topo = QHBoxLayout()
            r = QLabel(titulo)
            r.setObjectName("tituloCartao")
            topo.addWidget(r)
            topo.addStretch(1)
            if t is self.materiais:
                topo.addWidget(self.fck)
            topo.addWidget(botao("Acrescentar", "", "Acrescenta uma linha", extra))
            topo.addWidget(botao("Remover", "", "Remove a linha escolhida", t.remover_atual))
            coluna.addLayout(topo)
            coluna.addWidget(t, 1)
        coluna.addWidget(nota("Placa espessa: com a deformação por cortante (Reissner-Mindlin), para espessura acima de cerca "
                              "de 1/10 do vão; é a «Shell-Thick» do SAP2000. Módulo do concreto: Ecs da NBR 6118:2023, 8.2.8, "
                              "com granito; troque se a análise pede outro."))
        coluna.addWidget(self.erro)
        fim = QHBoxLayout()
        fim.addStretch(1)
        fim.addWidget(botao("Cancelar", acao=self.reject))
        ok = botao("OK", acao=self._confirmar)
        ok.setProperty("papel", "principal")
        ok.setDefault(True)
        fim.addWidget(ok)
        coluna.addLayout(fim)
        self.materiais.editada.connect(self._nomes_mudaram)
        self.saida: tuple | None = None

    @staticmethod
    def _linha_secao(x: mo.SecaoBarra, d) -> list:
        v = x.medidas
        return [x.nome, x.material, x.forma, d(v.get("b", v.get("bw", v.get("d", 0.0)))), d(v.get("h", 0.0)),
                d(v.get("bf", 0.0)), d(v.get("hf", 0.0))]

    def _nomes(self) -> list[str]:
        return [self.materiais.item(r, 0).text().strip() for r in range(self.materiais.rowCount())] or [""]

    def _novo_material(self) -> None:
        c = mo.concreto(float(self.fck.currentText()[1:]))
        self.materiais.acrescentar([c.nome, c.e, c.nu, un.de_interna(c.gama, "peso_especifico", self.u_peso), c.fck])

    def _nomes_mudaram(self) -> None:
        """Material renomeado acompanha nas seções e espessuras; o removido fica escrito nelas, e o OK recusa."""
        nomes = self._nomes()
        trocas = {}
        for r in range(self.materiais.rowCount()):
            it = self.materiais.item(r, 0)
            if it.data(ORIGEM) not in (None, nomes[r]):
                trocas[it.data(ORIGEM)] = nomes[r]
            self.materiais.blockSignals(True)
            it.setData(ORIGEM, nomes[r])
            self.materiais.blockSignals(False)
        for t in (self.secoes, self.espessuras):
            t.colunas = tuple((c, nomes if c == "Material" else k) for c, k in t.colunas)
            for r in range(t.rowCount()):
                cb = t.cellWidget(r, 1)
                atual = trocas.get(cb.currentText(), cb.currentText())
                cb.blockSignals(True)
                cb.clear()
                cb.addItems(nomes if atual in nomes else [*nomes, atual])
                cb.setCurrentText(atual)
                cb.blockSignals(False)

    def trocas(self) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
        """Nome antigo → atual das seções, das espessuras e dos materiais que continuam na tabela."""
        return tuple({a: b for a, b in t.origens() if a is not None} for t in (self.secoes, self.espessuras, self.materiais))

    def _conferir_uso(self, mats, secs, esps) -> None:
        nomes = {x.nome for x in mats}
        for x in (*secs, *esps):
            if x.material not in nomes:
                raise ValueError(f"«{x.nome}» usa o material «{x.material}», que foi removido; escolha outro")
        for troca, usos, nome in zip(self.trocas(), ({b.secao for b in self.modelo.barras},
                                                     {a.espessura for a in self.modelo.areas if not a.abertura},
                                                     {s.material for s in self.modelo.solidos}),
                                     ("a seção", "a espessura", "o material dos sólidos")):
            for u in sorted(usos - set(troca)):
                raise ValueError(f"{nome} «{u}» está em uso no modelo e não pode sair da tabela; cancele e troque-o antes")

    def _confirmar(self) -> None:
        try:
            self.saida = self.ler()
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return
        self.accept()

    def ler(self) -> tuple[list, list, list]:
        k = lambda v: _limpo(un.para_interna(v, "dimensao_secao", self.u_dim))          # noqa: E731
        mats = [mo.Material(n, e, v, _limpo(un.para_interna(g, "peso_especifico", self.u_peso)), f)
                for n, e, v, g, f in self.materiais.linhas()]
        secs = []
        for n, mat, forma, b, h, bf, hf in self.secoes.linhas():
            med = {"retangular": {"b": b, "h": h}, "circular": {"d": b}, "T": {"bw": b, "h": h, "bf": bf, "hf": hf}}[forma]
            s = mo.SecaoBarra(n, mat, forma, {c: k(v) for c, v in med.items()})
            s.propriedades()
            secs.append(s)
        esps = [mo.Espessura(n, mat, k(t), e) for n, mat, t, e in self.espessuras.linhas()]
        for lista, nome in ((mats, "materiais"), (secs, "seções"), (esps, "espessuras")):
            ns = [x.nome for x in lista]
            if not all(ns) or len(set(ns)) < len(ns):
                raise ValueError(f"há {nome} sem nome ou com nome repetido")
        if not (mats and secs and esps):
            raise ValueError("deixe ao menos um material, uma seção e uma espessura")
        for x in mats:
            if not (x.e > 0 and -1 < x.nu < 0.5 and x.gama >= 0):
                raise ValueError(f"material «{x.nome}»: E deve ser positivo e ν menor que 0,5")
        for x in esps:
            if not x.t > 0:
                raise ValueError(f"«{x.nome}»: a espessura deve ser positiva")
        self._conferir_uso(mats, secs, esps)
        return mats, secs, esps


class Pagina(QWidget):
    """Página da lateral; `atualizar` reescreve os campos a partir do modelo, sem disparar edição."""

    def __init__(self, janela) -> None:
        super().__init__()
        self.j = janela
        self.coluna = QVBoxLayout(self)
        self.coluna.setContentsMargins(0, 0, 6, 0)
        self.coluna.setSpacing(10)

    def fim(self) -> None:
        self.coluna.addStretch(1)

    def atualizar(self) -> None:
        pass


class PaginaModelagem(Pagina):
    PLANOS = (("Planta (X × Y)", 2), ("Elevação X × Z", 1), ("Elevação Y × Z", 0))

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.tipo = QComboBox()
        for k, t in mo.TIPOS.items():
            self.tipo.addItem(t, k)
        self.deformacao = QCheckBox("Estado plano de deformação")
        self.deformacao.setToolTip("Peça longa com seção e carga constantes (galeria, túnel, barragem, muro)")
        self.cortante = QCheckBox("Deformação por cortante nas barras")
        self.medios = QCheckBox("Cortante das placas pelos valores médios nos nós")
        self.medios.setToolTip("Desligado: V13 e V23 por elemento, como no SAP2000. Ligado: mais perto do valor exato junto da borda "
                               "apoiada, onde o do SAP2000 fica até 12 % abaixo na placa fina")
        self.p_delta = QCheckBox("Segunda ordem (P-Δ) nas combinações")
        self.p_delta.setToolTip("O equilíbrio na posição deslocada, com a força normal de cada combinação. A redução de rigidez pela fissuração "
                                "(NBR 6118, 15.7.3) fica por conta do módulo E dos materiais")
        self.plano = QComboBox()
        for t, k in self.PLANOS:
            self.plano.addItem(t, k)
        self.cota = campo_numero(-1e4, 1e4, 0.0, 2, "m")
        self.passo = campo_numero(0.0, 50.0, 0.5, 2, "m")
        self.passo.setToolTip("Espaçamento da grade de captura (0 = sem grade)")
        self.coord = QLineEdit()
        self.coord.setPlaceholderText("3,5; 0; 2  ou  @1,5; 0; 0")
        self.coord.setToolTip("Coordenada X; Y; Z do próximo ponto da ferramenta. Com @, a partir do último ponto. Enter confirma. "
                              "No plano, bastam as duas coordenadas dele.")
        self.secao, self.espessura = QComboBox(), QComboBox()
        self.sec_analise = secao_formulario("Tipo de análise", "◱", ((None, self.tipo), (None, self.deformacao),
                                                                    (None, self.cortante), (None, self.medios),
                                                                    (None, self.p_delta)))
        self.sec_plano = secao_formulario("Plano de trabalho", "▦", (("Plano", self.plano), ("Cota", self.cota),
                                                                    ("Grade", self.passo), ("Coordenada", self.coord)))
        self.coluna.addWidget(self.sec_analise)
        self.coluna.addWidget(self.sec_plano)
        self.coluna.addWidget(secao_formulario("Desenhar com", "✎", (
            ("Seção da barra", self.secao), ("Espessura da área", self.espessura),
            (None, botao("Materiais, seções e espessuras…", "materiais", "Cria e altera as propriedades",
                         janela.editar_propriedades)))))
        self.sel = SecaoRecolhivel("Seleção", simbolo="◎")
        self.form = QFormLayout()
        self.sel.layout_conteudo.addLayout(self.form)
        self.coluna.addWidget(self.sel)
        self.fim()
        self.tipo.currentIndexChanged.connect(lambda *_: janela.mudar_tipo(self.tipo.currentData()))
        self.deformacao.toggled.connect(lambda v: janela.editar(lambda m: setattr(m, "deformacao_plana", v)))
        self.cortante.toggled.connect(lambda v: janela.editar(lambda m: setattr(m, "cortante_barras", v)))
        self.medios.toggled.connect(lambda v: janela.editar(lambda m: setattr(m, "cortante_dos_medios", v)))
        self.p_delta.toggled.connect(lambda v: janela.editar(lambda m: setattr(m, "p_delta", v)))
        self.plano.currentIndexChanged.connect(lambda *_: janela.mudar_plano())
        self.cota.valueChanged.connect(lambda *_: janela.mudar_plano())
        self.passo.valueChanged.connect(lambda *_: janela.mudar_plano())
        self.coord.returnPressed.connect(self._digitada)

    def _digitada(self) -> None:
        if self.j.digitar_coordenada(self.coord.text()):
            self.coord.clear()

    def atualizar(self) -> None:
        m = self.j.modelo
        for w, f in ((self.tipo, lambda: self.tipo.setCurrentIndex(self.tipo.findData(m.tipo))),
                     (self.deformacao, lambda: self.deformacao.setChecked(m.deformacao_plana)),
                     (self.cortante, lambda: self.cortante.setChecked(m.cortante_barras)),
                     (self.medios, lambda: self.medios.setChecked(m.cortante_dos_medios)),
                     (self.p_delta, lambda: self.p_delta.setChecked(m.p_delta))):
            w.blockSignals(True)
            f()
            w.blockSignals(False)
        self.deformacao.setVisible(m.tipo == mo.PLANO)
        self.medios.setVisible(m.tipo != mo.PLANO)
        for w, nomes in ((self.secao, [s.nome for s in m.secoes]), (self.espessura, [e.nome for e in m.espessuras])):
            if [w.itemText(k) for k in range(w.count())] != nomes:
                atual = w.currentText()
                w.blockSignals(True)
                w.clear()
                w.addItems(nomes)
                w.setCurrentText(atual if atual in nomes else nomes[0])
                w.blockSignals(False)
        e3d = m.tipo == mo.ESPACIAL
        f = self.sec_plano.layout_conteudo.itemAt(0).layout()
        for w in (self.plano, self.cota):
            f.setRowVisible(w, e3d)
        self.selecao_mudou()

    def selecao_mudou(self) -> None:
        while self.form.rowCount():
            self.form.removeRow(0)
        m, sel = self.j.modelo, self.j.selecao
        por = {t: [k for q, k in sorted(sel) if q == t] for t in ("ponto", "barra", "area", "solido", "face")}
        if not sel:
            self.form.addRow(nota("Clique num elemento ou arraste uma janela para selecionar. Ctrl soma à seleção."))
            return
        plural = {"ponto": ("ponto", "pontos"), "barra": ("barra", "barras"), "area": ("área", "áreas"),
                  "solido": ("sólido", "sólidos"), "face": ("face de sólido", "faces de sólido")}
        resumo = ", ".join(f"{len(v)} {plural[t][len(v) > 1]}" for t, v in por.items() if v)
        self.form.addRow(QLabel(f"<b>{resumo}</b>"))
        if len(sel) == 1 and por["ponto"]:
            p = m.ponto(por["ponto"][0])
            for k, e in enumerate("xyz"):
                w = campo_numero(-1e5, 1e5, getattr(p, e), 3, "m")
                w.setEnabled(not (m.tipo == mo.PLANO and k == 1 or m.tipo == mo.PLACA and k == 2))
                w.editingFinished.connect(lambda w=w, e=e, i=p.id: self._mover(i, e, w))
                self.form.addRow(e.upper(), w)
        if por["barra"]:
            ids = set(por["barra"])
            bs = [b for b in m.barras if b.id in ids]
            cb = self._escolha([s.nome for s in m.secoes], {b.secao for b in bs},
                               lambda v: [setattr(b, "secao", v) for b in self.j.modelo.barras if b.id in ids])
            self.form.addRow("Seção", cb)
            for t, a in (("Articulada no início", "rotula_i"), ("Articulada no fim", "rotula_j")):
                c = QCheckBox(t)
                c.setChecked(all(getattr(b, a) for b in bs))
                c.toggled.connect(lambda v, a=a: self.j.editar(
                    lambda q: [setattr(b, a, v) for b in q.barras if b.id in ids]))
                self.form.addRow(c)
        ids_a = {a.id for a in m.areas if a.id in por["area"] and not a.abertura}
        if ids_a:
            cb = self._escolha([e.nome for e in m.espessuras], {a.espessura for a in m.areas if a.id in ids_a},
                               lambda v: [setattr(a, "espessura", v) for a in self.j.modelo.areas if a.id in ids_a])
            self.form.addRow("Espessura", cb)
        if m.tipo == mo.ESPACIAL and ids_a:
            self.form.addRow(botao("Extrudar em sólidos…", "mef_extrudar", "Transforma as áreas em sólidos", self.j.extrudar))
        if por["solido"]:
            ids_s = set(por["solido"])
            so = [s for s in m.solidos if s.id in ids_s]
            self.form.addRow("Material", self._escolha([x.nome for x in m.materiais], {s.material for s in so}, lambda v: [
                setattr(s, "material", v) for s in self.j.modelo.solidos if s.id in ids_s]))
            self.form.addRow("Altura", QLabel(" · ".join(dict.fromkeys(f"{numero(abs(s.altura), 3)} m" for s in so))))

    def _mover(self, i: int, eixo: str, w) -> None:
        p = self.j.modelo.ponto(i)
        if abs(w.value() - getattr(p, eixo)) <= 5e-4:
            return
        try:
            self.j.editar(lambda m: m.mover_ponto(i, tuple(w.value() if e == eixo else getattr(p, e) for e in "xyz")))
        except mo.ModeloInvalido as erro:
            w.setValue(getattr(p, eixo))
            self.j.avisar(str(erro)[0].upper() + str(erro)[1:])

    def _escolha(self, nomes, atuais, aplicar) -> QComboBox:
        cb = QComboBox()
        cb.addItems(nomes)
        cb.setCurrentIndex(nomes.index(next(iter(atuais))) if len(atuais) == 1 and next(iter(atuais)) in nomes else -1)
        cb.activated.connect(lambda *_: self.j.editar(lambda _m: aplicar(cb.currentText())))
        return cb


class PaginaVinculos(Pagina):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        grade = QWidget()
        g = QGridLayout(grade)
        g.setContentsMargins(0, 0, 0, 0)
        self.gl = [QCheckBox(t) for t in ("UX", "UY", "UZ", "RX", "RY", "RZ")]
        for k, c in enumerate(self.gl):
            g.addWidget(c, k // 3, k % 3)
        self.coluna.addWidget(secao_formulario("Graus de liberdade presos", "⊥", (
            (None, grade), (None, botao("Aplicar à seleção", "mef_articulado",
                                        "Prende os graus marcados nos pontos e nas faces de sólido escolhidos", self._aplicar)),
            (None, nota("O apoio em linha usa estes mesmos graus: escolha «Apoio em linha» e clique nas duas pontas. "
                        "Num sólido, clique na face; dela só as translações se prendem.")))))
        self.molas = [campo("forca", 0.0, 1, 0.0) for _ in range(3)] + [campo("momento", 0.0, 1, 0.0) for _ in range(3)]
        for k, w in enumerate(self.molas):
            w.setSuffix(f" {unidade('forca')}/m" if k < 3 else f" {unidade('momento')}/rad")
        self.sec_molas = secao_formulario("Molas nos pontos", "∿", tuple(
            (t, w) for t, w in zip(("KX", "KY", "KZ", "KRX", "KRY", "KRZ"), self.molas)) + (
            (None, botao("Aplicar aos pontos da seleção", "mef_mola", "Molas nos pontos escolhidos (0 tira)",
                         self._aplicar_molas)),))
        self.coluna.addWidget(self.sec_molas)
        self.kv = campo("peso_especifico", 0.0, 1, 0.0)
        self.coluna.addWidget(secao_formulario("Apoio elástico de áreas e faces", "≋", (
            ("Coeficiente", self.kv), (None, botao("Aplicar à seleção", "mef_mola_area", "Base elástica de Winkler na normal das áreas e das "
                                                   "faces de sólido escolhidas (0 tira). As molas ficam nos nós, como no SAP2000: "
                                                   "use ao menos 8 elementos na largura da base", self._aplicar_kv)))))
        self.lista = QTableWidget(0, 3)
        self.lista.setHorizontalHeaderLabels(("De", "Até", "Presos"))
        self.lista.verticalHeader().setVisible(False)
        self.lista.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.lista.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.lista.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lista.setMinimumHeight(130)
        self.coluna.addWidget(secao_formulario("Apoios em linhas e faces", "⊻", (
            (None, self.lista), (None, botao("Remover o apoio escolhido", "apagar", acao=self._remover)))))
        self.fim()

    def graus(self) -> tuple[bool, ...]:
        return tuple(c.isChecked() for c in self.gl)

    def definir_graus(self, gl) -> None:
        for c, v in zip(self.gl, gl):
            c.setChecked(bool(v))

    def _aplicar(self) -> None:
        self.j.vincular(self.graus())

    def _aplicar_molas(self) -> None:
        k = tuple(ler(w, "forca" if i < 3 else "momento") for i, w in enumerate(self.molas))
        self.j.nos_pontos(lambda p: setattr(p, "molas", k))

    def _aplicar_kv(self) -> None:
        k = ler(self.kv, "peso_especifico")
        ids, faces = {i for t, i in self.j.selecao if t == "area"}, self.j.faces_da_selecao()
        if not ids and not faces:
            self.j.avisar("Selecione ao menos uma área ou face de sólido.")
            return

        def f(m):
            for a in m.areas:
                if a.id in ids and not a.abertura:
                    a.mola = k
            self.j._nas_faces(m, faces, mola=k)
        self.j.editar(f)

    def _remover(self) -> None:
        r, n = self.lista.currentRow(), len(self.j.modelo.vinculos_linha)
        if r >= 0:
            self.j.editar(lambda m: m.vinculos_linha.pop(r) if r < n else m.vinculos_face.pop(r - n))

    def atualizar(self) -> None:
        m = self.j.modelo
        for k, c in enumerate(self.gl):
            c.setVisible(mo.ATIVOS[m.tipo][k])
            linha = self.sec_molas.layout_conteudo.itemAt(0).layout()
            linha.setRowVisible(self.molas[k], mo.ATIVOS[m.tipo][k])
        def presos(v) -> str:
            return " ".join(n for n, p, a in zip(mo.GL, v.gl, mo.ATIVOS[m.tipo]) if p and a)
        linhas = [(f"ponto {v.a}", f"ponto {v.b}", presos(v)) for v in m.vinculos_linha]
        for v in m.vinculos_face:
            mola = f"{numero(un.em_apresentacao(v.mola, 'peso_especifico'), 0)} {unidade('peso_especifico')}" if v.mola else ""
            linhas.append((f"sólido {v.solido}", ms.nome_da_face(m, v.solido, v.face), " ".join(filter(None, (presos(v), mola)))))
        self.lista.setRowCount(len(linhas))
        for r, linha in enumerate(linhas):
            for c, t in enumerate(linha):
                self.lista.setItem(r, c, QTableWidgetItem(t))


class PaginaCargas(Pagina):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.caso = QComboBox()
        self.caso.currentTextChanged.connect(lambda *_: janela.redesenhar())
        self.casos = Tabela((("Caso", "texto"), ("Tipo", (mo.PERMANENTE, mo.VARIAVEL)), ("Peso\npróprio", "numero"),
                             ("ψ0", "numero"), ("ψ1", "numero"), ("ψ2", "numero")))
        self.casos.setMinimumHeight(190)
        self.casos.editada.connect(self._casos_editados)
        bts = QWidget()
        lb = QHBoxLayout(bts)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(botao("Novo caso", "novo", acao=self._novo_caso))
        lb.addWidget(botao("Remover", "apagar", acao=self.casos.remover_atual))
        self.sec_casos = secao_formulario("Casos de carga", "≡", ((None, self.casos), (None, bts)))
        self.coluna.addWidget(secao_formulario("Caso atual", "▾", ((None, self.caso),)))
        self.f = [campo("forca") for _ in range(3)] + [campo("momento") for _ in range(3)]
        self.sec_pontual = secao_formulario("Carga nos pontos", "↓", tuple(
            zip(("FX", "FY", "FZ", "MX", "MY", "MZ"), self.f)) + (
            (None, botao("Aplicar aos pontos da seleção", "carga_pontual", "Substitui a carga do caso nos pontos escolhidos",
                         self._pontual)),))
        self.q = [campo("forca_por_comprimento") for _ in range(3)]
        self.q2 = [campo("forca_por_comprimento") for _ in range(3)]
        self.varia = QCheckBox("Valor diferente no fim da linha")
        self.sec_linear = secao_formulario("Carga linear", "⇊", tuple(zip(("qX", "qY", "qZ"), self.q)) + (
            (None, botao("Aplicar às barras da seleção", "carga_distribuida",
                         "Carga uniforme do caso nas barras escolhidas (substitui)", self._linear)), (None, self.varia),
            *zip(("qX no fim", "qY no fim", "qZ no fim"), self.q2),
            (None, nota("Numa borda ou linha de área: ferramenta «Linear em linha» e clique nas duas pontas."))))
        self.varia.toggled.connect(self._mostrar_fim)
        self.p = [campo("pressao") for _ in range(3)]
        self.sec_area = secao_formulario("Carga de superfície", "▤", tuple(zip(("pX", "pY", "pZ"), self.p)) + (
            (None, botao("Aplicar à seleção", "mef_carga_area", "Substitui a carga do caso nas áreas e faces de sólido escolhidas",
                         self._superficie)),))
        self.nivel = campo_numero(-1e4, 1e4, 3.0, 2, "m")
        self.nivel.setToolTip("Cota Z da superfície; acima dela não há pressão")
        self.gama = campo("peso_especifico", 10.0, 2, 0.0)
        self.gama.setToolTip("Da água, ou do solo vezes o coeficiente de empuxo K")
        self.largura = campo_numero(0.01, 1e3, 1.0, 2, "m")
        self.largura.setToolTip("Faixa da parede que a linha representa")
        self.inverter = QCheckBox("Inverter o sentido")
        self.bt_agua = botao("Aplicar à seleção", "mef_agua", "Substitui a pressão do caso nas áreas e faces de sólido escolhidas", self._agua)
        self.nota_agua = nota("")
        self.sec_agua = secao_formulario("Pressão hidrostática e empuxo", "≈", (
            ("Nível (Z)", self.nivel), ("Peso específico", self.gama), ("Largura", self.largura), (None, self.inverter), (None, self.bt_agua),
            (None, self.nota_agua)))
        for w in (self.sec_pontual, self.sec_linear, self.sec_area, self.sec_agua):
            self.coluna.addWidget(w)
        self.coluna.addWidget(self.sec_casos)
        self.coluna.addWidget(secao_formulario("Limpar", "⌫", (
            (None, botao("Tirar as cargas do caso na seleção", "apagar", acao=self._limpar)),
            (None, botao("Tirar as cargas e pressões em linha do caso", "apagar", acao=self._limpar_linhas))), aberta=False))
        self.fim()
        self._mostrar_fim(False)

    def _mostrar_fim(self, v: bool) -> None:
        f = self.sec_linear.layout_conteudo.itemAt(0).layout()
        for k, w in enumerate(self.q2):
            f.setRowVisible(w, v and mo.ATIVOS[self.j.modelo.tipo][k])

    def valores_linha(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        a = self._ler(self.q, "forca_por_comprimento")
        return a, self._ler(self.q2, "forca_por_comprimento") if self.varia.isChecked() else a

    def _ler(self, campos, grandeza: str, k0: int = 0) -> tuple[float, ...]:
        """Os valores dos campos à vista; o de uma direção que o tipo de análise não tem fica guardado no campo e vale zero."""
        return tuple(ler(w, grandeza) if mo.ATIVOS[self.j.modelo.tipo][k] else 0.0 for k, w in enumerate(campos, k0))

    def _ids(self, tipo: str, o_que: str) -> set[int]:
        ids = {i for t, i in self.j.selecao if t == tipo}
        if not ids:
            self.j.avisar(f"Selecione {o_que}.")
        return ids

    def _trocar(self, lista: str, chave: str, ids: set[int], nova) -> None:
        self.j.editar(lambda m: self._por(m, lista, lambda x: getattr(x, chave), ids, nova))

    def _por(self, m, lista: str, chave, ids: set, nova) -> None:
        """Troca as cargas do caso cuja `chave` está em `ids` pelas de `nova(caso, id)` (None só tira)."""
        c = self.caso.currentText()
        setattr(m, lista, [x for x in getattr(m, lista) if not (x.caso == c and chave(x) in ids)]
                + ([nova(c, i) for i in sorted(ids)] if nova else []))

    def _pontual(self) -> None:
        f = self._ler(self.f[:3], "forca") + self._ler(self.f[3:], "momento", 3)
        if ids := self._ids("ponto", "ao menos um ponto"):
            self._trocar("cargas_ponto", "ponto", ids, (lambda c, i: mo.CargaPonto(c, i, f)) if any(f) else None)

    def _linear(self) -> None:
        q = self.valores_linha()[0]
        if ids := self._ids("barra", "ao menos uma barra"):
            self._trocar("cargas_barra", "barra", ids, (lambda c, i: mo.CargaBarra(c, i, q)) if any(q) else None)

    def _superficie(self) -> None:
        q = self._ler(self.p, "pressao")
        if alvo := self._areas_e_faces():
            def f(m):
                self._por(m, "cargas_area", lambda x: x.area, alvo[0], (lambda c, i: mo.CargaArea(c, i, q)) if any(q) else None)
                self._por(m, "cargas_face", lambda x: (x.solido, x.face), alvo[1],
                          (lambda c, i: mo.CargaFace(c, *i, q)) if any(q) else None)
            self.j.editar(f)

    def _areas_e_faces(self) -> tuple[set, set] | None:
        areas = {i for t, i in self.j.selecao if t == "area"} & {a.id for a in self.j.modelo.areas if not a.abertura}
        faces = self.j.faces_da_selecao()
        if areas or faces:
            return areas, faces
        self.j.avisar("Selecione ao menos uma área ou face de sólido.")
        return None

    def agua(self, **onde) -> mo.Hidrostatica:
        return mo.Hidrostatica(self.caso.currentText(), self.nivel.value(), ler(self.gama, "peso_especifico"),
                               inverter=self.inverter.isChecked(), largura=self.largura.value(), **onde)

    def _agua(self) -> None:
        tem = self.gama.value() > 0
        if alvo := self._areas_e_faces():
            def f(m):
                self._por(m, "hidrostaticas", lambda x: 0 if x.solido else x.area, alvo[0], (lambda c, i: self.agua(area=i)) if tem else None)
                self._por(m, "hidrostaticas", lambda x: (x.solido, x.face), alvo[1],
                          (lambda c, i: self.agua(solido=i[0], face=i[1])) if tem else None)
            self.j.editar(f)

    def _limpar(self) -> None:
        c, sel = self.caso.currentText(), self.j.selecao

        def f(m):
            m.cargas_ponto = [x for x in m.cargas_ponto if x.caso != c or ("ponto", x.ponto) not in sel]
            m.cargas_barra = [x for x in m.cargas_barra if x.caso != c or ("barra", x.barra) not in sel]
            m.cargas_area = [x for x in m.cargas_area if x.caso != c or ("area", x.area) not in sel]
            m.cargas_linha = [x for x in m.cargas_linha if x.caso != c or not {("ponto", x.a), ("ponto", x.b)} <= sel]
            m.cargas_face = [x for x in m.cargas_face if x.caso != c or ("face", (x.solido, x.face)) not in sel]
            m.hidrostaticas = [x for x in m.hidrostaticas if x.caso != c or not (
                x.a and {("ponto", x.a), ("ponto", x.b)} <= sel or ("area", x.area) in sel or ("face", (x.solido, x.face)) in sel)]
        self.j.editar(f)

    def _limpar_linhas(self) -> None:
        c = self.caso.currentText()

        def f(m):
            m.cargas_linha = [x for x in m.cargas_linha if x.caso != c]
            m.hidrostaticas = [x for x in m.hidrostaticas if x.caso != c or not x.a]
        self.j.editar(f)

    def _novo_caso(self) -> None:
        nomes = {c.nome for c in self.j.modelo.casos}
        n = next(f"Caso {k}" for k in range(1, 999) if f"Caso {k}" not in nomes)
        self.casos.acrescentar([n, mo.VARIAVEL, 0.0, 0.7, 0.6, 0.4])

    def _casos_editados(self) -> None:
        try:
            linhas = self.casos.linhas()
        except ValueError as erro:
            self._desfazer_celula(str(erro))
            return
        nomes = [x[0] for x in linhas]
        proibidos = {c.nome for c in self.j.modelo.combinacoes} | {an.ENVOLTORIA_ELU, an.ENVOLTORIA_ELS}
        if not nomes or not all(nomes) or len(set(nomes)) < len(nomes) or set(nomes) & proibidos:
            self._desfazer_celula("Cada caso de carga precisa de um nome próprio, diferente do nome das combinações.")
            return
        antigos = [c.nome for c in self.j.modelo.casos]
        da_norma = self.j.modelo.combinacoes == mo.combinacoes_nbr8681(self.j.modelo.casos)

        def f(m):
            if len(nomes) == len(antigos):
                for a, b in zip(antigos, nomes):
                    m.renomear_caso(a, b)
            else:
                for a in set(antigos) - set(nomes):
                    m.apagar_caso(a)
            m.casos = [mo.Caso(n, t, pp, (a, b, c)) for n, t, pp, a, b, c in linhas]
            if da_norma and m.combinacoes:                    # as geradas acompanham os casos; as do usuário, não
                m.combinacoes = mo.combinacoes_nbr8681(m.casos)
        self.j.editar(f)
        if self.j.modelo.combinacoes and not da_norma:
            self.j.avisar("As combinações foram mantidas; confira os fatores ou gere de novo pela NBR 8681.")

    def _desfazer_celula(self, erro: str) -> None:
        self._encher_casos()
        self.j.avisar(erro)

    def _linhas_casos(self) -> list[list]:
        return [[c.nome, c.tipo, c.peso_proprio, *c.psi] for c in self.j.modelo.casos]

    def _encher_casos(self) -> None:
        self.casos.encher(self._linhas_casos())

    def atualizar(self) -> None:
        m = self.j.modelo
        nomes = [c.nome for c in m.casos]
        if [self.caso.itemText(k) for k in range(self.caso.count())] != nomes:
            k, atual = self.caso.currentIndex(), self.caso.currentText()
            k = nomes.index(atual) if atual in nomes else k   # o mesmo caso, noutra linha; renomeado, a mesma linha
            self.caso.blockSignals(True)
            self.caso.clear()
            self.caso.addItems(nomes)
            self.caso.setCurrentIndex(k if 0 <= k < len(nomes) else min(1, len(nomes) - 1))
            self.caso.blockSignals(False)
        if not self.casos.hasFocus() or not self.casos.mostra(self._linhas_casos()):       # desfazer com o foco na tabela
            self._encher_casos()
        for sec, ws in ((self.sec_pontual, self.f), (self.sec_linear, self.q), (self.sec_area, self.p)):
            f = sec.layout_conteudo.itemAt(0).layout()
            for k, w in enumerate(ws):
                f.setRowVisible(w, mo.ATIVOS[m.tipo][k])
        self._mostrar_fim(self.varia.isChecked())
        f, plano = self.sec_agua.layout_conteudo.itemAt(0).layout(), m.tipo == mo.PLANO
        f.setRowVisible(self.largura, plano)
        f.setRowVisible(self.bt_agua, not plano)
        self.nota_agua.setText(
            "Ferramenta «Água na linha»: clique nas duas pontas da face molhada. A pressão empurra para a direita de quem vai da primeira "
            "à segunda." if plano else "Nas áreas, empurra no sentido do eixo 3 (para cima na laje); na face do sólido, para dentro dele. As "
            "setas mostram o sentido.")


class PaginaMalha(Pagina):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.tamanho = campo_numero(0.005, 10.0, 0.25, 3, "m")
        self.divisoes = campo_numero(1, 50, 8, 0)
        self.coluna.addWidget(secao_formulario("Discretização", "▦", (
            ("Tamanho do elemento", self.tamanho), ("Trechos por barra", self.divisoes),
            (None, botao("Gerar e ver a malha", "mef_malha", "Mostra a malha sem calcular", janela.ver_malha)))))
        self.resumo = nota("")
        self.coluna.addWidget(self.resumo)
        self.coluna.addWidget(nota("A malha respeita os contornos, as aberturas, os pontos, as barras e as linhas de apoio e de "
                                   "carga; áreas vizinhas ficam com os mesmos nós na borda comum. Área retangular ganha uma "
                                   "grade regular; a de outra forma, quadriláteros livres. O Calcular gera a malha sozinho. "
                                   "Com o P-Δ ligado, cada barra tem ao menos 8 trechos."))
        self.fim()
        self.tamanho.editingFinished.connect(self._mudou)
        self.divisoes.editingFinished.connect(self._mudou)

    def _mudou(self) -> None:
        novo = mo.Malha(round(self.tamanho.value(), 4), int(self.divisoes.value()))
        if novo != self.j.modelo.malha:
            self.j.editar(lambda m: setattr(m, "malha", novo))

    def atualizar(self) -> None:
        self.tamanho.setValue(self.j.modelo.malha.tamanho)
        self.divisoes.setValue(self.j.modelo.malha.divisoes_barra)


class PaginaCombinacoes(Pagina):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.tabela = Tabela((("Combinação", "texto"),))
        self.tabela.setMinimumHeight(320)
        self.tabela.editada.connect(self._editada)
        self.coluna.addWidget(secao_formulario("Combinações", "Σ", (
            (None, botao("Gerar pela NBR 8681", "combinacoes",
                         "Últimas normais e as de serviço, com e sem cada variável, e os ψ dos casos (substitui as atuais)", janela.gerar_combinacoes)),
            (None, self.tabela), (None, botao("Nova combinação", "novo", acao=self._nova)),
            (None, botao("Remover a escolhida", "apagar", acao=self.tabela.remover_atual)))))
        self.nota = nota("")
        self.coluna.addWidget(self.nota)
        self.fim()

    def _nova(self) -> None:
        nomes = {c.nome for c in self.j.modelo.combinacoes}
        n = next(k for k in range(len(nomes) + 1, 9999) if f"Combinação {k}" not in nomes)
        self.tabela.acrescentar([f"Combinação {n}", mo.ELU, *(1.0 for _ in self.j.modelo.casos)])

    def _editada(self) -> None:
        try:
            linhas = self.tabela.linhas()
        except ValueError as erro:
            self._encher()
            self.j.avisar(str(erro))
            return
        nomes = [x[0] for x in linhas]
        proibidos = {c.nome for c in self.j.modelo.casos} | {an.ENVOLTORIA_ELU, an.ENVOLTORIA_ELS}
        if not all(nomes) or len(set(nomes)) < len(nomes) or set(nomes) & proibidos:
            self._encher()
            self.j.avisar("Cada combinação precisa de um nome próprio, diferente do nome dos casos.")
            return
        casos = [c.nome for c in self.j.modelo.casos]
        self.j.editar(lambda m: setattr(m, "combinacoes", [
            mo.Combinacao(x[0], x[1], {c: v for c, v in zip(casos, x[2:]) if v}) for x in linhas]), so_combinacoes=True)

    def atualizar(self) -> None:
        m = self.j.modelo
        self.nota.setText("Cada coluna é o fator do caso. " + (
            "Com o P-Δ ligado, cada combinação tem a sua solução: mudar um fator pede novo cálculo." if m.p_delta else
            "As combinações saem por superposição dos casos: mudar um fator não pede novo cálculo da estrutura."))
        cols = (("Combinação", "texto"), ("Tipo", (mo.ELU, mo.ELS)), *((c.nome, "numero") for c in m.casos))
        if cols != self.tabela.colunas:
            self.tabela.colunas = cols
            self.tabela.setColumnCount(len(cols))
            self.tabela.setHorizontalHeaderLabels([c[0] for c in cols])
        if not self.tabela.hasFocus() or not self.tabela.mostra(self._linhas()):
            self._encher()

    def _linhas(self) -> list[list]:
        m = self.j.modelo
        return [[c.nome, c.tipo, *(c.fatores.get(k.nome, 0.0) for k in m.casos)] for c in m.combinacoes]

    def _encher(self) -> None:
        self.tabela.encher(self._linhas())


# grandeza do domínio → unidade da tela: (grandeza de `unidades`, sufixo por metro)
APRESENTACAO = {"kN/m²": ("resistencia", 1e-3, ""), "kN/m": ("forca_por_comprimento", 1.0, ""),
                "kN·m/m": ("momento", 1.0, "/m"), "m": ("mm", 1000.0, "")}


GRANDEZAS = {**an.GRANDEZAS_SOLIDO, **an.GRANDEZAS}


def na_tela(grandeza: str) -> tuple[float, str]:
    """(fator do valor interno para o da tela, unidade)."""
    u = GRANDEZAS[grandeza][1]
    if grandeza == "solo":
        return un.em_apresentacao(1.0, "pressao"), unidade("pressao")
    if u == "m":
        return 1000.0, "mm"
    g, k, suf = APRESENTACAO[u]
    return un.em_apresentacao(k, g), unidade(g) + suf


class PaginaResultados(Pagina):
    """O que se vê do último cálculo. Os botões da faixa de ferramentas mexem nestes mesmos controles."""

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.nome, self.grandeza, self.face, self.diagrama = (QComboBox() for _ in range(4))
        for k in (an.SUPERIOR, an.MEDIA, an.INFERIOR):
            self.face.addItem({an.SUPERIOR: "Superior (+3)", an.MEDIA: "Média", an.INFERIOR: "Inferior (−3)"}[k], k)
        self.diagrama.addItem("Nenhum", None)
        for k, t in (("N", "Força normal N"), ("Vz", "Cortante Vz"), ("My", "Momento My"), ("Vy", "Cortante Vy"),
                     ("Mz", "Momento Mz"), ("T", "Torção T")):
            self.diagrama.addItem(t, k)
        self.deformada = QSlider(Qt.Orientation.Horizontal)
        self.deformada.setRange(0, 40)
        self.deformada.setValue(10)
        self.fator = QLabel()
        self.malha, self.indeformada, self.reacoes, self.principais, self.isolinhas, self.vinculos = (
            QCheckBox(t) for t in ("Malha", "Posição original", "Reações", "Tensões principais (traços)", "Isolinhas",
                                   "Vínculos"))
        self.malha.setChecked(True)
        self.vinculos.setChecked(True)
        self.auto = QCheckBox("Escala automática")
        self.auto.setChecked(True)
        self.minimo, self.maximo = campo_numero(-1e9, 1e9, 0, 3), campo_numero(-1e9, 1e9, 1, 3)
        self.coluna.addWidget(secao_formulario("Caso ou combinação", "Σ", ((None, self.nome),)))
        self.sec_areas = secao_formulario("Áreas e sólidos", "▦", (
            ("Grandeza", self.grandeza), ("Face", self.face), (None, self.principais), (None, self.isolinhas),
            (None, self.malha), (None, self.auto), ("Mínimo", self.minimo), ("Máximo", self.maximo)))
        self.eixo_corte = QComboBox()
        for texto, k in (("Sem corte", None), ("Perpendicular a X", 0), ("Perpendicular a Y", 1), ("Perpendicular a Z", 2)):
            self.eixo_corte.addItem(texto, k)
        self.posicao_corte = QSlider(Qt.Orientation.Horizontal)
        self.posicao_corte.setRange(0, 100)
        self.posicao_corte.setValue(50)
        self.outro_lado = QCheckBox("Ver o outro lado")
        self.sec_corte = secao_formulario("Corte dos sólidos", "◫", (
            ("Plano", self.eixo_corte), ("Posição", self.posicao_corte), (None, self.outro_lado)))
        self.sec_barras = secao_formulario("Barras", "╱", (("Diagrama", self.diagrama),))
        self.coluna.addWidget(self.sec_areas)
        self.coluna.addWidget(self.sec_corte)
        self.coluna.addWidget(self.sec_barras)
        self.coluna.addWidget(secao_formulario("Deformada e apoios", "∿", (
            ("Ampliação", self.deformada), ("", self.fator), (None, self.indeformada), (None, self.reacoes),
            (None, self.vinculos))))
        self.leitura = QLabel("Clique numa área colorida para ler os valores no nó mais próximo.")
        self.leitura.setWordWrap(True)
        self.leitura.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        sec = SecaoRecolhivel("Leitura", simbolo="⌖")
        sec.layout_conteudo.addWidget(self.leitura)
        self.coluna.addWidget(sec)
        self.fim()
        for w in (self.nome, self.grandeza, self.face, self.diagrama, self.eixo_corte):
            w.currentIndexChanged.connect(lambda *_: self._mudou())
        for w in (self.malha, self.indeformada, self.reacoes, self.principais, self.isolinhas, self.vinculos, self.auto,
                  self.outro_lado):
            w.toggled.connect(lambda *_: self._mudou())
        for w in (self.deformada, self.minimo, self.maximo, self.posicao_corte):
            w.valueChanged.connect(lambda *_: self._mudou())
        self._mudou()

    def _mudou(self) -> None:
        f = self.sec_areas.layout_conteudo.itemAt(0).layout()
        for w in (self.minimo, self.maximo):
            f.setRowVisible(w, not self.auto.isChecked())
        self._face()
        self.j.redesenhar_resultado()
        if not self.auto.isChecked() and self.maximo.value() <= self.minimo.value():
            self.j.avisar("O máximo da escala precisa ser maior que o mínimo; as cores seguem a escala automática.")

    def _face(self) -> None:
        """Só a tensão depende da face, e no plano as duas são iguais."""
        g = self.grandeza.currentData()
        f = self.sec_areas.layout_conteudo.itemAt(0).layout()
        m = self._modelo()
        f.setRowVisible(self.face, m.tipo != mo.PLANO and not m.solidos)
        self.face.setEnabled(bool(g) and GRANDEZAS[g][2] or self.principais.isChecked())

    def _modelo(self) -> mo.Modelo:
        """O do resultado à vista; sem resultado, o da janela."""
        return self.j.resultado.modelo if self.j.resultado is not None else self.j.modelo

    def corte(self) -> tuple[int, float, bool] | None:
        """(eixo, fração do tamanho, ver o outro lado) do plano de corte dos sólidos."""
        k = self.eixo_corte.currentData()
        return None if k is None else (k, self.posicao_corte.value() / 100.0, self.outro_lado.isChecked())

    def atualizar(self) -> None:
        r = self.j.resultado
        m = self._modelo()
        nomes = r.nomes() if r else []
        if [self.nome.itemText(k) for k in range(self.nome.count())] != nomes:
            atual = self.nome.currentText()
            self.nome.blockSignals(True)
            self.nome.clear()
            self.nome.addItems(nomes)
            preferido = next((c.nome for c in m.combinacoes if c.tipo == mo.ELU), nomes[0] if nomes else "")
            self.nome.setCurrentText(atual if atual in nomes else preferido)
            self.nome.blockSignals(False)
        gs = self._grandezas()
        if [self.grandeza.itemData(k) for k in range(self.grandeza.count())] != gs:
            atual = self.grandeza.currentData() if self.grandeza.count() else "?"
            self.grandeza.blockSignals(True)
            self.grandeza.clear()
            for g in gs:
                self.grandeza.addItem("Sem cor" if g is None else GRANDEZAS[g][0], g)
            padrao = "m1" if m.tipo == mo.PLACA else "vm" if m.tipo == mo.ESPACIAL else "s1"
            self.grandeza.setCurrentIndex(gs.index(atual if atual in gs else padrao))
            self.grandeza.blockSignals(False)
        tem = bool(m.barras)
        self.sec_barras.setVisible(tem)
        self.sec_areas.setVisible(bool(m.solidos) or any(not a.abertura for a in m.areas))
        self.sec_corte.setVisible(bool(m.solidos))
        if r and tem and not len(r.quads) and self.diagrama.currentData() is None:
            self.diagrama.blockSignals(True)
            self.diagrama.setCurrentIndex(self.diagrama.findData("My"))
            self.diagrama.blockSignals(False)
        for k in range(self.diagrama.count()):
            fora = {mo.PLANO: ("Vy", "Mz", "T"), mo.PLACA: ("N", "Vy", "Mz")}.get(m.tipo, ())
            self.diagrama.model().item(k).setEnabled(self.diagrama.itemData(k) not in fora)
        self._face()

    def _grandezas(self) -> list:
        m = self._modelo()
        if m.solidos:
            solo = ["solo"] if any(v.mola > 0 for v in m.vinculos_face) else []
            return [*an.sl.TENSOES, "smax", "smin", "vm", *solo, "u", "ux", "uy", "uz", None]
        membrana = ["s1", "s2", "s12", "smax", "smin", "vm", "n1", "n2", "n12"]
        placa = ["m1", "m2", "m12", "q1", "q2"]
        solo = ["solo"] if any(a.mola for a in m.areas) else []
        if m.tipo == mo.PLANO:
            return [*membrana, "u", "ux", "uz", None]
        if m.tipo == mo.PLACA:
            return [*placa, *membrana[:6], *solo, "uz", None]
        return [*membrana[:6], *membrana[6:], *placa, *solo, "u", "ux", "uy", "uz", None]
