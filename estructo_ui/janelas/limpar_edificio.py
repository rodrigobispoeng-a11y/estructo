"""Limpar edifício (pedido do Eng. Rodrigo, 22/11/2026): escolha do que apagar, com a contagem de cada categoria.

As categorias e o que cada uma apaga ficam em `estructo.limpeza` (D-459). A janela é a própria confirmação: mostra o
que sai, o que fica protegido (documento em folha emitida) e o que não volta pelo Ctrl+Z.
"""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from estructo import limpeza as lp
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class DialogoLimparEdificio(QDialog):
    def __init__(self, nome_edificio: str, levantamento: lp.Levantamento, varios_edificios: bool = False,
                 pai=None) -> None:
        super().__init__(pai)
        self.setWindowTitle(f"Limpar edifício {nome_edificio}")
        self.setObjectName("dialogoLimparEdificio")
        self.setMinimumWidth(520)
        self.levantamento = levantamento
        caixa = QVBoxLayout(self)
        caixa.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinimumSize)
        caixa.addWidget(QLabel(f"O que apagar do edifício «{nome_edificio}»? O modelo, as cargas, os critérios, as cotas "
                               "e as folhas não emitidas que ainda têm desenho ficam."))
        self.opcoes: dict[str, QCheckBox] = {}
        for chave in lp.CATEGORIAS:
            n = levantamento.quantidade(chave)
            caixa_opcao = QCheckBox(f"{lp.ROTULOS[chave]} ({n})")
            caixa_opcao.setObjectName(f"limpar_{chave}")
            padrao = lp.PADRAO[chave] and not (chave == lp.RELATORIOS and varios_edificios)
            caixa_opcao.setChecked(bool(n) and padrao)
            caixa_opcao.setEnabled(bool(n))
            caixa_opcao.toggled.connect(self._atualizar)
            self.opcoes[chave] = caixa_opcao
            texto = QLabel(lp.DESCRICOES[chave])
            texto.setWordWrap(True)
            texto.setIndent(22)
            texto.setMinimumWidth(480)
            caixa.addWidget(caixa_opcao)
            caixa.addWidget(texto)
        if levantamento.folhas_vazias:          # LE.1: as pranchas sem desenho não ficam na lista de emissão
            vazias = QLabel(f"{len(levantamento.folhas_vazias)} folha(s) não emitida(s) ficam sem desenho com os "
                            "desenhos gerados e saem da lista de emissão.")
            vazias.setObjectName("limparFolhasVazias")
            vazias.setWordWrap(True)
            caixa.addWidget(vazias)
        if levantamento.protegidos:
            nomes = ", ".join(levantamento.protegidos[:8]) + ("…" if len(levantamento.protegidos) > 8 else "")
            protegido = QLabel(f"{len(levantamento.protegidos)} desenho(s) em folha já emitida só saem com as folhas "
                               f"emitidas marcadas: {nomes}.")
            protegido.setObjectName("limparProtegidos")
            protegido.setWordWrap(True)
            caixa.addWidget(protegido)
        self.aviso = QLabel("O processamento, as folhas emitidas e os arquivos apagados não voltam com Ctrl+Z (o "
                            "processamento se refaz pelo Processar); os desenhos apagados voltam.")
        self.aviso.setObjectName("limparAviso")
        self.aviso.setWordWrap(True)
        pintar(self.aviso, lambda: f"color: {CORES.vermelho};")
        caixa.addWidget(self.aviso)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Limpar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        caixa.addWidget(self.botoes)
        self._atualizar()

    def _atualizar(self, *_args) -> None:
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(bool(self.categorias()))

    def categorias(self) -> tuple[str, ...]:
        return tuple(c for c, caixa in self.opcoes.items() if caixa.isChecked() and caixa.isEnabled())
