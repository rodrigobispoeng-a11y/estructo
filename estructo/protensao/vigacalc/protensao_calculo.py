"""Dimensionamento de vigas protendidas com monocordoalhas engraxadas (pós-tração sem aderência):
pré-dimensionamento do número de cordoalhas, traçado do cabo médio, perdas, hiperestático de
protensão, tensões no ato e em serviço, ELU com a armadura passiva necessária e flecha.

Fluxo inspirado no editor de lajes protendidas e no V-PRO do TQS (pedido do Rodrigo em
03/11/2026; docs/protensao/DIMENSIONAMENTO.md):

1. esforços das cargas da viga (esforcos.py, os mesmos do VigaCalc);
2. traçado em parábolas: pontos altos sobre os apoios internos (com contracurva até o ponto de
   inflexão), ponto baixo onde o momento positivo do tramo é máximo e ancoragens no centroide;
3. número de cordoalhas pela carga balanceada (T. Y. Lin, 1963): w_bal = 8·P·f/ℓ² equilibra a
   fração β da carga permanente no tramo que governa; nos outros tramos a flecha do cabo é
   reduzida para balancear a mesma fração;
4. perdas imediatas (atrito e encunhamento, 9.6.3.3; encurtamento elástico, 9.6.3.3.2.1) e
   progressivas (processo simplificado de 9.6.3.4.2);
5. hiperestático de protensão pelo método dos deslocamentos (elementos de viga com a curvatura
   imposta M1/EI, M1 = −P·e): M_hip = M_p − M1, linear entre os apoios;
6. tensões (estádio I, seção bruta) no ato (17.2.4.3.2) e nas combinações quase permanente,
   frequente e rara, com os limites do nível de protensão (Tabela 13.4, 17.3.4);
7. ELU com Δσp das armaduras não aderentes (17.2.2) e o hiperestático como ação (γp), dando a
   armadura passiva necessária ao longo da viga, com a mínima;
8. se alguma verificação falha, o número de cordoalhas sobe até passar (ou até o máximo).

Unidades: x em m (origem no eixo do primeiro apoio, como em esforcos.py), ordenadas do cabo em
cm a partir do fundo da viga, seção em cm, forças em kN, momentos em kN·m, tensões em MPa
(compressão negativa). As cargas do VigaCalc estão em tf e tf·m (× 10, D2). Sem Streamlit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.concreto import ancoragem as anc
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

from . import esforcos as ef

# Conversão tf → kN do app (D2 do VigaCalc, `Criterios.kn_por_tf` = 10). O motor único de `estructo/vigas` não tem esse
# campo (a borda do Estructo é kN, D-17); a convenção do app fica aqui, no ponto em que ele lê tf.
KN_TF = 10.0

# NBR 6118, Tabela 8.2: φ(t∞, t0) e εcs(t∞, t0) (‰) por umidade U (%), espessura fictícia
# 2Ac/u (20 e 60 cm) e idade t0 (5, 30 e 60 dias)
_U = (40.0, 55.0, 75.0, 90.0)
_T0 = (5.0, 30.0, 60.0)
_PHI = {  # [U][espessura 20 / 60][t0]
    40.0: ((4.6, 3.4, 2.9), (3.8, 3.0, 2.7)),
    55.0: ((3.9, 2.9, 2.5), (3.3, 2.6, 2.3)),
    75.0: ((2.8, 2.2, 1.9), (2.4, 2.0, 1.8)),
    90.0: ((2.0, 1.6, 1.4), (1.9, 1.6, 1.4)),
}
_ECS = {
    40.0: ((-0.53, -0.44, -0.39), (-0.47, -0.45, -0.43)),
    55.0: ((-0.48, -0.41, -0.36), (-0.43, -0.41, -0.40)),
    75.0: ((-0.36, -0.33, -0.30), (-0.32, -0.31, -0.31)),
    90.0: ((-0.18, -0.17, -0.17), (-0.15, -0.15, -0.15)),
}
# NBR 6118, Tabela 8.4: ψ1000 (%) das cordoalhas de relaxação baixa (RB) por σp0/fptk
_PSI1000_RB = ((0.5, 0.0), (0.6, 1.3), (0.7, 2.5), (0.8, 3.5))
# NBR 6118, Tabela 8.4: ψ1000 (%) das cordoalhas de relaxação normal (RN) (VP.7, 06/12/2026: o V-PRO do TQS usa RN
# por padrão)
_PSI1000_RN = ((0.5, 0.0), (0.6, 3.5), (0.7, 7.0), (0.8, 12.0))

NIVEIS = {
    1: "Nível 1 — protensão parcial (CAA I e II, pós-tração)",
    2: "Nível 2 — protensão limitada (CAA III e IV, pós-tração)",
    3: "Nível 3 — protensão completa",
}
ATIVAS = {"ini": "Na ponta inicial", "fim": "Na ponta final", "ambas": "Nas duas pontas"}
COMBOS = {"ato": "Ato da protensão", "qp": "Quase permanente", "freq": "Frequente",
          "rara": "Rara"}


class ErroProtensao(ValueError):
    """Dado impossível; a mensagem vai para a tela."""


def fctm(fck: float) -> float:
    """fct,m (MPa) de 8.2.5, também para o fckj do ato abaixo de 20 MPa (antes o app usava o
    fctm de 20 MPa para qualquer fckj menor, o que superestimava o limite de tração do ato).

    D-570 (decidida pelo Eng. Rodrigo em 23/11/2026: «use a da NBR 6118:2023»): acima de 50 MPa,
    fct,m = 2,12·ln[1 + 0,1·(fck + 8)] (NBR 6118:2023, 8.2.5), a mesma de `flexao.concreto` e de
    `normas.materiais_6118`; o app trazia 2,12·ln(1 + 0,11·fck), a fórmula da edição de 2014. Ponto único:
    `concreto.ancoragem.fctm` (otimização, item 5)."""
    return anc.fctm(fck)


def _interp_tab(xs, ys, x):
    x = min(max(x, xs[0]), xs[-1])
    return float(np.interp(x, xs, ys))


def fluencia_retracao(umidade: float, espessura: float, t0: float) -> tuple[float, float]:
    """φ(t∞, t0) e εcs(t∞, t0) da Tabela 8.2 da NBR 6118 (interpolação linear em U, na
    espessura fictícia 2Ac/u em cm, de 20 a 60, e em t0 em dias, de 5 a 60; fora disso, o valor
    da borda). εcs sai como deformação (negativa = encurtamento)."""
    def tab(t):
        por_u = []
        for u in _U:
            v20 = _interp_tab(_T0, t[u][0], t0)
            v60 = _interp_tab(_T0, t[u][1], t0)
            por_u.append(_interp_tab((20.0, 60.0), (v20, v60), espessura))
        return _interp_tab(_U, por_u, umidade)
    return tab(_PHI), tab(_ECS) / 1000.0


def psi1000(razao: float, relaxacao: str = "RB") -> float:
    """ψ1000 (fração) da Tabela 8.4, cordoalha RB (padrão) ou RN, interpolado em σp0/fptk (0 abaixo de 0,5)."""
    if razao <= 0.5:
        return 0.0
    tab = _PSI1000_RN if relaxacao == "RN" else _PSI1000_RB
    xs, ys = zip(*tab)
    if razao > 0.8:          # extrapolação linear do último trecho (fora da tabela)
        inc = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        return (ys[-1] + (razao - 0.8) * inc) / 100.0
    return _interp_tab(xs, ys, razao) / 100.0


# ---------------------------------------------------------------- dados


@dataclass(frozen=True)
class Parametros:
    """Critérios do dimensionamento (valores padrão editáveis na tela)."""

    ap: float = 0.987                # cm² por cordoalha Ø12,7 CP190 RB (área mínima, NBR 7483)
    fptk: float = 1900.0             # MPa
    fpyk: float = 1710.0             # MPa (0,9·fptk, relaxação baixa)
    ep: float = 200_000.0            # MPa, cordoalhas (8.4.4)
    mu: float = 0.05                 # atrito cordoalha engraxada × bainha de PEAD (9.6.3.3.2.2)
    k: float | None = None           # 1/m; None = 0,01·μ (9.6.3.3.2.2)
    encunhamento: float = 6.0        # mm, acomodação das cunhas (catálogo; valor usual)
    ativa: str = "ini"               # ponta(s) de protensão: "ini", "fim" ou "ambas"
    a_inf: float = 4.0               # cm, ordenada mínima do cabo médio (do fundo)
    a_sup: float = 4.0               # cm, distância mínima do cabo médio ao topo
    y_ancoragem: float | None = None  # cm do fundo nas ancoragens; None = centroide
    inflexao: float = 0.10           # fração do vão da contracurva sobre os apoios internos
    # trecho reto e horizontal do cabo junto às ancoragens, em m a partir das pontas do modelo
    # (eixo dos apoios extremos ou ponta do balanço); a página converte os 50 cm sugeridos a
    # partir da face (Rodrigo, 05/11/2026; D69)
    reto_ancoragem: tuple[float, float] = (0.0, 0.0)
    beta: float = 0.80               # fração da carga permanente balanceada (60 a 80 %)
    n_fixo: int = 0                  # cordoalhas impostas pelo usuário (0 = automático)
    n_max: int = 60
    fckj: float = 25.0               # MPa no ato da protensão
    t0: float = 7.0                  # dias, idade na protensão
    umidade: float = 75.0            # %, Tabela 8.2
    agregado: str = "granito"        # αE (8.2.8)
    psi1: float = 0.4                # Tabela 11.2
    psi2: float = 0.3
    nivel: int = 1                   # Tabela 13.4
    gama_p_ato: float = 1.1          # 17.2.4.3.2
    gama_p_hip_desf: float = 1.2     # hiperestático desfavorável (11.7.1, Tabela 11.1)
    gama_p_hip_fav: float = 0.9
    comp_servico: float = 0.60       # limite de compressão em serviço, fração de fck (hipótese)
    perda_diferida: float | None = None  # fração fixa (como no TQS Lajes); None = calculada
    # φ e εcs informados (critérios do V-PRO do TQS: φ = 2,0 e εcs = 0,00038, W.10b); None = Tabela 8.2
    phi: float | None = None
    eps_cs: float | None = None
    relaxacao: str = "RB"            # "RB" ou "RN" (Tabela 8.4); o V-PRO usa RN por padrão (VP.7)
    gama_pp: float = 2.5             # tf/m³, peso próprio no ato
    frac_g_ato: float = 0.70         # fração de g mobilizada no ato (hipótese; mínimo = pp)
    dl: float = 5.0                  # cm, d′ da armadura passiva
    fyk: float = 500.0               # MPa, armadura passiva
    fywk: float = 500.0              # MPa, estribos
    sigma_s_ato: float = 250.0       # MPa, acréscimo máximo na armadura do ato (barras
    #                                  nervuradas, 17.2.4.3.2; 150 MPa para fios e barras lisas)
    lim_flecha: float = 250.0        # ℓ/...
    # m, raio mínimo de curvatura da cordoalha (o mesmo 2,5 m do V-PRO, D-897). D-1700: no balanço em que o cabo não
    # sobe da ancoragem ao alto do apoio sem passar dele, o cabo passa direto (uma parábola da ponta ao vão)
    raio_minimo: float = 2.5

    @property
    def k_ondulacao(self) -> float:
        return 0.01 * self.mu if self.k is None else self.k

    @property
    def sigma_pi(self) -> float:
        """σpi ≤ 0,80·fptk e ≤ 0,88·fpyk: pós-tração, cordoalhas engraxadas RB (9.6.1.2.1)."""
        return min(0.80 * self.fptk, 0.88 * self.fpyk)

    @property
    def pi(self) -> float:
        """Força na saída do macaco por cordoalha (kN)."""
        return self.sigma_pi * self.ap / 10.0


@dataclass(frozen=True)
class SecaoProt:
    """Seção bruta (fx.Secao) e as grandezas do estádio I medidas do fundo."""

    sec: fx.Secao

    @property
    def h(self) -> float:
        return self.sec.h

    @property
    def area(self) -> float:
        return self.sec.area

    @property
    def inercia(self) -> float:
        return self.sec.inercia

    @property
    def yb(self) -> float:
        """Centroide a partir do fundo (cm)."""
        return self.sec.h - self.sec.y_cg

    @property
    def yt(self) -> float:
        return self.sec.y_cg

    @property
    def w_inf(self) -> float:
        return self.inercia / self.yb

    @property
    def w_sup(self) -> float:
        return self.inercia / self.yt

    @property
    def perimetro(self) -> float:
        s = self.sec
        return 2.0 * (s.bf + s.h) if s.tipo == pm.SECAO_T else 2.0 * (s.bw + s.h)


# ---------------------------------------------------------------- traçado


@dataclass
class Tracado:
    """Cabo médio: ordenadas (cm do fundo) dos pontos notáveis e a curva y(x)."""

    nos: list[float]                 # m, apoios
    y_nos: list[float]               # cm, ordenada sobre cada apoio (ancoragem nas pontas)
    x_baixo: list[float | None]      # m, ponto baixo de cada tramo (None no balanço)
    y_baixo: list[float | None]
    tipo_nos: list[str]              # "anc" (ancoragem na ponta) ou "alto" (apoio interno)
    inflexao: float
    # edição manual da elevação (Rodrigo, 03/11/2026), aplicada em ordem sobre o automático:
    # ("ponto", x, y) | ("trecho", x1, x2, y) | ("simetria", x, lado: "esq"/"dir" = lado que vale)
    edicoes: tuple = ()
    # trecho reto e horizontal junto às ancoragens (m, das pontas do modelo; D69): depois dele o
    # cabo desce em contracurva curta (inflexão a λ·ℓ do fim do reto, como sobre os apoios
    # internos; duas parábolas com inclinação nula nas duas pontas) até o ponto baixo, sem quebra
    reto: tuple[float, float] = (0.0, 0.0)
    # D-1700 (OBRA-9 R02, VPROT203: balanço de 0,68 m com o cabo C3 do TQS numa parábola só, da ponta ao vão): balanço
    # inicial/final em que o cabo PASSA DIRETO pelo apoio, sem subir ao alto (a curva do raio mínimo não cabe nele);
    # o meio tramo vizinho vai da ancoragem na ponta do balanço ao ponto baixo
    passante: tuple[bool, bool] = (False, False)

    def _tramo(self, x: float) -> int:
        for k in range(len(self.nos) - 1):
            if x <= self.nos[k + 1] + 1e-12:
                return k
        return len(self.nos) - 2

    def y(self, x: float) -> float:
        """Ordenada do cabo médio (cm) em x (m): o traçado automático com as edições manuais."""
        return self._y_ed(len(self.edicoes), x)

    # ------------------------------------------------------------ edição manual
    def _y_ed(self, i: int, x: float) -> float:
        """Ordenada depois das i primeiras edições. Cada edição muda só o trecho entre as
        referências vizinhas (apoios e pontas das edições anteriores), com concordância suave
        (inclinação contínua): o cabo não ganha quebra."""
        if i == 0:
            return self._y_auto(x)
        ed = self.edicoes[i - 1]
        tipo = ed[0]
        if tipo == "simetria":
            xs, lado = float(ed[1]), ed[2]
            xm = 2 * xs - x
            alvo = x > xs if lado == "esq" else x < xs
            if alvo and self.nos[0] - 1e-9 <= xm <= self.nos[-1] + 1e-9:
                return self._y_ed(i - 1, xm)
            return self._y_ed(i - 1, x)
        y_ant = self._y_ed(i - 1, x)
        if tipo == "ponto":
            x0, y0 = float(ed[1]), float(ed[2])
            xa, xb = self._refs(i - 1, x0, x0)
            if not xa <= x <= xb:
                return y_ant
            d = y0 - self._const(i - 1, x0)
            return y_ant + d * _sino(x, xa, x0, xb)
        x1, x2, y0 = float(ed[1]), float(ed[2]), float(ed[3])
        if x1 <= x <= x2:
            return y0
        xa, xb = self._refs(i - 1, x1, x2)
        if xa <= x < x1:                       # concordância: do automático (em xa) ao trecho
            w = _suave((x - xa) / (x1 - xa)) if x1 > xa else 1.0
        elif x2 < x <= xb:
            w = _suave((xb - x) / (xb - x2)) if xb > x2 else 1.0
        else:
            return y_ant
        return (1 - w) * y_ant + w * y0

    def _refs(self, i: int, a: float, b: float) -> tuple[float, float]:
        """Referências mais próximas à esquerda de a e à direita de b: apoios, pontas da viga e
        pontos das edições anteriores (que ficam como estão)."""
        refs = list(self.nos)
        for ed in self.edicoes[:i]:
            refs += [float(v) for v in (ed[1:3] if ed[0] == "trecho" else ed[1:2])]
        esq = [r for r in refs if r < a - 1e-6]
        dir_ = [r for r in refs if r > b + 1e-6]
        return (max(esq) if esq else a), (min(dir_) if dir_ else b)

    def _const(self, i: int, x: float) -> float:
        cache = self.__dict__.setdefault("_cache_ed", {})
        if (i, x) not in cache:
            cache[(i, x)] = self._y_ed(i, x)
        return cache[(i, x)]

    def _vao_do_cabo(self, k: int) -> tuple:
        """(x0, x1, y0, y1, tipo0, tipo1, reto0, reto1) do trecho do cabo do tramo k: o tramo, ou, com o balanço
        vizinho passante (D-1700), do tramo estendido até a ponta do balanço (ancoragem)."""
        n = len(self.nos) - 1
        i0, i1 = k, k + 1
        if self.passante[0] and k == 1 and n >= 2:
            i0 = 0
        if self.passante[1] and k == n - 2 and n >= 2:
            i1 = n
        t0 = "anc" if i0 != k else self.tipo_nos[i0]
        t1 = "anc" if i1 != k + 1 else self.tipo_nos[i1]
        r0 = self.reto[0] if (i0 == 0 and t0 == "anc") else 0.0
        r1 = self.reto[1] if (i1 == n and t1 == "anc") else 0.0
        return self.nos[i0], self.nos[i1], self.y_nos[i0], self.y_nos[i1], t0, t1, r0, r1

    def _y_auto(self, x: float) -> float:
        k = self._tramo(x)
        n = len(self.nos) - 1
        if n >= 2 and ((self.passante[0] and k == 0) or (self.passante[1] and k == n - 1)):
            k = 1 if k == 0 else n - 2               # D-1700: o balanço passante segue o cabo do tramo vizinho
        x0, x1, ya, yb, t0, t1, r0, r1 = self._vao_do_cabo(k)
        xb, ylo = self.x_baixo[k], self.y_baixo[k]
        L = x1 - x0
        if xb is None:                               # balanço: alto no apoio, desce à ponta
            if t0 == "anc":                          # ponta livre à esquerda
                if x <= x0 + r0:
                    return ya
                s = (x1 - x) / (L - r0)
                return yb - (yb - ya) * s * s
            if x >= x1 - r1:
                return yb
            s = (x - x0) / (L - r1)
            return ya - (ya - yb) * s * s
        if x <= xb:
            if r0 > 0:
                if x <= x0 + r0:
                    return ya
                a = xb - x0 - r0
                return _meia(x - x0 - r0, a, ya, ylo, "alto", min(self.inflexao * L, 0.5 * a))
            return _meia(x - x0, xb - x0, ya, ylo, t0, self.inflexao * L)
        if r1 > 0:
            if x >= x1 - r1:
                return yb
            a = x1 - r1 - xb
            return _meia(x1 - r1 - x, a, yb, ylo, "alto", min(self.inflexao * L, 0.5 * a))
        return _meia(x1 - x, x1 - xb, yb, ylo, t1, self.inflexao * L)

    def pontos(self, passo: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
        xs = _grade(self.nos, passo)
        return xs, np.array([self.y(x) for x in xs])

    def flecha(self, k: int) -> float:
        """Flecha f do cabo no tramo k: da corda entre os apoios ao ponto baixo (cm). Com edição
        manual, a maior distância da corda ao cabo no tramo."""
        xb = self.x_baixo[k]
        if xb is None:
            return 0.0
        x0, x1 = self.nos[k], self.nos[k + 1]
        if self.edicoes:
            ya, yb = self.y(x0), self.y(x1)
            xs = np.linspace(x0, x1, 81)
            return max(0.0, max(ya + (yb - ya) * (x - x0) / (x1 - x0) - self.y(x) for x in xs))
        x0, x1, y0, y1, *_ = self._vao_do_cabo(k)      # D-1700: corda da ponta do balanço passante
        corda = y0 + (y1 - y0) * (xb - x0) / (x1 - x0)
        return corda - self.y_baixo[k]


def _suave(t: float) -> float:
    """Concordância de 0 a 1 com inclinação nula nas duas pontas (3t² − 2t³)."""
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _sino(x: float, xa: float, x0: float, xb: float) -> float:
    """1 em x0, 0 em xa e xb, inclinação nula nos três: o cabo passa no ponto editado sem mudar
    a inclinação ali e volta ao traçado anterior nas referências."""
    if x <= x0:
        return 1.0 if x0 <= xa else _suave((x - xa) / (x0 - xa))
    return 1.0 if xb <= x0 else _suave((xb - x) / (xb - x0))


def _meia(s: float, a: float, y_ap: float, y_lo: float, tipo: str, lam: float) -> float:
    """Meio tramo, do apoio (s = 0) ao ponto baixo (s = a, inclinação nula). Na ancoragem, uma
    parábola; no apoio interno, duas parábolas tangentes no ponto de inflexão a λ·ℓ do apoio,
    que fica sobre a reta entre o ponto alto e o baixo (inclinação nula nos dois)."""
    if a <= 0:
        return y_lo
    if tipo == "anc" or lam <= 0 or lam >= a:
        r = (a - s) / a
        return y_lo + (y_ap - y_lo) * r * r
    a1, a2 = lam, a - lam
    y_inf = y_ap - (y_ap - y_lo) * a1 / a
    if s <= a1:
        return y_ap - (y_ap - y_inf) * (s / a1) ** 2
    return y_lo + (y_inf - y_lo) * ((a - s) / a2) ** 2


def _grade(nos: list[float], passo: float) -> np.ndarray:
    xs = []
    for a, b in zip(nos, nos[1:]):
        n = max(int(math.ceil((b - a) / passo)), 8)
        xs.extend(np.linspace(a, b, n + 1)[:-1])
    xs.append(nos[-1])
    return np.array(xs)


# ---------------------------------------------------------------- análise (elementos de viga)


_CACHE_FE: dict = {}


def _montar_fe(nos, ext, molas, xs, ei):
    """Rigidez da viga (elementos de Hermite) com os apoios, e a inversa da parte livre. A mesma
    malha e os mesmos apoios servem a todas as chamadas de um dimensionamento (o hiperestático
    com P0 e P∞, as várias tentativas de n e a flecha), então a inversa fica guardada."""
    chave = (tuple(nos), tuple(ext), tuple(molas), xs.tobytes(), round(ei, 6))
    if chave in _CACHE_FE:
        return _CACHE_FE[chave]
    n = len(xs)
    L = np.diff(xs)
    K = np.zeros((2 * n, 2 * n))
    k = ei / L ** 3
    blocos = np.stack([
        np.stack([12 * k, 6 * L * k, -12 * k, 6 * L * k], 1),
        np.stack([6 * L * k, 4 * L * L * k, -6 * L * k, 2 * L * L * k], 1),
        np.stack([-12 * k, -6 * L * k, 12 * k, -6 * L * k], 1),
        np.stack([6 * L * k, 2 * L * L * k, -6 * L * k, 4 * L * L * k], 1)], 1)
    for a in range(4):
        for b in range(4):
            np.add.at(K, (2 * np.arange(n - 1) + a, 2 * np.arange(n - 1) + b), blocos[:, a, b])
    fixos = set()
    ks = np.zeros(2 * n)
    i_nos = [int(np.argmin(abs(xs - x))) for x in nos]
    for j, i in enumerate(i_nos):
        if 0 < j < len(nos) - 1:
            fixos.add(2 * i)
            continue
        lado = 0 if j == 0 else 1
        e = ext[lado]
        if e == ef.LIVRE:
            continue
        fixos.add(2 * i)
        if e == ef.ENGASTE:
            fixos.add(2 * i + 1)
        elif e == ef.PILAR and molas[lado] > 0:
            ks[2 * i + 1] = molas[lado] * ei
    livres = np.array([d for d in range(2 * n) if d not in fixos])
    Kl = K + np.diag(ks)
    inv = np.linalg.inv(Kl[np.ix_(livres, livres)])
    if len(_CACHE_FE) > 16:
        _CACHE_FE.clear()
    _CACHE_FE[chave] = (K, livres, inv)
    return _CACHE_FE[chave]


def _fe(nos: list[float], ext: tuple[str, str], molas: tuple[float, float], xs: np.ndarray,
        m_imp: np.ndarray, ei: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Viga contínua com a curvatura livre M_imp/EI (kN·m e kN·m²) e nenhuma carga externa.
    Elementos de Hermite entre os pontos de xs (que contêm os apoios): os deslocamentos nodais
    são exatos e as reações também. Devolve (v em m, para cima; forças nodais de reação em kN;
    binários de reação em kN·m, anti-horários). Molas: rigidez dos pilares em EI/m."""
    xs = np.asarray(xs, dtype=float)
    m_imp = np.asarray(m_imp, dtype=float)
    n = len(xs)
    K, livres, inv = _montar_fe(nos, ext, molas, xs, ei)
    L = np.diff(xs)
    f = np.zeros(2 * n)
    for r, w in ((-math.sqrt(0.6), 5 / 9), (0.0, 8 / 9), (math.sqrt(0.6), 5 / 9)):
        xi = (r + 1) / 2
        m = m_imp[:-1] + (m_imp[1:] - m_imp[:-1]) * xi
        fator = m * w * L / 2
        idx = 2 * np.arange(n - 1)
        np.add.at(f, idx, (-6 + 12 * xi) / L ** 2 * fator)
        np.add.at(f, idx + 1, (-4 + 6 * xi) / L * fator)
        np.add.at(f, idx + 2, (6 - 12 * xi) / L ** 2 * fator)
        np.add.at(f, idx + 3, (-2 + 6 * xi) / L * fator)
    u = np.zeros(2 * n)
    u[livres] = inv @ f[livres]
    r = K @ u - f
    return u[0::2], r[0::2], r[1::2]


