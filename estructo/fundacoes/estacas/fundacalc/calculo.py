"""Capacidade de carga de estacas: Aoki-Velloso, Décourt-Quaresma, NBR 6122 e NBR 6118, com
efeito de grupo opcional (Converse-Labarre e ruptura em bloco de Terzaghi & Peck).

Unidades internas: m, kN, kPa. Dimensões da seção entram em cm e a armadura em cm².

Convenção do perfil: o N medido na profundidade zᵢ representa o trecho (zᵢ₋₁, zᵢ], com z₀ = 0.
O solo de cada trecho é o da camada que contém o ponto médio do trecho.
"""

import math
from dataclasses import dataclass, field, replace

from estructo.normas import materiais_6118 as mt

from . import parametros as pm

TOL = 1e-9
ESPACAMENTO_PADRAO_D = 2.5   # espaçamento entre eixos do grupo, em diâmetros, quando não informado


def _g(v: float) -> str:
    return f"{v:g}".replace(".", ",")


class ErroEntrada(ValueError):
    """Dados de entrada que impedem o cálculo (mensagem pronta para o usuário)."""


@dataclass
class Camada:
    topo: float
    base: float
    solo: str
    descricao: str = ""


@dataclass
class LeituraSPT:
    z: float
    n: float


@dataclass
class Estaca:
    tipo: str
    dimensao_cm: float            # Ø (circular) ou lado (quadrada)
    ponta: float                  # profundidade da ponta (m)
    topo: float = 0.0             # profundidade do topo / cota de arrasamento (m)
    d_interno_cm: float = 0.0     # pré-moldada circular vazada
    as_cm2: float = 0.0           # armadura longitudinal
    carga_fabricante: float | None = None  # kN (pré-moldadas)
    carga_projeto: float | None = None     # kN
    fck: float | None = None               # MPa do concreto; None = fck mínimo do tipo
    arranjo: str = pm.ISOLADA              # bloco típico (efeito de grupo), pm.ARRANJOS
    espacamento: float | None = None       # m entre eixos de estacas vizinhas; None = 2,5·D
    volume_base: float | None = None       # litros: base alargada da Franki (None = sem base)
    ponta_pct: float = 100.0               # % da resistência de ponta calculada adotada pelo projetista


@dataclass
class Geometria:
    forma: str
    d: float      # m
    ap: float     # m² (ponta, seção cheia; na Franki com base, a área da base)
    u: float      # m
    ac: float     # m² (área de concreto)
    comprimento: float
    d_ponta: float = 0.0   # m: diâmetro (ou lado) da ponta; Franki com base: diâmetro da base

    def __post_init__(self):
        self.d_ponta = self.d_ponta or self.d

    @property
    def base_alargada(self) -> bool:
        return self.d_ponta > self.d + TOL


def diametro_base_franki(volume_l: float) -> float:
    """Diâmetro (m) da base alargada da Franki, tomada como esfera de volume V: ∛(6V/π)."""
    return (6 * volume_l / 1000 / math.pi) ** (1 / 3)


@dataclass
class Trecho:
    indice: int
    z_sup: float
    z_inf: float
    n: float
    solo: str

    @property
    def espessura(self) -> float:
        return self.z_inf - self.z_sup


@dataclass
class LinhaFuste:
    trecho: Trecho
    dl: float
    n_calc: float
    coef1: float    # Aoki: K (kPa) · Décourt: β
    coef2: float    # Aoki: α (fração) · Décourt: incluído na média (1) ou não (0)
    rl: float       # kPa (Aoki)
    delta_r: float  # kN (Aoki)


@dataclass
class ResultadoAoki:
    F1: float
    F2: float
    np: float
    solo_ponta: str
    K_ponta: float
    rp: float
    Rp: float
    linhas: list[LinhaFuste]
    Rl: float
    R: float
    padm_fs: float
    padm_ponta: float | None
    padm: float
    criterio: str
    Rp_calculado: float  # antes da limitação da ponta
    limite_rp: str = ""  # critério que limitou a ponta ("" se nenhum)


@dataclass
class ResultadoDecourt:
    indices_ponta: list[int]
    valores_ponta: list[float]
    np: float
    solo_ponta: str
    C: float
    alfa: float
    rp: float
    Rp: float
    linhas: list[LinhaFuste]
    nl: float
    beta: float
    rl: float
    Rl: float
    R: float
    padm_fs: float
    padm_dq: float | None
    padm_ponta: float | None
    padm: float
    criterio: str
    Rp_calculado: float  # antes da limitação da ponta
    L: float             # comprimento do fuste com atrito
    limite_rp: str = ""


@dataclass
class ResultadoTeixeira:
    indices_ponta: list[int]   # trechos entre 4D acima e 1D abaixo da ponta
    valores_ponta: list[float]
    np: float
    solo_ponta: str
    solo_tx: str               # solo de Teixeira correspondente
    grupo: str                 # grupo de estaca de Teixeira (pm.GRUPOS_TX)
    alfa: float                # kPa
    beta: float                # kPa
    rp: float                  # kPa, α·Np
    Rp: float
    linhas: list[LinhaFuste]   # coef1 = N limitado usado em Nl
    nl: float
    rl: float                  # kPa, β·Nl
    Rl: float
    L: float
    R: float
    padm_fs: float
    padm_tx: float | None      # escavadas: Rp/4 + Rl/1,5
    padm_ponta: float | None
    padm: float
    criterio: str
    Rp_calculado: float
    limite_rp: str = ""


@dataclass
class ResultadoTracao:
    fator: float        # fração do atrito lateral de compressão
    peso: float         # kN: peso próprio somado (0 se não considerado)
    Rl_aoki: float      # kN: k·Rl
    Rl_decourt: float
    padm_aoki: float
    padm_decourt: float
    padm: float         # geotécnica, pelo mesmo critério da compressão (no grupo, por estaca)
    criterio: str
    grupo: bool = False  # Padm reduzida pelo arrancamento do bloco (efeito de grupo)
    Rl_teixeira: float = 0.0
    padm_teixeira: float | None = None   # None: Teixeira desligado


@dataclass
class ResultadoEstrutural:
    fck: float
    gama_c: float
    gama_f: float
    fyd: float
    ac: float
    as_m2: float
    nd: float
    padm: float
    fabricante: bool
    sigma_lim: float
    fck_concreto: float = 0.0   # informado (ou mínimo do tipo)
    fck_max: float = 0.0        # classe de referência (NBR 6122:2022, Tabela 4)
    sigma: float = 0.0
    precisa_armar: bool = False


@dataclass
class ResultadoSapata:
    """Sapata hipotética do grupo (NBR 6122:2022, 8.3, Figura 6)."""
    topo_suporte: float      # m, topo da camada de suporte (ou o topo da estaca)
    f: float                 # m, embutimento na camada de suporte
    df: float                # m, cota de apoio da sapata = ponta − f/3
    B: float                 # m, largura (contorno do grupo)
    L: float                 # m, comprimento equivalente (área real / B)
    area: float              # m²
    solo: str                # solo sob a sapata
    drenada: bool            # areias (drenada, φ') ou argilas (não drenada, su)
    n_b: float               # NSPT médio entre Df e Df + B
    q: float                 # kPa, tensão vertical na cota de apoio (efetiva na drenada)
    na: float | None         # m, nível d'água informado (None: adotado na superfície)
    su: float = 0.0          # kPa
    phi: float = 0.0         # graus
    Nc: float = 0.0          # argilas: Skempton (com a profundidade e a forma)
    Nq: float = 0.0
    Ngama: float = 0.0
    sq: float = 1.0
    sgama: float = 1.0
    dq: float = 1.0          # fator de profundidade (Hansen/Vesic)
    gama_ef: float = 0.0     # kN/m³ abaixo da base
    qult_liq: float = 0.0    # kPa, capacidade de carga líquida (qult − q)
    padm: float = 0.0        # kN, grupo inteiro: qult_liq·área/FS


