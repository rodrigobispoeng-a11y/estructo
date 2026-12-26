"""AS.2d: o IFC lido de novo. A janela mostra o que mudou desde a revisão anterior e pergunta se o edifício se atualiza ou se nasce outro.
Não toca no modelo: quem a abriu aplica a escolha."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel, QRadioButton, QTableWidgetItem, QVBoxLayout, QWidget

from estructo.aplicacoes import revisar_ifc as ri
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.marcas_metalicas import _tabela, pintar_item
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Marca", "Situação", "Peça", "Quant.", "O que mudou")


class JanelaRevisaoIFC(QDialog):
    def __init__(self, arquivo: str, revisao: ri.Revisao, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaRevisaoIFC")
        self.setWindowTitle("Edifício metálico do IFC: revisão")
        self.resize(780, 520)
        self.revisao = revisao
        nome = revisao.edificio.nome
        coluna = QVBoxLayout(self)
        coluna.setSpacing(8)
        titulo = QLabel(f"{arquivo} é uma revisão do edifício {nome}.", wordWrap=True)
        titulo.setStyleSheet("font-weight:600;")
        coluna.addWidget(titulo)
        self.atualizar = QRadioButton(f"Atualizar {nome}")
        self.atualizar.setObjectName("revisaoAtualizar")
        nota = QLabel("As peças que continuam ficam com a marca, o nome do detalhe, os desenhos e as cargas.", wordWrap=True, indent=22)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        self.outro = QRadioButton("Criar outro edifício, com a numeração do começo")
        self.outro.setObjectName("revisaoOutro")
        for w in (self.atualizar, nota, self.outro):
            coluna.addWidget(w)
        self.resumo = QLabel(self._resumo(), wordWrap=True)
        self.resumo.setObjectName("revisaoResumo")
        self.resumo.setStyleSheet("font-weight:600; margin-top:6px;")
        coluna.addWidget(self.resumo)
        self.tabela = _tabela(COLUNAS)
        self.tabela.setObjectName("revisaoMudancas")
        self.tabela.setRowCount(len(revisao.mudancas))
        cores = {ri.MUDOU: CORES.ambar, ri.OUTRA_MARCA: CORES.ambar, ri.SAIU: CORES.vermelho}
        for r, m in enumerate(revisao.mudancas):
            for c, texto in enumerate((m.marca, m.o_que, m.peca, str(m.quantidade), m.texto)):
                item = QTableWidgetItem(texto)
                if c == 3:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c == 4:
                    item.setToolTip(texto)
                if c == 1 and m.o_que in cores:
                    pintar_item(item, cores[m.o_que])
                self.tabela.setItem(r, c, item)
        coluna.addWidget(self.tabela, 1)
        self.avisos = QLabel("\n".join(a[:1].upper() + a[1:] for a in revisao.avisos), wordWrap=True)
        self.avisos.setObjectName("revisaoAvisos")
        self.avisos.setVisible(bool(revisao.avisos))
        pintar(self.avisos, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.avisos)
        self.barra = BarraAplicarCancelar()
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self.atualizar.setChecked(True)
        self.atualizar.toggled.connect(lambda _l: self._escolheu())
        self._escolheu()

    def _resumo(self) -> str:
        r = self.revisao
        if not r.mudancas:
            return "Nenhuma peça mudou desde a leitura anterior."
        conta = {o: sum(m.quantidade for m in r.mudancas if m.o_que == o and not (o == ri.MUDOU and m.peca == ri.pd.CHAPA)) for o in ri.ORDEM}
        nomes = {ri.MUDOU: ("mudou", "mudaram"), ri.OUTRA_MARCA: ("com outra marca", "com outra marca"), ri.LUGAR: ("mudou de lugar", "mudaram de lugar"),
                 ri.NOVA: ("nova", "novas"), ri.SAIU: ("saiu", "saíram")}
        partes = [f"{n} {nomes[o][n > 1]}" for o, n in conta.items() if n]
        chapas = sum(m.o_que == ri.MUDOU and m.peca == ri.pd.CHAPA for m in r.mudancas)
        if chapas:
            partes.append(f"{chapas} {'marcas de chapa' if chapas > 1 else 'marca de chapa'} com outra medida")
        return f"{r.iguais} peças continuam iguais" + (": " if not partes else "; ") + ", ".join(partes) + "."

    def _escolheu(self) -> None:
        cria = self.outro.isChecked()
        self.barra.botao_aplicar.setText("Criar" if cria else "Atualizar")
        pode = cria or bool(self.revisao.mudancas or self.revisao.refazem) or self.revisao.niveis_mudam
        self.barra.botao_aplicar.setEnabled(pode)
        self.barra.motivo.setText("" if pode else "O edifício já está como o arquivo")
