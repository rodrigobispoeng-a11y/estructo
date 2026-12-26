"""Calculadora de vento em edificações, isolada do modelo (VN.1, D-4010; pedido do Eng. Rodrigo de 26/12/2026: ferramenta como o Notus, só no
edifício metálico). Sem Qt; kN, m, graus.

Planta: x ao longo da cumeeira, da parede da frente (x = 0) à dos fundos; y no sentido do vão, da lateral esquerda (y = 0) à direita. Vento a 0° anda
com x, a 90° com y. Pressão positiva empurra a superfície para dentro (na cobertura isolada, para baixo): p = (Ce − cpi)·q, NBR 6123:2023, 4.3."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.cargas import arrasto
from estructo.cargas import forcas_vento as fv
from estructo.cargas import vento_cobertura as vc
from estructo.cargas import vento_outras_formas as vo
from estructo.cargas import vento_paredes as vp
from estructo.cargas.vento_cobertura import ForaDaTabela

DUAS_AGUAS, UMA_AGUA = "duas_aguas", "uma_agua"
MULTIPLO, SERRA_60, SERRA_VERTICAL = "multiplo", "serra_60", "serra_vertical"
ISOLADA_UMA, ISOLADA_DUAS, ISOLADA_CALHA = "isolada_uma", "isolada_duas", "isolada_calha"
MURO, ARCO, CALHA = "muro", "arco", "calha"
TIPOS = {DUAS_AGUAS: "Galpão de duas águas", UMA_AGUA: "Galpão de uma água", ARCO: "Galpão com telhado em arco",
         CALHA: "Duas águas com calha central", MULTIPLO: "Telhado múltiplo simétrico",
         SERRA_60: "Telhado em serra, face a 60°", SERRA_VERTICAL: "Telhado em serra, face vertical (shed)",
         ISOLADA_UMA: "Cobertura isolada de uma água", ISOLADA_DUAS: "Cobertura isolada de duas águas",
         ISOLADA_CALHA: "Cobertura isolada com calha central", MURO: "Muro ou placa"}
MULTIPLOS = {MULTIPLO: vo.SIMETRICO, SERRA_60: vo.SERRA_60, SERRA_VERTICAL: vo.SERRA_VERTICAL}
ISOLADAS = (ISOLADA_UMA, ISOLADA_DUAS, ISOLADA_CALHA)
FECHADAS = (DUAS_AGUAS, UMA_AGUA, ARCO, CALHA, *MULTIPLOS)

FRENTE, FUNDOS, ESQUERDA, DIREITA, TELHADO = "Frente", "Fundos", "Lateral esquerda", "Lateral direita", "Telhado"
FACES = (FRENTE, FUNDOS, ESQUERDA, DIREITA)
FACES_DA_SERRA = "Faces do telhado em serra"                               # as verticais ou a 60°, onde ficam os caixilhos
BARLAVENTO = {0: FRENTE, 180: FUNDOS, 90: ESQUERDA, 270: DIREITA}
OPOSTA = {FRENTE: FUNDOS, FUNDOS: FRENTE, ESQUERDA: DIREITA, DIREITA: ESQUERDA}

PLANO, TALUDE, MORRO, VALE = "plano", "talude", "morro", "vale"
S3_GRUPOS = {1: 1.11, 2: 1.06, 3: 1.00, 4: 0.95, 5: 0.83}                  # Tabela 4
S3_VEDACAO = 0.92                                                          # Tabela 4, nota
QUATRO, OPOSTAS_LATERAIS, OPOSTAS_FRENTE, ESTANQUE, DOMINANTE, AREAS, DIGITADO = (
    "quatro", "opostas_laterais", "opostas_frente", "estanque", "dominante", "areas", "digitado")
AUTOMATICA = "auto"
FATIAS = 50                                                                # alturas em que se procura a maior velocidade


@dataclass(frozen=True)
class DadosVento:
    nome: str = "Galpão"
    tipo: str = DUAS_AGUAS
    # geometria
    comprimento: float = 40.0        # ao longo da cumeeira; no muro, o comprimento
    largura: float = 20.0            # o vão; no telhado múltiplo, o de um tramo
    altura: float = 6.0              # até o beiral; na isolada, a altura livre; no muro, a altura dele
    inclinacao: float = 10.0
    flecha: float = 3.0              # do arco, acima do beiral
    platibanda: float = 0.0          # acima do beiral, no telhado de calha central
    tramos: int = 3
    entre_porticos: float = 5.0
    afastamento: float = 0.0         # do muro ao solo
    placas_nas_pontas: bool = False
    # vento
    v0: float = 40.0
    relevo: str = PLANO
    encosta_graus: float = 10.0
    desnivel: float = 20.0
    distancia_topo: float = 0.0      # do topo do talude: negativa na encosta
    categoria: str = "II"
    classe: str = AUTOMATICA
    s3: float = 1.0
    reduz_vedacao: bool = False      # 0,92·S3 nas telhas e fixações, que a norma permite
    # pressão interna
    aberturas: str = QUATRO
    face_dominante: str = FRENTE
    posicao_abertura: float = 5.0    # do começo da face ao meio da abertura
    proporcao: float = 1.0           # abertura dominante ÷ as outras
    areas: dict[str, float] = field(default_factory=lambda: dict.fromkeys((*FACES, TELHADO, FACES_DA_SERRA), 1.0))
    cpi_max: float = 0.2
    cpi_min: float = -0.3
    ct: float = 0.04

    @property
    def largura_total(self) -> float:
        return self.largura * (self.tramos if self.tipo in MULTIPLOS else 1)

    @property
    def tg(self) -> float:
        return math.tan(math.radians(self.inclinacao))

    @property
    def altura_total(self) -> float:
        """Do terreno ao ponto mais alto."""
        if self.tipo == MURO:
            return self.afastamento + self.altura
        if self.tipo == ARCO:
            return self.altura + self.flecha
        if self.tipo == CALHA:                                       # as águas descem para o meio
            return self.altura + self.platibanda
        if self.tipo in (DUAS_AGUAS, MULTIPLO, ISOLADA_DUAS, ISOLADA_CALHA):
            return self.altura + self.largura / 2 * self.tg
        if self.tipo == SERRA_60:                                    # as duas águas do tramo se encontram: x·tg 60° = (a' − x)·tg θ
            t60 = math.tan(math.radians(60.0))
            return self.altura + self.largura * t60 * self.tg / (t60 + self.tg)
        return self.altura + self.largura * self.tg


@dataclass(frozen=True)
class Velocidade:
    z: float
    s1: float
    s2: float
    s3: float
    vk: float
    q: float
    classe: str


@dataclass(frozen=True)
class Zona:
    nome: str
    face: str
    caixa: tuple[float, float, float, float]       # x0, x1, y0, y1 em planta
    ce: float
    ce_fim: float | None = None                    # coeficiente que varia: `ce` em y0, este em y1

    @property
    def medio(self) -> float:
        return self.ce if self.ce_fim is None else (self.ce + self.ce_fim) / 2

    @property
    def area_planta(self) -> float:
        x0, x1, y0, y1 = self.caixa
        return (x1 - x0) * (y1 - y0)


@dataclass(frozen=True)
class Forca:
    nome: str
    valor: float                                   # kN; kN/m se `por_metro`
    conta: str
    por_metro: bool = False


@dataclass(frozen=True)
class Incidencia:
    nome: str
    angulo: float
    velocidade: Velocidade
    zonas: tuple[Zona, ...]
    cpis: tuple[float, ...]
    origem_cpi: str = ""
    forcas: tuple[Forca, ...] = ()

    def pressao(self, zona: Zona, cpi: float) -> float:
        return (zona.medio - cpi) * self.velocidade.q


@dataclass(frozen=True)
class Local:
    """Sucção local, só para telhas, terças e fixações."""
    nome: str
    faixa: str
    cpe: float
    cpi: float
    pressao: float


@dataclass(frozen=True)
class ResultadoVento:
    dados: DadosVento
    incidencias: tuple[Incidencia, ...]
    locais: tuple[Local, ...]
    vedacao: Velocidade
    avisos: tuple[str, ...]


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _c(v: float) -> str:
    return f"{v:+.2f}".replace(".", ",").replace("-", "−")


# --- velocidade e pressão dinâmica -----------------------------------------------------------------------------------
def classe_da_dimensao(maior: float) -> str:
    """5.3.2, pela maior dimensão da superfície frontal."""
    return "A" if maior <= 20.0 else "B" if maior <= 50.0 else "C"


def s1(d: DadosVento, z: float) -> float:
    if d.relevo == PLANO:
        return 1.0
    if d.relevo == VALE:
        return 0.9
    return vo.s1_no_ponto(z, d.encosta_graus, d.desnivel, d.distancia_topo, d.relevo == MORRO)


def velocidade(d: DadosVento, frontal: float, vedacao: bool = False) -> Velocidade:
    """A maior velocidade entre o terreno e o topo: o S1 do talude cai com a altura, e a pior cota pode não ser a de cima."""
    classe = "A" if vedacao else classe_da_dimensao(frontal) if d.classe == AUTOMATICA else d.classe
    s3 = d.s3 * (S3_VEDACAO if vedacao and d.reduz_vedacao else 1.0)
    alturas = [d.altura_total] + ([] if d.relevo in (PLANO, VALE) else [d.altura_total * i / FATIAS for i in range(FATIAS)])
    z = max(alturas, key=lambda z: s1(d, z) * fv.s2(z, d.categoria, classe))
    fator, s2 = s1(d, z), fv.s2(z, d.categoria, classe)
    vk = fv.vk(d.v0, fator, s2, s3)
    return Velocidade(z, fator, s2, s3, vk, fv.q(vk), classe)


# --- edificação fechada ----------------------------------------------------------------------------------------------
def _ao_longo(faixas, total: float, volta: bool):
    """Trechos (de, até, Ce) numa face de comprimento `total`, medidos do começo dela; `volta`: o vento vem da outra ponta."""
    x0 = 0.0
    for ate, ce in faixas:
        x1 = min(ate, total)
        if x1 > x0 + 1e-9:
            yield (total - x1, total - x0, ce) if volta else (x0, x1, ce)
        x0 = max(x0, x1)


def _paredes(d: DadosVento, angulo: int) -> list[Zona]:
    cx, cy = d.comprimento, d.largura_total
    a, b = max(cx, cy), min(cx, cy)
    com_x = angulo in (0, 180)
    ao_longo_de_a = com_x == (cx >= cy)
    volta = angulo in (180, 270)
    frente, fundo = vp.frontais(ao_longo_de_a, a, b, d.altura)
    na_face = {FRENTE: (0.0, 0.0, 0.0, cy), FUNDOS: (cx, cx, 0.0, cy), ESQUERDA: (0.0, cx, 0.0, 0.0), DIREITA: (0.0, cx, cy, cy)}
    barlavento = BARLAVENTO[angulo]
    zonas = [Zona(f"{barlavento} (barlavento)", barlavento, na_face[barlavento], frente),
             Zona(f"{OPOSTA[barlavento]} (sotavento)", OPOSTA[barlavento], na_face[OPOSTA[barlavento]], fundo)]
    for face in FACES:
        if face in (barlavento, OPOSTA[barlavento]):
            continue
        x0, x1, y0, y1 = na_face[face]
        for de, ate, ce in _ao_longo(vp.laterais(ao_longo_de_a, a, b, d.altura), cx if com_x else cy, volta):
            caixa = (de, ate, y0, y1) if com_x else (x0, x1, de, ate)
            zonas.append(Zona(f"{face}, de {_n(de, 1)} a {_n(ate, 1)} m", face, caixa, ce))
    return zonas


def divisas(d: DadosVento) -> list[float]:
    """As linhas de cumeeira e de calha, em y."""
    if d.tipo == ARCO:
        return [y for y, _z in vo.divisas_do_arco(d.largura, d.flecha)]
    if d.tipo in (DUAS_AGUAS, UMA_AGUA, CALHA, ISOLADA_DUAS, ISOLADA_CALHA):
        return [0.0, d.largura / 2, d.largura]                       # na de uma água, as metades alta e baixa da Tabela 8
    saida = [0.0]
    for k in range(d.tramos):
        if d.tipo == MULTIPLO:
            saida.append((k + 0.5) * d.largura)
        elif d.tipo == SERRA_60:
            saida.append(k * d.largura + (d.altura_total - d.altura) / math.tan(math.radians(60.0)))
        else:
            saida.append(k * d.largura)                              # a face vertical não tem largura em planta
        saida.append((k + 1) * d.largura)
    return saida


def nomes_do_telhado(d: DadosVento) -> list[str]:
    if d.tipo == ARCO:
        return [f"Arco, parte {k} de 6" for k in range(1, 7)]
    if d.tipo in (DUAS_AGUAS, CALHA):
        return ["Água esquerda", "Água direita"]
    if d.tipo == UMA_AGUA:
        return ["Metade alta", "Metade baixa"]
    aguas = vo.nomes_das_aguas(d.tramos)
    return [f"Tramo {i // 2 + 1}, {'face vertical' if d.tipo == SERRA_VERTICAL and i % 2 == 0 else 'água esquerda' if i % 2 == 0 else 'água direita'} "
            f"({n}*)" for i, n in enumerate(aguas)]


def _calha(d: DadosVento) -> tuple[float, ...]:
    return vo.calha_central(d.inclinacao, d.comprimento, d.largura, d.altura, d.platibanda)


def _telhado(d: DadosVento, angulo: int) -> list[Zona]:
    cx, cy = d.comprimento, d.largura_total
    linhas, nomes = divisas(d), nomes_do_telhado(d)
    if angulo in (90, 270):
        volta = angulo == 270
        if d.tipo in MULTIPLOS:
            ces = vo.multiplo_transversal(MULTIPLOS[d.tipo], d.inclinacao, d.tramos, volta)
        elif d.tipo == ARCO:
            ces = vc.arco_transversal(d.flecha / d.largura, d.altura / d.largura, d.altura / min(cx, cy))[::-1 if volta else 1]
        elif d.tipo == CALHA:
            ces = _calha(d)[:2][::-1 if volta else 1]
        else:
            forma, h_b = (vc.DUAS_AGUAS if d.tipo == DUAS_AGUAS else vc.UMA_AGUA), d.altura / min(cx, cy)
            ces = [vc.transversal(forma, d.inclinacao, h_b, barlavento=(i == 0) != volta, lado_alto=i == 0) for i in (0, 1)]
        return [Zona(n, TELHADO, (0.0, cx, y0, y1), ce) for n, y0, y1, ce in zip(nomes, linhas, linhas[1:], ces)]
    if d.tipo in MULTIPLOS:
        faixas = vo.multiplo_longitudinal(MULTIPLOS[d.tipo], d.inclinacao, d.altura)
    elif d.tipo == ARCO:
        faixas = vo.arco_longitudinal(d.largura, d.flecha, cx, d.altura)
    elif d.tipo == CALHA:
        faixas = tuple(zip((cx / 2, cx), _calha(d)[2:]))
    else:
        faixas = vc.longitudinal(vc.DUAS_AGUAS if d.tipo == DUAS_AGUAS else vc.UMA_AGUA, d.inclinacao, cx, cy, d.altura, d.altura / min(cx, cy))
    return [Zona(f"Telhado, de {_n(de, 1)} a {_n(ate, 1)} m", TELHADO, (de, ate, 0.0, cy), ce)
            for de, ate, ce in _ao_longo(faixas, cx, angulo == 180)]


def _medio_na_face(d: DadosVento, angulo: int, zonas, face: str) -> float:
    da_face = [z for z in zonas if z.face == (TELHADO if face == FACES_DA_SERRA else face)]
    if d.tipo in (SERRA_60, SERRA_VERTICAL) and angulo in (90, 270) and face in (TELHADO, FACES_DA_SERRA):
        da_face = da_face[0 if face == FACES_DA_SERRA else 1::2]                     # em cada tramo, a face da serra e a água
        return sum(z.ce for z in da_face) / len(da_face)                             # os tramos são iguais
    pesos = [z.area_planta if face in (TELHADO, FACES_DA_SERRA) else (z.caixa[1] - z.caixa[0]) + (z.caixa[3] - z.caixa[2]) for z in da_face]
    return sum(p * z.ce for p, z in zip(pesos, da_face)) / sum(pesos)


def pressao_interna(d: DadosVento, angulo: int, zonas) -> tuple[tuple[float, ...], str]:
    """Os cpi do caso de vento (6.3.2 e 6.3.3) e de onde vieram."""
    bar = BARLAVENTO[angulo]
    if d.aberturas == QUATRO:
        return (0.0, -0.3), "quatro faces igualmente permeáveis"
    if d.aberturas == ESTANQUE:
        return (0.0, -0.2), "edificação estanque"
    if d.aberturas in (OPOSTAS_LATERAIS, OPOSTAS_FRENTE):
        permeaveis = (ESQUERDA, DIREITA) if d.aberturas == OPOSTAS_LATERAIS else (FRENTE, FUNDOS)
        return ((0.2,), "vento em face permeável") if bar in permeaveis else ((-0.3,), "vento em face impermeável")
    if d.aberturas == AREAS:
        ci = vo.cpi_pelas_areas([(area, _medio_na_face(d, angulo, zonas, face)) for face, area in d.areas.items()
                                  if face != FACES_DA_SERRA or d.tipo in (SERRA_60, SERRA_VERTICAL)])
        return (ci,), "equilíbrio das vazões pelas áreas das aberturas"
    if d.aberturas == DIGITADO:
        return tuple(sorted({d.cpi_max, d.cpi_min}, reverse=True)), "valores digitados"
    face = d.face_dominante
    if face == bar:
        return (vo.cpi_dominante_a_barlavento(d.proporcao),), f"abertura dominante a barlavento, proporção {_n(d.proporcao)}"
    if face == OPOSTA[bar]:
        return (next(z.ce for z in zonas if z.face == face),), "abertura dominante a sotavento: Ce da face"
    total = d.comprimento if face in (ESQUERDA, DIREITA) else d.largura_total
    b = min(d.comprimento, d.largura_total)
    do_vento = total - d.posicao_abertura if angulo in (180, 270) else d.posicao_abertura
    if do_vento <= min(0.2 * b, d.altura):
        return (vo.cpi_dominante_em_alta_succao(d.proporcao),), "abertura dominante na zona de alta sucção"
    eixo = 0 if face in (ESQUERDA, DIREITA) else 2
    zona = next(z for z in zonas if z.face == face and z.caixa[eixo] - 1e-9 <= d.posicao_abertura <= z.caixa[eixo + 1] + 1e-9)
    return (zona.ce,), "abertura dominante em face paralela ao vento: Ce do local"


def area_do_oitao(d: DadosVento) -> float:
    if d.tipo == ARCO:
        return d.largura * d.altura + vo.area_do_arco(d.largura, d.flecha)
    if d.tipo == CALHA:                                             # a fachada da frente cobre as águas
        return d.largura * d.altura_total
    acima = d.altura_total - d.altura
    return d.largura_total * (d.altura + acima / 2)


def _forcas_fechada(d: DadosVento, angulo: int, v: Velocidade, zonas, cpis, avisos: list[str]) -> tuple[Forca, ...]:
    com_x = angulo in (0, 180)
    l1, l2 = (d.largura_total, d.comprimento) if com_x else (d.comprimento, d.largura_total)
    ca, fora = arrasto.ca_do_grafico(arrasto.graficos()["baixa"], d.altura_total / l1, l1 / l2)
    area = area_do_oitao(d) if com_x else d.comprimento * d.altura_total
    direcao = "ao longo da cumeeira" if com_x else "perpendicular à cumeeira"
    avisos += [f"Arrasto {direcao}: {x}".replace(".", ",") for x in fora]
    saida = [Forca("Arrasto", ca * v.q * area, f"Ca = {_n(ca)} × q × {_n(area, 1)} m²")]
    ct = 0.0
    if not com_x and d.tipo == SERRA_VERTICAL:
        ct = vo.atrito_serra_vertical(d.inclinacao, angulo == 270)
        saida.append(Forca("Atrito no telhado", ct * v.q * d.comprimento * d.largura_total, f"Ct = {_n(ct, 3)} × q × planta (Tabela 12)"))
    elif com_x or d.tipo not in MULTIPLOS:                          # nos múltiplos, a 90° o atrito já está nos Ce das águas
        ft = vo.atrito(d.ct, d.ct, l1, l2, d.altura)
        if ft > 0.0:
            saida.append(Forca("Atrito no telhado e nas paredes", ft * v.q, f"Ct = {_n(d.ct)} × q × {_n(ft / d.ct, 1)} m² (6.1.5)"))
    cima = -min(sum((z.ce - cpi) * z.area_planta for z in zonas if z.face == TELHADO) for cpi in cpis) * v.q
    saida.append(Forca("Arrancamento da cobertura", cima, f"positiva para cima, com cpi = {_c(max(cpis))}"))
    return tuple(saida)


def _fechada(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    avisos: list[str] = []
    if d.tipo in (MULTIPLO, SERRA_60) and d.altura > d.largura + 1e-9:
        raise ForaDaTabela("altura maior que o tramo; as Tabelas 10 e 11 pedem h até a'")
    if d.tipo == ARCO:
        if not vc.ENSAIADO[0] - 1e-9 <= d.comprimento / d.largura <= vc.ENSAIADO[1] + 1e-9:
            avisos.append("Comprimento fora de 0,5 a 3 vãos: além dos modelos ensaiados das Tabelas 15 a 17.")
        if vo.abatido(d.largura, d.flecha):
            avisos.append("Flecha menor que 1/10 do vão, sem linha na norma: usa o pior entre o arco de 1/10 e o telhado plano.")
    if d.tipo == CALHA and (d.altura < 0.5 * d.largura - 1e-9 or d.comprimento > 2.0 * d.largura + 1e-9):
        avisos.append("A Tabela 9 só tem h/b = 0,5 e a/b de 1 a 2; fora disso, o telhado usa o valor mais próximo dela.")
    if d.tipo in (DUAS_AGUAS, UMA_AGUA) and d.comprimento < d.largura:
        avisos.append("A cumeeira está na menor dimensão da planta; os coeficientes da norma são para a cumeeira na maior.")
    if d.aberturas == DOMINANTE and d.posicao_abertura > (
            d.comprimento if d.face_dominante in (ESQUERDA, DIREITA) else d.largura_total):
        raise ValueError("a abertura dominante está fora da face")
    if d.aberturas == DOMINANTE and d.proporcao < 1.0:
        avisos.append("Proporção menor que 1: a abertura não é dominante para a norma (6.3.1). A barlavento, o cpi usado é o de proporção 1.")
    casos = []
    for angulo in (0, 90, 180, 270):
        frontal = max(d.largura_total if angulo in (0, 180) else d.comprimento, d.altura_total)
        v = velocidade(d, frontal)
        zonas = _paredes(d, angulo) + _telhado(d, angulo)
        cpis, origem = pressao_interna(d, angulo, zonas)
        casos.append(Incidencia(f"Vento a {angulo}°", angulo, v, tuple(zonas), cpis, origem,
                                _forcas_fechada(d, angulo, v, zonas, cpis, avisos)))
    q = velocidade(d, 0.0, vedacao=True).q
    cpi = max(c for i in casos for c in i.cpis)
    a, b = max(d.comprimento, d.largura_total), min(d.comprimento, d.largura_total)
    cpe, faixa = vp.cpe_medio(a, b, d.altura)
    locais = [("Paredes, junto às arestas", f"{_n(faixa)} m", cpe)]
    if d.tipo in MULTIPLOS:
        y, y1 = min(d.altura, 0.1 * d.comprimento), min(d.altura, 0.1 * d.comprimento, 0.25 * d.largura)
        locais += [("Telhado, bordas das pontas do conjunto", f"{_n(y1)} m", vo.CPE_MEDIO_BORDA),
                   ("Telhado, frente e fundos no primeiro e no último tramo", f"{_n(y)} m", vo.CPE_MEDIO_BORDA)]
        if d.tramos > 2:
            locais.append(("Telhado, frente e fundos nos tramos do meio", f"{_n(y)} m", vo.CPE_MEDIO_INTERNO))
        onde = f"{_n(0.1 * d.largura)} m " + ("da água, a partir da face vertical" if d.tipo == SERRA_VERTICAL else "de cada lado")
        locais += [("Telhado, cumeeiras até h de cada ponta", onde, vo.CPE_MEDIO_BORDA), ("Telhado, cumeeiras no meio", onde, vo.CPE_MEDIO_INTERNO)]
    elif d.tipo == ARCO:
        locais.append(("Telhado, pontas junto aos oitões", f"{_n(vc.LARGURA_DA_PONTA * d.largura)} m", vc.PONTA_DO_ARCO))
        if vo.abatido(d.largura, d.flecha):
            locais.append(("Telhado, bordas, como telhado plano", f"{_n(min(d.altura, 0.15 * b))} m", vc.cpe_medio(vc.DUAS_AGUAS, 0.0, d.altura / b)))
    elif d.tipo == CALHA:
        canto, beiral, frente = vo.bordas_da_calha(d.platibanda, d.altura)
        faixa = f"{_n(0.15 * d.largura)} m"
        locais += [("Telhado, cantos", f"{faixa} × {faixa}", canto), ("Telhado, beirais ao longo da calha", faixa, beiral),
                   ("Telhado, frente e fundos", faixa, frente)]
    else:
        forma = vc.DUAS_AGUAS if d.tipo == DUAS_AGUAS else vc.UMA_AGUA
        faixa = f"{_n(min(d.altura, 0.15 * b))} m"
        x = b if forma == vc.UMA_AGUA else vc.faixa_de_barlavento(d.comprimento, d.largura, d.altura)
        lados = ((" do lado alto", True), (" do lado baixo", False)) if forma == vc.UMA_AGUA else (("", False),)
        for lado, alto in lados:
            oitao, beiral, meio, cumeeira = vc.cpes_locais(forma, d.inclinacao, d.altura / b, alto)
            if d.comprimento < 0.95 * d.largura:                     # cumeeira na menor dimensão: sem o alívio dos beirais (D-3983)
                beiral = meio = oitao
            if lado != " do lado baixo":
                locais.append(("Telhado, junto aos oitões", faixa, oitao))
            locais += [(f"Telhado, beirais{lado} até {_n(x, 1)} m do oitão", faixa, beiral), (f"Telhado, beirais{lado} no meio", faixa, meio)]
            if cumeeira is not None:
                locais.append(("Telhado, junto à cumeeira", faixa + " de cada lado", cumeeira))
    # fora das bordas vale o Ce, com a velocidade da classe A; a borda nunca fica abaixo dele
    saida, resto = [], []
    for parte, faces in (("Paredes", FACES), ("Telhado", (TELHADO,))):
        pares = [(z.ce, c) for i in casos for z in i.zonas if z.face in faces for c in i.cpis]
        pior = min(pares, key=lambda p: p[0] - p[1])
        for nome, onde, cpe in locais:
            if nome.startswith(parte):
                ce, ci = min((cpe, cpi), pior, key=lambda p: p[0] - p[1])
                saida.append(Local(nome, onde, ce, ci, (ce - ci) * q))
        for sentido, (ce, ci) in (("sucção", pior), ("pressão", max(pares, key=lambda p: p[0] - p[1]))):
            if (ce < ci) == (sentido == "sucção"):
                resto.append(Local(f"{parte}, fora das bordas, {sentido}", "", ce, ci, (ce - ci) * q))
    return casos, saida + resto, avisos


# --- coberturas isoladas e muros -------------------------------------------------------------------------------------
def _isolada(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    avisos = []
    if d.altura < 0.5 * d.largura - 1e-9:
        raise ForaDaTabela(f"altura livre de {_n(d.altura)} m, menor que a metade da profundidade ({_n(d.largura / 2)} m); a norma manda calcular "
                           "como edificação fechada, com cpi de +0,8 ou −0,3 (7.2.1)")
    casos = []
    v = velocidade(d, max(d.comprimento, d.altura_total))
    cosseno = math.cos(math.radians(d.inclinacao))
    for angulo in (90, 270):
        volta = angulo == 270
        if d.tipo == ISOLADA_UMA:
            carregamentos = vo.isolada_uma_agua(d.tg, do_lado_alto=not volta)
        else:
            carregamentos = vo.isolada_duas_aguas(d.tg, d.tipo == ISOLADA_CALHA)
        for k, (bar, sot) in enumerate(carregamentos, 1):
            esq, dir_ = (sot, bar) if volta else (bar, sot)
            if d.tipo == ISOLADA_UMA:
                zonas = (Zona("Cobertura, da borda alta à baixa", TELHADO, (0.0, d.comprimento, 0.0, d.largura), esq, dir_),)
            else:
                m = d.largura / 2
                zonas = (Zona("Água esquerda", TELHADO, (0.0, d.comprimento, 0.0, m), esq),
                         Zona("Água direita", TELHADO, (0.0, d.comprimento, m, d.largura), dir_))
            vertical = sum(z.medio * z.area_planta for z in zonas) * v.q
            # a força age na normal da água: por metro de planta, a parte horizontal é a vertical vezes tg θ, para o lado que a água desce
            lado = {ISOLADA_UMA: (-1.0,), ISOLADA_DUAS: (1.0, -1.0), ISOLADA_CALHA: (-1.0, 1.0)}[d.tipo]
            horizontal = sum(s * z.medio * z.area_planta for s, z in zip(lado, zonas)) * v.q * d.tg
            casos.append(Incidencia(f"Vento a {angulo}°, carregamento {k}", angulo, v, zonas, (0.0,), "coeficientes das duas faces juntas", (
                Forca("Resultante vertical", vertical, "positiva para baixo"),
                Forca("Resultante horizontal", horizontal, "positiva para a direita do corte"),
                Forca("Força na cobertura", sum(z.medio * z.area_planta for z in zonas) * v.q / cosseno, "soma na normal das águas"))))
    lateral = velocidade(d, max(d.largura, d.altura_total))
    area = d.comprimento * d.largura
    casos.append(Incidencia("Vento a 0°, atrito", 0, lateral, (), (0.0,), "vento paralelo à geratriz", (
        Forca("Atrito na cobertura", vo.ATRITO_ISOLADA * lateral.q * area, f"{_n(vo.ATRITO_ISOLADA)} × q × {_n(area, 1)} m² (7.2.2)"),)))
    q = velocidade(d, 0.0, vedacao=True).q
    locais = [Local(f"Telhas e fixações, {s}", "toda a cobertura", x, 0.0, x * q)
              for s, x in (("para baixo", vo.CP_VEDACAO_ISOLADA), ("para cima", -vo.CP_VEDACAO_ISOLADA))]
    return casos, locais, avisos


def muro_do(d: DadosVento) -> tuple[tuple[float, float, float], ...]:
    return vo.muro(d.comprimento, d.altura, d.afastamento, d.placas_nas_pontas)


def _muro(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    v = velocidade(d, max(d.comprimento, d.altura_total))
    area = d.comprimento * d.altura
    casos = []
    for angulo, cf, e in muro_do(d):
        f = cf * v.q * area
        casos.append(Incidencia(f"Vento a {_n(angulo, 0)}° com o muro", angulo, v, (Zona("Face do muro", FRENTE, (0.0, d.comprimento, 0.0, 0.0), cf),),
                                (0.0,), "coeficiente de força das duas faces", (
            Forca("Força no muro", f, f"Cf = {_n(cf)} × q × {_n(area, 1)} m², a {_n(e)} m da borda de barlavento"),
            Forca("Força por metro de muro", f / d.comprimento, "à meia altura do muro", por_metro=True))))
    return casos, [], []


def validar(d: DadosVento) -> None:
    if d.tipo not in TIPOS:
        raise ValueError(f"tipo desconhecido: {d.tipo!r}")
    if min(d.comprimento, d.largura, d.altura, d.v0, d.entre_porticos) <= 0.0:
        raise ValueError("as dimensões e a velocidade precisam ser maiores que zero")
    if not 0.0 <= d.inclinacao < 80.0:
        raise ValueError("a inclinação vai de 0° a 80°")
    if d.tipo == ARCO and not 0.0 < d.flecha <= d.largura / 2:
        raise ValueError("a flecha do arco vai de zero à metade do vão")
    if d.tipo == CALHA and d.altura <= d.largura / 2 * d.tg:
        raise ValueError("com esta inclinação a calha chega ao chão")
    if d.proporcao < 0.0 or min(d.areas.values()) < 0.0:
        raise ValueError("as áreas de abertura não podem ser negativas")


def calcular(d: DadosVento) -> ResultadoVento:
    validar(d)
    casos, locais, avisos = (_muro if d.tipo == MURO else _isolada if d.tipo in ISOLADAS else _fechada)(d)
    return ResultadoVento(d, tuple(casos), tuple(locais), velocidade(d, 0.0, vedacao=True), tuple(dict.fromkeys(avisos)))