@dataclass
class ResultadoGrupo:
    arranjo: str
    n: int
    s: float                 # m, entre eixos de estacas vizinhas
    posicoes: list[tuple[float, float]]   # m
    pares: int               # pares de estacas vizinhas (à distância s)
    theta: float             # graus, arctg(D/s)
    eta: float               # eficiência de Converse-Labarre
    perimetro: float         # m, do bloco envolvente
    area: float              # m², da base do bloco envolvente
    Rl_aoki: float           # kN, bloco (Terzaghi & Peck)
    Rp_aoki: float
    Rl_decourt: float
    Rp_decourt: float
    padm_bloco_aoki: float   # kN, R/FS do bloco
    padm_bloco_decourt: float
    padm_bloco: float        # pelo critério entre métodos
    padm_isolada: float      # kN, geotécnica da estaca isolada
    padm_eficiencia: float   # kN, η·n·Padm isolada (grupo inteiro)
    padm_grupo: float        # kN, menor entre eficiência e bloco (grupo inteiro)
    ruptura_grupo: float     # kN, idem na ruptura (grupo inteiro)
    governa: str             # "eficiência" ou "ruptura em bloco"
    area_fuste: float = 0.0  # m², do bloco com a seção do fuste (prisma de solo na tração)
    # tração do grupo (kN, grupo inteiro), preenchida por tracao_grupo
    tracao_isolada: float = 0.0          # Padm à tração de uma estaca isolada
    peso_bloco: float = 0.0              # solo + estacas (0 sem peso próprio)
    tracao_bloco_aoki: float = 0.0
    tracao_bloco_decourt: float = 0.0
    tracao_bloco: float = 0.0
    tracao_grupo: float = 0.0
    governa_tracao: str = ""
    # Teixeira no bloco (0 / None: método desligado)
    Rl_teixeira: float = 0.0
    Rp_teixeira: float = 0.0
    padm_bloco_teixeira: float | None = None
    tracao_bloco_teixeira: float | None = None
    sapata: ResultadoSapata | None = None   # NBR 6122:2022, 8.3

    @property
    def padm_por_estaca(self) -> float:
        return self.padm_grupo / self.n

    @property
    def tracao_por_estaca(self) -> float:
        return self.tracao_grupo / self.n


@dataclass
class Resultado:
    estaca: Estaca
    geometria: Geometria
    trechos: list[Trecho]
    aoki: ResultadoAoki
    decourt: ResultadoDecourt
    estrutural: ResultadoEstrutural
    teixeira: ResultadoTeixeira | None   # None: método desligado nos Critérios
    padm_geotecnica: float
    padm_final: float
    governante: str
    taxa: float | None
    ruptura_geotecnica: float  # R do método adotado (ou média dos R), por estaca
    tracao: ResultadoTracao
    avisos: list[str] = field(default_factory=list)
    grupo: ResultadoGrupo | None = None
    # ponta em rocha: a camada de rocha em que a ponta se apoia ou está embutida (ponta com
    # N = Nmáx e os coeficientes do solo equivalente, limitada a Rp ≤ Rl)
    rocha: Camada | None = None
    # ponta informada, quando limitada ao topo da rocha sã (tipo que não penetra rocha sã)
    ponta_informada: float | None = None
    # o método escolhido em `Parametros.criterio_final`; "" quando vale o menor ou a média
    metodo_unico: str = ""

    @property
    def ponta_calculo(self) -> float:
        return self.estaca.ponta

    @property
    def atende(self) -> bool | None:
        return None if self.taxa is None else self.taxa <= 1.0 + 1e-9


# ---------------------------------------------------------------- entrada


def geometria(estaca: Estaca) -> Geometria:
    d = estaca.dimensao_cm / 100
    if d <= 0:
        raise ErroEntrada("Informe o diâmetro (ou lado) da estaca.")
    comprimento = estaca.ponta - estaca.topo
    if comprimento <= 0:
        raise ErroEntrada("A profundidade da ponta deve ser maior que a do topo da estaca.")
    if estaca.tipo in pm.QUADRADAS:
        ap = ac = d * d
        return Geometria("quadrada", d, ap, 4 * d, ac, comprimento)
    ap = math.pi * d * d / 4
    ac = ap
    if estaca.tipo == pm.PM_CIRCULAR and estaca.d_interno_cm > 0:
        di = estaca.d_interno_cm / 100
        if di >= d:
            raise ErroEntrada("O diâmetro interno deve ser menor que o externo.")
        ac = ap - math.pi * di * di / 4
    if estaca.tipo == pm.FRANKI and estaca.volume_base and estaca.volume_base > 0:
        db = diametro_base_franki(estaca.volume_base)
        if db > d:
            return Geometria("circular", d, math.pi * db * db / 4, math.pi * d, ac, comprimento,
                             db)
    return Geometria("circular", d, ap, math.pi * d, ac, comprimento)


def montar_trechos(leituras: list[LeituraSPT], camadas: list[Camada],
                   par: pm.Parametros, avisos: list[str] | None = None) -> list[Trecho]:
    """Trechos do SPT com o solo de cada um. Abaixo da última camada, vale a última camada
    (estendida até o fim da sondagem, com aviso)."""
    if not leituras:
        raise ErroEntrada("Informe os valores de NSPT da sondagem.")
    if not camadas:
        raise ErroEntrada("Informe as camadas de solo da sondagem.")
    leituras = sorted(leituras, key=lambda l: l.z)
    for a, b in zip(leituras, leituras[1:]):
        if b.z - a.z < TOL:
            raise ErroEntrada(f"Profundidade repetida no SPT: {_g(a.z)} m.")
    for c in camadas:
        if c.base <= c.topo:
            raise ErroEntrada(f"Camada com base ({_g(c.base)} m) acima do topo ({_g(c.topo)} m).")
        if c.solo not in par.solos and c.solo not in pm.ROCHAS:
            raise ErroEntrada(f"Tipo de solo desconhecido: {c.solo!r}.")
    ultima = max(camadas, key=lambda c: c.base)
    trechos, z_ant, estendida = [], 0.0, False
    for i, l in enumerate(leituras):
        if l.z <= 0 or l.n < 0:
            raise ErroEntrada("As profundidades do SPT devem ser positivas e N ≥ 0.")
        meio = (z_ant + l.z) / 2
        camada = next((c for c in camadas if c.topo - TOL <= meio <= c.base + TOL), None)
        if camada is None and meio > ultima.base:
            camada, estendida = ultima, True
        if camada is None:
            raise ErroEntrada(f"Não há camada de solo definida na profundidade {_g(meio)} m "
                              f"(trecho de {_g(z_ant)} a {_g(l.z)} m).")
        trechos.append(Trecho(i, z_ant, l.z, l.n, camada.solo))
        z_ant = l.z
    if estendida and avisos is not None:
        avisos.append(f"As camadas de solo terminam a {_g(ultima.base)} m e a sondagem vai até "
                      f"{_g(leituras[-1].z)} m: a última camada ({ultima.solo.lower()}) foi "
                      "estendida até o fim da sondagem.")
    return trechos


def indice_ponta(trechos: list[Trecho], ponta: float) -> int:
    for t in trechos:
        if t.z_sup < ponta <= t.z_inf + TOL:
            return t.indice
    raise ErroEntrada(f"A ponta da estaca ({_g(ponta)} m) está abaixo da última cota do SPT "
                      f"({_g(trechos[-1].z_inf)} m).")


def trechos_fuste(trechos: list[Trecho], topo: float, ponta: float) -> list[tuple[Trecho, float]]:
    """Trechos do SPT atravessados pelo fuste com atrito, com o comprimento efetivo de cada um.
    Trechos de rocha sã (pelo ponto médio) não entram: sem atrito na rocha sã. Os de rocha
    alterada entram com o solo equivalente e N = Nmáx (solo_calculo, n_calculo)."""
    saida = []
    for t in trechos:
        dl = min(t.z_inf, ponta) - max(t.z_sup, topo)
        if dl > TOL and t.solo != pm.ROCHA_SA:
            saida.append((t, dl))
    return saida


def solo_calculo(t: Trecho, par: pm.Parametros) -> str:
    """Solo cujos coeficientes valem no trecho: o equivalente, se o trecho é de rocha."""
    return solo_equivalente(t.solo, par) if t.solo in pm.ROCHAS else t.solo


def trecho_atrito(trechos: list[Trecho], t: Trecho, par: pm.Parametros) -> Trecho:
    """O trecho com o NSPT do atrito por trecho. Com a leitura representando o metro abaixo
    dela (par.leitura_spt_atrito), o trecho de z − 1 a z leva a leitura de z − 1 m (o primeiro
    trecho, sem leitura acima, fica com a sua)."""
    if par.leitura_spt_atrito != pm.SPT_ABAIXO or t.indice == 0:
        return t
    return replace(t, n=trechos[t.indice - 1].n)


def n_calculo(t: Trecho, limite: float) -> float:
    """N do trecho, limitado; na rocha, o próprio limite (N = Nmáx)."""
    return limite if t.solo in pm.ROCHAS else min(t.n, limite)


# ---------------------------------------------------------------- métodos


def anexo_j(par: pm.Parametros, tipo: str) -> bool:
    """Escavada com fluido com os procedimentos especiais do Anexo J assegurados: pela NBR
    6122:2022 (8.2.1.2), Rp = valor calculado, sem o limite Rp ≤ Rl."""
    return tipo == pm.ESC_FLUIDO and bool(par.anexo_j_fluido)


