"""Macro da escada metálica reta (AS.5, D-3630 a D-3633): longarinas com patamares, degraus de chapa ou de grade, pé e topo ligados. Sem Qt.

A linha da macro vai do pé, na borda do primeiro espelho, à face da viga de cima. As longarinas e as travessas do patamar são barras do
pórtico; degraus, patamares, chapas de ligação, parafusos e soldas são as peças comuns de `pecas_soldadas`, e a carga delas chega às barras
por metro. Contas em metros; as chapas, em milímetros, como em `geometria.ligacoes_metalicas`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.perfis_metalicos import contorno, perfil

IDEAL = 0.63                             # m: 2e + p, a relação de Blondel; a NBR 9050:2020, 6.8.2, aceita de 0,63 a 0,65
ESPELHOS = (0.10, 0.25)                  # m: fora daqui a macro recusa
PISO_MINIMO = 0.18                       # m
CONFORTO = ((0.16, 0.18), (0.28, 0.32), (0.63, 0.65))      # m: espelho, piso e 2e + p da NBR 9050:2020, 6.8.2
FORMAS = ("U", "Ue", "I")
FOLGA = 0.001                            # m, de cada lado do degrau parafusado
PASSA = 0.01                              # m: quanto a lateral do degrau pode sobrar de cada lado das costas do U, que são lisas
FRENTE_DA_GRADE = 70.0                    # mm
ENTALHE = 0.05                            # m: o canto de trás do último degrau sai, para os parafusos da ligação do topo
BORDA_NO_TOPO = 0.035
DA_BORDA_NO_PE = 35.0                    # mm, do chumbador à borda da placa ou à ponta da cantoneira
SOBRA_NO_PE = 15.0                       # mm de placa além da longarina, para a solda
FOLGA_NO_TOPO = 0.010                    # m, da mesa da viga à ponta da longarina
CORTE = 1e-6                             # m: o corte de esquadria na ponta de quem começa nela precisa de um trecho a tirar
ALEM = 0.60                              # m para lá da ponta, no que se corta
VIES = math.radians(30.0)                # o maior entre a viga do topo e o esquadro da escada (D-3727)
RETA = math.tan(math.radians(0.2))       # abaixo disto a viga está no esquadro
FRESTA = 5.0                             # mm: a que o filete ainda vence na chapa do topo de viés
ACIMA_DO_PISO = 0.010                    # m: a longarina presa por cantoneiras no pé
CANTONEIRA_DO_PE = (170.0, 300.0)         # mm: do menor ao maior comprimento
SOBRE_A_PLACA = 0.005                    # m: do primeiro degrau à placa do pé, ou ao piso
Z = np.array([0.0, 0.0, 1.0])


@dataclass(frozen=True)
class Degrau:
    k: int                               # a que espelho corresponde
    x: float                             # m do pé: a borda, sem o bocel
    comprimento: float
    z: float                             # m do pé: a face de cima
    patamar: bool = False


@dataclass
class Apoio:
    """A viga ou a barra em que a escada chega."""
    id: str
    face: float                          # m do pé
    alma: float                          # onde a chapa soldada encosta; na viga de concreto, a face
    eixo: float
    topo: float                          # cota, m
    fundo: float
    livre: tuple[float, float] = (0.0, 0.0)          # cotas entre as mesas, na face da alma
    aco: bool = True
    tan: float = 0.0                     # do viés: as distâncias acima valem no eixo da escada e crescem isto por m para a esquerda de quem sobe


@dataclass
class Escada:
    """A geometria resolvida, com x a partir do pé e z a partir da cota dele."""
    O: np.ndarray
    d: np.ndarray
    w: np.ndarray                        # para a esquerda de quem sobe
    H: float
    L: float
    n: int
    e: float
    p: float
    degraus: list[Degrau]
    lances: list[int]                    # espelhos de cada um
    alt: float                           # m: altura da frente do degrau
    bocel: float
    largura: float                       # livre
    y0: float                            # do eixo da escada à linha marcada
    apoio: Apoio | None
    nos: list[tuple[float, float]] = field(default_factory=list)               # (x, z) do eixo da longarina
    trechos: list[tuple[str, int]] = field(default_factory=list)               # («lance» ou «patamar», índice)
    partida: Apoio | None = None         # AS.11: a viga em que o lance começa, em vez do pé no piso; o degrau 0 fica no nível dela
    mesa: tuple[float, float] = (0.0, 0.0)                   # m: do eixo da escada ao da longarina e metade da largura dela
    no_pe: float = 0.0                   # m: o que há embaixo do primeiro degrau, com a folga
    recuo: float = 0.0                   # m: do último degrau à face da viga de concreto, para a chapa do topo caber atrás dele

    def inicio(self, g: Degrau) -> float:
        """x em que as laterais do degrau começam: na borda da frente dele ou, no que sai de uma viga, depois da chapa que o prende nela."""
        de = g.x - self.bocel
        if g is self.degraus[0] and self.partida is not None and self.partida.aco:
            return max(de, self.partida.face + FOLGA_NO_TOPO + 2 * BORDA_NO_TOPO + 0.005)
        return de

    @property
    def tan(self) -> float:
        return self.apoio.tan if self.apoio is not None else 0.0

    def tras(self, g: Degrau, y: float = 0.0) -> float:
        """x da borda de trás do degrau a `y` do eixo da escada; o último acompanha a viga de viés e para antes da chapa do topo, na de concreto."""
        fim = g.x + g.comprimento
        return fim + self.largura / 2 * abs(self.tan) + y * self.tan - self.recuo * math.hypot(1.0, self.tan) if g is self.degraus[-1] else fim

    def fundo(self, g: Degrau, lado: int) -> float:
        """x em que a lateral do degrau para de cada lado: na borda de trás dele ou, no último, antes da chapa do topo."""
        fim = self.tras(g, lado * self.largura / 2)
        if g is self.degraus[-1] and self.apoio is not None and self.apoio.aco:
            return min(fim, self.fim_do_aco(lado) - 2 * BORDA_NO_TOPO - 0.005)
        return fim

    def baixo(self, g: Degrau) -> float:
        """A cota de baixo da frente do degrau; a do primeiro não entra na placa do pé."""
        return max(g.z - self.alt, self.no_pe)

    def fim(self, lado: int) -> float:
        """x em que o eixo da longarina chega ao da viga."""
        return self.nos[-1][0] - self.mesa[0] * (abs(self.tan) - lado * self.tan)

    def fim_do_aco(self, lado: int, chapa: float = 0.0) -> float:
        """x em que a longarina acaba: antes da mesa da viga de aço, no esquadro dela; ou no eixo, na face da chapa da viga de concreto, de `chapa` m."""
        q, (y, meia) = self.apoio, self.mesa
        if q.aco:
            return q.face + lado * y * q.tan - meia * abs(q.tan) - FOLGA_NO_TOPO
        return q.face + lado * y * q.tan - chapa * math.hypot(1.0, q.tan)

    @property
    def triangulo(self) -> float:
        """m²: o que o último degrau cresce para acompanhar a viga de viés."""
        return self.largura ** 2 * abs(self.tan) / 2

    def ponto(self, x: float, y: float, z: float) -> np.ndarray:
        """y a partir do eixo da escada."""
        return self.O + x * self.d + (y + self.y0) * self.w + z * Z

    @property
    def rampa(self) -> float:
        return self.e / self.p

    def trecho(self, x: float) -> int:
        """O índice do trecho da longarina em x."""
        return next((i for i, (x1, _z) in enumerate(self.nos[1:]) if x <= x1 + 1e-6), len(self.nos) - 2)

    def eixo(self, x: float) -> float:
        """A altura do eixo da longarina em x."""
        for (x0, z0), (x1, z1) in zip(self.nos, self.nos[1:]):
            if x <= x1 + 1e-9:
                break
        return z0 + (z1 - z0) * (x - x0) / (x1 - x0)

    @property
    def resumo(self) -> str:
        from estructo.unidades import formatar_numero as fn
        m = sum(g.patamar for g in self.degraus)
        texto = (f"{self.n} espelhos de {fn(100 * self.e, 1)} cm, pisos de {fn(100 * self.p, 1)} cm, 2e + p = {fn(100 * (2 * self.e + self.p), 1)} cm"
                 + (f", {m} patamar" + ("es" if m > 1 else "") if m else "")
                 + (f", chegada {fn(math.degrees(math.atan(abs(self.tan))), 1)}° fora do esquadro" if self.tan else "") + ".")
        fora = [nome for nome, x, (a, b) in zip(("o espelho", "o piso", "2e + p"), (self.e, self.p, 2 * self.e + self.p), CONFORTO)
                if not a - 5e-4 <= x <= b + 5e-4]
        return texto + (f" Fora da faixa da NBR 9050: {', '.join(fora)}." if fora else "")


def _lances(n: int, m: int) -> list[int]:
    """Os espelhos de cada lance, com os maiores embaixo."""
    base, resto = divmod(n, m + 1)
    return [base + (k < resto) for k in range(m + 1)]


def _espelhos(v: dict, H: float, corre, patamares: int | None) -> tuple[int, int]:
    """(espelhos, patamares). `corre(n, m)`: o piso do degrau."""
    def serve(n, m) -> bool:
        return n >= 2 * (m + 1) and corre(n, m) >= PISO_MINIMO - 1e-9 and ESPELHOS[0] - 1e-9 <= H / n <= ESPELHOS[1] + 1e-9

    def passa_do_lance(n, m) -> bool:
        return max(_lances(n, m)) * H / n > v["lance_maximo"] + 1e-6
    quais = [v["espelhos"]] if v["espelhos"] else range(2, 400)
    for m in range(40) if patamares is None else (patamares,):
        cabem = [n for n in quais if serve(n, m) and (patamares is not None or not passa_do_lance(n, m))]
        if cabem:
            return min(cabem, key=lambda n: (abs(2 * H / n + corre(n, m) - IDEAL), n)), m
    raise ConjuntoInvalido(f"não cabe escada aqui: o piso passa de {100 * PISO_MINIMO:.0f} cm e o espelho fica entre {100 * ESPELHOS[0]:.0f} e "
                           f"{100 * ESPELHOS[1]:.0f} cm. Afaste o pé, mude os espelhos ou os patamares")


@dataclass
class Lance(cj.ConjuntoMetalico):
    """AS.11: um lance da escada em L ou em U visto como escada reta, para as contas dela. Não entra no edifício."""
    resolvida: Escada | None = None      # None: a macro não fecha mais no modelo de agora
    dona: str = ""                       # id da macro


def escadas_retas(edificio, conjuntos=None) -> list:
    """As macros de escada reta e os lances das que têm giro."""
    saida = []
    for c in edificio.conjuntos_metalicos if conjuntos is None else conjuntos:
        if c.tipo == cj.ESCADA:
            saida.append(c)
        elif c.tipo == cj.ESCADA_LU:
            from estructo.modelo import macros_escada_giro as eg
            saida += eg.lances(c, edificio)
    return saida


def resolver(c, v: dict, edificio=None) -> Escada:
    if isinstance(c, Lance):
        if c.resolvida is None:
            raise ConjuntoInvalido("a escada não fecha mais no modelo de agora: aplique a macro de novo")
        return c.resolvida
    s = tracado(c, v, edificio, _frente(v) / 1000)
    _completar(s, v, v["ultimo"])
    return s


def tracado(c, v: dict, edificio, alt: float) -> Escada:
    """Os espelhos, os degraus e a viga do topo, sem o que depende das longarinas. `alt`: m, a altura da frente do degrau."""
    pe, topo = (np.array(p, float) for p in c.pontos)
    if v["subida"] == cj.PELA_ALTURA:
        topo[2] = pe[2] + v["altura"]
    if topo[2] < pe[2]:
        pe, topo = topo, pe
    H = float(topo[2] - pe[2])
    if H < 0.30:
        raise ConjuntoInvalido("marque o pé e o topo da escada, com pelo menos 30 cm de desnível entre eles")
    d = (topo - pe) * (1.0, 1.0, 0.0)
    L = float(np.linalg.norm(d))
    if L < 0.20:
        raise ConjuntoInvalido("o pé e o topo da escada estão na mesma prumada")
    d /= L
    w = np.array([-d[1], d[0], 0.0])
    larg = v["largura"]
    y0 = {cj.NO_CENTRO: 0.0, cj.NA_ESQUERDA: -larg / 2, cj.NA_DIREITA: larg / 2}[v["linha"]]
    apoio = _apoio(edificio, set(c.barras.values()), topo + y0 * w, d, larg) if edificio is not None else None
    chega = float(topo @ d) + (apoio.face - larg / 2 * abs(apoio.tan) if apoio else 0.0)       # ao longo de d, na origem do edifício; no viés, o canto que chega antes
    patamares = None if v["patamares"] == cj.AUTOMATICO else 0 if v["patamares"] == cj.SEM_PATAMAR else int(v["patamares"])
    ultimo, Lp = v["ultimo"], v["patamar"]
    pisos = (lambda n: n) if ultimo else (lambda n: n - 1)
    if v["medida"] == cj.PELO_PISO:
        n, m = _espelhos(v, H, lambda _n, _m: v["piso"], patamares)
        p = v["piso"]
        L = (pisos(n) - m) * p + m * Lp
        pe = pe + (chega - L - float(pe @ d)) * d                          # a face de cima fica; o pé anda
    else:
        L = chega - float(pe @ d)
        n, m = _espelhos(v, H, lambda n, m: (L - m * Lp) / max(1, pisos(n) - m), patamares)
        p = (L - m * Lp) / (pisos(n) - m)
    if m and Lp <= p + 0.05:
        raise ConjuntoInvalido("o patamar é mais curto que um degrau")
    lances, e = _lances(n, m), H / n
    em = set(np.cumsum(lances)[:-1].tolist())
    degraus, x = [], 0.0
    for k in range(1, pisos(n) + 1):
        comp = Lp if k in em else p
        degraus.append(Degrau(k, x, comp, k * e, k in em))
        x += comp
    s = Escada(pe, d, w, H, L, n, e, p, degraus, lances, alt, v["bocel"], larg, y0, None)
    if apoio is not None:
        muda = float((topo - pe) @ d)
        s.apoio = replace(apoio, face=apoio.face + muda, alma=apoio.alma + muda, eixo=apoio.eixo + muda)
    return s


def _completar(s: Escada, v: dict, ultimo: bool) -> None:
    """O que depende dos perfis e das chapas, e o eixo das longarinas."""
    q = perfil(v["longarina"])
    s.recuo = 0.0 if s.apoio is None or s.apoio.aco else v["t_topo"] / 1000
    s.mesa = s.largura / 2 + _ate_a_alma(q), q.b / 2000
    s.no_pe = -math.inf if s.partida is not None else SOBRE_A_PLACA + _altura_do_pe(v)
    if s.degraus[0].z - s.baixo(s.degraus[0]) < min(s.alt, _frente({**v, "frente": 20.0}) / 1000) - 1e-6:
        raise ConjuntoInvalido("o primeiro degrau não cabe em cima " + ("das cantoneiras do pé: use abas menores ou aumente o espelho" if v["pe"] == cj.COM_CANTONEIRAS
                                                                         else "da placa do pé: diminua o graute ou a placa, ou aumente o espelho"))
    _eixo_da_longarina(s, ultimo)
    if s.tan and not ultimo:                                 # subindo, do lado comprido, ela deixaria o fundo do último degrau embaixo dela: chega em nível (D-3727)
        g, folga = s.degraus[-1], PASSA if q.forma != "I" else -q.tf / 1000
        lado = 1 if s.tan > 0 else -1
        # no I, o miolo do piso passa do recorte e fica ainda sobre a mesa
        fim = s.fundo(g, lado) if q.forma != "I" else max(s.fundo(g, lado), *(s.tras(g, x * s.largura / 2) for x in (-1, 1)))
        if s.baixo(g) < s.eixo(fim) - (q.h / 2000 + folga) * math.hypot(1.0, s.rampa) - 1e-6:
            _eixo_da_longarina(s, True)


def _ate_a_alma(p) -> float:
    """m, do eixo do perfil à face da alma em que o degrau encosta: as costas do U; no I, um lado da alma."""
    return p.b / 2000 if p.forma != "I" else p.tw / 2000


def _piso_do_degrau(v: dict) -> float:
    """mm, da face de cima do degrau à de baixo do piso dele."""
    return _espessura_do_piso(v) + (v["concreto"] if v["degrau"] == cj.BANDEJA else 0.0)


def _espessura_do_piso(v: dict) -> float:
    """mm, do que resiste: na bandeja, sem o concreto."""
    return v["prancha"] if v["degrau"] == cj.DE_MADEIRA else _piso_do_patamar(v)


def _piso_do_patamar(v: dict) -> float:
    """mm. O da escada de madeira é de chapa (D-4345)."""
    return ps.altura_da_grade(v["grade"]) if v["degrau"] == cj.DE_GRADE else v["espessura"]


def _frente(v: dict) -> float:
    """mm: a pedida ou a que deixa o parafuso passar por baixo do piso com 1,25 ø até as bordas. Na grade as frentes levam quase toda a carga
    concentrada, e a altura não desce de 70 mm."""
    if dg.tem_cantoneiras(v):                                # a frente cobre a aba da cantoneira
        minima = _acima(_piso_do_degrau(v) + dg.cantoneira(v)[0].b)
        return minima if v["degrau"] in (cj.DE_MADEIRA, cj.BANDEJA) else max(v["frente"], minima)
    if v["degrau"] == cj.BANDEJA:
        return _piso_do_degrau(v)
    if v["prender"] != cj.PARAFUSADO:
        return max(v["frente"], FRENTE_DA_GRADE if v["degrau"] == cj.DE_GRADE else 0.0)
    from estructo.aco.fabricacao import PARAFUSOS
    minima = FRENTE_DA_GRADE if v["degrau"] == cj.DE_GRADE else 0.0
    return max(v["frente"], minima, _acima(_piso_do_degrau(v) + 2.5 * PARAFUSOS[v["diametro"]][0]))


def _eixo_da_longarina(s: Escada, em_nivel: bool) -> None:
    """O eixo passa pelo meio do degrau: no lance, na inclinação dele; no patamar e no degrau no nível do piso, em nível."""
    u0, meia, fim = (s.p - s.bocel) / 2, s.alt / 2, s.apoio.eixo + s.mesa[0] * abs(s.tan) if s.apoio else s.L          # no viés, a mais comprida
    pe = u0 - (s.e - meia) / s.rampa
    s.nos = [(pe, 0.0) if s.partida is None else (s.partida.eixo, (s.partida.eixo - pe) * s.rampa)]
    s.trechos = [("lance", 0)]
    k = 0
    for g in s.degraus:
        if g.patamar:
            s.nos += [(g.x + u0, g.z - meia), (g.x + g.comprimento + u0 - s.p, g.z - meia)]
            s.trechos += [("patamar", k), ("lance", k + 1)]
            k += 1
    if em_nivel:
        g = s.degraus[-1]
        s.nos += [(g.x + u0, g.z - meia), (fim, g.z - meia)]
        s.trechos.append(("chegada", 0))
    else:
        s.nos.append((fim, s.H - meia + (fim - s.L - u0) * s.rampa))


# --- a viga de cima -------------------------------------------------------------------------------------------------
def _apoio(edificio, minhas: set, topo, d, larg: float, vies: float = VIES, alcance: float = 0.0) -> Apoio | None:
    """A viga ou barra horizontal em que o ponto do topo cai ou encosta, até `vies` radianos fora do esquadro. As distâncias saem do ponto marcado. Com
    `alcance` (m), vale também a mais perto dele até essa distância, para a frente ou para trás."""
    from shapely.geometry import LineString, Polygon

    from estructo.geometria.pecas_de_aco import prismas
    from estructo.geometria.solidos import solidos_da_viga
    raio = LineString([(topo - (1.5 + alcance) * d)[:2], (topo + (1.5 + alcance) * d)[:2]])
    achados, w = [], np.array([-d[1], d[0]])

    def da_face(contorno, t: float) -> float:
        """A tangente do ângulo da face que o raio encontra em `t` com o esquadro da escada."""
        p = (np.array(contorno, float) - topo[:2]) @ np.column_stack([d[:2], w])
        p, proximo = p[:, ::-1], np.roll(p[:, ::-1], -1, axis=0)              # (de través, ao longo)
        cortam = [((b[1] - a[1]) / (b[0] - a[0]), a) for a, b in zip(p, proximo) if min(a[0], b[0]) <= 1e-9 and max(a[0], b[0]) >= -1e-9 and abs(b[0] - a[0]) > 1e-9]
        tan = min(((abs(a[1] - a[0] * m - t), m) for m, a in cortam), default=(0.0, math.inf))[1]
        return 0.0 if abs(tan) < RETA else float(tan)

    def tentar(ident, contorno, z0, z1, aco):
        corte = Polygon(contorno).intersection(raio)
        if corte.is_empty or corte.geom_type != "LineString" or corte.length < 1e-3:
            return
        t = sorted(float((np.array(q) - topo[:2]) @ d[:2]) for q in corte.coords)
        if t[0] - 0.05 - alcance <= 0.0 <= t[-1] + 0.05 + alcance and z1 - 0.10 <= topo[2] <= z1 + 0.35 and abs(tan := da_face(contorno, t[0])) <= math.tan(vies) + 1e-6:
            achados.append((abs(topo[2] - z1), abs(t[0]), ident, t[0], t[-1], z0, z1, aco, tan))
    for pav in edificio.pavimentos:
        for viga in pav.vigas:
            if not any(math.dist(topo[:2], q[:2]) < 60.0 for q in viga.pontos):
                continue
            for q in solidos_da_viga(edificio, viga, pav.id):
                tentar(viga.id, q.contorno, q.z0, q.z1, bool(viga.perfil))
    for b in edificio.barras_metalicas:
        if b.id in minhas or b.funcao in bm.DA_ESCADA or b.funcao in bm.FORA_DO_PORTICO or abs(b.fim[2] - b.inicio[2]) > 0.01 * b.comprimento:
            continue
        p = perfil(b.perfil)
        (_x, lado, _a), a, c = bm.eixos_locais(b.inicio, b.fim), np.array(b.inicio[:2]), np.array(b.fim[:2])
        meia = np.array(lado[:2]) * p.b / 2000
        tentar(b.id, [a - meia, c - meia, c + meia, a + meia], b.inicio[2] - p.h / 2000, b.inicio[2] + p.h / 2000, True)
    if not achados:
        return None
    _z, _t, ident, face, fim, z0, z1, aco, tan = min(achados)
    saida = Apoio(ident, face, face, (face + fim) / 2, z1, z0, (z0, z1), aco, tan)
    if aco:
        meio = topo + (face - 0.05) * d
        q = next((q for q in prismas(edificio, {ident}, inteiras=True) if q.trechos((*meio[:2], (z0 + z1) / 2), d)), None)
        if q is None:
            return None
        saida.alma = face - 0.05 + q.trechos((*meio[:2], (z0 + z1) / 2), d)[0][0]
        p = perfil(q.nome)
        if saida.alma > face + 0.004:
            saida.livre = (z0 + p.tf / 1000, z1 - p.tf / 1000)
    return saida


# --- as peças -------------------------------------------------------------------------------------------------------
def escada(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    s, saida = resolver(c, v, edificio), _Barras()
    saida.feito, saida.resumo = Feito(), s.resumo
    saida.feito.de_fora = {s.apoio.id} if s.apoio is not None and s.apoio.aco else set()                   # a chapa do topo se solda na viga
    try:
        _montar(s, v, saida)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    saida.resumo += texto_do_concreto(saida.feito.chapas.values())
    return saida


def _montar(s: Escada, v: dict, saida: _Barras) -> None:
    f, p = saida.feito, perfil(v["longarina"])
    if p.forma not in FORMAS:
        raise ConjuntoInvalido("Longarinas: use um perfil U, U enrijecido ou I")
    cos = s.p / math.hypot(s.e, s.p)
    seno = s.rampa * cos
    util = (p.h - (2 * p.tf if p.forma == "I" else 0.0)) / 1000
    if v["degrau"] == cj.DOBRADO and s.bocel < 2 * v["espessura"] / 1000 - 1e-9:             # o espelho sobe por trás da frente do degrau de cima
        raise ConjuntoInvalido(f"a chapa dobrada pede bocel de pelo menos {2 * v['espessura']:.1f} mm, duas vezes a espessura".replace(".", ","))
    pede = (s.p + s.bocel) * seno + s.alt * cos
    if pede > util + (2 * PASSA if p.forma != "I" else 0.0) + 1e-6:
        raise ConjuntoInvalido(f"o degrau pede {1000 * pede:.0f} mm de longarina e o {v['longarina']} tem {1000 * util:.0f}: use um perfil mais alto")
    if s.apoio is not None and s.apoio.aco and v["t_topo"] * abs(s.tan) > FRESTA + 1e-6:        # cortada no esquadro, ela encosta por uma quina e abre do outro lado
        raise ConjuntoInvalido(f"com este viés, a chapa do topo tem de ter até {FRESTA / abs(s.tan):.1f} mm".replace(".", ","))
    lados = (("E", 1, 0.0), ("D", -1, math.pi if p.forma != "I" else 0.0))
    y = s.mesa[0]
    _degraus(s, v, f)
    cargas = _cargas(s, v, f)
    travessas = _patamares(s, v, saida, y)
    ultimo = len(s.trechos)
    for letra, lado, giro in lados:
        chaves = []
        for i, ((x0, z0), (x1, z1)) in enumerate(zip(s.nos, s.nos[1:]), 1):
            if i == ultimo:
                x1, z1 = s.fim(lado), s.eixo(s.fim(lado))
            a, b, chave = s.ponto(x0, lado * y, z0), s.ponto(x1, lado * y, z1), f"L{letra}{i}"
            g, q = cargas.get((*s.trechos[i - 1], lado), (0.0, 0.0))
            saida.por(chave, a, b, v["longarina"], bm.LONGARINA_DE_ESCADA, (i == 1, i == ultimo), carga_permanente=round(g / math.dist(a, b), 6),
                      carga_variavel=round(q / math.dist(a, b), 6))
            if chave not in saida:
                raise ConjuntoInvalido("um trecho da longarina ficou curto demais: mude o último degrau ou o topo")
            saida[chave].angulo = giro
            chaves.append(chave)
        for i, (de, para) in enumerate(zip(chaves, chaves[1:]), 1):          # a esquadria no meio do ângulo
            J, u1, u2 = np.array(saida[de].fim), _rumo(saida[de]), _rumo(saida[para])
            n = (u1 + u2) / np.linalg.norm(u1 + u2)
            f.cortar(de, J, J + ALEM * u1, n)
            f.cortar(para, J + CORTE * u2, J - ALEM * u2, n)
            f.soldar(f"SE{letra}{i}", de, [para], {"perna": 0.0, "lados": ps.CONTORNO})
        _prender_degraus(s, v, saida, letra, lado, chaves)
        for i, ks in travessas.items():
            f.soldar(f"ST{letra}{i + 1}", chaves[i], ks, {"perna": 0.0, "lados": ps.CONTORNO}, ps.OBRA)
        if s.partida is None:
            _pe(s, v, f, p, chaves[0], letra, lado * y, _rumo(saida[chaves[0]]), giro)
        else:
            _na_viga(s, v, f, saida, p, chaves[0], letra, lado, y, s.partida, -1)
        if s.apoio is not None:
            _na_viga(s, v, f, saida, p, chaves[-1], letra, lado, y, s.apoio, 1)
    if s.apoio is None:
        saida.avisos.append(f"nenhuma viga no topo, até {math.degrees(VIES):.0f}° fora do esquadro: a longarina ficou solta ali.")


def _rumo(b) -> np.ndarray:
    u = np.array(b.fim, float) - np.array(b.inicio, float)
    return u / np.linalg.norm(u)


def _tira(f, chave: str, s: Escada, x0: float, x1: float, y0: float, y1: float, z: float, t: float, aco: str, grade: str = "",
          patamar: bool = False) -> None:
    """Chapa deitada com a face de cima em `z`. A grade tem as barras portantes de longarina a longarina no degrau e, no patamar, de travessa a
    travessa."""
    O = s.ponto(x0, y0, z - t / 2000)
    f.chapa(chave, O, *((s.d, s.w, _ret(x1 - x0, y1 - y0)) if patamar else (s.w, s.d, _ret(y1 - y0, x1 - x0))), t, aco)
    f.chapas[chave].grade = grade


def _ret(a: float, b: float) -> list:
    return [(0.0, 0.0), (1000 * a, 0.0), (1000 * a, 1000 * b), (0.0, 1000 * b)]


def _degraus(s: Escada, v: dict, f) -> None:
    grade = v["degrau"] == cj.DE_GRADE
    parafusado, cantoneiras = v["prender"] == cj.PARAFUSADO, dg.tem_cantoneiras(v)
    bandeja = v["degrau"] == cj.BANDEJA
    fechado = parafusado or cantoneiras and grade                # as chapas em pé se soldam na lateral ou na cantoneira
    tl = v["t_lateral"] if parafusado else 0.0
    if s.alt < _piso_do_degrau(v) / 1000 + 0.010 and not bandeja:
        raise ConjuntoInvalido("a frente do degrau é mais baixa que o piso dele")

    def laterais(g, nome, inicio, fundos, baixo) -> list[str]:
        for sufixo, lado, fundo in (("E", 1, fundos[1]), ("D", -1, fundos[0])):
            fundo = min(fundo, s.tras(g, lado * (s.largura / 2 - FOLGA - tl / 1000)))          # cortada no esquadro, a quina de dentro não passa do fundo do degrau
            f.chapa(nome + sufixo, s.ponto(inicio, lado * (s.largura / 2 - FOLGA - tl / 2000), baixo), s.d, Z, _ret(fundo - inicio, g.z - baixo), tl, v["aco"])
        return [nome + "E", nome + "D"]
    for g in s.degraus:
        t, prancha = _piso_do_patamar(v) if g.patamar else _piso_do_degrau(v), v["degrau"] == cj.DE_MADEIRA and not g.patamar
        folga = FOLGA + tl / 1000 if (parafusado or cantoneiras) and not g.patamar else 0.0
        y0, y1, nome = -s.largura / 2 + folga, s.largura / 2 - folga, f"{'PT' if g.patamar else 'DG'}{g.k}"
        tf = v["espessura"]
        x0, x1 = g.x - s.bocel, g.x + g.comprimento
        # na grade as frentes sobem até o piso, dos dois lados dela
        a, b, cima = (x0 + tf / 1000, x1 - tf / 1000, g.z) if grade else (x0, x1, g.z - t / 1000)
        fundos = [s.fundo(g, lado) for lado in (-1, 1)]                 # à direita, à esquerda
        tras, tan = [s.tras(g, y) for y in (y0, y1)], s.tan if g is s.degraus[-1] else 0.0
        canto = ENTALHE if fundos[0] < s.tras(g, -s.largura / 2) - 1e-6 else 0.0
        inicio = s.inicio(g)
        na_frente = ENTALHE if inicio > x0 + 1e-6 else 0.0
        if na_frente and min(fundos) - inicio < 0.12:
            raise ConjuntoInvalido("o degrau no nível do patamar é curto para a ligação do lance")
        if canto and min(fundos) - x0 < 0.12:
            raise ConjuntoInvalido("o último degrau é curto para a ligação do topo" + (
                ": a viga está muito fora do esquadro para esta largura; estreite a escada ou aumente o piso do degrau" if s.tan else ""))
        das_cantoneiras = dg.por_cantoneiras(s, v, f, g, t) if cantoneiras and not g.patamar else []
        if dg.dobrado(s, v, g):
            dg.dobrar(s, v, f, g, y0, y1)
            dg.com_relevo(f.chapas[nome], v)
            if parafusado:
                juntas = laterais(g, nome, inicio, fundos, s.baixo(g))
                f.soldar("S" + nome, nome, juntas, {"perna": _perna(v), "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
            continue
        cheia = v["concreto"] if bandeja and not g.patamar else 0.0
        _tira(f, nome, s, a, b, y0, y1, g.z - cheia / 1000, t - cheia, dg.material(v) if prancha else v["aco"], v["grade"] if grade else "", g.patamar)
        if canto or tan or na_frente or s.recuo and g is s.degraus[-1]:
            c, k = y1 - y0, canto
            borda = [q - (x1 - b) * math.hypot(1.0, tan) for q in tras]  # a do piso, atrás; na grade, antes da chapa
            pontas = [(c, fundos[1]), (c - k, fundos[1]), (c - k, borda[1] - k * tan), (k, borda[0] + k * tan), (k, fundos[0]), (0.0, fundos[0])]
            if not canto:
                pontas = [(c, borda[1]), (0.0, borda[0])]
            q = na_frente
            de = [(0.0, inicio), (q, inicio), (q, a), (c - q, a), (c - q, inicio), (c, inicio)] if q else [(0.0, a), (c, a)]
            f.chapas[nome].contorno = [(round(x, 7), round(y - a, 7)) for x, y in (*de, *pontas)]
        if prancha:
            continue
        dg.com_relevo(f.chapas[nome], v)
        juntas, baixo = [], s.baixo(g)
        if cheia:                                            # as chapas em pé sobem do piso ao alto do concreto
            dg.encher(v, f.chapas[nome])
            baixo, cima = g.z - cheia / 1000, g.z

        def em_pe(sufixo, da_direita, da_esquerda, fora, alto):
            """Uma chapa de lado a lado, com a face de trás entre os dois x, um em cada ponta do degrau, e `fora` m a menos em cada uma."""
            p, q = (s.ponto(x, y, baixo) for x, y in ((da_direita, y0), (da_esquerda, y1)))
            comp, vies = float(np.linalg.norm(q - p)), tf / 1000 * (da_esquerda - da_direita) / (y1 - y0)
            u = (q - p) / comp
            # de viés, a quina da frente entraria na lateral: a chapa, cortada no esquadro, encosta por ela
            a, b = (fora * comp / (y1 - y0) if fora else max(0.0, sinal * vies) for sinal in (-1.0, 1.0))
            f.chapa(nome + sufixo, p + a * u + tf / 2000 * np.cross(u, Z) * -1.0, u, Z, _ret(comp - a - b, alto), tf, v["aco"])
            juntas.append(nome + sufixo)
        em_pe("F", x0 + tf / 1000, x0 + tf / 1000, na_frente, cima - baixo)
        em_pe("T", *tras, canto, cima - baixo)
        if (fechado or cheia) and canto or na_frente and (fechado or grade or cheia):                          # a traseira, ou a da frente, não chega às laterais: outra fecha o degrau ali
            em_pe("R", *(fundos if canto else (inicio + tf / 1000,) * 2), 0.0, cima - baixo if cheia else g.z - t / 1000 - baixo)
        if parafusado and not g.patamar:
            juntas += laterais(g, nome, inicio, fundos, baixo)
        if grade:
            juntas += das_cantoneiras
        if v["degrau"] == cj.DOBRADO and g is not s.degraus[-1]:
            juntas.append(dg.por_espelho(s, v, f, g, y0, y1))
        f.soldar("S" + nome, nome, juntas, {"perna": _perna(v), "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
        if fechado and not g.patamar:                                    # sem isto a lateral trabalha em balanço, só presa ao piso (D-3723)
            for lado in "ED":
                f.soldar(f"SL{g.k}{lado}", nome + lado, [nome + x for x in ("FR" if canto else "RT" if na_frente else "FT")], {"perna": _perna(v), "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
    if v["degrau"] == cj.DOBRADO:
        dg.fechar_espelhos(s, v, f, _perna(v))


def _perna(v: dict, na_longarina: bool = False) -> float:
    """mm: os filetes do degrau levam o que a chapa escoando manda (D-3723), e não só a perna mínima; soldado direto na longarina, a espessura dela."""
    from estructo.aco.ligacoes import perna_minima
    minima, pedida = perna_minima(v["espessura"]), math.ceil((1.0 if na_longarina else 0.75) * v["espessura"] - 1e-9)
    if v["degrau"] == cj.DE_GRADE:                                       # as portantes, mais finas, não acompanham
        pedida = min(pedida, math.floor(ps.medidas_da_grade(v["grade"])[1]))
    return max(minima, pedida)


def _cargas(s: Escada, v: dict, f) -> dict:
    """(tipo, índice, lado) do trecho → (permanente, variável) em kN na barra dele: a metade do que está nos degraus. O triângulo do último degrau, na chegada de viés,
    vai em dois terços à longarina mais comprida."""
    saida, k = {}, 0
    for g in s.degraus:
        if g.patamar:
            k += 1
            continue
        nome = f"DG{g.k}"
        area = g.comprimento * s.largura
        fixa = peso([c for n, c in f.chapas.items() if n == nome or n[:-1] == nome and n[-1] in dg.SUFIXOS]) + area * v["permanente"]
        for lado in (1, -1):
            antes = saida.get(("lance", k, lado), (0.0, 0.0))
            a_mais = s.triangulo * (2 if lado * s.tan > 0 else 1) / 3 if g is s.degraus[-1] else 0.0
            saida[("lance", k, lado)] = (antes[0] + fixa / 2 + a_mais * v["permanente"], antes[1] + (area / 2 + a_mais) * v["variavel"])
    return saida


def texto_do_concreto(chapas) -> str:
    from estructo.unidades import formatar_numero as fn
    volume = sum(c.volume_de_concreto for c in chapas)
    return f" Concreto das bandejas: {fn(volume, 3)} m³." if volume else ""


CONCRETO = 25.0                          # kN/m³, do enchimento da bandeja (NBR 6120:2019, Tabela 1: concreto armado)


def peso(chapas) -> float:
    """kN, com o concreto das bandejas."""
    from estructo.aco.materiais import PESO_ESPECIFICO
    chapas = list(chapas)
    return sum(c.area * c.espessura / 1000 * c.cheio for c in chapas) * PESO_ESPECIFICO + sum(c.volume_de_concreto for c in chapas) * CONCRETO


def _patamares(s: Escada, v: dict, saida: _Barras, y: float) -> dict[int, list[str]]:
    """Trecho da longarina → as travessas que chegam nele e levam o piso do patamar."""
    f, p, feitas = saida.feito, perfil(v["travessa"]), {}
    if p.forma == "L":
        raise ConjuntoInvalido("Travessas do patamar: use um perfil U, I ou tubo")
    for i, (tipo, k) in enumerate(s.trechos):
        if tipo != "patamar":
            continue
        g = [g for g in s.degraus if g.patamar][k]
        piso = f.chapas[f"PT{g.k}"].espessura / 1000
        meia, z = p.b / 2000, g.z - piso - p.h / 2000
        x0, x1 = g.x + meia, s.nos[i + 1][0] - meia
        if x1 - x0 < 0.05:
            raise ConjuntoInvalido("o patamar é curto para as travessas: aumente o comprimento dele")
        baixo = (perfil(v["longarina"]).h / 2000) * math.hypot(1.0, s.rampa)
        if z - p.h / 2000 < min(s.eixo(x0), s.eixo(x1)) - baixo:
            raise ConjuntoInvalido("a travessa do patamar passa por baixo da longarina: use uma mais baixa")
        n = max(2, cj._partes(x1 - x0, v["vao_piso"]) + 1)  # noqa: SLF001
        xs = [x0 + (x1 - x0) * j / (n - 1) for j in range(n)]
        limites = [g.x, *((a + b) / 2 for a, b in zip(xs, xs[1:])), g.x + g.comprimento]
        fixa = peso([f.chapas[k] for t in ("", "F", "T", "S") if (k := f"PT{g.k}{t}") in f.chapas]) / g.comprimento / s.largura + v["permanente"]
        chaves = []
        for j, (x, a, b) in enumerate(zip(xs, limites, limites[1:]), 1):
            chave, h = f"T{g.k}.{j}", s.eixo(x)
            A, B = s.ponto(x, -y, h), s.ponto(x, y, h)
            faixa = (b - a) * s.largura / (2 * y)                 # a barra vai de eixo a eixo e a carga, só na largura livre
            saida.por(chave, A, B, v["travessa"], bm.TRAVESSA_DE_ESCADA, carga_permanente=round(faixa * fixa, 6),
                      carga_variavel=round(faixa * v["variavel"], 6))
            for ponta, fora in ((0, -1), (1, 1)):
                f.desvios.append((chave, ponta, tuple((z - h) * Z)))
                f.cortar(chave, s.ponto(x, fora * s.largura / 2, z), s.ponto(x, fora * (y + 0.05), z), fora * s.w)
            chaves.append(chave)
            feitas.setdefault(s.trecho(x), []).append(chave)
        f.soldar(f"SP{g.k}", f"PT{g.k}", chaves, {"perna": 0.0, "lados": ps.DOIS_LADOS})
    return feitas


def _prender_degraus(s: Escada, v: dict, saida: _Barras, letra: str, lado: int, chaves) -> None:
    f, soldadas = saida.feito, {}
    for g in s.degraus:
        if g.patamar:
            continue
        if v["prender"] == cj.SOLDADO:
            aqui, fim = chaves[s.trecho(g.x + (g.comprimento - s.bocel) / 2)], g.x + g.comprimento
            pecas = soldadas.setdefault(aqui, [])
            if dg.dobrado(s, v, g):
                pecas.append(f"DG{g.k}")
                continue
            recuada = s.inicio(g) > g.x - s.bocel + 1e-6                 # a frente do que sai de uma viga não chega à longarina
            pecas += [f"DG{g.k}", *([f"DG{g.k}R"] if recuada and v["degrau"] in (cj.DE_GRADE, cj.BANDEJA) else [] if recuada else [f"DG{g.k}F"])]
            if g is not s.degraus[-1]:
                pecas.append(f"DG{g.k}T")
            # no último, a traseira cai na chegada ou passa da ponta da longarina
            elif s.fundo(g, lado) > (fim := s.tras(g, lado * s.largura / 2)) - 1e-6 and (s.apoio is None or fim < s.apoio.face + lado * s.largura / 2 * s.tan - v["t_topo"] / 1000 + 1e-6):
                soldadas.setdefault(chaves[s.trecho(fim)], []).append(f"DG{g.k}T")
            elif f"DG{g.k}R" in f.chapas:                                    # a que fecha a bandeja antes do recorte da chegada
                soldadas.setdefault(chaves[s.trecho(s.fundo(g, lado) - v["espessura"] / 1000)], []).append(f"DG{g.k}R")
            continue
        if dg.tem_cantoneiras(v):
            onde = dg.na_longarina(s, v, g, lado, _piso_do_degrau(v))
        else:
            z = (g.z - _piso_do_degrau(v) / 1000 + s.baixo(g)) / 2
            onde = [(x, z) for x in (s.inicio(g) + 0.045, s.fundo(g, lado) - 0.045)]
        lugares = [s.ponto(x, lado * s.largura / 2, z) for x, z in onde]
        f.parafusar(f"P{letra}{g.k}", lugares, lado * s.w, {"diametro": v["diametro"], "classe": "ASTM A325"})
    for chave, pecas in soldadas.items():
        f.soldar(f"SD{chave[1:]}", chave, pecas, {"perna": _perna(v, True), "lados": ps.DOIS_LADOS})


def _altura_do_pe(v: dict) -> float:
    """m, do piso ao alto da placa ou das cantoneiras."""
    if v["pe"] == cj.SEM_CHAPA:
        return 0.0
    return dg.cantoneira_do_pe(v)[0].b / 1000 if v["pe"] == cj.COM_CANTONEIRAS else (v["t_pe"] + v["graute"]) / 1000


def _pe(s: Escada, v: dict, f, p, chave: str, letra: str, y: float, rumo, giro: float) -> None:
    """A placa leva os chumbadores fora da largura da longarina: ela é inclinada e, entre as mesas ou à frente delas, passaria por cima deles."""
    if v["pe"] == cj.SEM_CHAPA:
        return
    if v["pe"] == cj.COM_CANTONEIRAS:
        _pe_com_cantoneiras(s, v, f, p, chave, letra, y, rumo)
        return
    t, graute = v["t_pe"], v["graute"]
    z = (t + graute) / 1000
    x = s.nos[0][0]
    a = np.array([x, 0.0]) + z / s.rampa * np.array([1.0, s.rampa])          # o eixo na face de cima da placa
    f.cortar(chave, s.ponto(a[0], y, a[1]), s.ponto(a[0], y, a[1]) - ALEM * rumo, -Z)
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    meia = p.h / 2000 / float(rumo[2])
    d = PARAFUSOS[v["chumbador"]][0]
    chave_ate = z + (9.5 + 4 * d + 20.0) / 1000                             # a ponta do chumbador e a chave por cima dela, pelo alto
    embaixo = bool(s.degraus) and s.baixo(s.degraus[0]) < chave_ate          # do primeiro degrau: a chave passa entre a lateral e a chapa de trás dele
    lateral = 1000 * FOLGA + v["t_lateral"] if embaixo and v["prender"] == cj.PARAFUSADO else 0.0
    larg = max(_acima(p.b + 2 * (lateral + raio_da_chave(d) + 1.0 + DA_BORDA_NO_PE)), 150.0)
    comp = _acima(2 * (1000 * meia + SOBRA_NO_PE), 10.0)
    ate = comp / 2 - DA_BORDA_NO_PE
    if embaixo:
        atras = 1000 * (s.degraus[0].x + s.degraus[0].comprimento - a[0]) - v["espessura"] - raio_da_chave(d) - 1.0
        ate = min(ate, atras) if atras > comp / 4 else ate
    furos = [(i * ate, j * (larg / 2 - DA_BORDA_NO_PE)) for i in (-1, 1) for j in (-1, 1)]
    centro = s.ponto(a[0], y, z - t / 2000)
    f.chapa(f"PB{letra}", centro, s.d, s.w, [(-comp / 2, -larg / 2), (comp / 2, -larg / 2), (comp / 2, larg / 2), (-comp / 2, larg / 2)], t, v["aco"])
    f.soldar(f"SB{letra}", chave, [f"PB{letra}"], {"perna": 0.0, "lados": ps.CONTORNO})
    _chumbar(f, f"CB{letra}", [centro + (i * s.d + j * s.w + t / 2 * Z) / 1000 for i, j in furos], -Z, v, graute)


def _pe_com_cantoneiras(s: Escada, v: dict, f, p, chave: str, letra: str, y: float, rumo) -> None:
    """D-4346: uma cantoneira de cada lado da alma, entre as mesas, com dois parafusos nela e dois chumbadores no piso em cada uma."""
    q, g = dg.cantoneira_do_pe(v)
    corta = s.nos[0][0] + ACIMA_DO_PISO / s.rampa
    f.cortar(chave, s.ponto(corta, y, ACIMA_DO_PISO), s.ponto(corta, y, ACIMA_DO_PISO) - ALEM * rumo, -Z)
    # entre as mesas, do piso ao alto da aba: a longarina anda para a frente enquanto sobe
    meia = (p.h / 2 - p.tf - 8.0) / 1000 / float(rumo[2])
    x0, x1 = s.nos[0][0] + q.b / 1000 / s.rampa - meia, s.nos[0][0] + meia
    comp = min(5.0 * math.floor(200 * (x1 - x0)), CANTONEIRA_DO_PE[1])
    if comp < CANTONEIRA_DO_PE[0]:
        raise ConjuntoInvalido("a longarina é baixa para as cantoneiras do pé: use a placa, abas menores ou um perfil mais alto")
    x, secao, meia_aba = (x0 + x1) / 2, [(1000 * a, 1000 * b) for a, b in contorno(q)], q.b / 2000
    lado = 1.0 if y > 0.0 else -1.0                          # para fora da escada
    da_alma = lado * s.largura / 2                           # a face de dentro da alma
    chumbados = []
    for sufixo, face, sentido in (("F", da_alma + lado * p.tw / 1000, lado), ("D", da_alma, -lado)):
        f.chapa(f"CP{letra}{sufixo}", s.ponto(x, face + sentido * meia_aba, meia_aba), sentido * s.w, Z, secao, comp, v["aco"], perfil=v["cantoneira_pe"])
        chumbados += [s.ponto(x + i * (comp / 2 - DA_BORDA_NO_PE) / 1000, face + sentido * g / 1000, q.tw / 1000) for i in (-1, 1)]
    f.parafusar(f"PP{letra}", [s.ponto(x + i * dg.entre_no_pe(comp) / 2000, da_alma, g / 1000) for i in (-1, 1)], lado * s.w, {"diametro": v["parafuso_topo"], "classe": "ASTM A325"})
    _chumbar(f, f"CB{letra}", chumbados, -Z, v)


def _chumbar(f, chave: str, lugares, direcao, v: dict, graute: float = 0.0) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[v["chumbador"]][0]
    f.parafusar(chave, lugares, direcao, {"diametro": v["chumbador"], "classe": "Do catálogo"}, tipo=ps.PARABOLT, embutimento=_acima(6 * d, 10.0),
                graute=float(graute))


def _acima(x: float, passo: float = 5.0) -> float:
    return passo * math.ceil(x / passo - 1e-9)


def _na_viga(s: Escada, v: dict, f, saida: _Barras, p, chave: str, letra: str, lado: int, y: float, q: Apoio, ponta: int) -> None:
    """Na viga de aço, uma chapa soldada na alma dela e parafusada na da longarina; na de concreto, chapa de topo chumbada na face. `ponta`: 1 no
    topo da escada e −1 na partida do lance que sai de uma viga (AS.11)."""
    qual, onde = ("T", "do topo") if ponta > 0 else ("V", "da partida")
    rumo, z0 = _rumo(saida[chave]), float(s.O[2])
    inclina = rumo[2] / math.hypot(rumo[0], rumo[1])

    def no_eixo(x):
        return s.ponto(x, lado * y, s.eixo(x))
    if not q.aco:
        t, reto = v["t_topo"], math.hypot(1.0, q.tan)
        ao_longo, normal = (s.w + q.tan * s.d) / reto, (s.d - q.tan * s.w) / reto                # da face da viga
        x = s.fim_do_aco(lado, t / 1000)
        f.cortar(chave, no_eixo(x), no_eixo(x) + ALEM * rumo, normal)
        meia = p.h / 2000 * math.hypot(1.0, inclina) + abs(inclina) * (t / 1000 * reto + s.mesa[1] * abs(q.tan))
        alto, baixo = min(q.topo - z0, s.eixo(x) + meia + 0.02), s.eixo(x) - meia - 0.02
        larg = _acima(p.b * reto + 2 * 70.0)
        if alto - baixo < 0.12:
            saida.avisos.append(f"a viga não tem face para a chapa {onde}.")
            return
        centro = s.ponto(x, lado * y, 0.0)
        f.chapa(f"CT{letra}", centro + t / 2000 * normal + baixo * Z, ao_longo, Z,
                [(-larg / 2, 0.0), (larg / 2, 0.0), (larg / 2, 1000 * (alto - baixo)), (-larg / 2, 1000 * (alto - baixo))], t, v["aco"])
        f.soldar(f"SC{letra}", chave, [f"CT{letra}"], {"perna": 0.0, "lados": ps.CONTORNO})
        _chumbar(f, f"CC{letra}", [centro + j * (larg / 2 - 35.0) / 1000 * ao_longo + z * Z for z in (baixo + 0.05, alto - 0.05) for j in (-1, 1)], normal, v)
        return
    x = s.fim_do_aco(lado) if ponta > 0 else q.face + FOLGA_NO_TOPO
    f.cortar(chave, no_eixo(x), no_eixo(x) + ponta * ALEM * rumo, s.d)
    da_alma = p.tw / 1000 + s.largura / 2                                   # a face de fora da alma, onde a chapa encosta
    t, borda, fresta = v["t_topo"], BORDA_NO_TOPO, v["t_topo"] * abs(q.tan)
    da_quina = q.alma + lado * (da_alma + t / 2000) * q.tan - ponta * fresta / 2000
    furo = x - ponta * borda
    cabe = (p.h / 2000 - (p.tf + 8.0) / 1000) * math.hypot(1.0, inclina)
    alto = min(q.livre[1] - z0 - 0.005, s.eixo(furo) + cabe - abs(inclina) * borda)
    baixo = max(q.livre[0] - z0 + 0.005, s.eixo(furo) - cabe + abs(inclina) * borda)
    n = 2 if alto - baixo < 0.20 else 3
    if alto - baixo < 0.115:
        saida.avisos.append(f"a longarina passa por cima ou por baixo da viga {onde}: a ligação dali não foi criada.")
        return
    meio, comp = s.ponto(da_quina, lado * (da_alma + t / 2000), baixo), 1000 * (abs(da_quina - furo) + borda)
    f.chapa(f"C{qual}{letra}", meio, ponta * s.d, Z, [(-comp, 0.0), (0.0, 0.0), (0.0, 1000 * (alto - baixo)), (-comp, 1000 * (alto - baixo))], t, v["aco"])
    f.soldar(f"S{'C' if ponta > 0 else qual}{letra}", q.id, [f"C{qual}{letra}"], {"perna": _perna_no_vies(t, fresta), "lados": ps.DOIS_LADOS})
    zs = [baixo + borda + (alto - baixo - 2 * borda) * j / (n - 1) for j in range(n)]
    f.parafusar(f"P{qual}{letra}", [s.ponto(furo, lado * da_alma, z) for z in zs], -lado * s.w, {"diametro": v["parafuso_topo"], "classe": "ASTM A325"})


def _perna_no_vies(t: float, fresta: float) -> float:
    """mm: a mínima mais a fresta da chapa; zero, que é a mínima, no esquadro."""
    from estructo.aco.ligacoes import perna_minima
    return math.ceil(perna_minima(t) + fresta - 1e-9) if fresta else 0.0


# --- para o guarda-corpo ---------------------------------------------------------------------------------------------
def falta_no_topo(c, edificio) -> dict[str, float]:
    """id da longarina de cima de cada lado → m, em planta, do fim do aço dela ao fim do eixo, que vai até a viga."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    s = resolver(c, v, edificio)
    if s.apoio is None:
        return {}
    quina = 0.0 if s.apoio.aco else s.mesa[1] * abs(s.tan)                   # do corte de viés
    falta = {letra: s.fim(lado) - s.fim_do_aco(lado, v["t_topo"] / 1000) + quina for letra, lado in (("E", 1), ("D", -1))}
    return {i: falta[k[1]] for k, i in c.barras.items() if k in (f"LE{len(s.trechos)}", f"LD{len(s.trechos)}")}


