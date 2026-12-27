"""Calculadora de vento em edificações, isolada do modelo (VN.1, D-4010; pedido do Eng. Rodrigo de 26/12/2026: ferramenta como o Notus, só no
edifício metálico). Sem Qt; kN, m, graus.

Planta: x ao longo da cumeeira, da parede da frente (x = 0) à dos fundos; y no sentido do vão, da lateral esquerda (y = 0) à direita. Vento a 0° anda
com x, a 90° com y. Pressão positiva empurra a superfície para dentro (na cobertura isolada, para baixo): p = (Ce − cpi)·q, NBR 6123:2023, 4.3."""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field, fields, replace

from estructo.aco import parafuso_telha as pt
from estructo.cargas import arrasto
from estructo.cargas import forcas_vento as fv
from estructo.cargas import vento_cobertura as vc
from estructo.cargas import vento_normas_estrangeiras as vne
from estructo.cargas import vento_outras_formas as vo
from estructo.cargas import vento_paredes as vp
from estructo.cargas import vento_redondas as vr
from estructo.cargas import vento_reticulados as vt
from estructo.cargas.vento_cobertura import ForaDaTabela

DUAS_AGUAS, UMA_AGUA = "duas_aguas", "uma_agua"
MULTIPLO, SERRA_60, SERRA_VERTICAL = "multiplo", "serra_60", "serra_vertical"
ISOLADA_UMA, ISOLADA_DUAS, ISOLADA_CALHA = "isolada_uma", "isolada_duas", "isolada_calha"
MURO, ARCO, CALHA, MARQUISE = "muro", "arco", "calha", "marquise"
CILINDRO, CUPULA, CORPO = "cilindro", "cupula", "corpo"
BARRA, RETICULADO, TORRE = "barra", "reticulado", "torre"
TIPOS = {DUAS_AGUAS: "Galpão de duas águas", UMA_AGUA: "Galpão de uma água", ARCO: "Galpão com telhado em arco",
         CALHA: "Duas águas com calha central", MULTIPLO: "Telhado múltiplo simétrico",
         SERRA_60: "Telhado em serra, face a 60°", SERRA_VERTICAL: "Telhado em serra, face vertical (shed)",
         ISOLADA_UMA: "Cobertura isolada de uma água", ISOLADA_DUAS: "Cobertura isolada de duas águas",
         ISOLADA_CALHA: "Cobertura isolada com calha central", MARQUISE: "Marquise junto ao edifício", MURO: "Muro ou placa",
         CILINDRO: "Cilindro: reservatório, silo, tanque ou chaminé", CUPULA: "Cúpula sobre o terreno",
         CORPO: "Corpo de seção constante (Tabela 14)", BARRA: "Barra, fio ou cabo",
         RETICULADO: "Treliça ou reticulado plano", TORRE: "Torre reticulada"}
MULTIPLOS = {MULTIPLO: vo.SIMETRICO, SERRA_60: vo.SERRA_60, SERRA_VERTICAL: vo.SERRA_VERTICAL}
ISOLADAS = (ISOLADA_UMA, ISOLADA_DUAS, ISOLADA_CALHA, MARQUISE)
COM_PLATIBANDA = (DUAS_AGUAS, UMA_AGUA, CALHA)
FECHADAS = (DUAS_AGUAS, UMA_AGUA, ARCO, CALHA, *MULTIPLOS)
REDONDAS = (CILINDRO, CUPULA)
ABERTAS = (BARRA, RETICULADO, TORRE)                                      # só forças, sem pressão em superfície

FRENTE, FUNDOS, ESQUERDA, DIREITA, TELHADO = "Frente", "Fundos", "Lateral esquerda", "Lateral direita", "Telhado"
TELHAS = {f"{p.nome}, {v.nome}": (p, v) for p in pt.pr.PRODUTOS.values() if p.linha in (pt.pr.TELHA, pt.pr.TERMICA) for v in p.variantes}
DA_TELHA = ("telha", "parafusos", "entre_longarinas", "vaos_telha", "balanco_telha", "mesa_apoio", "fu_apoio", "tracao_parafuso", "ensaio_telha", "gama_vento")
FACES = (FRENTE, FUNDOS, ESQUERDA, DIREITA)
FACES_DA_SERRA = "Faces do telhado em serra"                               # as verticais ou a 60°, onde ficam os caixilhos
BARLAVENTO = {0: FRENTE, 180: FUNDOS, 90: ESQUERDA, 270: DIREITA}
OPOSTA = {FRENTE: FUNDOS, FUNDOS: FRENTE, ESQUERDA: DIREITA, DIREITA: ESQUERDA}

PLANO, TALUDE, MORRO, VALE = "plano", "talude", "morro", "vale"
S3_GRUPOS = {1: 1.11, 2: 1.06, 3: 1.00, 4: 0.95, 5: 0.83}                  # Tabela 4
PM_NORMA, VIDA_NORMA = 0.63, 50.0                                         # as que dão S3 = 1 no Anexo B
NORMAS_DO_TIPO = {MARQUISE: (vne.NBR, vne.ASCE, vne.ASNZS), ISOLADA_DUAS: (vne.NBR, vne.EUROCODE)}      # VN.8; os outros tipos só têm a NBR
DO_EUROCODE = "do Eurocode"                                                 # Velocidade.classe quando a pressão é a de pico da EN
CPI_OBSTRUCAO = {"a sotavento": 0.8, "a barlavento": -0.3}                 # 7.2.1
S3_VEDACAO = 0.92                                                          # Tabela 4, nota
QUATRO, OPOSTAS_LATERAIS, OPOSTAS_FRENTE, ESTANQUE, DOMINANTE, AREAS, DIGITADO = (
    "quatro", "opostas_laterais", "opostas_frente", "estanque", "dominante", "areas", "digitado")
