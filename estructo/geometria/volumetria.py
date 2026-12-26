"""Geometria dos objetos de volumetria (N.1): volume exato, caixa envolvente exata, malha para o 3D e projeção em
planta. Sem Qt. O sólido composto (união, diferença e interseção, N.5) vem de
`geometria.booleanas`, como malha fechada.

Fórmulas (referências independentes do código):
- Caixa: V = L·P·H. Cilindro: V = π·r²·H.
- Tronco de cone: V = π·H/3·(R² + R·r + r²) (Stewart, Cálculo, vol. 1, 7ª ed., seção 6.2, exemplo do tronco);
  r = 0 dá o cone, V = π·R²·H/3.
- Extrusão: V = A·H, com A pela fórmula do agrimensor (O'Rourke, Computational Geometry in C, 2ª ed., seção 1.3).
- Revolução: segundo teorema de Pappus–Guldin, V = θ·∬ r dA = θ·A·r̄ (Stewart, seção 8.3), com o momento estático
  ∬ r dA do polígono pelo teorema de Green: Σ (rᵢ + rᵢ₊₁)·(rᵢ·zᵢ₊₁ − rᵢ₊₁·zᵢ) / 6.
- Varredura (seção A andando por um caminho com juntas em meia-esquadria): cada trecho é um prisma de comprimento Lᵢ
  cortado nas pontas pelos planos das bissetrizes; a fibra na distância u do caminho tem comprimento
  Lᵢ − u·(tg(φᵢ/2) + tg(φᵢ₊₁/2)) (φ a dobra, à esquerda positiva). Integrando na seção:
  V = A·L − 2·A·ū·Σ tg(φₖ/2), com ū o u do centroide (∬ u dA = A·ū; dedução própria pela integração da fibra,
  conferida à mão no caminho em L de tests/test_volumetria_varredura.py).
- Malha fechada: volume pela divergência, V = Σ (a · (b × c)) / 6 por triângulo orientado para fora.
"""
from __future__ import annotations

import math
from typing import Sequence

from estructo.geometria import poligonos as pg
from estructo.geometria.triangulacao import triangular

Ponto = tuple[float, float]
Ponto3 = tuple[float, float, float]
SEGMENTOS_PADRAO = 48         # lados do círculo na malha e na projeção (só desenho; o volume e a caixa são exatos)


# --- volume exato -------------------------------------------------------------------------------
def momento_estatico_r(perfil: Sequence[Ponto]) -> float:
    """∬ r dA do polígono (r, z), com o sinal do sentido do polígono (anti-horário positivo)."""
    n = len(perfil)
    soma = 0.0
    for i in range(n):
        r1, z1 = perfil[i]
        r2, z2 = perfil[(i + 1) % n]
        soma += (r1 + r2) * (r1 * z2 - r2 * z1)
    return soma / 6.0


def volume(obj) -> float:
    if obj.tipo == "Caixa":
        return obj.largura * obj.profundidade * obj.altura
    if obj.tipo == "Cilindro":
        return math.pi * obj.raio ** 2 * obj.altura
    if obj.tipo == "Cone":
        R, r = obj.raio, obj.raio_topo
        return math.pi * obj.altura / 3.0 * (R * R + R * r + r * r)
    if obj.tipo == "Extrusão":
        return pg.area(obj.contorno) * obj.altura
    if obj.tipo == "Revolução":
        return obj.angulo_revolucao * abs(momento_estatico_r(obj.perfil))
    if obj.tipo == "Varredura":
        u_c = pg.centroide(obj.secao)[0]
        tg = sum(math.tan(f / 2) for f in _dobras(obj.caminho))
        return pg.area(obj.secao) * (pg.comprimento(obj.caminho) - 2.0 * u_c * tg)
    if obj.tipo == "Composto":
        from estructo.geometria import booleanas
        return booleanas.volume(obj)
    raise ValueError(f"tipo de sólido desconhecido: {obj.tipo}")


# --- varredura (extrusão ao longo de caminho, N.2c) --------------------------------------------------
def _dobras(caminho: Sequence[Ponto]) -> list[float]:
    from estructo.modelo.volumetria import dobras_do_caminho
    return dobras_do_caminho(caminho)


