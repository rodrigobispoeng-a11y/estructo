"""Forma do ferro para a janela «Editar ferro» (duplo clique no ferro, pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

A janela mostra a barra com a forma real e as medidas de cada trecho, e o engenheiro troca a bitola numa lista e o
comprimento das dobras. Aqui ficam as contas:

- medida de cada trecho reto pelas faces externas (a convenção das pranchas, D-139): o trecho do eixo mais ø/2·tg(θ/2)
  em cada ponta dobrada (θ = deflexão). Em dobra de 90°, ø/2 de cada lado: a soma das medidas é o comprimento pelas
  medidas externas de `barra.comprimento` (Σ eixo + Σ ø·tg(θ/2));
- trocar a medida de um trecho estica o eixo dele na própria direção e leva junto o resto da barra (os trechos
  seguintes andam paralelos a si mesmos, os ângulos das dobras ficam);
- gancho no eixo (`ganchos_no_eixo`): não se mede como trecho livre; trocar a bitola refaz o gancho com o raio do pino
  e a ponta reta mínima da nova bitola (NBR 6118:2023, 9.4.2.3 e 9.4.6.1, `tipos_ferro.ponta_minima`).

Medidas em cm na escala real (o eixo desenhado dividido pela `ampliacao` da vista, D-390).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from estructo.desenho import barra as br
from estructo.desenho import ferro_desenho as fd
from estructo.desenho import tipos_ferro as tf


@dataclass(frozen=True)
class Trecho:
    indice: int                 # trecho k: do vértice k ao k + 1 (no fechado, o último volta ao 0)
    medida_cm: float            # pelas faces externas, na escala real
    gancho: bool                # trecho do gancho (definido pela norma, não se edita)
    angulo_fim: float | None    # deflexão da dobra no fim do trecho, graus (None = ponta da barra)


def _k(f) -> float:
    return getattr(f, "ampliacao", 1.0) or 1.0


def _deflexao(a, b, c) -> float:
    u = (b[0] - a[0], b[1] - a[1])
    v = (c[0] - b[0], c[1] - b[1])
    return abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))


def _deflexoes(f) -> dict[int, float]:
    """{vértice: deflexão rad} dos vértices dobrados."""
    pts, n = f.pontos, len(f.pontos)
    idx = range(n) if f.fechada else range(1, n - 1)
    saida = {k: _deflexao(pts[k - 1], pts[k], pts[(k + 1) % n]) for k in idx}
    if not f.fechada and n > 3 and math.dist(pts[0], pts[-1]) < 1e-9:
        # contorno fechado desenhado aberto (croqui do estribo): a volta no primeiro ponto também é dobra
        saida[0] = saida[n - 1] = _deflexao(pts[-2], pts[0], pts[1])
    return saida


def _segmentos(f) -> list[tuple[int, int]]:
    n = len(f.pontos)
    return [(k, (k + 1) % n) for k in range(n if f.fechada else n - 1)]


def trechos_do_gancho(f) -> set[int]:
    """Os trechos que são do gancho (ponta reta depois da dobra da ponta e o meio do semicircular)."""
    if not f.ganchos_no_eixo:
        return set()
    n = len(f.pontos)
    ini, fim = f.pontas_gancho
    saida = set(range(0, ini))
    saida |= set(range(n - 1 - fim, n - 1))
    return saida


def trechos(f) -> list[Trecho]:
    defl = _deflexoes(f)
    phi = f.bitola / 1000.0
    k = _k(f)
    gancho = trechos_do_gancho(f)
    saida = []
    for i, (a, b) in enumerate(_segmentos(f)):
        eixo = math.dist(f.pontos[a], f.pontos[b]) / k
        # croqui esquemático: a aplicação desenha o croqui já nas medidas externas (o «14 × 44» do estribo da viga)
        extra = 0.0 if getattr(f, "esquematico", False) else sum(
            phi / 2.0 * math.tan(defl[v] / 2.0) for v in (a, b) if defl.get(v, 0.0) > 1e-9)
        ang = defl.get(b)
        saida.append(Trecho(i, (eixo + extra) * 100.0, i in gancho, None if ang is None else math.degrees(ang)))
    return saida


def comprimento_cm(f) -> int:
    """C da barra pelas medidas externas (cm, meio cm para cima, D-139); o declarado pela aplicação se houver."""
    return fd.comprimento_cm(f)


def com_medidas(f, medidas: dict[int, float]):
    """Cópia do ferro com os trechos `medidas` {índice: cm pelas faces externas}. O trecho estica na própria direção e
    o resto da barra anda junto; no fechado, só a ponta que fecha não pode mudar (recusa). ValueError com o motivo."""
    g = copy.deepcopy(f)
    atuais = {t.indice: t for t in trechos(f)}
    pts = [tuple(p) for p in f.pontos]
    segs = _segmentos(f)
    k = _k(f)
    for i, cm in sorted(medidas.items()):
        if i not in atuais:
            raise ValueError(f"o ferro não tem o trecho {i + 1}")
        t = atuais[i]
        if abs(cm - t.medida_cm) < 1e-6:
            continue
        if t.gancho:
            raise ValueError(f"trecho {i + 1}: é do gancho (ponta mínima da norma); troque a bitola")
        if f.fechada:
            raise ValueError("ferro fechado (estribo): as medidas mudam pelos lados do elemento")
        a, b = segs[i]
        ux, uy = pts[b][0] - pts[a][0], pts[b][1] - pts[a][1]
        m = math.hypot(ux, uy)
        novo_eixo = (cm - (t.medida_cm - m / k * 100.0)) / 100.0
        if novo_eixo <= 1e-4:
            raise ValueError(f"trecho {i + 1}: medida pequena demais para a dobra")
        _esticar(pts, segs, i, novo_eixo * k - m, trechos_do_gancho(f))
    g.pontos = pts
    _ajustar_declarado(f, g)
    return g


def _refazer_ganchos(f, g) -> None:
    """Ganchos de `f` refeitos em `g` (já com a bitola, aço e pino novos): o vértice do canto fica, a direção da ponta
    fica, e o comprimento sai do raio e da ponta mínima da barra nova (`tipos_ferro._gancho`)."""
    pts = [tuple(p) for p in g.pontos]
    n = len(pts)
    ini, fim = f.pontas_gancho
    r = br.raio_eixo(fd.barra_de(g)) * _k(f)
    uso = "estribo" if g.uso == "estribo" else "longitudinal"

    def refazer(canto, antes, gancho):          # gancho: índices na ordem que sai do canto
        if len(gancho) == 1:
            p = pts[gancho[0]]
            ang = math.degrees(_deflexao(pts[antes], pts[canto], p))
            angulo = 135 if abs(ang - 135) < 10 else 90
            u = _unit(pts[canto], p)
            c = (r * math.tan(math.radians(67.5)) if angulo == 135 else r) + tf.ponta_minima(g.bitola, angulo, uso) * _k(f)
            pts[gancho[0]] = (pts[canto][0] + u[0] * c, pts[canto][1] + u[1] * c)
        elif len(gancho) == 2:                  # semicircular: q a 2r do canto, ponta voltando paralela
            nq = _unit(pts[canto], pts[gancho[0]])
            d = _unit(pts[antes], pts[canto])
            q = (pts[canto][0] + nq[0] * 2 * r, pts[canto][1] + nq[1] * 2 * r)
            c = r + tf.ponta_minima(g.bitola, 180, uso) * _k(f)
            pts[gancho[0]] = q
            pts[gancho[1]] = (q[0] - d[0] * c, q[1] - d[1] * c)
    if fim:
        c = n - 1 - fim
        refazer(c, c - 1, list(range(c + 1, n)))
    if ini:
        c = ini
        refazer(c, c + 1, list(range(c - 1, -1, -1)))
    g.pontos = pts


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = math.hypot(dx, dy)
    return (dx / m, dy / m)


def com_barra(f, bitola: float | None = None, aco: str | None = None, pino: float | None = ...):
    """Cópia do ferro com outra bitola/aço/pino (`...` = o pino fica; trocando a bitola sem dizer o pino, ele volta ao
    mínimo da norma). Com gancho no eixo, o gancho é refeito para a barra nova."""
    if getattr(f, "esquematico", False) and (bitola not in (None, f.bitola) or aco not in (None, f.aco)):
        raise ValueError("croqui esquemático: a bitola muda nos dados da aplicação")
    g = copy.deepcopy(f)
    if bitola is not None:
        g.bitola = float(bitola)
    if aco is not None:
        g.aco = aco
    if pino is not ...:
        g.pino = pino
    elif g.bitola != f.bitola:
        g.pino = None
    if (g.bitola, g.aco, g.pino) == (f.bitola, f.aco, f.pino):
        return g
    if br.pino_minimo(g.bitola, g.aco, g.uso if g.uso == "estribo" else "longitudinal") is None and g.pino is None:
        raise ValueError(f"ø{g.bitola:g} sem pino mínimo na norma para o aço {g.aco}; informe o pino")
    # as medidas externas ficam (o cobrimento não muda): o eixo entra ou sai meia diferença de bitola
    if not f.fechada and not _laco(f):
        _manter_medidas(f, g)
    else:
        _offset_laco(f, g)
    if f.ganchos_no_eixo:
        _refazer_ganchos(f, g)
    _ajustar_declarado(f, g)
    return g


def _manter_medidas(f, g) -> None:
    antes = {t.indice: t.medida_cm for t in trechos(f) if not t.gancho}
    pts = [tuple(p) for p in g.pontos]
    segs = _segmentos(g)
    k = _k(g)
    for i, cm in sorted(antes.items(), reverse=True):
        t = trechos(_com_pontos(g, pts))[i]
        _esticar(pts, segs, i, (cm - t.medida_cm) / 100.0 * k, trechos_do_gancho(f))
    g.pontos = pts


def _esticar(pts, segs, i, d, gancho) -> None:
    """Estica o trecho i de `d` (m, eixo desenhado) na direção dele. O primeiro trecho livre (depois do gancho do
    início, se houver) estica pela ponta de trás, levando o começo da barra; os outros, pela ponta da frente, levando
    o resto: o corpo da barra fica no lugar e a perna cresce pela ponta solta."""
    a, b = segs[i]
    ux, uy = pts[b][0] - pts[a][0], pts[b][1] - pts[a][1]
    m = math.hypot(ux, uy)
    dx, dy = ux / m * d, uy / m * d
    primeiro_livre = min((j for j in range(len(segs)) if j not in gancho), default=0)
    if i == primeiro_livre and len(segs) > 1:
        for j in range(0, a + 1):
            pts[j] = (pts[j][0] - dx, pts[j][1] - dy)
    else:
        for j in range(b, len(pts)):
            pts[j] = (pts[j][0] + dx, pts[j][1] + dy)


def _com_pontos(f, pts):
    h = copy.copy(f)
    h.pontos = pts
    return h


def _laco(f) -> bool:
    """Estribo com os ganchos no eixo: os cantos dos dois ganchos são o mesmo ponto (o laço se fecha nele)."""
    if not f.ganchos_no_eixo:
        return False
    n = len(f.pontos)
    ini, fim = f.pontas_gancho
    return bool(ini and fim) and math.dist(f.pontos[ini], f.pontos[n - 1 - fim]) < 1e-9


def _offset_laco(f, g) -> None:
    """Estribo: os cantos do laço andam para dentro (bitola maior) ou para fora meia diferença de bitola, pela
    bissetriz (canto vivo do eixo), e as medidas externas dos lados ficam."""
    n = len(f.pontos)
    ini, fim = f.pontas_gancho if f.ganchos_no_eixo else (0, 0)
    laco = list(range(ini, n - fim)) if _laco(f) else list(range(n))
    if _laco(f):
        laco = laco[:-1]                                  # o último canto é o primeiro
    poli = [f.pontos[i] for i in laco]
    area = sum(poli[i][0] * poli[(i + 1) % len(poli)][1] - poli[(i + 1) % len(poli)][0] * poli[i][1]
               for i in range(len(poli))) / 2.0
    sinal = 1.0 if area > 0 else -1.0                     # anti-horário: dentro fica à esquerda
    delta = (g.bitola - f.bitola) / 2000.0 * _k(f)
    pts = [tuple(p) for p in g.pontos]
    m = len(poli)
    for j, i in enumerate(laco):
        a, b, c = poli[j - 1], poli[j], poli[(j + 1) % m]
        u1, u2 = _unit(a, b), _unit(b, c)
        n1 = (-u1[1] * sinal, u1[0] * sinal)
        n2 = (-u2[1] * sinal, u2[0] * sinal)
        den = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        if den < 1e-6:
            continue
        ox, oy = (n1[0] + n2[0]) * delta / den, (n1[1] + n2[1]) * delta / den
        pts[i] = (b[0] + ox, b[1] + oy)
        if _laco(f) and i == ini:
            pts[n - 1 - fim] = pts[i]
    g.pontos = pts


def _ajustar_declarado(f, g) -> None:
    """C declarado pela aplicação (P.6c4): acompanha a mudança do comprimento medido (mesma convenção do resto)."""
    if f.comprimento_cm is None:
        return
    if getattr(f, "esquematico", False):
        # croqui esquemático: as medidas dos trechos já são as externas (a dobra de 30 soma 30 ao C, 24/11/2026)
        antes = math.floor(sum(t.medida_cm for t in trechos(f)) + 0.5)
        depois = math.floor(sum(t.medida_cm for t in trechos(g)) + 0.5)
    else:
        antes = math.floor(br.comprimento(fd.barra_real(_sem_declarado(f))) * 100 + 0.5)
        depois = math.floor(br.comprimento(fd.barra_real(_sem_declarado(g))) * 100 + 0.5)
    g.comprimento_cm = int(f.comprimento_cm) + (depois - antes)


def _sem_declarado(f):
    h = copy.copy(f)
    h.comprimento_cm = None
    return h


# --- dobra nova pela ponta (pedido do Eng. Rodrigo, 22/11/2026) ---------------------------------------------------
# Na janela do ferro, o mouse perto de uma ponta mostra o trecho novo pontilhado; o clique acrescenta a dobra na direção
# escolhida e o engenheiro só digita o comprimento. A medida externa do trecho que já existia fica (o canto do eixo
# recua ø/2·tg(θ/2), a mesma convenção externa da D-139) e o trecho novo tem `medida_cm` pelas faces externas.
PONTAS = ("inicio", "fim")
PASSO_ANGULO = 45.0             # direções de 45 em 45 graus


def direcao_da_ponta(f, ponta: str) -> tuple[float, float]:
    """Direção (unitária) em que a barra sai pela ponta: a do último trecho no fim, a do primeiro ao contrário no
    início."""
    pts = f.pontos
    return _unit(pts[-2], pts[-1]) if ponta == "fim" else _unit(pts[1], pts[0])


def ponta_livre(f, ponta: str) -> bool:
    """A ponta aceita dobra nova: barra aberta, sem gancho do eixo nessa ponta."""
    if f.fechada or len(f.pontos) < 2 or f.tipo == "estribo":
        return False
    if f.ganchos_no_eixo and f.pontas_gancho[PONTAS.index(ponta)]:
        return False
    return True


def angulo_arredondado(graus: float, passo: float = PASSO_ANGULO) -> float:
    return (round(graus / passo) * passo) % 360.0


def com_dobra(f, ponta: str, angulo: float, medida_cm: float):
    """Cópia do ferro com um trecho novo na `ponta` ("inicio" ou "fim"), saindo na direção `angulo` (graus, de +x,
    anti-horário) com `medida_cm` pela face externa. ValueError com o motivo."""
    if ponta not in PONTAS:
        raise ValueError(f"ponta desconhecida ({ponta})")
    if not ponta_livre(f, ponta):
        raise ValueError("essa ponta tem gancho (ou o ferro é fechado): não recebe dobra nova")
    u = direcao_da_ponta(f, ponta)
    d = (math.cos(math.radians(angulo)), math.sin(math.radians(angulo)))
    teta = abs(math.atan2(u[0] * d[1] - u[1] * d[0], u[0] * d[0] + u[1] * d[1]))     # deflexão da dobra nova
    if teta < math.radians(1.0):
        raise ValueError("a dobra nova segue a direção da barra: estique a ponta pelo grip")
    if teta > math.radians(179.0):
        raise ValueError("a dobra nova volta sobre a barra")
    k = _k(f)
    e = f.bitola / 2000.0 * math.tan(teta / 2.0)             # m: ø/2·tg(θ/2) de cada lado da dobra (D-139)
    if getattr(f, "esquematico", False):
        e = 0.0          # croqui esquemático: o desenho já está nas medidas externas (como `trechos`), 24/11/2026
    pts = [tuple(p) for p in f.pontos]
    tip = pts[-1] if ponta == "fim" else pts[0]
    canto = (tip[0] - u[0] * e * k, tip[1] - u[1] * e * k)
    # o trecho que já existia não pode sumir: o eixo dele tem de ser maior que o recuo
    vizinho = pts[-2] if ponta == "fim" else pts[1]
    if math.dist(vizinho, tip) - e * k <= 1e-6:
        raise ValueError("o trecho da ponta é curto demais para a dobra")
    eixo = medida_cm / 100.0 - e
    if eixo <= 1e-4:
        raise ValueError("medida pequena demais para a dobra")
    novo = (canto[0] + d[0] * eixo * k, canto[1] + d[1] * eixo * k)
    if ponta == "fim":
        pts[-1] = canto
        pts.append(novo)
    else:
        pts[0] = canto
        pts.insert(0, novo)
    g = copy.deepcopy(f)
    g.pontos = pts
    if g.tipo == "reto":
        g.tipo = "generico"
    _ajustar_declarado(f, g)
    return g


def com_dobras(f, dobras):
    """Aplica em ordem as dobras [(ponta, ângulo, medida_cm), ...] (a janela as guarda e o comando as refaz)."""
    for ponta, angulo, medida in dobras or ():
        f = com_dobra(f, ponta, float(angulo), float(medida))
    return f