ABERTURAS_REDONDAS = (QUATRO, ESTANQUE, DIGITADO)                         # as que não dependem de uma face plana
AUTOMATICA = "auto"
TOPO_ABERTO, TOPO_CONICO, TOPO_CUPULA = "aberto", "conico", "cupula"
COBERTURAS = {TOPO_CONICO: "Plana ou cônica", TOPO_CUPULA: "Em cúpula", TOPO_ABERTO: "Aberto no topo"}
UM_LIVRE, DOIS_LIVRES, CONFINADO = "um", "dois", "nenhum"
EXTREMOS = {DOIS_LIVRES: "O vento passa pelos dois extremos", UM_LIVRE: "Um extremo encostado em parede", CONFINADO: "Os dois extremos encostados"}
PAREDE = "Parede do cilindro"
ESBELTEZ_DE_VORTICES = 6.0                                                 # 10.2
AVISO_DE_VORTICES = "Esbeltez de 6 ou mais: a norma pede verificar o desprendimento de vórtices (NBR 6123:2023, 10.2), que não está aqui."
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
    platibanda: float = 0.0          # acima do beiral, em COM_PLATIBANDA
    tramos: int = 3
    entre_porticos: float = 5.0
    entre_tercas: float = 2.0        # medido na água
    obstrucao: bool = False          # parede, estoque ou veículo sob a cobertura isolada ou junto dela
    aba: float = 0.0                 # altura da aba plana nas quatro bordas da cobertura isolada
    altura_edificio: float = 12.0    # o que segura a marquise
    queda_para_o_edificio: bool = False
    norma: str = vne.NBR             # uma de NORMAS_DO_TIPO; no tipo que não a tem, vale a NBR 6123
    afastamento: float = 0.0         # do muro ao solo
    placas_nas_pontas: bool = False
    # cilindro e corpo de seção constante: `largura` é o diâmetro ou ℓ1, `altura` a do corpo, `flecha` a da cobertura e `comprimento` o do deitado
    eixo_horizontal: bool = False
    extremos: str = DOIS_LIVRES      # do deitado
    cobertura: str = TOPO_CONICO     # do cilindro em pé
    superficie: str = vr.LISA
    secao: str = "octogono"
    trechos: int = 1                 # de altura, cada um com o seu q
    # barra, reticulado e torre: `altura` é a do reticulado ou da torre, `largura` a da base da torre, `comprimento` o da barra ou do reticulado
    perfil: str = vt.CIRCULAR        # da barra
    barra: float = 0.1               # c ou d da barra; o diâmetro das barras circulares do reticulado e da torre
    angulo_corda: float = 90.0       # do vento com a corda do fio ou cabo
    barras: str = vt.PLANAS
    parte_circular: float = 0.5      # da área frontal, com barras dos dois tipos
    indice: float = 0.2              # de área exposta, ϕ = Ae ÷ área do contorno; na torre, o da base
    indice_topo: float = 0.2
    planos: int = 1                  # reticulados paralelos
    entre_planos: float = 2.0
    secao_torre: str = vt.QUADRADA
    largura_topo: float = 2.0
    # vento
    v0: float = 40.0
    relevo: str = PLANO
    encosta_graus: float = 10.0
    desnivel: float = 20.0
    distancia_topo: float = 0.0      # do topo do talude: negativa na encosta
    categoria: str = "II"
    classe: str = AUTOMATICA
    s3: float = 1.0                  # do grupo da edificação
    s3_por_vida: bool = False        # Anexo B, nunca abaixo do S3 do grupo
    vida_util: float = VIDA_NORMA    # anos
    probabilidade: float = PM_NORMA  # de o vento passar da velocidade básica na vida útil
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
    # telha e parafusos (VN.9, D-4093): vale para a aba «Telhas e fixações»
    telha: str = "Trapezoidal 40/980, 0,50 mm"      # uma de TELHAS, ou "" para não calcular
    parafusos: int = pt.pr.POR_TELHA                # por telha em cada apoio
    entre_longarinas: float = 1.8
    vaos_telha: int = 2                             # seguidos, por telha
    balanco_telha: float = 0.0                      # depois da terça do beiral
    mesa_apoio: float = 0.00265                     # espessura, m
    fu_apoio: float = 400.0                         # MPa
    tracao_parafuso: float = 0.0                    # kN, nominal, do catálogo
    ensaio_telha: float = 0.0                       # kN, nominal, só da termoacústica
    gama_vento: float = 1.4

    @property
    def norma_usada(self) -> str:
        return self.norma if self.norma in NORMAS_DO_TIPO.get(self.tipo, ()) else vne.NBR

    @property
    def largura_total(self) -> float:
        return self.largura * (self.tramos if self.tipo in MULTIPLOS else 1)

    @property
    def tg(self) -> float:
        return math.tan(math.radians(self.inclinacao))

    @property
    def altura_h(self) -> float:
        """h da norma, que vai até o topo da platibanda (seção 4). O da calha central é o da figura da Tabela 9, até o beiral."""
        return self.altura + (self.platibanda if self.tipo in (DUAS_AGUAS, UMA_AGUA) else 0.0)

    @property
    def altura_do_telhado(self) -> float:
        """Do terreno ao ponto mais alto do telhado, sem a platibanda."""
        return replace(self, platibanda=0.0).altura_total

    def platibanda_exposta(self, face: str) -> float:
        """Quanto a platibanda passa do telhado junto da fachada; no lado alto da uma água ela pode nem aparecer."""
        if self.tipo == UMA_AGUA and face == ESQUERDA:
            return max(0.0, self.altura_h - self.altura_do_telhado)
        return self.platibanda

    @property
    def fator_s3(self) -> float:
        return max(self.s3, s3_da_vida(self.vida_util, self.probabilidade)) if self.s3_por_vida else self.s3

    @property
    def deitado(self) -> bool:
        return self.tipo in (CILINDRO, CORPO) and self.eixo_horizontal

    @property
    def altura_da_cobertura(self) -> float:
        return self.flecha if self.tipo == CILINDRO and not self.eixo_horizontal and self.cobertura != TOPO_ABERTO else 0.0

    @property
    def altura_total(self) -> float:
        """Do terreno ao ponto mais alto."""
        if self.tipo == CUPULA:
            return self.flecha
        if self.deitado:
            return self.afastamento + self.largura
        if self.tipo in (CILINDRO, CORPO):
            return self.afastamento + self.altura + self.altura_da_cobertura
        if self.tipo == BARRA:
            return self.afastamento + (self.barra if self.eixo_horizontal else self.comprimento)
        if self.tipo in (MURO, RETICULADO, TORRE):
            return self.afastamento + self.altura
        if self.tipo == ARCO:
            return self.altura + self.flecha
        if self.tipo == CALHA:                                       # as águas descem para o meio
            return self.altura + self.platibanda
        if self.tipo in (DUAS_AGUAS, UMA_AGUA):                      # a platibanda pode esconder o telhado
            return max(self.altura_h, self.altura + self.largura * self.tg / (2 if self.tipo == DUAS_AGUAS else 1))
        if self.tipo in (MULTIPLO, ISOLADA_DUAS, ISOLADA_CALHA):
            return self.altura + self.largura / 2 * self.tg
        if self.tipo == SERRA_60:                                    # as duas águas do tramo se encontram: x·tg 60° = (a' − x)·tg θ
            t60 = math.tan(math.radians(60.0))
            return self.altura + self.largura * t60 * self.tg / (t60 + self.tg)
        return self.altura + self.largura * self.tg


def s3_da_vida(anos: float, probabilidade: float) -> float:
    """NBR 6123:2023, Anexo B."""
    return 0.54 * (-math.log(1.0 - probabilidade) / anos) ** -0.157


def para_texto(d: DadosVento) -> str:
    """O arquivo da calculadora (.vento.json)."""
    return json.dumps({"formato": "estructo-vento", "versao": 1, "dados": asdict(d)}, ensure_ascii=False, indent=1)


def _lido(nome: str, valor, padrao):
    """O valor do arquivo, no tipo do campo; número precisa ser finito."""
    if isinstance(padrao, float) and isinstance(valor, int) and not isinstance(valor, bool):
        valor = float(valor)
    if type(valor) is not type(padrao) or isinstance(valor, float) and not math.isfinite(valor):
        raise ValueError(f"valor inválido em {nome}")
    return valor


def de_texto(texto: str) -> DadosVento:
    """Campo que falta no arquivo fica com o padrão, para abrir os gravados por versões anteriores."""
    try:
        lido = json.loads(texto)
        if lido["formato"] != "estructo-vento":
            raise KeyError("formato")
        padrao, dados = DadosVento(), lido["dados"]
        d = replace(padrao, **{c.name: _lido(c.name, dados[c.name], getattr(padrao, c.name)) for c in fields(DadosVento) if c.name in dados})
        d = replace(d, areas={face: _lido(face, d.areas.get(face, area), area) for face, area in padrao.areas.items()})
        validar(d)
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError, RecursionError) as erro:
        raise ValueError(f"o arquivo não é da calculadora de vento ou está estragado ({erro})") from erro
    return d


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
    ce_terca: float | None = None                  # o da terça, quando a norma o separa do da estrutura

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
    momento: bool = False                          # kN·m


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


def velocidade(d: DadosVento, frontal: float, vedacao: bool = False, trecho: tuple[float, float] | None = None) -> Velocidade:
    """A maior velocidade entre o terreno e o topo, ou no trecho de altura: o S1 do talude cai com a altura, e a pior cota pode não ser a de cima."""
    base, topo = trecho or (0.0, d.altura_total)
    classe = "A" if vedacao else classe_da_dimensao(frontal) if d.classe == AUTOMATICA else d.classe
    s3 = d.fator_s3 * (S3_VEDACAO if vedacao and d.reduz_vedacao else 1.0)
    alturas = [topo] + ([] if d.relevo in (PLANO, VALE) else [base + (topo - base) * i / FATIAS for i in range(FATIAS)])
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
    frente, fundo = vp.frontais(ao_longo_de_a, a, b, d.altura_h)
    na_face = {FRENTE: (0.0, 0.0, 0.0, cy), FUNDOS: (cx, cx, 0.0, cy), ESQUERDA: (0.0, cx, 0.0, 0.0), DIREITA: (0.0, cx, cy, cy)}
    barlavento = BARLAVENTO[angulo]
    zonas = [Zona(f"{barlavento} (barlavento)", barlavento, na_face[barlavento], frente),
             Zona(f"{OPOSTA[barlavento]} (sotavento)", OPOSTA[barlavento], na_face[OPOSTA[barlavento]], fundo)]
    for face in FACES:
        if face in (barlavento, OPOSTA[barlavento]):
            continue
        x0, x1, y0, y1 = na_face[face]
        for de, ate, ce in _ao_longo(vp.laterais(ao_longo_de_a, a, b, d.altura_h), cx if com_x else cy, volta):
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
            saida.append(k * d.largura + (d.altura_total - d.altura_h) / math.tan(math.radians(60.0)))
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
            forma, h_b = (vc.DUAS_AGUAS if d.tipo == DUAS_AGUAS else vc.UMA_AGUA), d.altura_h / min(cx, cy)
            ces = [vc.transversal(forma, d.inclinacao, h_b, barlavento=(i == 0) != volta, lado_alto=i == 0) for i in (0, 1)]
        return [Zona(n, TELHADO, (0.0, cx, y0, y1), ce) for n, y0, y1, ce in zip(nomes, linhas, linhas[1:], ces)]
    if d.tipo in MULTIPLOS:
        faixas = vo.multiplo_longitudinal(MULTIPLOS[d.tipo], d.inclinacao, d.altura)
    elif d.tipo == ARCO:
        faixas = vo.arco_longitudinal(d.largura, d.flecha, cx, d.altura)
    elif d.tipo == CALHA:
        faixas = tuple(zip((cx / 2, cx), _calha(d)[2:]))
    else:
        faixas = vc.longitudinal(vc.DUAS_AGUAS if d.tipo == DUAS_AGUAS else vc.UMA_AGUA, d.inclinacao, cx, cy, d.altura_h, d.altura_h / min(cx, cy))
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
    if do_vento <= min(0.2 * b, d.altura_h):
        return (vo.cpi_dominante_em_alta_succao(d.proporcao),), "abertura dominante na zona de alta sucção"
    eixo = 0 if face in (ESQUERDA, DIREITA) else 2
    zona = next(z for z in zonas if z.face == face and z.caixa[eixo] - 1e-9 <= d.posicao_abertura <= z.caixa[eixo + 1] + 1e-9)
    return (zona.ce,), "abertura dominante em face paralela ao vento: Ce do local"


