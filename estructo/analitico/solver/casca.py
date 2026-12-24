"""S.7b0: elemento de casca plana quadrilátera de 4 nós e 6 GL por nó (ADR-0012). Sem Qt; numpy.

Formulação, no plano médio do elemento (eixos locais abaixo):
- Flexão: MITC4 (Dvorkin e Bathe, 1984; Bathe, *Finite Element Procedures*, 2.ª ed., 2014, seção 5.4), placa de
  Reissner-Mindlin com o cortante transversal interpolado das deformações covariantes nos pontos de amarração
  A (1, 0), B (0, −1), C (−1, 0) e D (0, 1). Rotações θx, θy em torno dos eixos locais (regra da mão direita):
  u = z·θy e v = −z·θx, então κx = ∂θy/∂x, κy = −∂θx/∂y, κxy = ∂θy/∂y − ∂θx/∂x, γxz = ∂w/∂x + θy,
  γyz = ∂w/∂y − θx. Fator de cortante 5/6.
- Membrana: quadrilátero bilinear com os modos incompatíveis 1 − ξ² e 1 − η² (Wilson, Taylor, Doherty e Ghaboussi,
  1973) e a correção de Taylor, Beresford e Wilson (1976), com o jacobiano do centro, que faz o elemento passar no
  teste de remendo; os modos são condensados no elemento.
- GL de rotação no plano (drilling): penalidade de Hughes e Brezzi (1989), γ·t·∫(θz − ω)² dA, com
  ω = ½(∂v/∂x − ∂u/∂y) da parte compatível e γ = FATOR_DRILLING·G (Ibrahimbegovic, Taylor e Wilson, 1990, usam o mesmo
  funcional). Só tira a singularidade do GL θz da malha plana: NÃO transmite momento de uma barra ligada a um nó no
  plano da parede (momento concentrado num contínuo é singular; com γ pequeno a ligação é, na prática, uma rótula, e
  piora com o refino). A ligação barra–parede no plano é feita no S.7b por elos rígidos distribuídos na altura da
  seção (ADR-0012). FATOR_DRILLING = 1e-3: penalidade pequena, escolhida pelo teste da viga-parede em balanço; com
  γ = G (fator 1) a penalidade, integrada em 2 × 2 com θz bilinear, trava a membrana (a viga-parede dá 0,0317 m contra
  0,1081 m do oráculo; com 0,1·G, 0,0866 m); com 1e-3 dá 0,1071 m (test_casca_s7b0). Na superfície torcida (helicoide) os
  momentos têm componente normal à casca, que só esta penalidade equilibra: com 1e-3 o giro sai grande e a flexão erra
  12 %, sem melhorar com o refino. Lá vale γ = G, o da literatura, por `Casca.drilling` (K.9d2, D-2725).
- Integração de Gauss 2 × 2 em todos os termos.
- S.7b2: apoio elástico de Winkler distribuído (kh no plano, kv na normal, kN/m³), com a matriz consistente
  ∫ Nᵀ·k·N dA (Bathe, 2014, seção 4.2.1, a mesma forma da matriz de massa consistente). A mola concentrada nos nós por
  área de influência superestima a rigidez de rotação da base em 2·(Δx/B)² (regra do trapézio em ∫x² dA); a consistente
  é exata para deslocamento linear.
- S.7b1: carga uniforme por área em vetor global (peso próprio), nodal consistente ∫N·q dA; modificadores do conjunto
  de rigidez: f_membrana multiplica a membrana e o drilling, f_flexao a flexão e o cortante transversal (hipótese:
  o cortante segue a flexão, como na placa de Reissner-Mindlin em que os dois vêm do mesmo campo de rotações; D-194).
- RS.5: f_torcao multiplica só a rigidez à torção da placa (D66), para o modelo sem torção dos reservatórios (D-2689).

Eixos locais: e3 = normal pela regra da mão direita na ordem dos nós (1-2-3-4), e1 = direção média dos lados 1→2 e
4→3 projetada no plano, e2 = e3 × e1. Quadrilátero empenado acima de EMPENAMENTO_MAXIMO (fração da maior diagonal) é
recusado: a casca é plana (ADR-0012). K.9d1: com `empenada=True` (helicoide), até EMPENAMENTO_ACEITO, o elemento fica no
plano médio e cada nó liga à projeção dele por um braço rígido na normal, u_p = u + θ × d (MacNeal, *Finite Elements:
Their Design and Performance*, 1994; a correção usual do quadrilátero plano).

Esforços por unidade de comprimento, eixos locais (ADR-0001: kN, m): nx, ny, nxy (membrana), mx, my, mxy (mx > 0
traciona a face +z), qx, qy (cortante transversal); "eixos" traz e1, e2, e3 (9 números, globais) para levar os
esforços a outra base.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FATOR_DRILLING = 1e-3
EMPENAMENTO_MAXIMO = 1e-3      # distância de um nó ao plano médio / maior diagonal
EMPENAMENTO_ACEITO = 0.05      # a mesma medida, com o braço rígido de `Casca.empenada` (K.9d1)
KAPPA = 5.0 / 6.0              # fator de cortante transversal (Reissner-Mindlin)
_G = 1.0 / np.sqrt(3.0)
GAUSS = ((-_G, -_G), (_G, -_G), (_G, _G), (-_G, _G))      # pesos 1
CANTOS = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))


@dataclass
class Casca:
    nos: tuple[int, int, int, int]          # índices dos nós, anti-horário em torno da normal local
    e: float                                # kN/m²
    nu: float
    t: float                                # m
    pressao: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)   # kN/m² nos nós, na direção +e3 local
    carga: tuple[float, float, float] = (0.0, 0.0, 0.0)  # S.7b1: kN/m² uniforme, vetor global (peso próprio)
    f_membrana: float = 1.0                 # S.7b1: modificadores do conjunto de rigidez (membrana e drilling)
    f_flexao: float = 1.0                   # flexão e cortante transversal
    kh: float = 0.0                         # S.7b2: apoio elástico (Winkler) no plano, kN/m³, em u e v locais
    kv: float = 0.0                         # S.7b2: apoio elástico normal, kN/m³, em w local
    f_torcao: float = 1.0                   # RS.5: só a rigidez à torção da placa (D66 da flexão); D-2689
    empenada: bool = False                  # K.9d1: aceita o quadrilátero empenado, com o braço rígido nó → plano médio
    drilling: float | None = None           # K.9d2: γ/G do giro no plano; None = FATOR_DRILLING (parede plana)


def eixos(x: np.ndarray) -> np.ndarray:
    """Linhas e1, e2, e3 da casca de nós x (4 × 3)."""
    e3 = np.cross(x[2] - x[0], x[3] - x[1])
    if np.linalg.norm(e3) <= 1e-12:
        raise ValueError("casca degenerada (diagonais paralelas)")
    e3 /= np.linalg.norm(e3)
    e1 = (x[1] - x[0] + x[2] - x[3]) / 2.0
    e1 = e1 - (e1 @ e3) * e3
    if np.linalg.norm(e1) <= 1e-12:
        raise ValueError("casca degenerada")
    e1 /= np.linalg.norm(e1)
    return np.vstack([e1, np.cross(e3, e1), e3])


def _forma(xi: float, eta: float):
    n = np.array([(1 + xi * a) * (1 + eta * b) / 4 for a, b in CANTOS])
    d = np.array([[a * (1 + eta * b) / 4 for a, b in CANTOS], [b * (1 + xi * a) / 4 for a, b in CANTOS]])
    return n, d                                # d: linhas ∂/∂ξ e ∂/∂η


class _Local:
    """Matrizes locais (24 × 24, GL por nó u, v, w, θx, θy, θz) e o que recupera os esforços."""

    def __init__(self, c: Casca, nos) -> None:
        x = np.array([nos[k] for k in c.nos], float)
        self.r = eixos(x)
        centro = x.mean(axis=0)
        diag = max(np.linalg.norm(x[2] - x[0]), np.linalg.norm(x[3] - x[1]))
        fora = (x - centro) @ self.r[2]
        if np.max(np.abs(fora)) > (EMPENAMENTO_ACEITO if c.empenada else EMPENAMENTO_MAXIMO) * diag:
            raise ValueError("casca empenada: os quatro nós não estão num plano (ADR-0012)")
        self.xy = (x - centro) @ self.r[:2].T                 # 4 × 2, coordenadas locais
        e, nu, t = float(c.e), float(c.nu), float(c.t)
        if e <= 0 or t <= 0 or not -1.0 < nu < 0.5:
            raise ValueError("casca com E, t ou ν inválidos")
        fm, ff = float(c.f_membrana), float(c.f_flexao)
        if fm <= 0 or ff <= 0:
            raise ValueError("casca com modificador de rigidez não positivo")
        self.kw = np.array([float(c.kh), float(c.kh), float(c.kv)])
        if np.any(self.kw < 0) or not np.all(np.isfinite(self.kw)):
            raise ValueError("casca com apoio elástico negativo")
        g = e / (2 * (1 + nu))
        base = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]) / (1 - nu ** 2)
        self.dm = fm * e * t * base
        self.db = ff * e * t ** 3 / 12 * base
        ft = float(c.f_torcao)
        if not 0.0 < ft <= 1.0:
            raise ValueError("casca com fator de torção fora de (0, 1]")
        self.db[2, 2] *= ft
        self.ds = ff * KAPPA * g * t * np.eye(2)
        self.kd = fm * (FATOR_DRILLING if c.drilling is None else float(c.drilling)) * g * t
        self.j0 = self._jac(0.0, 0.0)
        self.det0 = np.linalg.det(self.j0)
        # tying do MITC4: linhas de γ_ξ em B e D, de γ_η em A e C (GL locais de flexão por nó: w, θx, θy)
        self.tie = {nome: self._covariante(*p, k) for nome, p, k in
                    (("B", (0.0, -1.0), 0), ("D", (0.0, 1.0), 0), ("A", (1.0, 0.0), 1), ("C", (-1.0, 0.0), 1))}
        k = np.zeros((24, 24))
        kci = np.zeros((24, 4))
        kii = np.zeros((4, 4))
        for xi, eta in GAUSS:
            jac = self._jac(xi, eta)
            det = np.linalg.det(jac)
            if det <= 0.0:
                raise ValueError("casca com jacobiano não positivo (ordem dos nós ou quadrilátero não convexo)")
            bm, bb, bs, bd = self._b(xi, eta, jac)
            bi = self._b_inc(xi, eta) * (self.det0 / det)
            k += (bm.T @ self.dm @ bm + bb.T @ self.db @ bb + bs.T @ self.ds @ bs + self.kd * np.outer(bd, bd)) * det
            if self.kw.any():                                 # Winkler consistente: ∫ Nᵀ·k·N dA (u, v, w locais)
                n, _d = _forma(xi, eta)
                for g in range(3):
                    k[g::6, g::6] += self.kw[g] * np.outer(n, n) * det
            kci += bm.T @ self.dm @ bi * det
            kii += bi.T @ self.dm @ bi * det
        self.kci, self.kii_inv = kci, np.linalg.inv(kii)
        self.k = k - kci @ self.kii_inv @ kci.T
        self.f = self.forcas(c.pressao, c.carga)
        t6 = np.zeros((6, 6))
        t6[:3, :3] = t6[3:, 3:] = self.r
        self.t = np.kron(np.eye(4), t6)                       # global → local
        if c.empenada:                                        # d = −h·e3: u_p = u − h·θy, v_p = v + h·θx
            braco = np.eye(24)
            for k, h in enumerate(fora):
                braco[6 * k, 6 * k + 4], braco[6 * k + 1, 6 * k + 3] = -h, h
            self.t = braco @ self.t
        self.gl = [6 * no + m for no in c.nos for m in range(6)]

    def forcas(self, pressao, carga) -> np.ndarray:
        """Vetor nodal consistente (24, eixos locais) da pressão nos nós (+e3) e da carga global uniforme por área.
        PS.1: separado do construtor para a piscina montar vários casos com a mesma rigidez."""
        f = np.zeros(24)
        p = np.asarray(pressao, float)
        ql = self.r @ np.asarray(carga, float)                # carga global uniforme nos eixos locais
        for xi, eta in GAUSS:
            n, _d = _forma(xi, eta)
            det = np.linalg.det(self._jac(xi, eta))
            f[2::6] += n * (n @ p) * det
            for k in range(3):
                f[k::6] += n * ql[k] * det
        return f

    def _jac(self, xi, eta) -> np.ndarray:
        _n, d = _forma(xi, eta)
        return d @ self.xy                                    # [[x,ξ y,ξ], [x,η y,η]]

    def _covariante(self, xi, eta, linha) -> np.ndarray:
        """Linha (24) da deformação de cortante covariante γ_ξ (linha 0) ou γ_η (linha 1) no ponto, pelo campo de
        deslocamentos: γ_ξ = γxz·x,ξ + γyz·y,ξ = w,ξ + θy·x,ξ − θx·y,ξ."""
        n, d = _forma(xi, eta)
        jac = d @ self.xy
        b = np.zeros(24)
        b[2::6] = d[linha]
        b[3::6] = -n * jac[linha, 1]
        b[4::6] = n * jac[linha, 0]
        return b

    def _b(self, xi, eta, jac):
        n, d = _forma(xi, eta)
        dx = np.linalg.solve(jac, d)                          # linhas ∂/∂x, ∂/∂y
        bm = np.zeros((3, 24))
        bm[0, 0::6] = dx[0]
        bm[1, 1::6] = dx[1]
        bm[2, 0::6], bm[2, 1::6] = dx[1], dx[0]
        bb = np.zeros((3, 24))
        bb[0, 4::6] = dx[0]
        bb[1, 3::6] = -dx[1]
        bb[2, 4::6], bb[2, 3::6] = dx[1], -dx[0]
        g_xi = (1 - eta) / 2 * self.tie["B"] + (1 + eta) / 2 * self.tie["D"]
        g_eta = (1 - xi) / 2 * self.tie["C"] + (1 + xi) / 2 * self.tie["A"]
        bs = np.linalg.solve(jac, np.vstack([g_xi, g_eta]))   # [γxz, γyz] = J⁻¹·[γ_ξ, γ_η]
        bd = np.zeros(24)
        bd[5::6] = n
        bd[0::6] = 0.5 * dx[1]                                # θz − ½(v,x − u,y)
        bd[1::6] = -0.5 * dx[0]
        return bm, bb, bs, bd

    def _b_inc(self, xi, eta) -> np.ndarray:
        """Modos incompatíveis (u: a1, a2; v: a3, a4) com o jacobiano do centro (Taylor, Beresford e Wilson)."""
        dp = np.linalg.solve(self.j0, np.array([[-2 * xi, 0.0], [0.0, -2 * eta]]))   # colunas: P1, P2
        b = np.zeros((3, 4))
        b[0, 0:2] = dp[0]
        b[1, 2:4] = dp[1]
        b[2, 0:2], b[2, 2:4] = dp[1], dp[0]
        return b

    def esforcos(self, ul: np.ndarray, xi: float = 0.0, eta: float = 0.0) -> dict[str, float]:
        """Esforços por metro no ponto (ξ, η) a partir dos 24 GL locais."""
        jac = self._jac(xi, eta)
        bm, bb, bs, _bd = self._b(xi, eta, jac)
        alfa = -self.kii_inv @ (self.kci.T @ ul)
        bi = self._b_inc(xi, eta) * (self.det0 / np.linalg.det(jac))
        n = self.dm @ (bm @ ul + bi @ alfa)
        m = self.db @ (bb @ ul)
        q = self.ds @ (bs @ ul)
        nf, _d = _forma(xi, eta)
        solo = -self.kw * np.array([nf @ ul[g::6] for g in range(3)])   # força do apoio elástico na casca, kN/m²
        return {"nx": n[0], "ny": n[1], "nxy": n[2], "mx": m[0], "my": m[1], "mxy": m[2], "qx": q[0], "qy": q[1],
                "solo_x": solo[0], "solo_y": solo[1], "solo_z": solo[2], "eixos": tuple(self.r.ravel())}


# IU.F14 (05/12/2026, desempenho): a matriz local de cada casca guardada pelo conteúdo (os dados da casca e as
# coordenadas dos quatro nós, em pickle: a mesma entrada byte a byte dá a mesma conta). Cada resolução do pórtico
# (casos, desaprumo, vento, γz, grelhas) montava de novo as mesmas cascas, duas vezes (conferência e montagem). O
# `_Local` não muda depois de criado (`forcas` e `esforcos` devolvem vetor novo). Passou do limite, recomeça.
_MEMORIA_LOCAIS: dict = {}
MEMORIA_LOCAIS_MAX = 4000


def local(c: Casca, nos) -> _Local:
    """`_Local(c, nos)` guardado pelo conteúdo (mesma conta, mesmo resultado)."""
    import pickle
    chave = pickle.dumps((c.nos, c.e, c.nu, c.t, c.pressao, c.carga, c.f_membrana, c.f_flexao, c.f_torcao, c.kh, c.kv,
                          c.empenada, c.drilling,
                          tuple(tuple(nos[k]) for k in c.nos)), protocol=pickle.HIGHEST_PROTOCOL)
    loc = _MEMORIA_LOCAIS.get(chave)
    if loc is None:
        loc = _Local(c, nos)
        if len(_MEMORIA_LOCAIS) >= MEMORIA_LOCAIS_MAX:
            _MEMORIA_LOCAIS.clear()
        _MEMORIA_LOCAIS[chave] = loc
    return loc


# solo_x, solo_y, solo_z: força por área que o apoio elástico (Winkler) faz na casca, eixos locais (S.7b2); solo_z > 0
# é compressão do solo sob a base (w < 0)
ESFORCOS = ("nx", "ny", "nxy", "mx", "my", "mxy", "qx", "qy", "solo_x", "solo_y", "solo_z")

__all__ = ["EMPENAMENTO_MAXIMO", "ESFORCOS", "FATOR_DRILLING", "KAPPA", "Casca", "eixos"]
