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

from estructo.normas import materiais_6118 as mt
from estructo.protensao import vpro
from estructo.unidades import KN_POR_TF

# critérios desta fatia (hipóteses D-1153; vão para a Central de critérios com os demais da protensão de lajes)
INFLEXAO = 0.10                 # fração do vão: distância do ponto de inflexão ao apoio interno
CAPA_BAINHA_CM = 0.15           # cm: capa de PEAD da cordoalha engraxada além do raio nominal
LIMIAR_APOIO = 0.05             # fração do maior |M|: abaixo de −LIMIAR·max|M|, o mínimo local é apoio
SIGMA_CP_MIN = 1.0              # MPa, compressão média mínima pela protensão (NBR 6118:2023, 20.3.2.1)
P0_CORDOALHA_KN = 15.0 * KN_POR_TF   # kN, 15 tf por cordoalha na saída do macaco (escritório e TQS; D-1271)
SIGMA_PI_NAO_ADERENTE = 0.80   # × fptk, armadura pós-tracionada não aderente (NBR 6118:2023, 9.6.1.2.1 c)
ESPACAMENTO_MAX_H = 6.0         # × h (NBR 6118:2023, 20.3.2.1)
ESPACAMENTO_MAX_ABS = 1.20      # m (NBR 6118:2023, 20.3.2.1)
ESPACAMENTO_MIN = 0.05          # m, entre cabos ou feixes (NBR 6118:2023, 20.3.2.3)
# Cordoalhas engraxadas das lajes: (área cm², fptk MPa). Área = a da tabela «Armadura protendida (bitolas)» dos
# critérios de lajes protendidas do TQS (padrão: 100,2 mm² na 12,7 e 145,0 mm² na 15,2), conferida nos 131
# Perdas-*.LST da OBRA-4 (Ap = múltiplo exato de 1,002 cm²); a área aproximada do catálogo do fabricante é 101 mm² e
# a mínima da NBR 7483 é 98,7 mm² (D-1276). A calculadora de vigas (V-PRO) segue com `vpro.CORDOALHAS` (0,99/1,40).
CORDOALHAS_LAJE = {"CP190 RB 12,7": (1.002, 1900.0), "CP190 RB 15,2": (1.450, 1900.0)}


@dataclass
class PontoNotavel:
    s: float          # m ao longo da RPU
    tipo: str         # "ponta", "apoio", "baixo"


@dataclass
class Secao:
    """Seção de cálculo da RPU numa estação: o corte transversal na largura da RPU (ou das RTEs, com a % de cada uma)
    pelas lajes atravessadas, como retângulos (comprimento no corte, topo, altura), m. Cota y a partir do nível do
    pavimento, negativa para baixo (topo da laje = −rebaixo). Pedido do Eng. Rodrigo (06/12/2026): a RPU pode
    englobar seções diferentes, e o CG varia ao longo dela."""
    retangulos: list[tuple[float, float, float]]
    capas: tuple[int, ...] = ()
    """Índices dos retângulos que são só a capa da nervurada sobre um vazio (fôrma). Não limitam o cabo: na RPU de
    laje nervurada o TQS desce o cabo nas nervuras (OBRA-4, VI.10d5c, D-1514)."""

    @property
    def area(self) -> float:
        return sum(b * h for b, _t, h in self.retangulos)

    @property
    def cg(self) -> float:
        """y do centro de gravidade (m)."""
        return sum(b * h * (t - h / 2.0) for b, t, h in self.retangulos) / self.area

    @property
    def inercia(self) -> float:
        """I em torno do CG (m⁴), Steiner nos retângulos."""
        c = self.cg
        return sum(b * h ** 3 / 12.0 + b * h * (t - h / 2.0 - c) ** 2 for b, t, h in self.retangulos)

    @property
    def topo(self) -> float:
        return max(t for _b, t, _h in self.retangulos)

    @property
    def fundo(self) -> float:
        return min(t - h for _b, t, h in self.retangulos)

    def _onde_cabe(self) -> list[tuple[float, float, float]]:
        """Retângulos onde os cabos passam: todos, menos a capa sobre os vazios da nervurada quando há nervura ou
        região cheia no corte (D-1514)."""
        cheios = [r for i, r in enumerate(self.retangulos) if i not in self.capas]
        return cheios or self.retangulos

    @property
    def topo_cabo(self) -> float:
        """Topo mais baixo no corte: todos os cabos da RPU têm o mesmo perfil e cabem na parte mais fina (lajes de
        espessuras ou rebaixos diferentes; a capa da nervurada sobre os vazios não conta, D-1514)."""
        return min(t for _b, t, _h in self._onde_cabe())

    @property
    def fundo_cabo(self) -> float:
        return max(t - h for _b, t, h in self._onde_cabe())

    @property
    def k_inf(self) -> float:
        """Wi/A (m): núcleo central do lado de cima, que entra no Mcab da fibra inferior."""
        return self.inercia / ((self.cg - self.fundo) * self.area)

    @property
    def k_sup(self) -> float:
        return self.inercia / ((self.topo - self.cg) * self.area)

    @property
    def altura(self) -> float:
        return self.topo - self.fundo

    def largura_na_face(self, de_cima: bool) -> float:
        """m: a soma dos retângulos que chegam à face de cima (ou à de baixo)."""
        return sum(b for b, t, h in self.retangulos if (self.topo - t if de_cima else t - h - self.fundo) < 1e-3)


def secao_retangular(h: float, largura: float = 1.0, topo: float = 0.0) -> Secao:
    return Secao([(largura, topo, h)])


@dataclass
class ElevacaoRpu:
    """O que o modo Elevação mostra de uma RPU: seção, força, perfil, Mcab e o pré-dimensionamento."""
    rpu_id: str
    comprimento: float                      # m
    estacoes: list[float]                   # m, abscissas das seções
    secoes: list[Secao]
    largura: float                          # m
    pontos: list[PontoNotavel]
    cabo: vpro.Cabo                         # perfil (x, z em cm; θ em graus)
    p0: float                               # kN por cabo (feixe), na saída do macaco
    pinf: float                             # kN por cabo: (1 − perda estimada) × maior força em t = 0 (D-1271)
    n_esforcos: int                         # cabos pelos esforços (fibras sem tração na quase permanente)
    n_espacamento_max: int                  # mínimo de cabos pelo espaçamento máximo (6h e 120 cm)
    n_compressao: int                       # mínimo de cabos pela compressão média de 1 MPa
    n_espacamento_min: int                  # máximo de cabos pelo espaçamento mínimo de 5 cm
    n_adotado: int
    fixado: bool                            # número de cabos dado pelo usuário na RPU
    avisos: list[str] = field(default_factory=list)
    limites_z: list[tuple[float, float]] = field(default_factory=list)   # cm, (z mín, z máx) do cabo por estação
    apoios: list[tuple[float, float, str, str]] = field(default_factory=list)   # (s0, s1, nome, tipo) sob a RPU
    espacamento_max_h: float = ESPACAMENTO_MAX_H    # critérios usados no número de cabos (× h e m)
    espacamento_min: float = ESPACAMENTO_MIN
    gama_n: list[float] = field(default_factory=list)   # D-4173: γn por estação sobre a laje em balanço (13.2.4.1); [] = 1

    @property
    def p_por_metro(self) -> float:
        """Força de protensão por metro de largura com a perda estimada, kN/m."""
        return self.n_adotado * self.pinf / self.largura

    @property
    def referencia(self) -> float:
        """y (m) do z = 0 do cabo: o fundo mais baixo ao longo da RPU."""
        return min(sc.fundo for sc in self.secoes)

    @property
    def h(self) -> float:
        """Maior altura das seções (m)."""
        return max(sc.altura for sc in self.secoes)

    def trechos_de_secao(self, tol: float = 1e-6) -> list[tuple[float, float, Secao]]:
        """(s0, s1, seção) de cada trecho da RPU com a mesma seção: estações vizinhas de seção igual se juntam; o limite
        entre duas estações fica no meio delas, como no desenho em degraus do perfil. Para o botão «Dados da seção»
        (pedido do Eng. Rodrigo, 06/12/2026)."""
        def chave(sc: Secao):
            return tuple(sorted((round(b / tol), round(t_ / tol), round(h / tol)) for b, t_, h in sc.retangulos))

        e, n = self.estacoes, len(self.estacoes)
        saida: list[tuple[float, float, Secao]] = []
        for i, sc in enumerate(self.secoes):
            a = e[0] if i == 0 else (e[i - 1] + e[i]) / 2.0
            b = e[-1] if i == n - 1 else (e[i] + e[i + 1]) / 2.0
            if saida and chave(saida[-1][2]) == chave(sc):
                saida[-1] = (saida[-1][0], b, saida[-1][2])
            else:
                saida.append((a, b, sc))
        return saida

    def secao_em(self, s: float) -> Secao:
        """A seção da estação mais próxima de s."""
        return _mais_proxima(self.estacoes, self.secoes, s)

    def excentricidade(self, s: float) -> float:
        """e (m) na abscissa s (m): cota do cabo menos a do CG da seção ali (positiva acima do CG)."""
        return self.cabo.z(s * 100.0) / 100.0 + self.referencia - self.secao_em(s).cg

    def mcab(self, s: float, p_por_metro: float | None = None) -> tuple[float, float]:
        """(Mcab inferior, Mcab superior) em kN·m/m na abscissa s: o momento positivo que leva a fibra inferior a
        tensão nula e o negativo que leva a superior, com a força por metro dada (padrão: a adotada).
        Com ki = Wi/A e ks = Ws/A da seção no corte (na retangular, h/6):
        σinf = −P/A + (M + P·e)/Wi = 0 → M = P·(ki − e) (é o Mcab = Pinf·ei + Pinf·Wi/S do TQS, com ei = −e);
        σsup = −P/A − (M + P·e)/Ws = 0 → M = −P·(ks + e). P e M totais na largura ou ambos por metro."""
        p = self.p_por_metro if p_por_metro is None else p_por_metro
        sc, e = self.secao_em(s), self.excentricidade(s)
        return p * (sc.k_inf - e), -p * (sc.k_sup + e)

    def definir_excentricidade(self, i: int, e: float) -> float:
        """Põe o ponto i do perfil do cabo na excentricidade e (m, positiva acima do CG da seção ali), dentro dos
        limites do cabo (cobrimento e bainha), mantendo a tangente do ponto: o perfil segue suave (Hermite) e o Mcab
        se refaz na hora (Eng. Rodrigo, 06/12/2026). Devolve a excentricidade adotada (m)."""
        pt = self.cabo.elevacao[i]
        s = pt.x / 100.0
        z = 100.0 * (self.secao_em(s).cg - self.referencia + e)
        if self.limites_z:
            lo, hi = _mais_proxima(self.estacoes, self.limites_z, s)
            z = min(max(z, lo), hi)
        pts = list(self.cabo.elevacao)
        pts[i] = vpro.Ponto(pt.x, z, pt.theta)
        self.cabo = vpro.Cabo(self.cabo.nome, self.cabo.n, self.cabo.cordoalha, self.cabo.protensao,
                              self.cabo.placas, pts)
        return self.excentricidade(s)

    def tensoes(self, s: float, m: float, p_por_metro: float | None = None) -> tuple[float, float]:
        """(σsup, σinf) em MPa, tração positiva, na abscissa s com o momento externo m (kN·m/m, positivo tracionando
        embaixo) e a força de protensão por metro (padrão: a adotada, Pinf). Resistência dos materiais com o Mcab:
        σinf = −P/A + (M + P·e)/Wi = (M − Mcab,inf)/Wi e σsup = −P/A − (M + P·e)/Ws = −(M − Mcab,sup)/Ws, com A, Wi
        e Ws por metro da seção no corte (Wi = ki·A, Ws = ks·A). Modo Tensões do EAGLPRO (LP.3b)."""
        sc = self.secao_em(s)
        m_inf, m_sup = self.mcab(s, p_por_metro)
        a = sc.area / self.largura                                   # m²/m
        wi, ws = sc.k_inf * a, sc.k_sup * a                          # m³/m
        return -(m - m_sup) / ws / 1000.0, (m - m_inf) / wi / 1000.0

    def tensao_media(self, s: float, p_por_metro: float | None = None) -> float:
        """P/A (MPa, compressão positiva) na abscissa s: a «Tensão normal (Pinf/S)» do painel do EAGLPRO."""
        p = self.p_por_metro if p_por_metro is None else p_por_metro
        return p / (self.secao_em(s).area / self.largura) / 1000.0

    def mcab_do_cabo(self, s: float, p_por_metro: float | None = None) -> float:
        """Mcab como a linha verde do TQS (uma curva só): do lado do cabo, o da fibra inferior onde o cabo está abaixo
        do centro de gravidade (e ≤ 0: Mcab = Pinf·(|e| + k), positivo) e o da superior onde está acima (e > 0:
        −Pinf·(e + k)). Leitura da elevação do EAGLPRO explicada pelo Eng. Rodrigo em 06/12/2026."""
        m_inf, m_sup = self.mcab(s, p_por_metro)
        return m_inf if self.excentricidade(s) <= 1e-6 else m_sup          # e = 0 (pontas no CG): a inferior


