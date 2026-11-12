"""Tipos paramétricos do ferro inteligente (P.3b): reto e genérico (com ganchos nas pontas), estribo retangular e
genérico e grampo, cada um gerando o eixo da `barra.Barra`. Sem Qt.

Ganchos como poligonal do eixo: a curva fica nos vértices (o `barra.comprimento` troca cada canto pelo arco de raio
no eixo). Dobra de 90° e de 135° (o "45° interno"): um vértice na ponta da barra e o trecho final com a tangente da
dobra mais a ponta reta. Semicircular: dois vértices de 90° separados por 2r, e o trecho final com r mais a ponta.
Ponta reta mínima (NBR 6118:2023): ganchos das barras, item 9.4.2.3: semicircular 2ø, 45° interno 4ø, ângulo reto
8ø; ganchos de estribos, item 9.4.6.1: semicircular ou 45° interno 5ø e 5 cm, ângulo reto 10ø e 7 cm (D-145).
"""
from __future__ import annotations

import math

from estructo.desenho.barra import Barra, raio_eixo

ANGULOS_GANCHO = (90, 135, 180)
# (múltiplo de ø, mínimo absoluto em m)
_PONTA = {"longitudinal": {180: (2.0, 0.0), 135: (4.0, 0.0), 90: (8.0, 0.0)},
          "estribo": {180: (5.0, 0.05), 135: (5.0, 0.05), 90: (10.0, 0.07)}}


def _positivo(v, nome) -> float:
    if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0):
        raise ValueError(f"{nome} deve ser positivo")
    return float(v)


def ponta_minima(bitola: float, angulo: int, uso: str = "longitudinal") -> float:
    """Ponta reta mínima depois da curva do gancho, em m."""
    _positivo(bitola, "bitola")
    if uso not in _PONTA:
        raise ValueError("uso deve ser longitudinal ou estribo")
    if angulo not in ANGULOS_GANCHO:
        raise ValueError("gancho deve ser de 90, 135 ou 180 graus")
    k, minimo = _PONTA[uso][angulo]
    return max(k * bitola / 1000.0, minimo)


def _gancho(p, d, n, angulo, r, ponta) -> list:
    """Pontos depois do vértice `p` (já na lista) de um gancho: `d` é a direção com que a barra chega em `p`, `n` o
    lado para onde ela volta (unitários e perpendiculares)."""
    if angulo == 90:
        c = r + ponta
        return [(p[0] + n[0] * c, p[1] + n[1] * c)]
    if angulo == 135:
        c = r * math.tan(math.radians(67.5)) + ponta
        w = ((n[0] - d[0]) / math.sqrt(2.0), (n[1] - d[1]) / math.sqrt(2.0))
        return [(p[0] + w[0] * c, p[1] + w[1] * c)]
    q = (p[0] + n[0] * 2 * r, p[1] + n[1] * 2 * r)
    c = r + ponta
    return [q, (q[0] - d[0] * c, q[1] - d[1] * c)]


def _raio(bitola, aco, uso, pino) -> float:
    return raio_eixo(Barra(pontos=((0.0, 0.0), (1.0, 0.0)), bitola=bitola, aco=aco, uso=uso, pino=pino))


def _conferir_gancho(g) -> None:
    if g is not None and g not in ANGULOS_GANCHO:
        raise ValueError("gancho deve ser de 90, 135 ou 180 graus, ou nenhum")


def _conferir_lado(lado) -> None:
    if isinstance(lado, bool) or not isinstance(lado, int) or lado not in (1, -1):
        raise ValueError("lado deve ser 1 ou -1")


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = math.hypot(dx, dy)
    if m < 1e-9:
        raise ValueError("pontos repetidos seguidos")
    return (dx / m, dy / m)


def reto(comprimento: float, bitola: float, aco: str, gancho_inicio: int | None = None,
         gancho_fim: int | None = None, lado: int = 1, uso: str = "longitudinal", pino: float | None = None) -> Barra:
    """Barra reta de (0, 0) a (comprimento, 0) no eixo, com ganchos opcionais voltados para +y (lado=1) ou -y (-1)."""
    comprimento = _positivo(comprimento, "comprimento")
    _conferir_gancho(gancho_inicio)
    _conferir_gancho(gancho_fim)
    _conferir_lado(lado)
    r = _raio(bitola, aco, uso, pino)
    n = (0.0, float(lado))
    pts = [(0.0, 0.0), (comprimento, 0.0)]
    if gancho_fim is not None:
        pts += _gancho(pts[-1], (1.0, 0.0), n, gancho_fim, r, ponta_minima(bitola, gancho_fim, uso))
    if gancho_inicio is not None:
        inicio = _gancho((0.0, 0.0), (-1.0, 0.0), n, gancho_inicio, r, ponta_minima(bitola, gancho_inicio, uso))
        pts = list(reversed(inicio)) + pts
    return Barra(pontos=tuple(pts), bitola=bitola, aco=aco, uso=uso, pino=pino)


