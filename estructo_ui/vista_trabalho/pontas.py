"""IU.TM3 (25/12/2026): alças nas pontas da peça escolhida e a cota do comprimento dela, nas vistas de trabalho e em nós e barras.

A alça fica um pouco para dentro da ponta, porque em cima dela está o nó. Arrastar leva a ponta; o clique a prende ao cursor até o clique seguinte
ou até a coordenada digitada. O modelo só muda na janela, que recebe `pontaMovida` e a `aplicada` da cota.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

from estructo_ui.cota_direta import CotaDireta
from estructo_ui.tema import CORES

ALCA_PX, RECUO_PX, PEGA_PX, CURTA_PX = 4.0, 18.0, 8.0, 64.0
AFASTA_COTA_PX = 20.0
ANDOU_PX = 4.0                                 # menos que isto entre apertar e soltar é clique, não arrasto


@dataclass(frozen=True)
class Direta:
    """A peça que se edita no desenho: as pontas, os vizinhos delas no eixo e o comprimento."""
    ident: str
    nome: str
    pontas: tuple
    vizinhos: tuple
    comprimento: float

    @classmethod
    def das_pecas(cls, trechos) -> Direta | None:
        """Dos trechos seguidos de uma viga, ou da barra. O pavimento repetido traz a viga em cada nível: vale o primeiro."""
        seguidos = list(trechos[:1])
        for t in trechos[1:]:
            if math.dist(seguidos[-1].b, t.a) > 1e-6:
                break
            seguidos.append(t)
        if not seguidos or seguidos[0].tipo not in ("Viga", "Barra"):
            return None
        a, b = seguidos[0], seguidos[-1]
        return cls(a.id, a.nome, (a.a, b.b), (a.b, b.a), sum(math.dist(t.a, t.b) for t in seguidos))


class AlcasDoQuadro:
    """Parte dos dois quadros. Cada um dá `_ponto_na_tela` e `_destino` (o ponto do edifício sob o cursor, com as capturas), e o sinal
    `pontaMovida(id, ponta, origem, destino)`, `alcaPega` e `alcaSolta`."""

    def _iniciar_alcas(self) -> None:
        self.direta: Direta | None = None
        self.alca: int | None = None                 # a ponta na mão
        self.sem_a_peca = None                       # id → conteúdo sem ela: a ponta não prende na própria peça
        self.outras = None
        self.campo_da_coordenada = None
        self.cota_direta = CotaDireta(self, "comprimento", 3)
        self.cota_direta.pontaMudou.connect(self.update)

    def definir_direta(self, direta: Direta | None) -> None:
        self.direta, self.alca, self.outras = direta, None, None
        if direta is None:
            self.cota_direta.esconder()
        else:
            self.cota_direta.mostrar(direta.ident, direta.comprimento)
        self.update()

    # --- pegar e largar -----------------------------------------------------------------------------------------------
    def _lugares(self) -> list[QPointF]:
        """O centro de cada alça na tela; nenhuma com a peça curta demais na tela."""
        if self.direta is None:
            return []
        lugares = []
        for ponta, vizinho in zip(self.direta.pontas, self.direta.vizinhos):
            p, v = self._ponto_na_tela(ponta), self._ponto_na_tela(vizinho)
            d = math.hypot(v.x() - p.x(), v.y() - p.y())
            if d < CURTA_PX:
                return []
            lugares.append(p + (v - p) * (RECUO_PX / d))
        return lugares

    def alca_em(self, pos) -> int | None:
        achadas = [(math.hypot(q.x() - pos.x(), q.y() - pos.y()), k) for k, q in enumerate(self._lugares())]
        return min(achadas)[1] if achadas and min(achadas)[0] <= PEGA_PX else None

    def pegar_alca(self, ponta: int) -> None:
        self.alca = ponta
        self.outras = self.sem_a_peca(self.direta.ident) if self.sem_a_peca is not None else self.conteudo
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.alcaPega.emit()
        self.update()

    def largar_alca(self) -> bool:
        if self.alca is None:
            return False
        self.alca, self.outras = None, None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.cota_direta.escrever(self.direta.comprimento)
        self.alcaSolta.emit()
        self.update()
        return True

    def _escrever_na_mao(self) -> None:
        """O comprimento que a peça vai ter com a ponta no cursor."""
        if self.alca is not None and (destino := self._destino()) is not None:
            self.cota_direta.escrever(self.comprimento_com(destino))

    def soltar_alca(self, destino) -> None:
        """A ponta vai para `destino` (ponto do edifício)."""
        ponta, direta = self.alca, self.direta
        self.largar_alca()
        if destino is not None and math.dist(destino, direta.pontas[ponta]) > 1e-6:
            self.pontaMovida.emit(direta.ident, ponta, direta.pontas[ponta], tuple(destino))

    @property
    def origem_da_alca(self):
        return self.direta.pontas[self.alca] if self.alca is not None else None

    @property
    def fixo_da_alca(self):
        return self.direta.vizinhos[self.alca] if self.alca is not None else None

    # --- desenho ------------------------------------------------------------------------------------------------------
    def _desenhar_alcas(self, p) -> None:
        if self.direta is None:
            return
        destino, lugares = self._destino() if self.alca is not None else None, self._lugares()
        anda = self.cota_direta.ponta
        for k, q in enumerate(lugares):
            if k == self.alca:
                continue
            p.setPen(QPen(QColor(CORES.texto), 1.0))
            p.setBrush(QColor(CORES.ambar if k == anda else CORES.fundo_painel))
            d = ALCA_PX + (1.5 if k == anda else 0.0)
            p.drawRect(QRectF(q.x() - d, q.y() - d, 2 * d, 2 * d))
        p.setBrush(Qt.BrushStyle.NoBrush)
        pontas = [self._ponto_na_tela(c) for c in self.direta.pontas]
        if destino is not None:
            alvo, fixo = self._ponto_na_tela(destino), self._ponto_na_tela(self.fixo_da_alca)
            p.setPen(QPen(QColor(CORES.ambar), 2.2))
            p.drawLine(fixo, alvo)
            pontas[self.alca] = alvo
        self._por_a_cota(*pontas)

    def comprimento_com(self, destino) -> float:
        return self.direta.comprimento - math.dist(self.fixo_da_alca, self.origem_da_alca) + math.dist(self.fixo_da_alca, destino)

    def _por_a_cota(self, a: QPointF, b: QPointF) -> None:
        """No meio da peça, do lado de baixo dela (o nome fica em cima)."""
        meio, d = (a + b) / 2, math.hypot(b.x() - a.x(), b.y() - a.y())
        n = (0.0, 1.0) if d < 1.0 else (-(b.y() - a.y()) / d, (b.x() - a.x()) / d)
        if n[1] < 0 or (abs(n[1]) < 1e-6 and n[0] < 0):
            n = (-n[0], -n[1])
        c = self.cota_direta
        afasta = AFASTA_COTA_PX + abs(n[0]) * c.width() / 2
        c.por_no_meio(meio.x() + n[0] * afasta, meio.y() + n[1] * afasta)

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        """Com a ponta na mão, ou com uma face apontada no 3D, o que se digita vai para o campo da coordenada."""
        if (self.alca is not None or getattr(self, "face", None) is not None) and self.campo_da_coordenada is not None and ev.text() and ev.text() in "0123456789@-,;.":
            self.campo_da_coordenada.setFocus()
            self.campo_da_coordenada.insert(ev.text())
        else:
            super().keyPressEvent(ev)
