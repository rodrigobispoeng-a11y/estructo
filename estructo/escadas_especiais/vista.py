"""K.9d2: o que a tela das escadas especiais mostra, a partir do motor (`analise`). Sem Qt e sem VTK.

- combinações da tela: ELU normal 1,4·G + 1,4·Q (NBR 6118:2023, 11.7.1), ELS rara G + Q e os dois casos;
- resultados: deslocamentos (nos nós) e esforços por metro (no centro de cada elemento, nos eixos da escada);
- média nos nós, só para as cores: dentro de cada trecho, porque os eixos 1 e 2 mudam do lance para o patamar;
- superfície desenhada: cada elemento com a espessura (faces de cima, de baixo e da borda), na posição deformada ou não;
- tabelas: extremos por trecho, esforços nas seções dos lances, esforços da viga e reações.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

from estructo.analitico.solver import casca as cs
from estructo.escadas_especiais import analise as an

COMBINACOES: dict[str, tuple[str, dict[str, float]]] = {
    "elu": ("ELU: 1,4·G + 1,4·Q", {"G": 1.4, "Q": 1.4}),
    "elu1": ("ELU com acidental de um lado", {"G": 1.4, an.CASO_UM_LADO: 1.4}),
    "els": ("ELS rara: G + Q", {"G": 1.0, "Q": 1.0}),
    "g": ("Só permanentes (G)", {"G": 1.0, "Q": 0.0}),
    "q": ("Só acidental (Q)", {"G": 0.0, "Q": 1.0}),
}
SO_VIGA_CENTRAL = "elu1"
CARGA_NO_DEGRAU = 2.5            # kN, na ponta de um degrau isolado, sem somar com a distribuída (NBR 6120:2019, 6.2, Tab. 10, nota t)


@dataclass(frozen=True)
class Grandeza:
    nome: str                    # M11, N22, uz
    rotulo: str
    tipo: str                    # "deslocamento" (m), "forca" (kN/m) ou "momento" (kN·m/m)
    sinal: str                   # como ler o sinal


_NORMAL, _MOMENTO = "N > 0 traciona", "M > 0 traciona a face de baixo"
GRANDEZAS: dict[str, Grandeza] = {
    "m11": Grandeza("M11", "momento longitudinal", "momento", _MOMENTO),
    "m22": Grandeza("M22", "momento transversal", "momento", _MOMENTO),
    "m12": Grandeza("M12", "momento de torção", "momento", "Sinal pelos eixos locais"),
    "n11": Grandeza("N11", "normal longitudinal", "forca", _NORMAL),
    "n22": Grandeza("N22", "normal transversal", "forca", _NORMAL),
    "n12": Grandeza("N12", "cortante no plano da laje", "forca", "Sinal pelos eixos locais"),
    "q1": Grandeza("Q1", "cortante na direção 1", "forca", "Sinal pelos eixos locais"),
    "q2": Grandeza("Q2", "cortante na direção 2", "forca", "Sinal pelos eixos locais"),
    "uz": Grandeza("uz", "deslocamento vertical", "deslocamento", "uz < 0 desce"),
    "u": Grandeza("u", "deslocamento total", "deslocamento", "Módulo dos três deslocamentos"),
}
DEFORMADA_RELATIVA = 0.06        # a ampliação automática leva o maior deslocamento a 6 % da diagonal da escada


def valores_nos(r: an.ResultadoCaso, chave: str) -> np.ndarray:
    """Deslocamento por nó, em m."""
    return r.deslocamentos[:, 2] if chave == "uz" else np.linalg.norm(r.deslocamentos[:, :3], axis=1)


def valores_elementos(m: an.Malha, r: an.ResultadoCaso, chave: str) -> np.ndarray:
    """O valor de cada elemento: o esforço no centro dele ou a média dos deslocamentos dos quatro nós."""
    if GRANDEZAS[chave].tipo == "deslocamento":
        return valores_nos(r, chave)[np.array(m.cascas)].mean(axis=1)
    return r.elementos[:, an.GRANDEZAS.index(chave)]


def trecho_do_elemento(m: an.Malha) -> np.ndarray:
    """O índice do trecho (`m.nomes`) de cada elemento."""
    saida = np.zeros(len(m.cascas), int)
    for k, filas in enumerate(m.faixas):
        saida[[c for fila in filas for c in fila]] = k
    return saida


def _media_nos_nos(m: an.Malha, por_elemento: np.ndarray) -> np.ndarray:
    """Média, em cada nó, dos elementos do mesmo trecho; devolve elementos × 4 (× componentes)."""
    q, n = np.array(m.cascas), len(m.nos)
    chave = trecho_do_elemento(m)[:, None] * n + q
    _u, inv = np.unique(chave.ravel(), return_inverse=True)
    soma = np.zeros((len(_u), *por_elemento.shape[1:]))
    np.add.at(soma, inv, np.repeat(por_elemento, 4, axis=0))
    conta = np.bincount(inv).reshape(-1, *(1,) * (por_elemento.ndim - 1))
    return (soma / conta)[inv].reshape(len(q), 4, *por_elemento.shape[1:])


def valores_cantos(m: an.Malha, r: an.ResultadoCaso, chave: str, suavizar: bool = True) -> np.ndarray:
    """Elementos × 4, o valor pintado em cada canto. Os deslocamentos são contínuos; os esforços, a média nos nós ou, sem
    suavizar, o valor do elemento nos quatro cantos."""
    if GRANDEZAS[chave].tipo == "deslocamento":
        return valores_nos(r, chave)[np.array(m.cascas)]
    v = valores_elementos(m, r, chave)
    return _media_nos_nos(m, v) if suavizar else np.repeat(v[:, None], 4, axis=1)


def limites(m: an.Malha, r: an.ResultadoCaso, chave: str) -> tuple[float, float]:
    """(mínimo, máximo) da escala: dos nós nos deslocamentos (a viga entra) e dos elementos nos esforços."""
    v = valores_nos(r, chave) if GRANDEZAS[chave].tipo == "deslocamento" else valores_elementos(m, r, chave)
    return float(v.min()), float(v.max())


def eixos_locais(m: an.Malha) -> tuple[np.ndarray, np.ndarray]:
    """(centros, eixos) de cada elemento: eixos[k] tem nas linhas 1 (subida), 2 (transversal) e a normal."""
    x = np.array(m.nos, float)[np.array(m.cascas)]
    return x.mean(axis=1), np.array([cs.eixos(c) for c in x])


def diagonal(m: an.Malha) -> float:
    x = np.array(m.nos, float)
    return float(np.linalg.norm(x.max(axis=0) - x.min(axis=0)))


def ampliacao_automatica(m: an.Malha, r: an.ResultadoCaso) -> float:
    """O fator que leva o maior deslocamento a `DEFORMADA_RELATIVA` da diagonal, com um algarismo significativo."""
    maior = float(np.linalg.norm(r.deslocamentos[:, :3], axis=1).max())
    if maior <= 1e-12:
        return 1.0
    f = DEFORMADA_RELATIVA * diagonal(m) / maior
    p = 10.0 ** math.floor(math.log10(f))
    return max(1.0, round(f / p) * p)


@dataclass
class Superficie:
    pontos: np.ndarray           # n × 3
    faces: np.ndarray            # f × 4, índices nos pontos
    canto: np.ndarray            # n: 4·elemento + canto, para levar `valores_cantos` aos pontos
    elemento: np.ndarray         # f: o elemento de cada face
    contorno: np.ndarray         # c × 2: arestas da malha na face de cima, em `pontos`
    borda: np.ndarray            # b × 2: só as da borda de cada trecho


def superficie(m: an.Malha, espessura: float, deslocamentos: np.ndarray | None = None, fator: float = 0.0) -> Superficie:
    """A laje desenhada com a espessura: pontos 0–3 de cada elemento na face de cima e 4–7 na de baixo."""
    q = np.array(m.cascas)
    x = np.array(m.nos, float)
    if deslocamentos is not None and fator:
        x = x + fator * deslocamentos[:, :3]
    cantos = x[q]
    n3 = np.cross(cantos[:, 2] - cantos[:, 0], cantos[:, 3] - cantos[:, 1])
    n3 /= np.linalg.norm(n3, axis=1, keepdims=True)
    normais = _media_nos_nos(m, n3)
    normais /= np.linalg.norm(normais, axis=2, keepdims=True)
    ne = len(q)
    pontos = np.concatenate([cantos + normais * espessura / 2, cantos - normais * espessura / 2], axis=1).reshape(-1, 3)
    base = 8 * np.arange(ne)[:, None]
    trecho = trecho_do_elemento(m)
    # as arestas usadas por um só elemento do trecho são a borda
    conta = Counter((int(t), *sorted((int(a[i]), int(a[(i + 1) % 4])))) for t, a in zip(trecho, q) for i in range(4))
    borda = np.array([[conta[(int(t), *sorted((int(a[i]), int(a[(i + 1) % 4]))))] == 1 for i in range(4)]
                      for t, a in zip(trecho, q)])
    faces, dono = [base + [0, 1, 2, 3], base + [7, 6, 5, 4]], [np.arange(ne), np.arange(ne)]
    arestas, bordas = [], []
    for i in range(4):
        j = (i + 1) % 4
        k = np.flatnonzero(borda[:, i])
        faces.append(base[k] + [i, i + 4, j + 4, j])
        dono.append(k)
        arestas.append(base + [i, j])
        bordas += [base[k] + [i, j], base[k] + [i + 4, j + 4]]
    canto = (4 * np.arange(ne)[:, None] + np.tile(np.arange(4), 2)[None, :]).ravel()
    return Superficie(pontos, np.vstack(faces), canto, np.concatenate(dono), np.vstack(arestas), np.vstack(bordas))


def nome_do_elemento(m: an.Malha, k: int) -> str:
    return m.nomes[int(trecho_do_elemento(m)[k])]


# ------------------------------------------------------------------------------------------------------------ tabelas
def extremos(m: an.Malha, r: an.ResultadoCaso) -> list[tuple[str, str, float, float]]:
    """(trecho, grandeza, mínimo, máximo) dos esforços por metro. Nas escadas com viga, os degraus juntos."""
    nomes = m.nomes if not m.viga else ["Degraus"]
    trecho = trecho_do_elemento(m) if not m.viga else np.zeros(len(m.cascas), int)
    return [(nome, c, float(v[trecho == k].min()), float(v[trecho == k].max()))
            for k, nome in enumerate(nomes) for c in GRANDEZAS if GRANDEZAS[c].tipo != "deslocamento"
            for v in (valores_elementos(m, r, c),)]


def raiz_com_carga_na_ponta(e: an.EscadaEspecial, m: an.Malha, casos: dict, fator_g: float, fator_q: float) -> tuple[float, float]:
    """(M22, Q) na raiz com a carga concentrada na ponta de um degrau, resistida por ele sozinho (piso p): estática do
    balanço, fator_g·G + fator_q·P·l/p e fator_q·P/p, em kN·m/m e kN/m."""
    vao = e.largura if e.tipo == "Balanço" else (e.largura - e.viga_b) / 2
    mg, qg = an.esforcos_na_raiz(m, casos["G"])
    return fator_g * mg - fator_q * CARGA_NO_DEGRAU * vao / e.piso, fator_g * qg + fator_q * CARGA_NO_DEGRAU / e.piso


ESFORCOS_SECAO = {"n": ("N", "forca"), "v": ("V", "forca"), "v_lat": ("V lateral", "forca"), "m": ("M", "momento"),
                  "m_lat": ("M lateral", "momento"), "t": ("T", "momento")}


def esforcos_dos_lances(m: an.Malha, r: an.ResultadoCaso) -> list[tuple[str, dict[str, tuple[float, float, float, float]]]]:
    """(lance, {esforço: (no pé, no meio, no topo, o de maior módulo)}) dos esforços totais das seções, em kN e kN·m."""
    saida = []
    for nome, filas in zip(m.nomes, m.faixas):
        if nome not in an.SECIONAVEIS:
            continue
        n = len(filas)
        s = [an.esforcos_na_secao(m, r, nome, i) for i in range(n + 1)]
        saida.append((nome, {c: (s[0][c], (s[n // 2][c] + s[(n + 1) // 2][c]) / 2, s[-1][c],
                                 max((x[c] for x in s), key=abs)) for c in ESFORCOS_SECAO}))
    return saida


ESFORCOS_VIGA = ESFORCOS_SECAO


def esforcos_da_viga(m: an.Malha, r: an.ResultadoCaso) -> list[dict[str, float]]:
    """Nas pontas de cada barra da viga, do pé para o topo (duas por barra), com os sinais de `an.esforcos_na_secao`:
    ações da parte de cima sobre a de baixo, `n` > 0 traciona e `m` > 0 traciona a face de baixo."""
    saida = []
    for f in r.viga:
        saida += [{"n": -f[0], "v": -f[2], "v_lat": -f[1], "m": f[4], "m_lat": -f[5], "t": -f[3]},
                  {"n": f[6], "v": f[8], "v_lat": f[7], "m": -f[10], "m_lat": f[11], "t": f[9]}]
    return [{k: float(v) for k, v in s.items()} for s in saida]


NOMES_APOIOS = {"pe": "Pé", "topo": "Topo", "patamar": "Borda do patamar"}