def generico(pontos, bitola: float, aco: str, uso: str = "longitudinal", fechada: bool = False,
             pino: float | None = None, gancho_inicio: int | None = None, gancho_fim: int | None = None,
             lado: int = 1) -> Barra:
    """Barra de forma livre pelo eixo. Na barra aberta, ganchos opcionais nas pontas, voltados para a esquerda do
    sentido do desenho (lado=1) ou para a direita (-1), como no `reto`."""
    pts = [tuple(p) for p in pontos]
    _conferir_gancho(gancho_inicio)
    _conferir_gancho(gancho_fim)
    _conferir_lado(lado)
    if (gancho_inicio is not None or gancho_fim is not None) and (fechada or len(pts) < 2):
        raise ValueError("ganchos só nas pontas de uma barra aberta")
    if gancho_inicio is not None or gancho_fim is not None:
        Barra(pontos=tuple(pts), bitola=bitola, aco=aco, uso=uso, pino=pino)    # valida antes de montar
        r = _raio(bitola, aco, uso, pino)
        if gancho_fim is not None:
            t = _unit(pts[-2], pts[-1])
            pts += _gancho(pts[-1], t, (-t[1] * lado, t[0] * lado), gancho_fim, r,
                           ponta_minima(bitola, gancho_fim, uso))
        if gancho_inicio is not None:
            t = _unit(pts[0], pts[1])
            ini = _gancho(pts[0], (-t[0], -t[1]), (-t[1] * lado, t[0] * lado), gancho_inicio, r,
                          ponta_minima(bitola, gancho_inicio, uso))
            pts = list(reversed(ini)) + pts
    return Barra(pontos=tuple(pts), bitola=bitola, aco=aco, uso=uso, fechada=fechada, pino=pino)


def estribo_generico(pontos, bitola: float, aco: str, gancho: int = 135, vertice: int = 0,
                     pino: float | None = None) -> Barra:
    """Estribo de forma livre: `pontos` é o polígono do EIXO (m, 3 ou mais vértices, em qualquer sentido); a barra
    fecha no vértice `vertice` e os dois ganchos saem dele voltados para dentro do polígono."""
    if gancho not in ANGULOS_GANCHO:
        raise ValueError("gancho deve ser de 90, 135 ou 180 graus")
    poli = [tuple(p) for p in pontos]
    Barra(pontos=tuple(poli), bitola=bitola, aco=aco, uso="estribo", fechada=True, pino=pino)   # valida o polígono
    n = len(poli)
    if isinstance(vertice, bool) or not isinstance(vertice, int) or not 0 <= vertice < n:
        raise ValueError("vértice do fecho fora do polígono")
    area2 = sum(poli[k][0] * poli[(k + 1) % n][1] - poli[(k + 1) % n][0] * poli[k][1] for k in range(n))
    if abs(area2) < 1e-12:
        raise ValueError("polígono do estribo sem área")
    s = 1.0 if area2 > 0 else -1.0          # anti-horário: o interior fica à esquerda do sentido de percurso
    ordem = poli[vertice:] + poli[:vertice]
    a = ordem[0]
    r = _raio(bitola, aco, "estribo", pino)
    ponta = ponta_minima(bitola, gancho, "estribo")
    d = _unit(ordem[-1], a)                  # chega em A pelo último lado
    fim = _gancho(a, d, (-d[1] * s, d[0] * s), gancho, r, ponta)
    d = _unit(ordem[1], a)                   # de trás para a frente: chega em A pelo primeiro lado, sentido oposto
    inicio = _gancho(a, d, (d[1] * s, -d[0] * s), gancho, r, ponta)
    pts = list(reversed(inicio)) + ordem + [a] + fim
    return Barra(pontos=tuple(pts), bitola=bitola, aco=aco, uso="estribo", pino=pino)


def estribo_retangular(largura: float, altura: float, bitola: float, aco: str, gancho: int = 135,
                       pino: float | None = None) -> Barra:
    """Estribo fechado de medidas externas `largura` × `altura` (m), canto de baixo à esquerda em (0, 0); os dois
    ganchos ficam no canto de cima à esquerda, voltados para dentro."""
    largura = _positivo(largura, "largura")
    altura = _positivo(altura, "altura")
    if gancho not in ANGULOS_GANCHO:
        raise ValueError("gancho deve ser de 90, 135 ou 180 graus")
    m = bitola / 2000.0
    if largura <= 2 * m or altura <= 2 * m:
        raise ValueError("estribo menor que a bitola")
    x0, y0, x1, y1 = m, m, largura - m, altura - m
    return estribo_generico(((x0, y1), (x1, y1), (x1, y0), (x0, y0)), bitola, aco, gancho=gancho, pino=pino)


def grampo(largura: float, bitola: float, aco: str, gancho: int = 135, pino: float | None = None) -> Barra:
    """Grampo de medida externa `largura` (m) com os dois ganchos para o mesmo lado (+y), pelas regras de estribo."""
    largura = _positivo(largura, "largura")
    eixo = largura - bitola / 1000.0
    if eixo <= 0:
        raise ValueError("grampo menor que a bitola")
    return reto(eixo, bitola, aco, gancho_inicio=gancho, gancho_fim=gancho, uso="estribo", pino=pino)
