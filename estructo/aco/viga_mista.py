"""Viga mista biapoiada com a laje de steel deck: NBR 8800:2024, Anexo L. As nervuras atravessam a viga (AS.9g, D-3679 a D-3682) ou correm ao longo
dela (AS.9h, D-3800 a D-3803); sem escora ou escorada, com ou sem contraflecha (AS.9l, D-4120 e D-4121). Sem Qt.

Antes da cura o perfil trabalha sozinho; depois, com a laje, pela interação que os pinos com cabeça dão. Na viga escorada, a laje já trabalha com ela
quando as cargas chegam. Distâncias em m, forças em kN, momentos em
kN·m, tensões em MPa. Os itens são os do índice da norma (L.1 a L.4); no texto do anexo eles aparecem como L.5 a L.8.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import abertura_alma as aa
from estructo.aco import barras as ba
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.laje_mista import GAMA_C, OBRA_ACO, OBRA_VARIAVEL, fragilidade
from estructo.aco.materiais import GAMA_A1, Aco, E
from estructo.aco.secoes import SecaoAco
from estructo.normas import materiais_6118 as mt

GAMA_CS, FU_PINO = 1.25, 415.0                # L.4.2.1.1; ruptura do pino com cabeça (D-3680)
RP_ATRAVESSADA = 0.60                         # L.4.2.1.3 c: o pino do lado fraco da nervura, a favor da segurança
RP_AO_LONGO = 0.75                            # L.4.2.1.3 b2
NERVURA_LARGA = 1.5                           # bF/hF de L.4.2.1.2 a3 e c2
RG = {1: 1.00, 2: 0.85}                       # L.4.2.1.2; três ou mais, 0,70
SEM_ESCORA, COM_ESCORA = 0.85, 1.0            # cp
DA_PERMANENTE, DEGRAU, MINIMA, VAO_COM_CONTRAFLECHA = 0.80, 0.005, 0.020, 7.0      # a contraflecha sugerida (D-4121), em m
FSD = 500 / 1.15
MOMENTO, INTERACAO, OBRA = "Momento da viga mista", "Grau de interação", "Momento do perfil na concretagem"
CORTANTE_OBRA, TENSAO, FLECHA, COSTURA = "Cortante na concretagem", "Tensão na mesa de baixo em serviço", "Flecha da viga mista", "Cisalhamento na laje"


@dataclass(frozen=True)
class Laje:
    """A laje que trabalha com a viga e os pinos dela."""
    b: float                                  # largura efetiva
    tc: float                                 # concreto acima da fôrma
    hf: float
    fck: float
    hef: float                                # altura equivalente (N.3.2.1.3)
    assimetria: float                         # n de L.1.3.4
    nervura: float                            # largura média
    d: float                                  # do pino
    hcs: float                                # altura dele depois de soldado
    linha: int                                # pinos na mesma nervura
    passo: float                              # entre linhas de pinos
    ao_longo: bool = False                    # as nervuras correm ao longo da viga
    alcance: float = 0.0                      # ao longo: do eixo da viga à face do pino mais de fora

    @property
    def altura(self) -> float:
        return self.tc + self.hf

    @property
    def tensao(self) -> float:
        """kN/m²: 0,85·ηc·fcd."""
        return 0.85 * fragilidade(self.fck) * self.fck * 1000 / GAMA_C


@dataclass(frozen=True)
class Plastica:
    a: float
    cad: float
    yp: float
    yc: float
    yt: float
    mrd: float


@dataclass(frozen=True)
class Homogeneizada:
    razao: float                              # n, ou 3n
    inercia: float                            # m⁴, em aço
    y_inferior: float                         # da linha neutra à face de baixo do perfil


@dataclass(frozen=True)
class Obra:
    """Carga num trecho da viga antes da cura, em kN/m nominais."""
    x0: float
    x1: float
    aco: float
    concreto: float
    sobrecarga: float

    @property
    def ultima(self) -> float:
        return OBRA_ACO * self.aco + OBRA_VARIAVEL * (self.concreto + self.sobrecarga)


@dataclass(frozen=True)
class Chegada(Obra):
    """A reação de uma viga que chega em x0, em kN nominais, espalhada em 1 mm. `trava`: ela prende a mesa de lado."""
    trava: bool = True

    @classmethod
    def em(cls, x: float, aco: float, concreto: float, sobrecarga: float, trava: bool = True) -> Chegada:
        return cls(x - 0.0005, x + 0.0005, 1000 * aco, 1000 * concreto, 1000 * sobrecarga, trava)


@dataclass(frozen=True)
class Rara:
    """Uma combinação rara nas estações: momento (kN·m) e descida (m) com a inércia do perfil, do permanente e do variável."""
    m_permanente: np.ndarray
    m_variavel: np.ndarray
    w_permanente: np.ndarray
    w_variavel: np.ndarray


@dataclass
class Resultado:
    verificacoes: list[Verificacao] = field(default_factory=list)
    costura: float = 0.0                      # mm²/m de armadura atravessando a viga
    permanente: float = 0.0                   # m, a maior flecha das cargas permanentes, sem a fluência (δ1 da Figura B.1)
    sugerida: float = 0.0                     # m, a contraflecha sugerida
    notas: list[str] = field(default_factory=list)

    def guardar(self, v: Verificacao) -> None:
        """Fica a pior de cada nome."""
        antes = next((y for y in self.verificacoes if y.nome == v.nome), None)
        if antes is None or v.aproveitamento > antes.aproveitamento:
            self.verificacoes = [y for y in self.verificacoes if y is not antes] + [v]


def fora(s: SecaoAco, aco: Aco, laje: Laje) -> str:
    """Por que esta viga não se calcula como mista; vazio quando se calcula."""
    if s.forma != "I" or s.mesas:
        return "a viga mista aqui é só com perfil I de mesas iguais"
    if ba.altura_plana(s) / s.tw > 3.76 * math.sqrt(E / aco.fy):                    # L.1.1.2 c
        return "a alma do perfil é esbelta para a análise plástica (L.2.3.1.2 não está implementado)"
    if not 20.0 <= laje.fck <= 50.0:
        return "o fck da laje fica fora de 20 a 50 MPa (4.6.3.1)"
    return ""


# --- resistência ----------------------------------------------------------------------------------------------------
def modulo_do_concreto(fck: float) -> float:
    """Secante, 4.6.3.1, com brita de granito ou gnaisse."""
    return 0.85 * mt.eci(fck)


def concreto_inteiro(laje: Laje) -> float:
    return laje.tensao * laje.b * laje.tc


def interacao_completa(s: SecaoAco, aco: Aco, laje: Laje) -> float:
    """Fhd."""
    return min(s.area * aco.fy / GAMA_A1 * 1000, concreto_inteiro(laje))


def resistencia_do_pino(d: float, fck: float, rg: float, rp: float) -> float:
    acs = math.pi * d * d / 4 * 1000
    return min(0.5 * acs * math.sqrt(fck * modulo_do_concreto(fck)), rg * rp * acs * FU_PINO) / GAMA_CS


def por_linha(laje: Laje) -> float:
    """kN da linha de pinos."""
    if laje.ao_longo:
        # a nervura estreita só tem Rg para um pino; com mais, o menor da norma (D-3800)
        rg = 1.00 if laje.nervura >= NERVURA_LARGA * laje.hf - 1e-9 else 0.85 if laje.linha == 1 else 0.70
        return laje.linha * resistencia_do_pino(laje.d, laje.fck, rg, RP_AO_LONGO)
    return laje.linha * resistencia_do_pino(laje.d, laje.fck, RG.get(laje.linha, 0.70), RP_ATRAVESSADA)


def plastica(s: SecaoAco, aco: Aco, laje: Laje, pinos: float) -> Plastica:
    """L.2.3.1.1.1, com a soma `pinos` das resistências entre a seção e o momento nulo. O raio de concordância conta na área e no centro do perfil."""
    fyd = aco.fy / GAMA_A1 * 1000
    ccd = min(pinos, interacao_completa(s, aco, laje))
    a, cad = ccd / (laje.tensao * laje.b), (s.area * fyd - ccd) / 2
    mesa = s.b * s.tf
    comprimida = cad / fyd
    if comprimida <= mesa:
        yp = comprimida / s.b
        yc = yp / 2
    else:
        na_alma = (comprimida - mesa) / s.tw
        yp = s.tf + na_alma
        yc = (mesa * s.tf / 2 + (comprimida - mesa) * (s.tf + na_alma / 2)) / comprimida
    tracionada = s.area - comprimida
    yt = s.h - (s.area * s.h / 2 - comprimida * yc) / tracionada
    return Plastica(a, cad, yp, yc, yt, cad * (s.h - yt - yc) + ccd * (laje.tc - a / 2 + laje.hf + s.h - yt))


def eta_minimo(fy: float, le: float, utilizacao: float, cp: float = SEM_ESCORA) -> float:
    """L.2.3.1.1.2, com mesas iguais; `utilizacao`: MSd/MRd."""
    cr = max(utilizacao, 0.7)
    basico = min(1.0, 1 - E / (580 * fy) * (0.75 - 0.030 * le))
    return min(1.0, max(cp * cr * cr * basico, 0.4 * cr))


# --- serviço --------------------------------------------------------------------------------------------------------
def homogeneizada(s: SecaoAco, laje: Laje, longa: bool) -> Homogeneizada:
    """L.1.2.1: a laje acima da fôrma dividida pela razão modular, três vezes maior nas ações de longa duração, sem o concreto tracionado."""
    n = E / modulo_do_concreto(laje.fck) * (3 if longa else 1)
    b, yg = laje.b / n, laje.altura + s.h / 2
    y = (b * laje.tc ** 2 / 2 + s.area * yg) / (b * laje.tc + s.area)
    if y < laje.tc:
        y = (math.sqrt(s.area ** 2 + 2 * b * s.area * yg) - s.area) / b
        concreto = b * y ** 3 / 3
    else:
        concreto = b * laje.tc ** 3 / 12 + b * laje.tc * (y - laje.tc / 2) ** 2
    return Homogeneizada(n, concreto + s.ix + s.area * (yg - y) ** 2, laje.altura + s.h - y)


def inercia_efetiva(s: SecaoAco, inercia: float, eta: float) -> float:
    return s.ix + math.sqrt(min(eta, 1.0)) * (inercia - s.ix)


def pontos_do_vao(vao: float, cargas, partes: int = 400) -> np.ndarray:
    """As seções da conta: `partes` iguais e onde cada carga começa e acaba."""
    return np.unique(np.clip([*np.linspace(0.0, vao, partes + 1), *(x for a, b, _q in cargas for x in (a, b))], 0.0, vao).round(9))


def biapoiada(vao: float, cargas, ei: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(momento, cortante, descida) em `pontos_do_vao`, com as cargas (x0, x1, kN/m)."""
    x = pontos_do_vao(vao, cargas)
    m, v = np.zeros_like(x), np.zeros_like(x)
    for a, b, q in cargas:
        p, dentro = q * (b - a), np.clip(x - a, 0.0, b - a)
        r = p * (1 - (a + b) / 2 / vao)
        v += r - q * dentro
        m += r * x - q * dentro * (np.maximum(x - a, 0.0) - dentro / 2)

    def integral(f):
        return np.concatenate([[0.0], np.cumsum((f[1:] + f[:-1]) / 2 * np.diff(x))])
    w = -integral(integral(m)) / ei
    return m, v, w - w[-1] * x / vao


