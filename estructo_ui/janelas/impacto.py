"""Janela «Impacto em pilar» (frente de cargas, 22/11/2026, D-465): proteção do pilar (NBR 6120:2019, Tabela 14),
distância à via e direção do tráfego; mostra Fx e Fy já reduzidas pela distância. Sem cálculo aqui: a conta é a de
`estructo.cargas.impacto.forcas`."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from estructo.cargas import impacto as imp
from estructo.modelo import elementos as el
from estructo.unidades import de_interna, formatar_numero, ler_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

NOTA = ("NBR 6120:2019, Tabela 14: forças a 1,0 m do piso, reduzidas linearmente até zero a 10 m da via. Fx na "
        "direção do tráfego, Fy perpendicular, não simultâneas. Ação excepcional: entra só nas combinações "
        "últimas excepcionais.")


class JanelaImpacto(QDialog):
    def __init__(self, impacto: el.ImpactoPilar, nome_pilar: str = "", perfil: str = "TQS",
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaImpacto")
        self.setWindowTitle(f"Impacto em pilar {nome_pilar}".strip())
        self._impacto = impacto
        self.unidade = unidade_de_apresentacao("forca", perfil)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.protecao = QComboBox()
        self.protecao.setObjectName("protecaoImpacto")
        for p in el.PROTECOES_IMPACTO:
            fx, fy = imp.FORCAS_TABELA_14[p]
            self.protecao.addItem(f"{p} (Fx {fx:.0f} kN, Fy {fy:.0f} kN)" if fx else f"{p} (pilar não verificado)", p)
        self.protecao.setCurrentIndex(max(self.protecao.findData(impacto.protecao), 0))
        form.addRow("Proteção", self.protecao)
        self.distancia = QLineEdit(formatar_numero(impacto.distancia, 2))
        self.distancia.setObjectName("distanciaImpacto")
        form.addRow("Distância à via (m)", self.distancia)
        self.angulo = QLineEdit(formatar_numero(impacto.angulo, 1))
        self.angulo.setObjectName("anguloImpacto")
        self.angulo.setToolTip("0° = tráfego ao longo de +x da planta; 90° = ao longo de +y")
        form.addRow("Direção do tráfego (°)", self.angulo)
        self.resultado = QLabel()
        self.resultado.setObjectName("forcasImpacto")
        form.addRow("Forças", self.resultado)
        self.descricao = QLineEdit(impacto.descricao)
        form.addRow("Descrição", self.descricao)
        coluna.addLayout(form)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.protecao.currentIndexChanged.connect(lambda *_: self._conferir())
        for campo in (self.distancia, self.angulo):
            campo.textChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._conferir()

    def impacto(self) -> el.ImpactoPilar:
        try:
            d = ler_numero(self.distancia.text() or "0")
            imp.fator_distancia(d)
        except ValueError:
            raise ValueError("distância à via") from None
        try:
            a = ler_numero(self.angulo.text() or "0")
        except ValueError:
            raise ValueError("direção do tráfego") from None
        i = self._impacto
        return el.ImpactoPilar(i.pilar_id, i.id, self.protecao.currentData(), d, a, self.descricao.text().strip(),
                               nome=i.nome, revisao=i.revisao)

    def _conferir(self) -> None:
        try:
            i = self.impacto()
        except ValueError as erro:
            self.resultado.setText("")
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido: {erro}")
            return
        fx, fy = imp.forcas(i.protecao, i.distancia)
        u = self.unidade
        self.resultado.setText(f"Fx = {formatar_numero(fx, 1)} kN ({formatar_numero(de_interna(fx, 'forca', u), 2)} "
                               f"{u}); Fy = {formatar_numero(fy, 1)} kN ({formatar_numero(de_interna(fy, 'forca', u), 2)}"
                               f" {u})")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.motivo.setText("" if fx or fy else "Forças nulas (barreira ou a 10 m ou mais da via)")

    def _aceitar(self) -> None:
        try:
            self.impacto()
        except ValueError:
            return
        self.accept()
