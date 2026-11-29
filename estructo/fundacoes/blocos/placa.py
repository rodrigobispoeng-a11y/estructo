"""Q.3d: R4, placa sobre molas (proposta, seção 2; ADR-0010, alternativa B.1). Sem Qt; kN, m, kPa.

Porta do elemento de placa do SapataCalc (`sapcalc/plate.py`, já testado na família), adaptada ao bloco sobre
estacas:
- Elemento: retângulo de placa delgada de Kirchhoff, não conforme, de 12 graus de liberdade (Adini e Clough, 1961;
  Melosh, 1963: "ACM"), com w, ∂w/∂x e ∂w/∂y por nó; rigidez por Gauss 3 × 3, exata para o polinômio do elemento;
  D = E·h³/(12·(1 − ν²)), ν = 0,2 (NBR 6118, 8.2.9), E = Ecs pelo fck (8.2.8) se não for dado. Convenção do SapataCalc:
  w para baixo, carga para baixo positiva. A placa delgada não tem deformação por cortante, relevante no bloco
  espesso: a placa espessa MITC4 é o passo seguinte (Q.7, ADR-0012).
- Malha retangular não uniforme: linhas pelos eixos das estacas e pelos vértices do contorno, subdivididas até o
  passo (padrão provisório h/2, a aferir pelo Q.3f). Contorno não retangular: o elemento cortado pelo contorno entra
  com a rigidez multiplicada pela fração de área dentro do bloco (aproximação; exata no contorno retangular).
- Estacas: mola vertical k (D-207) no nó do eixo; a rigidez tem de ser informada em valor absoluto, como no R3.
- Pilares: pressão linear sobre a seção, p = a + b·dx + c·dy, com a, b, c resolvidos na própria amostra de pontos para
  dar exatamente N, Mx e My (com a transferência da força horizontal ao plano das cabeças, (h − z)·(−Vy, Vx), como no
  R1); cada ponto vai aos nós do retângulo que o contém com os pesos bilineares, que preservam a força e o momento
  (a interpolação bilinear reproduz funções lineares).
- Peso próprio: a parte do contorno dentro de cada retângulo, com a força no centroide dela e os mesmos pesos
  bilineares: resultante e posição exatas.
- Força horizontal e torção em z: não absorvidas (a placa só trabalha fora do plano). Estacas alinhadas em x ou y: o
  giro em torno da linha fica preso nos nós das estacas e o momento dessa reação sai como não absorvido (D-210).
- Estaca sem tração: conjunto ativo, como no R2 e no R3.

Fora do domínio (recusado com o motivo): estaca inclinada, cabeça engastada, uma estaca, estacas alinhadas fora de
x e y, placa sem rigidez.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

from estructo.fundacoes.blocos import grelha as gr
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, fator_do_peso
from estructo.normas.materiais_6118 import modulo_secante

NU = 0.2                       # NBR 6118, 8.2.9
AMOSTRA = 24                   # pontos por lado na amostra da seção do pilar
GAUSS3 = ((-math.sqrt(0.6), 5.0 / 9.0), (0.0, 8.0 / 9.0), (math.sqrt(0.6), 5.0 / 9.0))


# ------------------------------------------------------------------------------------------------- elemento ACM
def _base(x: float, y: float):
    """Polinômio do ACM e derivadas (P, Px, Py, Pxx, Pyy, Pxy), 12 termos (SapataCalc `plate._base`)."""
    p = np.array([1, x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3, x ** 3 * y, x * y ** 3])
    px = np.array([0, 1, 0, 2 * x, y, 0, 3 * x * x, 2 * x * y, y * y, 0, 3 * x * x * y, y ** 3])
    py = np.array([0, 0, 1, 0, x, 2 * y, 0, x * x, 2 * x * y, 3 * y * y, x ** 3, 3 * x * y * y])
    pxx = np.array([0, 0, 0, 2, 0, 0, 6 * x, 2 * y, 0, 0, 6 * x * y, 0])
    pyy = np.array([0, 0, 0, 0, 0, 2, 0, 0, 2 * x, 6 * y, 0, 6 * x * y])
    pxy = np.array([0, 0, 0, 0, 1, 0, 0, 2 * x, 2 * y, 0, 3 * x * x, 3 * y * y])
    return p, px, py, pxx, pyy, pxy


def _inversa_c(a: float, b: float) -> np.ndarray:
    c = []
    for x, y in ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b)):
        p, px, py, *_ = _base(x, y)
        c.extend([p, px, py])
    return np.linalg.inv(np.array(c, dtype=float))


def curvaturas(x: float, y: float, a: float, b: float) -> np.ndarray:
    """B (3 × 12): [w,xx; w,yy; 2·w,xy] pelos GL do elemento (nós 0, a, a+b, b, anti-horário)."""
    *_, pxx, pyy, pxy = _base(x, y)
    return np.vstack([pxx, pyy, 2.0 * pxy]) @ _inversa_c(a, b)


def rigidez_elemento(a: float, b: float, e: float, h: float, nu: float) -> np.ndarray:
    d0 = e * h ** 3 / (12.0 * (1.0 - nu ** 2))
    dm = d0 * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1.0 - nu) / 2.0]])
    cinv = _inversa_c(a, b)
    k = np.zeros((12, 12))
    for xi, wx in GAUSS3:
        for eta, wy in GAUSS3:
            *_, pxx, pyy, pxy = _base(a * (xi + 1.0) / 2.0, b * (eta + 1.0) / 2.0)
            bm = np.vstack([pxx, pyy, 2.0 * pxy]) @ cinv
            k += bm.T @ dm @ bm * wx * wy * a * b / 4.0
    return k


# ------------------------------------------------------------------------------------------------- malha
@dataclass(frozen=True)
class Malha:
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    elementos: tuple[tuple[int, int, float], ...]     # (i, j, fração de área dentro do contorno)
    nos: tuple[tuple[int, int], ...]                  # (i, j) de cada nó usado
    no_estaca: dict
    modulo: float
    nu: float
    passo: float

    def indice(self) -> dict:
        return {ij: k for k, ij in enumerate(self.nos)}


@dataclass(frozen=True)
class ResultadoPlaca:
    malha: Malha
    reacoes: rc.ResultadoReacoes
    w: tuple[float, ...]          # m, para baixo, por nó


def montar(bloco: Bloco, passo: float | None = None, modulo: float | None = None, nu: float = NU) -> Malha:
    est = bloco.estacas
    if len(est) < 2:
        raise rc.ForaDoDominio("placa sobre molas com uma estaca: o bloco não flete (use o R1 ou o R2)")
    for e in est:
        if e.inclinacao:
            raise rc.ForaDoDominio(f"placa sobre molas só com estacas verticais ({e.id} inclinada; use o R2)")
        if e.rigidez_rotacao > 0:
            raise rc.ForaDoDominio(f"placa sobre molas com estacas articuladas ({e.id} engastada; use o R2)")
    passo = bloco.altura / 2 if passo is None else passo
    if passo <= 0:
        raise ValueError("passo da malha deve ser positivo")
    E = modulo_secante(bloco.fck) * 1000.0 if modulo is None else modulo
    if E <= 0:
        raise ValueError("módulo do concreto deve ser positivo")
    xs = gr._linhas([e.x for e in est] + [p[0] for p in bloco.contorno], passo)
    ys = gr._linhas([e.y for e in est] + [p[1] for p in bloco.contorno], passo)
    elementos, usados = [], set()
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            f = gr._faixa(bloco.contorno, xs[i], xs[i + 1], ys[j], ys[j + 1])
            if f is None:
                continue
            elementos.append((i, j, min(1.0, f[0] / ((xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j])))))
            usados |= {(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)}
    nos = tuple(sorted(usados, key=lambda ij: (ij[1], ij[0])))
    idx = {ij: k for k, ij in enumerate(nos)}
    no_estaca = {}
    for e in est:
        i = min(range(len(xs)), key=lambda k: abs(xs[k] - e.x))
        j = min(range(len(ys)), key=lambda k: abs(ys[k] - e.y))
        if (i, j) not in idx or abs(xs[i] - e.x) > gr.TOL_LINHA or abs(ys[j] - e.y) > gr.TOL_LINHA:
            raise ValueError(f"{bloco.id}: estaca {e.id} fora do contorno do bloco")
        no_estaca[e.id] = idx[i, j]
    if len(set(no_estaca.values())) < len(est):
        raise ValueError(f"{bloco.id}: duas estacas no mesmo ponto")
    return Malha(tuple(xs), tuple(ys), tuple(elementos), nos, no_estaca, E, nu, passo)


def _distribuir(m: Malha, idx: dict, F: np.ndarray, x: float, y: float, f: float, oque: str) -> None:
    """Força vertical f (para baixo) no ponto (x, y), aos 4 nós do retângulo que o contém, pesos bilineares."""
    i = min(max(bisect.bisect_right(m.xs, x) - 1, 0), len(m.xs) - 2)
    j = min(max(bisect.bisect_right(m.ys, y) - 1, 0), len(m.ys) - 2)
    r = (x - m.xs[i]) / (m.xs[i + 1] - m.xs[i])
    s = (y - m.ys[j]) / (m.ys[j + 1] - m.ys[j])
    for di, dj, peso in ((0, 0, (1 - r) * (1 - s)), (1, 0, r * (1 - s)), (1, 1, r * s), (0, 1, (1 - r) * s)):
        if abs(peso) < 1e-15:
            continue
        no = idx.get((i + di, j + dj))
        if no is None:
            raise ValueError(f"{oque} fora da placa")
        F[3 * no] += f * peso


def _pilar(bloco: Bloco, p, N: float, Mx: float, My: float):
    """Pontos (x, y, força para baixo) da pressão linear sob o pilar com resultante N, Mx, My (ver o cabeçalho)."""
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    cont = p.contorno()
    x0, x1 = min(q[0] for q in cont), max(q[0] for q in cont)
    y0, y1 = min(q[1] for q in cont), max(q[1] for q in cont)
    u = (np.arange(AMOSTRA) + 0.5) / AMOSTRA
    pts = [(x0 + a * (x1 - x0), y0 + b * (y1 - y0)) for a in u for b in u]
    pts = [q for q in pts if ponto_no_poligono(q, cont) != FORA]
    if len(pts) < 3:
        raise ValueError(f"{bloco.id}: seção do pilar {p.id} pequena demais para a amostra")
    dx = np.array([q[0] - p.x for q in pts])
    dy = np.array([q[1] - p.y for q in pts])
    A = np.array([[len(pts), dx.sum(), dy.sum()], [dx.sum(), dx @ dx, dx @ dy], [dy.sum(), dx @ dy, dy @ dy]])
    # Σf = N, Σf·dx = My, Σf·dy = −Mx (momento de f para baixo em (dx, dy): (−dy·f, dx·f, 0))
    a, b, c = np.linalg.solve(A, np.array([N, My, -Mx]))
    return [(q[0], q[1], a + b * ddx + c * ddy) for q, ddx, ddy in zip(pts, dx, dy)]


def calcular(bloco: Bloco, carga: Carregamento, passo: float | None = None, modulo: float | None = None,
             nu: float = NU, sem_tracao: frozenset[str] | set[str] = frozenset()) -> ResultadoPlaca:
    m = montar(bloco, passo, modulo, nu)
    ks = [e.k_axial() for e in bloco.estacas]
    if any(k is None for k in ks):
        faltam = [e.id for e, k in zip(bloco.estacas, ks) if k is None]
        raise ValueError(f"{bloco.id}: a placa sobre molas precisa da rigidez axial das estacas em kN/m (ou E e "
                         f"comprimento; D-207); faltam {', '.join(faltam)}")
    if any(k <= 0 for k in ks):
        raise ValueError(f"{bloco.id}: rigidez axial deve ser positiva")
    alinhadas = gr._alinhamento(bloco)
    idx = m.indice()
    n = len(m.nos)
    linhas, colunas, valores = [], [], []
    for i, j, frac in m.elementos:
        ke = rigidez_elemento(m.xs[i + 1] - m.xs[i], m.ys[j + 1] - m.ys[j], m.modulo, bloco.altura, m.nu) * frac
        gl = [3 * idx[q] + c for q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for c in range(3)]
        linhas.append(np.repeat(gl, 12))
        colunas.append(np.tile(gl, 12))
        valores.append(ke.ravel())
    Kp = sp.coo_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))),
                       shape=(3 * n, 3 * n)).tocsr()
    F = np.zeros(3 * n)
    h, z0 = bloco.altura, bloco.z_cabeca
    pilares = {p.id: p for p in bloco.pilares}
    for pid, e in carga.esforcos.items():
        if pid not in pilares:
            raise ValueError(f"{bloco.id}: esforços para o pilar {pid}, que não está no bloco")
        p = pilares[pid]
        for x, y, f in _pilar(bloco, p, e.N, e.Mx - (h - z0) * e.Vy, e.My + (h - z0) * e.Vx):
            _distribuir(m, idx, F, x, y, f, f"{bloco.id}: pilar {pid}")
    if carga.com_peso_proprio:
        q = bloco.peso_por_volume * h * fator_do_peso(bloco, carga)
        for i, j, _f in m.elementos:
            a, cx, cy = gr._faixa(bloco.contorno, m.xs[i], m.xs[i + 1], m.ys[j], m.ys[j + 1])
            _distribuir(m, idx, F, cx, cy, q * a, f"{bloco.id}: peso próprio")
    preso = np.zeros(3 * n, dtype=bool)
    if alinhadas:
        comp = 2 if alinhadas == "x" else 1             # giro em torno da linha: ∂w/∂y (linha em x) ou ∂w/∂x
        for e in bloco.estacas:
            preso[3 * m.no_estaca[e.id] + comp] = True
    livre = ~preso

    desligadas: set[str] = set()
    vistos: set[frozenset] = set()
    for _ in range(8 * len(bloco.estacas) + 8):
        mola = np.zeros(3 * n)
        for e, k in zip(bloco.estacas, ks):
            if e.id not in desligadas:
                mola[3 * m.no_estaca[e.id]] = k
        K = (Kp + sp.diags(mola)).tocsc()
        u = np.zeros(3 * n)
        try:
            u[livre] = spl.splu(K[livre][:, livre]).solve(F[livre])
        except RuntimeError as erro:                     # matriz singular: mecanismo
            if desligadas:
                raise rc.ForaDoDominio(f"{bloco.id}, {carga.nome}: tombamento — sem as estacas tracionadas "
                                       f"({', '.join(sorted(desligadas))}) as comprimidas não equilibram a carga") \
                    from erro
            raise rc.ForaDoDominio(f"{bloco.id}: placa sem rigidez (malha solta); use o R2") from erro
        if not np.all(np.isfinite(u)):
            raise rc.ForaDoDominio(f"{bloco.id}: placa sem rigidez (malha solta); use o R2")
        w = {e.id: u[3 * m.no_estaca[e.id]] for e in bloco.estacas}
        normal = {e.id: (0.0 if e.id in desligadas else k * w[e.id]) for e, k in zip(bloco.estacas, ks)}
        escala = max(max(abs(v) for v in normal.values()), 1.0)
        trac = [(v, i) for i, v in normal.items() if i in sem_tracao and i not in desligadas and v < -1e-9 * escala]
        volta = [(w[i], i) for i in desligadas if w[i] > 0]
        if trac:
            desligadas |= {min(trac)[1]}
        elif volta:
            desligadas -= {max(volta)[1]}
        else:
            break
        chave = frozenset(desligadas)
        if chave in vistos:
            raise RuntimeError(f"{bloco.id}, {carga.nome}: iteração sem tração da placa em ciclo")
        vistos.add(chave)
    else:
        raise RuntimeError(f"{bloco.id}, {carga.nome}: iteração sem tração da placa não convergiu")

    Fr, Mr, O = rc.resultantes(bloco, carga)
    reacao = K @ u - F                                   # força generalizada dos apoios fictícios (giro preso)
    m_nao = np.zeros(3)
    # trabalho de um momento aplicado: Mx·θx + My·θy = −Mx·∂w/∂y + My·∂w/∂x (w para baixo); o apoio reage com
    # −(parte não absorvida)
    if alinhadas == "x":
        m_nao[0] = float(sum(reacao[3 * m.no_estaca[e.id] + 2] for e in bloco.estacas))
    elif alinhadas == "y":
        m_nao[1] = -float(sum(reacao[3 * m.no_estaca[e.id] + 1] for e in bloco.estacas))
    m_nao[2] = Mr[2]
    f_nao = np.array([Fr[0], Fr[1], 0.0])
    avisos = [f"placa (Kirchhoff, ACM) com passo {m.passo:.3f} m e Ecs = {m.modulo / 1000:.0f} MPa (passo provisório, "
              "a aferir pelo Q.3f); sem deformação por cortante"]
    if any(f < 1.0 - 1e-9 for *_ij, f in m.elementos):
        avisos.append("contorno não retangular: elementos cortados com a rigidez pela fração de área (aproximação)")
    if desligadas:
        avisos.append(f"estacas sem tração desligadas: {', '.join(sorted(desligadas))}")
    if any(abs(v) > 1e-9 * max(abs(Fr[2]), 1.0) for v in f_nao):
        avisos.append("força horizontal não absorvida pela placa (só flexão fora do plano): prever estacas "
                      "inclinadas, rigidez transversal ou travamento")
    if any(abs(v) > 1e-9 * max(abs(Fr[2]), 1.0) for v in m_nao):
        avisos.append("momento não absorvido pelo estaqueamento (estacas alinhadas ou torção em torno de z): prever "
                      "travamento (D-210)")
    estacas = tuple(rc.ReacaoEstaca(e.id, float(normal[e.id])) for e in bloco.estacas)
    metodo = "R4 placa sobre molas" + (", sem tração" if desligadas else "")
    res = rc.ResultadoReacoes(metodo, carga.nome, O, rc._limpo(Fr), rc._limpo(Mr), estacas, rc._limpo(f_nao),
                              rc._limpo(m_nao), tuple(avisos))
    return ResultadoPlaca(m, res, tuple(float(x) for x in u[0::3]))


def placa_sobre_molas(bloco: Bloco, carga: Carregamento, sem_tracao: frozenset[str] | set[str] = frozenset()
                      ) -> rc.ResultadoReacoes:
    """R4 na assinatura dos métodos de reações (`f(bloco, carga)`)."""
    return calcular(bloco, carga, sem_tracao=sem_tracao).reacoes
