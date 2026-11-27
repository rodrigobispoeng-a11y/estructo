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
        # as tampas usam os MESMOS vértices do perfil nas pontas do arco (malha fechada, aresta com dois triângulos):
        # com vértices repetidos o corte da vista 3D não fecha o anel da seção e a triangulação falhava na
        # «Elevação» da viga protendida (27/11/2026); normal da tampa para fora do arco
        pts, tris = triangular(prof)
        for k, f in ((0, ang0), (na - 1, ang1)):
            if len(pts) == m and all(math.isclose(a[0], b[0]) and math.isclose(a[1], b[1]) for a, b in zip(pts, prof)):
                base = k * m
            else:                                     # a triangulação acrescentou pontos: tampa com vértices próprios
                base = len(v)
                v += [(r * math.sin(f), r * math.cos(f), u) for r, u in pts]
            tampa = [(base + a, base + b, base + c) for a, b, c in tris]
            p0, p1, p2 = (np.asarray(v[i]) for i in tampa[0])
            tangente = np.array((math.cos(f), -math.sin(f), 0.0))
            fora = 1.0 if k else -1.0
            if float(np.dot(np.cross(p1 - p0, p2 - p0), tangente)) * fora < 0:
                tampa = [(a, c, b) for a, b, c in tampa]
            t += tampa
    return v, t


# ------------------------------------------------------------------ cunha (Eng. Rodrigo, 23/11/2026, 17h04 Cuiabá)
# «ajuste a modelagem da cunha, para deixar com formato mais realista, conforme as referências» (catálogos de
# monocordoalha engraxada: cunha bipartida em tronco de cone, que sai do cabeçote para o lado do nicho, com o colar
# da ponta larga marcado pelo sulco do anel elástico que prende as duas metades, chanfros nas pontas e dentes
# internos que mordem a cordoalha). Medidas em cm: o comprimento de 33 mm e o cone do assento são os do app
# (`protensao_3d.CUNHA` e `_raio_bore`); o sulco, os chanfros, os dentes e a fenda são de forma (só vista, sem cálculo).
SULCO_CUNHA = (0.30, 0.55, 0.09)        # u do início e do fim do sulco do anel (da ponta larga) e profundidade
CHANFRO_CUNHA = 0.07
DENTE_PASSO, DENTE_ALTURA = 0.22, 0.045 # dentes internos (serrilhado) ao longo do furo
FURO_CUNHA = 0.66                       # raio do furo entre os dentes (cordoalha Ø 12,7: 0,635)
FENDA_CUNHA = 0.10                      # rad de cada lado da fenda entre as duas metades


def perfil_da_cunha() -> list[tuple[float, float]]:
    """Perfil fechado (r, u) da metade da cunha: por fora, chanfro, colar com o sulco do anel e o cone do assento
    (o mesmo do furo do cabeçote, `_raio_bore`); por dentro, o furo serrilhado de volta à ponta larga."""
    c0, c1 = p3.CUNHA
    r = p3._raio_bore
    s0, s1, prof = SULCO_CUNHA
    fora = [(r(c0) - CHANFRO_CUNHA, c0), (r(c0), c0 + CHANFRO_CUNHA),
            (r(c0 + s0), c0 + s0), (r(c0 + s0) - prof, c0 + s0 + 0.02),
            (r(c0 + s1) - prof, c0 + s1 - 0.02), (r(c0 + s1), c0 + s1)]
    n = 8
    fora += [(r(u), u) for u in (c0 + s1 + (c1 - CHANFRO_CUNHA - c0 - s1) * k / n for k in range(1, n + 1))]
    # ponta fina: o chanfro não passa da metade da parede (r(c1) − furo ≈ 0,07 cm); com o chanfro cheio a ponta
    # ficava dentro do furo e o perfil se cruzava (malha que o corte da vista 3D não triangula, 27/11/2026)
    fora.append((r(c1) - min(CHANFRO_CUNHA, (r(c1) - FURO_CUNHA) / 2), c1))
    dentro = []
    u = c1
    while u - DENTE_PASSO > c0 + 1e-9:               # dentes em serra: a face reta voltada para a ponta fina
        dentro += [(FURO_CUNHA, u), (FURO_CUNHA - DENTE_ALTURA, u - DENTE_PASSO * 0.15)]
        u -= DENTE_PASSO
    dentro.append((FURO_CUNHA, c0))
    return fora + dentro