def _juntas(caminho: Sequence[Ponto]) -> list[Ponto]:
    """Vetor w de cada ponto do caminho: o ponto da seção na distância u fica em P + u·w. Nas pontas, a normal à
    esquerda do trecho; nas dobras, w = (n₁ + n₂)/(1 + n₁·n₂), que tem projeção 1 nas duas normais (fica nas duas
    retas paralelas, a junta em meia-esquadria)."""
    normais = []
    for a, b in zip(caminho, caminho[1:]):
        L = math.dist(a, b)
        normais.append((-(b[1] - a[1]) / L, (b[0] - a[0]) / L))
    w = [normais[0]]
    for n1, n2 in zip(normais, normais[1:]):
        f = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        w.append(((n1[0] + n2[0]) / f, (n1[1] + n2[1]) / f))
    return w + [normais[-1]]


def anel_da_varredura(caminho: Sequence[Ponto], secao: Sequence[Ponto]) -> list[Ponto]:
    """Silhueta em planta (local): a paralela no maior u, ida, e a do menor u, volta."""
    us = [u for u, _ in secao]
    w = _juntas(caminho)
    ida = [(p[0] + max(us) * q[0], p[1] + max(us) * q[1]) for p, q in zip(caminho, w)]
    volta = [(p[0] + min(us) * q[0], p[1] + min(us) * q[1]) for p, q in zip(caminho, w)]
    return ida + volta[::-1]


def _anel_da_varredura(obj) -> list[Ponto]:
    return anel_da_varredura(obj.caminho, obj.secao)


def malha_da_varredura(obj) -> Malha:
    """A malha no sistema local. Em pé (MET.33b), a varredura da planta gira 90° em volta do x: (x, y, z) vai para (x, −z, y), o que
    guarda o volume e o lado de fora das faces."""
    vert, faces = _varredura(obj.caminho, obj.secao)
    return ([(x, -z, y) for x, y, z in vert] if obj.em_pe else vert), faces


def _varredura(caminho: Sequence[Ponto], secao: Sequence[Ponto]) -> Malha:
    secao = [(float(u), float(v)) for u, v in secao]
    if pg.area_assinada(secao) < 0:
        secao = secao[::-1]
    m, w = len(secao), _juntas(caminho)
    vert = [(p[0] + u * q[0], p[1] + u * q[1], v) for p, q in zip(caminho, w) for u, v in secao]
    faces = []
    # base (tangente t, u à esquerda, v para cima) direta: t × u = v, e a seção anti-horária em (u, v) tem normal +t;
    # o lado do segmento a→b da seção tem normal (b − a) × t, para fora
    for k in range(len(caminho) - 1):
        for i in range(m):
            a, b = k * m + i, k * m + (i + 1) % m
            faces += [(a, b, b + m), (a, b + m, a + m)]
    pts2, tris = triangular(secao)
    if len(pts2) != m:                            # a triangulação não acrescenta vértice (seção simples)
        raise ValueError("seção da varredura com vértice repetido")
    ultimo = (len(caminho) - 1) * m
    faces += [(a, c, b) for a, b, c in tris]                         # começo: normal −t
    faces += [(ultimo + a, ultimo + b, ultimo + c) for a, b, c in tris]   # fim: normal +t
    return vert, faces


# --- sistema local → planta ---------------------------------------------------------------------
def _para_planta(obj, p: Ponto) -> Ponto:
    c, s = math.cos(obj.angulo), math.sin(obj.angulo)
    return (obj.origem[0] + c * p[0] - s * p[1], obj.origem[1] + s * p[0] + c * p[1])


def _circulo(raio: float, n: int, a0: float = 0.0, a1: float = 2 * math.pi, fechado: bool = True) -> list[Ponto]:
    if fechado:
        return [(raio * math.cos(a0 + 2 * math.pi * k / n), raio * math.sin(a0 + 2 * math.pi * k / n)) for k in range(n)]
    m = max(1, math.ceil(n * (a1 - a0) / (2 * math.pi)))
    return [(raio * math.cos(a0 + (a1 - a0) * k / m), raio * math.sin(a0 + (a1 - a0) * k / m)) for k in range(m + 1)]


def contorno_local(obj, n: int = SEGMENTOS_PADRAO) -> list[Ponto]:
    """Polígono da base no sistema local (caixa, cilindro, extrusão; no cone, a base)."""
    if obj.tipo == "Caixa":
        a, b = obj.largura / 2, obj.profundidade / 2
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    if obj.tipo in ("Cilindro", "Cone"):
        return _circulo(obj.raio, n)
    if obj.tipo == "Extrusão":
        return [tuple(q) for q in obj.contorno]
    raise ValueError(f"{obj.tipo} não tem contorno de base")


