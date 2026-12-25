"""SE.3f2, Fundações › Vigas de rigidez: a tabela das vigas de rigidez da sapata, com a prévia em planta. A posição do eixo é medida da borda; os valores
voltam em unidades internas, no sistema local da sapata. Quem altera o modelo é `comandos_modelador.definir_vigas_rigidez`. SE.3f2: também a figura dos
esforços delas na janela da interação solo-estrutura."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo import sapatas as sp
from estructo.modelo.comandos import ComandoRecusado
from estructo.modelo.elementos import VigaRigidez
from estructo_ui.entrada import CampoNumerico
from estructo_ui.sapatas.lancamento import PreviaSapata
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

DIRECOES = (("Em x", "x"), ("Em y", "y"))
CAMPOS = (("posicao", "Eixo até a borda"), ("b", "Largura"), ("h", "Altura, do fundo"))
LARGURA_PADRAO, ACIMA_PADRAO = 0.20, 0.40         # m


def _centro(secao) -> tuple[float, float]:
    us, vs = zip(*secao)
    return (min(us) + max(us)) / 2.0, (min(vs) + max(vs)) / 2.0


class PreviaVigas(PreviaSapata):
    """A sapata com as vigas em planta."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.vigas: list = []                      # [(nome, (u0, u1, v0, v1))]

    def paintEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().paintEvent(evento)
        if not self.contorno:
            return
        us, vs = [q[0] for q in self.contorno], [q[1] for q in self.contorno]
        esc = min((self.width() - 2 * self.MARGEM) / (max(us) - min(us)), (self.height() - 2 * self.MARGEM) / (max(vs) - min(vs)))
        um, vm = (min(us) + max(us)) / 2.0, (min(vs) + max(vs)) / 2.0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cor = QColor(CORES.petroleo)
        p.setPen(QPen(cor, 1.4))
        cor.setAlpha(60)
        p.setBrush(cor)
        for nome, (u0, u1, v0, v1) in self.vigas:
            r = QRectF(QPointF(self.width() / 2 + (u0 - um) * esc, self.height() / 2 - (v1 - vm) * esc),
                       QPointF(self.width() / 2 + (u1 - um) * esc, self.height() / 2 - (v0 - vm) * esc))
            p.drawRect(r)
            p.drawText(r.adjusted(4, -16, 60, 0) if r.width() > r.height() else r.adjusted(r.width() + 3, 4, 60, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, nome)


class JanelaVigasRigidez(QDialog):
    def __init__(self, edificio, pavimento, sapata, pai=None) -> None:
        super().__init__(pai)
        self.edificio, self.sapata = edificio, sapata
        self.b0, self.b1, self.c0, self.c1 = sp._caixa(sapata.contorno)
        self.secoes = sp.secoes_no_sistema_da_sapata(edificio, pavimento.id, sapata)[1]
        self.setObjectName("janelaVigasRigidez")
        self.setWindowTitle(f"Vigas de rigidez da sapata {sapata.nome}")
        coluna, meio = QVBoxLayout(self), QHBoxLayout()
        self.tabela = QTableWidget(0, 5)
        self.tabela.setObjectName("tabelaVigasRigidez")
        self.tabela.setHorizontalHeaderLabels(["Viga", "Direção", *(f"{t}\n({un.unidade_de_apresentacao('dimensao_secao')})" for _c, t in CAMPOS)])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.setMinimumWidth(560)
        self.linhas: list[tuple[QLineEdit, QComboBox, dict[str, CampoNumerico]]] = []
        self.previa = PreviaVigas()
        meio.addWidget(self.tabela, 3)
        meio.addWidget(self.previa, 2)
        coluna.addLayout(meio, 1)
        faixa = QHBoxLayout()
        for nome, texto, acao, dica in (("adicionarViga", "Adicionar", self.adicionar, "Mais uma viga, com a seção da última, no meio da base"),
                                        ("vigasNosPilares", "Nos pilares", self.nos_pilares, "Troca as vigas por uma em cada direção no eixo de cada pilar"),
                                        ("excluirViga", "Excluir", self.excluir, "Tira as linhas escolhidas")):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.setToolTip(dica)
            b.setAutoDefault(False)
            b.clicked.connect(acao)
            faixa.addWidget(b)
        faixa.addStretch(1)
        coluna.addLayout(faixa)
        nota = QLabel("A posição é medida da borda de baixo nas vigas em x e da borda esquerda nas vigas em y. As vigas trabalham na interação "
                      "solo-estrutura com a sapata flexível; na rígida entra só o peso delas.")
        nota.setWordWrap(True)
        coluna.addWidget(nota)
        self.erro = QLabel()
        self.erro.setObjectName("erroVigasRigidez")
        self.erro.setWordWrap(True)
        pintar(self.erro, lambda: f"color:{CORES.vermelho};")
        self.erro.hide()
        coluna.addWidget(self.erro)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        for v in sapata.vigas_rigidez:
            self._linha(v)
        self._desenhar()
        self.resize(980, 460)

    def _borda(self, direcao: str) -> float:
        return self.c0 if direcao == "x" else self.b0

    def _linha(self, v: VigaRigidez) -> None:
        k = self.tabela.rowCount()
        self.tabela.insertRow(k)
        nome, direcao = QLineEdit(v.nome), QComboBox()
        for texto, valor in DIRECOES:
            direcao.addItem(texto, valor)
        direcao.setCurrentIndex(direcao.findData(v.direcao))
        valores = {"posicao": v.posicao - self._borda(v.direcao), "b": v.b, "h": v.h}
        campos = {c: CampoNumerico("dimensao_secao", valores[c], casas=1, minimo=0.0, minimo_inclusivo=False) for c, _t in CAMPOS}
        self.tabela.setCellWidget(k, 0, nome)
        self.tabela.setCellWidget(k, 1, direcao)
        for j, campo in enumerate(campos.values(), 2):
            campo.rotulo_unidade.hide()                      # a unidade já está no título da coluna
            campo.valorAlterado.connect(self._desenhar)
            self.tabela.setCellWidget(k, j, campo)
        nome.textChanged.connect(self._desenhar)
        direcao.currentIndexChanged.connect(self._desenhar)
        self.linhas.append((nome, direcao, campos))

    def _lida(self, k: int) -> VigaRigidez:
        nome, direcao, campos = self.linhas[k]
        lidos = {c: float(w.valor() or 0.0) for c, w in campos.items()}
        return VigaRigidez(nome.text().strip(), direcao.currentData(), round(lidos["posicao"] + self._borda(direcao.currentData()), 6), lidos["b"], lidos["h"])

    def vigas(self) -> list[VigaRigidez]:
        return [self._lida(k) for k in range(len(self.linhas))]

    def _refazer(self, vigas) -> None:
        self.tabela.setRowCount(0)
        self.linhas.clear()
        for v in vigas:
            self._linha(v)
        self._desenhar()

    def _desenhar(self, *_a) -> None:
        self.previa.vigas = [(v.nome, sp.faixa_da_viga_de_rigidez(self.sapata, v)) for v in self.vigas() if v.b > 0.0]
        self.previa.mostrar(self.sapata.contorno, self.secoes)

    def _nova(self, atuais, direcao: str, posicao: float) -> VigaRigidez:
        usados = {v.nome for v in atuais}
        nome = next(n for n in (f"VR{k}" for k in range(1, len(usados) + 2)) if n not in usados)
        ultima = atuais[-1] if atuais else VigaRigidez(b=LARGURA_PADRAO, h=round(float(self.sapata.altura) + ACIMA_PADRAO, 2))
        return replace(ultima, nome=nome, direcao=direcao, posicao=round(posicao, 6))

    def adicionar(self) -> None:
        atuais = self.vigas()
        direcao = "y" if atuais and atuais[-1].direcao == "x" else "x"
        meio = (self.c0 + self.c1) / 2.0 if direcao == "x" else (self.b0 + self.b1) / 2.0
        self._refazer([*atuais, self._nova(atuais, direcao, meio)])
        self.tabela.selectRow(self.tabela.rowCount() - 1)

    def nos_pilares(self) -> None:
        centros, secao, novas = [_centro(s) for s in self.secoes], self.vigas()[-1:], []
        if not centros:
            self._avisar("A sapata não tem pilar.")
            return
        for direcao, i in (("x", 1), ("y", 0)):
            for p in sorted({round(c[i], 3) for c in centros}):
                nova = self._nova(novas or secao, direcao, p)
                if not any(v.direcao == direcao and abs(v.posicao - p) < v.b for v in novas):
                    novas.append(replace(nova, nome=f"VR{len(novas) + 1}"))
        self._avisar("")
        self._refazer(novas)

    def excluir(self) -> None:
        fora = {i.row() for i in self.tabela.selectionModel().selectedRows()}
        self._refazer([v for k, v in enumerate(self.vigas()) if k not in fora])

    def _avisar(self, texto: str) -> None:
        self.erro.setText(texto)
        self.erro.setVisible(bool(texto))

    def accept(self) -> None:
        if any(not w.valido() for _n, _d, campos in self.linhas for w in campos.values()):
            self._avisar("Corrija os campos marcados.")
            return
        try:
            cmd.definir_vigas_rigidez(self.edificio, self.sapata.id, self.vigas())
        except ComandoRecusado as recusa:
            self._avisar(f"{str(recusa)[0].upper()}{str(recusa)[1:]}.")
            return
        super().accept()


class FiguraViga(QWidget):
    """Os diagramas de momento e de cortante de uma viga de rigidez, na envoltória de ELU: `fundacoes.interacao.vigas_rigidez.VigaDeRigidez`."""

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("figuraVigaRigidez")
        self.setMinimumSize(360, 220)
        self.viga = None

    def mostrar(self, viga) -> None:
        self.viga = viga
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if self.viga is None or not self.viga.tem_esforco:
            return
        v, metade = self.viga, self.height() / 2.0
        for k, (titulo, grandeza, menor, maior, sentido) in enumerate((("Md", "momento", v.m_min, v.m_max, 1.0), ("Vd", "forca", v.v_min, v.v_max, -1.0))):
            self._diagrama(p, QRectF(16, k * metade + 6, self.width() - 32, metade - 10), titulo, grandeza, menor, maior, sentido)

    def _diagrama(self, p: QPainter, r: QRectF, titulo: str, grandeza: str, menor, maior, sentido: float) -> None:
        """`sentido` 1: o positivo para baixo, como nos diagramas de momento das vigas."""
        s, fator, alto = self.viga.s, un.em_apresentacao(1.0, grandeza), p.fontMetrics().height()
        a, b = min(0.0, float(menor.min())), max(0.0, float(maior.max()))
        topo, base = r.top() + 2.2 * alto, r.bottom() - 1.2 * alto
        esc = (base - topo) / max(b - a, 1e-9)
        zero = topo - a * esc if sentido > 0 else topo + b * esc

        def t(x, y):
            return QPointF(r.left() + float(x) / self.viga.comprimento * r.width(), zero + sentido * float(y) * esc)
        cor = QColor(CORES.petroleo)
        p.setPen(QPen(cor, 1.4))
        cor.setAlpha(50)
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([*(t(x, y) for x, y in zip(s, maior)), *(t(x, y) for x, y in zip(s[::-1], menor[::-1]))]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(CORES.texto), 1.2))
        p.drawLine(t(0.0, 0.0), t(self.viga.comprimento, 0.0))
        p.drawText(QRectF(r.left(), r.top(), r.width(), alto), Qt.AlignmentFlag.AlignLeft, f"{titulo} ({un.unidade_de_apresentacao(grandeza)})")
        for valores, i in ((maior, int(np.argmax(maior))), (menor, int(np.argmin(menor)))):
            if abs(valores[i]) < 1e-3 or valores[i] == 0.0:
                continue
            texto, q = un.formatar_numero(float(valores[i]) * fator, 2), t(s[i], valores[i])
            w = p.fontMetrics().horizontalAdvance(texto) + 6
            embaixo = sentido * float(valores[i]) > 0
            caixa = QRectF(min(max(q.x() - w / 2, r.left()), r.right() - w), q.y() + (1 if embaixo else -alto - 1), w, alto)
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)


__all__ = ["FiguraViga", "JanelaVigasRigidez", "PreviaVigas"]
