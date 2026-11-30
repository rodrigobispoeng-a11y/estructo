"""Detalhamento das armaduras da viga ao longo do vão (padrão do TQS): posições N1, N2, ... com
quantidade, bitola, trecho reto, ganchos e comprimento total, estribos com a forma e o número de
peças, ancoragem nos apoios (9.4 e 18.3.2.4) e o quadro de aço. Função pura, sem Streamlit.

Geometria em cm, com x = 0 na face externa do apoio esquerdo (ou na ponta do balanço). Na viga
de um tramo, as barras longitudinais vão de face externa a face externa dos apoios, descontado o
cobrimento, e terminam em gancho a 90° (decisão D26). Na viga contínua, as barras de cada vão e
de cada apoio são cortadas pelo diagrama decalado de aℓ (18.3.2.3, decisão D31).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc


INFERIOR, SUPERIOR, PELE, ESTRIBO = "inferior", "superior", "pele", "estribo"
DOBRADA = "dobrada"
FURO = "furo"                    # reforço em volta de furos e aberturas (13.2.5.1, D67)
MASSA_LINEAR = 0.006165          # kg/m por mm² de Ø² (aço 7.850 kg/m³)


@dataclass
class Ancoragem:
    """Ancoragem de uma posição tracionada num apoio extremo (9.4.2 e 18.3.2.4)."""
    rotulo: str
    phi: float                   # mm
    boa: bool                    # zona de boa aderência (9.3.1)
    fbd: float                   # kN/cm²
    lb: float                    # cm, comprimento básico
    as_calc: float               # cm², a ancorar
    as_ef: float                 # cm², existente
    alpha: float                 # 0,7 com gancho
    lb_nec: float                # cm
    disponivel: float            # cm, trecho reto dentro do apoio (t − c)
    perna: float                 # cm, perna do gancho adotada
    perna_max: float             # cm, h − 2c
    reto_min: float              # cm, máx(r + 5,5Ø; 6 cm) a partir da face, r = D/2

    @property
    def ok(self) -> bool:
        return (self.disponivel + self.perna >= self.lb_nec - 1e-6
                and self.disponivel >= self.reto_min - 1e-6
                and self.perna <= self.perna_max + 1e-6)


@dataclass
class Posicao:
    n: int                       # número da posição (N1, N2, ...)
    face: str
    qtd: int
    phi: float                   # mm
    reto: float                  # cm, trecho horizontal (medidas externas)
    gancho_e: float              # cm, perna do gancho à esquerda (0 = sem gancho)
    gancho_d: float
    descricao: str
    x0: float = 0.0              # cm, início do trecho reto (a partir da face externa esquerda)

    @property
    def x1(self) -> float:
        return self.x0 + self.reto

    @property
    def comprimento(self) -> float:
        """C (cm): soma das medidas externas, arredondada para cima."""
        return math.ceil(self.reto + self.gancho_e + self.gancho_d - 1e-6)

    def forma(self) -> tuple:
        return (self.face, self.phi, self.comprimento, round(self.reto),
                tuple(sorted((round(self.gancho_e), round(self.gancho_d)))))

    def texto(self) -> str:
        return f"{self.qtd} N{self.n} Ø{_bitola(self.phi)}"


@dataclass
class Estribo:
    n: int
    qtd: int
    phi: float                   # mm
    ramos: int
    s: float                     # cm
    b: float                     # cm, largura externa (bw − 2c)
    h: float                     # cm, altura externa (h − 2c)
    gancho: float                # cm por ponta (135°)
    trecho: float                # cm, comprimento onde os estribos são distribuídos
    x0: float = 0.0              # cm, início do trecho (a partir da face externa esquerda)

    @property
    def comprimento(self) -> float:
        return math.ceil(2 * (self.b + self.h) + 2 * self.gancho - 1e-6)

    def forma(self) -> tuple:
        return (ESTRIBO, self.phi, self.comprimento, self.b, self.h)

    def texto(self) -> str:
        return f"{self.qtd} N{self.n} Ø{_bitola(self.phi)}"


@dataclass
class Dobrada:
    """Um plano de barras dobradas (cavalete, D47): trecho reto em cima, voltado para o apoio,
    trecho inclinado de α e trecho reto embaixo, voltado para o vão. Medidas no eixo das
    barras; y a partir da face inferior da viga."""
    n: int
    qtd: int                     # barras no plano
    phi: float                   # mm
    x_sup: float                 # cm, dobra de cima (a partir da face externa esquerda)
    x_inf: float                 # cm, dobra de baixo
    y_sup: float                 # cm
    y_inf: float                 # cm
    reto_sup: float              # cm, trecho reto de cima (para o lado do apoio)
    reto_inf: float              # cm, trecho reto de baixo (para o vão)
    gancho_sup: float = 0.0      # cm, perna a 90° para baixo na ponta de cima (0 = sem)
    apoio: str = ""

    @property
    def sentido(self) -> int:
        """+1 quando o vão fica à direita (apoio à esquerda); −1 ao contrário."""
        return 1 if self.x_inf >= self.x_sup else -1

    @property
    def inclinado(self) -> float:
        return math.hypot(self.x_inf - self.x_sup, self.y_sup - self.y_inf)

    @property
    def comprimento(self) -> float:
        return math.ceil(self.reto_sup + self.inclinado + self.reto_inf + self.gancho_sup
                         - 1e-6)

    @property
    def x0(self) -> float:
        return min(p[0] for p in self.pontos())

    @property
    def x1(self) -> float:
        return max(p[0] for p in self.pontos())

    def pontos(self) -> list[tuple[float, float]]:
        """Polilinha no eixo da barra, da ponta de cima à de baixo (x, y)."""
        k = self.sentido
        ponta = self.x_sup - k * self.reto_sup
        pts = [(ponta, self.y_sup - self.gancho_sup)] if self.gancho_sup else []
        return pts + [(ponta, self.y_sup), (self.x_sup, self.y_sup), (self.x_inf, self.y_inf),
                      (self.x_inf + k * self.reto_inf, self.y_inf)]

    def forma(self) -> tuple:
        return (DOBRADA, self.phi, self.comprimento, round(self.reto_sup),
                round(self.inclinado), round(self.reto_inf), round(self.gancho_sup))

    def texto(self) -> str:
        return f"{self.qtd} N{self.n} Ø{_bitola(self.phi)}"


@dataclass
class Apoio:
    nome: str
    x: float                     # cm, face esquerda do apoio
    t: float                     # cm, largura na direção da viga


@dataclass
class Corte:
    rotulo: str
    x: float                     # cm, posição na elevação
    # barras: (x a partir da face esquerda, profundidade a partir do topo, Ø, pele)
    barras: list[tuple[float, float, float, bool]] = field(default_factory=list)


@dataclass
class Armacao:
    nome: str
    bw: float
    h: float
    c: float
    apoios: list[Apoio]
    comprimento_total: float     # cm, de face externa a face externa (ou à ponta do balanço)
    vaos_livres: list[float]     # cm, entre as faces dos apoios de cada tramo
    posicoes: list[Posicao]
    estribos: list[Estribo]
    ancoragens: list[Ancoragem]
    avisos: list[str] = field(default_factory=list)
    cortes: list[Corte] = field(default_factory=list)
    # corte das barras pelo diagrama decalado: (posição, trecho, como foi obtido)
    comprimentos: list[tuple[str, str, str]] = field(default_factory=list)
    balanco_e: bool = False      # ponta livre à esquerda
    balanco_d: bool = False
    # furos na elevação (13.2.5.1): (x em cm, z do centro acima da face inferior, dimensão,
    # rótulo, dispensa a verificação)
    furos: list[tuple[float, float, float, str, bool]] = field(default_factory=list)
    # origem de cada tramo para passar do modelo de cargas ao desenho: (x do nó esquerdo no
    # modelo em m, x do mesmo ponto no desenho em cm); usado pela leitura pontual e pela vista 3D
    origens: list[tuple[float, float]] = field(default_factory=list)
    # planos de barras dobradas junto aos apoios (D47)
    dobradas: list[Dobrada] = field(default_factory=list)

    # ---- atalhos da viga de um tramo
    @property
    def estribo(self) -> Estribo:
        return self.estribos[0]

    @property
    def vao_livre(self) -> float:
        return sum(self.vaos_livres)

    @property
    def t_e(self) -> float:
        return 0.0 if self.balanco_e else self.apoios[0].t

    @property
    def t_d(self) -> float:
        return 0.0 if self.balanco_d else self.apoios[-1].t

    @property
    def apoio_e(self) -> str:
        return "ponta livre" if self.balanco_e else self.apoios[0].nome

    @property
    def apoio_d(self) -> str:
        return "ponta livre" if self.balanco_d else self.apoios[-1].nome

    @property
    def secao(self) -> list[tuple[float, float, float, bool]]:
        return self.cortes[0].barras if self.cortes else []

    def x_desenho(self, x: float, k: int = 0) -> float:
        """Abscissa x (m) do modelo de cargas, no tramo k, em cm no desenho (x = 0 na face
        externa esquerda)."""
        x_no, x_d = self.origens[k] if k < len(self.origens) else (0.0, 0.0)
        return x_d + (x - x_no) * 100.0

    def posicao(self, face: str) -> Posicao | None:
        return next((p for p in self.posicoes if p.face == face), None)

    def numerar(self) -> None:
        """N1, N2, ... de cima para baixo e da esquerda para a direita; peças iguais da mesma
        face (bitola, forma e comprimento) ficam com o mesmo número; depois as barras dobradas
        e, no fim, estribos e pele."""
        ordem = {SUPERIOR: 0, INFERIOR: 1, FURO: 2, PELE: 3}
        numeros: dict[tuple, int] = {}
        for p in sorted(self.posicoes, key=lambda p: (ordem[p.face], p.x0)):
            if p.face == PELE:
                continue
            p.n = numeros.setdefault(p.forma(), len(numeros) + 1)
        for b in sorted(self.dobradas, key=lambda b: b.x_sup):
            b.n = numeros.setdefault(b.forma(), len(numeros) + 1)
        for e in sorted(self.estribos, key=lambda e: e.x0):
            e.n = numeros.setdefault(e.forma(), len(numeros) + 1)
        for p in self.posicoes:
            if p.face == PELE:
                p.n = numeros.setdefault(p.forma(), len(numeros) + 1)

    def quadro(self) -> list[tuple[int, float, int, float, float, float]]:
        """(N, Ø mm, quantidade, C cm, comprimento total m, massa kg) de cada posição."""
        por: dict[int, list] = {}
        for p in [*self.posicoes, *self.dobradas, *self.estribos]:
            linha = por.setdefault(p.n, [p.phi, 0, p.comprimento])
            linha[1] += p.qtd
        saida = []
        for num, (phi, qtd, c) in sorted(por.items()):
            tot = qtd * c / 100.0
            saida.append((num, phi, qtd, c, tot, tot * MASSA_LINEAR * phi ** 2))
        return saida

    def resumo(self) -> list[tuple[float, float, float]]:
        """(Ø mm, comprimento m, massa kg) por bitola, sem acréscimo de perdas (D26)."""
        por: dict[float, float] = {}
        for _, phi, _, _, tot, _ in self.quadro():
            por[phi] = por.get(phi, 0.0) + tot
        return [(phi, comp, comp * MASSA_LINEAR * phi ** 2)
                for phi, comp in sorted(por.items())]

    @property
    def massa_total(self) -> float:
        return sum(m for _, _, m in self.resumo())


def _bitola(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


def vao_livre(vao_ef: float, t_e: float, t_d: float, h: float, balanco: bool) -> float:
    """ℓ0 a partir do vão efetivo ℓ = ℓ0 + a1 + a2, ai = mín(ti/2; 0,3h) (14.6.2.4)."""
    a1 = min(t_e / 2.0, 0.3 * h)
    a2 = 0.0 if balanco else min(t_d / 2.0, 0.3 * h)
    return vao_ef - a1 - a2


def boa_aderencia(y_barra: float, h: float) -> bool:
    """9.3.1: horizontais com h < 60 cm até 30 cm acima da face inferior; com h ≥ 60 cm, a
    mais de 30 cm abaixo da face superior (y_barra medido a partir da face inferior)."""
    return y_barra <= 30.0 if h < 60.0 else h - y_barra >= 30.0


def fbd(fctm_mpa: float, gama_c: float, eta1: float, boa: bool, phi: float) -> float:
    """fbd = η1·η2·η3·fctd (9.3.2.1), em kN/cm²."""
    eta2 = 1.0 if boa else 0.7
    return eta1 * eta2 * anc.eta3(phi) * 0.7 * fctm_mpa / gama_c / 10.0


def pino(phi: float, aco: str = "CA-50") -> float:
    """Diâmetro do pino de dobramento dos ganchos, em múltiplos de Ø (Tabela 9.1): 5Ø para
    Ø < 20 mm e 8Ø para Ø ≥ 20 mm no CA-50; 6Ø no CA-60 (fabricado até 10 mm; acima disso,
    por segurança, o mesmo 8Ø do CA-50)."""
    if phi >= 20.0:
        return 8.0
    return 6.0 if aco == "CA-60" else 5.0


def perna_minima(phi: float, aco: str = "CA-50") -> float:
    """Gancho a 90°: ponta reta de 8Ø + raio interno D/2 + Ø, medida externa (9.4.2.3), com o
    pino D da Tabela 9.1, arredondada para cima ao cm. CA-50: 11,5Ø (Ø < 20) ou 13Ø (Ø ≥ 20)."""
    return math.ceil((8.0 + pino(phi, aco) / 2.0 + 1.0) * phi / 10.0 - 1e-6)


def gancho_estribo(phi: float) -> float:
    """Ponta de 135° do estribo: máx(5Ø; 5 cm) + 2,5Ø da dobra (9.4.6.1), por ponta."""
    return max(5.0 * phi / 10.0, 5.0) + 2.5 * phi / 10.0


def lb_basico(phi: float, fbd_: float, fyd: float) -> float:
    """lb = Ø/4·fyd/fbd ≥ 25Ø (9.4.2.4), em cm."""
    p = phi / 10.0
    return max(p / 4.0 * fyd / fbd_, 25.0 * p)


def ancoragem(rotulo: str, phi: float, boa: bool, fbd_: float, fyd: float, as_calc: float,
              as_ef: float, disponivel: float, perna_max: float,
              aco: str = "CA-50") -> Ancoragem:
    """Ancoragem com gancho (α = 0,7) num apoio extremo: a perna completa o lb,nec que o trecho
    reto dentro do apoio não alcança."""
    p = phi / 10.0
    lb = max(p / 4.0 * fyd / fbd_, 25.0 * p)
    lb_min = max(0.3 * lb, 10.0 * p, 10.0)
    alpha = 0.7
    lb_nec = max(alpha * lb * as_calc / as_ef, lb_min) if as_ef else lb_min
    perna = max(perna_minima(phi, aco), math.ceil(lb_nec - disponivel - 1e-6))
    reto_min = max(pino(phi, aco) / 2.0 * p + 5.5 * p, 6.0)     # r + 5,5Ø (18.3.2.4.1)
    return Ancoragem(rotulo, phi, boa, fbd_, lb, as_calc, as_ef, alpha, lb_nec, disponivel,
                     perna, perna_max, reto_min)


def decalar(xs: list[float], ms: list[float], al: list[float], maior: bool = True
            ) -> list[float]:
    """Diagrama decalado de aℓ (18.3.2.3.1): em cada x, o valor mais desfavorável (o maior, ou o
    menor com maior=False) entre x − aℓ e x + aℓ."""
    out = []
    for xi, a in zip(xs, al):
        janela = [m for x, m in zip(xs, ms) if abs(x - xi) <= a + 1e-9]
        out.append(max(janela) if maior else min(janela))
    return out


def cobertura(arm: "Armacao") -> dict | None:
    """Diagrama decalado da envoltória de Md e a capacidade das barras em cada seção (a soma
    de MRd por barra das posições que passam ali: o "degrau" do TQS). None sem o diagrama
    (viga de um tramo com os esforços informados)."""
    dg = getattr(arm, "diagrama", None)
    if not dg:
        return None
    xs, mx, mn, al = dg["x"], dg["m_max"], dg["m_min"], dg["al"]
    dmx = decalar(xs, [max(m, 0.0) for m in mx], al, True)
    dmn = decalar(xs, [min(m, 0.0) for m in mn], al, False)

    def cap(face, x):
        return sum(p.qtd * getattr(p, "mrd_barra", 0.0) for p in arm.posicoes
                   if p.face == face and p.x0 - 1e-6 <= x <= p.x1 + 1e-6)
    return {"x": xs, "m_max": mx, "m_min": mn, "dec_max": dmx, "dec_min": dmn,
            "cap_pos": [cap(INFERIOR, x) for x in xs],
            "cap_neg": [-cap(SUPERIOR, x) for x in xs], "al": dg["al_tramos"]}
