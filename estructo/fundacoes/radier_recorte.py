"""SE.4g (25/12/2026, D-2852): o reforço de momento do radier junto de um recorte do contorno (canto reentrante, borda inclinada). Sem Qt; m e kN·m/m.

O pico de momento fica no vértice reentrante, e a faixa dele, em volta das linhas da malha de cálculo, passa um pouco da borda. A regra é a da laje
maciça recortada, a do TQS (D-2914): barras retas paralelas aos eixos, de concreto a concreto, em faixas separadas onde o contorno muda.
1. As linhas vizinhas ficam juntas enquanto o retângulo delas, dentro do concreto, contém os trechos de todas; senão, começa outra faixa.
2. A faixa acaba a um cobrimento da borda paralela a ela. O momento da largura que sai entra na que fica: a força total é a mesma.
3. As barras passam do vértice com al = d (17.4.2.2) mais ℓb, como todo reforço, e têm gancho onde a borda chega antes.
Sem barra inclinada no canto, como nas lajes e nos furos do radier.
"""
from __future__ import annotations

from dataclasses import replace

from estructo.fundacoes import radier as ra

FOLGA = 0.05                   # m: o que um trecho pode passar da borda inclinada sem abrir outra faixa


def _limites(zona) -> tuple[float, float, float, float]:
    return (min(z.s0 for z in zona), max(z.s1 for z in zona),
            min(z.t - z.largura / 2.0 for z in zona), max(z.t + z.largura / 2.0 for z in zona))


def _encaixar(zona, borda, direcao: str, cobrimento: float, folga: float) -> list | None:
    """Os trechos da zona cortados na borda; None se algum passa dela mais que `folga` ao longo das barras."""
    s0, s1, t0, t1 = _limites(zona)
    linhas = sorted({z.t for z in zona})
    # o concreto ao lado das linhas, na extensão dos trechos delas; `folga` tira a ponta que toca a borda inclinada
    meio_s, recuo = (s0 + s1) / 2.0, min(folga, 0.25 * (s1 - s0))
    outra = "y" if direcao == "x" else "x"
    # a linha em cima da borda paralela a ela vale pelo lado que tem concreto
    lados = (ra._no_concreto([borda], outra, t + passo, (s0 + recuo, s1 - recuo)) for t in linhas for passo in (0.0, -0.01, 0.01))
    a, b = next((z for z in lados if z is not None), (0.0, 0.0))
    if linhas[0] < a - 1e-6 or linhas[-1] > b + 1e-6:
        return None
    c0 = max(t0, a + cobrimento) if a > t0 - cobrimento else t0
    c1 = min(t1, b - cobrimento) if b < t1 + cobrimento else t1
    if c1 - c0 < 0.05:
        return None
    livre = ra._no_concreto([borda], direcao, meio_s, (c0, c1))
    if livre is None or s0 < livre[0] - folga - 1e-9 or s1 > livre[1] + folga + 1e-9:
        return None
    fator = (t1 - t0) / (c1 - c0)
    saida = []
    for z in zona:
        u0, u1 = max(z.t - z.largura / 2.0, c0), min(z.t + z.largura / 2.0, c1)
        v0, v1 = max(z.s0, livre[0]), min(z.s1, livre[1])
        if u1 - u0 > 1e-6 and v1 - v0 > 1e-6:
            saida.append(replace(z, t=(u0 + u1) / 2.0, largura=u1 - u0, s0=v0, s1=v1, m={f: m * fator for f, m in z.m.items()},
                                 m_freq={f: m * fator for f, m in z.m_freq.items()}))
    return saida or None


def repartir(zona: list, borda, direcao: str, cobrimento: float) -> list[list]:
    """A zona de um reforço em partes que cabem no concreto. Sem recorte no caminho, a própria zona; a parte que não cabe de jeito nenhum volta como
    está, e `radier._reforco` avisa."""
    from shapely.geometry import Polygon, box
    s0, s1, t0, t1 = _limites(zona)
    j = 1 if direcao == "x" else 0
    t0, t1 = max(t0, min(q[j] for q in borda) + cobrimento), min(t1, max(q[j] for q in borda) - cobrimento)
    if Polygon(borda).buffer(1e-6).contains(box(s0, t0, s1, t1) if direcao == "x" else box(t0, s0, t1, s1)):
        return [zona]
    partes, atual, pronta = [], [], None
    for t in sorted({z.t for z in zona}):
        linha = [z for z in zona if z.t == t]
        junto = _encaixar(atual + linha, borda, direcao, cobrimento, FOLGA)
        if junto is None and atual:
            partes.append(pronta)
            atual, junto = [], _encaixar(linha, borda, direcao, cobrimento, FOLGA)
        atual = atual + linha
        # uma linha só junto da borda inclinada: a faixa perde a ponta, até a meia largura dela
        pronta = junto or _encaixar(linha, borda, direcao, cobrimento, max(FOLGA, max(z.largura for z in linha))) or atual
    return [*partes, pronta]


__all__ = ["repartir"]
