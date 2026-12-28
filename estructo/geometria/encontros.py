"""Recorte dos encontros para a vista 3D (pedido do Eng. Rodrigo de 09/11/2026, VIS-09). Sem Qt.

Os sólidos de `solidos.py` continuam simplificados (ADR-0006: viga e pilar, laje e viga se sobrepõem) e são eles
que valem para seleção, caixa, enquadrar e qualquer número. Este módulo só monta o que a vista 3D desenha: cada
prisma perde, em planta, a parte coberta por um prisma de prioridade maior cuja faixa de cotas contém a dele, e
as faces e arestas sobrepostas somem.

Prioridade (como no TQS e no Revit, ordem de concretagem dos encontros): pilar > viga > laje. Entre duas vigas,
ganha a que contém a outra em altura (a mais alta); com a mesma faixa, a primeira na ordem dos IDs.
Encontros em que a faixa de cotas de um não contém a do outro (viga invertida, laje rebaixada abaixo do fundo da
viga) ficam como estão: o recorte só em planta não os resolve, e o kernel geométrico do G03 trata o caso geral.

Diferença de polígonos pelo Clipper (Angus Johnson, Boost Software License; ligação Python pyclipper, MIT), em
inteiros de micrômetro (ESCALA): a coordenada em metros vezes 10⁶.
"""
from __future__ import annotations

import bisect
import functools
import math
import os
import threading
from dataclasses import replace
from typing import Iterable

import numpy as np
import pyclipper

from estructo.geometria import poligonos as pg
from estructo.geometria.nucleo import modulo as _modulo_nucleo
from estructo.geometria.solidos import Prisma, RampaNaVista, _anti_horario

_rs = _modulo_nucleo()

ESCALA = 1_000_000                     # m → µm (o Clipper trabalha com inteiros)
TOL_Z = 1e-6                           # m: cotas iguais
TOL_PONTA = 1e-4                       # m: pontas de dois trechos da mesma viga no mesmo nó (T.10)
AREA_MINIMA = 1e-8                     # m²: pedaços menores que isso (resto numérico) somem
PRIORIDADE = {"Pilar": 0, "Viga": 1, "Laje": 2}
# malhas que saem inteiras: recortadas em planta, cada pedaço repetiria a malha toda (o 3D transparente mostrava as repetidas)
SEM_RECORTE = ("Consolo", "Barra metálica", "Chapa metálica", "Parafusos")
TIPOS_TIRANTE = ("Tirante", "BulboTirante", "PerfuracaoTirante", "BainhaTirante", "CabecaTirante")   # = cortina_3d


def _int(poligono) -> list[tuple[int, int]]:
    return [(round(x * ESCALA), round(y * ESCALA)) for x, y in poligono]


def _real(poligono) -> tuple[tuple[float, float], ...]:
    return tuple((x / ESCALA, y / ESCALA) for x, y in poligono)


def _caixa(p: Prisma) -> tuple[float, float, float, float]:
    return _caixa_contorno(p.contorno)