def pecas_da_cunha() -> list[dict]:
    """As duas metades da cunha (bipartida, como no DET.02 do escritório), separadas pela fenda."""
    perfil = perfil_da_cunha()
    return [{"parte": "cunha", "mat": "cunha", "tipo": "rev", "perfil": perfil,
             "ang0": k * math.pi + FENDA_CUNHA, "ang1": (k + 1) * math.pi - FENDA_CUNHA} for k in range(2)]


# ------------------------------------------------------------------ placa e pocket former (17h05 Cuiabá: «quis dizer,
# formato da placa de ancoragem, cunha e pocket former»), pelas referências: placa fundida maciça com o cubo
# cilíndrico do assento da cunha, nervuras junto ao furo central e furo de prego entre elas em cada ponta;
# pocket former em tronco de cone azul com a aba larga na fôrma e a cruz de aletas por dentro da boca (sem o bico
# das fotos: no estado montado o lugar dele é da cunha, que sai do cubo para o nicho). As medidas de encaixe (placa 13 × 5,6, u da placa, do cubo e do nicho) são
# as do app; as de forma (raios do cubo, espessuras das nervuras e aletas) são só de vista.
CUBO = (1.85, 0.15)                  # raio externo do cubo e chanfro da boca
PLACA_ESPESSURA = 0.70               # placa maciça (foto do catálogo, 23/11 17h18 Cuiabá), da face interna para o nicho
NERVURA_LONGA = 0.55                 # espessura (b) das nervuras ao longo da placa, junto ao furo central
NERVURA_PONTA = 0.35                 # da ponta da placa até onde a nervura morre (a)
PREGO = (5.3, 0.0, 0.32)             # furos de prego no eixo, entre as duas nervuras de cada ponta: a, b e raio
POCKET_PAREDE = 0.22
POCKET_ABA = (0.25, 0.25)            # aba da boca do pocket: saliência radial e espessura (u)
POCKET_ALETA = (0.22, 1.3)           # aletas em cruz: espessura e profundidade a partir da boca
POCKET_MIOLO = 0.95                  # raio do miolo das aletas (a cordoalha passa por dentro)


def pecas_da_placa() -> list[dict]:
    """Placa como a peça fundida das fotos (Eng. Rodrigo, 23/11/2026, 17h18 Cuiabá: «não está como nos exemplos»):
    placa maciça de cantos arredondados, sem aba de borda; cubo cilíndrico grande do assento da cunha; de cada lado
    do cubo, duas nervuras (em cima e embaixo) quase tangentes ao furo central, altas junto ao cubo e morrendo na
    ponta, e o furo de prego no eixo, entre as duas (17h29 Cuiabá: «a placa tem duas nervuras em cima e embaixo e um furo entre as
    duas de cada lado»). A face de apoio no concreto (u = 5,62) e o assento da cunha são os
    do app."""
    p1 = p3.PLACA[1]
    p0 = p1 - PLACA_ESPESSURA
    la, lb = p3.pd.PLACA_ALTURA, p3.pd.PLACA_LARGURA
    pa, pb, pr = PREGO
    pecas = [{"parte": "placa", "mat": "ferro", "tipo": "ext_ab", "u0": p0, "u1": p1,
              "contorno": p3._retangulo_arredondado(la, lb, p3.RAIO_CANTO_PLACA),
              "furos": [p3._circulo(0, 0, p3.FURO_CENTRAL)]
              + [p3._circulo(s * pa, s * pb, pr, 12) for s in (-1, 1)]}]
    u_topo = p3.CORPO[0] - 0.39                      # boca do cubo: 3,25, onde o app põe o cabeçote
    r, ch = CUBO
    furo = p3._raio_bore
    fora = [(r - ch, u_topo), (r, u_topo + ch), (r, p0)]
    dentro = [(furo(p0), p0), (furo(u_topo), u_topo)]
    pecas.append({"parte": "cabecote", "mat": "ferro", "tipo": "rev", "perfil": fora + dentro,
                  "ang0": 0.0, "ang1": 2 * math.pi})
    e = NERVURA_LONGA / 2
    bn = furo(u_topo) + 0.05 + e                     # quase tangentes ao furo central (17h37 Cuiabá)
    for sinal in (-1, 1):                            # perfil em (a, u): alto junto ao cubo, morre na ponta
        perfil = [(0.0, p0), (sinal * (la / 2 - NERVURA_PONTA), p0), (sinal * (la / 2 - NERVURA_PONTA), p0 - 0.1),
                  (sinal * r, u_topo + 0.45), (0.0, u_topo + 0.45)]
        if sinal < 0:
            perfil.reverse()
        for lado in (-1, 1):
            pecas.append({"parte": "nervura", "mat": "ferro", "tipo": "ext_au", "b0": lado * bn - e,
                          "b1": lado * bn + e, "contorno": perfil})
    return pecas