def com_contraflecha(flecha, permanente, contraflecha: float, x, vao: float) -> np.ndarray:
    """B.3.2: a flecha menos a contraflecha, uma parábola com o valor dado no meio do vão, até a flecha das cargas permanentes sem a fluência. A peça que
    sobe não a desconta."""
    parabola = contraflecha * 4 * x * (vao - x) / vao ** 2
    return flecha - np.minimum(np.minimum(parabola, np.maximum(permanente, 0.0)), np.maximum(flecha, 0.0))


def atendem(flechas, contraflecha: float, x, vao: float, limite: float) -> bool:
    """`flechas`: [(flecha, a das permanentes)] de cada combinação, em m."""
    return all(np.abs(com_contraflecha(w, p, contraflecha, x, vao)).max() <= limite * (1 + 1e-6) for w, p in flechas)


def contraflecha_sugerida(vao: float, base: float, permanente: float, atende) -> float:
    """D-4121, em m: 80 % da flecha `base`, a que aparece antes de a laje trabalhar com a viga (na escorada, a permanente), de 5 em 5 mm. Se com ela a
    flecha ainda não `atende` (uma função da contraflecha), a menor que atende, até a flecha `permanente` (B.3.2). Zero quando não compensa: vão curto ou menos de 2 cm."""
    def abaixo(v):
        return math.floor(v / DEGRAU + 1e-6) * DEGRAU
    if vao < VAO_COM_CONTRAFLECHA:
        return 0.0
    c = abaixo(DA_PERMANENTE * base)
    c = c if c >= MINIMA - 1e-9 else 0.0
    if atende(c):
        return c
    c = max(c + DEGRAU, MINIMA)
    while c <= permanente + 1e-9 and not atende(c):
        c += DEGRAU
    return round(c, 6) if c <= permanente + 1e-9 else 0.0                          # nem a maior resolve