def ponta_nbr(par: pm.Parametros, tipo: str) -> bool:
    """A limitação da ponta da NBR 6122:2022 (8.2.1.2) vale para o tipo: obrigatória na hélice e
    na escavada com fluido (salvo Anexo J); nos demais, se marcada nos Critérios (extensão a
    favor da segurança)."""
    if anexo_j(par, tipo):
        return False
    return tipo in pm.PONTA_NBR or bool(par.tipos[tipo].get("limite_ponta"))


def ref_ponta(tipo: str) -> str:
    """Referência da regra da ponta: a norma (hélice e escavada com fluido) ou a extensão dela
    aos demais tipos marcados."""
    return ("NBR 6122:2022, 8.2.1.2" if tipo in pm.PONTA_NBR
            else "regra da NBR 6122:2022, 8.2.1.2, estendida a favor da segurança")


def ponta_escavada_desprezada(par: pm.Parametros, tipo: str) -> bool:
    """Escavada com ou sem fluido sem a opção de considerar a ponta (padrão): Rp = 0."""
    return tipo in pm.ESCAVADAS and not par.ponta_escavadas


def sem_contato_ponta(par: pm.Parametros, tipo: str) -> bool:
    """Resistência de ponta nula: contato efetivo da ponta não garantido pelo executor (NBR
    6122:2022) ou escavada sem a ponta considerada (Critérios)."""
    return (ponta_nbr(par, tipo) and not par.contato_ponta) or ponta_escavada_desprezada(par, tipo)


def sem_contato(par: pm.Parametros, tipo: str) -> str:
    if ponta_escavada_desprezada(par, tipo):
        return "Rp = 0: ponta não considerada nas escavadas (Critérios)"
    return f"Rp = 0: contato da ponta não garantido ({ref_ponta(tipo)})"


def fracao_ponta(estaca: Estaca) -> float:
    """Fração da resistência de ponta calculada que o projetista adota (0 a 1)."""
    return min(max(estaca.ponta_pct, 0.0), 100.0) / 100


def _adotar_ponta(par: pm.Parametros, estaca: Estaca, rp: float, rl: float,
                  ponta_rocha: str | None) -> tuple[float, str]:
    """Rp adotado e o critério que o definiu ("" se o valor calculado inteiro): a parcela
    escolhida pelo projetista (% do calculado) e os limites de _limitar_ponta — vale o menor."""
    f = fracao_ponta(estaca)
    if f < 1 - 1e-9:
        reduzido = rp * f
        limitado, criterio = _limitar_ponta(par, estaca.tipo, rp, rl, ponta_rocha)
        if criterio and limitado < reduzido - TOL:
            return limitado, criterio
        texto = f"Rp = {_g(round(f * 100, 1))} % do calculado (critério do projetista)"
        # o limite que não governou fica citado (o efeito de grupo reaplica o da rocha)
        return reduzido, texto + (f"; {criterio} atendido" if criterio else "")
    return _limitar_ponta(par, estaca.tipo, rp, rl, ponta_rocha)


def _limitar_ponta(par: pm.Parametros, tipo: str, rp: float, rl: float,
                   ponta_rocha: str | None) -> tuple[float, str]:
    """Rp adotado e o critério que o limitou ("" se nenhum): Rp ≤ k·Rl da NBR 6122:2022 (tipos
    em que vale) e Rp ≤ Rl na ponta em rocha (qualquer tipo) — vale o menor."""
    opcoes = []
    if ponta_nbr(par, tipo):
        opcoes.append((par.fator_ponta_nbr * rl,
                       f"Rp ≤ {_g(par.fator_ponta_nbr)}·Rl ({ref_ponta(tipo)})"))
    if ponta_rocha:
        opcoes.append((rl, "Rp ≤ Rl (ponta em rocha)"))
    limite = min(opcoes, key=lambda o: o[0], default=None)
    if limite is not None and limite[0] < rp - TOL:
        return limite
    return rp, ""


def n_ponta(trechos: list[Trecho], k: int, ponta: float, limite: float) -> float:
    """N da ponta: a leitura do trecho da ponta; com a ponta entre duas leituras (fora da cota
    de uma leitura), a menor entre ela e a leitura de cima (a de baixo foi feita abaixo da
    ponta)."""
    n = n_calculo(trechos[k], limite)
    if k > 0 and ponta < trechos[k].z_inf - TOL:
        n = min(n, n_calculo(trechos[k - 1], limite))
    return n


def inicio_atrito(estaca: Estaca, par: pm.Parametros) -> float:
    return estaca.topo + max(par.comprimento_sem_atrito, 0.0)


def fim_atrito(estaca: Estaca, camadas: list[Camada] | None = None) -> float:
    """Até onde vai o atrito: a ponta, ou o topo da primeira rocha sã acima dela (sem atrito
    na rocha sã)."""
    sas = [c.topo for c in camadas or [] if c.solo == pm.ROCHA_SA
           and estaca.topo < c.topo < estaca.ponta]
    return min(sas, default=estaca.ponta)


def aoki_velloso(estaca: Estaca, geo: Geometria, trechos: list[Trecho],
                 par: pm.Parametros, ponta_rocha: str | None = None,
                 fim: float | None = None) -> ResultadoAoki:
    """ponta_rocha: solo equivalente da rocha em que a ponta se apoia ou está embutida — ponta
    com N = Nmáx, limitada a Rp ≤ Rl. fim: fim do atrito (padrão: a ponta)."""
    fim = estaca.ponta if fim is None else fim
    F1, F2 = par.fatores_aoki(estaca.tipo, geo.d)
    linhas = []
    for t, dl in trechos_fuste(trechos, inicio_atrito(estaca, par), fim):
        t = trecho_atrito(trechos, t, par)
        solo = par.solos[solo_calculo(t, par)]
        K, alfa = solo["K"] * 1000, solo["alfa"] / 100
        n = n_calculo(t, par.n_max)
        rl = alfa * K * n / F2
        linhas.append(LinhaFuste(t, dl, n, K, alfa, rl, geo.u * rl * dl))
    rl_total = sum(l.delta_r for l in linhas)

    k = indice_ponta(trechos, estaca.ponta)
    tp = trechos[k]
    # trecho da ponta classificado como rocha (pelo ponto médio) com a ponta um pouco acima do
    # topo da rocha: solo equivalente e N = Nmáx, como no atrito
    solo_p = ponta_rocha or solo_calculo(tp, par)
    np_ = par.n_max if ponta_rocha else n_ponta(trechos, k, estaca.ponta, par.n_max)
    K_p = par.solos[solo_p]["K"] * 1000
    rp = 0.0 if sem_contato_ponta(par, estaca.tipo) else K_p * np_ / F1
    Rp_calc = rp * geo.ap
    Rp, limite = _adotar_ponta(par, estaca, Rp_calc, rl_total, ponta_rocha)
    if sem_contato_ponta(par, estaca.tipo):
        limite = sem_contato(par, estaca.tipo)
    R = Rp + rl_total
    padm_fs = R / par.fs_global
    return ResultadoAoki(F1, F2, np_, solo_p, K_p, rp, Rp, linhas, rl_total, R, padm_fs,
                         None, padm_fs, "R / FS", Rp_calc, limite)


