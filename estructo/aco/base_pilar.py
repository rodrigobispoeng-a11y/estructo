"""MET.14b e MET.10b: base de pilar metálico sobre concreto (NBR 8800:2024, 6.6.5 e 6.7). Sem Qt.

O que a análise de `ligacao_mef` não resolve sozinha: resistência do concreto sob a placa, chumbador, passagem do cortante para o bloco (atrito,
arruelas soldadas ou placa de cisalhamento) e as disposições da Tabela 18, que na norma valem pela verificação do arrancamento.
Entradas em mm e MPa, forças em kN; posições em m. Hipóteses na D-3056."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import ligacoes as lig
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import ClasseParafuso, Conferencia
from estructo.aco.materiais import GAMA_A1, GAMA_A2

GAMA_C = 1.4
FORCA_NULA = 0.01                                           # kN
ALEM_DA_PLACA = 500.0                                        # mm: no desenho, a fundação grande aparece até aqui
MU = 0.45                                                   # placa sobre a argamassa, 6.7.2.2
A36 = ClasseParafuso("ASTM A36", 250, 400, 50.8)
ATRITO, ARRUELAS, CHAVE = "atrito", "arruelas", "chave"
CHAVES = "Placa de cisalhamento", "Placa de cisalhamento, em cruz"
CORTANTE = {ATRITO: "Atrito da placa na argamassa", ARRUELAS: "Chumbadores, com arruelas soldadas na placa", CHAVE: "Placa de cisalhamento"}


@dataclass(frozen=True)
class Disposicao:
    """Uma linha da Tabela 18: mm, com fck em MPa."""
    a1: float                                               # do chumbador à borda da placa
    a2: float                                               # entre chumbadores
    a3: float                                               # do chumbador à face do bloco
    h1: float                                               # embutimento
    h2: float                                               # ponta fora do concreto
    r1: float
    r2: float
    furo: float
    t_arruela: float
    lado_arruela: float
    en: float                                               # argamassa
    fck: float
    nb: float                                               # menor comprimento do bloco


TABELA_18 = {
    19.05: Disposicao(40, 80, 120, 450, 150, 175, 50, 33, 6.3, 50, 40, 20, 800), 22.2: Disposicao(45, 90, 140, 465, 200, 225, 50, 40, 6.3, 65, 50, 20, 800),
    25.4: Disposicao(50, 100, 160, 465, 200, 225, 50, 45, 8.0, 75, 60, 25, 800), 31.8: Disposicao(65, 130, 190, 525, 225, 250, 60, 50, 9.5, 75, 60, 25, 900),
    38.1: Disposicao(80, 160, 230, 610, 250, 275, 70, 60, 9.5, 90, 70, 25, 1200), 44.5: Disposicao(90, 180, 270, 700, 300, 325, 70, 70, 12.5, 100, 80, 25, 1300),
    50.8: Disposicao(100, 200, 300, 850, 350, 375, 100, 80, 16.0, 125, 90, 30, 1300)}


@dataclass
class Chumbador:
    nome: str
    centro: np.ndarray                                      # na face do concreto
    pecas: tuple[str, ...]                                  # a placa de base
    d: float
    embutimento: float
    ancoragem: anc.Ancoragem | None = None                  # nada = porca e arruela embutidas, pela Tabela 18 da NBR 8800
    eixo: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0, 1.0]))

    @property
    def furo(self) -> float:
        return self.ancoragem.furo if self.ancoragem else TABELA_18[self.d].furo

    @property
    def arruela(self) -> tuple[float, float]:
        """(lado, espessura)"""
        return self.ancoragem.arruela if self.ancoragem else (TABELA_18[self.d].lado_arruela, TABELA_18[self.d].t_arruela)

    @property
    def resistencia(self) -> tuple[float, float, float]:
        """Tração e corte do aço, kN, onde a haste escoa na análise; e fub, MPa."""
        a = self.ancoragem
        if a:
            return a.nrd_s, a.vrk_s / a.gama_ms[1], a.aco.fub
        return lig.tracao(0, self.d, A36).rd, lig.corte(0, self.d, A36).rd, A36.fub

    @property
    def folga(self) -> float:
        return self.furo - self.d


@dataclass
class Chave:
    """Placa de cisalhamento soldada por baixo da placa de base, perpendicular à alma do pilar (Figura 24), com penetração total."""
    altura: float                                           # bv, da placa de base à ponta
    largura: float                                          # bh
    t: float
    fy: float
    cruz: bool = False                                      # com outra igual no plano da alma, para o cortante na direção das mesas (D-4321)


@dataclass(frozen=True)
class AoLado:
    """Outra placa de base no mesmo concreto: os cantos da placa e os chumbadores dela, em mm do centro desta placa (D-3554)."""
    nome: str
    placa: np.ndarray
    chumbadores: np.ndarray

    def divisa(self, lx: float, ly: float) -> tuple[np.ndarray, float]:
        """(direção até a vizinha, distância do centro ao plano do meio entre as duas placas): cada base fica com o concreto do seu lado."""
        from shapely.geometry import MultiPoint, box
        from shapely.ops import nearest_points
        a, b = (np.array(q.coords[0]) for q in nearest_points(box(-lx / 2, -ly / 2, lx / 2, ly / 2), MultiPoint(self.placa).convex_hull))
        d = float(np.linalg.norm(b - a))
        if d < 1e-6:
            return np.zeros(2), 0.0
        n = (b - a) / d
        return n, float((a + b) / 2 @ n)


@dataclass
class Base:
    """A placa `placa` (no plano z, com a face de baixo em z = 0) sobre o bloco de concreto."""
    placa: str
    lx: float                                               # placa, na direção da alma (x) e das mesas (y)
    ly: float
    t: float
    bx: float                                               # bloco
    by: float
    altura: float
    fck: float
    argamassa: float
    cortante: str = ATRITO
    chumbadores: list[Chumbador] = field(default_factory=list)
    chave: Chave | None = None
    pilar: float = 0.0                                      # mm, altura do perfil, para a distância à mesa
    ancoragem: anc.Ancoragem | None = None                  # a de todos os chumbadores
    mesa: tuple[float, float] | None = None                 # mm, largura e espessura da mesa do pilar
    tf: float = 0.0                                         # mm, a mesa mais grossa do pilar
    dx: float = 0.0                                         # mm, do centro da placa ao do bloco
    dy: float = 0.0
    vizinhas: tuple[tuple[AoLado, ...], ...] = ()           # as bases ao lado, em cada nó que usa este detalhe
    em_viga: bool = False                                   # chapa na face de uma viga ou de um pilar: a ponta distante dele não rompe com o cortante (D-4447)

    @property
    def razao_areas(self) -> float:
        """A2/A1 da Figura 20: contorno homotético à placa que cabe no bloco, com a inclinação de 2 para 1."""
        bx, by = self.bx - 2 * abs(self.dx), self.by - 2 * abs(self.dy)                    # o contorno tem o mesmo centro da placa
        ate = [bx / self.lx, by / self.ly, 1 + 4 * self.altura / max(self.lx, self.ly)]
        for q in (q for no in self.vizinhas for q in no):                                 # os contornos de duas placas não se sobrepõem (EN 1992-1-1, 6.7)
            n, meio = q.divisa(self.lx, self.ly)
            ate.append(meio / float(abs(n) @ (self.lx / 2, self.ly / 2)) if n.any() else 1.0)
        return max(1.0, min(ate)) ** 2

    def ao_lado(self) -> list[tuple[np.ndarray, ...]]:
        """Os chumbadores de cada base vizinha, em cada nó, do centro do bloco; um nó sem vizinha quando não há nenhuma."""
        return [tuple(self.do_bloco(q.chumbadores) for q in no) for no in self.vizinhas if no] or [()]

    def faces(self, alem: float | None = None) -> tuple[float, float, float, float]:
        """mm, as faces do bloco (x0, x1, y0, y1) a partir do centro da placa; com `alem`, só até essa distância da borda dela, para desenhar."""
        r = [c + s * m / 2 for c, m in ((self.dx, self.bx), (self.dy, self.by)) for s in (-1, 1)]
        if alem is not None:
            r = [s * min(s * v, m / 2 + alem) for v, m, s in zip(r, (self.lx, self.lx, self.ly, self.ly), (-1, 1, -1, 1))]
        return tuple(r)

    def a_vista(self) -> tuple[tuple[float, float, float, float], list[AoLado]]:
        """Para desenhar: as faces até onde se vê o bloco, como em `faces`, e as bases ao lado que aparecem, do primeiro nó que tem vizinha."""
        x0, x1, y0, y1 = self.faces(ALEM_DA_PLACA)
        perto = [q for q in next((no for no in self.vizinhas if no), ()) if math.dist(q.placa.mean(axis=0), (0.0, 0.0)) < 3 * ALEM_DA_PLACA]
        if perto:
            (a, c), (b, d) = (f(np.concatenate([q.placa for q in perto]), axis=0) for f in (np.min, np.max))
            f0, f1, f2, f3 = self.faces()
            x0, x1, y0, y1 = max(f0, min(x0, a - 100)), min(f1, max(x1, b + 100)), max(f2, min(y0, c - 100)), min(f3, max(y1, d + 100))
        return (x0, x1, y0, y1), perto

    def do_bloco(self, pos: np.ndarray) -> np.ndarray:
        """mm, do centro do bloco, de posições a partir do centro da placa."""
        return pos - np.array([self.dx, self.dy])

    def ate_a_mesa(self, x: float, y: float) -> tuple[float, float] | None:
        """mm, do chumbador em (|x|, |y|) ao ponto mais próximo da mesa: na direção da alma e ao lado da ponta. Nada no que fica entre os planos das mesas,
        interno como na base tipo 2 da Figura 21, que só cota o a1 na direção da alma, com o chumbador na frente da mesa (hipótese da D-3756)."""
        fora = x - self.pilar / 2
        if self.pilar <= 0 or fora <= -self.tf:
            return None
        return max(fora, 0.0), max(y - self.mesa[0] / 2, 0.0) if self.mesa else 0.0

    def rigidez_do_concreto(self, fy: float) -> float:
        """kN/m³: k13 da EN 1993-1-8 (Tabela 6.11), Ecm·√A/1,275, por unidade de área. A é a área efetiva do T de uma mesa comprimida (6.2.5),
        com a aba c = t·√(fyd/(3·fjd)) da placa de aço `fy`; o Ecm é o da EN 1992-1-1, como no programa de referência (D-3058)."""
        b, tf = self.mesa or (self.ly, self.lx)
        c = self.t * math.sqrt(fy / GAMA_A1 / (3 * self.sigma_rd))
        area = min(tf + 2 * c, self.lx / 2 if self.mesa else self.lx) * min(b + 2 * c, self.ly)
        return 1e6 * 22 * ((self.fck + 8) / 10) ** 0.3 / 1.275 / math.sqrt(area / 1e6)

    @property
    def sigma_rd(self) -> float:
        return pressao_resistente(self.fck, self.razao_areas)


@dataclass
class EsforcoBase:
    compressao: float                                       # kN, soma do contato
    centro: tuple[float, float]                             # m, da resultante
    ponderada: float                                        # MPa, ∫p²/∫p: onde a placa flexível concentra a carga
    maior: float                                            # MPa, no nó mais carregado
    pressao: np.ndarray                                     # MPa por nó da malha
    chumbadores: dict[str, tuple[float, float]]             # nome → (tração, corte)
    cortante: float                                         # kN, o que o atrito ou a placa de cisalhamento passa; no atrito, com a torção
    cortes: dict[str, tuple[float, float]] = field(default_factory=dict)                # nome → cortante (x, y)
    na_chave: tuple[float, float] = (0.0, 0.0)              # kN, na direção da alma e na das mesas, só com a placa de cisalhamento em cruz


# ------------------------------------------------------------------------------------------------ resistências
def pressao_resistente(fck: float, razao: float) -> float:
    """6.6.5: σc,Rd = 0,85·fck/γc·√(A2/A1) ≤ 1,7·fck/γc."""
    return min(0.85 * math.sqrt(max(razao, 1.0)), 1.7) * fck / GAMA_C


def pressao(b: Base, e: EsforcoBase) -> Conferencia:
    """6.7.1.5 d): compressão dividida pelo retângulo centrado na resultante, como nos casos C2 e C3 da norma, ou a pressão média ponderada
    pela própria pressão, se for maior: placa flexível concentra a carga sob as mesas."""
    lc, bc = (max(m - 2000 * abs(c), 1.0) for m, c in zip((b.lx, b.ly), e.centro))
    norma = 1000 * e.compressao / (lc * bc)
    return Conferencia("Pressão no concreto", "6.6.5", max(norma, e.ponderada), b.sigma_rd, "MPa", passos=(
        Passo("Compressão", e.compressao, "kN"), Passo("ℓc na direção da alma", lc, "mm"), Passo("ℓc na direção das mesas", bc, "mm"),
        Passo("σ no retângulo", norma, "MPa"), Passo("σ ponderada", e.ponderada, "MPa"), Passo("√(A2/A1)", math.sqrt(b.razao_areas)),
        Passo("fck", b.fck, "MPa"), Passo("γc", GAMA_C)))


def compressao_necessaria(b: Base, e: EsforcoBase) -> float:
    """kN: a menor compressão que equilibra a base com o concreto em até σc,Rd e os chumbadores à tração. Dá as equações de ℓc dos casos C1 a C3 e
    T3 (6.7.2.2) e vale nos dois eixos; nos casos T1 e T2 é zero. A alavanca da placa, que a análise soma, fica de fora."""
    from scipy.optimize import linprog
    nx, ny = (max(8, math.ceil(m / 10)) for m in (b.lx, b.ly))
    x, y = (l / 1000 * ((np.arange(k) + 0.5) / k - 0.5) for l, k in ((b.lx, nx), (b.ly, ny)))
    gx, gy = (m.ravel() for m in np.meshgrid(x, y))
    t = np.array([e.chumbadores[c.nome][0] for c in b.chumbadores])
    pos = np.array([np.asarray(c.centro, float)[:2] for c in b.chumbadores]).reshape(-1, 2)
    alvo = np.array([e.compressao - t.sum(), *(e.compressao * np.asarray(e.centro) - t @ pos)])
    cheio = b.sigma_rd * b.lx * b.ly / 1000 / len(gx)                                    # kN por quadrado da placa
    A = np.column_stack([np.vstack([np.ones(len(gx)), gx, gy]), -np.vstack([np.ones(len(t)), pos.T])])
    r = linprog(np.r_[np.ones(len(gx)), np.zeros(len(t))], A_eq=A, b_eq=alvo, bounds=[(0, cheio)] * len(gx) + [(0, None)] * len(t))
    return min(float(r.fun), e.compressao) if r.success else 0.0


def atrito(b: Base, e: EsforcoBase) -> Conferencia:
    """6.7.2.2: VRd = μ·σc·ℓc·ℓy/γa2 ≤ τc,Rd·ℓx·ℓy; sem compressão necessária, o atrito não leva cortante (6.7.2.3)."""
    tau, nc = min(0.2 * b.fck / GAMA_C, 4.0), compressao_necessaria(b, e)
    return Conferencia("Cortante por atrito", "6.7.2.2", e.cortante, min(MU * nc / GAMA_A2, tau * b.lx * b.ly / 1000), passos=(
        Passo("σc·ℓc·ℓy do equilíbrio", nc, "kN"), Passo("μ", MU), Passo("τc,Rd", tau, "MPa"), Passo("γa2", GAMA_A2)))


def tracao(ft: float, d: float) -> Conferencia:
    """6.7.2.2 (db,min) é a 6.3.3.1 com o aço do chumbador."""
    c = lig.tracao(ft, d, A36)
    return Conferencia("Tração no chumbador", "6.7.2.2", ft, c.rd, passos=c.passos)


def corte(fv: float, ft: float, d: float, t_placa: float, sigma_rd: float) -> Conferencia:
    """6.7.2.5: chumbador com arruela soldada, fletido entre a arruela e a placa e tracionado; 0,533 = 0,4/0,75."""
    ta, fv_rd = TABELA_18[d].t_arruela, lig.corte(0, d, A36).rd
    a = 1.45 * (t_placa + 0.5 * ta) / d * A36.fub / A36.fyb * GAMA_A1 / GAMA_A2
    t = 0.533 * ft
    rd = max(0.0, (math.sqrt(max((1 + a * a) * fv_rd ** 2 - t * t, 0.0)) - a * t) / (1 + a * a))
    return Conferencia("Cortante no chumbador", "6.7.2.5", fv, min(rd, 5 * d * d * sigma_rd / 1000), passos=(
        Passo("Fv,Rd", fv_rd, "kN"), Passo("Ft,Sd", ft, "kN"), Passo("α", a), Passo("tp", t_placa, "mm"), Passo("ta", ta, "mm"),
        Passo("5·db²·σc,Rd", 5 * d * d * sigma_rd / 1000, "kN")))


def conferir_chave(b: Base, v: float) -> list[Conferencia]:
    """6.7.2.4: concreto na frente da placa de cisalhamento, e a espessura dela; σc,Rd com A2/A1 = 4. A solda de penetração total
    dispensa a conferência do cordão."""
    k, en, s = b.chave, b.argamassa, pressao_resistente(b.fck, 4.0)
    rd = s * max(k.altura - en, 0.0) * k.largura / 1000              # a chave toda na argamassa não acha concreto
    tmin = math.sqrt(2000 * v * (k.altura + en) / (k.largura * k.fy / GAMA_A1))
    return [Conferencia("Cortante no concreto", "6.7.2.4", v, rd, passos=(Passo("σc,Rd", s, "MPa"), Passo("bv", k.altura, "mm"), Passo("en", en, "mm"),
                                                                          Passo("bh", k.largura, "mm"))),
            Conferencia("Espessura mínima", "6.7.2.4", k.t, tmin, "mm", False, (Passo("V,Sd", v, "kN"), Passo("fy", k.fy, "MPa"))),
            Conferencia("Espessura máxima, a da placa de base", "6.7.2.4", k.t, b.t, "mm")]


def disposicoes(b: Base) -> list[tuple[str, Conferencia]]:
    """Tabela 18 e as notas dela: com elas atendidas, a norma dá o arrancamento do chumbador e o concreto junto da porca como verificados."""
    if b.ancoragem:
        return anc.disposicoes(b)
    r = []
    pos = np.array([1000 * np.asarray(c.centro, float)[:2] for c in b.chumbadores])
    no_bloco = np.abs(b.do_bloco(pos))
    minimo = lambda t, v, lim: Conferencia(t, "Tabela 18", v, lim, "mm", False)  # noqa: E731
    for i, c in enumerate(b.chumbadores):
        q, (x, y) = TABELA_18[c.d], np.abs(pos[i])
        borda = min(b.lx / 2 - x, b.ly / 2 - y)
        dist = [float(np.linalg.norm(pos[i] - pos[j])) for j in range(len(pos)) if j != i]
        r += [(c.nome, minimo("Distância à borda da placa", borda, q.a1)), (c.nome, minimo("Distância à face do bloco", min(b.bx / 2 - no_bloco[i][0], b.by / 2 - no_bloco[i][1]), q.a3)),
              (c.nome, minimo("Embutimento no concreto", c.embutimento, q.h1))]
        if (mesa := b.ate_a_mesa(x, y)) is not None:
            r.append((c.nome, Conferencia("Distância à mesa do pilar", "Tabela 18", math.hypot(*mesa), q.a1, "mm", False, (
                Passo("Na direção da alma", mesa[0], "mm"), Passo("Ao lado da ponta da mesa", mesa[1], "mm")) if mesa[1] else ())))
        if dist:
            r.append((c.nome, minimo("Distância entre chumbadores", min(dist), q.a2)))
        if (d := anc.ate_a_vizinha(b, pos[i])) is not None:  # o plano do meio vale como a face do bloco de cada uma
            r.append((c.nome, minimo("Distância ao chumbador da base vizinha", d, 2 * q.a3)))
    if b.chumbadores:
        q = max((TABELA_18[c.d] for c in b.chumbadores), key=lambda x: x.h1)
        nb = max(q.nb, max(b.lx, b.ly) + 2 * (q.a3 - q.a1))
        r += [("Bloco", minimo("Comprimento do bloco", max(b.bx, b.by), nb)),
              ("Bloco", minimo("Largura do bloco", min(b.bx, b.by), min(b.lx, b.ly) + 2 * (q.a3 - q.a1))),
              ("Bloco", minimo("Altura do bloco", b.altura, max(max(c.embutimento for c in b.chumbadores) + 150, nb))),
              ("Bloco", minimo("Espessura da argamassa", b.argamassa, q.en)),
              ("Bloco", Conferencia("fck mínimo do bloco", "Tabela 18", b.fck, q.fck, "MPa", False))]
    return r


def verificar(b: Base, e: EsforcoBase) -> list[tuple[str, str, Conferencia]]:
    """(grupo, elemento, conferência) de um caso."""
    r = anc.verificar(b, e) if b.ancoragem else []
    for c in () if b.ancoragem else b.chumbadores:
        ft, fv = e.chumbadores[c.nome]
        r.append(("Chumbadores", c.nome, tracao(ft, c.d)))
        if b.cortante == ARRUELAS:
            r.append(("Chumbadores", c.nome, corte(fv, ft, c.d, b.t, b.sigma_rd)))
    r.append(("Concreto", "Bloco", pressao(b, e)))
    if b.cortante == ATRITO and e.cortante > FORCA_NULA:
        r.append(("Concreto", "Argamassa", atrito(b, e)))
    elif b.cortante == CHAVE:
        # em cruz, cada placa leva o cortante perpendicular a ela, sem contar com a outra (D-4321)
        for nome, v in zip(CHAVES, e.na_chave) if b.chave.cruz else ((CHAVES[0], e.cortante),):
            r += [("Placa de cisalhamento", nome, c) for c in conferir_chave(b, v)]
    return r
