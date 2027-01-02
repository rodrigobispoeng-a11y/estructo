"""O que a folha da tesoura traz além da elevação (MET.37): o perfil escrito em cada barra, a inclinação das barras, as distâncias desde a
ponta, o banzo superior visto de cima com os eixos das terças e os cortes. Sem Qt.

A forma é a das treliças do projeto de exemplo do escritório; a inclinação com a distância entre pontos de trabalho vem do manual «Desenho de
Estruturas Metálicas» (CBS SENAI, 1979, parte 1, páginas 180 e 297).
"""
from __future__ import annotations

import math
from itertools import pairwise

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import N_CHAPA, N_CORTE, N_COTA, N_EIXO, N_MARCA, N_QUADRO, N_SUBTITULO, SUBTITULO_MM, TRACO_PONTO, _Folha, _largura, _mm, _tracejar, _unicos, letra
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

ESCALAS_DO_CORTE, CORTE_MM = (10, 15, 20, 25, 30, 40, 50, 75, 100), 125.0        # 1:10 (Eng. Rodrigo, 01/01/2027) ou, na treliça alta, a maior em que cabe
PERTO_DO_BANZO = 0.6             # m: a terça está sobre o banzo superior
MESMO_LUGAR = 5.0                # mm: terças no mesmo lugar em duas tesouras iguais
Z = np.array([0.0, 0.0, 1.0])


# --- na elevação ------------------------------------------------------------------------------------------------------
def _caixas_do_texto(f: _Folha, centro, angulo: float, largura: float, altura: float) -> list[tuple]:
    """O texto inclinado em pedaços curtos, para o lugar livre se medir na inclinação dele."""
    n = max(1, math.ceil(largura / (0.5 * altura)))
    passo, c, s = largura / n, abs(math.cos(angulo)), abs(math.sin(angulo))
    w, h = (passo * c + altura * s) / 2, (passo * s + altura * c) / 2
    return [(centro[0] + d * math.cos(angulo) - w, centro[1] + d * math.sin(angulo) - h, centro[0] + d * math.cos(angulo) + w, centro[1] + d * math.sin(angulo) + h)
            for k in range(n) for d in [(k + 0.5) * passo - largura / 2]]


def perfil_na_barra(f: _Folha, oc: mv.Ocupado, a, b, meia: float, perfil: str, fora: float) -> bool:
    """O perfil ao longo da barra, no lado `fora` (+1 ou −1 da normal) se houver lugar, senão no outro. Falso: não coube, fica só no quadro."""
    n = math.dist(a, b)
    w, h = _largura(perfil, sd.TEXTO_MM) * f.mm, sd.TEXTO_MM * f.mm
    if w > 0.85 * n:
        return False
    d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    ang = math.atan2(d[1], d[0])
    if ang > math.pi / 2 + 1e-6 or ang <= -math.pi / 2 + 1e-6:
        ang -= math.copysign(math.pi, ang)
    afasta = meia + 1.1 * f.mm + h / 2
    for lado in (fora, -fora):
        for k in (0.5, 0.4, 0.6, 0.3, 0.7, 0.22, 0.78):
            if min(k, 1 - k) * n < w / 2:
                continue
            centro = (a[0] + k * n * d[0] - lado * afasta * d[1], a[1] + k * n * d[1] + lado * afasta * d[0])
            caixas = _caixas_do_texto(f, centro, ang, w, h)
            if all(oc.peso(c) == 0.0 for c in caixas):
                f.texto(N_MARCA, perfil, centro, angulo=ang)
                for c in caixas:
                    oc.caixa(*c)
                return True
    return False


def trecho_do_arco(linha) -> tuple:
    """(ponta, ponta, quanto o arco sobe dela, m) da corda de um trecho do banzo curvo, entre um oitavo e três oitavos dele."""
    n = len(linha) - 1
    i, j = n // 8, max(n // 8 + 1, 3 * n // 8)
    a, b = linha[i], linha[j]
    c = math.dist(a, b)
    return a, b, max(abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / c for q in linha[i:j + 1])


