"""AS.10b: a escada helicoidal, num modelo de barras só dela (D-3715 e D-3716). Sem Qt.

O poste, as nervuras, as chapas de ponta e os montantes formam um pórtico espacial elástico engastado no pé; o corrimão e as travessas só pesam, e
cada montante leva sozinho a força do corrimão, a favor da segurança. Os tubos seguem a NBR 8800; as chapas em pé, a flexão com flambagem lateral.

Com a chegada ligada na viga do piso de cima (AS.10d, D-3718), o poste se prende por ela, na articulação do eixo da viga, e a escada se resolve duas
vezes: com a viga segurando também o peso e com ela só segurando de lado, para o caso de ela ceder.

O modelo usa o ângulo de quem sobe, tanto na escada que gira para um lado quanto na que gira para o outro. Forças em kN, comprimentos do modelo em m,
ligações em mm.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco import ligacoes_escada as le
from estructo.aco import parede_do_tubo as pt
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
CHEGADA, FRENTE, COSTELA = "nervura da chegada", "chapa da frente", "costela"
PAREDE_NA_NERVURA, PAREDE_NO_PAR = "Parede do poste na nervura", "Parede do poste nas duas nervuras"
PAREDE_NO_GRUPO, PAREDE_NO_MONTANTE = "Parede do poste nas nervuras da chegada juntas", "Parede do montante na solda"
JUNTAS = "a NBR 16239 não trata de nervuras vizinhas juntas"
NA_PONTA = "a NBR 16239 trata de chapa no meio do tubo, e não na ponta dele"
SO_DE_LADO = ", com a viga de cima cedendo"


def _polar(r: float, a: float, z: float) -> tuple[float, float, float]:
    return r * math.cos(a), r * math.sin(a), z


class Modelada:
    """O modelo da escada resolvida `s` e onde as cargas entram."""

    def __init__(self, s: mh.Helicoidal, v: dict):
        self.s, self.v, self.m = s, v, Modelo()
        self.secoes = {POSTE: secao(v["poste"]), MONTANTE: secao(v["montante"]), NERVURA: _Chata(v["h_nervura"] / 1000, v["t_nervura"] / 1000)}
        self.secoes[PONTA] = self.secoes[NERVURA]
        self.secoes[CHEGADA] = _Chata(mh.altura_da_chegada(v, s.e) / 1000, v["t_nervura"] / 1000)
        self.secoes[FRENTE] = self.secoes[COSTELA] = _Chata(v["h_topo"] / 1000, v["t_topo"] / 1000)
        m, meia_altura = self.m, s.alt - v["h_nervura"] / 2000
        # em meia altura das nervuras
        alturas = [g.z - (v["t_piso"] / 1000 + self.secoes[CHEGADA].h / 2 if s.piso and g is s.degraus[-1] else meia_altura) for g in s.degraus]
        self.pe = m.no(0.0, 0.0, 0.0)
        m.linha(POSTE, [(0.0, 0.0, z) for z in (0.0, *alturas, s.topo)], self.secoes[POSTE], (1.0, 0.0, 0.0))
        m.presos = {self.pe: ("pé", 0)}
        self.chegada = m.no(0.0, 0.0, alturas[-1])
        self.na_viga: list[int] = []                         # os nós da ligação no piso de cima, no eixo da viga
        self.cantos: dict[int, int] = {}                     # nervura da chegada → nó da chapa da frente sob o montante
        self.areas: dict[int, list[tuple[int, float]]] = {}  # degrau → [(nó da nervura, m² de piso que ele leva)]
        self.permanente: dict[int, float] = {}               # nó → kN, além do peso das peças
        self.pontas: dict[tuple[int, int], int] = {}         # (degrau, nervura) → nó da ponta
        self.meios: dict[int, int] = {}                      # degrau → nó do meio da primeira chapa de ponta
        montantes = mh.montantes(s, v) if v["guarda"] else []
        for g, z in zip(s.degraus, alturas):
            if s.piso and g is s.degraus[-1]:
                self._chegada(g, z, montantes[-2:])
            else:
                self._degrau(g, z)
        if v["topo"] == cj.PRESO:
            presos = self.na_viga or [self.chegada]
            m.presos.update((n, ("chegada", k)) for k, n in enumerate(presos))
            m.rotulas = set(self.na_viga)
            m.de_lado = set() if self.na_viga else {self.chegada}
        # (degrau, nervura, para onde o corrimão empurra, raio, nó)
        self.postes = [(q.degrau, q.nervura, q.fora, q.r, self._montante(q, alturas[q.degrau.k - 1])) for q in montantes]
        eixo = [_polar(q.r, q.a, q.degrau.z) for q in montantes]
        if s.piso and eixo:                                  # o trecho do canto ao poste, que leva metade dele no alto do poste
            alto = m.no(0.0, 0.0, s.topo)
            self.postes.append((s.degraus[-1], None, montantes[-1].fora, 0.0, alto))
            eixo.append(_polar(s.r0, montantes[-1].a, s.H))
        juntos = [i != len(eixo) - 3 for i in range(len(eixo) - 1)] if s.piso else [True] * (len(eixo) - 1)              # a passagem não tem corrimão
        vaos = [math.dist(a[:2], b[:2]) if j else 0.0 for a, b, j in zip(eixo, eixo[1:], juntos)]
        self.vaos = [math.dist(a, b) if j else 0.0 for a, b, j in zip(eixo, eixo[1:], juntos)]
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

    def _chegada(self, g: mh.Degrau, z: float, cantos) -> None:
        """As nervuras vão do poste à chapa da frente, que corre de canto a canto, e em dois lugares dela a ligação segue até o eixo da viga."""
        m, s, v, q = self.m, self.s, self.v, self.s.piso
        meio = q.frente - v["t_topo"] / 2000                 # da chapa da frente
        ate, chapa = mh.fim_do_piso(s), self.secoes[CHEGADA]

        def na_frente(n, t, z_):
            r, a = math.hypot(n, t), q.rumo + math.atan2(t, n)
            return m.no(*_polar(r, a, z_))
        angulos = [a - q.rumo for a in g.nervuras]
        frente, por_no = {}, {}
        for i, (a, giro) in enumerate(zip(g.nervuras, angulos)):
            raios = np.linspace(s.r0, meio / math.cos(giro), PARTES + 1)
            limites = [s.r0, *((x + y) / 2 for x, y in zip(raios, raios[1:])), ate / math.cos(giro)]
            nos = [m.no(*_polar(r, a, z)) for r in raios]
            m.barra(RIGIDA, m.no(0.0, 0.0, z), nos[0], chapa, (0.0, 0.0, 1.0))
            for x, y in zip(nos, nos[1:]):
                m.barra(CHEGADA, x, y, chapa, (0.0, 0.0, 1.0))
            self.pontas[g.k, i] = nos[-1]
            frente[meio * math.tan(giro)] = nos[-1]
            # metade de cada painel ao lado: o triângulo até a borda menos a fatia do poste
            area = sum((ate ** 2 * abs(math.tan(o) - math.tan(giro)) - s.r0 ** 2 * abs(o - giro)) / 4 for o in (*angulos[max(i - 1, 0):i], *angulos[i + 1:i + 2]))
            por_no.update((n, area * (b * b - c * c) / (limites[-1] ** 2 - s.r0 ** 2)) for n, c, b in zip(nos, limites, limites[1:]))
        t0, t1 = sorted(frente)[:2]
        self.meios[g.k] = frente[(t0 + t1) / 2] = na_frente(meio, (t0 + t1) / 2, z)
        for t in q.lugares:
            na_chapa = frente[t] = na_frente(meio, t, z)
            fim = na_frente(q.eixo, t, q.z)
            if q.aco:
                de = na_frente(meio, t, q.z)
                m.barra(RIGIDA, na_chapa, de, chapa, (math.cos(q.rumo), math.sin(q.rumo), 0.0))
                m.barra(COSTELA, de, fim, self.secoes[COSTELA], (0.0, 0.0, 1.0))
            else:
                m.barra(RIGIDA, na_chapa, fim, chapa, (0.0, 0.0, 1.0))
            self.na_viga.append(fim)
        for c in cantos:
            t = c.r * math.sin(c.a - q.rumo)
            self.cantos[c.nervura] = frente[t] = na_frente(meio, t, z)
        ordem = [frente[t] for t in sorted(frente)]
        self.painel = meio * max(math.tan(b) - math.tan(a) for a, b in zip(angulos, angulos[1:]))
        for x, y in zip(ordem, ordem[1:]):
            m.barra(FRENTE, x, y, self.secoes[FRENTE], (0.0, 0.0, 1.0))
        self.areas[g.k] = list(por_no.items())
        for n, area in por_no.items():
            m.peso[n] += v["t_piso"] / 1000 * PESO_ESPECIFICO * area
            self.permanente[n] = self.permanente.get(n, 0.0) + v["permanente"] * area

    def _montante(self, q: mh.Montante, z: float) -> int:
        g, a, r = q.degrau, q.a, q.r
        base, topo = self.m.no(*_polar(r, a, z)), self.m.no(*_polar(r, a, g.z + self.v["altura_gc"] - secao(self.v["corrimao"]).h / 2))
        self.m.barra(RIGIDA, self.cantos[q.nervura] if self.s.piso and g is self.s.degraus[-1] else self.pontas[g.k, q.nervura], base, self.secoes[NERVURA], (0.0, 0.0, 1.0))
        self.m.barra(MONTANTE, base, topo, self.secoes[MONTANTE], (math.cos(q.fora), math.sin(q.fora), 0.0))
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


def da_chapa(nome: str, f: np.ndarray, s: _Chata, aco: Aco, lb: float, k_lb: float = 2.0) -> Conferencia:
    """Linhas (N, Vy, Vz, T, My, Mz) com My na altura da chapa: (N/NRd + Mx/MRd,x + My/MRd,y)² + (T/TRd + V/VRd)² ≤ 1 (5.5.2.3)."""
    nr, _mpl, my, tr, vr = s.resiste(aco.fy)
    mx = momento_da_chapa(s, aco, lb)
    # a compressão das nervuras é pequena: com o χ de quem flamba no lado fraco, com `k_lb`·lb: 2 em balanço
    lambda0 = k_lb * lb / (s.t / math.sqrt(12)) / math.pi * math.sqrt(aco.fy / E)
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


def _limites_da_parede(s: SecaoAco) -> str:
    """O primeiro limite de 6.2.1 e 6.1.2 h) que o tubo redondo não atende; vazio, a norma vale."""
    d, t = 1000 * s.h, 1000 * s.tw
    ruim = next((c for c in pt.disposicoes(pt.Parede(True, d, d, t, 1.0, 1.0, 1.0, 1.0)) if not c.ok), None)
    return "" if ruim is None else f"a parede de {t:.2f} mm está fora do que a NBR 16239, 6.2.1, aceita (de {max(d / 50, pt.MAIS_FINA):.2f} a {d / 10:.2f} mm)".replace(".", ",").replace("6,2,1", "6.2.1")


def parede_do_tubo(titulo: str, f: np.ndarray, s: SecaoAco, h: float, entre: float, aco: Aco, n: float) -> list[Conferencia]:
    """A parede de um tubo redondo sob uma chapa em pé de `h` mm: a flexão pela NBR 16239, Tabela 21, e o corte junto da solda (D-3716), como em `parede_do_tubo.verificar`.
    `n`: tensão no tubo sobre fy; o momento de lado vira binário entre duas linhas a `entre` mm."""
    p = pt.Parede(True, 1000 * s.h, 1000 * s.h, 1000 * s.tw, aco.fy, aco.fu, 0.0, h, n * GAMA_A1)
    casos = [pt.verificar(p, abs(x[0]) + 1000 * abs(x[5]) / entre, x[2], x[4]) for x in f]
    flexao, corte = (max(q, key=lambda c: c.aproveitamento) for q in zip(*casos))
    return [replace(flexao, titulo=titulo), replace(corte, titulo=_da_puncao(titulo))]


def _da_puncao(titulo: str) -> str:
    return titulo.replace("Parede", "Punção na parede", 1)


def parede_no_par(titulo: str, a: np.ndarray, b: np.ndarray, s: SecaoAco, h: float, larg: float, aco: Aco, n: float) -> list[Conferencia]:
    """Duas nervuras vizinhas, em linhas iguais de `a` e `b`, apertam a mesma faixa da parede: juntas, como as mesas de um perfil I de `larg` mm de
    largura (NBR 16239, Tabela 3: 4,4 + 22·β² no lugar de 5,5, M = h·N/(1 + 0,25·η) e o momento ao quadrado, 6.2.2.2). Na punção a faixa entre as duas sai inteira, só com
    os dois planos de fora. A D-3716 marca a analogia, fora da faixa da tabela (β ≥ 0,4)."""
    d, t = 1000 * s.h, 1000 * s.tw
    p = pt.Parede(True, d, d, t, aco.fy, aco.fu, 0.0, h, n * GAMA_A1)
    axial, m, v = np.abs(a[:, 0] + b[:, 0]), np.abs(a[:, 4] + b[:, 4]), np.abs(a[:, 2] + b[:, 2])
    eta = min(h / d, pt.MAIS_LONGA)
    nr = pt.forca_resistente(p) * (4.4 + 22 * min(larg / d, 1.0) ** 2) / 5.5
    mr = min(h, pt.MAIS_LONGA * d) * nr / (1 + 0.25 * eta) / 1e3
    puxa = m * nr / mr
    junta = (axial + np.sqrt(axial ** 2 + 4 * puxa ** 2)) / 2                         # a força sozinha que aproveita tanto quanto as duas
    k = int(np.argmax(junta))
    flexao = Conferencia(titulo, "NBR 16239, Tab. 3", float(junta[k]), nr, "kN", passos=(
        ba.Passo("N", axial[k], "kN"), ba.Passo("M", m[k], "kN·m"), ba.Passo("β", larg / d, ""), ba.Passo("η", eta, ""), ba.Passo("kp", pt.fator_da_compressao(True, p.uso), ""),
        ba.Passo("MRd", mr, "kN·m")))
    corte = max((pt.verificar(p, *x)[1] for x in zip(axial, v, m)), key=lambda c: c.aproveitamento)
    return [flexao, replace(corte, titulo=_da_puncao(titulo))]


def paredes_no_grupo(raizes: np.ndarray, angulos, s: SecaoAco, h: float, t: float, aco: Aco, n: float) -> list[Conferencia]:
    """Três ou mais nervuras seguidas da chegada: como em `parede_no_par`, com a soma das forças no rumo do meio delas e a largura de fora a fora. Na punção
    a faixa inteira sai só com os dois planos de fora, qualquer que seja o número delas (D-3718)."""
    saida = []
    for quantas in range(3, len(angulos) + 1):
        for i in range(len(angulos) - quantas + 1):
            a = np.array(angulos[i:i + quantas])
            soma = (raizes[i:i + quantas] * np.cos(a - (a[0] + a[-1]) / 2)[:, None]).sum(axis=0)[None]
            larg = 1000 * s.h * math.sin(min((a[-1] - a[0]) / 2, math.pi / 2)) + t
            saida += parede_no_par(PAREDE_NO_GRUPO, soma, np.zeros_like(soma), s, h, larg, aco, n)
    return saida


def do_piso(s: mh.Helicoidal, v: dict, aco: Aco, gamas: dict) -> list[Conferencia]:
    """A chapa do piso como uma faixa biapoiada nas nervuras, onde o vão é maior: junto da chapa de ponta (D-3716)."""
    saida, t = [], v["t_piso"]
    g = max(s.degraus[:-1] if s.piso else s.degraus, key=lambda x: x.meia)
    L = 2 * (s.corda(g) - v["t_nervura"] / 1000) * math.tan(g.meia)
    pp = (gamas["gama_peso_proprio"] * t / 1000 * PESO_ESPECIFICO + gamas["gama_permanente"] * v["permanente"]) * L * L / 8
    P, por_m = gamas["gama_variavel"] * CONCENTRADA, t * t / 4 * aco.fy / GAMA_A1 / 1000                                   # kN·m/m
    faixa = min(QUADRADO + L / 2, s.corda(g) - s.r0)
    for nome, m, passos in (("Flexão do piso com a força concentrada", pp + P * (L / 4 - QUADRADO / 8) / faixa, (ba.Passo("P", P, "kN"), ba.Passo("faixa", faixa, "m"))),
                            ("Flexão do piso com a sobrecarga", pp + gamas["gama_variavel"] * v["variavel"] * L * L / 8, ())):
        saida.append(Conferencia(nome, "5.4.2", m, por_m, "kN·m/m", passos=(*passos, ba.Passo("vão", L, "m"), ba.Passo("t", t, "mm"))))
    return saida


def do_piso_da_chegada(s: mh.Helicoidal, v: dict, aco: Aco, gamas: dict) -> list[Conferencia]:
    """Como em `do_piso`, no painel mais largo, junto da chapa da frente; e o balanço dela à viga de aço, com a força concentrada na borda, espalhada a
    45° de um lado e do outro (D-3718)."""
    g, q, t = s.degraus[-1], s.piso, v["t_piso"]
    fixa, P = gamas["gama_peso_proprio"] * t / 1000 * PESO_ESPECIFICO + gamas["gama_permanente"] * v["permanente"], gamas["gama_variavel"] * CONCENTRADA
    por_m = t * t / 4 * aco.fy / GAMA_A1 / 1000                                  # kN·m/m
    L = q.frente * max(math.tan(b - q.rumo) - math.tan(a - q.rumo) for a, b in zip(g.nervuras, g.nervuras[1:]))
    total = fixa + gamas["gama_variavel"] * v["variavel"]
    passos = (ba.Passo("vão", L, "m"), ba.Passo("t", t, "mm"))
    saida = [Conferencia("Flexão do piso da chegada com a força concentrada", "5.4.2", fixa * L * L / 8 + P * (L / 4 - QUADRADO / 8) / (QUADRADO + L / 2), por_m, "kN·m/m",
                         passos=(ba.Passo("P", P, "kN"), *passos)),
             Conferencia("Flexão do piso da chegada com a sobrecarga", "5.4.2", total * L * L / 8, por_m, "kN·m/m", passos=passos)]
    b = mh.fim_do_piso(s) - q.frente
    if b > 1e-6:
        braco = max(b - QUADRADO / 2, b / 2)
        saida.append(Conferencia("Flexão do piso entre a chegada e a viga", "5.4.2", max(total * b * b / 2, fixa * b * b / 2 + P * braco / (QUADRADO + 2 * braco)), por_m,
                                 "kN·m/m", passos=(ba.Passo("P", P, "kN"), ba.Passo("balanço", b, "m"), ba.Passo("t", t, "mm"))))
    return saida


def _nos_eixos(r, rumo: float) -> tuple[float, float, float]:
    """(para dentro da viga, de través, para cima), dos eixos do modelo."""
    return r[0] * math.cos(rumo) + r[1] * math.sin(rumo), r[1] * math.cos(rumo) - r[0] * math.sin(rumo), r[2]


def _na_viga(edificio, s: mh.Helicoidal, v: dict, barras: dict, aco_do_perfil, aco: Aco, fw: float, falta):
    """A função (forças das duas nervuras na viga, em linhas) → conferências da ligação."""
    from estructo.aco.pe_topo_escada import CHUMBADORES, topo_no_aco
    q = s.piso
    pav, viga = next(((p, x) for p in edificio.pavimentos for x in p.vigas if x.id == q.id), (None, None))
    if q.aco:
        nome = viga.perfil if viga is not None else barras[q.id].perfil
        sv, zs, alto = secao(nome), [1000 * (z - q.chapa[0]) for z in mh.alturas(q)], 1000 * (q.chapa[1] - q.chapa[0])
        do_furo = 1000 * (q.alma - q.face + mh.FOLGA_NO_TOPO + mh.BORDA_NO_TOPO)
        borda, t = 1000 * mh.BORDA_NO_TOPO, v["t_topo"]

        def no_aco(fs):
            return [replace(k, titulo=k.titulo.replace("longarina no topo", "costela")) for f in fs for k in topo_no_aco(f, zs, alto, borda, do_furo, do_furo + 1000 * (q.eixo - q.alma), t, v["parafuso_topo"], v["perna"], fw,
                                                       (t, aco.fu), (1000 * sv.tw, aco_do_perfil(nome).fy), aco)]
        return no_aco
    d = CHUMBADORES[v["chumbador_topo"]]
    if d is None:
        falta(f"ligação da chegada; não há dado de catálogo para chumbadores de {v['chumbador_topo']}")
        return lambda fs: []
    fck = edificio.fck_protendido(pav) if viga.protensao != "Não" else edificio.fck_do_pavimento(pav)
    ys = [1000 * t for t in q.lugares]
    bloco = (2000 * min(q.topo - q.z, q.z - q.fundo), 2000 * q.pontas, 2000 * (q.eixo - q.face))
    return lambda fs: chegada_no_concreto(fs, ys, mh.furos_no_concreto(v), v["t_topo"], v["t_nervura"], 1000 * (q.eixo - q.face), d, bloco, fck, aco)


def chegada_no_concreto(fs, ys, furos, t: float, larg: float, do_eixo: float, d: float, bloco, fck: float, aco: Aco) -> list[Conferencia]:
    """A chapa da frente chumbada na face da viga: em dois lugares, com quatro chumbadores em cada um. Os oito formam um grupo só quando
    os cones, ou as cunhas até a borda da viga, dos dois lugares se cruzam (EN 1992-4, 7.2.1.4 e 7.2.2.5: 3·hef e 3·c1). `fs`: (para dentro da viga, de
    través, para cima) de cada lugar na viga, no eixo dela; `ys`: de través, dos lugares; `furos`: (para cima, de través) em volta de cada um. O momento até o
    eixo da viga puxa a fila de cima ou a de baixo e a força de través, com o mesmo braço, a coluna de um lado."""
    from estructo.aco import ancoragem as anc
    from estructo.aco import base_pilar as bp
    from estructo.aco.pe_topo_escada import _base, _do_grupo
    meio, n = sum(ys) / len(ys), len(furos)
    z, y = max(p[0] for p in furos) * 2, max(p[1] for p in furos) * 2
    borda = 30.0                                             # mm: a menor da chapa em volta dos furos
    longe = max(ys) - min(ys) - y >= max(3 * anc.PARABOLTS[d].hef, 1.5 * bloco[0])
    grupos = [[k] for k in range(len(ys))] if longe else [list(range(len(ys)))]
    saida, pior = [], 0.0
    for grupo, lado in ((g, x) for g in grupos for x in (1.0, -1.0)):
        base, nomes = _base([(em_pe, ys[i] + de_lado - meio) for i in grupo for em_pe, de_lado in furos], (z + 2 * borda, max(ys) - min(ys) + y + 2 * borda), t,
                            bloco, fck, 0.0, d, 10_000.0)
        ns, vs, total, aperta = {}, {}, np.zeros(2), 0.0
        for k, nome in enumerate(nomes):
            (fx, fy, fz), (em_pe, de_lado) = fs[grupo[k // n]], furos[k % n]
            de_pe, de_banda = abs(fz) * do_eixo / z, abs(fy) * do_eixo / y       # kN em cada fila de dois
            ns[nome] = max(0.0, -fx) / n + (de_pe / 2 if em_pe * lado > 0 else 0.0) + (de_banda / 2 if de_lado * lado > 0 else 0.0)
            vs[nome] = (fz / n, fy / n)
            total, aperta = total + vs[nome], aperta + (de_pe + de_banda) / n
        e = bp.EsforcoBase(aperta, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (ns[k], math.hypot(*vs[k])) for k in nomes}, math.hypot(*total), vs)
        saida += _do_grupo("Chumbadores da chegada", base, e)
        pior = max(pior, *ns.values())
    b = y / 2 - larg / 2
    if pior > 0.0:
        saida.append(le.placa_rigida("Flexão da chapa da frente nos chumbadores", t, b, min(1.75 * b, borda) + min(1.75 * b, z / 2), d, pior, aco.fu))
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
def verificar(c, chapas: dict, barras: dict, aco_do_perfil, gamas: dict, faltas: dict, edificio=None) -> list:
    """`PerfilVerificado` do poste, dos degraus, do guarda-corpo e do pé da macro `c`. `faltas` como em `aco.escadas`."""
    from estructo.aco.escadas import _conferidas, _piores
    from estructo.aco.pe_topo_escada import CHUMBADORES
    from estructo.aco.verificacao_edificio import PerfilVerificado
    v, por_id = cj.conferir(cj.HELICOIDAL, c.parametros), {**barras, **chapas}

    def falta(texto):
        faltas.setdefault((TIPO, texto), []).append(c.nome)
    try:
        feitas = mh.escada_helicoidal(c, v, edificio)
    except cj.ConjuntoInvalido:
        falta("resistência; aplique a macro de novo")
        return []
    if not _como_na_macro(c, feitas, por_id):
        falta("resistência, porque as peças não estão como a macro as faz; aplique a macro de novo")
        return []
    s = mh.resolver(c, v, edificio)
    x = Modelada(s, v)
    m, tipos, casos = x.m, np.array(x.m.tipos), x.casos()
    # o peso também com 1,0: no pé ele alivia os chumbadores (NBR 8681, permanentes favoráveis)
    a_favor = {**gamas, "gama_peso_proprio": 1.0, "gama_permanente": 1.0}
    todos = [(nome + fim, rumo, q, g) for fim, g in (("", gamas), (", com o peso a favor", a_favor)) for nome, rumo, q in casos]
    cargas = [x.com_peso(rumo, q, g) for _nome, rumo, q, g in todos]
    esforcos, reacoes = resolver(m, cargas)
    if s.piso:                                               # a viga que cede deixa o peso para o poste
        m.de_lado = set(x.na_viga)
        outros, outras = resolver(m, cargas)
        todos += [(nome + SO_DE_LADO, *resto) for nome, *resto in todos]
        esforcos, reacoes = np.concatenate([esforcos, outros]), {n: np.concatenate([r, outras[n]]) for n, r in reacoes.items()}
    poste, chapa, fw = x.secoes[POSTE], buscar_aco(v["aco"]), le.eletrodo("E70XX")
    aco = {k: aco_do_perfil(v[k]) for k in ("poste", "montante", "corrimao")}
    preso = v["topo"] == cj.PRESO
    kl = (1.0 if preso else 2.1) * s.H                       # 2,1: engastada embaixo e livre em cima (NBR 8800:2008, E.1)
    das_nervuras = [k for k, t in enumerate(m.tipos) if t in (NERVURA, CHEGADA)]
    na_raiz = np.array(das_nervuras[::PARTES])
    nas_pontas = np.array(das_nervuras[PARTES - 1::PARTES])
    vizinhas = np.array([k for k, (g, i) in enumerate(x.pontas) if (g, i + 1) in x.pontas])                               # a primeira de cada par
    normais = s.degraus[:-1] if s.piso else s.degraus
    lb = max(s.corda(g) / math.cos(g.meia) for g in normais) - s.r0
    da_chegada = max(s.piso.frente / math.cos(a - s.piso.rumo) for a in s.degraus[-1].nervuras) - s.r0 if s.piso else 0.0
    entre = 2000 * s.r0 * math.sin(min(g.meia for g in s.degraus))
    perna, h, t, h_chegada = lg.perna_minima(v["t_nervura"]), v["h_nervura"], v["t_nervura"], mh.altura_da_chegada(v, s.e)
    cheias = len(na_raiz) - (len(s.degraus[-1].nervuras) if s.piso else 0)       # as nervuras dos degraus vêm antes das da chegada ligada na viga
    por: dict[str, list[Verificacao]] = {}
    piores = {"n": 0.0, "m": 0.0, "h": 0.0, "topo": 0.0, "v": 0.0}
    na_viga = _na_viga(edificio, s, v, barras, aco_do_perfil, chapa, fw, falta) if s.piso else None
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
                        duas_linhas("Solda da nervura na chapa de ponta", ponta[:cheias], h, t, perna, fw)])
        for chave, quais, pares, alto in ((NERVURA, slice(cheias), vizinhas[vizinhas < cheias], h), (CHEGADA, slice(cheias, None), vizinhas[vizinhas >= cheias], h_chegada)):
            if len(raiz[quais]):
                somar(chave, [duas_linhas("Solda da nervura no poste", raiz[quais], alto, t, v["perna"], fw),
                              *parede_do_tubo(PAREDE_NA_NERVURA, raiz[quais], poste, alto, entre, aco["poste"], cheio),
                              *parede_no_par(PAREDE_NO_PAR, raiz[pares], raiz[pares + 1], poste, alto, entre + t, aco["poste"], cheio)])
        da_chegada_ = raiz[-len(s.degraus[-1].nervuras):]
        somar(CHEGADA if s.piso else NERVURA, paredes_no_grupo(da_chegada_, s.degraus[-1].nervuras, poste, h_chegada if s.piso else h, t, aco["poste"], cheio))
        if s.piso:
            somar(CHEGADA, [duas_linhas("Solda da nervura na chapa da frente", ponta[cheias:], h_chegada, t, v["perna"], fw)])
        if MONTANTE in pontas:
            tubo, base = x.secoes[MONTANTE], f[tipos == MONTANTE][:, :6]
            somar(MONTANTE, [*do_tubo("do montante", base, tubo, aco["montante"], 2.1 * v["altura_gc"], v["altura_gc"]), *_pe_do_montante(base, tubo, h, t, aco["montante"], fw)])
        M, H = b2 * math.hypot(r[3], r[4]), math.hypot(r[0], r[1])
        piores.update(n=max(piores["n"], n), m=max(piores["m"], M), h=max(piores["h"], H))
        if s.piso:
            f_ = f[tipos == CHEGADA].reshape(-1, 6), f[tipos == FRENTE].reshape(-1, 6)
            somar(CHEGADA, [da_chapa("da nervura da chegada", f_[0], x.secoes[CHEGADA], chapa, da_chegada, 1.0), da_chapa("da chapa da frente", f_[1], x.secoes[FRENTE], chapa, x.painel, 1.0)])
            da_viga = np.array([_nos_eixos(-reacoes[k][caso], s.piso.rumo) for k in x.na_viga])
            piores["topo"], piores["v"] = max(piores["topo"], math.hypot(*da_viga[:, :2].sum(axis=0))), max(piores["v"], abs(da_viga[:, 2].sum()))
            if s.piso.aco:
                raiz_ = f[tipos == COSTELA][:, :6]
                somar(CHEGADA, [da_chapa("da costela", raiz_, x.secoes[COSTELA], chapa, s.piso.eixo - s.piso.frente, 1.0),
                                duas_linhas("Solda da costela", raiz_, v["h_topo"], v["t_topo"], v["perna"], fw)])
            somar(CHEGADA, na_viga(da_viga))
        elif preso:
            piores["topo"] = max(piores["topo"], math.hypot(*reacoes[x.chegada][caso][:2]))
        if CHUMBADORES[v["chumbador"]] is not None:
            somar("pé", placa_do_pe(v, poste, chapa, n, M, H, fw))
    por[NERVURA] += _conferidas(do_piso(s, v, chapa, gamas), "Força num degrau")
    if x.vaos:
        L, tubo = max(x.vaos), secao(v["corrimao"])
        Q = gamas["gama_variavel"] * v["horizontal"]
        por[MONTANTE] += _conferidas(do_tubo("do corrimão", np.array([[0.0, 0.0, Q * L / 2, 0.0, Q * L * L / 8, 0.0]]), tubo, aco["corrimao"], L, L), "Força no corrimão")
    if s.piso:
        por[CHEGADA] += _conferidas(do_piso_da_chegada(s, v, chapa, gamas), "Força num degrau")
    _faltas(s, v, piores, _deslocamento(x, casos), falta, CHUMBADORES[v["chumbador"]] is None, puxa_por_mm(x) if s.piso else 0.0)
    saida = []
    for chave, i, comp, aco_ in ((POSTE, c.barras["PO"], s.topo, aco["poste"].nome), ("degrau", c.criadas["RB1A"], lb, chapa.nome),
                                 (CHEGADA, c.criadas.get(f"EX{s.degraus[-1].k}A"), da_chegada, chapa.nome),
                                 ("guarda-corpo", c.barras.get("MT1A"), v["altura_gc"], aco["montante"].nome), ("pé", c.criadas["PB"], 0.0, chapa.nome)):
        feitas_ = por.get({"degrau": NERVURA, "guarda-corpo": MONTANTE}.get(chave, chave))
        if not feitas_:
            continue
        p = por_id[i]
        kl_ = kl if chave == POSTE else comp
        saida.append(PerfilVerificado(p.id, f"{c.nome}-{'chegada' if chave == CHEGADA else chave}", TIPO, p.perfil if hasattr(p, "perfil") else f"Chapa {p.descricao}", aco_, comp, (kl_, kl_), kl_, (),
                                      verificacoes=_piores(feitas_)))
    motivos = {nome: m for q, m in ((PAREDE_NO_PAR, JUNTAS), (PAREDE_NO_GRUPO, JUNTAS), (PAREDE_NO_MONTANTE, NA_PONTA)) for nome in (q, _da_puncao(q))}
    for q, tubo in ((PAREDE_NA_NERVURA, poste), (PAREDE_NO_MONTANTE, x.secoes.get(MONTANTE))):
        if tubo is not None and (motivo := _limites_da_parede(tubo)):
            motivos |= {q: motivo, _da_puncao(q): motivo}
    return so_reprova(saida, "poste e dos montantes", motivos, falta)


def _pe_do_montante(base: np.ndarray, s: SecaoAco, h: float, t: float, aco: Aco, fw: float) -> list[Conferencia]:
    """A barra é vertical (N, Vy, Vz, T, My, Mz): o que ela faz na chapa de ponta passa aos eixos dos dois filetes em pé, um de cada lado do encosto."""
    # para fora: Vz com My em volta da horizontal; o momento em volta do rumo do degrau (Mz) gira os filetes no plano da chapa
    q = np.stack([base[:, 2], base[:, 1], base[:, 0], base[:, 5], base[:, 4], base[:, 3]], axis=1)
    raio = 500 * s.h
    n = float(np.max(np.abs(base[:, 0]) / s.area + np.hypot(base[:, 4], base[:, 5]) / s.wx)) / 1000 / aco.fy
    return [duas_linhas("Solda do montante", q, h, raio, lg.perna_minima(min(1000 * s.tw, t)), fw),
            *parede_do_tubo(PAREDE_NO_MONTANTE, q, s, h, raio, aco, min(n, 1.0))]


def _deslocamento(x: Modelada, casos) -> float:
    """mm: o maior deslocamento horizontal do poste na chegada, com as cargas de serviço e sem a segunda ordem."""
    from estructo.analitico.solver import nucleo as nu
    if x.v["topo"] == cj.PRESO:
        return 0.0
    um = {"gama_peso_proprio": 1.0, "gama_permanente": 1.0, "gama_variavel": 1.0}
    cargas = [x.com_peso(rumo, q, um) for _n, rumo, q in casos]
    u = np.array(nu.deslocamentos_varios([nu.Problema(x.m.nos, x.m.elementos, {x.pe: (True,) * 6}, q) for q in cargas])).reshape(len(cargas), -1, 6)
    return 1000 * float(np.max(np.hypot(u[:, x.chegada, 0], u[:, x.chegada, 1])))


def puxa_por_mm(x: Modelada) -> float:
    """kN em toda a ligação para a viga descer 1 mm com a chegada: a rigidez dela em balanço no poste, com a viga segurando de lado."""
    from estructo.analitico.solver import nucleo as nu
    presos = {n: (True,) * 6 if n == x.pe else (True, True, *(False,) * 4) for n in x.m.presos}
    u = np.array(nu.deslocamentos_varios([nu.Problema(x.m.nos, x.m.elementos, presos, {n: (0.0, 0.0, -1.0, 0.0, 0.0, 0.0) for n in x.na_viga})])).reshape(-1, 6)
    return len(x.na_viga) / (1000 * float(np.mean(-u[x.na_viga, 2])))


def _faltas(s: mh.Helicoidal, v: dict, piores: dict, andou: float, falta, sem_catalogo: bool, por_mm: float = 0.0) -> None:
    def br(q, casas=1):
        return f"{q:.{casas}f}".replace(".", ",")
    falta(f"laje ou fundação embaixo do poste, que recebe até {br(piores['n'])} kN para baixo, {br(piores['m'])} kN·m e {br(piores['h'])} kN de lado, de cálculo; "
          "no edifício entram só o peso dela e a sobrecarga em todos os degraus")
    if s.piso:
        falta(f"viga do piso de cima, que recebe da chegada até {br(piores['v'])} kN na vertical e {br(piores['topo'])} kN de lado, de cálculo: a flexão de lado e a torção dela; "
              f"cada milímetro que ela descer depois da montagem puxa a chegada com mais {br(por_mm)} kN")
    elif v["topo"] == cj.PRESO:
        falta(f"ligação da chegada com o piso de cima e força dela nas nervuras da chegada, que seguram o poste com até {br(piores['topo'])} kN de lado, de cálculo")
    else:
        falta(f"vibração, com o poste livre em cima; em serviço ele anda até {br(andou, 0)} mm de lado na chegada")
    if sem_catalogo:
        falta(f"fixação do pé; não há dado de catálogo para chumbadores de {v['chumbador']}")
