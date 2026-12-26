"""Transformação global (J.19c, pedido do Eng. Rodrigo de 11/11/2026 20h52, decisão das 20h58): a origem
compartilhada do projeto, que a importação e a exportação de IFC/DXF usam para cair na origem da arquitetura.

De fábrica é zero: a referência entra na origem dela e o modelo é lançado por cima (o fluxo do TQS). Para os casos raros
(arquitetura deslocada ou girada), o "Ponto conhecido": clicar um ponto na planta e digitar as coordenadas dele na
arquitetura; a rotação é digitada aqui."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from estructo import unidades as un
from estructo.geometria.coordenadas import Referencial, por_ponto
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

PEDIR_PONTO = 2           # resultado do diálogo: o usuário quer clicar o ponto conhecido na planta
MOVER_MODELO = 3          # J.19d: o usuário quer mover/girar o modelo inteiro


class JanelaTransformacaoGlobal(QDialog):
    """Sem `ponto`: X e Y da origem (onde fica o 0,0 interno no sistema compartilhado) e a rotação. Com `ponto` (o
    ponto conhecido, interno): X e Y desse ponto no sistema compartilhado e a rotação; a origem sai de `por_ponto`."""

    def __init__(self, referencial: Referencial, ponto=None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaTransformacaoGlobal")
        self.setWindowTitle("Transformação global" if ponto is None else "Transformação global — ponto conhecido")
        self.ponto = None if ponto is None else (float(ponto[0]), float(ponto[1]))
        coluna = QVBoxLayout(self)
        if self.ponto is None:
            texto = ("<b>Origem compartilhada</b>: onde fica o 0,0 do modelo no sistema da arquitetura. É a que vale "
                     "para importar e exportar IFC e DXF. Zero = o modelo na mesma origem da referência.")
            alvo = (referencial.x0, referencial.y0)
        else:
            unidade = un.unidade_de_apresentacao("coordenada")
            f = lambda v: un.formatar_numero(un.de_interna(v, "coordenada", unidade), 1)   # noqa: E731
            texto = (f"Ponto clicado no modelo: X = {f(self.ponto[0])}  Y = {f(self.ponto[1])} {unidade}. "
                     "Digite as coordenadas dele na arquitetura.")
            alvo = referencial.compartilhada(self.ponto)
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        coluna.addWidget(rotulo)
        form = QFormLayout()
        self.x = CampoNumerico("coordenada", alvo[0], casas=1)
        self.y = CampoNumerico("coordenada", alvo[1], casas=1)
        self.rotacao = CampoNumerico("angulo", referencial.rotacao, minimo=-6.2832, maximo=6.2832, casas=3)
        form.addRow("X" if self.ponto is None else "X na arquitetura", self.x)
        form.addRow("Y" if self.ponto is None else "Y na arquitetura", self.y)
        form.addRow("Rotação do X do modelo (anti-horário)", self.rotacao)
        coluna.addLayout(form)
        linha = QHBoxLayout()
        self.botao_ponto = QPushButton("Ponto conhecido…")
        self.botao_ponto.setToolTip("Clique um ponto na planta (ex.: o cruzamento dos eixos A e 1) e digite as "
                                    "coordenadas dele na arquitetura")
        self.botao_ponto.clicked.connect(lambda: self.done(PEDIR_PONTO))
        self.botao_zerar = QPushButton("Zerar")
        self.botao_zerar.setToolTip("Origem compartilhada igual à do modelo")
        self.botao_zerar.clicked.connect(self.zerar)
        self.botao_mover = QPushButton("Mover/girar o modelo…")
        self.botao_mover.setToolTip("Leva o modelo inteiro (todas as plantas) para outro lugar, por deslocamento e "
                                    "rotação; a origem compartilhada não muda")
        self.botao_mover.clicked.connect(lambda: self.done(MOVER_MODELO))
        if self.ponto is None:
            linha.addWidget(self.botao_ponto)
            linha.addWidget(self.botao_zerar)
            linha.addWidget(self.botao_mover)
        linha.addStretch(1)
        coluna.addLayout(linha)
        nota = QLabel("O nível (Z) não entra aqui: é o nível absoluto de cada pavimento, no editor do edifício.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        for campo in (self.x, self.y, self.rotacao):
            campo.validadeAlterada.connect(lambda *_: self._atualizar())
        self._atualizar()

    def zerar(self) -> None:
        for campo in (self.x, self.y, self.rotacao):
            campo.definir_valor(0.0)
        self._atualizar()

    def _atualizar(self) -> None:
        ok = all(c.valido() and isinstance(c.valor(), float) for c in (self.x, self.y, self.rotacao))
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else "Valor inválido")

    def referencial(self) -> Referencial:
        x, y, r = float(self.x.valor()), float(self.y.valor()), float(self.rotacao.valor())
        if self.ponto is None:
            return Referencial(x, y, r)
        return por_ponto(self.ponto, (x, y), r)


class JanelaMoverModelo(QDialog):
    """J.19d: deslocamento e rotação do modelo inteiro (gira em volta do centro e depois anda)."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaMoverModelo")
        self.setWindowTitle("Mover/girar o modelo")
        coluna = QVBoxLayout(self)
        rotulo = QLabel("Todo o modelo (pilares, eixos, elementos, anotações e cortes de todas as plantas) gira em volta "
                        "do centro e depois anda o deslocamento. Uma ação só no desfazer.")
        rotulo.setWordWrap(True)
        coluna.addWidget(rotulo)
        form = QFormLayout()
        self.dx = CampoNumerico("coordenada", 0.0, casas=1)
        self.dy = CampoNumerico("coordenada", 0.0, casas=1)
        self.angulo = CampoNumerico("angulo", 0.0, minimo=-6.2832, maximo=6.2832, casas=3)
        self.cx = CampoNumerico("coordenada", 0.0, casas=1)
        self.cy = CampoNumerico("coordenada", 0.0, casas=1)
        form.addRow("Deslocamento X", self.dx)
        form.addRow("Deslocamento Y", self.dy)
        form.addRow("Rotação (anti-horário)", self.angulo)
        form.addRow("Centro da rotação X", self.cx)
        form.addRow("Centro da rotação Y", self.cy)
        coluna.addLayout(form)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Aplicar")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        for campo in (self.dx, self.dy, self.angulo, self.cx, self.cy):
            campo.validadeAlterada.connect(lambda *_: self._atualizar())
            campo.valorAlterado.connect(lambda *_: self._atualizar())
        self._atualizar()

    def valores(self) -> tuple[float, float, float, tuple[float, float]] | None:
        v = [c.valor() for c in (self.dx, self.dy, self.angulo, self.cx, self.cy)]
        if not all(isinstance(x, float) for x in v):
            return None
        return v[0], v[1], v[2], (v[3], v[4])

    def _atualizar(self) -> None:
        v = self.valores()
        ok = v is not None and (abs(v[0]) > 1e-9 or abs(v[1]) > 1e-9 or abs(v[2]) > 1e-12)
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else "Digite o deslocamento ou a rotação")
