"""Cotagem automática dos eixos de locação (pedidos do Eng. Rodrigo, 21/11/2026): cotas entre eixos (em cadeia) e
cota acumulada, abaixo dos eixos verticais e à esquerda dos horizontais. Sem Qt.

Cota acumulada (como ele descreveu): eixo de origem = o primeiro (1 e A); para cada eixo seguinte, uma cota que mede a
distância acumulada até a origem, todas na mesma linha, com o estilo próprio `modo_cota = "acumulada"` (seta alongada
só no eixo medido, texto à direita dela; ver `cotas._cota_acumulada`).

Cada cota é linear e paramétrica: os pontos medidos são amarrados às pontas dos eixos ("<id>|n2x<k>", ver
`cotas.mapa_de_ancoras`), então a cota acompanha o eixo movido. Posição das linhas (hipótese D-452): a primeira linha a
`afastamento_mm` da ponta do eixo para dentro do desenho, as seguintes a cada `passo_mm`, em mm de papel.
Eixos inclinados ficam de fora (cota alinhada não entra nesta fatia).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo.elementos import orientacao_do_eixo

Ponto = tuple[float, float]


@dataclass(frozen=True)
class CotaDeEixo:
    pontos: tuple[Ponto, Ponto, Ponto]      # medido 1, medido 2, posição da linha
    orientacao: str                         # "horizontal" (eixos verticais) ou "vertical" (eixos horizontais)
    ancoras: tuple[str, str]
    acumulada: bool                         # True: medida da origem (1º ponto) até o eixo (2º ponto); False: elo da cadeia


def _ponta(eixo, menor_em: int) -> int:
    """Índice da ponta com a menor coordenada `menor_em` (0 = x, 1 = y)."""
    return 0 if eixo.pontos[0][menor_em] <= eixo.pontos[1][menor_em] else 1


def cotas_dos_eixos(eixos, *, cadeia: bool = True, acumulada: bool = True, metros_por_mm: float = 0.05,
                    afastamento_mm: float = 6.0, passo_mm: float = 6.0,
                    niveis: dict[tuple[str, bool], float] | None = None) -> list[CotaDeEixo]:
    """`metros_por_mm` = escala/1000 (1:50 → 0,05 m por mm de papel). `niveis`: posição já usada da linha de cada
    espécie ((orientação, acumulada) → coordenada), para refazer as cotas no mesmo lugar."""
    saida: list[CotaDeEixo] = []
    for ori, eixo_c, eixo_l, sentido in (("Vertical", 0, 1, "horizontal"), ("Horizontal", 1, 0, "vertical")):
        grupo = sorted((x for x in eixos if len(x.pontos) == 2 and orientacao_do_eixo(x) == ori),
                       key=lambda x: x.pontos[0][eixo_c])
        if len(grupo) < 2:
            continue
        pontas = [(_ponta(x, eixo_l), x) for x in grupo]
        base = min(x.pontos[k][eixo_l] for k, x in pontas)
        linhas: list[tuple[list, bool]] = []
        if acumulada:                                   # perto da bolha: uma linha só, do eixo de origem a cada eixo
            linhas.append(([(pontas[0], p) for p in pontas[1:]], True))
        if cadeia:                                      # para dentro: a cadeia entre eixos vizinhos
            linhas.append(([(a, b) for a, b in zip(pontas, pontas[1:])], False))
        for j, (pares, acum) in enumerate(linhas):
            nivel = (niveis or {}).get((sentido, acum), base + (afastamento_mm + j * passo_mm) * metros_por_mm)
            for (ka, a), (kb, b) in pares:
                pa, pb = a.pontos[ka], b.pontos[kb]
                pos = ((pa[0] + pb[0]) / 2, nivel) if eixo_l == 1 else (nivel, (pa[1] + pb[1]) / 2)
                saida.append(CotaDeEixo((tuple(pa), tuple(pb), pos), sentido,
                                        (f"{a.id}|n2x{ka}", f"{b.id}|n2x{kb}"), acum))
    return saida


def e_cota_de_eixo(desenho) -> bool:
    """Cota feita pela cotagem dos eixos: linear com todas as âncoras em pontas de eixo."""
    ancoras = list(getattr(desenho, "ancoras", None) or [])
    return (getattr(desenho, "tipo", "") == "Cota linear" and len(ancoras) == 2
            and all(a and a.split("|", 1)[-1].startswith("n2x") for a in ancoras))


def configuracao_das_cotas(cotas) -> tuple[bool, bool, dict[tuple[str, bool], float]]:
    """(cadeia, acumulada, níveis) das cotas de eixo existentes de uma planta, para refazê-las iguais."""
    niveis: dict[tuple[str, bool], float] = {}
    for d in cotas:
        acum = getattr(d, "modo_cota", "") == "acumulada"
        pos = d.pontos[2]
        niveis.setdefault((d.orientacao, acum), pos[1] if d.orientacao == "horizontal" else pos[0])
    return (any(not k[1] for k in niveis), any(k[1] for k in niveis), niveis)