def decourt_quaresma(estaca: Estaca, geo: Geometria, trechos: list[Trecho],
                     par: pm.Parametros, avisos: list[str],
                     ponta_rocha: str | None = None,
                     fim: float | None = None) -> ResultadoDecourt:
    """ponta_rocha: solo equivalente da rocha na ponta — N = Nmáx na ponta (e nos trechos de
    rocha vizinhos; abaixo da última leitura, a rocha continua), C e α do solo equivalente, sem
    limitada a Rp ≤ Rl."""
    k = indice_ponta(trechos, estaca.ponta)
    indices = [i for i in (k - 1, k, k + 1) if 0 <= i < len(trechos)]
    n_na_ponta = par.n_max if ponta_rocha else n_ponta(trechos, k, estaca.ponta, par.n_max)
    valores = [n_na_ponta if i == k else n_calculo(trechos[i], par.n_max) for i in indices]
    if k + 1 >= len(trechos):
        if ponta_rocha:
            valores.append(par.n_max)
        else:
            avisos.append("Décourt-Quaresma: não há NSPT abaixo da ponta; Np é a média dos "
                          "valores disponíveis (na ponta e acima dela). Estenda a sondagem se "
                          "possível.")
    np_ = sum(valores) / len(valores)
    solo_p = ponta_rocha or solo_calculo(trechos[k], par)
    C = par.C[par.solos[solo_p]["grupo"]]
    alfa, _ = par.alfa_beta(estaca.tipo, solo_p)
    rp = 0.0 if sem_contato_ponta(par, estaca.tipo) else C * np_
    Rp_calc = alfa * rp * geo.ap

    fuste = trechos_fuste(trechos, inicio_atrito(estaca, par),
                          estaca.ponta if fim is None else fim)
    usados = [(t, dl) for t, dl in fuste if t.indice not in indices]
    if not usados:
        usados = fuste
        avisos.append("Décourt-Quaresma: fuste curto; Nl inclui os valores usados na ponta.")
    ids_usados = {t.indice for t, _ in usados}

    def n_lat(t: Trecho) -> float:
        return n_calculo(t, par.n_max) if t.solo in pm.ROCHAS else \
            min(max(t.n, par.n_min_lateral_dq), par.n_max)

    nl = sum(n_lat(t) * dl for t, dl in usados) / sum(dl for _, dl in usados)
    linhas = []
    for t, dl in fuste:
        _, beta = par.alfa_beta(estaca.tipo, solo_calculo(t, par))
        linhas.append(LinhaFuste(t, dl, n_lat(t), beta, 1.0 if t.indice in ids_usados else 0.0,
                                 0.0, 0.0))
    L = sum(dl for _, dl in fuste)
    beta = sum(l.coef1 * l.dl for l in linhas) / L
    rl = 10.0 * (nl / 3 + 1)
    Rl = beta * rl * geo.u * L
    Rp, limite = _adotar_ponta(par, estaca, Rp_calc, Rl, ponta_rocha)
    if sem_contato_ponta(par, estaca.tipo):
        limite = sem_contato(par, estaca.tipo)
    R = Rp + Rl

    padm_fs = R / par.fs_global
    padm_dq = Rp / par.fs_ponta_dq + Rl / par.fs_lateral_dq if par.usar_fs_decourt else None
    opcoes = [(padm_fs, "R / FS")]
    if padm_dq is not None:
        opcoes.append((padm_dq, f"Rp/{_g(par.fs_ponta_dq)} + Rl/{_g(par.fs_lateral_dq)}"))
    padm, criterio = min(opcoes, key=lambda o: o[0])
    return ResultadoDecourt(indices, valores, np_, solo_p, C, alfa, rp, Rp, linhas, nl, beta,
                            rl, Rl, R, padm_fs, padm_dq, None, padm, criterio, Rp_calc, L,
                            limite)


def teixeira(estaca: Estaca, geo: Geometria, trechos: list[Trecho], par: pm.Parametros,
             avisos: list[str], ponta_rocha: str | None = None,
             fim: float | None = None) -> ResultadoTeixeira:
    """Teixeira (1996): R = α·Np·Ap + β·Nl·U·L.

    Np: média do NSPT entre 4D acima e 1D abaixo da ponta (D da ponta; os trechos cuja leitura
    está nesse intervalo, e sempre o da ponta). Nl: média do NSPT ao longo do fuste, ponderada
    pelo comprimento. N limitado a par.n_max_tx (faixa de validade 4 < N < 40). α pelo solo da
    ponta e pelo grupo de estaca; β só pelo grupo. ponta_rocha: solo equivalente da rocha na
    ponta — N limitado na ponta e nos trechos de rocha, α do solo equivalente, ponta limitada
    a Rp ≤ Rl."""
    k = indice_ponta(trechos, estaca.ponta)
    d = geo.d_ponta
    lim = par.n_max_tx
    indices = sorted({k} | {t.indice for t in trechos
                            if estaca.ponta - 4 * d - TOL <= t.z_inf <= estaca.ponta + d + TOL})
    if trechos[-1].z_inf < estaca.ponta + d - TOL and not ponta_rocha:
        avisos.append("Teixeira: a sondagem não alcança 1D abaixo da ponta; Np usa os valores "
                      "disponíveis.")
    n_na_ponta = (min(par.n_max, lim) if ponta_rocha
                  else n_ponta(trechos, k, estaca.ponta, lim))
    valores = [n_na_ponta if i == k else n_calculo(trechos[i], lim) for i in indices]
    np_ = sum(valores) / len(valores)
    solo_p = ponta_rocha or solo_calculo(trechos[k], par)
    t = par.tipos[estaca.tipo]
    (alfa, beta), solo_tx = par.coef_teixeira(estaca.tipo, solo_p), par.solos[solo_p]["teixeira"]
    rp = 0.0 if sem_contato_ponta(par, estaca.tipo) else alfa * np_
    Rp_calc = rp * geo.ap

    fuste = trechos_fuste(trechos, inicio_atrito(estaca, par),
                          estaca.ponta if fim is None else fim)
    linhas = [LinhaFuste(ta, dl, n_calculo(ta, lim), n_calculo(ta, lim), beta, 0.0, 0.0)
              for t, dl in fuste for ta in [trecho_atrito(trechos, t, par)]]
    L = sum(dl for _, dl in fuste)
    nl = sum(l.n_calc * l.dl for l in linhas) / L
    rl = beta * nl
    Rl = rl * geo.u * L
    Rp, limite = _adotar_ponta(par, estaca, Rp_calc, Rl, ponta_rocha)
    if sem_contato_ponta(par, estaca.tipo):
        limite = sem_contato(par, estaca.tipo)
    R = Rp + Rl
    fora = [nome for nome, v in (("Np", np_), ("Nl", nl)) if v < 4]
    if fora:
        avisos.append(f"Teixeira: {' e '.join(fora)} abaixo de 4, fora da faixa de validade do "
                      "método (4 < N < 40) — resultado a considerar com cautela.")

    padm_fs = R / par.fs_global
    padm_tx = (Rp / par.fs_ponta_tx + Rl / par.fs_lateral_tx) if t.get("fs_parcial_tx") else None
    opcoes = [(padm_fs, "R / FS")]
    if padm_tx is not None:
        opcoes.append((padm_tx, f"Rp/{_g(par.fs_ponta_tx)} + Rl/{_g(par.fs_lateral_tx)}"))
    padm, criterio = min(opcoes, key=lambda o: o[0])
    return ResultadoTeixeira(indices, valores, np_, solo_p, solo_tx,
                             t["grupo_tx"], alfa, beta, rp, Rp, linhas, nl, rl, Rl, L, R,
                             padm_fs, padm_tx, None, padm, criterio, Rp_calc, limite)


def metodos_de(res: "Resultado") -> dict:
    """Resultados dos métodos semiempíricos considerados, por nome (pm.AOKI, …)."""
    return {pm.AOKI: res.aoki, pm.DECOURT: res.decourt,
            **({pm.TEIXEIRA: res.teixeira} if res.teixeira is not None else {})}


def combinar(valores: dict[str, float], par: pm.Parametros) -> tuple[float, str]:
    """Composição dos métodos ativos: o menor valor (e o método), a média ou só o método escolhido."""
    if par.criterio_final in valores:
        return valores[par.criterio_final], par.criterio_final
    if par.criterio_final == pm.MEDIA:
        return sum(valores.values()) / len(valores), "média dos métodos"
    metodo = min(valores, key=valores.get)
    return valores[metodo], metodo


def _envoltoria(pontos: list[tuple[float, float]]) -> tuple[float, float]:
    """Perímetro e área do polígono convexo que envolve os pontos (segmento: 2·comprimento)."""
    pts = sorted(set(pontos))
    if len(pts) < 2:
        return 0.0, 0.0

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    baixo, cima = [], []
    for p in pts:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], p) <= TOL:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], p) <= TOL:
            cima.pop()
        cima.append(p)
    casco = baixo[:-1] + cima[:-1]
    arestas = list(zip(casco, casco[1:] + casco[:1]))
    perimetro = sum(math.dist(a, b) for a, b in arestas)
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in arestas)) / 2
    return perimetro, area


GAMA_AGUA = 10.0  # kN/m³


def _n_medio(trechos: list[Trecho], a: float, b: float, limite: float) -> float:
    """NSPT médio entre as cotas a e b, ponderado pelo trecho de cada leitura (abaixo da
    sondagem, vale a última leitura)."""
    soma = peso = 0.0
    for t in trechos:
        dl = min(t.z_inf, b) - max(t.z_sup, a)
        if dl > TOL:
            soma, peso = soma + n_calculo(t, limite) * dl, peso + dl
    if trechos[-1].z_inf < b - TOL:
        dl = b - max(trechos[-1].z_inf, a)
        soma, peso = soma + n_calculo(trechos[-1], limite) * dl, peso + dl
    return soma / peso if peso > 0 else 0.0


