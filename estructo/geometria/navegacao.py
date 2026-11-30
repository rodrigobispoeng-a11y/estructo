"""Modos de câmera para andar dentro do edifício (G.2, 28/11/2026, como os do Trimble Connect). Sem Qt e sem VTK.

- Olhar em volta: a câmera fica no lugar e o alvo gira em volta dela (guinada em torno do Z vertical que passa pelo olho,
  arfagem em torno do eixo «direita» da tela, limitada a ±ARFAGEM_MAXIMA para não virar de cabeça para baixo).
- Caminhada: o olho anda no plano horizontal (a frente é a direção de vista projetada no XY), à altura dos olhos sobre o
  piso de baixo (topo da laje mais alta abaixo do olho), e vira com a guinada.
- Percurso (voo): anda na direção de vista inteira (sobe e desce junto), com velocidade proporcional ao quanto o mouse
  se afasta do ponto em que o botão foi apertado.
Pontos e vetores em m, ângulos em graus. A câmera é (posição, alvo); o «cima» é sempre o Z (a vista não rola).
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np

ARFAGEM_MAXIMA = 85.0            # graus acima ou abaixo do horizonte
ALTURA_OLHOS = 1.60              # m sobre o piso: olhos de um adulto em pé (hipótese adotada, sem norma)
DISTANCIA_ALVO = 5.0             # m do olho ao alvo nos modos de andar (só define a direção)


def _direcao(posicao, alvo) -> np.ndarray:
    d = np.asarray(alvo, dtype=np.float64) - np.asarray(posicao, dtype=np.float64)
    n = np.linalg.norm(d)
    return d / n if n > 1e-12 else np.array([1.0, 0.0, 0.0])


def angulos(posicao, alvo) -> tuple[float, float]:
    """(guinada, arfagem) da direção de vista: guinada a partir do +X, anti-horária vista de cima; arfagem acima do
    horizonte."""
    d = _direcao(posicao, alvo)
    return math.degrees(math.atan2(d[1], d[0])), math.degrees(math.asin(max(-1.0, min(1.0, d[2]))))


def direcao_dos_angulos(guinada: float, arfagem: float) -> np.ndarray:
    g, a = math.radians(guinada), math.radians(arfagem)
    return np.array([math.cos(a) * math.cos(g), math.cos(a) * math.sin(g), math.sin(a)])


def olhar_em_volta(posicao, alvo, d_guinada: float, d_arfagem: float) -> tuple[np.ndarray, np.ndarray]:
    """Gira a vista no lugar. Devolve (posição, alvo novo) com o alvo à mesma distância."""
    p = np.asarray(posicao, dtype=np.float64)
    r = float(np.linalg.norm(np.asarray(alvo, dtype=np.float64) - p)) or DISTANCIA_ALVO
    g, a = angulos(p, alvo)
    a = max(-ARFAGEM_MAXIMA, min(ARFAGEM_MAXIMA, a + d_arfagem))
    return p, p + r * direcao_dos_angulos(g + d_guinada, a)


def andar(posicao, alvo, frente: float, lado: float = 0.0, subir: float = 0.0,
          horizontal: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Anda `frente` m na direção de vista (projetada no plano horizontal na caminhada), `lado` m para a direita e
    `subir` m no Z. Olho e alvo andam juntos (a direção não muda)."""
    p, t = np.asarray(posicao, dtype=np.float64), np.asarray(alvo, dtype=np.float64)
    d = _direcao(p, t)
    if horizontal:
        h = np.array([d[0], d[1], 0.0])
        n = np.linalg.norm(h)
        d = h / n if n > 1e-9 else h
    direita = np.array([d[1], -d[0], 0.0]) if horizontal else np.cross(d, [0.0, 0.0, 1.0])
    n = np.linalg.norm(direita)
    direita = direita / n if n > 1e-9 else direita
    passo = frente * d + lado * direita + np.array([0.0, 0.0, subir])
    return p + passo, t + passo


def piso_abaixo(z_olho: float, topos: Iterable[float], folga: float = 0.05) -> float | None:
    """O piso em que a pessoa está: o topo de laje mais alto até `folga` m acima dos pés (olho − ALTURA_OLHOS). Sem
    laje abaixo, None."""
    pes = z_olho - ALTURA_OLHOS + folga
    abaixo = [z for z in topos if z <= pes]
    return max(abaixo) if abaixo else None


def na_altura_dos_olhos(posicao, alvo, topos: Iterable[float]) -> tuple[np.ndarray, np.ndarray]:
    """Põe o olho a ALTURA_OLHOS sobre o piso de baixo, olhando na horizontal na mesma direção; sem piso, só nivela."""
    p = np.asarray(posicao, dtype=np.float64).copy()
    piso = piso_abaixo(float(p[2]), list(topos))
    if piso is not None:
        p[2] = piso + ALTURA_OLHOS
    g, _a = angulos(posicao, alvo)
    return p, p + DISTANCIA_ALVO * direcao_dos_angulos(g, 0.0)


def velocidade_do_arrasto(deslocamento: float, tamanho: float, maxima: float) -> float:
    """Percurso: velocidade (m/s) proporcional ao afastamento do mouse em relação ao ponto do clique, em fração da
    metade da tela (1 = a máxima), com uma zona morta de 3 % para o clique parado não andar."""
    fracao = deslocamento / max(1.0, tamanho / 2.0)
    if abs(fracao) < 0.03:
        return 0.0
    return maxima * max(-1.0, min(1.0, fracao))


GIRO_CONTINUO = 15.0             # graus por segundo do giro contínuo (uma volta em 24 s)


def girar_em_torno(posicao, alvo, centro, graus: float) -> tuple[np.ndarray, np.ndarray]:
    """Giro contínuo (pedido do Eng. Rodrigo de 28/11/2026, «manter o edifício girando em torno do eixo»): olho e alvo
    giram `graus` em torno do eixo vertical que passa pelo `centro` (o meio do edifício em planta). Para quem olha, o
    edifício gira no sentido horário visto de cima quando `graus` > 0 (a câmera anda no anti-horário)."""
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    cx, cy = float(centro[0]), float(centro[1])

    def gira(q):
        q = np.asarray(q, dtype=np.float64)
        x, y = q[0] - cx, q[1] - cy
        return np.array([cx + c * x - s * y, cy + s * x + c * y, q[2]])
    return gira(posicao), gira(alvo)
