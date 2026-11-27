"""Placa retangular de Kirchhoff para a haste entre contrafortes: engastada na base e no contraforte, livre no topo (Domingues, 1997, 1.2.3 e 3.5.2). Sem Streamlit.

Elementos finitos retangulares ACM, 12 graus de liberdade (Adini & Clough, 1960; Melosh, 1963; Zienkiewicz & Taylor, The Finite Element Method, v. 2), com a carga p(y) qualquer. Conferido com os coeficientes de Pinheiro (tipos 10 e 22, λ = 1,20) que Domingues transcreve e com os de Moliterno (1980, p. 115); as tabelas inteiras não estão à mão, por isso o cálculo não usa tabela (D-176).
"""
import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

NU = .2         # NBR 6118:2026, 8.2.9
_G = [(-np.sqrt(3 / 5), 5 / 9), (0., 8 / 9), (np.sqrt(3 / 5), 5 / 9)]
_CACHE = {}
_CACHE_MAX = 512


def _base(x, y):
    return np.array([1, x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3, x ** 3 * y, x * y ** 3])


def _dx(x, y):
    return np.array([0, 1, 0, 2 * x, y, 0, 3 * x * x, 2 * x * y, y * y, 0, 3 * x * x * y, y ** 3])


def _dy(x, y):
    return np.array([0, 0, 1, 0, x, 2 * y, 0, x * x, 2 * x * y, 3 * y * y, x ** 3, 3 * x * y * y])


def _curv(x, y):
    """Linhas: w_xx, w_yy, 2·w_xy."""
    return np.array([[0, 0, 0, 2, 0, 0, 6 * x, 2 * y, 0, 0, 6 * x * y, 0],
                     [0, 0, 0, 0, 0, 2, 0, 0, 2 * x, 6 * y, 0, 6 * x * y],
                     [0, 0, 0, 0, 2, 0, 0, 4 * x, 4 * y, 0, 6 * x * x, 6 * y * y]], dtype=float)


def _elemento(a, b, nu):
    """Rigidez por D = 1 e matriz que leva os graus de liberdade aos coeficientes. a, b: lados do elemento."""
    nos = [(0., 0.), (a, 0.), (a, b), (0., b)]
    C = np.array([f(x, y) for x, y in nos for f in (_base, _dx, _dy)])
    Ci = np.linalg.inv(C)
    E = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    K = np.zeros((12, 12))
    for gx, wx in _G:
        for gy, wy in _G:
            B = _curv((gx + 1) * a / 2, (gy + 1) * b / 2)
            K += wx * wy * a * b / 4 * B.T @ E @ B
    return Ci.T @ K @ Ci, Ci, E


def malha(Lx, Ly, n=16, n_max=64):
    """Elementos por lado: `n` no lado menor, e o outro na proporção, para o painel esbelto não perder o engaste."""
    r = max(Lx, Ly) / min(Lx, Ly)
    m = min(n_max, int(math.ceil(n * r)))
    return (n, m) if Lx <= Ly else (m, n)


