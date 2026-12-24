"""K.9d4 (D-2800): geometria das escadas que mudam de direção no modelo do edifício: em L, em U e helicoidal. Sem Qt e
sem cálculo de esforço. `modelo.escadas` chama este módulo quando o tipo é um de `elementos.TIPOS_ESCADA_GIRO`.

A geometria é a do motor (`escadas_especiais.analise`): `pontos[0]` é o pé, no meio da largura, e `pontos[1]` só dá a
direção em que a escada parte. No sistema local, x segue o primeiro lance e y fica à esquerda dele; com o giro para a
direita, y troca de sinal. São n espelhos e n pisos: o último degrau de cada lance fica no nível do patamar ou da
chegada (nas escadas retas são n − 1 pisos).
- em L: n1·p em x, o patamar quadrado (b × b) e n2·p em y;
- em U: n1·p em x, o patamar (`patamar_comprimento` × (2b + vão)) e n2·p de volta;
- helicoidal: o arco de raio R no eixo, com n·p de comprimento.
"""
from __future__ import annotations

import math

PASSO_ARCO = math.radians(5.0)      # o arco em planta e no 3D, em cordas de até 5°
GIRO_MAXIMO = 2 * math.pi           # a helicoidal dá menos de uma volta: em planta ela não passa por cima dela mesma


def rotulo(tipo: str) -> str:
    """O tipo no meio da frase: «em L», «em U», «helicoidal»."""
    return tipo[:1].lower() + tipo[1:]


def numero_de_degraus(e) -> tuple[int, int]:
    """(n1, n2): os degraus do primeiro e do segundo lance; `degraus_lance1` 0 = metade. Helicoidal: (n, 0)."""
    n = int(round((float(e.desnivel_inicio) - float(e.desnivel_fim)) / float(e.espelho)))
    if e.tipo == "Helicoidal":
        return n, 0
    n1 = int(e.degraus_lance1) or n // 2
    return n1, n - n1


def angulo(e) -> float:
    """rad: o giro da helicoidal, n·p / R."""
    return numero_de_degraus(e)[0] * float(e.piso) / float(e.raio)


def sentido(e) -> float:
    return -1.0 if e.giro == "Direita" else 1.0


def _base(e):
    (x0, y0), (x1, y1) = e.pontos
    c = math.dist((x0, y0), (x1, y1))
    return float(x0), float(y0), (x1 - x0) / c, (y1 - y0) / c


def para_planta(e):
    """A função (x, y) local → (x, y) da planta."""
    x0, y0, ux, uy = _base(e)
    s = sentido(e)
    return lambda x, y: (x0 + ux * x - uy * s * y, y0 + uy * x + ux * s * y)


def vetor_para_planta(e, v) -> tuple[float, float, float]:
    """Força (kN) do sistema local ao da planta."""
    _x, _y, ux, uy = _base(e)
    s = sentido(e)
    return (ux * v[0] - uy * s * v[1], uy * v[0] + ux * s * v[1], float(v[2]))


def momento_para_planta(e, m) -> tuple[float, float, float]:
    """Momento (kN·m, mão direita) do sistema local ao da planta. No giro para a direita o sistema é espelhado em y, e o
    momento, que é um pseudovetor, troca o sinal de x e de z e mantém o de y."""
    _x, _y, ux, uy = _base(e)
    s = sentido(e)
    mx, my, mz = s * m[0], m[1], s * m[2]
    return (ux * mx - uy * my, uy * mx + ux * my, mz)


def _no_arco(e, r: float, fi: float) -> tuple[float, float]:
    return r * math.sin(fi), float(e.raio) - r * math.cos(fi)


def _estacoes_do_arco(e) -> list[float]:
    """Os ângulos das divisas dos degraus e dos pontos entre elas, a até `PASSO_ARCO`."""
    n, total = numero_de_degraus(e)[0], angulo(e)
    m = max(1, math.ceil(total / n / PASSO_ARCO - 1e-9))
    return [total * i / (n * m) for i in range(n * m + 1)]


def lances(e) -> list[tuple[tuple[float, float], tuple[float, float], int, int]]:
    """Em L e em U: (pé do lance no eixo, direção, degraus, espelhos já subidos) de cada lance, no sistema local."""
    n1, n2 = numero_de_degraus(e)
    b, L1 = float(e.largura), n1 * float(e.piso)
    if e.tipo == "Em L":
        return [((0.0, 0.0), (1.0, 0.0), n1, 0), ((L1 + b / 2, b / 2), (0.0, 1.0), n2, n1)]
    return [((0.0, 0.0), (1.0, 0.0), n1, 0), ((L1, b + float(e.vao_central)), (-1.0, 0.0), n2, n1)]


