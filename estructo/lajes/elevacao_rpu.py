"""Modo Elevação do editor de lajes protendidas (LP.3a, frente «Lajes protendidas», 06/12/2026). Sem Qt.

Como no modo Elevação do editor de lajes protendidas do TQS (EAGLPRO, levantamento de 05/12/2026, parafraseado): cada
RPU é detalhada sobre o diagrama de momentos extraído da grelha ao longo dela (`lajes.esforcos_rpu`). O editor acha os
pontos notáveis (pontas, apoios e pontos baixos dos vãos), monta o perfil do cabo com parábolas (semi-parábola nos vãos
de extremidade, parábolas invertidas com ponto de inflexão junto dos apoios internos), calcula a força por cabo, o
momento que o cabo equilibra (Mcab = Pinf·ei + Pinf·Wi/S, como o painel do TQS) e pré-dimensiona o número de cabos.

O perfil é o cabo por pontos do editor de vigas protendidas (`protensao.vpro.Cabo`: x e z em cm, θ em graus, cúbica
de Hermite entre pontos). A cúbica de Hermite com as tangentes da parábola nas duas pontas reproduz a parábola
exatamente (a interpolação de Hermite é exata para polinômios de grau até 3), de modo que o perfil gerado aqui e o
editado depois no editor de cabos são o mesmo objeto («um elemento, um motor»).

Convenções: s e x ao longo da RPU (m na envoltória, cm no cabo, como o `vpro`); z do cabo em cm a partir do fundo da
laje; excentricidade e = z − h/2 (positiva acima do centro de gravidade da seção retangular); momentos por metro de
largura da RPU, positivos tracionando embaixo (os de `lajes.esforcos_rpu`), kN·m/m; forças em kN.

Hipóteses (D-1153, a conferir no TQS no EST-LAJE-PROT):
- excentricidade máxima: o cabo encosta no cobrimento Cp (medido até a face da bainha) e o centro fica a mais meia
  bainha, r = Ø/2 + 1,5 mm de capa de PEAD; com h = 20 cm, Cp = 3,5 cm e Ø12,7: e = 10 − 3,5 − 0,785 = 5,7 cm, o
  valor que o TQS mostra no perfil da RPU 5 do EST-LAJE-PROT;
- pontos notáveis pela envoltória: apoio interno = mínimo local da envoltória mínima (negativo, abaixo de 5 % do
  maior módulo); ponto baixo de cada vão = máximo da envoltória máxima entre os apoios;
- inflexão junto dos apoios internos a 10 % do vão (critério «inflexão %» do TQS, valor padrão a conferir);
- pré-dimensionamento pelas combinações quase permanentes (o TQS mostra o aviso na CQPERM): seção sem tração nas
  fibras (Mcab), com a perda estimada da RPU.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.protensao import vpro

# critérios desta fatia (hipóteses D-1153; vão para a Central de critérios com os demais da protensão de lajes)
INFLEXAO = 0.10                 # fração do vão: distância do ponto de inflexão ao apoio interno
CAPA_BAINHA_CM = 0.15           # cm: capa de PEAD da cordoalha engraxada além do raio nominal
LIMIAR_APOIO = 0.05             # fração do maior |M|: abaixo de −LIMIAR·max|M|, o mínimo local é apoio
SIGMA_CP_MIN = 1.0              # MPa, compressão média mínima pela protensão (NBR 6118:2023, 20.3.2.1)
ESPACAMENTO_MAX_H = 6.0         # × h (NBR 6118:2023, 20.3.2.1)
ESPACAMENTO_MAX_ABS = 1.20      # m (NBR 6118:2023, 20.3.2.1)
ESPACAMENTO_MIN = 0.05          # m, entre cabos ou feixes (NBR 6118:2023, 20.3.2.3)


@dataclass
class PontoNotavel:
    s: float          # m ao longo da RPU
    tipo: str         # "ponta", "apoio", "baixo"


@dataclass
class ElevacaoRpu:
    """O que o modo Elevação mostra de uma RPU: seção, força, perfil, Mcab e o pré-dimensionamento."""
    rpu_id: str
    comprimento: float                      # m
    h: float                                # m
    largura: float                          # m
    pontos: list[PontoNotavel]
    cabo: vpro.Cabo                         # perfil (x, z em cm; θ em graus)
    p0: float                               # kN por cabo (feixe), na saída do macaco
    pinf: float                             # kN por cabo, com a perda estimada
    n_esforcos: int                         # cabos pelos esforços (fibras sem tração na quase permanente)
    n_espacamento_max: int                  # mínimo de cabos pelo espaçamento máximo (6h e 120 cm)
    n_compressao: int                       # mínimo de cabos pela compressão média de 1 MPa
    n_espacamento_min: int                  # máximo de cabos pelo espaçamento mínimo de 5 cm
    n_adotado: int
    fixado: bool                            # número de cabos dado pelo usuário na RPU
    avisos: list[str] = field(default_factory=list)

    @property
    def p_por_metro(self) -> float:
        """Força de protensão por metro de largura com a perda estimada, kN/m."""
        return self.n_adotado * self.pinf / self.largura

    def excentricidade(self, s: float) -> float:
        """e (m) na abscissa s (m): z do cabo menos h/2."""
        return self.cabo.z(s * 100.0) / 100.0 - self.h / 2.0

    def mcab(self, s: float, p_por_metro: float | None = None) -> tuple[float, float]:
        """(Mcab inferior, Mcab superior) em kN·m/m na abscissa s: o momento positivo que leva a fibra inferior a
        tensão nula e o negativo que leva a superior, com a força por metro dada (padrão: a adotada).
        Seção retangular, k = W/A = h/6 nas duas fibras:
        σinf = −P/A + (M + P·e)/W = 0 → M = P·(k − e) (é o Mcab = Pinf·ei + Pinf·Wi/S do TQS, com ei = −e);
        σsup = −P/A − (M + P·e)/W = 0 → M = −P·(k + e)."""
        p = self.p_por_metro if p_por_metro is None else p_por_metro
        k, e = self.h / 6.0, self.excentricidade(s)
        return p * (k - e), -p * (k + e)


# --- força por cabo ------------------------------------------------------------------------------
def forca_por_cabo(rpu, cordoalha: str | None = None) -> tuple[float, float]:
    """(P0, Pinf) por cabo (feixe), kN. σpi = min(0,74·fptk; 0,82·fpyk), limite na saída do aparelho de tração da
    armadura pós-tracionada de relaxação baixa (NBR 6118:2023, 9.6.1.2.1 b), fpyk = 0,9·fptk (NBR 7483);
    Pinf = P0·(1 − perda estimada da RPU)."""
    nome = cordoalha or _cordoalha_da_bitola(rpu.bitola)
    area_cm2, fptk = vpro.CORDOALHAS[nome]
    sigma = min(0.74 * fptk, 0.82 * 0.9 * fptk)                       # MPa
    p0 = rpu.cordoalhas_por_cabo * area_cm2 * sigma / 10.0             # cm² × MPa / 10 = kN
    return p0, p0 * (1.0 - float(rpu.perda_estimada))


def _cordoalha_da_bitola(bitola_mm: float) -> str:
    return "CP190 RB 15,2" if bitola_mm > 14.0 else "CP190 RB 12,7"


def raio_da_bainha(bitola_mm: float) -> float:
    """cm: meia bitola nominal mais a capa de PEAD (hipótese D-1153)."""
    return bitola_mm / 20.0 + CAPA_BAINHA_CM


def limites_do_cabo(rpu, h: float) -> tuple[float, float]:
    """(z mínimo, z máximo) do centro do cabo, cm do fundo (hipótese D-1153)."""
    r = raio_da_bainha(rpu.bitola)
    return 100.0 * rpu.cobrimento_inferior + r, 100.0 * (h - rpu.cobrimento_superior) - r


# --- pontos notáveis -----------------------------------------------------------------------------
def pontos_notaveis(s: list[float], m_max: list[float], m_min: list[float]) -> list[PontoNotavel]:
    """Pontas, apoios internos (mínimos locais da envoltória mínima abaixo de −5 % do maior |M|) e o ponto baixo de
    cada vão (máximo da envoltória máxima entre apoios; sem momento positivo, o meio do vão). Hipótese D-1153."""
    n = len(s)
    escala = max([abs(v) for v in m_max + m_min] + [1e-12])
    apoios = []
    for i in range(1, n - 1):
        if m_min[i] < -LIMIAR_APOIO * escala and m_min[i] <= m_min[i - 1] and m_min[i] < m_min[i + 1]:
            apoios.append(i)
    limites = [0] + apoios + [n - 1]
    saida = [PontoNotavel(s[0], "ponta")]
    for a, b in zip(limites, limites[1:]):
        trecho = range(a + 1, b) if b - a > 1 else range(a, b + 1)
        i = max(trecho, key=lambda k: m_max[k])
        sb = s[i] if m_max[i] > 0 else (s[a] + s[b]) / 2.0
        saida.append(PontoNotavel(sb, "baixo"))
        saida.append(PontoNotavel(s[b], "apoio" if b != n - 1 else "ponta"))
    return saida


# --- perfil ---------------------------------------------------------------------------------------
def perfil_parabolico(notaveis: list[PontoNotavel], h: float, z_min: float, z_max: float,
                      inflexao: float = INFLEXAO, nome: str = "RPU") -> vpro.Cabo:
    """Cabo por pontos (cm, cm, graus) com parábolas: pontas no centro de gravidade (z = h/2), pontos baixos em
    z_min com tangente horizontal, apoios internos em z_max com tangente horizontal.

    - Vão de extremidade (ponta → baixo): uma parábola de vértice no ponto baixo, z = z_b + k·(x − x_b)²,
      k = (z_ponta − z_b)/(x_ponta − x_b)².
    - Baixo → apoio interno (parábolas invertidas, Lin & Burns, «Design of Prestressed Concrete Structures», 3.ª ed.,
      1981, cap. 10; Aalami, «Post-Tensioned Buildings», 2014, cap. 4): D = distância do baixo ao apoio, d = λ·vão até
      a inflexão (no máximo D/2). Junto do apoio z = z_a − k1·u², junto do baixo z = z_b + k2·(D − u)² (u a partir do
      apoio), com k1 = (z_a − z_b)/(d·D) e k2 = (z_a − z_b)/((D − d)·D): mesma cota e mesma tangente na inflexão,
      z_i = z_a − (z_a − z_b)·d/D e dz/du = −2·(z_a − z_b)/D."""
    zc = 50.0 * h                               # h/2 em cm (h em m)
    pts: list[vpro.Ponto] = []

    def add(x_m: float, z: float, dzdx: float) -> None:
        x = round(x_m * 100.0, 6)
        if pts and abs(pts[-1].x - x) < 1e-6:
            return
        pts.append(vpro.Ponto(x, z, math.degrees(math.atan(dzdx))))

    # vãos entre apoios/pontas: [ (inicio, baixo, fim) ]
    vaos = [(notaveis[i], notaveis[i + 1], notaveis[i + 2]) for i in range(0, len(notaveis) - 2, 2)]
    for a, b, c in vaos:
        vao = (c.s - a.s) * 100.0
        xb = b.s * 100.0
        for lado, ext in ((-1, a), (1, c)):                     # metade esquerda (a → b) e direita (b → c)
            xe = ext.s * 100.0
            if ext.tipo == "ponta":
                k = (zc - z_min) / (xe - xb) ** 2
                if lado < 0:
                    add(ext.s, zc, 2.0 * k * (xe - xb))
                    add(b.s, z_min, 0.0)
                else:
                    add(b.s, z_min, 0.0)
                    add(ext.s, zc, 2.0 * k * (xe - xb))
                continue
            D = abs(xe - xb)
            d = min(inflexao * vao, 0.5 * D)
            zi = z_max - (z_max - z_min) * d / D
            inclinacao = 2.0 * (z_max - z_min) / D             # |dz/dx| na inflexão
            xi = xe + d if lado < 0 else xe - d
            if lado < 0:                                       # apoio à esquerda do baixo: z sobe para a esquerda
                add(ext.s, z_max, 0.0)
                add(xi / 100.0, zi, -inclinacao)
                add(b.s, z_min, 0.0)
            else:
                add(b.s, z_min, 0.0)
                add(xi / 100.0, zi, inclinacao)
                add(ext.s, z_max, 0.0)
    return vpro.Cabo(nome, elevacao=pts)


# --- pré-dimensionamento ---------------------------------------------------------------------------
def _n_minimo_por_espacamento(rpu, s_max: float) -> int:
    """Menor N com espaçamento ≤ s_max, pela conta de `protensao_lajes.espacamento` (L = s·(N − 1 + fe + fd))."""
    from estructo.modelo import protensao_lajes as pl
    soma_bordas = pl.FATOR_BORDA.get(rpu.borda_esquerda, 0.5) + pl.FATOR_BORDA.get(rpu.borda_direita, 0.5)
    return max(1, math.ceil(float(rpu.largura) / s_max - soma_bordas + 1.0 - 1e-9))


def _n_maximo_por_espacamento(rpu, s_min: float) -> int:
    from estructo.modelo import protensao_lajes as pl
    soma_bordas = pl.FATOR_BORDA.get(rpu.borda_esquerda, 0.5) + pl.FATOR_BORDA.get(rpu.borda_direita, 0.5)
    return max(1, math.floor(float(rpu.largura) / s_min - soma_bordas + 1.0 + 1e-9))


def elevacao(rpu, h: float, s: list[float], m_qp_max: list[float], m_qp_min: list[float],
             m_max: list[float] | None = None, m_min: list[float] | None = None,
             inflexao: float = INFLEXAO) -> ElevacaoRpu:
    """Elevação da RPU de espessura h (m) com os momentos por metro ao longo dela (kN·m/m): as envoltórias das
    combinações quase permanentes (pré-dimensionamento) e, se dadas, as de todas as combinações (pontos notáveis;
    padrão: as quase permanentes).

    Número de cabos (como o aviso do TQS: «pré-dimensionados em função dos esforços» e o adotado):
    - pelos esforços: em cada estação, M ≤ Mcab,inf com N cabos ⇒ N ≥ M·b / (Pinf·(k − e)) quando M > 0, e
      M ≥ Mcab,sup ⇒ N ≥ −M·b / (Pinf·(k + e)) quando M < 0 (fibras sem tração na quase permanente);
    - espaçamento máximo 6h e 120 cm (NBR 6118:2023, 20.3.2.1) e compressão média ≥ 1 MPa com todas as perdas
      (20.3.2.1): N ≥ 1 MPa·b·h / Pinf;
    - espaçamento mínimo de 5 cm (20.3.2.3): teto de N.
    O adotado é o maior dos mínimos, limitado pelo teto; com `rpu.numero_cabos` > 0, vale o do usuário."""
    m_max = m_qp_max if m_max is None else m_max
    m_min = m_qp_min if m_min is None else m_min
    notaveis = pontos_notaveis(s, m_max, m_min)
    z_min, z_max = limites_do_cabo(rpu, h)
    cabo = perfil_parabolico(notaveis, h, z_min, z_max, inflexao, rpu.nome)
    p0, pinf = forca_por_cabo(rpu)
    b, k = float(rpu.largura), h / 6.0
    n_esf = 0
    for si, mp, mn in zip(s, m_qp_max, m_qp_min):
        e = cabo.z(si * 100.0) / 100.0 - h / 2.0
        if mp > 0 and k - e > 1e-9:
            n_esf = max(n_esf, math.ceil(mp * b / (pinf * (k - e)) - 1e-9))
        if mn < 0 and k + e > 1e-9:
            n_esf = max(n_esf, math.ceil(-mn * b / (pinf * (k + e)) - 1e-9))
    n_smax = _n_minimo_por_espacamento(rpu, min(ESPACAMENTO_MAX_H * h, ESPACAMENTO_MAX_ABS))
    n_comp = math.ceil(SIGMA_CP_MIN * 1000.0 * b * h / pinf - 1e-9)           # MPa·m² = 1000 kN
    n_smin = _n_maximo_por_espacamento(rpu, ESPACAMENTO_MIN)
    fixado = int(rpu.numero_cabos) > 0
    n = int(rpu.numero_cabos) if fixado else min(max(n_esf, n_smax, n_comp, 1), n_smin)
    avisos = [f"Número de cabos pré-dimensionados em função dos esforços = {n_esf}"]
    if fixado:
        avisos.append(f"Número de cabos dado na RPU (ADOTADO) = {n}")
    elif n == n_smin and max(n_esf, n_smax, n_comp) > n_smin:
        avisos.append(f"Número máximo de cabos em função do espaçamento mínimo de 5 cm (ADOTADO) = {n}")
    else:
        motivo = ("esforços" if n == n_esf else "espaçamento máximo (6h e 120 cm)" if n == n_smax
                  else "compressão média de 1 MPa")
        avisos.append(f"Número de cabos pelo critério de {motivo} (ADOTADO) = {n}")
    if fixado and n < max(n_smax, n_comp):
        avisos.append(f"Com {n} cabos a RPU não atende ao espaçamento máximo ou à compressão média de 1 MPa "
                      "(NBR 6118, 20.3.2.1)")
    return ElevacaoRpu(rpu.id, s[-1] - s[0], h, b, notaveis, cabo, p0, pinf, n_esf, n_smax, n_comp, n_smin, n,
                       fixado, avisos)


def espessura_na_rpu(pavimento, rpu) -> float:
    """h (m) da laje sob o meio da RPU; sem laje sob ela, a maior espessura das lajes do pavimento."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import protensao_lajes as pl
    meio = pl._ponto_medio(rpu.pontos)
    lajes = list(getattr(pavimento, "lajes", []) or [])
    for la in lajes:
        if len(la.contorno) >= 3 and pg.ponto_no_poligono(meio, la.contorno) != pg.FORA:
            return float(la.espessura)
    return max((float(la.espessura) for la in lajes), default=0.20)


def da_envoltoria(rpu, pavimento, env_qp, env_todas=None) -> ElevacaoRpu:
    """Atalho: a elevação pelas envoltórias de `lajes.esforcos_rpu` (por metro, média na largura)."""
    todas = env_todas or env_qp
    return elevacao(rpu, espessura_na_rpu(pavimento, rpu), env_qp.s, env_qp.por_metro_max(), env_qp.por_metro_min(),
                    todas.por_metro_max(), todas.por_metro_min())