# --- limites de tensão (modo Tensões) --------------------------------------------------------------
def fctk_inf(fck: float) -> float:
    """fctk,inf = 0,7·fct,m, fct,m = 0,3·fck^(2/3) para fck ≤ 50 MPa (NBR 6118:2023, 8.2.5), MPa."""
    return 0.7 * mt.resistencia_tracao_media(fck, mt.NORMA_PADRAO)


def fctm(fck: float) -> float:
    """fct,m = 0,3·fck^(2/3) para fck ≤ 50 MPa (NBR 6118:2023, 8.2.5), MPa: a do limite de tração no ato (17.2.4.3.2
    fala em 1,2·fct,m,j; LP.4c, o TQS dá +2,74 MPa = 1,2·0,3·21^(2/3) com fckj = 21)."""
    return mt.resistencia_tracao_media(fck, mt.NORMA_PADRAO)


FINALIDADE_ATO = "ato da protensão"      # = `hiperestatico.FINALIDADE_ATO` (LP.4b)


def limites_de_tensao(finalidade: str, fck: float, compressao_qp: float = 0.6, tracao_qp: float = 0.0,
                      compressao_freq: float = 0.6, tracao_freq: float = 1.5, fckj: float | None = None,
                      compressao_ato: float = 0.7, tracao_ato: float = 1.2) -> tuple[float | None, float | None]:
    """(limite de compressão, limite de tração), MPa em módulo, por finalidade da combinação, ou None quando não se
    verifica. Padrões = os critérios de ELS das lajes protendidas do TQS (D-1154, confirmados pela janela de critérios
    em 06/12/2026): quase permanente 0,6·fck e 0·fctk; frequente 0,6·fck e 1,5·fctk (fctk = fctk,inf, 8.2.5);
    ato da protensão (17.2.4.3.2) 0,7·fckj e 1,2·fct,m,j (LP.4c, D-1231: o TQS usa fct,m, +2,74 MPa com fckj = 21; a
    D-1230 tinha adotado fctk,inf); demais combinações sem verificação. Configuráveis pelos critérios
    «lajes_prot_compressao_qp/_freq/_ato», «lajes_prot_tracao_qp/_freq/_ato» e «lajes_prot_fckj»."""
    f = (finalidade or "").lower()
    if "quase" in f:
        return compressao_qp * fck, tracao_qp * fctk_inf(fck)
    if "frequente" in f:
        return compressao_freq * fck, tracao_freq * fctk_inf(fck)
    if f == FINALIDADE_ATO:
        j = fck if fckj is None else fckj
        return compressao_ato * j, tracao_ato * fctm(j)
    return None, None


def limites_pelos_criterios(finalidade: str, fck: float, c: dict) -> tuple[float | None, float | None]:
    """`limites_de_tensao` com os critérios «lajes_prot_*» do dicionário `c` (sem a chave, o padrão)."""
    return limites_de_tensao(finalidade, fck, float(c.get("compressao_qp", 0.6)), float(c.get("tracao_qp", 0.0)),
                             float(c.get("compressao_freq", 0.6)), float(c.get("tracao_freq", 1.5)),
                             float(c["fckj"]) if c.get("fckj") is not None else None,
                             float(c.get("compressao_ato", 0.7)), float(c.get("tracao_ato", 1.2)))


# --- força por cabo ------------------------------------------------------------------------------
def forca_por_cabo(rpu, cordoalha: str | None = None, p_cordoalha: float = P0_CORDOALHA_KN) -> tuple[float, float]:
    """(P0, Pinf estimado) por cabo (feixe), kN, sem as perdas imediatas.

    P0 = cordoalhas × a força de protensão por cordoalha na saída do macaco (critério «lajes_prot_p0_cordoalha»,
    padrão 15 tf: prática do escritório e do TQS, Eng. Rodrigo 07/12/2026, D-1271), limitada a σpi = 0,80·fptk da
    armadura pós-tracionada NÃO aderente (cordoalha engraxada; NBR 6118:2023, 9.6.1.2.1 c). Pinf = P0·(1 − perda
    estimada) é só a estimativa sem atrito nem acomodação; a elevação usa `forca_imediata` (D-1271)."""
    nome = cordoalha or _cordoalha_da_bitola(rpu.bitola)
    area_cm2, fptk = CORDOALHAS_LAJE.get(nome) or vpro.CORDOALHAS[nome]
    limite = SIGMA_PI_NAO_ADERENTE * fptk * area_cm2 / 10.0           # cm² × MPa / 10 = kN
    p0 = rpu.cordoalhas_por_cabo * min(float(p_cordoalha), limite)
    return p0, p0 * (1.0 - float(rpu.perda_estimada))


def forca_imediata(x, z_cm, p0: float, ancoragem: str, area_m2: float, mu: float | None = None,
                   k: float | None = None, acomodacao_mm: float | None = None, ep: float | None = None):
    """(P depois do atrito, P em t = 0 com a acomodação, alongamentos mm, alcances m) ao longo do cabo, kN por cabo:
    x em m a partir do início (crescente), z do eixo do cabo em cm.
    - atrito, P(x) = Pi·e^−(μ·Σα + k·x) (NBR 6118:2023, 9.6.3.3.2.2), Σα pela inclinação do perfil;
    - acomodação: a área entre o diagrama de atrito e o espelho até o alcance w vale δ·Ep·Ap (9.6.3.3.2.3).
    Ancoragem «Duplamente ativa»: o maior dos dois diagramas; «Alternada»: a média dos dois lados."""
    import numpy as np

    from estructo.protensao.vigacalc import protensao_calculo as pc
    mu = MU_ENGRAXADA if mu is None else mu
    k = K_ENGRAXADA if k is None else k
    acomodacao_mm = ACOMODACAO_MM if acomodacao_mm is None else acomodacao_mm
    ep = EP_MPA if ep is None else ep
    x = np.asarray(x, dtype=float) - float(x[0])
    z = np.asarray(z_cm, dtype=float)
    alfa = pc._alfa_acumulado(x, z)
    eap = ep * 1000.0 * area_m2                                        # kN
    area_enc = acomodacao_mm / 1000.0 * eap                            # kN·m
    L = float(x[-1])

    def da_esquerda():
        pa = p0 * np.exp(-(mu * alfa + k * x))
        pe, w = pc._encunhamento(x, pa, area_enc)
        return pa, pe, w, float(np.trapezoid(pa, x)) / eap * 1000.0

    def da_direita():
        pa = p0 * np.exp(-(mu * (alfa[-1] - alfa) + k * (L - x)))
        pe, w = pc._encunhamento((L - x)[::-1], pa[::-1], area_enc)
        return pa, pe[::-1], w, float(np.trapezoid(pa, x)) / eap * 1000.0

    lados = ([da_esquerda()] if ancoragem in ("Ativa à esquerda", "Duplamente ativa", "Alternada") else []) + \
            ([da_direita()] if ancoragem in ("Ativa à direita", "Duplamente ativa", "Alternada") else [])
    if not lados:
        lados = [da_esquerda()]
    if ancoragem == "Alternada":
        pa = (lados[0][0] + lados[1][0]) / 2.0
        pe = (lados[0][1] + lados[1][1]) / 2.0
    else:
        pa = np.max([l[0] for l in lados], axis=0)
        pe = np.max([l[1] for l in lados], axis=0)
    return pa, pe, [l[3] for l in lados], [l[2] for l in lados]


def area_por_cabo(rpu) -> float:
    """m² de aço de protensão por cabo (feixe)."""
    return rpu.cordoalhas_por_cabo * cordoalha_da_bitola(rpu.bitola)[0] / 1e4


def _cordoalha_da_bitola(bitola_mm: float) -> str:
    return "CP190 RB 15,2" if bitola_mm > 14.0 else "CP190 RB 12,7"


def cordoalha_da_bitola(bitola_mm: float) -> tuple[float, float]:
    """(área cm², fptk MPa) da cordoalha engraxada de laje com a bitola dada (`CORDOALHAS_LAJE`, D-1276)."""
    return CORDOALHAS_LAJE[_cordoalha_da_bitola(bitola_mm)]


