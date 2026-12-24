"""Q.9g (D-481): armação dos blocos de contorno não retangular (triangular de 3 estacas, 2-3 e pentagonal de 5,
hexagonal de 6) no modelo do escritório. Sem Qt; geometria em m, medidas das peças em cm.

Origem: o detalhe «B2=B3=B22» (bloco de 3 estacas triangular, contorno de triângulo com os cantos cortados) enviado
pelo Eng. Rodrigo, guardado só na pasta privada do projeto (nunca no repositório). Peças, na ordem das marcas:
- cinta (N3 do modelo, «6 N3 ø6.3 C/12.5 C=649», anel fechado; aqui em duas barras abertas transpassadas nos lados
  vizinhos ao maior, pedido do Eng. Rodrigo de 22/11/2026): acompanha o contorno com a face de fora
  no cobrimento, distribuído na altura h − emb − c com a armadura das faces (como a pele dos outros blocos); a barra
  curta percorre o lado maior e entra ℓ0 = 40ø nos dois vizinhos, a longa o resto do contorno e os vizinhos inteiros
  (o traspasse, D-481 f), pontas retas; comprimento = soma dos trechos pela face de fora;
- malha x (N1, «2x10 N1 ø6.3 C/20 C=VAR»): em cada posição um ∩ de cima e um U de baixo (a gaiola do B10, pernas
  ⌈(H + 40ø)/2⌉, H = h − emb − c), barras paralelas a x distribuídas em y por dentro da cinta; o trecho reto de cada
  barra é a corda do contorno por dentro da cinta na altura dela (N1A, N1B…, de baixo para cima);
- tirantes (N2, «3x4 N2 ø12.5 C=298»): um feixe sobre cada lado do polígono das estacas, assentado na malha, com
  ⌈As/A⌉ barras (pelo menos 3, D-480) numa camada na faixa de 1,2·φ da estaca (22.7.4.1.1); reto = a menor corda,
  por dentro da cinta, das retas das barras do feixe (todas iguais, como o modelo); pernas pela ancoragem «como no
  TQS» (D-435) limitadas à altura; os feixes que se cruzam sobre uma estaca ficam em camadas (`nivel`) sobrepostas;
- malha y (N4, «2x13 N4 ø5 C/15 C=VAR»): idem em y, por dentro da malha x (H menor de 2·ø_x).
Medidas do modelo conferidas no teste (`tests/test_blocos_poligonais.py`); onde ele não segue uma regra só (as duas
barras de baixo da malha x 10 cm mais longas que a corda, a do meio da malha y 5 cm mais curta), fica a corda (D-481).

Hipóteses conservadoras (D-481): a malha com a bitola e o espaçamento máximos da pele (ø6,3 C/20, os do modelo) e a
área máxima entre a de distribuição (22.7.4.1.2) e a das faces; o tirante numa camada só (feixe que não cabe em
1,2·φ é recusado); os tirantes internos (diagonais entre estacas, hexágono) viram feixes como os dos lados.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

FAMILIAS = ("cinta", "malha x", "tirante lado", "malha y")
RETO_MINIMO = 10                    # cm: barra da malha com corda menor que isso não sai (ponta do polígono)


# ------------------------------------------------------------------ geometria (m)
def area_assinada(poli) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poli, poli[1:] + poli[:1])) / 2.0


def anti_horario(poli) -> list:
    poli = [tuple(p) for p in poli]
    return poli if area_assinada(poli) > 0 else poli[::-1]


def recuar(poli, d: float) -> list:
    """Polígono convexo recuado de d para dentro (lados paralelos; cantos pela interseção das retas vizinhas)."""
    p = anti_horario(poli)
    retas = []
    for a, b in zip(p, p[1:] + p[:1]):
        comp = math.hypot(b[0] - a[0], b[1] - a[1])
        if comp < 1e-9:
            continue
        nx, ny = (b[1] - a[1]) / comp, -(b[0] - a[0]) / comp          # normal para fora
        retas.append((nx, ny, nx * a[0] + ny * a[1] - d))
    saida = []
    for (a1, b1, d1), (a2, b2, d2) in zip(retas[-1:] + retas[:-1], retas):
        det = a1 * b2 - a2 * b1
        if abs(det) < 1e-12:
            continue
        saida.append(((d1 * b2 - d2 * b1) / det, (a1 * d2 - a2 * d1) / det))
    return saida


def corda(poli, ponto, u) -> tuple[float, float] | None:
    """(t0, t1) da reta ponto + t·u dentro do polígono convexo, ou None."""
    p = anti_horario(poli)
    t0, t1 = -math.inf, math.inf
    for a, b in zip(p, p[1:] + p[:1]):
        comp = math.hypot(b[0] - a[0], b[1] - a[1])
        if comp < 1e-12:
            continue
        nx, ny = (b[1] - a[1]) / comp, -(b[0] - a[0]) / comp
        den = nx * u[0] + ny * u[1]
        num = nx * (a[0] - ponto[0]) + ny * (a[1] - ponto[1])     # n·(ponto + t u − a) ≤ 0
        if abs(den) < 1e-12:
            if num < -1e-12:
                return None
            continue
        t = num / den
        if den > 0:
            t1 = min(t1, t)
        else:
            t0 = max(t0, t)
    return (t0, t1) if t1 > t0 else None


def envoltoria_estacas(bloco: Bloco) -> list:
    """Lados do polígono das estacas (envoltória convexa, anti-horária): [(i, j)] índices das estacas extremas de cada
    lado (as colineares do meio ficam no lado, como a fila de 3 do 2-3)."""
    pts = [(round(e.x, 6), round(e.y, 6)) for e in bloco.estacas]
    ordem = sorted(range(len(pts)), key=lambda i: pts[i])
    giro = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for i in ordem:
        while len(baixo) >= 2 and giro(pts[baixo[-2]], pts[baixo[-1]], pts[i]) <= 1e-9:
            baixo.pop()
        baixo.append(i)
    for i in reversed(ordem):
        while len(cima) >= 2 and giro(pts[cima[-2]], pts[cima[-1]], pts[i]) <= 1e-9:
            cima.pop()
        cima.append(i)
    env = baixo[:-1] + cima[:-1]
    return list(zip(env, env[1:] + env[:1]))


def estacas_internas(bloco: Bloco) -> set[int]:
    """Q.9j (bloco livre, D-483 c): índices das estacas dentro do polígono das estacas, fora dos lados dele (a mais
    de 1 mm de todos)."""
    from estructo.geometria.poligonos import distancia_ponto_segmento
    lados = envoltoria_estacas(bloco)
    est = bloco.estacas
    if len(lados) < 3:
        return set()
    return {k for k, e in enumerate(est)
            if min(distancia_ponto_segmento((e.x, e.y), (est[i].x, est[i].y), (est[j].x, est[j].y))
                   for i, j in lados) > 1e-3}


def lado_maior(poli) -> int:
    """Índice do lado (poli[i] → poli[i+1], anti-horário) onde fica a barra curta da cinta: o mais longo (ao cm), o mais
    horizontal entre os iguais e, entre esses, o de baixo (a base do triângulo, a face longa do 3-2)."""
    n = len(poli)

    def chave(i):
        (ax, ay), (bx, by) = poli[i], poli[(i + 1) % n]
        comp = math.hypot(bx - ax, by - ay)
        return (-round(100 * comp), round(abs(by - ay) / comp, 6), (ay + by) / 2.0)
    return min(range(n), key=chave)


def lados_cinta(poli) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Cinta em duas barras abertas (pedido do Eng. Rodrigo, 22/11/2026, com o croqui do bloco 3-2 e o manual de boas
    práticas, cap. 4, «armaduras segmentadas para facilitar a montagem»): a 1ª percorre o lado maior e os dois
    vizinhos; a 2ª, o resto do contorno e os mesmos dois vizinhos. As duas se transpassam nos vizinhos inteiros."""
    n = len(poli)
    s = lado_maior(poli)
    curta = ((s - 1) % n, s, (s + 1) % n)
    longa = tuple((s + 1 + k) % n for k in range(n - 1))
    return curta, longa


