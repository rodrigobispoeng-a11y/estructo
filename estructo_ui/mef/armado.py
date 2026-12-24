"""MF.5: as páginas «Armaduras» e «Carga última» da calculadora de elementos finitos (modelo 2D de concreto armado, pelos
campos de tensão compatíveis do livro de Kaufmann et al., 2020). Nenhuma calcula: o cálculo é de `estructo.mef.csfm`."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QComboBox, QHeaderView, QLabel, QSlider, QSpinBox, QWidget

from estructo import unidades as un
from estructo.mef import armar, csfm
from estructo.mef import modelo as mo
from estructo_ui.ferramenta_isolada import SecaoRecolhivel, campo_numero, secao_formulario
from estructo_ui.mef.paineis import Pagina, Tabela, botao, nota, numero

BITOLAS = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0)              # NBR 7480


def _bitolas(padrao: float) -> QComboBox:
    c = QComboBox()
    for b in BITOLAS:
        c.addItem(f"Ø {b:g}".replace(".", ","), b)
    c.setCurrentIndex(BITOLAS.index(padrao))
    return c


def _inteiro(minimo: int, maximo: int, valor: int) -> QSpinBox:
    s = QSpinBox()
    s.setRange(minimo, maximo)
    s.setValue(valor)
    s.setMinimumHeight(30)
    return s


class PaginaArmaduras(Pagina):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.phi, self.n, self.vezes = _bitolas(16.0), _inteiro(1, 60, 2), _inteiro(0, 500, 0)
        self.dx, self.dz = campo_numero(-1e3, 1e3, 0.15, 3, "m"), campo_numero(-1e3, 1e3, 0.0, 3, "m")
        self.coluna.addWidget(secao_formulario("Barra a desenhar", "╱", (
            ("Bitola", self.phi), ("Barras na espessura", self.n), ("Repetições", self.vezes), ("Passo em X", self.dx),
            ("Passo em Z", self.dz),
            (None, botao("Desenhar", "mef_armadura", "Clique nas duas pontas da barra", lambda: janela.usar("armadura"))))))
        self.coluna.addWidget(nota("Estribos: desenhe o primeiro (2 barras na espessura são 2 ramos) e dê as repetições e o "
                                   "passo. A barra vale ancorada nas pontas: dobre ou prolongue na obra."))
        self.phi_m, self.passo_m = _bitolas(8.0), campo_numero(0.02, 5, 0.15, 3, "m")
        self.cob_m, self.n_m = campo_numero(0, 1, 0.04, 3, "m"), _inteiro(1, 20, 2)
        self.coluna.addWidget(secao_formulario("Malha de aço nas áreas", "▦", (
            ("Bitola", self.phi_m), ("Espaçamento", self.passo_m), ("Barras na espessura", self.n_m),
            ("Borda ao eixo", self.cob_m),
            (None, botao("Armar as áreas", "mef_malha", "Barras nas duas direções, recortadas nas aberturas. Vale para as áreas "
                         "de concreto da seleção, ou para todas", self.armar_areas)))))
        self.tabela = Tabela((("Nº", "texto"), ("Ø mm", "numero"), ("n", "numero"), ("X1", "numero"), ("Z1", "numero"),
                              ("X2", "numero"), ("Z2", "numero"), ("Rep.", "numero"), ("dX", "numero"), ("dZ", "numero")))
        self.tabela.setMinimumHeight(230)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.editada.connect(self._editada)
        self.tabela.itemSelectionChanged.connect(self._realcar)
        self.coluna.addWidget(secao_formulario("Barras do modelo", "≡", (
            (None, self.tabela), (None, botao("Remover as escolhidas", "apagar", acao=self.remover)),
            (None, botao("Remover todas", "apagar", acao=lambda: janela.editar(lambda m: m.armaduras.clear()))))))
        self.parametros = {c: campo_numero(a, b, v, d, u) for c, a, b, v, d, u in (
            ("gama_c", 1, 3, 1.4, 2, ""), ("gama_s", 1, 3, 1.15, 2, ""), ("alfa_c", 0.5, 1, 0.85, 2, ""),
            ("fyk", 100, 1500, 500, 0, "MPa"), ("ftk", 100, 2000, 540, 0, "MPa"), ("eps_uk", 1, 200, 50, 1, "‰"))}
        self.enrijecimento = QCheckBox("Concreto entre fissuras (enrijecimento)")
        self.arrancamento = QCheckBox("Arrancamento da barra com pouco aço")
        self.arrancamento.setToolTip("Barra com taxa abaixo da que distribui as fissuras (estribo fino, em geral): abre uma fissura só e rompe "
                                     "com menos alongamento. Desligado, ela entra sem o concreto e a carga última sai maior")
        rot = {"gama_c": "γc", "gama_s": "γs", "alfa_c": "αc", "fyk": "fyk", "ftk": "ftk", "eps_uk": "εuk"}
        self.coluna.addWidget(secao_formulario("Aço e coeficientes", "γ", (
            *((rot[k], w) for k, w in self.parametros.items()), (None, self.enrijecimento), (None, self.arrancamento))))
        for w in self.parametros.values():
            w.valueChanged.connect(lambda *_: self._parametros())
        for w in (self.enrijecimento, self.arrancamento):
            w.toggled.connect(lambda *_: self._parametros())
        self.fim()

    def nova(self, p, q) -> None:
        d = (self.dx.value(), 0.0, self.dz.value()) if self.vezes.value() else (0.0, 0.0, 0.0)
        self.j.editar(lambda m: m.nova_armadura(p, q, self.phi.currentData(), self.n.value(), self.vezes.value(), d))

    def armar_areas(self) -> None:
        m = self.j.modelo
        concreto = [a.id for a in m.areas if not a.abertura and m.material(m.espessura(a.espessura).material).fck]
        escolhidas = [k for k in concreto if ("area", k) in self.j.selecao] or concreto
        if not escolhidas:
            self.j.avisar("Desenhe antes uma área de concreto.")
            return
        try:
            self.j.editar(lambda m: armar.malha_nas_areas(m, escolhidas, self.phi_m.currentData(), self.passo_m.value(),
                                                          self.cob_m.value(), self.n_m.value()))
        except mo.ModeloInvalido as erro:
            self.j.avisar(str(erro).capitalize())

    def _linhas_escolhidas(self) -> list[int]:
        return sorted({i.row() for i in self.tabela.selectedIndexes()})

    def _realcar(self) -> None:
        a = self.j.modelo.armaduras
        self.j.realcar_armaduras({a[r].id for r in self._linhas_escolhidas() if r < len(a)})

    def remover(self) -> None:
        a = self.j.modelo.armaduras
        ids = {a[r].id for r in self._linhas_escolhidas() if r < len(a)}
        if not ids:
            self.j.avisar("Escolha na tabela as barras a remover.")
            return
        self.j.editar(lambda m: setattr(m, "armaduras", [x for x in m.armaduras if x.id not in ids]))

    def _editada(self) -> None:
        try:
            novas = []
            for a, (_id, phi, n, x1, z1, x2, z2, vezes, dx, dz) in zip(self.j.modelo.armaduras, self.tabela.linhas()):
                if phi <= 0 or n < 1 or n != int(n) or vezes < 0 or vezes != int(vezes):
                    raise ValueError(f"barra {a.id}: a bitola deve ser positiva; barras e repetições, números inteiros")
                if abs(x2 - x1) + abs(z2 - z1) < 1e-4:
                    raise ValueError(f"barra {a.id}: as duas pontas são iguais")
                novas.append(mo.Armadura(a.id, (x1, 0.0, z1), (x2, 0.0, z2), phi, int(n), int(vezes), (dx, 0.0, dz)))
        except ValueError as erro:
            self._encher()
            self.j.avisar(str(erro).capitalize())
            return
        self.j.editar(lambda m: setattr(m, "armaduras", novas))

    def _parametros(self) -> None:
        if self.j._atualizando:
            return
        d = {k: w.value() for k, w in self.parametros.items()}
        d["eps_uk"] /= 1000.0
        d["ftk"] = max(d["ftk"], d["fyk"])
        self.j.editar(lambda m: setattr(m, "armado", mo.ConcretoArmado(**d, enrijecimento=self.enrijecimento.isChecked(),
                                                                                arrancamento=self.arrancamento.isChecked())))

    def _encher(self) -> None:
        self.tabela.blockSignals(True)
        self.tabela.encher([[str(a.id), a.phi, a.n, a.p[0], a.p[2], a.q[0], a.q[2], a.vezes, a.passo[0], a.passo[2]]
                            for a in self.j.modelo.armaduras])
        self.tabela.blockSignals(False)

    def atualizar(self) -> None:
        a = self.j.modelo.armado
        for k, w in self.parametros.items():
            v = getattr(a, k) * (1000.0 if k == "eps_uk" else 1.0)
            if abs(w.value() - v) > 1e-9:
                w.setValue(v)
        self.enrijecimento.setChecked(a.enrijecimento)
        self.arrancamento.setChecked(a.arrancamento)
        self.arrancamento.setEnabled(a.enrijecimento)
        self._encher()


class Curva(QWidget):
    """Carga (fração da combinação) × deslocamento máximo, com o passo à vista."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(150)
        self.x: list[float] = []
        self.y: list[float] = []
        self.k = 0
        self.setToolTip("Carga, como múltiplo da combinação, pelo maior deslocamento (mm)")

    def definir(self, x, y, k: int) -> None:
        self.x, self.y, self.k = list(x), list(y), k
        self.update()

    def paintEvent(self, _evento) -> None:                      # noqa: N802 (nome do Qt)
        if not self.x:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        texto = self.palette().text().color()
        fraca = QColor(texto)
        fraca.setAlpha(70)
        e, d, t, b = 44, self.width() - 12, 10, self.height() - 24
        xm, ym = max(self.x) or 1.0, max(max(self.y), 1.0) * 1.05

        def pt(x, y):
            return QPointF(e + (d - e) * x / xm, b - (b - t) * y / ym)

        p.setPen(QPen(fraca, 1))
        p.drawLine(QPointF(e, b), QPointF(d, b))
        p.drawLine(QPointF(e, t), QPointF(e, b))
        p.setPen(QPen(fraca, 1, Qt.PenStyle.DashLine))
        p.drawLine(pt(0, 1), pt(xm, 1))                          # a carga da combinação
        p.setPen(texto)
        p.drawText(0, int(pt(0, 1).y()) - 8, e - 6, 16, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "1,0")
        if self.y[-1] > 1.25 or self.y[-1] < 0.8:
            p.drawText(0, int(pt(0, self.y[-1]).y()) - 8, e - 6, 16, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       numero(self.y[-1], 2))
        p.drawText(e, b + 2, d - e, 20, Qt.AlignmentFlag.AlignRight, f"{numero(xm, 2)} mm")
        p.setPen(QPen(QColor("#28604D"), 2.2))
        p.drawPolyline(QPolygonF([pt(0, 0), *(pt(x, y) for x, y in zip(self.x, self.y))]))
        p.setBrush(QColor("#E08A1E"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(pt(self.x[self.k], self.y[self.k]), 5, 5)


class PaginaUltima(Pagina):
    """Carga última: a combinação cresce até a peça deixar de resistir."""

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.combinacao, self.grandeza = QComboBox(), QComboBox()
        for k, (rotulo, u, _t) in csfm.GRANDEZAS.items():
            self.grandeza.addItem(rotulo + (f" ({u})" if u else ""), k)
        self.passo, self.deformada = QSlider(Qt.Orientation.Horizontal), QSlider(Qt.Orientation.Horizontal)
        self.deformada.setRange(0, 40)
        self.passo_lb, self.fator_lb = QLabel("–"), QLabel()
        self.resumo = nota("Desenhe as armaduras e clique em Calcular carga última.")
        self.direcoes, self.isolinhas, self.malha, self.aco, self.vinculos = (
            QCheckBox(t) for t in ("Direção das bielas (traços)", "Isolinhas", "Malha", "Armaduras", "Vínculos"))
        for w in (self.aco, self.vinculos):
            w.setChecked(True)
        self.coluna.addWidget(secao_formulario("Carga", "Σ", (
            ("Combinação", self.combinacao),
            (None, botao("Calcular carga última", "mef_ultima", "Aumenta a carga da combinação até o limite da peça (F5)",
                         janela.calcular_ultima)), (None, self.resumo))))
        self.curva = Curva()
        self.coluna.addWidget(secao_formulario("Passo de carga", "↗", (
            (None, self.curva), (None, self.passo), (None, self.passo_lb),
            (None, botao("Ir para a carga da combinação", "carga_pontual", acao=self.na_combinacao)),
            (None, botao("Ir para a carga última", "mef_ultima", acao=lambda: self.passo.setValue(self.passo.maximum()))))))
        self.coluna.addWidget(secao_formulario("O que mostrar", "▦", (
            (None, self.grandeza), (None, self.direcoes), (None, self.isolinhas), (None, self.aco), (None, self.malha),
            (None, self.vinculos), ("Deformada", self.deformada), ("", self.fator_lb))))
        self.leitura = nota("")
        sec = SecaoRecolhivel("Leitura", simbolo="⌖")
        sec.layout_conteudo.addWidget(self.leitura)
        self.coluna.addWidget(sec)
        self.fim()
        for w in (self.passo, self.deformada):
            w.valueChanged.connect(lambda *_: self.j.redesenhar_ultima())
        self.grandeza.currentIndexChanged.connect(lambda *_: self.j.redesenhar_ultima())
        self.combinacao.currentTextChanged.connect(lambda *_: self.j.combinacao_ultima_mudou())
        for w in (self.direcoes, self.isolinhas, self.malha, self.aco, self.vinculos):
            w.toggled.connect(lambda *_: self.j.redesenhar_ultima())

    def na_combinacao(self) -> None:
        if self.j.armado is not None:
            self.passo.setValue(self.j.armado.estado_da_combinacao())

    def atualizar(self) -> None:
        m = self.j.modelo
        nomes = [c.nome for c in m.combinacoes if c.tipo == mo.ELU] + [c.nome for c in m.casos]
        if [self.combinacao.itemText(k) for k in range(self.combinacao.count())] != nomes:
            atual = self.combinacao.currentText()
            self.combinacao.blockSignals(True)
            self.combinacao.clear()
            self.combinacao.addItems(nomes)
            self.combinacao.setCurrentIndex(nomes.index(atual) if atual in nomes else 0)
            self.combinacao.blockSignals(False)

    def escolher(self, combinacao: str) -> None:
        self.combinacao.setCurrentText(combinacao)

    def novo_resultado(self) -> None:
        """Os controles do resultado que a janela acabou de guardar, ou de largar."""
        r = self.j.armado
        if r is None:
            self.curva.definir([], [], 0)
            self.passo.blockSignals(True)
            self.passo.setRange(0, 0)
            self.passo.blockSignals(False)
            self.passo_lb.setText("–")
            self.fator_lb.setText("")
            self.leitura.setText("")
            self.resumo.setText("Desenhe as armaduras e clique em Calcular carga última.")
            return
        self.passo.blockSignals(True)
        self.passo.setRange(0, len(r.fatores) - 1)
        self.passo.setValue(len(r.fatores) - 1)
        self.passo.blockSignals(False)
        self.resumir(True)

    def resumir(self, atual: bool) -> None:
        """O veredito só vale para o modelo como está."""
        r = self.j.armado
        if not atual:
            self.resumo.setText(f"Cálculo anterior: {numero(r.fator, 2)} × {r.combinacao}. Clique em Calcular carga última para "
                                "atualizar.")
            return
        ok = r.fator >= 0.999
        self.resumo.setText(f"<b>Carga última = {numero(r.fator, 2)} × {r.combinacao}</b><br>"
                            + ("A peça resiste à combinação." if ok else "A peça <b>não</b> resiste à combinação.")
                            + f"<br>Fim do cálculo: {r.motivo}.")


def tabelas(r: csfm.ResultadoArmado, k: int) -> list[tuple[str, tuple, list]]:
    """(título, cabeçalho, linhas) da carga última no passo `k`."""
    import math
    e = csfm.EstadoArmado(r, k)
    s = e.aco[1]
    a = r.modelo.armado
    fyd, fcd = a.fyk / a.gama_s, r.plana.concreto.fcd
    dono = [b.dono for b, _p, _q in r.plana.segmentos]
    linhas = []
    for x in r.modelo.armaduras:
        v = [t for t, d in zip(s, dono) if d == x.id]
        if v:
            linhas.append([str(x.id), f"{x.n} Ø {x.phi:g}".replace(".", ","), str(x.vezes + 1),
                           numero(x.n * math.pi * x.phi ** 2 / 400, 2), numero(min(v), 1), numero(max(v), 1),
                           numero(100 * max(abs(min(v)), abs(max(v))) / fyd, 0)])
    g = e.gauss
    concreto = [["Compressão máxima no concreto (MPa)", numero(float(-g["sc3"].min()), 2)],
                ["Resistência de cálculo sem fissuras fcd (MPa)", numero(fcd, 2)],
                ["Maior aproveitamento σc3/(kc2·fcd) (%)", numero(100 * float(g["uso"].max()), 0)],
                ["Menor kc2", numero(float(g["kc2"].min()), 2)],
                ["Maior deformação de tração ε1 (‰)", numero(1000 * float(g["e1"].max()), 2)]]
    passos = [[str(i + 1), numero(f, 3), numero(1000 * float((u ** 2).sum(axis=1).max()) ** 0.5, 3)]
              for i, (f, u) in enumerate(zip(r.fatores, r.u))]
    return [("Armaduras", ("Nº", "Barras", "Linhas", "As (cm²)", "σs mín. (MPa)", "σs máx. (MPa)", "σs/fyd (%)"), linhas),
            ("Concreto", ("Grandeza", "Valor"), concreto),
            ("Passos de carga", ("Passo", "Carga/combinação", "Deslocamento máx. (mm)"), passos)]


def leitura(e: csfm.EstadoArmado, lt: dict) -> str:
    x, _y, z = lt["xyz"]
    linhas = [f"<b>Nó em X = {un.formatar_numero(x, 3)}, Z = {un.formatar_numero(z, 3)} m</b>"]
    for g, (rotulo, u, _t) in csfm.GRANDEZAS.items():
        if g != "aco":
            linhas.append(f"{rotulo}: <b>{numero(float(e.campo(g)[lt['no']]), 3)}</b> {u}")
    return "<br>".join(linhas)
