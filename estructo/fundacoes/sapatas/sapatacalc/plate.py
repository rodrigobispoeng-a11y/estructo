"""Placa sobre molas de Winkler, por elementos finitos (sapata flexível), de espessura constante
ou variável por elemento (sapata trapezoidal: espessura no centro de cada elemento).

Elemento: retângulo de placa delgada (Kirchhoff) não conforme de 12 graus de liberdade (Adini,
Clough & Melosh, ACM), com w, ∂w/∂x e ∂w/∂y em cada nó; rigidez integrada por Gauss 3 × 3 (exata
para o polinômio do elemento). Malha uniforme: a matriz do elemento é calculada uma vez para
espessura unitária e multiplicada por h³ de cada elemento (D = E·h³/12(1 − ν²)).

Solo: uma mola vertical por nó, kv·área de influência, que só trabalha à compressão (iteração
retirando as molas tracionadas). O kv pode variar de nó para nó (molas calibradas pelo recalque do
meio contínuo).

Cargas dos pilares: pressão linear sobre a seção do pilar (N/A + M·e/I), integrada por pontos e
distribuída aos nós por pesos bilineares, o que preserva a força e o momento de cada pilar.

Convenções: x e y no plano, w para baixo, cargas para baixo positivas; Mx = −D(w,xx + ν·w,yy),
positivo com tração na face inferior. Unidades: m, kN, kPa.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu, spsolve

GAUSS3 = ((-np.sqrt(0.6), 5.0 / 9.0), (0.0, 8.0 / 9.0), (np.sqrt(0.6), 5.0 / 9.0))


def _base(x: float, y: float):
    """Polinômio do ACM e suas derivadas: P, Px, Py, Pxx, Pyy, Pxy (12 termos cada)."""
    p = np.array([1, x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3,
                  x ** 3 * y, x * y ** 3])
    px = np.array([0, 1, 0, 2 * x, y, 0, 3 * x * x, 2 * x * y, y * y, 0, 3 * x * x * y, y ** 3])
    py = np.array([0, 0, 1, 0, x, 2 * y, 0, x * x, 2 * x * y, 3 * y * y, x ** 3, 3 * x * y * y])
    pxx = np.array([0, 0, 0, 2, 0, 0, 6 * x, 2 * y, 0, 0, 6 * x * y, 0])
    pyy = np.array([0, 0, 0, 0, 0, 2, 0, 0, 2 * x, 6 * y, 0, 6 * x * y])
    pxy = np.array([0, 0, 0, 0, 1, 0, 0, 2 * x, 2 * y, 0, 3 * x * x, 3 * y * y])
    return p, px, py, pxx, pyy, pxy


def _inversa_c(a: float, b: float) -> np.ndarray:
    nos = ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b))
    c = []
    for x, y in nos:
        p, px, py, *_ = _base(x, y)
        c.extend([p, px, py])
    return np.linalg.inv(np.array(c, dtype=float))


def _matriz_d(e: float, h: float, nu: float) -> np.ndarray:
    d0 = e * h ** 3 / (12.0 * (1.0 - nu ** 2))
    return d0 * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1.0 - nu) / 2.0]])


def _curvaturas(x: float, y: float, cinv: np.ndarray) -> np.ndarray:
    """Matriz B (3 × 12): [w,xx; w,yy; 2·w,xy] em função dos graus de liberdade do elemento."""
    *_, pxx, pyy, pxy = _base(x, y)
    return np.vstack([pxx, pyy, 2.0 * pxy]) @ cinv


def rigidez_elemento(a: float, b: float, e: float, h: float, nu: float) -> np.ndarray:
    cinv = _inversa_c(a, b)
    dm = _matriz_d(e, h, nu)
    k = np.zeros((12, 12))
    for xi, wx in GAUSS3:
        for eta, wy in GAUSS3:
            x, y = a * (xi + 1.0) / 2.0, b * (eta + 1.0) / 2.0
            bm = _curvaturas(x, y, cinv)
            k += bm.T @ dm @ bm * wx * wy * a * b / 4.0
    return k


@dataclass
class Malha:
    largura: float      # m, direção x
    comprimento: float  # m, direção y
    nx: int
    ny: int

    @property
    def a(self) -> float:
        return self.largura / self.nx

    @property
    def b(self) -> float:
        return self.comprimento / self.ny

    @property
    def nos(self) -> int:
        return (self.nx + 1) * (self.ny + 1)

    def no(self, i: int, j: int) -> int:
        return j * (self.nx + 1) + i

    def coordenadas(self) -> np.ndarray:
        xs = np.linspace(-self.largura / 2.0, self.largura / 2.0, self.nx + 1)
        ys = np.linspace(-self.comprimento / 2.0, self.comprimento / 2.0, self.ny + 1)
        gx, gy = np.meshgrid(xs, ys)          # índice [j, i]
        return np.column_stack([gx.ravel(), gy.ravel()])

    def centros_elementos(self):
        """Coordenadas (x, y) do centro de cada elemento, na ordem j·nx + i."""
        xs = -self.largura / 2.0 + (np.arange(self.nx) + 0.5) * self.a
        ys = -self.comprimento / 2.0 + (np.arange(self.ny) + 0.5) * self.b
        gx, gy = np.meshgrid(xs, ys)
        return gx.ravel(), gy.ravel()

    def areas(self) -> np.ndarray:
        """Área de influência de cada nó (m²)."""
        fx = np.full(self.nx + 1, self.a)
        fx[[0, -1]] = self.a / 2.0
        fy = np.full(self.ny + 1, self.b)
        fy[[0, -1]] = self.b / 2.0
        return np.outer(fy, fx).ravel()


def malha_para(largura: float, comprimento: float, elementos_lado_maior: int) -> Malha:
    n = max(4, int(elementos_lado_maior))
    if largura >= comprimento:
        nx = n
        ny = max(4, round(n * comprimento / largura))
    else:
        ny = n
        nx = max(4, round(n * largura / comprimento))
    return Malha(largura, comprimento, nx, ny)


@dataclass
class CargaPilar:
    """Pilar sobre a placa (m, kN, kN·m), com a convenção de analysis.py (mão direita, z para
    cima): a resultante da carga fica em (x + my/n, y − mx/n)."""
    x: float
    y: float
    bx: float
    by: float
    n: float
    mx: float
    my: float


def cargas_nodais(malha: Malha, pilares: list[CargaPilar], pontos: int = 16) -> np.ndarray:
    """Forças verticais nos nós (kN)."""
    f = np.zeros(malha.nos)
    x0, y0 = -malha.largura / 2.0, -malha.comprimento / 2.0
    for p in pilares:
        u = (np.arange(pontos) + 0.5) / pontos - 0.5
        gx, gy = np.meshgrid(p.x + u * p.bx, p.y + u * p.by)
        gx, gy = gx.ravel(), gy.ravel()
        area = p.bx * p.by
        # inércias da própria amostra: o momento discreto reproduz exatamente Mx e My
        ix = np.sum((gx - p.x) ** 2) * area / gx.size
        iy = np.sum((gy - p.y) ** 2) * area / gy.size
        pres = p.n / area + p.my * (gx - p.x) / ix - p.mx * (gy - p.y) / iy
        forca = pres * area / gx.size
        # pontos fora da placa (pilar na divisa além da borda) ficam na borda
        sx = np.clip((gx - x0) / malha.a, 0.0, malha.nx - 1e-9)
        sy = np.clip((gy - y0) / malha.b, 0.0, malha.ny - 1e-9)
        i, j = np.floor(sx).astype(int), np.floor(sy).astype(int)
        r, s = sx - i, sy - j
        for di, dj, peso in ((0, 0, (1 - r) * (1 - s)), (1, 0, r * (1 - s)),
                             (1, 1, r * s), (0, 1, (1 - r) * s)):
            np.add.at(f, (j + dj) * (malha.nx + 1) + (i + di), forca * peso)
    return f


@dataclass
class ResultadoPlaca:
    malha: Malha
    coords: np.ndarray        # n × 2 (m)
    w: np.ndarray             # m, para baixo
    pressao: np.ndarray       # kPa, reação do solo (≥ 0)
    kv: np.ndarray            # kN/m³ em cada nó
    mx: np.ndarray            # kN·m/m nos nós
    my: np.ndarray
    mxy: np.ndarray
    contato: np.ndarray       # bool: mola comprimida
    iteracoes: int
    reacao_total: float       # kN
    carga_total: float        # kN
    convergiu: bool = True    # o conjunto de molas ativas estabilizou antes de max_iter (DET-7)


def _espessuras(malha: Malha, h) -> np.ndarray:
    h = np.asarray(h, dtype=float)
    return np.full(malha.nx * malha.ny, float(h)) if h.ndim == 0 else h


def _solucao(k, carga: np.ndarray, fatoracoes: dict | None) -> np.ndarray:
    """k·u = carga. Com `fatoracoes`, guarda a fatoração LU de cada matriz: as combinações e o
    recalque repetem as mesmas matrizes (mesma malha, molas e contato), e o SuperLU fatorado uma
    vez dá a mesma solução, número a número, do spsolve."""
    if fatoracoes is None:
        return spsolve(k, carga)
    chave = sha256(k.data.tobytes() + k.indices.tobytes() + k.indptr.tobytes()).digest()
    if chave not in fatoracoes:
        try:
            fatoracoes[chave] = splu(k)
        except RuntimeError:          # matriz singular: o spsolve avisa e devolve NaN
            return spsolve(k, carga)
    return fatoracoes[chave].solve(carga)


def resolver(malha: Malha, kv_nos: np.ndarray, forcas: np.ndarray, e: float, h,
             nu: float = 0.2, max_iter: int = 50, fatoracoes: dict | None = None) -> ResultadoPlaca:
    """Resolve a placa sobre molas só de compressão. kv_nos em kN/m³, forcas em kN; h é a
    espessura (m), única ou uma por elemento (ordem j·nx + i). `fatoracoes`: dicionário em que
    as fatorações das matrizes ficam guardadas para as chamadas seguintes (ver _solucao)."""
    ke1 = rigidez_elemento(malha.a, malha.b, e, 1.0, nu)
    he = _espessuras(malha, h)
    ndof = 3 * malha.nos
    linhas, colunas, valores = [], [], []
    for j in range(malha.ny):
        for i in range(malha.nx):
            nos = (malha.no(i, j), malha.no(i + 1, j), malha.no(i + 1, j + 1), malha.no(i, j + 1))
            dofs = np.array([3 * n + k for n in nos for k in range(3)])
            linhas.append(np.repeat(dofs, 12))
            colunas.append(np.tile(dofs, 12))
            valores.append(ke1.ravel() * he[j * malha.nx + i] ** 3)
    kp = coo_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))),
                    shape=(ndof, ndof)).tocsr()
    molas = kv_nos * malha.areas()
    carga = np.zeros(ndof)
    carga[0::3] = forcas
    ativo = np.ones(malha.nos, dtype=bool)
    w = np.zeros(malha.nos)
    it = 0
    convergiu = False
    for it in range(1, max_iter + 1):
        diag = np.zeros(ndof)
        diag[0::3] = np.where(ativo, molas, 0.0)
        # mola mínima nos nós soltos evita a matriz singular sem mudar o resultado
        diag[0::3] += np.where(ativo, 0.0, molas * 1e-9)
        k = kp + coo_matrix((diag, (np.arange(ndof), np.arange(ndof))), shape=(ndof, ndof))
        u = _solucao(k.tocsc(), carga, fatoracoes)
        w = u[0::3]
        novo = w > 0.0
        if np.array_equal(novo, ativo):
            convergiu = True
            break
        if not novo.any():
            raise ValueError("A placa perdeu o contato com o solo: confira as cargas e os "
                             "momentos dos pilares.")
        ativo = novo
    pressao = np.where(ativo, kv_nos * np.maximum(w, 0.0), 0.0)
    mx, my, mxy = _momentos(malha, u, e, h, nu)
    return ResultadoPlaca(malha, malha.coordenadas(), w, pressao, kv_nos, mx, my, mxy, ativo, it,
                          float(np.sum(pressao * malha.areas())), float(np.sum(forcas)), convergiu)


def _momentos(malha: Malha, u: np.ndarray, e: float, h, nu: float):
    """Momentos por unidade de largura nos nós: média dos valores dos elementos vizinhos,
    avaliados em cada canto do elemento."""
    cinv = _inversa_c(malha.a, malha.b)
    dm1 = _matriz_d(e, 1.0, nu)
    he = _espessuras(malha, h)
    cantos = ((0.0, 0.0), (malha.a, 0.0), (malha.a, malha.b), (0.0, malha.b))
    bs = [_curvaturas(x, y, cinv) for x, y in cantos]
    soma = np.zeros((malha.nos, 3))
    cont = np.zeros(malha.nos)
    for j in range(malha.ny):
        for i in range(malha.nx):
            nos = (malha.no(i, j), malha.no(i + 1, j), malha.no(i + 1, j + 1), malha.no(i, j + 1))
            ue = np.concatenate([u[3 * n:3 * n + 3] for n in nos])
            dm = dm1 * he[j * malha.nx + i] ** 3
            for k, n in enumerate(nos):
                curv = bs[k] @ ue                  # [w,xx, w,yy, 2w,xy]
                soma[n] += -(dm @ curv)            # [Mx, My, Mxy]
                cont[n] += 1
    m = soma / cont[:, None]
    return m[:, 0], m[:, 1], m[:, 2]


def wood_armer(mx: np.ndarray, my: np.ndarray, mxy: np.ndarray):
    """Momentos de cálculo de Wood & Armer (1968), em módulo: (inferior x, inferior y,
    superior x, superior y), kN·m/m."""
    amxy = np.abs(mxy)
    # face inferior (momentos positivos)
    ix, iy = mx + amxy, my + amxy
    with np.errstate(divide="ignore", invalid="ignore"):
        c1 = ix < 0
        iy = np.where(c1, my + np.abs(np.divide(mxy ** 2, mx, out=np.zeros_like(mx),
                                                    where=mx != 0)), iy)
        ix = np.where(c1, 0.0, ix)
        c2 = iy < 0
        ix = np.where(c2, mx + np.abs(np.divide(mxy ** 2, my, out=np.zeros_like(my),
                                                    where=my != 0)), ix)
        iy = np.where(c2, 0.0, iy)
        ix, iy = np.maximum(ix, 0.0), np.maximum(iy, 0.0)
        # face superior (momentos negativos)
        sx, sy = mx - amxy, my - amxy
        c3 = sx > 0
        sy = np.where(c3, my - np.abs(np.divide(mxy ** 2, mx, out=np.zeros_like(mx),
                                                    where=mx != 0)), sy)
        sx = np.where(c3, 0.0, sx)
        c4 = sy > 0
        sx = np.where(c4, mx - np.abs(np.divide(mxy ** 2, my, out=np.zeros_like(my),
                                                    where=my != 0)), sx)
        sy = np.where(c4, 0.0, sy)
        sx, sy = np.maximum(-sx, 0.0), np.maximum(-sy, 0.0)
    return ix, iy, sx, sy
