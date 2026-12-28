"""MET.39c: o cabo de aço dos tirantes flexíveis e os terminais dele. Sem Qt.

Cabo 6×19 com alma de cabo de aço independente (AACI), galvanizado. Carga de ruptura mínima, área metálica, massa e módulo de elasticidade: ISO 2408 e
EN 1993-1-11 (D-4304). Em cada ponta, sapatilho pesado com grampos forjados; embaixo, esticador de garfo e olhal, e em cima, manilha reta, com o pino na chapa
de olhal parafusada na chapa de nó (D-4305). Medidas em mm, no plano de cada peça: x sai do pino para dentro do cabo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

E_DO_CABO = 100_000.0            # MPa, EN 1993-1-11, Tabela 3.1: cabo de pernas com alma de aço
CHEIO_DO_CABO = 0.56             # área metálica sobre a do círculo, EN 1993-1-11, Tabela 2.2
K_DA_RUPTURA = 0.356             # ISO 2408, 6×19 com alma de aço: Fmin = K·d²·R
K_DA_MASSA = 0.400               # kg/m por 100 mm² de d²
KE_DO_GRAMPO = 0.80              # EN 1993-1-11, 6.2: a parte da ruptura que passa num laço com grampos
DENSIDADE, GRAVIDADE = 7.85e-6, 9.80665
POLEGADA, LIBRA = 25.4, 0.45359237
ESTICADOR, MANILHA, LACO = PREFIXOS = ("ES", "MA", "LC")
FORJADO, DA_MANILHA, DO_LACO = "ASTM F1145", "Forjado, grau 6", "Forjado e cabo galvanizado"
FOLGA_DO_PINO = 1.0              # mm, a maior no diâmetro (NBR 8800:2024, 5.2.6)
FRESTA = 0.1                     # mm, do pino desenhado à perna do garfo: o contorno não se fecha sobre ele mesmo


@dataclass(frozen=True)
class Esticador:
    """Garfo e olhal, forjado, ASTM F1145, catálogo Crosby HG-227."""
    nome: str
    abertura: float              # o curso total dos dois lados
    carga: float                 # kN, a de trabalho
    massa: float
    pino: float
    vao: float                   # do garfo
    fundo: float                 # do centro do pino ao fundo do garfo
    fechado: float               # do pino ao apoio do laço no olhal, todo apertado
    olhal: float
    boca: float

    @property
    def montado(self) -> float:
        """Com metade do curso, para apertar e para soltar."""
        return self.fechado + self.abertura / 2


@dataclass(frozen=True)
class Manilha:
    """Reta, forjada, com pino e porca, catálogo Crosby G-2130."""
    nome: str
    carga: float                 # kN, a de trabalho
    massa: float
    vao: float
    pino: float
    fundo: float
    corpo: float
    orelha: float


@dataclass(frozen=True)
class Laco:
    """Sapatilho pesado (Crosby G-414) e grampos forjados (Crosby G-450)."""
    comprido: float              # o sapatilho por dentro
    largo: float
    grossura: float
    canal: float                 # a espessura do fundo do canal
    do_sapatilho: float          # kg
    grampos: int
    volta: float                 # do sapatilho à ponta morta
    torque: float                # N·m
    do_grampo: float             # kg
    base: float                  # do grampo, ao longo do cabo


@dataclass(frozen=True)
class Olhal:
    """A chapa de olhal, parafusada na chapa de nó, com o pino na ponta de fora."""
    t: float
    largura: float
    nariz: float                 # a largura no pino
    ponta: float                 # do centro do pino ao fim dela
    fora: float                  # da borda da chapa de nó ao centro do pino


@dataclass(frozen=True)
class Terminais:
    esticador: Esticador
    manilha: Manilha
    laco: Laco
    olhal: Olhal


def _es(nome: str, abertura: float, carga: float, massa: float, *medidas: float) -> Esticador:
    return Esticador(nome, abertura * POLEGADA, carga * LIBRA * GRAVIDADE / 1000, round(massa * LIBRA, 2), *(round(x * POLEGADA, 1) for x in medidas))


def _ma(nome: str, carga: float, massa: float, *medidas: float) -> Manilha:
    return Manilha(nome, carga * GRAVIDADE, round(massa * LIBRA, 2), *(round(x * POLEGADA, 1) for x in medidas))


def _la(comprido: float, largo: float, grossura: float, canal: float, sapatilho: float, grampos: int, volta: float, torque: float, grampo: float, base: float) -> Laco:
    return Laco(*(round(x * POLEGADA, 1) for x in (comprido, largo, grossura, canal)), round(sapatilho * LIBRA / 100, 3), grampos, 5.0 * math.ceil(volta * POLEGADA / 5),
                5.0 * round(torque * 1.35582 / 5), round(grampo * LIBRA / 100, 3), round(base * POLEGADA, 1))


# diâmetro → os terminais, sempre mais fortes que o cabo de 1770 com grampos. Medidas em polegadas e libras (a manilha, em toneladas), dos catálogos
TERMINAIS = {
    6.4: Terminais(_es('1/2"', 6, 2200, 1.77, .37, .64, 1.07, 13.30, 1.41, .71), _ma('3/8"', 1.0, .33, .66, .44, 1.44, .38, .91),
                   _la(1.62, .88, .41, .06, 7, 2, 4.75, 15, 19, .75), Olhal(8.0, 70.0, 40.0, 25.0, 30.0)),
    8.0: Terminais(_es('5/8"', 6, 3500, 2.98, .50, .79, 1.32, 14.73, 1.80, .88), _ma('1/2"', 2.0, .79, .81, .64, 1.88, .50, 1.19),
                   _la(1.88, 1.06, .50, .08, 14, 2, 5.25, 30, 28, .88), Olhal(8.0, 70.0, 50.0, 30.0, 35.0)),
    9.5: Terminais(_es('3/4"', 6, 5200, 4.51, .63, .97, 1.52, 16.17, 2.09, 1.00), _ma('5/8"', 3.25, 1.68, 1.06, .77, 2.38, .63, 1.50),
                   _la(2.12, 1.12, .63, .11, 23, 2, 6.5, 45, 48, 1.00), Olhal(8.0, 80.0, 60.0, 35.0, 40.0)),
    13.0: Terminais(_es('1"', 6, 10000, 10.0, .88, 1.34, 2.05, 19.03, 3.00, 1.43), _ma('3/4"', 4.75, 2.72, 1.25, .89, 2.81, .75, 1.81),
                    _la(2.75, 1.50, .89, .15, 50, 3, 11.5, 65, 80, 1.19), Olhal(9.5, 90.0, 80.0, 45.0, 45.0)),
    16.0: Terminais(_es('1 1/4"', 12, 15200, 20.9, 1.13, 1.84, 2.82, 28.76, 3.59, 1.82), _ma('7/8"', 6.5, 3.95, 1.44, 1.02, 3.31, .88, 2.09),
                    _la(3.25, 1.75, 1.00, .16, 82, 3, 12, 95, 110, 1.31), Olhal(12.5, 110.0, 100.0, 55.0, 50.0)),
    19.0: Terminais(_es('1 1/2"', 12, 21400, 30.6, 1.38, 2.06, 2.81, 30.50, 4.09, 2.12), _ma('1"', 8.5, 5.66, 1.69, 1.15, 3.75, 1.00, 2.38),
                    _la(3.75, 2.00, 1.22, .22, 157, 4, 18, 130, 142, 1.50), Olhal(12.5, 120.0, 110.0, 65.0, 55.0)),
}
DIAMETROS = tuple(TERMINAIS)


def medida(d: float) -> str:
    return f"{d:g}".replace(".", ",")


def massa(d: float) -> float:
    """kg/m."""
    return K_DA_MASSA * d * d / 100


def area(d: float) -> float:
    """mm², a metálica."""
    return CHEIO_DO_CABO * math.pi * d * d / 4


def ruptura(d: float, classe: float) -> float:
    """kN, a mínima da ISO 2408; `classe`: N/mm², a dos arames."""
    return K_DA_RUPTURA * d * d * classe / 1000


@dataclass(frozen=True)
class Peca:
    """Uma peça comprada pronta: o contorno simplificado no plano dela, com o x do pino da chapa de olhal para dentro do cabo, e os vazios."""
    prefixo: str
    nome: str
    aco: str
    massa: float                 # kg
    grossura: float
    contorno: tuple
    oblongos: tuple = ()         # (x, y, largura, comprimento, ângulo), como os da chapa

    @property
    def cheio(self) -> float:
        """A massa do catálogo sobre a do contorno desenhado."""
        cheia = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(self.contorno, (*self.contorno[1:], self.contorno[0])))) / 2
        vazia = sum(w * (c - w) + math.pi * w * w / 4 for _x, _y, w, c, _g in self.oblongos)
        return self.massa / ((cheia - vazia) * self.grossura * DENSIDADE)


def furo_do_pino(d: float) -> float:
    """mm, na chapa de olhal, em milímetros inteiros."""
    return math.floor(d + FOLGA_DO_PINO + 1e-6)


def _pino(d: float, grossura: float) -> float:
    """A largura desenhada do pino, um retângulo que cabe no furo da chapa de olhal."""
    return 0.97 * math.sqrt(furo_do_pino(d) ** 2 - grossura ** 2)


def _na_volta(largura: float, grossura: float) -> float:
    """Quanto uma peça de `grossura` fica antes do fim de um vazio redondo desta largura."""
    r = largura / 2
    return r - math.sqrt(r * r - grossura * grossura / 4)


def _garfo(q: Esticador, laco: Laco) -> Peca:
    grossura, w = 0.8 * q.pino, 0.8 * q.pino
    p, m = _pino(q.pino, grossura) / 2, q.vao / 2
    janela = 0.9 * q.pino
    h, fora, olho = janela / 2 + 0.55 * q.pino, m + w, q.boca / 2 + w
    volta = _na_volta(q.boca, laco.grossura)
    fim, comeco = q.montado + volta, q.montado + volta - q.olhal
    tras, c = q.pino + 2.0, w / 2
    contorno = ((c - tras, -fora), (q.fundo, -fora), (q.fundo + w, -h), (comeco - w, -h), (comeco, -olho), (fim, -olho), (fim + w, -olho / 2), (fim + w, olho / 2), (fim, olho),
                (comeco, olho), (comeco - w, h), (q.fundo + w, h), (q.fundo, fora), (c - tras, fora), (-tras, fora - c), (-tras, m), (-p, m), (-p, FRESTA - m), (p, FRESTA - m),
                (p, m), (q.fundo, m), (q.fundo, -m), (-tras, -m), (-tras, c - fora))
    a, b = q.fundo + 1.5 * w, comeco - 1.5 * w
    return Peca(ESTICADOR, f"Esticador garfo e olhal {q.nome} × {q.abertura / POLEGADA:.0f}\"", FORJADO, q.massa, grossura, contorno,
                (((a + b) / 2, 0.0, janela, b - a, 0.0), ((comeco + fim) / 2, 0.0, q.boca, q.olhal, 0.0)))


def _manilha(q: Manilha, laco: Laco) -> Peca:
    p, m, w = _pino(q.pino, q.corpo) / 2, q.vao / 2, q.corpo
    fora, c = m + w, min(m, max(m - laco.grossura / 2 - 1.0, 0.0))         # o fundo reto tem a largura do laço
    k = c + w * math.tan(math.pi / 8)                                       # o chanfro de fora paralelo ao de dentro
    contorno = ((-q.orelha / 2, -fora), (q.fundo + w - k, -fora), (q.fundo + w, k - fora), (q.fundo + w, fora - k), (q.fundo + w - k, fora), (-q.orelha / 2, fora), (-q.orelha / 2, m),
                (-p, m), (-p, FRESTA - m), (p, FRESTA - m), (p, m), (q.fundo - c, m), (q.fundo, m - c), (q.fundo, c - m), (q.fundo - c, -m), (p, -m), (-q.orelha / 2, -m))
    # o último trecho de dentro passa rente ao pino, a uma fresta dele
    return Peca(MANILHA, f"Manilha reta {q.nome}", DA_MANILHA, q.massa, q.corpo, contorno)


def _comeco_do_laco(d: float, embaixo: bool) -> float:
    """mm, do pino ao fundo do sapatilho, encostado no olhal do esticador ou no fundo da manilha."""
    t = TERMINAIS[d]
    apoio, barra = (t.esticador.montado, 0.8 * t.esticador.pino) if embaixo else (t.manilha.fundo, t.manilha.corpo)
    return apoio - _na_volta(t.laco.largo, barra)


def _bico(d: float) -> float:
    """mm, do fundo do sapatilho até onde os dois ramos do cabo se juntam."""
    q = TERMINAIS[d].laco
    return q.comprido + 1.5 * (d + q.canal)


def comprimento_do_laco(d: float) -> float:
    """mm, do fundo do sapatilho à ponta morta: daí em diante o cabo é um só."""
    return _bico(d) + TERMINAIS[d].laco.volta


def cabo_no_laco(d: float) -> float:
    """mm de cabo gastos em cada laço, com a volta e a ponta morta."""
    q = TERMINAIS[d].laco
    return 2 * (comprimento_do_laco(d) - q.largo / 2) + math.pi * (q.largo / 2 + q.canal + d / 2)


def _laco(d: float, x0: float) -> Peca:
    q = TERMINAIS[d].laco
    w, r, fim = d + q.canal, q.largo / 2, x0 + comprimento_do_laco(d)
    bico, m = x0 + _bico(d), q.largo / 2 + d + q.canal
    volta = [(x0 + r - m * math.cos(a), m * math.sin(a)) for a in (math.pi / 2 * k / 6 for k in range(-6, 7))]
    baixo, cima, salto = -d / 2, 1.5 * d, 0.6 * d
    centros = [bico + q.base + (fim - bico - 2 * q.base) * k / (q.grampos - 1) for k in range(q.grampos)]
    dente = lambda y, s: [(c + z * q.base / 2, yy) for c in centros for z, yy in ((-1, y), (-1, y + s), (1, y + s), (1, y))]  # noqa: E731
    contorno = [*volta, (x0 + q.comprido - r, m), (bico, cima), *dente(cima, salto), (fim, cima), (fim, baixo), *reversed(dente(baixo, -salto)), (bico, baixo), (x0 + q.comprido - r, -m)]
    total = q.do_sapatilho + q.grampos * q.do_grampo + massa(d) * cabo_no_laco(d) / 1000
    return Peca(LACO, f"Laço do cabo {medida(d)} mm: sapatilho e {q.grampos} grampos", DO_LACO, total, q.grossura, tuple(reversed(contorno)),
                ((x0 + q.comprido / 2, 0.0, q.largo, q.comprido, 0.0),))


@lru_cache
def pecas() -> dict[str, Peca]:
    """As peças compradas, pelo nome que a chapa do modelo guarda («ES 13», «MA 13» e «LC 13»). O laço, a partir do fundo do sapatilho."""
    saida = {}
    for d, t in TERMINAIS.items():
        for p in (_garfo(t.esticador, t.laco), _manilha(t.manilha, t.laco), _laco(d, 0.0)):
            saida[f"{p.prefixo} {medida(d)}"] = p
    return saida


def da_peca(chave: str) -> float:
    """O diâmetro do cabo a que a peça serve."""
    return float(chave.split(" ")[1].replace(",", "."))


@dataclass(frozen=True)
class NaPonta:
    """Um terminal montado, em mm a partir do pino da chapa de olhal."""
    pino: float                  # o diâmetro
    pecas: tuple                 # (chave em `pecas`, onde começa, se fica no plano da chapa de nó)
    fim: float                   # onde o cabo sai do laço

    @property
    def furo(self) -> float:
        return furo_do_pino(self.pino)


def na_ponta(d: float, embaixo: bool) -> NaPonta:
    """O esticador na ponta de baixo, ao alcance da mão, e a manilha na de cima."""
    t, x0, n = TERMINAIS[d], _comeco_do_laco(d, embaixo), medida(d)
    pino, cabeca = (t.esticador.pino, ESTICADOR) if embaixo else (t.manilha.pino, MANILHA)
    return NaPonta(pino, ((f"{cabeca} {n}", 0.0, False), (f"{LACO} {n}", x0, True)), x0 + comprimento_do_laco(d))


def fica_embaixo(sobe: float, ponta: int) -> bool:
    """`sobe`: a componente vertical da direção da ponta para dentro do cabo. No cabo deitado, o esticador vai na ponta inicial."""
    return sobe > 0 if abs(sobe) > 1e-6 else ponta == 0