def _reta_recuada(poli, i: int, d: float):
    n = len(poli)
    (ax, ay), (bx, by) = poli[i % n], poli[(i + 1) % n]
    comp = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / comp, (by - ay) / comp
    return (ax - uy * d, ay + ux * d), (ux, uy)          # normal para dentro (anti-horário: à esquerda)


def _cruzar(r1, r2):
    (p, u), (q, v) = r1, r2
    det = u[0] * v[1] - u[1] * v[0]
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / det
    return (p[0] + t * u[0], p[1] + t * u[1])


def polilinha_cinta(poli, lados: tuple[int, ...], d: float, phi_m: float, por_dentro: bool,
                    perna: float | None = None) -> list:
    """Pontos da barra aberta da cinta a `d` do contorno (m). `por_dentro`: a barra curta corre nos lados vizinhos um
    ø por dentro da longa (traspasse por contato, lado a lado). As pontas param três ø por dentro do eixo da barra do
    lado seguinte (a outra barra), sem encostar na curva dela (no canto de 108° do pentágono, 2ø encosta)."""
    off = {i: d for i in lados}
    if por_dentro:
        off[lados[0]] = off[lados[-1]] = d + phi_m
    retas = [_reta_recuada(poli, i, off[i]) for i in lados]
    antes = _reta_recuada(poli, lados[0] - 1, d + 3 * phi_m)
    depois = _reta_recuada(poli, lados[-1] + 1, d + 3 * phi_m)
    pts = [_cruzar(antes, retas[0])]
    pts += [_cruzar(a, b) for a, b in zip(retas, retas[1:])]
    pts.append(_cruzar(retas[-1], depois))
    if perna is not None:
        # a barra curta só leva o traspasse nos lados vizinhos (a longa cobre o lado inteiro): pontas a `perna` do canto
        for i, j in ((0, 1), (-1, -2)):
            ax, ay = pts[j]
            bx, by = pts[i]
            comp = math.hypot(bx - ax, by - ay)
            if perna < comp:
                pts[i] = (ax + (bx - ax) * perna / comp, ay + (by - ay) * perna / comp)
    return pts


def perna_cinta(peca) -> float | None:
    """m: a perna (traspasse) da barra curta da cinta, pela medida dela (`trechos[0]`); None na longa e no anel."""
    return peca.trechos[0] / 100.0 if peca.lados and len(peca.lados) == 3 else None


def folga_dobra_cinta(contorno, phi_cinta: float, aco: str = "50A") -> float:
    """m: quanto o eixo da cinta entra no canto por causa da dobra (pino de estribo da NBR 6118:2023 Tabela 9.2):
    R·(1/cos(δ/2) − 1), R = pino/2 + ø/2 e δ o desvio do canto; o maior dos cantos. As pernas das malhas e dos
    tirantes ficam essa folga mais para dentro, para não encostarem na curva da cinta."""
    from estructo.desenho import barra as br
    pino = br.pino_minimo(phi_cinta, aco if phi_cinta >= 6.3 else "60A", "estribo") or 0.0
    r = (pino + phi_cinta) / 2000.0
    p = anti_horario(contorno)
    folga = 0.0
    for a, b, c in zip(p[-1:] + p[:-1], p, p[1:] + p[:1]):
        u = (b[0] - a[0], b[1] - a[1])
        w = (c[0] - b[0], c[1] - b[1])
        cosd = (u[0] * w[0] + u[1] * w[1]) / (math.hypot(*u) * math.hypot(*w))
        delta = math.acos(max(-1.0, min(1.0, cosd)))
        folga = max(folga, r * (1.0 / math.cos(delta / 2.0) - 1.0))
    return folga