def inclinacao(f: _Folha, oc: mv.Ocupado, a, b, meia: float, banzo: bool = False) -> bool:
    """O triângulo da inclinação junto da barra, semelhante ao de verdade: os catetos e, na hipotenusa, a distância entre os pontos de trabalho
    (mm); no banzo, 1000 na horizontal, o que sobe nela e a porcentagem. Falso: não há lugar livre."""
    if b[0] < a[0]:
        a, b = b, a
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    if dx < 0.05 or abs(dy) < 0.01:
        return False
    sobe = 1000 * abs(dy) / dx
    textos = ["1000", _mm(sobe), _mm(sobe / 10) + " %"] if banzo else [f"{1000 * v:.0f}" for v in (dx, abs(dy), n)]
    h = sd.TEXTO_MM * f.mm
    larguras = [_largura(q, sd.TEXTO_MM) * f.mm for q in textos]
    k = max(12.0 * f.mm / n, (larguras[0] + 1.0 * f.mm) / dx, (larguras[2] + 1.0 * f.mm) / n)
    if k > 0.6:
        return False
    u, v, normal, ang, folga = k * dx, k * dy, (-dy / n, dx / n), math.atan2(dy, dx), 0.7 * f.mm + h / 2
    for lado in ((1.0, -1.0) if banzo else (-1.0, 1.0)):     # a do banzo por cima da treliça; a da alma embaixo da barra, se couber
        for longe in (3.5, 5.0, 6.5, 8.0, 10.0, 12.0)[:6 if banzo else 4]:       # a da alma não sai do painel dela
            for m in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74):
                q = lado * (meia + longe * f.mm)
                cx, cy = a[0] + m * dx + q * normal[0], a[1] + m * dy + q * normal[1]
                p0, p1 = (cx - u / 2, cy - v / 2), (cx + u / 2, cy + v / 2)
                for reto in ((p1[0], p0[1]), (p0[0], p1[1])):
                    hx, hy = (1.0 if reto[0] > cx else -1.0), (1.0 if reto[1] > cy else -1.0)
                    s = -1.0 if (reto[0] - cx) * normal[0] + (reto[1] - cy) * normal[1] > 0 else 1.0
                    nomes = [(textos[0], (cx, reto[1] + hy * folga), 0.0, larguras[0]),
                             (textos[1], (reto[0] + hx * (0.8 * f.mm + larguras[1] / 2), cy), 0.0, larguras[1]),
                             (textos[2], (cx + s * folga * normal[0], cy + s * folga * normal[1]), ang, larguras[2])]
                    caixas = [(min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1]))]
                    for _q, c, g, w in nomes:
                        caixas += _caixas_do_texto(f, c, g, w, h)
                    if any(oc.peso(c) for c in caixas):
                        continue
                    f.prim(N_COTA, "Polilinha", [p0, p1, reto], fechada=True)
                    for texto, c, g, _w in nomes:
                        f.texto(N_COTA, texto, c, angulo=g)
                    for c in caixas:
                        oc.caixa(*c)
                    return True
    return False


# --- os corpos nos eixos da treliça -------------------------------------------------------------------------------------
class Solida:
    """A treliça em mm nos eixos dela: s ao longo do vão, u para o lado e v para cima."""

    def __init__(self, x, d, ref: float, z0: float) -> None:
        self.d = np.array([d[0], d[1], 0.0])
        self.n = np.cross(Z, self.d)
        self.R = np.array([self.d, self.n, Z])
        p = x.barras[0][1].inicio
        lado = p[0] * self.n[0] + p[1] * self.n[1]
        self.T = -np.array([1000 * ref, 1000 * lado, 1000 * z0])
        self.barras = []                                     # [(barra, corpo)]
        for _k, barra in x.barras:
            for cj in x.cortadas.get(barra.id, ()):
                o, es, eu, ev = (np.array(q, float) for q in cj.origem)
                c = mc.corpo_do_perfil(cj).movido(np.column_stack([es, eu, ev]), o)
                self.barras.append((barra, c.movido(self.R, self.T)))
        self.chapas = [vs.corpo([np.asarray(q, float) @ self.R.T + self.T for q in c.faces], pd.CHAPA, dono=c) for c in x.chapas]

    def dos(self, *funcoes) -> list:
        return [c for b, c in self.barras if b.funcao in funcoes]


