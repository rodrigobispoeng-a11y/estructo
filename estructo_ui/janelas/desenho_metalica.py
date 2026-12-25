"""As janelas do editor de desenho das peças metálicas (MET.30): símbolo de solda, texto com moldura, cota e, da MET.30b, corte e vista tirados do
modelo. Só leem e devolvem valores."""
from __future__ import annotations

import math
import re

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from estructo.desenho import simbolos_metalica as sm
from estructo.desenho.fonte_romans import largura_do_texto, tracos_do_texto
from estructo.modelo.elementos import DesenhoPlanta
from estructo_ui.tema import CORES

ALTURA_MM = 2.0
CAMPOS_NA_JANELA = (("prefixo", "Medida de", "a: garganta; z: perna; s: penetração. Em branco, só o número"),
                    ("tamanho", "Tamanho (mm)", "Perna do filete ou profundidade do chanfro"),
                    ("garganta", "Garganta efetiva (mm)", "Sai entre parênteses, ao lado do tamanho"),
                    ("raiz", "Abertura da raiz (mm)", "Dentro do símbolo do chanfro"),
                    ("angulo", "Ângulo do chanfro", "Em graus"),
                    ("face", "Face da solda", "O traço sobre o símbolo: plana, convexa ou côncava"),
                    ("acabamento", "Acabamento", "C rebarbar, G esmerilhar, H martelar, M usinar, R laminar, U qualquer"),
                    ("comprimento", "Comprimento (mm)", "De cada cordão"),
                    ("passo", "Passo (mm)", "Entre os centros dos cordões da solda intermitente"))
OPCOES = {"prefixo": sm.PREFIXOS, "face": sm.FACES, "acabamento": sm.ACABAMENTOS}
SO_DE_CHANFRO = ("raiz", "angulo", "garganta")