def interno_das_pernas(bloco: Bloco, phi_cinta: float) -> list:
    """Polígono das faces de fora das pernas das malhas: o contorno recuado do cobrimento, da cinta e da folga da
    dobra dela nos cantos."""
    contorno = anti_horario(bloco.contorno)
    return _por_dentro_da_cinta(contorno, bloco.cobrimento + phi_cinta / 1000.0
                                + folga_dobra_cinta(contorno, phi_cinta), phi_cinta)


def _por_dentro_da_cinta(contorno, d: float, phi_cinta: float) -> list:
    """O contorno recuado de d, mais um ø da cinta nos dois lados do traspasse (duas barras lado a lado)."""
    curta, _longa = lados_cinta(contorno)
    ds = [d + (phi_cinta / 1000.0 if i in (curta[0], curta[-1]) else 0.0) for i in range(len(contorno))]
    retas = [_reta_recuada(contorno, i, ds[i]) for i in range(len(contorno))]
    return [_cruzar(a, b) for a, b in zip(retas[-1:] + retas[:-1], retas)]


# ------------------------------------------------------------------ peças
def _tirante(as_nec: float, largura: float, par: ar.Parametros) -> tuple[float, int]:
    """(ø, n) do feixe numa camada na largura (cm): a menor bitola, da mínima inferior para cima, cujas ⌈As/A⌉ barras
    cabem com o livre a_h = máx(2,5 cm; ø; 1,2·dmáx) (NBR 6118:2023 18.3.2.2; 2,5 cm do escritório); com menos de
    `par.barras_min_tirante` barras, a bitola desce até `par.bitola_min_tirante` (D-480)."""
    def cabe(phi, n):
        ah = max(ar.LIVRE_MIN, phi / 10.0, 1.2 * ar.DMAX_AGREGADO)
        return n * phi / 10.0 + (n - 1) * ah <= largura + 1e-9
    escolha = None
    for phi in (b for b in par.bitolas if b >= par.bitola_min_inferior - 1e-9):
        n = max(int(math.ceil(as_nec / ar._area(phi) - 1e-9)), 1)
        if cabe(phi, n):
            escolha = (phi, n)
            break
    if escolha is None:
        raise ForaDoDominio(f"tirante de {as_nec:.2f} cm² não cabe numa camada na faixa de {largura:.0f} cm (D-481)")
    phi, n = escolha
    if n >= par.barras_min_tirante:
        return phi, n
    menores = [b for b in par.bitolas if par.bitola_min_tirante - 1e-9 <= b <= phi + 1e-9]
    for b in sorted(menores, reverse=True):
        n_b = max(int(math.ceil(as_nec / ar._area(b) - 1e-9)), 1)
        if n_b >= par.barras_min_tirante and cabe(b, n_b):
            return b, n_b
    for b in sorted(menores):
        if cabe(b, par.barras_min_tirante):
            return b, par.barras_min_tirante
    return phi, n


def largura_feixe(phi_estaca_cm: float, n: int, phi: float) -> float:
    """cm, largura do feixe no desenho (D-480): 0,8·φ da estaca se as n barras cabem nela com o livre a_h, senão
    1,2·φ (22.7.4.1.1)."""
    ah = max(ar.LIVRE_MIN, phi / 10.0, 1.2 * ar.DMAX_AGREGADO)
    dentro = ar.FAIXA_DENTRO_DIAMETRO * phi_estaca_cm
    return dentro if n * phi / 10.0 + (n - 1) * ah <= dentro + 1e-9 else ar.FAIXA_SOBRE_DIAMETRO * phi_estaca_cm


def offsets_feixe(largura_cm: float, n: int, phi: float) -> list[float]:
    """m, posições das barras do feixe em relação ao eixo, das faces de fora na largura."""
    if n == 1:
        return [0.0]
    meia = (largura_cm - phi / 10.0) / 200.0
    return [-meia + 2 * meia * k / (n - 1) for k in range(n)]


