"""Painel π (duplo T) pré-moldado em concreto armado, com capa concretada no local (PRE.23, D-3340 a D-3343). Sem Qt.

Cada nervura é uma viga T biapoiada com metade do painel, sozinha até a capa endurecer e junto com ela depois. O cálculo das fases é o da
viga pré-moldada (`vigas.peca_unica`, `peca_etapas` e `peca_flecha`):
- saque e içamento por quatro alças, com o peso × coeficiente dinâmico × γf e o fck de cada idade;
- montagem sem escora: peso próprio, capa fresca e a sobrecarga de construção, só na peça;
- uso final: a peça com a capa leva a carga toda no ELU (NBR 9062:2017, 6.3.2), com o concreto mais fraco dos dois; momento mínimo, x/d
  até 0,45, cortante pelo modelo I, abertura de fissuras na combinação frequente, flecha por fases e a junta com a capa (6.3.3);
- pontas pelo apoio sem recorte da NBR 9062, 7.5, e almofada simples até 7 MPa (7.2.1.6).

Transversal (D-3342): a carga concentrada vai para as duas nervuras pela regra da alavanca, sem ajuda do painel ao lado; a reação que
alivia uma nervura é desprezada. A mesa trabalha sozinha com a capa fresca e, depois, com ela: balanço além da nervura e vão entre
nervuras, com q·l²/8 embaixo e o maior entre o balanço e q·l²/12 em cima. A concentrada se espalha na faixa de `_largura_da_faixa`. A tela da mesa fica no meio
dela, de fábrica; a da capa, em cima, no local. Costura entre mesa e alma: NBR 6118:2023, 18.3.7.

Alças (`concreto.alca_icamento`, D-3880) e junta entre painéis vizinhos com o conector (`junta_pi`, D-3881).

Unidades: m, kN e MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.concreto import alca_icamento as ai
from estructo.concreto import ancoragem as anc
from estructo.geometria import secoes_pecas as sp
from estructo.geometria.secao_pi import SecaoPi
from estructo.geometria.secoes import _poligono
from estructo.lajes import junta_pi as jp
from estructo.lajes import nervurada as nvm
from estructo.lajes.trelicada import vrd1
from estructo.pilares import peca_unica as pu
from estructo.vigas import detalhamento as dt
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_flecha as pf
from estructo.vigas import peca_unica as pv
from estructo.vigas import ponta_pre_moldada as pt
from estructo.vigas.parametros import rho_min_tabela

GAMA = 25.0                          # kN/m³, concreto armado
GAMA_ELU = 1.4                       # permanentes e variáveis juntas
BITOLAS_BAIXO = (10.0, 12.5, 16.0, 20.0, 25.0)
BITOLAS_CIMA = (6.3, 8.0, 10.0, 12.5, 16.0)
CAMADAS = 4                          # a nervura é estreita: as barras sobem em pares
ALCAS = 4
FYD_TELA = nvm.FYK_TELA / 1.15       # MPa
FOLGA_DA_TELA = 0.009                # m, do cobrimento da capa ao eixo dos fios transversais, por baixo dos outros
COSTURA_MINIMA = 1.5                 # cm²/m, NBR 6118, 18.3.7
CAPA_MINIMA = 0.03                   # m, num ponto qualquer (NBR 9062, 7.2.4.1.4.1)
ENTRE_LACO_E_BARRA = 0.02            # m
SEM_ALMOFADA = "o apoio não comporta a almofada"
SIGMA_ALMOFADA = 7.0                 # MPa, almofada simples (NBR 9062, 7.2.1.6)
BORDA_ALMOFADA, LADO_ALMOFADA = 0.03, 0.01      # m, da ponta e da face da nervura até a almofada
PARTES = 20
ALCA_ACIMA_DAS_BARRAS = 0.03         # m, entre as barras de baixo e a perna da alça: o espaçamento da ø25 com folga para as saliências (NBR 6118, 18.3.2.2)
ALCA_ATE_A_PONTA = 0.05              # m, da face do gancho da alça à ponta do painel


class PainelNaoAtende(ValueError):
    """Nenhum arranjo deste cálculo arma o painel; a mensagem diz o que falta."""


@dataclass(frozen=True)
class Forca:
    """Carga concentrada, ou um pedaço de parede: `s` no vão, desde o apoio da esquerda; `y` desde a borda do painel."""
    s: float
    y: float
    g: float = 0.0                   # kN, permanente
    q: float = 0.0                   # kN, variável


@dataclass(frozen=True)
class Caso:
    """O carregamento de um painel da mesma peça: um arranjo só atende todos."""
    g: float = 0.0                   # kN/m²
    q: float = 0.0
    forcas: tuple[Forca, ...] = ()


@dataclass(frozen=True)
class DadosPainel:
    secao: SecaoPi                   # já cortada, no painel de borda
    comprimento: float
    vao: float                       # entre os eixos dos apoios
    apoio: float                     # o menor comprimento de apoio
    capa: float
    fck: float
    fck_capa: float
    fck_saque: float
    fck_levantamento: float
    cobrimento: float
    g: float = 0.0                   # kN/m², permanentes além do painel e da capa
    q: float = 0.0                   # kN/m², variáveis
    forcas: tuple[Forca, ...] = ()
    peso: float | None = None        # kN/m do painel; None: pela seção
    psi1: float = 0.4
    psi2: float = 0.3
    carga_construcao: float = 2.0    # kN/m², na montagem
    alca: float = 0.0                # m, da ponta; 0 = um quinto do comprimento
    dinamico: float = 1.5
    gama_f: float = 1.3
    gama_montagem: float = 1.2
    gama_n: float = 1.2
    fracao_h: float = 0.20
    wk_lim: float = 0.3
    agregado: str = "granito"
    brita: float = 19.0
    cobrimento_capa: float = 0.02
    alfas: tuple[float, float, float] = (1.5, 1.3, 0.0)
    fator_modulo: float = 1.0
    angulo_do_cabo: float = 60.0     # graus, o menor do cabo com o painel
    passo_do_conector: float = 1.50  # m, o maior; 0 = sem conector
    vizinho: bool = False            # há outro painel encostado em algum dos iguais
    outros: tuple[Caso, ...] = ()    # além de `g`, `q` e `forcas`: os dos outros painéis iguais

    @property
    def casos(self) -> list[DadosPainel]:
        """Um painel por carregamento."""
        sozinho = replace(self, outros=())
        return [sozinho, *(replace(sozinho, g=c.g, q=c.q, forcas=c.forcas) for c in self.outros)]

    @property
    def peso_linear(self) -> float:
        return self.peso if self.peso is not None else GAMA * self.secao.area

    @property
    def distancia_da_alca(self) -> float:
        return self.alca or 0.2 * self.comprimento


# --- esforços ---------------------------------------------------------------------------------------
def diagrama(q: float, forcas, vao: float, x0: float) -> tuple[list, list, list]:
    """(x desde a ponta da peça, M, V) da viga biapoiada com `q` (kN/m) e as `forcas` [(posição no vão, kN)]."""
    juntas: dict[float, float] = {}
    for s, f in forcas:
        s = round(min(max(s, 0.0), vao), 4)
        juntas[s] = juntas.get(s, 0.0) + f
    fs = sorted(juntas.items())
    ra = q * vao / 2.0 + sum(f * (vao - s) for s, f in fs) / vao
    xs, ms, vs = [], [], []
    for s in sorted({*(k * vao / PARTES for k in range(PARTES + 1)), *juntas}):
        antes = [(p, f) for p, f in fs if p < s - 1e-9]
        m = ra * s - q * s * s / 2.0 - sum(f * (s - p) for p, f in antes)
        v = ra - q * s - sum(f for _p, f in antes)
        aqui = juntas.get(s, 0.0) if 1e-9 < s < vao - 1e-9 else 0.0
        for valor in (v, v - aqui) if aqui else (v,):
            xs.append(x0 + s)
            ms.append(m)
            vs.append(valor)
    vs[-1] = ra - q * vao - sum(f for _p, f in fs)                # a reação da direita, com o que cai em cima dela, como na da esquerda
    return xs, ms, vs


def na_nervura(d: DadosPainel, k: int, g: float, q: float) -> list[tuple[float, float]]:
    """[(posição, kN)] das concentradas na nervura `k`, com `g` e `q` os fatores das parcelas; a que alivia não conta."""
    eixos, saida = d.secao.nervuras, []
    for f in d.forcas:
        parte = (f.y - eixos[0]) / d.secao.entre
        parte = max(parte if k else 1.0 - parte, 0.0)
        valor = parte * (g * f.g + q * f.q)
        if valor > 0.0:
            saida.append((f.s, valor))
    return saida


# --- a nervura como viga ------------------------------------------------------------------------------
def mesa_colaborante(s: SecaoPi, vao: float) -> float:
    """m, NBR 6118, 14.6.2.2: 0,1·a de cada lado da nervura, até a borda e até o meio do vão entre elas."""
    return s.b_cima + min(0.1 * vao, s.balanco) + min(0.1 * vao, s.livre / 2.0)


def _viga(d: DadosPainel) -> pv.DadosViga:
    s, bf = d.secao, mesa_colaborante(d.secao, d.vao)
    t, meio = s.altura - s.mesa, bf / 2.0
    i, c = s.b_baixo / 2.0, s.b_cima / 2.0
    contorno = ((meio - i, 0.0), (meio + i, 0.0), (meio + c, t), (bf, t), (bf, s.altura), (0.0, s.altura), (0.0, t), (meio - c, t))
    alma = (meio - i, meio + i)
    secao = pv.Secao(contorno, bf, s.altura, alma, (0.0, bf), s.mesa, alma, s.altura, forma=sp.T)
    x0 = (d.comprimento - d.vao) / 2.0
    peso = d.peso_linear / 2.0
    fresca = GAMA * d.capa * s.largura / 2.0
    metade = s.largura / 2.0

    def dg(q, c=None, k=0, g_f=0.0, q_f=0.0):
        return diagrama(q, na_nervura(c, k, g_f, q_f) if c is not None else (), d.vao, x0)
    todos = [(c, k) for c in d.casos for k in (0, 1)]
    elu = [dg(GAMA_ELU * (peso + fresca + (c.g + c.q) * metade), c, k, GAMA_ELU, GAMA_ELU) for c, k in todos]
    freq = [dg(peso + fresca + (c.g + d.psi1 * c.q) * metade, c, k, 1.0, d.psi1) for c, k in todos]
    e = d.fator_modulo
    depois = tuple((dg(e * c.g * metade, c, k, e, 0.0), dg(e * (c.g + d.psi2 * c.q) * metade, c, k, e, e * d.psi2)) for c, k in todos)
    n = min(1.0, pv._ecs(d.fck_capa, d.agregado) / pv._ecs(d.fck, d.agregado))
    capa = pe.Capa(((0.0, bf, s.altura, s.altura + d.capa),), d.fck_capa) if d.capa > 0.0 else None
    b = s.b_baixo
    return pv.DadosViga(
        secao, d.comprimento, (None, None), ((b, b), (b, b)), (0.0, 0.0), elu, freq, d.vao, peso, d.distancia_da_alca, d.fck, d.fck_saque,
        d.cobrimento, d.dinamico, d.gama_f, d.gama_n, d.fracao_h, wk_lim=d.wk_lim, agregado=d.agregado, brita=d.brita,
        pontas_pela_norma=True, fck_levantamento=d.fck_levantamento, montagem=[dg(peso + fresca)], gama_montagem=d.gama_montagem, capa=capa,
        flecha=pf.DadosFlecha(dg(e * (peso + fresca)), depois, n if capa else None, *d.alfas, fator=e))


def _candidatos(largura: float, limite: float, bitolas, d: pv.DadosViga, phi_t: float) -> list:
    saida = []
    for phi in bitolas:
        for n in range(2, 2 * CAMADAS + 1):
            r = pv._arranjo(n, phi, largura, d.cobrimento, phi_t, d.brita)
            if r is None or r.camadas > CAMADAS or max(b.prof for b in r.barras) / 100.0 > limite:
                break
            if n % r.por_camada[0] and r.camadas > 1:            # só camadas cheias, para a nervura ficar simétrica
                continue
            saida.append(r)
    return sorted(saida, key=lambda r: (round(r.area, 4), r.n))


@dataclass(frozen=True)
class Conferencia:
    nome: str
    solicitante: float
    resistente: float
    unidade: str
    obs: str = ""

    @property
    def razao(self) -> float:
        return self.solicitante / self.resistente if self.resistente > 0.0 else math.inf

    @property
    def ok(self) -> bool:
        return self.razao <= 1.0 + 1e-6


@dataclass
class Mesa:
    """A armadura transversal, por metro."""
    tela: str                        # no meio da mesa, de fábrica
    tela_capa: str                   # em cima, na capa; vazio sem capa
    as_mesa: float                   # cm²/m necessária
    as_capa: float
    costura: float                   # cm²/m necessária no plano entre mesa e alma
    tau: float                       # MPa, nesse plano
    conferencias: list[Conferencia] = field(default_factory=list)


@dataclass
class PainelArmado:
    dados: DadosPainel
    viga: pv.DadosViga               # uma nervura
    baixo: dt.Arranjo
    cima: dt.Arranjo
    estribo_mm: float
    faixas: list[pv.FaixaEstribo]
    pontas: tuple
    d: float                         # m, na peça sozinha
    msd: float
    mrd: float
    wk: float
    etapas: tuple[pe.Etapa, ...]
    ligacao: pe.LigacaoComCapa | None
    flecha: pf.FlechaDaPeca
    mesa: Mesa
    conferencias: list[Conferencia]
    alca_kn: float                   # kN em cada alça, com o coeficiente dinâmico
    avisos: list[str] = field(default_factory=list)
    alca: ai.Alca | None = None
    sem_alca: str = ""               # por que nenhuma barra lisa serve
    conector: jp.Conector | None = None

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.conferencias)

    @property
    def pior(self) -> Conferencia:
        return max(self.conferencias, key=lambda c: c.razao)

    @property
    def estribo_na_capa(self) -> bool:
        return self.ligacao is not None and self.ligacao.taxa > 0.0


def dimensionar(d: DadosPainel) -> PainelArmado:
    """A armadura mais leve que passa em todas as fases; o estribo mais grosso recua as barras e a conta é refeita."""
    if d.secao.problema:
        raise PainelNaoAtende(d.secao.problema)
    minima = max(CAPA_MINIMA, d.cobrimento_capa + 2.0 * FOLGA_DA_TELA)
    if 0.0 < d.capa < minima - 1e-9:
        raise PainelNaoAtende(f"a capa precisa de {minima * 100:.1f} cm ou mais, para a tela caber dentro dela".replace(".", ",", 1))
    try:
        phi_t = phi_min = pv.BITOLAS_ESTRIBO[0]
        while True:                                          # o estribo mais grosso, também o das pontas, recua as barras (D-3623)
            r = _com_estribo(d, _viga(d), phi_t, phi_min)
            grosso = max(r.estribo_mm, pv.mais_grosso_das_pontas(r.pontas))
            if grosso <= phi_t + 1e-9:
                return r
            phi_t, phi_min = grosso, r.estribo_mm
    except PainelNaoAtende:
        raise
    except ValueError as erro:                                    # da viga, da ponta e do concreto fora da faixa da norma
        raise PainelNaoAtende(str(erro)) from erro


def _com_estribo(d: DadosPainel, v: pv.DadosViga, phi_t: float, phi_min: float) -> PainelArmado:
    s = v.secao
    area, _uc, vc, inercia, *_ = _poligono(list(s.contorno))
    em_cima, em_baixo = pv._comprimido(s.contorno, s.h, True), pv._comprimido(s.contorno, s.h, False)
    no_final, fck_final = em_cima, d.fck
    if v.capa:
        no_final, fck_final = pe.comprimido_composto(em_cima, s.h, v.capa), min(d.fck, d.fck_capa)
    H = v.altura
    w = pe.modulo_inferior((area, vc, inercia), s.h, v.capa) if v.capa else inercia / vc
    msd = max(max(m) for _x, m, _v in v.elu)
    minimo = 0.8 * 1.3 * anc.fctm(d.fck) * 1000.0 * w                               # NBR 6118, 17.3.5.2.1
    as_min = 0.0015 * (area + (v.capa.area if v.capa else 0.0)) * 1e4
    negativo, positivo = (v.dinamico * v.gama_f * m for m in pu.momentos_no_saque(v.peso, v.comprimento, v.alca))
    construcao = d.carga_construcao * d.secao.largura / 2.0
    x0 = (d.comprimento - d.vao) / 2.0
    na_montagem = d.gama_montagem * (max(v.montagem[0][1]) + construcao * d.vao ** 2 / 8.0)
    com_construcao = replace(v, montagem=[*v.montagem, _somado(v.montagem[0], diagrama(construcao, (), d.vao, x0))])
    m_freq = max(max(m) for _x, m, _v in v.freq)
    melhor, motivo = None, "as barras de baixo não cabem na nervura: aumente a altura ou a largura dela"
    de_baixo = [r for r in _candidatos(d.secao.b_baixo, s.h / 2.0, BITOLAS_BAIXO, v, phi_t) if r.area >= as_min]
    if not de_baixo:
        raise PainelNaoAtende(motivo)
    alvo = max(msd, minimo)
    for cima in _candidatos(d.secao.b_baixo, s.h / 2.0, BITOLAS_CIMA, v, phi_t):      # dentro do estribo, da largura de baixo
        if melhor is not None and cima.area + de_baixo[0].area >= melhor[0]:
            break
        for baixo in de_baixo:
            if melhor is not None and cima.area + baixo.area >= melhor[0]:
                break
            compressao, tracao_cima = pv._niveis((baixo, cima), s.h, True), pv._niveis((baixo, cima), s.h, False)
            mrd, x = pu.flexao_simples(no_final, H, [(p + v.acima, a) for p, a in compressao], fck_final)
            if mrd < alvo:
                motivo = f"flexão: MSd = {alvo:.0f} kN·m em cada nervura não cabe na seção: aumente a altura do painel"
                continue
            util = H - baixo.prof_cg / 100.0
            if pv._x_do_momento(no_final, util, fck_final, msd, x) > pv.XD_MAX * util:
                motivo = "a linha neutra passa de 0,45·d: aumente a altura do painel"
                continue
            fcks = (d.fck_saque, d.fck_levantamento)
            if min(pu.flexao_simples(em_baixo, s.h, tracao_cima, f)[0] for f in fcks) < negativo:
                motivo = "o içamento pede mais armadura em cima"
                break
            sozinha = pu.flexao_simples(em_cima, s.h, compressao, d.fck_levantamento)[0]
            if pu.flexao_simples(em_cima, s.h, compressao, d.fck_saque)[0] < positivo or sozinha < max(positivo, na_montagem):
                motivo = f"montagem: a peça sozinha não resiste a MSd = {na_montagem:.0f} kN·m em cada nervura: aumente a altura do painel"
                continue
            wk = pv._fissuras(v, baixo, cima, m_freq)
            if wk > v.wk_lim + 1e-9:
                motivo = f"abertura de fissuras maior que {v.wk_lim:.1f} mm".replace(".", ",")
                continue
            melhor = (cima.area + baixo.area, baixo, cima, mrd, wk)
            break
    if melhor is None:
        raise PainelNaoAtende(motivo)
    _a, baixo, cima, mrd, wk = melhor
    util = s.h - baixo.prof_cg / 100.0
    ligacao = _ligacao(v, no_final, fck_final, baixo) if v.capa else None
    da_capa = ligacao.asw if ligacao else 0.0
    if da_capa > 0.0 and d.capa - d.cobrimento_capa < pe.ESTRIBO_NA_CAPA - 1e-9:
        raise PainelNaoAtende("a junta com a capa pede estribos, e a capa é fina demais para eles")
    vsd = pv.cortante_maximo(v.elu, 0.0, d.comprimento)
    sem_vc = ligacao is not None and ligacao.taxa == 0.0         # 6.3.5: sem armadura na junta, o estribo resiste ao cortante todo
    if sem_vc:
        da_capa = _asw_inteiro(vsd, H - baixo.prof_cg / 100.0)
    pontas = tuple(_acima_das_barras(p, baixo) for p in pv._pontas(com_construcao, baixo, util, phi_t, None, da_capa))
    adotado, faixas = pv._estribos(com_construcao, util, pontas, phi_min, None, ligacao)
    if sem_vc:
        adotado, faixas = _sem_vc(faixas, adotado, H - baixo.prof_cg / 100.0)
    saque = tuple(pu.flexao_simples(c, s.h, n, d.fck_saque)[0] for c, n in
                  ((em_baixo, pv._niveis((baixo, cima), s.h, False)), (em_cima, pv._niveis((baixo, cima), s.h, True))))
    etapas = pv._etapas(com_construcao, baixo, cima, em_cima, em_baixo, negativo, positivo, saque, na_montagem)
    flecha = pf.calcular(v, baixo, cima)
    mesa = _mesa(d, vsd, H - baixo.prof_cg / 100.0, v.secao.b)
    contato = _contato(d)
    conf = [Conferencia("Flexão no uso final", alvo, mrd, "kN·m", "momento mínimo" if minimo > msd else "")]
    for e in etapas:
        conf += [Conferencia(f"Flexão, {e.nome}, {onde}", a, b, "kN·m") for a, b, onde in zip(e.msd, e.mrd, ("em cima", "embaixo")) if a > 0.0]
    conf.append(_biela(d, vsd, H - baixo.prof_cg / 100.0, fck_final))
    if ligacao:
        conf.append(Conferencia("Junta com a capa", ligacao.tau_sd, ligacao.limite, "MPa",
                                "com os estribos na capa" if ligacao.taxa > 0.0 else "sem armadura na junta"))
    conf += [Conferencia("Abertura de fissuras", wk, v.wk_lim, "mm"), contato, *mesa.conferencias]
    conf.append(_flecha(flecha))
    if d.vizinho and d.capa > 0.0:
        conf.append(_junta(d, mesa))
    alca, sem_alca = _alca(d, baixo)
    return PainelArmado(d, v, baixo, cima, adotado, faixas, pontas, util, alvo, mrd, wk, etapas, ligacao, flecha, mesa, conf,
                        v.dinamico * d.peso_linear * d.comprimento / (ALCAS / 2.0), pf.avisos(flecha),
                        alca, sem_alca, _conector(d, mesa))


def _alca(d: DadosPainel, baixo) -> tuple[ai.Alca | None, str]:
    """No eixo da nervura, com as pernas deitadas logo acima das barras de baixo. O painel pendurado por duas alças em diagonal: metade do peso
    em cada uma (D-3341)."""
    s = d.secao
    topo = max(b.prof for b in baixo.barras) / 100.0 + baixo.phi / 2000.0
    desce = s.altura - topo - ALCA_ACIMA_DAS_BARRAS - ai.BITOLAS[-1] / 2000.0
    espaco = d.distancia_da_alca - ALCA_ATE_A_PONTA
    try:
        return ai.dimensionar(d.peso_linear * d.comprimento / (ALCAS / 2.0), d.fck_saque, d.angulo_do_cabo, desce, espaco), ""
    except ai.SemAlca as erro:
        return None, str(erro)


def _na_junta(d: DadosPainel) -> float:
    """kN/m de cálculo, no uso final."""
    return GAMA_ELU * max(jp.na_junta(c.g + c.q, sum(f.g + f.q for f in c.forcas), d.secao.largura, d.vao) for c in d.casos)


def _junta(d: DadosPainel, mesa: Mesa) -> Conferencia:
    resiste, dispensa = jp.resistencia_da_capa(d.capa, d.capa - d.cobrimento_capa - FOLGA_DA_TELA, nvm.area_tela(mesa.tela_capa), d.fck_capa)
    return Conferencia("Junta entre painéis, na capa", _na_junta(d), resiste, "kN/m", "até 0,15·fctd" if dispensa else "com a tela da capa")


def _conector(d: DadosPainel, mesa: Mesa) -> jp.Conector | None:
    if not d.vizinho or d.passo_do_conector <= 0.0:
        return None
    v = d.gama_montagem * jp.na_junta(GAMA * d.capa + d.carga_construcao, 0.0, d.secao.largura, d.vao)
    if d.capa <= 0.0:
        v = max(v, _na_junta(d))
    return jp.conector(v, d.secao.mesa, nvm.area_tela(mesa.tela), d.fck_levantamento, d.passo_do_conector)


def _flecha(r: pf.FlechaDaPeca) -> Conferencia:
    """A fase que mais passa do limite (ou a mais perto dele), com a contraflecha de fabricação, que vai até L/300."""
    passa = r.contraflecha > 0.0
    pior = max(r.fases, key=lambda f: f.flecha - f.limite if passa else f.flecha / f.limite)
    folga = min(r.contraflecha, r.vao / pf.DEN_FABRICACAO)
    obs = f"contraflecha de {folga * 100:.1f} cm".replace(".", ",") if passa else ""
    return Conferencia(f"Flecha, {pior.nome}", pior.flecha * 100.0, (pior.limite + folga) * 100.0, "cm", obs)


def _somado(a, b):
    """Dois diagramas nos mesmos pontos."""
    return a[0], [p + q for p, q in zip(a[1], b[1])], [p + q for p, q in zip(a[2], b[2])]


def _asw_inteiro(vsd: float, util: float) -> float:
    """cm²/m de estribo para o cortante todo, sem a parcela do concreto."""
    return vsd / (0.9 * util * pe.FYD * 1000.0) * 1e4


def _sem_vc(faixas, phi_min: float, util: float) -> tuple[float, list[pv.FaixaEstribo]]:
    pedidos = [max(f.asw, _asw_inteiro(f.vsd, util)) for f in faixas]
    for phi in pv.BITOLAS_ESTRIBO:
        if phi < phi_min - 1e-9:
            continue
        passos = [pv._espacamento(asw, phi, f.espacamento_cm) for asw, f in zip(pedidos, faixas)]
        if all(passos):
            return phi, [replace(f, asw=asw, espacamento_cm=p, quantidade=math.ceil((f.s1 - f.s0) * 100.0 / p - 1e-6))
                         for f, asw, p in zip(faixas, pedidos, passos)]
    raise PainelNaoAtende("os estribos da nervura não cabem com 2 ramos: aumente a altura do painel")


def _acima_das_barras(ponta, baixo):
    """Os laços do tirante e da costura sobem até passar de todas as camadas de barras (a ponta da viga só conta a primeira)."""
    if baixo.camadas < 2:
        return ponta
    topo = max(b.prof for b in baixo.barras) / 100.0 + baixo.phi / 2000.0
    sobe = topo + ENTRE_LACO_E_BARRA + ponta.tirante.phi / 2000.0 - ponta.tirante.y[0]
    if sobe <= 0.0:
        return ponta
    d = ponta.dados
    tirante = replace(ponta.tirante, y=tuple(y + sobe for y in ponta.tirante.y))
    limite = d.h - d.cobrimento - d.estribo_mm / 1000.0 - ponta.costura.phi / 2000.0
    passo = min(ponta.costura.y[0] - ponta.tirante.y[-1], (limite - tirante.y[-1]) / ponta.costura.camadas)
    if tirante.y[-1] > d.h / 2.0 or passo < pt.S_LACO_MIN - 1e-9:
        raise PainelNaoAtende("os laços da ponta não cabem acima das barras da nervura: aumente a altura ou a largura dela")
    return replace(ponta, tirante=tirante, costura=replace(ponta.costura, y=tuple(tirante.y[-1] + passo * (k + 1) for k in range(ponta.costura.camadas))))


def _ligacao(v: pv.DadosViga, no_final, fck: float, baixo) -> pe.LigacaoComCapa:
    """A junta em toda a mesa colaborante (NBR 9062, 6.3.3): a compressão da capa no maior momento, até o momento nulo."""
    util, pior = v.altura - baixo.prof_cg / 100.0, None
    for xs, ms, _vs in v.elu:
        m, av = pe.distancia_ao_momento_nulo(xs, ms, v.comprimento)
        x = pv._x_do_momento(no_final, util, fck, m, util)
        area = no_final(min(pu.LAMBDA * x, v.capa.altura))[0]
        r = pe.ligar(area * 0.85 * min(fck, 50.0) / anc.GAMA_C * 1000.0, av, v.capa.contato(v.secao.cima), fck)
        pior = r if pior is None or r.tau_sd > pior.tau_sd else pior
    if not pior.atende:
        raise PainelNaoAtende(f"junta com a capa: τSd = {pior.tau_sd:.2f} MPa, maior que 0,25·fcd = {pior.limite:.2f} MPa")
    return pior


def _biela(d: DadosPainel, vsd: float, util: float, fck: float) -> Conferencia:
    _asw, vrd2 = pe.estribo_do_cortante(vsd, d.secao.b_baixo, util, fck)
    return Conferencia("Cortante, biela da nervura", vsd, vrd2, "kN")


def reacao_em_servico(d: DadosPainel) -> float:
    """kN em cada nervura, com a ponta que passa do eixo do apoio."""
    maior = 0.0
    for c in d.casos:
        q = d.peso_linear / 2.0 + (GAMA * d.capa + c.g + c.q) * d.secao.largura / 2.0
        no_vao = max(max(abs(x) for x in diagrama(q, na_nervura(c, k, 1.0, 1.0), d.vao, 0.0)[2]) for k in (0, 1))
        maior = max(maior, q * (d.comprimento - d.vao) / 2.0 + no_vao)
    return maior


def _contato(d: DadosPainel) -> Conferencia:
    """A almofada simples embaixo de cada nervura, com a reação em serviço."""
    s, reacao = d.secao, reacao_em_servico(d)
    a, b = d.apoio - BORDA_ALMOFADA, s.b_baixo - 2.0 * LADO_ALMOFADA
    sigma = reacao / (a * b) / 1000.0 if a > 0.0 and b > 0.0 else math.inf
    return Conferencia("Almofada de apoio", sigma, SIGMA_ALMOFADA, "MPa",
                       f"{a * 100:.0f} × {b * 100:.0f} cm" if a > 0.0 and b > 0.0 else SEM_ALMOFADA)


# --- mesa -------------------------------------------------------------------------------------------
def aco_da_faixa(md: float, d: float, fck: float) -> float:
    """cm²/m de tela para `md` (kN·m/m), com o bloco retangular (NBR 6118, 17.2.2)."""
    if md <= 0.0:
        return 0.0
    fc = 0.85 * fck / anc.GAMA_C * 1000.0
    k = 1.0 - 2.0 * md / (fc * d * d)
    x = (1.0 - math.sqrt(k)) * d / pu.LAMBDA if k > 0.0 else math.inf
    if x > pv.XD_MAX * d:
        raise PainelNaoAtende(f"a mesa não resiste a {md:.1f} kN·m/m: aumente a espessura dela ou a da capa".replace(".", ",", 1))
    return md / (FYD_TELA * 1000.0 * (d - pu.LAMBDA * x / 2.0)) * 1e4


def _largura_da_faixa(a: float, li: float | None, espessura: float, em_cima: bool) -> float:
    """m de laje armada numa direção que leva a carga concentrada a `a` da nervura mais perto (NBR 6118:1980, 3.3.2.5; D-3342), com a carga já
    espalhada pela `espessura`: 1,5·a no balanço (`li` None); no vão, 2·a·(1 − a/l) embaixo e metade de a·(2 − a/l) em cima e no cortante."""
    if li is None:
        return espessura + 1.5 * a
    return espessura + (a * (2.0 - a / li) / 2.0 if em_cima else 2.0 * a * (1.0 - a / li))


def _transversais(d: DadosPainel, uniforme: float, espessura: float) -> tuple[float, float, float]:
    """(M em cima, M embaixo, V) por metro, com a carga `uniforme` (kN/m²) e, só no uso final, as concentradas; tudo de cálculo."""
    s = d.secao
    lb, li = s.balanco, s.livre
    acima, abaixo, corte = max(uniforme * lb ** 2 / 2.0, uniforme * li ** 2 / 12.0), uniforme * li ** 2 / 8.0, uniforme * max(lb, li / 2.0)
    # efeito → [(início e fim da faixa no vão, valor por metro)]
    pontuais: dict[tuple, list] = {}
    x0 = (d.comprimento - d.vao) / 2.0

    def por(onde, f, larga, valor):
        de, ate = max(f.s - larga / 2.0, -x0), min(f.s + larga / 2.0, d.vao + x0)      # a faixa acaba na ponta da peça
        if valor > 0.0:
            pontuais.setdefault(onde, []).append((de, ate, valor / max(ate - de, espessura / 2.0)))
    e0, e1 = s.nervuras
    for f in d.forcas:
        p, face_0, face_1 = GAMA_ELU * (f.g + f.q), e0 + s.b_cima / 2.0, e1 - s.b_cima / 2.0
        if f.y < e0 - s.b_cima / 2.0 or f.y > e1 + s.b_cima / 2.0:
            a = e0 - s.b_cima / 2.0 - f.y if f.y < e0 else f.y - e1 - s.b_cima / 2.0
            larga, lado = _largura_da_faixa(a, None, espessura, True), int(f.y > e1)
            por((0, "balanço", lado), f, larga, p * a)
            por((2, "balanço", lado), f, larga, p)
        elif face_0 < f.y < face_1:
            a = f.y - face_0
            c, perto = li - a, min(a, li - a)
            em_cima, embaixo = (_largura_da_faixa(perto, li, espessura, x) for x in (True, False))
            por((0, "vão", 0), f, em_cima, p * a * c * c / li ** 2)
            por((0, "vão", 1), f, em_cima, p * a * a * c / li ** 2)
            por((1, "vão", 0), f, embaixo, p * a * c / li)
            por((2, "vão", 0), f, em_cima, p * c / li)
            por((2, "vão", 1), f, em_cima, p * a / li)
    extra = [0.0, 0.0, 0.0]
    for (k, *_onde), lista in pontuais.items():
        for inicio in {x[0] for x in lista}:                      # a soma só cresce onde uma faixa começa
            extra[k] = max(extra[k], sum(v for de, ate, v in lista if de <= inicio + 1e-9 < ate))
    return acima + extra[0], abaixo + extra[1], corte + extra[2]


def _tela(as_nec: float, onde: str) -> str:
    for nome in sorted(nvm.TELAS_Q, key=nvm.area_tela):
        if nvm.area_tela(nome) >= as_nec - 1e-9:
            return nome
    raise PainelNaoAtende(f"a tela {onde} pede {as_nec:.2f} cm²/m, mais que a maior tela: aumente a espessura".replace(".", ",", 1))


def _mesa(d: DadosPainel, vsd: float, util: float, bf: float) -> Mesa:
    s, total = d.secao, d.secao.mesa + d.capa
    fraco = min(d.fck, d.fck_capa) if d.capa > 0.0 else d.fck
    # sozinha, com a capa fresca: a tela no meio serve aos dois sentidos
    q0 = d.gama_montagem * (GAMA * total + d.carga_construcao)
    n0, p0, v0 = _transversais(replace(d, forcas=()), q0, s.mesa)
    centro = s.mesa / 2.0
    # a mínima é a da espessura que resiste no fim, em cada face, com o concreto dela (tabelas 17.3 e 19.1)
    as_mesa = max(aco_da_faixa(max(n0, p0), centro, d.fck_levantamento), rho_min_tabela(d.fck) * total * 1e4)
    # junto com a capa
    n1, p1, v1 = map(max, zip(*(_transversais(c, GAMA_ELU * (GAMA * total + c.g + c.q), total) for c in d.casos)))
    n1 *= max(1.0, 1.95 - 5.0 * max(total, 0.10))                 # γn do balanço com menos de 19 cm (13.2.4.1)
    d_pos = d.capa + centro
    d_neg = total - d.cobrimento_capa - FOLGA_DA_TELA if d.capa > 0.0 else centro
    as_mesa = max(as_mesa, aco_da_faixa(p1, d_pos, fraco))
    as_neg = aco_da_faixa(n1, d_neg, fraco)
    as_capa = max(as_neg, rho_min_tabela(d.fck_capa) * total * 1e4) if d.capa > 0.0 else 0.0
    if d.capa <= 0.0:
        as_mesa = max(as_mesa, as_neg)
    # costura entre a mesa e a alma: a parcela da compressão que passa para a aba mais larga
    aba = max(min(0.1 * d.vao, s.balanco), min(0.1 * d.vao, s.livre / 2.0))      # a mais larga: no painel cortado, a de dentro
    fluxo = vsd / (0.9 * util) * aba / bf                         # kN/m
    tau, tau2 = fluxo / total / 1000.0, 0.27 * (1.0 - fraco / 250.0) * fraco / anc.GAMA_C
    costura = max(fluxo / (pe.FYD * 1000.0) * 1e4, COSTURA_MINIMA)
    tela, tela_capa = _tela(as_mesa, "da mesa"), _tela(as_capa, "da capa") if d.capa > 0.0 else ""
    while nvm.area_tela(tela) + (nvm.area_tela(tela_capa) if tela_capa else 0.0) < costura - 1e-9:
        tela = _tela(nvm.area_tela(tela) + 1e-6, "da mesa")       # a de fábrica atravessa a nervura inteira
    a_mesa, a_capa = nvm.area_tela(tela), nvm.area_tela(tela_capa) if tela_capa else nvm.area_tela(tela)
    conf = [Conferencia("Mesa sozinha, com a capa fresca", max(n0, p0), _mrd_faixa(a_mesa, centro, d.fck_levantamento), "kN·m/m"),
            Conferencia("Mesa, uso final, em cima", n1, _mrd_faixa(a_capa, d_neg, fraco), "kN·m/m"),
            Conferencia("Mesa, uso final, embaixo", p1, _mrd_faixa(a_mesa, d_pos, fraco), "kN·m/m"),
            Conferencia("Cortante da mesa sozinha", v0, vrd1(1.0, centro, a_mesa, d.fck_levantamento), "kN/m"),
            Conferencia("Cortante da mesa, uso final", v1, vrd1(1.0, d_neg, a_capa, fraco), "kN/m"),
            Conferencia("Ligação entre mesa e nervura", tau, tau2, "MPa")]
    return Mesa(tela, tela_capa, as_mesa, as_capa, costura, tau, conf)


def _mrd_faixa(area: float, d: float, fck: float) -> float:
    f = area * 1e-4 * FYD_TELA * 1000.0
    return f * (d - f / (2.0 * 0.85 * fck / anc.GAMA_C * 1000.0))