def pecas_do_pocket() -> list[dict]:
    """Tronco de cone (o nicho do app: raio 2,44 na face a 1,13 no cubo, u de 0,03 a 3,25) com parede, aba na boca e
    cruz de aletas por dentro da boca."""
    n0, n1, r0, r1 = 0.03, 3.25, 2.44, 1.13
    k = 8
    us = [n0 + (n1 - n0) * i / k for i in range(k + 1)]
    fora = [(r0 + (r1 - r0) * (u - n0) / (n1 - n0), u) for u in us]
    aba_r, aba_e = POCKET_ABA
    casca = [(r0 + aba_r, n0), (r0 + aba_r, n0 + aba_e), *fora[1:],
             *[(rr - POCKET_PAREDE, u) for rr, u in reversed(fora)]]
    pecas = [{"parte": "pocket", "mat": "pocket", "tipo": "rev", "perfil": casca, "ang0": 0.0, "ang1": 2 * math.pi}]
    re_ = POCKET_MIOLO
    esp, prof = POCKET_ALETA
    e = esp / 2
    for sinal in (-1, 1):                    # aletas: do bico à parede, da boca até `prof` para dentro
        rb = r0 - POCKET_PAREDE - (r0 - r1) * prof / (n1 - n0)
        al = [(sinal * re_, n0 + 0.1), (sinal * (r0 - POCKET_PAREDE), n0 + 0.1), (sinal * rb, n0 + prof),
              (sinal * re_, n0 + prof)]
        if sinal < 0:
            al.reverse()
        pecas.append({"parte": "pocket", "mat": "pocket", "tipo": "ext_au", "b0": -e, "b1": e, "contorno": al})
        pecas.append({"parte": "pocket", "mat": "pocket", "tipo": "ext_bu", "a0": -e, "a1": e, "contorno": al})
    return pecas


@lru_cache(maxsize=4)
def pecas_locais(tipo: str) -> tuple:
    """((material, vértices (a, b, u) cm, triângulos), ...) do bloco da ancoragem `tipo` («A» ou «P»). As cunhas do
    app saem pela cunha de forma realista (`pecas_da_cunha`)."""
    saida = []
    trocadas = {"placa", "aba", "cunha", "cabecote", "nervura", "pocket"}
    pecas = pecas_da_placa() + [q for q in p3.pecas_ancoragem(tipo) if q["parte"] not in trocadas] + pecas_da_cunha()
    if tipo == "A":
        pecas += pecas_do_pocket()
    for q in pecas:
        if q["tipo"] == "ext_ab":
            v, t = _extrudar(q["contorno"], q.get("furos") or [], q["u0"], q["u1"])
        elif q["tipo"] == "ext_au":
            v2, t = _extrudar(q["contorno"], [], q["b0"], q["b1"])
            v = [(a, b, u) for a, u, b in v2]                 # (a, u, b) → (a, b, u)
        elif q["tipo"] == "ext_bu":                           # contorno em (b, u) extrudado em a
            v2, t = _extrudar(q["contorno"], [], q["a0"], q["a1"])
            v = [(a, b, u) for b, u, a in v2]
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
