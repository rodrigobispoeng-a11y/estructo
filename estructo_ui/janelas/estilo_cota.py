"""Estilo de cota (pedido do Eng. Rodrigo, 11/11/2026 00h31; modelo: a janela de estilo de cota dos CADs).

Três abas: Símbolos e linhas (símbolo da ponta, tamanho, afastamentos e espessura), Texto (altura, fonte, negrito,
itálico, cor do texto e das linhas, afastamento da linha) e Unidades (unidade, precisão linear e angular, símbolo do
comprimento de arco). Medidas em mm de papel: texto e símbolos seguem a escala da vista. A amostra ao lado redesenha
a cada mudança com a mesma geometria da planta (`estructo.desenho.cotas`). Fica no projeto, em `estilo_planta`, pela
pilha das configurações.
"""
from __future__ import annotations

import copy
import dataclasses
import math

from PySide6.QtCore import QLocale, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from estructo.desenho import cotas as ct
from estructo.estilo_planta import FAIXAS, FAIXAS_INTEIRAS, EstiloPlanta
from estructo.modelo.elementos import FONTES_DESENHO, fonte_na_tela
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

CORES_COTA = (("Cor do tema", ""), ("Vermelho", "#FF0000"), ("Amarelo", "#FFFF00"), ("Verde", "#00FF00"),
              ("Ciano", "#00FFFF"), ("Azul", "#0000FF"), ("Magenta", "#FF00FF"), ("Cinza", "#808080"),
              ("Branco", "#FFFFFF"))
ROTULOS_MM = {"cota_simbolo_mm": "Tamanho do símbolo", "cota_extensao_mm": "Linha de chamada passa da cota",
              "cota_afastamento_origem_mm": "Folga da chamada ao ponto", "cota_espessura_mm": "Espessura das linhas",
              "cota_texto_mm": "Altura do texto", "cota_afastamento_texto_mm": "Afastamento do texto à linha"}
UNIDADES_ROTULO = {"cm": "Centímetro (cm)", "m": "Metro (m)", "mm": "Milímetro (mm)"}
ESCALA_AMOSTRA = 50.0          # 1:50 na amostra