# --- a viga ---------------------------------------------------------------------------------------------------------
def disposicoes(s: SecaoAco, laje: Laje) -> list[tuple[str, float, float, str]]:
    """(nome, o que se pede, o que há, item), em mm; atende quando há o que se pede. Os máximos entram com o sinal trocado."""
    ht, d = laje.altura, laje.d
    nervura, folga = (50.0 + 4000 * d * (laje.linha - 1), "L.2.6.3 c") if laje.ao_longo else (50.0, "L.2.6.1 b")
    maximo = 8 * ht if laje.ao_longo else min(8 * ht, 0.915)
    lista = [("Altura da nervura (máxima)", -75.0, -laje.hf * 1000, "L.2.6.1 a"), ("Largura da nervura", nervura, laje.nervura * 1000, folga),
             ("Pino acima da fôrma", 40.0, (laje.hcs - laje.hf) * 1000, "L.2.6.1 d"), ("Concreto sobre a fôrma", 50.0, laje.tc * 1000, "L.2.6.1 e"),
             ("Cobrimento do pino", 10.0, (ht - laje.hcs) * 1000, "L.4.1"), ("Altura do pino", 4000 * d, laje.hcs * 1000, "L.4.1"),
             ("Espaçamento dos pinos (mínimo)", 4000 * d, laje.passo * 1000, "L.4.3.4"),
             ("Espaçamento dos pinos (máximo)", -maximo * 1000, -laje.passo * 1000, "L.4.3.3")]
    mesa = max(((laje.linha - 1) * 4 + 1) * d, 2 * laje.alcance)
    if mesa > d + 1e-9:
        lista.append(("Mesa para os pinos da linha", mesa * 1000, s.b * 1000, "L.4.3.4"))
    if mesa - d > s.tw + 1e-9:                                                     # o eixo do pino fora da alma
        lista.append(("Diâmetro do pino fora da alma (máximo)", -2500 * s.tf, -d * 1000, "L.4.4.1"))
    return lista