def feixes(bloco: Bloco, specs: list[dict], dentro) -> list[tuple[int, list]]:
    """Barras dos feixes de tirantes, camada a camada (de baixo para cima): para cada feixe (`specs`: linha, nivel,
    quantidade, bitola e reto em cm, ou None para calcular), (reto em cm, [(ponto, u, ta, tb)] o eixo de cada barra
    entre os eixos das pernas). Cada barra cabe na corda do polígono `dentro` e, nas camadas de cima, para antes das
    pernas das camadas de baixo que ficam na faixa dela (a menos de ø/2 + ø'/2 + 0,5 cm da reta; senão a perna de baixo
    atravessaria a barra de cima onde os feixes se cruzam sobre a estaca). Reto do feixe = o menor eixo + ø (medida
    externa), ao cm para baixo; cada barra centrada no trecho livre dela.
    Q.9j (D-483 c): na ponta que cai numa estaca interna (bloco livre), a barra não segue até o contorno do outro lado
    do bloco: o eixo da perna fica logo além da face de fora da estaca (D/2 + ø/2 do eixo dela), e a ancoragem conta da
    face da estaca (NBR 6118:2023 22.7.4.1.1), pela perna."""
    ordem = sorted(range(len(specs)), key=lambda k: (specs[k]["nivel"], k))
    internas = estacas_internas(bloco)
    pernas: list[tuple[int, tuple, float]] = []           # (nível, ponto do eixo, raio)
    saida: list = [None] * len(specs)
    for k in ordem:
        sp = specs[k]
        f = sp["bitola"] / 1000.0
        xa, ya, xb, yb = sp["linha"]
        comp = math.hypot(xb - xa, yb - ya)
        u = ((xb - xa) / comp, (yb - ya) / comp)
        nrm = (-u[1], u[0])
        mx_, my_ = (xa + xb) / 2.0, (ya + yb) / 2.0
        ea = min(bloco.estacas, key=lambda e: math.hypot(e.x - xa, e.y - ya))
        k_a, k_b = (min(range(len(bloco.estacas)), key=lambda i: math.hypot(bloco.estacas[i].x - px,
                                                                            bloco.estacas[i].y - py))
                    for px, py in ((xa, ya), (xb, yb)))
        larg = largura_feixe(100 * ea.diametro, sp["quantidade"], sp["bitola"])
        livres, sem_corte = [], []
        for o in offsets_feixe(larg, sp["quantidade"], sp["bitola"]):
            ponto = (mx_ + o * nrm[0], my_ + o * nrm[1])
            tr = corda(dentro, ponto, u)
            if tr is None:
                raise ForaDoDominio("feixe do tirante fora do contorno do bloco (D-481)")
            t0, t1 = tr[0] + f / 2.0, tr[1] - f / 2.0              # eixos das pernas no limite
            for sinal, (px, py) in ((-1, (xa, ya)), (1, (xb, yb))):
                k_e = min(range(len(bloco.estacas)),
                          key=lambda i: math.hypot(bloco.estacas[i].x - px, bloco.estacas[i].y - py))
                if k_e in internas:
                    ext = comp / 2.0 + bloco.estacas[k_e].diametro / 2.0 + f / 2.0
                    t0, t1 = (max(t0, -ext), t1) if sinal < 0 else (t0, min(t1, ext))
            t0_corda, t1_corda = t0, t1
            for nv, q, rq, dobra in pernas:
                if nv >= sp["nivel"]:
                    continue
                folga = f / 2.0 + rq + 0.005
                # a perna de baixo e a curva da dobra dela (Q.9j: o trecho em planta do eixo da perna até o fim da
                # curva, raio do pino + ø, NBR 6118:2023 Tabela 9.1), que avança para dentro da barra de baixo
                fim = (q[0] + dobra[0], q[1] + dobra[1])
                laterais = [(r[0] - ponto[0]) * u[1] - (r[1] - ponto[1]) * u[0] for r in (q, fim)]
                if min(abs(v) for v in laterais) >= folga and laterais[0] * laterais[1] > 0:
                    continue
                for r in (q, fim):
                    tq = (r[0] - ponto[0]) * u[0] + (r[1] - ponto[1]) * u[1]
                    if tq >= 0:
                        t1 = min(t1, tq - folga)
                    else:
                        t0 = max(t0, tq + folga)
            livres.append((ponto, t0, t1))
            sem_corte.append((ponto, t0_corda, t1_corda))
        if min(t1 - t0 for _p, t0, t1 in livres) < comp / 2.0:
            # Q.9j (D-483 c): cortada pelas pernas de baixo, a barra ficaria com menos da metade da distância entre
            # as estacas (bloco livre com muitas linhas cruzando nas estacas; chegou a 2 cm, sem lugar para as
            # dobras): fica pela corda, e a conferência 3D acusa o cruzamento para o engenheiro resolver no editor
            livres = sem_corte
        reto = sp.get("reto")
        if reto is None:
            reto = int(math.floor(100 * (min(t1 - t0 for _p, t0, t1 in livres) + f) + 1e-6))
        eixo = reto / 100.0 - f
        barras = []
        for ponto, t0, t1 in livres:
            meio = (t0 + t1) / 2.0
            barras.append((ponto, u, meio - eixo / 2.0, meio + eixo / 2.0))
            curva = ar._pino(sp["bitola"], sp.get("aco", "50A")) / 200.0 + f      # m: raio do pino + ø
            for t, sentido in ((meio - eixo / 2.0, 1.0), (meio + eixo / 2.0, -1.0)):
                pernas.append((sp["nivel"], (ponto[0] + t * u[0], ponto[1] + t * u[1]), f / 2.0,
                               (sentido * curva * u[0], sentido * curva * u[1])))
        saida[k] = (reto, barras)
    return saida


def _niveis(lados: list) -> list[int]:
    """Camada de cada feixe: os que têm uma estaca em comum se cruzam sobre ela e não ficam na mesma camada (o
    primeiro, o mais próximo de x, na 1ª; coloração gulosa)."""
    ordem = sorted(range(len(lados)), key=lambda k: (min(lados[k]["ang"], 180 - lados[k]["ang"]), k))
    nivel = [0] * len(lados)
    for k in ordem:
        vizinhos = {nivel[j] for j in range(len(lados)) if j != k and nivel[j]
                    and set(lados[j]["estacas"]) & set(lados[k]["estacas"])}
        n = 1
        while n in vizinhos:
            n += 1
        nivel[k] = n
    return nivel


def extremos_malha(bloco: Bloco, d: str, phi_cinta: float, phi_x: float = 0.0) -> tuple[float, float]:
    """m: de onde a onde a malha `d` se distribui (coordenada transversal): a face de dentro da cinta (sem a folga da
    dobra, que só vale nas pontas das pernas); a malha y, mais a dobra do U da x de cada lado (o U um ø por dentro do ∩: 2ø_x + pino/2, Tabela 9.1),
    para o U da y não assentar na curva do U da x."""
    from estructo.desenho import barra as br
    contorno = anti_horario(bloco.contorno)
    # a y conta das faces de fora das pernas da x (com a folga da dobra da cinta): numa face paralela a y (as do
    # traspasse no 3-2) a última barra y fica na frente das pernas da x
    poli = interno_das_pernas(bloco, phi_cinta) if phi_x else \
        _por_dentro_da_cinta(contorno, bloco.cobrimento + phi_cinta / 1000.0, phi_cinta)
    k = 1 if d == "x" else 0
    lo, hi = min(p[k] for p in poli), max(p[k] for p in poli)
    if phi_x:
        extra = 2 * phi_x / 1000.0 + (br.pino_minimo(phi_x, "50A" if phi_x >= 6.3 else "60A") or 0.0) / 2000.0
        lo, hi = lo + extra, hi - extra
    return lo, hi