def patamar(e) -> list[tuple[float, float]]:
    """O retângulo do patamar, no sistema local (vazio na helicoidal)."""
    if e.tipo == "Helicoidal":
        return []
    b, L1 = float(e.largura), numero_de_degraus(e)[0] * float(e.piso)
    fundo, y1 = (b, b / 2) if e.tipo == "Em L" else (float(e.patamar_comprimento), 1.5 * b + float(e.vao_central))
    return [(L1, -b / 2), (L1 + fundo, -b / 2), (L1 + fundo, y1), (L1, y1)]


def contorno(e) -> list[tuple[float, float]]:
    """O contorno da escada em planta."""
    b, p = float(e.largura), float(e.piso)
    if e.tipo == "Helicoidal":
        fis, r0, r1 = _estacoes_do_arco(e), float(e.raio) - b / 2, float(e.raio) + b / 2
        q = [_no_arco(e, r1, f) for f in fis] + [_no_arco(e, r0, f) for f in reversed(fis)]
    else:
        n1, n2 = numero_de_degraus(e)
        L1, L2 = n1 * p, n2 * p
        if e.tipo == "Em L":
            q = [(0, -b / 2), (L1 + b, -b / 2), (L1 + b, b / 2 + L2), (L1, b / 2 + L2), (L1, b / 2), (0, b / 2)]
        else:
            borda, v = L1 + float(e.patamar_comprimento), float(e.vao_central)
            q = [(0, -b / 2), (borda, -b / 2), (borda, 1.5 * b + v), (L1 - L2, 1.5 * b + v)]
            if v > 1e-9:
                q += [(L1 - L2, b / 2 + v), (L1, b / 2 + v), (L1, b / 2), (0, b / 2)]
            elif n1 != n2:                          # sem vão os lances encostam: a divisa entre eles não é contorno
                q += [(L1 - L2, b / 2), (0, b / 2)]
    g = para_planta(e)
    return [g(x, y) for x, y in q]


def comprimento(e) -> float:
    """m: a linha de subida em planta, pelo eixo."""
    n1, n2 = numero_de_degraus(e)
    corrida = (n1 + n2) * float(e.piso)
    if e.tipo == "Em L":
        return corrida + float(e.largura)
    if e.tipo == "Em U":
        return corrida + float(e.patamar_comprimento) + float(e.largura) + float(e.vao_central)
    return corrida


def areas(e) -> tuple[float, float]:
    """m² em planta: (lances, patamar). Na helicoidal, b·R·β = b·n·p."""
    n1, n2 = numero_de_degraus(e)
    b, q = float(e.largura), patamar(e)
    return b * (n1 + n2) * float(e.piso), abs(q[1][0] - q[0][0]) * abs(q[2][1] - q[1][1]) if q else 0.0


def volume(e) -> float:
    """m³: a laje de espessura h, perpendicular à rampa, mais os degraus (e/2 por m² em planta), como no motor
    (D-2723): h·∫ds + e/2·A. Na helicoidal a rampa muda com o raio r: ∫ √(r² + c²) dr · β, com c = H/β."""
    h, esp, b = float(e.espessura), float(e.espelho), float(e.largura)
    a, a_pat = areas(e)
    if e.tipo != "Helicoidal":
        return h * (a * math.hypot(1.0, esp / float(e.piso)) + a_pat) + a * esp / 2
    beta = angulo(e)
    c = numero_de_degraus(e)[0] * esp / beta

    def primitiva(r):
        return (r * math.hypot(r, c) + c * c * math.asinh(r / c)) / 2
    R = float(e.raio)
    return h * beta * (primitiva(R + b / 2) - primitiva(R - b / 2)) + a * esp / 2


