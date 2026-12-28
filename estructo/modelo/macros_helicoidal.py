"""Macro da escada helicoidal metálica (AS.10b, D-3714 a D-3717): poste central, degraus em leque, chegada, guarda-corpo e placa do pé. Sem Qt.

Cada degrau é uma chapa de piso sobre duas nervuras que saem do poste, com uma chapa de ponta entre elas; a chegada tem tantas nervuras quantas
couberem. O guarda-corpo tem um montante na ponta da primeira nervura de cada degrau e tubos retos de um montante ao outro.

Com uma viga do piso de cima de frente para a chegada (AS.10d, D-3718), ela vai até a viga numa chapa reta, que se chumba na face de concreto ou se
parafusa, por duas costelas, em chapas soldadas na alma da viga de aço. A passagem fica aberta e o guarda-corpo fecha o lado que dá para o vazio.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import poligonos as pg
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.macros_escada import BORDA_NO_TOPO, FOLGA_NO_TOPO, _acima, _apoio, _chumbar
from estructo.modelo.perfis_metalicos import contorno, perfil

NA_PRUMADA = 0.10                        # m: o quanto o pé e o topo podem sair da mesma prumada
LIVRE_EM_CIMA = 2.10                     # m, do piso ao que passa por cima (D-3714)
PISO_NO_MEIO = 0.18                      # m, na metade da largura do degrau: menos que isto a macro recusa
ESPELHO_MINIMO = 0.12                    # m
ACIMA_DA_PLACA = 0.005                   # m, do primeiro degrau à placa do pé
ALEM_DA_NERVURA = 10.0                  # mm
ESQUADRIA = 0.30                         # m para lá da ponta, no que se corta
CORTE = 1e-6
Z = np.array([0.0, 0.0, 1.0])
LIVRE_DA_VIGA = 0.05                     # m, do guarda-corpo dos degraus à face da viga
ATE_A_VIGA = 0.60                        # m, da borda dos degraus à face da viga, no máximo
NA_COSTELA = FOLGA_NO_TOPO + 2 * BORDA_NO_TOPO + 0.005       # m, da chapa da frente à mesa da viga de aço
NO_ESQUADRO = math.radians(2.0)          # quanto a viga da chegada pode fugir dele
GIRO_NA_FRENTE = math.radians(50.0)      # da normal da viga à nervura de fora da chegada
NA_PORCA = 0.025                         # m, da chapa da frente à ponta da haste do chumbador
PASSAGEM = 0.60                          # m
PAINEL = 0.42                            # m, entre nervuras na frente da chegada
NO_CANTO = 0.003                         # m, do montante do canto ao piso
CHAPA_NA_ALMA = 0.115                    # m: a menor que aceita dois parafusos
LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass
class Degrau:
    k: int
    z: float                             # m do piso de baixo à face de cima
    nervuras: list[float]                # rad, do eixo x da escada, já no sentido em que ela sobe

    @property
    def meia(self) -> float:
        """rad: a metade do ângulo entre duas nervuras."""
        return (self.nervuras[1] - self.nervuras[0]) / 2

    @property
    def meios(self) -> list[float]:
        return [(a + b) / 2 for a, b in zip(self.nervuras, self.nervuras[1:])]


@dataclass(frozen=True)
class Piso:
    """A viga do piso de cima em que a chegada se liga. Distâncias em m, do eixo do poste e na horizontal, e cotas a partir do pé."""
    id: str
    aco: bool
    rumo: float                          # rad: a normal da face, no ângulo de quem sobe
    face: float
    alma: float                          # onde a chapa se solda; no concreto, a face
    eixo: float
    topo: float
    fundo: float
    chapa: tuple[float, float]           # cotas de baixo e de cima da chapa soldada na alma; no concreto, das duas filas de chumbadores
    pontas: float                        # do meio dos dois lugares da ligação à ponta mais próxima da face
    frente: float                        # a face de fora da chapa da frente
    lugares: tuple[float, float]         # m, de través, do lado da primeira nervura ao da última: as costelas ou o meio de cada quatro chumbadores

    @property
    def z(self) -> float:
        """A altura do meio da ligação."""
        return sum(self.chapa) / 2


@dataclass(frozen=True)
class Montante:
    chave: str
    degrau: Degrau
    nervura: int
    a: float                             # rad e m: o eixo dele
    r: float
    fora: float                          # rad: para onde a força no corrimão empurra
    chapa: str                           # em que ele se solda


@dataclass
class Helicoidal:
    """A geometria resolvida. Ângulos crescentes para quem sobe; `ponto` leva (raio, ângulo, z) ao espaço."""
    O: np.ndarray
    x: np.ndarray                        # rumo da borda da frente do primeiro degrau, horizontal
    sentido: float                       # +1 anti-horário, visto de cima
    H: float
    e: float
    giro: float                          # rad por degrau
    R: float                             # m: do eixo aos vértices da borda de fora
    r0: float                            # m, a face do poste
    alt: float                           # m, da face de cima do piso ao fundo das nervuras
    topo: float                          # m: o fim do poste
    degraus: list[Degrau]
    livre: float                         # m: a menor altura livre entre dois degraus na mesma vertical; infinito sem volta completa
    avisos: list[str] = field(default_factory=list)
    piso: Piso | None = None

    @property
    def y(self) -> np.ndarray:
        return self.sentido * np.cross(Z, self.x)

    def rumo(self, a: float) -> np.ndarray:
        return math.cos(a) * self.x + math.sin(a) * self.y

    def de_lado(self, a: float) -> np.ndarray:
        """Perpendicular ao rumo, para onde a escada gira."""
        return -math.sin(a) * self.x + math.cos(a) * self.y

    def ponto(self, r: float, a: float, z: float) -> np.ndarray:
        return self.O + r * self.rumo(a) + z * Z

    def na_frente(self, n: float, t: float, z: float) -> np.ndarray:
        """`n` para a viga do piso de cima e `t` de través, para onde a escada gira."""
        return self.O + n * self.rumo(self.piso.rumo) + t * self.de_lado(self.piso.rumo) + z * Z

    def corda(self, g: Degrau) -> float:
        """m: do eixo à face de fora da chapa de ponta."""
        return self.R * math.cos(g.meia)

    @property
    def resumo(self) -> str:
        fala = [f"{len(self.degraus)} espelhos de {_br(100 * self.e, 1)} cm", f"{math.degrees(self.degraus[-1].nervuras[-1]):.0f}° ao todo"]
        if math.isfinite(self.livre):
            fala.append(f"{_br(self.livre)} m livres por baixo dos degraus")
        return ", ".join(fala) + "."


def _br(x: float, casas: int = 2) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def _pontos(c, v: dict) -> tuple[np.ndarray, np.ndarray, float]:
    """(centro do pé, rumo da borda do primeiro degrau, altura). Na planta, o segundo ponto diz onde a escada começa."""
    a, b = sorted((np.array(p, float) for p in c.pontos), key=lambda p: p[2]) if abs(c.pontos[0][2] - c.pontos[1][2]) > 0.01 else map(np.array, c.pontos)
    plano = (b - a) * (1.0, 1.0, 0.0)
    longe, H = float(np.linalg.norm(plano)), float(b[2] - a[2])
    if H < 0.01:
        if longe < 0.01:
            raise ConjuntoInvalido("os pontos coincidem")
        x, H = plano / longe, v["altura"]
    else:
        if longe > NA_PRUMADA:
            raise ConjuntoInvalido("o poste da escada helicoidal sobe na vertical: marque o pé e o topo na mesma prumada")
        x, H = np.array([*c.u[:2], 0.0], float), v["altura"] if v["subida"] == cj.PELA_ALTURA else H
        if np.linalg.norm(x) < 0.01:
            x = np.array([1.0, 0.0, 0.0])
        x = x / np.linalg.norm(x)
    g = v["inicio"]
    return np.array([*a[:2], a[2]]), math.cos(g) * x + math.sin(g) * np.cross(Z, x), H


def resolver(c, v: dict, edificio=None) -> Helicoidal:
    O, x, H = _pontos(c, v)
    poste = perfil(v["poste"])
    if poste.forma != "TC":
        raise ConjuntoInvalido("Poste: use um tubo redondo")
    for chave, nome in (("montante", "Montantes"), ("corrimao", "Corrimão"), ("travessa", "Travessas")):
        if perfil(v[chave]).forma != "TC":
            raise ConjuntoInvalido(f"{nome}: use um tubo redondo")
    if not 0.50 <= H <= 10.0:
        raise ConjuntoInvalido("a escada helicoidal vence de 0,50 a 10 m num lance só")
    n = cj._partes(H, v["espelho"])  # noqa: SLF001
    if n < 3 or H / n < ESPELHO_MINIMO:
        raise ConjuntoInvalido("altura pequena demais para uma escada helicoidal")
    giro, R, r0 = 2 * math.pi / v["por_volta"], v["diametro_total"] / 2, poste.h / 2000
    if R - r0 < 0.50:
        raise ConjuntoInvalido("o degrau ficou com menos de 50 cm de largura: aumente o diâmetro da escada")
    if giro * (R + r0) / 2 < PISO_NO_MEIO:
        raise ConjuntoInvalido(f"o piso tem {100 * giro * (R + r0) / 2:.0f} cm no meio do degrau: aumente o diâmetro ou diminua os degraus por volta")
    passa, e = v["sobrepoe"] / R, H / n
    degraus = [Degrau(k, k * e, [(k - 1) * giro - passa, k * giro]) for k in range(1, n)]
    a0, a1 = (n - 1) * giro - passa, (n - 1) * giro + v["chegada"]
    partes = max(1, math.ceil((a1 - a0) / (giro + passa) - 1e-6))
    degraus.append(Degrau(n, H, [a0 + (a1 - a0) * i / partes for i in range(partes + 1)]))
    alt = (v["t_piso"] + v["h_nervura"]) / 1000
    t = v["t_nervura"] / 1000
    if 2 * r0 * math.sin(min(g.meia for g in degraus)) < 1.5 * t:
        raise ConjuntoInvalido("as nervuras se encontram no poste: use um poste mais grosso")
    if alt > e - 0.02:
        raise ConjuntoInvalido("as nervuras são mais altas que o espelho")
    if e - alt < (v["t_pe"] + v["graute"]) / 1000 + ACIMA_DA_PLACA:
        raise ConjuntoInvalido("o primeiro degrau encosta na placa do pé: diminua o graute, a placa ou a altura das nervuras, ou aumente o espelho")
    livre = sob_a_chegada = math.inf
    for i, g in enumerate(degraus):
        for q in degraus[i + 1:]:
            volta = 2 * math.pi * round((sum(q.nervuras[::len(q.nervuras) - 1]) - sum(g.nervuras[::len(g.nervuras) - 1])) / 2 / (2 * math.pi))
            if volta and min(q.nervuras[-1] - volta, g.nervuras[-1]) - max(q.nervuras[0] - volta, g.nervuras[0]) > passa + 1e-6:
                livre = min(livre, q.z - alt - g.z)
                if q is degraus[-1]:
                    sob_a_chegada = min(sob_a_chegada, q.z - g.z)
    if v["guarda"] and livre < v["altura_gc"] + e:           # o corrimão sobe um espelho de um montante ao outro
        raise ConjuntoInvalido("o degrau ou a chegada de cima bate no corrimão: diminua a chegada ou aumente os degraus por volta")
    s = Helicoidal(O, x, 1.0 if v["sentido"] == cj.ANTI_HORARIO else -1.0, H, e, giro, R, r0, alt, H + (v["altura_gc"] if v["guarda"] else 0.05), degraus, livre)
    if edificio is not None and v["topo"] == cj.PRESO:
        _ligar_no_piso(s, c, v, edificio)
    if s.piso:
        s.livre = livre = min(livre, sob_a_chegada - (v["t_piso"] + altura_da_chegada(v, e)) / 1000)
    if livre < LIVRE_EM_CIMA - 1e-6:
        s.avisos.append(f"só {_br(livre)} m livres embaixo de um degrau; o costume é {_br(LIVRE_EM_CIMA)} m. Aumente os degraus por volta.")
    return s


# --- o piso de cima (AS.10d) -----------------------------------------------------------------------------------------
def _faces(edificio, minhas: set, z: float, O, ate: float) -> list[tuple[np.ndarray, np.ndarray]]:
    """Os lados, em planta, das vigas e barras horizontais com o topo na altura `z` e a até `ate` m do poste, em `O`."""
    from estructo.geometria.solidos import solidos_da_viga
    saida = []

    def lados(contorno, topo):
        if topo - 0.10 <= z <= topo + 0.35:
            q = [np.array(p[:2], float) for p in contorno]
            saida.extend((a, b) for a, b in zip(q, [*q[1:], q[0]]) if math.dist(a, b) > 0.30)
    for pav in edificio.pavimentos:
        for viga in pav.vigas:
            if min((pg.distancia_ponto_segmento(O, a, b) for a, b in zip(viga.pontos, viga.pontos[1:])), default=ate) >= ate:
                continue
            for q in solidos_da_viga(edificio, viga, pav.id):
                lados(q.contorno, q.z1)
    for b in edificio.barras_metalicas:
        if b.id in minhas or b.funcao in bm.DA_ESCADA or abs(b.fim[2] - b.inicio[2]) > 0.01 * b.comprimento:
            continue
        p = perfil(b.perfil)
        (_x, lado, _a), a, d = bm.eixos_locais(b.inicio, b.fim), np.array(b.inicio[:2]), np.array(b.fim[:2])
        meia = np.array(lado[:2]) * p.b / 2000
        lados([a - meia, d - meia, d + meia, a + meia], b.inicio[2] + p.h / 2000)
    return saida


def _ligar_no_piso(s: Helicoidal, c, v: dict, edificio) -> None:
    """Acha a viga de frente para a chegada, põe quatro nervuras ou mais nela e guarda onde se liga; o que impede vira aviso."""
    g = s.degraus[-1]
    a0, a1 = g.nervuras[0], g.nervuras[-1]
    meio, perto = (a0 + a1) / 2, []
    minhas = set(c.barras.values())
    for p, q in _faces(edificio, minhas, float(s.O[2]) + s.H, tuple(s.O[:2]), s.R + 3.0):
        d = (q - p) / math.dist(p, q)
        n = np.array([-d[1], d[0]])
        longe = float((p - s.O[:2]) @ n)
        if longe < 0.0:
            n, longe = -n, -longe
        if not 0.05 < longe <= s.R + 2.0:
            continue
        rumo = math.atan2(float(n @ s.y[:2]), float(n @ s.x[:2]))
        rumo += 2 * math.pi * round((meio - rumo) / (2 * math.pi))
        t = sorted(float((k - s.O[:2]) @ s.de_lado(rumo)[:2]) for k in (p, q))
        perto.append((longe, rumo, t))
    nada = "a chegada ficou sem ligação com o piso de cima: "
    if not perto:
        s.avisos.append(nada + "nenhuma viga dele passa perto dela.")
        return
    guarda = perfil(v["montante"]).h / 1000 if v["guarda"] else 0.0
    minimo, maximo = s.R + guarda + LIVRE_DA_VIGA, s.R + ATE_A_VIGA
    # a face de trás da viga, e a que está atrás de outra, também estão na lista: em cada direção vale a mais próxima das que passam na frente do poste
    de_frente: dict = {}
    for x in sorted(perto, key=lambda x: (not x[2][0] < 0.0 < x[2][1], x[0])):
        de_frente.setdefault(round(x[1], 2), x)
    longe, rumo, t = min(de_frente.values(), key=lambda x: (not minimo - 1e-6 <= x[0] <= maximo + 1e-6, round(abs(x[1] - meio), 3), x[0]))
    partes = max(3, math.ceil((math.tan(min(a1 - rumo, GIRO_NA_FRENTE)) - math.tan(max(a0 - rumo, -GIRO_NA_FRENTE))) * longe / PAINEL - 1e-6))
    angulos = [a0 + (a1 - a0) * i / partes for i in range(partes + 1)]
    if a1 - a0 > 2 * GIRO_NA_FRENTE + 1e-6:
        s.avisos.append(nada + f"a chegada é larga demais para uma viga só; use até {math.floor(math.degrees(2 * GIRO_NA_FRENTE - v['sobrepoe'] / s.R))}°.")
        return
    if rumo < a1 - GIRO_NA_FRENTE - 1e-6 or rumo > a0 + GIRO_NA_FRENTE + 1e-6:
        s.avisos.append(nada + f"gire o começo da escada em {_br(math.degrees(s.sentido * (rumo - meio)), 0)}° para ela olhar para a viga.")
        return
    if not minimo - 1e-6 <= longe <= maximo + 1e-6:
        s.avisos.append(nada + f"a face da viga está a {_br(100 * longe, 0)} cm do eixo do poste e deve ficar entre {_br(100 * minimo, 0)} e {_br(100 * maximo, 0)} cm.")
        return
    if 2 * s.r0 * math.sin((a1 - a0) / partes / 2) < 1.5 * v["t_nervura"] / 1000:
        s.avisos.append(nada + "as nervuras dela se encontram no poste; aumente o ângulo da chegada.")
        return
    N = s.rumo(rumo)
    x = _apoio(edificio, minhas, s.O + longe * N + s.H * Z, N, 0.0, NO_ESQUADRO)
    if x is None:
        s.avisos.append(nada + "a viga não tem face para ela.")
        return
    z0, cima = float(s.O[2]), s.H - v["t_piso"] / 1000
    chapa = (cima - v["h_topo"] / 1000, cima)
    if x.aco:
        chapa = max(chapa[0], x.livre[0] - z0 + 0.005), min(chapa[1], x.livre[1] - z0 - 0.005)
        if x.alma <= x.face + 0.004:
            s.avisos.append(nada + "a viga de aço tem a alma na face; use um perfil I ou o lado aberto do U.")
            return
    elif chapa[0] < x.fundo - z0 or chapa[1] > x.topo - z0 + 1e-6:
        s.avisos.append(nada + "a chapa da frente é mais alta que a face da viga.")
        return
    else:
        chapa = tuple(cima - k / 1000 for k in filas_no_concreto(v))
    if x.aco and chapa[1] - chapa[0] < CHAPA_NA_ALMA - 1e-6:
        s.avisos.append(nada + "a chapa não cabe na alma da viga.")
        return
    frente = longe - (NA_COSTELA if x.aco else 0.0)
    canto = max(abs(frente * math.tan(a - rumo)) for a in (a0, a1)) + 0.10
    if t[0] > -canto or t[1] < canto:
        s.avisos.append(nada + "a viga acaba antes da chegada.")
        return
    if nome := _no_caminho(edificio, s, minhas, rumo, longe, canto, v["h_topo"] / 1000 + 0.02):
        s.avisos.append(nada + f"o pilar {nome} está no lugar dela.")
        return
    g.nervuras[:] = angulos
    # os chumbadores ficam do lado de dentro das nervuras de fora: do outro está o montante do canto
    recuo = [0.0 if x.aco else 2 * furos_no_concreto(v)[-1][1] / 1000 + NA_PORCA * abs(math.tan(a - rumo)) for a in (a0, a1)]
    lugares = frente * math.tan(a0 - rumo) + recuo[0], frente * math.tan(a1 - rumo) - recuo[1]
    if lugares[1] - lugares[0] < (0.20 if x.aco else 4 * furos_no_concreto(v)[-1][1] / 1000):
        s.avisos.append(nada + "a chegada é estreita demais; aumente o ângulo dela.")
        return
    s.piso = Piso(x.id, x.aco, rumo, longe, longe + x.alma, longe + x.eixo, x.topo - z0, x.fundo - z0, chapa, min(sum(lugares) / 2 - t[0], t[1] - sum(lugares) / 2), frente, lugares)
    passagem = frente * (math.tan(a1 - rumo) - math.tan(a0 - rumo))
    if passagem < PASSAGEM:
        s.avisos.append(f"a passagem da chegada ficou com {_br(100 * passagem, 0)} cm; aumente o ângulo dela.")


def _no_caminho(edificio, s: Helicoidal, minhas: set, rumo: float, longe: float, canto: float, desce: float) -> str:
    """O nome do pilar que a chegada atravessaria, do poste à face da viga e até `canto` m de cada lado, nos `desce` m abaixo do piso."""
    from shapely.geometry import Polygon

    from estructo.geometria.solidos import solidos_do_pilar
    baixo, alto = float(s.O[2]) + s.H - desce, float(s.O[2]) + s.topo
    chegada = Polygon([(s.O + n * s.rumo(rumo) + t * s.de_lado(rumo))[:2] for n, t in ((0.0, 0.0), (longe, -canto), (longe, canto))])
    for pilar in edificio.pilares:
        if math.dist((pilar.x, pilar.y), s.O[:2]) > s.R + 6.0:
            continue
        for q in solidos_do_pilar(edificio, pilar):
            if q.z0 < alto - 1e-6 and q.z1 > baixo + 1e-6 and Polygon(q.contorno).intersection(chegada).area > 1e-6:
                return pilar.nome
    for b in edificio.barras_metalicas:
        if b.id in minhas or b.funcao in bm.DA_ESCADA or math.dist(b.inicio[:2], b.fim[:2]) > 0.05 * b.comprimento:
            continue
        p, z = perfil(b.perfil), sorted((b.inicio[2], b.fim[2]))
        (x, y), (_x, lado, alma) = b.inicio[:2], bm.eixos_locais(b.inicio, b.fim)
        u, w = np.array(lado[:2]) * p.b / 2000, np.array(alma[:2]) * p.h / 2000
        if z[0] < alto - 1e-6 and z[1] > baixo + 1e-6 and Polygon([(x, y) + i * u + j * w for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]).intersection(chegada).area > 1e-6:
            return b.nome
    return ""


def lados_da_frente(s: Helicoidal, n: float, v: dict) -> tuple[float, float]:
    """m, de través: onde o piso da chegada acaba de cada lado, a `n` m do poste."""
    g, fora = s.degraus[-1], (v["t_nervura"] / 2 + ALEM_DA_NERVURA) / 1000
    a, b = g.nervuras[0] - s.piso.rumo, g.nervuras[-1] - s.piso.rumo
    return n * math.tan(a) - fora / math.cos(a), n * math.tan(b) + fora / math.cos(b)


def fim_do_piso(s: Helicoidal) -> float:
    """m: o piso da chegada cobre o vão até a mesa da viga de aço."""
    return s.piso.face - 0.005 if s.piso.aco else s.piso.frente


def _chegada(s: Helicoidal, v: dict, f, g: Degrau) -> None:
    """A chegada ligada na viga: as nervuras vão até uma chapa reta, paralela à face."""
    q, t, tn, tf, h = s.piso, v["t_piso"], v["t_nervura"], v["t_topo"], altura_da_chegada(v, s.e)
    N, T, dentro = s.rumo(q.rumo), s.de_lado(q.rumo), math.asin(v["t_nervura"] / 2000 / s.r0)
    ate = fim_do_piso(s)
    e, d = lados_da_frente(s, ate, v)
    voltas = np.linspace(g.nervuras[-1] + dentro, g.nervuras[0] - dentro, 7)
    junto = s.r0 / math.cos((voltas[0] - voltas[1]) / 2)
    f.chapa(f"DG{g.k}", s.ponto(0.0, 0.0, g.z - t / 2000), N, np.cross(Z, N), [(1000 * float(p @ N), 1000 * float(p @ np.cross(Z, N))) for p in (
        ate * N + e * T, ate * N + d * T, *(junto * s.rumo(a) for a in voltas))], t, v["aco"])
    nervuras, z = [], g.z - (t + h) / 1000
    for letra, a in zip(LETRAS, g.nervuras):
        nervuras.append(f"RB{g.k}{letra}")
        giro = a - q.rumo
        L = 1000 * ((q.frente - tf / 1000) / math.cos(giro) - tn / 2000 * abs(math.tan(giro)) - s.r0)
        f.chapa(nervuras[-1], s.ponto(s.r0, a, z), s.rumo(a), Z, [(0.0, 0.0), (L, 0.0), (L, h), (0.0, h)], tn, v["aco"])
    frente, cima, alto = f"EX{g.k}A", g.z - t / 1000, v["h_topo"]
    e, d = lados_da_frente(s, q.frente, v)
    if v["guarda"]:                                          # até o eixo dos montantes dos cantos e um raio além
        e, d = (x + lado * (NO_CANTO + perfil(v["montante"]).h / 1000) for x, lado in ((e, -1), (d, 1)))
    f.chapa(frente, s.na_frente(q.frente - tf / 2000, 0.0, cima - alto / 1000), T, Z, [(1000 * e, 0.0), (1000 * d, 0.0), (1000 * d, alto), (1000 * e, alto)], tf, v["aco"])
    dois, costelas = {"perna": v["perna"], "lados": ps.DOIS_LADOS}, []
    eixos = dict(zip("AB", q.lugares))
    if q.aco:
        furo, L = q.face - FOLGA_NO_TOPO - BORDA_NO_TOPO, 1000 * (q.face - FOLGA_NO_TOPO - q.frente)
        for letra, y in eixos.items():
            costelas.append(f"CS{letra}")
            f.chapa(costelas[-1], s.na_frente(q.frente, y, cima - alto / 1000), N, Z, [(0.0, 0.0), (L, 0.0), (L, alto), (0.0, alto)], tf, v["aco"])
            comp, alt = 1000 * (q.alma - furo + BORDA_NO_TOPO), 1000 * (q.chapa[1] - q.chapa[0])
            f.chapa(f"CT{letra}", s.na_frente(q.alma, y + tf / 1000, q.chapa[0]), N, Z, [(-comp, 0.0), (0.0, 0.0), (0.0, alt), (-comp, alt)], tf, v["aco"])
            f.soldar(f"SC{letra}", q.id, [f"CT{letra}"], dois)
            f.parafusar(f"PT{letra}", [s.na_frente(furo, y + tf / 2000, k) for k in alturas(q)], -T, {"diametro": v["parafuso_topo"], "classe": "ASTM A325"})
        f.soldar("SF", frente, costelas, dois)
    else:
        lugares = [s.na_frente(q.frente - tf / 1000, y + de_lado / 1000, q.z + em_pe / 1000) for y in eixos.values() for em_pe, de_lado in furos_no_concreto(v)]
        _chumbar(f, "CC", lugares, N, {"chumbador": v["chumbador_topo"]})
    f.soldar(f"SD{g.k}", f"DG{g.k}", [*nervuras, frente, *costelas], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
    f.soldar(f"SP{g.k}", "PO", nervuras, dois)
    f.soldar(f"SE{g.k}A", frente, nervuras, dois, ps.COMPOSTA)


def alturas(q: Piso) -> list[float]:
    """m do pé: os parafusos da chapa soldada na alma."""
    baixo, alto = q.chapa
    n = 2 if alto - baixo < 0.20 else 3
    return [baixo + BORDA_NO_TOPO + (alto - baixo - 2 * BORDA_NO_TOPO) * j / (n - 1) for j in range(n)]


def filas_no_concreto(v: dict) -> tuple[float, float]:
    """mm, do alto da chapa da frente à fila de baixo e à de cima, que fica longe da borda da viga: 1,5·hef, onde o cone sai inteiro, se couber."""
    from estructo.aco.ancoragem import PARABOLTS
    from estructo.aco.ligacoes_escada import PARABOLT
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[v["chumbador_topo"]][0]
    cat = PARABOLTS[{**PARABOLT, '3/4"': 20.0}[v["chumbador_topo"]] or 24.0]
    baixo = v["h_topo"] - max(30.0, _acima(2 * d))
    return baixo, max(min(1.5 * cat.hef, baixo - cat.smin), baixo / 3)


def altura_da_chegada(v: dict, espelho: float) -> float:
    """mm: das nervuras da chegada ligada no piso de cima. Como nos degraus, 2 cm acima do piso do degrau de baixo, que passa por ali."""
    return min(v["h_chegada"], v["h_topo"], math.floor(1000 * (espelho - 0.02) - v["t_piso"] + 1e-6))


def furos_no_concreto(v: dict) -> list[tuple[float, float]]:
    """mm, em volta do meio de cada quatro chumbadores: (para cima, de través)."""
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[v["chumbador_topo"]][0]
    de_lado = _acima(v["t_nervura"] / 2 + v["perna"] + 1.5 * d + 5.0)
    em_pe = (filas_no_concreto(v)[0] - filas_no_concreto(v)[1]) / 2
    return [(i * em_pe, j * de_lado) for i in (-1, 1) for j in (-1, 1)]


# --- as peças -------------------------------------------------------------------------------------------------------
def escada_helicoidal(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    s, saida = resolver(c, v, edificio), _Barras()
    saida.feito, saida.resumo, saida.avisos = Feito(), s.resumo, list(s.avisos)
    saida.apoios = [s.piso.id] if s.piso else []
    saida.feito.de_fora = set(saida.apoios)
    try:
        _montar(s, v, saida)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    return saida


def pe_do_poste(v: dict) -> tuple[float, float]:
    """(lado da placa, do centro a cada chumbador em x e em y), mm."""
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[v["chumbador"]][0]
    furo = _acima((perfil(v["poste"]).h / 2 + d + 25.0) / math.sqrt(2) + 15.0)
    return 2 * (furo + max(40.0, _acima(2 * d))), furo


def _montar(s: Helicoidal, v: dict, saida: _Barras) -> None:
    f, todo = saida.feito, {"perna": 0.0, "lados": ps.CONTORNO}
    pe = (v["t_pe"] + v["graute"]) / 1000
    saida.por("PO", s.ponto(0.0, 0.0, pe), s.ponto(0.0, 0.0, s.topo), v["poste"], bm.HELICOIDAL, (False, False), s.x)
    lado, furo = pe_do_poste(v)
    # o primeiro degrau, que passa rente à placa, fica no meio de dois chumbadores
    px = s.rumo(s.degraus[0].meios[0])
    py = np.cross(Z, px)
    centro = s.ponto(0.0, 0.0, pe - v["t_pe"] / 2000)
    f.chapa("PB", centro, px, py, [(i * lado / 2, j * lado / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], v["t_pe"], v["aco"])
    f.soldar("SB", "PO", ["PB"], {"perna": v["perna"], "lados": ps.CONTORNO})
    _chumbar(f, "CB", [centro + (i * furo * px + j * furo * py + v["t_pe"] / 2 * Z) / 1000 for i in (-1, 1) for j in (-1, 1)], -Z, v, v["graute"])
    for g in s.degraus:
        (_chegada if s.piso and g is s.degraus[-1] else _degrau)(s, v, f, g)
    if v["guarda"]:
        _guarda_corpo(s, v, saida)


def raio_da_ponta(s: Helicoidal, g: Degrau, v: dict) -> float:
    """m: até onde a nervura vai, com o canto dela na face de dentro da chapa de ponta."""
    return (s.corda(g) - v["t_nervura"] / 1000) / math.cos(g.meia) - v["t_nervura"] / 2000 * math.tan(g.meia)


def sobra(s: Helicoidal, g: Degrau, v: dict) -> float:
    """m: o quanto o piso e a chapa de ponta passam do eixo da nervura, com lugar para a solda dela."""
    return (v["t_nervura"] / 2 + ALEM_DA_NERVURA) / 1000 / math.cos(g.meia)


def _degrau(s: Helicoidal, v: dict, f, g: Degrau) -> None:
    dois = {"perna": 0.0, "lados": ps.DOIS_LADOS}
    t, tn, h = v["t_piso"], v["t_nervura"], v["h_nervura"]
    nome, meia, corda = f"DG{g.k}", g.meia, s.corda(g)
    a0, a1 = g.nervuras[0], g.nervuras[-1]
    alem = sobra(s, g, v)
    dentro = math.asin(tn / 2000 / s.r0)
    fora = [s.R * s.rumo(a) for a in g.nervuras]
    fora[0] = fora[0] - alem * s.de_lado(a0 + meia)
    fora[-1] = fora[-1] + alem * s.de_lado(a1 - meia)
    voltas = np.linspace(a1 + dentro, a0 - dentro, 7)
    junto = s.r0 / math.cos((voltas[0] - voltas[1]) / 2)     # a corda encosta no poste
    pontos = [*fora, *(junto * s.rumo(a) for a in voltas)]
    u, w = s.rumo(0.0), np.cross(Z, s.rumo(0.0))
    f.chapa(nome, s.ponto(0.0, 0.0, g.z - t / 2000), u, w, [(1000 * float(p @ u), 1000 * float(p @ w)) for p in pontos], t, v["aco"])
    z, ponta = g.z - s.alt, raio_da_ponta(s, g, v)
    nervuras, pontas = [], []
    for letra, a in zip(LETRAS, g.nervuras):
        nervuras.append(f"RB{g.k}{letra}")
        f.chapa(nervuras[-1], s.ponto(s.r0, a, z), s.rumo(a), Z, [(0.0, 0.0), (1000 * (ponta - s.r0), 0.0), (1000 * (ponta - s.r0), h), (0.0, h)], tn, v["aco"])
    for i, (letra, a) in enumerate(zip(LETRAS, g.meios)):
        pontas.append(f"EX{g.k}{letra}")
        L = (corda - tn / 1000) * math.tan(meia)
        de, ate = -L - (alem if i == 0 else 0.0), L + (alem if i == len(g.meios) - 1 else 0.0)
        f.chapa(pontas[-1], s.ponto(corda - tn / 2000, a, z), s.de_lado(a), Z, [(1000 * de, 0.0), (1000 * ate, 0.0), (1000 * ate, h), (1000 * de, h)], tn, v["aco"])
    f.soldar(f"SD{g.k}", nome, [*nervuras, *pontas], dois, ps.COMPOSTA)
    f.soldar(f"SP{g.k}", "PO", nervuras, {"perna": v["perna"], "lados": ps.DOIS_LADOS})
    for i, letra in enumerate(LETRAS[:len(pontas)]):
        f.soldar(f"SE{g.k}{letra}", pontas[i], nervuras[i:i + 2], dois, ps.COMPOSTA)


def montantes(s: Helicoidal, v: dict) -> list[Montante]:
    """De baixo para cima: um na ponta da primeira nervura de cada degrau e um em cada nervura da chegada, encostado por fora na chapa de ponta. Assim
    as travessas correm por fora dos degraus. Na chegada ligada no piso de cima, só um em cada canto, atrás da chapa da frente."""
    rm, saida = perfil(v["montante"]).h / 2000, []
    for g in s.degraus:
        ultima = len(g.nervuras) - 1
        if s.piso and g is s.degraus[-1]:
            n = s.piso.frente - v["t_topo"] / 1000 - rm
            for letra, i, x, lado in zip("AB", (0, ultima), lados_da_frente(s, s.piso.frente, v), (-1, 1)):
                t = x + lado * (NO_CANTO + rm)
                a = s.piso.rumo + math.atan2(t, n)
                saida.append(Montante(f"MT{g.k}{letra}", g, i, a, math.hypot(n, t), a if i == 0 else a + math.pi / 2, f"EX{g.k}A"))
            continue
        for i, letra in enumerate(LETRAS[:ultima + 1 if g is s.degraus[-1] else 1]):
            n = s.corda(g) + rm
            chapa = f"EX{g.k}{LETRAS[min(i, len(g.meios) - 1)]}"
            if 0 < i < ultima:                               # no vértice, encostado nas duas chapas
                a, r = g.nervuras[i], n / math.cos(g.meia)
            else:                                            # o tubo encosta inteiro na chapa, que passa um pouco da nervura
                de_lado = s.corda(g) * math.tan(g.meia) + sobra(s, g, v) - rm
                a, giro = (g.meios[0], -math.atan2(de_lado, n)) if i == 0 else (g.meios[-1], math.atan2(de_lado, n))
                a, r = a + giro, math.hypot(n, de_lado)
            saida.append(Montante(f"MT{g.k}{letra}", g, i, a, r, a, chapa))
    return saida


def _guarda_corpo(s: Helicoidal, v: dict, saida: _Barras) -> None:
    postes = montantes(s, v)
    if s.piso is None:
        _corrida(s, v, saida, postes)
        return
    _corrida(s, v, saida, postes[:-1])
    _do_canto_ao_poste(s, v, saida, postes[-1], len(postes) - 1)


def _travessas(v: dict) -> list[float]:
    """m, do eixo do corrimão ao de cada travessa."""
    if v["fechar"] == cj.ABERTO:
        return []
    rc, dt = perfil(v["corrimao"]).h / 2000, perfil(v["travessa"]).h / 1000
    vao = v["altura_gc"] - 2 * rc
    n = max(0, math.ceil((vao - v["livre"]) / (v["livre"] + dt) - 1e-6))
    return [j * (vao + dt) / (n + 1) + rc - dt / 2 for j in range(1, n + 1)]


def _em_boca_de_lobo(saida: _Barras, chave: str, ponta: int, o, eixo, raio: float) -> None:
    """A ponta 0 ou 1 do tubo `chave` cortada na curva do tubo redondo em que ela chega, de `raio` m em volta da reta que passa em `o` (AS.11n). O
    mais grosso que o outro não tem essa curva: sai plano, encostado na face."""
    from estructo.geometria.ligacoes_metalicas import _t
    if chave not in saida:
        return
    b, eixo = saida[chave], np.asarray(eixo, float)
    p, fim = perfil(b.perfil), np.array(b.fim if ponta else b.inicio, float)
    x, largura, altura = (np.array(q) for q in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    fora = x if ponta else -x
    o = np.asarray(o, float) + float((fim - o) @ eixo) * eixo
    try:
        fim = fim + float(bl.recuos(p, bl.adensada(contorno(p), p.forma), fim, largura, altura, fora, (o, eixo, raio)).max()) * fora
    except bl.ForaDoTubo:
        face = fora - (fora @ eixo) * eixo
        face = face / np.linalg.norm(face)
        fim = fim + float((o - raio * face - fim) @ face) / float(fora @ face) * fora
        saida.feito.cortar(chave, fim, fim + ESQUADRIA * fora, face)
        return
    saida.feito.cortar(chave, fim, fim + ESQUADRIA * fora, fora)
    saida.feito.bocas.append((chave, _t(fim), _t(o), _t(eixo), round(raio, 9)))


def _do_canto_ao_poste(s: Helicoidal, v: dict, saida: _Barras, m: Montante, k: int) -> None:
    """O lado da chegada que dá para o vazio, em nível, do montante do canto ao poste. `k`: o número do trecho."""
    f, funcao, todo = saida.feito, bm.HELICOIDAL, {"perna": 0.0, "lados": ps.CONTORNO}
    rc, rm, z = perfil(v["corrimao"]).h / 2000, perfil(v["montante"]).h / 2000, m.degrau.z + v["altura_gc"] - perfil(v["corrimao"]).h / 2000
    saida.por(m.chave, s.ponto(m.r, m.a, m.degrau.z - v["t_piso"] / 1000 - v["h_topo"] / 1000), s.ponto(m.r, m.a, z - rc), v["montante"], funcao, (False, False), s.rumo(m.a))
    f.soldar("S" + m.chave, m.chapa, [m.chave], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.OBRA)
    saida.por(f"CO{k}", s.ponto(m.r, m.a, z), s.ponto(s.r0, m.a, z), v["corrimao"], funcao, (False, False), Z)
    f.soldar("SO" + m.chave[2:], m.chave, [f"CO{k}"], todo, ps.OBRA)
    no_poste, eixo = [f"CO{k}"], s.ponto(m.r, m.a, 0.0)
    _em_boca_de_lobo(saida, f"CO{k}", 1, s.O, Z, s.r0)
    for letra, abaixo in zip(LETRAS, _travessas(v)):
        no_poste.append(f"TV{k}{letra}")
        saida.por(no_poste[-1], s.ponto(m.r - rm, m.a, z - abaixo), s.ponto(s.r0, m.a, z - abaixo), v["travessa"], funcao, (False, False), Z)
        _em_boca_de_lobo(saida, no_poste[-1], 0, eixo, Z, rm)
        _em_boca_de_lobo(saida, no_poste[-1], 1, s.O, Z, s.r0)
        f.soldar(f"SV{k}{letra}1", m.chave, [no_poste[-1]], todo)
    f.soldar("SPG", "PO", no_poste, todo)


def _debaixo_dos_tubos(rumos, rc: float, rm: float) -> tuple[float, np.ndarray, float]:
    """(m do eixo do corrimão ao topo do montante, o rumo horizontal do corte dele, a inclinação nesse rumo). O corte passa debaixo de cada tubo na borda do
    montante: assim encosta nos dois também na chegada, onde o corrimão deixa de subir (AS.11n)."""
    def fundo(u, longe: float) -> tuple[np.ndarray, float]:
        plano = math.hypot(u[0], u[1])
        return np.array([u[0], u[1], 0.0]) / plano, u[2] / plano * longe - rc / plano
    if len(rumos) == 1:
        h, z = fundo(rumos[0], 0.0)
        return -z, h, float(rumos[0][2] / math.hypot(*rumos[0][:2]))
    (h0, z0), (h1, z1) = fundo(rumos[0], -rm), fundo(rumos[1], rm)
    m = (h0 + h1) / np.linalg.norm(h0 + h1)
    no_meio = min(fundo(u, 0.0)[1] for u in rumos)           # o corrimão que passa a subir ali fica mais baixo no meio que nas bordas
    return -min((z0 + z1) / 2, no_meio), m, float((z1 - z0) / (2 * rm * (h0 @ m)))


def _corrida(s: Helicoidal, v: dict, saida: _Barras, postes: list[Montante]) -> None:
    f, funcao = saida.feito, bm.HELICOIDAL
    rc, rm = perfil(v["corrimao"]).h / 2000, perfil(v["montante"]).h / 2000
    todo = {"perna": 0.0, "lados": ps.CONTORNO}
    eixo = [s.ponto(q.r, q.a, q.degrau.z + v["altura_gc"] - rc) for q in postes]
    trechos = list(zip(eixo, eixo[1:]))
    rumos = [(b - a) / np.linalg.norm(b - a) for a, b in trechos]
    # o corrimão, em esquadria nos montantes
    tubos = []
    for i, (a, b) in enumerate(trechos, 1):
        saida.por(f"CO{i}", a, b, v["corrimao"], funcao, (False, False), Z)
        tubos.append(f"CO{i}")
    for i, (u, w) in enumerate(zip(rumos, rumos[1:])):
        n = (u + w) / np.linalg.norm(u + w)
        J = trechos[i][1]
        f.cortar(tubos[i], J, J + ESQUADRIA * u, n)
        f.cortar(tubos[i + 1], J + CORTE * w, J - ESQUADRIA * w, n)
        f.soldar(f"SC{i + 1}", tubos[i], [tubos[i + 1]], todo)
    for i, q in enumerate(postes):
        ch, g, a, r = q.chave, q.degrau, q.a, q.r
        abaixo, m, rampa = _debaixo_dos_tubos(rumos[max(i - 1, 0):i + 1], rc, rm)
        topo = g.z + v["altura_gc"] - rc - abaixo
        fim = s.ponto(r, a, topo + rm * abs(rampa))
        pe = g.z - (s.alt if s.piso is None or g is not s.degraus[-1] else (v["t_piso"] + v["h_topo"]) / 1000)
        saida.por(ch, s.ponto(r, a, pe), fim, v["montante"], funcao, (False, False), s.rumo(a))
        if abs(rampa) > 1e-6:
            f.cortar(ch, s.ponto(r, a, topo), s.ponto(r, a, topo + ESQUADRIA), (Z - rampa * m) / math.hypot(1.0, rampa))
        f.soldar("S" + ch, q.chapa, [ch], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.OBRA)
        f.soldar("SO" + ch[2:], ch, [tubos[min(i, len(tubos) - 1)]], todo, ps.OBRA)
    for letra, abaixo in zip(LETRAS, _travessas(v)):
        for i, (a, b) in enumerate(trechos, 1):
            u = rumos[i - 1]
            recuo = rm / math.hypot(u[0], u[1]) * u
            ch = f"TV{i}{letra}"
            saida.por(ch, a - abaixo * Z + recuo, b - abaixo * Z - recuo, v["travessa"], funcao, (False, False), Z)
            for k, q in enumerate(postes[i - 1:i + 1]):
                _em_boca_de_lobo(saida, ch, k, s.ponto(q.r, q.a, 0.0), Z, rm)
                f.soldar(f"SV{i}{letra}{k + 1}", q.chave, [ch], todo)