def sapata_hipotetica(estaca: Estaca, geo: Geometria, posicoes: list[tuple[float, float]],
                      area: float, trechos: list[Trecho], camadas: list[Camada],
                      par: pm.Parametros, nivel_agua: float | None,
                      avisos: list[str]) -> ResultadoSapata:
    """NBR 6122:2022, 8.3: a capacidade do grupo não pode superar a de uma sapata hipotética com
    o contorno do grupo, apoiada f/3 acima da ponta (f = embutimento na camada de suporte),
    verificada como fundação rasa por método analítico (7.3.2) com FS = par.fs_sapata
    (Tabela 1: 3,0). Os métodos semiempíricos de sapata (7.3.3) não se aplicam: foram
    calibrados para sapatas rasas, fora do seu domínio de validade a essa profundidade.

    Contorno: o bloco envolvente das estacas (área real); B = menor largura e L = área/B.
    NSPT médio entre Df e Df + B. Argilas (não drenada): su = 10·N kPa (Teixeira & Godoy,
    1996) e Nc de Skempton (1951) com a profundidade e a forma, Nc = (0,84 + 0,16·B/L)·
    mín[6·(1 + 0,2·Df/B); 9]. Areias (drenada): φ' = √(20·N) + 15° (Teixeira, 1996) ≤ φmáx;
    Nq, Nγ e fatores de forma de Vesic (1975) e de profundidade de Hansen (1970),
    dq = 1 + 2·tg φ'·(1 − sen φ')²·arctg(Df/B), dγ = 1. Capacidade líquida: qult − q."""
    ponta = estaca.ponta
    suporte = next((c for c in camadas if c.topo - TOL < ponta <= c.base + TOL and c.topo < ponta),
                   None)
    topo_sup = max(suporte.topo if suporte else estaca.topo, estaca.topo)
    f = ponta - topo_sup
    df = ponta - f / 3
    xs, ys = [p[0] for p in posicoes], [p[1] for p in posicoes]
    B = min(max(xs) - min(xs), max(ys) - min(ys)) + geo.d
    L = area / B
    if L < B:
        B = L = math.sqrt(area)
    camada = next((c for c in camadas if c.topo - TOL <= df + 0.01 <= c.base + TOL),
                  max(camadas, key=lambda c: c.base))
    solo = solo_equivalente(camada.solo, par) if camada.solo in pm.ROCHAS else camada.solo
    drenada = par.classe_solo(camada.solo) == pm.ARENOSO
    n_b = _n_medio(trechos, df, df + B, par.n_max)
    na = nivel_agua if nivel_agua is not None else 0.0
    gama = par.gama_solo
    sigma_v = gama * df
    u = GAMA_AGUA * max(df - na, 0.0)
    r = ResultadoSapata(topo_sup, f, df, B, L, area, solo, drenada, n_b,
                        sigma_v - u if drenada else sigma_v, nivel_agua)
    if drenada:
        r.phi = min(math.sqrt(20 * n_b) + 15, par.phi_max_sapata)
        fi = math.radians(r.phi)
        t = math.tan(fi)
        r.Nq = math.exp(math.pi * t) * math.tan(math.radians(45 + r.phi / 2)) ** 2
        r.Nc = (r.Nq - 1) / t
        r.Ngama = 2 * (r.Nq + 1) * t
        r.sq, r.sgama = 1 + B / L * t, 1 - 0.4 * B / L
        r.dq = 1 + 2 * t * (1 - math.sin(fi)) ** 2 * math.atan(df / B)
        r.gama_ef = gama - GAMA_AGUA if na < df + B else gama
        qult = r.q * r.Nq * r.sq * r.dq + 0.5 * r.gama_ef * B * r.Ngama * r.sgama
        r.qult_liq = qult - r.q
    else:
        r.su = 10.0 * n_b
        r.Nc, r.Nq = (0.84 + 0.16 * B / L) * min(6 * (1 + 0.2 * df / B), 9.0), 1.0
        r.qult_liq = r.su * r.Nc
    r.padm = r.qult_liq * area / par.fs_sapata
    if nivel_agua is None:
        avisos.append("Sapata hipotética do grupo: nível d'água não informado — adotado na "
                      "superfície (a favor da segurança).")
    if not drenada and n_b < 4 + TOL:
        avisos.append(f"Sapata hipotética do grupo: solo argiloso mole sob a cota de apoio "
                      f"(NSPT médio {_g(round(n_b, 1))}) — avalie aprofundar as estacas e o "
                      "recalque por adensamento.")
    return r


def efeito_grupo(estaca: Estaca, geo: Geometria, ao: ResultadoAoki, dq: ResultadoDecourt,
                 par: pm.Parametros, padm_isolada: float, ruptura_isolada: float,
                 avisos: list[str], tx: "ResultadoTeixeira | None" = None,
                 trechos: list[Trecho] | None = None, camadas: list[Camada] | None = None,
                 nivel_agua: float | None = None) -> ResultadoGrupo | None:
    """Capacidade do grupo: menor valor entre a sapata hipotética da NBR 6122:2022 (8.3; com
    trechos e camadas), a eficiência de Converse-Labarre e a ruptura do bloco envolvente
    (Terzaghi & Peck).

    Converse-Labarre: η = 1 − θ·[(n−1)·m + (m−1)·n]/(90·m·n), θ = arctg(D/s) em graus. O termo
    entre colchetes, dividido por m·n, é o número de pares de estacas vizinhas (à distância s)
    dividido pelo número de estacas, P/N — forma que vale também para os blocos triangular,
    hexagonal e com estaca central.
    Bloco: atrito no perímetro do bloco envolvente e ponta na área da sua base, com as mesmas
    resistências unitárias de cada método; Padm do bloco = R/FS.
    """
    try:
        unitarias = pm.posicoes_arranjo(estaca.arranjo)
    except (KeyError, ValueError):
        raise ErroEntrada(f"Bloco de estacas desconhecido: {estaca.arranjo!r}.") from None
    n = len(unitarias)
    if n < 2:
        return None
    d = geo.d
    s = estaca.espacamento if estaca.espacamento else ESPACAMENTO_PADRAO_D * d
    if s <= geo.d_ponta + TOL:
        oque = "o diâmetro da base alargada" if geo.base_alargada else "a dimensão da estaca"
        raise ErroEntrada(f"O espaçamento entre eixos ({_g(round(s * 100, 1))} cm) deve ser maior "
                          f"que {oque} ({_g(round(geo.d_ponta * 100, 1))} cm).")
    if s < 2.5 * d - TOL:
        avisos.append(f"Espaçamento entre eixos de {_g(round(s / d, 2))}·D, abaixo do usual "
                      "(2,5·D a 3·D): verifique a execução e a interferência entre as estacas.")
    elif s < 3 * d - TOL and estaca.tipo not in pm.PRE_MOLDADAS:
        avisos.append(f"Espaçamento entre eixos de {_g(round(s / d, 2))}·D, abaixo de 3·D, usual "
                      "nas estacas moldadas in loco: verifique a transferência de carga ao solo e "
                      "o efeito da execução nas estacas vizinhas (NBR 6122:2022, 8.3).")
    if estaca.tipo in pm.EXECUCAO_12H:
        k, anexo = pm.EXECUCAO_12H[estaca.tipo]
        if s < k * d - TOL:
            avisos.append(f"Execução: com s = {_g(round(s / d, 2))}·D, menor que {k}·D, as "
                          "estacas vizinhas do bloco não podem ser executadas em intervalo "
                          f"inferior a 12 h (NBR 6122:2022, Anexo {anexo}).")
    posicoes = [(x * s, y * s) for x, y in unitarias]
    pares = sum(abs(math.dist(a, b) - 1) < 1e-3
                for i, a in enumerate(unitarias) for b in unitarias[i + 1:])
    theta = math.degrees(math.atan(d / s))
    eta = 1 - theta / 90 * pares / n

    # bloco envolvente: polígono dos eixos alargado pela seção da estaca (soma de Minkowski);
    # a base do bloco usa a seção da ponta (Franki: a base alargada)
    per, area = _envoltoria(posicoes)
    dp = geo.d_ponta
    if geo.forma == "circular":
        perimetro, area_f = per + math.pi * d, area + per * d / 2 + math.pi * d * d / 4
        area_b = area + per * dp / 2 + math.pi * dp * dp / 4
    else:
        perimetro, area_f = per + 4 * d, area + per * d / 2 + d * d
        area_b = area_f
    # mesmo limite da ponta das estacas: NBR 6122:2022, 8.2.1.2 (tipos em que vale) e rocha
    fatores = ([par.fator_ponta_nbr] if ponta_nbr(par, estaca.tipo) else []) + \
        ([1.0] if "rocha" in ao.limite_rp else [])
    k_ponta = min(fatores) if fatores else None

    def ponta_bloco(rp: float, rl: float) -> float:
        rp *= fracao_ponta(estaca)          # a mesma parcela da ponta adotada na estaca
        return rp if k_ponta is None else min(rp, k_ponta * rl)

    rl_ao = perimetro * sum(l.rl * l.dl for l in ao.linhas)
    rp_ao = ponta_bloco(ao.rp * area_b, rl_ao)
    rl_dq = dq.beta * dq.rl * perimetro * dq.L
    rp_dq = ponta_bloco(dq.alfa * dq.rp * area_b, rl_dq)
    r_ao, r_dq = rl_ao + rp_ao, rl_dq + rp_dq
    p_ao, p_dq = r_ao / par.fs_global, r_dq / par.fs_global
    rup = {pm.AOKI: r_ao, pm.DECOURT: r_dq}
    rl_tx = rp_tx = 0.0
    if tx is not None:
        rl_tx = tx.rl * perimetro * tx.L
        rp_tx = ponta_bloco(tx.rp * area_b, rl_tx)
        rup[pm.TEIXEIRA] = rl_tx + rp_tx
    p_bloco, metodo = combinar({m: r / par.fs_global for m, r in rup.items()}, par)
    r_bloco = (sum(rup.values()) / len(rup) if par.criterio_final == pm.MEDIA
               else rup[metodo])

    p_ef = eta * n * padm_isolada
    if p_bloco < p_ef:
        padm, ruptura, governa = p_bloco, r_bloco, "ruptura em bloco"
    else:
        padm, ruptura, governa = p_ef, eta * n * ruptura_isolada, "eficiência"
    sap = None
    if trechos and camadas:
        sap = sapata_hipotetica(estaca, geo, posicoes, area_f, trechos, camadas, par, nivel_agua,
                                avisos)
        if sap.padm < padm:
            padm, ruptura = sap.padm, sap.padm * par.fs_sapata
            governa = "sapata hipotética (NBR 6122:2022, 8.3)"
    return ResultadoGrupo(estaca.arranjo, n, s, posicoes, pares, theta, eta, perimetro, area_b,
                          rl_ao, rp_ao, rl_dq, rp_dq, p_ao, p_dq, p_bloco, padm_isolada, p_ef,
                          padm, ruptura, governa, area_fuste=area_f, Rl_teixeira=rl_tx,
                          Rp_teixeira=rp_tx,
                          padm_bloco_teixeira=(rup[pm.TEIXEIRA] / par.fs_global
                                               if tx is not None else None), sapata=sap)


