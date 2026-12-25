"""O pilar pré-moldado sozinho na montagem (PRE.13, D-2971): engastado no cálice, com as vigas postas de um lado só. Sem Qt.

Até a capa e as ligações endurecerem as vigas são articuladas, e nada segura o pilar em cima: ele é um balanço com o peso dele, a reação de cada viga
no ponto em que ela assenta e o desaprumo H/400 (NBR 9062:2017, 5.2.3). As vigas chegam uma a uma; por isso são verificados os lados carregados sozinhos e
os pares de lados vizinhos (o pilar de canto). A 2ª ordem é a do balanço, com 0,4·Eci·Ic (Anexo A da NBR 9062 e D-2780).
Unidades: kN, m; fck em MPa. A seção é a retangular b × h, com u ao longo de b e v ao longo de h.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

from estructo.normas.materiais_6118 import eci
from estructo.pilares import peca_unica as pu

RIGIDEZ = 0.4                       # Anexo A da NBR 9062:2017, pilar com ligações articuladas (D-2780)
DESAPRUMO = 400.0                   # NBR 9062:2017, 5.2.3
EXPOENTE = 1.2                      # NBR 6118:2023, 17.2.5.2: interação da flexão oblíqua na seção retangular
PARTES = 60
VOLTAS = 200


@dataclass(frozen=True)
class Carga:
    """A reação de uma viga, sem coeficiente, no ponto (u, v) a partir do centro do pilar e a `s` da base da peça."""
    s: float
    u: float
    v: float
    r: float

    @property
    def lado(self) -> int:
        """0 a 3: o lado do pilar em que ela está, +u, +v, −u, −v; −1 no centro."""
        if max(abs(self.u), abs(self.v)) < 1e-6:
            return -1
        if abs(self.u) >= abs(self.v):
            return 0 if self.u > 0.0 else 2
        return 1 if self.v > 0.0 else 3


@dataclass(frozen=True)
class DadosMontagem:
    b: float
    h: float
    comprimento: float
    embutimento: float
    q: float                        # kN/m, peso próprio
    fck: float
    gama_f: float
    cargas: tuple[Carga, ...] = ()
    fyk: float = 500.0


@dataclass(frozen=True)
class Secao:
    """Os esforços de cálculo de um caso a `s` da base da peça, já com a 2ª ordem."""
    s: float
    n: float
    mu: float
    mv: float


@dataclass(frozen=True)
class Caso:
    lados: tuple[int, ...]
    estavel: bool
    secoes: tuple[Secao, ...] = field(default=())


@dataclass(frozen=True)
class VerificacaoMontagem:
    caso: Caso
    secao: Secao
    mru: float                      # kN·m, resistentes com a normal da seção
    mrv: float
    indice: float

    @property
    def atende(self) -> bool:
        return self.indice <= 1.0 + 1e-9


def balanco(altura: float, ei: float, q: float, cargas, inclinacao: float) -> list[float] | None:
    """Os momentos ao longo do balanço, em `PARTES` + 1 pontos a partir do engaste, em equilíbrio na posição deslocada; None quando ele perde
    a estabilidade. `cargas`: [(altura, força para baixo, excentricidade)]; `q`: peso por metro; `inclinacao`: o desaprumo por metro."""
    dz = altura / PARTES
    zs = [dz * k for k in range(PARTES + 1)]
    pontos = [(z, r, e, min(int(z / dz), PARTES - 1)) for z, r, e in cargas]
    flecha = [0.0] * (PARTES + 1)
    anterior = None
    for _ in range(VOLTAS):
        y = [f + inclinacao * z for f, z in zip(flecha, zs)]
        nas_cargas = [y[k] + (y[k + 1] - y[k]) * (z - zs[k]) / dz for z, _r, _e, k in pontos]
        momentos = [sum(r * (e + yc - y[i]) for (z, r, e, _k), yc in zip(pontos, nas_cargas) if z > zs[i] + 1e-9)
                    + q * sum(((y[k] + y[k + 1]) / 2.0 - y[i]) * dz for k in range(i, PARTES)) for i in range(PARTES + 1)]
        giro, nova = 0.0, [0.0]
        for k in range(PARTES):                             # y'' = M/EI, com M linear no trecho
            a, b = momentos[k] / ei, momentos[k + 1] / ei
            nova.append(nova[-1] + giro * dz + (2.0 * a + b) * dz * dz / 6.0)
            giro += (a + b) * dz / 2.0
        mudou = max(abs(p - w) for p, w in zip(nova, flecha))
        flecha = nova
        if mudou < 1e-7:
            return momentos
        if anterior is not None and mudou > 1.5 * anterior and mudou > altura or not math.isfinite(mudou):
            return None
        anterior = mudou
    return None


def casos(d: DadosMontagem) -> list[Caso]:
    """O pilar sem vigas, cada lado carregado sozinho e cada par de lados vizinhos, com o desaprumo numa direção de cada vez, no sentido que piora."""
    lados = {x.lado for x in d.cargas} - {-1}
    grupos = [()] + [(k,) for k in sorted(lados)] + [(a, b) for a, b in itertools.combinations(sorted(lados), 2) if (b - a) % 2 == 1]
    livre = d.comprimento - d.embutimento
    rigidez = {"u": d.h * d.b ** 3 / 12.0, "v": d.b * d.h ** 3 / 12.0}
    saida = []
    for lado in grupos:
        dele = [(x.s - d.embutimento, d.gama_f * x.r, x.u, x.v) for x in d.cargas if x.lado in (*lado, -1) and x.s > d.embutimento + 1e-6]
        for torto in ("u", "v"):
            m = {}
            for k, eixo in enumerate(("u", "v")):
                cargas = [(min(z, livre), r, uv[k]) for z, r, *uv in dele]
                sentido = -1.0 if sum(r * e for _z, r, e in cargas) < 0.0 else 1.0
                m[eixo] = balanco(livre, RIGIDEZ * eci(d.fck) * 1000.0 * rigidez[eixo], d.gama_f * d.q, cargas,
                                  sentido / DESAPRUMO if eixo == torto else 0.0)
            if None in m.values():
                saida.append(Caso(lado, False))
                continue
            dz = livre / PARTES
            # o pé do balanço e logo abaixo de cada nível de vigas: entre eles o momento cresce para baixo
            indices = sorted({0, *(max(math.ceil(z / dz - 1e-9) - 1, 0) for z, *_x in dele)})
            saida.append(Caso(lado, True, tuple(
                Secao(d.embutimento + i * dz, d.gama_f * d.q * (livre - i * dz) + sum(r for z, r, *_x in dele if z > i * dz + 1e-9),
                      m["u"][i], m["v"][i]) for i in indices)))
    return saida


def verificar(arranjo, dados, estribo_mm: float, d: DadosMontagem, lista: list[Caso]) -> VerificacaoMontagem | None:
    """A pior seção de todos os casos; `dados`: o `peca_unica.DadosPeca`, com o cobrimento. None quando algum caso não é estável."""
    if not all(c.estavel for c in lista):
        return None
    barras = arranjo.barras(d.b, d.h, cobrimento=dados.cobrimento, estribo_mm=estribo_mm)
    na_altura = {"u": (d.h, d.b, [(d.b / 2.0 - x.x, x.area) for x in barras]), "v": (d.b, d.h, [(d.h / 2.0 - x.y, x.area) for x in barras])}
    guardados: dict = {}

    def resistente(eixo: str, n: float) -> float:
        chave = (eixo, round(n, 3))
        if chave not in guardados:
            largura, altura, niveis = na_altura[eixo]
            guardados[chave] = pu.momento_resistente(largura, altura, niveis, d.fck, d.fyk, n)
        return guardados[chave]
    pior = None
    for caso in lista:
        for x in caso.secoes:
            mru, mrv = resistente("u", x.n), resistente("v", x.n)
            if min(mru, mrv) <= 0.0:
                indice = math.inf
            else:
                indice = ((abs(x.mu) / mru) ** EXPOENTE + (abs(x.mv) / mrv) ** EXPOENTE) ** (1.0 / EXPOENTE)
            if pior is None or indice > pior.indice:
                pior = VerificacaoMontagem(caso, x, mru, mrv, indice)
    return pior