def _atende(nome: str, pede: float, ha: float, item: str) -> Verificacao:
    pede, ha, maximo = abs(pede), abs(ha), pede < 0
    razao = (ha / pede if maximo else pede / ha) if min(pede, ha) > 0 else math.inf
    return Verificacao(nome, ha if maximo else pede, pede if maximo else ha, "mm", razao, "—", "", None, item)


def _concretagem(s: SecaoAco, aco: Aco, x: np.ndarray, m: np.ndarray, travas, aberturas=()) -> list[tuple[ba.Resistencia, int]]:
    """(a resistência, a seção de maior momento) de cada trecho entre travamentos; sem `travas`, a fôrma trava a viga inteira. `aberturas`: as da alma (D-4404)."""
    if travas is None:
        return [(ba.flexao_x(s, aco, 0.0), int(m.argmax()))]
    saida, cortes = [], sorted({0.0, float(x[-1]), *travas})
    for a, b in zip(cortes, cortes[1:]):
        dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
        pico = float(m[dentro].max())
        cb = ba.fator_cb(pico, *(float(np.interp(a + k * (b - a) / 4, x, m)) for k in (1, 2, 3)))
        saida.append((ba.flexao_x(aa.no_trecho(s, aberturas, a, b), aco, b - a, cb), int(np.where(dentro, m, -1.0).argmax())))
    return saida