def _faixa(interno, d: str, f: float, s: int, dentro_m: float, extremos: tuple) -> tuple[list, list[float]]:
    """(eixos, posições): o polígono dos eixos das pernas (a ø/2 da face de dentro da cinta, mais `dentro_m`) e as
    coordenadas transversais das barras, ⌊largura/s⌋ + 1 igualmente espaçadas (espaçamento regular, pedido do Eng.
    Rodrigo 22/11) entre os extremos — limitados ao próprio polígono dos eixos, para a barra da ponta cair sobre o
    lado reto (no modelo B2=B3=B22, a de 171 junto ao lado longo e a de 46 junto ao chanfro)."""
    eixos = recuar(interno, f + dentro_m)
    k = 1 if d == "x" else 0
    lo = max(extremos[0] + f, min(p[k] for p in eixos) + 1e-6)
    hi = min(extremos[1] - f, max(p[k] for p in eixos) - 1e-6)
    n = ar._n_barras(100 * (extremos[1] - extremos[0] - 2 * f), s)   # quantas: pelo vão da cinta, como o modelo
    passo = (hi - lo) / (n - 1) if n > 1 else 0.0
    return eixos, [lo + i * passo for i in range(n)]


def pernas_malha_x(bloco: Bloco, mx: ar.Peca, phi_cinta: float) -> list[tuple[float, float]]:
    """(x, y) m dos eixos das pernas da malha x (∩ e o U um ø por dentro, nas duas pontas de cada barra)."""
    interno = interno_das_pernas(bloco, phi_cinta)
    f = mx.bitola / 1000.0
    pts = []
    for v, a, b in posicoes_malha(bloco, mx, interno, 0.0, extremos_malha(bloco, "x", phi_cinta)):
        pts += [(a + f / 2, v), (a + 1.5 * f, v), (b - f / 2, v), (b - 1.5 * f, v)]
    return pts


def _atravessa_perna(v: float, tr, phi_m: float, evitar, phi_x_m: float) -> bool:
    """Q.9j (bloco livre): o trecho reto da barra y passa no plano de uma perna da malha x (face do contorno quase
    paralela a y, onde as pernas da x ficam ao longo da barra y). Essa barra sai, como as de corda curta: a cinta
    cobre a face."""
    if not evitar:
        return False
    dmin = phi_x_m + phi_m
    return any(abs(px - v) < dmin and tr[0] + dmin < py < tr[1] - dmin for px, py in evitar)


def _desviar(v: float, tr: tuple[float, float], phi_m: float, evitar, phi_x_m: float) -> tuple[float, float]:
    """Pontas da barra y (eixos das pernas do ∩ em tr; o U um ø por dentro) recuadas de meio ø em meio ø enquanto uma
    perna dela cair a menos de ø_x + ø_y, nas duas direções da planta, de uma perna da malha x (nos cantos do
    polígono as duas malhas chegam ao mesmo ponto)."""
    if not evitar:
        return tr
    dmin = phi_x_m + phi_m

    def bate(t, sentido):
        return any(abs(px - v) < dmin and abs(py - t2) < dmin for px, py in evitar
                   for t2 in (t, t + sentido * phi_m))
    t0, t1 = tr
    for _ in range(40):
        if not bate(t0, 1.0):
            break
        t0 += phi_m / 2.0
    for _ in range(40):
        if not bate(t1, -1.0):
            break
        t1 -= phi_m / 2.0
    return t0, t1


def _malha_var(bloco: Bloco, interno, d: str, as_g: float, par: ar.Parametros, abaixo_cm: float = 0.0,
               dentro_m: float = 0.0, extremos: tuple | None = None, evitar=None, phi_x_m: float = 0.0,
               as_total: float = 0.0) -> ar.Peca:
    """`_malha_uma_vez` até as barras que cabem no contorno somarem `as_total` (cm² que o cálculo pede na largura toda:
    distribuição e superior): as que não cabem no bico não contam, então o pedido à malha cresce do que faltou (P.15d2)."""
    pedido = max(as_g, as_total)
    while True:
        peca = _malha_uma_vez(bloco, interno, d, pedido, par, abaixo_cm, dentro_m, extremos, evitar, phi_x_m)
        falta = as_total - peca.quantidade * ar._area(peca.bitola)
        if falta <= 1e-9:
            # o que vem por metro (face, `as_g`) acompanha a taxa: a barra que não cabe no bico não é desenhada (D-2702)
            return replace(peca, as_req=max(as_total, as_g * peca.as_req / pedido))
        pedido += max(falta, 0.01)            # sem bitola que caiba, `_malha` recusa (ForaDoDominio)


def _malha_uma_vez(bloco: Bloco, interno, d: str, as_g: float, par: ar.Parametros, abaixo_cm: float = 0.0,
                   dentro_m: float = 0.0, extremos: tuple | None = None, evitar=None, phi_x_m: float = 0.0) -> ar.Peca:
    """Malha ∩ + U paralela a `d` de comprimento variável: retos = cordas do polígono `interno` (face de dentro da
    cinta) nas posições da distribuição, na ordem crescente da coordenada transversal."""
    h, c, emb = 100 * bloco.altura, 100 * bloco.cobrimento, 100 * bloco.embutimento
    k = 1 if d == "x" else 0
    lo, hi = extremos if extremos else (min(p[k] for p in interno), max(p[k] for p in interno))
    phi, s, n = ar._malha(as_g, 100 * (hi - lo), par, par.bitola_min_pele, par.s_max_pele)
    f = phi / 2000.0
    eixos, posicoes = _faixa(interno, d, f, s, dentro_m, (lo, hi))
    u = (1.0, 0.0) if d == "x" else (0.0, 1.0)
    retos = []
    for v in posicoes:
        ponto = (0.0, v) if d == "x" else (v, 0.0)
        tr = corda(eixos, ponto, u)
        if tr is None:
            continue
        tr = _desviar(v, tr, 2 * f, evitar, phi_x_m)
        r = int(math.floor(100 * (tr[1] - tr[0] + 2 * f) + 1e-6))      # medida externa: eixo a eixo + ø
        if r >= RETO_MINIMO and not _atravessa_perna(v, tr, 2 * f, evitar, phi_x_m):
            retos.append(r)
    altura = h - emb - c - abaixo_cm
    perna = int(math.ceil((altura + par.traspasse_pele * phi / 10.0) / 2.0 - 1e-6))
    return ar.Peca(f"malha {d}", phi, len(retos), s, (perna, max(retos), perna), grupos=2, variaveis=tuple(retos),
                   as_req=as_g * len(retos) / n)


