"""Cotas de altura dos cabos em planta das lajes protendidas (LP.6, planta de cabos e editor). Sem Qt.

O EAGLPRO do TQS escreve na planta de cabos a altura do eixo do cabo acima do fundo da laje (cm), que é o que a obra
usa para montar os cabos sobre as cadeirinhas (levantamento de 05/12/2026, Parâmetros de cabos, captura 15; exemplo
L_3_7 do TQS, fora do repositório):
- no PERFIL de cada RPU: a elevação a 50 cm de cada ponta (o trecho reto) e a cada 100 cm entre elas (regra do Eng.
  Rodrigo, 06/12/2026; os dois valores são critérios), uma vez por RPU, sobre o cabo do meio do feixe;
- nos CRUZAMENTOS dos cabos das duas direções («Cotas em cruzamentos c/ cabos», ou o «Cotar cruzamentos do cabo» da
  janela Dados de cabos, por cabo): a altura de cada um dos dois cabos, para a obra saber qual passa por cima;
- nas LINHAS ADICIONAIS de cotagem («Linhas adicionais» da aba Cabos, «Cotas em cruzamentos com linhas de cotagem»):
  a altura de cada cabo que a linha corta.

A altura vem de `CaboLaje.alturas` (fração do comprimento, cm do fundo LOCAL), gravada no «Gerar todos» pela elevação
da RPU (`edicao_cabos.alturas_da_elevacao`) e interpolada linearmente entre as estações da elevação
(`edicao_cabos.altura_em`). Hipóteses D-1234: o texto com uma casa decimal e ponto decimal, sem «.0», como as ordenadas da elevação do TQS (L_3_9: «3.5»,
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


PASSO_COTAS = 1.00          # m entre as cotas do perfil (Eng. Rodrigo, 06/12/2026: a cada 100 cm, critério)
PONTA_COTAS = 0.50          # m da 1ª e da última cota às pontas do cabo: a elevação do trecho reto (idem, critério)


def abscissas_das_cotas(L: float, passo: float = PASSO_COTAS, ponta: float = PONTA_COTAS) -> list[float]:
    """Onde cotar a elevação ao longo do cabo de comprimento L (m): a 1ª a `ponta` do início, depois a cada `passo`, e
    a última a `ponta` do fim (regra do Eng. Rodrigo, 06/12/2026). Um ponto do passo a menos de passo/4 da última sai
    (as duas cotas se encostariam; HIPÓTESE D-1234). Cabo mais curto que 2·ponta: uma cota no meio."""
    if L <= 2.0 * ponta + 1e-9:
        return [L / 2.0]
    passo = max(float(passo), 0.05)
    fim = L - ponta
    saida, s = [], ponta
    while s < fim - 1e-9:
        saida.append(s)
        s += passo
    if len(saida) > 1 and fim - saida[-1] < passo / 4.0:
        saida.pop()
    saida.append(fim)
    return saida


def cabos_a_cotar(cabos: Sequence) -> list:
    """Os cabos marcados por «Adicionar elevação e cotas» (`CaboLaje.cotar_elevacao`), com linha e perfil."""
    return [c for c in cabos if getattr(c, "cotar_elevacao", False) and len(c.pontos) >= 2 and c.alturas]


def cotas_do_perfil(cabos: Sequence, passo: float = PASSO_COTAS, ponta: float = PONTA_COTAS) -> list[CotaAltura]:
    """A elevação dos cabos marcados («Adicionar elevação e cotas», em geral o do meio de cada RPU, porque os outros
    do feixe têm o mesmo perfil) em pontos a `ponta` das pontas e a cada `passo` (`abscissas_das_cotas`)."""
    saida = []
    for c in cabos_a_cotar(cabos):
        L = pl.comprimento_do_cabo(c)
        if L <= 0:
            continue
        for s_ in abscissas_das_cotas(L, passo, ponta):
            h = ec.altura_em(c, s_ / L)
            if h is not None:
                saida.append(CotaAltura(PERFIL, c.id, ec.ponto_em(c.pontos, s_), h, angulo_em(c.pontos, s_)))
    return saida


def _reta_perpendicular(cabo, s: float, cabos: Sequence, margem: float):
    """(ponto, normal, (ra, rb)): a reta perpendicular ao cabo na abscissa `s`, que atravessa o feixe todo da RPU do
    cabo e passa `margem` (m) dos cabos da borda; `ra` do lado de −normal, `rb` do de +normal."""
    p = ec.ponto_em(cabo.pontos, s)
    a = math.radians(angulo_em(cabo.pontos, s))
    nx, ny = -math.sin(a), math.cos(a)
    feixe = [c for c in cabos if cabo.rpu_id and c.rpu_id == cabo.rpu_id and len(c.pontos) >= 2]
    ts = [0.0]
    for c in feixe:
        q = ec.ponto_em(c.pontos, ec.abscissa(c.pontos, p)[0])
        ts.append((q[0] - p[0]) * nx + (q[1] - p[1]) * ny)
    t0, t1 = min(ts) - margem, max(ts) + margem
    return p, (nx, ny), ((p[0] + nx * t0, p[1] + ny * t0), (p[0] + nx * t1, p[1] + ny * t1))


def reta_da_cota(cota: CotaAltura, cabos: Sequence, margem: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """A reta perpendicular ao cabo no ponto da elevação (pedido do Eng. Rodrigo, 06/12/2026: «retas pontilhadas
    perpendiculares aos cabos, nos pontos de cotagem»): atravessa o feixe todo da RPU do cabo (a elevação vale para os
    cabos do feixe) e passa `margem` (m) do cabo de cada borda."""
    cabo = next((c for c in cabos if c.id == cota.cabo_id), None)
    if cabo is None:
        a = math.radians(cota.angulo)
        nx, ny = -math.sin(a), math.cos(a)
        x, y = cota.ponto
        return (x - nx * margem, y - ny * margem), (x + nx * margem, y + ny * margem)
    return _reta_perpendicular(cabo, ec.abscissa(cabo.pontos, cota.ponto)[0], cabos, margem)[2]


def estacoes(L: float, passo: float = PASSO_COTAS, ponta: float = PONTA_COTAS) -> list[float]:
    """As abscissas das retas pontilhadas e das cotas em cadeia: as pontas do cabo e os pontos da elevação."""
    return [0.0, *[s for s in abscissas_das_cotas(L, passo, ponta) if 1e-6 < s < L - 1e-6], L]


def retas_pontilhadas(cabos: Sequence, margem: float, passo: float = PASSO_COTAS,
                      ponta: float = PONTA_COTAS) -> list:
    """[(ra, rb)] das retas perpendiculares de cada cabo marcado, nas pontas e em cada ponto da elevação."""
    saida = []
    for c in cabos_a_cotar(cabos):
        L = pl.comprimento_do_cabo(c)
        for s_ in estacoes(L, passo, ponta) if L > 0 else []:
            saida.append(_reta_perpendicular(c, s_, cabos, margem)[2])
    return saida


def pontilhado(a, b, traco: float, vazio: float) -> list:
    """A reta a–b em traços curtos (`traco`) separados por `vazio`, nas unidades do desenho."""
    L = math.dist(a, b)
    if L <= 0:
        return []
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    saida, s_ = [], 0.0
    while s_ < L - 1e-12:
        e = min(s_ + traco, L)
        saida.append(((a[0] + ux * s_, a[1] + uy * s_), (a[0] + ux * e, a[1] + uy * e)))
        s_ += traco + vazio
    return saida


@dataclass(frozen=True)
class CotaDistancia:
    """Cota da distância ao longo do cabo entre dois pontos vizinhos da elevação (ou a ponta), em cm."""
    cabo_id: str
    a: tuple[float, float]
    b: tuple[float, float]
    distancia: float                   # m
    lado: tuple[float, float] = (0.0, 1.0)   # normal para fora do feixe (o texto vai desse lado)

    @property
    def texto(self) -> str:
        return f"{self.distancia * 100.0:.0f}"


def cotas_das_distancias(cabos: Sequence, passo: float = PASSO_COTAS, ponta: float = PONTA_COTAS,
                         margem: float = 0.0) -> list[CotaDistancia]:
    """As cotas em cadeia de cada cabo marcado: da ponta à 1ª elevação, entre as elevações e da última à outra ponta
    (pedido do Eng. Rodrigo, 06/12/2026: «cotas mostrando a distância entre um ponto ao outro»), com a linha de cota
    na ponta das retas pontilhadas, fora do feixe (06/12/2026: «adicione as cotas nas linhas pontilhadas»): `a`/`b`
    são as pontas das retas do lado de −normal, a `margem` além do cabo da borda. Distância medida ao longo do cabo."""
    saida = []
    for c in cabos_a_cotar(cabos):
        L = pl.comprimento_do_cabo(c)
        if L <= 0:
            continue
        marcas = estacoes(L, passo, ponta)
        retas = [_reta_perpendicular(c, s_, cabos, margem) for s_ in marcas]
        for (s0, r0), (s1, r1) in zip(zip(marcas, retas), zip(marcas[1:], retas[1:])):
            if s1 - s0 > 1e-6:
                nx, ny = r0[1]
                saida.append(CotaDistancia(c.id, r0[2][0], r1[2][0], s1 - s0, (-nx, -ny)))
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


def todas(cabos: Sequence, linhas: Sequence = (), cruzamentos: bool = False, perfil: bool = True,
          passo: float = PASSO_COTAS, ponta: float = PONTA_COTAS) -> list[CotaAltura]:
    """As cotas da planta de cabos: perfil (uma vez por RPU), cruzamentos e linhas adicionais."""
    return ((cotas_do_perfil(cabos, passo, ponta) if perfil else []) + cotas_dos_cruzamentos(cabos, cruzamentos)
            + cotas_das_linhas(cabos, linhas))