def cota_de_chegada(c, edificio) -> dict[str, float]:
    """id da longarina de cima de cada lado → cota do piso em que a escada chega."""
    s = resolver(c, cj.conferir(cj.ESCADA, c.parametros), edificio)
    return {i: float(s.O[2]) + s.H for k, i in c.barras.items() if k in (f"LE{len(s.trechos)}", f"LD{len(s.trechos)}")}


def passo_dos_degraus(edificio) -> dict[str, float]:
    """id da longarina de lance → m, na inclinação, entre os degraus que a travam, nas escadas com a opção «Travam a longarina» (D-3631)."""
    saida = {}
    for c in escadas_retas(edificio):
        v = cj.conferir(cj.ESCADA, c.parametros)
        if v["travam"]:
            try:
                s = resolver(c, v, edificio)
            except ConjuntoInvalido:                         # a viga do topo mudou e a escada ainda não: sem travamento, a favor da segurança
                continue
            saida.update({i: math.hypot(s.p, s.e) for k, i in c.barras.items() if k[0] == "L" and s.trechos[int(k[2:]) - 1][0] == "lance"})
    return saida


def piso_nas_longarinas(c, edificio) -> dict[str, float]:
    """id da longarina → m, na vertical, do eixo dela à linha em que se pisa: as bordas dos degraus no lance, o piso no patamar."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    s = resolver(c, v, edificio)
    alturas = {"lance": s.alt / 2 + s.e / 2 * (1 + s.bocel / s.p)}
    return {i: alturas.get(s.trechos[int(k[2:]) - 1][0], s.alt / 2) for k, i in c.barras.items() if k[:2] in ("LE", "LD")}