def area_do_oitao(d: DadosVento) -> float:
    if d.tipo == ARCO:
        return d.largura * d.altura + vo.area_do_arco(d.largura, d.flecha)
    if d.tipo == CALHA:                                             # a fachada da frente cobre as águas
        return d.largura * d.altura_total
    acima = d.altura_total - d.altura_h
    if d.tipo in (DUAS_AGUAS, UMA_AGUA):                            # a parede com a platibanda e a ponta da empena que passa dela
        return d.largura * (d.altura_h + (acima ** 2 / (2 * (d.altura_total - d.altura)) if acima > 0.0 else 0.0))
    return d.largura_total * (d.altura + acima / 2)


def platibandas(angulo: int, zonas) -> tuple[float, float]:
    """Coeficiente das duas faces da platibanda de barlavento e da de sotavento, que a norma não dá (D-4014). A de barlavento: a pressão da parede por
    fora e, por dentro, a maior sucção do telhado. A de sotavento: por dentro, a pressão de uma parede a barlavento, e por fora a sucção da parede."""
    bar = next(z.ce for z in zonas if z.face == BARLAVENTO[angulo])
    sot = next(z.ce for z in zonas if z.face == OPOSTA[BARLAVENTO[angulo]])
    telhado = min(z.ce for z in zonas if z.face == TELHADO)
    return bar - min(telhado, 0.0), bar - min(sot, 0.0)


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
        ft = vo.atrito(d.ct, d.ct, l1, l2, d.altura_h)
        if ft > 0.0:
            saida.append(Forca("Atrito no telhado e nas paredes", ft * v.q, f"Ct = {_n(d.ct)} × q × {_n(ft / d.ct, 1)} m² (6.1.5)"))
    saida.append(_arrancamento(zonas, cpis, v))
    if d.tipo in COM_PLATIBANDA and d.platibanda > 0.0:
        faces = (BARLAVENTO[angulo], OPOSTA[BARLAVENTO[angulo]])
        for lado, face, c in zip(("barlavento", "sotavento"), faces, platibandas(angulo, zonas)):
            exposta = d.platibanda_exposta(face)
            if exposta > 0.0:
                saida.append(Forca(f"Platibanda de {lado}", c * v.q * exposta, f"{_n(c)} × q × {_n(exposta)} m, nas duas faces (D-4014)", por_metro=True))
    return tuple(saida)


def _a_45(d: DadosVento, casos: list[Incidencia]) -> list[Incidencia]:
    """Uma água com o vento a 45° (Tabela 8): só o telhado tem coeficiente. Vale o maior q e os cpi das duas direções vizinhas (D-4012)."""
    nomes, linhas = nomes_do_telhado(d), divisas(d)
    h_b = d.altura_h / min(d.comprimento, d.largura)
    por_angulo = {i.angulo: i for i in casos}
    saida = []
    for angulo, vizinhos, do_alto in ((45, (0, 90), True), (135, (180, 90), True), (225, (180, 270), False), (315, (0, 270), False)):
        perto = [por_angulo[a] for a in vizinhos]
        v = max((i.velocidade for i in perto), key=lambda v: v.q)
        cpis = tuple(sorted({c for i in perto for c in i.cpis}, reverse=True))
        zonas = tuple(Zona(n, TELHADO, (0.0, d.comprimento, y0, y1), vc.a_45(d.inclinacao, h_b, do_alto, k == 0))
                      for k, (n, y0, y1) in enumerate(zip(nomes, linhas, linhas[1:])))
        saida.append(Incidencia(f"Vento a {angulo}°, pelo lado {'alto' if do_alto else 'baixo'}", angulo, v, zonas, cpis,
                                "os das duas direções vizinhas", (_arrancamento(zonas, cpis, v),)))
    return saida


def _arrancamento(zonas, cpis, v: Velocidade) -> Forca:
    cima = -min(sum((z.ce - cpi) * z.area_planta for z in zonas if z.face == TELHADO) for cpi in cpis) * v.q
    return Forca("Arrancamento da cobertura", cima, f"positiva para cima, com cpi = {_c(max(cpis))}")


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
    if d.tipo == UMA_AGUA:
        casos += _a_45(d, casos)
    q = velocidade(d, 0.0, vedacao=True).q
    cpi = max(c for i in casos for c in i.cpis)
    a, b = max(d.comprimento, d.largura_total), min(d.comprimento, d.largura_total)
    cpe, faixa = vp.cpe_medio(a, b, d.altura_h)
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
        faixa = f"{_n(min(d.altura_h, 0.15 * b))} m"
        x = b if forma == vc.UMA_AGUA else vc.faixa_de_barlavento(d.comprimento, d.largura, d.altura_h)
        lados = ((" do lado alto", True), (" do lado baixo", False)) if forma == vc.UMA_AGUA else (("", False),)
        for lado, alto in lados:
            oitao, beiral, meio, cumeeira = vc.cpes_locais(forma, d.inclinacao, d.altura_h / b, alto)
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
    if d.tipo in COM_PLATIBANDA and d.platibanda > 0.0:
        # por dentro, a sucção local da borda do telhado, que é maior que a média dele
        borda = min(cpe for nome, _onde, cpe in locais if nome.startswith("Telhado"))
        c = max(max(x, z.ce - borda) for i in casos if i.angulo in BARLAVENTO for x in platibandas(i.angulo, i.zonas)
                for z in i.zonas if z.face == BARLAVENTO[i.angulo])
        saida.append(Local("Platibanda, as duas faces", "toda a altura", c, 0.0, c * q))
    return casos, saida + resto, avisos


# --- coberturas isoladas e muros -------------------------------------------------------------------------------------
COMO_FECHADA = {ISOLADA_UMA: UMA_AGUA, MARQUISE: UMA_AGUA, ISOLADA_DUAS: DUAS_AGUAS, ISOLADA_CALHA: CALHA}


def _como_fechada(d: DadosVento) -> DadosVento:
    """A edificação fechada de mesma cobertura (7.2.1)."""
    fechada = replace(d, tipo=COMO_FECHADA[d.tipo], platibanda=0.0, altura=d.altura_total if d.tipo == ISOLADA_CALHA else d.altura)
    if fechada.tipo == UMA_AGUA:                                     # a Tabela 8 vai até h/b < 2; os valores dela não mudam com a altura
        fechada = replace(fechada, altura=min(d.altura, 1.99 * min(d.comprimento, d.largura)))
    return fechada


