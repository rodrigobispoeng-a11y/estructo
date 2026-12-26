"""Lançamento do pilar inclinado (pedido do Eng. Rodrigo, 27/11/2026; D-576): a janela inicial do comando.

Roteiro dele: escolher o pavimento inicial, o pavimento final e a seção transversal; a tela vai sozinha para o
pavimento inicial; o 1º clique é o ponto de inserção da base e a ponta de cima fica presa ao mouse; o botão direito
(ou Enter) sobe para o pavimento final; o 2º clique é o ponto do topo. Quem lança é a janela principal, pelo comando de
domínio `comandos.lancar_pilar_inclinado`. Nenhum cálculo aqui.
"""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QFormLayout, QLabel, QVBoxLayout, QWidget

from estructo_ui.entrada import BarraAplicarCancelar, CampoEscolha, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

FORMAS_INCLINADO = ("Retangular", "Circular")     # D-576: as outras formas ficam para depois
NOTA = ("Depois de aplicar: clique o ponto de inserção da <b>base</b> no pavimento inicial; a ponta de cima fica "
        "presa ao mouse. <b>Botão direito</b> ou Enter sobe para o pavimento final; clique o ponto do <b>topo</b>. "
        "Esc cancela. A seção é a transversal (perpendicular ao eixo); as pontas se ajustam depois na planta "
        "inicial ou na final, cada uma sozinha.")


def opcoes_de_pavimento(edificio) -> list[tuple[str, str]]:
    return [(f"{p.nome or '(sem nome)'} (cota {float(p.cota):.2f})".replace(".", ","), p.id)
            for p in sorted(edificio.pavimentos, key=lambda p: -float(p.cota))]


class DialogoPilarInclinado(QDialog):
    """`pavimentos()` (inicial, final), `secao()` (b, h em m, forma) depois do Aplicar."""

    def __init__(self, edificio, pavimento_id: str, secao=(0.20, 0.40, "Retangular"),
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoPilarInclinado")
        self.setWindowTitle("Pilar inclinado")
        self.resize(460, 300)
        self.edificio = edificio
        ordem = sorted(edificio.pavimentos, key=lambda p: float(p.cota))
        ids = [p.id for p in ordem]
        inicial = pavimento_id if pavimento_id in ids[:-1] else (ids[0] if ids else "")
        final = ids[ids.index(inicial) + 1] if inicial in ids and ids.index(inicial) + 1 < len(ids) else inicial
        opcoes = opcoes_de_pavimento(edificio)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.campo_inicial = CampoEscolha(opcoes, inicial)
        self.campo_inicial.setObjectName("pavimentoInicial")
        self.campo_final = CampoEscolha(opcoes, final)
        self.campo_final.setObjectName("pavimentoFinal")
        self.campo_forma = CampoEscolha([(f, f) for f in FORMAS_INCLINADO],
                                        secao[2] if secao[2] in FORMAS_INCLINADO else FORMAS_INCLINADO[0])
        self.campo_forma.setObjectName("formaInclinado")
        self.campo_b = CampoNumerico("dimensao_secao", secao[0], minimo=0.0, minimo_inclusivo=False, casas=1)
        self.campo_b.setObjectName("bInclinado")
        self.campo_h = CampoNumerico("dimensao_secao", secao[1], minimo=0.0, minimo_inclusivo=False, casas=1)
        self.campo_h.setObjectName("hInclinado")
        form.addRow("Pavimento inicial", self.campo_inicial)
        form.addRow("Pavimento final", self.campo_final)
        form.addRow("Forma", self.campo_forma)
        form.addRow("b (x; diâmetro no circular)", self.campo_b)
        form.addRow("h (y)", self.campo_h)
        coluna.addLayout(form)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erro = QLabel()
        self.erro.setObjectName("erroPilarInclinado")
        pintar(self.erro, lambda: f"color:{CORES.vermelho};")
        self.erro.setWordWrap(True)
        coluna.addWidget(self.erro)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.motivo.setText("")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._aplicar)
        self.barra.cancelar.connect(self.reject)

    def pavimentos(self) -> tuple[str, str]:
        return self.campo_inicial.valor(), self.campo_final.valor()

    def secao(self) -> tuple[float, float, str]:
        forma = self.campo_forma.valor()
        b = float(self.campo_b.valor())
        h = b if forma == "Circular" else float(self.campo_h.valor())
        return b, h, forma

    def _aplicar(self) -> None:
        ordem = [p.id for p in sorted(self.edificio.pavimentos, key=lambda p: float(p.cota))]
        inicial, final = self.pavimentos()
        if inicial not in ordem or final not in ordem or ordem.index(final) <= ordem.index(inicial):
            self.erro.setText("O pavimento final tem que ficar acima do inicial.")
            return
        if not (self.campo_b.valido() and self.campo_h.valido()) or self.campo_b.valor() is None \
                or (self.campo_forma.valor() != "Circular" and self.campo_h.valor() is None):
            self.erro.setText("Confira as dimensões da seção.")
            return
        self.accept()
