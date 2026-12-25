"""SE.3f: a sapata em malha vista em planta na janela da interação solo-estrutura: a tensão no solo em cores, a malha, os pilares e os valores nos
cantos, no maior e no menor. Só desenha: a tensão de cada nó vem de `estructo.fundacoes.interacao.sapatas_do_conjunto`."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from estructo import unidades as un
from estructo_ui.janelas.resultados_radier import MARGEM, MapaRadier
from estructo_ui.tema import CORES

LADO_DA_IMAGEM = 260                      # células no maior lado do desenho
VARIACAO_MINIMA = 0.10                    # abaixo dela a escala começa em zero, para a tensão quase uniforme não parecer variável


def na_grade(malha, valores, xs, ys) -> np.ndarray:
    """[y, x] dos `valores` dos nós da malha nos pontos (xs, ys) do edifício, interpolados na célula; NaN fora da sapata."""
    nos, nx = malha.nos[malha.pilares:, :2], malha.divisoes[0] + 1
    lx, ly = malha.locais.max(axis=0)
    direcao = (nos[nx - 1] - nos[0]) / lx
    dx, dy = np.meshgrid(np.asarray(xs) - nos[0][0], np.asarray(ys) - nos[0][1])
    u, v = dx * direcao[0] + dy * direcao[1], dy * direcao[0] - dx * direcao[1]
    us, vs, z = malha.locais[:nx, 0], malha.locais[::nx, 1], np.asarray(valores, dtype=float).reshape(-1, nx)
    i = np.clip(np.searchsorted(us, u) - 1, 0, len(us) - 2)
    j = np.clip(np.searchsorted(vs, v) - 1, 0, len(vs) - 2)
    a, b = (u - us[i]) / (us[i + 1] - us[i]), (v - vs[j]) / (vs[j + 1] - vs[j])
    saida = (1 - b) * ((1 - a) * z[j, i] + a * z[j, i + 1]) + b * ((1 - a) * z[j + 1, i] + a * z[j + 1, i + 1])
    folga = 1e-9 * max(lx, ly)
    return np.where((u < -folga) | (u > lx + folga) | (v < -folga) | (v > ly + folga), np.nan, saida)


class MapaSapata(MapaRadier):
    """O mapa da tensão vertical no solo sob uma sapata."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setObjectName("mapaSapata")
        self.titulo = "Tensão no solo"

    def limpar(self) -> None:
        self.radier = None
        self.update()

    def mostrar(self, elemento, dados, malha, valores, titulo: str) -> None:
        """`valores`: kPa em cada nó da malha, compressão positiva; `dados`: `molas_sapatas.DadosSapata`."""
        self.unidade, self.legenda = un.unidade_de_apresentacao("pressao"), titulo
        self.malha, self.valores = malha, np.asarray(valores, dtype=float) * un.em_apresentacao(1.0, "pressao")
        cantos = np.array(dados.contorno)
        (x0, y0), (x1, y1) = cantos.min(axis=0), cantos.max(axis=0)
        self.passo = max(x1 - x0, y1 - y0) / LADO_DA_IMAGEM
        self.x0, self.y0 = float(x0), float(y0)
        xs = self.x0 + (np.arange(max(1, round((x1 - x0) / self.passo))) + 0.5) * self.passo
        ys = self.y0 + (np.arange(max(1, round((y1 - y0) / self.passo))) + 0.5) * self.passo
        self.z = na_grade(malha, self.valores, xs, ys)
        menor, self.maximo = max(0.0, float(self.valores.min())), max(0.0, float(self.valores.max()))
        self.minimo = menor if self.maximo - menor > VARIACAO_MINIMA * self.maximo else 0.0
        self._colorir()
        self.vigas = dados.vigas
        self.radier = SimpleNamespace(contornos=[dados.contorno], estacas=(),
                                      pilares=[(i, nome, s) for i, nome, s in zip(dados.pilares, elemento.pilares, dados.secoes) if len(s) > 2])
        self.update()

    def _sobre_o_mapa(self, p: QPainter) -> None:
        nos, nx = self.malha.nos[self.malha.pilares:, :2], self.malha.divisoes[0] + 1
        p.setPen(QPen(QColor(20, 40, 70, 70), 0.8))
        grade = np.arange(len(nos)).reshape(-1, nx)
        for linha in (*grade, *grade.T):
            p.drawLine(self._tela(*nos[linha[0]]), self._tela(*nos[linha[-1]]))

        e = self._escala()[0]
        for v in self.vigas:                         # SE.3f2: as duas faces de cada viga de rigidez
            a, b = (self._tela(*q) for q in (v.inicio, v.fim))
            comprimento = np.hypot(b.x() - a.x(), b.y() - a.y())
            n = QPointF(-(b.y() - a.y()), b.x() - a.x()) * (v.b * e / 2.0 / comprimento)
            p.setPen(QPen(QColor("#1F2A2A"), 1.3))
            p.drawLine(a + n, b + n)
            p.drawLine(a - n, b - n)
            w, h, fora = p.fontMetrics().horizontalAdvance(v.nome), p.fontMetrics().height(), (a - b) / comprimento
            q = a + QPointF(fora.x() * (w / 2 + 6), fora.y() * (h / 2 + 4))
            p.setPen(QColor(CORES.texto))
            p.drawText(QRectF(q.x() - w / 2 - 1, q.y() - h / 2, w + 2, h), Qt.AlignmentFlag.AlignCenter, v.nome)

    def nos_com_valor(self) -> list[int]:
        """Os quatro cantos, o maior e o menor."""
        nx, n = self.malha.divisoes[0] + 1, len(self.valores)
        return list(dict.fromkeys((int(self.valores.argmax()), int(self.valores.argmin()), 0, nx - 1, n - nx, n - 1)))

    def paintEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().paintEvent(evento)
        if self.radier is None:
            return
        p, ocupados = QPainter(self), []
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fonte = p.font()
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(QColor(CORES.texto))
        p.drawText(QRectF(MARGEM, 8, self.width() - 2 * MARGEM, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.legenda)
        nos, caixa_toda = self.malha.nos[self.malha.pilares:, :2], QRectF(self.rect())
        centro = self._tela(*nos.mean(axis=0))
        for k in self.nos_com_valor():
            q, texto = self._tela(*nos[k]), un.formatar_numero(float(self.valores[k]), 2)
            w, h = p.fontMetrics().horizontalAdvance(texto) + 8, p.fontMetrics().height()
            r = QRectF(q.x() + (4 if q.x() < centro.x() else -4 - w), q.y() + (4 if q.y() < centro.y() else -4 - h), w, h)
            if any(r.intersects(o) for o in ocupados) or not caixa_toda.contains(r):
                continue
            ocupados.append(r)
            p.fillRect(r, QColor(255, 255, 255, 225))
            p.setPen(QColor("#1F2A2A"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