class AmostraDoSimbolo(QWidget):
    """O símbolo como sai no papel, ampliado, da mesma função que desenha na tela e no DXF."""

    def __init__(self, altura: int = 150) -> None:
        super().__init__()
        self.setObjectName("amostraDoSimbolo")
        self.setMinimumSize(420, altura)
        self.desenho: DesenhoPlanta | None = None

    def mostrar(self, d: DesenhoPlanta | None) -> None:
        self.desenho = d
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#FFFFFF"))
        p.setPen(QPen(QColor(CORES.borda), 1.0))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if self.desenho is None:
            return
        partes = sm.partes(self.desenho, 1.0)                 # 1 mm de papel = 1 unidade
        tracos = [list(q) for q in partes.linhas]
        for t, (x, y), h, alinhar, a in partes.textos:
            u0 = {"centro": -0.5, "direita": -1.0}.get(alinhar, 0.0) * largura_do_texto(t, h)
            c, s = math.cos(a), math.sin(a)
            for poli in tracos_do_texto(t, h)[0]:
                tracos.append([(x + c * (u + u0) - s * v, y + s * (u + u0) + c * v) for u, v in poli])
        pts = [q for x in (*tracos, *partes.cheios) for q in x] + [(c[0] + k * r, c[1] + k * r) for c, r in partes.circulos for k in (-1, 1)]
        if not pts:
            return
        x0, x1, y0, y1 = min(q[0] for q in pts), max(q[0] for q in pts), min(q[1] for q in pts), max(q[1] for q in pts)
        k = min((self.width() - 40) / max(x1 - x0, 1.0), (self.height() - 30) / max(y1 - y0, 1.0), 9.0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

        def na_tela(q) -> QPointF:
            return QPointF(self.width() / 2 + (q[0] - cx) * k, self.height() / 2 - (q[1] - cy) * k)
        preto = QColor("#1E2633")
        p.setPen(QPen(preto, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for q in tracos:
            caminho = QPainterPath(na_tela(q[0]))
            for z in q[1:]:
                caminho.lineTo(na_tela(z))
            p.drawPath(caminho)
        for c, r in partes.circulos:
            o = na_tela(c)
            p.drawEllipse(QRectF(o.x() - r * k, o.y() - r * k, 2 * r * k, 2 * r * k))
        p.setBrush(preto)
        for q in partes.cheios:
            p.drawPolygon(QPolygonF([na_tela(z) for z in q]))


class _LadoDaSolda(QGroupBox):
    """Os campos de um lado da linha de referência."""

    def __init__(self, titulo: str, nome: str, q: dict, mudou) -> None:
        super().__init__(titulo)
        self.setObjectName(nome)
        form = QFormLayout(self)
        self.tipo = QComboBox()
        self.tipo.setObjectName(nome + "Tipo")
        self.tipo.addItems(sm.TIPOS_SOLDA)
        self.tipo.setCurrentText(q["tipo"])
        form.addRow("Solda", self.tipo)
        self.campos: dict[str, QWidget] = {}
        for campo, rotulo, dica in CAMPOS_NA_JANELA:
            if campo in OPCOES:
                w = QComboBox()
                for x in OPCOES[campo]:
                    w.addItem(x or "—", x)
                w.setCurrentIndex(w.findData(q[campo]))
                w.currentIndexChanged.connect(lambda _k: mudou())
            else:
                w = QLineEdit(q[campo])
                w.textChanged.connect(lambda _t: mudou())
            w.setObjectName(nome + campo.capitalize())
            w.setToolTip(dica)
            form.addRow(rotulo, w)
            self.campos[campo] = w
        self.tipo.currentTextChanged.connect(lambda _t: (self._ligar(), mudou()))
        self._ligar()

    def _ligar(self) -> None:
        tipo = self.tipo.currentText()
        for campo, w in self.campos.items():
            w.setEnabled(tipo != sm.TIPOS_SOLDA[0] and (campo not in SO_DE_CHANFRO or tipo != "Filete"))

    def valores(self) -> dict:
        tipo = self.tipo.currentText()
        if tipo == sm.TIPOS_SOLDA[0]:
            return sm.lado()
        return sm.lado(tipo, **{c: "" if not w.isEnabled() else w.currentData() if isinstance(w, QComboBox) else w.text().strip() for c, w in self.campos.items()})


class _Janela(QDialog):
    def _botoes(self, coluna: QVBoxLayout, ok: str) -> None:
        self.aviso = QLabel("")
        self.aviso.setObjectName("avisoDaJanela")
        self.aviso.setWordWrap(True)
        coluna.addWidget(self.aviso)
        b = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botao_ok = b.button(QDialogButtonBox.StandardButton.Ok)
        self.botao_ok.setText(ok)
        b.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        coluna.addWidget(b)

    def _avisar(self, erros: list[str]) -> None:
        self.aviso.setText(erros[0][0].upper() + erros[0][1:] if erros else "")
        self.botao_ok.setEnabled(not erros)

    def _caixa_da_altura(self, valor: float) -> QDoubleSpinBox:
        w = QDoubleSpinBox()
        w.setObjectName("alturaDoTexto")
        w.setRange(1.0, 20.0)
        w.setDecimals(1)
        w.setSingleStep(0.5)
        w.setSuffix(" mm")
        w.setValue(valor)
        return w


class JanelaSolda(_Janela):
    """A especificação do símbolo de solda, com o desenho dele se refazendo a cada campo."""

    def __init__(self, espec: dict | None = None, altura: float = ALTURA_MM, parent=None, inserir: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("janelaSolda")
        self.setWindowTitle("Símbolo de solda")
        e = sm.completar(espec or sm.solda(sm.lado("Filete", tamanho="6")))
        coluna = QVBoxLayout(self)
        self.amostra = AmostraDoSimbolo()
        coluna.addWidget(self.amostra)
        lados = QHBoxLayout()
        self.abaixo = _LadoDaSolda("Lado da seta (embaixo da linha)", "soldaSeta", e["abaixo"], self._mudou)
        self.acima = _LadoDaSolda("Outro lado (em cima da linha)", "soldaOutro", e["acima"], self._mudou)
        lados.addWidget(self.abaixo)
        lados.addWidget(self.acima)
        coluna.addLayout(lados)
        linha = QHBoxLayout()
        self.marcas: dict[str, QCheckBox] = {}
        for campo, rotulo in (("contorno", "Em todo o contorno"), ("obra", "Solda de obra"), ("alternada", "Intermitente alternada")):
            c = QCheckBox(rotulo)
            c.setObjectName("solda" + campo.capitalize())
            c.setChecked(bool(e[campo]))
            c.toggled.connect(lambda _v: self._mudou())
            linha.addWidget(c)
            self.marcas[campo] = c
        linha.addStretch(1)
        self.botao_iguais = QPushButton("Copiar para o outro lado")
        self.botao_iguais.setObjectName("soldaCopiarLado")
        self.botao_iguais.clicked.connect(self.copiar_lado)
        linha.addWidget(self.botao_iguais)
        coluna.addLayout(linha)
        form = QFormLayout()
        self.cauda = QLineEdit(e["cauda"].replace("\n", " / "))
        self.cauda.setObjectName("soldaCauda")
        self.cauda.setPlaceholderText("Referência na cauda: eletrodo, processo ou nota. « / » separa as linhas")
        self.cauda.textChanged.connect(lambda _t: self._mudou())
        form.addRow("Referência", self.cauda)
        self.altura = self._caixa_da_altura(altura)
        form.addRow("Altura do texto", self.altura)
        coluna.addLayout(form)
        self._botoes(coluna, "Inserir" if inserir else "Aplicar")
        self._mudou()

    def copiar_lado(self) -> None:
        q = self.abaixo.valores()
        self.acima.tipo.setCurrentText(q["tipo"])
        for campo, w in self.acima.campos.items():
            if isinstance(w, QComboBox):
                w.setCurrentIndex(w.findData(q[campo]))
            else:
                w.setText(q[campo])

    def valores(self) -> dict:
        cauda = "\n".join(x.strip() for x in self.cauda.text().split(" / ") if x.strip())
        return sm.solda(self.abaixo.valores(), self.acima.valores(), cauda=cauda, **{c: w.isChecked() for c, w in self.marcas.items()})

    def _mudou(self) -> None:
        if not hasattr(self, "botao_ok"):
            return
        e = self.valores()
        erros = sm.erros_da_solda(e)
        self._avisar(erros)
        self.amostra.mostrar(None if erros else DesenhoPlanta(tipo="Solda", pontos=[(0.0, 0.0), (7.0, 9.0)], conteudo=e, altura_texto=ALTURA_MM))


class JanelaTexto(_Janela):
    """O texto de uma marca, nota ou nível, com a moldura e a altura. `campos`: botões que põem um dado da peça, como `<marca>`."""

    def __init__(self, titulo: str, texto: str = "", moldura: str = sm.MOLDURAS[0], altura: float = ALTURA_MM, campos=(), parent=None, inserir: bool = True,
                 com_moldura: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("janelaTextoMetalica")
        self.setWindowTitle(titulo)
        self.resize(460, 360)
        coluna = QVBoxLayout(self)
        self.amostra = AmostraDoSimbolo(110)
        coluna.addWidget(self.amostra)
        self.texto = QPlainTextEdit(texto)
        self.texto.setObjectName("textoDaMarca")
        self.texto.setMaximumHeight(90)
        self.texto.setTabChangesFocus(True)
        coluna.addWidget(self.texto)
        if campos:
            grade = QGridLayout()
            grade.addWidget(QLabel("Dados da peça:"), 0, 0)
            for k, (rotulo, campo) in enumerate(campos):
                b = QPushButton(rotulo)
                b.setAutoDefault(False)
                b.clicked.connect(lambda _v=False, campo=campo: self.texto.insertPlainText(campo))
                grade.addWidget(b, k // 3, 1 + k % 3)
            coluna.addLayout(grade)
        form = QFormLayout()
        self.moldura = QComboBox()
        self.moldura.setObjectName("molduraDaMarca")
        self.moldura.addItems(sm.MOLDURAS)
        self.moldura.setCurrentText(moldura)
        self.altura = self._caixa_da_altura(altura)
        if com_moldura:
            form.addRow("Moldura", self.moldura)
        form.addRow("Altura do texto", self.altura)
        coluna.addLayout(form)
        self._botoes(coluna, "Inserir" if inserir else "Aplicar")
        self.texto.textChanged.connect(self._mudou)
        self.moldura.currentTextChanged.connect(lambda _t: self._mudou())
        self._mudou()
        self.texto.setFocus()

    def valores(self) -> dict:
        return {"texto": self.texto.toPlainText().strip(), "moldura": self.moldura.currentText(), "altura": self.altura.value()}

    def _mudou(self) -> None:
        v = self.valores()
        vazio = not v["texto"]
        self._avisar(["escreva o texto"] if vazio else [])
        self.amostra.mostrar(None if vazio else DesenhoPlanta(tipo="Marca", pontos=[(0.0, 0.0)], texto=v["texto"], altura_texto=ALTURA_MM,
                                                              conteudo={"moldura": v["moldura"]}))


class JanelaCota(_Janela):
    """O texto de uma cota no lugar da medida, e a altura."""

    def __init__(self, medida: str, texto: str = "", altura: float = ALTURA_MM, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaCotaMetalica")
        self.setWindowTitle("Cota")
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Medida na peça", QLabel(f"{medida} mm" if medida.replace(",", "").isdigit() else medida))
        self.texto = QLineEdit(texto)
        self.texto.setObjectName("textoDaCota")
        self.texto.setPlaceholderText("Em branco, sai a medida. <> é a medida: 4x<>")
        form.addRow("Texto", self.texto)
        self.altura = self._caixa_da_altura(altura)
        form.addRow("Altura do texto", self.altura)
        coluna.addLayout(form)
        self._botoes(coluna, "Aplicar")

    def valores(self) -> dict:
        return {"texto": self.texto.text().strip(), "altura": self.altura.value()}


# --- vistas do modelo (MET.30b) ---------------------------------------------------------------------------------------------
class AmostraDaVista(QWidget):
    """Os traços da vista como ela vai sair, enquadrados."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("amostraDaVista")
        self.setMinimumSize(480, 260)
        self.tracos: list = []                                # (primitiva, encoberta)

    def mostrar(self, tracos) -> None:
        self.tracos = list(tracos)
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        from estructo_ui.desenho2d.documento_vista import caminho_da_primitiva
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#FFFFFF"))
        p.setPen(QPen(QColor(CORES.borda), 1.0))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        caminhos = [(caminho_da_primitiva(q), oculta) for q, oculta in self.tracos]
        caixa = QRectF()
        for c, _oculta in caminhos:
            caixa = caixa.united(c.boundingRect().adjusted(0.0, 0.0, 1e-9, 1e-9))       # a linha reta tem caixa sem largura
        if caixa.isEmpty():
            return
        k = min((self.width() - 30) / caixa.width(), (self.height() - 30) / caixa.height())
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(k, -k)
        p.translate(-caixa.center().x(), -caixa.center().y())
        for c, oculta in sorted(caminhos, key=lambda x: not x[1]):
            caneta = QPen(QColor("#8A93A3" if oculta else "#1E2633"), 0.9 if oculta else 1.3)
            caneta.setCosmetic(True)
            p.setPen(caneta)
            p.drawPath(c)


class _JanelaDoModelo(_Janela):
    def _campos_da_vista(self, coluna: QVBoxLayout, escala: int | None, cotas: bool, ocultas: bool) -> QFormLayout:
        from estructo.aplicacoes.metalica_vistas_da_peca import ESCALAS
        form = QFormLayout()
        self.escala = None
        if escala is not None:
            self.escala = QComboBox()
            self.escala.setObjectName("escalaDaVista")
            for e in sorted({*ESCALAS, int(escala)}):
                self.escala.addItem(f"1:{e}", e)
            self.escala.setCurrentIndex(self.escala.findData(int(escala)))
            form.addRow("Escala", self.escala)
        coluna.addLayout(form)
        self.cotas = QCheckBox("Com as cotas e as marcas das peças")
        self.cotas.setObjectName("cotasDaVista")
        self.cotas.setChecked(cotas)
        self.ocultas = QCheckBox("Com as linhas encobertas, tracejadas")
        self.ocultas.setObjectName("ocultasDaVista")
        self.ocultas.setChecked(ocultas)
        coluna.addWidget(self.cotas)
        coluna.addWidget(self.ocultas)
        return form

    def valores(self) -> dict:
        return {**({"escala": self.escala.currentData()} if self.escala is not None else {}), "cotas": self.cotas.isChecked(), "ocultas": self.ocultas.isChecked()}


class JanelaCorte(_JanelaDoModelo):
    """Como sai o corte: até onde ele vê e o que mostra. A escala é a do desenho, como nos outros cortes. A linha se marca depois, no desenho."""
    ATE_ONDE = (("Até o fundo da caixa de escopo", "clique"), ("Toda a peça depois do corte", "tudo"), ("Até a distância:", "distancia"))

    def __init__(self, letra: str, cotas: bool = True, ocultas: bool = True, ate: str = "clique", distancia: float = 100.0, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaCorte")
        self.setWindowTitle(f"Corte {letra}-{letra}")
        coluna = QVBoxLayout(self)
        dica = QLabel("Depois de OK, clique no começo e no fim da linha de corte, no fundo da caixa de escopo (o lado e a profundidade da vista) e no lugar do corte. "
                      "Ele sai na escala do desenho, como os outros cortes; para outra escala, clique nele com o botão direito, em «Propriedades da vista».")
        dica.setWordWrap(True)
        coluna.addWidget(dica)
        form = self._campos_da_vista(coluna, None, cotas, ocultas)
        self.ate = QComboBox()
        self.ate.setObjectName("ateOndeVe")
        for rotulo, valor in self.ATE_ONDE:
            self.ate.addItem(rotulo, valor)
        self.ate.setCurrentIndex(self.ate.findData(ate))
        self.distancia = QDoubleSpinBox()
        self.distancia.setObjectName("distanciaDoCorte")
        self.distancia.setRange(1.0, 100000.0)
        self.distancia.setDecimals(0)
        self.distancia.setSuffix(" mm")
        self.distancia.setValue(distancia)
        self.ate.currentIndexChanged.connect(lambda _k: self._ligar())
        form.addRow("O corte mostra", self.ate)
        form.addRow("Distância", self.distancia)
        self._botoes(coluna, "OK")
        self._ligar()

    def _ligar(self) -> None:
        self.distancia.setEnabled(self.ate.currentData() == "distancia")

    def valores(self) -> dict:
        return super().valores() | {"ate": self.ate.currentData(), "distancia": self.distancia.value()}


class JanelaPropriedadesDaVista(_JanelaDoModelo):
    """O título, a escala e, na vista criada no editor, o que ela mostra (MET.30d). `p`: `metalica_propriedades.Propriedades`."""
    ATE_ONDE = (("Toda a peça depois do corte", False), ("Até a distância:", True))

    def __init__(self, p, nome: str, escala_do_desenho: int, parent=None) -> None:
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        from estructo.desenho.cotas_metalica import escrever
        super().__init__(parent)
        self.setObjectName("janelaPropriedadesDaVista")
        self.setWindowTitle(f"Propriedades: {nome}")
        self._p, self._escrever = p, escrever
        coluna = QVBoxLayout(self)
        form = self._campos_da_vista(coluna, None, p.cotas, p.ocultas)
        self.titulo = QLineEdit(p.titulo)
        self.titulo.setObjectName("tituloDaVista")
        self.titulo.setPlaceholderText("sem título")
        form.addRow("Título", self.titulo)
        self.escala = QComboBox()
        self.escala.setObjectName("escalaDaVista")
        self.escala.setEditable(True)
        self.escala.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        for e in sorted({*vp.ESCALAS, escala_do_desenho, p.escala}):
            self.escala.addItem(f"1:{escrever(e)}" + (" (a do desenho)" if e == escala_do_desenho else ""), e)
        self.escala.setCurrentIndex(self.escala.findData(p.escala))
        self._como_estava = self.escala.currentText()
        form.addRow("Escala", self.escala)
        if p.vinculadas:                                     # MET.30f
            junto = QLabel("Vale também para a outra vista da peça" if p.vinculadas == 1 else "Vale também para as outras vistas da peça")
            junto.setObjectName("vistasVinculadas")
            form.addRow("", junto)
        self.mostrar_escala = QCheckBox("Escrever a escala embaixo do título")
        self.mostrar_escala.setObjectName("mostrarEscala")
        self.mostrar_escala.setChecked(p.escala_escrita)
        coluna.insertWidget(1, self.mostrar_escala)
        plana = p.criada and p.tipo in (vp.CORTE, vp.VISTA)
        self.cotas.setVisible(plana)
        self.ocultas.setVisible(plana)
        self.ate = self.distancia = None
        if p.criada and p.tipo == vp.CORTE:
            self.ate = QComboBox()
            self.ate.setObjectName("ateOndeVe")
            for rotulo, valor in self.ATE_ONDE:
                self.ate.addItem(rotulo, valor)
            self.ate.setCurrentIndex(int(p.ve > 0))
            self.distancia = QDoubleSpinBox()
            self.distancia.setObjectName("distanciaDoCorte")
            self.distancia.setRange(1.0, 100000.0)
            self.distancia.setDecimals(1)
            self.distancia.setSuffix(" mm")
            self.distancia.setValue(p.ve or 100.0)
            self.distancia.setEnabled(p.ve > 0)
            self.ate.currentIndexChanged.connect(lambda k: self.distancia.setEnabled(k == 1))
            form.addRow("O corte mostra", self.ate)
            form.addRow("Distância", self.distancia)
        self.vao = self.quanto = self.mostrada = None
        if p.vao is not None:
            form.addRow(self._da_interrupcao())
        self._botoes(coluna, "OK")
        self._do_desenho = escala_do_desenho
        self.escala.currentTextChanged.connect(lambda _t: self._mudou())

    def _da_interrupcao(self) -> QGroupBox:
        from estructo.aplicacoes import metalica_propriedades as mp
        from estructo.aplicacoes.metalica_conjuntos import INTEIRA
        caixa = QGroupBox("Interrupção da peça (em todas as vistas)")
        form = QFormLayout(caixa)

        def campo(nome: str, menor: float, maior: float, valor: float, dica: str, casas: int, medida: str) -> QDoubleSpinBox:
            w = QDoubleSpinBox()
            w.setObjectName(nome)
            w.setRange(menor, maior)
            w.setDecimals(casas)
            w.setSuffix(medida)
            w.setValue(valor)
            w.setToolTip(dica)
            return w
        self.vao = campo("larguraDaInterrupcao", mp.VAO_MIN, mp.VAO_MAX, self._p.vao, "Distância entre as duas linhas de interrupção", 1, " mm no papel")
        self.quanto = QComboBox()
        self.quanto.setObjectName("quantoDaPeca")
        for rotulo, valor in (("Automático", 0.0), ("Comprimento escolhido", 1.0), ("Peça inteira", INTEIRA)):
            self.quanto.addItem(rotulo, valor)
        self.quanto.setCurrentIndex(2 if self._p.mostrada == INTEIRA else int(self._p.mostrada > 0))
        de = round(self._p.comprimento)
        self.mostrada = campo("comprimentoMostrado", 1.0, max(de, 1), self._p.mostrada if self._p.mostrada > 0 else self._p.aparece,
                              "Quanto da peça se vê, somando os trechos; chapas, furos e recortes aparecem sempre", 0, f" mm de {de}")
        self.mostrada.setSingleStep(100.0)

        def escolheu(_k=0) -> None:
            self.mostrada.setEnabled(self.quanto.currentIndex() == 1)
            self.vao.setEnabled(self.quanto.currentIndex() != 2)
        self.quanto.currentIndexChanged.connect(escolheu)
        escolheu()
        form.addRow("Mostrar da peça", self.quanto)
        form.addRow("Comprimento mostrado", self.mostrada)
        form.addRow("Largura da interrupção", self.vao)
        return caixa

    def _escala(self) -> float | None:
        """O número escrito: «1:7,5» ou «7,5»."""
        if self.escala.currentText() == self._como_estava:   # sem arredondar a que não se mexeu
            return float(self._p.escala)
        texto = self.escala.currentText().split("(")[0].strip().removeprefix("1:").strip()
        if "," in texto or re.fullmatch(r"\d{1,3}(\.\d{3})+", texto):                                # o ponto separa os milhares
            texto = texto.replace(".", "").replace(",", ".")
        try:
            return round(float(texto), 1)                    # como o desenho a escreve
        except ValueError:
            return None

    def _mudou(self) -> None:
        from estructo.desenho import documento as dd
        e = self._escala()
        valida = e is not None and dd.ESCALA_MIN <= e <= dd.ESCALA_MAX
        self._avisar([] if valida else [f"Escreva a escala de 1:{dd.ESCALA_MIN} a 1:{dd.ESCALA_MAX}"])
        if valida:                                           # fora da escala do desenho, a vista diz a dela
            self.mostrar_escala.setChecked(self._p.escala_escrita if abs(e - self._p.escala) < 1e-9 else abs(e - self._do_desenho) > 1e-9)

    def valores(self) -> dict:
        r = {"titulo": self.titulo.text().strip(), "escala": self._escala(), "escala_escrita": self.mostrar_escala.isChecked()}
        if not self.cotas.isHidden():
            r |= {"cotas": self.cotas.isChecked(), "ocultas": self.ocultas.isChecked()}
        if self.ate is not None:
            r["ve"] = self.distancia.value() if self.ate.currentData() else 0.0
        if self.vao is not None:
            escolhido = self._p.mostrada if self.mostrada.value() == round(self._p.mostrada) else self.mostrada.value()
            r |= {"vao": self.vao.value(), "mostrada": escolhido if self.quanto.currentIndex() == 1 else self.quanto.currentData()}
        return r


class JanelaVista(_JanelaDoModelo):
    """De que lado a peça é vista, com a prévia. `desenhar(olhar, escala, cotas, ocultas)` devolve os traços ou levanta a recusa;
    `sugerir(olhar)`, a escala que entra ao trocar de vista, até se escolher outra."""

    def __init__(self, olhares, perspectivas, desenhar, sugerir, olhar: str = "", escala: int = 10, cotas: bool = True, ocultas: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaVistaDaPeca")
        self.setWindowTitle("Criar vista")
        self._desenhar = desenhar
        self._planas = set(olhares)
        coluna = QVBoxLayout(self)
        self.amostra = AmostraDaVista()
        coluna.addWidget(self.amostra, 1)
        form = self._campos_da_vista(coluna, escala, cotas, ocultas)
        self.olhar = QComboBox()
        self.olhar.setObjectName("olharDaVista")
        for n in olhares:
            self.olhar.addItem(n, n)
        self.olhar.insertSeparator(self.olhar.count())
        for n in perspectivas:
            self.olhar.addItem(n, n)
        self.olhar.setCurrentIndex(max(0, self.olhar.findData(olhar)))
        form.insertRow(0, "Vista", self.olhar)
        self._botoes(coluna, "Inserir")
        self._sugerir, self._escolhida = sugerir, False
        self.escala.activated.connect(lambda _k: setattr(self, "_escolhida", True))
        self.olhar.currentIndexChanged.connect(lambda _k: self._trocou())
        self.ocultas.toggled.connect(lambda _v: self._mudou())
        self.escala.currentIndexChanged.connect(lambda _k: self._mudou())
        self._mudou()

    def _trocou(self) -> None:
        if not self._escolhida and self.olhar.currentData():
            self.escala.setCurrentIndex(self.escala.findData(self._sugerir(self.olhar.currentData())))
        self._mudou()

    def _mudou(self) -> None:
        from estructo.desenho.comandos_documento import ComandoRecusado
        plana = self.olhar.currentData() in self._planas
        for w in (self.cotas, self.ocultas):
            w.setEnabled(plana)
        v = self.valores()
        try:
            self.amostra.mostrar(self._desenhar(v["olhar"], v["escala"], False, v["ocultas"]))
        except ComandoRecusado as recusa:
            self.amostra.mostrar(())
            self._avisar([str(recusa)])
        else:
            self._avisar([])

    def valores(self) -> dict:
        return {"olhar": self.olhar.currentData()} | super().valores()