def linhas(e) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """O que a planta desenha dentro do contorno: as divisas dos degraus e a seta de subida, pelo eixo."""
    b, p, g = float(e.largura), float(e.piso), para_planta(e)
    locais, eixo = [], []
    if e.tipo == "Helicoidal":
        n, total, R = numero_de_degraus(e)[0], angulo(e), float(e.raio)
        for k in range(1, n):
            locais.append((_no_arco(e, R + b / 2, total * k / n), _no_arco(e, R - b / 2, total * k / n)))
        eixo = [_no_arco(e, R, f) for f in _estacoes_do_arco(e)]
    else:
        for (x, y), (ux, uy), n, k0 in lances(e):
            # o primeiro lance vai do pé ao patamar (a divisa com ele conta); o segundo parte da borda do patamar
            for k in range(0 if k0 else 1, n if k0 else n + 1):
                cx, cy = x + ux * p * k, y + uy * p * k
                locais.append(((cx + uy * b / 2, cy - ux * b / 2), (cx - uy * b / 2, cy + ux * b / 2)))
            fim = (x + ux * p * n, y + uy * p * n)
            if k0 and e.tipo == "Em U":            # a seta passa pelo meio do patamar
                meio = x + float(e.patamar_comprimento) / 2
                eixo += [(meio, 0.0), (meio, y)]
            elif k0:
                eixo.append((x, 0.0))
            else:
                eixo.append((x, y))
        eixo.append(fim)
    locais += list(zip(eixo, eixo[1:]))
    (xa, ya), (xb, yb) = eixo[-2:]
    L = math.dist((xa, ya), (xb, yb))
    ux, uy = (xb - xa) / L, (yb - ya) / L
    perna = min(b / 4, p)
    for s in (1, -1):
        c, si = math.cos(math.radians(30)), math.sin(math.radians(30)) * s
        locais.append(((xb, yb), (xb - (ux * c - uy * si) * perna, yb - (uy * c + ux * si) * perna)))
    return [(g(*q0), g(*q1)) for q0, q1 in locais]


def lugar_do_titulo(e) -> tuple[float, float]:
    """No patamar; na helicoidal, a um quarto da largura do eixo, no meio do giro."""
    q = patamar(e)
    if q:
        x, y = (q[0][0] + 3 * q[1][0]) / 4, (q[1][1] + q[2][1]) / 2
    else:
        x, y = _no_arco(e, float(e.raio) + float(e.largura) / 4, angulo(e) / 2)
    return para_planta(e)(x, y)


def pontas(e) -> dict[str, tuple[tuple[tuple[float, float], tuple[float, float]], float]]:
    """{«pé» | «topo» | «patamar»: (linha na largura, m acima do pé)}, na planta. O patamar é a borda de fora dele, onde
    o motor põe o apoio vertical."""
    n1, n2 = numero_de_degraus(e)
    b, esp, g = float(e.largura), float(e.espelho), para_planta(e)
    pe = (g(0.0, -b / 2), g(0.0, b / 2))
    if e.tipo == "Helicoidal":
        R, f = float(e.raio), angulo(e)
        return {"pé": (pe, 0.0), "topo": ((g(*_no_arco(e, R + b / 2, f)), g(*_no_arco(e, R - b / 2, f))), n1 * esp)}
    (x, y), (ux, uy), n, _k0 = lances(e)[1]
    cx, cy = x + ux * n * float(e.piso), y + uy * n * float(e.piso)
    q = patamar(e)
    return {"pé": (pe, 0.0), "patamar": ((g(*q[1]), g(*q[2])), n1 * esp),
            "topo": ((g(cx + uy * b / 2, cy - ux * b / 2), g(cx - uy * b / 2, cy + ux * b / 2)), (n1 + n2) * esp)}


def apoio_no_patamar(e) -> bool:
    return e.tipo in ("Em L", "Em U") and any(a.extremo == "Patamar" for a in e.apoios or ())


# --------------------------------------------------------------------------------------------------- perfil dos lances
def perfil_do_lance(e, k: int) -> list[tuple[float, float]]:
    """O perfil (s, z) do concreto do lance k (0 ou 1), z a partir do pé da escada: os degraus em cima e o fundo a h na
    perpendicular da linha dos cantos. O fundo do primeiro lance segue até encontrar o do patamar; o do segundo começa
    no fundo do patamar e só depois inclina."""
    _pe, _u, n, k0 = lances(e)[k]
    p, esp, h = float(e.piso), float(e.espelho), float(e.espessura)
    z0, hv = k0 * esp, h * math.hypot(1.0, esp / p)
    dobra = (hv - h) * p / esp
    if k == 0:
        fundo = [(0.0, z0 - hv), (n * p + dobra, z0 + n * esp - h), (n * p, z0 + n * esp - h)]
    else:
        fundo = [(0.0, z0 - h), (dobra, z0 - h), (n * p, z0 + n * esp - hv)] if dobra < n * p else \
            [(0.0, z0 - h), (n * p, z0 - h)]
    topo = [(n * p, z0 + n * esp)]
    for i in range(n - 1, -1, -1):
        topo += [(i * p, z0 + (i + 1) * esp), (i * p, z0 + i * esp)] if i else [(0.0, z0 + esp)]
    return fundo + topo


