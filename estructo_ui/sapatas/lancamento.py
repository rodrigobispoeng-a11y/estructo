"""P.6i2: lançar a sapata (Fundações › Sapata e Associar pilares) e a viga alavanca (Fundações › Viga alavanca).

Fluxo como o do bloco (Q.2b2): a janela pede o tipo (isolada, de divisa, associada), as medidas da base (abas iguais
ou B × L), o lado da divisa e as alturas h1/h0, com a prévia em planta; "Aplicar" passa à planta, que pede o pilar ou os
pilares; Enter ou o botão direito inserem. A base é montada pelo domínio (`modelo.sapatas.sapata_sob_pilares`, prévia
pela mesma `contorno_local`) e entra no modelo pelo comando `criar`, com desfazer. A tela não calcula.
"""
from __future__ import annotations

from PySide6.QtCore import QLocale, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout,
    QWidget)

from estructo import unidades as un
from estructo.modelo import sapatas as sp
from estructo.modelo.elementos import TIPOS_SAPATA
from estructo_ui.tema import CORES

# pilar de referência da prévia quando os pilares ainda não foram escolhidos (só para desenhar)
PILAR_REFERENCIA = [(-0.10, -0.25), (0.10, -0.25), (0.10, 0.25), (-0.10, 0.25)]
MODOS = (("aba", "Abas iguais"), ("dimensoes", "B × L"))


def _m(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


class CampoMedida(QDoubleSpinBox):
    """Campo de duas casas que devolve o valor inteiro com que abriu enquanto ninguém o muda: «Aplicar» sem mexer na
    janela não arredonda o elemento lançado (altura de 62,5 cm, base centrada na resultante, espaçamento lido do TQS)."""

    def __init__(self, minimo: float, maximo: float, valor: float, sufixo: str, passo: float) -> None:
        super().__init__()
        self.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))       # vírgula decimal
        self.setDecimals(2)
        self.setRange(min(minimo, valor), max(maximo, valor))
        self.setSingleStep(passo)
        self.setValue(valor)
        self.setSuffix(sufixo)
        self._inicial = (super().value(), float(valor))

    def value(self) -> float:
        mostrado = super().value()
        return self._inicial[1] if mostrado == self._inicial[0] else mostrado


def _campo(minimo: float, maximo: float, valor: float, sufixo: str = " m", passo: float = 0.05) -> CampoMedida:
    return CampoMedida(minimo, maximo, valor, sufixo, passo)


class CampoGrandeza(CampoMedida):
    """Força, pressão ou carga linear na unidade da tela (a do projeto aberto). Limites e valor de abertura chegam e
    `interna()` sai na unidade interna (kN, kPa, kN/m); como em `CampoMedida`, o valor que ninguém muda volta inteiro."""

    def __init__(self, grandeza: str, minimo: float, maximo: float, valor: float, passo: float) -> None:
        self.grandeza, self.unidade = grandeza, un.unidade_de_apresentacao(grandeza)
        super().__init__(*(un.de_interna(v, grandeza, self.unidade) for v in (minimo, maximo, valor)),
                         f" {self.unidade}", passo)
        self._abertura = float(valor)

    def interna(self) -> float:
        valor = self.value()
        if valor == self._inicial[1]:
            return self._abertura
        return un.para_interna(valor, self.grandeza, self.unidade)

    def definir_interna(self, valor: float) -> None:
        self.setValue(un.de_interna(valor, self.grandeza, self.unidade))