def raio_da_bainha(bitola_mm: float) -> float:
    """cm: meia bitola nominal mais a capa de PEAD (hipótese D-1153)."""
    return bitola_mm / 20.0 + CAPA_BAINHA_CM


def limites_do_cabo(rpu, h: float | Secao, referencia: float | None = None) -> tuple[float, float]:
    """(z mínimo, z máximo) do centro do cabo, cm a partir da `referencia` (padrão: o fundo da seção), na parte mais
    fina do corte (hipótese D-1153)."""
    sc = h if isinstance(h, Secao) else secao_retangular(h)
    ref = sc.fundo if referencia is None else referencia
    r = raio_da_bainha(rpu.bitola)
    return (100.0 * (sc.fundo_cabo - ref + rpu.cobrimento_inferior) + r,
            100.0 * (sc.topo_cabo - ref - rpu.cobrimento_superior) - r)


def _mais_proxima(estacoes, valores, s: float):
    import bisect
    i = bisect.bisect_left(estacoes, s)
    if i <= 0:
        return valores[0]
    if i >= len(estacoes):
        return valores[-1]
    return valores[i] if estacoes[i] - s < s - estacoes[i - 1] else valores[i - 1]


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


RAIO_APOIO = 0.5      # m: janela em volta do apoio para achar o momento negativo dele
DISTANCIA_APOIO_NOVO = 1.0   # m: apoio do diagrama mais perto que isso de um apoio da planta é o mesmo apoio
FATOR_APOIO_NOVO = 2.0       # o apoio que só o diagrama mostra pede negativo de 2 × a fração do M(+) (D-1610)


def apoios_conferidos(planta: list[float], diagrama: list[float], s: list[float], m_min: list[float],
                      fracao: float, folga: float, m_max: list[float] | None = None,
                      reto_pontas: tuple[float, float] = (0.0, 0.0)) -> list[float]:
    """Apoios internos do perfil conferidos pelo diagrama (VI.10d5h, D-1610; critério do Eng. Rodrigo de 10/12/2026:
    o Mcab cobre o diagrama, então o cabo sobe onde o momento é negativo e desce onde é positivo).
    - Fica o apoio da planta (pilar ou viga) com momento negativo em volta: envoltória mínima abaixo de
      −fração·maior |M| a até RAIO_APOIO. Sem isso (viga que só encosta, borda), o cabo não sobe ali.
    - Entra o apoio do diagrama (mínimo local da envoltória mínima, `pontos_notaveis`) que a planta não tem (mais de
      DISTANCIA_APOIO_NOVO de um dela), a pelo menos `folga` das pontas (a curvatura mínima: perto da ancoragem o
      cabo já está subindo ao CG) e com negativo de pelo menos FATOR_APOIO_NOVO × a fração (prova mais forte, porque
      não há pilar nem viga ali). Dois apoios novos a menos de `folga` um do outro ficam no mais negativo.
    VI.10d5i (D-1611), com `m_max` dado:
    - o negativo do apoio tem de VENCER o positivo no mesmo ponto (|M mín| ≥ M máx onde a envoltória mínima é menor
      dentro de RAIO_APOIO): viga da planta no meio de um vão com M+ forte não levanta o cabo (OBRA-4 LAZER RPU 45);
    - junto de uma ponta contínua (`perfil_cabo.ponta_continua`) o apoio do diagrama pode ficar mais perto que a
      `folga`, até o reto da ancoragem + RAIO_APOIO (OBRA-4 ROOFTOP RPU 21: apoio a 1,5 m da ponta)."""
    escala = max([abs(v) for v in m_min] + [1e-12])

    def onde_minimo(x: float) -> tuple[float, int]:
        perto = [(v, i) for i, (xi, v) in enumerate(zip(s, m_min)) if abs(xi - x) <= RAIO_APOIO + 1e-9]
        return min(perto) if perto else (0.0, -1)

    def minimo(x: float) -> float:
        return min(onde_minimo(x)[0], 0.0)

    def vence(x: float) -> bool:
        if m_max is None:
            return True
        v, i = onde_minimo(x)
        return i < 0 or -v >= m_max[i]

    def longe_das_pontas(x: float) -> bool:
        if s[0] + folga <= x <= s[-1] - folga:
            return True
        if m_max is None:
            return False
        from estructo.lajes.perfil_cabo import ponta_continua
        if x < s[0] + folga:
            return ponta_continua(m_min, s, s[0], fracao) and x >= s[0] + reto_pontas[0] + RAIO_APOIO
        return ponta_continua(m_min, s, s[-1], fracao) and x <= s[-1] - reto_pontas[1] - RAIO_APOIO

    ficam = [x for x in planta if minimo(x) < -fracao * escala and vence(x)]
    candidatos = [x for x in diagrama
                  if longe_das_pontas(x)
                  and all(abs(x - y) > DISTANCIA_APOIO_NOVO for y in planta)
                  and minimo(x) < -FATOR_APOIO_NOVO * fracao * escala and vence(x)]
    novos: list[float] = []
    for x in sorted(candidatos):
        if novos and x - novos[-1] < folga:
            if minimo(x) < minimo(novos[-1]):
                novos[-1] = x
            continue
        novos.append(x)
    return sorted(ficam + novos)


# --- perfil ---------------------------------------------------------------------------------------
def perfil_parabolico(notaveis: list[PontoNotavel], z_cg, z_min, z_max,
                      inflexao: float = INFLEXAO, nome: str = "RPU") -> vpro.Cabo:
    """Cabo por pontos (cm, cm, graus) com parábolas: pontas no centro de gravidade (z_cg), pontos baixos em z_min
    com tangente horizontal, apoios internos em z_max com tangente horizontal. Cada cota é um número (cm) ou uma
    função da abscissa s (m), para a seção que varia ao longo da RPU.

    - Vão de extremidade (ponta → baixo): uma parábola de vértice no ponto baixo, z = z_b + k·(x − x_b)²,
      k = (z_ponta − z_b)/(x_ponta − x_b)².
    - Baixo → apoio interno (parábolas invertidas, Lin & Burns, «Design of Prestressed Concrete Structures», 3.ª ed.,
      1981, cap. 10; Aalami, «Post-Tensioned Buildings», 2014, cap. 4): D = distância do baixo ao apoio, d = λ·vão até
      a inflexão (no máximo D/2). Junto do apoio z = z_a − k1·u², junto do baixo z = z_b + k2·(D − u)² (u a partir do
      apoio), com k1 = (z_a − z_b)/(d·D) e k2 = (z_a − z_b)/((D − d)·D): mesma cota e mesma tangente na inflexão,
      z_i = z_a − (z_a − z_b)·d/D e dz/du = −2·(z_a − z_b)/D."""
    def cota(f, s_m: float) -> float:
        return float(f(s_m)) if callable(f) else float(f)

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
        zb = cota(z_min, b.s)
        for lado, ext in ((-1, a), (1, c)):                     # metade esquerda (a → b) e direita (b → c)
            xe = ext.s * 100.0
            if ext.tipo == "ponta":
                zc = cota(z_cg, ext.s)
                k = (zc - zb) / (xe - xb) ** 2
                if lado < 0:
                    add(ext.s, zc, 2.0 * k * (xe - xb))
                    add(b.s, zb, 0.0)
                else:
                    add(b.s, zb, 0.0)
                    add(ext.s, zc, 2.0 * k * (xe - xb))
                continue
            za = cota(z_max, ext.s)
            D = abs(xe - xb)
            d = min(inflexao * vao, 0.5 * D)
            zi = za - (za - zb) * d / D
            inclinacao = 2.0 * (za - zb) / D             # |dz/dx| na inflexão
            xi = xe + d if lado < 0 else xe - d
            if lado < 0:                                       # apoio à esquerda do baixo: z sobe para a esquerda
                add(ext.s, za, 0.0)
                add(xi / 100.0, zi, -inclinacao)
                add(b.s, zb, 0.0)
            else:
                add(b.s, zb, 0.0)
                add(xi / 100.0, zi, inclinacao)
                add(ext.s, za, 0.0)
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


def cabo_dentro_dos_limites(cabo: vpro.Cabo, s: list[float], limites: list[tuple[float, float]],
                            tol: float = 1e-6, max_iter: int = 40) -> tuple[vpro.Cabo, list[float]]:
    """O perfil passa dentro dos limites do cabo (cobrimento + bainha) em TODAS as estações. Onde a altura da laje
    varia (laje mais fina ou rebaixada ao lado de outra), o perfil parabólico pelos pontos notáveis pode sair do
    concreto da parte fina (pedido do Eng. Rodrigo, 06/12/2026: tratamento correto nas variações de altura). Corrige
    pela pior violação: põe um ponto do perfil nessa estação, no limite, com tangente horizontal, e repete.
    Devolve o cabo e as abscissas (m) dos pontos acrescentados ou movidos."""
    pts = list(cabo.elevacao)
    ajustes: list[float] = []
    for _ in range(max_iter):
        atual = vpro.Cabo(cabo.nome, cabo.n, cabo.cordoalha, cabo.protensao, cabo.placas, pts)
        pior, ip, alvo = tol, None, 0.0
        for i, (x, (lo, hi)) in enumerate(zip(s, limites)):
            z = atual.z(x * 100.0)
            fora = max(lo - z, z - hi)
            if fora > pior:
                pior, ip, alvo = fora, i, (lo if z < lo else hi)
        if ip is None:
            return atual, ajustes
        x = s[ip] * 100.0
        pts = [q for q in pts if abs(q.x - x) > 1e-6]
        pts.append(vpro.Ponto(x, alvo, 0.0))
        pts.sort(key=lambda q: q.x)
        if s[ip] not in ajustes:
            ajustes.append(s[ip])
    return vpro.Cabo(cabo.nome, cabo.n, cabo.cordoalha, cabo.protensao, cabo.placas, pts), sorted(ajustes)


def _perfil_gravado(rpu, comprimento_cm: float, tol: float = 1.0) -> list[vpro.Ponto] | None:
    """Os pontos do perfil editado guardado na RPU (x, z em cm; θ em graus), se valem para o comprimento atual."""
    return _pontos_do_perfil(getattr(rpu, "perfil", None), comprimento_cm, tol)


def _pontos_do_perfil(bruto, comprimento_cm: float, tol: float = 1.0) -> list[vpro.Ponto] | None:
    """Os pontos (x, z, θ) gravados como `vpro.Ponto`, se vão de 0 ao comprimento atual (cm)."""
    bruto = list(bruto or [])
    if len(bruto) < 2:
        return None
    pts = sorted((vpro.Ponto(float(x), float(z), float(th)) for x, z, th in bruto), key=lambda p: p.x)
    if abs(pts[0].x) > tol or abs(pts[-1].x - comprimento_cm) > tol:
        return None
    return pts