class AmostraCota(QWidget):
    """Amostra do estilo: cotas linear, vertical, alinhada, angular, de raio e de arco em volta de um contorno."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("amostraCota")
        self.setMinimumSize(300, 260)
        self.estilo = EstiloPlanta()

    def definir(self, estilo: EstiloPlanta) -> None:
        self.estilo = estilo
        self.update()

    def cotas(self) -> list[tuple[str, list, str]]:
        """(tipo, pontos em m, orientação): contorno de 4 × 3 m com um furo de raio 0,6 m e um chanfro."""
        return [("Cota linear", [(0.0, 3.0), (2.0, 3.0), (1.0, 3.8)], ""),
                ("Cota linear", [(0.0, 0.0), (0.0, 3.0), (-0.8, 1.5)], ""),
                ("Cota alinhada", [(2.0, 3.0), (4.0, 1.5), (3.6, 3.0)], ""),
                ("Cota angular", [(4.0, 0.0), (2.6, 0.0), (4.0, 1.5), (3.3, 0.6)], ""),
                ("Cota de raio", [(1.4, 1.3), (1.4 + 0.6 * math.cos(math.radians(225)),
                                               1.3 + 0.6 * math.sin(math.radians(225)))], "")]

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#1E2329"))
        est = self.estilo
        caixa = QRectF(-1.6, -0.6, 6.6, 5.2)               # m: o que entra na amostra
        k = min(self.width() / caixa.width(), self.height() / caixa.height())
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(k, -k)
        p.translate(-caixa.center().x(), -caixa.center().y())
        mm = lambda v: v * ESCALA_AMOSTRA / 1000.0          # noqa: E731
        contorno = QPainterPath()
        contorno.moveTo(0, 0)
        for q in ((2.6, 0.0), (4.0, 1.5), (2.0, 3.0), (0.0, 3.0)):
            contorno.lineTo(*q)
        contorno.closeSubpath()
        contorno.addEllipse(QPointF(1.4, 1.3), 0.6, 0.6)
        p.setPen(QPen(QColor("#E0A800"), 0))
        p.drawPath(contorno)
        cor = QColor(est.cota_cor or "#E3E9E7")
        cor_texto = QColor(est.cota_cor_texto or "#E3E9E7")
        par = ct.ParametrosCota.do_estilo(est)
        familia, negrito_da_fonte = fonte_na_tela(est.cota_fonte)
        fonte = QFont(familia)
        fonte.setPointSizeF(10.0)
        fonte.setBold(est.cota_negrito or negrito_da_fonte)
        fonte.setItalic(est.cota_italico)
        escala_texto = mm(est.cota_texto_mm) / QFontMetricsF(fonte).capHeight()
        for tipo, pontos, orientacao in self.cotas():
            g = ct.geometria(tipo, pontos, par, mm, orientacao)
            if g is None:
                continue
            tracos, cheios = caminho_da_cota(g, est, mm)
            p.setPen(QPen(cor, 0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(tracos)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(cor))
            p.drawPath(cheios)
            p.save()
            p.translate(*g.ponto_texto)
            p.rotate(g.angulo_texto)
            p.scale(escala_texto, -escala_texto)
            p.setFont(fonte)
            p.setPen(cor_texto)
            largura = QFontMetricsF(fonte).horizontalAdvance(g.texto.split("\n")[-1])
            p.drawText(QPointF(-largura / 2, -QFontMetricsF(fonte).descent()), g.texto.split("\n")[-1])
            p.restore()
        p.end()


def caminho_da_cota(g, est: EstiloPlanta, mm) -> tuple[QPainterPath, QPainterPath]:
    """Os mesmos traços da planta (VistaPlanta._caminho_da_cota), para a amostra."""
    from estructo_ui.planta.vista import caminho_da_cota as da_planta
    return da_planta(g, est.cota_simbolo, mm(est.cota_simbolo_mm))


class JanelaEstiloCota(QDialog):
    def __init__(self, estilo: EstiloPlanta, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstiloCota")
        self.setWindowTitle("Estilo de cota")
        self._original = copy.deepcopy(estilo)
        self.campos: dict[str, QWidget] = {}
        coluna = QVBoxLayout(self)
        aviso = QLabel("Medidas em mm no papel: texto e símbolos acompanham a escala da vista.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        meio = QHBoxLayout()
        self.abas = QTabWidget()
        self.abas.setObjectName("abasEstiloCota")
        meio.addWidget(self.abas, 1)
        self.amostra = AmostraCota()
        meio.addWidget(self.amostra, 1)
        coluna.addLayout(meio, 1)

        # Símbolos e linhas
        pagina = QWidget()
        form = QFormLayout(pagina)
        simbolo = self._combo("cota_simbolo", ct.SIMBOLOS_COTA, estilo.cota_simbolo)
        form.addRow("Símbolo da ponta", simbolo)
        for chave in ("cota_simbolo_mm", "cota_extensao_mm", "cota_afastamento_origem_mm", "cota_espessura_mm"):
            form.addRow(ROTULOS_MM[chave], self._mm(chave, getattr(estilo, chave)))
        form.addRow("Cor das linhas", self._cor("cota_cor", estilo.cota_cor))
        self.abas.addTab(pagina, "Símbolos e linhas")

        # Texto
        pagina = QWidget()
        form = QFormLayout(pagina)
        form.addRow(ROTULOS_MM["cota_texto_mm"], self._mm("cota_texto_mm", estilo.cota_texto_mm))
        form.addRow("Fonte", self._combo("cota_fonte", FONTES_DESENHO, estilo.cota_fonte))
        estilo_letra = QHBoxLayout()
        for chave, rotulo in (("cota_negrito", "Negrito"), ("cota_italico", "Itálico")):
            caixa = QCheckBox(rotulo)
            caixa.setObjectName(f"campo_{chave}")
            caixa.setChecked(bool(getattr(estilo, chave)))
            caixa.toggled.connect(lambda *_: self._atualizar())
            self.campos[chave] = caixa
            estilo_letra.addWidget(caixa)
        estilo_letra.addStretch(1)
        form.addRow("Estilo da letra", estilo_letra)
        form.addRow("Cor do texto", self._cor("cota_cor_texto", estilo.cota_cor_texto))
        form.addRow(ROTULOS_MM["cota_afastamento_texto_mm"],
                    self._mm("cota_afastamento_texto_mm", estilo.cota_afastamento_texto_mm))
        self.abas.addTab(pagina, "Texto")

        # Unidades
        pagina = QWidget()
        form = QFormLayout(pagina)
        unidade = QComboBox()
        unidade.setObjectName("campo_cota_unidade")
        for chave in ct.UNIDADES_COTA:
            unidade.addItem(UNIDADES_ROTULO[chave], chave)
        unidade.setCurrentIndex(unidade.findData(estilo.cota_unidade))
        unidade.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.campos["cota_unidade"] = unidade
        form.addRow("Unidade", unidade)
        for chave, rotulo in (("cota_precisao", "Casas decimais"), ("cota_precisao_angular", "Casas no ângulo")):
            campo = QSpinBox()
            campo.setObjectName(f"campo_{chave}")
            campo.setRange(*FAIXAS_INTEIRAS[chave])
            campo.setValue(int(getattr(estilo, chave)))
            campo.valueChanged.connect(lambda *_: self._atualizar())
            self.campos[chave] = campo
            form.addRow(rotulo, campo)
        fracao = QCheckBox("Uma casa a mais só quando a medida pede (158,5 e 19)")
        fracao.setObjectName("campo_cota_casa_se_fracionaria")
        fracao.setChecked(bool(getattr(estilo, "cota_casa_se_fracionaria", False)))
        fracao.toggled.connect(lambda *_: self._atualizar())
        self.campos["cota_casa_se_fracionaria"] = fracao
        form.addRow("", fracao)
        form.addRow("Símbolo do comprimento de arco",
                    self._combo("cota_simbolo_arco", ct.SIMBOLO_ARCO, estilo.cota_simbolo_arco))
        self.exemplo = QLabel()
        self.exemplo.setObjectName("exemploUnidade")
        form.addRow("Exemplo (4,5 m)", self.exemplo)
        self.abas.addTab(pagina, "Unidades")

        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    # --- campos -------------------------------------------------------------------------
    def _combo(self, chave: str, opcoes, atual: str) -> QComboBox:
        campo = QComboBox()
        campo.setObjectName(f"campo_{chave}")
        campo.addItems(list(opcoes))
        campo.setCurrentText(atual)
        campo.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.campos[chave] = campo
        return campo

    def _mm(self, chave: str, valor: float) -> QDoubleSpinBox:
        campo = QDoubleSpinBox()
        campo.setObjectName(f"campo_{chave}")
        campo.setRange(*FAIXAS[chave])
        campo.setDecimals(2)
        campo.setSingleStep(0.05 if chave == "cota_espessura_mm" else 0.25)
        campo.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
        campo.setSuffix(" mm")
        campo.setValue(valor)
        campo.valueChanged.connect(lambda *_: self._atualizar())
        self.campos[chave] = campo
        return campo

    def _cor(self, chave: str, atual: str) -> QWidget:
        cor = QComboBox()
        cor.setObjectName(f"campo_{chave}")
        for nome, valor in CORES_COTA:
            cor.addItem(nome, valor)
        if cor.findData(atual) < 0:
            cor.addItem(atual, atual)
        cor.setCurrentIndex(cor.findData(atual))
        cor.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.campos[chave] = cor
        outra = QPushButton("Outra cor…")
        outra.clicked.connect(lambda _=False, c=chave: self._outra_cor(c))
        caixa = QWidget()
        linha = QHBoxLayout(caixa)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.addWidget(cor, 1)
        linha.addWidget(outra)
        return caixa

    def _outra_cor(self, chave: str) -> None:
        atual = QColor(self.campos[chave].currentData() or "#FFFFFF")
        escolhida = QColorDialog.getColor(atual, self, "Cor da cota")
        if escolhida.isValid():
            self.definir_cor(chave, escolhida.name().upper())

    def definir_cor(self, chave: str, valor: str) -> None:
        cor = self.campos[chave]
        if cor.findData(valor) < 0:
            cor.addItem(valor, valor)
        cor.setCurrentIndex(cor.findData(valor))

    # --- resultado ----------------------------------------------------------------------
    def estilo(self) -> EstiloPlanta:
        c = self.campos
        return dataclasses.replace(
            self._original,
            cota_simbolo=c["cota_simbolo"].currentText(),
            cota_fonte=c["cota_fonte"].currentText(),
            cota_simbolo_arco=c["cota_simbolo_arco"].currentText(),
            cota_negrito=c["cota_negrito"].isChecked(), cota_italico=c["cota_italico"].isChecked(),
            cota_cor=c["cota_cor"].currentData() or "", cota_cor_texto=c["cota_cor_texto"].currentData() or "",
            cota_unidade=c["cota_unidade"].currentData(),
            cota_precisao=c["cota_precisao"].value(), cota_precisao_angular=c["cota_precisao_angular"].value(),
            cota_casa_se_fracionaria=c["cota_casa_se_fracionaria"].isChecked(),
            **{k: round(c[k].value(), 2) for k in ROTULOS_MM})

    def alterado(self) -> bool:
        return self.estilo() != self._original

    def _atualizar(self) -> None:
        estilo = self.estilo()
        erros = estilo.validar()
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(erros[0].capitalize() if erros else "" if alterado else "Nada alterado")
        self.exemplo.setText(ct.formatar("Cota linear", 4.5, ct.ParametrosCota.do_estilo(estilo)))
        self.amostra.definir(estilo)
