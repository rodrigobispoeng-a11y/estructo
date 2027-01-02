"""O travejamento lançado no modelo (MET.14l2h) na verificação da barra de dois perfis pelas costas: quantas peças há no trecho, a maior distância entre elas e a
ligação de cada uma. Sem ele, a conta supõe a menor quantidade que a norma aceita (D-3501)."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lig
from estructo.aco import monossimetricas as mono
from estructo.aco import travessas as tr
from estructo.aco.cantoneira_dupla import CHAPA
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps

NA_PONTA = 0.01                     # m: a peça neste nó já é da ligação da ponta
LIGACAO = "Ligação do travejamento"


@dataclass(frozen=True)
class NaBarra:
    """O que há entre os dois perfis num trecho da barra."""
    nomes: tuple[str, ...]
    quantas: int
    passo: float                     # m, o maior espaço sem peça, com as pontas do trecho
    soldada: bool                    # todas
    entre_as_costas: bool
    perna: float = 0.0               # mm; 0 = a mínima
    eletrodo: str = "E70XX"
    parafuso: float = 0.0            # mm, o menor
    classe: str = ""
    comprimento: float = CHAPA       # mm ao longo da barra, o menor das soldadas
    borda: float = CHAPA / 2         # mm do furo à borda da chapa, ao longo da barra, o menor
    com_solda: bool = True           # alguma é soldada


def no_modelo(edificio) -> dict[str, list]:
    """barra → [(ligação, [o meio de cada chapa, m], a solda ou o grupo de parafusos, a menor medida das chapas ao longo da barra e a menor borda, mm)]."""
    saida = defaultdict(list)
    chapas = {c.id: c for c in edificio.chapas_metalicas}
    presas = {x.id: x for x in (*edificio.soldas_metalicas, *edificio.parafusos_metalicos)}
    for x in edificio.ligacoes_metalicas:
        if x.tipo != lm.TRAVEJAMENTO or len(x.pecas) != 1:
            continue
        dela = [chapas[i] for i in x.criadas.values() if i in chapas]
        como = next((presas[i] for i in x.criadas.values() if i in presas), None)
        if dela and como is not None:
            meios = [np.mean([c.ponto(*q) for q in c.contorno], axis=0) for c in dela]
            us = [[q[0] for q in c.contorno] for c in dela]
            furos = [(c, float((np.array(p) - c.ponto(0.0, 0.0)) @ np.array(c.u))) for c in dela for p in getattr(como, "lugares", ())]
            bordas = [min(s - min(q[0] for q in c.contorno), max(q[0] for q in c.contorno) - s) for c, s in furos]
            saida[x.pecas[0]].append((x, meios, como, 1000 * min(max(u) - min(u) for u in us), 1000 * min((b for b in bordas if b > 0), default=CHAPA / 2000)))
    return saida


def da_peca(lancados: list, inicio, fim) -> NaBarra | None:
    """As do trecho reto de `inicio` a `fim` (m); nenhuma, se só há nos outros trechos ou no nó."""
    from estructo.aco.fabricacao import PARAFUSOS
    eixo, L = np.asarray(fim) - np.asarray(inicio), math.dist(inicio, fim)
    onde, usados = [], []
    for x, meios, como, medida, borda in lancados:
        aqui = [s for m in meios if NA_PONTA < (s := float((m - inicio) @ eixo) / L) < L - NA_PONTA]
        if aqui:
            onde += aqui
            usados.append((x, como, medida, borda))
    if not usados:
        return NaBarra(tuple(x.nome for x, *_ in lancados), 0, L, True, True) if lancados else None
    s = [0.0, *sorted(onde), L]
    lugares = [b for a, b in zip(s, s[1:-1]) if b - a > NA_PONTA]                       # as das duas faces contam uma vez
    soldas = [c for _x, c, *_ in usados if isinstance(c, ps.SoldaMetalica)]
    parafusos = [c for _x, c, *_ in usados if not isinstance(c, ps.SoldaMetalica)]
    fino = min(parafusos, key=lambda g: PARAFUSOS[g.diametro][0], default=None)
    return NaBarra(tuple(x.nome for x, *_ in usados), len(lugares), max(b - a for a, b in zip(s, s[1:])), not parafusos,
                   all(x.parametros.get("peca", lm.AUTOMATICO) in (lm.AUTOMATICO, lm.ENTRE_AS_COSTAS) for x, *_ in usados),
                   min((c.perna for c in soldas), default=0.0), soldas[0].eletrodo if soldas else "E70XX",
                   PARAFUSOS[fino.diametro][0] if fino else 0.0, fino.classe if fino else "",
                   min((m for _x, c, m, _b in usados if c in soldas), default=CHAPA), min(b for *_, b in usados), bool(soldas))


def compressao(s, aco, lx: float, ly: float, lz: float | None, t: NaBarra) -> ba.Resistencia:
    """5.3.6 com o que está lançado. O parafuso vale com aperto normal: o modelo não diz que é protendido."""
    try:
        return mono.compressao_composta(s, aco, lx, ly, t.passo, lz, aperto_normal=not t.soldada, quantidade=t.quantas)
    except ba.NaoPrevisto as erro:
        raise ba.NaoPrevisto(f"{erro}. Aumente a quantidade do travejamento {' e '.join(t.nomes)}") from None


def nota(s, t: NaBarra, comprimida: bool) -> str:
    n, nomes = t.quantas, " e ".join(t.nomes)
    if not n:
        texto = f"O travejamento {nomes} não tem nenhuma peça entre as pontas deste trecho."
    else:
        texto = f"O travejamento {nomes} entra na conta: {n} peça{'s' if n > 1 else ''} no trecho, a até {t.passo:.2f} m uma da outra e das pontas".replace(".", ",")
        texto += ", soldadas." if t.soldada and n > 1 else ", soldada." if t.soldada else ", com parafusos de aperto normal."
    if not comprimida and t.passo > mono.ESBELTEZ_COMPONENTE * s.rmin_componente:
        texto += f" Faltam peças: à tração, a distância não passa de {mono.ESBELTEZ_COMPONENTE * s.rmin_componente:.2f} m (5.2.8.2).".replace(".", ",", 1)
    return texto


def na_ligacao(s, aco, ly: float, t: NaBarra, n, v) -> tuple[int, list[lig.Conferencia]] | str:
    """(a combinação de maior força, as conferências da chapa nela); ou por que não há. `n` e `v`: a compressão e o cortante de cada combinação, kN; o cortante é o que tende a
    correr um perfil sobre o outro, e a força junta os dois. `ly`: o comprimento de flambagem em torno de y; o número de chapas já se conferiu em `compressao`."""
    if not t.entre_as_costas:
        return "a ligação das peças por fora dos perfis não se verifica"
    if t.com_solda and t.comprimento < CHAPA - 0.5:
        return f"a conta da solda pede chapa de {CHAPA:.0f} mm ao longo da barra"
    perna = t.perna or lig.perna_minima(1000 * min(max(s.tw, s.tf), s.folga))
    try:
        forcas = [tr.forca_na_espacadora(s, ly, t.passo, max(float(a), 0.0), float(b), not t.soldada) for a, b in zip(n, v)]
        pior = max(range(len(forcas)), key=forcas.__getitem__)
        contas = []
        if t.parafuso:
            contas += tr.contas_da_espacadora(s, aco, forcas[pior], t.parafuso, t.classe or "ASTM A325", protendido=False, chapa=min(CHAPA, 2 * t.borda))
        if t.com_solda:
            contas += tr.contas_da_espacadora(s, aco, forcas[pior], perna=perna, eletrodo=t.eletrodo.removesuffix("XX"))
    except (ValueError, ba.NaoPrevisto) as erro:
        return str(erro)
    return pior, [c for c in contas if not c.disposicao]
