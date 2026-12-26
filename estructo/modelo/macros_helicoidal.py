"""Macro da escada helicoidal metálica (AS.10b, D-3714 a D-3717): poste central, degraus em leque, chegada, guarda-corpo e placa do pé. Sem Qt.

Cada degrau é uma chapa de piso sobre duas nervuras que saem do poste, com uma chapa de ponta entre elas; a chegada tem tantas nervuras quantas
couberem. O guarda-corpo tem um montante na ponta da primeira nervura de cada degrau e tubos retos de um montante ao outro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.macros_escada import _acima, _chumbar
from estructo.modelo.perfis_metalicos import perfil

NA_PRUMADA = 0.10                        # m: o quanto o pé e o topo podem sair da mesma prumada
LIVRE_EM_CIMA = 2.10                     # m, do piso ao que passa por cima (D-3714)
PISO_NO_MEIO = 0.18                      # m, na metade da largura do degrau: menos que isto a macro recusa
ESPELHO_MINIMO = 0.12                    # m
ACIMA_DA_PLACA = 0.005                   # m, do primeiro degrau à placa do pé
ALEM_DA_NERVURA = 10.0                  # mm
ESQUADRIA = 0.30                         # m para lá da ponta, no que se corta
CORTE = 1e-6
Z = np.array([0.0, 0.0, 1.0])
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


def resolver(c, v: dict) -> Helicoidal:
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
    livre = math.inf
    for i, g in enumerate(degraus):
        for q in degraus[i + 1:]:
            volta = 2 * math.pi * round((sum(q.nervuras[::len(q.nervuras) - 1]) - sum(g.nervuras[::len(g.nervuras) - 1])) / 2 / (2 * math.pi))
            if volta and min(q.nervuras[-1] - volta, g.nervuras[-1]) - max(q.nervuras[0] - volta, g.nervuras[0]) > passa + 1e-6:
                livre = min(livre, q.z - alt - g.z)
    if v["guarda"] and livre < v["altura_gc"] + e:           # o corrimão sobe um espelho de um montante ao outro
        raise ConjuntoInvalido("o degrau ou a chegada de cima bate no corrimão: diminua a chegada ou aumente os degraus por volta")
    s = Helicoidal(O, x, 1.0 if v["sentido"] == cj.ANTI_HORARIO else -1.0, H, e, giro, R, r0, alt, H + (v["altura_gc"] if v["guarda"] else 0.05), degraus, livre)
    if livre < LIVRE_EM_CIMA - 1e-6:
        s.avisos.append(f"só {_br(livre)} m livres embaixo de um degrau; o costume é {_br(LIVRE_EM_CIMA)} m. Aumente os degraus por volta.")
    return s


# --- as peças -------------------------------------------------------------------------------------------------------
def escada_helicoidal(c, v: dict) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    s, saida = resolver(c, v), _Barras()
    saida.feito, saida.resumo, saida.avisos = Feito(), s.resumo, list(s.avisos)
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
        _degrau(s, v, f, g)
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


def montantes(s: Helicoidal, v: dict) -> list[tuple[str, Degrau, int, float, float]]:
    """(chave, degrau, nervura, ângulo, raio do eixo) de baixo para cima: um na ponta da primeira nervura de cada degrau e um em cada nervura da
    chegada, encostado por fora na chapa de ponta. Assim as travessas correm por fora dos degraus."""
    rm, saida = perfil(v["montante"]).h / 2000, []
    for g in s.degraus:
        ultima = len(g.nervuras) - 1
        for i, letra in enumerate(LETRAS[:ultima + 1 if g is s.degraus[-1] else 1]):
            n = s.corda(g) + rm
            if 0 < i < ultima:                               # no vértice, encostado nas duas chapas
                saida.append((f"MT{g.k}{letra}", g, i, g.nervuras[i], n / math.cos(g.meia)))
                continue
            # o tubo encosta inteiro na chapa, que passa um pouco da nervura
            de_lado = s.corda(g) * math.tan(g.meia) + sobra(s, g, v) - rm
            a, giro = (g.meios[0], -math.atan2(de_lado, n)) if i == 0 else (g.meios[-1], math.atan2(de_lado, n))
            saida.append((f"MT{g.k}{letra}", g, i, a + giro, math.hypot(n, de_lado)))
    return saida


def _guarda_corpo(s: Helicoidal, v: dict, saida: _Barras) -> None:
    f, funcao = saida.feito, bm.HELICOIDAL
    rc, rm, dt = perfil(v["corrimao"]).h / 2000, perfil(v["montante"]).h / 2000, perfil(v["travessa"]).h / 1000
    todo = {"perna": 0.0, "lados": ps.CONTORNO}
    postes = montantes(s, v)
    eixo = [s.ponto(r, a, g.z + v["altura_gc"] - rc) for _ch, g, _i, a, r in postes]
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
    for i, (ch, g, nervura, a, r) in enumerate(postes):
        dois = rumos[max(i - 1, 0):i + 1]
        m = sum(dois) / np.linalg.norm(sum(dois))            # o rumo médio do corrimão no montante, que termina na face de baixo dele
        de_pe = math.hypot(m[0], m[1])
        topo = g.z + v["altura_gc"] - rc - rc / de_pe
        fim = s.ponto(r, a, topo + rm * abs(m[2]) / de_pe)
        saida.por(ch, s.ponto(r, a, g.z - s.alt), fim, v["montante"], funcao, (False, False), s.rumo(a))
        if abs(m[2]) > 1e-6:
            f.cortar(ch, s.ponto(r, a, topo), s.ponto(r, a, topo + ESQUADRIA), Z - m[2] * m)
        f.soldar("S" + ch, f"EX{g.k}{LETRAS[min(nervura, len(g.meios) - 1)]}", [ch], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.OBRA)
        f.soldar("SO" + ch[2:], ch, [tubos[min(i, len(tubos) - 1)]], todo, ps.OBRA)
    if v["fechar"] == cj.ABERTO:
        return
    vao = v["altura_gc"] - 2 * rc
    n = max(0, math.ceil((vao - v["livre"]) / (v["livre"] + dt) - 1e-6))
    for j in range(1, n + 1):
        letra, abaixo = LETRAS[j - 1], j * (vao + dt) / (n + 1) + rc - dt / 2
        for i, (a, b) in enumerate(trechos, 1):
            u = rumos[i - 1]
            recuo = rm / math.hypot(u[0], u[1]) * u
            ch = f"TV{i}{letra}"
            saida.por(ch, a - abaixo * Z + recuo, b - abaixo * Z - recuo, v["travessa"], funcao, (False, False), Z)
            for k, (poste, *_r) in enumerate(postes[i - 1:i + 1]):
                f.soldar(f"SV{i}{letra}{k + 1}", poste, [ch], todo)
