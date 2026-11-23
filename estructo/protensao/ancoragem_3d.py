"""W.8a (23/11/2026): o bloco realista da ancoragem monocordoalha do VigaCalc em malhas para o 3D do Estructo. Sem Qt.

Pedido do Eng. Rodrigo (23/11/2026, 16h57 Cuiabá): «utilize o mesmo bloco realista do vigacalc para representar a
ancoragem (utilize as mesmas cores também)». As peças são as do app (`protensao_3d.pecas_ancoragem`: placa com aba,
furos e nervuras, cabeçote, cunhas bipartidas, cap, vedação, tubo de transição e, na ativa, o pocket former), e a
geometria repete a da vista three.js do app (`interface/vista3d_protensao/vista.js`, `pecaGeo`): «ext_ab» é o contorno
em (a, b) extrudado em u, «ext_au» o contorno em (a, u) extrudado em b e «rev» o perfil (r, u) girado em torno do eixo
do cabo (a = r·sen φ, b = r·cos φ). Coordenadas locais em cm: u ao longo do cabo, da face para dentro; a na direção
maior da placa; b na menor. As cores e a opacidade do pocket são as do app (`COR` e `mats` de vista.js).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from estructo.geometria.triangulacao import triangular
from estructo.protensao.vigacalc import protensao_3d as p3


def _hex(c: int) -> tuple[float, float, float]:
    return ((c >> 16) & 255) / 255.0, ((c >> 8) & 255) / 255.0, (c & 255) / 255.0


# cores do app (vista.js: COR.ferro, cunha, cap, tubo, pocket; capa e aço da cordoalha)
CORES = {"ferro": _hex(0x8D949A), "cunha": _hex(0xB8BCC0), "cap": _hex(0xF2C230), "tubo": _hex(0x5F666C),
         "pocket": _hex(0x2F6FC4)}
OPACIDADE = {"pocket": 0.55}
COR_CAPA = _hex(0x3AA6E0)
COR_CORDOALHA = _hex(0xC9CED3)


def _extrudar(contorno, furos, w0: float, w1: float):
    """(vértices (p0, p1, w), triângulos) do contorno com furos extrudado de w0 a w1."""
    pts, tris = triangular([tuple(p) for p in contorno], [[tuple(q) for q in f] for f in furos])
    n = len(pts)
    v = [(x, y, w0) for x, y in pts] + [(x, y, w1) for x, y in pts]
    t = [(a, c, b) for a, b, c in tris] + [(a + n, b + n, c + n) for a, b, c in tris]
    inicio = 0
    for anel in [contorno, *furos]:
        m = len(anel)
        if m >= 2 and tuple(anel[0]) == tuple(anel[-1]):
            m -= 1
        for i in range(m):
            k = inicio + i
            j = inicio + (i + 1) % m
            t += [(k, j, j + n), (k, j + n, k + n)]
        inicio += m
    return v, t


def _revolucao(perfil, ang0: float, ang1: float):
    """(vértices (a, b, u), triângulos) do perfil fechado (r, u) girado de ang0 a ang1 (vista.js: LatheGeometry)."""
    fi = ang1 - ang0
    passos = max(8, round(40 * fi / (2 * math.pi)))
    cheio = fi >= 2 * math.pi - 1e-6
    prof = [tuple(p) for p in perfil]
    m = len(prof)
    angs = [ang0 + fi * k / passos for k in range(passos + (0 if cheio else 1))]
    v = [(r * math.sin(f), r * math.cos(f), u) for f in angs for r, u in prof]
    t = []
    na = len(angs)
    for ia in range(passos):
        ib = (ia + 1) % na
        for i in range(m):
            j = (i + 1) % m
            a0, a1, b0, b1 = ia * m + i, ia * m + j, ib * m + i, ib * m + j
            t += [(a0, b0, b1), (a0, b1, a1)]
    if not cheio:                                     # metade de cunha: tampas planas nas pontas do arco
        pts, tris = triangular(prof)
        for f in (ang0, ang1):
            base = len(v)
            v += [(r * math.sin(f), r * math.cos(f), u) for r, u in pts]
            t += [(base + a, base + b, base + c) for a, b, c in tris]
    return v, t


@lru_cache(maxsize=4)
def pecas_locais(tipo: str) -> tuple:
    """((material, vértices (a, b, u) cm, triângulos), ...) do bloco da ancoragem `tipo` («A» ou «P»)."""
    saida = []
    for q in p3.pecas_ancoragem(tipo):
        if q["tipo"] == "ext_ab":
            v, t = _extrudar(q["contorno"], q.get("furos") or [], q["u0"], q["u1"])
        elif q["tipo"] == "ext_au":
            v2, t = _extrudar(q["contorno"], [], q["b0"], q["b1"])
            v = [(a, b, u) for a, u, b in v2]                 # (a, u, b) → (a, b, u)
        else:
            v, t = _revolucao(q["perfil"], q["ang0"], q["ang1"])
        saida.append((q["mat"], np.asarray(v, dtype=np.float64), np.asarray(t, dtype=np.int64)))
    return tuple(saida)


def base_da_ancoragem(s: float, deitada: bool):
    """(A, B, U) do bloco no sistema do detalhe (x ao longo, y para cima, z na largura), como em vista.js: U = (s, 0, 0);
    em pé, a (13 cm) na vertical e b na largura; deitada, ao contrário; B invertido se a base não for direita."""
    U = np.array([float(s), 0.0, 0.0])
    A = np.array([0.0, 0.0, 1.0]) if deitada else np.array([0.0, 1.0, 0.0])
    B = np.array([0.0, 1.0, 0.0]) if deitada else np.array([0.0, 0.0, 1.0])
    if float(np.dot(np.cross(A, B), U)) < 0:
        B = -B
    return A, B, U


def malhas_da_ancoragem(an: dict) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """(material, vértices em m no sistema 3D do Estructo (X ao longo, Y na largura, Z para cima), triângulos) de uma
    ancoragem do `modelo_3d` (x, y, z da placa em cm, sentido s para dentro, tipo, deitada)."""
    A, B, U = base_da_ancoragem(an["s"], bool(an.get("deitada")))
    o = np.array([an["x"], an["y"], an["z"]], dtype=np.float64)
    saida = []
    for mat, v, t in pecas_locais(an["tipo"]):
        g = o + v[:, :1] * A + v[:, 1:2] * B + v[:, 2:3] * U          # (x, y, z) do detalhe, cm
        saida.append((mat, np.column_stack([g[:, 0], g[:, 2], g[:, 1]]) / 100.0, t))
    return saida
