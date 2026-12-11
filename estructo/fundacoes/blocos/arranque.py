"""Q.5d3: arranque do pilar vindo do dimensionamento do pilar (D-204 respondida; contrato `estructo.pilares.contrato`).
Sem Qt; kN, m, MPa.

O `ArranquePilar` traz as barras da base do 1º lance em coordenadas globais do edifício e, por combinação de ELU, a
força no aço de cada barra (As·σs no plano de equilíbrio do ELU, NBR 6118:2023, 17.2.2; tração negativa). O bloco tem
sistema local com eixos paralelos aos globais e origem escolhida pelo usuário (`blocos.contrato`): a passagem é só a
translação pela posição global da origem do bloco (barras e zona comprimida do ELU, Q.5d4). As forças são escalares
e não mudam.

O transporte dos esforços entre o centroide do pilar (onde a frente de pilares os dá) e o ponto de referência do
`PilarNoBloco` não precisa de conta aqui: a treliça B3 usa as barras na posição real e tira a resultante de
compressão por diferença dos esforços do bloco no ponto de referência (estática, ver `bielas.montar`); a coerência
das duas origens é conferida pela posição dessa resultante, que tem de cair dentro da seção.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.pilares import contrato as pc


def no_bloco(arr: pc.ArranquePilar, origem: tuple[float, float] = (0.0, 0.0)) -> pc.ArranquePilar:
    """Barras do arranque no sistema local do bloco (translação de −origem; eixos paralelos aos globais)."""
    x0, y0 = origem
    t = lambda p: (p[0] - x0, p[1] - y0)
    zonas = {c: replace(z, origem=t(z.origem),
                        linha_neutra=None if z.linha_neutra is None else tuple(t(p) for p in z.linha_neutra),
                        poligonos=tuple(tuple(t(p) for p in pl) for pl in z.poligonos),
                        furos=tuple(tuple(t(p) for p in pl) for pl in z.furos),
                        ponto_rc=None if z.ponto_rc is None else t(z.ponto_rc))
             for c, z in getattr(arr, "zonas", {}).items()}
    return replace(arr, barras=tuple(replace(b, x=b.x - x0, y=b.y - y0) for b in arr.barras), zonas=zonas,
                   origem=t(arr.origem))


def dos_pilares(pilares, origem: tuple[float, float] = (0.0, 0.0)) -> tuple[dict, list[str]]:
    """Arranques dos pilares do bloco (id → ArranquePilar no sistema do bloco) e avisos. Pilar cujos esforços da base
    passam da capacidade (`SemEquilibrioNaBase`) fica de fora com aviso: a treliça usa para ele a tensão linear
    provisória e a seção do pilar tem de ser revista antes do bloco."""
    saida, avisos = {}, []
    for p in pilares:
        try:
            saida[p.id] = no_bloco(pc.arranque(p), origem)
        except pc.SemEquilibrioNaBase as erro:
            avisos.append(f"pilar {p.id}: arranque sem equilíbrio na base ({erro}); rever a seção do pilar")
    return saida, avisos


def do_processamento(edificio, pilares, pavimento_id: str, bloco, contrato, gama_n: float = 1.0) -> tuple[dict, list]:
    """D-2070 (OBRA-7, 11/12/2026): arranques dos pilares do bloco vindos do processamento dos pilares do global
    (`pilares.processamento.ProcessamentoPilares`), id do pilar no `contrato` → `ArranquePilar` no sistema do bloco.
    Antes o global não passava o resultado dos pilares aos blocos e todo arranque tracionado saía «sem a armadura do
    pilar dimensionada», mesmo com os pilares calculados no mesmo processamento.

    Seção: a armada do lance do pilar na planta do bloco (sem ela, o mais baixo), `Escolha.secao` (eixos da
    calculadora, centroide na origem, `pilares.dimensionamento`), com o centroide no ponto de referência do
    `PilarNoBloco` (o centroide da seção, D-216) e girada do ângulo do pilar mais o giro da calculadora menos o ângulo
    do bloco. As forças saem por combinação, dos esforços que a treliça usa (`ArranquePilar.com_esforcos`). Fica de
    fora, com o arranque provisório de antes: o apoio na planta sem pilar (D-1674), o pilar sem processamento ou com
    o lance recusado."""
    from estructo.pilares.dimensionamento import geometria_do_lance
    saida, avisos = {}, []
    por_id = {p.id: p for p in edificio.pilares}
    proc = getattr(pilares, "pilares", None) or {}
    for pid, pnb in zip(bloco.pilares, contrato.pilares):
        pilar = por_id.get(pid)
        pp = proc.get(pid)
        if pilar is None or pp is None or getattr(pilar, "apoio_na_planta", False):
            continue
        lances = [la for la in pp.lances if getattr(getattr(la.resultado, "escolha", None), "secao", None) is not None]
        if not lances:
            continue
        no_bloco_ = [la for la in lances if la.lance_id.partition("#")[0] == pavimento_id]
        la = min(no_bloco_ or lances, key=lambda la: la.cota_base)
        lance = pilar.lance(la.lance_id.partition("#")[0]) or (pilar.lances[0] if pilar.lances else None)
        if lance is None:
            continue
        try:
            giro = geometria_do_lance(pilar, lance)[5]
        except (ValueError, KeyError, IndexError) as erro:
            avisos.append(f"pilar {pnb.id}: arranque sem a geometria do lance ({erro})")
            continue
        rot = math.degrees(float(pilar.angulo)) + giro - math.degrees(float(bloco.angulo))
        saida[pnb.id] = pc.arranque_da_secao(pnb.id, la.cota_base, la.resultado.escolha.secao, pnb.x, pnb.y, rot,
                                             gama_n)
    return saida, avisos
