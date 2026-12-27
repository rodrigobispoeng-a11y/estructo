"""TK.1 (pedido do Eng. Rodrigo em 25/12/2026): a janela da ponte com o Tekla, para importar o
modelo aberto nele, enviar o edifício ou trazer o que mudou (TK.2).

Mostra o Tekla achado neste computador e o modelo aberto; o botão de concluir só libera com um modelo aberto. A ligação
(`estructo.tekla.ponte_windows`) entra por parâmetro.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from estructo.tekla.pedido_ia import nome_do_modelo
from estructo_ui.janelas.em_segundo_plano import executar

VERMELHO = "#C62828"                       # o do pedido da IA na janela Emitir
EXPLICA = {
    "importar": "O modelo aberto no Tekla vira uma obra nova no Estructo: níveis, eixos, pilares, vigas, lajes e barras de aço. "
                "O modelo do Tekla não muda.",
    "atualizar": "Traz para este edifício o que mudou no modelo aberto no Tekla: seções, posições, furos, peças novas e as armaduras: as enviadas "
                 "daqui e as feitas no Tekla. As cargas, os critérios e o que mudou só aqui ficam. Antes de aplicar, você vê a lista e escolhe o que apagar. "
                 "O modelo do Tekla não muda.",
    "enviar": "O edifício entra no modelo aberto no Tekla com peças nativas. As que já foram enviadas antes são atualizadas, sem duplicar.",
}


class DialogoTekla(QDialog):
    def __init__(self, modo: str, ponte, edificio=None, pai=None) -> None:
        super().__init__(pai)
        self.modo, self.ponte = modo, ponte
        self.estado: dict = {}
        self.do_edificio: set[str] = set()
        if edificio is not None:
            from estructo.geometria.solidos import solidos_do_edificio
            self.do_edificio = set(solidos_do_edificio(edificio))
        self.setObjectName("dialogoTekla")
        self.setWindowTitle({"importar": "Importar do Tekla", "atualizar": "Atualizar pelo Tekla", "enviar": "Enviar ao Tekla"}[modo])
        self.setMinimumWidth(560)
        coluna = QVBoxLayout(self)
        coluna.addWidget(self._texto(EXPLICA[modo]))
        formulario = QFormLayout()
        coluna.addLayout(formulario)
        self.programa, self.modelo, self.pecas = QLabel("…"), QLabel("…"), QLabel("…")
        linha = QHBoxLayout()
        linha.addWidget(self.programa, 1)
        self.verificar_de_novo = QPushButton("Verificar de novo")
        self.verificar_de_novo.setAutoDefault(False)
        self.verificar_de_novo.clicked.connect(self.verificar)
        linha.addWidget(self.verificar_de_novo)
        formulario.addRow("Tekla:", linha)
        formulario.addRow("Modelo aberto:", self.modelo)
        formulario.addRow("Peças no modelo:", self.pecas)
        self.nome, self.apagar = QLineEdit(), QCheckBox("Apagar no Tekla as peças do Estructo que não estão neste edifício")
        self.substituir = QCheckBox("Refazer também as peças e as armaduras que foram mudadas ou apagadas no Tekla")
        self.armaduras = QCheckBox("Enviar também as armaduras detalhadas")
        if modo == "importar":
            self.nome.setPlaceholderText("Nome da obra nova")
            self.nome.textChanged.connect(self._liberar)
            formulario.addRow("Obra nova:", self.nome)
        else:
            formulario.addRow("Edifício:", QLabel(edificio.nome))
        if modo == "enviar":
            self.substituir.setToolTip("Sem marcar, a peça mudada no Tekla depois do último envio fica como está lá, e a apagada não volta.")
            coluna.addWidget(self.substituir)
            self.apagar.setToolTip("As peças que já vieram do Estructo e não estão mais neste edifício saem do modelo. As feitas no Tekla ficam.")
            coluna.addWidget(self.apagar)
            tem = bool(edificio.documentos)
            self.armaduras.setEnabled(tem)
            self.armaduras.setToolTip("As barras dos detalhamentos entram nas peças como barras nativas do Tekla. As de um envio anterior são trocadas; as "
                                      "mudadas ou feitas no Tekla ficam." if tem else
                                      "Este edifício ainda não tem armaduras detalhadas: use «Gerar detalhamento».")
            coluna.addWidget(self.armaduras)
        self.aviso = self._texto("")
        self.aviso.setObjectName("avisoTekla")
        coluna.addWidget(self.aviso)
        coluna.addStretch(1)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.concluir = self.botoes.button(QDialogButtonBox.StandardButton.Ok)
        self.concluir.setText({"importar": "Importar", "atualizar": "Comparar", "enviar": "Enviar"}[modo])
        self.botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        coluna.addWidget(self.botoes)
        self._liberar()

    def pedido_da_ia(self, ia) -> None:
        """TK.6: o que a IA pediu já vem marcado, com um aviso no topo. O Enter cancela: a janela pode aparecer no meio de uma digitação."""
        self.nome.setText(ia.nome)
        self.substituir.setChecked(ia.substituir)
        self.apagar.setChecked(ia.apagar)
        self.armaduras.setChecked(ia.armaduras and self.armaduras.isEnabled())
        aviso = self._texto(f"Pedido da IA ({ia.cliente}): confira o modelo e as opções. Nada acontece sem o seu «{self.concluir.text()}».")
        aviso.setObjectName("pedidoIA")
        aviso.setStyleSheet(f"color: {VERMELHO}; font-weight: bold;")
        self.layout().insertWidget(0, aviso)
        cancelar = self.botoes.button(QDialogButtonBox.StandardButton.Cancel)
        self.concluir.setAutoDefault(False)
        self.concluir.setDefault(False)
        cancelar.setDefault(True)
        cancelar.setFocus()

    @staticmethod
    def _texto(texto: str) -> QLabel:
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        rotulo.setTextFormat(Qt.TextFormat.PlainText)
        return rotulo

    def verificar(self) -> None:
        """Pergunta ao Tekla o que está aberto. A primeira vez leva alguns segundos (prepara a ponte)."""
        erro = ""
        try:
            estado = executar(self.ponte.estado, "Procurando o Tekla…", self, self.windowTitle())
        except Exception as e:   # noqa: BLE001 (qualquer falha da ponte vira aviso na janela)
            estado, erro = {}, str(e)
        self.mostrar_estado(estado, erro)

    def mostrar_estado(self, estado: dict, erro: str = "") -> None:
        self.estado = estado
        ligado, modelo = bool(estado.get("ligado")), nome_do_modelo(estado)
        self.programa.setText(f"Tekla Structures {estado.get('versao', '')}".strip() if ligado else "não está aberto")
        self.modelo.setText(modelo or "nenhum")
        self.modelo.setToolTip(str(estado.get("pasta") or ""))
        pecas, daqui = int(estado.get("pecas") or 0), sum((estado.get("elementos") or {}).values())
        self.pecas.setText(f"{pecas}, sendo {daqui} do Estructo" if daqui else str(pecas) if modelo else "—")
        if modelo and not self.nome.text():
            self.nome.setText(modelo)
        aviso = erro
        if not erro and not modelo:
            aviso = "Abra o Tekla Structures, entre na sua conta e abra o modelo. Depois clique em «Verificar de novo»."
        elif not erro and self.modo != "enviar" and not pecas:
            aviso = "O modelo aberto no Tekla não tem peças."
        elif not erro and self.modo == "enviar":
            outras = pecas - sum(n for i, n in (estado.get("elementos") or {}).items() if i in self.do_edificio)
            if outras:
                aviso = (f"O modelo tem {outras} peça(s) que não são deste edifício. As que estão no mesmo lugar de uma peça dele são "
                         "reconhecidas, sem criar outra: nas feitas no Tekla só a seção muda. As demais não mudam.")
        self.aviso.setText(aviso)
        self._liberar()

    def _liberar(self) -> None:
        pronto = bool(nome_do_modelo(self.estado))
        if self.modo != "enviar":
            pronto = pronto and int(self.estado.get("pecas") or 0) > 0
        if self.modo == "importar":
            pronto = pronto and bool(self.nome.text().strip())
        self.concluir.setEnabled(pronto)