def posicoes_malha(bloco: Bloco, peca: ar.Peca, interno, dentro_m: float = 0.0,
                   extremos: tuple | None = None, evitar=None, phi_x_m: float = 0.0) -> list[tuple[float, float, float]]:
    """[(v, a, b)] da malha: a coordenada transversal de cada barra e as pontas (m, faces de fora das pernas) ao longo
    da direção, na mesma regra de `_malha_var` (as barras com corda curta ficam fora)."""
    d = peca.familia.split()[-1]
    k = 1 if d == "x" else 0
    lo, hi = extremos if extremos else (min(p[k] for p in interno), max(p[k] for p in interno))
    f = peca.bitola / 2000.0
    eixos, posicoes = _faixa(interno, d, f, peca.espacamento_cm, dentro_m, (lo, hi))
    u = (1.0, 0.0) if d == "x" else (0.0, 1.0)
    saida = []
    for v in posicoes:
        tr = corda(eixos, (0.0, v) if d == "x" else (v, 0.0), u)
        if tr is not None:
            tr = _desviar(v, tr, 2 * f, evitar, phi_x_m)
        if tr is None or 100 * (tr[1] - tr[0] + 2 * f) + 1e-6 < RETO_MINIMO \
                or _atravessa_perna(v, tr, 2 * f, evitar, phi_x_m):
            continue
        saida.append((v, tr[0] - f, tr[1] + f))
    return saida


def lados_do_bloco(bloco: Bloco, nec: ar.Necessidades) -> list[dict]:
    """Feixes: um por lado do polígono das estacas, com a maior área dos tirantes da treliça sobre a reta dele (sem
    esforço, a armação de partida, a mínima de 3 barras); os tirantes fora dos lados (diagonais internas) também."""
    est = bloco.estacas
    lados = []

    def reta(xa, ya, xb, yb):
        ang = math.degrees(math.atan2(yb - ya, xb - xa)) % 180.0
        if ang > 180.0 - 1e-6:
            ang = 0.0
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        return round(ang, 3), round(-uy * xa + ux * ya, 4)
    usados = set()
    for i, j in envoltoria_estacas(bloco):
        a, b = est[i], est[j]
        chave = reta(a.x, a.y, b.x, b.y)
        as_ = max([l.as_cm2 for l in nec.lados if reta(l.xa, l.ya, l.xb, l.yb) == chave] + [ar.MIN_AS])
        usados.add(chave)
        lados.append({"estacas": (i, j), "pontos": ((a.x, a.y), (b.x, b.y)), "as": as_, "ang": chave[0]})
    for l in nec.lados:
        chave = reta(l.xa, l.ya, l.xb, l.yb)
        if chave in usados:
            continue
        usados.add(chave)
        ia = min(range(len(est)), key=lambda k: math.hypot(est[k].x - l.xa, est[k].y - l.ya))
        ib = min(range(len(est)), key=lambda k: math.hypot(est[k].x - l.xb, est[k].y - l.yb))
        lados.append({"estacas": (ia, ib), "pontos": ((l.xa, l.ya), (l.xb, l.yb)), "as": l.as_cm2, "ang": chave[0]})
    return lados


