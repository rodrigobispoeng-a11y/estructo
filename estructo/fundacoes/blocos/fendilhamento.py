"""Q.6d: fendilhamento sob cada pilar do bloco com vários pilares (região de introdução de carga, NBR 6118:2023,
21.2; 22.7.3 remete a ela). Sem Qt; kN, m; armaduras em m².

Expressão de Mörsch para a difusão de uma carga concentrada num prisma (Leonhardt e Mönnig, Construções de concreto,
vol. 2; Bastos, Blocos de fundação, UNESP), a mesma do bloco sobre uma estaca (`uma_estaca`, D-250):
T = 0,25·Nd·(1 − a/b), com a a dimensão do pilar e b a largura do prisma de difusão em cada direção.

Hipóteses (D-652, a confirmar):
- o prisma é centrado no pilar; b = o dobro da menor distância do centro do pilar a uma face do bloco naquela
  direção, limitado à distância até o centro do pilar vizinho que fica na faixa do pilar (os prismas de dois pilares
  não se sobrepõem);
- b também fica limitado a 2·h: a difusão a 1:2 até o fundo do bloco (Bastos), mais estreita que o bloco largo;
- só a normal de compressão do pilar entra (Nd > 0); As = T/fyd, em cada direção.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento

FATOR = 0.25


@dataclass(frozen=True)
class FendilhamentoPilar:
    pilar: str
    eixo: str                   # direção da tração (e das barras)
    a: float                    # m, dimensão do pilar
    b: float                    # m, largura do prisma de difusão
    Nd: float                   # kN
    T: float                    # kN
    As: float                   # m²


def calcular(bloco: Bloco, carga: Carregamento) -> list[FendilhamentoPilar]:
    fyd = bloco.fyk * 1000.0 / 1.15
    cont = bloco.contorno
    saida = []
    for p in bloco.pilares:
        e = carga.esforcos.get(p.id)
        nd = 0.0 if e is None else max(e.N, 0.0)
        pts = p.contorno()
        for eixo, k in (("x", 0), ("y", 1)):
            c = (p.x, p.y)[k]
            a = max(q[k] for q in pts) - min(q[k] for q in pts)
            lo, hi = min(q[k] for q in cont), max(q[k] for q in cont)
            b = 2 * min(c - lo, hi - c)
            outro = 1 - k
            meia = (max(q[outro] for q in pts) - min(q[outro] for q in pts)) / 2
            for o in bloco.pilares:
                if o is p:
                    continue
                po = o.contorno()
                mo = (max(q[outro] for q in po) - min(q[outro] for q in po)) / 2
                if abs((o.x, o.y)[outro] - (p.x, p.y)[outro]) < meia + mo:       # na faixa do pilar
                    b = min(b, abs((o.x, o.y)[k] - c))
            b = min(b, 2 * bloco.altura)
            T = FATOR * nd * max(0.0, 1.0 - a / b) if b > 0 else 0.0
            saida.append(FendilhamentoPilar(p.id, eixo, a, b, nd, T, T / fyd))
    return saida


# ------------------------------------------------------------------------- Q.6g: conferência com a pele (D-652, D-654)
ZONA_INICIO = 0.1          # × b, início da zona de tração de fendilhamento abaixo do topo (Leonhardt e Mönnig, vol. 2)
ZONA_FIM = 1.0             # × b, fim da zona (a tração transversal some a uma profundidade da ordem de b)


@dataclass(frozen=True)
class ConferenciaFendilhamento:
    """Decisão do Eng. Rodrigo (D-652, «conferir primeiro»): a armadura de pele das faces que o prisma de difusão
    alcança, na altura da zona de tração, cobre o As do fendilhamento? Se não, estribos horizontais sob o pilar com a
    diferença (`as_estribos`)."""
    fend: FendilhamentoPilar
    faces: int                 # faces laterais com pele que o prisma alcança (0, 1 ou 2)
    zona: float                # m, altura da zona de tração dentro do bloco
    as_pele: float             # m², pele dessas faces na zona
    as_estribos: float         # m², o que falta: estribos horizontais sob o pilar (0 = a pele cobre)

    @property
    def coberto(self) -> bool:
        return self.as_estribos <= 1e-12


def conferir(bloco: Bloco, fends: list[FendilhamentoPilar], as_face: float) -> list[ConferenciaFendilhamento]:
    """Critério (D-654, aprovado pelo Eng. Rodrigo em 27/11/2026):
    - barras da direção x (tração em x) são as de pele das duas faces de normal ±y; contam só as faces que o prisma
      de difusão alcança na outra direção (distância do centro do pilar à face ≤ b da outra direção / 2);
    - a zona de tração vai de 0,1·b a b abaixo do topo (Leonhardt e Mönnig, vol. 2, difusão de carga concentrada),
      cortada na altura do bloco; a pele conta com `as_face` (m²/m) nessa altura;
    - a malha do topo e a de distribuição do fundo não entram (fora da zona)."""
    cont = bloco.contorno
    por = {(f.pilar, f.eixo): f for f in fends}
    pilares = {p.id: p for p in bloco.pilares}
    saida = []
    for f in fends:
        if f.T <= 0:
            saida.append(ConferenciaFendilhamento(f, 0, 0.0, 0.0, 0.0))
            continue
        outro_eixo = "y" if f.eixo == "x" else "x"
        k = 1 if f.eixo == "x" else 0
        p = pilares[f.pilar]
        c = (p.x, p.y)[k]
        lo, hi = min(q[k] for q in cont), max(q[k] for q in cont)
        meia = por[(f.pilar, outro_eixo)].b / 2 if (f.pilar, outro_eixo) in por else 0.0
        faces = sum(1 for dist in (c - lo, hi - c) if dist <= meia + 1e-9)
        zona = max(0.0, min(ZONA_FIM * f.b, bloco.altura) - ZONA_INICIO * f.b)
        as_pele = faces * as_face * zona
        saida.append(ConferenciaFendilhamento(f, faces, zona, as_pele, max(0.0, f.As - as_pele)))
    return saida