@functools.lru_cache(maxsize=50000)
def _caixa_contorno(contorno) -> tuple[float, float, float, float]:
    xs = [c[0] for c in contorno]
    ys = [c[1] for c in contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _caixas_tocam(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


_ULTIMOS_VIZINHOS: list = []      # J.7: as vistas 3D abertas pedem os mesmos vizinhos a cada comando


def vizinhos(prismas: Iterable[Prisma], alterados: Iterable[Prisma]) -> set[str]:
    """Elementos cujo recorte pode mudar quando os prismas `alterados` (antes e depois da edição) mudam: os que
    tocam algum deles em planta (com folga de 1 mm) e na faixa de cotas, mais os próprios alterados. Desde o IU.F130
    a `Cena3D` usa o `IndiceVizinhos`; esta fica como a conta sobre uma lista solta (e a referência dos testes)."""
    chave = (tuple(prismas), tuple(alterados))
    if _ULTIMOS_VIZINHOS and _ULTIMOS_VIZINHOS[0][0] == chave:
        return set(_ULTIMOS_VIZINHOS[0][1])
    saida = _vizinhos(*chave)
    _ULTIMOS_VIZINHOS[:] = [(chave, saida)]
    return set(saida)


def _vizinhos(prismas, alterados) -> set[str]:
    caixas = []
    for q in alterados:
        x0, y0, x1, y1 = _caixa(q)
        caixas.append(((x0 - 1e-3, y0 - 1e-3, x1 + 1e-3, y1 + 1e-3), q.z0, q.z1, q.elemento_id))
    saida = {c[3] for c in caixas}
    if not caixas:
        return saida
    uniao = (min(c[0][0] for c in caixas), min(c[0][1] for c in caixas),     # J.7: descarta antes o que está longe
             max(c[0][2] for c in caixas), max(c[0][3] for c in caixas))
    perto = []
    for p in prismas:
        if p.elemento_id in saida:
            continue
        cp = _caixa_guardada(p)
        if _caixas_tocam(uniao, cp):
            perto.append((p, cp))
    if not perto:
        return saida
    # fluidez (11/12/2026): as mesmas comparações do laço de antes (caixas em planta e faixa de cotas), em vetor
    cx = _caixas_que_bastam(np.array([(*c, z0, z1) for c, z0, z1, _ in caixas], dtype=float))
    px = np.array([(*cp, p.z0, p.z1) for p, cp in perto], dtype=float)
    for k in range(0, len(px), 4096):
        b = px[k:k + 4096, None, :]
        toca = ((cx[None, :, 0] < b[..., 2]) & (b[..., 0] < cx[None, :, 2]) & (cx[None, :, 1] < b[..., 3])
                & (b[..., 1] < cx[None, :, 3]) & (cx[None, :, 4] <= b[..., 5] + TOL_Z)
                & (b[..., 4] <= cx[None, :, 5] + TOL_Z)).any(axis=1)
        for i in np.flatnonzero(toca):
            saida.add(perto[k + i][0].elemento_id)
    return saida


class IndiceVizinhos:
    """IU.F130 (16/12/2026, comando com o 3D à vista na OBRA-7: `_vizinhos` percorria os ~25 mil prismas em Python,
    ~10 ms no mover de viga e ~33 ms no apagar): as caixas (x0, y0, x1, y1, z0, z1) de todos os prismas da cena em
    vetor, guardadas por elemento. `trocar` põe as de um elemento refeito (as antigas ficam mortas até a compactação);
    `vizinhos` dá o mesmo conjunto que `_vizinhos(prismas, alterados)` com os prismas da cena, sem laço por prisma."""

    COMPACTAR_ACIMA = 4096          # linhas: abaixo disso as mortas ficam (custo desprezível)

    def __init__(self, por_elemento) -> None:
        self._linhas: dict[str, np.ndarray] = {}           # elemento → índices das linhas vivas
        caixas, donos = [], []
        for ident, lista in por_elemento.items():
            k = len(donos)
            for p in lista:
                caixas.append((*_caixa_guardada(p), p.z0, p.z1))
                donos.append(p.elemento_id)
            if len(donos) > k:
                self._linhas[ident] = np.arange(k, len(donos))
        self._cx = np.array(caixas, dtype=float).reshape(-1, 6)
        self._donos = np.array(donos, dtype=object)
        self._vivas = np.ones(len(donos), dtype=bool)

    def trocar(self, ident: str, prismas) -> None:
        velhas = self._linhas.pop(ident, None)
        if velhas is not None:
            self._vivas[velhas] = False
        prismas = list(prismas)
        if prismas:
            k = len(self._donos)
            novas = np.array([(*_caixa_guardada(p), p.z0, p.z1) for p in prismas], dtype=float).reshape(-1, 6)
            self._cx = np.concatenate([self._cx, novas])
            self._donos = np.concatenate([self._donos, np.array([p.elemento_id for p in prismas], dtype=object)])
            self._vivas = np.concatenate([self._vivas, np.ones(len(prismas), dtype=bool)])
            self._linhas[ident] = np.arange(k, k + len(prismas))
        if len(self._vivas) > self.COMPACTAR_ACIMA and self._vivas.sum() < 0.7 * len(self._vivas):
            self._compactar()

    def _compactar(self) -> None:
        novo = np.cumsum(self._vivas) - 1
        self._cx, self._donos = self._cx[self._vivas], self._donos[self._vivas]
        self._linhas = {k: novo[v] for k, v in self._linhas.items()}
        self._vivas = np.ones(len(self._donos), dtype=bool)

    def vizinhos(self, alterados) -> set[str]:
        caixas = []
        for q in alterados:
            x0, y0, x1, y1 = _caixa(q)
            caixas.append(((x0 - 1e-3, y0 - 1e-3, x1 + 1e-3, y1 + 1e-3), q.z0, q.z1, q.elemento_id))
        saida = {c[3] for c in caixas}
        if not caixas or not len(self._cx):
            return saida
        uniao = (min(c[0][0] for c in caixas), min(c[0][1] for c in caixas),
                 max(c[0][2] for c in caixas), max(c[0][3] for c in caixas))
        a = self._cx                                        # `_caixas_tocam(uniao, caixa do prisma)`, em vetor
        perto = np.flatnonzero(self._vivas & (uniao[0] < a[:, 2]) & (a[:, 0] < uniao[2]) & (uniao[1] < a[:, 3])
                               & (a[:, 1] < uniao[3]))
        if len(perto):
            fora = np.array([d not in saida for d in self._donos[perto]], dtype=bool)
            perto = perto[fora]
        if not len(perto):
            return saida
        cx = _caixas_que_bastam(np.array([(*c, z0, z1) for c, z0, z1, _ in caixas], dtype=float))
        px = a[perto]
        for k in range(0, len(px), 4096):
            b = px[k:k + 4096, None, :]
            toca = ((cx[None, :, 0] < b[..., 2]) & (b[..., 0] < cx[None, :, 2]) & (cx[None, :, 1] < b[..., 3])
                    & (b[..., 1] < cx[None, :, 3]) & (cx[None, :, 4] <= b[..., 5] + TOL_Z)
                    & (b[..., 4] <= cx[None, :, 5] + TOL_Z)).any(axis=1)
            saida.update(self._donos[perto[k:k + 4096][toca]])
        return saida


CONTINENTES = 64      # IU.F127: quantas das maiores caixas dos alterados são olhadas como continentes das outras


def _caixas_que_bastam(cx: np.ndarray) -> np.ndarray:
    """IU.F127 (16/12/2026, apagar a V423 do LAZER da OBRA-7: a laje nervurada ajustada leva as ~1.400 cubetas, antes
    e depois, e a comparação com cada prisma perto parava a tela ~146 ms): só as caixas que decidem o resultado.

    Linhas de `cx`: (x0, y0, x1, y1, z0, z1) dos alterados, já com a folga. Caixa repetida sai (a cubeta de antes e a
    de depois no mesmo lugar), e sai a caixa contida, nas seis medidas, numa das `CONTINENTES` maiores (a cubeta
    dentro da caixa da laje e da faixa de cotas dela): todo prisma que toca a contida toca a que a contém (planta:
    intervalos abertos, a que contém é mais larga; cotas: z0 da que contém ≤ z0 da contida ≤ z1 do prisma + TOL_Z e
    z0 do prisma ≤ z1 da contida + TOL_Z ≤ z1 da que contém + TOL_Z). Uma caixa só sai por outra DIFERENTE; as que não
    estão contidas em nenhuma ficam, e a contida numa que saiu está contida na que ficou. O conjunto que toca é o
    mesmo; os ids dos alterados já estão na saída antes daqui."""
    if len(cx) <= 8:
        return cx
    cx = np.unique(cx, axis=0)
    if len(cx) <= 8:
        return cx
    area = (cx[:, 2] - cx[:, 0]) * (cx[:, 3] - cx[:, 1])
    ordem = np.argsort(-area, kind="stable")[:CONTINENTES]
    c = cx[ordem]
    contida = np.zeros(len(cx), dtype=bool)
    for k in range(0, len(cx), 4096):
        a = cx[k:k + 4096, None, :]
        dentro = ((c[None, :, 0] <= a[..., 0]) & (c[None, :, 1] <= a[..., 1]) & (c[None, :, 2] >= a[..., 2])
                  & (c[None, :, 3] >= a[..., 3]) & (c[None, :, 4] <= a[..., 4]) & (c[None, :, 5] >= a[..., 5]))
        dentro[np.arange(len(a))[:, None] + k == ordem[None, :]] = False      # nunca por ela mesma
        contida[k:k + 4096] = dentro.any(axis=1)
    return cx[~contida]


def _caixa_guardada(p: Prisma) -> tuple[float, float, float, float]:
    """`_caixa(p)` guardada no próprio prisma (imutável): sem refazer o hash do contorno a cada comando."""
    caixa = p.__dict__.get("_caixa_planta")
    if caixa is None:
        caixa = _caixa(p)
        object.__setattr__(p, "_caixa_planta", caixa)
    return caixa


def ganha(q: Prisma, p: Prisma) -> bool:
    """`q` recorta `p`: prioridade maior (ou viga que contém a outra) e faixa de cotas de `q` contendo a de `p`."""
    # N.2: volumetria não recorta nem é recortada; P.6c1: o muro (malha varrida) também não, por enquanto; AS.9a: nem a telha
    if q.elemento_id == p.elemento_id or "Volumetria" in (q.tipo, p.tipo) or "Muro" in (q.tipo, p.tipo) or "Fechamento" in (q.tipo, p.tipo):
        return False
    if q.tipo in TIPOS_TIRANTE or p.tipo in TIPOS_TIRANTE:   # CA3D: malhas inclinadas do tirante (cortina_3d)
        return False
    if not (q.z0 <= p.z0 + TOL_Z and q.z1 >= p.z1 - TOL_Z):
        return False
    pq, pp = PRIORIDADE.get(q.tipo, 9), PRIORIDADE.get(p.tipo, 9)
    if pq != pp:
        return pq < pp
    if p.tipo != "Viga":
        return False                    # pilar com pilar, laje com laje: não se recortam
    mesma_faixa = abs(q.z0 - p.z0) <= TOL_Z and abs(q.z1 - p.z1) <= TOL_Z
    return _ordem(q) < _ordem(p) if mesma_faixa else True


def _ordem(p: Prisma) -> tuple:
    """VI.10b5 (achado C9, D-1226): desempate de duas vigas da mesma faixa de cotas que se cruzam (quem fica com o
    canto ou o cruzamento). Era a ordem dos IDs (D-57/K.4b: «a de ID menor fica com o canto»), e o ID leva o UUID do
    elemento: a mesma obra importada de novo trocava o dono do volume do cruzamento (peso próprio de cada viga e a
    carga na grelha). Agora o nome da viga vem antes (igual à ordem antiga quando o ID é o nome) e, com nomes iguais,
    a geometria do prisma; o ID só separa prismas idênticos."""
    return (p.nome, tuple(sorted((round(x, 6), round(y, 6)) for x, y in p.contorno)), round(p.z0, 6), round(p.z1, 6),
            p.id)


def _pedacos(arvore) -> list[tuple[tuple, tuple]]:
    """Polígonos externos com os furos de cada um, a partir da árvore do Clipper."""
    externos: list = []          # (contorno, [furos]) em inteiros do Clipper
    pilha = list(arvore.Childs)
    while pilha:
        no = pilha.pop()
        if no.IsHole:
            continue
        furos = []
        for filho in no.Childs:          # furos do externo; ilhas dentro dos furos voltam à pilha
            furos.append(filho.Contour)
            pilha.extend(filho.Childs)
        externos.append((no.Contour, furos))
    aneis = [a for c, f in externos for a in (c, *f)]
    if sum(map(len, aneis)) < 64:
        return [(_real(c), tuple(_real(x) for x in f)) for c, f in externos]
    # fluidez (11/12/2026): os anéis todos em metros de uma vez (a laje nervurada tem 1.400 furos); a divisão em
    # float64 do numpy dá o mesmo número que `x / ESCALA` do Python (inteiro exato em float64, divisão arredondada)
    pontos = (np.asarray([v for a in aneis for v in a], dtype=np.float64) / ESCALA).tolist()
    reais, k = [], 0
    for a in aneis:
        reais.append(tuple(map(tuple, pontos[k:k + len(a)])))
        k += len(a)
    saida, k = [], 0
    for c, f in externos:
        saida.append((reais[k], tuple(reais[k + 1:k + 1 + len(f)])))
        k += 1 + len(f)
    return saida


def recortar(prisma: Prisma, cortadores: Iterable[Prisma]) -> list[Prisma]:
    """`prisma` menos, em planta, a união dos `cortadores` (já filtrados por `ganha`). Um pedaço só mantém o ID;
    mais de um ganham o sufixo `~2`, `~3`... (o elemento é o mesmo, a seleção não muda)."""
    cortadores = list(cortadores)
    if not cortadores:
        return [prisma]
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int(prisma.contorno), pyclipper.PT_SUBJECT, True)
    for furo in prisma.furos:
        pc.AddPath(_int(furo), pyclipper.PT_SUBJECT, True)
    for q in cortadores:
        pc.AddPath(_int(q.contorno), pyclipper.PT_CLIP, True)
    arvore = pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_EVENODD, pyclipper.PFT_NONZERO)
    pedacos = [(c, f) for c, f in _pedacos(arvore)
               if pg.area(c) - sum(pg.area(x) for x in f) > AREA_MINIMA]
    pedacos.sort(key=lambda cf: min(cf[0]))                  # ordem estável dos sufixos
    saida = []
    for k, (contorno, furos) in enumerate(pedacos, start=1):
        saida.append(replace(prisma, id=prisma.id if k == 1 else f"{prisma.id}~{k}",
                             contorno=_anti_horario(contorno), furos=tuple(_anti_horario(f) for f in furos)))
    return saida


