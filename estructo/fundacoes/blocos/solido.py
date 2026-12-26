"""Q.3e/Q.7: R5, o bloco como sólido 3D elástico linear (ADR-0010, B.1), motor do bloco flexível e do campo de
tensões. Sem Qt; kN, m, kPa.

Elemento: hexaedro serendipity de 20 nós (Zienkiewicz e Taylor, *The Finite Element Method*, v. 1, 6.ª ed., 2005,
8.7), integração de Gauss 3 × 3 × 3, isótropo, E = Ecs pelo fck (NBR 6118:2023, 8.2.8) e ν = 0,2 (8.2.9) se não
forem dados. A malha é estruturada (o bloco é um prisma): linhas em x e y pelos vértices do contorno, pelos eixos e
bordas das estacas e pelos vértices dos pilares, subdivididas até o passo; células com o centro fora do contorno
saem (contorno não retangular em escada, aproximação). Como todo elemento é uma caixa alinhada aos eixos, o jacobiano
é diagonal e a rigidez se repete por tamanho de célula (calculada uma vez por tamanho).

Ligações (hipóteses, D-438):
- pilar: seção rígida no topo do bloco (corpo rígido de 6 GL no ponto do pilar, ligado a todos os nós do topo dentro
  da seção); N, Vx, Vy, Mx, My e T entram nesse ponto, na convenção do contrato;
- estaca: disco rígido rotulado na face inferior, só na vertical (uz dos nós dentro do círculo da estaca segue
  w + θx·dy − θy·dx); mola axial k (D-207) em w, ou apoio rígido se a rigidez não foi informada; mola de rotação
  da cabeça engastada (Q.3b2) em θx e θy, se houver; força horizontal no nó do eixo por mola kt (rigidez transversal
  da estaca) ou, sem ela, por uma mola fraca (kt = 1e-4·E·D) que só tira o movimento de corpo rígido no plano;
- peso próprio: força de volume γ·fator em todo o sólido.
Estacas alinhadas numa reta (1 ou 2 estacas, ou todas numa linha) não seguram o giro em torno da linha: fora do
domínio, como no R3 e no R4 (D-210).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.bielas import modulo_ecs
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, fator_do_peso

NU = 0.2                      # NBR 6118:2023, 8.2.9
PENALIDADE = 1e6              # apoio rígido: mola = PENALIDADE·E·1 m
KT_FRACA = 1e-4               # mola horizontal sem rigidez transversal informada: KT_FRACA·E·D
TOL = 1e-9

# nós naturais do hexaedro de 20 nós: 8 cantos (±1, ±1, ±1) e 12 meios de aresta (uma coordenada 0)
NAT = np.array([(a, b, c) for c in (-1, 1) for b in (-1, 1) for a in (-1, 1)]
               + [(0, b, c) for c in (-1, 1) for b in (-1, 1)]
               + [(a, 0, c) for c in (-1, 1) for a in (-1, 1)]
               + [(a, b, 0) for b in (-1, 1) for a in (-1, 1)], dtype=float)
_G3 = (np.array([-math.sqrt(0.6), 0.0, math.sqrt(0.6)]), np.array([5 / 9, 8 / 9, 5 / 9]))


def forma(p) -> tuple[np.ndarray, np.ndarray]:
    """N (20) e dN/dξ (20 × 3) no ponto natural p = (ξ, η, ζ) (memorizada: os pontos se repetem)."""
    return _forma(tuple(round(float(a), 12) for a in p))


@lru_cache(maxsize=65536)
def _forma(p) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(p, float)
    N = np.zeros(20)
    dN = np.zeros((20, 3))
    for i, s in enumerate(NAT):
        t = 1 + s * p                                  # (1 + sk·ξk); vale 1 onde sk = 0
        zeros = np.where(s == 0)[0]
        if len(zeros) == 0:
            soma = float(s @ p) - 2
            N[i] = t.prod() * soma / 8
            for j in range(3):
                outros = np.prod([t[k] for k in range(3) if k != j])
                dN[i, j] = s[j] * outros * (soma + t[j]) / 8
        else:
            m = zeros[0]
            q = 1 - p[m] ** 2
            resto = [k for k in range(3) if k != m]
            N[i] = q * t[resto[0]] * t[resto[1]] / 4
            dN[i, m] = -2 * p[m] * t[resto[0]] * t[resto[1]] / 4
            for j in resto:
                o = [k for k in resto if k != j][0]
                dN[i, j] = q * s[j] * t[o] / 4
    return N, dN


def matriz_d(E: float, nu: float) -> np.ndarray:
    """Elasticidade isótropa, Voigt (xx, yy, zz, xy, yz, zx) com distorções de engenharia."""
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    D = np.zeros((6, 6))
    D[:3, :3] = lam
    D[np.arange(3), np.arange(3)] += 2 * mu
    D[3:, 3:] = np.eye(3) * mu
    return D


def matriz_b(dNx: np.ndarray) -> np.ndarray:
    """B (6 × 60) a partir de dN/dx (20 × 3)."""
    B = np.zeros((6, 60))
    B[0, 0::3] = dNx[:, 0]
    B[1, 1::3] = dNx[:, 1]
    B[2, 2::3] = dNx[:, 2]
    B[3, 0::3] = dNx[:, 1]
    B[3, 1::3] = dNx[:, 0]
    B[4, 1::3] = dNx[:, 2]
    B[4, 2::3] = dNx[:, 1]
    B[5, 0::3] = dNx[:, 2]
    B[5, 2::3] = dNx[:, 0]
    return B


@lru_cache(maxsize=None)
def _derivadas_gauss() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pts, ws, dns, ns = [], [], [], []
    g, w = _G3
    for a in range(3):
        for b in range(3):
            for c in range(3):
                n, dn = forma((g[a], g[b], g[c]))
                pts.append((g[a], g[b], g[c]))
                ws.append(w[a] * w[b] * w[c])
                dns.append(dn)
                ns.append(n)
    return np.array(ws), np.array(dns), np.array(ns)


@lru_cache(maxsize=4096)
def rigidez_caixa(dx: float, dy: float, dz: float, E: float, nu: float) -> np.ndarray:
    """Rigidez (60 × 60) do hexaedro de 20 nós em caixa dx × dy × dz (jacobiano diagonal)."""
    ws, dns, _ = _derivadas_gauss()
    esc = np.array([2 / dx, 2 / dy, 2 / dz])
    det = dx * dy * dz / 8
    D = matriz_d(E, nu)
    K = np.zeros((60, 60))
    for w, dn in zip(ws, dns):
        B = matriz_b(dn * esc)
        K += B.T @ D @ B * (w * det)
    return K


@dataclass
class Malha:
    xs: np.ndarray
    ys: np.ndarray
    zs: np.ndarray
    nos: np.ndarray                       # (nn, 3)
    elementos: np.ndarray                 # (ne, 20) índices dos nós, na ordem de NAT
    celulas: np.ndarray                   # (ne, 3) índices (i, j, k) da célula
    indice: dict = field(default_factory=dict)     # (I, J, K) da grade dobrada -> nó

    def tamanho(self, e: int) -> tuple[float, float, float]:
        i, j, k = self.celulas[e]
        return (self.xs[i + 1] - self.xs[i], self.ys[j + 1] - self.ys[j], self.zs[k + 1] - self.zs[k])

    def origem(self, e: int) -> tuple[float, float, float]:
        i, j, k = self.celulas[e]
        return (self.xs[i], self.ys[j], self.zs[k])


def _coord(linhas: np.ndarray, I: int) -> float:
    return linhas[I // 2] if I % 2 == 0 else (linhas[I // 2] + linhas[I // 2 + 1]) / 2


def malha_estruturada(xs, ys, zs, ativo=None) -> Malha:
    """Malha de hexaedros de 20 nós nas linhas dadas; `ativo(i, j, k)` escolhe as células (todas, se None)."""
    xs, ys, zs = (np.asarray(sorted(v), float) for v in (xs, ys, zs))
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    cel = [(i, j, k) for k in range(nz) for j in range(ny) for i in range(nx) if ativo is None or ativo(i, j, k)]
    if not cel:
        raise ValueError("malha sem células")
    indice: dict = {}
    nos: list = []
    elems = np.zeros((len(cel), 20), dtype=np.int64)
    for e, (i, j, k) in enumerate(cel):
        for a, s in enumerate(NAT.astype(int)):
            chave = (2 * i + 1 + s[0], 2 * j + 1 + s[1], 2 * k + 1 + s[2])
            n = indice.get(chave)
            if n is None:
                n = len(nos)
                indice[chave] = n
                nos.append((_coord(xs, chave[0]), _coord(ys, chave[1]), _coord(zs, chave[2])))
            elems[e, a] = n
    return Malha(xs, ys, zs, np.array(nos), elems, np.array(cel), indice)


def rigidez_global(m: Malha, E: float, nu: float) -> sparse.csr_matrix:
    n = 3 * len(m.nos)
    grupos: dict = {}
    for e in range(len(m.elementos)):
        dx, dy, dz = m.tamanho(e)
        grupos.setdefault((round(dx, 9), round(dy, 9), round(dz, 9)), []).append(e)
    lotes = []
    for (dx, dy, dz), es in grupos.items():
        ke = rigidez_caixa(dx, dy, dz, E, nu)
        for c in range(0, len(es), 400):
            lote = m.elementos[es[c:c + 400]]
            gl = (3 * lote[:, :, None] + np.arange(3)).reshape(len(lote), 60)
            lin = np.repeat(gl, 60, axis=1).ravel()
            col = np.tile(gl, (1, 60)).ravel()
            val = np.tile(ke.ravel(), len(lote))
            k = sparse.csr_matrix((val, (lin, col)), shape=(n, n))
            k.sum_duplicates()
            linhas = np.flatnonzero(np.diff(k.indptr))       # só as linhas do lote: o indptr inteiro por lote pesa
            lotes.append((linhas, k.indptr[np.append(linhas, n)], k.indices, k.data))
    K = _somar_lotes(lotes, n)
    if n > GL_DE_BLOCO_GRANDE:                               # os lotes já soltos: mais de 1 GB no bloco de 24 estacas
        from estructo.processos_trabalho import devolver_memoria
        devolver_memoria()
    return K


LINHAS_POR_FAIXA = 40000
GL_DE_BLOCO_GRANDE = 100_000


def _somar_lotes(lotes: list, n: int) -> sparse.csr_matrix:
    """A soma das matrizes dos lotes, na ordem deles (PG.61: a mesma conta de `K = K + lote`, que copiava a matriz
    inteira a cada lote: 462 somas de até 65 milhões de termos no bloco de 24 estacas da OBRA-7). Por faixa de linhas:
    os termos entram na ordem dos lotes, duas passadas estáveis (por coluna, depois por linha) põem juntos os da mesma
    posição sem trocar a ordem, e a soma de cada posição é a mesma sequência de somas. A lista `lotes` é gasta: o lote sai
    da memória depois da última linha dele (PG.66)."""
    faixas = []
    for a in range(0, n, LINHAS_POR_FAIXA):
        b = min(n, a + LINHAS_POR_FAIXA)
        lin, col, val = [], [], []
        for q, lote in enumerate(lotes):
            if lote is None:
                continue
            linhas, ini, ind, dad = lote
            i, j = np.searchsorted(linhas, (a, b))
            if j == len(linhas):
                lotes[q] = None
            if i == j:
                continue
            lin.append(np.repeat(linhas[i:j] - a, np.diff(ini[i:j + 1])))
            col.append(ind[ini[i]:ini[j]])
            val.append(dad[ini[i]:ini[j]])
        if lin:
            c = _coo_ordenado(np.concatenate(lin), np.concatenate(col), np.concatenate(val), (b - a, n))
        else:
            c = sparse.csr_matrix((b - a, n))
        faixas.append(c)
    K = _empilhar(faixas, n)
    K.has_sorted_indices = K.has_canonical_format = True
    return K


def _empilhar(faixas: list, colunas: int) -> sparse.csr_matrix:
    """As faixas de linhas (csr) numa matriz só. A lista é gasta: cada faixa sai da memória depois de copiada (PG.66; o
    `vstack` do scipy deixaria a matriz duas vezes na memória)."""
    linhas, termos = sum(c.shape[0] for c in faixas), sum(c.nnz for c in faixas)
    tipo = np.int32 if max(termos, linhas, colunas) < 2 ** 31 else np.int64
    indptr, indices, dados = np.zeros(linhas + 1, tipo), np.empty(termos, tipo), np.empty(termos)
    lin = ter = 0
    faixas.reverse()
    while faixas:
        c = faixas.pop()
        indptr[lin + 1:lin + 1 + c.shape[0]] = ter + c.indptr[1:].astype(np.int64)
        indices[ter:ter + c.nnz], dados[ter:ter + c.nnz] = c.indices, c.data
        lin, ter = lin + c.shape[0], ter + c.nnz
    return sparse.csr_matrix((dados, indices, indptr), shape=(linhas, colunas))


TERMOS_POR_FAIXA = 40000


def _congruente(T, K) -> sparse.csr_matrix:
    """Tᵀ·K·T (csr, colunas em ordem) por faixas de linhas do resultado (PG.66): o mesmo número, termo a termo, de
    `T.T @ K @ T`, que passa por mais duas matrizes do tamanho de K. Cada posição soma os mesmos produtos na mesma ordem
    (a crescente do índice somado), por isso as colunas do meio são ordenadas antes do segundo produto."""
    Tt, K, T = T.T.tocsr(), K.tocsr(), T.tocsr()
    faixas, a, n = [], 0, Tt.shape[0]
    while a < n:
        b = max(a + 1, int(np.searchsorted(Tt.indptr, Tt.indptr[a] + TERMOS_POR_FAIXA, side="right")) - 1)
        meio = Tt[a:b] @ K
        meio.sort_indices()
        c = meio @ T
        c.sort_indices()
        faixas.append(c)
        a = b
    return _empilhar(faixas, T.shape[1])


def _coo_ordenado(lin, col, val, forma_) -> sparse.csr_matrix:
    """csr canônica de termos repetidos, somados na ordem em que vieram (a conversão do scipy por coluna e depois por
    linha é estável; a ordenação dele dentro da linha não é). Os termos de soma zero saem, como na soma do scipy."""
    from scipy.sparse import _sparsetools as st
    nl, nc = forma_
    tipo = np.int32 if max(len(val), nl, nc) < 2 ** 31 else np.int64
    lin, col = lin.astype(tipo, copy=False), col.astype(tipo, copy=False)
    p1, i1, d1 = np.empty(nc + 1, tipo), np.empty(len(val), tipo), np.empty(len(val), val.dtype)
    st.coo_tocsr(nc, nl, len(val), col, lin, val, p1, i1, d1)            # por coluna (a transposta)
    p2, i2, d2 = np.empty(nl + 1, tipo), np.empty(len(val), tipo), np.empty(len(val), val.dtype)
    st.csr_tocsc(nc, nl, p1, i1, d1, p2, i2, d2)                         # por linha, colunas em ordem
    st.csr_sum_duplicates(nl, nc, p2, i2, d2)
    st.csr_eliminate_zeros(nl, nc, p2, i2, d2)
    k = int(p2[-1])
    return sparse.csr_matrix((d2[:k].copy(), i2[:k].copy(), p2), shape=(nl, nc))


def _somar_na_diagonal(K, somas) -> sparse.csr_matrix:
    """K (csr) com cada (gl, valor) de `somas` somado à diagonal, na ordem dada (sem passar a matriz a listas do Python,
    que no bloco grande levava 5 s e gigabytes)."""
    K = K.tocsr()
    K.sum_duplicates()
    K.sort_indices()
    for g, v in somas:
        a, b = K.indptr[g], K.indptr[g + 1]
        k = a + int(np.searchsorted(K.indices[a:b], g))
        if k < b and K.indices[k] == g:
            K.data[k] += v
        else:                                                # posição que a matriz não tinha
            K = K.tolil()
            K[g, g] += v
            K = K.tocsr()
    return K


def forca_volume(m: Malha, b: tuple[float, float, float]) -> np.ndarray:
    """Forças nodais consistentes de uma força de volume b (kN/m³)."""
    ws, _, ns = _derivadas_gauss()
    F = np.zeros(3 * len(m.nos))
    for e in range(len(m.elementos)):
        dx, dy, dz = m.tamanho(e)
        pesos = (ns * ws[:, None]).sum(axis=0) * dx * dy * dz / 8
        for c in range(3):
            if b[c]:
                np.add.at(F, 3 * m.elementos[e] + c, pesos * b[c])
    return F


def _face(m: Malha, nome: str):
    """(elementos, nós locais da face, índice da coordenada fixa) da face externa da malha `nome` (x0, x1, …, z1)."""
    eixo = "xyz".index(nome[0])
    lado = -1 if nome[1] == "0" else 1
    linhas = (m.xs, m.ys, m.zs)[eixo]
    alvo = 0 if lado < 0 else len(linhas) - 2
    es = [e for e in range(len(m.elementos)) if m.celulas[e][eixo] == alvo]
    locais = np.where(NAT[:, eixo] == lado)[0]
    return es, locais, eixo


def forca_superficie(m: Malha, nome: str, t: tuple[float, float, float]) -> np.ndarray:
    """Forças nodais consistentes de uma tração uniforme t (kN/m²) na face externa `nome` (só malha em caixa)."""
    es, locais, eixo = _face(m, nome)
    g, w = _G3
    outros = [k for k in range(3) if k != eixo]
    F = np.zeros(3 * len(m.nos))
    lado = NAT[locais[0], eixo]
    for e in es:
        tam = m.tamanho(e)
        jac = tam[outros[0]] * tam[outros[1]] / 4
        pesos = np.zeros(20)
        for a in range(3):
            for b_ in range(3):
                p = np.zeros(3)
                p[eixo] = lado
                p[outros[0]], p[outros[1]] = g[a], g[b_]
                n, _ = forma(p)
                pesos += n * w[a] * w[b_] * jac
        for c in range(3):
            if t[c]:
                np.add.at(F, 3 * m.elementos[e] + c, pesos * t[c])
    return F


def resolver(K, F, grosso=None) -> np.ndarray:
    """K·u = F, K simétrica positiva: gradientes conjugados com Jacobi (rápido na malha do bloco), mais a correção
    grossa de dois níveis quando `grosso` = (Z, E⁻¹) (`espaco_grosso`); se não convergir, LU esparsa (SuperLU), que é
    exata mas lenta em malha 3D fina."""
    from scipy.sparse.linalg import LinearOperator, cg
    K = K.tocsr()
    d = K.diagonal()
    if np.all(d > 0):
        if grosso is None:
            M = LinearOperator(K.shape, lambda v: v / d)
        else:
            Z, Ei = grosso
            M = LinearOperator(K.shape, lambda v: v / d + Z @ (Ei @ (Z.T @ v)))
        u, info = cg(K, F, rtol=1e-12, maxiter=20 * K.shape[0], M=M)
        if info == 0 and np.linalg.norm(K @ u - F) <= 1e-9 * max(np.linalg.norm(F), 1e-30):
            return u
    return spsolve(K.tocsc(), F, permc_spec="MMD_AT_PLUS_A")


def resolver_com_fixos(K, F, fixos) -> np.ndarray:
    n = K.shape[0]
    livre = np.setdiff1d(np.arange(n), np.asarray(fixos, dtype=np.int64))
    u = np.zeros(n)
    u[livre] = resolver(K[livre][:, livre], F[livre])
    return u


def tensoes_nos(m: Malha, u: np.ndarray, E: float, nu: float) -> np.ndarray:
    """Tensões nos nós (nn × 6, kPa, Voigt xx, yy, zz, xy, yz, zx), média dos elementos que tocam o nó."""
    D = matriz_d(E, nu)
    dns = np.array([forma(s)[1] for s in NAT])                      # (20 nós de avaliação, 20, 3)
    soma = np.zeros((len(m.nos), 6))
    cont = np.zeros(len(m.nos))
    grupos: dict = {}
    for e in range(len(m.elementos)):
        grupos.setdefault(tuple(round(v, 9) for v in m.tamanho(e)), []).append(e)
    for (dx, dy, dz), es in grupos.items():
        esc = np.array([2 / dx, 2 / dy, 2 / dz])
        DB = np.array([D @ matriz_b(dn * esc) for dn in dns])        # (20, 6, 60)
        es = np.array(es)
        gl = (3 * m.elementos[es][:, :, None] + np.arange(3)).reshape(len(es), 60)
        sig = np.einsum("aij,ej->eai", DB, u[gl])                    # (ne, 20, 6)
        np.add.at(soma, m.elementos[es].ravel(), sig.reshape(-1, 6))
        np.add.at(cont, m.elementos[es].ravel(), 1)
    return soma / cont[:, None]


def principais(sig: np.ndarray) -> np.ndarray:
    """Tensões principais (nn × 3) em ordem decrescente: σ1 ≥ σ2 ≥ σ3 (tração positiva)."""
    T = np.zeros((len(sig), 3, 3))
    T[:, 0, 0], T[:, 1, 1], T[:, 2, 2] = sig[:, 0], sig[:, 1], sig[:, 2]
    T[:, 0, 1] = T[:, 1, 0] = sig[:, 3]
    T[:, 1, 2] = T[:, 2, 1] = sig[:, 4]
    T[:, 0, 2] = T[:, 2, 0] = sig[:, 5]
    return np.linalg.eigvalsh(T)[:, ::-1]


# --------------------------------------------------------------------------------------------------- o bloco
def _linhas(valores, passo: float) -> np.ndarray:
    v = sorted(set(round(float(a), 6) for a in valores))
    out = [v[0]]
    for a in v[1:]:
        if a - out[-1] < 0.01:          # linhas a menos de 1 cm viram uma (a de fora fica)
            continue
        n = max(1, math.ceil((a - out[-1]) / passo - 1e-9))
        out += list(np.linspace(out[-1], a, n + 1)[1:])
    return np.array(out)


def passo_padrao(bloco: Bloco) -> float:
    xs = [p[0] for p in bloco.contorno]
    ys = [p[1] for p in bloco.contorno]
    L = max(max(xs) - min(xs), max(ys) - min(ys))
    return max(0.05, min(0.20, L / 16))


def montar(bloco: Bloco, passo: float | None = None, extras: tuple = ((), ())) -> Malha:
    """Malha estruturada com linhas no contorno, nas estacas (centro ± raio), nos pilares e nas `extras` (x, y), por
    exemplo as seções de dimensionamento, subdivididas até o passo."""
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    passo = passo or passo_padrao(bloco)
    xs = [p[0] for p in bloco.contorno] + list(extras[0])
    ys = [p[1] for p in bloco.contorno] + list(extras[1])
    for e in bloco.estacas:
        if e.secao is not None:                      # poligonal: linhas nos vértices da seção
            xs += [e.x] + [e.x + q[0] for q in e.secao]
            ys += [e.y] + [e.y + q[1] for q in e.secao]
            continue
        r = e.diametro / 2
        xs += [e.x - r, e.x, e.x + r]
        ys += [e.y - r, e.y, e.y + r]
    for p in bloco.pilares:
        c = p.contorno()
        xs += [q[0] for q in c] + [p.x]
        ys += [q[1] for q in c] + [p.y]
    x0, x1 = min(q[0] for q in bloco.contorno), max(q[0] for q in bloco.contorno)
    y0, y1 = min(q[1] for q in bloco.contorno), max(q[1] for q in bloco.contorno)
    lx = _linhas([a for a in xs if x0 - TOL <= a <= x1 + TOL], passo)
    ly = _linhas([a for a in ys if y0 - TOL <= a <= y1 + TOL], passo)
    nz = max(4, math.ceil(bloco.altura / passo - 1e-9))
    lz = np.linspace(0.0, bloco.altura, nz + 1)
    cont = list(bloco.contorno)

    def ativo(i, j, k):
        return ponto_no_poligono(((lx[i] + lx[i + 1]) / 2, (ly[j] + ly[j + 1]) / 2), cont) != FORA
    return malha_estruturada(lx, ly, lz, ativo)


@dataclass
class ResultadoSolido:
    bloco: Bloco
    malha: Malha
    modulo: float
    nu: float
    u: np.ndarray                          # deslocamentos nodais (m)
    tensoes: np.ndarray                    # (nn, 6) kPa
    reacoes: dict                          # id da estaca -> (Rx, Ry, Rz) kN; Rz > 0 comprime a estaca
    residuo: float                         # |Σ cargas + Σ reações| / |Σ cargas|
    apoio: str                             # "rígido" ou "molas"
    avisos: list = field(default_factory=list)
    volume: tuple = (0.0, 0.0, 0.0)        # força de volume aplicada (kN/m³), para o equilíbrio das seções
    donos: dict = field(default_factory=dict)   # nó escravo de pilar ou estaca -> (x, y) do centro do mestre

    @property
    def principais(self) -> np.ndarray:
        return principais(self.tensoes)


def _dentro_circulo(m: Malha, nos, cx, cy, r) -> list[int]:
    return [n for n in nos if math.hypot(m.nos[n, 0] - cx, m.nos[n, 1] - cy) <= r + 1e-6]


def _nos_estaca(m: Malha, nos, e) -> list[int]:
    """Nós do fundo dentro da seção da estaca (circular de `diametro` ou poligonal `secao`)."""
    if e.secao is None:
        return _dentro_circulo(m, nos, e.x, e.y, e.diametro / 2)
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    pol = [(e.x + q[0], e.y + q[1]) for q in e.secao]
    return [n for n in nos if ponto_no_poligono((m.nos[n, 0], m.nos[n, 1]), pol) != FORA]


@dataclass
class Sistema:
    """O bloco montado e reduzido (`preparar`), sem carga: a mesma matriz serve a qualquer carregamento, para resolver
    várias combinações com uma montagem só (superposição; o modelo é linear, D-438)."""
    bloco: Bloco
    malha: Malha
    modulo: float
    nu: float
    K: object                              # rigidez completa (csr), com as molas horizontais das estacas
    Kr: object                             # reduzida (csr): gl livres + mestres, com as molas axiais
    T: object                              # u_completo = T·u_reduzido
    mest: dict                             # gl mestre (numeração completa estendida) -> coluna reduzida
    mestres_pilar: dict                    # id do pilar -> gl mestre (6 GL: u, v, w, θx, θy, θz)
    mestres_estaca: dict                   # id da estaca -> gl mestre (3 GL: w, θx, θy)
    rigido: bool
    donos: dict
    f_peso: np.ndarray                     # forças nodais do peso próprio com fator 1 (completo)
    peso: tuple                            # força de volume com fator 1 (kN/m³)
    estacas: dict = field(default_factory=dict)     # id -> (nó do centro, kt, kv)
    _grosso: object = None

    def soltar_rigidez(self) -> None:
        """Solta as matrizes de rigidez (centenas de MB no bloco grande) depois de resolver os carregamentos (PG.66): os
        resultados só leem a malha, T e os mestres."""
        self.K = self.Kr = self._grosso = None

    def grosso(self):
        """Espaço grosso do pré-condicionador de dois níveis (`base_grossa`), montado uma vez por sistema."""
        if self._grosso is None:
            self._grosso = espaco_grosso(self.Kr, base_grossa(self))
        return self._grosso

    def coluna_pilar(self, pilar: str, componente: int) -> int:
        """Coluna reduzida do GL do pilar (0 Vx, 1 Vy, 2 −N, 3 Mx, 4 My, 5 T)."""
        return self.mest[self.mestres_pilar[pilar]] + componente


def preparar(bloco: Bloco, passo: float | None = None, modulo: float | None = None, nu: float = NU,
             extras: tuple = ((), ())) -> Sistema:
    from estructo.fundacoes.blocos import grelha as gr
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        raise rc.ForaDoDominio("sólido 3D com estaca inclinada (use o R2)")
    if len(bloco.estacas) < 3:
        raise rc.ForaDoDominio("sólido 3D com 1 ou 2 estacas: o giro em torno da linha das estacas vai às vigas "
                               "de travamento (D-210)")
    gr._alinhamento(bloco)
    xs_, ys_ = [e.x for e in bloco.estacas], [e.y for e in bloco.estacas]
    if max(xs_) - min(xs_) < 1e-6 or max(ys_) - min(ys_) < 1e-6:
        raise rc.ForaDoDominio("sólido 3D com as estacas numa linha (D-210)")
    E = modulo or modulo_ecs(bloco.fck)
    m = montar(bloco, passo, extras)
    nn = len(m.nos)
    K = rigidez_global(m, E, nu)
    na_diagonal: list = []                 # (gl completo, k): molas horizontais das estacas
    peso = (0.0, 0.0, -bloco.peso_por_volume)
    f_peso = forca_volume(m, peso)
    donos: dict = {}
    fundo = [n for n in range(nn) if abs(m.nos[n, 2]) < TOL]
    topo = [n for n in range(nn) if abs(m.nos[n, 2] - bloco.altura) < TOL]

    # mestres: pilares (6 GL) e estacas (w, θx, θy); T leva u_completo = T·u_reduzido
    escravo: dict = {}                     # gl completo -> [(gl reduzido, coef)]
    nred = 3 * nn
    mestres_pilar, mestres_estaca = {}, {}
    for p in bloco.pilares:
        cont = p.contorno()
        nos_p = [n for n in topo if ponto_no_poligono((m.nos[n, 0], m.nos[n, 1]), cont) != FORA]
        if len(nos_p) < 3:
            raise ValueError(f"{bloco.id}: seção do pilar {p.id} pequena demais para a malha (passo {passo})")
        g0 = nred
        nred += 6
        mestres_pilar[p.id] = g0
        for n in nos_p:
            donos[n] = (p.x, p.y)
            dx, dy, dz = m.nos[n, 0] - p.x, m.nos[n, 1] - p.y, m.nos[n, 2] - bloco.altura
            escravo[3 * n] = [(g0, 1.0), (g0 + 4, dz), (g0 + 5, -dy)]
            escravo[3 * n + 1] = [(g0 + 1, 1.0), (g0 + 5, dx), (g0 + 3, -dz)]
            escravo[3 * n + 2] = [(g0 + 2, 1.0), (g0 + 3, dy), (g0 + 4, -dx)]
    molas: list = []                       # (gl reduzido, k)
    rigido = all(e.k_axial() is None for e in bloco.estacas)
    if not rigido and any(e.k_axial() is None for e in bloco.estacas):
        raise ValueError(f"{bloco.id}: informe a rigidez axial de todas as estacas ou de nenhuma (apoio rígido)")
    info_estacas = {}
    for e in bloco.estacas:
        nos_e = _nos_estaca(m, fundo, e)
        if len(nos_e) < 3:
            raise ValueError(f"{bloco.id}: estaca {e.id} sem nós suficientes na malha")
        g0 = nred
        nred += 3
        mestres_estaca[e.id] = g0
        for n in nos_e:
            if 3 * n + 2 in escravo:
                raise ValueError(f"{bloco.id}: estaca {e.id} sob a seção de um pilar com h nulo")
            donos[n] = (e.x, e.y)
            dx, dy = m.nos[n, 0] - e.x, m.nos[n, 1] - e.y
            escravo[3 * n + 2] = [(g0, 1.0), (g0 + 1, dy), (g0 + 2, -dx)]
        kv = PENALIDADE * E if rigido else e.k_axial()
        molas.append((g0, kv))
        if e.rigidez_rotacao:
            molas += [(g0 + 1, e.rigidez_rotacao), (g0 + 2, e.rigidez_rotacao)]
        centro = min(nos_e, key=lambda n: math.hypot(m.nos[n, 0] - e.x, m.nos[n, 1] - e.y))
        kt = e.rigidez_transversal or KT_FRACA * E * e.diametro
        na_diagonal += [(3 * centro, kt), (3 * centro + 1, kt)]
        info_estacas[e.id] = (centro, kt, kv)

    # matriz de transformação: gl livres numerados em sequência, depois os mestres
    livres = [g for g in range(3 * nn) if g not in escravo]
    col = {g: c for c, g in enumerate(livres)}
    nl = len(livres)
    mest = {g: nl + (g - 3 * nn) for g in range(3 * nn, nred)}
    li, co, va = [], [], []
    for g in range(3 * nn):
        if g in escravo:
            for gm, c in escravo[g]:
                if abs(c) > 0:
                    li.append(g); co.append(mest[gm]); va.append(c)
        else:
            li.append(g); co.append(col[g]); va.append(1.0)
    ntot = nl + (nred - 3 * nn)
    T = sparse.csr_matrix((va, (li, co)), shape=(3 * nn, ntot))
    K = _somar_na_diagonal(K, na_diagonal)
    Kr = _somar_na_diagonal(_congruente(T, K), [(mest[g], k) for g, k in molas])
    return Sistema(bloco, m, E, nu, K, Kr, T, mest, mestres_pilar, mestres_estaca, rigido, donos, f_peso,
                   peso, info_estacas)


CAIXA_GROSSA = (0.50, 0.50, 0.40)     # m, caixas do espaço grosso (ensaio de 27/11/2026: VF-07 de 4322 para 316 iterações)


def base_grossa(s: Sistema, caixa: tuple = CAIXA_GROSSA):
    """Base Z do espaço grosso: os 6 modos de corpo rígido (translações e rotações) de cada caixa da malha, nos gl
    reduzidos (nós livres pelas coordenadas, mestres pelo ponto do pilar ou da estaca). É a decomposição por agregados
    da elasticidade (agregação suavizada sem a suavização; Vaněk, Mandel e Brezina, Computing 56, 1996): os modos de
    baixa energia do bloco sobre molas fracas, que travam o Jacobi, saem da correção grossa."""
    m = s.malha
    n = s.Kr.shape[0]
    Tc = s.T.tocsc()
    nl = n - len(s.mest)
    P = np.zeros((n, 3))
    comp = np.zeros(n, dtype=np.int64)
    g = Tc.indices[Tc.indptr[:nl]]                       # coluna livre c -> gl completo (uma entrada 1)
    P[:nl] = m.nos[g // 3]
    comp[:nl] = g % 3
    pil = {p.id: p for p in s.bloco.pilares}
    for pid, g0 in s.mestres_pilar.items():
        c = s.mest[g0]
        P[c:c + 6] = (pil[pid].x, pil[pid].y, s.bloco.altura)
        comp[c:c + 6] = range(6)
    est = {e.id: e for e in s.bloco.estacas}
    for eid, g0 in s.mestres_estaca.items():
        c = s.mest[g0]
        P[c:c + 3] = (est[eid].x, est[eid].y, 0.0)
        comp[c:c + 3] = (2, 3, 4)                          # w, θx, θy
    idx = np.floor((P - P.min(axis=0)) / np.asarray(caixa, float)).astype(np.int64)
    _chaves, caixa_de = np.unique(idx, axis=0, return_inverse=True)
    caixa_de = caixa_de.ravel()
    nb = int(caixa_de.max()) + 1
    cont = np.bincount(caixa_de, minlength=nb).astype(float)
    centro = np.column_stack([np.bincount(caixa_de, P[:, k], nb) / cont for k in range(3)])
    x, y, z = (P - centro[caixa_de]).T
    um, zero = np.ones(n), np.zeros(n)
    # valor de cada modo (Tx, Ty, Tz, Rx, Ry, Rz) no gl, pela componente: u, v, w (translação + rotação × r) e θ
    tabela = {0: (um, zero, zero, zero, z, -y), 1: (zero, um, zero, -z, zero, x), 2: (zero, zero, um, y, -x, zero),
              3: (zero, zero, zero, um, zero, zero), 4: (zero, zero, zero, zero, um, zero),
              5: (zero, zero, zero, zero, zero, um)}
    linhas, colunas, valores = [], [], []
    for c_, modos in tabela.items():
        sel = np.flatnonzero(comp == c_)
        for k, v in enumerate(modos):
            vv = v[sel]
            nz = vv != 0
            linhas.append(sel[nz])
            colunas.append(6 * caixa_de[sel[nz]] + k)
            valores.append(vv[nz])
    return sparse.csr_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))),
                             shape=(n, 6 * nb))


PIVO_MINIMO = 1e-10            # menor pivô de E sobre o maior, para a fatoração esparsa


class _InversaEsparsa:
    """E⁻¹ pela fatoração esparsa (SuperLU no modo simétrico), usada como matriz: `inv @ R`. `inversa(E)` devolve None se
    E tem modo sem rigidez (pivô desprezível)."""

    def __init__(self, E, fatores):
        self.E, self.fatores = E, fatores

    @classmethod
    def inversa(cls, E):
        from scipy.sparse.linalg import splu

        from estructo.analitico.solver.nucleo import pivos_da_lu
        try:
            f = splu(E, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        except RuntimeError:                                 # singular
            return None
        pivos = pivos_da_lu(f)
        return cls(E, f) if pivos.min() > PIVO_MINIMO * pivos.max() else None

    def __matmul__(self, R):
        return self.fatores.solve(np.asarray(R, dtype=float))

    def __reduce__(self):                                    # os fatores do SuperLU não viajam entre processos
        return _InversaEsparsa.inversa, (self.E,)


def espaco_grosso(K, Z):
    """(Z, E⁻¹) com E = Zᵀ·K·Z. PG.62 (24/12/2026): cada caixa só encosta nas vizinhas e E é quase toda nula (1,6 % no bloco
    de 24 estacas da OBRA-7, 8.208 modos): fatorada esparsa em 0,6 s, em vez de 140 s da decomposição em autovalores
    da matriz cheia. É só o pré-condicionador: a solução continua a do sistema inteiro, com a mesma tolerância. Com modo
    de caixa sem rigidez, a pseudo-inversa de antes, que deixa esses modos de fora."""
    E = _congruente(Z, K)
    inv = _InversaEsparsa.inversa(((E + E.T) * 0.5).tocsc())
    if inv is not None:
        return Z, inv
    w, V = np.linalg.eigh(E.toarray())
    ok = w > w.max() * 1e-12
    return Z, (V[:, ok] / w[ok]) @ V[:, ok].T


def forcas_reduzidas(s: Sistema, carga: Carregamento) -> np.ndarray:
    """Vetor de cargas reduzido do carregamento: peso próprio (fator da carga) e os esforços dos pilares."""
    Fr = s.T.T @ (s.f_peso * fator_do_peso(s.bloco, carga)) if carga.com_peso_proprio else np.zeros(s.Kr.shape[0])
    Fr = np.array(Fr, dtype=float)
    for p in s.bloco.pilares:
        es = carga.esforcos.get(p.id)
        if es is None:
            continue
        g0 = s.mest[s.mestres_pilar[p.id]]
        Fr[g0:g0 + 6] += [es.Vx, es.Vy, -es.N, es.Mx, es.My, es.T]
    return Fr


def resultado(s: Sistema, ur: np.ndarray, carga: Carregamento, com_tensoes: bool = True) -> ResultadoSolido:
    """O `ResultadoSolido` de um carregamento a partir dos deslocamentos reduzidos `ur` (de `resolver` ou da
    superposição dos unitários, `unitarios`). `com_tensoes=False` deixa o campo de tensões vazio (só reações e
    resultantes de seção, que não precisam dele)."""
    m, E = s.malha, s.modulo
    u = s.T @ ur
    volume = tuple(fator_do_peso(s.bloco, carga) * v for v in s.peso) if carga.com_peso_proprio else (0.0, 0.0, 0.0)
    reac = {}
    tot = np.zeros(3)
    for e in s.bloco.estacas:
        g0 = s.mest[s.mestres_estaca[e.id]]
        centro, kt, kv = s.estacas[e.id]
        Rz = -kv * ur[g0]
        Rx, Ry = -kt * u[3 * centro], -kt * u[3 * centro + 1]
        reac[e.id] = (float(Rx), float(Ry), float(Rz))
        tot += (Rx, Ry, Rz)
    F = s.f_peso * fator_do_peso(s.bloco, carga) if carga.com_peso_proprio else np.zeros(3 * len(m.nos))
    cargas = np.array([F[0::3].sum(), F[1::3].sum(), F[2::3].sum()])
    for es in carga.esforcos.values():
        cargas += (es.Vx, es.Vy, -es.N)
    residuo = float(np.linalg.norm(cargas + tot) / max(np.linalg.norm(cargas), 1e-9))
    sig = tensoes_nos(m, u, E, s.nu) if com_tensoes else np.zeros((0, 6))
    avisos = []
    if s.rigido:
        avisos.append("estacas como apoio rígido (rigidez axial não informada): as reações dependem só da rigidez "
                      "do bloco (D-438)")
    return ResultadoSolido(s.bloco, m, E, s.nu, u, sig, reac, residuo, "rígido" if s.rigido else "molas", avisos,
                           volume, s.donos)


def calcular(bloco: Bloco, carga: Carregamento, passo: float | None = None, modulo: float | None = None,
             nu: float = NU, extras: tuple = ((), ())) -> ResultadoSolido:
    s = preparar(bloco, passo, modulo, nu, extras)
    return resultado(s, resolver(s.Kr, forcas_reduzidas(s, carga), grosso=s.grosso()), carga)


TERMOS_EM_FIOS = 2_000_000          # abaixo disso o produto leva milissegundos e a divisão em fios não compensa


class _Produto:
    """K·P (csr × várias colunas) com as linhas divididas em fios (PG.61): cada linha do resultado é a mesma soma do
    `K @ P` do scipy, que faz tudo num núcleo só; a conta em C solta o GIL. Com matriz pequena, o próprio `K @ P`."""

    def __init__(self, K, k: int):
        import os
        self.K, self.k = K, k
        fios = min(4, os.cpu_count() or 1)
        self.fios = None
        if K.nnz < TERMOS_EM_FIOS or fios < 2 or K.data.dtype != np.float64:
            return
        from concurrent.futures import ThreadPoolExecutor
        lim = np.searchsorted(K.indptr, np.linspace(0, K.nnz, fios + 1))
        lim[0], lim[-1] = 0, K.shape[0]
        self.partes = [(int(a), int(b)) for a, b in zip(lim, lim[1:]) if b > a]
        self.fios = ThreadPoolExecutor(fios)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.fios is not None:
            self.fios.shutdown()

    def __call__(self, P):
        if self.fios is None:
            return self.K @ P
        P = np.ascontiguousarray(P).ravel()
        Q = np.zeros((self.K.shape[0], self.k))
        list(self.fios.map(lambda ab: self._parte(P, Q, *ab), self.partes))
        return Q

    def _parte(self, P, Q, a: int, b: int) -> None:
        from scipy.sparse import _sparsetools as st
        K = self.K
        st.csr_matvecs(b - a, K.shape[1], self.k, K.indptr[a:b + 1], K.indices, K.data, P, Q[a:b].ravel())


def resolver_varios(K, F: np.ndarray, rtol: float = 1e-12, grosso=None) -> np.ndarray:
    """K·U = F para várias colunas de uma vez: gradientes conjugados com Jacobi, uma iteração por coluna em paralelo
    (o produto K·P de várias colunas custa pouco mais que o de uma). Coluna que não converge vai ao `resolver`."""
    K = K.tocsr()
    F = np.asarray(F, float)
    if F.ndim == 1:
        return resolver(K, F, grosso)
    n, k = F.shape
    d = K.diagonal()
    if not np.all(d > 0):
        return np.column_stack([resolver(K, F[:, j]) for j in range(k)])
    U = np.zeros((n, k))
    nf = np.linalg.norm(F, axis=0)
    alvo = rtol * np.maximum(nf, 1e-30)
    dinv = (1.0 / d)[:, None]

    def prec(R_):
        if grosso is None:
            return R_ * dinv
        Zg, Ei = grosso
        return R_ * dinv + Zg @ (Ei @ (Zg.T @ R_))
    R = np.array(F, dtype=float, order="C", copy=True)
    Z = prec(R)
    P = Z.copy()
    rz = np.einsum("ij,ij->j", R, Z)
    produto = _Produto(K, k)
    ativo = (nf > 0).astype(float)            # coluna convergida fica parada (passo nulo), sem copiar colunas
    with produto:
        for _ in range(20 * n):
            if not ativo.any():
                break
            Q = produto(P)
            pq = np.einsum("ij,ij->j", P, Q)
            a = np.where(ativo > 0, rz / np.where(pq != 0, pq, 1.0), 0.0)
            U += P * a
            R -= Q * a
            nr = np.sqrt(np.einsum("ij,ij->j", R, R))
            Z = prec(R)
            rz_novo = np.einsum("ij,ij->j", R, Z)
            beta = np.where(ativo > 0, rz_novo / np.where(rz != 0, rz, 1.0), 0.0)
            P = Z + P * beta
            rz = rz_novo
            ativo[nr <= alvo] = 0.0
    for j in range(k):
        if nf[j] > 0 and np.linalg.norm(K @ U[:, j] - F[:, j]) > 1e-9 * nf[j]:
            U[:, j] = resolver(K, F[:, j], grosso)
    return U


def unitarios(s: Sistema, componentes, peso: bool) -> tuple[np.ndarray, list]:
    """Deslocamentos reduzidos dos carregamentos unitários: o peso próprio (fator 1), se `peso`, e cada (pilar,
    componente) de `componentes` (0 Vx, 1 Vy, 2 N, 3 Mx, 4 My, 5 T, valor 1 kN ou kN·m, N de compressão). Devolve
    (U, chaves), com a coluna j de U para chaves[j] ("peso" ou (pilar, componente))."""
    chaves = (["peso"] if peso else []) + list(componentes)
    F = np.zeros((s.Kr.shape[0], len(chaves)))
    for j, c in enumerate(chaves):
        if c == "peso":
            F[:, j] = s.T.T @ s.f_peso
        else:
            p, k = c
            F[s.coluna_pilar(p, k), j] = -1.0 if k == 2 else 1.0
    return resolver_varios(s.Kr, F, grosso=s.grosso()), chaves


def coeficientes(chaves: list, carga: Carregamento, bloco: Bloco | None = None) -> np.ndarray:
    """Fatores da superposição dos unitários (`unitarios`) que dão o carregamento."""
    c = np.zeros(len(chaves))
    for j, k in enumerate(chaves):
        if k == "peso":
            c[j] = (carga.fator_peso_proprio if bloco is None else fator_do_peso(bloco, carga)) \
                if carga.com_peso_proprio else 0.0
        else:
            es = carga.esforcos.get(k[0])
            if es is not None:
                c[j] = (es.Vx, es.Vy, es.N, es.Mx, es.My, es.T)[k[1]]
    return c


# ------------------------------------------------------------------------------------------------ seção
@dataclass
class Secao:
    eixo: str                     # "x": plano x = posição (normal +x); "y": plano y = posição
    posicao: float
    normal: float                 # kN, ∫σn dA (tração > 0)
    cortante: float               # kN, ∫τnz dA (vertical)
    cortante_h: float             # kN, ∫τn,t dA (horizontal, no plano)
    momento: float                # kN·m, −∫σn·(z − z̄) dA: positivo traciona o fundo
    tracao: float                 # kN, ∫ max(σn, 0) dA
    z_tracao: float               # m, centroide da tração
    compressao: float             # kN, ∫ min(σn, 0) dA (≤ 0)
    z_compressao: float
    area: float
    z_centro: float
    pontos: np.ndarray            # (n, 3): (t, z, σn) para o desenho da seção (t = coordenada no plano)
    campo: np.ndarray             # (n, 6): tensões completas nos mesmos pontos
    tracao_inferior: float = 0.0  # kN, ∫ max(σn, 0) dA só abaixo de z̄ (o tirante do fundo, Q.5g B4)


def _forcas_na_linha(r: ResultadoSolido, a: int, il: int, faixa) -> tuple[np.ndarray, float]:
    """Forças que o corte na linha il da malha (direção a) transmite à parte do lado positivo (Σ e na linha) e o z do
    centro da seção. Em cada nó do plano: força interna Ke·ue − f_volume dos elementos do lado positivo; num nó
    escravo de pilar ou estaca (carga externa no próprio plano), a carga fica com o lado do centro do pilar/estaca:
    centro do lado negativo → elementos positivos; do lado positivo → −(elementos negativos); centro no plano → média.
    Equilíbrio exato da parte isolada (método das forças nodais, como os «section cuts» dos programas de MEF).

    Com `r.u` de várias colunas (n, k) e `r.volume` (k, 3), as forças saem por coluna: F (nós, 4, k), com o z na
    linha 3 (superposição dos unitários, `unitarios`)."""
    m = r.malha
    b = 1 - a
    linhas = (m.xs, m.ys)[a]
    x0 = linhas[il]
    ws, _, ns = _derivadas_gauss()
    U = r.u if r.u.ndim == 2 else r.u[:, None]
    k = U.shape[1]
    vol = np.asarray(r.volume, float).reshape(-1, 3)
    if len(vol) == 1 and k > 1:
        vol = np.repeat(vol, k, axis=0)
    pesos = (ns * ws[:, None]).sum(axis=0)
    fpos: dict = {}
    fneg: dict = {}
    area = mz = 0.0
    cache_k: dict = {}
    for e in range(len(m.elementos)):
        i = m.celulas[e][a]
        if i not in (il, il - 1):
            continue
        tam = m.tamanho(e)
        org = m.origem(e)
        if faixa is not None and (org[b] < faixa[0] - TOL or org[b] + tam[b] > faixa[1] + TOL):
            continue
        chave = tuple(round(v, 9) for v in tam)
        Ke = cache_k.get(chave)
        if Ke is None:
            Ke = cache_k[chave] = rigidez_caixa(*tam, r.modulo, r.nu)
        gl = (3 * m.elementos[e][:, None] + np.arange(3)).ravel()
        fv = (pesos * tam[0] * tam[1] * tam[2] / 8)[:, None, None] * vol.T[None, :, :]      # (20, 3, k)
        f = (Ke @ U[gl]).reshape(20, 3, k) - fv
        alvo = fpos if i == il else fneg
        if i == il:
            area += tam[b] * tam[2]
            mz += tam[b] * tam[2] * (org[2] + tam[2] / 2)
        for kk, n in enumerate(m.elementos[e]):
            if abs(m.nos[n, a] - x0) < TOL:
                alvo[n] = alvo.get(n, 0.0) + f[kk]
    if area == 0.0:                                    # última linha: só há o lado negativo
        for e in range(len(m.elementos)):
            if m.celulas[e][a] == il - 1:
                tam, org = m.tamanho(e), m.origem(e)
                if faixa is not None and (org[b] < faixa[0] - TOL or org[b] + tam[b] > faixa[1] + TOL):
                    continue
                area += tam[b] * tam[2]
                mz += tam[b] * tam[2] * (org[2] + tam[2] / 2)
    zc = mz / area if area > 0 else 0.0
    linhas_f = []
    zero = np.zeros((3, k))
    for n in set(fpos) | set(fneg):
        fp = fpos.get(n, zero)
        fn = fneg.get(n, zero)
        dono = r.donos.get(n)
        if dono is None or not fpos:
            f = fp if fpos else -fn
            if dono is None and fpos and fneg:
                f = (fp - fn) / 2                      # sem carga externa no nó: fp = −fn (média só limpa o resíduo)
        else:
            c = dono[a] - x0
            f = fp if c < -TOL else (-fn if c > TOL else (fp - fn) / 2)
        linhas_f.append(np.vstack([f, np.full((1, k), m.nos[n, 2])]))
    F = np.array(linhas_f) if linhas_f else np.zeros((0, 4, k))
    if r.u.ndim == 1:
        F = F[:, :, 0]
    return F, zc


def _resultantes(F: np.ndarray, a: int, zc: float):
    """(normal, cortante vertical, cortante horizontal, momento) da face positiva a partir das forças sobre a parte
    positiva (a face dela tem normal −eixo: σn·dA = −Fn). Com F (nós, 4, k), cada resultante é um vetor de k."""
    if len(F) == 0:
        return (0.0, 0.0, 0.0, 0.0) if F.ndim == 2 else tuple(np.zeros(F.shape[2]) for _ in range(4))
    fn, fh = (F[:, 0], F[:, 1]) if a == 0 else (F[:, 1], F[:, 0])
    saida = (-fn.sum(axis=0), -F[:, 2].sum(axis=0), -fh.sum(axis=0), (fn * (F[:, 3] - zc)).sum(axis=0))
    return tuple(float(v) for v in saida) if F.ndim == 2 else saida


def resultantes(r: ResultadoSolido, eixo: str, posicao: float,
                faixa: tuple[float, float] | None = None):
    """(normal, cortante vertical, cortante horizontal, momento) da seção, como em `secao`, sem o campo de tensões
    (para varreduras). Com `r.u` de várias colunas, cada resultante é um vetor (uma por coluna)."""
    m = r.malha
    a = "xy".index(eixo)
    linhas = (m.xs, m.ys)[a]
    if not linhas[0] - TOL <= posicao <= linhas[-1] + TOL:
        raise ValueError("seção fora do bloco")
    il = int(np.argmin(np.abs(linhas - posicao)))
    if abs(linhas[il] - posicao) < TOL:
        F, zc = _forcas_na_linha(r, a, il, faixa)
        return _resultantes(F, a, zc)
    i1 = int(np.searchsorted(linhas, posicao))
    F0, z0 = _forcas_na_linha(r, a, i1 - 1, faixa)
    F1, z1 = _forcas_na_linha(r, a, i1, faixa)
    s_ = (posicao - linhas[i1 - 1]) / (linhas[i1] - linhas[i1 - 1])
    r0, r1 = _resultantes(F0, a, z0), _resultantes(F1, a, z1)
    if r.u.ndim == 1:
        return tuple(float((1 - s_) * x0 + s_ * x1) for x0, x1 in zip(r0, r1))
    return tuple((1 - s_) * x0 + s_ * x1 for x0, x1 in zip(r0, r1))


def secao(r: ResultadoSolido, eixo: str, posicao: float, faixa: tuple[float, float] | None = None) -> Secao:
    """Seção vertical no plano `eixo` = posição (x ou y), opcionalmente só na faixa [t0, t1] da outra coordenada.

    Resultantes (normal, cortantes, momento) pelas forças nodais da parte isolada (`_forcas_na_linha`): equilíbrio
    exato numa linha da malha; entre duas linhas, interpolação linear das resultantes das duas. O desenho da seção
    (pontos, campo) e a divisão tração/compressão com os seus centroides vêm das tensões nos pontos de Gauss 3 × 3 das
    faces cortadas (lado positivo do plano; o negativo na última linha): as tensões do MEF são descontínuas entre
    elementos e singulares na borda da placa do pilar, por isso não entram nas resultantes."""
    m = r.malha
    D = matriz_d(r.modulo, r.nu)
    a = "xy".index(eixo)
    b = 1 - a
    linhas = (m.xs, m.ys)[a]
    if not linhas[0] - TOL <= posicao <= linhas[-1] + TOL:
        raise ValueError("seção fora do bloco")
    N, V, Vh, M = resultantes(r, eixo, posicao, faixa)
    g, w = _G3
    area = mz = 0.0
    dados = []
    for e in range(len(m.elementos)):
        i = m.celulas[e][a]
        lo, hi = linhas[i], linhas[i + 1]
        if not (lo - TOL <= posicao < hi - TOL or (abs(posicao - hi) < TOL and i == len(linhas) - 2)):
            continue
        tam = m.tamanho(e)
        org = m.origem(e)
        if faixa is not None:
            t0, t1 = org[b], org[b] + tam[b]
            if t1 <= faixa[0] + TOL or t0 >= faixa[1] - TOL:
                continue
        xi = 2 * (posicao - lo) / (hi - lo) - 1
        esc = np.array([2 / tam[0], 2 / tam[1], 2 / tam[2]])
        gl = (3 * m.elementos[e][:, None] + np.arange(3)).ravel()
        ue = r.u[gl]
        jac = tam[b] * tam[2] / 4
        for p_ in range(3):
            for q_ in range(3):
                nat = np.zeros(3)
                nat[a], nat[b], nat[2] = xi, g[p_], g[q_]
                t = org[b] + (g[p_] + 1) * tam[b] / 2
                if faixa is not None and not faixa[0] - TOL <= t <= faixa[1] + TOL:
                    continue
                z = org[2] + (g[q_] + 1) * tam[2] / 2
                s = D @ (matriz_b(forma(nat)[1] * esc) @ ue)
                sn = s[0] if a == 0 else s[1]
                peso = w[p_] * w[q_] * jac
                dados.append((t, z, sn, peso, *s))
                area += peso
                mz += z * peso
    if not dados:
        raise ValueError("seção sem elementos")
    d = np.array(dados)
    zc = mz / area
    z_, sn_, pe_ = d[:, 1], d[:, 2], d[:, 3]
    tr = np.clip(sn_, 0, None) * pe_
    cp = np.clip(sn_, None, 0) * pe_
    T = float(tr.sum())
    C = float(cp.sum())
    return Secao(eixo, posicao, N, V, Vh, M, T,
                 float((tr * z_).sum() / T) if T > 0 else float("nan"), C,
                 float((cp * z_).sum() / C) if C < 0 else float("nan"), float(area), float(zc),
                 np.column_stack([d[:, 0], z_, sn_]), d[:, 4:10], float(tr[z_ < zc].sum()))


def resultado_unitarios(s: Sistema, U: np.ndarray, chaves: list) -> ResultadoSolido:
    """Os unitários como um `ResultadoSolido` de várias colunas (u (n, k), volume (k, 3)), para as resultantes de seção
    de todos de uma vez (`resultantes`); sem tensões nem reações (essas pelas `reacoes_unitarias`)."""
    volume = np.array([s.peso if c == "peso" else (0.0, 0.0, 0.0) for c in chaves], float)
    return ResultadoSolido(s.bloco, s.malha, s.modulo, s.nu, s.T @ U, np.zeros((0, 6)), {}, 0.0,
                           "rígido" if s.rigido else "molas", [], volume, s.donos)


def reacoes_unitarias(s: Sistema, U: np.ndarray) -> dict:
    """id da estaca -> (3, k): (Rx, Ry, Rz) de cada unitário (Rz > 0 comprime a estaca), como em `resultado`."""
    out = {}
    for e in s.bloco.estacas:
        g0 = s.mest[s.mestres_estaca[e.id]]
        centro, kt, kv = s.estacas[e.id]
        ux = s.T[3 * centro] @ U
        uy = s.T[3 * centro + 1] @ U
        out[e.id] = np.vstack([-kt * np.ravel(ux), -kt * np.ravel(uy), -kv * U[g0]])
    return out