def _obstruidas(d: DadosVento) -> list[tuple[str, int, tuple[Zona, ...]]]:
    """7.2.1: a cobertura com obstrução leva os coeficientes da edificação fechada, com cpi de +0,8 ou −0,3. A marquise tem o edifício de um lado só."""
    if d.tipo == ISOLADA_CALHA and d.altura_total > 0.5 * min(d.comprimento, d.largura) + 1e-9:
        raise ForaDaTabela("com obstrução, a cobertura de calha central vai pela Tabela 9, que só tem altura até a metade da profundidade")
    fechada = _como_fechada(d)
    do_edificio = 270 if d.queda_para_o_edificio else 90             # o vento que chega à marquise por cima do edifício
    saida = []
    for angulo in (90, 270) if d.tipo == MARQUISE else (0, 90, 180, 270):
        for onde, cpi in CPI_OBSTRUCAO.items():
            if d.tipo != MARQUISE or (onde == "a barlavento") == (angulo == do_edificio):
                zonas = tuple(replace(z, ce=z.ce - cpi) for z in _telhado(fechada, angulo))
                saida.append((f"Vento a {angulo}°, {'edifício' if d.tipo == MARQUISE else 'obstrução'} {onde}", angulo, zonas))
    return saida


def _atrito(d: DadosVento, v: Velocidade, abas) -> Incidencia:
    area = d.comprimento * d.largura
    return Incidencia("Vento a 0°, atrito", 0, v, (), (0.0,), "vento paralelo à geratriz", (
        Forca("Atrito na cobertura", vo.ATRITO_ISOLADA * v.q * area, f"{_n(vo.ATRITO_ISOLADA)} × q × {_n(area, 1)} m² (7.2.2)"),
        *abas(v.q, d.largura, d.comprimento)))


def _marquise_estrangeira(d: DadosVento, alta: DadosVento, vedacao: Velocidade):
    """Marquise pela ASCE 7-16 ou pela AS/NZS 1170.2 (D-4094 e D-4095), com o vento de encontro a ela e a pressão no topo do edifício."""
    meia = (d.altura + d.altura_total) / 2
    razao = min(meia / d.altura_edificio, 1.0)
    v = velocidade(replace(alta, classe="A"), 0.0)                   # as duas partem da rajada de 3 s
    nome = vne.NORMAS[d.norma]
    if d.norma == vne.ASCE:
        if d.altura_edificio > vne.ALTURA_ASCE:
            raise ForaDaTabela(f"pela {nome}, a marquise vai até edifícios de {_n(vne.ALTURA_ASCE, 1)} m de altura")
        apoio = min(d.entre_porticos, d.comprimento)
        area = apoio * d.largura
        estrutura, tercas, telhas = vne.asce(razao, area), vne.asce(razao, apoio * min(d.entre_tercas, d.largura)), vne.asce(razao, 0.0)
        nota = (f"{nome}: altura da marquise ÷ do edifício de {_n(razao)}. A estrutura leva os coeficientes da área de um apoio, {_n(area, 1)} m²; a terça, os da área dela; as telhas e fixações, os de "
                f"até {_n(vne.AREAS_ASCE[0], 1)} m².")
    else:
        estrutura = vne.asnzs(razao, meia / d.largura)
        telhas = tercas = tuple(vne.KL_BORDA * c for c in estrutura)
        nota = (f"{nome}: altura da marquise ÷ do edifício de {_n(razao)} e ÷ o balanço de {_n(meia / d.largura)}. As terças, telhas e fixações levam "
                f"{_n(vne.KL_BORDA, 1)} vezes o coeficiente, o fator das bordas.")
    angulo = 90 if d.queda_para_o_edificio else 270                 # de encontro à borda livre
    casos = [(f"Para {s}", angulo, (Zona("Cobertura", TELHADO, (0.0, d.comprimento, 0.0, d.largura), c, ce_terca=t),), v)
             for s, c, t in zip(("baixo", "cima"), estrutura, tercas)]
    locais = [Local(f"Telhas e fixações, {s}", "toda a cobertura", c, 0.0, c * vedacao.q) for s, c in zip(("para baixo", "para cima"), telhas)]
    notas = [nota] if d.inclinacao <= vne.INCLINACAO_PLANA else [
        nota, f"Os coeficientes são de marquise quase plana: com mais de {_n(vne.INCLINACAO_PLANA, 0)}° de inclinação, confira na {nome}."]
    return casos, locais, [*notas, f"O vento é o da NBR 6123:2023, no topo do edifício, com rajada de 3 s; só os coeficientes são da {nome}."]


def _eurocode(d: DadosVento, alta: DadosVento, _vedacao: Velocidade):
    """Cobertura isolada de duas águas pelo EN 1991-1-4, 7.3 (D-4096): as duas águas ou uma só, com o maior ou o menor Cf."""
    cf, zonas = vne.eurocode(d.inclinacao, d.obstrucao)
    alturas = [alta.altura_total] + ([] if d.relevo in (PLANO, VALE) else [alta.altura_total * i / FATIAS for i in range(FATIAS)])      # como em `velocidade`
    z = max(alturas, key=lambda z: vne.pico_do_eurocode(d.v0, s1(d, z), 1.0, z, d.categoria))

    def do_pico(s3: float) -> Velocidade:
        fator = s1(d, z)
        q = vne.pico_do_eurocode(d.v0, fator, s3, z, d.categoria)
        vk = math.sqrt(1000.0 * q / fv.RHO_MEIO)                     # a velocidade da NBR que dá a mesma pressão
        return Velocidade(z, fator, vk / (d.v0 * fator * s3), s3, vk, q, DO_EUROCODE)
    v, m = do_pico(d.fator_s3), d.largura / 2
    casos = []
    for quais, esq, dir_ in (("nas duas águas", 1, 1), ("só na água esquerda", 1, 0), ("só na água direita", 0, 1)):
        for s, c, t in zip(("baixo", "cima"), cf, zonas["A"]):
            casos.append((f"Para {s} {quais}", 90, (Zona("Água esquerda", TELHADO, (0.0, d.comprimento, 0.0, m), esq * c + 0.0, ce_terca=esq * t + 0.0),
                                                         Zona("Água direita", TELHADO, (0.0, d.comprimento, m, d.largura), dir_ * c + 0.0, ce_terca=dir_ * t + 0.0)), v))
    das_telhas = do_pico(d.fator_s3 * (S3_VEDACAO if d.reduz_vedacao else 1.0))
    locais = [Local(f"Telhas e fixações na zona {nome}, {s}", vne.ZONAS_EN[nome], c, 0.0, c * das_telhas.q)
              for nome, par in zonas.items() for s, c in zip(("para baixo", "para cima"), par)]
    return casos, locais, [
        f"Eurocode, EN 1991-1-4: pressão de pico da velocidade média de 10 min, 0,69 · V0, a {_n(z)} m do terreno.",
        f"Zonas das telhas: B, {_n(d.comprimento / 10)} m em cada ponta; C, {_n(d.largura / 10)} m em cada beiral; D, {_n(d.largura / 10)} m para cada lado da cumeeira; A, o resto. A carga por terça é a da zona A; nas faixas, use a pressão da aba «Telhas e fixações»."]


