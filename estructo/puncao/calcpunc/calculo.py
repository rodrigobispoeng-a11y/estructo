"""Rotina de cálculo da punção em lajes (NBR 6118:2026, 19.5 e 20.4), sem Streamlit.

Unidades internas: comprimentos em cm, forças em kN, momentos em kN·cm e tensões em MPa. A
entrada de esforços é em tf e tf·m (como no FundaCalc), convertida por
Criterios.kn_por_tf.

Convenção de eixos: b é a dimensão do pilar em x e h em y. My desloca a
reação na direção x e trabalha com C1 = b; Mx desloca a reação na direção y e trabalha com
C1 = h.

Pilar em L (PLANEJAMENTO.md, seção 12, D29 a D37): b e h são as dimensões totais (bx e hy) e a
origem é o CG da seção. C′ e C″ são paralelos ao polígono circunscrito (19.5.2.6, Fig. 19.6) e
o momento que o perímetro recebe é MSd − FSd·e*, com sinal, e* o centroide do contorno em
relação ao CG (D31; My positivo desloca a reação no sentido +x, Mx no sentido +y).

Convenção de sinais (decisão D8): em pilares de borda e canto, o momento perpendicular a uma
borda livre é positivo quando desloca a reação para dentro da laje (caso usual de carga
vertical); nesse caso MSd* = FSd·e* o alivia, MSd1 = MSd − MSd* ≥ 0 (19.5.2.3). Negativo, ele
puxa para a borda livre e MSd1 = |MSd| + MSd*. Nos demais casos o sinal não importa.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import geometria as geo
from . import parametros as pm

TOL = 1e-9

# direção da excentricidade perpendicular a cada borda livre
_EIXO_PERPENDICULAR = {pm.ESQUERDA: "x", pm.DIREITA: "x", pm.INFERIOR: "y", pm.SUPERIOR: "y"}


# ---------------------------------------------------------------- entrada


@dataclass
class Pilar:
    nome: str = "P1"
    b: float = 50.0                       # cm, dimensão em x (no L, a total, bx)
    h: float = 20.0                       # cm, dimensão em y (no L, a total, hy)
    diametro: float | None = None         # cm; preenchido = pilar circular
    posicao: str = "interno"
    tx: float | None = None               # cm, aba vertical do L (medida em x); com ty = em L
    ty: float | None = None               # cm, aba horizontal do L (medida em y)
    orientacao: str = "NE"                # posição da reentrância do L (D29)
    # Estructo P.6d8 (D-493): seção ortogonal de várias reentrâncias (U, T), vértices em cm em qualquer origem (a
    # SecaoPoligonal leva ao CG); b e h são as dimensões do retângulo envolvente
    secao: tuple | None = None
    forma: str = ""                       # "U" ou "T", nos textos

    @property
    def circular(self) -> bool:
        return bool(self.diametro)

    @property
    def em_l(self) -> bool:
        return not self.circular and self.tx is not None and self.ty is not None

    @property
    def em_poligono(self) -> bool:
        """Pilar em U ou em T (P.6d8): seção real dada pelos vértices."""
        return not self.circular and not self.em_l and self.secao is not None

    @property
    def com_reentrancia(self) -> bool:
        """L, U ou T: C′ e C″ pelo polígono circunscrito (19.5.2.6, Fig. 19.6)."""
        return self.em_l or self.em_poligono

    @property
    def secao_l(self) -> geo.SecaoL | geo.SecaoPoligonal | None:
        """A seção com reentrância (L, U ou T; o nome ficou do L, D29)."""
        if self.em_poligono:
            return geo.SecaoPoligonal(tuple(self.secao), self.forma or "U")
        if not self.em_l:
            return None
        return geo.SecaoL(self.b, self.h, self.tx, self.ty, self.orientacao)

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        """Retângulo envolvente no sistema do pilar: xmin, xmax, ymin, ymax."""
        if self.com_reentrancia:
            return self.secao_l.caixa
        bx, hy = self.dimensao("x") / 2.0, self.dimensao("y") / 2.0
        return -bx, bx, -hy, hy

    @property
    def retangulos(self) -> list | None:
        """Seção do L, U ou T em retângulos, para as aberturas (None: retangular ou circular)."""
        return self.secao_l.retangulos if self.com_reentrancia else None

    @property
    def livres(self) -> frozenset[str]:
        return pm.POSICOES[self.posicao]

    @property
    def tipo(self) -> str:
        return pm.tipo_posicao(self.posicao)

    def dimensao(self, eixo: str) -> float:
        if self.circular:
            return float(self.diametro)
        return self.b if eixo == "x" else self.h


@dataclass
class Barras:
    """Camada de barras: bitola (mm) e espaçamento (cm)."""
    phi: float
    s: float

    @property
    def as_por_m(self) -> float:
        """cm²/m."""
        return pm.area_barra(self.phi) * 100.0 / self.s


@dataclass
class Laje:
    h: float = 18.0                       # cm, espessura
    dx: float = 15.0                      # cm, altura útil das barras paralelas a x
    dy: float | None = None               # cm; None = dx
    fck: float = 30.0                     # MPa
    rho_x: float | None = None            # %, digitada (usada sem barras ou se o critério pedir)
    rho_y: float | None = None
    neg_x: list[Barras] = field(default_factory=list)    # armadura superior paralela a x
    neg_y: list[Barras] = field(default_factory=list)
    pos_x: Barras | None = None           # armadura inferior paralela a x (colapso progressivo)
    pos_y: Barras | None = None
    # L.7c3 (Estructo, D-496): barras inferiores adicionais contra colapso sobre o pilar, (n, Ø mm) por direção, todas
    # atravessando o pilar (cada uma cruza as faces inteiras daquela direção); None = nenhuma (o CalcPunc não tem)
    adic_x: tuple | None = None
    adic_y: tuple | None = None
    sigma_cp_x: float = 0.0               # MPa, compressão média por protensão
    sigma_cp_y: float = 0.0
    # cabos inclinados (19.5.5), um ou outro: τPd no contorno C' (MPa) ou Σ Pk,inf·sen α (kN). O
    # τPd digitado vira a força equivalente e é recalculado com o u de cada contorno.
    tau_pd: float = 0.0
    p_sen: float = 0.0
    # cm, cobrimento da armadura: só o detalhamento das peças usa (None = não informado)
    cobrimento: float | None = None
    # D53: ≥ 2 cordoalhas em cada direção atravessando o pilar (20.3.2.6); o projetista dispensa
    # a armadura contra colapso progressivo (19.5.4), que fica registrada como dispensada
    armadura_ativa: bool = False
    # D57: σcp calculado pelos cabos que atravessam o pilar, por direção ("x", "y"): n, p (kN),
    # b (cm), area (cm²), calculado (MPa); só informação para a tela e o memorial
    cabos: dict = field(default_factory=dict)

    @property
    def d_y(self) -> float:
        return self.dx if self.dy is None else self.dy

    @property
    def d(self) -> float:
        """19.5.2.1: d = (dx + dy)/2."""
        return (self.dx + self.d_y) / 2.0


@dataclass
class Carregamento:
    """Esforços característicos no pilar: Fk em tf, Mxk e Myk em tf·m."""
    nome: str = "Carregamento 1"
    fk: float = 0.0
    mxk: float = 0.0
    myk: float = 0.0


@dataclass
class ArmaduraPuncao:
    tipo: str = pm.ESTRIBO
    phi: float = 8.0                      # mm
    alfa: float = 90.0                    # graus, inclinação com o plano da laje


@dataclass
class Entrada:
    pilar: Pilar = field(default_factory=Pilar)
    laje: Laje = field(default_factory=Laje)
    carregamentos: list[Carregamento] = field(default_factory=lambda: [Carregamento()])
    armadura: ArmaduraPuncao = field(default_factory=ArmaduraPuncao)
    furos: list[geo.Furo] = field(default_factory=list)
    criterios: pm.Criterios = field(default_factory=pm.Criterios)
    # D52: «Só as extremidades» (D46) ligado só neste pilar; vale também o critério global
    so_extremidades: bool = False
    # D54: vigas chegando ao pilar nas duas direções: o pilar não é armado à punção (a
    # verificação fica só informativa e não reprova)
    sem_puncao: bool = False
    # D55: direção das linhas de armadura de punção: "xy" (todas as faces), "x" (só as linhas
    # que saem das faces esquerda e direita, em x) ou "y" (só das faces inferior e superior).
    # Com "x" ou "y", o trecho reto de C′ e de C″ em frente às faces com viga (faces_viga) que
    # não são borda livre sai, como o de abertura.
    direcao_armadura: str = "xy"
    faces_viga: frozenset[str] = frozenset()
    # Estructo SE.4c (D-2815): o contorno da laje no sistema do pilar (cm). Os contornos passam em volta do pilar inteiro e abrem perto dos
    # bordos (`geometria.cortar_no_bordo`), a meia dimensão do pilar e no máximo a 1,5d (D-2736), sem u*, com o momento MSd − FSd·e*
    # nas duas direções (sinais do L). A posição do pilar fica só para o detalhe. None: a borda livre passa pela face, a regra do CalcPunc
    contorno_laje: tuple | None = None
    vazios_laje: tuple = ()               # os vazios cercados por lajes vizinhas, cada um com os vértices dele (D-2736)

    @property
    def so_extremidades_efetivo(self) -> bool:
        return self.so_extremidades or self.criterios.so_extremidades


# ---------------------------------------------------------------- resultado


@dataclass
class Esforco:
    """Esforços de cálculo: F em kN; m["x"] = Myd e m["y"] = Mxd em kN·cm."""
    nome: str
    f: float
    m: dict[str, float]
    fk: float                             # kN, para o colapso progressivo


@dataclass
class Parcela:
    """Parcela K·M/(Wp·d) de um momento."""
    eixo: str                             # direção da excentricidade: "x" (My) ou "y" (Mx)
    papel: str                            # "interno", "perpendicular" ou "paralelo" à borda
    c1: float
    c2: float
    k: float
    wp: float                             # cm²
    m_entrada: float                      # kN·cm, com sinal
    e_estrela: float                      # cm, com sinal (centroide de u*)
    m_estrela: float                      # kN·cm, FSd·|e*| (no L interno e paralelo, FSd·e*)
    m_calc: float                         # kN·cm, momento usado (MSd1 ou MSd2)
    tensao: float                         # MPa


@dataclass
class ResultadoContorno:
    nome: str                             # "C", "C'" ou "C''"
    r: float                              # cm, afastamento das faces do pilar
    u: float                              # cm, perímetro de cálculo (u* em borda e canto)
    u_completo: float                     # cm, perímetro u (Wp)
    d: float
    esforco: str = ""
    f: float = 0.0                        # kN
    tensao_forca: float = 0.0             # MPa, FSd/(u·d)
    verificacoes: list[list[Parcela]] = field(default_factory=list)
    tau_pd: float = 0.0                   # MPa
    tau_sd: float = 0.0                   # MPa (efetiva, já descontado τPd)
    tau_rd: float = 0.0
    nome_rd: str = ""

    @property
    def ok(self) -> bool:
        return self.tau_sd <= self.tau_rd + TOL

    @property
    def parcelas(self) -> list[Parcela]:
        """Parcelas da verificação que governa (no canto, a de maior tensão)."""
        if not self.verificacoes:
            return []
        return max(self.verificacoes, key=lambda v: sum(p.tensao for p in v))


@dataclass
class IteracaoArmadura:
    n: int
    asw: float                            # cm²
    tau_sd: float
    tau_rd3: float


@dataclass
class ResultadoArmadura:
    tipo: str
    phi: float
    so: float
    sr: float
    se: float
    fywd: float
    n: int                                # barras (ou conectores) por contorno
    asw: float                            # cm², em um contorno
    tau_rd3: float
    iteracoes: list[IteracaoArmadura]
    linhas_calculo: int                   # linhas exigidas pela verificação de C''
    n_linhas: int                         # linhas adotadas (com o mínimo); sem solução, as tentadas
    contornos: list[ResultadoContorno]    # C'' de cada linha
    ok: bool

    def distancia_linha(self, k: int) -> float:
        """Distância da linha k (1, 2, ...) à face do pilar."""
        return self.so + (k - 1) * self.sr


@dataclass
class ResultadoColapso:
    f_sd: float                           # kN, com γf do colapso
    as_nec: float                         # cm²
    as_det: float | None                  # cm²; None = armadura inferior não informada
    barras: list[tuple[str, int, float]]  # (face, n barras, Ø)
    faces: list[tuple[bool, float]] = field(default_factory=list)  # (vertical?, largura) de cada
    dispensada: bool = False              # D53: dispensada por armadura ativa (20.3.2.6)

    @property
    def verificado(self) -> bool:
        return self.dispensada or self.as_det is not None

    @property
    def ok(self) -> bool:
        return self.dispensada or (self.as_det is not None and self.as_det + TOL >= self.as_nec)


@dataclass
class Resultado:
    entrada: Entrada
    d: float
    ke_bruto: float
    ke: float
    rho_x: float                          # adimensional
    rho_y: float
    rho: float
    sigma_cp: float
    tau_rd1: float
    tau_rd2: float
    c: ResultadoContorno
    c1: ResultadoContorno
    precisa_armadura: bool
    armadura: ResultadoArmadura | None
    colapso: ResultadoColapso | None
    esforcos: list[Esforco]
    por_carregamento: dict[str, tuple[ResultadoContorno, ResultadoContorno]]   # (C, C')
    p_pd: float = 0.0                     # kN, Σ Pk,inf·sen α adotado (19.5.5)
    alertas: list[str] = field(default_factory=list)      # pedem atenção, sem reprovar
    erros: list[str] = field(default_factory=list)        # reprovam o pilar
    notas: list[str] = field(default_factory=list)        # só informam (ke limitado a 2)

    @property
    def nao_armado(self) -> bool:
        """D54: pilar com vigas nas duas direções, não armado à punção."""
        return self.entrada.sem_puncao

    @property
    def ok(self) -> bool:
        if self.nao_armado:
            return True
        return (not self.erros and self.c.ok
                and (not self.precisa_armadura or (self.armadura is not None
                                                   and self.armadura.ok))
                and (self.colapso is None or self.colapso.ok))


# ---------------------------------------------------------------- materiais


def fcd(fck: float, crit: pm.Criterios) -> float:
    return fck / crit.gama_c


def fyd(crit: pm.Criterios) -> float:
    return crit.fyk / crit.gama_s


def fywd(h: float, tipo: str, crit: pm.Criterios) -> float:
    """19.5.3.3 e 19.4.2: 250 MPa (estribos) ou 300 MPa (studs) até h = 15 cm, interpolando
    até 435 MPa em h = 35 cm; nunca acima de fyd."""
    f0, f1 = crit.fywd_stud if tipo == pm.STUD else crit.fywd_estribo
    h0, h1 = crit.h_fywd
    t = min(1.0, max(0.0, (h - h0) / (h1 - h0)))
    return min(f0 + (f1 - f0) * t, fyd(crit))


def coef_escala(d: float) -> tuple[float, float]:
    """ke = 1 + √(20/d) ≤ 2, d em cm (19.5.3.2). Devolve (valor sem limite, valor adotado)."""
    bruto = 1.0 + math.sqrt(20.0 / d)
    return bruto, min(2.0, bruto)


def taxas(laje: Laje, crit: pm.Criterios) -> tuple[float, float, float]:
    """ρx, ρy e ρ = √(ρx·ρy) ≤ 0,02 (19.5.3.2). Pelas barras negativas informadas (decisão D5)
    ou pelas taxas digitadas."""
    def pela_barra(camadas: list[Barras], d: float) -> float:
        return sum(c.as_por_m for c in camadas) / (100.0 * d)

    if crit.rho_das_barras and laje.neg_x and laje.neg_y:
        rx, ry = pela_barra(laje.neg_x, laje.dx), pela_barra(laje.neg_y, laje.d_y)
    elif laje.rho_x is not None and laje.rho_y is not None:
        rx, ry = laje.rho_x / 100.0, laje.rho_y / 100.0
    elif laje.neg_x and laje.neg_y:
        rx, ry = pela_barra(laje.neg_x, laje.dx), pela_barra(laje.neg_y, laje.d_y)
    else:
        raise ValueError("informe a armadura negativa (Ø e espaçamento) ou as taxas ρx e ρy")
    if rx <= 0.0 or ry <= 0.0:
        raise ValueError("as taxas ρx e ρy devem ser maiores que zero")
    return rx, ry, min(0.02, math.sqrt(rx * ry))


def sigma_cp(laje: Laje, crit: pm.Criterios) -> float:
    """19.5.3.2: σcp = (σcp,x + σcp,y)/2 ≤ 3,5 MPa, desprezado se σcp,x ou σcp,y ≤ 1 MPa."""
    media = (laje.sigma_cp_x + laje.sigma_cp_y) / 2.0
    if not crit.limites_sigma_cp:
        return media
    if laje.sigma_cp_x <= 1.0 or laje.sigma_cp_y <= 1.0:
        return 0.0
    return min(3.5, media)


def parcela_concreto(ke: float, rho: float, fck: float) -> float:
    return ke * (100.0 * rho * fck) ** (1.0 / 3.0)


def tau_rd3(base_concreto: float, scp: float, d: float, sr: float, asw: float, fyw: float,
            alfa: float, u: float) -> float:
    """19.5.3.3 (Asw em cm², fywd em MPa, comprimentos em cm)."""
    return (0.10 * base_concreto + 0.10 * scp
            + 1.5 * (d / sr) * asw * fyw * math.sin(math.radians(alfa)) / (u * d))


# ---------------------------------------------------------------- esforços


def _br(v: float, casas: int | None = None) -> str:
    """Número para mensagens, com vírgula decimal (casas=None: sem zeros à direita)."""
    texto = f"{v:g}" if casas is None else f"{v:.{casas}f}"
    return texto.replace(".", ",")


def _nome_unico(nome: str, usados: set[str]) -> str:
    """Nomes repetidos ganham um sufixo, para que nenhum caso se perca na envoltória."""
    novo, k = nome or "Carregamento", 2
    while novo in usados:
        novo, k = f"{nome} ({k})", k + 1
    usados.add(novo)
    return novo


def esforcos_de_calculo(entrada: Entrada) -> list[Esforco]:
    crit = entrada.criterios
    kn = crit.kn_por_tf
    saida, usados = [], set()
    for c in entrada.carregamentos:
        nome = _nome_unico(c.nome, usados)
        f = crit.gama_f * c.fk * kn
        mx = crit.gama_f * c.mxk * kn * 100.0
        my = crit.gama_f * c.myk * kn * 100.0
        variantes = [(nome, mx, my)]
        if crit.alternar_sinais:
            pares = dict.fromkeys((sx * mx, sy * my) for sx in (1, -1) for sy in (1, -1))
            variantes = [(f"{nome} ({'+' if mxs >= 0 else '−'}Mx, {'+' if mys >= 0 else '−'}My)",
                          mxs, mys) for mxs, mys in pares]
        for nome_v, mxs, mys in variantes:
            saida.append(Esforco(nome_v, f, {"x": mys, "y": mxs}, c.fk * kn))
    return saida


# ---------------------------------------------------------------- contornos


@dataclass
class GeometriaContorno:
    """Contornos de um afastamento r: u (completo, para Wp) e u* (reduzido, igual a u no
    interno). `excentricidade` é o u* usado no e*: com ou sem as aberturas, conforme o critério
    furos_na_excentricidade."""
    nome: str
    r: float
    completo: geo.Contorno
    reduzido: geo.Contorno
    excentricidade: geo.Contorno
    aberto: bool = False                  # SE.4c: cortado perto do bordo da laje (`Entrada.contorno_laje`)


# D55: faces de onde saem as linhas de armadura em cada direção
FACES_DA_DIRECAO = {"x": frozenset({pm.ESQUERDA, pm.DIREITA}),
                    "y": frozenset({pm.INFERIOR, pm.SUPERIOR})}


def montar_contorno(entrada: Entrada, nome: str, r: float, d: float,
                    com_furos: bool = True) -> GeometriaContorno:
    p = entrada.pilar
    sem_trecho = aberto = False
    if entrada.contorno_laje is not None:
        # fechado em volta do pilar e cortado perto do bordo
        if p.circular:
            completo = geo.contorno_circular(p.diametro, r)
        elif p.com_reentrancia:
            sec = p.secao_l
            sem = sec.arestas_reentrancia if entrada.criterios.desprezar_reentrancia and r > 0.0 else ()
            completo = (geo.contorno_poligonal(sec.poligono, r, sem_arestas=sem) if sem
                        else geo.contorno_poligonal(sec.poligono, r))
        else:
            completo = geo.contorno_retangular(p.b, p.h, r)
        if p.circular:
            x0, x1, y0, y1 = 0.0, p.diametro, 0.0, p.diametro
        else:
            x0, x1, y0, y1 = p.caixa
        inteiro = completo.comprimento
        # D-2736: nos contornos afastados, o corte fica no máximo a 1,5d do bordo; o contorno C do circular não é cortado
        if r > 0.0 or not p.circular:
            teto = 1.5 * d if r > 0.0 and d > 0.0 else math.inf
            completo = geo.cortar_no_bordo(completo, list(entrada.contorno_laje), x1 - x0, y1 - y0, teto, entrada.vazios_laje)
        reduzido = completo
        aberto = completo.comprimento < inteiro - 1e-6
    elif p.circular:
        completo = geo.contorno_circular(p.diametro, r)
        reduzido = completo
    elif p.com_reentrancia:
        # paralelos ao polígono circunscrito (19.5.2.6, Fig. 19.6); u* por trecho (D34). U e T (P.6d8, D-493): o
        # mesmo, com uma aresta de reentrância por quina reentrante
        s = p.secao_l
        arestas = s.arestas_reentrancia
        sem_trecho = (entrada.criterios.desprezar_reentrancia and r > 0.0
                      and bool(arestas))
        completo = geo.contorno_poligonal(s.poligono, r, p.livres)
        reduzido = (geo.contorno_poligonal(s.poligono, r, p.livres, d) if p.livres
                    else completo)
        if sem_trecho:
            # D35: o trecho em frente à reentrância sai de u como se fosse uma abertura
            sem = arestas
            reduzido = geo.contorno_poligonal(s.poligono, r, p.livres,
                                              d if p.livres else None, sem)
            if entrada.criterios.furos_na_excentricidade:
                completo = geo.contorno_poligonal(s.poligono, r, p.livres, sem_arestas=sem)
    else:
        completo = geo.contorno_retangular(p.b, p.h, r, p.livres)
        reduzido = (geo.contorno_retangular(p.b, p.h, r, p.livres,
                                            geo.reducao_borda(p.b, p.h, p.livres, d))
                    if p.livres else completo)
    excentricidade = (reduzido if not sem_trecho or entrada.criterios.furos_na_excentricidade
                      else geo.contorno_poligonal(p.secao_l.poligono, r, p.livres,
                                                  d if p.livres else None))
    if (entrada.so_extremidades_efetivo and r > 0.0 and d > 0.0 and not p.circular
            and not p.com_reentrancia):
        # D46: de cada trecho reto de C′ e de C″ fica só 1,5d a partir de cada canto; os
        # trechos do meio saem como os de abertura (também do Wp e do e*, com o critério
        # furos_na_excentricidade, como na D35)
        a = 1.5 * d
        reduzido = geo.so_extremidades(reduzido, p.b, p.h, a)
        if entrada.criterios.furos_na_excentricidade:
            completo = geo.so_extremidades(completo, p.b, p.h, a)
            excentricidade = reduzido
    vigas = frozenset(entrada.faces_viga) - p.livres
    if (entrada.direcao_armadura in FACES_DA_DIRECAO and vigas and r > 0.0
            and not p.circular and not p.com_reentrancia):
        # D55: a face com viga que não virou borda livre não transmite punção à laje: o trecho
        # reto de C′ e de C″ em frente a ela sai como o de abertura (também do Wp e do e*, com
        # o critério furos_na_excentricidade)
        reduzido = geo.sem_faces(reduzido, p.b, p.h, vigas)
        if entrada.criterios.furos_na_excentricidade:
            completo = geo.sem_faces(completo, p.b, p.h, vigas)
            excentricidade = reduzido
    if com_furos and entrada.furos:
        ret = p.retangulos
        reduzido = geo.aplicar_furos(reduzido, entrada.furos, p.b, p.h, d, p.diametro, ret)
        if entrada.criterios.furos_na_excentricidade:
            completo = geo.aplicar_furos(completo, entrada.furos, p.b, p.h, d, p.diametro, ret)
            excentricidade = reduzido
    return GeometriaContorno(nome, r, completo, reduzido, excentricidade, aberto)


def contorno_linha(entrada: Entrada, s: float) -> geo.Contorno:
    """Linha de armadura a s da face do pilar, sem aberturas. No L, a s da face real, com canto
    vivo sobre a bissetriz da reentrância (D37); nos demais, o contorno de afastamento s."""
    p = entrada.pilar
    if p.com_reentrancia:
        return geo.contorno_secao(p.secao_l.vertices, s, p.livres)
    return montar_contorno(entrada, "linha", s, 0.0, com_furos=False).completo


def _momento_calculo(m: float, f: float, e_abs: float, crit: pm.Criterios) -> tuple[float, float]:
    """(MSd*, MSd1) de um momento perpendicular a uma borda livre (19.5.2.3, decisão D8)."""
    m_estrela = f * e_abs
    if crit.considerar_sinal and m < 0.0:
        return m_estrela, abs(m) + m_estrela
    return m_estrela, max(0.0, abs(m) - m_estrela)


def parcelas_momento(entrada: Entrada, g: GeometriaContorno, esf: Esforco,
                     d: float) -> list[list[Parcela]]:
    """Parcelas K·M/(Wp·d) de cada verificação: uma no interno e na borda (19.5.2.2 e
    19.5.2.3), uma por borda livre no canto (19.5.2.4)."""
    p, crit = entrada.pilar, entrada.criterios
    wp_c = g.completo.centroide if crit.wp_no_centroide else (0.0, 0.0)
    e_c = g.excentricidade.centroide if crit.e_estrela_reduzido else g.completo.centroide
    wp = {"x": g.completo.wp("x", wp_c[0]), "y": g.completo.wp("y", wp_c[1])}
    e_est = {"x": e_c[0], "y": e_c[1]}

    def tensao(k: float, m: float, w: float) -> float:
        return 10.0 * k * m / (w * d) if w > geo.EPS else 0.0

    if entrada.contorno_laje is not None and (g.aberto or p.tipo != pm.INTERNO):
        # SE.4c (D-2815): o contorno aberto no bordo recebe M − FSd·e*, com sinal, nas duas direções somadas
        parcelas = []
        for eixo in ("x", "y"):
            c1, c2 = ((float(p.diametro),) * 2 if p.circular else
                      (p.dimensao(eixo), p.dimensao("y" if eixo == "x" else "x")))
            k = pm.K_CIRCULAR if p.circular else pm.coef_k(c1 / c2)
            m_est = esf.f * e_est[eixo]
            m = abs(esf.m[eixo] - m_est)
            parcelas.append(Parcela(eixo, "bordo", c1, c2, k, wp[eixo], esf.m[eixo], e_est[eixo], m_est, m,
                                    tensao(k, m, wp[eixo])))
        return [parcelas]

    # o L degenerado é o retângulo: sem o desconto de FSd·e* (que só as aberturas tornariam
    # não nulo, e o retângulo não faz)
    l_real = p.com_reentrancia and not p.secao_l.degenerada
    if p.tipo == pm.INTERNO and l_real:
        # D31: o centroide do perímetro fica fora do CG do L; o perímetro recebe M − FSd·e*,
        # com sinal (e* recalculado em cada C″). K pelo retângulo envolvente (D33)
        parcelas = []
        for eixo in ("x", "y"):
            c1, c2 = p.dimensao(eixo), p.dimensao("y" if eixo == "x" else "x")
            k = pm.coef_k(c1 / c2)
            m_est = esf.f * e_est[eixo]
            m = abs(esf.m[eixo] - m_est)
            parcelas.append(Parcela(eixo, "interno", c1, c2, k, wp[eixo], esf.m[eixo],
                                    e_est[eixo], m_est, m, tensao(k, m, wp[eixo])))
        return [parcelas]

    if p.tipo == pm.INTERNO:
        parcelas = []
        for eixo in ("x", "y"):
            m = abs(esf.m[eixo])
            if p.circular:
                c1 = c2 = float(p.diametro)
                k = pm.K_CIRCULAR
            else:
                c1, c2 = p.dimensao(eixo), p.dimensao("y" if eixo == "x" else "x")
                k = pm.coef_k(c1 / c2)
            parcelas.append(Parcela(eixo, "interno", c1, c2, k, wp[eixo], esf.m[eixo], 0.0, 0.0,
                                    m, tensao(k, m, wp[eixo])))
        return [parcelas]

    perpendiculares = sorted({_EIXO_PERPENDICULAR[lado] for lado in p.livres})

    def parcela_perp(eixo: str) -> Parcela:
        c1, c2 = p.dimensao(eixo), p.dimensao("y" if eixo == "x" else "x")
        k = pm.coef_k(c1 / c2)
        m_in = esf.m[eixo]                    # positivo = desloca a reação para dentro da laje
        m_est, m_calc = _momento_calculo(m_in, esf.f, abs(e_est[eixo]), crit)
        return Parcela(eixo, "perpendicular", c1, c2, k, wp[eixo], m_in, e_est[eixo], m_est,
                       m_calc, tensao(k, m_calc, wp[eixo]))

    if p.tipo == pm.BORDA:
        eixo_perp = perpendiculares[0]
        eixo_par = "y" if eixo_perp == "x" else "x"
        perp = parcela_perp(eixo_perp)
        c1, c2 = perp.c1, perp.c2
        k2 = pm.coef_k(c2 / (2.0 * c1))
        # no L, u* não é simétrico na direção da borda: o momento paralelo também desconta
        # FSd·e*, com sinal, como no L interno (D31); no retângulo, e* = 0 nessa direção
        e2 = e_est[eixo_par] if l_real else 0.0
        m2_est = esf.f * e2
        m2 = abs(esf.m[eixo_par] - m2_est)
        par = Parcela(eixo_par, "paralelo", c1, c2, k2, wp[eixo_par], esf.m[eixo_par], e2,
                      m2_est, m2, tensao(k2, m2, wp[eixo_par]))
        return [[perp, par]]

    return [[parcela_perp(eixo)] for eixo in ("x", "y")]


def avaliar_contorno(entrada: Entrada, g: GeometriaContorno, esf: Esforco, d: float,
                     tau_rd: float, nome_rd: str, p_pd: float = 0.0,
                     u0: float | None = None) -> ResultadoContorno:
    """τSd de um contorno para um esforço. Com u0, é o contorno C: a força usa u0 e as parcelas de
    momento são as de C' (decisão D1) ou nenhuma (critério momento_em_C desligado). p_pd é a
    Σ Pk,inf·sen α dos cabos (kN): τPd = P/(u·d) com o u deste contorno (19.5.5), fora de C."""
    crit = entrada.criterios
    u = g.reduzido.comprimento if u0 is None else u0
    if u <= geo.EPS:
        # as aberturas eliminaram todo o perímetro: não há contorno resistente
        return ResultadoContorno(g.nome, g.r, 0.0, g.completo.comprimento, d, esf.nome, esf.f,
                                 math.inf, [], 0.0, math.inf, tau_rd, nome_rd)
    t_f = 10.0 * esf.f / (u * d)
    verificacoes = parcelas_momento(entrada, g, esf, d)
    if u0 is not None and (g.aberto or not crit.momento_em_C):     # aberto: o momento é o do C′, F·e* dele (D-2815)
        verificacoes = []
    tau = t_f + max((sum(p.tensao for p in v) for v in verificacoes), default=0.0)
    t_pd = 10.0 * p_pd / (u * d) if p_pd and u0 is None else 0.0
    return ResultadoContorno(g.nome, g.r, u, g.completo.comprimento, d, esf.nome, esf.f, t_f,
                             verificacoes, t_pd, tau - t_pd, tau_rd, nome_rd)


def _governante(resultados: list[ResultadoContorno]) -> ResultadoContorno:
    return max(resultados, key=lambda r: r.tau_sd)


# ---------------------------------------------------------------- colapso progressivo


def colapso_progressivo(entrada: Entrada, esforcos: list[Esforco]) -> ResultadoColapso | None:
    """19.5.4: fyd·As,ccp ≥ 1,5·FSd, com FSd calculado com γf = 1,2 e As,ccp a soma das barras
    inferiores que cruzam cada face do pilar em contato com a laje (no mínimo 2 por face,
    20.3.1)."""
    laje, p, crit = entrada.laje, entrada.pilar, entrada.criterios
    if not crit.colapso_progressivo:
        return None
    f_sd = crit.gama_f_colapso * max(e.fk for e in esforcos)
    as_nec = 1.5 * f_sd / (fyd(crit) / 10.0)
    if laje.armadura_ativa:
        return ResultadoColapso(f_sd, as_nec, None, [], dispensada=True)
    if laje.pos_x is None or laje.pos_y is None:
        return ResultadoColapso(f_sd, as_nec, None, [])
    if p.com_reentrancia:
        # as 6 faces reais do L (4 no degenerado; 8 no U e no T); as verticais são cruzadas pelas barras em x
        faces = [(nome, lado, vertical, comp) for nome, lado, vertical, comp
                 in p.secao_l.faces()]
    else:
        faces = [(pm.ESQUERDA, pm.ESQUERDA, True, p.dimensao("y")),
                 (pm.DIREITA, pm.DIREITA, True, p.dimensao("y")),
                 (pm.INFERIOR, pm.INFERIOR, False, p.dimensao("x")),
                 (pm.SUPERIOR, pm.SUPERIOR, False, p.dimensao("x"))]
    barras, larguras, as_det = [], [], 0.0
    for face, lado, vertical, largura in faces:
        if lado in p.livres:
            continue
        camada = laje.pos_x if vertical else laje.pos_y
        n = max(2, math.floor(largura / camada.s + TOL))
        barras.append((face, n, camada.phi))
        larguras.append((vertical, largura))
        as_det += n * pm.area_barra(camada.phi)
        adic = laje.adic_x if vertical else laje.adic_y
        if adic and adic[0] > 0 and lado is not None and face == lado:
            # L.7c3 (D-496): as adicionais sobre o pilar cruzam a face inteira
            barras.append((f"{face}, adicional", int(adic[0]), float(adic[1])))
            as_det += int(adic[0]) * pm.area_barra(float(adic[1]))
    return ResultadoColapso(f_sd, as_nec, as_det, barras, larguras)


# ---------------------------------------------------------------- dimensionamento


def espacamentos(d: float, crit: pm.Criterios) -> tuple[float, float, list[str]]:
    """so ≤ 0,5d e sr ≤ 0,75d (Fig. 19.9), arredondados para baixo em cm inteiros, com o piso de
    1 cm (sr = 0 dividiria τRd3; com d < 2 cm o piso já reprova). Valores do usuário acima
    desses limites são devolvidos como erros (a armadura não atende à norma)."""
    erros = []
    so = crit.so if crit.so and crit.so > 0 else max(1, math.floor(0.5 * d + TOL))
    sr = crit.sr if crit.sr and crit.sr > 0 else max(1, math.floor(0.75 * d + TOL))
    if so > 0.5 * d + TOL:
        erros.append(f"so = {_br(so)} cm excede 0,5d = {_br(round(0.5 * d, 2))} cm "
                     "(Fig. 19.9).")
    if sr > 0.75 * d + TOL:
        erros.append(f"sr = {_br(sr)} cm excede 0,75d = {_br(round(0.75 * d, 2))} cm "
                     "(19.5.3.3).")
    return float(so), float(sr), erros


def _conferir_l(entrada: Entrada, alertas: list[str], notas: list[str]) -> None:
    """Dados do pilar em L e o escopo desta versão (D29 e D34)."""
    p = entrada.pilar
    if p.orientacao not in geo.ORIENTACOES:
        raise ValueError(f"pilar em L: orientação {p.orientacao!r} desconhecida")
    if not (0.0 < p.tx <= p.b + TOL and 0.0 < p.ty <= p.h + TOL):
        raise ValueError("pilar em L: as espessuras das abas devem ser maiores que zero, com "
                         "tx ≤ bx e ty ≤ hy")
    s = p.secao_l
    fora = p.livres - s.faces_externas
    if fora:
        raise ValueError("pilar em L: nesta versão, a borda livre só pode passar pelas faces "
                         "externas do L, as que formam a quina oposta à reentrância; "
                         "borda livre na ponta de uma aba ou com a reentrância voltada para a "
                         "borda não é verificada")
    if s.degenerada:
        notas.append("Pilar em L com tx = bx ou ty = hy: a seção é retangular "
                     f"{_br(p.b)} × {_br(p.h)} cm e os contornos são os do pilar retangular.")
    else:
        xg, yg = s.cg_local
        notas.append(f"Pilar em L: origem no CG da seção, a ({_br(xg, 2)}; {_br(yg, 2)}) cm da "
                     "quina externa ao longo das abas. C′ e C″ paralelos ao polígono "
                     "circunscrito (19.5.2.6, Fig. 19.6); u0 do contorno C, e* do contorno "
                     "(MSd − FSd·e*), K pelo retângulo envolvente e u* por trecho são "
                     "extrapolações.")


def _nome_forma(p: Pilar) -> str:
    """«em L», «em U», «em T» nos textos."""
    return p.secao_l.rotulo if p.em_poligono else "em L"


def _conferir_poligonal(entrada: Entrada, notas: list[str]) -> None:
    """Pilar em U ou em T (P.6d8, D-493): seção ortogonal fechada, borda livre só nas faces externas inteiras (como no
    L, D34)."""
    p = entrada.pilar
    s = p.secao_l
    v = s.vertices
    if len(v) < 4 or s.area <= TOL:
        raise ValueError(f"pilar {_nome_forma(p)}: a seção precisa de ao menos 4 vértices e área positiva")
    if any(abs(v[i][0] - v[(i + 1) % len(v)][0]) > 1e-6 and abs(v[i][1] - v[(i + 1) % len(v)][1]) > 1e-6
           for i in range(len(v))):
        raise ValueError(f"pilar {_nome_forma(p)}: as faces devem ser paralelas a x ou a y (gire o sistema do pilar)")
    fora = p.livres - s.faces_externas
    if fora:
        raise ValueError(f"pilar {_nome_forma(p)}: a borda livre só pode passar por uma face externa inteira do "
                         "pilar (no U, a alma ou uma aba que vai ao topo; no T, o topo da mesa); borda livre na "
                         "ponta de uma aba ou com a reentrância voltada para a borda não é verificada")
    n = len(s.arestas_reentrancia)
    notas.append(f"Pilar {_nome_forma(p)}: origem no CG da seção. C′ e C″ paralelos ao polígono circunscrito "
                 f"(19.5.2.6, Fig. 19.6), com {n} aresta{'s' if n != 1 else ''} fechando as reentrâncias; u0 do "
                 "contorno C, e* do contorno (MSd − FSd·e*), K pelo retângulo envolvente e u* por trecho são as "
                 "extrapolações do L (D31, D33, D34), conservadoras (D-493).")


def calcular(entrada: Entrada) -> Resultado:
    p, laje, crit = entrada.pilar, entrada.laje, entrada.criterios
    alertas: list[str] = []
    erros: list[str] = []
    if p.circular and p.tipo != pm.INTERNO and entrada.contorno_laje is None:        # com o contorno da laje, VI.11e6b (D-2736)
        raise ValueError("pilar circular só pode ser interno nesta versão (a NBR 6118 não dá "
                         "regras para pilar circular de borda ou de canto)")
    notas = []                            # informação sem alerta
    if p.em_l:
        _conferir_l(entrada, alertas, notas)
    elif p.em_poligono:
        _conferir_poligonal(entrada, notas)
    for k, furo in enumerate(entrada.furos, start=1):
        if furo.largura <= 0.0 or furo.altura <= 0.0:
            raise ValueError(f"abertura {k}: largura e altura devem ser maiores que zero")
        if furo.sobrepoe_pilar(p.b, p.h, p.diametro, p.retangulos):
            raise ValueError(f"abertura {k}: invade a seção do pilar")
        pecas = p.secao_l.pecas_reentrancia if p.com_reentrancia else []
        if any(geo._sobrepoem(furo.poligono, tri) for tri in pecas):
            alertas.append(f"Abertura {k} na reentrância do pilar {_nome_forma(p)} (dentro do polígono "
                           "circunscrito): aceita, com as retas tangentes pelo CG da seção "
                           "(19.5.2.6). Confira se ela não interrompe a ligação da laje "
                           "com as faces reentrantes.")
    if laje.tau_pd and laje.p_sen:
        raise ValueError("protensão: informe τPd ou Σ Pk,inf·sen α, não os dois")

    d = laje.d
    ke_bruto, ke = coef_escala(d)
    rx, ry, rho = taxas(laje, crit)
    scp = sigma_cp(laje, crit)
    base = parcela_concreto(ke, rho, laje.fck)
    t_rd1 = 0.13 * base + 0.10 * scp
    alfa_v = 1.0 - laje.fck / 250.0
    t_rd2 = 0.27 * alfa_v * fcd(laje.fck, crit)
    if crit.aumento_trd2:
        if p.tipo == pm.INTERNO and not entrada.furos:
            t_rd2 *= 1.2
        else:
            alertas.append("Acréscimo de 20 % em τRd2 não aplicado: só vale para pilar interno "
                           "sem aberturas junto ao pilar (19.5.3.1).")

    esforcos = esforcos_de_calculo(entrada)
    if not esforcos:
        raise ValueError("informe ao menos um carregamento")

    g_c = montar_contorno(entrada, "C", 0.0, d, com_furos=False)
    g_c1 = montar_contorno(entrada, "C'", 2.0 * d, d)
    u0 = g_c.reduzido.comprimento
    u1 = g_c1.reduzido.comprimento
    # τPd digitado vale para C': vira a força equivalente, recalculada em cada contorno (19.5.5)
    p_pd = laje.p_sen or laje.tau_pd * u1 * d / 10.0
    por_caso = {}
    for esf in esforcos:
        r_c1 = avaliar_contorno(entrada, g_c1, esf, d, t_rd1, "TRd1", p_pd)
        r_c = avaliar_contorno(entrada, g_c1, esf, d, t_rd2, "TRd2", u0=u0)
        r_c.nome, r_c.r, r_c.u_completo = "C", 0.0, g_c.completo.comprimento
        por_caso[esf.nome] = (r_c, r_c1)
    c = _governante([v[0] for v in por_caso.values()])
    c1 = _governante([v[1] for v in por_caso.values()])

    if u1 <= geo.EPS:
        erros.append("As aberturas eliminam todo o perímetro crítico C′ (19.5.2.6): a punção não "
                     "pode ser verificada. Reposicione ou reduza as aberturas, ou use capitel.")
    if not c.ok:
        erros.append(f"τSd = {_br(c.tau_sd, 2)} MPa no contorno C supera "
                     f"τRd2 = {_br(t_rd2, 2)} MPa: "
                     "aumente a espessura da laje, a seção do pilar ou o fck, ou use capitel.")
    if laje.h < 16.0:
        alertas.append(f"Laje lisa com h = {_br(laje.h)} cm, abaixo do mínimo de 16 cm "
                       "(13.2.4.1).")
    if not p.circular and min(p.b, p.h) > 0.0:
        razao = max(p.b, p.h) / min(p.b, p.h)
        if entrada.so_extremidades_efetivo and not p.com_reentrancia and razao > 3.0 + TOL:
            origem = ("critério «Só as extremidades»" if crit.so_extremidades
                      else "critério «Só as extremidades» ligado neste pilar")
            notas.append(f"Pilar alongado (C1/C2 = {_br(razao, 1)}): pelo {origem}, de cada trecho reto de C′ e de C″ ficou só 1,5d "
                         "a partir de cada canto (extrapolação da fib Model Code 2010, "
                         "7.3.5.2).")
        elif razao > 5.0 + TOL:
            alertas.append(f"Pilar-parede: C1/C2 = {_br(razao, 1)}, maior dimensão acima de 5 "
                           "vezes a menor (NBR 14.4.2.4). A punção segue a NBR literal (C′ em "
                           "volta do pilar inteiro, K = 0,80 da Tabela 19.2), mas as forças "
                           "cortantes se concentram nas extremidades (fib Model Code 2010, "
                           "7.3.5.2): considere o critério «Só as extremidades».")
        elif razao > 3.0 + TOL:
            alertas.append(f"Pilar alongado: C1/C2 = {_br(razao, 1)}, acima de 3, fora da Tabela "
                           "19.2 (K limitado a 0,80). A punção segue a NBR literal.")
    if laje.fck > 50.0:
        alertas.append("fck acima de 50 MPa: as expressões de τRd1 e τRd3 são aplicadas sem "
                       "limite de fck, verifique a aplicabilidade.")
    if ke_bruto > 2.0:
        notas.append("Coeficiente de escala ke limitado a 2 (19.5.3.2).")
    if p.com_reentrancia and not p.secao_l.degenerada:
        prof = p.secao_l.profundidade_reentrancia
        if crit.desprezar_reentrancia:
            notas.append(f"Pilar {_nome_forma(p)}: o trecho de C′ e de cada C″ em frente à reentrância foi "
                         "desprezado (critério adotado, a favor da segurança).")
        elif crit.alerta_reentrancia and prof > crit.alerta_reentrancia * d + TOL:
            alertas.append(
                f"Pilar {_nome_forma(p)} com reentrância funda: {_br(prof, 1)} cm = {_br(prof / d, 2)}·d da "
                "quina reentrante à aresta do polígono circunscrito, acima de "
                f"{_br(crit.alerta_reentrancia)}·d. O trecho de C′ em frente a ela segue "
                "a NBR (19.5.2.6, Fig. 19.6), mas análises e ensaios (Milligan, Zhang e Polak, "
                "2022) indicam que essa região é pouco eficaz. Considere o critério «Desprezar "
                "o trecho de C′ em frente à reentrância» (página Critérios), a favor da "
                "segurança.")
    if (crit.alerta_trd3 and u1 > geo.EPS and t_rd1 > 0.0
            and c1.tau_sd > crit.alerta_trd3 * t_rd1 + TOL):
        alertas.append(f"τSd em C′ = {_br(c1.tau_sd / t_rd1, 2)}·τRd1, acima de "
                       f"{_br(crit.alerta_trd3)}·τRd1: a NBR 6118 não limita τRd3, mas EC2, ACI e "
                       "fib limitam o ganho da armadura de punção. Considere aumentar a espessura, "
                       "usar capitel ou aumentar a seção do pilar.")

    precisa = (not c1.ok) or crit.armadura_obrigatoria
    armadura = None
    if precisa and u1 > geo.EPS:
        armadura = dimensionar_armadura(entrada, esforcos, g_c1, c1, d, base, scp, t_rd1, p_pd,
                                        erros)

    colapso = colapso_progressivo(entrada, esforcos)
    if colapso is not None and colapso.dispensada:
        notas.append("Colapso progressivo (19.5.4) dispensado por armadura ativa: ao menos 2 "
                     "cordoalhas em cada direção atravessam o pilar (critério do projetista; "
                     "NBR 6118, 20.3.2.6).")
    elif colapso is not None and not colapso.verificado:
        erros.append(f"Colapso progressivo (19.5.4) não verificado: informe a armadura inferior "
                     f"nas duas direções (As,ccp necessária = {_br(colapso.as_nec, 2)} cm²).")
    elif colapso is not None and not colapso.ok:
        erros.append(f"Colapso progressivo: As,ccp = {_br(colapso.as_det, 2)} cm² < "
                     f"{_br(colapso.as_nec, 2)} cm² necessários (19.5.4).")

    if entrada.direcao_armadura in FACES_DA_DIRECAO and not p.circular and not p.com_reentrancia:
        faces = FACES_DA_DIRECAO[entrada.direcao_armadura]
        nomes = " e ".join(sorted(faces - p.livres)) or "nenhuma"
        vigas = sorted(frozenset(entrada.faces_viga) - p.livres)
        notas.append(f"Viga numa direção só (critério do projetista): armadura de punção só "
                     f"em {entrada.direcao_armadura}, com as barras de cada contorno nas linhas "
                     f"que saem das faces {nomes}, sem leques nos cantos."
                     + (f" O trecho reto de C′ e de C″ em frente à face com viga "
                        f"({', '.join(vigas)}) saiu do contorno, como o de abertura."
                        if vigas else ""))
    if entrada.sem_puncao:
        # D54: a laje se apoia nas vigas das duas direções; a verificação fica registrada só
        # como informação e o pilar não recebe armadura de punção nem de colapso progressivo
        notas.append("Vigas nas duas direções: pilar não armado à punção, por decisão do "
                     "projetista. Os valores de C e C′ ficam só como informação.")
        notas.extend(f"Sem efeito: {e}" for e in erros)
        notas.extend(f"Sem efeito: {a}" for a in alertas if a.startswith("τSd em C′"))
        alertas[:] = [a for a in alertas if not a.startswith("τSd em C′")]
        erros, precisa, armadura, colapso = [], False, None, None
    return Resultado(entrada, d, ke_bruto, ke, rx, ry, rho, scp, t_rd1, t_rd2, c, c1, precisa,
                     armadura, colapso, esforcos, por_caso, p_pd=p_pd, alertas=alertas,
                     erros=erros, notas=notas)


def dimensionar_armadura(entrada: Entrada, esforcos: list[Esforco], g_c1: GeometriaContorno,
                         c1: ResultadoContorno, d: float, base: float, scp: float, t_rd1: float,
                         p_pd: float, erros: list[str]) -> ResultadoArmadura:
    """19.5.3.3 e 19.5.3.4: barras por contorno até τRd3 ≥ τSd em C′; linhas até que C″, a 2d
    da última linha, dispense armadura (τSd ≤ τRd1)."""
    laje, arm, crit = entrada.laje, entrada.armadura, entrada.criterios
    so, sr, erros_espacamento = espacamentos(d, crit)
    erros.extend(erros_espacamento)
    se = 2.0 * d
    fyw = fywd(laje.h, arm.tipo, crit)
    a_barra = pm.area_barra(arm.phi)
    u = g_c1.reduzido.comprimento

    if arm.tipo == pm.ESTRIBO and arm.phi / 10.0 > laje.h / 20.0 + TOL:
        erros.append(f"Estribo Ø{_br(arm.phi)} supera h/20 = {_br(round(laje.h / 2.0, 2))} mm "
                     "(20.4).")

    # fywd ≤ 0 (critério fora da faixa): a armadura não resiste e uma tentativa basta
    n_max, n_min = (1000 if fyw > 0.0 else 1), 1
    if fyw <= 0.0:
        erros.append("fywd nulo ou negativo nos critérios: a armadura de punção não resiste "
                     "(19.5.3.3).")
    elif crit.armadura_obrigatoria:
        f_max = max(e.f for e in esforcos)
        forca_barra = a_barra * fyw * math.sin(math.radians(arm.alfa)) / 10.0   # kN
        if crit.obrigatoria_modo == pm.OBRIGATORIA_TRD3:
            # FR.7a (procedimento França 9552, D-1242): a parcela da armadura do τRd3 (19.5.3.3) vezes u·d,
            # 1,5·(d/sr)·Asw·fywd·sen α, equilibra 50 % de FSd
            forca_barra *= 1.5 * d / sr
        n_min = max(1, math.ceil(0.5 * f_max / forca_barra - TOL))

    iteracoes = []
    n, t3 = 0, 0.0
    for n in range(1, n_max + 1):
        asw = n * a_barra
        t3 = tau_rd3(base, scp, d, sr, asw, fyw, arm.alfa, u)
        iteracoes.append(IteracaoArmadura(n, asw, c1.tau_sd, t3))
        if t3 + TOL >= c1.tau_sd and n >= n_min:
            break
    pecas = f"{n} {'conectores' if arm.tipo == pm.STUD else 'barras'} Ø{_br(arm.phi)}"
    if fyw > 0.0 and t3 + TOL < c1.tau_sd:
        erros.append(f"Nem {pecas} por contorno atingem τRd3 ≥ τSd em C′ (19.5.3.3): aumente a "
                     "bitola, a espessura da laje ou a seção do pilar.")
    elif fyw > 0.0 and n < n_min:
        erros.append(f"Nem {pecas} por contorno resistem a 50 % de FSd (armadura obrigatória): "
                     "aumente a bitola.")
    ok = t3 + TOL >= c1.tau_sd and n >= n_min and fyw > 0.0 and not erros_espacamento

    def contorno_linha(k: int) -> ResultadoContorno:
        g = montar_contorno(entrada, "C''", so + (k - 1) * sr + 2.0 * d, d)
        return _governante([avaliar_contorno(entrada, g, e, d, t_rd1, "TRd1", p_pd)
                            for e in esforcos])

    max_linhas = max(crit.max_linhas, crit.linhas_minimas_efetivas)
    contornos: list[ResultadoContorno] = []
    linhas_calc = 0
    for k in range(1, max_linhas + 1):
        contornos.append(contorno_linha(k))
        if contornos[-1].ok:
            linhas_calc = k
            break
        if contornos[-1].u <= geo.EPS:            # saiu inteiro da laje: os seguintes também
            break
    if linhas_calc:
        n_linhas = max(linhas_calc, crit.linhas_minimas_efetivas)
        for k in range(linhas_calc + 1, n_linhas + 1):
            c = contorno_linha(k)
            if not c.ok:                          # chegou ao bordo oposto; o de `linhas_calc` já dispensa armadura
                break
            contornos.append(c)
    else:
        ok = False
        # D-2852: além do bordo oposto o contorno aberto encurta até sair da laje e a tensão volta a subir; vale o mais favorável
        melhor = min(range(len(contornos)), key=lambda i: contornos[i].tau_sd)
        c = contornos[melhor]
        if melhor + 1 < len(contornos) and math.isfinite(c.tau_sd):
            erros.append(f"Nenhum contorno C″ dentro da laje dispensa a armadura (19.5.3.4): o mais favorável, na linha {melhor + 1}, a "
                         f"{_br(c.r, 0)} cm do pilar, tem τSd = {_br(c.tau_sd, 3)} MPa > τRd1 = {_br(t_rd1, 3)} MPa. Além dele o contorno chega "
                         "a outro bordo e encurta: aumente a espessura da laje, a seção do pilar ou o fck, afaste as aberturas ou use capitel.")
        else:
            erros.append(f"Com {len(contornos)} linhas o contorno C″ ainda exige armadura.")
        contornos = contornos[:melhor + 1]
        n_linhas = len(contornos)        # linhas tentadas, nenhuma suficiente
    return ResultadoArmadura(arm.tipo, arm.phi, so, sr, se, fyw, n, n * a_barra, t3, iteracoes,
                             linhas_calc, n_linhas, contornos, ok)
