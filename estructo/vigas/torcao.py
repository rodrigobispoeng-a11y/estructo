"""V.3: motor do VigaCalc (`torcao.py` do FNSvigas, `b2f2dfd`, D-281), sem mudar o cálculo.
Torção uniforme em vigas de seção retangular (NBR 6118:2023 + Emenda 1 de 2026, 17.5.1 e 17.7.2): seção vazada
equivalente, bielas (TRd2), interação com a cortante, armaduras transversal (A90/s) e
longitudinal (Asl/ue) e mínimas. Sem Qt.

Na seção T o momento torçor é repartido entre a alma e as abas da mesa pela rigidez a³·b de
cada retângulo (17.5.1.4.2, decisão D37), e cada retângulo é verificado com a sua seção vazada.
Unidades: kN, cm, kN/cm²; θ em graus; fck e fywk em MPa.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.vigas import parametros as pm
from estructo.vigas.cortante import ResultadoCortante, alpha_v2, fywd
from estructo.vigas.flexao import Concreto, ErroEntrada, _n

FYWK_MIN_TORCAO = 500.0     # MPa: as taxas mínimas de 17.5.1.2 usam fywk ≤ 500 MPa


@dataclass(frozen=True)
class Parede:
    """Seção vazada equivalente (17.5.1.4.1)."""

    bw: float
    h: float
    c1: float                # cm, eixo da barra de canto à face
    area: float              # A da seção cheia
    perimetro: float         # u
    he: float
    ae: float                # área limitada pela linha média da parede (ou pelos eixos das
    ue: float                #   barras de canto quando A/u < 2·c1)
    lado_b: float            # lados do contorno de Ae
    lado_h: float
    pelos_cantos: bool       # True: A/u < 2·c1, Ae pelos eixos das barras de canto
    he_limitado: bool = False  # True: A/u > bw − 2·c1, he limitado a bw − 2·c1 (D-1228)

    @property
    def a_u(self) -> float:
        return self.area / self.perimetro


def parede(bw: float, h: float, c1: float, he: float | None = None) -> Parede:
    """he ≤ A/u e he ≥ 2·c1; sem he, adota A/u. Se A/u < 2·c1, he = A/u ≤ bw − 2·c1 e Ae pelos
    eixos das barras de canto (17.5.1.4.1, último parágrafo como a Emenda 1:2026 o reescreveu).

    D-1228 (VI.10b8, 06/12/2026): «he = A/u ≤ bw − 2·c1» é lido como LIMITE de he, não como condição de uso: na viga
    estreita e alta (bw 10 a 14 cm) A/u passa de bw − 2·c1 e he fica em bw − 2·c1, a largura entre os eixos das barras
    de canto (a parede não passa do núcleo). Antes a seção era recusada e a viga não saía, enquanto o TQS a processa.
    É a leitura conservadora: he menor dá TRd2 = 0,5·αv2·fcd·Ae·he·sen 2θ menor; A90/s e Asl/ue só dependem de Ae, que
    é o mesmo (eixos das barras de canto). Só se recusa a seção sem núcleo (bw ≤ 2·c1)."""
    if bw <= 0 or h <= 0 or c1 <= 0:
        raise ErroEntrada("bw, h e c1 devem ser positivos.")
    a, u = bw * h, 2.0 * (bw + h)
    a_u = a / u
    if a_u >= 2.0 * c1 - 1e-9:
        he = a_u if he is None else he
        if not 2.0 * c1 - 1e-9 <= he <= a_u + 1e-9:
            raise ErroEntrada(f"he deve ficar entre 2·c1 = {_n(2 * c1)} cm e A/u = "
                              f"{_n(a_u)} cm (17.5.1.4.1).")
        lb, lh = bw - he, h - he
        cantos = False
    else:
        lb, lh = bw - 2.0 * c1, h - 2.0 * c1
        if lb <= 1e-9 or lh <= 1e-9:
            raise ErroEntrada(f"bw − 2·c1 = {_n(lb)} cm: a seção não tem núcleo entre os eixos das barras de "
                              "canto para a parede equivalente (17.5.1.4.1).")
        he = min(a_u, lb)                                    # he = A/u ≤ bw − 2·c1 (D-1228)
        cantos = True
    return Parede(bw=bw, h=h, c1=c1, area=a, perimetro=u, he=he, ae=lb * lh,
                  ue=2.0 * (lb + lh), lado_b=lb, lado_h=lh, pelos_cantos=cantos,
                  he_limitado=cantos and he < a_u - 1e-9)


@dataclass(frozen=True)
class Retangulo:
    """Retângulo da seção composta (17.5.1.4.2): largura b e altura h em cm."""

    nome: str
    b: float
    h: float

    @property
    def menor(self) -> float:
        return min(self.b, self.h)

    @property
    def maior(self) -> float:
        return max(self.b, self.h)

    @property
    def rigidez(self) -> float:
        """a³·b, com a o lado menor e b o maior."""
        return self.menor ** 3 * self.maior


def repartir(retangulos: list[Retangulo], tsd: float) -> list[tuple[Retangulo, float, float]]:
    """TSd,i = TSd·ai³·bi/Σ(a³·b) (17.5.1.4.2): (retângulo, fração, TSd,i)."""
    soma = sum(r.rigidez for r in retangulos)
    if soma <= 0:
        raise ErroEntrada("Seção sem retângulos para repartir a torção.")
    return [(r, r.rigidez / soma, tsd * r.rigidez / soma) for r in retangulos]


@dataclass
class ResultadoTorcao:
    tsd: float               # kN·cm, em módulo
    theta: float
    parede: Parede
    conc: Concreto
    fywk: float
    fywd: float
    av2: float
    trd2: float              # kN·cm
    a90: float               # cm²/cm, um ramo de estribo (17.5.1.6 a)
    asl: float               # cm²/cm de ue (17.5.1.6 b)
    rho_min: float           # 0,2·fctm/fywk (fywk ≤ 500)
    asl_min: float           # cm²/cm de ue: ρmin·he
    vsd: float
    vrd2: float
    avisos: list[str] = field(default_factory=list)

    @property
    def interacao(self) -> float:
        """VSd/VRd2 + TSd/TRd2 (17.7.2.2)."""
        v = self.vsd / self.vrd2 if self.vrd2 else 0.0
        return v + self.tsd / self.trd2

    @property
    def asl_adotada(self) -> float:
        return max(self.asl, self.asl_min)

    @property
    def asl_total(self) -> float:
        return self.asl_adotada * self.parede.ue

    def asl_face(self, horizontal: bool) -> float:
        """Armadura longitudinal de torção numa face (cm²): ΔAsl = (Asl/ue)·Δu."""
        p = self.parede
        return self.asl_adotada * (p.lado_b if horizontal else p.lado_h)

    @property
    def ok(self) -> bool:
        return self.interacao <= 1.0 + 1e-9


def dimensionar(bw: float, h: float, conc: Concreto, tsd: float, theta: float, c1: float,
                he: float | None = None, cortante: ResultadoCortante | None = None,
                fywk: float = 500.0, crit: pm.Criterios = pm.PADRAO) -> ResultadoTorcao:
    """Torção de equilíbrio na seção bw × h. θ igual ao da cortante (17.7.2.1); com a cortante,
    a interação das bielas usa o seu VSd e VRd2."""
    if not 30.0 <= theta <= 45.0:
        raise ErroEntrada("O ângulo θ das bielas fica entre 30° e 45° (17.5.1.1).")
    if cortante is not None:
        if abs(cortante.theta - theta) > 1e-9:
            raise ErroEntrada("A torção e a cortante devem usar o mesmo θ (17.7.2.1).")
        if abs(cortante.alpha - 90.0) > 1e-9:
            raise ErroEntrada("Com torção, os estribos devem ser normais ao eixo da viga "
                              "(17.5.1.2): use α = 90°.")
    tsd = abs(tsd)
    p = parede(bw, h, c1, he)
    t = math.radians(theta)
    fyw = fywd(fywk, crit)
    av2 = alpha_v2(conc.fck_do_alpha_v2)
    trd2 = 0.5 * av2 * conc.fcd * p.ae * p.he * math.sin(2.0 * t)
    a90 = tsd * math.tan(t) / (2.0 * p.ae * fyw)
    asl = tsd / (2.0 * p.ae * fyw * math.tan(t))
    rho = 0.2 * conc.fctm / min(fywk, FYWK_MIN_TORCAO)
    r = ResultadoTorcao(
        tsd=tsd, theta=theta, parede=p, conc=conc, fywk=fywk, fywd=fyw, av2=av2, trd2=trd2,
        a90=a90, asl=asl, rho_min=rho,
        asl_min=rho * (p.a_u if p.he_limitado else p.he),   # D-1228: com he limitado, a mínima fica com A/u (conservador)
        vsd=cortante.vsd if cortante else 0.0, vrd2=cortante.vrd2 if cortante else 0.0)
    if not r.ok:
        r.avisos.append(f"Bielas: VSd/VRd2 + TSd/TRd2 = {_n(r.interacao, 3)} > 1 (17.7.2.2). "
                        "Aumente a seção (a largura é a mais eficiente) ou o fck.")
    if p.he_limitado:
        r.avisos.append(f"A/u = {_n(p.a_u)} cm > bw − 2·c1 = {_n(p.lado_b)} cm: he limitado a bw − 2·c1, com Ae e ue "
                        "pelos eixos das barras de canto (17.5.1.4.1, D-1228).")
    elif p.pelos_cantos:
        r.avisos.append(f"A/u = {_n(p.a_u)} cm < 2·c1 = {_n(2 * p.c1)} cm: adotado he = A/u, "
                        "com Ae e ue pelos eixos das barras de canto (17.5.1.4.1).")
    return r


# ---------------------------------------------------------------- estribos (17.7.2.3)


@dataclass(frozen=True)
class Estribos:
    phi: float               # mm
    ramos: int
    area_ramo: float         # cm²
    por_ramo: float          # cm²/cm exigido no ramo externo: Asw/(n·s) + A90/s
    total_min: float         # cm²/cm, todos os ramos: maior mínimo entre cortante e torção
    s_calc: float            # cm
    s_max: float             # cm
    s: float                 # cm, adotado (múltiplo de 0,5 cm)
    st: float                # cm, distância entre ramos
    st_max: float
    phi_max: float           # mm: bw/10

    @property
    def total(self) -> float:
        """Área de estribos adotada, todos os ramos (cm²/cm)."""
        return self.ramos * self.area_ramo / self.s

    def texto(self) -> str:
        phi = f"{self.phi:g}".replace(".", ",")
        s = f"{self.s:g}".replace(".", ",")
        return f"{self.ramos} ramos Ø{phi} c/{s}"


def estribos(cort: ResultadoCortante, tor: ResultadoTorcao | None, phi: float, ramos: int,
             c: float, local: float = 0.0, minima_unica: bool = False) -> Estribos:
    """Estribos que somam as armaduras calculadas separadamente (17.7.2.3): a da cortante, já
    com a mínima e repartida nos n ramos, e a da torção, só nos ramos externos (como na
    bibliografia, a favor da segurança). Espaçamentos de 18.3.3.2.

    FR.3a (procedimento França 9074, D-1163): `local` (cm²/cm) é a armadura de UM ramo para a ação local na borda
    (balancim, gancho, impacto; `vigas.acao_local`); soma-se à da cortante calculada SEM a mínima e à da torção, e o
    ramo nunca fica com menos que a cortante com a mínima mais a torção. Como na torção, o espaçamento sai do ramo
    externo e vale para todos os ramos (com 4 ou mais, sobra estribo nos internos, a favor da segurança).

    CAL.5 (D-1822, calibração do detalhamento contra o TQS): com `minima_unica` e torção, somam-se as armaduras
    CALCULADAS (17.7.2.3) e a soma, em todos os ramos, fica acima de UMA taxa mínima, a maior entre a da cortante
    (17.4.1.1.1) e a da torção (17.5.1.2), que valem 0,2·fctm/fywk·bw as duas; sem ela, a da cortante entra já com a
    mínima e a da torção soma por cima (a mínima conta duas vezes, como no VigaCalc). É o «Asw[C+T]» do RELGER do
    CAD/Vigas do TQS (V208 da OBRA-2: Asw[C] 0 + 2 × 1,3 = 2,7 cm²/m ≥ 2,2, ø5 c/14,7)."""
    if ramos < 2:
        raise ErroEntrada("O estribo tem pelo menos 2 ramos.")
    if phi < 5.0:
        raise ErroEntrada("O estribo tem diâmetro mínimo de 5 mm (18.3.3.2).")
    a1 = pm.area_barra(phi)
    a90 = tor.a90 if tor else 0.0
    por_ramo = (cort.asw_calc if minima_unica and tor is not None else cort.asw) / ramos + a90
    if local > 0.0:
        por_ramo = max(por_ramo, cort.asw_calc / ramos + a90 + local)
    total_min = cort.asw_min
    if tor is not None:
        total_min = max(total_min, tor.rho_min * cort.bw)
    s_calc = a1 / por_ramo if por_ramo > 0 else math.inf
    s_calc = min(s_calc, ramos * a1 / total_min)
    s = math.floor(min(s_calc, cort.s_max) * 2.0 + 1e-9) / 2.0
    if s <= 0:
        raise ErroEntrada("Espaçamento nulo: aumente o diâmetro do estribo ou os ramos.")
    st = (cort.bw - 2.0 * c - phi / 10.0) / (ramos - 1)
    return Estribos(phi=phi, ramos=ramos, area_ramo=a1, por_ramo=por_ramo, total_min=total_min,
                    s_calc=s_calc, s_max=cort.s_max, s=s, st=st, st_max=cort.st_max,
                    phi_max=cort.bw)            # mm: bw/10 com bw em mm
