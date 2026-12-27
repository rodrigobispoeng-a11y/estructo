"""A seção do painel π (duplo T): uma mesa sobre duas nervuras iguais (PRE.23, D-3340). Sem Qt. Medidas em m, com x da borda esquerda e y
do fundo, como em `modelo.elementos.SecaoPainel`.
"""
from __future__ import annotations

from dataclasses import dataclass

TOL = 1e-3
MESA_MINIMA = 0.04                   # m: a tela da mesa precisa de cobrimento dos dois lados
BALANCO_MINIMO = 0.05                # m, da face da nervura à borda do painel cortado


class SecaoNaoCoberta(ValueError):
    """O contorno não é um duplo T de duas nervuras iguais; a mensagem diz por quê."""


@dataclass(frozen=True)
class SecaoPi:
    largura: float
    altura: float
    mesa: float                      # espessura da mesa
    entre: float                     # de eixo a eixo das nervuras
    b_baixo: float                   # largura da nervura embaixo
    b_cima: float                    # e junto da mesa

    @property
    def balanco(self) -> float:
        """Da face da nervura, junto da mesa, à borda."""
        return (self.largura - self.entre - self.b_cima) / 2.0

    @property
    def livre(self) -> float:
        """Entre as faces das nervuras, junto da mesa."""
        return self.entre - self.b_cima

    @property
    def nervuras(self) -> tuple[float, float]:
        """x dos eixos."""
        return (self.largura - self.entre) / 2.0, (self.largura + self.entre) / 2.0

    @property
    def largura_minima(self) -> float:
        """A do painel mais estreito que ainda guarda as duas nervuras."""
        return self.entre + self.b_cima + 2.0 * BALANCO_MINIMO

    @property
    def area(self) -> float:
        return self.largura * self.mesa + (self.b_baixo + self.b_cima) * (self.altura - self.mesa)

    @property
    def contorno(self) -> list[tuple[float, float]]:
        a, b = self.nervuras
        t, h, i, s = self.altura - self.mesa, self.altura, self.b_baixo / 2.0, self.b_cima / 2.0
        pontos = [(0.0, h), (0.0, t), (a - s, t), (a - i, 0.0), (a + i, 0.0), (a + s, t), (b - s, t), (b - i, 0.0), (b + i, 0.0),
                  (b + s, t), (self.largura, t), (self.largura, h)]
        return [(round(x, 6), round(y, 6)) for x, y in pontos]

    def cortada(self, largura: float) -> SecaoPi:
        """O painel de borda, cortado igual dos dois lados."""
        return SecaoPi(largura, self.altura, self.mesa, self.entre, self.b_baixo, self.b_cima)

    @property
    def problema(self) -> str:
        if min(self.largura, self.altura, self.entre, self.b_baixo, self.b_cima) <= 0.0:
            return "todas as medidas da seção precisam ser maiores que zero"
        if self.mesa < MESA_MINIMA - 1e-9:
            return f"a mesa precisa de {MESA_MINIMA * 100:.0f} cm ou mais"
        if self.altura <= self.mesa + 0.05:
            return "a nervura precisa descer mais de 5 cm abaixo da mesa"
        if self.b_cima < self.b_baixo - 1e-9:
            return "a nervura precisa ser igual ou mais larga junto da mesa, para sair da fôrma"
        if self.livre < 0.05:
            return "as nervuras se encostam: aumente a distância entre elas"
        if self.balanco < BALANCO_MINIMO - 1e-9:
            return f"a mesa precisa passar {BALANCO_MINIMO * 100:.0f} cm ou mais da face da nervura"
        return ""


def _cortes(contorno, y: float) -> list[float]:
    """x dos cruzamentos do contorno com a horizontal em `y`."""
    xs = []
    for (xa, ya), (xb, yb) in zip(contorno, (*contorno[1:], contorno[0])):
        if (ya - y) * (yb - y) < 0.0:
            xs.append(xa + (xb - xa) * (y - ya) / (yb - ya))
    return sorted(xs)


def _espessura(contorno, x: float) -> float:
    ys = _cortes([(b, a) for a, b in contorno], x)
    if len(ys) != 2:
        raise SecaoNaoCoberta("a mesa não é uma laje só")
    return ys[1] - ys[0]


def ler(contorno) -> SecaoPi:
    """A seção π idealizada do contorno: a mesa pela menor espessura e a nervura pela reta dos lados entre 1/4 e 3/4 da altura dela, sem
    contar chanfros e mísulas."""
    x0, y0 = min(x for x, _y in contorno), min(y for _x, y in contorno)
    pontos = [(x - x0, y - y0) for x, y in contorno]
    b, h = max(x for x, _y in pontos), max(y for _x, y in pontos)
    meia = _cortes(pontos, 0.25 * h + 1.3e-6)
    if len(meia) != 4:
        raise SecaoNaoCoberta(f"a seção tem {len(meia) // 2} nervura(s), e o painel π tem duas")
    mesa = min(_espessura(pontos, x) for x in (1.1e-3, b / 2.0 + 1.3e-6, b - 1.1e-3))
    alma = h - mesa
    baixo, cima = _cortes(pontos, 0.25 * alma + 1.3e-6), _cortes(pontos, 0.75 * alma + 1.3e-6)
    if len(baixo) != 4 or len(cima) != 4 or alma <= 0.0:
        raise SecaoNaoCoberta("as nervuras não vão retas do fundo até a mesa")
    larguras = [(baixo[2 * k + 1] - baixo[2 * k], cima[2 * k + 1] - cima[2 * k]) for k in (0, 1)]
    eixos = [(sum(baixo[2 * k:2 * k + 2]) + sum(cima[2 * k:2 * k + 2])) / 4.0 for k in (0, 1)]
    if max(abs(p - q) for p, q in zip(*larguras)) > TOL or abs(eixos[0] + eixos[1] - b) > 2 * TOL:
        raise SecaoNaoCoberta("as duas nervuras precisam ser iguais e simétricas no painel")
    q, s = larguras[0]
    medidas = b, h, mesa, eixos[1] - eixos[0], q - (s - q) / 2.0, s + (s - q) / 2.0
    secao = SecaoPi(*(round(m, 5) for m in medidas))
    if secao.problema:
        raise SecaoNaoCoberta(secao.problema)
    return secao


def e_pi(contorno) -> bool:
    try:
        ler(contorno)
    except (SecaoNaoCoberta, ValueError, IndexError):
        return False
    return True
