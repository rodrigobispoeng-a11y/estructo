"""PRE.8: a laje alveolar na vista 3D: cada painel com a seção e os recortes reais, as faixas concretadas no local e a capa. Sem Qt.

Só a vista usa estes sólidos: o peso próprio sai do prisma da laje menos os alvéolos (`cargas.somatorios`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

from estructo.geometria.guardados import Chave
from estructo.geometria.solidos import Prisma, SolidoMalha, _anti_horario

PAINEL = "Painel"
QUINA = math.cos(math.radians(25.0))        # dobra menor que isso é curva do alvéolo, sem aresta


@dataclass(frozen=True)
class PainelNaVista(SolidoMalha):
    """Um painel. O elemento é a laje: clicar nele seleciona a laje."""
    cor: tuple | None = None


def solidos(laje, base: list[Prisma]) -> list[Prisma]:
    """`base`: os prismas da laje inteira, um por ocorrência."""
    n = laje.nervura
    secao = Chave((tuple(map(tuple, n.painel.contorno)), tuple(tuple(map(tuple, a)) for a in n.painel.alveolos)))
    saida: list[Prisma] = []
    for p in base:
        z = p.z1 - n.capa
        if n.capa > 0.0:
            saida.append(replace(p, z0=z))
        saida += [replace(p, id=f"{p.id}:faixa:{k}", contorno=_anti_horario(c), furos=(), z1=z, topo_coberto=True)
                  for k, c in enumerate(n.faixas_moldadas, 1)]
        saida += [_painel(q, n, secao, f"{p.id}:painel:{k}", p, z - n.painel.altura) for k, q in enumerate(n.paineis, 1)]
    return saida


def _painel(q, nervura, secao: Chave, ident: str, p: Prisma, z0: float) -> PainelNaVista:
    c, s = math.cos(math.radians(nervura.angulo)), math.sin(math.radians(nervura.angulo))

    def local(anel):
        return [(c * x + s * y, -s * x + c * y) for x, y in anel]
    fora = local(q.contorno)
    x0, y0 = min(x for x, _y in fora), min(y for _x, y in fora)

    def chave(anel):
        return tuple((round(x - x0, 5), round(y - y0, 5)) for x, y in anel)
    (x, y, z), tris, arestas, volume = _malha_em_colunas(chave(fora), tuple(chave(local(f)) for f in q.furos), secao, q.corte_0)
    x, y = x + x0, y + y0
    pontos = tuple(zip((c * x - s * y).tolist(), (s * x + c * y).tolist(), (z + z0).tolist()))
    return PainelNaVista(ident, p.elemento_id, PAINEL, p.pavimento_id, p.ocorrencia, _anti_horario(q.contorno),
                         tuple(_anti_horario(f) for f in q.furos), z0, z0 + nervura.painel.altura, True, pontos, tris, arestas,
                         volume_exato=volume)


@lru_cache(maxsize=512)
def _malha_em_colunas(contorno, furos, secao: Chave, corte: float) -> tuple:
    """A `malha_local` com os vértices em três colunas (x, y e z), para levar o painel ao lugar de uma vez."""
    import numpy as np
    vert, *resto = malha_local(contorno, furos, *secao, corte)
    return tuple(np.array(vert, dtype=float).reshape(-1, 3).T), *resto


@lru_cache(maxsize=512)
def malha_local(contorno, furos, secao, alveolos, corte: float) -> tuple:
    """(vértices, triângulos, arestas, volume) do painel com a ponta em x = 0, a borda em y = 0 e o fundo em z = 0: a seção
    extrudada no comprimento, só onde a planta tem painel. Guardada: painéis iguais têm a mesma."""
    import numpy as np
    from estructo.geometria.booleanas import _kernel
    m3 = _kernel()
    x1, altura = max(x for x, _y in contorno), max(z for _y, z in secao)
    # (y, z, x) → (x, y, z): permutação direta, as faces seguem para fora
    aneis = [[(y - corte, z) for y, z in _anti_horario(secao)], *([(y - corte, z) for y, z in _horario(a)] for a in alveolos)]
    barra = m3.CrossSection(aneis).extrude(x1)
    barra = barra.transform([[0.0, 0.0, 1.0, 0.0], [1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])
    planta = m3.CrossSection([_anti_horario(contorno), *(_horario(f) for f in furos)])
    corpo = barra ^ planta.extrude(altura + 0.2).translate([0.0, 0.0, -0.1])
    m = corpo.to_mesh64()
    vert, tris = np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts, dtype=int)
    a, b, c = (vert[tris[:, k]] for k in range(3))
    normais = np.cross(b - a, c - a)
    normais /= np.maximum(np.linalg.norm(normais, axis=1, keepdims=True), 1e-30)
    arestas = _arestas(vert, tris, normais, altura)
    return tuple(map(tuple, vert.tolist())), tuple(map(tuple, tris.tolist())), arestas, float(corpo.volume())


def _arestas(vert, tris, normais, altura: float) -> tuple:
    """As arestas à vista: as quinas e as de borda, na ordem em que os triângulos as trazem. Em colunas (MT.2i): cada vão novo da laje
    pede a malha de um painel novo, com centenas de triângulos."""
    import numpy as np
    lados = np.sort(tris[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    _codigos, primeiro, de_quem, vezes = np.unique(lados[:, 0] * len(vert) + lados[:, 1], return_index=True, return_inverse=True, return_counts=True)
    em_ordem = np.argsort(de_quem, kind="stable")                     # os lados iguais juntos, na ordem dos triângulos
    comeco = np.cumsum(vezes) - vezes
    um, outro = em_ordem[comeco] // 3, em_ordem[comeco + np.minimum(vezes, 2) - 1] // 3
    quina = (vezes != 2) | (np.einsum("ij,ij->i", normais[um], normais[outro]) < QUINA)
    escolhidas = lados[np.sort(primeiro[quina])].tolist()
    pontos = vert.tolist()
    return tuple((i, j) for i, j in escolhidas if not _sem_traco(pontos[i], pontos[j], altura))


def _sem_traco(a, b, altura: float) -> bool:
    """As arestas do topo ficam sob a capa e apareceriam através dela na vista de longe; a que corre no comprimento entre o fundo e o
    topo é do alvéolo e, na peça selecionada, cobriria a face."""
    if min(a[2], b[2]) > altura - 1e-4:
        return True
    return abs(a[0] - b[0]) > 1e-4 and abs(a[2] - b[2]) < 1e-6 and 1e-4 < a[2]


def _horario(anel) -> list:
    return list(_anti_horario(anel))[::-1]


def ocupado(prismas) -> list[tuple]:
    """(elemento, planta, z0, z1) dos painéis: o que eles tiram do concreto lançado depois, em volta e em cima da viga."""
    return [(p.elemento_id, p.contorno, p.z0, p.z1) for p in prismas]


