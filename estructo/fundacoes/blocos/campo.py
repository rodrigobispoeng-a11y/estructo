"""Q.7: dados do visualizador do campo de tensões do bloco sólido (R5). Sem Qt e sem VTK: só arrays, para a tela
desenhar (`estructo_ui/blocos/campo_tensoes.py`) e para os testes. kN, m; tensões em MPa (tração > 0).

Campos (como as telas de referência do All-Block, pasta privada REF-BLOCOS/visual-allblock):
- "σ3": compressão no concreto (menor tensão principal, mostrada em módulo, MPa);
- "σ1": tração no concreto (maior tensão principal, MPa);
- "σx", "σy", "σz", "τxz", "τyz": componentes;
- "von Mises": tensão equivalente (só como indicador de concentração).
Tensões principais por elemento (no centro): direção e valor de σ1 e σ3, para os traços.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos import solido as so

CAMPOS = ("σ3", "σ1", "σx", "σy", "σz", "τxz", "τyz", "von Mises")
NOMES = {"σ3": "Compressão no concreto, σ3 (MPa)", "σ1": "Tração no concreto, σ1 (MPa)",
         "σx": "Tensão normal σx (MPa)", "σy": "Tensão normal σy (MPa)", "σz": "Tensão normal σz (MPa)",
         "τxz": "Cisalhamento τxz (MPa)", "τyz": "Cisalhamento τyz (MPa)", "von Mises": "von Mises (MPa)"}
VTK_DE_NAT = (0, 1, 3, 2, 4, 5, 7, 6)      # vértices do hexaedro na ordem do VTK a partir da ordem natural


def _tensor(s: np.ndarray) -> np.ndarray:
    """(n, 6) Voigt (xx, yy, zz, xy, yz, zx) → (n, 3, 3)."""
    t = np.zeros((len(s), 3, 3))
    t[:, 0, 0], t[:, 1, 1], t[:, 2, 2] = s[:, 0], s[:, 1], s[:, 2]
    t[:, 0, 1] = t[:, 1, 0] = s[:, 3]
    t[:, 1, 2] = t[:, 2, 1] = s[:, 4]
    t[:, 0, 2] = t[:, 2, 0] = s[:, 5]
    return t


def valores(s: np.ndarray, campo: str) -> np.ndarray:
    """Valor do campo (MPa) a partir das tensões (n, 6) em kPa."""
    s = np.asarray(s, float) / 1000.0
    if campo in ("σ1", "σ3"):
        ev = np.linalg.eigvalsh(_tensor(s))
        return ev[:, 2] if campo == "σ1" else -np.minimum(ev[:, 0], 0.0)
    j = {"σx": 0, "σy": 1, "σz": 2, "τxz": 5, "τyz": 4}.get(campo)
    if j is not None:
        return s[:, j]
    if campo == "von Mises":
        return np.sqrt(0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2)
                       + 3 * (s[:, 3] ** 2 + s[:, 4] ** 2 + s[:, 5] ** 2))
    raise ValueError(f"campo desconhecido: {campo}")


@dataclass
class Campo:
    pontos: np.ndarray              # (nn, 3) nós de canto (m)
    hexaedros: np.ndarray           # (ne, 8) índices em `pontos`, ordem do VTK
    deslocamentos: np.ndarray       # (nn, 3) m
    tensoes: np.ndarray             # (nn, 6) kPa, média nodal
    centros: np.ndarray             # (ne, 3)
    tensoes_centro: np.ndarray      # (ne, 6) kPa

    def valores(self, campo: str) -> np.ndarray:
        return valores(self.tensoes, campo)

    def principais_centro(self) -> tuple[np.ndarray, np.ndarray]:
        """(valores (ne, 3) crescentes em MPa, direções (ne, 3, 3), coluna k = direção do valor k)."""
        ev, vec = np.linalg.eigh(_tensor(self.tensoes_centro / 1000.0))
        return ev, vec

    def extremo(self, campo: str) -> tuple[int, float]:
        """(índice do ponto, valor) do máximo do campo (o maior módulo, no cisalhamento)."""
        v = self.valores(campo)
        i = int(np.argmax(np.abs(v) if campo.startswith("τ") else v))
        return i, float(v[i])


def montar(r: so.ResultadoSolido) -> Campo:
    m = r.malha
    cantos = m.elementos[:, :8]
    usados = np.unique(cantos)
    novo = -np.ones(len(m.nos), dtype=int)
    novo[usados] = np.arange(len(usados))
    hexa = novo[cantos][:, list(VTK_DE_NAT)]
    u = r.u.reshape(-1, 3)
    centros = m.nos[m.elementos[:, :8]].mean(axis=1)
    # tensão no centro do elemento (ξ = η = ζ = 0) direto do campo de deslocamentos
    D = so.matriz_d(r.modulo, r.nu)
    _N, dN = so.forma((0.0, 0.0, 0.0))
    sc = np.zeros((len(m.elementos), 6))
    for e in range(len(m.elementos)):
        dx, dy, dz = m.tamanho(e)
        B = so.matriz_b(dN * np.array([2 / dx, 2 / dy, 2 / dz]))
        gl = (3 * m.elementos[e][:, None] + np.arange(3)).ravel()
        sc[e] = D @ (B @ r.u[gl])
    return Campo(m.nos[usados], hexa, u[usados], r.tensoes[usados], centros, sc)


# ------------------------------------------------------------------------------------------------ planta
GRANDEZAS_PLANTA = ("w", "σ3", "σ1", "σx", "σy", "σz")
NOMES_PLANTA = {"w": "Deslocamento vertical w (mm, para baixo +)", **{k: NOMES[k] for k in CAMPOS}}
LIMITE_DISTORCAO = 1 / 500      # distorção angular usual entre pilares (Skempton e MacDonald, 1956; Bjerrum, 1963)


@dataclass
class MapaPlanta:
    grandeza: str
    nivel: float                # z do plano (m)
    xs: np.ndarray              # (nx,)
    ys: np.ndarray              # (ny,)
    valores: np.ndarray         # (ny, nx), NaN fora do bloco


def mapa_planta(r: so.ResultadoSolido, grandeza: str = "w", nivel: str | float = "fundo", n: int = 140) -> MapaPlanta:
    """Valores no plano horizontal z = nível ("fundo", "meio", "topo" ou z em m), interpolados linearmente dos nós
    desse plano numa grade regular de n pontos na maior direção; fora do contorno do bloco fica NaN."""
    from scipy.interpolate import griddata

    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    m = r.malha
    h = float(m.zs[-1])
    z = {"fundo": 0.0, "meio": h / 2, "topo": h}.get(nivel, nivel) if isinstance(nivel, str) else float(nivel)
    z = float(m.zs[int(np.argmin(np.abs(m.zs - z)))])          # o plano de nós mais próximo
    sel = np.where(np.abs(m.nos[:, 2] - z) < 1e-9)[0]
    if grandeza == "w":
        v = -r.u[3 * sel + 2] * 1000.0
    else:
        v = valores(r.tensoes[sel], grandeza)
    x0, x1, y0, y1 = m.xs[0], m.xs[-1], m.ys[0], m.ys[-1]
    passo = max(x1 - x0, y1 - y0) / n
    xs = np.arange(x0, x1 + passo / 2, passo)
    ys = np.arange(y0, y1 + passo / 2, passo)
    gx, gy = np.meshgrid(xs, ys)
    V = griddata(m.nos[sel, :2], v, (gx, gy), method="linear")
    cont = list(r.bloco.contorno)
    fora = np.array([[ponto_no_poligono((x, y), cont) == FORA for x in xs] for y in ys])
    V[fora] = np.nan
    return MapaPlanta(grandeza, z, xs, ys, V)


def isolinhas(mp: MapaPlanta, niveis) -> dict:
    """Marching squares: nível → lista de segmentos ((x0, y0), (x1, y1)) da curva V = nível."""
    xs, ys, V = mp.xs, mp.ys, mp.valores
    out = {}
    for c in niveis:
        segs = []
        for j in range(len(ys) - 1):
            for i in range(len(xs) - 1):
                q = (V[j, i], V[j, i + 1], V[j + 1, i + 1], V[j + 1, i])
                if any(np.isnan(a) for a in q):
                    continue
                p = ((xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1]))
                pts = []
                for k in range(4):
                    a, b = q[k], q[(k + 1) % 4]
                    if (a - c) * (b - c) < 0:
                        t = (c - a) / (b - a)
                        pa, pb = p[k], p[(k + 1) % 4]
                        pts.append((pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1])))
                if len(pts) == 2:
                    segs.append((pts[0], pts[1]))
                elif len(pts) == 4:                          # sela: liga pela média do quadrado
                    meio = sum(q) / 4
                    if (meio - c) * (q[0] - c) > 0:
                        segs += [(pts[0], pts[3]), (pts[1], pts[2])]
                    else:
                        segs += [(pts[0], pts[1]), (pts[2], pts[3])]
        out[float(c)] = segs
    return out


@dataclass(frozen=True)
class Distorcao:
    pilar_a: str
    pilar_b: str
    distancia: float            # m
    dw: float                   # mm
    beta: float                 # Δw/L

    @property
    def razao(self) -> str:
        return "—" if self.beta <= 1e-12 else f"1/{1 / self.beta:,.0f}".replace(",", ".")

    @property
    def atende(self) -> bool:
        return self.beta <= LIMITE_DISTORCAO + 1e-15


def recalque_pilares(r: so.ResultadoSolido) -> dict:
    """w (mm, para baixo +) no centro de cada pilar: média dos nós do topo dentro da seção (placa rígida)."""
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    m = r.malha
    h = float(m.zs[-1])
    topo = np.where(np.abs(m.nos[:, 2] - h) < 1e-9)[0]
    out = {}
    for p in r.bloco.pilares:
        c = p.contorno()
        ns = [n for n in topo if ponto_no_poligono((m.nos[n, 0], m.nos[n, 1]), c) != FORA]
        out[p.id] = float(-np.mean(r.u[3 * np.array(ns) + 2]) * 1000.0)
    return out


def distorcoes(r: so.ResultadoSolido) -> list[Distorcao]:
    """β = |Δw|/L entre cada par de pilares do bloco, da maior para a menor."""
    w = recalque_pilares(r)
    ps = list(r.bloco.pilares)
    out = []
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            a, b = ps[i], ps[j]
            L = float(np.hypot(a.x - b.x, a.y - b.y))
            dw = abs(w[a.id] - w[b.id])
            out.append(Distorcao(a.id, b.id, L, dw, dw / 1000.0 / L if L > 0 else 0.0))
    return sorted(out, key=lambda d: -d.beta)
