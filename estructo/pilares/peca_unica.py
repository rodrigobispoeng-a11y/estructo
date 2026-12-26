"""Armadura única do pilar pré-moldado (PRE.16b, D-2820): a peça inteira com o mesmo arranjo. Sem Qt.

O pilar pré-moldado é uma peça só, do fundo do cálice ao topo: as barras longitudinais são as mesmas em toda a altura. O
arranjo é o mais leve que passa, com o concreto e o cobrimento da peça, na verificação de todos os lances (a do
`dimensionamento`, refeita com ele) e nas situações transitórias (NBR 9062:2017, 5.3):
- saque e transporte: peça deitada, içada por duas alças à distância `a` das pontas;
- levantamento: peça apoiada no pé e suspensa pelo furo à distância `c` do topo, ainda na horizontal.
Nas duas, peso próprio × coeficiente dinâmico × γf no ELU (17.2.2 da NBR 6118) e, em serviço, tensão no aço de até
0,50·fyk com o peso próprio × coeficiente dinâmico (NBR 9062, 5.3.2.2). A peça pode ser içada por qualquer face: a flexão é
verificada nas duas direções (CONSERVADOR). As barras comprimidas contam.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace

from estructo.concreto.ancoragem import fctd
from estructo.normas.materiais_6118 import PESO_ESPECIFICO_CONCRETO_ARMADO, ecs
from estructo.pilares.peca_ligacoes import faces_fracas
from estructo.unidades import mm_para_m

GAMA_C, GAMA_S, ES = 1.4, 1.15, 210_000.0          # 12.4.1 e 8.3.5 da NBR 6118
EPS_CU, LAMBDA = 0.0035, 0.8                        # 17.2.2, até C50 (o concreto das fases é sempre dessa faixa)
SIGMA_SERVICO = 0.50                                # NBR 9062, 5.3.2.2: fração do fyk no pilar içado
BARRA_MAXIMA_CM = 1200                              # barra comercial de 12 m
VOLTAS = 30


class PecaNaoCoberta(ValueError):
    """A peça não tem armadura única por este cálculo; a mensagem diz por quê."""


# --- içamento ---------------------------------------------------------------------------------------
def momentos_no_saque(q: float, comprimento: float, a: float) -> tuple[float, float]:
    """(negativo na alça, positivo no meio), kN·m, da peça sobre duas alças a `a` das pontas: q·a²/2 e
    q·L²/8 − q·L·a/2. Positivo nulo quando as alças ficam tão para dentro que o meio também é negativo."""
    return q * a * a / 2.0, max(q * comprimento * (comprimento / 8.0 - a / 2.0), 0.0)


def momentos_no_levantamento(q: float, comprimento: float, c: float) -> tuple[float, float]:
    """(negativo no furo, positivo no vão), kN·m, da peça apoiada no pé e suspensa a `c` do topo: q·c²/2 e R²/(2q),
    com a reação no pé R = q·L·(L/2 − c)/(L − c)."""
    pe = q * comprimento * (comprimento / 2.0 - c) / (comprimento - c)
    return q * c * c / 2.0, max(pe, 0.0) ** 2 / (2.0 * q)


def _acima_do_neutro(b: float, h: float, x: float) -> tuple[float, float]:
    """(área, profundidade do centro) do concreto comprimido até a profundidade x."""
    y = min(x, h)
    return b * y, y / 2.0


def momento_resistente(b: float, h: float, barras, fck: float, fyk: float = 500.0, n: float = 0.0) -> float:
    """MRd (kN·m) do retângulo b × h (m), em torno do meio da altura, com a normal de compressão `n` (kN); o de `flexao_simples`."""
    return flexao_simples(lambda y: _acima_do_neutro(b, h, y), h, barras, fck, fyk, n)[0]


def flexao_simples(comprimido, h: float, barras, fck: float, fyk: float = 500.0, n: float = 0.0) -> tuple[float, float]:
    """(MRd em kN·m, linha neutra x em m) em flexão simples da seção de altura h, com `comprimido(y)` = (área,
    profundidade do centro) do concreto até a profundidade y. `barras`: [(profundidade desde a face comprimida m, área
    m²)]. Diagrama retangular 0,85·fcd até 0,8·x (17.2.2), aço elastoplástico, aço limitado a 10 ‰, com o concreto
    ocupado pelas barras descontado. Acima de C50 vale o de C50 (CONSERVADOR). `n`: normal de compressão (kN), bem menor que a que
    esmaga a seção (a peça na montagem)."""
    fcd, fyd = 0.85 * min(fck, 50.0) / GAMA_C * 1000.0, fyk / GAMA_S
    funda = max(d for d, _a in barras)

    def forcas(x):
        curvatura = min(EPS_CU / x, 0.010 / (funda - x)) if funda > x else EPS_CU / x
        area, centro = comprimido(LAMBDA * x)
        saida = [(area * fcd, centro)]
        for d, a in barras:
            sigma = max(-fyd, min(fyd, ES * curvatura * (x - d))) * 1000.0
            saida.append((a * (sigma - (fcd if d < LAMBDA * x else 0.0)), d))
        return saida
    baixo, cima = 1e-6, 10.0 * h
    for _ in range(80):
        x = (baixo + cima) / 2.0
        if sum(f for f, _d in forcas(x)) > n:
            cima = x
        else:
            baixo = x
    x = (baixo + cima) / 2.0
    return sum(f * (h / 2.0 - d) for f, d in forcas(x)), x


def modulo_da_fase(fck: float) -> float:
    """Ecs (MPa) da 8.2.8 da NBR 6118, com αE = 1, também para o concreto da fase abaixo de C20."""
    return ecs(fck)


def tensao_no_aco(m: float, b: float, h: float, barras, fck: float) -> float:
    """σs (MPa) na barra mais tracionada sob o momento m (kN·m) de serviço, no estádio II (concreto linear na compressão e
    sem tração)."""
    n = ES / modulo_da_fase(fck)
    baixo, cima = 0.0, h
    for _ in range(60):
        x = (baixo + cima) / 2.0
        if b * x * x / 2.0 + n * sum(a * (x - d) for d, a in barras) > 0.0:
            cima = x
        else:
            baixo = x
    x = (baixo + cima) / 2.0
    inercia = b * x ** 3 / 3.0 + n * sum(a * (x - d) ** 2 for d, a in barras)
    return n * m * (max(d for d, _a in barras) - x) / inercia / 1000.0


# --- fases e verificação do arranjo ------------------------------------------------------------------
@dataclass(frozen=True)
class Fase:
    nome: str
    fck: float                      # MPa
    negativo: float                 # kN·m do peso próprio, sem coeficientes
    positivo: float
    apoio: float                    # m, da alça à ponta ou do furo ao topo

    @property
    def momento(self) -> float:
        return max(self.negativo, self.positivo)


@dataclass(frozen=True)
class VerificacaoFase:
    fase: Fase
    face: str                       # lado que serve de altura: "b" ou "h"
    msd: float                      # kN·m
    mrd: float
    sigma: float                    # MPa, em serviço
    limite: float

    @property
    def atende(self) -> bool:
        return self.msd <= self.mrd * (1.0 + 1e-9) and self.sigma <= self.limite * (1.0 + 1e-9)


@dataclass(frozen=True)
class DadosPeca:
    b: float
    h: float
    comprimento: float
    cobrimento: float               # m
    fases: tuple[Fase, ...]
    dinamico: float = 1.5           # multiplica o peso próprio (D-2781)
    gama_f: float = 1.3             # NBR 9062, 5.3.2.1
    fyk: float = 500.0

    @property
    def q(self) -> float:
        return PESO_ESPECIFICO_CONCRETO_ARMADO * self.b * self.h


def fases_da_peca(q: float, comprimento: float, a: float, c: float, fck_saque: float, fck_levantamento: float) -> tuple:
    return (Fase("saque e transporte", fck_saque, *momentos_no_saque(q, comprimento, a), a),
            Fase("levantamento", fck_levantamento, *momentos_no_levantamento(q, comprimento, c), c))


def verificar_fases(arranjo, dados: DadosPeca, estribo_mm: float) -> list[VerificacaoFase]:
    """O arranjo em cada fase, com a flexão nas duas direções da seção."""
    barras = arranjo.barras(dados.b, dados.h, cobrimento=dados.cobrimento, estribo_mm=estribo_mm)
    saida = []
    for fase in dados.fases:
        for face, largura, altura, eixo in (("h", dados.b, dados.h, "y"), ("b", dados.h, dados.b, "x")):
            niveis = [(altura / 2.0 - getattr(x, eixo), x.area) for x in barras]
            servico = fase.momento * dados.dinamico
            saida.append(VerificacaoFase(fase, face, servico * dados.gama_f,
                                         momento_resistente(largura, altura, niveis, fase.fck, dados.fyk),
                                         tensao_no_aco(servico, largura, altura, niveis, fase.fck),
                                         SIGMA_SERVICO * dados.fyk))
    return saida


def cortante_do_icamento(dados: DadosPeca) -> list[tuple[Fase, float, float]]:
    """[(fase, VSd, Vc)] em kN: o maior cortante do içamento e a parcela do concreto (17.4.2.2 da NBR 6118, Vc = 0,6·fctd·b·d,
    d ≈ 0,9·h), na pior direção."""
    saida = []
    for fase in dados.fases:
        lc, x = dados.comprimento, fase.apoio
        if fase.nome == "levantamento":
            v = dados.q * max(lc - x - lc * (lc / 2.0 - x) / (lc - x), x)
        else:
            v = dados.q * max(lc / 2.0 - x, x)
        saida.append((fase, v * dados.dinamico * dados.gama_f,
                      0.6 * fctd(fase.fck) * 1000.0 * 0.9 * dados.b * dados.h))
    return saida


@dataclass(frozen=True)
class FiltroPeca:
    """Restrição de arranjos do lance (`DadosPilar.restricao`): função (arranjo) → motivo da recusa ou None."""
    dados: DadosPeca
    estribo_mm: float
    area_minima: float = 0.0
    recusados: frozenset = frozenset()
    igual: object = None
    montagem: object = None         # (arranjo) → motivo da recusa ou None (PRE.13)
    tirantes: tuple = ()            # dos consolos que a face tem de igualar (PRE.13b); vazio = só aviso

    def __call__(self, arranjo):
        if self.igual is not None:
            return None if arranjo == self.igual else "armadura única da peça: outro arranjo"
        if arranjo.area < self.area_minima - 1e-12 or arranjo in self.recusados:
            return "armadura única da peça: abaixo da mínima ou não atende outro lance"
        if self.tirantes and faces_fracas(arranjo, self.tirantes):
            return "face com menos aço que o tirante do consolo"
        try:
            falha = next((v for v in verificar_fases(arranjo, self.dados, self.estribo_mm) if not v.atende), None)
        except ValueError as erro:
            return str(erro)
        if falha is None:
            return self.montagem(arranjo) if self.montagem is not None else None
        if falha.msd > falha.mrd:
            return f"{falha.fase.nome}: MSd = {falha.msd:.1f} kN·m > MRd = {falha.mrd:.1f} kN·m"
        return f"{falha.fase.nome}: σs = {falha.sigma:.0f} MPa > {falha.limite:.0f} MPa"


def arranjo_unico(lances, dimensionar, filtro: FiltroPeca) -> dict:
    """{lance: resultado}, todos com o mesmo arranjo. `dimensionar(lance, restrição)` devolve o resultado do lance com o
    arranjo mais leve que a restrição aceita e levanta ValueError quando nenhum serve."""
    for _ in range(VOLTAS):
        res = {k: dimensionar(k, filtro) for k in lances}
        arranjos = {r.escolha.arranjo for r in res.values()}
        if len(arranjos) == 1:
            return res
        maior = max(arranjos, key=lambda x: (x.area, x.n_barras, x.nx))
        so_ele = replace(filtro, igual=maior)
        try:
            return {k: r if r.escolha.arranjo == maior else dimensionar(k, so_ele) for k, r in res.items()}
        except ValueError:
            filtro = replace(filtro, area_minima=maior.area, recusados=filtro.recusados | {maior})
    raise PecaNaoCoberta(f"nenhum arranjo único atende a todos os lances em {VOLTAS} tentativas")


# --- barras e estribos na peça ------------------------------------------------------------------------
@dataclass(frozen=True)
class BarraPeca:
    """Um pedaço da barra longitudinal: `inicio` (m) a partir da base da peça e o comprimento de corte."""
    inicio: float
    comprimento_cm: int


def cortar_barra(comprimento: float, cobrimento: float, traspasse_cm: int,
                 maxima_cm: int = BARRA_MAXIMA_CM) -> list[BarraPeca]:
    """A barra de ponta a ponta, menos os cobrimentos (7.4 da NBR 6118), cortada na barra comercial: as inteiras a partir da
    base e a que sobra em cima, com o traspasse entre elas."""
    total = math.floor((comprimento - 2.0 * cobrimento) * 100.0 + 1e-6)
    if traspasse_cm >= maxima_cm:
        raise PecaNaoCoberta("traspasse maior que a barra comercial")
    pedacos, inicio = [], 0
    while total - inicio > maxima_cm:
        pedacos.append(BarraPeca(cobrimento + inicio / 100.0, maxima_cm))
        inicio += maxima_cm - traspasse_cm
    pedacos.append(BarraPeca(cobrimento + inicio / 100.0, total - inicio))
    return pedacos


@dataclass(frozen=True)
class FaixaEstribo:
    s0: float                       # m, da base
    s1: float
    espacamento_cm: float
    quantidade: int
    cinta_mm: float | None = None   # bitola dos estribos do cintamento do topo, mais grossos que os da peça (PRE.13b)


def com_a_cinta(faixas, comprimento: float, cobrimento: float, altura: float, espacamento_cm: float, bitola_mm: float) -> list[FaixaEstribo]:
    """As faixas da peça até `altura` abaixo do topo e, dali para cima, a dos estribos do cintamento, com o do fim."""
    corte = comprimento - altura
    trechos = [(f.s0, min(f.s1, corte), f.espacamento_cm) for f in faixas if f.s0 < corte - 1e-6]
    de_baixo = faixas_de_estribos(trechos, corte + cobrimento, cobrimento)
    de_baixo[-1:] = [replace(f, quantidade=f.quantidade - 1) for f in de_baixo[-1:]]      # o estribo do fim é o primeiro da cinta
    topo = comprimento - cobrimento
    return [*de_baixo, FaixaEstribo(corte, topo, espacamento_cm, math.ceil((topo - corte) * 100.0 / espacamento_cm - 1e-6) + 1, bitola_mm)]


def faixas_de_estribos(trechos, comprimento: float, cobrimento: float) -> list[FaixaEstribo]:
    """As faixas ao longo da peça. `trechos`: [(s0, s1, espaçamento cm)] seguidos; os vizinhos de mesmo espaçamento viram um
    só. Quantidade = comprimento da faixa ÷ espaçamento, para cima; a última faixa ganha o estribo do fim."""
    juntos: list[list] = []
    for s0, s1, s in trechos:
        s0, s1 = max(s0, cobrimento), min(s1, comprimento - cobrimento)
        if s1 - s0 < 1e-6:
            continue
        if juntos and abs(juntos[-1][2] - s) < 1e-6:
            juntos[-1][1] = s1
        else:
            juntos.append([s0, s1, s])
    return [FaixaEstribo(s0, s1, s, math.ceil((s1 - s0) * 100.0 / s - 1e-6) + (1 if k == len(juntos) - 1 else 0))
            for k, (s0, s1, s) in enumerate(juntos)]


def apertar(trechos, zonas) -> list[tuple[float, float, float]]:
    """Os trechos [(s0, s1, espaçamento cm)] com o espaçamento das `zonas` onde elas o apertam; nas zonas que se cruzam vale o menor."""
    cortes = sorted({x for a, b, _s in (*trechos, *zonas) for x in (a, b)})
    saida = []
    for a, b in itertools.pairwise(cortes):
        meio = (a + b) / 2.0
        do_lance = next((s for x, y, s in trechos if x <= meio <= y), None)
        if do_lance is not None and b - a > 1e-6:
            saida.append((a, b, min([do_lance, *(s for x, y, s in zonas if x <= meio <= y)])))
    return saida


@dataclass
class PecaArmada:
    """O pilar pré-moldado armado: o que a prancha e a memória leem."""
    nome: str
    dados: DadosPeca
    fck: float
    arranjo: object
    estribo_mm: float
    barras: list[BarraPeca]
    faixas: list[FaixaEstribo]
    traspasse_cm: int
    verificacoes: list[VerificacaoFase]
    avisos: list[str] = field(default_factory=list)
    montagem: object = None         # `peca_montagem.VerificacaoMontagem`, a pior seção do pilar sozinho (PRE.13)
    dados_montagem: object = None
    cintamento: object = None       # `peca_ligacoes.Cintamento` (PRE.13b)
    tirantes: tuple = ()            # `peca_ligacoes.TiranteNaFace`, dos consolos dele
    contatos: tuple = ()            # `peca_ligacoes.ContatoNoTopo`, das vigas que assentam no topo (D-3626)
    alca: object = None             # `alca_icamento.Alca`, a de cada uma das duas (PRE.23g)
    alcas_fora: float = 0.0         # m, do meio da face a cada alça
    sem_alca: str = ""              # por que nenhuma barra lisa serve

    @property
    def altura_util_estribo(self) -> tuple[float, float]:
        c = self.dados.cobrimento
        return self.dados.b - 2.0 * c, self.dados.h - 2.0 * c

    @property
    def area_aco(self) -> float:
        return self.arranjo.n_barras * math.pi * mm_para_m(self.arranjo.bitola_mm) ** 2 / 4.0