class PreviaSapata(QWidget):
    """Prévia em planta (sistema local): a base, as seções dos pilares e as cotas B e L. Base inválida mostra o motivo."""

    MARGEM = 46

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.contorno: list[tuple[float, float]] = []
        self.secoes: list[list[tuple[float, float]]] = []
        self.motivo = ""
        self.lado_divisa = ""
        self.setMinimumSize(260, 260)

    def mostrar(self, contorno, secoes, motivo: str = "", lado_divisa: str = "") -> None:
        self.contorno, self.secoes, self.motivo, self.lado_divisa = list(contorno), list(secoes), motivo, lado_divisa
        self.update()

    def medidas(self) -> tuple[float, float]:
        xs, ys = [q[0] for q in self.contorno], [q[1] for q in self.contorno]
        return (max(xs) - min(xs), max(ys) - min(ys)) if xs else (0.0, 0.0)

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), QColor(CORES.fundo_vista))
        texto = QColor(CORES.texto)
        if not self.contorno:
            pintor.setPen(QColor(CORES.texto_secundario))
            pintor.drawText(self.rect().adjusted(12, 12, -12, -12), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                            self.motivo or "Sem base")
            return
        pts = self.contorno + [q for s in self.secoes for q in s]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        m = self.MARGEM
        esc = min((self.width() - 2 * m) / max(x1 - x0, 1e-6), (self.height() - 2 * m) / max(y1 - y0, 1e-6))
        cx, cy, xm, ym = self.width() / 2, self.height() / 2, (x0 + x1) / 2, (y0 + y1) / 2

        def T(x, y):
            return QPointF(cx + (x - xm) * esc, cy - (y - ym) * esc)
        pintor.setPen(QPen(texto, 1.6))
        pintor.setBrush(QColor(CORES.fundo_campo_somente_leitura))
        pintor.drawPolygon(QPolygonF([T(x, y) for x, y in self.contorno]))
        pintor.setBrush(QColor(CORES.borda_forte))
        pintor.setPen(QPen(texto, 1.2))
        for s in self.secoes:
            pintor.drawPolygon(QPolygonF([T(x, y) for x, y in s]))
        cor = QColor(CORES.texto_secundario)
        bx0, bx1 = min(q[0] for q in self.contorno), max(q[0] for q in self.contorno)
        by0, by1 = min(q[1] for q in self.contorno), max(q[1] for q in self.contorno)
        pintor.setPen(QPen(cor, 1))
        p, q = T(bx0, by0) + QPointF(0, 16), T(bx1, by0) + QPointF(0, 16)
        pintor.drawLine(p, q)
        pintor.drawText(QRectF(p.x(), p.y(), q.x() - p.x(), 16), Qt.AlignmentFlag.AlignHCenter, f"B = {_m(bx1 - bx0)}")
        p, q = T(bx0, by0) - QPointF(16, 0), T(bx0, by1) - QPointF(16, 0)
        pintor.drawLine(p, q)
        pintor.save()
        pintor.translate((p + q) / 2)
        pintor.rotate(-90)
        pintor.drawText(QRectF(-50, -18, 100, 16), Qt.AlignmentFlag.AlignHCenter, f"L = {_m(by1 - by0)}")
        pintor.restore()
        if self.lado_divisa:                              # a linha da divisa, tracejada, fora da base
            pintor.setPen(QPen(QColor(CORES.vermelho), 1.4, Qt.PenStyle.DashLine))
            linha = {"Esquerda": (T(bx0, by0) + QPointF(-4, 12), T(bx0, by1) + QPointF(-4, -12)),
                     "Direita": (T(bx1, by0) + QPointF(4, 12), T(bx1, by1) + QPointF(4, -12)),
                     "Abaixo": (T(bx0, by0) + QPointF(-12, 4), T(bx1, by0) + QPointF(12, 4)),
                     "Acima": (T(bx0, by1) + QPointF(-12, -4), T(bx1, by1) + QPointF(12, -4))}[self.lado_divisa]
            pintor.drawLine(*linha)
        if self.motivo:
            pintor.setPen(QColor(CORES.vermelho))
            pintor.drawText(QRectF(6, 4, self.width() - 12, 18), Qt.AlignmentFlag.AlignLeft, self.motivo)