def _superficies(s: SecaoAco, laje: Laje) -> list[tuple[float, float]]:
    """(área comprimida entre as seções de corte, área de concreto cortada por metro), em m² e mm²/m (L.1.3.5 e Figura L.2)."""
    if not laje.ao_longo:
        return [(s.b * laje.tc, 2 * laje.hef * 1000)]                               # d-d, sem contar a fôrma nem a armadura longitudinal
    cabeca = 1.6 * laje.d + (laje.linha - 1) * 4 * laje.d
    # e-e ao lado da mesa, sem contar o concreto dentro da nervura, e c-c em volta dos pinos
    return [(s.b * laje.tc, 2 * laje.tc * 1000), (cabeca * laje.hcs, (2 * laje.hcs + cabeca) * 1000)]


def concretagem(s: SecaoAco, aco: Aco, vao: float, obra, travas, aberturas=()) -> list[Verificacao]:
    """A fase de concretagem, só com o perfil, como viga biapoiada."""
    cargas = [(q.x0, q.x1, q.ultima) for q in obra]
    m, v, _w = biapoiada(vao, cargas, 1.0)
    vrd, onde = ba.cortante_y(s, aco), pontos_do_vao(vao, cargas)
    preso, i = max(_concretagem(s, aco, onde, m, travas, aberturas), key=lambda q: m[q[1]] / q[0].rd)
    return [Verificacao(nome, float(valores[i]), rd.rd, un, float(valores[i] / rd.rd), "Concretagem", rd.modo, float(onde[i]), item, rd.passos)
            for nome, valores, i, rd, un, item in ((OBRA, m, i, preso, "kN·m", "L.2.3.2 a"), (CORTANTE_OBRA, abs(v), int(abs(v).argmax()), vrd, "kN", "5.4.3"))]


def na_laje(s: SecaoAco, laje: Laje, completa: float, lados) -> tuple[float, Verificacao]:
    """A laje ao lado da viga: a armadura de costura, que corta os dois lados (As = 2·At), em mm²/m, e o cisalhamento. `lados`: (kN dos pinos, m) entre
    o maior momento e o momento nulo de cada lado."""
    lados, cortes = list(lados), []
    costura = (0.002 if laje.ao_longo else 0.001) * laje.tc * 1e6                   # L.1.3.6
    for comprimida, acv in _superficies(s, laje):
        ablc = comprimida * laje.tensao
        vsd = max((max(0.0, (laje.assimetria * min(q, completa) - ablc) / lm) for q, lm in lados if lm > 1e-6), default=0.0)
        maximo = 0.2 * acv * fragilidade(laje.fck) * laje.fck / GAMA_C
        cortes.append((vsd / maximo, vsd, maximo))
        costura = max(costura, (vsd - 0.6 * acv * 0.7 * mt.resistencia_tracao_media(laje.fck, mt.NORMA_PADRAO) / GAMA_C) / FSD * 1000 / 2)
    razao, vsd, maximo = max(cortes)
    return costura, Verificacao(COSTURA, vsd, maximo, "kN/m", razao, "—", "", None, "L.1.3.4")


