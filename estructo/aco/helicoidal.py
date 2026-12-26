"""AS.10b: a escada helicoidal, num modelo de barras só dela (D-3715 e D-3716). Sem Qt.

O poste, as nervuras, as chapas de ponta e os montantes formam um pórtico espacial elástico engastado no pé; o corrimão e as travessas só pesam, e
cada montante leva sozinho a força do corrimão, a favor da segurança. Os tubos seguem a NBR 8800; as chapas em pé, a flexão com flambagem lateral.

O modelo usa o ângulo de quem sobe, tanto na escada que gira para um lado quanto na que gira para o outro. Forças em kN, comprimentos do modelo em m,
ligações em mm.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco import ligacoes_escada as le
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.ligacoes import Conferencia
from estructo.aco.marinheiro import RIGIDA, Modelo, _Chata, _como_na_macro, do_tubo, resolver, so_reprova
from estructo.aco.materiais import GAMA_A1, PESO_ESPECIFICO, Aco, E
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_helicoidal as mh

TIPO = "Escada helicoidal"
CONCENTRADA, QUADRADO = 2.5, 0.10        # kN e m: NBR 6120, 6.1, no degrau isolado (D-3715)
NOCIONAL = 0.003                         # NBR 8800:2024, 4.9.7: da carga vertical, na horizontal
RUMOS = 12
PARTES = 4                               # da nervura
POSTE, NERVURA, PONTA, MONTANTE = "poste", "nervura", "ponta", "montante"


def _polar(r: float, a: float, z: float) -> tuple[float, float, float]:
    return r * math.cos(a), r * math.sin(a), z


class Modelada:
    """O modelo da escada resolvida `s` e onde as cargas entram."""

    def __init__(self, s: mh.Helicoidal, v: dict):
        self.s, self.v, self.m = s, v, Modelo()
        self.secoes = {POSTE: secao(v["poste"]), MONTANTE: secao(v["montante"]), NERVURA: _Chata(v["h_nervura"] / 1000, v["t_nervura"] / 1000)}
        self.secoes[PONTA] = self.secoes[NERVURA]
        m, meia_altura = self.m, s.alt - v["h_nervura"] / 2000
        self.pe = m.no(0.0, 0.0, 0.0)
        m.linha(POSTE, [(0.0, 0.0, z) for z in (0.0, *(g.z - meia_altura for g in s.degraus), s.topo)], self.secoes[POSTE], (1.0, 0.0, 0.0))
        m.presos = {self.pe: ("pé", 0)}
        self.chegada = m.no(0.0, 0.0, s.degraus[-1].z - meia_altura)
        if v["topo"] == cj.PRESO:
            m.presos[self.chegada] = ("chegada", 0)
            m.de_lado = {self.chegada}
        self.areas: dict[int, list[tuple[int, float]]] = {}  # degrau → [(nó da nervura, m² de piso que ele leva)]
        self.permanente: dict[int, float] = {}               # nó → kN, além do peso das peças
        self.pontas: dict[tuple[int, int], int] = {}         # (degrau, nervura) → nó da ponta
        self.meios: dict[int, int] = {}                      # degrau → nó do meio da primeira chapa de ponta
        for g in s.degraus:
            self._degrau(g, g.z - meia_altura)
        self.postes = [(g, i, a, r, self._montante(g, i, a, r, g.z - meia_altura)) for _ch, g, i, a, r in (mh.montantes(s, v) if v["guarda"] else ())]
        eixo = [_polar(r, a, g.z) for g, _i, a, r, _n in self.postes]
        vaos = [math.dist(a[:2], b[:2]) for a, b in zip(eixo, eixo[1:])]
        self.vaos = [math.dist(a, b) for a, b in zip(eixo, eixo[1:])]
        self.leva = [(a + b) / 2 for a, b in zip([0.0, *vaos], [*vaos, 0.0])]                      # m em planta de corrimão por montante
        if self.vaos:                                        # os tubos do guarda-corpo pesam nos montantes
            vao = v["altura_gc"] - secao(v["corrimao"]).h
            n = 0 if v["fechar"] == cj.ABERTO else max(0, math.ceil((vao - v["livre"]) / (v["livre"] + secao(v["travessa"]).h) - 1e-6))
            por_m = PESO_ESPECIFICO * (secao(v["corrimao"]).area + n * secao(v["travessa"]).area)
            for (*_q, no), a, b in zip(self.postes, [0.0, *self.vaos], [*self.vaos, 0.0]):
                m.peso[no] += por_m * (a + b) / 2

    def _degrau(self, g: mh.Degrau, z: float) -> None:
        m, s, chapa = self.m, self.s, self.secoes[NERVURA]
        fora = (s.corda(g) - self.v["t_nervura"] / 2000) / math.cos(g.meia)
        raios = np.linspace(s.r0, fora, PARTES + 1)
        limites = [s.r0, *((a + b) / 2 for a, b in zip(raios, raios[1:])), s.corda(g) / math.cos(g.meia)]
        areas = []
        for i, a in enumerate(g.nervuras):
            nos = [m.no(*_polar(r, a, z)) for r in raios]
            m.barra(RIGIDA, m.no(0.0, 0.0, z), nos[0], chapa, (0.0, 0.0, 1.0))
            for p, q in zip(nos, nos[1:]):
                m.barra(NERVURA, p, q, chapa, (0.0, 0.0, 1.0))
            self.pontas[g.k, i] = nos[-1]
            setor = 2 * g.meia if 0 < i < len(g.nervuras) - 1 else g.meia
            areas += [(n, setor * (b * b - c * c) / 2) for n, c, b in zip(nos, limites, limites[1:])]
        for i, a in enumerate(g.meios):
            meio = m.no(*_polar(s.corda(g) - self.v["t_nervura"] / 2000, a, z))
            m.barra(PONTA, self.pontas[g.k, i], meio, chapa, (0.0, 0.0, 1.0))
            m.barra(PONTA, meio, self.pontas[g.k, i + 1], chapa, (0.0, 0.0, 1.0))
            self.meios.setdefault(g.k, meio)
        self.areas[g.k] = areas
        for n, area in areas:
            m.peso[n] += self.v["t_piso"] / 1000 * PESO_ESPECIFICO * area
            self.permanente[n] = self.permanente.get(n, 0.0) + self.v["permanente"] * area

    def _montante(self, g: mh.Degrau, i: int, a: float, r: float, z: float) -> int:
        base, topo = self.m.no(*_polar(r, a, z)), self.m.no(*_polar(r, a, g.z + self.v["altura_gc"] - secao(self.v["corrimao"]).h / 2))
        self.m.barra(RIGIDA, self.pontas[g.k, i], base, self.secoes[NERVURA], (0.0, 0.0, 1.0))
        self.m.barra(MONTANTE, base, topo, self.secoes[MONTANTE], (math.cos(a), math.sin(a), 0.0))
        return topo

    # --- cargas -----------------------------------------------------------------------------------------------------
    def _piso(self, quais) -> dict[int, np.ndarray]:
        return {n: np.array([0.0, 0.0, -self.v["variavel"] * area, 0.0, 0.0, 0.0]) for k in quais for n, area in self.areas[k]}

    def _corrimao(self, cargas: dict, quais, sinal: float) -> dict:
        for (_g, _i, a, _r, no), leva in quais:
            cargas[no] = cargas.get(no, 0.0) + sinal * self.v["horizontal"] * leva * np.array([math.cos(a), math.sin(a), 0.0, 0.0, 0.0, 0.0])
        return cargas

    def casos(self) -> list[tuple[str, float, dict[int, np.ndarray]]]:
        """(nome, rumo da força nocional, {nó: forças}) das ações variáveis, todas com o mesmo γ."""
        todos, saida = [g.k for g in self.s.degraus], []
        postes = list(zip(self.postes, self.leva))
        saida.append(("Todos os degraus carregados", 0.0, self._piso(todos)))
        for j in range(RUMOS):
            rumo = 2 * math.pi * j / RUMOS

            def perto(a, rumo=rumo):
                return math.cos(a - rumo) > 1e-6
            lado = [g.k for g in self.s.degraus if perto((g.nervuras[0] + g.nervuras[-1]) / 2)]
            fora, dentro = [q for q in postes if perto(q[0][2])], [q for q in postes if not perto(q[0][2])]
            onde = f"a {math.degrees(rumo):.0f}° do começo"
            saida.append((f"Degraus de um lado, {onde}", rumo, self._corrimao(self._piso(lado), fora, 1.0)))
            if postes:
                saida.append((f"Todos os degraus e o corrimão para fora, {onde}", rumo, self._corrimao(self._piso(todos), fora, 1.0)))
                saida.append((f"Degraus de um lado e o corrimão oposto para dentro, {onde}", rumo, self._corrimao(self._piso(lado), dentro, -1.0)))
        for g in (self.s.degraus[0], self.s.degraus[len(self.s.degraus) // 2], self.s.degraus[-1]):
            lugares = [(f"na ponta da nervura {i + 1}", self.pontas[g.k, i], g.nervuras[i], i) for i in range(len(g.nervuras))]
            for onde, no, a, i in (*lugares, ("no meio da chapa de ponta", self.meios[g.k], g.meios[0], None)):
                cargas = {no: np.array([0.0, 0.0, -CONCENTRADA, 0.0, 0.0, 0.0])}
                self._corrimao(cargas, [q for q in postes if q[0][0] is g and q[0][1] == i], 1.0)
                saida.append((f"2,5 kN no degrau {g.k}, {onde}", a, cargas))
        return saida

    def com_peso(self, rumo: float, variaveis: dict, gamas: dict) -> dict[int, tuple]:
        """As cargas de cálculo do caso, com a força nocional de tudo o que é vertical."""
        total = {n: np.array([0.0, 0.0, -gamas["gama_peso_proprio"] * q - gamas["gama_permanente"] * self.permanente.get(n, 0.0), 0.0, 0.0, 0.0])
                 for n, q in self.m.peso.items()}
        for n, q in variaveis.items():
            total[n] = total.get(n, 0.0) + gamas["gama_variavel"] * q
        for q in total.values():
            q[0] -= NOCIONAL * q[2] * math.cos(rumo)
            q[1] -= NOCIONAL * q[2] * math.sin(rumo)
        return {n: tuple(q) for n, q in total.items()}


# --- resistências -----------------------------------------------------------------------------------------------------
def momento_da_chapa(s: _Chata, aco: Aco, lb: float) -> float:
    """kN·m: chapa em pé, de `lb` m entre pontos que não saem de lado, com Cb = 1 (Tabela D.1, retângulo cheio)."""
    fy, w = 1000 * aco.fy, s.t * s.h ** 2 / 6
    mpl, mr = 1.5 * w * fy, 0.7 * fy * w
    torcao, lam = 1000 * E * math.sqrt(s.j * s.area), lb / (s.t / math.sqrt(12))
    lp, lr = 0.13 * torcao / mpl, 2.0 * torcao / mr
    return min(ba._patamares(lam, lp, lr, mpl, mr, 2.0 * torcao / lam), mpl) / GAMA_A1  # noqa: SLF001


def da_chapa(nome: str, f: np.ndarray, s: _Chata, aco: Aco, lb: float) -> Conferencia:
    """Linhas (N, Vy, Vz, T, My, Mz) com My na altura da chapa: (N/NRd + Mx/MRd,x + My/MRd,y)² + (T/TRd + V/VRd)² ≤ 1 (5.5.2.3)."""
    nr, _mpl, my, tr, vr = s.resiste(aco.fy)
    mx = momento_da_chapa(s, aco, lb)
    # a compressão das nervuras é pequena: com o χ de quem flamba no lado fraco
    lambda0 = 2 * lb / (s.t / math.sqrt(12)) / math.pi * math.sqrt(aco.fy / E)
    nc = nr * ba.fator_chi(lambda0)
    normal = np.abs(f[:, 0]) / nc + np.abs(f[:, 4]) / mx + np.abs(f[:, 5]) / my
    soma = np.hypot(normal, np.abs(f[:, 3]) / tr + np.hypot(f[:, 1], f[:, 2]) / vr)
    k = int(np.argmax(soma))
    return Conferencia(f"Flexão {nome}", "5.5.2.3", float(soma[k]), 1.0, "", passos=(
        ba.Passo("N", abs(f[k, 0]), "kN"), ba.Passo("Mx", abs(f[k, 4]), "kN·m"), ba.Passo("My", abs(f[k, 5]), "kN·m"), ba.Passo("T", abs(f[k, 3]), "kN·m"),
        ba.Passo("NRd", nc, "kN"), ba.Passo("MRd,x", mx, "kN·m"), ba.Passo("MRd,y", my, "kN·m"), ba.Passo("TRd", tr, "kN·m"), ba.Passo("Lb", lb, "m")))


def duas_linhas(titulo: str, f: np.ndarray, L: float, entre: float, perna: float, fw: float) -> Conferencia:
    """Dois filetes em pé de `L` mm, a `entre` mm um do outro, com (N, Vy, Vz, T, My, Mz) na ponta da peça e My na altura deles."""
    n, vy, vz, t, my, mz = np.abs(f).T
    q = np.hypot(1000 * n / (2 * L) + 3e6 * my / L ** 2 + 1e6 * mz / (entre * L), np.hypot(1000 * vz / (2 * L), 1000 * vy / (2 * L) + 3e6 * t / L ** 2))
    k = int(np.argmax(q))
    return le.cordao(titulo, float(q[k]), perna, fw, ba.Passo("N", n[k], "kN"), ba.Passo("V", math.hypot(vy[k], vz[k]), "kN"), ba.Passo("My", my[k], "kN·m"),
                     ba.Passo("Mz", mz[k], "kN·m"), ba.Passo("T", t[k], "kN·m"), ba.Passo("comprimento", 2 * L, "mm"))


def parede_do_tubo(titulo: str, f: np.ndarray, s: SecaoAco, h: float, entre: float, fy: float, n: float) -> list[Conferencia]:
    """A parede de um tubo redondo sob uma chapa em pé de `h` mm: EN 1993-1-8:2005, 7.4.2 (Tabela 7.3), com γa1 (fonte na D-3716). Plastificação:
    N = 5·kp·fy·t0²·(1 + 0,25·η) e M = h·N; punção: (N/A + M/W)·t ≤ 2·t0·fy/√3. `n`: tensão no tubo sobre fy; o momento de lado vira binário entre
    duas linhas a `entre` mm."""
    axial, m = np.abs(f[:, 0]) + 1000 * np.abs(f[:, 5]) / entre, np.abs(f[:, 4])
    return [_plastifica(titulo, axial, m, s, h, 5.0, 1.0, fy, n), _punciona(titulo, axial, m, s, h, fy)]


def parede_no_par(titulo: str, a: np.ndarray, b: np.ndarray, s: SecaoAco, h: float, larg: float, fy: float, n: float) -> list[Conferencia]:
    """Duas nervuras vizinhas, em linhas iguais de `a` e `b`, apertam a mesma faixa da parede: juntas, como as mesas de um perfil I de `larg` mm de
    largura (Tabela 7.4: 4 + 20·β² no lugar de 5, e M = h·N/(1 + 0,25·η)). Na punção a faixa entre as duas sai inteira, só com os dois planos de fora.
    A D-3716 marca a analogia, fora da faixa da tabela (β ≥ 0,4)."""
    beta, eta = min(larg / (1000 * s.h), 1.0), min(h / (1000 * s.h), 4.0)
    axial, m = np.abs(a[:, 0] + b[:, 0]), np.abs(a[:, 4] + b[:, 4])
    return [_plastifica(titulo, axial, m, s, h, 4 + 20 * beta ** 2, 1 + 0.25 * eta, fy, n), _punciona(titulo, axial, m, s, h, fy)]


def _punciona(titulo: str, axial: np.ndarray, m: np.ndarray, s: SecaoAco, h: float, fy: float) -> Conferencia:
    por_mm, t0 = 1000 * axial / h + 6e6 * m / h ** 2, 1000 * s.tw                # N/mm, na ponta mais puxada
    k = int(np.argmax(por_mm))
    return Conferencia(titulo.replace("Parede", "Punção na parede", 1), "EN 1993-1-8, 7.4.2", float(por_mm[k]), 2 * t0 * fy / math.sqrt(3) / GAMA_A1, "N/mm", passos=(
        ba.Passo("N", axial[k], "kN"), ba.Passo("M", m[k], "kN·m"), ba.Passo("altura", h, "mm"), ba.Passo("t0", t0, "mm"), ba.Passo("fy", fy, "MPa")))


def _plastifica(titulo: str, axial: np.ndarray, m: np.ndarray, s: SecaoAco, h: float, fator: float, menos: float, fy: float, n: float) -> Conferencia:
    """N = fator·kp·fy·t0²·(1 + 0,25·η) e M = h·N/menos."""
    eta, t0 = min(h / (1000 * s.h), 4.0), 1000 * s.tw
    kp = min(1.0, max(0.0, 1 - 0.3 * n * (1 + n)))
    nr = fator * kp * fy * t0 * t0 * (1 + 0.25 * eta) / GAMA_A1 / 1000
    mr = nr * h / menos / 1000
    soma = axial / max(nr, 1e-9) + m / max(mr, 1e-9)
    k = int(np.argmax(soma))
    return Conferencia(titulo, "EN 1993-1-8, 7.4.2", float(soma[k]), 1.0, "", passos=(
        ba.Passo("N", axial[k], "kN"), ba.Passo("M", m[k], "kN·m"), ba.Passo("η", eta, ""), ba.Passo("kp", kp, ""), ba.Passo("NRd", nr, "kN"),
        ba.Passo("MRd", mr, "kN·m")))


def do_piso(s: mh.Helicoidal, v: dict, aco: Aco, gamas: dict) -> list[Conferencia]:
    """A chapa do piso como uma faixa biapoiada nas nervuras, onde o vão é maior: junto da chapa de ponta (D-3716)."""
    saida, t = [], v["t_piso"]
    g = max(s.degraus, key=lambda x: x.meia)
    L = 2 * (s.corda(g) - v["t_nervura"] / 1000) * math.tan(g.meia)
    pp = (gamas["gama_peso_proprio"] * t / 1000 * PESO_ESPECIFICO + gamas["gama_permanente"] * v["permanente"]) * L * L / 8
    P, por_m = gamas["gama_variavel"] * CONCENTRADA, t * t / 4 * aco.fy / GAMA_A1 / 1000                                   # kN·m/m
    faixa = min(QUADRADO + L / 2, s.corda(g) - s.r0)
    for nome, m, passos in (("Flexão do piso com a força concentrada", pp + P * (L / 4 - QUADRADO / 8) / faixa, (ba.Passo("P", P, "kN"), ba.Passo("faixa", faixa, "m"))),
                            ("Flexão do piso com a sobrecarga", pp + gamas["gama_variavel"] * v["variavel"] * L * L / 8, ())):
        saida.append(Conferencia(nome, "5.4.2", m, por_m, "kN·m/m", passos=(*passos, ba.Passo("vão", L, "m"), ba.Passo("t", t, "mm"))))
    return saida


def placa_do_pe(v: dict, s: SecaoAco, aco: Aco, n: float, m: float, h: float, fw: float) -> list[Conferencia]:
    """`n` para baixo, `m` e `h` (kN e kN·m) do poste na placa. O tubo aperta a placa num quarto de volta do lado comprimido e os chumbadores do outro
    lado puxam, com o momento de frente e na diagonal; a força horizontal vai toda aos chumbadores (D-3716)."""
    from estructo.aco import base_pilar as bp
    from estructo.aco.pe_topo_escada import CHUMBADORES, SEM_BORDA, _base, _do_grupo
    from estructo.aco import ancoragem as anc
    lado, a = mh.pe_do_poste(v)
    d, t, r = CHUMBADORES[v["chumbador"]], v["t_pe"], 500 * s.h
    furos = [(i * a, j * a) for i in (-1, 1) for j in (-1, 1)]
    base, nomes = _base(furos, (lado, lado), t, (lado + 2 * SEM_BORDA, lado + 2 * SEM_BORDA, 2.0 * anc.PARABOLTS[d].hef), v["fck"], v["graute"], d, 1000.0)
    aperta = r * math.sin(math.pi / 4) / (math.pi / 4)       # o centro do quarto de volta
    giro = max(1000 * m - n * aperta, 0.0)
    saida, puxa, C = [], 0.0, n
    for rumo in (0.0, math.pi / 4):
        braco = {k: x * math.cos(rumo) + y * math.sin(rumo) + aperta for k, (x, y) in nomes.items()}
        braco = {k: b if b > aperta - 1e-6 else 0.0 for k, b in braco.items()}                   # os do lado comprimido não contam
        soma = sum(b * b for b in braco.values())
        ts = {k: giro * b / soma for k, b in braco.items()}
        corte = (h / 4 * math.cos(rumo), h / 4 * math.sin(rumo))
        e = bp.EsforcoBase(n + sum(ts.values()), (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (x, h / 4) for k, x in ts.items()}, h, {k: corte for k in ts})
        saida += _do_grupo("Chumbadores do pé", base, e)
        puxa, C = max(puxa, *ts.values()), max(C, n + sum(ts.values()))
    sigma = bp.pressao_resistente(v["fck"], 1.0)
    c = min(t * math.sqrt(aco.fy / GAMA_A1 / (3 * sigma)), lado / 2 - r)         # EN 1993-1-8:2005, 6.2.5(4)
    area = (2 * c + 1000 * s.tw) * math.pi / 2 * (r - 500 * s.tw)
    saida.append(Conferencia("Pressão no concreto do pé", "6.6.5", 1000 * C / area, sigma, "MPa", passos=(
        ba.Passo("C", C, "kN"), ba.Passo("balanço", c, "mm"), ba.Passo("área", area, "mm²"))))
    b = math.sqrt(2) * a - r
    if puxa > 0.0:
        saida.append(le.placa_rigida("Flexão da placa do pé", t, b, min(3.5 * b, 2 * math.sqrt(2) * (lado / 2 - a)), d, puxa, aco.fu))
    q = 1000 * n / (2 * math.pi * r) + 1e6 * m / (math.pi * r * r)
    return [*saida, le.cordao("Solda do poste na placa", math.hypot(q, 1000 * h / (math.pi * r)), v["perna"], fw, ba.Passo("N", n, "kN"), ba.Passo("M", m, "kN·m"),
                              ba.Passo("V", h, "kN"), ba.Passo("comprimento", 2 * math.pi * r, "mm"))]


def segunda_ordem(n: float, s: SecaoAco, kl: float) -> float:
    """O que multiplica os momentos do poste: 1/(1 − N/(0,85·Ne)) (o B2 da NBR 8800:2008, Anexo D); mil vezes quando `n` passa disso."""
    ne = math.pi ** 2 * 1000 * E * s.ix / kl ** 2
    return 1 / (1 - n / (0.85 * ne)) if n < 0.849 * ne else 1000.0


# --- na macro ----------------------------------------------------------------------------------------------------------
def verificar(c, chapas: dict, barras: dict, aco_do_perfil, gamas: dict, faltas: dict) -> list:
    """`PerfilVerificado` do poste, dos degraus, do guarda-corpo e do pé da macro `c`. `faltas` como em `aco.escadas`."""
    from estructo.aco.escadas import _conferidas, _piores
    from estructo.aco.pe_topo_escada import CHUMBADORES
    from estructo.aco.verificacao_edificio import PerfilVerificado
    v, por_id = cj.conferir(cj.HELICOIDAL, c.parametros), {**barras, **chapas}

    def falta(texto):
        faltas.setdefault((TIPO, texto), []).append(c.nome)
    try:
        feitas = mh.escada_helicoidal(c, v)
    except cj.ConjuntoInvalido:
        falta("resistência; aplique a macro de novo")
        return []
    if not _como_na_macro(c, feitas, por_id):
        falta("resistência, porque as peças não estão como a macro as faz; aplique a macro de novo")
        return []
    s = mh.resolver(c, v)
    x = Modelada(s, v)
    m, tipos, casos = x.m, np.array(x.m.tipos), x.casos()
    # o peso também com 1,0: no pé ele alivia os chumbadores (NBR 8681, permanentes favoráveis)
    a_favor = {**gamas, "gama_peso_proprio": 1.0, "gama_permanente": 1.0}
    todos = [(nome + fim, rumo, q, g) for fim, g in (("", gamas), (", com o peso a favor", a_favor)) for nome, rumo, q in casos]
    esforcos, reacoes = resolver(m, [x.com_peso(rumo, q, g) for _nome, rumo, q, g in todos])
    poste, chapa, fw = x.secoes[POSTE], buscar_aco(v["aco"]), le.eletrodo("E70XX")
    aco = {k: aco_do_perfil(v[k]) for k in ("poste", "montante", "corrimao")}
    preso = v["topo"] == cj.PRESO
    kl = (1.0 if preso else 2.1) * s.H                       # 2,1: engastada embaixo e livre em cima (NBR 8800:2008, E.1)
    das_nervuras = [k for k, t in enumerate(m.tipos) if t == NERVURA]
    na_raiz = np.array(das_nervuras[::PARTES])
    nas_pontas = np.array(das_nervuras[PARTES - 1::PARTES])
    vizinhas = np.array([k for k, (g, i) in enumerate(x.pontas) if (g, i + 1) in x.pontas])                               # a primeira de cada par
    lb = max(s.corda(g) / math.cos(g.meia) for g in s.degraus) - s.r0
    entre = 2000 * s.r0 * math.sin(min(g.meia for g in s.degraus))
    perna, h, t = lg.perna_minima(v["t_nervura"]), v["h_nervura"], v["t_nervura"]
    por: dict[str, list[Verificacao]] = {}
    piores = {"n": 0.0, "m": 0.0, "h": 0.0, "topo": 0.0}
    for caso, (nome, *_resto) in enumerate(todos):
        f = esforcos[caso]
        pontas = {k: f[tipos == k].reshape(-1, 6) for k in set(m.tipos)}
        r = reacoes[x.pe][caso]
        n = float(r[2])
        b2 = segunda_ordem(n, poste, kl)

        def somar(chave, lista, nome=nome):
            por.setdefault(chave, []).extend(_conferidas(lista, nome))
        q = pontas[POSTE].copy()                             # no tubo redondo os dois momentos são um só
        q[:, 4], q[:, 5], q[:, 2], q[:, 1] = b2 * np.hypot(q[:, 4], q[:, 5]), 0.0, np.hypot(q[:, 1], q[:, 2]), 0.0
        somar(POSTE, do_tubo("do poste", q, poste, aco["poste"], kl, kl))
        tensao = float(np.max(np.abs(q[:, 0]) / poste.area + q[:, 4] / poste.wx)) / 1000
        cheio = min(tensao / aco["poste"].fy, 1.0)
        raiz, ponta = f[na_raiz, :6], f[nas_pontas, 6:]
        somar(NERVURA, [da_chapa("da nervura", pontas[NERVURA], x.secoes[NERVURA], chapa, lb), da_chapa("da chapa de ponta", pontas[PONTA], x.secoes[PONTA], chapa, lb),
                        duas_linhas("Solda da nervura no poste", raiz, h, t, v["perna"], fw),
                        *parede_do_tubo("Parede do poste na nervura", raiz, poste, h, entre, aco["poste"].fy, cheio),
                        *parede_no_par("Parede do poste nas duas nervuras", raiz[vizinhas], raiz[vizinhas + 1], poste, h, entre + t, aco["poste"].fy, cheio),
                        duas_linhas("Solda da nervura na chapa de ponta", ponta, h, t, perna, fw)])
        if MONTANTE in pontas:
            tubo, base = x.secoes[MONTANTE], f[tipos == MONTANTE][:, :6]
            somar(MONTANTE, [*do_tubo("do montante", base, tubo, aco["montante"], 2.1 * v["altura_gc"], v["altura_gc"]), *_pe_do_montante(base, tubo, h, t, aco["montante"], fw)])
        M, H = b2 * math.hypot(r[3], r[4]), math.hypot(r[0], r[1])
        piores.update(n=max(piores["n"], n), m=max(piores["m"], M), h=max(piores["h"], H))
        if preso:
            piores["topo"] = max(piores["topo"], math.hypot(*reacoes[x.chegada][caso][:2]))
        if CHUMBADORES[v["chumbador"]] is not None:
            somar("pé", placa_do_pe(v, poste, chapa, n, M, H, fw))
    por[NERVURA] += _conferidas(do_piso(s, v, chapa, gamas), "Força num degrau")
    if x.vaos:
        L, tubo = max(x.vaos), secao(v["corrimao"])
        Q = gamas["gama_variavel"] * v["horizontal"]
        por[MONTANTE] += _conferidas(do_tubo("do corrimão", np.array([[0.0, 0.0, Q * L / 2, 0.0, Q * L * L / 8, 0.0]]), tubo, aco["corrimao"], L, L), "Força no corrimão")
    _faltas(v, piores, _deslocamento(x, casos), falta, CHUMBADORES[v["chumbador"]] is None)
    saida = []
    for chave, i, comp, aco_ in ((POSTE, c.barras["PO"], s.topo, aco["poste"].nome), ("degrau", c.criadas["RB1A"], lb, chapa.nome),
                                 ("guarda-corpo", c.barras.get("MT1A"), v["altura_gc"], aco["montante"].nome), ("pé", c.criadas["PB"], 0.0, chapa.nome)):
        feitas_ = por.get({"degrau": NERVURA, "guarda-corpo": MONTANTE}.get(chave, chave))
        if not feitas_:
            continue
        p = por_id[i]
        kl_ = kl if chave == POSTE else comp
        saida.append(PerfilVerificado(p.id, f"{c.nome}-{chave}", TIPO, p.perfil if hasattr(p, "perfil") else f"Chapa {p.descricao}", aco_, comp, (kl_, kl_), kl_, (),
                                      verificacoes=_piores(feitas_)))
    return so_reprova(saida, "poste e dos montantes", falta)


def _pe_do_montante(base: np.ndarray, s: SecaoAco, h: float, t: float, aco: Aco, fw: float) -> list[Conferencia]:
    """A barra é vertical (N, Vy, Vz, T, My, Mz): o que ela faz na chapa de ponta passa aos eixos dos dois filetes em pé, um de cada lado do encosto."""
    # para fora: Vz com My em volta da horizontal; o momento em volta do rumo do degrau (Mz) gira os filetes no plano da chapa
    q = np.stack([base[:, 2], base[:, 1], base[:, 0], base[:, 5], base[:, 4], base[:, 3]], axis=1)
    raio = 500 * s.h
    n = float(np.max(np.abs(base[:, 0]) / s.area + np.hypot(base[:, 4], base[:, 5]) / s.wx)) / 1000 / aco.fy
    return [duas_linhas("Solda do montante", q, h, raio, lg.perna_minima(min(1000 * s.tw, t)), fw),
            *parede_do_tubo("Parede do montante na solda", q, s, h, raio, aco.fy, min(n, 1.0))]


def _deslocamento(x: Modelada, casos) -> float:
    """mm: o maior deslocamento horizontal do poste na chegada, com as cargas de serviço e sem a segunda ordem."""
    from estructo.analitico.solver import nucleo as nu
    if x.v["topo"] == cj.PRESO:
        return 0.0
    um = {"gama_peso_proprio": 1.0, "gama_permanente": 1.0, "gama_variavel": 1.0}
    cargas = [x.com_peso(rumo, q, um) for _n, rumo, q in casos]
    u = np.array(nu.deslocamentos_varios([nu.Problema(x.m.nos, x.m.elementos, {x.pe: (True,) * 6}, q) for q in cargas])).reshape(len(cargas), -1, 6)
    return 1000 * float(np.max(np.hypot(u[:, x.chegada, 0], u[:, x.chegada, 1])))


def _faltas(v: dict, piores: dict, andou: float, falta, sem_catalogo: bool) -> None:
    def br(q, casas=1):
        return f"{q:.{casas}f}".replace(".", ",")
    falta(f"laje ou fundação embaixo do poste, que recebe até {br(piores['n'])} kN para baixo, {br(piores['m'])} kN·m e {br(piores['h'])} kN de lado, de cálculo")
    if v["topo"] == cj.PRESO:
        falta(f"ligação da chegada com o piso de cima e força dela nas nervuras da chegada, que seguram o poste com até {br(piores['topo'])} kN de lado, de cálculo")
    else:
        falta(f"vibração, com o poste livre em cima; em serviço ele anda até {br(andou, 0)} mm de lado na chegada")
    if sem_catalogo:
        falta(f"fixação do pé; não há dado de catálogo para chumbadores de {v['chumbador']}")