class DialogoSapata(QDialog):
    """Medidas da sapata. `pilares`: [(nome, seção local)] já escolhidos (Associar pilares), ou vazio (a planta pede os
    pilares depois); `tipo_fixo`: "Associada" no Associar pilares; `anteriores`: os `valores()` do último lançamento.
    P.6i3b: `editar` (nome da sapata) abre a janela para alterar a sapata lançada, preenchida com
    `modelo.sapatas.parametros_da_sapata`. MET.20s: `metalico` (há pilar metálico) mostra o afastamento da divisa;
    `da_placa(lado)` é o afastamento que a placa de base do pilar pede, zero se o pilar desse lado é de concreto."""

    def __init__(self, anteriores: dict | None = None, parent: QWidget | None = None, pilares=(),
                 tipo_fixo: str = "", editar: str = "", metalico: bool = False, da_placa=None) -> None:
        super().__init__(parent)
        v = dict(anteriores or {})
        self.setWindowTitle(f"Sapata {editar}" if editar else "Sapata")
        self.secoes = [list(s) for _n, s in pilares] if pilares else [list(PILAR_REFERENCIA)]
        col = QVBoxLayout(self)
        form = QFormLayout()
        if pilares:
            rotulo = QLabel(", ".join(n for n, _s in pilares))
            rotulo.setWordWrap(True)
            form.addRow("Pilares", rotulo)
        self.tipo = QComboBox()
        for t in TIPOS_SAPATA:
            if t != "Corrida":                             # a corrida tem comando próprio (sob a parede)
                self.tipo.addItem(t, t)
        self.tipo.setCurrentIndex(max(self.tipo.findData(tipo_fixo or v.get("tipo", "Isolada")), 0))
        if tipo_fixo:
            self.tipo.setEnabled(False)
        else:                                              # sem pilares escolhidos, a associada vem do Associar pilares
            self.tipo.setToolTip("A associada também pode ser lançada por Fundações › Associar pilares")
        self.lado = QComboBox()
        for lado in sp.LADOS_DIVISA:
            self.lado.addItem(lado, lado)
        self.lado.setCurrentIndex(max(self.lado.findData(v.get("lado_divisa", "Esquerda")), 0))
        self.lado.setToolTip("Lado da divisa no eixo do pilar (x local = eixo b do pilar): a face da sapata fica na face "
                             "do pilar, ou afastada dela sob pilar metálico")
        # sapatas especiais, fatia 1 (27/11/2026): associada de divisa (pilar na divisa e pilar interno, sem alavanca)
        self.na_divisa = QCheckBox("Pilar na divisa")
        self.na_divisa.setChecked(bool(v.get("divisa", False)))
        self.na_divisa.setToolTip("Associada de divisa: a face da sapata fica na face do pilar do lado da divisa (afastada, sob pilar metálico). "
                                  "Depois de calcular, «Centrar a base na resultante» acerta o comprimento para a "
                                  "pressão no solo ficar uniforme")
        self.metalico, self.da_placa = metalico, da_placa or (lambda _lado: sp.AFASTAMENTO_SEM_PLACA)
        pedido = v.get("afastamento")
        self.pela_placa = QCheckBox("Afastar o que a placa de base pede")
        self.pela_placa.setChecked(pedido is None)
        self.pela_placa.setToolTip("Só sob pilar metálico: a divisa fica 5 cm além da placa de base lançada (de 5 em 5 cm); "
                                   "sem placa lançada, a 20 cm da face do pilar")
        self.afastamento = _campo(0.0, 5.0, sp.AFASTAMENTO_SEM_PLACA if pedido is None else pedido)
        self.afastamento.setDecimals(3)                    # o comando aceita milímetros; editar não pode mover a divisa
        self.afastamento.setValue(sp.AFASTAMENTO_SEM_PLACA if pedido is None else pedido)
        self.afastamento.setToolTip("Da face do pilar metálico à divisa. Sob pilar de concreto a sapata fica na face dele")
        self.modo = QComboBox()
        for chave, nome in MODOS:
            self.modo.addItem(nome, chave)
        self.modo.setCurrentIndex(max(self.modo.findData(v.get("modo", "aba")), 0))
        self.aba = _campo(0.0, 5.0, v.get("aba", 0.40))
        self.aba.setToolTip("Da face do pilar (ou da envoltória dos pilares) à borda da sapata, em todos os lados")
        self.b = _campo(0.10, 20.0, v.get("b", 1.20))
        self.b.setToolTip("Dimensão da base no eixo x local (o b do pilar)")
        self.l = _campo(0.10, 20.0, v.get("l", 1.50))
        self.h1 = _campo(0.20, 5.0, v.get("altura", 0.60))
        self.h1.setToolTip("Altura total, no centro (h1)")
        self.h0 = _campo(0.10, 5.0, v.get("altura_borda", 0.25))
        self.h0.setToolTip("Altura na borda (h0); igual a h1: sapata reta")
        self.folga = _campo(0.0, 0.50, v.get("folga", 0.05), passo=0.01)
        self.folga.setToolTip("Da face dos pilares à borda da plataforma do topo, na chanfrada (5 cm, o mínimo "
                              "construtivo)")
        form.addRow("Tipo", self.tipo)
        form.addRow("", self.na_divisa)
        form.addRow("Lado da divisa", self.lado)
        form.addRow("", self.pela_placa)
        form.addRow("Afastamento", self.afastamento)
        form.addRow("Base", self.modo)
        form.addRow("Aba", self.aba)
        form.addRow("B (x)", self.b)
        form.addRow("L (y)", self.l)
        form.addRow("h1 (centro)", self.h1)
        form.addRow("h0 (borda)", self.h0)
        form.addRow("Folga da plataforma", self.folga)
        self._form = form
        linha = QHBoxLayout()
        linha.addLayout(form)
        self.previa = PreviaSapata()
        linha.addWidget(self.previa, 1)
        col.addLayout(linha)
        nota = QLabel("Ao aplicar, a sapata é refeita em volta dos mesmos pilares, na mesma posição (Ctrl+Z desfaz)."
                      if editar else
                      "Ao aplicar, a sapata é inserida sob os pilares, com origem no centro deles." if pilares else
                      "Ao aplicar, selecione na planta o pilar (ou os pilares da associada) e tecle Enter ou o botão "
                      "direito. A prévia usa um pilar 20 × 50 de referência.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        col.addWidget(self.botoes)
        self.lado.currentIndexChanged.connect(self._outro_lado)
        self.na_divisa.toggled.connect(self._atualizar)
        self.pela_placa.toggled.connect(self._atualizar)
        self.afastamento.valueChanged.connect(self._atualizar)
        for sinal in (self.tipo.currentIndexChanged, self.lado.currentIndexChanged, self.modo.currentIndexChanged,
                      self.aba.valueChanged, self.b.valueChanged, self.l.valueChanged, self.h1.valueChanged,
                      self.h0.valueChanged, self.folga.valueChanged):
            sinal.connect(self._atualizar)
        self._atualizar()

    def _atualizar(self, *_args) -> None:
        associada = self.tipo.currentData() == "Associada"
        divisa = self.tipo.currentData() == "Divisa" or (associada and self.na_divisa.isChecked())
        por_aba = self.modo.currentData() == "aba"
        self.na_divisa.setVisible(associada)
        for campo, ativo in ((self.lado, divisa), (self.aba, por_aba), (self.b, not por_aba), (self.l, not por_aba)):
            campo.setEnabled(ativo)
        afasta = self._afasta()
        self._form.setRowVisible(self.pela_placa, afasta)
        self._form.setRowVisible(self.afastamento, afasta)
        self.afastamento.setEnabled(not self.pela_placa.isChecked())
        if afasta and self.pela_placa.isChecked():
            self.afastamento.blockSignals(True)
            self.afastamento.setValue(self.da_placa(self.lado.currentData()))
            self.afastamento.blockSignals(False)
        v = self.valores()
        motivo = ""
        try:
            contorno = sp.contorno_local(v["tipo"], self.secoes, v["aba"] if por_aba else None,
                                         None if por_aba else (v["b"], v["l"]), v["lado_divisa"], divisa,
                                         self.afastamento.value() if afasta else 0.0)
        except ValueError as erro:
            contorno, motivo = [], str(erro)
        if not motivo and v["altura_borda"] > v["altura"]:
            motivo = "h0 maior que h1"
        self.previa.mostrar(contorno, self.secoes, motivo, v["lado_divisa"] if divisa else "")
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(not motivo)

    def _outro_lado(self, *_args) -> None:
        """A face rente ao pilar era a do outro lado: neste, a placa volta a decidir."""
        if self.afastamento.value() == 0.0:
            self.pela_placa.setChecked(True)

    def _afasta(self) -> bool:
        """MET.20s e MET.20x: há divisa, e o pilar junto dela é metálico (sob o de concreto, `da_placa` dá zero)."""
        tipo = self.tipo.currentData()
        return self.metalico and (tipo == "Divisa" or tipo == "Associada" and self.na_divisa.isChecked()) and self.da_placa(self.lado.currentData()) > 0

    def valores(self) -> dict:
        """As escolhas da janela (serializáveis), guardadas para o próximo lançamento."""
        # None: o domínio decide (o que a placa pede, sob pilar metálico; zero no resto)
        dado = self._afasta() and not self.pela_placa.isChecked()
        afastamento = self.afastamento.value() if dado else None
        return {"tipo": self.tipo.currentData(), "afastamento": afastamento, "modo": self.modo.currentData(), "aba": self.aba.value(),
                "b": self.b.value(), "l": self.l.value(), "lado_divisa": self.lado.currentData(),
                "divisa": self.tipo.currentData() == "Associada" and self.na_divisa.isChecked(),
                "altura": self.h1.value(), "altura_borda": self.h0.value(), "folga": self.folga.value()}


def montar_sapata(valores: dict, edificio, pavimento_id: str, ids_pilares, nome: str, tipo: str | None = None):
    """Sapata do domínio com as escolhas da janela sob os pilares escolhidos na planta (ValueError com o motivo). A
    corrida sob pilar-parede (`valores["tipo"] == "Corrida"`, da `DialogoCorrida`) segue o pilar escolhido."""
    if (tipo or valores["tipo"]) == "Corrida":
        ids = list(ids_pilares)
        if len(ids) != 1:
            raise ValueError("a corrida sob pilar-parede é de um pilar só")
        return sp.sapata_corrida_sob_pilar(edificio, pavimento_id, ids[0], valores["largura"], valores["altura"], nome,
                                           tensao_admissivel=valores["tensao_admissivel"],
                                           profundidade=valores["profundidade"])
    por_aba = valores.get("modo", "aba") == "aba"
    sapata = sp.sapata_sob_pilares(edificio, pavimento_id, list(ids_pilares), tipo or valores["tipo"],
                                 aba=valores["aba"] if por_aba else None,
                                 dimensoes=None if por_aba else (valores["b"], valores["l"]),
                                 lado_divisa=valores.get("lado_divisa", "Esquerda"), altura=valores["altura"],
                                 altura_borda=valores["altura_borda"], nome=nome,
                                 com_divisa=True if (tipo or valores["tipo"]) == "Divisa" else
                                 (tipo or valores["tipo"]) == "Associada" and bool(valores.get("divisa", False)),
                                 afastamento=valores.get("afastamento"))
    sapata.folga = float(valores.get("folga", sapata.folga))                  # P.6i3b (D-277)
    return sapata


class DialogoCorrida(QDialog):
    """Sapata corrida sob parede (sapatas especiais, fatia 3, 27/11/2026): a parede (largura e carga linear
    característica no topo da sapata, D-622), o solo (σadm e Df) e a altura; a largura B sai da pressão
    (`fundacoes.sapatas.corrida.largura_minima`, mostrada na janela) ou é dada. "Aplicar" passa à planta, que pede os
    pontos do eixo da parede (cada trecho reto vira uma corrida)."""

    def __init__(self, anteriores: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = dict(anteriores or {})
        self.setWindowTitle("Sapata corrida")
        col = QVBoxLayout(self)
        form = QFormLayout()
        self.sob = QComboBox()
        for chave in ("Parede", "Pilar-parede"):
            self.sob.addItem(chave, chave)
        self.sob.setCurrentIndex(max(self.sob.findData(v.get("sob", "Parede")), 0))
        self.sob.setToolTip("Parede: a carga linear entra aqui e o eixo se clica na planta. Pilar-parede: a carga vem "
                            "do pórtico e a corrida segue o pilar escolhido na planta")
        self.bw = _campo(0.05, 1.0, v.get("largura_parede", 0.20), passo=0.01)
        self.bw.setToolTip("Largura da parede (alvenaria) apoiada na corrida")
        self.das_paredes = QCheckBox("Carga das paredes do pavimento de cima")
        self.das_paredes.setChecked(bool(v.get("das_paredes", True)))
        self.das_paredes.setToolTip("A carga linear sai das paredes lançadas nas lajes da planta de cima, sobre o eixo "
                                    "da corrida (Eng. Rodrigo, 27/11/2026); desmarcada, vale a carga informada")
        self.q = CampoGrandeza("forca_por_comprimento", 1.0, 2000.0,
                               v.get("carga_linear", 10 * un.KN_POR_TF), 0.5)
        self.q.setToolTip("Carga característica da parede no topo da sapata, por metro (a parede não é barra do "
                          "pórtico na fundação)")
        self.sigma = CampoGrandeza("pressao", 10.0, 5000.0, v.get("tensao_admissivel", 20 * un.KN_POR_TF), 1.0)
        self.df = _campo(0.20, 10.0, v.get("profundidade", 1.00))
        self.df.setToolTip("Do terreno ao fundo da sapata (reaterro sobre as abas, NBR 6122:2022)")
        self.h = _campo(0.20, 2.0, v.get("altura", 0.40))
        self.calcular_b = QCheckBox("Largura pela tensão admissível")
        self.calcular_b.setChecked(bool(v.get("largura_calculada", True)))
        self.b = _campo(0.10, 10.0, v.get("largura", 1.00))
        self.b.setToolTip("Largura da corrida, transversal à parede")
        self.info = QLabel()
        self.info.setObjectName("textoSecundario")
        self.info.setWordWrap(True)          # 06/12/2026: o texto do resultado não alarga a caixa
        form.addRow("Sob", self.sob)
        form.addRow("Largura da parede", self.bw)
        form.addRow("", self.das_paredes)
        form.addRow("Carga da parede", self.q)
        form.addRow("σadm", self.sigma)
        form.addRow("Df", self.df)
        form.addRow("Altura h", self.h)
        form.addRow("", self.calcular_b)
        form.addRow("Largura B", self.b)
        form.addRow("", self.info)
        col.addLayout(form)
        nota = self.nota = QLabel()
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        col.addWidget(self.botoes)
        for sinal in (self.bw.valueChanged, self.q.valueChanged, self.sigma.valueChanged, self.df.valueChanged,
                      self.h.valueChanged, self.b.valueChanged, self.calcular_b.toggled, self.sob.currentIndexChanged,
                      self.das_paredes.toggled):
            sinal.connect(self._atualizar)
        self._atualizar()

    def _atualizar(self, *_args) -> None:
        v = self.valores()
        pilar = v["sob"] == "Pilar-parede"
        for campo in (self.bw, self.calcular_b, self.das_paredes):
            campo.setEnabled(not pilar)
        self.q.setEnabled(not pilar and not v["das_paredes"])
        self.b.setEnabled(pilar or not v["largura_calculada"])
        self.nota.setText(
            "Ao aplicar, selecione na planta o pilar-parede e tecle Enter ou o botão direito. A largura e a carga vêm "
            "do pilar e do pórtico; o processamento confere a pressão e diz a largura mínima." if pilar else
            "Ao aplicar, clique na planta os pontos do eixo da parede; Enter ou o botão direito concluem, U desfaz o "
            "ponto, Esc sai. Três pontos em esquadro fazem uma corrida contínua em L; os demais, um trecho reto cada.")
        if pilar:
            self.info.setText("B dada (a carga vem do pórtico)")
            self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
            return
        if v["das_paredes"] and v["largura_calculada"]:
            self.info.setText("B pela carga das paredes de cima, no lançamento")
            self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
            return
        try:
            B = sp.sapata_corrida((0.0, 0.0), (1.0, 0.0), v["largura_parede"], v["carga_linear"], v["altura"],
                                  largura=None if v["largura_calculada"] else v["largura"],
                                  tensao_admissivel=v["tensao_admissivel"], profundidade=v["profundidade"])
            xs = [x for x, _y in B.contorno]
            self.info.setText(f"B = {_m(max(xs) - min(xs))} m")
            ok = True
        except ValueError as erro:
            self.info.setText(str(erro))
            ok = False
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)

    def valores(self) -> dict:
        return {"sob": self.sob.currentData(), "das_paredes": self.das_paredes.isChecked(),
                "largura_parede": self.bw.value(), "carga_linear": self.q.interna(),
                "tensao_admissivel": self.sigma.interna(), "profundidade": self.df.value(), "altura": self.h.value(),
                "largura_calculada": self.calcular_b.isChecked(), "largura": self.b.value()}


# a montagem das corridas foi para o domínio (M.2m, 28/11/2026: a IA lança pela mesma função); o nome fica aqui
from estructo.modelo.sapatas import montar_corridas  # noqa: E402,F401


class DialogoVigaAlavanca(QDialog):
    """Seção da viga alavanca antes de escolher a sapata de divisa e o equilíbrio na planta."""

    def __init__(self, anteriores: dict | None = None, parent: QWidget | None = None, editar: str = "") -> None:
        super().__init__(parent)
        v = dict(anteriores or {})
        self.setWindowTitle(f"Viga alavanca {editar}" if editar else "Viga alavanca")
        col = QVBoxLayout(self)
        form = QFormLayout()
        self.b = _campo(0.10, 2.0, v.get("b", 0.25))
        self.h = _campo(0.20, 5.0, v.get("h", 0.60))
        form.addRow("Largura b", self.b)
        form.addRow("Altura h", self.h)
        col.addLayout(form)
        nota = QLabel("Ao aplicar, a seção da viga alavanca muda (Ctrl+Z desfaz)." if editar else
                      "Ao aplicar, selecione na planta a sapata de divisa e o equilíbrio (outra sapata ou um pilar) e "
                      "tecle Enter ou o botão direito.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Aplicar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def valores(self) -> dict:
        return {"b": self.b.value(), "h": self.h.value()}