def cotas(obj, cota_piso: float = 0.0) -> tuple[float, float]:
    """(z da base, z do topo) absolutos, em m."""
    z0 = cota_piso + obj.cota_base
    if obj.tipo == "Revolução":
        zs = [z for _, z in obj.perfil]
        return z0 + min(zs), z0 + max(zs)
    if obj.tipo == "Varredura":
        vs = [z for _, z in _anel_da_varredura(obj)] if obj.em_pe else [v for _, v in obj.secao]
        return z0 + min(vs), z0 + max(vs)
    if obj.tipo == "Composto":
        from estructo.geometria import booleanas
        zs = [v[2] for v in booleanas.malha_local(obj)[0]]
        return z0 + min(zs), z0 + max(zs)
    return z0, z0 + obj.altura


# --- caixa envolvente exata ---------------------------------------------------------------------
def _angulos_criticos(a0: float, a1: float) -> list[float]:
    """a0, a1 e os múltiplos de π/2 entre eles (onde cos e sen têm máximo ou mínimo)."""
    saida = [a0, a1]
    k = math.ceil(a0 / (math.pi / 2) - 1e-12)
    while k * math.pi / 2 <= a1 + 1e-12:
        saida.append(k * math.pi / 2)
        k += 1
    return saida


def caixa_envolvente(obj, cota_piso: float = 0.0) -> tuple[float, float, float, float, float, float]:
    """(xmin, ymin, zmin, xmax, ymax, zmax) exata (não depende da malha; no composto, a da malha)."""
    z0, z1 = cotas(obj, cota_piso)
    if obj.tipo in ("Caixa", "Extrusão"):
        pts = [_para_planta(obj, p) for p in contorno_local(obj)]
    elif obj.tipo == "Varredura":                 # a silhueta é um polígono: os extremos estão nos vértices
        pts = [_para_planta(obj, p) for p in (((x, y) for x, y, _ in malha_da_varredura(obj)[0]) if obj.em_pe else _anel_da_varredura(obj))]
    elif obj.tipo == "Composto":
        pts = [q for anel in projecao_planta(obj) for q in anel]
    elif obj.tipo in ("Cilindro", "Cone"):
        r = max(obj.raio, obj.raio_topo if obj.tipo == "Cone" else 0.0)
        ox, oy = obj.origem
        return ox - r, oy - r, z0, ox + r, oy + r, z1
    else:
        # o conjunto {r·(cos φ, sen φ)}, r entre o menor e o maior r do perfil, φ de `angulo` a `angulo` + θ: para φ
        # fixo o ponto é linear em r (extremos em rmin ou rmax); para r fixo, cos e sen têm extremos nas pontas do
        # arco ou nos múltiplos de π/2 dentro dele
        rs = [r for r, _ in obj.perfil]
        a0 = obj.angulo
        ox, oy = obj.origem
        pts = [(ox + r * math.cos(a), oy + r * math.sin(a))
               for r in (min(rs), max(rs)) for a in _angulos_criticos(a0, a0 + obj.angulo_revolucao)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), z0, max(xs), max(ys), z1


# --- projeção em planta (tracejada nos Estilos da planta) ----------------------------------------
def projecao_planta(obj, n: int = SEGMENTOS_PADRAO) -> list[list[Ponto]]:
    """Polilinhas fechadas (último ponto ≠ primeiro) da silhueta em planta, em coordenadas da planta."""
    if obj.tipo in ("Caixa", "Extrusão"):
        return [[_para_planta(obj, p) for p in contorno_local(obj)]]
    if obj.tipo == "Varredura" and not obj.em_pe:
        return [[_para_planta(obj, p) for p in _anel_da_varredura(obj)]]
    if obj.tipo in ("Varredura", "Composto"):
        from estructo.geometria import booleanas
        return [[_para_planta(obj, p) for p in anel] for anel in booleanas.contornos_locais(obj, n)]
    if obj.tipo in ("Cilindro", "Cone"):
        r = max(obj.raio, obj.raio_topo if obj.tipo == "Cone" else 0.0)
        return [[_para_planta(obj, p) for p in _circulo(r, n)]]
    rs = [r for r, _ in obj.perfil]
    rmin, rmax = min(rs), max(rs)
    th = obj.angulo_revolucao
    if th >= 2 * math.pi - 1e-9:
        aneis = [[_para_planta(obj, p) for p in _circulo(rmax, n)]]
        if rmin > pg.TOL:
            aneis.append([_para_planta(obj, p) for p in _circulo(rmin, n)])
        return aneis
    fora = _circulo(rmax, n, 0.0, th, fechado=False)
    dentro = _circulo(rmin, n, 0.0, th, fechado=False)[::-1] if rmin > pg.TOL else [(0.0, 0.0)]
    return [[_para_planta(obj, p) for p in fora + dentro]]