def malha_helicoidal(e, pe: float):
    """(vértices, triângulos, arestas) da helicoidal: os degraus em cima e o fundo em helicoide, a h na perpendicular da
    linha dos cantos em cada raio. Cada fatia de arco tem a face de baixo, a de cima e as duas dos lados; no começo de
    cada degrau os lados levam também o canto do espelho, para a malha fechar sem vértice solto."""
    b, esp, h = float(e.largura), float(e.espelho), float(e.espessura)
    n, total = numero_de_degraus(e)[0], angulo(e)
    fis, g = _estacoes_do_arco(e), para_planta(e)
    m, c = (len(fis) - 1) // n, n * esp / total
    raios = (float(e.raio) + b / 2, float(e.raio) - b / 2)       # 0 de fora, 1 de dentro
    vert, onde = [], {}

    def v(i, lado, nivel):
        """Vértice da estação i: `nivel` None = o fundo; k = o topo a k espelhos do pé."""
        chave = (i, lado, nivel)
        if chave not in onde:
            r = raios[lado]
            z = fis[i] * c - h * math.hypot(1.0, c / r) if nivel is None else nivel * esp
            onde[chave] = len(vert)
            vert.append((*g(*_no_arco(e, r, fis[i])), pe + z))
        return onde[chave]
    tris, ares = [], []

    def face(*q):
        tris.extend((q[0], q[j], q[j + 1]) for j in range(1, len(q) - 1))
    for i in range(len(fis) - 1):
        k = i // m + 1
        borda = i % m == 0 and i > 0                              # aqui sobe um espelho
        a = [[v(i, s, None), v(i + 1, s, None), v(i + 1, s, k), v(i, s, k)] + ([v(i, s, k - 1)] if borda else [])
             for s in (0, 1)]
        face(*a[0][1:], a[0][0])                                  # a partir do canto 1: os do canto 0 ficam em linha reta
        face(a[1][1], a[1][0], *reversed(a[1][2:]))
        face(a[0][3], a[0][2], a[1][2], a[1][3])                  # o piso
        face(a[0][1], a[0][0], a[1][0], a[1][1])                  # o fundo
        ares += [(a[s][0], a[s][1]) for s in (0, 1)] + [(a[s][3], a[s][2]) for s in (0, 1)]
        if borda:                                                 # o espelho
            face(a[0][4], a[0][3], a[1][3], a[1][4])
            ares += [(a[0][3], a[1][3]), (a[0][4], a[1][4])] + [(a[s][4], a[s][3]) for s in (0, 1)]
        for j, ponta in ((i, i == 0), (i + 1, i == len(fis) - 2)):
            if ponta:                                             # as duas pontas, no pé e na chegada
                q = (v(j, 0, None), v(j, 0, k), v(j, 1, k), v(j, 1, None))
                face(*(q if j == 0 else reversed(q)))
                ares += [(q[0], q[1]), (q[1], q[2]), (q[2], q[3]), (q[3], q[0])]
    return vert, tris, ares


# ------------------------------------------------------------------------------------------------ lançamento e validação
def _pisada_do_conforto(espelho: float, lim: dict) -> float:
    """O piso múltiplo do módulo (5 cm) mais perto do meio da faixa de 2e + p, dentro da faixa do piso."""
    modulo = float(lim.get("modulo_piso") or 0.05)
    alvo = (lim["blondel_min"] + lim["blondel_max"]) / 2 - 2 * espelho
    return max(math.ceil(lim["piso_min"] / modulo - 1e-9) * modulo,
               min(math.floor(lim["piso_max"] / modulo + 1e-9) * modulo, round(alvo / modulo) * modulo))


def _degraus(subida: float, corrida: float | None, lim: dict) -> tuple[int, float, float]:
    """(n, espelho, piso): os n espelhos iguais que menos saem das faixas de conforto, como `degraus_por_conforto`. Com
    a corrida dada (a soma dos pisos), o piso é corrida / n, para a escada chegar aos dois apoios; sem ela, o do módulo."""
    def fora(v, a, b):
        return max(a - v, 0.0, v - b)
    meio, melhor = (lim["blondel_min"] + lim["blondel_max"]) / 2, None
    for n in range(2, max(3, int(subida / 0.05) + 2) + 1):
        e = subida / n
        p = corrida / n if corrida is not None else _pisada_do_conforto(e, lim)
        desvio = (fora(2 * e + p, lim["blondel_min"], lim["blondel_max"]) + fora(e, lim["espelho_min"], lim["espelho_max"])
                  + fora(p, lim["piso_min"], lim["piso_max"]))
        chave = (round(desvio, 12), abs(2 * e + p - meio))
        if melhor is None or chave < melhor[0]:
            melhor = (chave, n, e, p)
    return melhor[1:]


