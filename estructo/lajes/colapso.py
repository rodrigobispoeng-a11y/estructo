"""Armadura contra colapso progressivo da laje lisa maciça (L.7c3, 29/11/2026; decisão do Eng. Rodrigo na D-495 item 4,
hipóteses na D-496). Sem Qt; m na planta, cm² nas áreas, mm nas bitolas.

NBR 6118:2023, 19.5.4: fyd·As,ccp ≥ 1,5·FSd, com As,ccp a soma das barras inferiores que cruzam as faces do pilar
(cada barra que atravessa o pilar cruza duas faces opostas). Quando a positiva que já cruza não basta (o caso do Piso 1
do edifício de teste: 12 ø 8 = 6,03 cm² contra 16,5 a 18,3 cm²), o TQS põe barras de baixo adicionais sobre o pilar.
Regra adotada (D-496):

1. Falta = As,ccp necessária − As,ccp das barras que já cruzam (`puncao.do_modelo.positivo_sobre`); só ela é completada
   (o objetivo do Eng. Rodrigo: não sobrar aço).
2. Barras retas nas duas direções, dentro da largura do pilar, com nx e ny diferindo no máximo de uma (a que sobra vai
   para a face mais larga; empate, x); N = nx + ny o menor que completa a falta: Σ n·(faces cruzadas)·As,φ ≥ falta.
3. Bitola: a da lista do critério que dá a menor massa de aço (Σ n·As,φ·C); empate, menos barras. Com o critério
   `puncao_colapso_max_barras` (padrão 3, pedido de 30/11/2026), só as bitolas com no máximo esse número de barras por
   direção (a bitola sobe para diminuir o número de barras).
4. Cabem na face: as barras que já cruzam mais as adicionais, n·φmáx + (n − 1)·ah ≤ largura da face, com
   ah = máx(20 mm; φ; 1,2·dmáx) (18.3.2.2, como as vigas; dmáx = 19 mm, brita 1, hipótese).
5. Comprimento: o pilar mais, de cada lado, o C′ (2d da face, 19.5.4: a barra ancorada além do contorno C′) e ℓb
   (9.4.2.4, boa aderência, sem a redução de As,calc/As,ef: conservador), em cm inteiros para cima.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc

PAPEL = "contra colapso progressivo"
DMAX_MM = 19.0                         # brita 1 (hipótese, D-496 item 4)
DENSIDADE_ACO = 7850.0                 # kg/m³


def area(phi_mm: float) -> float:
    """cm²."""
    return math.pi * phi_mm ** 2 / 400.0


@dataclass(frozen=True)
class SolucaoColapso:
    bitola: float          # mm
    nx: int                # barras paralelas a x (cruzam as faces verticais)
    ny: int
    cx: int                # cm, comprimento das barras em x
    cy: int
    area: float            # cm², o que as adicionais somam no As,ccp
    massa: float           # kg

    @property
    def texto(self) -> str:
        phi = f"{self.bitola:g}".replace(".", ",")
        return f"{self.nx} ø {phi} C={self.cx} em x e {self.ny} ø {phi} C={self.cy} em y"


def ah(phi_mm: float, dmax_mm: float = DMAX_MM) -> float:
    """mm, espaçamento livre mínimo (18.3.2.2)."""
    return max(20.0, phi_mm, 1.2 * dmax_mm)


def cabe(n: int, phi_mm: float, largura_m: float, dmax_mm: float = DMAX_MM) -> bool:
    """Item 4: n barras de φmáx com o espaçamento livre mínimo entre elas cabem na largura da face."""
    return n <= 1 or n * phi_mm + (n - 1) * ah(phi_mm, dmax_mm) <= largura_m * 1000.0 + 1e-6


def comprimento_cm(largura_pilar_m: float, d_m: float, phi_mm: float, fck: float, aco: str = "CA-50") -> int:
    """Item 5: pilar + 2·(2d + ℓb)."""
    lb = anc.lb(fck, phi_mm, aco, True) / 1000.0
    return int(math.ceil((largura_pilar_m + 2.0 * (2.0 * d_m + lb)) * 100.0 - 1e-6))


def barras_contra_colapso(falta: float, bx: float, by: float, faces_x: int, faces_y: int, existentes_x: tuple,
                          existentes_y: tuple, d: float, fck: float, bitolas, aco: str = "CA-50",
                          dmax_mm: float = DMAX_MM, max_por_direcao: int = 0) -> SolucaoColapso | None:
    """A solução de menor massa (itens 2 a 5), ou None se nada falta ou nenhuma bitola cabe. `max_por_direcao` > 0
    (critério `puncao_colapso_max_barras`, pedido do Eng. Rodrigo de 30/11/2026: «aumente a bitola para diminuir o
    número de barras»): as bitolas que pedem mais barras que isso numa direção ficam de fora (se nenhuma atende, vale
    a de menos barras).

    falta: cm²; bx, by: dimensões do pilar (m); faces_x: faces cruzadas por uma barra em x (2 no pilar interno);
    existentes_x: (n, φ mm) das barras de baixo em x que já cruzam cada face; d: m (média de dx e dy)."""
    if falta <= 1e-9:
        return None
    melhor, candidatas = None, []
    for phi in sorted(float(b) for b in bitolas):
        a = area(phi)
        for n in range(2 if faces_x and faces_y else 1, 200):
            if faces_x and faces_y:
                maior, menor = (n + 1) // 2, n // 2
                nx, ny = (maior, menor) if by >= bx - 1e-9 else (menor, maior)
            else:
                nx, ny = (n, 0) if faces_x else (0, n)
            soma = (nx * faces_x + ny * faces_y) * a
            if soma + 1e-9 < falta:
                continue
            if not (cabe(existentes_x[0] + nx, max(phi, existentes_x[1]), by, dmax_mm)
                    and cabe(existentes_y[0] + ny, max(phi, existentes_y[1]), bx, dmax_mm)):
                n = None
            break
        else:
            n = None
        if n is None:
            continue
        cx, cy = comprimento_cm(bx, d, phi, fck, aco), comprimento_cm(by, d, phi, fck, aco)
        massa = (nx * cx + ny * cy) / 100.0 * a / 1e4 * DENSIDADE_ACO
        sol = SolucaoColapso(phi, nx, ny, cx, cy, soma, massa)
        candidatas.append(sol)
        if melhor is None or (round(sol.massa, 6), sol.nx + sol.ny) < (round(melhor.massa, 6), melhor.nx + melhor.ny):
            melhor = sol
    if max_por_direcao > 0 and candidatas:
        dentro = [c for c in candidatas if max(c.nx, c.ny) <= max_por_direcao]
        if dentro:
            return min(dentro, key=lambda c: (round(c.massa, 6), c.nx + c.ny))
        return min(candidatas, key=lambda c: (max(c.nx, c.ny), round(c.massa, 6)))
    return melhor


def posicoes(sol: SolucaoColapso, pilar_nome: str, caixa: tuple, limites: tuple | None = None) -> list:
    """`armacao.PosicaoLaje` das adicionais (item 5): barras retas centradas no pilar, distribuídas na largura dele
    (1ª e última a s/2 das faces, s = largura/n). caixa = (x0, x1, y0, y1) do pilar; limites = (x0, x1, y0, y1) do
    painel, que a barra não passa."""
    from estructo.lajes import armacao as am
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import nervurada as nv
    from estructo.puncao.do_modelo import chave_colapso
    x0, x1, y0, y1 = caixa
    saida = []
    for d, n, c in (("x", sol.nx, sol.cx), ("y", sol.ny, sol.cy)):
        if n <= 0:
            continue
        (u0, u1), (t0, t1) = ((x0, x1), (y0, y1)) if d == "x" else ((y0, y1), (x0, x1))
        meio = (u0 + u1) / 2.0
        a, b = meio - c / 200.0, meio + c / 200.0
        if limites is not None:
            l0, l1 = (limites[0], limites[1]) if d == "x" else (limites[2], limites[3])
            if a < l0:
                a, b = l0, l0 + c / 100.0
            if b > l1:
                a, b = l1 - c / 100.0, l1
        s = round((t1 - t0) / n, 4)
        # desenho: a barra representativa no eixo do pilar e a linha da distribuição a 1/4 da barra em x (à esquerda)
        # e a 3/4 da barra em y (em cima); as chamadas do outro lado do pilar (`aplicacoes.laje_desenho._ferro`)
        faixa = nv._faixa_da_regiao(d, a, b, t0, t1, s, (t0 + t1) / 2.0, 0.25 if d == "x" else 0.75)
        faixa.largura_pilar = u1 - u0
        faixa.quantidade = n
        faixa.chave = chave_colapso(pilar_nome, d)
        faixa.parcial = True
        saida.append(am.PosicaoLaje(0, PAPEL, dm.INFERIOR, d, sol.bitola, s, [0, c, 0], [faixa]))
    return saida