# --- malha para o 3D ----------------------------------------------------------------------------
Malha = tuple[list[Ponto3], list[tuple[int, int, int]]]


def _prisma(base: Sequence[Ponto], z0: float, z1: float) -> Malha:
    base = list(base)
    if pg.area_assinada(base) < 0:
        base = base[::-1]
    n = len(base)
    pts2, tris = triangular(base)
    vert = [(x, y, z0) for x, y in pts2] + [(x, y, z1) for x, y in pts2]
    m = len(pts2)
    faces = [(a, c, b) for a, b, c in tris]                    # fundo: normal para baixo
    faces += [(a + m, b + m, c + m) for a, b, c in tris]       # topo: normal para cima
    for i in range(n):                                          # laterais: base anti-horária → normal para fora
        j = (i + 1) % n
        faces += [(i, j, j + m), (i, j + m, i + m)]
    return vert, faces


def _tronco(R: float, r: float, z0: float, z1: float, n: int) -> Malha:
    base = _circulo(R, n)
    vert = [(x, y, z0) for x, y in base] + [(0.0, 0.0, z0)]
    cb = n
    faces = [(cb, (i + 1) % n, i) for i in range(n)]           # fundo
    if r <= pg.TOL:
        vert.append((0.0, 0.0, z1))
        ap = n + 1
        faces += [(i, (i + 1) % n, ap) for i in range(n)]
        return vert, faces
    topo = _circulo(r, n)
    t0 = len(vert)
    vert += [(x, y, z1) for x, y in topo] + [(0.0, 0.0, z1)]
    ct = t0 + n
    faces += [(ct, t0 + i, t0 + (i + 1) % n) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, t0 + j), (i, t0 + j, t0 + i)]
    return vert, faces


def _revolucao(perfil: Sequence[Ponto], theta: float, n: int) -> Malha:
    perfil = [(float(r), float(z)) for r, z in perfil]
    if pg.area_assinada(perfil) < 0:
        perfil = perfil[::-1]
    completo = theta >= 2 * math.pi - 1e-9
    passos = n if completo else max(1, math.ceil(n * theta / (2 * math.pi)))
    aneis = passos if completo else passos + 1
    k_perfil = len(perfil)
    vert: list[Ponto3] = []
    for k in range(aneis):
        a = theta * k / passos
        c, s = math.cos(a), math.sin(a)
        vert += [(r * c, r * s, z) for r, z in perfil]
    faces = []
    for k in range(passos):
        k2 = (k + 1) % aneis
        for i in range(k_perfil):
            j = (i + 1) % k_perfil
            a, b = k * k_perfil + i, k * k_perfil + j
            a2, b2 = k2 * k_perfil + i, k2 * k_perfil + j
            # perfil anti-horário no plano (r, z): a normal da face lateral aponta para fora do sólido
            faces += [(a, a2, b2), (a, b2, b)]
    if not completo:
        pts2, tris = triangular(perfil)
        # a ordem dos vértices do perfil na triangulação é a mesma do anel (perfil sem ponto repetido)
        ultimo = (aneis - 1) * k_perfil
        faces += [(a, b, c) for a, b, c in tris]                         # tampa em φ = 0: normal −e_φ
        faces += [(ultimo + a, ultimo + c, ultimo + b) for a, b, c in tris]   # tampa em φ = θ: normal +e_φ
    return vert, faces


def malha(obj, cota_piso: float = 0.0, n: int = SEGMENTOS_PADRAO) -> Malha:
    """(vértices, triângulos) com as faces orientadas para fora, em coordenadas absolutas (m)."""
    z0, z1 = cotas(obj, cota_piso)
    if obj.tipo in ("Caixa", "Extrusão", "Cilindro"):
        vert, faces = _prisma(contorno_local(obj, n), 0.0, z1 - z0)
    elif obj.tipo == "Cone":
        vert, faces = _tronco(obj.raio, obj.raio_topo, 0.0, z1 - z0, n)
    elif obj.tipo == "Revolução":
        zmin = min(z for _, z in obj.perfil)
        vert, faces = _revolucao([(r, z - zmin) for r, z in obj.perfil], obj.angulo_revolucao, n)
    elif obj.tipo == "Varredura":                 # o v da seção já é medido da base: z0 sem o menor v
        vert, faces = malha_da_varredura(obj)
        z0 = cota_piso + obj.cota_base
    elif obj.tipo == "Composto":                  # idem: a malha já está no sistema local, com o z medido da base
        from estructo.geometria import booleanas
        vert, faces = booleanas.malha_local(obj, n)
        z0 = cota_piso + obj.cota_base
    else:
        raise ValueError(f"tipo de sólido desconhecido: {obj.tipo}")
    saida = []
    for x, y, z in vert:
        px, py = _para_planta(obj, (x, y))
        saida.append((px, py, z + z0))
    return saida, faces


