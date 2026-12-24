"""SE.8b e SE.10: a aba «Bacia de recalques» da interação solo-estrutura: o mapa em cores com as curvas de igual recalque e as fundações do
edifício, o recalque de cada pilar e a distorção angular entre vizinhos. Só mostra: o cálculo é `estructo.fundacoes.interacao.bacia`."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel, QSplitter, QVBoxLayout, QWidget

from estructo import unidades as un
from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.interacao import bacia as ba
from estructo_ui.janelas.resultados_radier import MapaRadier
from estructo_ui.tema import CORES

COLUNAS_DA_IMAGEM = 240
VERMELHO = "#C62828"                      # sobre o mapa, que é claro nos dois temas
NOME_MODELO = {mbl.MINIMO: "Mínimas", mbl.MAXIMO: "Máximas"}


class MapaBacia(MapaRadier):
    """O mapa do recalque do terreno (mm)."""

    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.setObjectName("mapaBacia")
        self.titulo, self.unidade = "Recalque do terreno", "mm"

    def mostrar(self, bacia, modelo) -> None:
        self.passo = (bacia.xs[-1] - bacia.xs[0]) / COLUNAS_DA_IMAGEM
        self.x0, self.y0 = float(bacia.xs[0]), float(bacia.ys[0])
        xs = self.x0 + (np.arange(COLUNAS_DA_IMAGEM) + 0.5) * self.passo
        ys = self.y0 + (np.arange(max(1, round((bacia.ys[-1] - self.y0) / self.passo))) + 0.5) * self.passo
        w = 1000.0 * bacia.w
        em_x = np.array([np.interp(xs, bacia.xs, linha) for linha in w])
        self.z = np.array([np.interp(ys, bacia.ys, coluna) for coluna in em_x.T]).T
        self.minimo, self.maximo = float(w.min()), float(w.max())
        self._colorir()
        recalque = {p.ponto.pilar_id: 1000.0 * p.ponto.w for p in bacia.pilares}
        self.radier = SimpleNamespace(
            contornos=ba.contornos(modelo), estacas=(),
            pilares=[(i, f"{nome}: {un.formatar_numero(recalque[i], 1)}", secao or [(x, y)])
                     for i, nome, x, y, secao, _contorno in ba.pilares_das_fundacoes(modelo)])
        self.curvas, self.casas = ba.curvas(bacia)
        lugar = {p.ponto.pilar_id: (p.ponto.x, p.ponto.y) for p in bacia.pilares}
        self.pares = [(lugar[d.distorcao.a], lugar[d.distorcao.b], f"1/{un.formatar_numero(d.distorcao.um_sobre, 0)}")
                      for d in bacia.distorcoes if not d.ok] if bacia.servico else []
        self.update()

    def limpar(self) -> None:
        self.radier = None
        self.update()

    def _sobre_o_mapa(self, p: QPainter) -> None:
        ocupados: list[QRectF] = []
        dentro = QRectF(self._tela(self.x0, self.y0 + self.z.shape[0] * self.passo), self._tela(self.x0 + self.z.shape[1] * self.passo, self.y0))
        for nivel, segmentos in self.curvas.items():
            escuro = nivel > (self.minimo + self.maximo) / 2.0
            p.setPen(QPen(QColor(255, 255, 255, 190) if escuro else QColor(20, 40, 70, 170), 1.0))
            for a, b in segmentos:
                p.drawLine(self._tela(*a), self._tela(*b))
        for nivel, segmentos in self.curvas.items():             # um valor por curva, onde não cai sobre outro
            texto = un.formatar_numero(nivel, self.casas)
            w, h = p.fontMetrics().horizontalAdvance(texto) + 6, p.fontMetrics().height() - 2
            for k in range(0, len(segmentos), max(1, len(segmentos) // 12)):
                meio = (self._tela(*segmentos[k][0]) + self._tela(*segmentos[k][1])) / 2.0
                caixa = QRectF(meio - QPointF(w / 2, h / 2), meio + QPointF(w / 2, h / 2))
                if dentro.contains(caixa) and not any(caixa.adjusted(-4, -4, 4, 4).intersects(o) for o in ocupados) and not self._sobre_pilar(caixa):
                    ocupados.append(caixa)
                    p.fillRect(caixa, QColor(255, 255, 255, 215))
                    p.setPen(QColor("#1F2A2A"))
                    p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
                    break

        self._pares_que_nao_atendem(p, dentro, ocupados)

    def _pares_que_nao_atendem(self, p: QPainter, dentro: QRectF, ocupados: list) -> None:
        """A linha entre os vizinhos que passam do limite, com a distorção no meio, onde cabe."""
        for a, b, texto in self.pares:
            p.setPen(QPen(QColor(VERMELHO), 1.4, Qt.PenStyle.DashLine))
            p.drawLine(self._tela(*a), self._tela(*b))
        w, h = p.fontMetrics().horizontalAdvance("1/999") + 4, p.fontMetrics().height() - 2
        for a, b, texto in self.pares:
            for t in (0.5, 0.4, 0.6, 0.32, 0.68):
                meio = self._tela(*a) * (1.0 - t) + self._tela(*b) * t
                caixa = QRectF(meio - QPointF(w / 2, h / 2), meio + QPointF(w / 2, h / 2))
                if dentro.contains(caixa) and not any(caixa.intersects(o) for o in ocupados) and not self._sobre_pilar(caixa, 0):
                    ocupados.append(caixa)
                    p.fillRect(caixa, QColor(255, 255, 255, 230))
                    p.setPen(QColor(VERMELHO))
                    p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
                    break

    def _sobre_pilar(self, caixa: QRectF, folga: int = 24) -> bool:
        """Se a caixa encosta numa fundação ou no nome do pilar, embaixo dele."""
        for contorno in self.radier.contornos:
            pts = [self._tela(*q) for q in contorno]
            xs, ys = [q.x() for q in pts], [q.y() for q in pts]
            if caixa.intersects(QRectF(min(xs) - folga, min(ys) - 4, max(xs) - min(xs) + 2 * folga, max(ys) - min(ys) + 26)):
                return True
        return False


class PainelBacia(QWidget):
    def __init__(self, tabela, preencher, pai: QWidget | None = None):
        """`tabela(nome)` e `preencher(tabela, colunas, linhas, esquerda)`: os da janela."""
        super().__init__(pai)
        self._preencher = preencher
        self.mapa, self.texto = MapaBacia(), QLabel()
        self.texto.setObjectName("textoBacia")
        self.texto.setWordWrap(True)
        self.pilares, self.distorcoes = tabela("pilaresBacia"), tabela("distorcoesBacia")
        direita = QWidget()
        col = QVBoxLayout(direita)
        col.setContentsMargins(0, 0, 0, 0)
        self.titulo_distorcoes = QLabel("Distorção angular entre pilares vizinhos")
        for rotulo, t in ((QLabel("Recalque dos pilares"), self.pilares), (self.titulo_distorcoes, self.distorcoes)):
            rotulo.setStyleSheet("font-weight:600;")
            col.addWidget(rotulo)
            col.addWidget(t, 1)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.addWidget(self.mapa)
        divisor.addWidget(direita)
        divisor.setSizes([600, 580])
        col = QVBoxLayout(self)
        col.addWidget(self.texto)
        col.addWidget(divisor, 1)

    def mostrar(self, modelo, combinacao: str | None, molas: str | None) -> None:
        if modelo is None or not (modelo.elementos or modelo.rasas):
            self.texto.setText("Os tubulões não entram na bacia de recalques. O recalque de cada um está na tabela acima." if modelo is not None and modelo.tubuloes else "")
            self.mapa.limpar()
            for t in (self.pilares, self.distorcoes):
                self._preencher(t, (), [])
            return
        try:
            b = ba.calcular(modelo, combinacao, molas)
        except ValueError as erro:                                # sem combinação característica
            self.mostrar(None, None, None)
            self.texto.setText(str(erro))
            return
        self.mapa.mostrar(b, modelo)
        n, varios = un.formatar_numero, len(modelo.modelos) > 1
        fora = len(modelo.fora) + len(modelo.rasas.fora)
        self.texto.setText((f"<b>{ba.resumo(b)}</b><br>" if b.conjunto else "") + (f"Na {combinacao}" if combinacao else "Na envoltória de serviço (característica)")
                           + f": {ba.explicacao(modelo, b)}" + (f" Fora da bacia, com o motivo nos avisos: {fora} " + ("fundação." if fora == 1 else "fundações.")
                                                            if fora else "")
                           + (" Os tubulões não entram na bacia: o recalque de cada um está na tabela acima." if modelo.tubuloes else ""))

        def molas_(m):
            return [NOME_MODELO[m]] if varios else []
        self._preencher(self.pilares, ("Pilar", "Fundação", "Recalque\n(mm)", "Limite\n(mm)", "Combinação", *(["Molas"] if varios else [])),
                        [((p.ponto.nome, f"{p.ponto.elemento} ({p.ponto.tipo})", n(1000.0 * p.ponto.w, 1), "—" if p.limite is None else n(1000.0 * p.limite, 0),
                           p.combinacao, *molas_(p.modelo)), None, None, "") for p in sorted(b.pilares, key=lambda p: -p.ponto.w)], (0, 1, 4, 5))
        if b.servico:
            for i, p in enumerate(sorted(b.pilares, key=lambda p: -p.ponto.w)):
                if not p.ok:
                    self.pilares.item(i, 2).setForeground(QColor(CORES.vermelho))
                    self.pilares.item(i, 2).setToolTip("Recalque acima do limite")
        self.titulo_distorcoes.setText(f"Distorção angular entre pilares vizinhos (limites: 1/{n(1.0 / b.limite, 0)} e "
                                       f"{n(1000.0 * b.diferencial_limite, 0)} mm de diferença)")
        self._preencher(self.distorcoes, ("Pilares", "Distância\n(m)", "Diferença\n(mm)", "Distorção", "Combinação",
                                          *(["Molas"] if varios else []), "Situação"),
                        [((f"{d.a} e {d.b}", n(d.distorcao.distancia, 2), n(1000.0 * d.distorcao.dw, 1),
                           "zero" if d.distorcao.um_sobre is None else f"1/{n(d.distorcao.um_sobre, 0)}", d.combinacao,
                           *molas_(d.modelo), ("Atende" if d.ok else "Não atende") if b.servico else "—"), None,
                          (CORES.verde_ok if d.ok else CORES.vermelho) if b.servico else None,
                          d.situacao if b.servico else "Os limites são de serviço: não se comparam com uma combinação de ELU")
                         for d in b.distorcoes], (0, 4, 5, 6))
        for i, d in enumerate(b.distorcoes if b.servico else ()):    # em vermelho, o valor que passa do limite
            for c, ok in ((2, d.ok_diferencial), (3, d.distorcao.ok)):
                if not ok:
                    self.distorcoes.item(i, c).setForeground(QColor(CORES.vermelho))


__all__ = ["MapaBacia", "PainelBacia"]