def elevacao(rpu, secoes, s: list[float], m_qp_max: list[float], m_qp_min: list[float],
             m_max: list[float] | None = None, m_min: list[float] | None = None,
             inflexao: float = INFLEXAO, espacamento_max_h: float = ESPACAMENTO_MAX_H,
             espacamento_min: float = ESPACAMENTO_MIN, detalhamento=None,
             apoios: list[float] | None = None, p_cordoalha: float = P0_CORDOALHA_KN,
             perdas: tuple[float, float, float, float] | None = None) -> ElevacaoRpu:
    """Elevação da RPU com as seções de cada estação (`secoes`: lista de `Secao` alinhada com `s`, ou um h em m
    para a seção retangular constante na largura da RPU) e os momentos por metro ao longo dela (kN·m/m): as envoltórias das
    combinações quase permanentes (pré-dimensionamento) e, se dadas, as de todas as combinações (pontos notáveis;
    padrão: as quase permanentes).

    Número de cabos (como o aviso do TQS: «pré-dimensionados em função dos esforços» e o adotado):
    - pelos esforços: em cada estação, M ≤ Mcab,inf com N cabos ⇒ N ≥ M·b / (Pinf·(k − e)) quando M > 0, e
      M ≥ Mcab,sup ⇒ N ≥ −M·b / (Pinf·(k + e)) quando M < 0 (fibras sem tração na quase permanente), com k e e
      da seção de cada estação;
    - espaçamento máximo 6h (h da parte mais fina do corte) e 120 cm (NBR 6118:2023, 20.3.2.1) e compressão média
      ≥ 1 MPa com todas as perdas (20.3.2.1) na seção de maior área: N ≥ 1 MPa·A / Pinf (A da largura da RPU);
    - espaçamento mínimo de 5 cm (20.3.2.3): teto de N.
    O adotado é o maior dos mínimos, limitado pelo teto; com `rpu.numero_cabos` > 0, vale o do usuário.

    Perfil (LP.3c): sem `detalhamento`, o parabólico pelos pontos notáveis da envoltória (LP.3a, D-1153); com os
    critérios de Detalhamento (`perfil_cabo.CriteriosDetalhamento`), o traçado do TQS (`perfil_cabo.perfil_detalhado`)
    com os apoios internos dados em `apoios` (m; projeção dos pilares) ou, na opção «Diagrama de momentos» ou sem
    pilar, os da envoltória. Com `rpu.perfil` gravado (perfil editado) e do mesmo comprimento, vale o gravado."""
    m_max = m_qp_max if m_max is None else m_max
    m_min = m_qp_min if m_min is None else m_min
    notaveis = pontos_notaveis(s, m_max, m_min)
    b = float(rpu.largura)
    if not isinstance(secoes, (list, tuple)):
        secoes = [secao_retangular(float(secoes), b)] * len(s)
    ref = min(sc.fundo for sc in secoes)

    def sc_em(x: float) -> Secao:
        return _mais_proxima(s, secoes, x)

    z_cg = lambda x: 100.0 * (sc_em(x).cg - ref)                         # noqa: E731
    z_lo = lambda x: limites_do_cabo(rpu, sc_em(x), ref)[0]              # noqa: E731
    z_hi = lambda x: limites_do_cabo(rpu, sc_em(x), ref)[1]              # noqa: E731
    gravado = _perfil_gravado(rpu, (s[-1] - s[0]) * 100.0)
    avisos_perfil: list[str] = []
    if getattr(rpu, "perfil", None) and gravado is None:
        avisos_perfil.append("Perfil editado descartado: o comprimento da RPU mudou; refeito pelos critérios")
    # LP.3c2: perfil e número de cabos preservados pelo «Detalhar todas» (quando não há perfil editado nem número dado)
    detalhe = dict(getattr(rpu, "detalhe", None) or {})
    do_detalhe = None
    if gravado is None and detalhe.get("perfil"):
        do_detalhe = _pontos_do_perfil(detalhe["perfil"], (s[-1] - s[0]) * 100.0)
    if detalhamento is None:
        cabo = perfil_parabolico(notaveis, z_cg, z_lo, z_hi, inflexao, rpu.nome)
    else:
        from estructo.lajes import perfil_cabo as pc
        pelo_diagrama = detalhamento.apoios == pc.APOIOS[2] or apoios is None
        internos = ([p.s for p in notaveis if p.tipo == "apoio"] if pelo_diagrama else sorted(apoios))
        conferir = getattr(detalhamento, "conferir_apoios", False)
        if not pelo_diagrama and conferir:
            internos = apoios_conferidos(internos, [p.s for p in notaveis if p.tipo == "apoio"], s, m_min,
                                         detalhamento.m_positivo, detalhamento.curvatura_minima, list(m_max),
                                         pc._retos_das_pontas(rpu.ancoragem, detalhamento))
        baixos = [p.s for p in notaveis if p.tipo == "baixo"] if detalhamento.apoios == pc.APOIOS[2] else None
        z_alto = z_hi
        if conferir:
            # VI.10d5i (D-1611): no alto (apoio ou patamar) o cabo fica na laje MAIS FINA a até RAIO_APOIO: o apoio
            # entre uma laje rebaixada e outra cheia (OBRA-4 LAZER RPU 47) não leva o cabo ao topo da cheia para
            # descer de novo na rebaixada logo depois
            def z_alto(x: float) -> float:
                perto = [limites_do_cabo(rpu, sc, ref)[1] for xi, sc in zip(s, secoes) if abs(xi - x) <= RAIO_APOIO]
                return min(perto) if perto else z_hi(x)
        cabo, nts = pc.perfil_detalhado(s[-1] - s[0], [x - s[0] for x in internos], z_cg, z_lo, z_alto, detalhamento,
                                        rpu.ancoragem, [x - s[0] for x in s], list(m_max), baixos, rpu.nome,
                                        m_min=list(m_min) if conferir else None)
        notaveis = [PontoNotavel(x + s[0], tipo) for x, tipo in nts]
    if gravado is not None:                       # o perfil editado vale; os pontos notáveis ficam os dos critérios
        cabo = vpro.Cabo(rpu.nome, elevacao=gravado)
        avisos_perfil.append("Perfil editado (gravado na RPU); «Recalcular perfil» volta ao dos critérios")
    elif do_detalhe is not None:
        cabo = vpro.Cabo(rpu.nome, elevacao=do_detalhe)
        avisos_perfil.append("Perfil preservado do «Detalhar todas»")
    limites = [limites_do_cabo(rpu, sc, ref) for sc in secoes]
    cabo, ajustes = cabo_dentro_dos_limites(cabo, s, limites)
    p0, pinf = forca_por_cabo(rpu, p_cordoalha=p_cordoalha)
    if len(s) >= 2 and s[-1] > s[0]:
        # D-1271: Pinf = (1 − perda estimada) × a maior força em t = 0 ao longo do cabo (depois do atrito e da
        # acomodação), o «Pinf» do painel do EAGLPRO (LP.4c: 11,88 = 0,85 × 13,98 tf por cordoalha na RPU 3 do
        # EST-LAJE-PROT, 13,98 tf = a maior força da listagem de perdas); `perdas` = (μ, k, acomodação mm, Ep MPa)
        mu, k, acom, ep = perdas or (MU_ENGRAXADA, K_ENGRAXADA, ACOMODACAO_MM, EP_MPA)
        _, p_t0, _, _ = forca_imediata(s, [cabo.z(x * 100.0) for x in s], p0, rpu.ancoragem, area_por_cabo(rpu),
                                       mu, k, acom, ep)
        pinf = float(max(p_t0)) * (1.0 - float(rpu.perda_estimada))
    from estructo.modelo import protensao_lajes as _pl
    tqs = _pl.forca_do_tqs(rpu)
    if tqs is not None and float(tqs.get("p") or 0.0) > 0.0:
        # VI.10b3e (D-1664): RPU importada sem mudança: o «Pinf» que o EAGLPRO gravou (força total ÷ cabos)
        pinf = float(tqs["p"])
    n_esf = 0
    for si, sc, mp, mn in zip(s, secoes, m_qp_max, m_qp_min):
        e = cabo.z(si * 100.0) / 100.0 + ref - sc.cg
        if mp > 0 and sc.k_inf - e > 1e-9:
            n_esf = max(n_esf, math.ceil(mp * b / (pinf * (sc.k_inf - e)) - 1e-9))
        if mn < 0 and sc.k_sup + e > 1e-9:
            n_esf = max(n_esf, math.ceil(-mn * b / (pinf * (sc.k_sup + e)) - 1e-9))
    h_min = min(sc.topo_cabo - sc.fundo_cabo for sc in secoes)
    n_smax = _n_minimo_por_espacamento(rpu, min(espacamento_max_h * h_min, ESPACAMENTO_MAX_ABS))
    a_max = max(sc.area for sc in secoes)
    n_comp = math.ceil(SIGMA_CP_MIN * 1000.0 * a_max / pinf - 1e-9)           # MPa·m² = 1000 kN
    n_smin = _n_maximo_por_espacamento(rpu, espacamento_min)
    fixado = int(rpu.numero_cabos) > 0
    n_detalhe = int(detalhe.get("n", 0) or 0)
    n = (int(rpu.numero_cabos) if fixado else n_detalhe if n_detalhe > 0
         else min(max(n_esf, n_smax, n_comp, 1), n_smin))
    avisos = [f"Número de cabos pré-dimensionados em função dos esforços = {n_esf}"]
    if fixado:
        avisos.append(f"Número de cabos dado na RPU (ADOTADO) = {n}")
    elif n_detalhe > 0:
        avisos.append(f"Número de cabos preservado do «Detalhar todas» (ADOTADO) = {n}")
    elif n == n_smin and max(n_esf, n_smax, n_comp) > n_smin:
        avisos.append(f"Número máximo de cabos em função do espaçamento mínimo de {100 * espacamento_min:.0f} cm "
                      f"(ADOTADO) = {n}")
    else:
        motivo = ("esforços" if n == n_esf else "espaçamento máximo (6h e 120 cm)" if n == n_smax
                  else "compressão média de 1 MPa")
        avisos.append(f"Número de cabos pelo critério de {motivo} (ADOTADO) = {n}")
    avisos += avisos_perfil
    if ajustes:
        avisos.append("Perfil ajustado aos limites da seção (variação de altura) em s = "
                      + ", ".join(f"{x:.2f}".replace(".", ",") for x in ajustes) + " m")
    if (fixado or n_detalhe > 0) and n < max(n_smax, n_comp):
        avisos.append(f"Com {n} cabos a RPU não atende ao espaçamento máximo ou à compressão média de 1 MPa "
                      "(NBR 6118, 20.3.2.1)")
    return ElevacaoRpu(rpu.id, s[-1] - s[0], list(s), list(secoes), b, notaveis, cabo, p0, pinf, n_esf, n_smax, n_comp, n_smin, n,
                       fixado, avisos, limites, espacamento_max_h=espacamento_max_h,
                       espacamento_min=espacamento_min)