def armar_poligonal(bloco: Bloco, nec: ar.Necessidades, par: ar.Parametros = ar.Parametros()) -> ar.ArmacaoBloco:
    """Armação do bloco de contorno não retangular (cabeçalho do módulo)."""
    from estructo.aplicacoes.sapata import perna_minima_gancho
    if len(bloco.estacas) < 3:
        raise ForaDoDominio("bloco poligonal (D-481) com menos de 3 estacas")
    h, c, emb = 100 * bloco.altura, 100 * bloco.cobrimento, 100 * bloco.embutimento
    contorno = anti_horario(bloco.contorno)
    # cinta: anel na face de fora a c do contorno
    altura_p = h - emb - c
    phi_p, s_p, n_p = ar._malha(nec.as_face * altura_p / 100.0, altura_p, par, par.bitola_min_pele, par.s_max_pele)
    # em duas barras abertas transpassadas nos lados vizinhos ao maior (`lados_cinta`), medidas pela face de fora
    cintas = []
    # traspasse nos lados vizinhos: a barra longa cobre a face vizinha inteira e a perna da curta só o comprimento de
    # traspasse ℓ0 = 40ø (o da pele, D-249), ao cm para cima, no máximo a face (D-481 f, Eng. Rodrigo 22/11/2026 14h51)
    l0 = math.ceil(par.traspasse_pele * phi_p / 10.0 - 1e-9) / 100.0
    for lados_b, dentro in zip(lados_cinta(contorno), (True, False)):
        pts = polilinha_cinta(contorno, lados_b, c / 100.0, phi_p / 1000.0, dentro, l0 if dentro else None)
        segs = [math.hypot(q[0] - p[0], q[1] - p[1]) * 100 for p, q in zip(pts, pts[1:])]
        cintas.append(ar.Peca("cinta", phi_p, n_p, s_p, tuple(ar._mais_proximo(v) for v in segs),
                              comprimento=ar._meio_para_cima(sum(segs)), lados=lados_b,
                              as_req=nec.as_face * altura_p / 100.0))
    interno = interno_das_pernas(bloco, phi_p)
    # malhas: x embaixo, y sobre ela (e por dentro dela em cima)
    def largura(d):
        k = 1 if d == "x" else 0
        return 100 * (max(p[k] for p in interno) - min(p[k] for p in interno))

    def as_face(d):
        return max(nec.as_face * largura(d) / 100.0, ar.MIN_AS)

    def as_total(d):
        return max(nec.as_dist_x if d == "x" else nec.as_dist_y, ar.as_superior_total(nec, d, largura(d)))
    mx = _malha_var(bloco, interno, "x", as_face("x"), par, extremos=extremos_malha(bloco, "x", phi_p),
                    as_total=as_total("x"))
    my = _malha_var(bloco, interno, "y", as_face("y"), par, abaixo_cm=2 * mx.bitola / 10.0,
                    dentro_m=mx.bitola / 1000.0, extremos=extremos_malha(bloco, "y", phi_p, mx.bitola),
                    evitar=pernas_malha_x(bloco, mx, phi_p), phi_x_m=mx.bitola / 1000.0, as_total=as_total("y"))
    malha = (mx.bitola + my.bitola) / 10.0          # cm: os tirantes assentam nela
    # tirantes
    lados = lados_do_bloco(bloco, nec)
    niveis = _niveis(lados)
    tirantes = []
    escolhas = []
    for lado in lados:
        ea, eb = (bloco.estacas[k] for k in lado["estacas"])
        phi_e = 100 * min(ea.diametro, eb.diametro)
        escolhas.append(_tirante(lado["as"], ar.FAIXA_SOBRE_DIAMETRO * phi_e, par) + (phi_e,))
    phi_max = {}
    for lado, nv, (phi, n, _pe) in zip(lados, niveis, escolhas):
        phi_max[nv] = max(phi_max.get(nv, 0.0), phi)
    dentro = recuar(interno, 2 * max(mx.bitola, my.bitola) / 1000.0 + ar.LIVRE_MIN / 100.0)
    specs = [{"linha": (*lado["pontos"][0], *lado["pontos"][1]), "nivel": nv, "quantidade": n, "bitola": phi,
              "aco": par.aco}
             for lado, nv, (phi, n, _pe) in zip(lados, niveis, escolhas)]
    geo = feixes(bloco, specs, dentro)
    for lado, nv, (phi, n, phi_e), (reto, barras_f) in zip(lados, niveis, escolhas, geo):
        (xa, ya), (xb, yb) = lado["pontos"]
        ea, eb = (bloco.estacas[k] for k in lado["estacas"])
        comp = math.hypot(xb - xa, yb - ya)
        # trecho em comum das barras, ao longo do eixo do feixe a partir do meio (para a ancoragem)
        cordas = [(ta - phi / 2000.0, tb + phi / 2000.0) for _p, _u, ta, tb in barras_f]
        # ancoragem «como no TQS» (D-435): fator·ℓb menos o trecho reto além da face de fora da estaca da ponta
        lb = ar.lb_tirante_cm(bloco.fck, phi, par.aco)
        t0 = max(t[0] for t in cordas)
        t1 = min(t[1] for t in cordas)
        ta, tb = -comp / 2.0, comp / 2.0          # centros das estacas ao longo do eixo
        # cm do eixo da perna (ø/2 por dentro da ponta) à face de fora da estaca de cada ponta
        alem_a = (ta - t0) * 100 - phi / 20.0 - 50 * ea.diametro
        alem_b = (t1 - tb) * 100 - phi / 20.0 - 50 * eb.diametro
        demanda = max(par.fator_ancoragem_tirante * lb - min(alem_a, alem_b), perna_minima_gancho(phi, par.aco) or 0.0)
        sobe = malha + sum(phi_max[k] for k in phi_max if k < nv) / 10.0
        perna_max = ar._meio_para_cima(h - emb - c - ar.FOLGA_TIRANTE - phi / 10.0 - sobe)
        perna = min(perna_max, ar._mais_proximo(demanda))
        tirantes.append(ar.Peca("tirante lado", phi, n, None, (perna, reto, perna),
                                linha=(xa, ya, xb, yb), nivel=nv, as_req=lado["as"]))
    # feixes iguais (mesma bitola e reto) com a mesma peça: as pernas pela menor (a da camada de cima), como o modelo
    # («3x4 N2»: os três lados com uma marca só)
    por_chave: dict = {}
    for p in tirantes:
        por_chave.setdefault((p.bitola, p.trechos[1]), []).append(p.trechos[0])
    tirantes = [replace(p, trechos=(min(por_chave[(p.bitola, p.trechos[1])]), p.trechos[1],
                                       min(por_chave[(p.bitola, p.trechos[1])]))) for p in tirantes]
    pecas = [mx] + tirantes + cintas + [my]          # N1 malha x, N2 tirantes, N3 cinta, N4 malha y (modelo)
    if nec.arranque is not None:
        a = nec.arranque
        pecas.append(ar.Peca("arranque", a.bitola, a.quantidade, None, (a.comprimento_cm,)))
    if nec.estribos is not None:
        e = nec.estribos
        pecas.append(ar.Peca("estribo", e.bitola, e.quantidade, e.espacamento_cm, (e.comprimento_cm,)))
    numeradas = tuple(ar._numerar(pecas))
    return ar.ArmacaoBloco(bloco.id, numeradas, tuple(nec.avisos) + ar.avisos_corte_dobra(numeradas), False)