def verificar(s: SecaoAco, aco: Aco, laje: Laje, vao: float, linhas, obra, x, nomes, momentos, nomes_raras, raras, psi2: float, limite: float,
              travas=None, escorada: bool = False, contraflecha: float = 0.0, aberturas=()) -> Resultado:
    """`linhas`: abscissas das linhas de pinos; `momentos`: combinação última × estação `x`, positivos com a laje comprimida. `travas`: onde a viga está
    presa de lado na concretagem; None, a fôrma a prende no vão inteiro (L.2.3.2 a).
    `escorada`: o perfil fica sem carga até a cura, e `obra` não conta. `contraflecha`, em m. `aberturas`: as da alma, que na concretagem baixam a flambagem lateral."""
    r, linhas, x = Resultado(), np.sort(np.asarray(linhas, dtype=float)), np.asarray(x, dtype=float)
    momentos = np.maximum(momentos, 0.0)
    cada, completa = por_linha(laje), interacao_completa(s, aco, laje)
    apoiado = ba.flexao_x(s, aco, 0.0)                                              # depois da cura a laje a trava de lado

    def dos_lados(onde: float) -> tuple[float, float]:
        antes = np.searchsorted(linhas, onde - 1e-6)
        return float(antes) * cada, float(len(linhas) - np.searchsorted(linhas, onde + 1e-6)) * cada
    # momento em cada estação, com os pinos que há entre ela e o apoio mais pobre: cobre também o nP de L.4.3.1
    mrd = np.array([p.mrd if (q := min(dos_lados(a))) > 0 and (p := plastica(s, aco, laje, q)) else apoiado.rd for a in x])
    razao = momentos / mrd
    c, k = np.unravel_index(razao.argmax(), razao.shape)
    r.verificacoes.append(Verificacao(MOMENTO, float(momentos[c, k]), float(mrd[k]), "kN·m", float(razao[c, k]), nomes[c], "Plastificação da seção mista",
                                      float(x[k]), "L.2.3.1.1", (ba.Passo("Largura efetiva", laje.b, "m", "L.2.2.1.1"),
                                                                ba.Passo("Pinos até o apoio", min(dos_lados(float(x[k]))), "kN", "L.4.2.1"),
                                                                ba.Passo("Interação completa", completa, "kN", "L.2.3.1.1.2"))))
    c, k = np.unravel_index(momentos.argmax(), momentos.shape)
    lados = dos_lados(float(x[k]))
    eta = min(min(lados) / completa, 1.0)
    minimo = eta_minimo(aco.fy, vao, float(momentos[c, k] / mrd[k]), COM_ESCORA if escorada else SEM_ESCORA)
    r.verificacoes.append(Verificacao(INTERACAO, minimo, eta, "", minimo / eta if eta > 0 else math.inf, nomes[c], "", float(x[k]), "L.2.3.1.1.2"))
    if not escorada:
        r.verificacoes += concretagem(s, aco, vao, obra, travas, aberturas)
    # serviço: antes da cura, só o perfil; depois, o permanente e a parte quase permanente com 3n
    m0, _v, w0 = biapoiada(vao, [(q.x0, q.x1, 0.0 if escorada else q.aco + q.concreto) for q in obra], E * 1000 * s.ix)
    onde = pontos_do_vao(vao, [(q.x0, q.x1, 0.0) for q in obra])
    m0, w0 = np.interp(x, onde, m0), np.interp(x, onde, w0)
    wa, grandes, flechas = s.ix / (s.h / 2), {}, []
    for longa in (True, False):
        h = homogeneizada(s, laje, longa)
        grandes[longa] = (inercia_efetiva(s, h.inercia, eta), wa + math.sqrt(eta) * (h.inercia / h.y_inferior - wa))
    for nome, q in zip(nomes_raras, raras):
        lenta, rapida = np.maximum(q.m_permanente - m0, 0.0) + psi2 * q.m_variavel, (1 - psi2) * q.m_variavel
        tensao = np.maximum(m0 / wa + lenta / grandes[True][1] + rapida / grandes[False][1], 0.0) / 1000
        fixa = np.maximum(q.w_permanente - w0, 0.0)
        lenta, rapida = fixa + psi2 * q.w_variavel, (1 - psi2) * q.w_variavel
        flecha, permanente = w0 + s.ix * (lenta / grandes[True][0] + rapida / grandes[False][0]), w0 + s.ix * fixa / grandes[False][0]
        r.permanente = max(r.permanente, float(permanente.max()))
        flechas.append((flecha, permanente))
        flecha = abs(com_contraflecha(flecha, permanente, contraflecha, x, vao)) * 1000
        r.guardar(_maior(TENSAO, tensao, aco.fy, "MPa", nome, x, "L.2.3.2 b"))
        r.guardar(_maior(FLECHA, flecha, vao / limite * 1000, "mm", nome, x, "L.1.2.3 e Tabela B.1"))
    r.sugerida = contraflecha_sugerida(vao, r.permanente if escorada else float(w0.max()), r.permanente,
                                       lambda c: atendem(flechas, c, x, vao, vao / limite))
    xm = float(x[k])
    r.costura, corte = na_laje(s, laje, completa, zip(lados, (xm, vao - xm)))
    r.verificacoes.append(corte)
    r.verificacoes += [v for v in (_atende(*q) for q in disposicoes(s, laje)) if not v.ok]
    return r


def _maior(nome, valores, limite, unidade, combinacao, x, item) -> Verificacao:
    i = int(np.argmax(valores))
    return Verificacao(nome, float(valores[i]), limite, unidade, float(valores[i] / limite), combinacao, "", float(x[i]), item)
