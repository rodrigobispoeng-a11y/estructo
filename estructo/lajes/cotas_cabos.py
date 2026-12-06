"""Cotas de altura dos cabos em planta das lajes protendidas (LP.6, planta de cabos e editor). Sem Qt.

O EAGLPRO do TQS escreve na planta de cabos a altura do eixo do cabo acima do fundo da laje (cm), que é o que a obra
usa para montar os cabos sobre as cadeirinhas (levantamento de 05/12/2026, Parâmetros de cabos, captura 15; exemplo
L_3_7 do TQS, fora do repositório):
- no PERFIL de cada RPU: nos pontos notáveis do traçado (pontas, altos sobre os apoios, baixos nos vãos), uma vez por
  RPU, sobre o cabo do meio do feixe (os blocos _PC1…_PC8 do L_3_7, um por RPU);
- nos CRUZAMENTOS dos cabos das duas direções («Cotas em cruzamentos c/ cabos», ou o «Cotar cruzamentos do cabo» da
  janela Dados de cabos, por cabo): a altura de cada um dos dois cabos, para a obra saber qual passa por cima;
- nas LINHAS ADICIONAIS de cotagem («Linhas adicionais» da aba Cabos, «Cotas em cruzamentos com linhas de cotagem»):
  a altura de cada cabo que a linha corta.

A altura vem de `CaboLaje.alturas` (fração do comprimento, cm do fundo LOCAL), gravada no «Gerar todos» pela elevação
da RPU (`edicao_cabos.alturas_da_elevacao`) e interpolada linearmente entre as estações da elevação
(`edicao_cabos.altura_em`). Hipóteses D-1234: pontos notáveis = pontas e extremos locais do perfil (patamares, pelo
meio); o texto com uma casa decimal e ponto decimal, sem «.0», como as ordenadas da elevação do TQS (L_3_9: «3.5»,
«45.3», «25»).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from estructo.lajes import edicao_cabos as ec
from estructo.modelo import protensao_lajes as pl

Ponto = tuple[float, float]
PERFIL, CRUZAMENTO, LINHA = "perfil", "cruzamento", "linha"
TOLERANCIA_PATAMAR = 0.05      # cm: alturas vizinhas iguais a menos disso formam um patamar (trecho reto do perfil)


@dataclass
class CotaAltura:
    tipo: str                  # PERFIL, CRUZAMENTO ou LINHA
    cabo_id: str
    ponto: Ponto               # m, sobre o eixo do cabo
    altura: float              # cm, do fundo local da laje ao eixo do cabo
    angulo: float              # graus, direção do cabo no ponto (sentido do traçado)

    @property
    def texto(self) -> str:
        return texto_da_altura(self.altura)


def texto_da_altura(h: float) -> str:
    """«17.7», «25», «3.5»: uma casa, ponto decimal, sem «.0» (como as ordenadas do TQS)."""
    t = f"{h:.1f}"
    return t[:-2] if t.endswith(".0") else t


def angulo_em(pontos: Sequence[Ponto], s: float) -> float:
    """Direção (graus) do trecho da polilinha na abscissa s (m)."""
    falta = max(s, 0.0)
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if L >= falta - 1e-12 and L > 0:
            return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        falta -= L
    a, b = pontos[-2], pontos[-1]
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def fracoes_notaveis(alturas: Sequence[tuple[float, float]]) -> list[float]:
    """As frações do comprimento dos pontos notáveis do perfil: as pontas e os extremos locais (alto ou baixo). Um
    patamar (alturas iguais a menos de `TOLERANCIA_PATAMAR`) conta pelo meio dele (HIPÓTESE D-1234)."""
    al = sorted(alturas or [])
    if len(al) < 2:
        return [f for f, _h in al]
    grupos: list[list[tuple[float, float]]] = [[al[0]]]
    for f, h in al[1:]:
        if abs(h - grupos[-1][-1][1]) <= TOLERANCIA_PATAMAR:
            grupos[-1].append((f, h))
        else:
            grupos.append([(f, h)])
    saida = [al[0][0]]
    for k in range(1, len(grupos) - 1):
        antes, g, depois = grupos[k - 1][-1][1], grupos[k][0][1], grupos[k + 1][0][1]
        if (g - antes) * (depois - g) < 0:                  # muda de sentido: alto ou baixo
            saida.append((grupos[k][0][0] + grupos[k][-1][0]) / 2.0)
    saida.append(al[-1][0])
    return saida


def cabo_do_meio(cabos: Sequence) -> list:
    """Um cabo por RPU, o do meio do feixe (o de índice central; avulsos, todos), para as cotas do perfil."""
    por_rpu: dict[str, list] = {}
    for c in cabos:
        por_rpu.setdefault(c.rpu_id or f"avulso:{c.id}", []).append(c)
    saida = []
    for lista in por_rpu.values():
        lista = sorted(lista, key=lambda c: c.indice)
        saida.append(lista[(len(lista) - 1) // 2])
    return saida


def cotas_do_perfil(cabos: Sequence) -> list[CotaAltura]:
    """As alturas nos pontos notáveis do perfil, uma vez por RPU, sobre o cabo do meio (os _PC do TQS)."""
    saida = []
    for c in cabo_do_meio([c for c in cabos if len(c.pontos) >= 2 and c.alturas]):
        L = pl.comprimento_do_cabo(c)
        for f in fracoes_notaveis(c.alturas):
            h = ec.altura_em(c, f)
            if h is not None:
                saida.append(CotaAltura(PERFIL, c.id, ec.ponto_em(c.pontos, f * L), h, angulo_em(c.pontos, f * L)))
    return saida


def cotas_dos_cruzamentos(cabos: Sequence, todos: bool = False) -> list[CotaAltura]:
    """As alturas dos dois cabos em cada cruzamento das direções, quando `todos` («Cotas em cruzamentos c/ cabos»)
    ou quando um dos dois tem «Cotar cruzamentos do cabo»; sem altura de um deles (avulso), nada."""
    por_id = {c.id: c for c in cabos}
    saida = []
    for i in ec.interferencias([c for c in cabos if len(c.pontos) >= 2]):
        if i.tipo not in (ec.CRUZAMENTO, ec.INTERFERENCIA):
            continue
        c1, c2 = por_id[i.ids[0]], por_id[i.ids[1]]
        if not (todos or c1.cotar_cruzamentos or c2.cotar_cruzamentos):
            continue
        for c, h in ((c1, i.alturas[0]), (c2, i.alturas[1])):
            s = ec.abscissa(c.pontos, i.ponto)[0]
            saida.append(CotaAltura(CRUZAMENTO, c.id, tuple(i.ponto), float(h), angulo_em(c.pontos, s)))
    return saida


def cotas_das_linhas(cabos: Sequence, linhas: Sequence) -> list[CotaAltura]:
    """A altura de cada cabo cortado por uma linha adicional de cotagem (`protensao_lajes.LinhaCotagemCabos`), no
    ponto do corte; cabo sem altura (avulso) fica sem cota."""
    saida = []
    for linha in linhas:
        pts = [tuple(p) for p in linha.pontos]
        for c in cabos:
            if len(c.pontos) < 2 or not c.alturas:
                continue
            L = pl.comprimento_do_cabo(c)
            s0 = 0.0
            for a, b in zip(c.pontos, c.pontos[1:]):
                for p, q in zip(pts, pts[1:]):
                    x = ec._cruzamento(a, b, p, q)
                    if x is not None:
                        t = x[0]
                        s = s0 + t * math.dist(a, b)
                        h = ec.altura_em(c, s / L if L > 0 else 0.0)
                        ponto = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                        saida.append(CotaAltura(LINHA, c.id, ponto, float(h), angulo_em(c.pontos, s)))
                s0 += math.dist(a, b)
    return _sem_repetidas(saida)


def _sem_repetidas(cotas: list[CotaAltura], tol: float = 1e-6) -> list[CotaAltura]:
    """O corte num vértice do cabo aparece nos dois trechos: fica um."""
    saida: list[CotaAltura] = []
    for c in cotas:
        if not any(o.cabo_id == c.cabo_id and math.dist(o.ponto, c.ponto) < tol for o in saida):
            saida.append(c)
    return saida


def todas(cabos: Sequence, linhas: Sequence = (), cruzamentos: bool = False, perfil: bool = True) -> list[CotaAltura]:
    """As cotas da planta de cabos: perfil (uma vez por RPU), cruzamentos e linhas adicionais."""
    return ((cotas_do_perfil(cabos) if perfil else []) + cotas_dos_cruzamentos(cabos, cruzamentos)
            + cotas_das_linhas(cabos, linhas))
