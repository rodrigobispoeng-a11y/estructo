"""Cena das capturas visuais VTK × three.js (I.2, ADR-0005; pedido do Eng. Rodrigo em 09/11/2026).

O ensaio de desempenho desenhou cinza chapado, sem arestas e sem suavização, de propósito. Aqui os dois
candidatos desenham o mesmo edifício, com as mesmas câmeras e o mesmo acabamento (suavização de bordas,
arestas pretas, oclusão ambiente, transparência, corte e seleção), para comparar o visual lado a lado.

Sem Qt e sem GPU: só a geometria (numpy) e a lista das vistas. Edifício gerado pelo modelador
(`estructo.geometria.solidos`), em grupos: estrutura (pilares e vigas), lajes e o elemento selecionado.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

LARGURA, ALTURA = 1600, 900
CAMPO_VISAO = 45.0                           # graus, vertical
DESLOCAMENTO_UTM = (500_000.0, 7_400_000.0, 0.0)  # m, coordenadas UTM típicas do Sul/Sudeste

# Cores comuns (RGB 0–1), escolhidas para lembrar um visualizador BIM: concreto claro, fundo cinza-azulado
COR_FUNDO = (0.914, 0.929, 0.945)            # #e9edf1
COR_CONCRETO = (0.784, 0.769, 0.737)         # #c8c4bc
COR_LAJE = (0.835, 0.824, 0.800)             # #d5d2cc
COR_SELECAO = (0.184, 0.498, 0.847)          # #2f7fd8
COR_ARESTA = (0.15, 0.15, 0.15)
LARGURA_ARESTA = 1.5                          # px
LARGURA_ARESTA_SELECAO = 3.0                  # px
OPACIDADE_LAJE_TRANSPARENTE = 0.35
FOLGA_SELECAO = 0.003                         # m: a caixa da seleção cobre o elemento sem brigar pela face


@dataclass
class Grupo:
    nome: str
    posicoes: np.ndarray       # (V, 3) float64
    triangulos: np.ndarray     # (T, 3) uint32


@dataclass
class Vista:
    nome: str
    titulo: str
    olho: tuple[float, float, float]
    alvo: tuple[float, float, float]
    corte: tuple[tuple, tuple] | None = None      # (ponto, normal): mantém o lado da normal
    lajes_transparentes: bool = False
    selecao: bool = False
    utm: bool = False
    nota: str = ""
    perto: float = 0.1
    longe: float = 400.0
    cima: tuple[float, float, float] = field(default=(0.0, 0.0, 1.0))


def _prisma(base, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    """Prisma de base convexa anti-horária; normais para fora."""
    from tools.ensaio_renderer.cargas import prisma
    v, t = prisma(np.asarray(base, dtype=np.float64), z0, z1)
    v = v.astype(np.float64)
    n = len(base)                      # sem a passagem por float32 de cargas.prisma
    v[:n, :2], v[:n, 2] = base, z0
    v[n:, :2], v[n:, 2] = base, z1
    return v, t


def _juntar(nome: str, pecas) -> Grupo:
    if not pecas:
        return Grupo(nome, np.zeros((0, 3)), np.zeros((0, 3), dtype=np.uint32))
    inicio = np.cumsum([0] + [len(v) for v, _ in pecas])
    pos = np.concatenate([v for v, _ in pecas])
    tri = np.concatenate([t + inicio[k] for k, (_, t) in enumerate(pecas)]).astype(np.uint32)
    return Grupo(nome, pos, tri)


def edificio_modelo():
    """7 níveis de 3 m (térreo e 6 lajes), 4 × 2 vãos de 5 m, pilares 25 × 50, vigas 15 × 50, lajes de 12 cm
    entre as faces das vigas, e um vão sem laje em todos os pisos (escada), para dar profundidade."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, Pilar, Viga, sincronizar_lances
    pavs = [Pavimento(f"Pavimento {k}", 3.0 * k, 3.0, "Tipo") for k in range(7)]
    e = Edificio("Capturas", "Residencial", pavimentos=pavs)
    xs, ys = [5.0 * i for i in range(5)], [5.0 * j for j in range(3)]
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            p = Pilar(f"P{i}{j}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[-1].id)   # D-590: chega ao nível 6 (18 m)
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = 0.25, 0.50
            e.pilares.append(p)
    meia = 0.075
    for pav in pavs[1:]:
        for y in ys:
            pav.vigas.append(Viga("VX", b=0.15, h=0.50, pontos=[(xs[0], y), (xs[-1], y)]))
        for x in xs:
            pav.vigas.append(Viga("VY", b=0.15, h=0.50, pontos=[(x, ys[0]), (x, ys[-1])]))
        for x0, x1 in zip(xs, xs[1:]):
            for y0, y1 in zip(ys, ys[1:]):
                if (x0, y0) == (10.0, 0.0):
                    continue                                   # vão da escada
                pav.lajes.append(Laje("L", contorno=[(x0 + meia, y0 + meia), (x1 - meia, y0 + meia),
                                                     (x1 - meia, y1 - meia), (x0 + meia, y1 - meia)],
                                      espessura=0.12))
    return e


def grupos(utm: bool = False) -> dict[str, Grupo]:
    """Estrutura (pilares e vigas), lajes e a seleção: o lance do pilar da fachada em x = 10 m, de 6 a 9 m."""
    from estructo.geometria.solidos import solidos_do_edificio
    estrutura, lajes, selecao = [], [], []
    for prismas in solidos_do_edificio(edificio_modelo()).values():
        for p in prismas:
            peca = _prisma(p.contorno, p.z0, p.z1)
            (lajes if p.tipo == "Laje" else estrutura).append(peca)
            cx, cy, cz = p.centroide
            if p.tipo == "Pilar" and abs(cx - 10.0) < 1e-6 and abs(cy) < 1e-6 and abs(cz - 7.5) < 1e-6:
                xs = [c[0] for c in p.contorno]
                ys = [c[1] for c in p.contorno]
                f = FOLGA_SELECAO
                base = [(min(xs) - f, min(ys) - f), (max(xs) + f, min(ys) - f),
                        (max(xs) + f, max(ys) + f), (min(xs) - f, max(ys) + f)]
                selecao.append(_prisma(base, p.z0 - f, p.z1 + f))
    saida = {"estrutura": _juntar("estrutura", estrutura), "lajes": _juntar("lajes", lajes),
             "selecao": _juntar("selecao", selecao)}
    if not selecao:
        raise RuntimeError("pilar da seleção não encontrado")
    if utm:
        d = np.array(DESLOCAMENTO_UTM)
        for g in saida.values():
            g.posicoes = g.posicoes + d
    return saida


def _mais(p, d=DESLOCAMENTO_UTM):
    return tuple(float(p[i] + d[i]) for i in range(3))


VISTAS: list[Vista] = [
    Vista("1-geral", "Vista geral", (-9.0, -20.0, 20.0), (10.0, 5.0, 8.0),
          nota="Sombreado, arestas e oclusão ambiente."),
    Vista("2-detalhe", "Detalhe de um nó pilar–viga–laje", (7.6, -3.1, 10.1), (10.0, 0.6, 8.7), perto=0.05,
          nota="Mostra a suavização das bordas e a espessura das arestas de perto."),
    Vista("3-corte", "Corte em x = 12,5 m", (-4.0, -14.0, 17.0), (16.0, 5.0, 8.0),
          corte=((12.5, 0.0, 0.0), (1.0, 0.0, 0.0)),
          nota="Plano de corte mantendo x ≥ 12,5 m (as duas bibliotecas não fecham a face cortada)."),
    Vista("4-transparencia", "Lajes transparentes", (-9.0, -19.0, 31.0), (10.0, 5.0, 8.0),
          lajes_transparentes=True, nota=f"Lajes com {int(OPACIDADE_LAJE_TRANSPARENTE * 100)} % de opacidade."),
    Vista("5-selecao", "Pilar selecionado", (0.5, -12.5, 12.5), (10.0, 2.0, 7.5), selecao=True,
          nota="Elemento selecionado em azul com aresta mais grossa."),
    Vista("6-utm", "Detalhe com coordenadas UTM", _mais((7.6, -3.1, 10.1)), _mais((10.0, 0.6, 8.7)), perto=0.05,
          utm=True, nota="Mesmo detalhe da vista 2, com o edifício em (500 000; 7 400 000) m. Sem correção "
                         "manual: o three.js precisa deslocar a origem à mão, o VTK desloca sozinho."),
]