def _momento_reacoes(xs: np.ndarray, rv: np.ndarray, rm: np.ndarray) -> np.ndarray:
    """Momento (positivo traciona embaixo) das reações à esquerda de cada ponto."""
    # só os nós com reação contam (os outros têm resíduo numérico nulo)
    ativos = np.nonzero((np.abs(rv) > 1e-9) | (np.abs(rm) > 1e-9))[0]
    m = np.zeros(len(xs))
    for j in ativos:
        sel = xs > xs[j] + 1e-12
        m[sel] += rv[j] * (xs[sel] - xs[j]) - rm[j]
    return m


# ---------------------------------------------------------------- cargas


@dataclass
class Cargas:
    """Momentos das cargas (kN·m) num conjunto de abscissas x (m), sem redistribuição."""

    modelo: ef.Modelo
    x: np.ndarray
    mg: np.ndarray                   # permanente
    mq_max: np.ndarray               # variável alternada: só as parcelas positivas
    mq_min: np.ndarray               # só as negativas
    mpp: np.ndarray                  # carga permanente mobilizada no ato da protensão
    vg: np.ndarray
    vq_max: np.ndarray
    vq_min: np.ndarray
    # D-2530: envoltória das cargas no ELU (já ponderada) quando ela não é a do modelo de apoios simples: as da viga no
    # pórtico espacial, (x m, M máx, M mín kN·m, V máx, V mín kN). O serviço e o ato continuam com as deste modelo
    elu: tuple | None = None
    # D-4224: envoltória da variável que anda pela viga, uma posição por vez, já somada em mq_max, mq_min, vq_max e vq_min:
    # (M máx ≥ 0, M mín ≤ 0) em x, kN·m
    movel: tuple | None = None

    def no_elu(self, xs) -> tuple[np.ndarray, ...]:
        """(M máx, M mín, V máx, V mín) do ELU em xs; no salto do cortante sobre o apoio, os dois lados entram."""
        x, *series = self.elu
        lados = [np.array([np.interp(xs + d, x, s) for s in series]) for d in (-1e-6, 1e-6)]
        return tuple(np.maximum(a, b) if i in (0, 2) else np.minimum(a, b) for i, (a, b) in enumerate(zip(*lados)))


