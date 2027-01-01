"""Os perfis que formam um conjunto soldado, cada um como sai do corte (AS.2y): os da tesoura, da mão francesa, da viga com cantoneiras. Sem Qt.

A folha do conjunto mostra onde cada perfil vai e a marca dele; aqui cada marca ganha o próprio desenho, com o comprimento, as pontas e os furos.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aplicacoes.metalica_folha import _mm, _unicos
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd

PRIMEIRO = 400                   # a ordem nas folhas: depois dos conjuntos
TRECHO_MM = 900.0                # o perfil deste comprimento para cima leva a inclinação na elevação da tesoura
DEITADO = 0.9999
NOS_CONJUNTOS = "NOS CONJUNTOS: "
CORTE_MM = 2.0                   # o esquadro que não se cota


def _eixos(faces) -> np.ndarray:
    """Nas linhas, s ao longo do perfil, u na normal da maior face dele (a alma do U e do W, a aba da cantoneira) e v."""
    s = px.eixo_do_perfil(faces)
    s = s * (1.0 if s[int(np.argmax(np.abs(s)))] > 0 else -1.0)
    lados: list[list] = []                                   # [normal, área]
    for f in faces:
        n = px._normal(f)
        a = float(np.linalg.norm(n))
        if a < 1.0 or abs(float(n @ s)) > 0.01 * a:
            continue
        junto = next((x for x in lados if abs(float(x[0] @ n)) > 0.999 * a), None)
        if junto is None:
            lados.append([n / a, a])
        else:
            junto[1] = max(junto[1], a)
    u = max(lados, key=lambda x: round(x[1]))[0] if lados else np.cross(s, [0.0, 0.0, 1.0] if abs(s[2]) < 0.9 else [0.0, 1.0, 0.0])
    u = u - (u @ s) * s
    u /= np.linalg.norm(u)
    return np.array([s, u, np.cross(s, u)])


def _no_eixo(parte: pd.ParteDetalhada) -> pd.ParteDetalhada:
    """A parte nos eixos dela, a começar do zero."""
    faces = [np.asarray(f, float) for f in parte.faces]
    R = _eixos(faces)
    todos = np.vstack(faces) @ R.T
    o = (todos.min(0) + todos.max(0)) / 2
    o[0] = todos[:, 0].min()

    def leva(q) -> list:
        return [tuple(p) for p in np.asarray(q, float) @ R.T - o]
    return replace(parte, faces=[leva(f) for f in faces], vazios=[(k, leva(q)) for k, q in parte.vazios], rasgos=[],
                   furos=[(*(R @ np.array(f[:3], float) - o), *(R @ np.array(f[3:6], float)), *f[6:]) for f in parte.furos])


IGUAL = 3.0                      # mm: a folga do corte na solda; o lugar do furo não passa de 1
MEIAS_VOLTAS = ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))


def _nuvem(parte: pd.ParteDetalhada) -> tuple[np.ndarray, np.ndarray]:
    """(os cantos, os centros dos furos), em volta do meio da caixa."""
    q = np.vstack([np.asarray(f, float) for f in parte.faces])
    meio = (q.min(0) + q.max(0)) / 2
    return q - meio, np.array([f[:3] for f in parte.furos], float).reshape(-1, 3) - meio


def _como(a, b) -> int:
    """1: `b` é a peça `a`, de outra ponta ou virada; 2: é a espelhada dela; 0: é outra."""
    for espelho in (1, -1):
        for de_lado in (False, True):                        # a cantoneira de abas iguais pode ter entrado com a outra aba na frente
            for giro in MEIAS_VOLTAS:
                x, y = ((q * (1, espelho, 1))[:, [0, 2, 1]] * (1, -1, 1) if de_lado else q * (1, espelho, 1) for q in b)
                if _perto(a[0], x * giro, IGUAL) and _perto(a[1], y * giro, 1.0):
                    return 1 if espelho == 1 else 2
    return 0


def _perto(a, b, folga: float) -> bool:
    from scipy.spatial import cKDTree
    if not len(a) or not len(b):
        return len(a) == len(b)
    return bool(cKDTree(a).query(b)[0].max() < folga and cKDTree(b).query(a)[0].max() < folga)


def marcas(o) -> list[fb.Marca]:
    """Uma por marca de perfil dos conjuntos de mais de um perfil, com quantas há na obra, onde vão e quantas são espelhadas."""
    grupos: dict[str, list] = {}                             # {marca: [[geometria, direitas, espelhadas, Counter dos conjuntos, peça, nuvem]]}
    for m in o.f.marcas:
        g = getattr(m.peca, "geometria", None)
        if g is None or not g.peca.partes or g.peca.partes[0].tipo != pd.PERFIL or len(g.perfis) < 2 or g.curva is not None:
            continue
        for parte, _perfil in g.perfis:
            x = _no_eixo(parte)
            nuvem = _nuvem(x)
            for v in grupos.setdefault(parte.marca, []):
                if k := _como(v[5], nuvem):
                    break
            else:
                v, k = [px.Geometria(pd.PecaDetalhada(marca=parte.marca, elemento=pd.AVULSA, partes=[x])), 0, 0, Counter(), m.peca, nuvem], 1
                grupos[parte.marca].append(v)
            v[k] += m.quantidade
            v[3][m.marca] += 1
    saida = []
    for marca, formas in sorted(grupos.items(), key=lambda i: fb.nu.ordem_da_marca(i[0])):
        for k, (g, direitas, espelhadas, onde, peca, _nuvem_dela) in enumerate(formas):
            nome = marca if len(formas) == 1 else f"{marca} ({k + 1})"
            e = replace(peca, geometria=g, lugar=pd.LugarDaPeca(), nome=nome, elemento=pd.AVULSA, funcao="", soldas=(), onde="")
            notas = [NOS_CONJUNTOS + ", ".join(f"{c} ({n}X)" for c, n in onde.items())]
            if espelhadas:
                notas.append(f"{direitas}X COMO NO DESENHO E {espelhadas}X ESPELHADAS")
            saida.append(fb.Marca(nome, e, [e] * (direitas + espelhadas), notas=tuple(notas), pontas=True))
    return saida


def conjuntos_de(m: fb.Marca) -> list[str]:
    """As marcas dos conjuntos em que o perfil vai."""
    return [c.rpartition(" (")[0] for c in m.notas[0].removeprefix(NOS_CONJUNTOS).split(", ")]


def _contorno(v) -> np.ndarray:
    """Os cantos da silhueta do perfil na vista: (s, altura)."""
    from shapely.geometry import MultiPoint
    q = np.vstack(v.d.corpos[0].faces)
    casca = MultiPoint(np.column_stack([q[:, 0], q @ v.outro])).convex_hull
    return np.array(casca.simplify(0.5).exterior.coords)[:-1]


def com_as_pontas(v, refs) -> list[float]:
    """As referências da vista com os cantos dos cortes inclinados das pontas."""
    a, b = refs[0], refs[-1]
    return [a, *_unicos(sorted([*refs[1:-1], *(float(s) for s, _w in _contorno(v) if a + CORTE_MM < s < b - CORTE_MM)]), 1.0), b]


def cotar_bicos(v) -> None:
    """Na ponta cortada nas duas quinas, a altura em que fica o bico."""
    c, (w0, w1) = _contorno(v), v.largura()
    for s, lado in ((c[:, 0].min(), -1.0), (c[:, 0].max(), 1.0)):
        na_ponta = c[np.abs(c[:, 0] - s) < 1.0][:, 1]
        if na_ponta.min() > w0 + CORTE_MM and na_ponta.max() < w1 - CORTE_MM:
            m = float(na_ponta.mean())
            v.f.cota(v.p(s, w0), v.p(s, m), (lado, 0.0), 5.0 * v.f.mm, 0.0, texto=_mm(m - w0))


def inclinacoes(v) -> None:
    """Na elevação da tesoura lida, o triângulo de cada perfil comprido inclinado: quanto anda na horizontal, quanto sobe e o comprimento dele, em mm."""
    from estructo.aplicacoes import metalica_trelica as mt
    feitas = set()
    for c in v.d.perfis:
        e = px.eixo_do_perfil(c.faces)
        q = np.vstack(c.faces)
        s = q @ e
        if float(np.ptp(s)) < TRECHO_MM or abs(float(e[0])) > DEITADO or abs(float(e @ v.para)) > 0.05:
            continue
        e = e * (1.0 if e[0] > 0 else -1.0)
        n = np.cross(v.para, e)
        meio = float((q @ n).max() + (q @ n).min()) / 2 * n + float((q @ v.para).mean()) * v.para
        a, b = (meio + t * e for t in (float((q @ e).min()), float((q @ e).max())))
        chave = tuple(np.round([a[0], a @ v.outro, b[0], b @ v.outro], -1))
        if chave in feitas:
            continue
        feitas.add(chave)
        if len(c.faces) and _banzo(c):
            mt.inclinacao(v.f, v.oc, v.p(float(a[0]), float(a @ v.outro)), v.p(float(b[0]), float(b @ v.outro)), float(np.ptp(q @ n)) / 2000.0)


def _banzo(c: vs.Corpo) -> bool:
    """O U, o W ou o tubo dos banzos; a cantoneira das diagonais tem a inclinação no painel dela."""
    return not c.dados.nome.startswith("L ")


__all__ = ["PRIMEIRO", "com_as_pontas", "conjuntos_de", "cotar_bicos", "inclinacoes", "marcas"]