CELULA = 2.0                           # m: malha do índice espacial em planta
CELULA_Z = 1.0                         # m: e na vertical (J.7)


def _pontas(p: Prisma):
    """Faces de ponta da faixa retangular da viga: [(meio, direção para fora)], uma por lado curto. A direção do
    trecho é a do lado maior. O prisma não guarda a largura: faixa com o lado maior menor que o dobro do menor
    (trecho curto, que poderia ser mais curto que a largura) fica sem ponta, e o canto dele fica como estava."""
    c = p.contorno
    if p.tipo != "Viga" or len(c) != 4:
        return []
    lados = [(c[k], c[(k + 1) % 4]) for k in range(4)]
    comp = [math.dist(a, b) for a, b in lados]
    if comp[0] >= 2 * comp[1]:
        curtos = (1, 3)
    elif comp[1] >= 2 * comp[0]:
        curtos = (0, 2)
    else:
        return []
    centro = (sum(x for x, _ in c) / 4, sum(y for _, y in c) / 4)
    saida = []
    for k in curtos:
        a, b = lados[k]
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        dx, dy = meio[0] - centro[0], meio[1] - centro[1]
        n = math.hypot(dx, dy) or 1.0
        saida.append((meio, (dx / n, dy / n)))
    return saida


def _esticar(p: Prisma, meio, u, d: float) -> Prisma:
    """A face de ponta em `meio` (direção para fora `u`) avança `d`."""
    novo = []
    for c in p.contorno:
        na_ponta = (c[0] - meio[0]) * u[0] + (c[1] - meio[1]) * u[1] > -1e-9
        novo.append((c[0] + u[0] * d, c[1] + u[1] * d) if na_ponta else c)
    return replace(p, contorno=tuple(novo))


def _saida_do_raio(o, u, contorno) -> float | None:
    """t em que o raio o + t·u sai do polígono convexo `contorno` (Cyrus–Beck), ou None se não o cruza para a frente."""
    n = len(contorno)
    area2 = sum(contorno[k][0] * contorno[(k + 1) % n][1] - contorno[(k + 1) % n][0] * contorno[k][1] for k in range(n))
    sentido = 1.0 if area2 > 0 else -1.0
    t0, t1 = -math.inf, math.inf
    for k in range(n):
        a, b = contorno[k], contorno[(k + 1) % n]
        nx, ny = sentido * (b[1] - a[1]), -sentido * (b[0] - a[0])        # normal para fora
        num = nx * (o[0] - a[0]) + ny * (o[1] - a[1])
        den = nx * u[0] + ny * u[1]
        if abs(den) < 1e-15:
            if num > 1e-12:
                return None                                              # paralelo e por fora
            continue
        t = -num / den
        if den > 0:
            t1 = min(t1, t)
        else:
            t0 = max(t0, t)
    if t0 > t1 + 1e-12 or t1 <= 1e-12:
        return None
    return t1


def _alcance_da_ponta(contorno, m, u, outro) -> float:
    """Quanto a face de ponta em `m` (direção para fora `u`) avança para fechar o canto em L com `outro`: até onde o meio
    e os cantos da face, andando em `u`, saem do outro (o menor dos que o cruzam). D-2048 (OBRA-10, V317 a 45° da viga
    de bordo da Cobertura): a projeção do contorno inteiro do outro em `u`, que só vale no canto em esquadria, esticava
    a viga oblíqua até a ponta longe da outra (12 m, 0,73 m³ de peso próprio numa viga de 0,08 m³). No canto em
    esquadria dá a face de fora, como antes."""
    face = [c for c in contorno if abs((c[0] - m[0]) * u[0] + (c[1] - m[1]) * u[1]) < 1e-6]
    if len(outro) >= 3 and _convexo(outro):
        saidas = [t for t in (_saida_do_raio(c, u, outro) for c in [m] + face) if t is not None]
        return min(saidas) if saidas else 0.0
    return max((c[0] - m[0]) * u[0] + (c[1] - m[1]) * u[1] for c in outro)


def _convexo(contorno) -> bool:
    n = len(contorno)
    sinais = set()
    for k in range(n):
        a, b, c = contorno[k], contorno[(k + 1) % n], contorno[(k + 2) % n]
        z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(z) > 1e-12:
            sinais.add(z > 0)
    return len(sinais) <= 1