def tracao_grupo(g: ResultadoGrupo, tr: ResultadoTracao, geo: Geometria,
                 par: pm.Parametros) -> None:
    """Tração do grupo: menor valor entre N vezes a tração da estaca isolada e o arrancamento do
    bloco envolvente — k·Rl do bloco/FS (atrito no perímetro, com o mesmo fator k da estaca)
    mais, se o peso próprio for considerado, o peso do bloco de solo e das estacas. Reduz a
    Padm à tração da estaca (tr.padm) quando o grupo governa."""
    k, L = par.fator_atrito_tracao, geo.comprimento
    peso = 0.0
    if par.peso_proprio_tracao:
        peso = (par.gama_solo * max(g.area_fuste - g.n * geo.ac, 0.0) * L
                + par.gama_concreto * g.n * geo.ac * L)
    t_ao = k * g.Rl_aoki / par.fs_global + peso
    t_dq = k * g.Rl_decourt / par.fs_global + peso
    valores = {pm.AOKI: t_ao, pm.DECOURT: t_dq}
    if g.padm_bloco_teixeira is not None:
        g.tracao_bloco_teixeira = k * g.Rl_teixeira / par.fs_global + peso
        valores[pm.TEIXEIRA] = g.tracao_bloco_teixeira
    t_bloco, _ = combinar(valores, par)
    t_isolada = g.n * tr.padm
    g.tracao_isolada, g.peso_bloco = tr.padm, peso
    g.tracao_bloco_aoki, g.tracao_bloco_decourt, g.tracao_bloco = t_ao, t_dq, t_bloco
    if t_bloco < t_isolada:
        g.tracao_grupo, g.governa_tracao = t_bloco, "arrancamento do bloco"
        tr.padm, tr.grupo = t_bloco / g.n, True
    else:
        g.tracao_grupo, g.governa_tracao = t_isolada, "soma das estacas isoladas"


def estrutural(estaca: Estaca, geo: Geometria, par: pm.Parametros,
               avisos: list[str]) -> ResultadoEstrutural:
    t = par.tipos[estaca.tipo]
    fck_conc = fck_concreto(estaca, par)
    fck, gc = fck_projeto(estaca.tipo, fck_conc, par)
    gf = t["gama_f"]
    fyd = min(t["fyk"] / t["gama_s"], par.sigma_s_max)
    as_m2 = max(estaca.as_cm2, 0.0) / 1e4
    nd = par.coef_rusch * fck * 1000 * geo.ac / gc + as_m2 * fyd * 1000
    fabricante = (estaca.tipo in pm.PRE_MOLDADAS and estaca.carga_fabricante is not None
                  and estaca.carga_fabricante > 0)
    padm = estaca.carga_fabricante if fabricante else nd / gf
    if estaca.tipo == pm.RAIZ and as_m2 == 0:
        avisos.append("Estaca raiz: considere a armadura longitudinal (página Armadura). Sem ela, "
                      "a capacidade estrutural considera apenas a argamassa.")
    return ResultadoEstrutural(fck, gc, gf, fyd, geo.ac, as_m2, nd, padm, fabricante,
                               t["sigma_lim"], fck_conc, t["fck"])


def fck_projeto(tipo: str, fck_conc: float, par: pm.Parametros) -> tuple[float, float]:
    """fck e γc do dimensionamento (NBR 6122:2022, Tabela 4). Moldadas in loco: a classe das
    agressividades I e II, com o fck limitado a ela; com concreto da classe das agressividades
    III e IV (C40), vale a linha que der o menor fcd. Pré-moldadas: o fck informado."""
    t = par.tipos[tipo]
    if tipo in pm.PRE_MOLDADAS:
        return fck_conc, t["gama_c"]
    linhas = [(min(fck_conc, t["fck"]), t["gama_c"])]
    if t.get("fck_caa34") and fck_conc >= t["fck_caa34"] - TOL:
        linhas.append((t["fck_caa34"], t["gama_c_caa34"]))
    return min(linhas, key=lambda l: l[0] / l[1])


def fck_concreto(estaca: Estaca, par: pm.Parametros) -> float:
    t = par.tipos[estaca.tipo]
    return estaca.fck if estaca.fck else t.get("fck_min", t["fck"])


def modulo_concreto(fck: float, par: pm.Parametros) -> float:
    """Ecs (MPa), NBR 6118, 8.2.8: Eci = αE·5600·√fck; αi = 0,8 + 0,2·fck/80 ≤ 1,0."""
    return mt.ecs(fck, par.alfa_e)            # `normas.materiais_6118` (otimização, item 5)


def verificar_geometria_minima(estaca: Estaca, geo: Geometria, par: pm.Parametros) -> None:
    """Trava: dimensão e comprimento mínimos do tipo de estaca (tipos[t]: d_min_cm e
    comp_min_m; padrão: Ø ≥ 20 cm nas escavadas, L ≥ 2 m na escavada sem fluido e ≥ 4 m nas
    demais)."""
    t, nome = par.tipos[estaca.tipo], pm.NOME_TIPO[estaca.tipo]
    d_min, l_min = t.get("d_min_cm", 0.0), t.get("comp_min_m", 0.0)
    if estaca.dimensao_cm < d_min - TOL:
        raise ErroEntrada(f"{nome}: a dimensão mínima é {_g(d_min)} cm (informado "
                          f"{_g(estaca.dimensao_cm)} cm).")
    if geo.comprimento < l_min - TOL:
        raise ErroEntrada(f"{nome}: o comprimento mínimo é {_g(l_min)} m (L = ponta − topo = "
                          f"{_g(round(geo.comprimento, 2))} m).")


def fck_minimo(tipo: str, par: pm.Parametros) -> float:
    t = par.tipos[tipo]
    return t.get("fck_min", t["fck"])


def verificar_fck(estaca: Estaca, par: pm.Parametros) -> None:
    """Trava: fck informado abaixo do mínimo do tipo de estaca (em branco vale o mínimo)."""
    minimo = fck_minimo(estaca.tipo, par)
    if estaca.fck and estaca.fck < minimo - TOL:
        raise ErroEntrada(f"{pm.NOME_TIPO[estaca.tipo]}: o fck mínimo do concreto é "
                          f"{_g(minimo)} MPa (informado {_g(estaca.fck)} MPa). Aumente o fck ou "
                          "deixe o campo em branco para adotar o mínimo.")


def contato_rocha(camadas: list[Camada], estaca: Estaca) -> Camada | None:
    """A camada de rocha em que a ponta se apoia (topo) ou está embutida, ou None. A última
    camada vale abaixo da sua base (é estendida até o fim da sondagem)."""
    ultima = max(camadas, key=lambda c: c.base, default=None)
    na_ponta = [c for c in camadas if c.solo in pm.ROCHAS and c.topo - TOL <= estaca.ponta
                and (estaca.ponta < c.base - TOL or c is ultima)]
    return max(na_ponta, key=lambda c: c.topo, default=None)