VAZIO_MINIMO = 0.01
"""m: trecho do corte dentro de um vazio da nervurada abaixo disso é raspão no canto da fôrma e fica cheio (D-1513)."""


def secao_no_corte(pavimento, origem, normal, regioes, lajes_ret: list | None = None) -> Secao | None:
    """Seção no corte que passa por `origem` com a `normal` (unitária; a linha do corte é perpendicular a ela) dentro
    das regiões da RPU [(polígono, fração, ângulo)], como `lajes.esforcos_rpu.regioes_da_rpu`: cada laje atravessada
    entra com o comprimento do corte dentro dela e da região, vezes a fração da região, a espessura e o topo
    (−rebaixo). Furos das lajes não descontam (a conferir); vigas e capitéis no corte ficam para a LP.10.
    `lajes_ret`, se dada, recebe a laje de cada retângulo (na ordem deles)."""
    from estructo.lajes import esforcos_rpu as er
    u = (-normal[1], normal[0])
    ret, capas = [], []
    for poligono, fracao, _ang in regioes:
        dentro = er._intervalos_no_poligono(origem, u, poligono)
        for la in getattr(pavimento, "lajes", []) or []:
            if len(la.contorno) < 3:
                continue
            na_laje = _intersecao(dentro, er._intervalos_no_poligono(origem, u, la.contorno))
            if not na_laje:
                continue
            topo, h = -float(la.rebaixo), float(la.espessura)
            # nervurada: onde o corte passa num vazio fica só a capa; entre os vazios (nervuras) e fora deles
            # (região maciça, capitel) a espessura toda (pedido do Eng. Rodrigo, 06/12/2026: a RPU que pega laje
            # maciça e nervuras tem a seção somada das duas)
            vazios = _intersecao(na_laje, _uniao([iv for v in _vazios_da_laje(la, origem, u)
                                                  for iv in er._intervalos_no_poligono(origem, u, v)]))
            # VI.10d5c (D-1513): vazio que o corte só raspa (canto da cubeta, menos de 1 cm) não conta; senão a
            # «parte mais fina» vira a capa e prende o cabo nela numa faixa maciça
            n_vazio = sum(t1 - t0 for t0, t1 in vazios if t1 - t0 >= VAZIO_MINIMO)
            cheio = sum(t1 - t0 for t0, t1 in na_laje) - n_vazio
            if cheio > 1e-9:
                ret.append((cheio * fracao, topo, h))
                if lajes_ret is not None:
                    lajes_ret.append(la)
            if n_vazio > 1e-9:
                capas.append(len(ret))
                ret.append((n_vazio * fracao, topo, float(la.nervura.capa)))
                if lajes_ret is not None:
                    lajes_ret.append(la)
    return Secao(ret, tuple(capas)) if ret else None


def _intersecao(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return [(max(a0, b0), min(a1, b1)) for a0, a1 in a for b0, b1 in b if min(a1, b1) - max(a0, b0) > 1e-9]


def _uniao(ivs: list[tuple[float, float]]) -> list[tuple[float, float]]:
    saida: list[list[float]] = []
    for t0, t1 in sorted(ivs):
        if saida and t0 <= saida[-1][1] + 1e-12:
            saida[-1][1] = max(saida[-1][1], t1)
        else:
            saida.append([t0, t1])
    return [(a, b) for a, b in saida]


def _vazios_da_laje(la, origem, u) -> list[list[tuple[float, float]]]:
    """Vazios da nervurada perto da linha do corte, em planta: retângulo com a largura média do vazio (trapézio
    na altura; a área da nervura no corte fica a mesma), girado pelo ângulo da fôrma. Na bidirecional, o espaço entre dois
    vazios vizinhos na direção do cabo (a nervura transversal) também conta como vazio (`_nervuras_transversais`)."""
    n = getattr(la, "nervura", None)
    if n is None or not n.vazios:
        return []
    from estructo.modelo.formas_nervura import extensoes_do_vazio
    ca, sa = math.cos(math.radians(n.angulo)), math.sin(math.radians(n.angulo))
    folga = max(n.forma.intereixo_x, n.forma.intereixo_y) if n.forma.tipo == "bidirecional" else 0.0
    perto, saida = [], []
    for v in n.vazios:
        (xi, xs), (yi, ys) = extensoes_do_vazio(n.forma, v.medida_x, v.medida_y)
        hx, hy = (xi + xs) / 4.0, (yi + ys) / 4.0
        cx, cy = v.centro
        d = abs((cx - origem[0]) * u[1] - (cy - origem[1]) * u[0])
        if d > hx + hy + folga:                                                   # longe da linha do corte
            continue
        if folga:
            perto.append((cx * ca + cy * sa, -cx * sa + cy * ca, hx, hy))
        if d <= hx + hy:
            saida.append([(cx + a * ca - b * sa, cy + a * sa + b * ca) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy),
                                                                                    (-hx, hy))])
    if folga:
        ao_longo = 0 if abs(-u[1] * ca + u[0] * sa) >= abs(u[1] * sa + u[0] * ca) else 1     # o eixo da fôrma do cabo
        saida += [[(x * ca - y * sa, x * sa + y * ca) for x, y in r]
                  for r in _nervuras_transversais(perto, ao_longo, n.forma)]
    return saida


def _nervuras_transversais(vazios, k: int, forma) -> list[list[tuple[float, float]]]:
    """D-2664: os retângulos (eixos da fôrma) entre vazios vizinhos da mesma fileira ao longo do eixo `k` da fôrma (0 = x,
    1 = y), o mais perto da direção do cabo. `vazios`: (x, y, meia largura em x, em y).

    A nervura que cruza o cabo não faz seção cheia: ela tem só ~15 cm, e o TQS calcula a RPU com a seção T das nervuras
    paralelas ao cabo até a faixa maciça de verdade (vetores 38 a 40 do RPU-<nnnn>.DAT da OBRA-7: no vão da RPU 9 do 04-TÉRREO, 5
    nervuras de 15 cm e CG a 14,3 cm em todos os pontos). Antes, a estação que caía nela virava maciça: o CG descia
    3,8 cm, o P·e do hiperestático oscilava de 8,4 para 5,7 tf·m a cada 62 cm e o Mcab e as tensões pulavam junto.
    Só o espaço de uma nervura da fôrma (até 25 % mais largo): a faixa maciça entre vazios continua maciça."""
    from estructo.modelo.formas_nervura import extensoes_do_vazio
    (xi, xs), (yi, ys) = extensoes_do_vazio(forma)
    # a nervura que corre perpendicular a `k`: o intereixo medido ao longo de `k` menos a largura média do vazio
    intereixo = forma.intereixo_y if k == 0 else forma.intereixo_x
    maior = 1.25 * (intereixo - ((xi + xs) if k == 0 else (yi + ys)) / 2.0)
    o, saida, fileiras = 1 - k, [], []
    for v in sorted(vazios, key=lambda q: q[o]):
        if fileiras and v[o] - fileiras[-1][-1][o] <= 0.05:
            fileiras[-1].append(v)
        else:
            fileiras.append([v])
    for f in fileiras:
        f.sort(key=lambda q: q[k])
        for a, b in zip(f, f[1:]):
            t0, t1 = a[k] + a[2 + k], b[k] - b[2 + k]
            w0, w1 = max(a[o] - a[2 + o], b[o] - b[2 + o]), min(a[o] + a[2 + o], b[o] + b[2 + o])
            if 1e-9 < t1 - t0 <= maior and w1 - w0 > 1e-9:
                # sobe um fio sobre os vazios para o corte na borda não achar um vão de concreto
                t0, t1 = t0 - 1e-6, t1 + 1e-6
                r = [(t0, w0), (t1, w0), (t1, w1), (t0, w1)]
                saida.append(r if k == 0 else [(q[1], q[0]) for q in r])
    return saida


SOBREPOSICAO_MINIMA = 1e-3
"""m: a laje do corte só entra na seção da RPU se o concreto dela cruza ao menos isso a altura da laje da RPU (D-1519)."""


def _faixa_da_laje(la) -> tuple[float, float]:
    """(fundo, topo) do concreto da laje, m, cota do pavimento (topo = −rebaixo)."""
    topo = -float(la.rebaixo)
    return topo - float(la.espessura), topo


_LAJE_DA_RPU: dict = {}


