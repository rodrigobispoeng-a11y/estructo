"""Peças comuns dos modelos-padrão novos da validação Estructo × TQS (VI.11b e VI.11d, pedidos do Eng. Rodrigo de
13/12/2026 e 20/12/2026): plantas tipo em grupos (versão de 25 pavimentos tipo), seção dos pilares pela carga de cada
lance, blocos pela carga, lajes por painel e o vento da obra-padrão.

Nada aqui é projeto: são dados de ENTRADA de validação, iguais nos dois programas. O pré-dimensionamento serve só para
o edifício alto não sair inteiro «impossível dimensionar»; a comparação é feita pelo placar (`tools/validar_obra.py`).
"""
from __future__ import annotations

import dataclasses
import math

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import CargaAplicada, Laje
from estructo.modelo.vento import CasoVento
from tools.obra_padrao_tqs import CA_X, CA_Y

TF = 9.80665                                  # kN por tf
PE_DIREITO = 3.0                              # m
CARGA_MEDIA = 1.2                             # tf/m² por piso, peso próprio + revestimento + uso (estimativa grosseira)
ESTACA_D, ESTACA_CARGA, ESTACA_L = 0.40, 100.0, 15.0     # m, tf de serviço por estaca, m


def grupos_tipo(tipos: int) -> list[tuple[str, int]]:
    """Nome e repetições das plantas tipo. Até 10 tipos, uma planta «Tipo»; acima, três grupos (Tipo 1, 2, 3) com o
    resto no de baixo, para os pilares afinarem com a altura como num edifício real (seção por planta)."""
    if tipos < 1:
        raise ValueError("pelo menos um pavimento tipo")
    if tipos <= 10:
        return [("Tipo", tipos)]
    terco = tipos // 3
    return [("Tipo 1", tipos - 2 * terco), ("Tipo 2", terco), ("Tipo 3", terco)]


def empilhar(nomes_reps: list[tuple[str, int, str]], cota0: float = 0.0) -> list[Pavimento]:
    """Plantas de baixo para cima a partir da fundação: (nome, repetições, tipo do TQS); pé-direito de 3,00 m."""
    pavs, cota = [], cota0
    for k, (nome, reps, tipo) in enumerate(nomes_reps):
        pe = 0.0 if k == 0 else PE_DIREITO
        if k:
            cota += pe
        pavs.append(Pavimento(nome, cota, pe, tipo, repeticoes=reps))
        cota += PE_DIREITO * (reps - 1)
    return pavs


def pisos_acima(e: Edificio, pav_id: str, morre_id: str) -> int:
    """Quantos pisos o lance que chega à planta `pav_id` carrega: ela e as de cima até a planta em que o pilar morre."""
    ids = [p.id for p in e.pavimentos]
    k0, k1 = ids.index(pav_id), ids.index(morre_id)
    return sum(e.pavimentos[k].repeticoes for k in range(k0, k1 + 1))


def carga_lance(e: Edificio, pilar, pav_id: str, area: float) -> float:
    """Carga de serviço (tf) do lance que chega à planta: área de influência × carga média × pisos."""
    return area * CARGA_MEDIA * pisos_acima(e, pav_id, pilar.morre_pavimento_id)


def lado_pela_carga(nk_tf: float, b: float, minimo: float, fck: float) -> float:
    """Lado h (m, múltiplo de 5 cm, ≥ `minimo`) do pilar b × h para a carga de serviço: Ac ≥ 1,2·γf·Nk/σ, com
    σ = 0,85·fcd + 1,5 %·420 MPa (aço a 2 ‰) e 1,2 da flexão. Só pré-dimensionamento de entrada (não é verificação)."""
    sigma = 0.85 * fck / 1.4 + 0.015 * 420.0                    # MPa
    ac = 1.2 * 1.4 * nk_tf * TF / 1000.0 / sigma                # m²
    return max(minimo, math.ceil(ac / b / 0.05 - 1e-9) * 0.05)


def laje_painel(nome: str, x0: float, y0: float, x1: float, y1: float, h: float, g: float, q: float) -> Laje:
    laje = Laje(nome, contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=h)
    laje.cargas.append(CargaAplicada("Permanente", g * TF))
    laje.cargas.append(CargaAplicada("Variável", q * TF))
    return laje


def blocos_pela_carga(e: Edificio, fund: Pavimento, areas: dict[str, float], minimo: dict[str, int] | None = None) -> None:
    """Um bloco de estacas ø40 (100 tf de serviço, 15 m) sob cada pilar que nasce na fundação, com o menor arranjo em
    malha retangular do catálogo que leva a carga do 1º lance; `minimo`: número mínimo de estacas por pilar."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo.blocos import bloco_sob_pilares
    # só malhas retangulares (filas iguais): o bloco do TQS não tem as defasadas (D-1117)
    disponiveis = sorted(n for n, arr in ar.CATALOGO.items() if n >= 2 and arr[0].tipo == "filas"
                         and len(set(arr[0].forma)) == 1)
    k = 0
    for p in e.pilares:
        if p.nasce_pavimento_id != fund.id or p.nome not in areas:
            continue
        nk = carga_lance(e, p, p.lances[0].pavimento_id, areas[p.nome])
        n = next((m for m in disponiveis if m >= (minimo or {}).get(p.nome, 0) and m * ESTACA_CARGA >= nk), disponiveis[-1])
        k += 1
        bloco = bloco_sob_pilares(e, fund.id, [p.id], ar.CATALOGO[n][0], ESTACA_D, nome=f"B{k}")
        bloco.estacas = [dataclasses.replace(est, comprimento=ESTACA_L) for est in bloco.estacas]
        fund.blocos.append(bloco)


def vento_padrao(e: Edificio) -> None:
    """O vento da obra-padrão (V0 30, S1 = S3 = 1, categoria IV, 4 ângulos, Ca 1,30 em y e 1,00 em x, sem
    excentricidade); classe pela maior dimensão (NBR 6123, 5.3.3: A até 20 m, B até 50 m, C acima)."""
    altura = max(p.cota + PE_DIREITO * (p.repeticoes - 1) for p in e.pavimentos)
    e.vento.v0, e.vento.origem_v0 = 30.0, "obra-padrão (isopleta de Cuiabá)"
    e.vento.s1, e.vento.s3, e.vento.categoria = 1.0, 1.0, "IV"
    e.vento.classe = "C" if altura > 50.0 else "B"
    e.vento.excentricidade = 0.0
    e.vento.casos = [CasoVento(math.radians(a), ca=CA_Y if a in (90.0, 270.0) else CA_X)
                     for a in (90.0, 270.0, 0.0, 180.0)]


def poligono_girado(b: float, h: float, graus: float) -> list[tuple[float, float]]:
    """Retângulo b × h centrado no ponto de inserção e girado de `graus` (anti-horário), vértices relativos ao ponto
    (eixos globais), como a seção «Poligonal» por planta do Estructo; a ponte o leva como «R b/h ANG» (PB.8)."""
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    cantos = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)]
    return [(u * c - v * s, u * s + v * c) for u, v in cantos]


def argumentos(argv: list[str]) -> tuple[int, list[str]]:
    """`--tipos N` (padrão 5) e os argumentos posicionais (destino)."""
    tipos, resto, k = 5, [], 1
    while k < len(argv):
        if argv[k] == "--tipos":
            tipos, k = int(argv[k + 1]), k + 2
            continue
        if not argv[k].startswith("--"):
            resto.append(argv[k])
        k += 1
    return tipos, resto