def limitar_na_rocha_sa(estaca: Estaca, camadas: list[Camada],
                        par: pm.Parametros) -> tuple[Estaca, str | None]:
    """Tipo que não penetra rocha sã: a ponta fica no topo da primeira camada de rocha sã que
    ela ultrapassaria. Devolve a estaca (limitada ou não) e o aviso."""
    if executavel_em(estaca.tipo, pm.ROCHA_SA, par):
        return estaca, None
    sas = [c.topo for c in camadas if c.solo == pm.ROCHA_SA
           and c.topo < estaca.ponta - TOL and c.base > estaca.topo + TOL]
    if not sas:
        return estaca, None
    topo = min(sas)
    nome = pm.NOME_TIPO[estaca.tipo]
    if topo <= estaca.topo + TOL:
        raise ErroEntrada(f"Rocha sã a partir de {_g(topo)} m, acima do topo da estaca: "
                          f"{nome.lower()} não penetra rocha sã.")
    possiveis = [pm.NOME_TIPO[t].lower() for t in pm.TIPOS if executavel_em(t, pm.ROCHA_SA, par)]
    aviso = (f"{nome} não penetra rocha sã: a ponta foi limitada ao topo da rocha sã, a "
             f"{_g(topo)} m (informada a {_g(estaca.ponta)} m), e todo o cálculo (geotécnico, "
             f"estrutural e armadura) usa L = {_g(round(topo - estaca.topo, 2))} m"
             + (f". Para ir além, use um tipo executável em rocha sã: {'; '.join(possiveis)}."
                if possiveis else "."))
    return Estaca(**{**estaca.__dict__, "ponta": topo}), aviso


def solo_equivalente(rocha: str, par: pm.Parametros) -> str:
    """Solo cujos coeficientes representam a rocha na ponta (Critérios; padrão: rocha
    alterada → silte arenoso, rocha sã → areia)."""
    solo = par.rocha_equivalente.get(rocha) or pm.ROCHA_EQUIVALENTE_PADRAO[rocha]
    return solo if solo in par.solos else pm.ROCHA_EQUIVALENTE_PADRAO[rocha]


def executavel_em(tipo: str, rocha: str, par: pm.Parametros) -> bool:
    chave = "em_rocha_sa" if rocha == pm.ROCHA_SA else "em_rocha_alterada"
    return bool(par.tipos[tipo].get(chave, False))


def trava_rocha(estaca: Estaca, camadas: list[Camada], par: pm.Parametros) -> str | None:
    """Motivo pelo qual a estaca não pode ser executada: a ponta penetra numa rocha em que o
    tipo não é executável (apoiar a ponta no topo da rocha é sempre possível), ou None."""
    for c in sorted(camadas, key=lambda c: c.topo):
        penetra = c.solo in pm.ROCHAS and c.topo < estaca.ponta - TOL and c.base > estaca.topo
        if penetra and not executavel_em(estaca.tipo, c.solo, par):
            possiveis = [pm.NOME_TIPO[t].lower() for t in pm.TIPOS
                         if executavel_em(t, c.solo, par)]
            return (f"{pm.NOME_TIPO[estaca.tipo]} não pode ser executada em "
                    f"{c.solo.lower()} ({_g(c.topo)} a {_g(c.base)} m): a ponta a "
                    f"{_g(estaca.ponta)} m penetra na rocha. Adote a ponta até "
                    f"{_g(c.topo)} m (apoiada no topo da rocha)"
                    + (f" ou um tipo executável em {c.solo.lower()}: {'; '.join(possiveis)}."
                       if possiveis else "."))
    return None


def trava_nivel_agua(estaca: Estaca, nivel_agua: float | None,
                     par: pm.Parametros) -> str | None:
    """Motivo pelo qual o tipo de estaca não pode ser executado (ponta abaixo do N.A. num tipo
    não executável abaixo dele), ou None. Com N.A. não informado, não há trava."""
    if nivel_agua is None or estaca.ponta <= nivel_agua + TOL:
        return None
    if par.tipos[estaca.tipo].get("abaixo_na", True):
        return None
    possiveis = [pm.NOME_TIPO[t].lower() for t in pm.TIPOS
                 if par.tipos[t].get("abaixo_na", True)]
    return (f"{pm.NOME_TIPO[estaca.tipo]} não pode ser executada com a ponta abaixo do nível "
            f"d'água: ponta a {_g(estaca.ponta)} m e N.A. a {_g(nivel_agua)} m. Escolha outro "
            f"tipo de estaca ({'; '.join(possiveis)}) ou uma ponta até {_g(nivel_agua)} m.")


