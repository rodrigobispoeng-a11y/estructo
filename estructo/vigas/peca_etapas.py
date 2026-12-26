"""As etapas da viga pré-moldada e a ligação dela com a capa (PRE.11a, D-2925 e D-2926). Sem Qt.

A peça trabalha sozinha até a capa endurecer: no saque e no içamento, suspensa pelas alças; na montagem, biapoiada com o peso próprio, o
da laje e o da capa ainda fresca. Depois resiste junto com a capa. No ELU, a peça composta leva a carga toda (NBR 9062:2017, 6.3.2); em
serviço, a tensão no aço é a soma da que ficou da montagem com a das cargas que vieram depois.

Ligação com a capa (6.3.3): τsd = Fmd/(av·b) ≤ βs·fyd·ρ + βc·fctd, menor que 0,25·fcd, com ρ = As/(b·s) dos estribos que atravessam a
junta, rugosa (6.3.4), e o concreto mais fraco dos dois. A junta só fica sem armadura contada nas condições do 6.3.5 (D-3347).
Unidades: m, kN e MPa.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo.concreto import ancoragem as anc

SAQUE, ICAMENTO, MONTAGEM = "saque e transporte", "içamento", "montagem"
RHO_SEM, RHO_CHEIO = 0.002, 0.005                    # 6.3.3: os limites da tabela de βs e βc
BETA_S, BETA_C = (0.0, 0.9), (0.3, 0.6)
FYD = 500.0 / 1.15                                  # MPa
MESA_LARGA = 2.0                                    # 6.3.5: a junta larga, em larguras da alma (D-3347)
ESTRIBO_NA_CAPA = 0.02                              # m, o mínimo do estribo acima da junta para ligar as duas partes
L_SOBRE_B, LH_SOBRE_B2 = 50.0, 500.0                # 6.1.6: a viga que dispensa a conta do tombamento lateral


@dataclass(frozen=True)
class Capa:
    """O concreto do local sobre a peça, nas coordenadas da seção dela (`peca_unica.Secao`)."""
    faixas: tuple                   # ((u0, u1, v0, v1), ...) m, de baixo para cima
    fck: float

    @property
    def altura(self) -> float:
        return self.faixas[-1][3] - self.faixas[0][2]

    @property
    def area(self) -> float:
        return sum((u1 - u0) * (v1 - v0) for u0, u1, v0, v1 in self.faixas)

    @property
    def largura(self) -> float:
        """m, a menor largura: limita a alma da seção composta."""
        return min(f[1] - f[0] for f in self.faixas)

    @property
    def mesa(self) -> tuple[float, float]:
        """(largura, espessura) m da faixa do topo."""
        u0, u1, v0, v1 = self.faixas[-1]
        return u1 - u0, v1 - v0

    def contato(self, cima: tuple[float, float]) -> float:
        """m, a largura da junta: onde a capa toca a face de cima da peça."""
        u0, u1, *_ = self.faixas[0]
        return max(0.0, min(u1, cima[1]) - max(u0, cima[0]))


def comprimido_composto(da_peca, h_peca: float, capa: Capa):
    """`comprimido(y)` de `pilares.peca_unica.flexao_simples` para a peça com a capa, da face de cima para baixo."""
    topo = h_peca + capa.altura

    def f(y):
        area = momento = 0.0
        for u0, u1, v0, v1 in capa.faixas:
            alto = v1 - max(v0, topo - y)
            if alto > 0.0:
                area += (u1 - u0) * alto
                momento += (u1 - u0) * alto * (topo - v1 + alto / 2.0)
        if y > capa.altura:
            a, centro = da_peca(y - capa.altura)
            area, momento = area + a, momento + a * (capa.altura + centro)
        return area, momento / area if area > 0.0 else 0.0
    return f


def modulo_inferior(da_peca: tuple[float, float, float], h_peca: float, capa: Capa) -> float:
    """m³, módulo de resistência da face de baixo da seção composta bruta, sem reduzir o concreto do local (D-2923).
    `da_peca`: (área, altura do centro, inércia)."""
    partes = [da_peca] + [((u1 - u0) * (v1 - v0), (v0 + v1) / 2.0, (u1 - u0) * (v1 - v0) ** 3 / 12.0) for u0, u1, v0, v1 in capa.faixas]
    area = sum(p[0] for p in partes)
    v = sum(p[0] * p[1] for p in partes) / area
    return sum(i + a * (c - v) ** 2 for a, c, i in partes) / v


# --- cortante nas fases ------------------------------------------------------------------------------
def cortante_suspensa(q: float, comprimento: float, alca: float, de: float, ate: float) -> float:
    """kN, o maior |V| entre `de` e `ate` (m, da ponta) da peça suspensa por duas alças a `alca` das pontas."""
    def v(x):                                            # fora das alças, q·x; entre elas, q·(L/2 − x); nelas, o maior
        x = min(x, comprimento - x)
        fora, dentro = q * x, q * abs(comprimento / 2.0 - x)
        return max(fora, dentro) if abs(x - alca) < 1e-9 else fora if x < alca else dentro
    return max(v(x) for x in (de, ate, *(a for a in (alca, comprimento - alca) if de <= a <= ate)))


def estribo_do_cortante(vsd: float, bw: float, d: float, fck: float) -> tuple[float, float]:
    """(Asw/s em cm²/m, VRd2 em kN), modelo I (NBR 6118, 17.4.2.2), sem o mínimo. Aceita o concreto novo, abaixo de C20."""
    vrd2 = 0.27 * (1.0 - fck / 250.0) * fck / anc.GAMA_C * 1000.0 * bw * d
    vc = 0.6 * anc.fctd(fck) * 1000.0 * bw * d
    return max(vsd - vc, 0.0) / (0.9 * d * FYD * 1000.0) * 1e4, vrd2


# --- ligação com a capa ------------------------------------------------------------------------------
def betas(rho: float) -> tuple[float, float]:
    """(βs, βc) para ρ = As/(b·s), com a interpolação do 6.3.3."""
    k = min(max((rho - RHO_SEM) / (RHO_CHEIO - RHO_SEM), 0.0), 1.0)
    return tuple(a + (b - a) * k for a, b in (BETA_S, BETA_C))


def tau_resistente(rho: float, fck: float) -> float:
    """MPa, sem o limite de 0,25·fcd."""
    bs, bc = betas(rho)
    return bs * FYD * rho + bc * anc.fctd(fck)


def taxa_necessaria(tau: float, fck: float) -> float:
    """O menor ρ que resiste a `tau` (MPa); zero quando a junta rugosa basta sozinha."""
    if tau <= BETA_C[0] * anc.fctd(fck):
        return 0.0
    if tau > tau_resistente(RHO_CHEIO, fck):
        return (tau - BETA_C[1] * anc.fctd(fck)) / (BETA_S[1] * FYD)
    a, b = RHO_SEM, RHO_CHEIO
    for _ in range(50):
        meio = (a + b) / 2.0
        a, b = (meio, b) if tau_resistente(meio, fck) < tau else (a, meio)
    return b


def estribo_inteiro(vsd: float, util: float) -> float:
    """cm²/m de estribo de pé para o cortante todo, sem a parcela do concreto (NBR 6118:2023, 17.4.2.2, com Vc = 0)."""
    return vsd / (0.9 * util * FYD * 1000.0) * 1e4


@dataclass(frozen=True)
class LigacaoComCapa:
    fmd: float                      # kN, a compressão acima da junta
    av: float                       # m, do momento nulo ao máximo
    b: float                        # m
    tau_sd: float                   # MPa
    limite: float                   # MPa, 0,25·fcd
    taxa: float                     # As/(b·s) necessário
    fck: float

    @property
    def asw(self) -> float:
        """cm²/m de estribo que atravessa a junta."""
        return self.taxa * self.b * 1e4

    @property
    def atende(self) -> bool:
        return self.b > 0.0 and self.tau_sd < self.limite

    @property
    def sem_armadura(self) -> bool:
        """A junta vale sem contar armadura: o estribo da alma tem de resistir ao cortante todo (6.3.5)."""
        return self.taxa == 0.0

    def com_a_minima(self) -> LigacaoComCapa:
        """Fora das condições do 6.3.5: a menor taxa da tabela do 6.3.3 (D-3347)."""
        return replace(self, taxa=max(self.taxa, RHO_SEM))


def ligar(fmd: float, av: float, b: float, fck: float) -> LigacaoComCapa:
    tau = fmd / (av * b) / 1000.0 if av * b > 0.0 else float("inf")
    limite = 0.25 * fck / anc.GAMA_C
    return LigacaoComCapa(fmd, av, b, tau, limite, taxa_necessaria(tau, fck) if tau < limite else 0.0, fck)


def distancia_ao_momento_nulo(xs, ms, comprimento: float) -> tuple[float, float]:
    """(M máximo, av): do ponto do maior momento ao momento nulo mais perto, que na peça biapoiada é o do apoio. Se ele fica além da peça,
    vale a ponta, onde a junta acaba. `xs` medidos da ponta inicial."""
    k = max(range(len(ms)), key=lambda i: ms[i])

    def nulo(indices, fim):
        """O primeiro ponto em que o momento deixa de ser positivo, a partir de `k`."""
        i = k
        for j in indices:
            if ms[j] <= 0.0 < ms[i]:
                return xs[i] + (xs[j] - xs[i]) * ms[i] / (ms[i] - ms[j])
            i = j
        return fim
    antes, depois = nulo(range(k - 1, -1, -1), xs[0]), nulo(range(k + 1, len(ms)), xs[-1])
    return ms[k], min(xs[k] - max(antes, 0.0), min(depois, comprimento) - xs[k])


# --- resultado --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Etapa:
    """Uma verificação da peça sozinha, com os valores de cálculo."""
    nome: str
    fck: float
    msd: tuple[float, float]        # kN·m: (em cima, embaixo)
    mrd: tuple[float, float]
    vsd: float                      # kN, o maior; a biela é conferida trecho a trecho, na largura de cada um


def tombamento(comprimento: float, largura: float, h: float) -> str | None:
    """6.1.6 da NBR 9062: a peça esbelta que pede a conta do tombamento lateral; None quando dispensa. `comprimento` entre alças ou
    apoios e `largura` da região comprimida, em m."""
    a, b = comprimento / largura, comprimento * h / largura ** 2
    if a <= L_SOBRE_B + 1e-9 and b <= LH_SOBRE_B2 + 1e-9:
        return None
    return f"L/bf = {a:.0f} (até {L_SOBRE_B:.0f}) e L·h/bf² = {b:.0f} (até {LH_SOBRE_B2:.0f})"

