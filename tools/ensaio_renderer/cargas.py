"""Cargas do ensaio do renderer (I.2, PLANEJAMENTO 14.4): conjuntos sintéticos e um edifício do modelador.

Tudo vira uma malha de triângulos única, com o índice do elemento por vértice e o intervalo de vértices de
cada elemento (para atualizar um elemento sem refazer a malha). Sem Qt, sem GPU; numpy só.

Conjuntos (semente fixa, repetíveis):
- "1k", "10k", "100k": 80 % barras finas (seção 12,5 × 12,5 mm, comprimento 1 a 6 m, nas três direções) e
  20 % peças de concreto (seção 20 a 40 cm), numa caixa de 30 × 20 × 30 m. O elemento 0 é a "barra alvo" da
  seleção: fina, à frente do conjunto (y = −2 m), no meio da altura, com quatro barras finas paralelas a 20 e
  40 mm acima e abaixo (elementos 1 a 4; a 8 m da câmera, ≈ 1 px de folga entre as faces).
- "edificio": 10 pavimentos de 3 m, malha de 6 × 5 pilares a cada 5 m, vigas nos eixos e uma laje por vão,
  gerado pelo modelador (`estructo.geometria.solidos`).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CONJUNTOS = ("1k", "10k", "100k", "edificio")
TAMANHOS = {"1k": 1_000, "10k": 10_000, "100k": 100_000}
SEMENTE = 20261109
LADO_BARRA = 0.0125


@dataclass
class Malha:
    nome: str
    posicoes: np.ndarray      # (V, 3) float32
    triangulos: np.ndarray    # (T, 3) uint32
    elemento: np.ndarray      # (V,) uint32, índice do elemento de cada vértice
    inicio: np.ndarray        # (E + 1,) uint32: vértices do elemento k em [inicio[k], inicio[k + 1])
    finos: int = 0            # quantos elementos são barras finas
    alvo: int = 0             # elemento que a seleção do ensaio tem de acertar

    @property
    def n_elementos(self) -> int:
        return len(self.inicio) - 1

    def resumo(self) -> dict:
        return {"conjunto": self.nome, "elementos": int(self.n_elementos), "barras_finas": int(self.finos),
                "vertices": int(len(self.posicoes)), "triangulos": int(len(self.triangulos))}


def prisma(base: np.ndarray, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    """Prisma de base convexa anti-horária (n vértices): 2n vértices e 2(n − 2) + 2n triângulos, com as
    normais para fora (tampa de baixo invertida)."""
    n = len(base)
    v = np.zeros((2 * n, 3), dtype=np.float32)
    v[:n, :2], v[:n, 2] = base, z0
    v[n:, :2], v[n:, 2] = base, z1
    t = []
    for i in range(1, n - 1):
        t.append((0, i + 1, i))               # fundo, visto de baixo
        t.append((n, n + i, n + i + 1))       # topo
    for i in range(n):
        j = (i + 1) % n
        t.append((i, j, n + j))
        t.append((i, n + j, n + i))
    return v, np.array(t, dtype=np.uint32)


def caixa(x0, y0, z0, x1, y1, z1) -> tuple[np.ndarray, np.ndarray]:
    base = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], dtype=np.float64)
    return prisma(base, z0, z1)


def _juntar(nome: str, pecas: list[tuple[np.ndarray, np.ndarray]], finos: int) -> Malha:
    inicio = np.zeros(len(pecas) + 1, dtype=np.uint32)
    for k, (v, _) in enumerate(pecas):
        inicio[k + 1] = inicio[k] + len(v)
    posicoes = np.concatenate([v for v, _ in pecas])
    triangulos = np.concatenate([t + inicio[k] for k, (_, t) in enumerate(pecas)])
    elemento = np.repeat(np.arange(len(pecas), dtype=np.uint32), np.diff(inicio))
    return Malha(nome, posicoes.astype(np.float32), triangulos.astype(np.uint32), elemento, inicio, finos)


def sintetico(nome: str) -> Malha:
    n = TAMANHOS[nome]
    rng = np.random.default_rng(SEMENTE + n)
    pecas = [caixa(10.0, -2.0 - LADO_BARRA, 15.0, 13.0, -2.0, 15.0 + LADO_BARRA)]    # barra alvo
    # vizinhas finas paralelas, eixos a 20 e 40 mm acima e abaixo: folga de 7,5 mm (≈ 1 px a 8 m) entre faces
    for dz in (-0.040, -0.020, 0.020, 0.040):
        pecas.append(caixa(10.0, -2.0 - LADO_BARRA, 15.0 + dz, 13.0, -2.0, 15.0 + dz + LADO_BARRA))
    finos = 1 + int(0.8 * (n - 1))
    for k in range(len(pecas), n):
        x, y, z = rng.uniform((0, 0, 0), (30, 20, 30))
        if k < finos:
            comp, lado, eixo = rng.uniform(1.0, 6.0), LADO_BARRA, int(rng.integers(3))
            d = [lado, lado, lado]
        else:
            comp, eixo = rng.uniform(1.0, 5.0), int(rng.integers(3))
            d = list(rng.uniform(0.20, 0.40, 3))
        d[eixo] = comp
        pecas.append(caixa(x, y, z, x + d[0], y + d[1], z + d[2]))
    return _juntar(nome, pecas, finos)


def edificio_modelo():
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, Pilar, Viga, sincronizar_lances
    # D-590: o lance fica na planta a que chega; a planta 10 (30 m, sem vigas nem lajes) recebe o último lance e mantém
    # a carga do ensaio (30 pilares × 10 lances de 0 a 30 m)
    pavs = [Pavimento(f"Pavimento {k}", 3.0 * k, 3.0, "Tipo") for k in range(11)]
    e = Edificio("Ensaio", "Residencial", pavimentos=pavs)
    xs, ys = [5.0 * i for i in range(6)], [5.0 * j for j in range(5)]
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            p = Pilar(f"P{i}{j}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[-1].id)
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = 0.25, 0.50
            e.pilares.append(p)
    for pav in pavs[1:10]:
        for y in ys:
            pav.vigas.append(Viga("VX", b=0.15, h=0.50, pontos=[(xs[0], y), (xs[-1], y)]))
        for x in xs:
            pav.vigas.append(Viga("VY", b=0.15, h=0.50, pontos=[(x, ys[0]), (x, ys[-1])]))
        for x0, x1 in zip(xs, xs[1:]):
            for y0, y1 in zip(ys, ys[1:]):
                pav.lajes.append(Laje("L", contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=0.12))
    return e


def edificio() -> Malha:
    """Alvo da seleção: o lance de pilar da fachada da frente (y mínimo) em x = 15 m, no 5º pavimento (fica
    do lado mantido pelo corte em x = 11 m)."""
    from estructo.geometria.solidos import solidos_do_edificio
    pecas, alvo = [], 0
    for prismas in solidos_do_edificio(edificio_modelo()).values():
        for p in prismas:
            cx, cy, cz = p.centroide
            if p.tipo == "Pilar" and abs(cx - 15.0) < 1e-6 and abs(cy) < 1e-6 and abs(cz - 13.5) < 1e-6:
                alvo = len(pecas)
            pecas.append(prisma(np.array(p.contorno), p.z0, p.z1))
    m = _juntar("edificio", pecas, 0)
    m.alvo = alvo
    return m


def carregar(nome: str) -> Malha:
    return edificio() if nome == "edificio" else sintetico(nome)


def deslocar(malha: Malha, elementos: np.ndarray, dz: float) -> np.ndarray:
    """Novas posições dos vértices dos elementos dados, subidos de dz (a "edição" do ensaio)."""
    faixas = [np.arange(malha.inicio[k], malha.inicio[k + 1]) for k in elementos]
    idx = np.concatenate(faixas)
    malha.posicoes[idx, 2] += np.float32(dz)
    return idx