def calcular(estaca: Estaca, camadas: list[Camada], leituras: list[LeituraSPT],
             par: pm.Parametros, minimos: bool = True,
             nivel_agua: float | None = None) -> Resultado:
    """minimos=False dispensa a trava de dimensão e comprimento mínimos (pontos da curva).
    nivel_agua: profundidade do N.A. (m), usada na sapata hipotética do grupo (None: na
    superfície, a favor da segurança)."""
    if estaca.tipo not in par.tipos:
        raise ErroEntrada(f"Tipo de estaca desconhecido: {estaca.tipo!r}.")
    avisos: list[str] = []
    ponta_informada = None
    if camadas:
        # tipo que não penetra rocha sã: a ponta fica no topo dela (antes da geometria, pois o
        # comprimento muda)
        limitada, aviso = limitar_na_rocha_sa(estaca, camadas, par)
        if aviso:
            ponta_informada, estaca = estaca.ponta, limitada
            avisos.append(aviso)
    geo = geometria(estaca)
    if minimos:
        verificar_geometria_minima(estaca, geo, par)
    verificar_fck(estaca, par)
    trechos = montar_trechos(leituras, camadas, par, avisos)
    indice_ponta(trechos, estaca.ponta)
    if estaca.topo >= trechos[-1].z_inf:
        raise ErroEntrada("O topo da estaca está abaixo da última cota do SPT.")
    if inicio_atrito(estaca, par) >= estaca.ponta - TOL:
        raise ErroEntrada(f"O trecho sem atrito no topo ({_g(par.comprimento_sem_atrito)} m) "
                          f"cobre todo o comprimento da estaca ({_g(geo.comprimento)} m).")

    # rocha: a alterada bloqueia os tipos que não a penetram (a sã já foi limitada acima); o
    # atrito na rocha alterada e a ponta em rocha usam o solo equivalente com N = Nmáx, e a
    # ponta em rocha fica limitada a Rp ≤ Rl; a rocha sã não tem atrito
    if motivo := trava_rocha(estaca, camadas, par):
        raise ErroEntrada(motivo)
    fim = fim_atrito(estaca, camadas)
    fuste = trechos_fuste(trechos, inicio_atrito(estaca, par), fim)
    if not fuste:
        raise ErroEntrada("A estaca não tem trecho com atrito (fuste todo em rocha sã): fora do "
                          "alcance dos métodos de SPT — use um método próprio de estaca em "
                          "rocha.")
    rocha = contato_rocha(camadas, estaca)
    alterada = sorted({t.z_sup for t, _ in fuste if t.solo == pm.ROCHA_ALTERADA})
    if alterada:
        avisos.append(
            f"Atrito no trecho em rocha alterada (a partir de {_g(alterada[0])} m) com os "
            f"coeficientes de {solo_equivalente(pm.ROCHA_ALTERADA, par).lower()} (solo "
            f"equivalente) e N = {_g(par.n_max)}.")
    if rocha is not None:
        penetra = estaca.ponta - rocha.topo
        avisos.append(
            f"Ponta em {rocha.solo.lower()} (a partir de {_g(rocha.topo)} m"
            + (f", embutida {_g(round(penetra, 2))} m" if penetra > TOL else ", apoiada no topo")
            + f"): ponta com N = {_g(par.n_max)} e os coeficientes de "
            f"{solo_equivalente(rocha.solo, par).lower()} (solo equivalente, Critérios), "
            "limitada a Rp ≤ Rl, a favor da segurança"
            + ("; o trecho em rocha sã não tem atrito" if rocha.solo == pm.ROCHA_SA
               and penetra > TOL else "")
            + ". Os métodos de SPT não foram calibrados para rocha: com ensaios da rocha, "
            "confira com um método próprio de estaca em rocha.")
        if penetra > geo.d + TOL:
            avisos.append(
                f"Ponta embutida {_g(round(penetra, 2))} m em rocha, mais que um diâmetro: pela "
                "NBR 6122:2022 (8.2.1.2), a carga na ponta e o atrito nessa região são "
                "condicionados pela resistência do concreto e pela resistência e grau de "
                "fraturamento da rocha, que os métodos de SPT não representam. Verifique com "
                "ensaios da rocha (resistência à compressão, RQD) e um método próprio de "
                "estaca em rocha.")
    if ponta_escavada_desprezada(par, estaca.tipo):
        avisos.append(f"{pm.NOME_TIPO[estaca.tipo]}: resistência de ponta não considerada "
                      "(padrão do app para as escavadas; altere nos Critérios), Rp = 0 e "
                      "Padm = Rl/2.")
    elif sem_contato_ponta(par, estaca.tipo):
        avisos.append("Contato efetivo da ponta não garantido pelo executor (Critérios): "
                      f"resistência de ponta nula, Rp = 0 e Padm = Rl/2 ({ref_ponta(estaca.tipo)}).")
    elif ponta_nbr(par, estaca.tipo):
        avisos.append(f"{pm.NOME_TIPO[estaca.tipo]}: resistência de ponta considerada, limitada a "
                      f"Rp ≤ {_g(par.fator_ponta_nbr)}·Rl ({ref_ponta(estaca.tipo)}) — o executor "
                      "deve assegurar o contato efetivo da ponta com o solo competente ou rocha "
                      "(procedimentos dos Anexos J e N da norma).")
    elif anexo_j(par, estaca.tipo):
        avisos.append("Escavada com fluido: procedimentos executivos especiais do Anexo J "
                      "assegurados pelo executor (Critérios) — resistência de ponta com o valor "
                      "calculado, sem o limite Rp ≤ Rl, e Padm = (Rl + Rp)/2 (NBR 6122:2022, "
                      "8.2.1.2). Registre essa exigência no projeto e confira na execução.")
    if fracao_ponta(estaca) < 1 - 1e-9 and not sem_contato_ponta(par, estaca.tipo):
        avisos.append(f"Resistência de ponta reduzida pelo projetista: adotados "
                      f"{_g(round(fracao_ponta(estaca) * 100, 1))} % da ponta calculada em "
                      "cada método (prevalece o limite da norma, se menor).")
    if estaca.arranjo in (pm.ISOLADA, "2") or estaca.arranjo.startswith("filas:1x"):
        avisos.append("Estaca isolada ou em um único alinhamento: considere nas cargas no topo os "
                      "momentos das excentricidades executivas estimadas pelo projetista (NBR "
                      "6122:2022, 8.5.6.1), salvo se houver vigas de travamento; na obra, "
                      "excentricidades acima de 10 % da menor dimensão da estaca exigem "
                      "reavaliação.")
    if geo.comprimento < 3:
        avisos.append("Estaca com menos de 3 m de comprimento: os métodos semiempíricos são "
                      "pouco representativos para estacas tão curtas.")
    acima = sorted({t.z_inf for t, _ in trechos_fuste(trechos, estaca.topo, estaca.ponta + 1)
                    if t.n > par.n_max})
    if acima:
        avisos.append(f"NSPT acima de {_g(par.n_max)} limitado a {_g(par.n_max)} nas profundidades "
                      f"{', '.join(f'{_g(z)}' for z in acima)} m.")

    equivalente = solo_equivalente(rocha.solo, par) if rocha is not None else None
    ao = aoki_velloso(estaca, geo, trechos, par, equivalente, fim)
    dq = decourt_quaresma(estaca, geo, trechos, par, avisos, equivalente, fim)
    tx = (teixeira(estaca, geo, trechos, par, avisos, equivalente, fim) if par.usar_teixeira
          else None)
    es = estrutural(estaca, geo, par, avisos)

    metodos = {pm.AOKI: ao, pm.DECOURT: dq, **({pm.TEIXEIRA: tx} if tx else {})}
    geot, crit_geo = combinar({m: r.padm for m, r in metodos.items()}, par)
    ruptura = (sum(r.R for r in metodos.values()) / len(metodos)
               if par.criterio_final == pm.MEDIA else metodos[crit_geo].R)
    grupo = efeito_grupo(estaca, geo, ao, dq, par, geot, ruptura, avisos, tx, trechos, camadas,
                         nivel_agua)
    if grupo is not None and grupo.padm_por_estaca < geot:
        geot, ruptura = grupo.padm_por_estaca, grupo.ruptura_grupo / grupo.n
        crit_geo = f"efeito de grupo, {grupo.governa} ({grupo.n} estacas)"
    if es.padm < geot:
        final, governante = es.padm, ("Estrutural (fabricante)" if es.fabricante
                                      else "Estrutural (NBR 6122/6118)")
    else:
        final, governante = geot, f"Geotécnica — {crit_geo}"

    es.sigma = final / geo.ac / 1000  # MPa
    if es.sigma_lim > 0 and not es.fabricante:
        es.precisa_armar = es.sigma > es.sigma_lim
        if es.precisa_armar:
            avisos.append(f"Tensão média de {_g(round(es.sigma, 2))} MPa acima de {_g(es.sigma_lim)} MPa "
                          "(NBR 6122, Tabela 4): a estaca deve ser armada em todo o comprimento.")

    if estaca.tipo == pm.FRANKI and geo.base_alargada:
        avisos.append(f"Estaca Franki: ponta calculada com a base alargada de "
                      f"{_g(estaca.volume_base)} L (esfera de Ø {_g(round(geo.d_ponta * 100, 1))} "
                      "cm); confirme o volume de base com a execução.")
    elif estaca.tipo == pm.FRANKI:
        avisos.append("Estaca Franki: a ponta foi calculada com a seção do fuste; a base alargada "
                      "não foi considerada (a favor da segurança). Informe o volume da base "
                      "para considerá-la.")

    taxa = None
    if estaca.carga_projeto is not None and estaca.carga_projeto > 0:
        taxa = estaca.carga_projeto / final
    tr = tracao(ao, dq, geo, par, tx)
    if grupo is not None:
        tracao_grupo(grupo, tr, geo, par)
    return Resultado(estaca, geo, trechos, ao, dq, es, tx, geot, final, governante, taxa,
                     ruptura, tr, avisos, grupo, rocha, ponta_informada,
                     par.criterio_final if par.criterio_final in metodos else "")


def tracao(ao: ResultadoAoki, dq: ResultadoDecourt, geo: Geometria, par: pm.Parametros,
           tx: ResultadoTeixeira | None = None) -> ResultadoTracao:
    """Carga admissível à tração: só atrito lateral, Padm,t = k·Rl/FS (+ peso próprio)."""
    k = par.fator_atrito_tracao
    peso = par.gama_concreto * geo.ac * geo.comprimento if par.peso_proprio_tracao else 0.0
    rl_ao, rl_dq = k * ao.Rl, k * dq.Rl
    p_ao, p_dq = rl_ao / par.fs_global + peso, rl_dq / par.fs_global + peso
    valores = {pm.AOKI: p_ao, pm.DECOURT: p_dq}
    rl_tx = p_tx = None
    if tx is not None:
        rl_tx = k * tx.Rl
        p_tx = valores[pm.TEIXEIRA] = rl_tx / par.fs_global + peso
    padm, crit = combinar(valores, par)
    return ResultadoTracao(k, peso, rl_ao, rl_dq, p_ao, p_dq, padm, crit,
                           Rl_teixeira=rl_tx or 0.0, padm_teixeira=p_tx)


@dataclass
class PontoCurva:
    ponta: float
    aoki: float
    decourt: float
    estrutural: float
    ruptura: float     # R do método geotécnico adotado
    admissivel: float  # carga admissível final (geotécnica e estrutural)
    teixeira: float | None = None   # None: método desligado
    parcelas: dict = field(default_factory=dict)   # método → (Rp, Rl) em kN, na ruptura


def curva_profundidade(estaca: Estaca, camadas: list[Camada], leituras: list[LeituraSPT],
                       par: pm.Parametros, nivel_agua: float | None = None) -> list[PontoCurva]:
    """Carga admissível geotécnica de cada método com a ponta em cada cota do SPT, do topo
    (a partir de 1 m de fuste) até a ponta adotada, incluída. Os pontos com comprimento abaixo
    do mínimo do tipo são calculados só para representar a estaca inteira no gráfico."""
    cotas = sorted({l.z for l in leituras if estaca.topo + 1.0 - TOL <= l.z < estaca.ponta - TOL}
                   | {estaca.ponta})
    pontos = []
    for z in cotas:
        e = Estaca(**{**estaca.__dict__, "ponta": z, "carga_projeto": None})
        try:
            r = calcular(e, camadas, leituras, par, minimos=False, nivel_agua=nivel_agua)
        except ErroEntrada:
            continue
        pontos.append(PontoCurva(z,r.aoki.padm, r.decourt.padm, r.estrutural.padm,
                                 r.ruptura_geotecnica, r.padm_final,
                                 r.teixeira.padm if r.teixeira else None,
                                 {m: (x.Rp, x.Rl) for m, x in metodos_de(r).items()}))
    return pontos