def laje_da_rpu(pavimento, rpu):
    """A laje protendida da RPU (VI.10d5f, D-1519): a de maior área em planta dentro da faixa da RPU; None se a faixa
    não pega laje. Guardada pela geometria da faixa e das lajes (a planta e o 3D perguntam ponto a ponto)."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import protensao_lajes as pl
    lajes = [la for la in getattr(pavimento, "lajes", []) or [] if len(la.contorno) >= 3]
    chave = (id(pavimento), getattr(rpu, "id", id(rpu)), tuple(map(tuple, rpu.pontos)), float(rpu.largura),
             rpu.alinhamento, rpu.borda_esquerda, rpu.borda_direita,
             tuple((id(la), tuple(map(tuple, la.contorno))) for la in lajes))
    if chave in _LAJE_DA_RPU:
        return _LAJE_DA_RPU[chave]
    faixa = pl.contorno(rpu)
    melhor, area = None, 0.0
    if len(faixa) >= 3:
        for la in lajes:
            a = pg.area_comum(faixa, la.contorno)
            if a > area + 1e-12:
                melhor, area = la, a
    if len(_LAJE_DA_RPU) > 4096:
        _LAJE_DA_RPU.clear()
    _LAJE_DA_RPU[chave] = melhor
    return melhor


def na_altura_da_laje(la, referencia) -> bool:
    """O concreto da laje `la` cruza a altura da laje `referencia` (ao menos `SOBREPOSICAO_MINIMA`): é a mesma peça
    à flexão e o cabo passa por ela. Piscina, rebaixo ou degrau maior que a espessura: não (D-1519)."""
    if referencia is None or la is referencia:
        return True
    (a0, a1), (b0, b1) = _faixa_da_laje(la), _faixa_da_laje(referencia)
    return min(a1, b1) - max(a0, b0) >= SOBREPOSICAO_MINIMA - 1e-12


def _so_a_laje_da_rpu(cortes, referencia=None, avisos: list | None = None) -> list[Secao | None]:
    """VI.10d5f (D-1519): a seção da RPU é a da laje protendida dela. `cortes` = [(retângulos, capas, lajes)] por
    estação; `referencia` = a laje da RPU (`laje_da_rpu`; sem ela, a de maior largura no corte somada ao longo da RPU).
    Laje cujo concreto não cruza a altura dela (piscina, rebaixo ou degrau maior que a espessura) sai da seção: não é a
    mesma peça à flexão e o cabo não passa por ela (no TQS a seção dessas estações é a da laje da RPU, OBRA-4).
    Estação que fica vazia toma a vizinha, como a estação sem laje."""
    if referencia is None:
        area: dict[int, float] = {}
        por_id: dict[int, object] = {}
        for ret, _capas, lajes in cortes:
            for (b, _t, _h), la in zip(ret, lajes):
                area[id(la)] = area.get(id(la), 0.0) + b
                por_id[id(la)] = la
        referencia = por_id[max(area, key=area.get)] if area else None
    fora: dict[int, object] = {id(la): la for _r, _c, lajes in cortes for la in lajes
                               if not na_altura_da_laje(la, referencia)}
    if fora and avisos is not None:
        nomes = sorted({str(getattr(la, "nome", "") or "?") for la in fora.values()})
        avisos.append("Laje fora da altura da laje da RPU (rebaixo maior que a espessura) não entra na seção nem no "
                      "perfil do cabo: " + ", ".join(nomes))
    saida: list[Secao | None] = []
    for ret, capas, lajes in cortes:
        novos, novas_capas = [], []
        for i, (r, la) in enumerate(zip(ret, lajes)):
            if id(la) in fora:
                continue
            if i in capas:
                novas_capas.append(len(novos))
            novos.append(r)
        saida.append(Secao(novos, tuple(novas_capas)) if novos else None)
    return saida


def secoes_da_rpu(pavimento, rpu, env, avisos: list | None = None) -> list[Secao]:
    """A seção de cada estação da envoltória (o corte com o mesmo ângulo de projeção da extração dos esforços), só
    com a laje protendida da RPU e as que cruzam a altura dela (`_so_a_laje_da_rpu`, D-1519; o que ficou de fora vai
    para `avisos`); estação sem laje no corte toma a seção vizinha (ou a retangular da maior espessura do
    pavimento)."""
    import math as _m
    from estructo.lajes import esforcos_rpu as er
    regioes = er.regioes_da_rpu(pavimento, rpu)
    cortes = []
    for p, t in zip(env.pontos, env.tangentes):
        partes, capas, lajes = [], [], []
        for reg in regioes:
            g = _m.radians(reg[2])
            normal = (t[0] * _m.cos(g) - t[1] * _m.sin(g), t[0] * _m.sin(g) + t[1] * _m.cos(g))
            sc = secao_no_corte(pavimento, p, normal, [reg], lajes)
            if sc is not None:
                capas.extend(len(partes) + i for i in sc.capas)
                partes.extend(sc.retangulos)
        cortes.append((partes, capas, lajes))
    saida = _so_a_laje_da_rpu(cortes, laje_da_rpu(pavimento, rpu), avisos)
    ok = [sc for sc in saida if sc is not None]
    if not ok:
        h = max((float(la.espessura) for la in getattr(pavimento, "lajes", []) or []), default=0.20)
        return [secao_retangular(h, float(rpu.largura))] * len(saida)
    # trecho sem laje no corte (viga ou pilar entre duas lajes): toma a seção da laje vizinha MAIS FINA, a da face
    # crítica quando a altura varia no apoio (conservador para tensões e núcleo central; pedido do Eng. Rodrigo,
    # 06/12/2026: tratamento correto dos esforços nas variações de altura); nas pontas, a vizinha que houver
    i = 0
    n = len(saida)
    while i < n:
        if saida[i] is not None:
            i += 1
            continue
        j = i
        while j < n and saida[j] is None:
            j += 1
        vizinhas = [sc for sc in ((saida[i - 1] if i > 0 else None), (saida[j] if j < n else None)) if sc is not None]
        escolhida = min(vizinhas, key=lambda sc: (sc.altura, sc.area)) if vizinhas else ok[0]
        for k in range(i, j):
            saida[k] = escolhida
        i = j
    return saida


def criterios_de_momento(finalidade: str, c: dict) -> tuple[str, str]:
    """(positivo, negativo) dos momentos de projeto da combinação: os critérios «momento positivo/negativo» (padrão do
    TQS: positivo máximo e negativo médio) e, no ato da protensão, os EXTREMOS na largura nos dois sinais (LP.4c: o
    EAGLPRO verifica a ATOPRO com o Mf mínimo de −30,29 no pilar, não com o médio). Com o positivo médio o TQS lê a
    média também no ato, nos dois sinais (D-2668)."""
    if (finalidade or "").lower() == FINALIDADE_ATO:
        return ("Médio", "Médio") if c.get("momento_positivo") == "Médio" else ("Máximo", "Máximo")
    return c.get("momento_positivo", "Máximo"), c.get("momento_negativo", "Médio")


def momentos_de_projeto(medio: list[float], pico_max: list[float], pico_min: list[float],
                        positivo: str = "Máximo", negativo: str = "Médio") -> list[float]:
    """Momento de projeto por metro em cada estação, como os critérios «Esforços › Momentos fletores» das lajes
    protendidas do TQS (padrão: positivo MÁXIMO no corte, negativo MÉDIO na largura; Eng. Rodrigo, 06/12/2026):
    onde o médio é positivo vale o pico máximo do corte (ou o médio), onde é negativo, o médio (ou o pico mínimo)."""
    saida = []
    for m, mx, mn in zip(medio, pico_max, pico_min):
        if m >= 0.0:
            saida.append(max(mx, m) if positivo == "Máximo" else m)
        else:
            saida.append(min(mn, m) if negativo == "Máximo" else m)
    return saida


def da_envoltoria(rpu, pavimento, env_qp, env_todas=None, inflexao: float = INFLEXAO, positivo: str = "Máximo",
                  negativo: str = "Médio", espacamento_max_h: float = ESPACAMENTO_MAX_H,
                  espacamento_min: float = ESPACAMENTO_MIN, detalhamento=None,
                  apoios: list[float] | None = None, p_cordoalha: float = P0_CORDOALHA_KN,
                  perdas: tuple[float, float, float, float] | None = None) -> ElevacaoRpu:
    """Atalho: a elevação pelas envoltórias de `lajes.esforcos_rpu` com a seção de cada estação cortada na largura da
    RPU/RTE. O número de cabos usa os momentos de projeto da QP (`momentos_de_projeto`: positivo pelo pico máximo do
    corte e negativo pela média na largura, como o padrão do TQS)."""
    todas = env_todas or env_qp
    avisos_secao: list[str] = []
    secoes = secoes_da_rpu(pavimento, rpu, todas, avisos_secao)
    if getattr(rpu, "alturas", None):             # LP.3c2: «Altura da laje na RPU» por faixa
        from estructo.lajes import diagramas_rpu as dr
        secoes = dr.aplicar_alturas(secoes, todas.s, rpu.alturas, float(rpu.largura), todas.s[0])
    mmax = momentos_de_projeto(env_qp.por_metro_max(), env_qp.pico_por_metro_max(), env_qp.pico_por_metro_min(),
                               positivo, negativo)
    mmin = momentos_de_projeto(env_qp.por_metro_min(), env_qp.pico_por_metro_max(), env_qp.pico_por_metro_min(),
                               positivo, negativo)
    ev = elevacao(rpu, secoes, env_qp.s, mmax, mmin, todas.por_metro_max(), todas.por_metro_min(), inflexao,
                  espacamento_max_h, espacamento_min, detalhamento, apoios, p_cordoalha, perdas)
    ev.avisos.extend(avisos_secao)
    return ev


def apoios_na_rpu(edificio, pavimento, rpu) -> list[tuple[float, float, str, str]]:
    """Vigas e pilares do pavimento atravessados pelo eixo da faixa da RPU: (s0, s1, nome, tipo) com o trecho do eixo
    (m, a partir do início) dentro da planta de cada um, para o desenho dos apoios na elevação (como os apoios da
    elevação de armadura de vigas, pedido do Eng. Rodrigo de 06/12/2026)."""
    from estructo.modelo import protensao_lajes as pl
    esq, dir_ = pl.deslocamentos_laterais(rpu)
    return apoios_na_linha(edificio, pavimento, pl.polilinha_deslocada(rpu.pontos, (esq + dir_) / 2.0))


def apoios_na_linha(edificio, pavimento, eixo) -> list[tuple[float, float, str, str]]:
    """Vigas e pilares do pavimento atravessados pela polilinha `eixo` (m): (s0, s1, nome, tipo), s a partir do início;
    pilar dentro de viga fica só o pilar. Serve à elevação da RPU e à elevação dos cabos na prancha (LP.6b)."""
    from estructo import planta
    from estructo.lajes import esforcos_rpu as er
    figs = [f for f in planta.figuras_da_planta(edificio, pavimento.id)
            if f.camada == "ativo" and f.tipo in ("Viga", "Pilar")]
    saida = []
    s0 = 0.0
    for a, b in zip(eixo, eixo[1:]):
        L = math.dist(a, b)
        if L < 1e-12:
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        for f in figs:
            ivs = []
            for c in f.contornos:
                if len(c) >= 3:
                    ivs += [(max(t0, 0.0), min(t1, L)) for t0, t1 in er._intervalos_no_poligono(a, u, list(c))
                            if min(t1, L) - max(t0, 0.0) > 1e-6]
            for t0, t1 in _uniao(ivs):
                saida.append((s0 + t0, s0 + t1, f.titulo or f.nome, f.tipo))
        s0 += L
    # pilar dentro de viga: fica o pilar (o apoio que se vê na elevação), como na elevação de vigas
    pilares = [x for x in saida if x[3] == "Pilar"]
    saida = [x for x in saida if x[3] == "Pilar" or not any(p[0] < x[1] - 1e-6 and x[0] < p[1] - 1e-6 and
                                                              p[1] - p[0] >= 0.5 * (x[1] - x[0]) for p in pilares)]
    return sorted(saida)


# --- perdas (modo Perdas) -------------------------------------------------------------------------
# Padrões do painel de perdas do EAGLPRO (captura 10, RPU 5 do EST-LAJE-PROT): coeficiente de atrito 0,08, perda por
# metro 0,004, acomodação 10 mm, cordoalha engraxada. HIPÓTESE D-1155 (a conferir nos critérios do EAGLPRO).
MU_ENGRAXADA = 0.08            # μ (1/rad)
K_ENGRAXADA = 0.0035           # k (1/m), «perda /m» (0,004 no painel; 0,0035 no PRJ-0000.INL e no Perdas-000n.LST)
ACOMODACAO_MM = 10.0           # δ (mm), acomodação da ancoragem
EP_MPA = 210_000.0             # Ep das cordoalhas, padrão do TQS (2,1E7 tf/m² no PRJ-0000.INL; 8.4.4)


@dataclass
class PerdasRpu:
    """Força de protensão ao longo da RPU (kN, na largura da RPU, todos os cabos): na saída do macaco depois do atrito,
    em t = 0 (com a acomodação) e em t = ∞ (com as diferidas estimadas), e o alongamento (mm) e o alcance da
    acomodação (m) de cada ponta ativa."""
    s: list[float]
    p_atrito: list[float]
    p_t0: list[float]
    p_inf: list[float]
    alongamentos: list[float]
    alcances: list[float]
    mu: float
    k: float
    acomodacao: float

    p_i: float = 0.0               # kN, força do macaco na largura da RPU (todos os cabos)

    @property
    def perda_imediata(self) -> float:
        """Fração média perdida até t = 0 em relação à força do macaco."""
        return 1.0 - (sum(self.p_t0) / len(self.p_t0)) / self.p_i


def perdas_da_rpu(ev: ElevacaoRpu, rpu, mu: float = MU_ENGRAXADA, k: float = K_ENGRAXADA,
                  acomodacao_mm: float = ACOMODACAO_MM, ep: float = EP_MPA) -> PerdasRpu:
    """Perdas ao longo do cabo da RPU (motor do VigaCalc, `protensao.vigacalc.protensao_calculo`, por `forca_imediata`):
    atrito (9.6.3.3.2.2) e acomodação da ancoragem (9.6.3.3.2.3); diferidas = a perda estimada da RPU sobre a força
    de t = 0, ponto a ponto: P∞(x) = P0(x)·(1 − perda), como a listagem de perdas do TQS (Perdas-000n.LST do
    EST-LAJE-PROT, D-1271; antes a perda estimada era tratada como total, D-1155); alongamento na ponta ativa =
    ∫P_atrito dx / (Ep·Ap)."""
    import numpy as np
    s = np.array(ev.estacoes, dtype=float)
    z = np.array([ev.cabo.z(x * 100.0) for x in s])
    pa, pe, alongamentos, alcances = forca_imediata(s, z, ev.p0, rpu.ancoragem, area_por_cabo(rpu), mu, k,
                                                    acomodacao_mm, ep)
    n = ev.n_adotado
    pinf = pe * (1.0 - float(rpu.perda_estimada))
    return PerdasRpu(list(s), list(n * pa), list(n * pe), list(n * pinf), alongamentos, alcances, mu, k,
                     acomodacao_mm, p_i=n * ev.p0)


def forca_no_ato(ev: ElevacaoRpu, rpu, c: dict | None = None) -> float:
    """Força de protensão por metro no ato (kN/m, sem γp): P0 = P∞/(1 − perda estimada da RPU), o «Pt=0» do painel
    do EAGLPRO; com a D-1271 é a MAIOR força depois do atrito e da acomodação (13,98 tf com o macaco a 15 tf por
    cordoalha na RPU 3 do EST-LAJE-PROT), já que P∞ = (1 − perda) × essa força. Histórico:
    ATOPRO do EAGLPRO. LP.4c (confronto da LP.4b no EST-LAJE-PROT): o TQS mostra Pt=0 = 13,98 tf com Pinf = 11,88 tf
    por cordoalha e perda de 15 %, 11,88/0,85 = 13,98; a força sem perda nenhuma, não a de depois do atrito e da
    acomodação (que era a hipótese da D-1230, revista na D-1231). `c` fica pela assinatura (os critérios de perdas não
    entram mais)."""
    perda = float(getattr(rpu, "perda_estimada", 0.0) or 0.0)
    return ev.p_por_metro / (1.0 - perda) if perda < 1.0 else ev.p_por_metro


# --- modo Armaduras (LP.3b2): passiva no ELU e mínima --------------------------------------------------------------
# Como o modo Armaduras do EAGLPRO (captura 08 do levantamento): As passiva por metro nas fibras superior e inferior ao
# longo da RPU, na envoltória das combinações de ELU; o painel traz fck, fctk,inf, γ do hiperestático, os cobrimentos
# da passiva («c Pass.»), feixes, cordoalhas por feixe e Pinf.
COBRIMENTO_PASSIVA_CM = 3.5    # cm, da face ao centro da passiva («c Pass. Sup./Inf.» do painel do EAGLPRO)
BITOLA_PASSIVA_MM = 10.0       # mm, bitola da passiva no wk (critério «Armadura passiva › bitola» do TQS)
FYK_PASSIVA = 500.0            # MPa, CA-50
GAMA_S = 1.15                  # 12.4.1
FATOR_LARGURA_DECRESCENTE = 0.9   # 17.2.2: tensão do bloco reduzida quando a largura diminui para a borda
                                  # comprimida (nervuras no negativo); 0,9 é HIPÓTESE conservadora (D-1156)
AS_MIN_NEGATIVA = 0.67         # Tabela 19.1, ativa não aderente: armaduras negativas, ρs ≥ ρmín − 0,5ρp ≥ 0,67ρmín
AS_MIN_POSITIVA = 0.50         # Tabela 19.1, ativa não aderente: positivas de lajes em duas direções, ≥ 0,5ρmín


def _faixas(sc: Secao, largura: float, topo_ref: float, de_cima: bool, u0: float, u1: float):
    """Pedaços dos retângulos da seção (por metro de largura) entre as profundidades u0 e u1 (m) medidas da fibra de
    referência (de cima para baixo a partir de topo_ref, ou de baixo para cima a partir dela): (b, ua, ub)."""
    saida = []
    for b, t, h in sc.retangulos:
        if de_cima:
            ra, rb = topo_ref - t, topo_ref - (t - h)
        else:
            ra, rb = (t - h) - topo_ref, t - topo_ref
        a, c = max(ra, u0), min(rb, u1)
        if c > a + 1e-12:
            saida.append((b / largura, a, c))
    return saida


def _bloco(sc: Secao, largura: float, positivo: bool, x: float, conc) -> tuple[float, float]:
    """(Rc kN/m, profundidade da resultante m) do bloco retangular de altura λx a partir da fibra comprimida
    (17.2.2: σc = αc·ηc·fcd), somando os retângulos da seção por metro; largura que diminui para a borda comprimida
    leva o fator de 17.2.2 (FATOR_LARGURA_DECRESCENTE)."""
    ref = sc.topo if positivo else sc.fundo
    y = conc.lam * x
    pedacos = _faixas(sc, largura, ref, positivo, 0.0, y)
    if not pedacos:
        return 0.0, 0.0
    sigma = conc.sigma_cd * 1e4                                          # kN/m²
    b_borda = sum(b for b, a, _c in pedacos if a < 1e-9)
    b_max = max(sum(b for b, a, c in pedacos if a <= u + 1e-9 and c >= u - 1e-9)
                for u in {p[1] for p in pedacos} | {p[2] for p in pedacos})
    if b_borda < b_max - 1e-9:
        sigma *= FATOR_LARGURA_DECRESCENTE
    area = sum(b * (c - a) for b, a, c in pedacos)
    z = sum(b * (c - a) * (a + c) / 2.0 for b, a, c in pedacos) / area
    return sigma * area, z


def delta_sigma_p(fck: float, rho_p: float, vao_sobre_dp: float) -> float:
    """Acréscimo de tensão Δσp (MPa) da armadura ativa não aderente no ELU (NBR 6118:2023, 17.2.2):
    L/dp ≤ 35: 70 + fck/(100·ρp) ≤ 420; L/dp > 35: 70 + fck/(300·ρp) ≤ 210."""
    if rho_p <= 0.0:
        return 0.0
    if vao_sobre_dp <= 35.0:
        return min(70.0 + fck / (100.0 * rho_p), 420.0)
    return min(70.0 + fck / (300.0 * rho_p), 210.0)


@dataclass
class ArmaduraElu:
    as_: float          # cm²/m na face tracionada (inf. no positivo, sup. no negativo); math.inf se não equilibra
    x_d: float          # x/d da linha neutra
    ductil: bool        # x/d ≤ limite de 14.6.4.3


def armadura_elu(sc: Secao, largura: float, md: float, y_cabo: float, np_: float, fck: float,
                 c_passiva: float = COBRIMENTO_PASSIVA_CM / 100.0, fyk: float = FYK_PASSIVA) -> ArmaduraElu:
    """Passiva por metro (cm²/m) na face tracionada pelo Md (kN·m/m, + traciona embaixo), com a ativa não aderente como
    força Np (kN/m) na cota y_cabo (m) — o mesmo equilíbrio do VigaCalc (`protensao_calculo._elu`, 17.2.2):
    momentos em torno da passiva, Md = Rc·(d − zc) − Np·(d − dp), e As = (Rc − Np)/fyd. Se a ativa sozinha dá
    Np·(dp − zc) ≥ Md, não há passiva de cálculo. d e dp medidos da fibra comprimida; c_passiva (m) da face ao centro."""
    from estructo.vigas import flexao as fx
    if abs(md) < 1e-9:
        return ArmaduraElu(0.0, 0.0, True)
    positivo = md > 0.0
    conc = fx.concreto(fck)
    fyd = fyk / GAMA_S * 1000.0                                          # kN/m²
    h = sc.altura
    d = h - c_passiva
    dp = (sc.topo - y_cabo) if positivo else (y_cabo - sc.fundo)
    m = abs(md)
    x_max = h / conc.lam

    def rc(x):
        return _bloco(sc, largura, positivo, x, conc)

    lo, hi = 1e-9, x_max                                                 # Rc(x) = Np: só a ativa
    for _ in range(60):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if rc(mid)[0] < np_ else (lo, mid)
    r0, z0 = rc(hi)
    if np_ > 0.0 and r0 >= np_ - 1e-6 and np_ * (dp - z0) >= m:
        return ArmaduraElu(0.0, hi / d, hi / d <= conc.xd_lim + 1e-9)

    def f(x):
        r, z = rc(x)
        return r * (d - z) - np_ * (d - dp) - m

    if f(x_max) < 0.0:
        return ArmaduraElu(math.inf, x_max / d, False)
    lo, hi = 1e-9, x_max
    for _ in range(60):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if f(mid) < 0.0 else (lo, mid)
    r, _z = rc(hi)
    as_ = max(0.0, (r - np_) / fyd) * 1e4                                # cm²/m
    return ArmaduraElu(as_, hi / d, hi / d <= conc.xd_lim + 1e-9)


def as_minima(sc: Secao, largura: float, fck: float, ap_por_metro: float, negativa: bool) -> float:
    """Passiva mínima por metro (cm²/m) da laje com ativa não aderente (NBR 6118:2023, Tabela 19.1):
    negativas ρs ≥ ρmín − 0,5·ρp ≥ 0,67·ρmín; positivas (lajes em duas direções) ρs ≥ ρmín − 0,5·ρp ≥ 0,5·ρmín;
    ρmín da Tabela 17.3 (17.3.5.2.1), ρ sobre a área bruta por metro; ap_por_metro em cm²/m."""
    from estructo.vigas import parametros as pm
    area = sc.area / largura * 1e4                                       # cm²/m
    rho_min = pm.rho_min_tabela(fck)
    rho_p = ap_por_metro / area
    fator = AS_MIN_NEGATIVA if negativa else AS_MIN_POSITIVA
    return max(rho_min - 0.5 * rho_p, fator * rho_min) * area


@dataclass
class ArmadurasRpu:
    """As passiva por metro (cm²/m) ao longo da RPU: de cálculo no ELU (sup. e inf.), mínimas e o Δσp usado."""
    s: list[float]
    as_sup: list[float]
    as_inf: list[float]
    as_min_sup: list[float]
    as_min_inf: list[float]
    ducteis: list[bool]
    delta_sigma_p: float          # MPa, o menor dos dois sinais
    sigma_pd: float               # MPa, min(σp∞ + Δσp, fpyd), idem
    ap_por_metro: float           # cm²/m

    def adotada_sup(self, i: int) -> float:
        return max(self.as_sup[i], self.as_min_sup[i]) if self.as_sup[i] > 0.0 else self.as_min_sup[i]

    def adotada_inf(self, i: int) -> float:
        return max(self.as_inf[i], self.as_min_inf[i]) if self.as_inf[i] > 0.0 else self.as_min_inf[i]


def vao_maximo(ev: ElevacaoRpu) -> float:
    """Maior vão (m) entre os centros dos apoios sob a RPU; sem dois apoios, o comprimento da RPU."""
    centros = sorted((a + b) / 2.0 for a, b, _n, _t in ev.apoios)
    if len(centros) < 2:
        return ev.comprimento
    return max(b - a for a, b in zip(centros, centros[1:]))


MD_NULO = 0.1             # kN·m/m: na ponta da faixa o momento é só arredondamento (0,1 pediria 0,02 cm²/m)


def armaduras_da_rpu(ev: ElevacaoRpu, rpu, md_max: list[float], md_min: list[float], fck: float,
                     c_sup: float = COBRIMENTO_PASSIVA_CM, c_inf: float = COBRIMENTO_PASSIVA_CM,
                     fyk: float = FYK_PASSIVA) -> ArmadurasRpu:
    """Passiva ao longo da RPU pela envoltória de ELU por metro (md_max, md_min em kN·m/m nas estações de ev; c_sup e
    c_inf em cm). A ativa entra com σpd = min(σp∞ + Δσp, fpyd) (17.2.2), σp∞ = Pinf/Ap, fpyd = 0,9·fptk/γs, uma por sinal:
    ρp = Ap/(bc·dp) com a maior dp do sinal e bc a largura da face comprimida aí (D-3102), e L o maior vão. Sobre a laje em balanço com
    menos de 19 cm os momentos levam o γn da estação (`ev.gama_n`, 13.2.4.1, D-4173)."""
    area_cm2, fptk = cordoalha_da_bitola(rpu.bitola)
    ap_cabo = rpu.cordoalhas_por_cabo * area_cm2                         # cm²
    ap_m = ev.n_adotado * ap_cabo / ev.largura                           # cm²/m
    sigma_pinf = ev.pinf / ap_cabo * 10.0                                # MPa
    fpyd = 0.9 * fptk / GAMA_S
    zs = [ev.cabo.z(x * 100.0) / 100.0 + ev.referencia for x in ev.estacoes]
    vao = vao_maximo(ev)

    def acrescimo(positivo: bool) -> float:
        do_sinal = [(sc, z) for sc, z, mx, mn in zip(ev.secoes, zs, md_max, md_min) if (mx > 0 if positivo else mn < 0)]
        dp, bc = max(((sc.topo - z if positivo else z - sc.fundo, sc.largura_na_face(positivo)) for sc, z in do_sinal or zip(ev.secoes, zs)),
                     key=lambda q: q[0])
        return delta_sigma_p(fck, ap_m * ev.largura / 1e4 / (bc * dp), vao / dp)

    dsp = {q: acrescimo(q) for q in (True, False)}
    sigma = {q: min(sigma_pinf + v, fpyd) for q, v in dsp.items()}
    np_ = {q: ap_m * v / 10.0 for q, v in sigma.items()}                 # kN/m
    saida = ArmadurasRpu(list(ev.estacoes), [], [], [], [], [], min(dsp.values()), min(sigma.values()), ap_m)
    for sc, z, mx, mn, gn in zip(ev.secoes, zs, md_max, md_min, getattr(ev, "gama_n", None) or [1.0] * len(zs)):
        mx, mn = gn * mx, gn * mn
        inf = armadura_elu(sc, ev.largura, mx, z, np_[True], fck, c_inf / 100.0, fyk) if mx > MD_NULO else ArmaduraElu(0, 0, True)
        sup = armadura_elu(sc, ev.largura, mn, z, np_[False], fck, c_sup / 100.0, fyk) if mn < -MD_NULO else ArmaduraElu(0, 0, True)
        saida.as_inf.append(inf.as_)
        saida.as_sup.append(sup.as_)
        saida.ducteis.append(inf.ductil and sup.ductil)
        saida.as_min_inf.append(as_minima(sc, ev.largura, fck, ap_m, negativa=False))
        saida.as_min_sup.append(as_minima(sc, ev.largura, fck, ap_m, negativa=True))
    return saida


# --- modo Fissuração (LP.3b2): wk na combinação frequente ----------------------------------------------------------
def estadio_ii(sc: Secao, largura: float, as_cm2: float, c_passiva: float, n: float, m: float,
               alfa_e: float = vpro.ALFA_E_II) -> tuple[float, float]:
    """(x m, σs MPa) da seção por metro fissurada (estádio II: concreto linear sem tração, aço αe·σc), com a passiva
    as_cm2 (cm²/m) a c_passiva (m) da face tracionada, a força normal n (kN/m, compressão +) no CG e o momento m
    (kN·m/m em torno do CG, + traciona embaixo). Generaliza `vpro.sigma_s_estadio_ii` para os retângulos da seção
    (capa e nervuras). Sem fissurar (linha neutra fora da seção) devolve σs = 0."""
    if as_cm2 <= 0.0 or abs(m) < 1e-12:
        return sc.altura, 0.0
    positivo = m > 0.0
    ref = sc.topo if positivo else sc.fundo
    h = sc.altura
    d = h - c_passiva
    ucg = (ref - sc.cg) if positivo else (sc.cg - ref)
    a_s = as_cm2 / 1e4
    mm = abs(m)

    def partes(x):
        c = mc = 0.0
        for b, ua, ub in _faixas(sc, largura, ref, positivo, 0.0, x):
            # ∫ b·(x − u)/x du e ∫ b·(x − u)·(ucg − u)/x du em [ua, ub]
            c += b / x * (x * (ub - ua) - (ub ** 2 - ua ** 2) / 2.0)
            mc += b / x * (x * ucg * (ub - ua) - (x + ucg) * (ub ** 2 - ua ** 2) / 2.0 + (ub ** 3 - ua ** 3) / 3.0)
        t = alfa_e * a_s * (d - x) / x
        return c, mc, t, t * (d - ucg)

    def residuo(x):
        c, mc, t, mt_ = partes(x)
        return mm * (c - t) - n * (mc + mt_)

    lo, hi = 1e-6, d - 1e-6
    if residuo(hi) < 0.0:
        return h, 0.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if residuo(mid) < 0.0 else (lo, mid)
    x = 0.5 * (lo + hi)
    _c, mc, t, mt_ = partes(x)
    sigma_c = mm / (mc + mt_)                                            # kN/m²
    return x, alfa_e * sigma_c * (d - x) / x / 1000.0


@dataclass
class FissuracaoRpu:
    s: list[float]
    wk_sup: list[float]          # mm
    wk_inf: list[float]
    sigma_s_sup: list[float]     # MPa
    sigma_s_inf: list[float]
    lim: float                   # mm


def fissuracao_da_rpu(ev: ElevacaoRpu, momentos: list[float], arm: ArmadurasRpu, fck: float, lim_tracao: float,
                      wk_lim: float = 0.20, eta1: float = 1.5, phi_mm: float = BITOLA_PASSIVA_MM,
                      c_sup: float = COBRIMENTO_PASSIVA_CM, c_inf: float = COBRIMENTO_PASSIVA_CM) -> FissuracaoRpu:
    """wk (mm) nas fibras ao longo da RPU (NBR 6118:2023, 17.3.3.2, `vpro.wk_nbr`) com os momentos de projeto da
    combinação frequente (kN·m/m): onde a tensão da fibra (`ElevacaoRpu.tensoes`, com Pinf) passa do limite de tração
    lim_tracao (MPa, α·fctk,inf da frequente), a seção fissura e σs sai do estádio II com Pinf no CG e o momento total
    M + Pinf·e, com a passiva adotada da face (ELU ou mínima). η1 = critério «ηb» das lajes protendidas do TQS (1,5;
    a NBR dá 2,25 para CA-50: 1,5 é conservador). Área de envolvimento: 7,5φ em volta da barra, até meia altura."""
    fctm = mt.resistencia_tracao_media(fck, mt.NORMA_PADRAO)
    p = ev.p_por_metro
    sai = FissuracaoRpu(list(ev.estacoes), [], [], [], [], wk_lim)
    for i, (s, m) in enumerate(zip(ev.estacoes, momentos)):
        sc = ev.secao_em(s)
        sig_sup, sig_inf = ev.tensoes(s, m)
        mt_ = m + p * ev.excentricidade(s)
        for face, sig, c, as_, sinal in (("inf", sig_inf, c_inf, arm.adotada_inf(i), 1.0),
                                         ("sup", sig_sup, c_sup, arm.adotada_sup(i), -1.0)):
            w = ss = 0.0
            if sig > lim_tracao + 1e-9 and sinal * mt_ > 0.0:
                _x, ss = estadio_ii(sc, ev.largura, as_, c / 100.0, p, mt_)
                acr = 100.0 * min(c + 7.5 * phi_mm / 10.0, sc.altura * 50.0)     # cm²/m
                w = vpro.wk_nbr(ss, phi_mm, fctm, as_ / acr, eta1=eta1)
            getattr(sai, f"wk_{face}").append(w)
            getattr(sai, f"sigma_s_{face}").append(ss)
    return sai
