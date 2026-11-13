"""Lançamento da escada (K.10h, pedido do Eng. Rodrigo de 13/11/2026 ~14h): a janela inicial do comando Escada.

Antes dos cliques, a janela pede o tipo e os níveis: o pavimento (ou um nível auxiliar dele) onde a escada nasce e onde
ela morre. Aplicar leva o modelador à planta onde ela nasce; o clique no elemento de apoio trava o ponto inicial (na
viga, sobre o eixo); o botão direito (ou Enter) troca para a planta onde ela morre; o clique no apoio final lança a
escada. Quem lança é a janela principal, pelo comando de domínio `criar`. Nenhum cálculo aqui.
"""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QFormLayout, QLabel, QVBoxLayout, QWidget

from estructo.modelo import elementos as el
from estructo.modelo.niveis import NivelVinculado
from estructo_ui.entrada import BarraAplicarCancelar, CampoEscolha
from estructo_ui.tema import CORES

NOTA = ("Depois de aplicar: clique o elemento onde a escada <b>nasce</b> (viga, pilar, laje, muro ou bloco; na viga o "
        "ponto trava no eixo), <b>botão direito</b> ou Enter troca para a planta onde ela <b>morre</b> e clique o "
        "elemento de chegada. Esc cancela.")


ABAIXO = "__abaixo__"      # «Planta de baixo»: sem vínculo, o desnível do K.9b3 (acompanha as repetições)


def _chave(pavimento_id: str, auxiliar: int | None) -> str:
    return pavimento_id if auxiliar is None else f"{pavimento_id}#{auxiliar}"


def nivel_da_chave(chave: str) -> NivelVinculado | None:
    """«pav» → nível da planta; «pav#n» → nível auxiliar n da planta (desnível 0 a partir dele); ABAIXO → None."""
    if chave == ABAIXO:
        return None
    pav, _sep, aux = str(chave).partition("#")
    return NivelVinculado(pav, 0.0, int(aux) if aux else None)


def opcoes_de_nivel(edificio) -> list[tuple[str, str]]:
    """Pavimentos de cima para baixo, cada um seguido dos seus níveis auxiliares (K.9a)."""
    saida = []
    for pav in sorted(edificio.pavimentos, key=lambda p: -float(p.cota)):
        nome = pav.nome or "(sem nome)"
        saida.append((f"{nome} (cota {float(pav.cota):.2f})".replace(".", ","), _chave(pav.id, None)))
        for aux in sorted(getattr(pav, "niveis_auxiliares", []) or [], key=lambda a: a.desnivel):
            rotulo = aux.nome or f"Auxiliar {aux.numero}"
            saida.append((f"   {nome} › {rotulo} ({float(pav.cota) - float(aux.desnivel):.2f})".replace(".", ","),
                          _chave(pav.id, aux.numero)))
    return saida


class DialogoEscada(QDialog):
    """`tipo()` e `niveis()` (nível onde nasce, nível onde morre) depois do Aplicar."""

    def __init__(self, edificio, pavimento_id: str, tipo: str = "Lisa", pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoEscada")
        self.setWindowTitle("Escada — níveis")
        self.resize(460, 240)
        opcoes = opcoes_de_nivel(edificio)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.campo_tipo = CampoEscolha([(t, t) for t in el.TIPOS_ESCADA], tipo)
        self.campo_tipo.setObjectName("tipoEscada")
        self.campo_inicio = CampoEscolha([("Planta de baixo (acompanha as repetições)", ABAIXO), *opcoes], ABAIXO)
        self.campo_inicio.setObjectName("nasceEm")
        self.campo_fim = CampoEscolha(opcoes, _chave(pavimento_id, None))
        self.campo_fim.setObjectName("morreEm")
        form.addRow("Tipo", self.campo_tipo)
        form.addRow("Nasce em", self.campo_inicio)
        form.addRow("Morre em", self.campo_fim)
        coluna.addLayout(form)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erro = QLabel()
        self.erro.setObjectName("erroDialogoEscada")
        self.erro.setStyleSheet(f"color:{CORES.vermelho};")
        self.erro.setWordWrap(True)
        coluna.addWidget(self.erro)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setEnabled(True)          # os padrões já valem: aplicar não exige alteração
        self.barra.motivo.setText("")
        coluna.addWidget(self.barra)
        self.edificio = edificio
        self.barra.aplicar.connect(self._aplicar)
        self.barra.cancelar.connect(self.reject)

    def tipo(self) -> str:
        return self.campo_tipo.valor()

    def niveis(self) -> tuple[NivelVinculado | None, NivelVinculado]:
        return nivel_da_chave(self.campo_inicio.valor()), nivel_da_chave(self.campo_fim.valor())

    def _aplicar(self) -> None:
        from estructo.modelo import niveis as nv
        from estructo.modelo.escadas import desnivel_da_planta_abaixo
        inicio, fim = self.niveis()
        try:
            cf = nv.cota(fim, self.edificio, fim.pavimento)
            ci = (nv.cota_da_planta(self.edificio, fim.pavimento) - desnivel_da_planta_abaixo(self.edificio, fim.pavimento)
                  if inicio is None else nv.cota(inicio, self.edificio, inicio.pavimento))
        except ValueError as erro:
            self.erro.setText(str(erro))
            return
        if ci >= cf - nv.TOL_COTA:
            self.erro.setText("O nível onde a escada nasce tem de ficar abaixo do nível onde ela morre.")
            return
        self.accept()
