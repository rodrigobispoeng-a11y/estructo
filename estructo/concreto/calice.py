"""PRE.14: cálice de fundação (colarinho e fundo) do pilar pré-moldado, em bloco ou em sapata (NBR 9062:2017, 7.7). Sem Qt.

O pilar hx × hy desce `lemb` no cálice, envolvido pelo enchimento. N, V e M são de cálculo, no topo do colarinho; N positivo comprime.
Cada direção é calculada separada, com o lado h do pilar no plano do momento; vale a envoltória das combinações (D-2973).
Unidades: kN e m na entrada e na saída (ADR-0001); φ em mm, tensões em MPa, áreas em cm².

Lisa ou rugosa (7.7.3), pelo equilíbrio do pilar com atrito µ nas faces e no fundo:
  Hsfd = {Md − Nd·[e + µ·(a − µ·h/2)]/(1 + µ²) + Vd·[Lemb − (a − µ·h/2 − µ·e)/(1 + µ²)]}/(Lemb − 2·a + µ·h)
  Md/(Nd·h) ≥ 2: e = h/4, a = Lemb/10 e µ = 0,3 (lisa) ou 0,6 (rugosa); ≤ 0,15: e = 0, a = Lemb/6 e µ = 0 ou 0,3; no meio, interpola
Com chaves (7.7.4), dc entre os planos médios das paredes:
  Hsfd = (Md + Vd·Lemb + 0,5·Nd·dc)/(2,60·dc); Hspd = (Md + Vd·Lemb − 0,4·Nd·dc)/(0,63·dc)
Horizontal principal, no terço de cima: H/2 em cada parede longitudinal.
Vertical: lisa ou rugosa, a parede longitudinal é um consolo engastado no bloco (biela e tirante; acima de tan β = 1, também viga);
  com chaves, flexocompressão da seção vazada com Mbd = Md + Vd·Lemb.
Suspensão sob a base do pilar: As = α·Nd/fyd (lisa ou rugosa). Mínimo de cada direção: 0,25 % da parede (7.7.5).
Punção do fundo: na montagem, com o pilar sobre o fundo; em uso, (1 − α)·Nd na área do pilar ou, com chaves, Nd na altura toda da
fundação, na área do furo mais o que o colarinho espalha a 45° até a face dele. Na flexão do colarinho com chaves, Nd entra sem γn: ela alivia.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc
from estructo.concreto.consolo import Verificacao, _area, texto

LISA, RUGOSA, CHAVES = "Lisa", "Rugosa", "Com chaves"
INTERFACES = (LISA, RUGOSA, CHAVES)
MU_GRANDE = {LISA: 0.3, RUGOSA: 0.6}
MU_PEQUENA = {LISA: 0.0, RUGOSA: 0.3}
R_PEQUENA, R_GRANDE = 0.15, 2.0                      # Md/(Nd·h) das duas excentricidades (7.7.2 e 7.7.3)
EMBUTIMENTO = {LISA: (1.5, 2.0), RUGOSA: (1.5, 2.0), CHAVES: (1.2, 1.6)}
MU_MUITO_CURTO = {LISA: 0.6, RUGOSA: 1.0}
LEMB_MIN, LEMB_ESTUDO = 0.40, 1.80                   # m
PAREDE_MIN, FUNDO_MIN = 0.15, 0.20                   # m (7.7.5)
FYD = anc.FYK["CA-50"] / anc.GAMA_S                  # MPa
TAXA_MIN = 0.0025
BITOLAS_HORIZONTAL = (6.3, 8.0, 10.0, 12.5, 16.0)
BITOLAS_CANTO = (10.0, 12.5, 16.0, 20.0, 25.0)
BITOLAS_PAREDE = (6.3, 8.0, 10.0, 12.5, 16.0)
BITOLAS_SUSPENSAO = (8.0, 10.0, 12.5, 16.0, 20.0)
BARRAS_NO_CANTO = 4
ANCORAGEM = "Ancoragem da barra "                   # a verificação do pilar, não do colarinho
S_PRINCIPAL, S_SECUNDARIA = 0.10, 0.20               # m, maiores espaçamentos
S_MIN = 0.05
MUITO_CURTO, CURTO, LONGO = "muito curto", "curto", "longo"
X, Y = "x", "y"


@dataclass(frozen=True)
class Carga:
    """Esforços de cálculo de uma combinação no topo do colarinho; `mx` e `vx` no plano x (o momento que inclina o pilar para x)."""
    n: float                      # kN, compressão positiva
    mx: float = 0.0               # kN·m
    vx: float = 0.0               # kN
    my: float = 0.0
    vy: float = 0.0
    nome: str = ""


@dataclass(frozen=True)
class DadosCalice:
    nome: str = "P1"
    hx: float = 0.40              # m, lado do pilar em x
    hy: float = 0.40
    lemb: float = 0.80            # m, comprimento de embutimento
    interface: str = LISA
    parede: float = 0.0           # m, espessura do colarinho; 0 = automática
    folga: float = 0.05           # m, enchimento em volta e embaixo do pilar
    colarinho: float = 0.45       # m, altura do colarinho acima do topo do bloco ou da sapata; 0 = todo embutido
    altura: float = 0.65          # m, altura do bloco ou da sapata
    lado_x: float = 1.80          # m, lados do bloco ou da sapata em planta; 0 = só o contorno do pilar na punção
    lado_y: float = 1.80
    area: float = 0.0             # m², da base da sapata; 0 = lado_x × lado_y
    estacas: tuple[tuple[float, float], ...] = ()    # (x, y) do centro do pilar, no bloco; vazio = sapata
    fck: float = 25.0             # MPa, do bloco ou da sapata (o enchimento tem pelo menos o mesmo)
    fck_pilar: float = 40.0
    phi_pilar: float = 0.0        # mm, barra longitudinal do pilar; 0 = sem conferir a ancoragem
    cobrimento: float = 0.03      # m, por fora do colarinho
    cobrimento_int: float = 0.02  # m, na face do furo (1 cm menor, 7.7.5)
    cobrimento_fundo: float = 0.05
    n_montagem: float = 0.0       # kN, de cálculo, antes de o enchimento endurecer; 0 = sem conferir
    alfa: float = 0.40            # parcela da normal que o colarinho leva por atrito
    gama_n: float = 1.2           # coeficiente de ajustamento (7.7.1.2)
    somar_direcoes: bool = False  # as barras de canto levam as duas direções da mesma combinação
    cargas: tuple[Carga, ...] = (Carga(600.0, 120.0, 30.0, 60.0, 15.0),)
    altura_borda: float = 0.0     # m, da sapata chanfrada; 0 = topo reto
    bordas: tuple[float, ...] = ()    # m, do eixo do pilar às bordas da base (−x, +x, −y, +y); vazio = pilar no centro
    planos: tuple[float, ...] = ()    # m, idem às do topo plano da sapata chanfrada

    @property
    def furo_x(self) -> float:
        return self.hx + 2 * self.folga

    @property
    def furo_y(self) -> float:
        return self.hy + 2 * self.folga

    @property
    def hc(self) -> float:
        """A espessura da parede em uso (m)."""
        return self.parede if self.parede > 0 else parede_automatica(self.furo_x, self.furo_y)

    @property
    def ext_x(self) -> float:
        return self.furo_x + 2 * self.hc

    @property
    def ext_y(self) -> float:
        return self.furo_y + 2 * self.hc

    @property
    def furo(self) -> float:
        """Profundidade do furo (m)."""
        return self.lemb + self.folga

    @property
    def fundo(self) -> float:
        """Espessura do concreto sob o furo (m)."""
        return self.colarinho + self.altura - self.furo

    def topo_da_base(self, direcao: str, x: float) -> float:
        """Altura (m) da fundação a `x` do eixo do pilar: na chanfrada, a rampa sai da plataforma ou da face do colarinho, o que for mais longe."""
        plano, fim = self.plano(direcao, x), self.borda(direcao, x)
        if not 0 < self.altura_borda < self.altura or abs(x) <= plano or fim <= plano:
            return self.altura
        return self.altura - (self.altura - self.altura_borda) * min((abs(x) - plano) / (fim - plano), 1.0)

    def borda(self, direcao: str, sentido: float) -> float:
        """m, do eixo do pilar à borda da base no lado do sinal de `sentido`; 0 = desconhecida."""
        if self.bordas:
            return self.bordas[(0 if direcao == X else 2) + (sentido > 0)]
        return (self.lado_x if direcao == X else self.lado_y) / 2

    def plano(self, direcao: str, sentido: float) -> float:
        """m, até onde a base é plana: o topo da sapata chanfrada ou a face do colarinho."""
        return max(self.ext(direcao) / 2, self.planos[(0 if direcao == X else 2) + (sentido > 0)] if self.planos else 0.0)

    def lados(self, direcao: str) -> tuple[float, float]:
        """(h no plano do momento, b perpendicular) do pilar."""
        return (self.hx, self.hy) if direcao == X else (self.hy, self.hx)

    def ext(self, direcao: str) -> float:
        return self.ext_x if direcao == X else self.ext_y

    def interno(self, direcao: str) -> float:
        return self.furo_x if direcao == X else self.furo_y


@dataclass(frozen=True)
class Forcas:
    """As resultantes de uma combinação numa direção, já com γn."""
    carga: Carga
    hsf: float                    # kN, na parede, no topo do colarinho
    hsp: float                    # kN, a outra resultante do topo, só com chaves
    nb: float                     # kN, na base do pilar
    mb: float                     # kN·m, no pé do colarinho, só com chaves
    minimo: float                 # m, embutimento mínimo

    @property
    def h(self) -> float:
        return max(self.hsf, self.hsp)


@dataclass(frozen=True)
class Vertical:
    """A armadura vertical principal de uma direção."""
    tipo: str                     # "muito curto", "curto", "longo" ou "" (com chaves)
    as_canto: float               # cm², em cada canto
    tan_beta: float = 0.0
    fv: float = 0.0               # kN, tração no canto
    sigma: float = 0.0            # MPa, na biela
    sigma_lim: float = 0.0
    tau: float = 0.0              # MPa, cortante na parede
    tau_lim: float = 0.0
    x: float = 0.0                # m, linha neutra da seção vazada
    x_lim: float = 0.0


@dataclass(frozen=True)
class Direcao:
    nome: str
    minimo: float                 # m, embutimento mínimo
    forcas: Forcas                # a combinação que manda na horizontal
    nb: float                     # kN, a maior na base do pilar
    vertical: Vertical
    contato: float                # MPa, do pilar na parede
    contato_lim: float


@dataclass(frozen=True)
class Puncao:
    nome: str
    f: float                      # kN
    u: float                      # m
    d: float                      # m
    tau: float                    # MPa
    limite: float


@dataclass(frozen=True)
class ResultadoCalice:
    dados: DadosCalice
    x: Direcao
    y: Direcao
    as_h: float                   # cm², horizontal principal em cada parede
    as_h2: float                  # cm²/m, horizontal do resto da altura, em cada parede
    n_h: int                      # níveis de laços de 2 ramos no terço de cima
    phi_h: float
    s_h: float                    # m
    n_h2: int
    phi_h2: float
    s_h2: float
    as_canto: float               # cm², em cada canto
    phi_canto: float
    as_parede: float              # cm², vertical distribuída na parede mais longa (as duas faces)
    phi_parede: float
    n_parede: tuple[int, int]     # grampos nas paredes ao longo de x e ao longo de y
    as_susp: float                # cm², pernas da suspensão
    n_susp: int                   # laços por direção; 0 = sem suspensão
    phi_susp: float
    lb_canto: float               # m, ancoragem necessária das barras de canto abaixo da base do pilar
    pe_canto: float               # m, dobra das barras de canto no fundo do bloco
    puncoes: tuple[Puncao, ...]
    verificacoes: tuple[Verificacao, ...]
    avisos: tuple[str, ...]

    @property
    def as_h_ef(self) -> float:
        return 2 * self.n_h * _area(self.phi_h)

    @property
    def as_canto_ef(self) -> float:
        return BARRAS_NO_CANTO * _area(self.phi_canto)

    @property
    def as_susp_ef(self) -> float:
        return 4 * self.n_susp * _area(self.phi_susp)

    @property
    def niveis(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        """Profundidades (m, do topo do colarinho) dos laços do terço de cima e do resto."""
        d = self.dados
        topo = d.cobrimento + self.phi_h / 2000.0
        cima = tuple(topo + k * self.s_h for k in range(self.n_h))
        return cima, tuple(cima[-1] + (k + 1) * self.s_h2 for k in range(self.n_h2))

    @property
    def descricao(self) -> tuple[str, str, str, str]:
        def cm(v: float) -> str:
            return texto(100 * v, 0)
        return (f"{self.n_h} ø{texto(self.phi_h)} c/{cm(self.s_h)}", f"{self.n_h2} ø{texto(self.phi_h2)} c/{cm(self.s_h2)}",
                f"{BARRAS_NO_CANTO} ø{texto(self.phi_canto)}",
                f"{self.n_susp} ø{texto(self.phi_susp)}" if self.n_susp else "dispensada")

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificacoes)


def parede_automatica(furo_x: float, furo_y: float) -> float:
    """Um terço do maior vão do furo, de 5 em 5 cm, com o mínimo de 15 cm (7.7.5)."""
    return max(PAREDE_MIN, math.ceil(max(furo_x, furo_y) / 3 / 0.05 - 1e-9) * 0.05)


# ------------------------------------------------------------------------------------------------ esforços no colarinho
def _razao(n: float, m: float, h: float) -> float:
    return math.inf if n <= 1e-9 else m / (n * h)


def _peso_da_grande(razao: float) -> float:
    """0 na pequena excentricidade, 1 na grande e linear entre elas."""
    return min(max((razao - R_PEQUENA) / (R_GRANDE - R_PEQUENA), 0.0), 1.0)


def embutimento_minimo(n: float, m: float, h: float, interface: str) -> float:
    """m (7.7.2). O pilar tracionado pede 2·h."""
    menor, maior = EMBUTIMENTO[interface]
    fator = R_GRANDE if n < -1e-9 else menor + _peso_da_grande(_razao(n, m, h)) * (maior - menor)
    return max(fator * h, LEMB_MIN)


def _pelo_equilibrio(n, m, v, lemb, h, mu, e, a) -> tuple[float, float]:
    """(Hsfd, Nbd) do pilar em equilíbrio na parede de cima, na de baixo e no fundo, com atrito `mu` nas três."""
    q = 1 + mu * mu
    hsf = (m - n * (e + mu * (a - mu * h / 2)) / q + v * (lemb - (a - mu * h / 2 - mu * e) / q)) / (lemb - 2 * a + mu * h)
    return max(hsf, 0.0), max((n - mu * v) / q, 0.0)


def forca_sem_chaves(n: float, m: float, v: float, lemb: float, h: float, interface: str) -> tuple[float, float]:
    """(Hsfd, Nbd) em kN, interface lisa ou rugosa (7.7.3)."""
    if n <= 0:                                       # sem compressão não há atrito que ajude
        return _pelo_equilibrio(0.0, m, v, lemb, h, 0.0, h / 4, lemb / 10)
    grande = _pelo_equilibrio(n, m, v, lemb, h, MU_GRANDE[interface], h / 4, lemb / 10)
    pequena = _pelo_equilibrio(n, m, v, lemb, h, MU_PEQUENA[interface], 0.0, lemb / 6)
    p = _peso_da_grande(_razao(n, m, h))
    return p * grande[0] + (1 - p) * pequena[0], p * grande[1] + (1 - p) * pequena[1]


def forca_com_chaves(n: float, m: float, v: float, lemb: float, dc: float) -> tuple[float, float]:
    """(Hsfd, Hspd) em kN (7.7.4)."""
    mb = m + v * lemb
    return max((mb + 0.5 * n * dc) / (2.60 * dc), 0.0), max((mb - 0.4 * n * dc) / (0.63 * dc), 0.0)


def _forcas(d: DadosCalice, c: Carga, direcao: str) -> Forcas:
    h, _b = d.lados(direcao)
    m, v = (abs(c.mx), abs(c.vx)) if direcao == X else (abs(c.my), abs(c.vy))      # a pior orientação: V soma com M
    minimo = embutimento_minimo(c.n, m, h, d.interface)
    if d.interface == CHAVES:
        hsf, hsp = forca_com_chaves(c.n, m, v, d.lemb, d.ext(direcao) - d.hc)
        return Forcas(c, d.gama_n * hsf, d.gama_n * hsp, 0.2 * max(c.n, 0.0), d.gama_n * (m + v * d.lemb), minimo)
    hsf, nb = forca_sem_chaves(c.n, m, v, d.lemb, h, d.interface)
    return Forcas(c, d.gama_n * hsf, 0.0, nb, 0.0, minimo)


# --------------------------------------------------------------------------------------------------- armadura vertical
def parede_como_consolo(h_sup: float, lc: float, y: float, ext: float, hc: float, fck: float, interface: str) -> Vertical:
    """A parede longitudinal como consolo engastado no bloco, com Hsup/2 a `lc − y` do pé (7.7.3, figura 27)."""
    fcd, meia = fck / anc.GAMA_C, h_sup / 2
    tan = (lc - y) / (0.85 * ext - hc / 2)
    cos = 1 / math.hypot(1.0, tan)
    sen = tan * cos
    d = ext - hc / 2
    tau, tau_lim = meia / (hc * d) / 1000.0, 0.27 * (1 - fck / 250.0) * fcd
    para_cm2 = 10.0 / FYD
    if tan <= 0.5 + 1e-9:
        return Vertical(MUITO_CURTO, 0.8 * meia / MU_MUITO_CURTO[interface] * para_cm2, tan, meia * tan, 0.0, 0.0, tau, min(tau_lim, 8.0))
    fv = meia * tan
    sigma = meia / cos / (0.30 * ext * sen * hc) / 1000.0
    area = fv * para_cm2
    if tan > 1.0 + 1e-9:                             # parede longa: também a flexão da viga
        area = max(area, _as_flexao(meia * (lc - y), hc, d, fcd))
    return Vertical(LONGO if tan > 1.0 + 1e-9 else CURTO, area, tan, fv, sigma, 0.85 * fcd, tau, tau_lim)


def _as_flexao(m: float, b: float, d: float, fcd: float) -> float:
    """cm², flexão simples retangular (NBR 6118, 17.2.2); infinita se o concreto não resiste."""
    mu = m / (0.85 * fcd * 1000.0 * b * d * d)
    if mu >= 0.5:
        return math.inf
    return 0.85 * fcd * b * d * (1 - math.sqrt(1 - 2 * mu)) / FYD * 1e4


def colarinho_vazado(n: float, m: float, ext: float, larg: float, hc: float, fck: float) -> tuple[float, float]:
    """(As em cm² da parede tracionada, x em m) da seção vazada larg × ext com paredes hc (7.7.4). O aço comprimido e o das paredes
    longitudinais não contam: a favor da segurança (D-2973)."""
    sigma, d = 0.85 * fck / anc.GAMA_C * 1000.0, ext - hc / 2
    alvo = m + n * (d - ext / 2)                     # kN·m, em torno da armadura tracionada

    def bloco(y: float) -> tuple[float, float]:
        """(C, momento) do bloco comprimido de altura y: a parede da frente e, depois dela, as duas longitudinais."""
        a, resto = min(y, hc), max(y - hc, 0.0)
        c1, c2 = sigma * larg * a, sigma * 2 * hc * resto
        return c1 + c2, c1 * (d - a / 2) + c2 * (d - hc - resto / 2)
    if alvo <= 0:                                    # tração no centro: a armadura leva tudo
        return max(-n, 0.0) * 10.0 / FYD, 0.0
    if bloco(d)[1] < alvo:
        return math.inf, math.inf
    a, b = 0.0, d
    for _ in range(60):
        meio = (a + b) / 2
        a, b = (meio, b) if bloco(meio)[1] < alvo else (a, meio)
    return max(bloco(b)[0] - n, 0.0) * 10.0 / FYD, b / 0.8


def _vertical(d: DadosCalice, f: Forcas, direcao: str) -> Vertical:
    if d.interface == CHAVES:
        area, x = colarinho_vazado(f.carga.n, f.mb, d.ext(direcao), d.ext(Y if direcao == X else X), d.hc, d.fck)
        return Vertical("", area / 2, x=x, x_lim=0.628 * (d.ext(direcao) - d.hc / 2))
    y = (1 / 6 if d.interface == LISA else 0.15) * d.lemb
    v = parede_como_consolo(f.hsf, max(d.lemb, d.colarinho), y, d.ext(direcao), d.hc, d.fck, d.interface)
    if f.carga.n < 0:                                # o arrancamento, nos quatro cantos
        v = Vertical(**{**v.__dict__, "as_canto": v.as_canto + d.gama_n * -f.carga.n / 4 * 10.0 / FYD})
    return v


# ------------------------------------------------------------------------------------------------------------- punção
def _dentro(p, x: float, y: float, r: float) -> bool:
    """O ponto no retângulo x × y centrado, afastado r com cantos em arco."""
    return math.hypot(max(abs(p[0]) - x / 2, 0.0), max(abs(p[1]) - y / 2, 0.0)) <= r + 1e-9


def _util_no_contorno(d: DadosCalice, x: float, y: float, util: float) -> float:
    """d (m) da fundação no contorno a 2d da área x × y: na sapata chanfrada, a da rampa no lado mais baixo, quando menor que `util`."""
    def ali(r: float) -> float:
        topo = min(d.topo_da_base(q, s * (v / 2 + r)) for q, v in ((X, x), (Y, y)) for s in (-1, 1))
        return min(util, topo - d.cobrimento_fundo - 0.01)
    if ali(2 * util) >= util - 1e-9:
        return util
    a, b = 0.0, 2 * util                             # r − 2·d(r) só cresce
    for _ in range(50):
        meio = (a + b) / 2
        a, b = (meio, b) if meio < 2 * ali(meio) else (a, meio)
    return ali(b)


def _puncoes(d: DadosCalice) -> list[Puncao]:
    """O contorno da área carregada (19.5.3.1) e o afastado 2d (19.5.3.2), este quando cabe na planta da fundação."""
    fcd, saida = d.fck / anc.GAMA_C, []
    rd2 = 0.27 * (1 - d.fck / 250.0) * fcd
    n = max((c.n for c in d.cargas), default=0.0)
    casos = [("na montagem", d.n_montagem, d.hx, d.hy, d.fundo)] if d.n_montagem > 0 else []
    if d.interface == CHAVES:                        # pilar, enchimento e colarinho juntos sobre o bloco
        abre = 2 * min(d.colarinho, d.hc)
        casos.append(("em uso", n, d.furo_x + abre, d.furo_y + abre, d.altura))
    else:
        casos.append(("em uso", (1 - d.alfa) * n, d.hx, d.hy, d.fundo))
    for nome, f, x, y, alt in casos:
        util = alt - d.cobrimento_fundo - 0.01
        if f <= 0:
            continue
        u = 2 * (x + y)
        saida.append(Puncao(f"Punção do fundo {nome}, junto da área carregada", f, u, util, f / (u * util) / 1000.0, rd2))
        util = _util_no_contorno(d, x, y, util)
        r = 2 * util
        if util <= 0 or d.lado_x < x + 2 * r or d.lado_y < y + 2 * r:
            continue
        if d.estacas:
            fora = sum(not _dentro(e, x, y, r) for e in d.estacas) / len(d.estacas)
        else:                                        # reação uniforme da sapata
            fora = 1 - (x * y + 2 * r * (x + y) + math.pi * r * r) / (d.area or d.lado_x * d.lado_y)
        u2 = u + 2 * math.pi * r
        rd1 = 0.13 * min(1 + math.sqrt(0.20 / util), 2.0) * (100 * 0.0015 * d.fck) ** (1 / 3)      # ρ mínima: não conhece a malha
        saida.append(Puncao(f"Punção do fundo {nome}, a 2d", f * fora, u2, util, f * fora / (u2 * util) / 1000.0, rd1))
    return saida


# --------------------------------------------------------------------------------------------------- escolha das barras
def _lacos(area: float, faixa: float, s_max: float, minimo: int = 1) -> tuple[int, float, float]:
    """(níveis de 2 ramos, φ, s): o maior espaçamento que atende com a menor bitola."""
    n = max(minimo, math.ceil(faixa / s_max - 1e-9))
    while faixa / n >= S_MIN - 1e-9:
        for phi in BITOLAS_HORIZONTAL:
            if 2 * n * _area(phi) >= area - 1e-9:
                return n, phi, faixa / n
        n += 1
    raise ValueError("a armadura horizontal não cabe no terço de cima do colarinho: aumente o embutimento ou a parede")


def _bitola(area: float, n: int, bitolas) -> float | None:
    return next((phi for phi in bitolas if n * _area(phi) >= area - 1e-9), None)


def _parede(por_metro: float, vao: float) -> tuple[float, int]:
    """(φ, grampos de 2 pernas) da vertical distribuída num trecho `vao`."""
    n = max(2, math.ceil(vao / S_SECUNDARIA - 1e-9))
    while vao / n >= S_MIN - 1e-9:
        phi = _bitola(por_metro * vao, 2 * n, BITOLAS_PAREDE)
        if phi:
            return phi, n
        n += 1
    raise ValueError("a armadura vertical não cabe na parede do colarinho: aumente a espessura")


def _suspensao(area: float, d: DadosCalice) -> tuple[int, float]:
    """(laços por direção, φ): cada laço passa sob o pilar e sobe em duas paredes opostas."""
    cabem = max(int(min(d.hx, d.hy) / 0.10 + 1e-9) + 1, 2)
    for n in range(2, cabem + 1):
        phi = _bitola(area, 4 * n, BITOLAS_SUSPENSAO)
        if phi:
            return n, phi
    raise ValueError("a suspensão não cabe sob a base do pilar: diminua a normal por atrito ou use chaves de cisalhamento")


def _validar(d: DadosCalice) -> None:
    if min(d.hx, d.hy, d.lemb, d.altura, d.fck, d.fck_pilar, d.cobrimento, d.cobrimento_int) <= 0 or d.colarinho < 0 or d.parede < 0:
        raise ValueError("informe as dimensões do pilar, do cálice e da fundação e o fck (maiores que zero)")
    if d.interface not in INTERFACES:
        raise ValueError(f"interface desconhecida: {d.interface}")
    if not d.cargas:
        raise ValueError("informe os esforços na base do pilar")
    if not 0 <= d.alfa <= 0.5 or d.gama_n < 1 or d.folga <= 0:
        raise ValueError("α vai de 0 a 0,5, γn é 1 ou mais e a folga do enchimento é maior que zero")
    if d.interface == LISA and any(c.n < 0 for c in d.cargas):
        raise ValueError("pilar tracionado não aceita interface lisa (NBR 9062, 7.7.2): use rugosa ou com chaves")
    if d.colarinho > d.furo + 1e-9:
        raise ValueError(f"o furo de {texto(100 * d.furo)} cm termina acima do topo da fundação, a {texto(100 * d.colarinho)} cm: aumente o "
                         "embutimento ou diminua o desnível do topo da fundação")
    if d.fundo <= 0:
        raise ValueError(f"o furo de {texto(100 * d.furo)} cm atravessa a fundação: aumente a altura dela ou o desnível do topo")
    if d.fundo <= d.cobrimento_fundo + 0.01:
        raise ValueError(f"o fundo de {texto(100 * d.fundo)} cm não tem altura útil acima do cobrimento ou da estaca embutida "
                         f"({texto(100 * d.cobrimento_fundo)} cm): aumente a altura da fundação ou o desnível do topo")
    if d.hc - d.cobrimento - d.cobrimento_int < 0.05:
        raise ValueError("os cobrimentos não cabem na parede do colarinho")


def _direcao(d: DadosCalice, nome: str) -> tuple[Direcao, list[Vertical]]:
    todas = [_forcas(d, c, nome) for c in d.cargas]
    verticais = [_vertical(d, f, nome) for f in todas]
    manda = max(todas, key=lambda f: f.h)
    fck = min(d.fck, d.fck_pilar)
    _h, b = d.lados(nome)
    maior = max(verticais, key=lambda v: v.as_canto)
    return Direcao(nome, max(f.minimo for f in todas), manda, max(f.nb for f in todas), maior,
                   manda.h / (0.2 * d.lemb * b) / 1000.0, 0.4 * fck / anc.GAMA_C), verticais


def calcular(d: DadosCalice) -> ResultadoCalice:
    _validar(d)
    dirs = [_direcao(d, X), _direcao(d, Y)]
    (dx, vx), (dy, vy) = dirs
    hc, para_cm2 = d.hc, 10.0 / FYD
    n_max = max(c.n for c in d.cargas)

    # horizontal: a mesma nas quatro paredes
    as_h = max(dx.forcas.h, dy.forcas.h) / 2 * para_cm2
    terco = d.lemb / 3
    n_h, phi_h, s_h = _lacos(max(as_h, TAXA_MIN * hc * terco * 1e4), terco, S_PRINCIPAL, 2)
    if d.somar_direcoes:
        as_canto = max(a.as_canto + b.as_canto for a, b in zip(vx, vy))
    else:
        as_canto = max(dx.vertical.as_canto, dy.vertical.as_canto)
    if not math.isfinite(as_canto):
        raise ValueError("o concreto do colarinho não resiste à flexão: aumente a parede ou o embutimento")
    resto = d.furo - terco
    as_h2 = max(TAXA_MIN * hc * 1e4, 0.25 * as_canto / resto)
    n_h2, phi_h2, s_h2 = _lacos(as_h2 * resto, resto, S_SECUNDARIA)
    # vertical: cantos, faces das paredes e suspensão
    phi_canto = _bitola(as_canto, BARRAS_NO_CANTO, BITOLAS_CANTO)
    if phi_canto is None:
        raise ValueError(f"a armadura vertical do canto ({texto(as_canto, 1)} cm²) não cabe: aumente a parede ou o embutimento")
    muito_curto = max((dx, dy), key=lambda q: q.vertical.as_canto).vertical.tipo == MUITO_CURTO
    as_v2 = (0.5 if muito_curto else 0.4) * as_canto
    vaos = (d.furo_x, d.furo_y)
    por_metro = max(TAXA_MIN * hc * 1e4, as_v2 / min(vaos))
    phi_parede = max(_parede(por_metro, v)[0] for v in vaos)
    n_parede = tuple(max(2, math.ceil(v / S_SECUNDARIA - 1e-9), math.ceil(por_metro * v / (2 * _area(phi_parede)) - 1e-9)) for v in vaos)
    as_susp = 0.0 if d.interface == CHAVES else d.alfa * max(n_max, 0.0) * d.gama_n * para_cm2
    n_susp, phi_susp = _suspensao(as_susp, d) if as_susp > 0 else (0, 0.0)

    # ancoragem do canto abaixo da base do pilar, onde o consolo engasta: o trecho reto e, no que faltar, a dobra
    reto = d.colarinho + d.altura - d.cobrimento_fundo - d.lemb
    lb_canto = anc.lb_nec(d.fck, phi_canto, min(as_canto / (BARRAS_NO_CANTO * _area(phi_canto)), 1.0)) / 1000.0
    pe_canto = max(math.ceil(max(lb_canto - reto, 10 * phi_canto / 1000.0) * 20 - 1e-9) / 20, 0.15)

    puncoes = _puncoes(d)
    lista = [Verificacao(f"Embutimento, direção {q.nome}", 100 * d.lemb, 100 * q.minimo, "cm", minimo=True) for q in (dx, dy)]
    lista += [Verificacao("Espessura da parede", 100 * hc, 100 * PAREDE_MIN, "cm", minimo=True),
              Verificacao("Espessura do fundo", 100 * d.fundo, 100 * FUNDO_MIN, "cm", minimo=True)]
    for q in (dx, dy):
        v = q.vertical
        lista.append(Verificacao(f"Compressão do pilar na parede, direção {q.nome}", q.contato, q.contato_lim, "MPa"))
        if v.sigma_lim:
            lista.append(Verificacao(f"Biela da parede, direção {q.nome}", v.sigma, v.sigma_lim, "MPa"))
        if v.tau_lim:
            lista.append(Verificacao(f"Cortante na parede, direção {q.nome}", v.tau, v.tau_lim, "MPa"))
        if v.x_lim:
            lista.append(Verificacao(f"Linha neutra do colarinho, direção {q.nome}", 100 * v.x, 100 * v.x_lim, "cm"))
    lista += [Verificacao(p.nome, p.tau, p.limite, "MPa") for p in puncoes]
    avisos = []
    if d.phi_pilar > 0:
        lb = anc.lb(d.fck_pilar, d.phi_pilar) / 1000.0
        tem = d.lemb if d.interface == CHAVES else d.lemb / 2                     # 7.7.5
        lista.append(Verificacao(f"{ANCORAGEM}ø{texto(d.phi_pilar)} do pilar", 100 * lb, 100 * tem, "cm"))
        if lb > tem + 1e-9:
            avisos.append(f"A barra ø{texto(d.phi_pilar)} do pilar pede {texto(100 * lb, 0)} cm de ancoragem reta, ou {texto(70 * lb, 0)} cm com "
                          f"gancho na ponta, e o cálice dá {texto(100 * tem, 0)} cm" + ("" if d.interface == CHAVES else
                                                                                       " (a segunda metade do embutimento)") +
                          ": use gancho, bitola menor ou mais embutimento.")
    if n_susp:
        lb = anc.lb_nec(d.fck, phi_susp, min(as_susp / (4 * n_susp * _area(phi_susp)), 1.0)) / 1000.0
        if lb > d.lemb - d.cobrimento + 1e-9:
            avisos.append(f"A suspensão ø{texto(phi_susp)} pede {texto(100 * lb, 0)} cm de ancoragem acima da base do pilar e tem "
                          f"{texto(100 * (d.lemb - d.cobrimento), 0)} cm: aumente o embutimento.")
    if d.lemb > LEMB_ESTUDO + 1e-9:
        avisos.append("Embutimento acima de 180 cm: a NBR 9062 pede estudo próprio.")
    if n_max > 0 and min(c.n for c in d.cargas) < 0:
        avisos.append("Há combinação com o pilar tracionado: confira a aderência entre o enchimento e o pilar.")
    elif n_max <= 0:
        avisos.append("Pilar tracionado: confira a aderência entre o enchimento e o pilar.")
    for q, lado in ((X, d.lado_x), (Y, d.lado_y)):
        if lado > 0:
            lista.append(Verificacao(f"Base em volta do colarinho, direção {q}", 100 * min(d.borda(q, -1), d.borda(q, 1)), 50 * d.ext(q), "cm",
                                     minimo=True))
    if d.bordas and max(d.bordas) > 1.05 * min(d.bordas) and not any(p.nome.endswith("em uso, a 2d") for p in puncoes):
        avisos.append("O contorno da punção a 2d passa da borda da fundação perto do pilar e não foi verificado no fundo do cálice.")
    return ResultadoCalice(d, dx, dy, as_h, as_h2, n_h, phi_h, s_h, n_h2, phi_h2, s_h2, as_canto, phi_canto, por_metro * max(vaos),
                           phi_parede, n_parede, as_susp, n_susp, phi_susp, lb_canto, pe_canto, tuple(puncoes), tuple(lista),
                           tuple(avisos))