@functools.lru_cache(maxsize=1024)
def _cantos_do_grupo(grupo: tuple[Prisma, ...]) -> tuple[tuple, tuple]:
    """Cantos em L de um pavimento e ocorrência: (id → viga esticada, id → trechos que a cortam). Guardado pelas
    vigas do grupo: editar um pilar ou uma laje não refaz os cantos (J.7, latência do G05A)."""
    trocar: dict[str, Prisma] = {}
    cortar: dict[str, list[Prisma]] = {}
    caixas = {p.id: _caixa(p) for p in grupo}
    grade: dict[tuple[int, int], list[int]] = {}          # índice em planta (desempenho, revisor m1)
    for k, p in enumerate(grupo):
        c = caixas[p.id]
        for i in range(int(c[0] // CELULA), int(c[2] // CELULA) + 1):
            for j in range(int(c[1] // CELULA), int(c[3] // CELULA) + 1):
                grade.setdefault((i, j), []).append(k)
    pares = {(a, b) for lista in grade.values() for a in lista for b in lista if a < b}
    # T.10 (Eng. Rodrigo, 05/12/2026: «o trecho excedente ocorre em diversas vigas»): a ponta de um trecho que continua
    # em linha reta no trecho seguinte da mesma viga (nó intermediário da polilinha, como o V17 do TQS no nó em que
    # a V2 se apoia) não é ponta livre: ali o encontro é um T, e o canto em L esticava a viga que chega além da face
    # de fora (toco de b/2 por trecho, b inteiro com os dois trechos)
    pontas = {p.id: _pontas(p) for p in grupo}
    por_elemento: dict[str, list[Prisma]] = {}
    for p in grupo:
        por_elemento.setdefault(p.elemento_id, []).append(p)
    continua: set[tuple[str, int]] = set()
    for irmaos in por_elemento.values():
        for p in irmaos:
            for k, (m, u) in enumerate(pontas[p.id]):
                if any(o is not p and math.dist(m, m2) < TOL_PONTA and abs(u[0] * u2[1] - u[1] * u2[0]) < 0.1
                       and u[0] * u2[0] + u[1] * u2[1] < 0 for o in irmaos for m2, u2 in pontas[o.id]):
                    continua.add((p.id, k))
    esticar: dict[str, dict[tuple, tuple]] = {}
    for a, b in sorted(pares):
        p, q = grupo[a], grupo[b]
        if not _caixas_tocam(caixas[p.id], caixas[q.id]) or not (p.z0 < q.z1 - TOL_Z and q.z0 < p.z1 - TOL_Z):
            continue
        pp = [(m, u) for k, (m, u) in enumerate(pontas[p.id])
              if (p.id, k) not in continua and pg.ponto_no_poligono(m, q.contorno) != pg.FORA]
        pq = [(m, u) for k, (m, u) in enumerate(pontas[q.id])
              if (q.id, k) not in continua and pg.ponto_no_poligono(m, p.contorno) != pg.FORA]
        if not pp or not pq:
            continue                              # T ou cruzamento: o recorte resolve
        (mp, up), (mq, uq) = pp[0], pq[0]
        if abs(up[0] * uq[1] - up[1] * uq[0]) < 0.1:
            continue                              # continuação em linha reta
        mesmo = p.elemento_id == q.elemento_id
        if mesmo and len({(round(x, 9), round(y, 9)) for x, y in p.contorno}
                         & {(round(x, 9), round(y, 9)) for x, y in q.contorno}) >= 2:
            continue                              # 10/11/2026: vértice da polilinha já em esquadria (lado comum)
        primeiro, segundo = (p, q) if p.id < q.id else (q, p)
        for x, outro, m, u in ((p, q, mp, up), (q, p, mq, uq)):
            if mesmo and x is segundo:
                continue
            alcance = _alcance_da_ponta(x.contorno, m, u, outro.contorno)
            if alcance > 0:
                # a mesma ponta em dois cantos avança até a face mais longe, uma vez só (não soma)
                chave = (round(m[0], 6), round(m[1], 6))
                anterior = esticar.setdefault(x.id, {}).get(chave)
                if anterior is None or alcance > anterior[2]:
                    esticar[x.id][chave] = (m, u, alcance)
        if mesmo:
            cortar.setdefault(segundo.id, []).append(primeiro)
    por_id = {p.id: p for p in grupo}
    for pid, cantos in esticar.items():
        atual = por_id[pid]
        for m, u, alcance in cantos.values():
            atual = _esticar(atual, m, u, alcance)
        trocar[pid] = atual
    return tuple(trocar.items()), tuple((k, tuple(v)) for k, v in cortar.items())


def fechar_cantos(prismas: Iterable[Prisma]) -> list[Prisma]:
    """Canto em L de vigas no 3D (pedido do Eng. Rodrigo de 09/11/2026, o mesmo acabamento da planta, PLA-48): quando a
    ponta de uma viga cai dentro da outra e a ponta da outra cai dentro dela (L, e não T), cada uma avança até a face
    de fora da outra, e o canto fica fechado (sem o dente de b/2 × b/2); o recorte de `recortar_encontros` decide
    depois qual fica com o canto. Trechos da mesma viga (vértice da polilinha) não se recortam: o primeiro avança e o
    seguinte perde a parte coberta. Continuação em linha reta (menos de ~6°) não avança. Só desenho (ADR-0006)."""
    todos = list(prismas)
    vigas = [p for p in todos if p.tipo == "Viga" and _pontas(p)]
    grupos: dict[tuple[str, int], list[Prisma]] = {}
    for p in vigas:
        grupos.setdefault((p.pavimento_id, p.ocorrencia), []).append(p)
    trocar: dict[str, Prisma] = {}
    cortar: dict[str, list[Prisma]] = {}
    for grupo in grupos.values():
        t, c = _cantos_do_grupo(tuple(grupo))
        trocar.update(t)
        for k, v in c:
            cortar.setdefault(k, []).extend(v)
    saida = []
    for p in todos:
        novo = trocar.get(p.id, p)
        if p.id in cortar:
            pedacos = recortar(novo, [trocar.get(q.id, q) for q in cortar[p.id]])
            # sufixo próprio ("^k"): o "~k" é do recorte seguinte e não pode repetir um ID (revisor m3)
            saida.extend(x if k == 0 else replace(x, id=f"{p.id}^{k + 1}") for k, x in enumerate(pedacos))
        else:
            saida.append(novo)
    return saida


class CantosGuardados:
    """IU.F164 (24/12/2026, defeito achado na PRE.4c): as vigas esticadas por `fechar_cantos` de todas as da cena,
    postas em dia a cada comando. A viga desenhada vai até a face de fora do canto, além do sólido dela: os vizinhos do
    recorte procurados pelo sólido deixavam no 3D o recorte de um pilar apagado que só tocava o canto, e a viga ou a
    laje que só tocava o canto de uma viga desfeito por outra. `trocar` refaz só as vigas que tocam as mudadas: o canto
    de uma viga só depende das que tocam a caixa dela em planta e dos trechos do mesmo elemento (`_cantos_do_grupo`)."""

    def __init__(self, por_elemento) -> None:
        self._grupos: dict[tuple, dict[str, list[Prisma]]] = {}     # (pavimento, ocorrência) → elemento → trechos
        self._esticadas: dict[str, Prisma] = {}                     # id do prisma → viga esticada
        for ident, lista in por_elemento.items():
            self._por(ident, lista)
        for grupo in self._grupos.values():
            self._esticadas.update(_cantos_do_grupo(tuple(p for ps in grupo.values() for p in ps))[0])

    def _por(self, ident: str, lista) -> None:
        from estructo.geometria.solidos_pecas import e_da_peca
        for p in lista:
            if p.tipo == "Viga" and _pontas(p) and not e_da_peca(p):      # a peça pré-moldada não fecha canto (PRE.4c)
                self._grupos.setdefault((p.pavimento_id, p.ocorrencia), {}).setdefault(ident, []).append(p)

    def esticar(self, prismas) -> list[Prisma]:
        """Os prismas como o recorte os usa: as vigas com o canto fechado, os outros iguais."""
        return [self._esticadas.get(p.id, p) for p in prismas]

    def trocar(self, antes: dict[str, list[Prisma]], depois: dict[str, list[Prisma]]) -> list[Prisma]:
        """Põe os elementos mudados (`antes` e `depois`, por elemento) e devolve as vigas dos OUTROS elementos cujo
        canto mudou, esticadas como estavam e como ficaram."""
        mexidas: dict[tuple, list[Prisma]] = {}
        for lado in (antes, depois):
            for lista in lado.values():
                for p in lista:
                    if p.tipo == "Viga":
                        mexidas.setdefault((p.pavimento_id, p.ocorrencia), []).append(p)
        if not mexidas:
            return []
        for ident, lista in antes.items():
            for p in lista:
                if p.tipo == "Viga":
                    self._grupos.get((p.pavimento_id, p.ocorrencia), {}).pop(ident, None)
                    self._esticadas.pop(p.id, None)
        for ident, lista in depois.items():
            self._por(ident, lista)
        mudaram: list[Prisma] = []
        contas: dict[str, tuple] = {}               # pavimento → (planta, resultado): a mesma nas repetições dele
        for chave, vigas in mexidas.items():
            grupo = [(ident, p) for ident, ps in self._grupos.get(chave, {}).items() for p in ps]
            z = grupo[0][1].z0 if grupo else 0.0
            planta = ([p.contorno for p in vigas],
                      [(ident, p.contorno, round(p.z0 - z, 7), round(p.z1 - z, 7)) for ident, p in grupo])
            conta = contas.get(chave[0])
            if conta is None or conta[0] != planta:
                conta = contas[chave[0]] = (planta, _cantos_perto(grupo, vigas))
            for k, contorno in conta[1]:
                ident, p = grupo[k]
                velha = self._esticadas.get(p.id, p)
                if ident not in depois and velha.contorno == (p.contorno if contorno is None else contorno):
                    continue                        # a viga de outro elemento ficou com o mesmo canto
                self._esticadas.pop(p.id, None)
                nova = p if contorno is None else replace(p, contorno=contorno)
                if nova is not p:
                    self._esticadas[p.id] = nova
                if ident not in depois:
                    mudaram += [velha, nova]
        return mudaram


def _cantos_perto(grupo: list[tuple[str, Prisma]], vigas) -> list[tuple[int, tuple | None]]:
    """(posição no grupo, contorno esticado ou None) dos trechos que tocam as `vigas`: a conta com os que tocam esses
    trechos, e os irmãos deles, dá o mesmo canto que o grupo inteiro."""
    refazer = _que_tocam(grupo, vigas)
    perto = {grupo[k][0] for k in _que_tocam(grupo, [grupo[k][1] for k in refazer])}
    novas = dict(_cantos_do_grupo.__wrapped__(tuple(p for ident, p in grupo if ident in perto))[0])
    return [(k, novas[grupo[k][1].id].contorno if grupo[k][1].id in novas else None) for k in refazer]


def _que_tocam(grupo: list[tuple[str, Prisma]], vigas) -> list[int]:
    """Posições no grupo dos trechos cuja caixa em planta toca a de uma das `vigas` (elas mesmas inclusive)."""
    caixas = [_caixa_guardada(q) for q in vigas]
    return [k for k, (_ident, p) in enumerate(grupo) if any(_caixas_tocam(_caixa_guardada(p), c) for c in caixas)]


# J.7: (chave, resultado) dos últimos recortes; as várias vistas 3D pedem o mesmo. EM.5 (11/12/2026): um guardado para o
# edifício inteiro (`somente` None) e outro para a edição (`somente`): a edição da vista 3D (até uma troca só de
# documento, `somente` vazio) apagava o do edifício, e a planta de fôrmas exportada para a folha (quantitativos da
# tabela de consumo) refazia o edifício inteiro (27 s na OBRA-7) a cada emissão
_ULTIMO: list = []
_TRAVA_ULTIMO = threading.Lock()      # MS.4 (11/12/2026): a vista 3D na tela recorta noutra linha


def recortar_encontros(prismas: Iterable[Prisma], somente: set[str] | None = None) -> dict[str, list[Prisma]]:
    """Prismas da vista 3D por elemento, com os encontros recortados (pilar > viga > laje) e os cantos em L fechados
    (`fechar_cantos`). Com `somente`, só os elementos com esses IDs são recortados (os outros entram como cortadores):
    edição sem refazer o edifício.

    O último resultado fica guardado: com as mesmas entradas (prismas iguais, mesmo `somente`), volta sem recalcular
    (cada vista 3D aberta recorta o mesmo edifício a cada comando; latência do G05A, J.7)."""
    chave = (tuple(prismas), None if somente is None else frozenset(somente))
    with _TRAVA_ULTIMO:
        ultimos = list(_ULTIMO)
    for guardada, resultado in ultimos:
        if (guardada[1] is None) == (chave[1] is None) and guardada == chave:
            return {k: list(v) for k, v in resultado.items()}
    saida = _com_as_pecas(chave[0], somente)
    with _TRAVA_ULTIMO:
        _ULTIMO[:] = [x for x in _ULTIMO if (x[0][1] is None) != (chave[1] is None)] + [(chave, saida)]
    return {k: list(v) for k, v in saida.items()}


def _com_as_pecas(prismas, somente) -> dict[str, list[Prisma]]:
    """PRE.4c: as vigas pré-moldadas da vista (malhas) e a capa delas têm os encontros à parte (`solidos_pecas.recortar`).
    P.12e1c: o consolo sai inteiro; a viga assenta nele, muitas vezes com um dente que o prisma dela não mostra. As
    peças de aço também (`SEM_RECORTE`): já vêm no tamanho certo."""
    from estructo.geometria import solidos_pecas as sv
    inteiros = [p for p in prismas if p.tipo in SEM_RECORTE]
    if inteiros:
        saida = _com_as_pecas(tuple(p for p in prismas if p.tipo not in SEM_RECORTE), somente)
        for p in inteiros:
            if somente is None or p.elemento_id in somente:
                saida.setdefault(p.elemento_id, []).append(p)
        return saida
    paineis = [p for p in prismas if p.tipo == "Painel"]
    if paineis:                                  # PRE.8: o painel sai inteiro; a viga e a capa são concretadas em volta dele
        from estructo.geometria import solidos_alveolares as sa
        saida = _com_as_pecas(tuple(p for p in prismas if p.tipo != "Painel"), somente)
        cortam = sv._Cortadores(sa.ocupado(paineis))
        for ident, lista in saida.items():
            if any(p.tipo in ("Viga", sv.CAPA) for p in lista):
                saida[ident] = [q for p in lista for q in sv._por_faixas(p, cortam.perto(p))]
        for p in paineis:
            if somente is None or p.elemento_id in somente:
                saida.setdefault(p.elemento_id, []).append(p)
        return saida
    rampas = [p for p in prismas if isinstance(p, RampaNaVista)]
    if rampas:                                   # VI.10e4: a rampa é malha inclinada, cortada em 3D como a escada
        outros = tuple(p for p in prismas if not isinstance(p, RampaNaVista))
        saida = _com_as_pecas(outros, somente)
        rampas = [p for p in rampas if somente is None or p.elemento_id in somente]
        cortadores = [q for q in outros if q.tipo in CORTADORES_3D["Escada"]] if rampas else []
        for p in rampas:
            saida.setdefault(p.elemento_id, []).append(_rampa_recortada(p, cortadores))
        return {k: [p for p in lista if p is not None] for k, lista in saida.items()}
    if not sv.tem_pecas(prismas):
        return _recortar_encontros(prismas, somente)
    saida = _recortar_encontros(tuple(p for p in prismas if not sv.e_da_peca(p)), somente)
    sv.recortar(saida, prismas, somente)
    return saida


def _rampa_recortada(p: RampaNaVista, cortadores):
    """A rampa menos o pilar, a viga e a laje em que ela chega; None se não sobra nada. A cota separa antes da planta: a
    maioria dos cortadores do edifício está noutro pavimento."""
    x0, y0, z0, x1, y1, z1 = _caixa_3d(p)
    perto = []
    for q in cortadores:
        if q.z0 < z1 - TOL_Z and z0 < q.z1 - TOL_Z and q.elemento_id != p.elemento_id:
            a0, b0, a1, b1 = _caixa(q)
            if a0 < x1 - TOL_Z and x0 < a1 - TOL_Z and b0 < y1 - TOL_Z and y0 < b1 - TOL_Z:
                perto.append(q)
    return _rampa_menos(p, tuple(perto)) if perto else p


@functools.lru_cache(maxsize=256)
def _rampa_menos(p: RampaNaVista, perto: tuple):
    """O corte em 3D guardado: a rampa vizinha de um comando sai refeita com os mesmos cortadores."""
    from estructo.geometria.recorte_malha import recortar_solido
    return recortar_solido(p, list(perto))


@functools.lru_cache(maxsize=50000)
def _celulas(c: tuple, z0: float, z1: float) -> tuple[tuple[int, int, int], ...]:
    """Células do índice espacial de `_recortar_encontros` (planta em CELULA, cota em CELULA_Z), guardadas."""
    return tuple((i, j, k) for k in range(int(z0 // CELULA_Z), int(z1 // CELULA_Z) + 1)
                 for i in range(int(c[0] // CELULA), int(c[2] // CELULA) + 1)
                 for j in range(int(c[1] // CELULA), int(c[3] // CELULA) + 1))


# IU.F161: tipos que recortam, aparam ou cortam em 3D um alvo (`ganha`: pilar e viga; `CORTADORES_3D`: sapata, bloco,
# laje, viga e pilar; `_aparar_estacas`: bloco e sapata). Os outros só entram no recorte da edição como alvos
TIPOS_QUE_CORTAM = frozenset({"Pilar", "Viga", "Laje", "Sapata", "Bloco"})


def _vizinhanca_da_edicao(prismas, somente) -> list[Prisma]:
    """IU.F161 (22/12/2026, frente do modelador; o recorte do apagar viga no LAZER da OBRA-7 percorria os ~24 mil
    prismas do edifício, 20 ms na nuvem e 47–156 ms de CPU no notebook): os prismas da edição (`somente`) e só os que
    podem mexer neles, na ordem de entrada. O resultado é o mesmo do edifício inteiro porque toda relação que muda um
    alvo pede faixas de cota que se tocam (`ganha` e `ganha_em_parte`, `_aparar_estacas` e `_recortar_em_3d`; o índice
    separa por cota) e só os tipos de `TIPOS_QUE_CORTAM` mexem em alguém. As vigas entram por grupo (pavimento,
    ocorrência) inteiro: `fechar_cantos` estica e corta só dentro do grupo e não muda cotas, então um grupo cuja faixa
    não toca a de nenhum alvo não muda nenhum alvo, e um grupo que toca sai com os mesmos cantos. A folga de cota é
    `TOL_Z` (as relações usam `TOL_Z` ou menos). Prova: `tools/bench/recorte_vizinhanca_igual.py`."""
    faixas: list[tuple[float, float]] = []
    grupos: dict[tuple, list[float]] = {}
    for p in prismas:
        if p.elemento_id in somente:
            faixas.append((p.z0, p.z1))
        if p.tipo == "Viga":
            g = grupos.get((p.pavimento_id, p.ocorrencia))
            if g is None:
                grupos[(p.pavimento_id, p.ocorrencia)] = [p.z0, p.z1]
            else:
                if p.z0 < g[0]:
                    g[0] = p.z0
                if p.z1 > g[1]:
                    g[1] = p.z1
    if not faixas:
        return []
    faixas.sort()
    juntas: list[list[float]] = []                  # faixas dos alvos juntas (com a folga), em ordem
    for z0, z1 in faixas:
        if juntas and z0 - TOL_Z <= juntas[-1][1]:
            juntas[-1][1] = max(juntas[-1][1], z1 + TOL_Z)
        else:
            juntas.append([z0 - TOL_Z, z1 + TOL_Z])
    inicios = [j[0] for j in juntas]

    def toca(z0: float, z1: float) -> bool:
        k = bisect.bisect_right(inicios, z1) - 1     # a última faixa que começa até z1
        return k >= 0 and juntas[k][1] >= z0

    grupos_perto = {g for g, (z0, z1) in grupos.items() if toca(z0, z1)}
    return [p for p in prismas if p.elemento_id in somente
            or (p.tipo in TIPOS_QUE_CORTAM and ((p.pavimento_id, p.ocorrencia) in grupos_perto if p.tipo == "Viga"
                                                else toca(p.z0, p.z1)))]


# IU.F163: ESTRUCTO_RECORTE_NUCLEO=0 desliga (o recorte da edição volta a ser todo contado aqui, em Python)
RECORTE_NO_NUCLEO = os.environ.get("ESTRUCTO_RECORTE_NUCLEO", "1") != "0"


def _recortar_encontros(prismas, somente) -> dict[str, list[Prisma]]:
    if somente is not None and RECORTE_NO_NUCLEO and _rs is not None and hasattr(_rs, "recortar_edicao"):
        saida = _recortar_edicao_no_nucleo(prismas, somente)
        if saida is not None:
            return saida
    if somente is not None:
        prismas = _vizinhanca_da_edicao(prismas, somente)
    todos = fechar_cantos(prismas)
    alvos = todos if somente is None else [p for p in todos if p.elemento_id in somente]
    cortadores = [q for q in todos if q.tipo in ("Pilar", "Viga")]       # só pilar e viga recortam alguém
    caixas = {p.id: _caixa(p) for p in alvos}
    if somente is not None and alvos:
        # J.7 (latência do G05A): na edição, só entram no índice os cortadores que tocam a caixa dos alvos em planta
        # (_caixas_tocam é estrita: quem não toca a união não toca nenhum alvo)
        uniao = (min(c[0] for c in caixas.values()), min(c[1] for c in caixas.values()),
                 max(c[2] for c in caixas.values()), max(c[3] for c in caixas.values()))
        cortadores = [q for q in cortadores if _caixas_tocam(uniao, _caixa(q))]
    for q in cortadores:
        caixas.setdefault(q.id, _caixa(q))
    indice: dict[tuple[int, int], list[Prisma]] = {}

    def celulas(c, p):
        # J.7: o índice também separa por cota (CELULA_Z), senão cada célula junta as ocorrências todas do tipo
        return _celulas(c, p.z0, p.z1)

    for q in cortadores:
        for cel in celulas(caixas[q.id], q):
            indice.setdefault(cel, []).append(q)
    from estructo.prioridade import ceder              # M11: noutra linha, cede a vez à tela entre os elementos
    saida: dict[str, list[Prisma]] = {}
    for p in alvos:
        ceder()
        vistos: dict[str, Prisma] = {}
        parciais: dict[str, Prisma] = {}
        for cel in celulas(caixas[p.id], p):
            for q in indice.get(cel, ()):
                if q.id not in vistos and _caixas_tocam(caixas[q.id], caixas[p.id]) and ganha(q, p):
                    vistos[q.id] = q
                elif q.id not in parciais and _caixas_tocam(caixas[q.id], caixas[p.id]) and ganha_em_parte(q, p):
                    parciais[q.id] = q
        pedacos = recortar(p, [*vistos.values(), *parciais.values()])
        pedacos += _sob_e_sobre(p, list(vistos.values()), list(parciais.values()), len(pedacos))
        saida.setdefault(p.elemento_id, []).extend(pedacos)
    _aparar_estacas(saida, todos)
    _recortar_em_3d(saida, todos)
    marcar_emendas(saida, todos)
    return saida


_CAMPOS_DA_PECA = ("id", "contorno", "furos", "z0", "z1", "emendas")


def _recortar_edicao_no_nucleo(prismas, somente) -> dict[str, list[Prisma]] | None:
    """IU.F163 (22/12/2026, frente do modelador: o 3D na tela ficava em dia centenas de ms depois do comando porque o
    recorte, noutra linha, disputava a trava do Python com a planta e cedia a vez a ela a cada elemento): o recorte da
    edição contado no núcleo em Rust (`estructo_nucleo.recortar_edicao`), sem a trava do Python. O núcleo repete passo a
    passo esta função (vizinhança, cantos em L, `recortar`, `_sob_e_sobre`, estacas, emendas) com o mesmo Clipper do
    pyclipper; aqui só se montam os prismas que mudaram (`replace` do de origem) e se faz o recorte em 3D da escada e
    da viga alavanca (`recortar_solido`, com os cortadores que o núcleo achou) e as emendas desses elementos depois
    dele, como em `_recortar_encontros`. None: o núcleo recusou (prisma ou polígono fora do que ele cobre) e a conta é a
    de sempre. Prova: tools/bench/recorte_nucleo_igual.py (igual ao Python, prisma a prisma, em 11 obras)."""
    if not isinstance(prismas, (tuple, list)):
        prismas = tuple(prismas)
    r = _rs.recortar_edicao(prismas, somente if isinstance(somente, (set, frozenset)) else set(somente))
    if r is None:
        return None
    pecas, todos = r
    saida: dict[str, list[Prisma]] = {}
    cortar_3d = []
    for elemento, lista in pecas:
        feitos = []
        for o, *mudou, perto in lista:
            base = prismas[o]
            mudancas = {k: v for k, v in zip(_CAMPOS_DA_PECA, mudou) if v is not None}
            feitos.append(replace(base, **mudancas) if mudancas else base)
            if perto is not None:
                cortar_3d.append((elemento, len(feitos) - 1, perto))
        saida[elemento] = feitos
    if cortar_3d:
        from estructo.geometria.recorte_malha import recortar_solido
        montados: dict[int, Prisma] = {}

        def cortador(i: int) -> Prisma:
            if i not in montados:
                o, ident, contorno = todos[i]
                mudancas = {k: v for k, v in (("id", ident), ("contorno", contorno)) if v is not None}
                montados[i] = replace(prismas[o], **mudancas) if mudancas else prismas[o]
            return montados[i]

        memo_cortadores: dict = {}
        for elemento, k, perto in cortar_3d:
            novo = recortar_solido(saida[elemento][k], [cortador(i) for i in perto], memo_cortadores)
            if novo is not None:
                saida[elemento][k] = novo
        marcar_emendas({e: saida[e] for e in dict.fromkeys(e for e, _k, _p in cortar_3d)}, None)
    return saida

# 28/11/2026 (Eng. Rodrigo, «recorte próprio agora»): encontros que o recorte em planta não resolve, cortados em 3D
# (`recorte_malha`): a viga alavanca na superfície da sapata ou do bloco (a sapata chanfrada recebe a viga pela rampa)
# e a escada na laje, na viga e no pilar em que chega (o lance sobe inclinado). Sem sobreposição: a tela, o IFC e os
# volumes que saem dele contam o concreto uma vez só.
CORTADORES_3D = {"VigaAlavanca": ("Sapata", "Bloco"), "Escada": ("Laje", "Viga", "Pilar")}


def _caixa_3d(p) -> tuple:
    x0, y0, x1, y1 = _caixa(p)
    return x0, y0, p.z0, x1, y1, p.z1


def _recortar_em_3d(saida: dict[str, list[Prisma]], todos) -> None:
    from estructo.geometria.recorte_malha import recortar_solido
    tipos = {t for ts in CORTADORES_3D.values() for t in ts}
    cortadores = [q for q in todos if q.tipo in tipos]
    if not cortadores:
        return
    caixas = {q.id: _caixa_3d(q) for q in cortadores}
    memo_cortadores: dict = {}                          # IU.F48: cada cortador feito uma vez na passada
    for lista in saida.values():
        for k, p in enumerate(lista):
            aceitos = CORTADORES_3D.get(p.tipo)
            if not aceitos:
                continue
            cp = _caixa_3d(p)
            perto = [q for q in cortadores if q.tipo in aceitos and q.elemento_id != p.elemento_id
                     and all(caixas[q.id][i] < cp[i + 3] - TOL_Z and cp[i] < caixas[q.id][i + 3] - TOL_Z
                             for i in range(3))]
            if perto:
                novo = recortar_solido(p, perto, memo_cortadores)
                if novo is not None:
                    lista[k] = novo
    for chave in list(saida):
        saida[chave] = [p for p in saida[chave] if p is not None]


def _aneis_da_malha(p: Prisma) -> list[tuple]:
    """Anéis na ordem e no sentido da malha da vista (contorno anti-horário, furos horários): o sólido fica à
    esquerda de cada lado."""
    def aberto(anel):
        pts = list(anel)
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts.pop()
        return pts
    contorno = aberto(p.contorno)
    if pg.area_assinada(contorno) < 0:
        contorno.reverse()
    saida = [contorno]
    for f in p.furos:
        f = aberto(f)
        if pg.area_assinada(f) > 0:
            f.reverse()
        saida.append(f)
    return saida


def _contido(a, b, c, d, tol: float = 1e-6) -> bool:
    """O segmento ab está sobre o segmento cd (colinear e dentro dele)."""
    dx, dy = d[0] - c[0], d[1] - c[1]
    n2 = dx * dx + dy * dy
    if n2 < tol * tol:
        return False
    n = math.sqrt(n2)
    for q in (a, b):
        if abs((q[0] - c[0]) * dy - (q[1] - c[1]) * dx) / n > tol:
            return False
        t = ((q[0] - c[0]) * dx + (q[1] - c[1]) * dy) / n2
        if t < -tol / n or t > 1 + tol / n:
            return False
    return True


def _dentro(ponto, q: Prisma, memo: dict | None = None) -> bool:
    """O ponto DENTRO do contorno de q e FORA de todos os furos. ADR-0017 (11/12/2026): com `memo` e o núcleo
    compilado, q vira uma `Regiao` lida uma vez e a conta roda lá (igual bit a bit; I3 do ranking: 4,9 milhões de
    chamadas por comando em `marcar_emendas`)."""
    if memo is not None and _rs is not None:
        guardado = memo.get(id(q))
        if guardado is None or guardado[0] is not q:
            guardado = (q, _rs.Regiao(q.contorno, q.furos))
            memo[id(q)] = guardado
        return guardado[1].dentro(ponto[0], ponto[1])
    if pg.ponto_no_poligono(ponto, q.contorno) != pg.DENTRO:
        return False
    return all(pg.ponto_no_poligono(ponto, f) == pg.FORA for f in q.furos)


_FOLGA_CAIXA = 1e-5     # `_contido` aceita até 2·tol (2 µm) fora do segmento: a caixa com 10 µm não perde nenhum


def _lados(q: Prisma, memo: dict) -> tuple:
    """Os lados dos anéis de q (na ordem de `_aneis_da_malha`) e as caixas deles em vetor, uma vez por prisma
    (11/12/2026: a laje de 1.644 cubetas refazia os anéis inteiros para cada lado do vizinho)."""
    guardado = memo.get(id(q))
    if guardado is not None and guardado[0] is q:
        return guardado[1]
    saida = _lados_da_planta(q.contorno, q.furos)
    memo[id(q)] = (q, saida)
    return saida


@functools.lru_cache(maxsize=1 << 16)
def _lados_da_planta(contorno, furos) -> tuple:
    """`_lados` pelo valor da planta (11/12/2026, modelador sem travar: a laje vizinha de vários prismas, ou repetida
    nos pavimentos tipo, não refaz os lados). Os vetores não são alterados por quem recebe."""
    q = _Geo(contorno, furos)
    lados = [(an[j], an[(j + 1) % len(an)]) for an in _aneis_da_malha(q) for j in range(len(an))]
    if lados:
        arr = np.asarray([(c[0], c[1], d[0], d[1]) for c, d in lados], dtype=np.float64)
        caixas = (np.minimum(arr[:, 0], arr[:, 2]) - _FOLGA_CAIXA, np.maximum(arr[:, 0], arr[:, 2]) + _FOLGA_CAIXA,
                  np.minimum(arr[:, 1], arr[:, 3]) - _FOLGA_CAIXA, np.maximum(arr[:, 1], arr[:, 3]) + _FOLGA_CAIXA)
    else:
        caixas = None
    return lados, caixas


_BLOCO_LADOS = 1 << 22      # elementos da matriz lados de p × lados de q montada de uma vez


def _caixas_dos_furos(q: Prisma, memo: dict):
    """Caixas dos furos de q com a folga de 2·TOL de `pg.ponto_no_poligono` (xmin, xmax, ymin, ymax), em vetor, uma
    vez por prisma."""
    guardado = memo.get(("furos", id(q)))
    if guardado is not None and guardado[0] is q:
        return guardado[1]
    folga = 2.0 * pg.TOL
    caixas = None
    if q.furos:
        x0, x1, y0, y1 = [], [], [], []
        for f in q.furos:
            xs = [v[0] for v in f]
            ys = [v[1] for v in f]
            x0.append(min(xs) - folga if xs else math.inf)
            x1.append(max(xs) + folga if xs else -math.inf)
            y0.append(min(ys) - folga if ys else math.inf)
            y1.append(max(ys) + folga if ys else -math.inf)
        caixas = (np.asarray(x0), np.asarray(x1), np.asarray(y0), np.asarray(y1))
    memo[("furos", id(q))] = (q, caixas)
    return caixas


def _dentro_varios(pontos: list, q: Prisma, memo: dict) -> list[bool]:
    """`_dentro(ponto, q)` de cada ponto, com os furos de q triados pela caixa em matriz: o ponto fora da caixa (com
    2·TOL de folga) de um furo dá FORA nele sem percorrer as arestas, a mesma resposta de `pg.ponto_no_poligono`
    (fluidez, 11/12/2026: a laje nervurada de 1.400 cubetas percorria todos os furos para cada lado do vizinho).
    ADR-0017: com o núcleo compilado, q vira uma `Regiao` (lida uma vez, guardada em `memo`) e a conta inteira roda lá,
    com a mesma resposta."""
    if _rs is not None:
        chave = ("regiao", id(q))
        guardado = memo.get(chave)
        if guardado is None or guardado[0] is not q:
            guardado = memo[chave] = (q, _rs.Regiao(q.contorno, q.furos))
        return guardado[1].dentro_lote(pontos)
    saida = [pg.ponto_no_poligono(pt, q.contorno) == pg.DENTRO for pt in pontos]
    caixas = _caixas_dos_furos(q, memo)
    quais = [k for k, ok in enumerate(saida) if ok]
    if caixas is None or not quais:
        return saida
    x0, x1, y0, y1 = caixas
    xy = np.asarray([pontos[k] for k in quais], dtype=np.float64)
    x, y = xy[:, 0:1], xy[:, 1:2]
    passo = max(1, _BLOCO_LADOS // len(x0))
    for k0 in range(0, len(quais), passo):
        sl = slice(k0, k0 + passo)
        linhas, colunas = np.nonzero((x0 <= x[sl]) & (x[sl] <= x1) & (y0 <= y[sl]) & (y[sl] <= y1))
        for i, j in zip(linhas.tolist(), colunas.tolist()):
            k = quais[k0 + i]
            if saida[k] and pg.ponto_no_poligono(pontos[k], q.furos[j]) != pg.FORA:
                saida[k] = False
    return saida


def _lados_sobre(lados_p: list, caixas_p: tuple, q: Prisma, memo: dict) -> list[int]:
    """Índices dos lados (a, b) de `lados_p` que estão sobre um lado de q: `_sobre_um_lado` de cada lado de p de uma
    vez, com a triagem pelas caixas em matriz (as mesmas comparações) e `_contido` só nos pares que passam."""
    lados_q, caixas_q = _lados(q, memo)
    if not lados_q:
        return []
    qx0, qx1, qy0, qy1 = caixas_q
    xa, xb, ya, yb = caixas_p
    passo = max(1, _BLOCO_LADOS // len(lados_q))
    saida = []
    for k in range(0, len(lados_p), passo):
        sl = slice(k, k + passo)
        m = ((qx0[None, :] <= xa[sl, None]) & (xb[sl, None] <= qx1[None, :])
             & (qy0[None, :] <= ya[sl, None]) & (yb[sl, None] <= qy1[None, :]))
        linhas, colunas = np.nonzero(m)
        if not len(linhas):
            continue
        cortes = np.flatnonzero(np.diff(linhas)) + 1
        for ls, cs in zip(np.split(linhas, cortes), np.split(colunas, cortes)):
            i = k + int(ls[0])
            a, b = lados_p[i][2], lados_p[i][3]
            if any(_contido(a, b, *lados_q[j]) for j in cs.tolist()):
                saida.append(i)
    return saida


def marcar_emendas(saida: dict[str, list[Prisma]], todos) -> None:
    """Sem linhas fantasmas (pedido do Eng. Rodrigo de 27/11/2026): onde um prisma termina e outro do MESMO elemento
    começa na mesma cota, com o lado sobre um lado do outro e o sólido do mesmo lado (emenda de lances do pilar,
    trechos empilhados), a face lateral continua plana e a aresta do anel some da vista. Entre elementos diferentes a
    linha fica (o Trimble desenha o contorno de cada objeto).

    Na edição (`recortar_encontros` com `somente`), `saida` só tem os elementos refeitos, e só eles são marcados.
    Fluidez (11/12/2026): os lados de p contra os de cada vizinho q em matriz e os furos de q triados pela caixa; as
    condições são as de sempre (lado sobre um lado de q e o ponto 1 mm para dentro do sólido dentro de q)."""
    grupos: dict[str, list[Prisma]] = {}
    for lista in saida.values():
        for p in lista:
            if not getattr(p, "vertices", ()) and p.tipo not in ("Cubeta", "Enchimento"):
                grupos.setdefault(p.elemento_id, []).append(p)
    for lista in saida.values():
        for k, p in enumerate(lista):
            outros = grupos.get(p.elemento_id, [])
            if len(outros) < 2 or getattr(p, "vertices", ()) or p.tipo in ("Cubeta", "Enchimento"):
                continue
            acima = [q for q in outros if q is not p and abs(q.z0 - p.z1) <= TOL_Z]
            abaixo = [q for q in outros if q is not p and abs(q.z1 - p.z0) <= TOL_Z]
            if not acima and not abaixo:
                continue
            marcas = _marcas_de_emenda(p.contorno, p.furos, tuple((q.contorno, q.furos) for q in acima),
                                       tuple((q.contorno, q.furos) for q in abaixo))
            if marcas:
                lista[k] = replace(p, emendas=frozenset(marcas))


class _Geo:
    """Só a planta de um prisma (o que as emendas olham)."""
    __slots__ = ("contorno", "furos")

    def __init__(self, contorno, furos) -> None:
        self.contorno, self.furos = contorno, furos


@functools.lru_cache(maxsize=1 << 16)
def _marcas_de_emenda(contorno, furos, geo_acima: tuple, geo_abaixo: tuple) -> frozenset:
    """Lados dos anéis de p (na ordem de `_aneis_da_malha`) sobre um lado de um vizinho acima (z1) ou abaixo (z0)
    com o sólido do mesmo lado. Só depende da planta de p e da dos vizinhos: guardado pelo valor (11/12/2026,
    modelador sem travar: a laje nervurada repetida nos pavimentos tipo era refeita em cada um a cada comando, e as
    lajes que o comando não toca também)."""
    p = _Geo(contorno, furos)
    acima = [_Geo(*g) for g in geo_acima]
    abaixo = [_Geo(*g) for g in geo_abaixo]
    memo_lados: dict = {}
    lados_p = []          # (ia, i, a, b, ponto 1 mm para dentro do sólido, à esquerda do lado, no meio dele)
    for ia, anel in enumerate(_aneis_da_malha(p)):
        m = len(anel)
        for i in range(m):
            a, b = anel[i], anel[(i + 1) % m]
            comp = math.dist(a, b)
            if comp < 1e-9:
                continue
            meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            dentro = (meio[0] - (b[1] - a[1]) / comp * 1e-3, meio[1] + (b[0] - a[0]) / comp * 1e-3)
            lados_p.append((ia, i, a, b, dentro))
    if not lados_p:
        return frozenset()
    arr = np.asarray([(a[0], a[1], b[0], b[1]) for _, _, a, b, _ in lados_p], dtype=np.float64)
    caixas_p = (np.minimum(arr[:, 0], arr[:, 2]), np.maximum(arr[:, 0], arr[:, 2]),
                np.minimum(arr[:, 1], arr[:, 3]), np.maximum(arr[:, 1], arr[:, 3]))
    marcas = set()
    for cota, vizinhos in (("z1", acima), ("z0", abaixo)):
        for q in vizinhos:
            sobre = [i for i in _lados_sobre(lados_p, caixas_p, q, memo_lados)
                     if (lados_p[i][0], lados_p[i][1], cota) not in marcas]
            if not sobre:
                continue
            for i, ok in zip(sobre, _dentro_varios([lados_p[i][4] for i in sobre], q, memo_lados)):
                if ok:
                    marcas.add((lados_p[i][0], lados_p[i][1], cota))
    return frozenset(marcas)


def ganha_em_parte(q: Prisma, p: Prisma) -> bool:
    """Vigas que se cruzam com faixas de cota que só se sobrepõem em parte (decisão do Eng. Rodrigo de 27/11/2026):
    a mais alta fica inteira; com a mesma altura, a primeira na ordem estável (`_ordem`: nome e geometria, não o
    UUID; VI.10b5, D-1226). A outra é cortada na face dela só no trecho de cota em comum (`_sob_e_sobre`)."""
    if q.tipo != "Viga" or p.tipo != "Viga" or q.elemento_id == p.elemento_id:
        return False
    if not (q.z0 < p.z1 - TOL_Z and p.z0 < q.z1 - TOL_Z):
        return False                          # não se sobrepõem em cota
    if (q.z0 <= p.z0 + TOL_Z and q.z1 >= p.z1 - TOL_Z) or (p.z0 <= q.z0 + TOL_Z and p.z1 >= q.z1 - TOL_Z):
        return False                          # uma contém a outra: é o caso de `ganha`
    hq, hp = q.z1 - q.z0, p.z1 - p.z0
    return hq > hp + TOL_Z or (abs(hq - hp) <= TOL_Z and _ordem(q) < _ordem(p))


def _sob_e_sobre(p: Prisma, inteiros: list[Prisma], parciais: list[Prisma], ja: int) -> list[Prisma]:
    """Parte de `p` sob a planta de cada cortador parcial, só nas cotas fora da faixa dele (abaixo e acima), menos o
    que os cortadores inteiros e os outros parciais já cobrem. IDs com sufixo `~k` seguindo os de `recortar`."""
    saida: list[Prisma] = []
    k = ja
    for i, q in enumerate(parciais):
        pc = pyclipper.Pyclipper()
        pc.AddPath(_int(p.contorno), pyclipper.PT_SUBJECT, True)
        pc.AddPath(_int(q.contorno), pyclipper.PT_CLIP, True)
        try:
            inter = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        except pyclipper.ClipperException:
            continue
        outros = [*inteiros, *parciais[:i]]
        for z0, z1 in ((p.z0, q.z0), (q.z1, p.z1)):
            if z1 - z0 <= TOL_Z:
                continue
            for anel in inter:
                base = replace(p, contorno=_real(anel), furos=())
                for x in recortar(base, outros):
                    k += 1
                    saida.append(replace(x, id=p.id if k == 1 else f"{p.id}~{k}", z0=z0, z1=z1))
    return saida


def _aparar_estacas(saida: dict[str, list[Prisma]], todos) -> None:
    """Estaca cortada na face de baixo do bloco ou da sapata (pedido do Eng. Rodrigo de 27/11/2026: elementos cortados
    na face, sem geometria sobreposta). O embutimento da estaca no bloco continua no cálculo; o desenho e o IFC param
    na face. Só quando a estaca está inteira dentro da planta do bloco: o resto fica como está."""
    apoios = [q for q in todos if q.tipo in ("Bloco", "Sapata") and not getattr(q, "vertices", ())]
    if not apoios:
        return
    for lista in saida.values():
        for k, p in enumerate(lista):
            if p.tipo != "Estaca" or getattr(p, "vertices", ()):
                continue
            area = pg.area(p.contorno)
            for q in apoios:
                if not (q.z0 + TOL_Z < p.z1 and p.z0 < q.z0 - TOL_Z):
                    continue                    # não entra no bloco pela face de baixo
                if not _caixas_tocam(_caixa(q), _caixa(p)):
                    continue
                if area_em_comum(p.contorno, q.contorno) >= area * (1 - 1e-4):     # µm do Clipper
                    p = lista[k] = replace(p, z1=q.z0)


def area_em_comum(p1, p2) -> float:
    """Área (m²) da interseção de dois polígonos simples pelo Clipper; lados comuns não contam (J.3: a laje desenhada
    não pode entrar em outra, mas pode encostar nela pela viga)."""
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int(p1), pyclipper.PT_SUBJECT, True)
    pc.AddPath(_int(p2), pyclipper.PT_CLIP, True)
    try:
        partes = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    except pyclipper.ClipperException:
        return 0.0
    return sum(abs(pyclipper.Area(c)) for c in partes) / ESCALA ** 2