def _das_tercas(edificio, x, d, topo) -> list[float]:
    """Onde as terças cruzam a tesoura (m, desde a ponta). `topo(s)`: a altura do eixo do banzo superior."""
    n = (-d[1], d[0])
    o = x.barras[0][1].inicio
    lado = o[0] * n[0] + o[1] * n[1]
    ref = min(p[0] * d[0] + p[1] * d[1] for _k, b in x.barras for p in (b.inicio, b.fim))
    saida = []
    for t in edificio.barras_metalicas:
        if t.funcao != "Terça":
            continue
        a, b = (p[0] * n[0] + p[1] * n[1] - lado for p in (t.inicio, t.fim))
        if min(a, b) > 0.05 or max(a, b) < -0.05 or abs(a - b) < 0.05:
            continue
        k = min(1.0, max(0.0, a / (a - b)))
        q = [i + k * (j - i) for i, j in zip(t.inicio, t.fim)]
        s = q[0] * d[0] + q[1] * d[1] - ref
        z = topo(s)
        if z is not None and abs(q[2] - z) < PERTO_DO_BANZO:
            saida.append(1000 * s)
    return _unicos(saida, MESMO_LUGAR)


def _topo_de(x, d):
    ref = min(p[0] * d[0] + p[1] * d[1] for _k, b in x.barras for p in (b.inicio, b.fim))
    banzos = [sorted((p[0] * d[0] + p[1] * d[1] - ref, p[2]) for p in par)
              for _k, b in x.barras if b.funcao == "Banzo" for par in pairwise(bm.linha(b) if b.flecha else (b.inicio, b.fim))]

    def topo(s: float):
        for (s0, z0), (s1, z1) in banzos:
            if s0 - 0.05 <= s <= s1 + 0.05 and s1 - s0 > 1e-6:
                return z0 + (z1 - z0) * (s - s0) / (s1 - s0)
        return None
    return topo


def tercas(edificio, pecas, x, d, L: float) -> list[float] | None:
    """mm desde a ponta da tesoura desenhada; None: as tesouras desta marca não recebem as terças nos mesmos lugares."""
    minhas = _das_tercas(edificio, x, d, _topo_de(x, d))
    for y in pecas:
        a, b = max(((p, q) for _k, c in y.barras for p in (c.inicio, c.fim) for _j, e in y.barras for q in (e.inicio, e.fim)), key=lambda c: math.dist(c[0][:2], c[1][:2]))
        n = math.dist(a[:2], b[:2])
        dy = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        dela = _das_tercas(edificio, y, dy, _topo_de(y, dy))
        if not any(len(q) == len(minhas) and all(abs(i - j) <= MESMO_LUGAR for i, j in zip(q, minhas)) for q in (dela, sorted(1000 * L - v for v in dela))):
            return None
    return minhas