def campos_pelos_cliques(tipo: str, subida: float, pe, topo, direcao, largura: float, lim: dict) -> dict:
    """Os campos de geometria da escada que parte de `pe` na direção do ponto `direcao` e chega perto de `topo`. O giro sai
    do lado em que fica a chegada. Helicoidal: o arco tangente à direção que passa pelos dois pontos, exato. Em L e em U
    os degraus são inteiros e o pé fica exato: em L a chegada sai a até meio piso do clique em cada direção; em U, a até um
    piso ao longo do lance (um degrau que muda de lance a leva dois pisos) e exata na largura."""
    d = math.dist(pe, direcao)
    if d <= 1e-6 or math.dist(pe, topo) <= 1e-6:
        raise ValueError("o pé, a chegada e a direção precisam ser pontos distintos")
    ux, uy = (direcao[0] - pe[0]) / d, (direcao[1] - pe[1]) / d
    dx, dy = topo[0] - pe[0], topo[1] - pe[1]
    x, y = dx * ux + dy * uy, -dx * uy + dy * ux
    campos = {"giro": "Direita" if y < 0 else "Esquerda", "largura": largura}
    y = abs(y)
    if tipo == "Helicoidal":
        corda, delta = math.hypot(x, y), math.atan2(y, x)       # corda e ângulo dela com a tangente: β = 2·δ
        if delta < math.radians(1.0) or delta > math.radians(179.0):
            raise ValueError("a chegada da helicoidal precisa ficar fora da linha em que ela parte")
        raio = corda / (2 * math.sin(delta))
        if raio <= largura / 2:
            raise ValueError("o raio que passa pelos dois pontos é menor que metade da largura")
        n, e, p = _degraus(subida, 2 * delta * raio, lim)
        return {**campos, "espelho": e, "piso": p, "raio": raio}
    if tipo == "Em L":
        L1, L2 = x - largura / 2, y - largura / 2
        if L1 <= 0 or L2 <= 0:
            raise ValueError("na escada em L a chegada fica à frente e ao lado do pé, a mais de meia largura em cada direção")
        n, e, p = _degraus(subida, L1 + L2, lim)
        n1 = round(L1 / p)
    else:
        vao = y - largura
        if vao < -1e-6:
            raise ValueError("na escada em U a chegada fica ao lado do pé, a pelo menos uma largura dele")
        campos |= {"vao_central": max(0.0, vao), "patamar_comprimento": largura}
        n, e, p = _degraus(subida, None, lim)
        n1 = round((n + x / p) / 2)
    return {**campos, "espelho": e, "piso": p, "degraus_lance1": max(1, min(n - 1, n1))}


def problemas(e) -> list[tuple[str, str]]:
    """[(campo, texto)] do que impede a escada: vale depois de conferidos os números positivos de todas as escadas."""
    def finito(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if e.giro not in ("Esquerda", "Direita"):
        return [("giro", "o giro deve ser Esquerda ou Direita")]
    for campo, rotulo in (("raio", "o raio"), ("patamar_comprimento", "o comprimento do patamar"), ("vao_central", "o vão central")):
        v = getattr(e, campo)
        if not finito(v) or v < 0 or (v == 0 and campo != "vao_central"):
            return [(campo, f"{rotulo} deve ser um número positivo")]
    if any(getattr(e, c) for c in ("camada_degraus", "camada_pe", "camada_topo")):
        return [("camada_degraus", "as camadas de piso só valem nas escadas retas; aqui, use 0")]
    subida = float(e.desnivel_inicio) - float(e.desnivel_fim)
    n = int(round(subida / float(e.espelho)))
    if n < 2 or abs(n * float(e.espelho) - subida) > 0.005:
        return [("espelho", f"espelhos de {_n(100 * float(e.espelho), 1)} cm não fecham o desnível de {_n(subida, 3)} m "
                            f"({_n(subida / float(e.espelho), 2)} espelhos)")]
    if e.tipo == "Helicoidal":
        if e.raio <= e.largura / 2:
            return [("raio", "o raio, no eixo da escada, deve ser maior que metade da largura")]
        if angulo(e) >= GIRO_MAXIMO - 1e-9:
            return [("raio", f"a escada dá {_n(math.degrees(angulo(e)), 0)}°; no modelo ela dá menos de uma volta: aumente o raio")]
        return []
    if isinstance(e.degraus_lance1, bool) or not isinstance(e.degraus_lance1, int) or not 0 <= e.degraus_lance1 < n:
        return [("degraus_lance1", f"os degraus do primeiro lance vão de 1 a {n - 1} (0 = metade)")]
    return []


def _n(v: float, casas: int) -> str:
    return f"{v:.{casas}f}".replace(".", ",")
