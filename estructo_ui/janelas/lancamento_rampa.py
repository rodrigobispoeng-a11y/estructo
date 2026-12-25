"""Lançamento da rampa (VI.10e7, pedido do Eng. Rodrigo de 24/12/2026): a janela inicial do comando Rampa.

Como na escada (K.10h), a janela pede antes dos cliques os níveis do pé e do topo (pavimento ou nível auxiliar, o patamar);
aqui também a espessura, a forma do contorno e as cargas. Aplicar leva à planta do pé: dois cliques marcam o lado do pé, a
tela passa sozinha à planta do topo e os cliques seguintes fecham o contorno. Quem monta é o domínio
(`modelo.rampas_lancamento`); nenhum cálculo aqui.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import QDialog, QFormLayout, QLabel, QVBoxLayout, QWidget

from estructo.modelo.niveis import NivelVinculado
from estructo_ui.entrada import BarraAplicarCancelar, CampoEscolha, CampoNumerico
from estructo_ui.janelas.lancamento_escada import ABAIXO, _chave, nivel_da_chave, opcoes_de_nivel
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

FORMAS_RAMPA = ("Retangular", "Poligonal")
NOTA = {
    "Retangular": "Depois de aplicar: clique os <b>dois cantos do pé</b>; a tela passa à planta do topo. Clique então um ponto "
                  "na linha do <b>topo</b>.",
    "Poligonal": "Depois de aplicar: clique os <b>dois cantos do pé</b>; a tela passa à planta do topo. Clique os <b>outros "
                 "vértices</b> em volta e feche com Enter ou o botão direito."}
NOTA_LIGACAO = " A ponta perto do patamar ou da viga daquele nível liga-se a eles. U desfaz o clique e Esc cancela."


@dataclass
class DadosRampa:
    inicio: NivelVinculado | None        # None: a planta de baixo
    fim: NivelVinculado
    forma: str = "Retangular"
    espessura: float = 0.12              # m
    permanente: float = 0.0              # kN/m²
    variavel: float = 0.0


class DialogoRampa(QDialog):
    """`dados()` depois do Aplicar."""

    def __init__(self, edificio, pavimento_id: str, ultimos: DadosRampa | None = None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoRampa")
        self.setWindowTitle("Rampa")
        self.resize(480, 340)
        self.edificio = edificio
        u = ultimos or DadosRampa(None, NivelVinculado(pavimento_id))
        opcoes = opcoes_de_nivel(edificio)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.campo_inicio = CampoEscolha([("Planta de baixo (acompanha as repetições)", ABAIXO), *opcoes], ABAIXO)
        self.campo_inicio.setObjectName("peDaRampa")
        self.campo_fim = CampoEscolha(opcoes, _chave(pavimento_id, None))
        self.campo_fim.setObjectName("topoDaRampa")
        self.campo_forma = CampoEscolha([(f, f) for f in FORMAS_RAMPA], u.forma)
        self.campo_forma.setObjectName("formaRampa")
        self.campo_espessura = CampoNumerico("dimensao_secao", u.espessura, minimo=0.0, minimo_inclusivo=False, casas=1)
        self.campo_espessura.setObjectName("espessuraRampa")
        self.campo_permanente = CampoNumerico("pressao", u.permanente, minimo=0.0, obrigatorio=False)
        self.campo_permanente.setObjectName("permanenteRampa")
        self.campo_variavel = CampoNumerico("pressao", u.variavel, minimo=0.0, obrigatorio=False)
        self.campo_variavel.setObjectName("variavelRampa")
        form.addRow("Pé em", self.campo_inicio)
        form.addRow("Topo em", self.campo_fim)
        form.addRow("Contorno", self.campo_forma)
        form.addRow("Espessura", self.campo_espessura)
        form.addRow("Carga permanente", self.campo_permanente)
        form.addRow("Carga variável", self.campo_variavel)
        coluna.addLayout(form)
        self.nota = QLabel()
        self.nota.setWordWrap(True)
        pintar(self.nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.nota)
        self.erro = QLabel()
        self.erro.setObjectName("erroDialogoRampa")
        pintar(self.erro, lambda: f"color:{CORES.vermelho};")
        self.erro.setWordWrap(True)
        coluna.addWidget(self.erro)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setEnabled(True)          # os padrões já valem: aplicar não exige alteração
        self.barra.motivo.setText("")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._aplicar)
        self.barra.cancelar.connect(self.reject)
        self.campo_forma.currentIndexChanged.connect(self._forma_mudou)
        self._forma_mudou()

    def _forma_mudou(self, *_a) -> None:
        self.nota.setText(NOTA[self.campo_forma.valor()] + NOTA_LIGACAO)

    def dados(self) -> DadosRampa:
        return DadosRampa(nivel_da_chave(self.campo_inicio.valor()), nivel_da_chave(self.campo_fim.valor()),
                          self.campo_forma.valor(), float(self.campo_espessura.valor()),
                          float(self.campo_permanente.valor() or 0.0), float(self.campo_variavel.valor() or 0.0))

    def _aplicar(self) -> None:
        """Recusa aqui o que nunca daria uma rampa: medida inválida, níveis invertidos ou altura que muda nas repetições."""
        from estructo.modelo.rampas_lancamento import niveis_do_lancamento
        if self.campo_espessura.valor() is None or not all(
                c.valido() for c in (self.campo_espessura, self.campo_permanente, self.campo_variavel)):
            self.erro.setText("Confira a espessura e as cargas.")
            return
        d = self.dados()
        try:
            niveis_do_lancamento(self.edificio, d.inicio, d.fim)
        except ValueError as erro:
            texto = str(erro)
            self.erro.setText(texto[:1].upper() + texto[1:] + ".")
            return
        self.accept()