def _isolada(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    avisos, casos = [], []
    marquise, baixa = d.tipo == MARQUISE, d.altura < 0.5 * d.largura - 1e-9
    if baixa and d.norma_usada == vne.NBR and not (d.obstrucao or marquise):
        raise ForaDaTabela(f"altura livre de {_n(d.altura)} m, menor que a metade da profundidade ({_n(d.largura / 2)} m); marque a obstrução sob a "
                           "cobertura, para calcular como edificação fechada, com cpi de +0,8 ou −0,3 (7.2.1)")
    if baixa and d.norma_usada == vne.NBR:
        avisos.append("Altura livre menor que a metade da profundidade: só valem os casos com obstrução (7.2.1).")
    # a aba e o edifício que segura a marquise sobem a cota do vento
    alta = replace(d, tipo=MURO, afastamento=0.0, altura=max(d.altura_total + d.aba, d.altura_edificio if marquise else 0.0))
    if marquise and d.norma_usada == vne.NBR:
        avisos.append("A pressão do vento é a do topo do edifício, a favor da segurança: a norma não trata da marquise (D-4012).")
    no_vao = velocidade(alta, max(d.comprimento, d.altura_total))
    cosseno = math.cos(math.radians(d.inclinacao))

    def abas(q: float, frente: float, lado: float) -> tuple[Forca, ...]:
        if d.aba <= 0.0:
            return ()
        area, lateral = frente * d.aba, 2 * lado * d.aba
        a, b = vo.ABA_PERPENDICULAR
        return (Forca("Aba de barlavento", a * q * area, f"{_n(a, 1)} × q × {_n(area, 1)} m² (7.2.5)"),
                Forca("Aba de sotavento", b * q * area, f"{_n(b, 1)} × q × {_n(area, 1)} m² (7.2.5)"),
                Forca("Atrito nas abas paralelas ao vento", vo.ATRITO_ABA * q * lateral, f"{_n(vo.ATRITO_ABA)} × q × {_n(lateral, 1)} m² (7.2.5)"))

    lateral = velocidade(alta, max(d.largura, d.altura_total))

    def juntar(nome: str, angulo: int, zonas: tuple[Zona, ...], v: Velocidade | None = None) -> None:
        ao_longo = angulo in (0, 180)
        v = v or (lateral if ao_longo else no_vao)
        vertical = sum(z.medio * z.area_planta for z in zonas) * v.q
        # a força age na normal da água: por metro de planta, a parte horizontal é a vertical vezes tg θ, para o lado que a água desce
        lados = {ISOLADA_DUAS: (1.0, -1.0), ISOLADA_CALHA: (-1.0, 1.0)}.get(d.tipo, (-1.0, -1.0))
        meio = d.largura / 2
        horizontal = 0.0
        for z in zonas:
            _x0, _x1, y0, y1 = z.caixa
            na_esquerda = max(0.0, min(y1, meio) - y0) / (y1 - y0)
            horizontal += (lados[0] * na_esquerda + lados[1] * (1.0 - na_esquerda)) * z.medio * z.area_planta * v.q * d.tg
        casos.append(Incidencia(nome, angulo, v, zonas, (0.0,), "coeficientes das duas faces juntas", (
            Forca("Resultante vertical", vertical, "positiva para baixo"),
            Forca("Resultante horizontal", horizontal, "positiva para a direita do corte"),
            Forca("Força na cobertura", vertical / cosseno, "soma na normal das águas"),
            *abas(v.q, *((d.largura, d.comprimento) if ao_longo else (d.comprimento, d.largura))))))

    vedacao = velocidade(alta, 0.0, vedacao=True)
    if d.norma_usada != vne.NBR:
        outra = _eurocode if d.norma_usada == vne.EUROCODE else _marquise_estrangeira
        dela, da_telha, notas = outra(d, alta, vedacao)
        for caso in dela:
            juntar(*caso)
        return casos + [_atrito(d, velocidade(replace(alta, classe=AUTOMATICA), d.largura), abas)], da_telha, avisos + notas
    if not baixa:
        for angulo in (90, 270):
            volta = angulo == 270
            carregamentos = (vo.isolada_uma_agua(d.tg, do_lado_alto=not volta) if d.tipo in (ISOLADA_UMA, MARQUISE) else
                             vo.isolada_duas_aguas(d.tg, d.tipo == ISOLADA_CALHA))
            for k, (bar, sot) in enumerate(carregamentos, 1):
                esq, dir_ = (sot, bar) if volta else (bar, sot)
                if d.tipo in (ISOLADA_UMA, MARQUISE):
                    zonas = (Zona("Cobertura, da borda alta à baixa", TELHADO, (0.0, d.comprimento, 0.0, d.largura), esq, dir_),)
                else:
                    m = d.largura / 2
                    zonas = (Zona("Água esquerda", TELHADO, (0.0, d.comprimento, 0.0, m), esq),
                             Zona("Água direita", TELHADO, (0.0, d.comprimento, m, d.largura), dir_))
                juntar(f"Vento a {angulo}°, carregamento {k}", angulo, zonas)
    if d.obstrucao or marquise:
        for caso in _obstruidas(d):
            juntar(*caso)
    casos.append(_atrito(d, lateral, abas))
    locais = [Local(f"Telhas e fixações, {s}", "toda a cobertura", x, 0.0, x * vedacao.q)
              for s, x in (("para baixo", vo.CP_VEDACAO_ISOLADA), ("para cima", -vo.CP_VEDACAO_ISOLADA))]
    if d.obstrucao or marquise:                                      # a sucção das bordas da edificação fechada, com o cpi da obstrução (7.2.1)
        fechada = replace(_como_fechada(d), aberturas=DIGITADO, cpi_max=max(CPI_OBSTRUCAO.values()), cpi_min=min(CPI_OBSTRUCAO.values()), reduz_vedacao=False)
        pior = min((l for l in _fechada(fechada)[1] if l.nome.startswith("Telhado")), key=lambda l: l.cpe - l.cpi)
        locais.append(Local("Telhas e fixações, com obstrução, para cima", "bordas da cobertura", pior.cpe, pior.cpi, (pior.cpe - pior.cpi) * vedacao.q))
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


# --- cilindros, cúpulas e corpos de seção constante ------------------------------------------------------------------
def razao_do_corpo(d: DadosVento) -> tuple[float, str]:
    """h/d ou h/ℓ1 de 6.2.1 e 6.2.2, e o que a explica."""
    comprimento, onde = (d.comprimento, "comprimento") if d.deitado else (d.altura, "altura")
    solto = d.afastamento >= d.largura - 1e-9
    if d.deitado and not solto:
        raise ForaDaTabela(f"a distância livre até o terreno ({_n(d.afastamento)} m) precisa ser de ao menos {_n(d.largura)} m, a dimensão que recebe o vento")
    if d.deitado and d.extremos == CONFINADO:
        return math.inf, "extremos encostados: relação infinita"
    if d.extremos == DOIS_LIVRES if d.deitado else solto:
        return comprimento / 2 / d.largura, f"vento pelos dois extremos: metade do {onde}" if d.deitado else "vento pelos dois extremos: metade da altura"
    return comprimento / d.largura, ""


def _cpis_redondos(d: DadosVento) -> tuple[tuple[float, ...], str]:
    if d.aberturas not in ABERTURAS_REDONDAS:
        raise ValueError("escolha as aberturas por permeabilidade uniforme, estanque ou cpi digitado; as outras são de paredes planas")
    cpis, origem = pressao_interna(d, 0, ())
    return cpis, "permeabilidade igual em todo o contorno" if d.aberturas == QUATRO else origem


def _da_cobertura(d: DadosVento, cpes, nome: str) -> list[Zona]:
    """Cinco pontos ao longo do vento; entre eles, linear."""
    onde = ("na borda de barlavento", "entre a borda e o topo, a barlavento", "no topo", "entre o topo e a borda, a sotavento", "na borda de sotavento")
    return [Zona(f"{nome}, {o}", TELHADO, (s, s, 0.0, 0.0), vr.no_arco(cpes, s)) for o, s in zip(onde, (-1.0, -0.5, 0.0, 0.5, 1.0))]


def _locais_redondos(d: DadosVento, casos: list[Incidencia]) -> list[Local]:
    q = velocidade(d, 0.0, vedacao=True).q
    saida = []
    for parte, faces in (("Parede", (PAREDE,)), ("Cúpula" if d.tipo == CUPULA else "Cobertura", (TELHADO,))):
        pares = [(z, c) for i in casos for z in i.zonas if z.face in faces for c in i.cpis]
        for sentido, achar, sinal in (("maior sucção", min, -1.0), ("maior pressão", max, 1.0)) if pares else ():
            z, c = achar(pares, key=lambda p: p[0].ce - p[1])
            if (z.ce - c) * sinal > 0.0:
                saida.append(Local(f"{parte}, {sentido}", z.nome.split(", ", 1)[1], z.ce, c, (z.ce - c) * q))
    return saida


def _arrasto_em_trechos(d: DadosVento, linhas, razao: float, frontal: float, da_cobertura=(0.0, 0.0, 0.0)) -> list[Forca]:
    """Força por trecho de altura, total e momento no nível do terreno; no deitado, a força e a por metro. `da_cobertura`: `vr.resultantes`."""
    base = d.afastamento
    alto = d.largura if d.deitado else d.altura
    n = 1 if d.deitado else d.trechos
    saida, total, momento = [], 0.0, 0.0

    def somar(nome: str, z0: float, z1: float, area: float, braco: float) -> float:
        nonlocal total, momento
        v = velocidade(d, frontal, trecho=(z0, z1))
        ca, vel = vr.pior_arrasto(linhas, razao, d.largura, v.vk)
        f = ca * fv.q(vel) * area
        fraco = "" if vel >= v.vk - 1e-9 else f", com vento de {_n(vel, 1)} m/s, mais desfavorável que Vk (6.2.2)"
        saida.append(Forca(nome, f, f"Ca = {_n(ca)} × q × {_n(area, 1)} m²{fraco}; Re = {_n(vr.reynolds(vel, d.largura) / 1e5, 1)}·10⁵"))
        total, momento = total + f, momento + f * braco
        return f
    for k in range(n):
        z0, z1 = base + alto * k / n, base + alto * (k + 1) / n
        area = d.comprimento * d.largura if d.deitado else (z1 - z0) * d.largura
        somar("Arrasto" if n == 1 else f"Arrasto, de {_n(z0)} a {_n(z1)} m", z0, z1, area, (z0 + z1) / 2)
    f = d.altura_da_cobertura
    if f > 0.0:
        area = vr.frente_da_cobertura(d.largura, f, d.cobertura == TOPO_CONICO)
        somar("Arrasto na cobertura", base + alto, base + alto + f, area, base + alto + f / 2)
        v = velocidade(d, frontal, trecho=(base + alto, base + alto + f))
        planta, pressoes = math.pi * d.largura ** 2 / 4, da_cobertura[1]
        if pressoes * v.q * planta > saida[-1].valor:                  # na cobertura alta, as pressões somam mais que o Ca do cilindro
            maior = pressoes * v.q * planta
            total, momento = total + maior - saida[-1].valor, momento + (maior - saida[-1].valor) * (base + alto + f / 2)
            saida[-1] = Forca("Arrasto na cobertura", maior, f"{_n(pressoes)} × q × {_n(planta, 1)} m² da planta; soma das pressões, maior que com o Ca")
    if len(saida) > 1:
        saida.append(Forca("Arrasto total", total, "soma dos trechos"))
    if d.deitado:
        saida.append(Forca("Arrasto por metro de eixo", total / d.comprimento, "", por_metro=True))
    else:
        succao = max(da_cobertura[2], 0.0) * velocidade(d, frontal).q * math.pi * d.largura ** 3 / 4
        if succao > 0.0:
            saida.append(Forca("Momento da sucção na cobertura", succao, "a sucção é maior a barlavento; em torno do centro", momento=True))
        saida.append(Forca("Momento no nível do terreno", momento + succao, "cada força no meio da altura do seu trecho" +
                           (", mais o da sucção na cobertura" if succao > 0.0 else ""), momento=True))
    return saida


def _avisos_do_corpo(d: DadosVento) -> list[str]:
    avisos = []
    if 0.0 < d.afastamento < d.largura - 1e-9:
        avisos.append("Vão livre embaixo menor que a dimensão da seção: a relação altura ÷ seção fica com a altura inteira, a favor da segurança.")
    if not d.deitado and d.afastamento > 0.0:
        avisos.append("O vento na torre ou nos pés e a pressão no fundo do corpo elevado não estão incluídos.")
    alto = d.comprimento if d.deitado else d.altura_total               # em pé, com a cobertura e a torre
    maior, menor = max(alto, d.largura), min(alto, d.largura)
    if maior / menor >= ESBELTEZ_DE_VORTICES - 1e-9:
        avisos.append(AVISO_DE_VORTICES)
    return avisos


def _cilindro(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    razao, nota = razao_do_corpo(d)
    avisos = _avisos_do_corpo(d)
    aberto = not d.deitado and d.cobertura == TOPO_ABERTO
    frontal = max(d.largura, d.comprimento if d.deitado else d.altura + d.altura_da_cobertura)
    v = velocidade(d, frontal)
    if aberto:
        # com o vão livre, a norma não diz se h é a altura inteira ou a metade: valem os dois
        cpis = tuple(sorted({vr.cpi_do_topo_aberto(r) for r in (razao, d.altura / d.largura)}))
        origem = "cilindro de topo aberto, sem aberturas na parede (6.3.2.3)"
        if razao <= 8.0:
            avisos.append("A Tabela 14 vale para topo aberto só com altura acima de 8 diâmetros; o arrasto usa o Ca do corpo fechado.")
    else:
        cpis, origem = _cpis_redondos(d)
    zonas: list[Zona] = []
    if vr.reynolds(v.vk, d.largura) > vr.RE_DAS_PRESSOES:
        for b, cpe in vr.cpe_do_cilindro(razao, d.superficie == vr.LISA).items():
            zonas.append(Zona(f"Parede, β = {b}°", PAREDE, (b, b, 0.0, 0.0), cpe))
        if razao > 10.0 + 1e-9:
            avisos.append("A Tabela 13 vai até a relação 10 entre comprimento e diâmetro; acima disso, a parede usa os valores de 10.")
    else:
        avisos.append("Reynolds até 420 000: a Tabela 13 não vale, e saem só as forças, sem as pressões na parede.")
    cobertura = (0.0, 0.0, 0.0)
    if not d.deitado and not aberto:
        f_d, conica = d.flecha / d.largura, d.cobertura == TOPO_CONICO
        h_d = (d.afastamento + d.altura) / d.largura                   # na Figura 10, h vai do terreno à borda
        cpes = vr.cupula_no_cilindro(f_d, h_d)
        zonas += _da_cobertura(d, cpes, "Cobertura")
        if conica:
            avisos.append("A norma não tem cobertura plana ou cônica sobre cilindro; vale a cúpula de mesma flecha da Tabela 22 (D-4090).")
        if f_d < min(vr.TABELA_22) - 1e-9 and not conica:
            avisos.append("Flecha menor que 1/20 do diâmetro: usa a linha de 1/20 da Tabela 22.")
        if not 0.25 - 1e-9 <= h_d <= 1.0 + 1e-9:
            avisos.append("A Tabela 22 vai de 1/4 a 1 na altura da borda ÷ diâmetro; fora disso, a cobertura usa o valor mais próximo.")
        cobertura = vr.resultantes(cpes, d.largura, d.flecha, conica)
    forcas = _arrasto_em_trechos(d, vr.CILINDRO[d.superficie], razao, frontal, cobertura)
    if not d.deitado and not aberto:
        forcas.append(_para_cima(d, cobertura[0], cpis, v, "soma das pressões da cobertura"))
    casos = [Incidencia("Vento perpendicular ao eixo" if d.deitado else "Vento em qualquer direção", 0, v, tuple(zonas), cpis,
                        origem + (f"; {nota}" if nota else ""), tuple(forcas))]
    return casos, _locais_redondos(d, casos), avisos


def _para_cima(d: DadosVento, externa: float, cpis, v: Velocidade, conta: str) -> Forca:
    area = math.pi * d.largura ** 2 / 4
    return Forca("Arrancamento da cobertura", (externa + max(cpis)) * v.q * area,
                 f"({_c(externa)} externa, {_c(max(cpis))} do cpi) × q × {_n(area, 1)} m²; positiva para cima; {conta}")


def _cupula(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    cpes, cs = vr.cupula_no_terreno(d.flecha / d.largura)
    cpis, origem = _cpis_redondos(d)
    v = velocidade(d, max(d.largura, d.flecha))
    _cima, vento, _momento = vr.resultantes(cpes, d.largura, d.flecha)
    area = math.pi * d.largura ** 2 / 4
    forcas = (_para_cima(d, cs, cpis, v, "Cs da Tabela 21"),
              Forca("Força horizontal", vento * v.q * area, f"{_n(vento)} × q × {_n(area, 1)} m²; soma das pressões, que a norma não dá pronta (D-4090)"))
    casos = [Incidencia("Vento em qualquer direção", 0, v, tuple(_da_cobertura(d, cpes, "Cúpula")), cpis, origem, forcas)]
    return casos, _locais_redondos(d, casos), ["A norma pede estudo especial para cúpulas de grandes dimensões (6.2.4)."]


def _corpo(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    razao, nota = razao_do_corpo(d)
    comprimento = d.comprimento if d.deitado else d.altura
    v = velocidade(d, max(d.largura, comprimento))
    linhas = vr.SECOES[d.secao].linhas
    ca, vel = vr.pior_arrasto(linhas, razao, d.largura, v.vk)
    zona = Zona("Frente do corpo", FRENTE, (0.0, comprimento, 0.0, 0.0), ca * fv.q(vel) / v.q)
    return [Incidencia("Vento na frente da seção", 0, v, (zona,), (0.0,), nota,
                       tuple(_arrasto_em_trechos(d, linhas, razao, max(d.largura, comprimento))))], [], _avisos_do_corpo(d)


# --- barras, reticulados e torres ------------------------------------------------------------------------------------
def _re(re: float) -> str:
    expoente = math.floor(math.log10(re))
    return f"Re = {_n(re / 10 ** expoente, 1)}·10{'⁰¹²³⁴⁵⁶⁷⁸⁹'[expoente]}" if 0 <= expoente <= 9 else f"Re = {re:.1e}"


def _do_vento(vel: float, v: Velocidade, re: float | None) -> str:
    fraco = "" if vel >= v.vk - 1e-9 else f"; vento de {_n(vel, 1)} m/s, mais desfavorável que Vk"
    return f"{fraco}; {_re(re)}" if re is not None else fraco


def _momento_da_base(f: float, braco: float) -> Forca:
    return Forca("Momento no nível do terreno", f * braco, f"força a {_n(braco)} m do terreno", momento=True)


def _barra(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    c, comp = d.barra, d.comprimento
    v = velocidade(d, comp)
    avisos = []
    if d.perfil in vt.FIOS:
        if comp / c <= vt.ESBELTEZ_DO_FIO:
            raise ForaDaTabela("a Tabela 29 vale para fios e cabos com mais de 60 diâmetros de comprimento; use a barra circular")
        quebras = tuple(re for re, _ca in vt.FIOS[d.perfil][1:])
        ca, vel = vt.pior_velocidade(lambda re: vt.ca_do_fio(d.perfil, re), c, v.vk, quebras)
        f = ca * fv.q(vel) * comp * c * math.sin(math.radians(d.angulo_corda)) ** 2
        giro = "" if d.angulo_corda >= 90.0 else f" × sen² {_n(d.angulo_corda, 0)}°"
        forcas = [Forca("Força perpendicular à corda", f, f"Ca = {_n(ca)} × q × ℓ·d{giro}{_do_vento(vel, v, vr.reynolds(vel, c))}"),
                  Forca("Força por metro", f / comp, "", por_metro=True)]
        avisos.append(AVISO_DE_VORTICES)
        return [Incidencia("Vento no fio ou cabo", 0, v, (), (0.0,), "", tuple(forcas))], [], avisos
    vezes = {DOIS_LIVRES: 1.0, UM_LIVRE: 2.0, CONFINADO: math.inf}[d.extremos]                    # 8.1.3

    def fechar(forcas: list[Forca], f: float) -> tuple[Forca, ...]:
        forcas.append(Forca("Força por metro", f / comp, "", por_metro=True))
        if not d.eixo_horizontal:
            forcas.append(_momento_da_base(f, d.afastamento + comp / 2))
        return tuple(forcas)
    casos = []
    if d.perfil == vt.CIRCULAR:
        ca, k, vel = vt.barra_circular(v.vk, c, vezes * comp / c)
        f = ca * k * fv.q(vel) * comp * c
        conta = f"Ca = {_n(ca)} × K = {_n(k)} × q × ℓ·d{_do_vento(vel, v, vr.reynolds(vel, c))}"
        casos.append(Incidencia("Vento perpendicular à barra", 0, v, (), (0.0,), "", fechar([Forca("Arrasto", f, conta)], f)))
        menor = 1.0
    else:
        menor = min(vt.largura_projetada(d.perfil, alfa) for alfa in vt.PERFIS[d.perfil].coeficientes)
        if d.perfil == "l_desigual":
            avisos.append("A norma dá a cantoneira de abas desiguais só com o vento de 0° a 180°; do outro lado não há valor.")
        for alfa, (cx, cy) in vt.PERFIS[d.perfil].coeficientes.items():
            k = vt.fator_k(vt.FACES_PLANAS, vezes * comp / (vt.largura_projetada(d.perfil, alfa) * c))
            base = k * v.q * comp * c
            f = math.hypot(cx, cy) * base
            dois = " nos dois sentidos" if (d.perfil, alfa) in vt.DOIS_SENTIDOS else ""
            casos.append(Incidencia(f"Vento a {alfa}° com a seção", alfa, v, (), (0.0,), "", fechar([
                Forca("Força Fx", cx * base, f"Cx = {_c(cx) if cx else 0} × K = {_n(k)} × q × ℓ·c"),
                Forca("Força Fy", cy * base, f"Cy = {_c(cy) if cy else 0} × K = {_n(k)} × q × ℓ·c{dois}"),
                Forca("Resultante", f, "")], f)))
    if comp / (menor * c) >= ESBELTEZ_DE_VORTICES - 1e-9:
        avisos.append(AVISO_DE_VORTICES)
    return casos, [], avisos


def _com_circulares(d: DadosVento) -> float:
    return {vt.PLANAS: 0.0, vt.CIRCULARES: 1.0, vt.MISTAS: d.parte_circular}[d.barras]


def _ca_das_barras(d: DadosVento, ca, vk: float) -> tuple[float, float, float | None]:
    """(Ca, V, Re) de um reticulado ou torre; `ca(re)`, com re None nas barras de faces planas."""
    circular = _com_circulares(d)
    if circular <= 0.0:
        return ca(None), vk, None
    valor, vel = vt.pior_velocidade(lambda re: vt.misturado(ca, circular, re), d.barra, vk)
    return valor, vel, vr.reynolds(vel, d.barra)


def _avisos_das_barras(d: DadosVento, v: Velocidade) -> list[str]:
    avisos = []
    if _com_circulares(d) > 0.0 and vr.reynolds(v.vk, d.barra) > 2e6:
        avisos.append("Reynolds acima de 2·10⁶, onde as figuras da norma acabam: usa o valor do fim delas.")
    return avisos


def _reticulado(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    v = velocidade(d, max(d.comprimento, d.altura))
    ca, vel, re = _ca_das_barras(d, lambda re: vt.ca_reticulado(d.indice, re), v.vk)
    area = d.indice * d.comprimento * d.altura
    f = total = ca * fv.q(vel) * area
    primeiro = f"Ca = {_n(ca)} × q × Ae = {_n(area)} m²{_do_vento(vel, v, re)}"
    if d.planos == 1:
        forcas = [Forca("Arrasto", f, primeiro)]
    else:
        h_b = min(d.altura, d.comprimento)
        eta = vt.protecao(d.indice, d.entre_planos / h_b)
        total = f * (1 + (d.planos - 1) * eta)
        forcas = [Forca("Arrasto no plano de barlavento", f, primeiro),
                  Forca("Arrasto em cada plano protegido", eta * f, f"η = {_n(eta)}, com e/h = {_n(d.entre_planos / h_b)} (8.4)"),
                  Forca("Arrasto total", total, f"1 + {d.planos - 1} × η = {_n(1 + (d.planos - 1) * eta)} vezes o do primeiro plano")]
    forcas += [Forca("Arrasto por metro de comprimento", total / d.comprimento, "", por_metro=True), _momento_da_base(total, d.afastamento + d.altura / 2)]
    return [Incidencia("Vento perpendicular ao plano", 0, v, (), (0.0,), "", tuple(forcas))], [], _avisos_das_barras(d, v)


FACES_DA_TORRE = ("I", "II", "III", "IV")


def trechos_da_torre(d: DadosVento) -> list[tuple[float, float, float, float, float, float]]:
    """(z0, z1, largura embaixo, largura em cima, ϕ embaixo, ϕ em cima) de cada trecho."""
    def entre(a: float, b: float, t: float) -> float:
        return a + (b - a) * t
    n = d.trechos
    return [(d.afastamento + d.altura * k / n, d.afastamento + d.altura * (k + 1) / n, entre(d.largura, d.largura_topo, k / n),
             entre(d.largura, d.largura_topo, (k + 1) / n), entre(d.indice, d.indice_topo, k / n), entre(d.indice, d.indice_topo, (k + 1) / n)) for k in range(n)]


def _torre(d: DadosVento) -> tuple[list[Incidencia], list[Local], list[str]]:
    v = velocidade(d, max(d.altura, d.largura))
    casos = []
    for vento in vt.VENTOS[d.secao_torre]:
        diagonal = d.secao_torre == vt.QUADRADA and vento.faces is not None
        forcas, total, momento = [], 0.0, 0.0
        faces = [[0.0, 0.0] for _ in range(3 if d.secao_torre == vt.TRIANGULAR else 4)]
        for z0, z1, b0, b1, fi0, fi1 in trechos_da_torre(d):
            vz, fi = velocidade(d, max(d.altura, d.largura), trecho=(z0, z1)), (fi0 + fi1) / 2
            # embaixo, no meio e em cima, com os pesos de Simpson: exato para a área e o centro dela, que variam com a largura vezes o ϕ
            pontos = [(peso * f_i * b * (z1 - z0) / 6, f_i, z) for peso, f_i, b, z in ((1, fi0, b0, z0), (4, fi, (b0 + b1) / 2, (z0 + z1) / 2), (1, fi1, b1, z1))]
            area = sum(a for a, _f, _z in pontos)

            def no_trecho(re, pontos=pontos, area=area) -> float:
                return sum(a * vt.ca_torre(d.secao_torre, f_i, re, diagonal) for a, f_i, _z in pontos) / area
            ca, vel, re = _ca_das_barras(d, no_trecho, vz.vk)
            f = ca * fv.q(vel) * area
            circular = _com_circulares(d)
            braco = sum(a * z * vt.misturado(lambda x, f_i=f_i: vt.ca_torre(d.secao_torre, f_i, x, diagonal), circular, re or 0.0) for a, f_i, z in pontos) / (ca * area)
            forcas.append(Forca("Arrasto" if d.trechos == 1 else f"Arrasto, de {_n(z0)} a {_n(z1)} m", f,
                                f"Ca = {_n(ca)} × q × Ae = {_n(area)} m²; vento de {_n(vel, 1)} m/s{', mais desfavorável que Vk' if vel < vz.vk - 1e-9 else ''}"
                                + (f"; {_re(re)}" if re is not None else "")))
            total, momento = total + f, momento + f * braco
            for soma, (n, t) in zip(faces, vt.faces_da_torre(vento, fi)):
                soma[0], soma[1] = soma[0] + n * f, soma[1] + t * f
        if d.trechos > 1:
            forcas.append(Forca("Arrasto total", total, "soma dos trechos"))
        forcas.append(Forca("Momento no nível do terreno", momento, "cada força no centro da área do seu trecho", momento=True))
        for nome, (n, t) in zip(FACES_DA_TORRE, faces):
            forcas += [Forca(f"Face {nome}, {onde}", x, f"{_n(x / total)} do arrasto total (Tabela 30)")
                       for onde, x in (("perpendicular a ela", n), ("no plano dela", t)) if x > 0.0]
        casos.append(Incidencia(vento.nome, vento.direcao, v, (), (0.0,), "", tuple(forcas)))
    avisos = [*_avisos_das_barras(d, v), "Antenas, plataformas, escadas e cabos presos à torre não estão incluídos.",
              *([AVISO_DE_VORTICES] if d.altura / min(d.largura, d.largura_topo) >= ESBELTEZ_DE_VORTICES - 1e-9 else []),
              "Torre com período acima de 1 s pede a análise dinâmica da seção 9 da NBR 6123:2023, que não está aqui."]
    return casos, [], avisos


def com_parafusos(d: DadosVento) -> bool:
    return bool(d.telha) and d.tipo in (*FECHADAS, *ISOLADAS)


def telha_de(d: DadosVento, na_parede: bool = False) -> pt.TelhaAvulsa:
    produto, variante = TELHAS[d.telha]
    return pt.TelhaAvulsa(produto, variante, d.parafusos, d.vaos_telha, 0.0 if na_parede else d.balanco_telha, d.mesa_apoio, d.fu_apoio, d.tracao_parafuso,
                          d.ensaio_telha if produto.linha == pt.pr.TERMICA else 0.0, d.gama_vento)


def no_parafuso(d: DadosVento, local: Local) -> pt.NoParafuso | None:
    """O parafuso mais carregado com a pressão da linha; None onde a conta não vale (D-4093)."""
    na_parede = local.nome.startswith("Paredes")
    if not com_parafusos(d) or not (na_parede or local.nome.startswith(("Telhado", "Telhas"))):
        return None
    return pt.verificar(telha_de(d, na_parede), -local.pressao, d.entre_longarinas if na_parede else d.entre_tercas)


def validar(d: DadosVento) -> None:
    if d.tipo not in TIPOS:
        raise ValueError(f"tipo desconhecido: {d.tipo!r}")
    if d.norma not in vne.NORMAS:
        raise ValueError(f"norma desconhecida: {d.norma!r}")
    if d.telha and d.telha not in TELHAS:
        raise ValueError(f"telha desconhecida: {d.telha!r}")
    if min(d.entre_longarinas, d.mesa_apoio, d.fu_apoio, d.gama_vento) <= 0.0 or min(d.balanco_telha, d.tracao_parafuso, d.ensaio_telha) < 0.0 or d.vaos_telha < 1 or d.parafusos < 2:
        raise ValueError("os dados da telha e do apoio precisam ser maiores que zero, com ao menos dois parafusos por telha")
    if min(d.comprimento, d.largura, d.altura, d.v0, d.entre_porticos, d.entre_tercas) <= 0.0:
        raise ValueError("as dimensões e a velocidade precisam ser maiores que zero")
    if not 0.0 <= d.inclinacao < 80.0:
        raise ValueError("a inclinação vai de 0° a 80°")
    if d.tipo == ARCO and not 0.0 < d.flecha <= d.largura / 2:
        raise ValueError("a flecha do arco vai de zero à metade do vão")
    for campo, opcoes in ((d.cobertura, COBERTURAS), (d.superficie, vr.SUPERFICIES), (d.secao, vr.SECOES), (d.extremos, EXTREMOS),
                          (d.perfil, vt.SECOES), (d.barras, vt.BARRAS), (d.secao_torre, vt.SECOES_DA_TORRE)):
        if campo not in opcoes:
            raise ValueError(f"opção desconhecida: {campo!r}")
    if d.afastamento < 0.0 or not 1 <= d.trechos <= 100:
        raise ValueError("o afastamento do terreno não pode ser negativo e os trechos vão de 1 a 100")
    em_cupula = d.tipo == CUPULA or d.tipo == CILINDRO and not d.eixo_horizontal and d.cobertura == TOPO_CUPULA
    if em_cupula and d.flecha < d.largura / 1000:
        raise ValueError("a flecha da cúpula precisa ser de ao menos 1/1000 do diâmetro")
    if min(d.barra, d.entre_planos, d.largura_topo) <= 0.0 or d.planos < 1:
        raise ValueError("as barras, a distância entre planos e a largura do topo precisam ser maiores que zero")
    if not (0.0 < min(d.indice, d.indice_topo) and max(d.indice, d.indice_topo) <= 1.0 and 0.0 <= d.parte_circular <= 1.0):
        raise ValueError("o índice de área exposta fica entre 0 e 1, e a parte circular, entre 0 e 100 %")
    if not 0.0 <= d.angulo_corda <= 90.0:
        raise ValueError("o ângulo do vento com o cabo vai de 0° a 90°")
    if d.relevo in (TALUDE, MORRO) and not (d.desnivel > 0.0 and 0.0 < d.encosta_graus < 90.0):
        raise ValueError("o desnível precisa ser maior que zero e a encosta fica entre 0° e 90°")
    if d.altura_da_cobertura > d.largura / 2 + 1e-9 or d.flecha < 0.0:
        raise ValueError("a altura da cobertura vai de zero à metade do diâmetro")
    if d.tipo == CALHA and d.altura <= d.largura / 2 * d.tg:
        raise ValueError("com esta inclinação a calha chega ao chão")
    if d.s3_por_vida and not (d.vida_util > 0.0 and 0.0 < d.probabilidade < 1.0):
        raise ValueError("a vida útil precisa ser maior que zero e a probabilidade fica entre 0 e 100 %")
    if d.tipo == MARQUISE and d.altura_edificio < d.altura_total:
        raise ValueError("a marquise está acima do topo do edifício")
    if d.platibanda < 0.0 or d.aba < 0.0 or d.proporcao < 0.0 or min(d.areas.values()) < 0.0:
        raise ValueError("a platibanda, a aba e as áreas de abertura não podem ser negativas")


def calcular(d: DadosVento) -> ResultadoVento:
    validar(d)
    casos, locais, avisos = {MURO: _muro, CILINDRO: _cilindro, CUPULA: _cupula, CORPO: _corpo, BARRA: _barra, RETICULADO: _reticulado,
                             TORRE: _torre}.get(d.tipo, _isolada if d.tipo in ISOLADAS else _fechada)(d)
    return ResultadoVento(d, tuple(casos), tuple(locais), velocidade(d, 0.0, vedacao=True), tuple(dict.fromkeys(avisos)))