def cargas(m: ef.Modelo, pp: float, frac_g_ato: float = 0.0, moveis: tuple = ()) -> Cargas:
    """Momentos elásticos das cargas do VigaCalc (esforcos.py), em kN·m. pp em tf/m. No ato da
    protensão atua a fração frac_g_ato da carga permanente, nunca menos que o peso próprio
    (ponto a ponto, o de maior módulo). moveis: as posições da carga que anda pela viga, cada uma com as suas
    (pontuais, distribuídas), em tf; só uma atua por vez, junto com as outras variáveis."""
    ef._validar(m)
    eg, eqs = ef._casos(m)
    x = np.array(eg.x)
    mq = np.array([d.m for d in eqs]) if eqs else np.zeros((1, len(x)))
    vq = np.array([d.v for d in eqs]) if eqs else np.zeros((1, len(x)))
    mpp_mod = ef.Modelo([ef.Tramo(t.vao, pp, 0.0) for t in m.tramos], m.ext, [], [],
                        m.pilares, m.i_viga)
    epp, _ = ef._casos(mpp_mod)
    xpp = np.array(epp.x)
    mpp = np.interp(x, xpp, epp.m)
    mf = frac_g_ato * np.array(eg.m)
    mpp = np.where(abs(mf) > abs(mpp), mf, mpp)
    c = KN_TF
    cg = Cargas(m, x, c * np.array(eg.m), c * np.where(mq > 0, mq, 0).sum(0),
                c * np.where(mq < 0, mq, 0).sum(0), c * mpp, c * np.array(eg.v),
                c * np.where(vq > 0, vq, 0).sum(0), c * np.where(vq < 0, vq, 0).sum(0))
    if not moveis:
        return cg
    mm, vm = [np.zeros(len(x))], [np.zeros(len(x))]
    for pontuais, distribuidas in moveis:
        cs = ef._por_tramo(m, list(pontuais), list(distribuidas), [0.0] * m.n)
        d = ef._caso(m, cs, [cs], max(160, ef.PONTOS // m.n))
        mm.append(np.interp(x, d.x, d.m))
        vm += [np.interp(x + lado, d.x, d.v) for lado in (-1e-6, 1e-6)]
    mm, vm = c * np.array(mm), c * np.array(vm)
    return replace(cg, mq_max=cg.mq_max + mm.max(0), mq_min=cg.mq_min + mm.min(0), vq_max=cg.vq_max + vm.max(0),
                   vq_min=cg.vq_min + vm.min(0), movel=(mm.max(0), mm.min(0)))


_CACHE_M0: dict = {}


def _m0_permanente(m: ef.Modelo, k: int) -> float:
    """Maior momento do tramo k biapoiado com as cargas permanentes dele (tf·m)."""
    chave = (repr(m), k)
    if chave not in _CACHE_M0:
        if len(_CACHE_M0) > 256:
            _CACHE_M0.clear()
        _CACHE_M0[chave] = _m0_perm(m, k)
    return _CACHE_M0[chave]


def _m0_perm(m: ef.Modelo, k: int) -> float:
    a, b = m.nos[k], m.nos[k + 1]
    t = m.tramos[k]
    pont = [ef.Pontual(c.x - a, c.p) for c in m.pontuais
            if c.tipo == ef.G and a - 1e-9 <= c.x <= b + 1e-9]
    distr = []
    for d in m.distribuidas:
        if d.tipo != ef.G:
            continue
        x1, x2 = max(d.x1, a), min(d.x2, b)
        if x2 - x1 > 1e-9:
            def w(x):
                return d.w1 + (d.w2 - d.w1) * (x - d.x1) / (d.x2 - d.x1)
            distr.append(ef.Distribuida(x1 - a, x2 - a, w(x1), w(x2)))
    mod = ef.Modelo([ef.Tramo(t.vao, t.g, 0.0)], (ef.SIMPLES, ef.SIMPLES), pont, distr)
    eg, _ = ef._casos(mod)
    return max(max(eg.m), 0.0)


# ---------------------------------------------------------------- perdas


@dataclass
class Perdas:
    """Força por cordoalha ao longo do cabo (kN) em cada etapa e as perdas médias."""

    x: np.ndarray
    p_i: float                       # na saída do macaco
    p_atrito: np.ndarray             # após o atrito
    p_0: np.ndarray                  # após o encunhamento e o encurtamento elástico (P0)
    p_inf: np.ndarray                # tempo infinito
    w_encunhamento: list[float]      # m, alcance da acomodação em cada ponta ativa
    d_elastica: float                # MPa
    d_diferida: float                # MPa (média: retração, fluência e relaxação)
    phi: float
    eps_cs: float
    psi_inf: float
    sigma_cpg: float                 # MPa, no cabo, P0 + peso próprio (média)
    tempo: list[tuple[float, float]] = field(default_factory=list)   # (dias, P médio kN)

    @property
    def p0_medio(self) -> float:
        return float(np.mean(self.p_0))

    @property
    def pinf_medio(self) -> float:
        return float(np.mean(self.p_inf))


def _alfa_acumulado(x: np.ndarray, y_cm: np.ndarray) -> np.ndarray:
    """Soma dos desvios angulares Σα (rad) desde x[0], pela inclinação do traçado."""
    th = np.arctan(np.gradient(y_cm / 100.0, x))
    return np.concatenate([[0.0], np.cumsum(np.abs(np.diff(th)))])


def _encunhamento(s: np.ndarray, p: np.ndarray, area: float) -> tuple[np.ndarray, float]:
    """Acomodação das cunhas na ponta s = 0 (9.6.3.3.2.3): a área entre o diagrama de atrito e o
    seu espelho até o alcance w vale δ·Ep·Ap (kN·m). Com w maior que o cabo, a força cai por
    igual além do espelho."""
    def area_ate(i):
        return float(np.trapezoid(2.0 * (p[:i + 1] - p[i]), s[:i + 1]))
    if area_ate(len(s) - 1) >= area:
        lo, hi = 0, len(s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if area_ate(mid) < area else (lo, mid)
        # interpolação dentro do intervalo
        a0, a1 = area_ate(lo), area_ate(hi)
        t = (area - a0) / (a1 - a0) if a1 > a0 else 0.0
        w = s[lo] + t * (s[hi] - s[lo])
        pw = float(np.interp(w, s, p))
        return np.where(s < w, 2 * pw - p, p), w
    sobra = (area - area_ate(len(s) - 1)) / (s[-1] - s[0])
    return 2 * p[-1] - p - sobra, float(s[-1])


def perdas(tr: Tracado, sp: SecaoProt, par: Parametros, n: int, cg: Cargas, eci_j: float,
           eci_28: float) -> Perdas:
    xs, ys = tr.pontos()
    alfa = _alfa_acumulado(xs, ys)
    k = par.k_ondulacao
    area_enc = par.encunhamento / 1000.0 * par.ep * par.ap / 10.0     # kN·m
    pi = par.pi
    curvas_atr, curvas_enc, ws = [], [], []
    if par.ativa in ("ini", "ambas"):
        pa = pi * np.exp(-(par.mu * alfa + k * (xs - xs[0])))        # 9.6.3.3.2.2
        pe, w = _encunhamento(xs - xs[0], pa, area_enc)
        curvas_atr.append(pa), curvas_enc.append(pe), ws.append(w)
    if par.ativa in ("fim", "ambas"):
        alfa_f = alfa[-1] - alfa
        pa = pi * np.exp(-(par.mu * alfa_f + k * (xs[-1] - xs)))
        pe_r, w = _encunhamento((xs[-1] - xs)[::-1], pa[::-1], area_enc)
        curvas_atr.append(pa), curvas_enc.append(pe_r[::-1]), ws.append(w)
    p_atr = np.max(curvas_atr, axis=0)
    p_enc = np.max(curvas_enc, axis=0)

    # tensão no concreto junto ao cabo (média ao longo do cabo: sem aderência, a deformação do
    # cabo é a média da do concreto adjacente)
    e = (sp.yb - ys) / 100.0                                       # m, abaixo do centroide +
    mpp = np.interp(xs, cg.x, cg.mpp)
    I_m4 = sp.inercia / 1e8
    A_m2 = sp.area / 1e4

    def sigma_cabo(p_por, m=None):
        P = n * p_por
        m = mpp if m is None else m
        s = -P / A_m2 - P * e * e / I_m4 + m * e / I_m4             # kN/m²
        return float(np.mean(s)) / 1000.0                            # MPa (compressão < 0)

    # encurtamento elástico na protensão sucessiva das n cordoalhas (9.6.3.3.2.1)
    ap_j = par.ep / eci_j
    s_cp = sigma_cabo(p_enc)
    d_el = max(0.0, -ap_j * s_cp * (n - 1) / (2 * n)) if n > 1 else 0.0
    p0 = p_enc - d_el * par.ap / 10.0

    # perdas progressivas: processo simplificado de 9.6.3.4.2 (aços RB)
    esp = 2 * sp.area / sp.perimetro
    phi, ecs = fluencia_retracao(par.umidade, esp, par.t0)
    if getattr(par, "phi", None) is not None:
        phi = par.phi
    if getattr(par, "eps_cs", None) is not None:
        ecs = par.eps_cs
    sigma_p0 = float(np.mean(p0)) / par.ap * 10.0
    psi_inf = 2.5 * psi1000(sigma_p0 / par.fptk, getattr(par, "relaxacao", "RB"))   # 8.4.8
    chi = -math.log(1.0 - psi_inf)
    # σc,p0g das perdas progressivas: com o peso próprio (padrão do VigaCalc) ou, se a carga trouxer `mg_dif`, com toda
    # a carga permanente (V-PRO do TQS, VP.7)
    mg_dif = getattr(cg, "mg_dif", None)
    s_c = sigma_cabo(p0, None if mg_dif is None else np.interp(xs, cg.x, mg_dif))
    alfa_p = par.ep / eci_28
    eta = 1.0 + float(np.mean(e * e)) * A_m2 / I_m4
    rho = n * par.ap / sp.area
    # na norma σc,p0g é positiva na compressão; aqui a compressão é negativa
    num = ecs * par.ep + alfa_p * s_c * phi - sigma_p0 * chi
    den = (1.0 + chi) + (1.0 + 0.5 * phi) * alfa_p * eta * rho
    d_dif = max(0.0, -num / den)
    if par.perda_diferida is not None:
        d_dif = par.perda_diferida * sigma_p0
    p_inf = p0 - d_dif * par.ap / 10.0

    # evolução no tempo (forma das funções do ACI 209R; valores finais da NBR) — gráfico
    tempo = []
    for t in np.geomspace(1.0, 10_000.0, 40):
        fc = t ** 0.6 / (10.0 + t ** 0.6)
        fs = t / (35.0 + t)
        fr = min(1.0, (t / 41.67) ** 0.15 / 2.5)   # ψ(t)/ψ∞, ψ(t) = ψ1000·(t/41,67)^0,15
        frac = (fc * alfa_p * s_c * phi + fs * ecs * par.ep - fr * sigma_p0 * chi)
        frac = frac / num if num else 0.0
        tempo.append((float(t), float(np.mean(p0)) - min(1.0, max(frac, 0.0)) * d_dif * par.ap / 10.0))
    return Perdas(xs, pi, p_atr, p0, p_inf, ws, d_el, d_dif, phi, ecs, psi_inf, s_c, tempo)


# ---------------------------------------------------------------- resultado


@dataclass
class Verificacao:
    combo: str
    fibra: str                       # "inf" ou "sup"
    x: float
    sigma: float                     # MPa
    limite_t: float | None           # MPa, tração máxima (None = sem limite)
    limite_c: float                  # MPa, compressão máxima (negativo)
    criterio: str

    @property
    def ok(self) -> bool:
        if self.sigma < self.limite_c - 1e-6:
            return False
        return self.limite_t is None or self.sigma <= self.limite_t + 1e-6


@dataclass
class Dimensionamento:
    par: Parametros
    sp: SecaoProt
    cg: Cargas
    n: int
    tracado: Tracado
    perdas: Perdas
    x: np.ndarray                    # m, pontos de cálculo (os do traçado)
    y: np.ndarray                    # cm, cabo médio
    m1: np.ndarray                   # kN·m, isostático −P∞·e
    m_hip: np.ndarray                # kN·m, hiperestático (P∞)
    tensoes: dict                    # combo -> (σ_inf, σ_sup) arrays (MPa)
    limites: dict                    # combo -> (lim tração inf, sup, compressão, critério)
    verificacoes: list[Verificacao]
    as_inf: np.ndarray               # cm², passiva necessária embaixo (ELU e mínima)
    as_sup: np.ndarray
    as_min: float
    as_elu_inf: np.ndarray
    as_elu_sup: np.ndarray
    md: tuple[np.ndarray, np.ndarray]  # Md máximo e mínimo (kN·m)
    delta_sigma_p: float             # MPa (17.2.2)
    flechas: list[tuple[int, float, float, float]]  # (tramo, a imediata, a ∞, limite) em cm
    balanceamento: list[tuple[int, float, float]]   # (tramo, w_bal kN/m, g_eq kN/m)
    avisos: list[str] = field(default_factory=list)
    ok_elu: bool = True
    # armadura passiva do ato (17.2.4.3.2): resultante das trações do estádio I / σs,ato (cm²)
    as_ato_inf: np.ndarray | None = None
    as_ato_sup: np.ndarray | None = None
    cortante: "Cortante | None" = None
    elu_feito: bool = True

    @property
    def ok_els(self) -> bool:
        return all(v.ok for v in self.verificacoes)

    @property
    def ok(self) -> bool:
        return self.ok_els and self.ok_elu

    @property
    def ok_servico(self) -> bool:
        """Tensões em serviço: o que define o número de cordoalhas, como no TQS (a protensão
        atende o ELS e a armadura passiva completa o ELU; o ato não melhora com mais cordoalhas:
        falhando, pede armadura passiva no topo ou protensão em etapas)."""
        return all(v.ok for v in self.verificacoes if v.combo != "ato")

    @property
    def ok_ato(self) -> bool:
        return all(v.ok for v in self.verificacoes if v.combo == "ato")

    def mg(self) -> np.ndarray:
        return np.interp(self.x, self.cg.x, self.cg.mg)

    def p_total(self, inf: bool = True) -> np.ndarray:
        return self.n * (self.perdas.p_inf if inf else self.perdas.p_0)

    def m_protensao(self) -> np.ndarray:
        return self.m1 + self.m_hip

    def momento_cabo(self) -> tuple[np.ndarray, np.ndarray]:
        """Momentos externos que zeram a tração embaixo (M > 0) e em cima (M < 0) com P∞ e o
        hiperestático: P(e + Winf/A) − Mhip e −P(Wsup/A − e) − Mhip (o "momento do cabo" do
        TQS). O diagrama de momentos das cargas dentro dessa faixa não traciona a seção."""
        P = self.p_total()
        e = (self.sp.yb - self.y) / 100.0
        wa_i = self.sp.w_inf / self.sp.area / 100.0
        wa_s = self.sp.w_sup / self.sp.area / 100.0
        return P * (e + wa_i) - self.m_hip, -P * (wa_s - e) - self.m_hip

    def perfil_cm(self, passo: float = 20.0, ponta: float = 0.0
                  ) -> list[tuple[float, float]]:
        """Cabo médio para o detalhamento: (x em cm a partir da face inicial, ordenada em cm),
        a cada `passo` cm; `ponta` (cm) é a distância da face ao eixo do primeiro apoio."""
        L = (self.x[-1] - self.x[0]) * 100.0
        xs = np.arange(0.0, L + 1e-6, passo)
        if xs[-1] < L - 1e-6:
            xs = np.append(xs, L)
        return [(round(float(x) + ponta, 2), round(self.tracado.y(self.x[0] + x / 100.0), 2))
                for x in xs]


def _tensoes(sp: SecaoProt, P: np.ndarray, m_tot: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """σ = N/A ± M·y/I em MPa (compressão negativa; M positivo traciona embaixo)."""
    A, I = sp.area, sp.inercia
    s0 = -P / A * 10.0
    k = m_tot * 100.0 / I * 10.0
    return s0 + k * sp.yb, s0 - k * sp.yt


def _limites(par: Parametros, sp: SecaoProt, fck: float, combo: str
             ) -> tuple[float | None, float | None, float, str]:
    """(tração máx. embaixo, em cima, compressão máx., critério) para a combinação."""
    conc = fx.concreto(fck)
    fctk_inf = 0.7 * conc.fctm                                         # 8.2.5
    a_inf = 1.5 if sp.sec.tipo != pm.SECAO_T else 1.2                  # 17.3.4
    a_sup = 1.5 if sp.sec.tipo != pm.SECAO_T else 1.3
    comp = -par.comp_servico * fck
    if combo == "ato":
        t = 1.2 * fctm(par.fckj)                                       # 17.2.4.3.2
        return t, t, -0.7 * par.fckj, "17.2.4.3.2: σc ≤ 0,7·fckj e σt ≤ 1,2·fctm,j (γp = 1,1)"
    elsf = (a_inf * fctk_inf, a_sup * fctk_inf, comp,
            "ELS-F: σt ≤ α·fctk,inf (17.3.4)")
    elsd = (0.0, 0.0, comp, "ELS-D: sem tração (descompressão)")
    livre = (None, None, comp, "sem limite de tração (só compressão)")
    regra = {
        1: {"qp": elsf, "freq": livre, "rara": livre},
        2: {"qp": elsd, "freq": elsf, "rara": livre},
        3: {"qp": elsd, "freq": elsd, "rara": elsf},
    }[par.nivel]
    t_i, t_s, c, crit = regra[combo]
    if par.nivel == 1 and combo == "qp":
        crit += " — critério de pré-dimensionamento do nível 1 (o ELS-W da frequente fica " \
                "para a verificação de fissuras)"
    return t_i, t_s, c, crit


def _elu(sp: SecaoProt, fck: float, par: Parametros, md: float, y_cabo: float, P_ap: float,
         sigma_pinf: float, dsp: float) -> tuple[float, bool]:
    """Armadura passiva (cm²) na face tracionada para Md (kN·m, + traciona embaixo), com a
    armadura ativa não aderente a σpd = min(σp∞ + Δσp, fpyd) (17.2.2). Devolve (As, dútil)."""
    if abs(md) < 1e-9:
        return 0.0, True
    positivo = md > 0
    conc = fx.concreto(fck)
    fyd = par.fyk / 1.15 / 10.0                                        # kN/cm²
    fpyd = par.fpyk / 1.15
    np_ = P_ap * min(sigma_pinf + dsp, fpyd) / 10.0                     # kN
    h = sp.h
    d = h - par.dl
    dp = (h - y_cabo) if positivo else y_cabo                          # da fibra comprimida
    m = abs(md) * 100.0                                                # kN·cm

    def mr(x, as_):
        b = fx.bloco(x, sp.sec, positivo, conc)
        return b.rc * (d - b.z_c) - np_ * (d - dp), b.rc - np_ - as_ * fyd

    # momento resistente só com a ativa: x tal que Rc = Np
    lo, hi = 1e-6, h / conc.lam
    for _ in range(50):
        mid = (lo + hi) / 2
        b = fx.bloco(mid, sp.sec, positivo, conc)
        lo, hi = (mid, hi) if b.rc < np_ else (lo, mid)
    b = fx.bloco(lo, sp.sec, positivo, conc)
    mrd0 = np_ * (dp - b.z_c)
    if mrd0 >= m:
        return 0.0, True             # a ativa sozinha sobra: a ductilidade não governa
    # x que equilibra m tomando momentos na passiva
    lo2, hi2 = 1e-6, h / conc.lam
    for _ in range(50):
        mid = (lo2 + hi2) / 2
        bb = fx.bloco(mid, sp.sec, positivo, conc)
        mm = bb.rc * (d - bb.z_c) - np_ * (d - dp)
        lo2, hi2 = (mid, hi2) if mm < m else (lo2, mid)
    bb = fx.bloco(hi2, sp.sec, positivo, conc)
    as_ = max(0.0, (bb.rc - np_) / fyd)
    return as_, hi2 / d <= conc.xd_lim + 1e-9


def _elu_dupla(sp: SecaoProt, fck: float, par: Parametros, md: float, y_cabo: float, P_ap: float,
               sigma_pinf: float, dsp: float) -> tuple[float, float, bool]:
    """Como ``_elu``, com armadura dupla quando a linha neutra passa do limite de ductilidade
    (14.6.4.3 e 17.2.4.1, o mesmo das vigas comuns em ``vigas.flexao.dimensionar``): x = x_lim e o
    excedente ΔM vai para o binário As′ × As com braço d − d′. Devolve (As tracionada, As′
    comprimida, dútil); dútil só fica falso se a armadura comprimida cair fora da zona comprimida.
    D-1702 (OBRA-9 R02, VPROT201/204): antes a protendida recusava o ELU e pedia mais cordoalhas,
    que estouravam o ato."""
    as_, dutil = _elu(sp, fck, par, md, y_cabo, P_ap, sigma_pinf, dsp)
    if dutil:
        return as_, 0.0, True
    positivo = md > 0
    conc = fx.concreto(fck)
    a = fx.aco(par.fyk)
    fpyd = par.fpyk / 1.15
    np_ = P_ap * min(sigma_pinf + dsp, fpyd) / 10.0                     # kN
    h = sp.h
    d = h - par.dl
    dp = (h - y_cabo) if positivo else y_cabo
    m = abs(md) * 100.0                                                # kN·cm
    x = conc.xd_lim * d
    b = fx.bloco(x, sp.sec, positivo, conc)
    m_lim = b.rc * (d - b.z_c) - np_ * (d - dp)                        # momentos na passiva tracionada
    eps_c = conc.eps_cu * (x - par.dl) / x
    if eps_c <= 0:
        return as_, 0.0, False
    sigma_c = a.tensao(eps_c)
    braco = d - par.dl
    dm = max(m - m_lim, 0.0)
    as_comp = dm / (sigma_c * braco)
    as_tr = max(0.0, (b.rc - np_ + as_comp * sigma_c) / a.fyd)
    return as_tr, as_comp, True


@dataclass
class Cortante:
    """Cortante no ELU com a protensão (17.4): VSd das cargas com a componente da protensão
    (dMp/dx, γp = 0,9 favorável e 1,2 desfavorável, 11.7.1), Vc da flexo-compressão
    (17.4.2.2 b), estribos (Modelo I, α = 90°) e a decalagem aℓ de cada tramo (17.4.2.2 c)."""

    x: np.ndarray                    # m
    vsd: np.ndarray                  # kN, |VSd| máximo de cada seção
    vc: np.ndarray                   # kN
    vrd2: float                      # kN
    asw: np.ndarray                  # cm²/m, armadura transversal necessária (com a mínima)
    asw_min: float                   # cm²/m
    d: float                         # cm
    al: list[float]                  # cm, decalagem de cada tramo
    bw: float

    @property
    def ok(self) -> bool:
        return float(np.max(self.vsd)) <= self.vrd2 + 1e-6


def _cortante(res: "Dimensionamento", fck: float) -> Cortante:
    par, sp, cg, m = res.par, res.sp, res.cg, res.cg.modelo
    xs = res.x
    conc = fx.concreto(fck)
    bw = sp.sec.bw
    d = sp.h - par.dl
    gf = pm.PADRAO.gama_f
    vg = np.interp(xs, cg.x, cg.vg)
    vqp = np.interp(xs, cg.x, cg.vq_max)
    vqn = np.interp(xs, cg.x, cg.vq_min)
    vp = np.gradient(res.m1 + res.m_hip, xs)              # kN: V = dM/dx da protensão (P∞)
    candidatos = []
    externos = ([g * vg + gf * vq for vq in (vqp, vqn) for g in (gf, 1.0)]     # γg desfavorável e favorável
                if cg.elu is None else cg.no_elu(xs)[2:])                      # D-2530
    for vext in externos:
        gp = np.where(np.sign(vp) == np.sign(vext), par.gama_p_hip_desf, par.gama_p_hip_fav)
        candidatos.append(np.abs(vext + gp * vp))
    vsd = np.max(candidatos, axis=0)
    fctd = 0.7 * conc.fctm / pm.PADRAO.gama_c / 10.0      # kN/cm² (8.2.5 e 12.3.3)
    vc0 = 0.6 * fctd * bw * d                             # 17.4.2.2 b
    av2 = 1.0 - fck / 250.0                               # 17.4.2.2 a
    vrd2 = 0.27 * av2 * conc.fcd * bw * d
    # M0: momento que anula a compressão da protensão na borda tracionada pelo Md (γp = 0,9)
    ci, cs = res.momento_cabo()
    md_max, md_min = res.md
    vc = np.full(len(xs), vc0)
    fywd = par.fywk / 1.15 / 10.0                         # kN/cm²
    asw_min = 0.2 * conc.fctm / par.fywk * bw * 100.0     # cm²/m (17.4.1.1.1)
    al = []
    for k in range(m.n):
        sel = (xs >= m.nos[k] - 1e-9) & (xs <= m.nos[k + 1] + 1e-9)
        msd_pos = max(float(np.max(md_max[sel])), 1e-9)
        msd_neg = max(float(-np.min(md_min[sel])), 1e-9)
        for i in np.nonzero(sel)[0]:
            positivo = md_max[i] >= -md_min[i]
            m0 = 0.9 * (ci[i] if positivo else -cs[i])
            msd = msd_pos if positivo else msd_neg
            vc[i] = vc0 * min(1.0 + max(m0, 0.0) / msd, 2.0)
        i_v = int(np.argmax(np.where(sel, vsd, -1.0)))
        v_max, v_c = float(vsd[i_v]), float(vc[i_v])
        if v_max <= v_c:
            al.append(d)                                  # D18: aℓ = d com VSd ≤ Vc
        else:
            al.append(min(max(d * v_max / (2.0 * (v_max - v_c)), 0.5 * d), d))
    asw = np.maximum((vsd - vc) / (0.9 * d * fywd) * 100.0, asw_min)
    return Cortante(xs, vsd, vc, vrd2, asw, asw_min, d, al, bw)


def armadura_ato(sp: SecaoProt, si: np.ndarray, ss_: np.ndarray, sigma_s: float
                 ) -> tuple[np.ndarray, np.ndarray]:
    """Armadura de tração do ato (17.2.4.3.2): a força nela é a resultante das tensões de tração
    do concreto no estádio I, com acréscimo de tensão até σs (250 MPa em barras nervuradas).
    Integra σ(y) linear entre o fundo (si) e o topo (ss_) na largura da seção (bw ou bf).
    Devolve As (cm²) embaixo e em cima em cada seção."""
    sec, h = sp.sec, sp.h
    ys = np.linspace(0.0, h, 401)
    dy = h / 400.0
    larg = np.full(len(ys), sec.bw)
    if sec.tipo == pm.SECAO_T:
        larg = np.where(ys >= h - sec.hf - 1e-9, sec.bf, sec.bw)
    pesos = np.full(len(ys), dy)
    pesos[0] = pesos[-1] = dy / 2
    a_inf, a_sup = np.zeros(len(si)), np.zeros(len(si))
    for i, (a, b) in enumerate(zip(si, ss_)):
        if a <= 0 and b <= 0:
            continue
        sig = a + (b - a) * ys / h                       # MPa, tração > 0
        t = np.where(sig > 0, sig, 0.0) * larg * pesos   # MPa·cm² → /10 = kN
        f_inf = float(np.sum(t[ys < h / 2]) + 0.5 * t[ys == h / 2].sum()) / 10.0
        f_sup = float(np.sum(t) / 10.0 - f_inf)
        a_inf[i] = f_inf / (sigma_s / 10.0)
        a_sup[i] = f_sup / (sigma_s / 10.0)
    return a_inf, a_sup


def _calcular(cg: Cargas, sp: SecaoProt, fck: float, par: Parametros, tr: Tracado, n: int,
              agregado_eci, elu: bool = True) -> Dimensionamento:
    """Perdas, hiperestático, tensões e flecha para n cordoalhas; com ``elu``, também o ELU
    (a armadura passiva, a do ato e a cortante). Nas tentativas de n o ELU não entra (ele não
    muda n: a passiva completa) e fica para o resultado final (``_completar_elu``)."""
    m = cg.modelo
    eci_j, eci_28, ecs_28 = agregado_eci
    pd = perdas(tr, sp, par, n, cg, eci_j, eci_28)
    xs = pd.x
    ys = np.array([tr.y(x) for x in xs])
    e = (sp.yb - ys) / 100.0
    ei = ecs_28 * 1000.0 * sp.inercia / 1e8                              # kN·m² (MPa→kN/m²)
    molas = (m.mola(0), m.mola(m.n))

    def hiper(P):
        m1 = -P * e
        _, rv, rm = _fe(m.nos, m.ext, molas, xs, m1, ei)
        return m1, _momento_reacoes(xs, rv, rm)

    P_inf = n * pd.p_inf
    P_0 = n * pd.p_0
    m1, mh = hiper(P_inf)
    m1_0, mh_0 = hiper(P_0)
    ten, lims, verifs = {}, {}, []
    for combo in ("ato", "qp", "freq", "rara"):
        li, ls, lc, crit = _limites(par, sp, fck, combo)
        lims[combo] = (li, ls, lc, crit)
        if combo == "ato":
            g = par.gama_p_ato
            mext = np.interp(xs, cg.x, cg.mpp)
            pares = [(mext,)]
            P, mp = g * P_0, g * (m1_0 + mh_0)
        else:
            psi = {"qp": par.psi2, "freq": par.psi1, "rara": 1.0}[combo]
            pares = [(np.interp(xs, cg.x, cg.mg + psi * cg.mq_max),),
                     (np.interp(xs, cg.x, cg.mg + psi * cg.mq_min),)]
            P, mp = P_inf, m1 + mh
        si_all, ss_all = [], []
        for (mext,) in pares:
            si, s_ = _tensoes(sp, P, mext + mp)
            si_all.append(si), ss_all.append(s_)
        si = np.max(si_all, axis=0)
        s_ = np.max(ss_all, axis=0)
        ci = np.min(si_all, axis=0)
        cs = np.min(ss_all, axis=0)
        ten[combo] = (si, s_, ci, cs)
        for fibra, st, sc, lt in (("inf", si, ci, li), ("sup", s_, cs, ls)):
            if combo == "rara" and lt is None:
                continue
            it = int(np.argmax(st if lt is not None else -sc))
            ic = int(np.argmin(sc))
            verifs.append(Verificacao(combo, fibra, float(xs[it]), float(st[it]), lt, lc, crit))
            verifs.append(Verificacao(combo, fibra, float(xs[ic]), float(sc[ic]), None, lc, crit))

    # flechas: quase permanente com P∞ (estádio I) e a diferida ×(1 + φ) (17.3.2.1.3)
    flechas = []
    mg = np.interp(xs, cg.x, cg.mg)
    mqp = np.interp(xs, cg.x, cg.mq_max)
    mqp_tot = mg + par.psi2 * mqp + m1 + mh
    v, _, _ = _fe(m.nos, m.ext, molas, xs, mqp_tot, ei)
    # D-4224: a variável no balanço só dá momento negativo; onde ela desce mais que a outra, e governa, vale ela
    v_neg = _fe(m.nos, m.ext, molas, xs, mqp_tot + par.psi2 * (np.interp(xs, cg.x, cg.mq_min) - mqp), ei)[0]
    for k in range(m.n):
        sel = (xs >= m.nos[k] - 1e-9) & (xs <= m.nos[k + 1] + 1e-9)
        a, a_neg = (float(-vk[np.argmax(np.abs(vk))]) for vk in (v[sel] * 100.0, v_neg[sel] * 100.0))   # cm, para baixo +
        if a_neg > abs(a):
            a = a_neg
        L = m.tramos[k].vao * 100.0 * (2.0 if m.balanco(k) else 1.0)
        flechas.append((k, a, a * (1.0 + pd.phi), L / par.lim_flecha))

    bal = []
    for k in range(m.n):
        f = tr.flecha(k) / 100.0
        L = m.tramos[k].vao
        w = 8.0 * float(np.mean(P_inf)) * f / (L * L) if f > 0 else 0.0
        bal.append((k, w, 8.0 * _m0_permanente(m, k) * KN_TF / (L * L)))
    vazio = np.zeros(len(xs))
    res = Dimensionamento(par, sp, cg, n, tr, pd, xs, ys, m1, mh, ten, lims, verifs,
                          vazio, vazio, 0.0, vazio, vazio, (vazio, vazio), 0.0, flechas,
                          bal, [], True, elu_feito=False)
    if elu:
        _completar_elu(res, fck)
    return res


def _completar_elu(res: Dimensionamento, fck: float) -> Dimensionamento:
    """ELU de flexão (armadura passiva com a ativa não aderente, 17.2.2), armadura do ato
    (17.2.4.3.2) e cortante (17.4) do resultado ``res``."""
    if res.elu_feito:
        return res
    par, sp, cg, m, n = res.par, res.sp, res.cg, res.cg.modelo, res.n
    xs, ys, mh, pd = res.x, res.y, res.m_hip, res.perdas
    # Md = γg·Mg + 1,4·Mq + γp·Mhip, com γg = 1,4 desfavorável e 1,0 favorável (11.7.1,
    # Tabela 11.1; antes o app usava 1,4 sempre, o que subestimava o negativo no vão e o
    # positivo junto aos apoios); o isostático está na resistência da ativa
    gf = pm.PADRAO.gama_f
    mg = np.interp(xs, cg.x, cg.mg)
    mqp = np.interp(xs, cg.x, cg.mq_max)
    mqn = np.interp(xs, cg.x, cg.mq_min)
    if cg.elu is None:
        ext_max = np.where(mg > 0, gf, 1.0) * mg + gf * mqp
        ext_min = np.where(mg < 0, gf, 1.0) * mg + gf * mqn
    else:
        ext_max, ext_min = cg.no_elu(xs)[:2]                             # D-2530
    md_max = ext_max + np.where(mh > 0, par.gama_p_hip_desf, par.gama_p_hip_fav) * mh
    md_min = ext_min + np.where(mh < 0, par.gama_p_hip_desf, par.gama_p_hip_fav) * mh
    sigma_pinf = float(np.mean(pd.p_inf)) / par.ap * 10.0
    vao_max = max(t.vao for t in m.tramos)
    dp_med = sp.h - min(ys)
    rho_p = n * par.ap / (sp.sec.bw * dp_med)
    if vao_max * 100.0 / dp_med <= 35.0:                                 # 17.2.2
        dsp = min(70.0 + fck / (100.0 * rho_p), 420.0)
    else:
        dsp = min(70.0 + fck / (300.0 * rho_p), 210.0)
    # ruído numérico nos apoios extremos não pede armadura
    tol = 1e-4 * max(float(np.max(np.abs(md_max))), float(np.max(np.abs(md_min))), 1.0)
    md_max = np.where(abs(md_max) < tol, 0.0, md_max)
    md_min = np.where(abs(md_min) < tol, 0.0, md_min)
    as_i, as_s, dutil = np.zeros(len(xs)), np.zeros(len(xs)), True
    comp_i, comp_s = np.zeros(len(xs)), np.zeros(len(xs))             # As′ da armadura dupla (D-1702)
    memo: dict = {}
    for i in range(len(xs)):
        for md, alvo, oposta in ((md_max[i], as_i, comp_s), (md_min[i], as_s, comp_i)):
            if (md > 0) if alvo is as_i else (md < 0):
                chave = (round(float(md), 3), round(float(ys[i]), 2))
                if chave not in memo:
                    memo[chave] = _elu_dupla(sp, fck, par, md, ys[i], n * par.ap, sigma_pinf, dsp)
                a, a_c, du = memo[chave]
                alvo[i], oposta[i], dutil = a, a_c, dutil and du
    # armadura passiva mínima com ativa não aderente: ρs ≥ ρmin − 0,5·ρp ≥ 0,5·ρmin
    # (NBR 6118, Tabela 19.1 de lajes, estendida às vigas — hipótese, docs/protensao/DUVIDAS)
    rho_min = pm.rho_min_tabela(fck)
    rho_p_c = n * par.ap / sp.area
    as_min = max(rho_min - 0.5 * rho_p_c, 0.5 * rho_min) * sp.area
    # armadura do ato (17.2.4.3.2), somada à envoltória da passiva
    si, s_, _, _ = res.tensoes["ato"]
    a_ato_i, a_ato_s = armadura_ato(sp, si, s_, par.sigma_s_ato)
    as_inf = np.maximum(np.maximum(np.maximum(as_i, np.where(md_max > 0, as_min, 0.0)), a_ato_i), comp_i)
    as_sup = np.maximum(np.maximum(np.maximum(as_s, np.where(md_min < 0, as_min, 0.0)), a_ato_s), comp_s)
    as_max = pm.PADRAO.rho_max * sp.area
    ok_elu = dutil and float(np.max(as_inf + as_sup)) <= as_max
    if not dutil:
        res.avisos.append("ELU: a linha neutra passa do limite de ductilidade (x/d) em alguma "
                          "seção e nem a armadura dupla resolve: aumente a seção.")
    elif float(np.max(comp_i + comp_s)) > 0:
        res.avisos.append("ELU: a linha neutra passaria do limite de ductilidade (x/d); adotada "
                          f"armadura dupla (As′ até {float(np.max(comp_i + comp_s)):.2f} cm² na face "
                          "comprimida, já somada à passiva).")
    res.as_inf, res.as_sup, res.as_min = as_inf, as_sup, as_min
    res.as_elu_inf, res.as_elu_sup, res.md = as_i, as_s, (md_max, md_min)
    res.delta_sigma_p, res.ok_elu = dsp, ok_elu
    res.as_ato_inf, res.as_ato_sup = a_ato_i, a_ato_s
    res.elu_feito = True
    res.cortante = _cortante(res, fck)
    if not res.cortante.ok:
        res.ok_elu = False
        res.avisos.append(f"Cortante: VSd = {float(np.max(res.cortante.vsd)):.0f} kN passa de "
                          f"VRd2 = {res.cortante.vrd2:.0f} kN (bielas, 17.4.2.2): aumente bw "
                          "ou o fck.")
    return res


def tracado_inicial(cg: Cargas, sp: SecaoProt, par: Parametros) -> Tracado:
    """Traçado com a flecha máxima em cada tramo: alto sobre os apoios internos (h − a_sup),
    baixo (a_inf) onde o momento positivo do tramo é máximo e ancoragens no centroide."""
    m = cg.modelo
    nos = m.nos
    y_anc = sp.yb if par.y_ancoragem is None else par.y_ancoragem
    y_anc = min(max(y_anc, par.a_inf), sp.h - par.a_sup)
    y_alto = sp.h - par.a_sup
    tipos, y_nos = [], []
    for j in range(m.n + 1):
        interno = 0 < j < m.n
        tipos.append("alto" if interno else "anc")
        y_nos.append(y_alto if interno else y_anc)
    xb, yb = [], []
    m_pos = cg.mg + cg.mq_max
    r0, r1 = (max(float(v), 0.0) for v in par.reto_ancoragem)
    passante = [False, False]
    for k in range(m.n):
        if m.balanco(k):
            xb.append(None), yb.append(None)
            j_apoio = k + 1 if k == 0 else k
            if m.n >= 2 and balanco_passante(nos[k + 1] - nos[k], r0 if k == 0 else r1, y_alto - y_anc,
                                              par.raio_minimo):
                passante[0 if k == 0 else 1] = True          # D-1700: o cabo não sobe ao alto deste apoio
                tipos[j_apoio] = "passa"
                y_nos[j_apoio] = y_anc
                continue
            y_nos[j_apoio] = y_alto
            tipos[j_apoio] = "alto"
            continue
        a, b = nos[k], nos[k + 1]
        sel = (cg.x > a + 1e-9) & (cg.x < b - 1e-9)
        if np.any(sel) and np.max(m_pos[sel]) > 0:
            i = int(np.argmax(np.where(sel, m_pos, -np.inf)))
            x_lo = float(cg.x[i])
        else:
            x_lo = (a + b) / 2
        L = b - a
        x_lo = min(max(x_lo, a + 0.25 * L), b - 0.25 * L)
        xb.append(x_lo), yb.append(par.a_inf)
    for k in range(m.n):                        # o reto não passa de 40 % até o ponto baixo
        if xb[k] is not None:
            if k == 0 or (k == 1 and passante[0]):
                r0 = min(r0, 0.4 * (xb[k] - nos[0]))
            if k == m.n - 1 or (k == m.n - 2 and passante[1]):
                r1 = min(r1, 0.4 * (nos[-1] - xb[k]))
    return Tracado(list(nos), y_nos, xb, yb, tipos, par.inflexao, (), (r0, r1), tuple(passante))


def balanco_passante(comprimento: float, reto: float, subida_cm: float, raio_minimo: float) -> bool:
    """D-1700: no balanço, o traçado padrão sobe da ancoragem na ponta (depois do trecho reto) ao alto do apoio numa
    parábola y = Δ·(s/a)², de curvatura 2Δ/a² (Δ = subida, a = comprimento − reto). Se o raio dela, a²/(2Δ), fica
    abaixo do raio mínimo da cordoalha, o cabo não cabe no balanço e passa direto pelo apoio, como o TQS faz no
    balanço curto (OBRA-9 R02, VPROT203: cabo C3 numa parábola só, da ponta ao vão)."""
    d = subida_cm / 100.0
    if d <= 1e-9:
        return False
    a = comprimento - reto
    return a <= 0 or a * a / (2.0 * d) < raio_minimo - 1e-9


def _com_flechas(tr: Tracado, fl: list[float | None]) -> Tracado:
    yb = []
    for k, f in enumerate(fl):
        if tr.x_baixo[k] is None or f is None:
            yb.append(tr.y_baixo[k])
            continue
        x0, x1, y0, y1, *_ = tr._vao_do_cabo(k)        # D-1700: corda da ponta do balanço passante
        xb = tr.x_baixo[k]
        corda = y0 + (y1 - y0) * (xb - x0) / (x1 - x0)
        yb.append(max(corda - f, tr.y_baixo[k]))
    return replace(tr, y_baixo=yb)


def edicoes_validas(edicoes, L: float, h: float, par: Parametros) -> tuple:
    """Edições manuais dentro da viga, com a elevação presa entre a_inf e h − a_sup."""
    lo, hi = par.a_inf, h - par.a_sup
    out = []
    for ed in edicoes or ():
        tipo = ed[0]
        if tipo == "ponto":
            out.append(("ponto", min(max(float(ed[1]), 0.0), L),
                        round(min(max(float(ed[2]), lo), hi), 2)))
        elif tipo == "trecho":
            a, b = sorted((min(max(float(ed[1]), 0.0), L), min(max(float(ed[2]), 0.0), L)))
            if b - a > 1e-3:
                out.append(("trecho", a, b, round(min(max(float(ed[3]), lo), hi), 2)))
        elif tipo == "simetria" and ed[2] in ("esq", "dir"):
            out.append(("simetria", min(max(float(ed[1]), 0.0), L), ed[2]))
    return tuple(out)


def dimensionar(m: ef.Modelo, sec: fx.Secao, fck: float, par: Parametros = Parametros(),
                pp: float | None = None, y_baixo: list[float | None] | None = None,
                edicoes: tuple = (), tracado_base: Tracado | None = None,
                elu: tuple | None = None, moveis: tuple = ()) -> Dimensionamento:
    """Número de cordoalhas e traçado do cabo médio para a viga de cargas m (tf, m), seção sec
    (cm) e concreto fck (MPa). pp: peso próprio no ato (tf/m; None = γ·Ac). y_baixo: ordenadas
    impostas do ponto baixo de cada tramo (cm; None = automático). edicoes: elevação editada à
    mão (``Tracado.edicoes``); com elas o traçado fica como o engenheiro deixou (as flechas não
    são reajustadas) e o número de cordoalhas é o menor que passa no serviço com esse traçado.
    tracado_base: o traçado automático já calculado (sem edições); as edições são aplicadas
    sobre ele, então o cabo fora do trecho editado fica exatamente como estava (antes a primeira
    edição devolvia todos os tramos à flecha máxima). elu: a envoltória das cargas no ELU (`Cargas.elu`, D-2530).
    moveis: as posições da carga que anda pela viga (`cargas`, D-4224)."""
    from estructo.vigas import els
    sp = SecaoProt(sec)
    if pp is None:
        pp = par.gama_pp * sp.area / 1e4
    if par.ativa not in ATIVAS:
        raise ErroProtensao("Ponta de protensão desconhecida.")
    if par.a_inf + par.a_sup >= sec.h:
        raise ErroProtensao("Os cobrimentos do cabo passam da altura da viga.")
    try:
        cg = replace(cargas(m, pp, par.frac_g_ato, moveis), elu=elu)
    except ef.ErroCargas as erro:
        raise ErroProtensao(str(erro)) from None
    eci_j = els.modulo(par.fckj, par.agregado).eci              # 8.2.8 com o fckj do ato
    mod28 = els.modulo(fck, par.agregado)
    agr = (eci_j, mod28.eci, mod28.ecs)
    tr_max = tracado_inicial(cg, sp, par)
    edicoes = edicoes_validas(edicoes, m.nos[-1], sec.h, par)
    if edicoes:
        if tracado_base is None:
            tracado_base = dimensionar(m, sec, fck, par, pp, y_baixo, elu=elu, moveis=moveis).tracado
        tr_max = replace(tracado_base, edicoes=edicoes)
    if y_baixo:
        tr_max = replace(tr_max, y_baixo=[
            (min(max(yb, par.a_inf), sec.h - par.a_sup) if (yb is not None and yi is not None)
             else yi) for yb, yi in zip(y_baixo + [None] * m.n, tr_max.y_baixo)])

    # carga balanceada (Lin): P necessária em cada tramo para equilibrar β·g_eq
    def p_necessaria(k: int, tr: Tracado) -> float:
        f = tr.flecha(k) / 100.0
        if f <= 0:
            return 0.0
        L = m.tramos[k].vao
        g_eq = 8.0 * _m0_permanente(m, k) * KN_TF / (L * L)
        return par.beta * g_eq * L * L / (8.0 * f)

    if par.n_fixo:
        res = _calcular(cg, sp, fck, par, tr_max, par.n_fixo, agr, elu=False)
        res = _ajustar_flechas(res, cg, sp, fck, par, tr_max, agr, y_baixo)
        return _aviso_ato(_completar_elu(res, fck))
    # estimativa de P∞ por cordoalha (iteração curta: as perdas dependem de n)
    p_inf = 0.8 * par.pi
    n = 1
    for _ in range(3):
        p_req = max((p_necessaria(k, tr_max) for k in range(m.n)), default=0.0)
        n = max(1, math.ceil(p_req / p_inf - 1e-9))
        p_inf = perdas(tr_max, sp, par, n, cg, agr[0], agr[1]).pinf_medio
    # BOT.3 (OBRA-7, 06-LAZER): a estimativa pela carga balanceada pode passar do n_max; sem isso o laço não rodava e
    # o resultado era None. Fica o n_max, com o aviso de que nenhum número de cordoalhas passou.
    n = min(n, par.n_max)
    n_estimado = n

    def tentar(nn: int):
        res = _calcular(cg, sp, fck, par, tr_max, nn, agr, elu=False)
        return _ajustar_flechas(res, cg, sp, fck, par, tr_max, agr, y_baixo)

    def menor_abaixo(n_de: int, achado):
        """Desce de `n_de` − 1 enquanto o serviço e o ELU passam e fica com o MENOR (ou `achado`, já completo)."""
        menor = achado
        for n_baixo in range(n_de - 1, 0, -1):
            res = tentar(n_baixo)
            if not res.ok_servico:
                break
            res = _completar_elu(res, fck)
            if not res.ok_elu:
                break
            menor = res
        return menor

    best = None
    while n <= par.n_max:
        res = tentar(n)
        if best is None:
            best = res
        if res.ok_servico:
            # D-1701 (OBRA-9 R02, VPROT203 em T): a estimativa pela carga balanceada (16) já passava do ato, e 12
            # cordoalhas (as do TQS) passam no serviço e no ato. Com o ato falhando por excesso de protensão, desce
            # enquanto o serviço passa e fica com o menor número.
            res = _completar_elu(res, fck)
            if not res.ok_ato and n == n_estimado:
                res = menor_abaixo(n, res)
            return _aviso_ato(res)
        best = res
        n += 1
    # D-1700 (OBRA-9 R02, VPROT203): a estimativa pela carga balanceada usa o M0 do tramo biapoiado e passa do número
    # que atende o serviço quando o balanço alivia o vão (16 cordoalhas passam; a estimativa dava 25, já com tração
    # demais na quase permanente). Sem nenhum n acima dela, desce da estimativa e fica com o MENOR que passa.
    menor = None
    for n_baixo in range(n_estimado - 1, 0, -1):
        res = tentar(n_baixo)
        if res.ok_servico:
            menor = res
        elif menor is not None:
            break
    if menor is not None:
        return _aviso_ato(_completar_elu(menor, fck))
    _aviso_ato(_completar_elu(best, fck))
    best.avisos.append(f"Nenhum número de cordoalhas até {par.n_max} passou em todas as "
                       "verificações: veja as tensões e o ELU.")
    return best


def com_outras_cargas(r: Dimensionamento, m: ef.Modelo, fck: float, elu: tuple | None = None, moveis: tuple = ()) -> Dimensionamento:
    """O cabo de `r` (cordoalhas e traçado) com as cargas `m` do mesmo eixo: tensões, ELU e passiva (D-4228)."""
    from estructo.vigas import els
    cg = replace(cargas(m, r.par.gama_pp * r.sp.area / 1e4, r.par.frac_g_ato, moveis), elu=elu)
    mod28 = els.modulo(fck, r.par.agregado)
    agr = (els.modulo(r.par.fckj, r.par.agregado).eci, mod28.eci, mod28.ecs)
    return _aviso_ato(_completar_elu(_calcular(cg, r.sp, fck, r.par, r.tracado, r.n, agr, elu=False), fck))


def _aviso_ato(r: Dimensionamento) -> Dimensionamento:
    if not r.ok_ato:
        a = max(float(np.max(r.as_ato_inf)), float(np.max(r.as_ato_sup))) \
            if r.as_ato_inf is not None else 0.0
        r.avisos.append("Ato da protensão: tensões além dos limites de 17.2.4.3.2 (verificação "
                        "simplificada no estádio I). A armadura da face tracionada pela "
                        f"resultante das trações (até {a:.2f} cm², σs ≤ "
                        f"{r.par.sigma_s_ato:.0f} MPa) já está somada à passiva; confira também "
                        "a protensão em etapas ou mais carga permanente mobilizada no ato.")
    return r


def _ajustar_flechas(res: Dimensionamento, cg, sp, fck, par, tr_max, agr, y_baixo
                     ) -> Dimensionamento:
    """Com n fixado, reduz a flecha dos tramos que ficariam com mais que β·g balanceado (o tramo
    que governa fica com a flecha máxima), para todos balancearem a mesma fração."""
    m = cg.modelo
    if (y_baixo and any(v is not None for v in y_baixo)) or tr_max.edicoes:
        return res
    P = float(np.mean(res.n * res.perdas.p_inf))
    fl = []
    for k in range(m.n):
        if tr_max.x_baixo[k] is None:
            fl.append(None)
            continue
        L = m.tramos[k].vao
        g_eq = 8.0 * _m0_permanente(m, k) * KN_TF / (L * L)
        f_nec = par.beta * g_eq * L * L / (8.0 * P) * 100.0                # cm
        fl.append(min(f_nec, tr_max.flecha(k)))
    tr = _com_flechas(tr_max, fl)
    if tr.y_baixo == res.tracado.y_baixo:
        return res
    return _calcular(cg, sp, fck, par, tr, res.n, agr, elu=res.elu_feito)
