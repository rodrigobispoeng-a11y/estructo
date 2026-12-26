"""AS.4b: as medidas do I soldado de altura variável, que não tem tabela. A janela devolve o nome do perfil, que as traz."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.barras_de_aco import VARIAVEL_PADRAO
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaPerfilVariavel(QDialog):
    def __init__(self, perfil: str, pai: QWidget | None = None, nota: str = "O início é o primeiro ponto do traço. Para a mesa de fora sair reta, encoste o perfil na linha em «Posição».") -> None:
        super().__init__(pai)
        self.setObjectName("janelaPerfilVariavel")
        self.setWindowTitle("Perfil I de altura variável")
        self._nome = ""
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.campos = []
        for (campo, (de, ate)), v in zip(pf.MEDIDAS_VARIAVEL.items(), pf.medidas_do_variavel(perfil) or pf.medidas_do_variavel(VARIAVEL_PADRAO)):
            c = CampoNumerico("comprimento_armadura", v, minimo=de, maximo=ate, casas=2)
            c.valorAlterado.connect(self._atualizar)
            c.validadeAlterada.connect(self._atualizar)
            form.addRow(campo[0].upper() + campo[1:], c)
            self.campos.append(c)
        coluna.addLayout(form)
        linha = QHBoxLayout()
        self.botao_inverter = QPushButton("Trocar o início pelo fim")
        self.botao_inverter.clicked.connect(self.inverter)
        linha.addWidget(self.botao_inverter)
        linha.addStretch(1)
        coluna.addLayout(linha)
        self.resumo = QLabel(wordWrap=True, minimumWidth=330)
        coluna.addWidget(self.resumo)
        rodape = QLabel(nota, wordWrap=True)
        pintar(rodape, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(rodape)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.motivo.clear()
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self._atualizar()

    def nome(self) -> str:
        return self._nome

    def inverter(self) -> None:
        a, b = self.campos[0].valor(), self.campos[1].valor()
        self.campos[0].definir_valor(b)
        self.campos[1].definir_valor(a)
        self._atualizar()

    def _atualizar(self, *_a) -> None:
        self._nome, texto = "", "Confira as medidas em vermelho."
        if all(c.valido() and isinstance(c.valor(), float | int) for c in self.campos):
            try:
                self._nome = pf.nome_variavel(*(c.valor() for c in self.campos))
                texto = f"{self._nome}, {formatar_numero(pf.perfil(self._nome).massa, 1)} kg/m em média"
            except ValueError as e:
                texto = f"{str(e)[0].upper()}{str(e)[1:]}."
        self.resumo.setText(texto)
        self.barra.botao_aplicar.setEnabled(bool(self._nome))
