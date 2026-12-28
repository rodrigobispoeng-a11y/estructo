"""P.12e1: consolo de concreto armado com almofada de elastômero simples ou fretada (NBR 9062:2017, 7.3 e 7.2.1; NBR 6118:2023, 22.5).
Sem Qt. O consolo sai da face do pilar; a reação Fk (e a horizontal Hk) da viga chega pela almofada, à distância `a` da face.

Unidades: kN e m na entrada e na saída (ADR-0001); φ em mm, tensões em MPa, áreas em cm².

Consolo (h = altura na face; d = h − c − φ/2, menos a bitola do estribo quando o cobrimento é o dele, D-3700; Vd = γn·γf·Fk; Hd = γn·γf·máx(Hk; k·Fk)):
  a/d ≤ 0,5 muito curto; ≤ 1 curto; acima disso é viga em balanço, fora desta calculadora
  biela, τwd = Vd/(b·d) ≤ τwu:
    curto        τwu = 0,18·β·fcd/√(0,9² + (a/d)²)      (β = 1 carga direta; 0,85 indireta)
    muito curto  τwu = 3,0 + 0,9·ρ·fyd ≤ mín[0,27·(1 − fck/250)·fcd; 8]      (ρ = As,tir/(b·d))
  tirante, As,tir = As,v + Hd/fyd ≥ 0,04·(fck/fyk)·b·d:
    curto        As,v = (0,1 + a/d)·Vd/fyd
    muito curto  As,v = 0,8·Vd/(μ·fyd)                    (μ = 1,4 monolítico, 1,0 junta rugosa, 0,6 junta lisa)
  costura, em 2/3·d junto do tirante: 0,4·As,v (curto) ou 0,5·As,v (muito curto), × (h − c)/d (D-2252); mínimo 0,15 %·b
  transversal (estribos verticais): 0,15 %·b·h

Almofada simples (a × b em planta, altura h; σ = N/A', A' = (a − u)·b, u = ug + uq + H·h/(2·G·A)):
  β = a·b/[2·h·(a + b)]; σ ≤ σadm; σg ≥ (1 + a/b)·1 MPa
  afundamento Δh = σ·h/(4·G·β + 3·σ) ≤ 0,15·h
  sem levantar a borda: θ ≤ (2·h/a)·σg/(10·G·β + 2·σg)
  sem deslizar: H ≤ (0,1 + 0,6/σ)·N, com σ = N/(a·b)
  τn + τh + τθ ≤ 5·G, com τn = 1,5·N/(β·a·b), τh = H/(a·b) e τθ = G·a²·θ/(2·h²)
  ações variáveis: 1,5·Nq, 0,5·Hq e 1,5·θq em τ e θ

Almofada fretada (n camadas de elastômero ti entre n + 1 chapas ts; a' = a − 2·cL, b' = b − 2·cL; h = n·ti + (n + 1)·ts + 2·cV):
  como a simples, com β = a'·b'/[2·ti·(a' + b')] e A' = (a' − u)·b' na tensão média; o que muda (D-2252):
  σadm pelo lado a: 8 (a < 15 cm), 11 (< 20), 12,5 (< 30) ou 15 MPa
  sem levantar a borda: θ ≤ n·(6·ti/a')·σg/(4·G·β² + 3·σg)
  deslocamento da força horizontal, H·h/(2·G·a·b) ≤ 5 mm; h ≤ 0,2·a
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc
from estructo.concreto import pino_consolo as pn

MUITO_CURTO, CURTO = "muito curto", "curto"
BITOLAS_TIRANTE = (12.5, 16.0, 20.0, 25.0)
BITOLAS_COSTURA = (6.3, 8.0, 10.0, 12.5)
BITOLAS_TRANSVERSAL = (6.3, 8.0, 10.0)
MU = {"Monolítica": 1.4, "Junta rugosa": 1.0, "Junta lisa": 0.6}
G_POR_DUREZA = {50: 0.8, 60: 1.0, 70: 1.2}          # MPa, NBR 9062:2017, tabela 11
SIGMA_SIMPLES = 7.0                                  # MPa, almofada simples (D-2252)
SIGMA_FRETADA = ((0.15, 8.0), (0.20, 11.0), (0.30, 12.5), (math.inf, 15.0))     # MPa, lado a menor que (m)
FYD_MAX = 435.0                                     # MPa
FOLGA_ACO = 0.01                                    # a área comercial pode ficar até 1 % abaixo da calculada (D-2252)
BARRAS_PREFERIDAS = 4                               # tirante com até 4 barras, se couber
ESPACO_LIVRE = 0.02                                 # m, entre barras do tirante (NBR 6118, 18.3.2.2)
S_TRANSVERSAL = 0.15                                # m, maior espaçamento dos estribos verticais


@dataclass(frozen=True)
class DadosAlmofada:
    a: float = 0.20               # m, na direção do consolo (a que gira)
    b: float = 0.30               # m, na largura do consolo
    h: float = 0.010              # m; na fretada, a espessura de cada camada de elastômero
    dureza: int = 60              # Shore A
    ug: float = 0.0005            # m, deslocamento horizontal imposto permanente
    uq: float = 0.0005            # m, variável
    theta_g: float = 0.001        # rad
    theta_q: float = 0.0005       # rad
    sigma_adm: float = 0.0        # MPa; 0 = automática (D-2252)
    camadas: int = 0              # camadas de elastômero da fretada; 0 = almofada simples
    chapa: float = 0.003          # m, espessura de cada chapa de aço
    cob_v: float = 0.0025         # m, elastômero acima e abaixo das chapas de fora
    cob_l: float = 0.005          # m, elastômero além da borda das chapas

    @property
    def fretada(self) -> bool:
        return self.camadas > 0

    @property
    def altura(self) -> float:
        """A espessura total (m)."""
        if not self.fretada:
            return self.h
        return self.camadas * self.h + (self.camadas + 1) * self.chapa + 2 * self.cob_v

    @property
    def sigma_limite(self) -> float:
        if self.sigma_adm > 0:
            return self.sigma_adm
        return next(s for a, s in SIGMA_FRETADA if self.a < a - 1e-9) if self.fretada else SIGMA_SIMPLES


@dataclass(frozen=True)
class DadosConsolo:
    nome: str = "CS1"
    b: float = 0.40               # m, largura
    comprimento: float = 0.40     # m, da face do pilar à ponta
    h_ponta: float = 0.20         # m, altura na ponta
    h_misula: float = 0.20        # m, o que a mísula acrescenta até a face
    a: float = 0.20               # m, da face do pilar à carga
    pilar: float = 0.40           # m, lado do pilar na direção do consolo
    cobrimento: float = 0.03      # m, até o tirante; com `cobrimento_no_estribo`, até o estribo que passa por cima dele
    fck: float = 25.0
    fg: float = 150.0             # kN, reação vertical permanente
    fq: float = 50.0
    hg: float = 0.0               # kN, reação horizontal permanente
    hq: float = 30.0
    hk_min: float = 0.165         # fração de Fk (D-2252)
    gama_f: float = 1.4
    gama_n: float = 1.2           # coeficiente de ajustamento da ligação (NBR 9062)
    concretagem: str = "Monolítica"
    direta: bool = True
    phi_costura_min: float = 10.0
    s_costura: float = 0.10       # m, maior espaçamento
    almofada: DadosAlmofada | None = field(default_factory=DadosAlmofada)
    pino: pn.DadosPino | None = None
    desce: float = 0.0            # m, o quanto o tirante fica abaixo do cobrimento, para passar sob o do consolo da face vizinha (D-3627)
    cobrimento_no_estribo: bool = False       # o tirante desce a bitola do estribo vertical (D-3700)
    oposto: bool = False          # há um igual na face oposta do pilar, e o tirante e a costura passam de um para o outro (D-3702)

    @property
    def h(self) -> float:
        return self.h_ponta + self.h_misula

    @property
    def fk(self) -> float:
        return self.fg + self.fq

    @property
    def hk(self) -> float:
        """A horizontal em uso: a informada ou o mínimo, a maior."""
        return max(self.hg + self.hq, self.hk_min * self.fk)

    @property
    def estribos(self) -> tuple[float, int, float, float]:
        """(área em cm², número, φ em mm e espaçamento em m) dos estribos verticais, que só dependem da fôrma."""
        area = 0.0015 * self.b * self.h * 1e4
        return (area, *_camadas(area, self.comprimento, S_TRANSVERSAL, BITOLAS_TRANSVERSAL, 0.05))

    @property
    def topo_do_tirante(self) -> float:
        """m, do topo do consolo à face de cima do tirante."""
        return self.cobrimento + (self.estribos[2] / 1000.0 if self.cobrimento_no_estribo else 0.0) + self.desce


@dataclass(frozen=True)
class Verificacao:
    nome: str
    solicitante: float
    limite: float
    unidade: str
    minimo: bool = False          # o limite é um mínimo (solicitante ≥ limite)

    @property
    def ok(self) -> bool:
        if self.minimo:
            return self.solicitante >= self.limite - 1e-9
        return self.solicitante <= self.limite + 1e-9


@dataclass(frozen=True)
class ResultadoAlmofada:
    beta: float
    sigma_g: float                # MPa
    sigma: float                  # MPa, g + q
    verificacoes: tuple[Verificacao, ...]

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificacoes)


@dataclass(frozen=True)
class ResultadoConsolo:
    dados: DadosConsolo
    tipo: str
    d: float                      # m
    vd: float                     # kN
    hd: float                     # kN
    tau_wd: float                 # MPa
    tau_wu: float                 # MPa
    as_v: float                   # cm²
    as_h: float                   # cm², Hd/fyd
    as_min: float                 # cm²
    as_tir: float                 # cm², a maior
    n: int
    phi: float
    as_cost: float                # cm²
    camadas_cost: int             # laços horizontais de 2 ramos
    phi_cost: float
    s_cost: float                 # m
    as_transv: float              # cm²
    n_transv: int                 # estribos verticais de 2 ramos
    phi_transv: float
    s_transv: float               # m
    lb_nec: float                 # m, do tirante no pilar, com gancho
    lb_disp: float                # m
    lb_tir: float                 # m, ancoragem básica do tirante: o trecho dobrado para baixo no pilar
    verificacoes: tuple[Verificacao, ...]
    almofada: ResultadoAlmofada | None
    avisos: tuple[str, ...]
    pino: pn.ResultadoPino | None = None

    @property
    def as_ef(self) -> float:
        return self.n * _area(self.phi)

    @property
    def as_cost_ef(self) -> float:
        return 2 * self.camadas_cost * _area(self.phi_cost)

    @property
    def as_transv_ef(self) -> float:
        return 2 * self.n_transv * _area(self.phi_transv)

    @property
    def descricao(self) -> tuple[str, str, str]:
        """Tirante, costura e estribos como no detalhe."""
        return (f"{self.n} ø{texto(self.phi)}",
                f"costura {self.camadas_cost} ø{texto(self.phi_cost)} de 2 ramos",
                f"estribos {self.n_transv} ø{texto(self.phi_transv)}")

    @property
    def _inclinacao(self) -> tuple[float, float]:
        """(tangente, cosseno) da face de baixo do consolo."""
        t = self.dados.h_misula / self.dados.comprimento
        return t, 1.0 / math.hypot(1.0, t)

    @property
    def y_costura(self) -> tuple[float, ...]:
        """Alturas dos laços da costura (m, da base da face): o primeiro logo abaixo do tirante e os demais em partes iguais
        até a base, como a referência distribui (D-2252; a NBR 9062, 7.3, concentra nos 2/3·d junto do tirante)."""
        return tuple(self.s_cost * (self.camadas_cost - k) for k in range(self.camadas_cost))

    def fim_costura(self, y: float) -> float:
        """Onde o laço da costura na altura `y` para (m da face): na ponta ou na mísula, com o cobrimento."""
        d, (tang, cos) = self.dados, self._inclinacao
        reto = d.comprimento - d.cobrimento
        return min(reto, (y - d.cobrimento / cos) / tang) if tang > 0 else reto

    @property
    def x_estribos(self) -> tuple[float, ...]:
        """Distâncias dos estribos verticais à face do pilar (m): no meio de cada parte igual do comprimento."""
        return tuple(self.dados.comprimento * (k + 0.5) / self.n_transv for k in range(self.n_transv))

    def altura_estribo(self, x: float) -> float:
        """Altura externa do estribo a `x` da face (m), dentro dos cobrimentos de cima e da mísula."""
        d, (tang, cos) = self.dados, self._inclinacao
        return d.h - tang * x - d.cobrimento - d.cobrimento / cos

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificacoes) and (self.almofada is None or self.almofada.ok)


def lb_detalhe(fck: float, phi: float) -> float:
    """Ancoragem básica do detalhe (m; NBR 6118, 9.4.2.4) sem o piso de 25φ, que a referência não aplica (D-2252)."""
    return phi / 4.0 * anc.FYK["CA-50"] / anc.GAMA_S / anc.fbd(fck, phi, "CA-50") / 1000.0


def _area(phi: float) -> float:
    return math.pi * phi ** 2 / 400.0                                           # cm²


def texto(v: float, casas: int = 1) -> str:
    t = f"{v:.{casas}f}"
    return (t.rstrip("0").rstrip(".") if casas else t).replace(".", ",")   # sem casas, o zero final é do inteiro (30)


def _validar(d: DadosConsolo) -> None:
    if min(d.b, d.comprimento, d.h_ponta, d.a, d.pilar, d.cobrimento, d.fck) <= 0 or d.h_misula < 0:
        raise ValueError("informe as dimensões do consolo e o fck (maiores que zero)")
    if d.a >= d.comprimento:
        raise ValueError("a carga tem de cair no consolo: a distância a é menor que o comprimento")
    if min(d.fg, d.fq, d.hg, d.hq) < 0 or d.fk <= 0:
        raise ValueError("informe a reação vertical (maior que zero) e as horizontais sem sinal")
    if d.concretagem not in MU:
        raise ValueError(f"tipo de concretagem desconhecido: {d.concretagem}")
    if d.desce < 0 or d.h - d.topo_do_tirante - max(BITOLAS_TIRANTE) / 2000.0 <= 0 or d.b <= 2 * d.cobrimento:
        raise ValueError("o cobrimento não cabe na seção do consolo")
    if d.gama_f <= 0 or d.gama_n < 1 or d.hk_min < 0 or d.s_costura <= 0:
        raise ValueError("γf e o espaçamento da costura são maiores que zero, γn é 1 ou mais e Hk,mín não é negativa")
    if d.pino is not None:
        r = d.pino.phi / 2000.0
        if min(r, d.pino.altura) <= 0 or not r <= d.pino.x <= d.comprimento - r:
            raise ValueError("o pino tem diâmetro e altura maiores que zero e cai dentro do consolo")


def _tirante(d: DadosConsolo, phi: float, fyd: float) -> tuple[str, float, float, float, float]:
    """(tipo, d em m, As,v, Hd/fyd e As,mín em cm²) com a bitola `phi`."""
    util = d.h - d.topo_do_tirante - phi / 2000.0
    vd, hd = d.gama_n * d.gama_f * d.fk, d.gama_n * d.gama_f * d.hk
    razao = d.a / util
    if razao > 1.0 + 1e-9:
        raise ValueError(f"a/d = {texto(razao, 2)} > 1: é viga em balanço, não consolo. Dimensione na calculadora de viga")
    tipo = MUITO_CURTO if razao <= 0.5 + 1e-9 else CURTO
    fator = 0.8 / MU[d.concretagem] if tipo == MUITO_CURTO else 0.1 + razao
    para_cm2 = 10.0 / fyd                                                       # kN / MPa → cm²
    return (tipo, util, fator * vd * para_cm2, hd * para_cm2, 0.04 * d.fck / anc.FYK["CA-50"] * d.b * util * 1e4)


def _escolher_tirante(d: DadosConsolo, fyd: float) -> tuple[int, float]:
    """A menor área que atende; com até 4 barras se der, e as que couberem na largura."""
    opcoes = []
    for phi in BITOLAS_TIRANTE:
        _t, _u, v, h, minimo = _tirante(d, phi, fyd)
        n = max(2, math.ceil((1 - FOLGA_ACO) * max(v + h, minimo) / _area(phi) - 1e-9))
        livre = max(ESPACO_LIVRE, phi / 1000.0)
        cabem = int((d.b - 2 * d.cobrimento + livre) / (phi / 1000.0 + livre) + 1e-9)
        if n <= cabem:
            opcoes.append((n > BARRAS_PREFERIDAS, n * _area(phi), n, phi))
    if not opcoes:
        raise ValueError("o tirante não cabe em uma camada na largura do consolo: aumente b ou h")
    _muitas, _as, n, phi = min(opcoes)
    return n, phi


def _camadas(area: float, faixa: float, s_max: float, bitolas, s_min: float) -> tuple[int, float, float]:
    """(camadas de 2 ramos, φ, s) na `faixa` (m): primeiro o maior espaçamento, depois a menor bitola que atende."""
    n = max(1, math.ceil(faixa / s_max - 1e-9))
    while True:
        for phi in bitolas:
            if 2 * n * _area(phi) >= area - 1e-9:
                return n, phi, faixa / n
        n += 1
        if faixa / n < s_min:
            raise ValueError("a costura não cabe no consolo: aumente b ou h")


def calcular_almofada(p: DadosAlmofada, ng: float, nq: float, hg: float, hq: float) -> ResultadoAlmofada:
    """Almofada simples ou fretada com as reações características (kN)."""
    if min(p.a, p.b, p.h) <= 0 or ng <= 0 or p.dureza not in G_POR_DUREZA:
        raise ValueError("informe as dimensões da almofada, a dureza e a reação permanente")
    g = G_POR_DUREZA[p.dureza] * 1000.0                                         # kN/m²
    area, alt = p.a * p.b, p.altura
    borda = p.cob_l if p.fretada else 0.0
    la, lb = p.a - 2 * borda, p.b - 2 * borda                                   # a área das chapas
    if min(la, lb) <= 0 or (p.fretada and min(p.chapa, p.cob_v) <= 0):
        raise ValueError("as chapas da almofada fretada não cabem no cobrimento informado")
    beta = la * lb / (2 * p.h * (la + lb))
    ug = p.ug + hg * alt / (g * area)                                           # ação lenta: G inteiro
    u = ug + p.uq + hq * alt / (2 * g * area)
    if u >= la:
        raise ValueError("o deslocamento horizontal passa do comprimento da almofada")
    n = ng + nq
    sg, s = ng / ((la - ug) * lb), n / ((la - u) * lb)                         # kN/m²
    tg, t = p.theta_g, p.theta_g + 1.5 * p.theta_q

    def atrito(forca: float) -> float:
        return (0.1 + 0.6 / (forca / area / 1000.0)) * forca

    def cisalhamento(forca: float, h: float, theta: float) -> float:
        return (1.5 * forca / (beta * area) + h / area + g * p.a ** 2 * theta / (2 * alt ** 2)) / 1000.0
    mm = 1000.0
    if p.fretada:
        levanta = p.camadas * 6 * p.h / la * sg / (4 * g * beta ** 2 + 3 * sg)
    else:
        levanta = 2 * p.h / p.a * sg / (10 * g * beta + 2 * sg)
    lista = (
        Verificacao("Tensão de compressão", s / 1000.0, p.sigma_limite, "MPa"),
        Verificacao("Tensão mínima permanente (não deslizar)", sg / 1000.0, 1.0 + p.a / p.b, "MPa", minimo=True),
        Verificacao("Afundamento", s * alt / (4 * g * beta + 3 * s) * mm, 0.15 * alt * mm, "mm"),
        Verificacao("Deslocamento horizontal permanente", ug * mm, 0.5 * alt * mm, "mm"),
        Verificacao("Deslocamento horizontal total", u * mm, 0.7 * alt * mm, "mm"),
        Verificacao("Rotação sem levantar a borda", 1000 * t, 1000 * levanta, "‰ rad"),
        Verificacao("Deslizamento com a carga permanente", hg, atrito(ng), "kN"),
        Verificacao("Deslizamento com a carga total", hg + hq, atrito(n), "kN"),
        Verificacao("Cisalhamento permanente", cisalhamento(ng, hg, tg), 5 * g / 1000.0, "MPa"),
        Verificacao("Cisalhamento total", cisalhamento(ng + 1.5 * nq, hg + 0.5 * hq, t), 5 * g / 1000.0, "MPa"),
        Verificacao("Espessura total", alt * mm, 0.2 * p.a * mm, "mm") if p.fretada else
        Verificacao("Espessura", alt * mm, min(0.2 * min(p.a, p.b), 0.05) * mm, "mm"))
    if p.fretada:
        lista += (Verificacao("Deslocamento só da força horizontal", (hg + hq) * alt / (2 * g * area) * mm, 5.0, "mm"),)
    return ResultadoAlmofada(beta, sg / 1000.0, s / 1000.0, lista)


def calcular(d: DadosConsolo) -> ResultadoConsolo:
    _validar(d)
    fcd = d.fck / anc.GAMA_C
    fyd = min(anc.FYK["CA-50"] / anc.GAMA_S, FYD_MAX)
    n, phi = _escolher_tirante(d, fyd)
    tipo, util, as_v, as_h, as_min = _tirante(d, phi, fyd)
    as_tir = max(as_v + as_h, as_min)
    vd, hd = d.gama_n * d.gama_f * d.fk, d.gama_n * d.gama_f * d.hk
    tau_wd = vd / (d.b * util) / 1000.0
    if tipo == CURTO:
        tau_wu = 0.18 * (1.0 if d.direta else 0.85) * fcd / math.hypot(0.9, d.a / util)
    else:
        rho = n * _area(phi) * 1e-4 / (d.b * util)
        tau_wu = min(3.0 + 0.9 * rho * fyd, 0.27 * (1 - d.fck / 250.0) * fcd, 8.0)
    faixa = 2 * util / 3
    as_cost = max((0.4 if tipo == CURTO else 0.5) * as_v * (d.h - d.cobrimento) / util, 0.0015 * d.b * faixa * 1e4)
    bitolas = tuple(b for b in BITOLAS_COSTURA if b >= d.phi_costura_min - 1e-9) or BITOLAS_COSTURA[-1:]
    camadas, phi_c, _s = _camadas(as_cost, faixa, d.s_costura, bitolas, 0.05)
    s_c = (util - d.cobrimento - (phi + phi_c) / 2000.0) / camadas               # o que sobra abaixo do 1º laço (D-2252)
    as_t, n_t, phi_t, s_t = d.estribos
    lb_nec = anc.lb_nec(d.fck, phi, min(as_tir / (n * _area(phi)), 1.0), 0.7, boa_aderencia=False) / 1000.0
    lb_disp = d.pilar - d.cobrimento
    lb_tir = lb_detalhe(d.fck, phi)
    verificacoes = [
        Verificacao("Biela comprimida", tau_wd, tau_wu, "MPa"),
        Verificacao("Altura na ponta (metade da altura na face)", 100 * d.h_ponta, 50 * d.h, "cm", minimo=True)]
    avisos = []
    if d.hk > d.hg + d.hq + 1e-9:
        avisos.append(f"Força horizontal abaixo do mínimo: usada Hk = {texto(d.hk_min, 3)}·Fk = {texto(d.hk, 1)} kN.")
    if as_min > as_v + as_h:
        avisos.append("O tirante é o da armadura mínima.")
    if n * _area(phi) < as_tir - 1e-9:
        avisos.append(f"Tirante adotado {texto(100 * (1 - n * _area(phi) / as_tir), 1)} % abaixo do calculado: "
                      "aceito até 1 %.")
    if lb_nec > lb_disp + 1e-9 and not d.oposto:            # o passante ancora na barra soldada de cada ponta
        avisos.append(f"Ancoragem do tirante no pilar: com gancho pede {texto(100 * lb_nec, 0)} cm e o pilar tem "
                      f"{texto(100 * lb_disp, 0)} cm; dobre a barra para dentro do pilar e confira o trecho vertical.")
    if not d.direta:
        avisos.append("Carga indireta: falta a armadura de suspensão, que esta calculadora não dimensiona.")
    almofada = None
    if d.almofada is not None:
        p = d.almofada
        almofada = calcular_almofada(p, d.fg, d.fq, d.hg, d.hq)
        # a almofada cabe na mesa do consolo, dentro do tirante e da barra soldada na ponta
        verificacoes += [
            Verificacao("Almofada: largura", 100 * p.b, 100 * (d.b - 2 * d.cobrimento), "cm"),
            Verificacao("Almofada: até a ponta", 100 * (d.a + p.a / 2),
                        100 * (d.comprimento - d.cobrimento - phi / 1000.0), "cm")]
        if d.a - p.a / 2 < 0:
            avisos.append("A almofada passa da face do pilar: aumente a distância a ou diminua a almofada.")
    pino = None
    if d.pino is not None:
        pino = pn.calcular(d.pino, d.comprimento, d.fck, hd, d.hk, d.fk, d.fg)
        if not pino.ok:
            avisos.append(f"Pino ø{texto(d.pino.phi)}: resiste a {texto(pino.rd, 1)} kN e a força horizontal de cálculo é {texto(hd, 1)} kN"
                          + (f", que o atrito da almofada também não segura ({texto(pino.atrito, 1)} kN para {texto(d.hk, 1)} kN)"
                             if pino.atrito > 0 else "") + ". Aumente o diâmetro do pino ou a distância dele à ponta do consolo.")
        if n % 2:
            avisos.append("O tirante tem uma barra no meio da largura, onde passa o pino: desloque-a na montagem.")
    return ResultadoConsolo(d, tipo, util, vd, hd, tau_wd, tau_wu, as_v, as_h, as_min, as_tir, n, phi, as_cost, camadas,
                            phi_c, s_c, as_t, n_t, phi_t, s_t, lb_nec, lb_disp, lb_tir, tuple(verificacoes), almofada,
                            tuple(avisos), pino)