# ------------------------------------------------------------------ barras em 3D (desenho e colocação)
def barras_3d(bloco: Bloco, pecas) -> list[tuple]:
    """[(peça, família, pontos 3D, chave)] das barras, m, z = 0 no fundo do bloco. Malha x: U de baixo (face de baixo
    em z = emb, sobre a cabeça das estacas) um ø por dentro do ∩ de cima (eixo a h − c − ø/2), no mesmo plano vertical,
    as pernas sobrepostas no meio (a gaiola do B10); malha y sobre a x embaixo e sob ela em cima; tirantes em U sobre a
    malha, as camadas (`Peca.nivel`) uma sobre a outra, cada barra centrada na sua corda; cinta: anéis com o eixo a
    c + ø/2 do contorno, por igual na altura entre as malhas com 2 cm livres. `chave`: (família, índice) da barra."""
    h, c, emb = bloco.altura, bloco.cobrimento, bloco.embutimento
    contorno = anti_horario(bloco.contorno)
    por = {}
    for p in pecas:
        por.setdefault(p.familia, []).append(p)
    cinta = por["cinta"][0]
    mx, my = por["malha x"][0], por["malha y"][0]
    fp, fx, fy = cinta.bitola / 1000.0, mx.bitola / 1000.0, my.bitola / 1000.0
    interno = interno_das_pernas(bloco, cinta.bitola)
    base_t = 2 * max(fx, fy) + ar.LIVRE_MIN / 100.0
    saida = []
    for peca, d, zb, zt in ((mx, "x", emb + fx / 2.0, h - c - fx / 2.0),
                            (my, "y", emb + fx + fy / 2.0, h - c - fx - fy / 2.0)):
        f = peca.bitola / 1000.0
        perna = peca.trechos[0] / 100.0

        def pt(a, v, z):
            return (a, v, z) if d == "x" else (v, a, z)
        ext = extremos_malha(bloco, d, cinta.bitola, mx.bitola if d == "y" else 0.0)
        ev = pernas_malha_x(bloco, mx, cinta.bitola) if d == "y" else None
        for i, (v, a, b) in enumerate(posicoes_malha(bloco, peca, interno, fx if d == "y" else 0.0, ext, ev, fx)):
            cima = (pt(a + f / 2, v, zt + f / 2 - perna), pt(a + f / 2, v, zt), pt(b - f / 2, v, zt),
                    pt(b - f / 2, v, zt + f / 2 - perna))
            baixo = (pt(a + 1.5 * f, v, zb - f / 2 + perna), pt(a + 1.5 * f, v, zb), pt(b - 1.5 * f, v, zb),
                     pt(b - 1.5 * f, v, zb - f / 2 + perna))
            saida.append((peca, f"malha {d}", cima, (f"malha {d} cima", i)))
            saida.append((peca, f"malha {d}", baixo, (f"malha {d} baixo", i)))
    # tirantes, camada a camada
    tir = por.get("tirante lado", [])
    esp = {}
    for p in tir:
        esp[p.nivel] = max(esp.get(p.nivel, 0.0), p.bitola / 1000.0)
    dentro = recuar(interno, base_t)
    specs = [{"linha": tuple(p.linha), "nivel": p.nivel, "quantidade": p.quantidade, "bitola": p.bitola,
              "reto": p.trechos[1]} for p in tir]
    for k, (p, (_reto, barras_f)) in enumerate(zip(tir, feixes(bloco, specs, dentro))):
        f = p.bitola / 1000.0
        z = emb + fx + fy + sum(v for n, v in esp.items() if n < p.nivel) + f / 2.0
        topo = z - f / 2.0 + p.trechos[0] / 100.0
        for j, (o, u, ta, tb) in enumerate(barras_f):
            pa = (o[0] + ta * u[0], o[1] + ta * u[1])
            pb = (o[0] + tb * u[0], o[1] + tb * u[1])
            saida.append((p, "tirante lado", ((pa[0], pa[1], topo), (pa[0], pa[1], z), (pb[0], pb[1], z),
                                              (pb[0], pb[1], topo)), ("tirante lado", k, j)))
    # cinta: anel fechado, ou as duas barras abertas (`Peca.lados`) no mesmo plano, transpassadas lado a lado
    za = emb + fx + fy + 0.02 + fp / 2.0
    zz = h - c - fx - fy - 0.02 - fp / 2.0
    for cin in por["cinta"]:
        if cin.lados:
            eixo = polilinha_cinta(contorno, cin.lados, c + fp / 2.0, fp, cin.lados == lados_cinta(contorno)[0],
                                   perna_cinta(cin))
        else:
            eixo = recuar(contorno, c + fp / 2.0)
        n = cin.quantidade
        for i in range(n):
            z = za + (zz - za) * i / (n - 1) if n > 1 else (za + zz) / 2.0
            saida.append((cin, "cinta", tuple((x, y, z) for x, y in eixo), ("cinta", i, cin.marca)))
    return saida


def cortes_3d(barras, eixo: str, v: float) -> tuple[list, list]:
    """Barras no plano de corte (eixo "x": y = v, u = x; "y": x = v, u = y): (pontos cortados [(u, z, peça)],
    trechos no plano [(peça, [(u, z)…])]). Trecho a menos de ø/2 do plano conta como no plano (barra em vista)."""
    k = 1 if eixo == "x" else 0
    cortados, no_plano = [], []
    for peca, fam, pts, _ch in barras:
        fechado = fam == "cinta" and not peca.lados
        seq = list(pts) + ([pts[0]] if fechado else [])
        r = peca.bitola / 2000.0
        if all(abs(p[k] - v) <= r + 1e-9 for p in seq):
            no_plano.append((peca, [(p[1 - k], p[2]) for p in seq]))
            continue
        for a, b in zip(seq, seq[1:]):
            da, db = a[k] - v, b[k] - v
            if (da > 1e-12 and db < -1e-12) or (da < -1e-12 and db > 1e-12) or (abs(da) <= 1e-12 < abs(db)):
                t = da / (da - db)
                p = tuple(a[i] + t * (b[i] - a[i]) for i in range(3))
                cortados.append((p[1 - k], p[2], peca))
    return cortados, no_plano