# --- as vistas ----------------------------------------------------------------------------------------------------------
def de_cima(f: _Folha, g: Solida, y: float, eixos: list[float], L: float) -> float:
    """O banzo superior visto de cima, com o topo em y (m da folha) e `L` (mm) de ponta a ponta; a alma e o banzo inferior não aparecem. Devolve o fundo."""
    direita, cima = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
    banzos = g.dos("Banzo")
    ls = mv.sem_coladas(vs.vista([*banzos, *g.chapas], direita, cima, (), max(0.5, mv.QUADRO_MM * f.escala), ocultas=lambda c: c.tipo == pd.PERFIL), mv.JUNTO_MM * f.escala)
    if not ls:
        return y
    t = f.t
    q = np.array([p for c in banzos for p in mj._projetado(c, direita, cima)])
    (s0, u0), (_s1, u1) = q.min(0), q.max(0)
    alto = max(w for z in ls for _s, w in (z.a, z.b))        # com as chapas, que passam do banzo
    f.texto(N_SUBTITULO, "BANZO SUPERIOR, VISTA DE CIMA" + (", E EIXOS DAS TERÇAS" if eixos else ""), (0.0, y - 1.2 * t), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    f.em(0.0, y - (7.5 if eixos else 4.0) * t - alto / 1000)
    mv.desenhar(f, ls)
    if eixos:                                                # os eixos das terças, com a corrente em cima
        for s in eixos:
            a, b = f.p((s, u0)), f.p((s, u1))
            _tracejar(f, N_EIXO, (a[0], a[1] - 0.8 * t), (b[0], b[1] + 0.8 * t), TRACO_PONTO)
        pontas = [v for v, e in ((0.0, eixos[0]), (L, eixos[-1])) if abs(v - e) > 25.0]
        f.cadeia([*pontas, *eixos], lambda s: (s, alto), (0.0, 1.0), 1.2)
    f.medida((s0, u0), (s0, u1), (-1.0, 0.0), 2.0)
    fundo = f.p((0, u0))[1]
    f.em(0.0, 0.0)
    return fundo


def planos_dos_cortes(g: Solida) -> list[tuple[str, float, float, object, object]]:
    """[(letra, plano, até onde se vê, montante, id)] em mm: um por perfil de montante, ao lado dele, a partir da ponta esquerda."""
    vistos, saida = set(), []
    for barra, c in sorted(((b, c) for b, c in g.barras if b.funcao == "Montante"), key=lambda i: float(i[1].caixa[0][0])):
        if barra.perfil in vistos:
            continue
        vistos.add(barra.perfil)
        s0, s1 = float(c.caixa[0][0]), float(c.caixa[1][0])
        meio = (s0 + s1) / 2
        banzos = g.dos("Banzo", "Banzo inferior")
        fim = max(float(b.caixa[1][0]) for b in banzos)
        # quem olha fica do lado de dentro da treliça
        plano, fundo = (s1 + 25.0, s0 - 5.0) if meio < fim / 2 or s1 < fim - 100.0 else (s0 - 25.0, s1 + 5.0)
        saida.append((letra(len(saida)), plano, fundo, c, barra))
    return saida


def marcas_dos_cortes(f: _Folha, oc: mv.Ocupado, planos, contornos) -> None:
    """O traço, a seta para onde se olha e a letra, acima e abaixo da elevação (`contornos`: os das peças dela)."""
    pontos = [p for q in contornos for p in q]
    baixo = min(q[1] for q in pontos)
    lados = [r for q in contornos for r in zip(q, (*q[1:], q[0]))]
    for nome, plano, fundo, *_r in planos:
        x, sentido = plano / 1000, 1.0 if fundo > plano else -1.0
        alto = max((a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in lados if min(a[0], b[0]) <= x <= max(a[0], b[0]) and abs(b[0] - a[0]) > 1e-9),
                   default=max(q[1] for q in pontos))
        for w, fora in ((baixo, -1.0), (alto, 1.0)):
            w += fora * 0.8 * f.mm
            a, h = 4.5 * f.mm * sentido, w + fora * 3.0 * f.mm
            f.prim(N_CORTE, "Linha", [(x, w), (x, h)])
            mv.seta_cheia(f, N_CORTE, (x, h), (x + a, h), 1.8)
            f.texto(N_CORTE, nome, (x + a / 2, h + fora * 2.2 * f.mm), altura_mm=sd.LETRA_CORTE_MM)
            ys = sorted((w, h + fora * 3.8 * f.mm))
            oc.caixa(min(x, x + a) - 0.4 * f.mm, ys[0], max(x, x + a) + 0.4 * f.mm, ys[1])


def cortes(f: _Folha, o, g: Solida, planos, x0: float, y: float) -> None:
    """Os cortes lado a lado e na mesma escala, a do mais alto, com o canto de cima à esquerda dado: os banzos cortados, o montante e as chapas de
    trás dele, com as medidas."""
    mm, u_, v_ = f.mm, np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])
    vistas = []
    for nome, plano, fundo, montante, _barra in planos:
        sentido = 1.0 if fundo > plano else -1.0
        para = np.array([-sentido, 0.0, 0.0])                # do que se vê para o observador
        direita = np.cross(v_, para)
        banzos = g.dos("Banzo", "Banzo inferior")
        lim = sorted((plano, fundo))
        chapas = [c for c in g.chapas if float(c.caixa[1][0]) > lim[0] and float(c.caixa[0][0]) < lim[1]]
        corte = [(np.array([plano, 0.0, 0.0]), -para), (np.array([fundo, 0.0, 0.0]), para)]
        ls = vs.vista([*banzos, montante, *chapas], direita, v_, corte, 1.0)
        if not ls:
            continue
        us, ws = zip(*(q for z in ls for q in (z.a, z.b)))
        vistas.append((nome, para, direita, banzos, chapas, corte, ls, (min(us), min(ws), max(us), max(ws))))
    alto = max((v[-1][3] - v[-1][1] for v in vistas), default=0.0)
    esc = next((e for e in ESCALAS_DO_CORTE if alto / e <= CORTE_MM), ESCALAS_DO_CORTE[-1])
    k = f.escala / esc
    for nome, para, direita, banzos, chapas, corte, ls, caixa in vistas:
        ls = mv.sem_coladas(ls, mv.JUNTO_MM * esc)
        f.texto(N_SUBTITULO, f"CORTE {nome}-{nome}", (x0, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
        f.texto(N_QUADRO, f"ESCALA 1:{esc}", (x0, y - 4.0 * mm), alinhar="esquerda")
        oy = y - 20.0 * mm
        f.em(x0 + 19.0 * mm - caixa[0] * k / 1000, oy - caixa[3] * k / 1000, k)
        mv.desenhar(f, ls)
        cortados = []
        for c in banzos:
            _resto, segs = vs._fatia(c, corte[0][0], -para, False)
            for face, vazios in vs.secoes_cortadas(segs, -para) if len(segs) else ():
                anel, *dentro = [[(float(q @ direita), float(q @ v_)) for q in r] for r in (face, *vazios)]
                mj.hachurar(f, c, anel, dentro)
                cortados.append(anel)
        oc = mv.Ocupado()
        for z in ls:
            oc.reta(f.p(z.a), f.p(z.b))
        for u in (caixa[0], caixa[2]):                       # as linhas de chamada da largura, que se cota em cima
            oc.reta(f.p((u, caixa[3])), (f.p((u, 0))[0], f.p((0, caixa[3]))[1] + 6.0 * mm))
        for c in chapas:
            if dela := [q for z in ls if z.corpo.dono is c.dono and z.corpo.tipo == pd.CHAPA for q in (z.a, z.b)]:
                ponta = max(dela, key=lambda q: q[0])
                mv.chamada_livre(f, oc, [o.f.chapas[c.dono.chapa]], f.p(ponta), nivel=N_CHAPA)
        X, Y = (lambda u: f.p((u, 0))[0]), (lambda w: f.p((0, w))[1])
        xs = _unicos([caixa[0], *(v for q in cortados[:1] for v in (min(p[0] for p in q), max(p[0] for p in q))), caixa[2]])
        mv.corrente(f, [X(v) for v in xs], Y(caixa[3]) + 6.0 * mm, pes={X(v): Y(caixa[3]) for v in xs}, medidas={X(v): v for v in xs})
        ys = sorted((min(p[1] for p in q), max(p[1] for p in q)) for q in cortados)
        if len(ys) == 2:                                     # como no projeto de exemplo: o vão entre os banzos e, por fora, o total
            for k_, (v0, v1) in enumerate(((ys[0][1], ys[1][0]), (ys[0][0], ys[1][1])), 1):
                mv.corrente(f, [Y(v0), Y(v1)], X(caixa[0]) - 6.5 * k_ * mm, em_pe=True, pes={Y(v): X(caixa[0]) for v in (v0, v1)}, medidas={Y(v0): v0, Y(v1): v1})
        x0 = X(caixa[2]) + 16.0 * mm
        f.em(0.0, 0.0)


def presilhas(x, plano) -> dict[int, tuple]:
    """MET.37g: id() da chapa → (barra, lugar no desenho, mm até a vizinha na mesma barra ou 0) das chapinhas soldadas entre as duas cantoneiras de costas: as que ficam longe dos
    nós, no eixo da barra, e pouco passam das bordas dela."""
    saida = {}
    for _k, b in x.barras:
        p = pf.perfil(b.perfil)
        if p.forma != "2L":
            continue
        a, z = np.array(plano(b.inicio)), np.array(plano(b.fim))
        total = float(np.linalg.norm(z - a))
        if total < 0.05:
            continue
        d = (z - a) / total
        dela = []
        for c in x.chapas:
            q = np.array([plano([v / 1000 for v in p_]) for fa in c.faces for p_ in fa]) - a
            s, w = q @ d, q @ np.array([-d[1], d[0]])
            if 0 < s.min() and s.max() < total and np.ptp(s) < 0.101 and np.abs(w).max() < p.h / 1000 + 0.02 and np.ptp(w) < p.h / 1000 + 0.05:
                dela.append((float((s.min() + s.max()) / 2), c))
        dela.sort(key=lambda i: i[0])
        vao = round(1000 * (dela[1][0] - dela[0][0])) if len(dela) > 1 else 0
        for s, c in dela:
            saida[id(c)] = (b, tuple(map(float, a + s * d)), vao)
    return saida
