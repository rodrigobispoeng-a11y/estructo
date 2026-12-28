"""Q.2a: contrato de cálculo do bloco sobre estacas (proposta, seção 9). Sem Qt; kN, m, MPa, graus.

Sistema de coordenadas do bloco (local, direto): x e y em planta, z para cima; a origem é escolhida pelo usuário
(normalmente o eixo do pilar ou o centro do bloco). O plano z = 0 é o FUNDO do bloco e o topo fica em z = h.

Estacas: cabeça em (x, y, z_cabeca), com z_cabeca = embutimento (a cabeça entra no bloco). O eixo desce da cabeça
para o solo: d = (sen α·cos β, sen α·sen β, −cos α), α = inclinação em relação à vertical, β = azimute em planta a
partir de +x (anti-horário).

Esforços de um pilar (`Esforcos`): ações que o pilar aplica no bloco, no topo do bloco, no ponto de referência do
pilar (x, y do `PilarNoBloco`), nos eixos globais do bloco:
- N > 0 é compressão (força para baixo, −z); Vx e Vy são forças em +x e +y;
- Mx, My e T (= Mz) são as componentes do vetor momento pela regra da mão direita em torno de +x, +y e +z.
Com essa convenção, My > 0 comprime o lado +x do bloco e Mx > 0 comprime o lado −y. A tradução dos arquivos do TQS
fica no leitor (Q.4), como a `Convencao` do FundaCalc.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.placa_de_base import Placa
from estructo.fundacoes.placa_de_base import de_dict as placa_de_dict

GAMA_CONCRETO_ARMADO = 25.0   # kN/m³, NBR 6120:2019, tabela 1 (concreto armado)


@dataclass(frozen=True)
class Estaca:
    id: str
    x: float                                  # m, cabeça
    y: float
    diametro: float                           # m; seção poligonal: diâmetro do círculo de mesma área (Q.5d2)
    inclinacao: float = 0.0                   # graus em relação à vertical (α)
    azimute: float = 0.0                      # graus em planta a partir de +x (β), só com α ≠ 0
    comprimento: float | None = None          # m, para a rigidez axial (D-207)
    modulo: float | None = None               # kN/m² do fuste, para a rigidez axial (D-207)
    rigidez_axial: float | None = None        # kN/m, se informada vence EA/L
    rigidez_transversal: float = 0.0          # kN/m, mola horizontal na cabeça (0 = não resiste, Schiel clássico)
    # Q.3b2: cabeça engastada no bloco. Rigidez da cabeça em cada direção t normal ao eixo, com a rotação em torno de
    # s = t × d (giro que desloca para −t o eixo abaixo da cabeça):
    # [H; M] = [kt, k_acop; k_acop, k_rot]·[δt; φs]. Zero = cabeça rotulada.
    rigidez_rotacao: float = 0.0              # kN·m/rad
    rigidez_acoplada: float = 0.0             # kN/rad (= kN·m/m); estaca em meio elástico: negativa (`cabeca_winkler`)
    adm_compressao: float | None = None       # kN, carga admissível (NBR 6122)
    adm_tracao: float | None = None           # kN; None = a estaca não tem admissível à tração informada
    # Q.5d2: seção poligonal convexa (m, em planta, em torno do eixo da cabeça); None = circular de `diametro`.
    # Use `estaca_poligonal`, que preenche `diametro` com o equivalente de mesma área.
    secao: tuple[tuple[float, float], ...] | None = None

    def __post_init__(self):
        if self.secao is None:
            return
        secao = tuple((float(a), float(b)) for a, b in self.secao)
        object.__setattr__(self, "secao", secao)
        if len(secao) < 3 or any(math.dist(secao[k], secao[(k + 1) % len(secao)]) < 1e-9 for k in range(len(secao))) \
                or _area_poligono(secao) <= 1e-12:
            raise ValueError(f"estaca {self.id}: seção poligonal precisa de 3 ou mais vértices e área positiva")
        if not _convexo_com_origem(self.secao):
            raise ValueError(f"estaca {self.id}: seção poligonal deve ser convexa e conter o eixo da estaca")
        # o diâmetro da poligonal é sempre o equivalente de mesma área (D-251)
        object.__setattr__(self, "diametro", math.sqrt(4.0 * _area_poligono(secao) / math.pi))

    @property
    def area(self) -> float:
        if self.secao is not None:
            return _area_poligono(self.secao)
        return math.pi * self.diametro ** 2 / 4.0

    # Medidas da seção em planta (Q.5d2). Na circular, todas saem de D/2; na poligonal, da geometria (D-251).
    def alcance(self, u) -> float:
        """Distância do eixo até a borda da seção andando na direção unitária u (2D)."""
        if self.secao is None:
            return self.diametro / 2
        n = len(self.secao)
        melhor = math.inf
        for k in range(n):
            (ax, ay), (bx, by) = self.secao[k], self.secao[(k + 1) % n]
            ex, ey = bx - ax, by - ay
            den = u[0] * ey - u[1] * ex
            if abs(den) < 1e-12:
                continue
            t = (ax * ey - ay * ex) / den
            sl = (ax * u[1] - ay * u[0]) / den
            if t > -1e-12 and -1e-12 <= sl <= 1 + 1e-12:
                melhor = min(melhor, t)
        return melhor

    def extensao(self, u) -> float:
        """Maior projeção da seção sobre a direção unitária u, a partir do eixo (função suporte)."""
        if self.secao is None:
            return self.diametro / 2
        return max(x * u[0] + y * u[1] for x, y in self.secao)

    def largura(self, u) -> float:
        """Largura da seção medida na direção unitária u."""
        return self.extensao(u) + self.extensao((-u[0], -u[1]))

    @property
    def largura_minima(self) -> float:
        """Menor largura da seção (no polígono convexo, perpendicular a um dos lados): o lado da estaca quadrada."""
        if self.secao is None:
            return self.diametro
        n, larg = len(self.secao), math.inf
        for k in range(n):
            (ax, ay), (bx, by) = self.secao[k], self.secao[(k + 1) % n]
            c = math.hypot(bx - ax, by - ay)
            larg = min(larg, self.largura((-(by - ay) / c, (bx - ax) / c)))
        return larg

    @property
    def raio_circunscrito(self) -> float:
        if self.secao is None:
            return self.diametro / 2
        return max(math.hypot(x, y) for x, y in self.secao)

    def contorno_secao(self, n: int = 16) -> list[tuple[float, float]]:
        """Contorno da seção em coordenadas do bloco (circular: n pontos)."""
        if self.secao is not None:
            return [(self.x + x, self.y + y) for x, y in self.secao]
        r = self.diametro / 2
        return [(self.x + r * math.cos(2 * math.pi * k / n), self.y + r * math.sin(2 * math.pi * k / n))
                for k in range(n)]

    def eixo(self) -> tuple[float, float, float]:
        """Vetor unitário da cabeça para o solo (ver o cabeçalho)."""
        a, b = math.radians(self.inclinacao), math.radians(self.azimute)
        return (math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), -math.cos(a))

    def k_axial(self) -> float | None:
        """Rigidez axial: a informada, ou E·A/L (D-207, hipótese: fuste com a ponta presa). None = não informada."""
        if self.rigidez_axial is not None:
            return self.rigidez_axial
        if self.modulo is not None and self.comprimento:
            return self.modulo * self.area / self.comprimento
        return None


def cabeca_winkler(EI: float, kh: float) -> tuple[float, float, float]:
    """Rigidez da cabeça (kt, k_acop, k_rot) de estaca longa em meio de Winkler (viga semi-infinita sobre base elástica;
    Hetényi, *Beams on Elastic Foundation*, 1946; Velloso & Lopes, v. 2). β = (kh/(4·EI))^¼, kh em kN/m² (módulo de
    reação × largura). Flexibilidade da extremidade na convenção do contrato (δt, φs):
    [[2β/kh, 2β²/kh], [2β²/kh, 4β³/kh]]; a inversa dá kt = kh/β, k_acop = −kh/(2β²), k_rot = kh/(2β³).
    Com a cabeça impedida de girar, δ = H/kt = β·H/kh (metade do deslocamento da cabeça livre, 2β·H/kh)."""
    if EI <= 0 or kh <= 0:
        raise ValueError("EI e kh devem ser positivos")
    b = (kh / (4.0 * EI)) ** 0.25
    return kh / b, -kh / (2.0 * b * b), kh / (2.0 * b ** 3)


@dataclass(frozen=True)
class PilarNoBloco:
    id: str
    x: float                                  # m, ponto de referência (onde os esforços chegam)
    y: float
    poligono: tuple[tuple[float, float], ...]  # m, contorno da seção em relação a (x, y), antes da rotação
    rotacao: float = 0.0                       # graus, anti-horário
    # contorno de cada perfil do pilar metálico, no sistema de `poligono` (só para o detalhe); vazio no de concreto
    perfis: tuple[tuple[tuple[float, float], ...], ...] = ()
    placas: tuple[Placa, ...] = ()             # as placas de base dele no 3D, no mesmo sistema (MET.20l)

    def contorno(self) -> list[tuple[float, float]]:
        """Contorno da seção em coordenadas do bloco."""
        return self._no_bloco(self.poligono)

    def contornos_dos_perfis(self) -> list[list[tuple[float, float]]]:
        return [self._no_bloco(p) for p in self.perfis]

    def placas_no_bloco(self) -> list[Placa]:
        return [p.levar(lambda q: self._no_bloco([q])[0]) for p in self.placas]

    def _no_bloco(self, pontos) -> list[tuple[float, float]]:
        c, s = math.cos(math.radians(self.rotacao)), math.sin(math.radians(self.rotacao))
        return [(self.x + c * u - s * v, self.y + s * u + c * v) for u, v in pontos]


def retangulo(bx: float, by: float) -> tuple[tuple[float, float], ...]:
    """Seção retangular bx × by centrada na origem."""
    return ((-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2))


def estaca_poligonal(id: str, x: float, y: float, secao, **kw) -> Estaca:
    """Estaca de seção poligonal (Q.5d2): `diametro` = diâmetro do círculo de mesma área, √(4A/π) (D-251)."""
    return Estaca(id, x, y, 0.0, secao=tuple(secao), **kw)


def _area_poligono(p) -> float:
    return abs(sum(p[k][0] * p[(k + 1) % len(p)][1] - p[(k + 1) % len(p)][0] * p[k][1] for k in range(len(p)))) / 2


def _convexo_com_origem(p) -> bool:
    """Convexo (todas as viradas do mesmo lado) e com a origem dentro ou na borda."""
    n = len(p)
    giros = [(p[(k + 1) % n][0] - p[k][0]) * (p[(k + 2) % n][1] - p[(k + 1) % n][1])
             - (p[(k + 1) % n][1] - p[k][1]) * (p[(k + 2) % n][0] - p[(k + 1) % n][0]) for k in range(n)]
    if not (all(g >= -1e-12 for g in giros) or all(g <= 1e-12 for g in giros)):
        return False
    # uma volta só: a soma dos ângulos de virada é ±2π (o pentagrama tem viradas do mesmo sinal e dá ±4π)
    volta = 0.0
    for k in range(n):
        a1 = math.atan2(p[(k + 1) % n][1] - p[k][1], p[(k + 1) % n][0] - p[k][0])
        a2 = math.atan2(p[(k + 2) % n][1] - p[(k + 1) % n][1], p[(k + 2) % n][0] - p[(k + 1) % n][0])
        volta += (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
    if abs(abs(volta) - 2 * math.pi) > 1e-6:
        return False
    lados = [p[k][0] * p[(k + 1) % n][1] - p[(k + 1) % n][0] * p[k][1] for k in range(n)]
    return all(v >= -1e-12 for v in lados) or all(v <= 1e-12 for v in lados)


@dataclass(frozen=True)
class Esforcos:
    """Ações do pilar no topo do bloco (convenção no cabeçalho). kN e kN·m."""
    N: float = 0.0
    Vx: float = 0.0
    Vy: float = 0.0
    Mx: float = 0.0
    My: float = 0.0
    T: float = 0.0

    def __add__(self, o: "Esforcos") -> "Esforcos":
        return Esforcos(*(a + b for a, b in zip(self.valores(), o.valores())))

    def __mul__(self, f: float) -> "Esforcos":
        return Esforcos(*(f * a for a in self.valores()))

    __rmul__ = __mul__

    def valores(self) -> tuple[float, ...]:
        return (self.N, self.Vx, self.Vy, self.Mx, self.My, self.T)


@dataclass(frozen=True)
class Bloco:
    id: str
    contorno: tuple[tuple[float, float], ...]  # m, polígono em planta (anti-horário ou horário)
    altura: float                               # m
    estacas: tuple[Estaca, ...]
    pilares: tuple[PilarNoBloco, ...]
    embutimento: float = 0.0                    # m, cabeça das estacas acima do fundo do bloco
    fck: float = 25.0                           # MPa
    fyk: float = 500.0                          # MPa
    cobrimento: float = 0.05                    # m (NBR 6118, 7.4; o valor vem dos critérios do edifício)
    gama: float = GAMA_CONCRETO_ARMADO          # kN/m³
    # Q.5e: edição da treliça do B3 (`edicao_trelica.EdicaoBarra`, na ordem); vazio = a treliça automática
    edicao_trelica: tuple = ()
    # Q.4d (D-700): pressão do solo sobre o topo do bloco, kPa (γ do solo × altura de solo acima do topo), carga
    # permanente que anda com o peso próprio (mesmo fator da combinação), uniforme em planta sobre o contorno todo
    # (inclusive sob os pilares: a favor da segurança, diferença de A_pilares·γs·hs)
    solo: float = 0.0

    def __post_init__(self):
        if self.altura <= 0:
            raise ValueError(f"{self.id}: altura do bloco deve ser positiva")
        if not self.estacas:
            raise ValueError(f"{self.id}: bloco sem estacas")
        ids = [e.id for e in self.estacas]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.id}: estacas com o mesmo id")
        if not 0.0 <= self.embutimento < self.altura:
            raise ValueError(f"{self.id}: embutimento fora de [0, h)")

    @property
    def z_cabeca(self) -> float:
        return self.embutimento

    @property
    def peso_por_volume(self) -> float:
        """kN/m³ do peso próprio com o solo sobre o topo (D-700): γ + solo/h. Uniforme em planta, a resultante e o
        ponto de aplicação são os do peso do bloco somado ao solo; no sólido 3D o solo vira força de volume (a mesma
        resultante, aplicada na altura toda em vez do topo; hipótese da D-700)."""
        return self.gama + self.solo / self.altura


def area_centroide(poligono) -> tuple[float, float, float]:
    """Área (positiva) e centroide de um polígono simples (fórmula do laçador, Gauss)."""
    a = cx = cy = 0.0
    n = len(poligono)
    for k in range(n):
        x0, y0 = poligono[k]
        x1, y1 = poligono[(k + 1) % n]
        cr = x0 * y1 - x1 * y0
        a += cr
        cx += (x0 + x1) * cr
        cy += (y0 + y1) * cr
    if abs(a) < 1e-15:
        raise ValueError("polígono degenerado (área nula)")
    a *= 0.5
    return abs(a), cx / (6 * a), cy / (6 * a)


def peso_proprio(bloco: Bloco) -> tuple[float, float, float]:
    """(W, x, y): peso do bloco prismático (γ·A·h) com o solo sobre o topo (D-700) e o ponto em planta onde ele age
    (centroide do contorno)."""
    a, cx, cy = area_centroide(bloco.contorno)
    return bloco.peso_por_volume * a * bloco.altura, cx, cy


@dataclass(frozen=True)
class Carregamento:
    """Um estado de carga do bloco: esforços por pilar e, opcionalmente, o peso próprio (D-206)."""
    nome: str
    esforcos: dict = field(default_factory=dict)   # id do pilar -> Esforcos
    com_peso_proprio: bool = True
    fator_peso_proprio: float = 1.0                 # γ do peso próprio nesta combinação
    # Q.4d (D-700, D-206): γ do solo sobre o bloco; None = o do peso próprio. Na combinação das permanentes favoráveis
    # (tração nas estacas) o solo sai (0), hipótese conservadora da D-206
    fator_solo: float | None = None


def fator_do_peso(bloco: Bloco, carga: Carregamento) -> float:
    """Fator que multiplica o peso por volume do bloco com o solo (`peso_por_volume`) nesta combinação:
    (γ_c·f_pp + q_s·f_solo)/(γ_c + q_s), q_s = solo/h. Sem solo, ou com o solo no mesmo fator, é o `fator_peso_proprio`."""
    fpp = carga.fator_peso_proprio
    fs = fpp if carga.fator_solo is None else carga.fator_solo
    qs = bloco.solo / bloco.altura
    return (bloco.gama * fpp + qs * fs) / (bloco.gama + qs)


# ------------------------------------------------------------------------------------- serialização (P.7, editor)
def bloco_para_dict(b: Bloco) -> dict:
    """Dados do bloco para gravar no documento de desenho (`aplicacao["dados"]`), só tipos JSON; `nome` é o id."""
    from dataclasses import asdict
    d = asdict(b)
    d["nome"] = b.id
    for p in d["pilares"]:
        if not p["perfis"]:                     # só o pilar metálico tem
            del p["perfis"]
        if not p["placas"]:
            del p["placas"]
    return d


def bloco_de_dict(d: dict) -> Bloco:
    """Inverso de `bloco_para_dict` (listas voltam a tuplas; `nome` é ignorado, o id vale)."""
    pts = lambda v: tuple((float(a), float(c)) for a, c in v)
    est = tuple(Estaca(**{**e, "secao": pts(e["secao"]) if e.get("secao") else None}) for e in d["estacas"])
    pil = tuple(PilarNoBloco(p["id"], p["x"], p["y"], pts(p["poligono"]), p.get("rotacao", 0.0), tuple(pts(c) for c in p.get("perfis", ())),
                             tuple(placa_de_dict(q) for q in p.get("placas", ()))) for p in d["pilares"])
    resto = {k: v for k, v in d.items() if k not in ("id", "contorno", "altura", "estacas", "pilares", "nome")}
    if resto.get("edicao_trelica"):
        from estructo.fundacoes.blocos.edicao_trelica import EdicaoBarra
        resto["edicao_trelica"] = tuple(EdicaoBarra.de_dict(e) for e in resto["edicao_trelica"])
    else:
        resto.pop("edicao_trelica", None)
    return Bloco(d["id"], pts(d["contorno"]), d["altura"], est, pil, **resto)