def volume_da_malha(vert: Sequence[Ponto3], faces: Sequence[tuple[int, int, int]]) -> float:
    """Σ a·(b × c)/6: positivo com as faces para fora."""
    v = 0.0
    for i, j, k in faces:
        ax, ay, az = vert[i]
        bx, by, bz = vert[j]
        cx, cy, cz = vert[k]
        v += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return v / 6.0


# --- sólidos da cena 3D -------------------------------------------------------------------------
ANGULO_ARESTA_VIVA = math.radians(30.0)     # aresta desenhada no 3D quando as faces dobram mais que isto (só desenho)


def arestas_vivas(vert: Sequence[Ponto3], faces: Sequence[tuple[int, int, int]],
                  angulo: float = ANGULO_ARESTA_VIVA) -> list[tuple[int, int]]:
    """Arestas do contorno e das dobras (ângulo entre as normais das duas faces maior que `angulo`): o cilindro mostra
    só os círculos de baixo e de cima, sem as geratrizes. Triângulos degenerados (no eixo da revolução) não contam."""
    normais: dict[int, tuple[float, float, float]] = {}
    for k, (i, j, m) in enumerate(faces):
        a, b, c = vert[i], vert[j], vert[m]
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        t = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if t > 1e-14:
            normais[k] = (n[0] / t, n[1] / t, n[2] / t)
    lados: dict[tuple, list[int]] = {}
    for k, f in enumerate(faces):
        if k not in normais:
            continue
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            chave = (min(vert[a], vert[b]), max(vert[a], vert[b]))   # pela posição: os anéis repetem o ponto do eixo
            lados.setdefault(chave, []).append(k)
    cos_lim = math.cos(angulo)
    saida = []
    indice = {}
    for k, f in enumerate(faces):
        for i in f:
            indice.setdefault(vert[i], i)
    for (pa, pb), ks in lados.items():
        if pa == pb:
            continue
        vivo = len(ks) != 2 or sum(x * y for x, y in zip(normais[ks[0]], normais[ks[1]])) < cos_lim
        if vivo:
            saida.append((indice[pa], indice[pb]))
    return saida


def solidos_da_volumetria(edificio, obj, pavimento_id: str, n: int = SEGMENTOS_PADRAO) -> list:
    """Um sólido por ocorrência da planta (pavimento-tipo), para a `Cena3D`. Tipo "Volumetria": fica fora do recorte
    dos encontros, do modelo analítico e de qualquer quantitativo estrutural."""
    from estructo.geometria.solidos import SolidoMalha
    saida = []
    cor = obj.cor_efetiva()
    rgb = tuple(int(cor[k:k + 2], 16) / 255.0 for k in (1, 3, 5))
    if obj.tipo == "Composto":
        try:
            malha(obj, 0.0, n)
        except ValueError:                        # composto que não monta (a consistência acusa): fica sem desenho
            return saida
    for inst in edificio.instancias_de(pavimento_id):
        vert, faces = malha(obj, inst.cota, n)
        planta = projecao_planta(obj, n)[0]
        z0, z1 = cotas(obj, inst.cota)
        saida.append(SolidoMalha(f"{obj.id}:{pavimento_id}:{inst.indice}", obj.id, "Volumetria", pavimento_id,
                                 inst.indice, tuple(planta), (), z0, z1, True, tuple(vert), tuple(faces),
                                 tuple(arestas_vivas(vert, faces)), rgb, float(obj.opacidade), volume(obj)))
    return saida


def solidos_volumetria_do_edificio(edificio) -> dict[str, list]:
    return {obj.id: solidos_da_volumetria(edificio, obj, pav.id) for pav in edificio.pavimentos
            for obj in pav.volumetria}


def solidos_volumetria_do_elemento(edificio, ident: str) -> list:
    for pav in edificio.pavimentos:
        for obj in pav.volumetria:
            if obj.id == ident:
                return solidos_da_volumetria(edificio, obj, pav.id)
    return []