def resolver(Lx, Ly, p, nx=None, ny=None, nu=NU, topo='livre', lado_esq='engaste', base='engaste'):
    """Lx: vão, com o lado direito sempre engastado; Ly: altura, y = 0 na base; p(y) (kPa). Momentos por metro, > 0 tracionando a face livre do muro (o vão), < 0 a face carregada (os engastes).
    `lado_esq`: 'engaste', painel interno; 'livre', o balanço da extremidade do muro. `topo` e `base` 'apoiado': só para conferir com as tabelas de viga de coroamento e base apoiada (Moliterno, 1980). Lado apoiado não é suportado: difere 9,5 % da tabela publicada, sem convergir para ela com a malha (D-176).
    Devolve, em módulo: `mx_apoio`, máximo no engaste lateral; `mx_meia`, nele a meia altura; `my_base`, máximo no engaste da base; `mx_vao` e `my_vao`, máximos positivos, `y_my_vao` na cota deste; `mx_centro` e `my_centro`, a meia altura e meio vão; `mx_topo`, no meio da borda do topo."""
    if lado_esq not in ('engaste', 'livre'):
        raise ValueError('Placa com lado apoiado não é suportada: só painel interno ou balanço de extremidade (D-176).')
    if nx is None or ny is None:
        nx, ny = malha(Lx, Ly)
    a, b = Lx / nx, Ly / ny
    pg = np.array([[float(p(j * b + (gy + 1) * b / 2)) for gy, _ in _G] for j in range(ny)])
    chave = (round(Lx, 9), round(Ly, 9), nx, ny, nu, topo, lado_esq, base, np.round(pg, 9).tobytes())
    if chave in _CACHE:
        return dict(_CACHE[chave])
    Ke, Ci, E = _elemento(a, b, nu)
    N = (nx + 1) * (ny + 1)
    ii, jj = np.meshgrid(np.arange(nx), np.arange(ny))
    ii, jj = ii.ravel(), jj.ravel()
    no = lambda i, j: j * (nx + 1) + i
    nos = np.stack((no(ii, jj), no(ii + 1, jj), no(ii + 1, jj + 1), no(ii, jj + 1)), axis=1)
    dof = (3 * nos[:, :, None] + np.arange(3)).reshape(len(ii), 12)
    K = coo_matrix((np.tile(Ke.ravel(), len(ii)), (np.repeat(dof, 12, axis=1).ravel(), np.tile(dof, (1, 12)).ravel())), shape=(3 * N, 3 * N)).tocsc()
    # carga consistente: ∫ p(y)·N dA, pelos coeficientes da base
    Fj = np.zeros((ny, 12))
    for iy, (gy, wy) in enumerate(_G):
        for gx, wx in _G:
            Fj += wx * wy * a * b / 4 * pg[:, iy, None] * (Ci.T @ _base((gx + 1) * a / 2, (gy + 1) * b / 2))
    f = np.zeros(3 * N)
    np.add.at(f, dof, Fj[jj])
    presos = set()
    for j in range(ny + 1):
        for i in range(nx + 1):
            if i == nx or (i == 0 and lado_esq == 'engaste') or (j == 0 and base == 'engaste'):
                presos.update(3 * no(i, j) + k for k in range(3))
            if j == 0 and base == 'apoiado':
                presos.update((3 * no(i, j), 3 * no(i, j) + 1))        # w e dw/dx
            if j == ny and topo == 'apoiado':
                presos.update((3 * no(i, j), 3 * no(i, j) + 1))        # w e dw/dx
    livres = np.array([k for k in range(3 * N) if k not in presos])
    w = np.zeros(3 * N)
    w[livres] = spsolve(K[livres][:, livres], f[livres])
    # momentos nos nós, média dos elementos vizinhos; a carga empurra w > 0: o vão tem m > 0, e os engastes m < 0. Com D = 1: os momentos não dependem de D
    cf = w[dof] @ Ci.T
    mx, my, cont = np.zeros(N), np.zeros(N), np.zeros(N)
    for k, (x_, y_) in enumerate(((0., 0.), (a, 0.), (a, b), (0., b))):
        M_ = -(E[:2, :2] @ _curv(x_, y_)[:2])
        m = cf @ M_.T
        np.add.at(mx, nos[:, k], m[:, 0])
        np.add.at(my, nos[:, k], m[:, 1])
        np.add.at(cont, nos[:, k], 1.)
    mx, my = (mx / cont).reshape(ny + 1, nx + 1), (my / cont).reshape(ny + 1, nx + 1)
    j_v, i_v = np.unravel_index(int(np.argmax(my[1:, :])), my[1:, :].shape)
    out = dict(mx_apoio=float(np.max(np.abs(mx[:, -1]))), mx_meia=float(abs(mx[ny // 2, -1])), my_base=float(np.max(np.abs(my[0, :]))),
               mx_vao=float(max(np.max(mx[1:-1, 1:-1]), 0.)), my_vao=float(max(np.max(my[1:, :]), 0.)), y_my_vao=float((j_v + 1) * b),
               mx_centro=float(mx[ny // 2, nx // 2]), my_centro=float(my[ny // 2, nx // 2]), mx_topo=float(mx[-1, nx // 2]))
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.clear()
    _CACHE[chave] = out
    return dict(out)
