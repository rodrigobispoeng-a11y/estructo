"""Detalhes das ligações parafusadas da estrutura metálica (MET.22d): o nó no pilar em planta, cortado acima das mesas, e os encontros de vigas,
de poste e de emenda em vista, com os parafusos e as chamadas. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    ESCALA_DA_LIGACAO,
    LIGACOES,
    N_PERFIL,
    _documento,
    _Folha,
)
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd

MESMO_ANGULO = 4.0               # graus: a viga chega do mesmo jeito
ALEM_DOS_PARAFUSOS = 260.0       # mm de viga mostrados depois da ligação


@dataclass(eq=False)
class Detalhe:
    numero: int
    nos: list = field(default_factory=list)
    chegadas: list = field(default_factory=list)          # [(ângulo ou lado, altura, perfil, parafusos)]


def eixos_do_no(n: mc.No) -> tuple[np.ndarray, np.ndarray]:
    """Direita e para cima da vista do nó."""
    if n.tipo == mc.NO_PILAR:
        x, y = n.apoio.R[:, 1].copy(), n.apoio.R[:, 2].copy()
        if np.cross(x, y)[2] < 0:
            x = -x
        return x, y
    if n.tipo == mc.NO_POSTE:
        s = n.vigas[0].R[:, 0]
    elif n.tipo == mc.EMENDA:
        s = np.cross(n.parafusos[0].d, mv.Z)                 # os parafusos deitados na vista
    else:
        s = n.apoio.R[:, 0]
    para = np.array([s[0], s[1], 0.0])
    para /= np.linalg.norm(para)
    return np.cross(mv.Z, para), mv.Z


def _saida(n: mc.No, v: mc.Peca) -> np.ndarray:
    """A direção da viga que chega, do nó para a ponta de lá."""
    perfis = [c for c in v.corpos if c.tipo == pd.PERFIL]
    c = min(perfis, key=lambda c: _afastado(c, n.ponto)) if len(perfis) > 1 else None        # a viga dobrada: o trecho junto do nó
    if c is not None and max(c.caixa[1] - c.caixa[0]) > 1000.0:
        ps = np.vstack(c.faces)
        d = np.linalg.svd(ps - ps.mean(0), full_matrices=False)[2][0].copy()
        d *= 1.0 if (ps.mean(0) - n.ponto) @ d > 0 else -1.0
    else:
        a, b = v.pontas
        d = (a if np.linalg.norm(a - n.ponto) > np.linalg.norm(b - n.ponto) else b) - n.ponto
    d[2] = 0.0
    return d / (np.linalg.norm(d) or 1.0)


def _afastado(c: vs.Corpo, p) -> float:
    return float(np.linalg.norm(np.maximum(np.maximum(c.caixa[0] - p, p - c.caixa[1]), 0.0)))


def _parafusos(bs) -> tuple:
    return tuple(sorted(Counter((b.nome, b.comprimento) for b in bs).items()))


def _chegadas(n: mc.No) -> list:
    x, y = eixos_do_no(n)
    saida = []
    for v in n.vigas:
        d = _saida(n, v)
        bs = n.dos(v)
        if n.tipo == mc.NO_PILAR:
            onde = math.degrees(math.atan2(float(d @ y), float(d @ x))) % 360.0
        else:
            onde = 0.0 if float(d @ x) >= 0 else 180.0
        saida.append((onde, round(v.topo - n.apoio.topo if n.tipo == mc.NA_VIGA else 0.0, -1), v.perfil, _parafusos(bs)))
    return saida


def _viradas(chegadas, pilar: bool) -> list:
    v = [chegadas, [((180.0 - a) % 360.0, *r) for a, *r in chegadas]]
    if pilar:
        v += [[((-a) % 360.0, *r) for a, *r in w] for w in list(v)]
    return v


def _cabe(menor, maior, folga: float) -> bool:
    """Todas as chegadas de um estão no outro."""
    livres = list(maior)
    for c in menor:
        i = next((k for k, d in enumerate(livres) if abs((c[0] - d[0] + 180.0) % 360.0 - 180.0) <= folga and c[2:] == d[2:]
                  and abs(c[1] - d[1]) <= 20.0), None)
        if i is None:
            return False
        livres.pop(i)
    return True


def detalhes(nos, primeiro: int = 1) -> list[Detalhe]:
    """Os nós de mesma forma num detalhe só; a viga que chega de um lado só vai no detalhe do encontro com os dois."""
    grupos: list[tuple] = []
    itens = sorted(((n, _chegadas(n)) for n in nos), key=lambda i: -len(i[1]))
    for n, c in itens:
        pilar = n.tipo == mc.NO_PILAR
        for tipo, perfil, forma, g in grupos:
            if tipo != n.tipo or perfil != n.apoio.perfil or pilar and len(forma) != len(c):
                continue
            if any(_cabe(w, forma, MESMO_ANGULO) for w in _viradas(c, pilar)):
                g.append(n)
                break
        else:
            grupos.append((n.tipo, n.apoio.perfil, c, [n]))
    ordem = {mc.NO_PILAR: 0, mc.NO_POSTE: 1, mc.NA_VIGA: 2, mc.EMENDA: 3}
    grupos.sort(key=lambda g: (ordem[g[0]], len(g[2]) if g[0] == mc.NO_PILAR else -len(g[2]), -len(g[3])))
    return [Detalhe(primeiro + k, g[3], g[2]) for k, g in enumerate(grupos)]


def desenhos(o, ds: list[Detalhe]) -> list:
    return [_detalhe(o, d, 300 + d.numero) for d in ds]


# --- o desenho --------------------------------------------------------------------------------------------------------------
def _detalhe(o, d: Detalhe, ordem: int):
    n = d.nos[0]
    f = _Folha(ESCALA_DA_LIGACAO)
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    {mc.NO_PILAR: _no_pilar}.get(n.tipo, _em_vista)(f, oc, n)
    x0, y0, x1, _y1 = f.caixa()
    mv.titulo(f, f"DETALHE {d.numero:02d}", ((x0 + x1) / 2 - 16.0 * f.mm, y0 - 5.0 * f.mm))
    return _documento(f, f"Detalhe {d.numero:02d}", LIGACOES, ordem)


def cortado(corpos, planos) -> list:
    """Os corpos aparados pelos planos, sem desenhar o corte."""
    saida = []
    for c in corpos:
        for p, q in planos:
            c = vs._fatia(c, np.asarray(p, float), np.asarray(q, float), False)[0]
            if c is None:
                break
        if c is not None:
            saida.append(c)
    return saida


def _quebra(f: _Folha, oc, a, b, sobra: float = 22.0) -> None:
    """A linha de interrupção, tracejada, um pouco para fora da peça."""
    a, b = np.array(a, float), np.array(b, float)
    if np.linalg.norm(b - a) < 1e-6:                 # a peça vista de ponta não tem o que interromper
        return
    e = (b - a) / np.linalg.norm(b - a) * sobra
    mv.reta_tracejada(f, N_PERFIL, tuple(a - e), tuple(b + e), mv.TRACO_CURTO)
    oc.reta(f.p(a - e), f.p(b + e))


def _linhas(f, oc, corpos, n, x, y, planos=(), ocultas=None) -> list:
    ls = mv.linhas(f, corpos, n.ponto, x, y, planos, ocultas)
    mv.desenhar(f, ls)
    for q in ls:
        if not q.oculta:
            oc.reta(f.p(q.a), f.p(q.b))
    _cobrir(f, oc, corpos, n, x, y)
    return ls


def _cobrir(f, oc, corpos, n, x, y, passo: float = 30.0) -> None:
    """O que as peças ocupam na vista, em quadrados: as chamadas ficam fora delas."""
    from shapely.geometry import Point, Polygon
    para, celas = np.cross(x, y), set()
    for c in corpos:
        for fa in c.faces:
            if abs(float(vs.normal(fa) @ para)) < 0.3:
                continue
            p = Polygon([((q - n.ponto) @ x, (q - n.ponto) @ y) for q in fa]).buffer(0)
            (x0, y0, x1, y1) = p.bounds if not p.is_empty else (0, 0, -1, -1)
            if x1 - x0 > 3000 or y1 - y0 > 3000:
                continue
            for i in range(math.floor(x0 / passo), math.ceil(x1 / passo) + 1):
                for j in range(math.floor(y0 / passo), math.ceil(y1 / passo) + 1):
                    if (i, j) not in celas and p.contains(Point(i * passo, j * passo)):
                        celas.add((i, j))
    for i, j in celas:
        a, b = f.p(((i - 0.4) * passo, (j - 0.4) * passo)), f.p(((i + 0.4) * passo, (j + 0.4) * passo))
        oc.caixa(*a, *b)


def _parafusos_da_vista(f, n, bs, x, y) -> None:
    vistos = set()
    for b in bs:
        p = b.p - n.ponto
        q = b.p + b.d * b.mm - n.ponto
        k = tuple(round(float(v) / 4) for v in (p @ x, p @ y, q @ x, q @ y))
        if k not in vistos:
            vistos.add(k)
            mv.parafuso(f, b, n.ponto, x, y)


def _textos(bs) -> list:
    c = Counter((b.nome, b.comprimento) for b in bs)
    return [t for (nome, comp), q in sorted(c.items()) for t in (f"{q:02d}x PARAFUSOS", f"ø{mc.em_polegadas(nome)}x{mc.em_polegadas(comp)}")]


def _no_pilar(f: _Folha, oc, n: mc.No) -> None:
    x, y = eixos_do_no(n)
    ds = [_saida(n, v) for v in n.vigas]
    if sum(float(d @ y) for d in ds) < -0.5 or abs(sum(float(d @ y) for d in ds)) <= 0.5 and sum(float(d @ x) for d in ds) < 0:
        x, y = -x, -y                                       # a viga sem par para cima
    topo = max(v.topo for v in n.vigas) + 1.0
    fundo = min(v.fundo for v in n.vigas) - 60.0
    eixo = n.apoio.ponto(0.0)[:2]
    # a tampa do pilar esconderia o nó
    corpos = cortado([c for c in n.apoio.corpos if c.caixa[1][2] > fundo and not (c.tipo == pd.CHAPA and np.ptp(c.caixa, 0)[2] < 60 and
                                                                                c.caixa[0][2] > topo - 80 and (c.caixa[0][:2] < eixo).all() and
                                                                                (c.caixa[1][:2] > eixo).all())], [((0, 0, fundo), mv.Z)])
    fim = []
    for v, d in zip(n.vigas, ds):
        bs = n.dos(v)
        alcance = max(float(np.dot(p - n.ponto, d)) for b in bs for p in (b.p, b.p + b.d * b.mm)) + ALEM_DOS_PARAFUSOS
        q = n.ponto + d * alcance
        corpos += cortado(v.corpos, [(q, -d)])
        fim.append((alcance, d, v, bs))
    _linhas(f, oc, corpos, n, x, y, [((0, 0, topo), (0, 0, -1.0))],
            ocultas=lambda c: c.tipo == pd.PERFIL and c.dono is not n.apoio)
    _parafusos_da_vista(f, n, n.parafusos, x, y)
    centro = np.zeros(2)
    chamadas = []
    for alcance, d, v, bs in fim:
        e = np.array([d @ x, d @ y])
        g = np.array([-e[1], e[0]])
        w = _meia_largura(v)
        m = centro + e * alcance
        _quebra(f, oc, m - g * w, m + g * w)
        # a marca de um lado, os parafusos do outro: por fora do nó
        lado = 1.0 if g[1] < -0.2 or abs(g[1]) <= 0.2 and g[0] < 0 else -1.0
        chamadas.append((["VIGA"], centro + e * (alcance - 0.45 * ALEM_DOS_PARAFUSOS) + g * lado * w, g * lado))
        b = max(bs, key=lambda b: float(((b.p - n.ponto) @ x) * -g[0] * lado + ((b.p - n.ponto) @ y) * -g[1] * lado))
        q = b.p - n.ponto
        chamadas.append((_textos(bs), np.array([q @ x, q @ y]) - g * lado * 0.8 * b.ø - 0 * e, -g * lado))
    cs = [np.array([(q - n.ponto) @ x, (q - n.ponto) @ y]) for c in n.apoio.corpos if c.tipo == pd.PERFIL for fa in c.faces for q in fa]
    baixo = min(cs, key=lambda q: (round(q[1]), abs(q[0])))
    livres = [d for d in ds if float(d @ y) < -0.7]
    if not livres:
        chamadas.append((["PILAR"], np.array([0.0, baixo[1]]), np.array([-0.35, -0.93])))
    else:
        canto = max(cs, key=lambda q: q[0] + 0.2 * q[1])
        chamadas.append((["PILAR"], canto, np.array([0.8, 0.6 if canto[1] > 0 else -0.6])))
    _chamar(f, oc, chamadas)


def _chamar(f, oc, chamadas) -> None:
    for textos, alvo, para in chamadas:
        mv.chamada_livre(f, oc, textos, f.p(alvo), nivel=mv.N_MARCA, preferir=(float(para[0]) * 1.4, float(para[1]) * 1.4),
                         distancias=(6.0, 9.0, 12.0, 16.0, 20.0, 25.0))


def _meia_largura(v: mc.Peca) -> float:
    ps = [v.local(q) for c in v.corpos[:1] for fa in c.faces for q in fa]
    return max(abs(p[1]) for p in ps)


def _em_vista(f: _Folha, oc, n: mc.No) -> None:
    """Viga em viga, poste sob a viga e emenda: olhando ao longo da que apoia (ou de lado, na emenda)."""
    x, y = eixos_do_no(n)
    para = np.cross(x, y)
    bs = n.parafusos
    m = np.array([[(p - n.ponto) @ x, (p - n.ponto) @ y, (p - n.ponto) @ para] for b in bs for p in (b.p, b.p + b.d * b.mm)])
    corpos, quebras, chamadas = [], [], []
    passa = n.vigas[0] if n.tipo == mc.NO_POSTE else n.apoio if n.tipo == mc.NA_VIGA else None
    perto = float(m[:, 2].max()) + 45.0
    longe = float(m[:, 2].min()) - 400.0
    if n.tipo == mc.NO_POSTE:
        p = n.apoio
        z = float(m[:, 1].min()) - 230.0
        corpos += cortado(p.corpos, [((0, 0, n.ponto[2] + z), mv.Z)])
        xs = [(q - n.ponto) @ x for c in p.corpos[:1] for fa in c.faces for q in fa]
        quebras.append(((min(xs), z), (max(xs), z)))
        chamadas.append((["PILAR"], np.array([max(xs), z + 0.55 * 230.0]), np.array([1.0, 0.2])))
    chegam = [n.apoio, *n.vigas] if n.tipo == mc.EMENDA else n.vigas if n.tipo == mc.NA_VIGA else []
    for v in chegam:
        d = _saida(n, v)
        s = 1.0 if float(d @ x) >= 0 else -1.0
        meus = m if n.tipo == mc.EMENDA else np.array([[(p - n.ponto) @ x] for b in n.dos(v) for p in (b.p, b.p + b.d * b.mm)])
        alcance = max(s * meus[:, 0]) + (ALEM_DOS_PARAFUSOS if n.tipo == mc.EMENDA else 220.0)
        corpos += cortado(v.corpos, [(n.ponto + s * alcance * x, -s * x)])
        zs = [(q - n.ponto) @ y for c in v.corpos[:1] for fa in c.faces for q in fa]
        if alcance > _fim(n, v, s, x) - 5.0:
            alcance = _fim(n, v, s, x)                      # a peça acaba antes
        else:
            quebras.append(((s * alcance, min(zs)), (s * alcance, max(zs))))
        chamadas.append((["VIGA"], np.array([s * (alcance - 95.0), max(zs)]), np.array([-0.3 * s, 1.0])))
    if passa is not None:
        corte = [(n.ponto + perto * para, -para), (n.ponto + longe * para, para)]
        corpos += [c for c in passa.corpos if _alcanca(c, corte)]
        zs = [(q - n.ponto) @ y for c in passa.corpos[:1] for fa in c.faces for q in fa]
        chamadas.append((["VIGA"], np.array([0.0 if n.tipo == mc.NA_VIGA else _eixo_x(passa, n, x), max(zs)]), np.array([-0.3, 1.0])))
    else:
        corte = []
    # a chapa que os parafusos de frente prendem fica por trás da alma: tracejada
    de_frente = n.tipo == mc.NA_VIGA and any(abs(float(b.d @ para)) > 0.7 for b in bs)
    _linhas(f, oc, corpos, n, x, y, corte, ocultas=lambda c: c.tipo == pd.CHAPA and de_frente)
    _parafusos_da_vista(f, n, bs, x, y)
    for a, b in quebras:
        _quebra(f, oc, a, b)
    if n.tipo in (mc.NA_VIGA, mc.EMENDA):
        for v in n.vigas:
            seus = n.dos(v)
            s = 1.0 if float(_saida(n, v) @ x) >= 0 else -1.0
            b = min(seus, key=lambda b: (round(float((b.p - n.ponto) @ y)), -s * float((b.p - n.ponto) @ x)))
            q = b.p + (b.d * mv.pega(b) / 2 if abs(float(b.d @ para)) > 0.7 else 0) - n.ponto
            chamadas.append((_textos(seus), np.array([q @ x, q @ y - 0.7 * b.ø]), np.array([0.45 * s, -1.0])))
    else:
        b = min(bs, key=lambda b: float((b.p - n.ponto) @ y))
        q = b.p - n.ponto
        s = -1.0 if float(b.d @ x) > 0 else 1.0
        chamadas.append((_textos(bs), np.array([q @ x + s * 0.6 * b.ø, q @ y]), np.array([s, -0.6])))
    _chamar(f, oc, chamadas)


def _fim(n: mc.No, v: mc.Peca, s: float, x) -> float:
    """Até onde o perfil vai para o lado dele."""
    return max(s * float((q - n.ponto) @ x) for c in v.corpos if c.tipo == pd.PERFIL for fa in c.faces for q in fa)


def _eixo_x(p: mc.Peca, n: mc.No, x) -> float:
    s = p.local(n.ponto)[0]
    return float((p.ponto(s) - n.ponto) @ x)


def _alcanca(c: vs.Corpo, planos) -> bool:
    lo, hi = c.caixa
    meio, meia = (lo + hi) / 2, (hi - lo) / 2
    return all(float((meio - p) @ q) > -float(np.abs(q) @ meia) for p, q in planos)
