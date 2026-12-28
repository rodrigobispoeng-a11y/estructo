"""SE.4: radier dimensionado, a laje sobre base elástica com os pilares do edifício nascendo nela. Sem Qt; kN, m, kPa.

A análise é a que o programa já tem: malha de barras da laje com uma mola do solo em cada nó (BE.1/BE.4), dentro do pórtico no
Modelo VI ou na grelha da planta no Modelo IV. Este módulo lê o resultado e verifica:

1. tensão no solo: reação da mola ÷ área de influência do nó, nas combinações características, contra a tensão admissível (NBR
   6122:2022); tração na mola é avisada, a análise é linear (D-2813);
2. recalque de cada nó e distorção entre pilares, δ/L (Skempton e MacDonald, «The allowable settlements of buildings», Proc. ICE,
   v. 5, 1956: 1/500 para não fissurar as alvenarias);
3. flexão nas duas faces e nas duas direções, com a torção pela regra de Wood e Armer (`lajes.wood_armer`), a partir da face do pilar
   (D-2816);
4. força cortante sem armadura, VSd ≤ VRd1 (19.4.1), fora da região de punção (2d da face do pilar
   ou o último contorno da armadura de punção, D-2814);
5. punção dos pilares pelo CalcPunc (19.5), com a armadura de baixo como a tracionada. A norma permite descontar a reação do solo
   dentro do contorno (19.5.2.1); aqui não se desconta, como o TQS (D-2815).
   Perto do bordo, o contorno abre a meia dimensão do pilar dele, com o momento no centro do contorno aberto (D-2815);
6. armadura: malha corrida nas duas faces pela mínima e reforços intercalados nela, só onde o momento pede (D-2816);
7. abertura de fissuras (17.3.3.2) com o momento da combinação frequente e a armadura de cada faixa (D-2818).

Radier estaqueado (SE.5, `radier_estacas`): com estacas na laje, as molas delas somam às do solo; saem a carga de cada uma contra a
admissível, a parcela da carga que vai às estacas e a punção de cada estaca, de baixo para cima (D-2819).

A carga concentrada do piso de steel deck (AS.9i5, D-4222) entra em tudo: na flexão e na cortante, com todas as posições dela; no solo, nas estacas e na punção,
com as dos extremos.

As barras de verdade (dobras, emendas, posições) saem em `radier_armacao`; a prancha, em `aplicacoes.radier_desenho`.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

import numpy as np

from estructo.fundacoes import kv_nspt
from estructo.fundacoes import radier_estacas as res
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao.capacidade import FATOR_VENTO_BASE
from estructo.geometria import poligonos as pg

BITOLAS = (10.0, 12.5, 16.0, 20.0, 25.0)          # mm: o radier não cabe na lista das lajes (até 12,5)
DISTORCAO_LIMITE = 1.0 / 500.0
INFERIOR, SUPERIOR = "inferior", "superior"
FACES = (INFERIOR, SUPERIOR)
ESPACO_LIVRE = 0.05                               # m, entre a barra da malha e a do reforço intercalado
DENSIDADE_ACO = 7850.0                            # kg/m³
RECALQUE_DESPREZIVEL, ESFORCO_DESPREZIVEL = 1e-6, 0.05      # m; kN ou kN·m: a posição da carga concentrada que não passa disso num ponto não se repete por ele


@dataclass(frozen=True)
class NoSolo:
    """Um nó da malha com mola: área (m²) e, por combinação característica, a tensão (kPa, compressão +) e o recalque (m, para baixo +)."""
    x: float
    y: float
    area: float
    tensao: dict
    recalque: dict


@dataclass(frozen=True)
class Solo:
    nos: tuple[NoSolo, ...]
    admissivel: float | None                      # kPa; None: não informada nem calculável
    origem: str
    maxima: float                                 # kPa
    comb_maxima: str
    minima: float
    taxa: float | None                            # a pior tensão ÷ admissível (com o fator do vento)
    media: dict                                   # combinação → Σ reação ÷ Σ área
    recalque_max: float
    recalque_min: float
    distorcao: float
    par_distorcao: tuple[str, str]
    descolada: float                              # fração da área com tração na pior combinação
    comb_taxa: str = ""                           # a combinação de `taxa`, a tensão e o limite dela (com o fator do vento)
    tensao_taxa: float = 0.0
    limite_taxa: float = 0.0

    @property
    def area(self) -> float:
        return sum(n.area for n in self.nos)


@dataclass(frozen=True)
class Trecho:
    """Um trecho de barra da malha: s ao longo dela, t transversal, momento por metro das duas faces nas pontas."""
    direcao: str
    t: float
    s0: float
    s1: float
    largura: float
    m: dict                                       # face → maior Md nas pontas (kN·m/m, ≥ 0)
    m_freq: dict = field(default_factory=dict)    # face → idem nas combinações frequentes; vazio: sem elas


@dataclass(frozen=True)
class PontoCortante:
    x: float
    y: float
    v: float                                      # kN/m
    vrd1: float

    @property
    def taxa(self) -> float:
        return self.v / self.vrd1


@dataclass
class Malha:
    face: str
    direcao: str
    d: float
    as_min: float                                 # cm²/m
    bitola: float                                 # mm
    espacamento: float                            # m
    m_resistente: float = 0.0                     # kN·m/m
    wk: float = 0.0                               # mm, a maior abertura onde só há a malha
    md: float = 0.0                               # kN·m/m, o maior Md onde só há a malha
    emenda: int = 0                               # cm, o traspasse das barras acima de 12 m (`radier_armacao`)

    @property
    def as_efetiva(self) -> float:
        return _area(self.bitola) / self.espacamento


@dataclass
class Reforco:
    face: str
    direcao: str
    s: tuple[float, float]                        # m, ao longo das barras, já com a ancoragem
    t: tuple[float, float]                        # m, faixa transversal
    md: float
    as_total: float                               # cm²/m necessária
    bitola: float
    espacamento: float
    quantidade: int
    ganchos: tuple[bool, bool] = (False, False)   # ponta que acaba na borda antes da ancoragem reta: gancho
    avisos: list[str] = field(default_factory=list)
    wk: float = 0.0                               # mm, com a malha e este reforço; 0 sem fissura
    emenda: int = 0                               # cm, o traspasse das barras acima de 12 m (`radier_armacao`)
    zona: tuple[float, float] = (0.0, 0.0)        # m, `s` sem a ancoragem: onde o momento passa do que a malha resiste
    furos: tuple = ()                             # (x0, y0, x1, y1) dos furos que cortam a zona (`radier_furos`)

    @property
    def comprimento(self) -> float:
        return self.s[1] - self.s[0]

    @property
    def as_efetiva(self) -> float:
        return _area(self.bitola) / self.espacamento


@dataclass
class Radier:
    laje_id: str
    nome: str
    solo: Solo
    trechos: list[Trecho]
    malhas: list[Malha]
    reforcos: list[Reforco]
    cortante: PontoCortante | None                # o ponto que governa
    puncao: list
    peso_aco: float                               # kg, com dobras e emendas, sem perdas nem a armadura de punção
    volume: float                                 # m³
    avisos: list[str] = field(default_factory=list)
    nao_verificado: list[str] = field(default_factory=list)       # o que o cálculo não cobre: impede a aprovação
    pavimento_id: str = ""
    h: float = 0.0                                # m
    cobrimento: float = 0.0                       # m
    fck: float = 0.0                              # MPa
    kv: float = 0.0                               # kN/m³
    wk_lim: float = 0.3                           # mm, Tabela 13.4
    contornos: list = field(default_factory=list)                 # [laje, furos...], m
    pilares: list = field(default_factory=list)                   # [(id, nome, contorno na base)]
    posicoes: list = field(default_factory=list)                  # `lajes.armacao.PosicaoLaje`, as barras da prancha
    estacas: list = field(default_factory=list)                   # `radier_estacas.EstacaResultado`; vazio: radier só no solo
    parcela_estacas: dict = field(default_factory=dict)           # combinação característica → fração da carga nas estacas
    reforcos_furos: list = field(default_factory=list)            # `radier_furos.ReforcoDoFuro`, em volta dos furos (D-2852)
    inercia: float | None = None                  # D-2851: a redução no pórtico, com estacas pela sondagem; None: a das lajes

    @property
    def ok(self) -> bool:
        return (not self.nao_verificado and self.solo.taxa is not None and self.solo.taxa <= 1.0 + 1e-9 and self.solo.descolada <= 1e-9
                and self.solo.distorcao <= DISTORCAO_LIMITE and (self.cortante is None or self.cortante.taxa <= 1.0 + 1e-9)
                and all(p.ok for p in self.puncao) and all(e.ok and (e.puncao is None or e.puncao.ok) for e in self.estacas)
                and not any(r.avisos for r in (*self.reforcos, *self.reforcos_furos)) and self.wk <= self.wk_lim + 1e-9)

    @property
    def wk(self) -> float:
        """mm: a maior abertura de fissuras."""
        return max((x.wk for x in (*self.malhas, *self.reforcos)), default=0.0)

    def malha(self, face: str, direcao: str) -> Malha:
        return next(m for m in self.malhas if (m.face, m.direcao) == (face, direcao))


def _area(bitola: float) -> float:
    from estructo.lajes.dimensionamento import area_barra
    return area_barra(bitola)


def _barras_da_laje(snap, laje_id: str) -> list:
    from estructo.lajes.esforcos import _direcao
    return [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje_id and _direcao(b)
            and (b.largura_tributaria or 0) > 0]


# --- 1 e 2: solo ------------------------------------------------------------------------------------------------------
def _tem_vento(snap, comb) -> bool:
    tipos = {c.id: c.tipo for c in snap.casos}
    return cb.vento_principal(tipos, comb.parcelas)


def ler_solo(proc, laje, kv: float, admissivel: float | None = None, origem: str = "", pilares=(), estacas=()) -> Solo:
    """As molas do solo da `laje` em `proc` (snapshot, resultados e combinações). `kv`: kN/m³; a área de cada nó é a mola dele ÷ kv.
    `pilares`: [(nome, (x, y))]; `estacas`: as `radier_estacas.EstacaMola` do radier, cuja mola sai da do nó."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.grelha import MOTIVO_BASE_ELASTICA
    snap = proc.snapshot
    molas = {v.no: float(dict(v.molas)["UZ"]) for v in snap.vinculos
             if any(o.motivo == MOTIVO_BASE_ELASTICA and o.elemento_id == laje.id for o in v.origem)}
    por_id = {e.id: e for e in estacas}
    for v in snap.vinculos if por_id else ():
        for i in res.ids_no_vinculo(v, laje.id):
            n = snap.no(v.no)
            if v.no in molas:                      # a estaca fora do cruzamento da malha tem nó próprio, sem solo
                molas[v.no] -= por_id[i].rigidez((n.x, n.y, n.z))[2, 2]
    if not molas:
        raise ValueError(f"{laje.nome}: sem molas do solo no modelo.")
    combs = [c for c in proc.combinacoes if c.finalidade == cb.CARACTERISTICA]
    if not combs:
        raise ValueError("Sem combinação característica para verificar o solo.")
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    areas = {n: k / kv for n, k in molas.items()}
    tensoes, recalques = {n: {} for n in molas}, {n: {} for n in molas}
    for c in combs:
        cm.conferir(proc.resultados, c)
        for n, k in molas.items():
            w = -sum(f * float(proc.resultados[caso].deslocamentos[n][2]) for caso, f in c.parcelas)
            recalques[n][c.nome] = w
            tensoes[n][c.nome] = k * w / areas[n]
    nos = tuple(NoSolo(*xy[n], areas[n], tensoes[n], recalques[n]) for n in molas)
    maxima, comb = max((v, c) for n in nos for c, v in n.tensao.items())
    total = sum(n.area for n in nos)
    piores = [(max(n.tensao[c.nome] for n in nos), admissivel * (FATOR_VENTO_BASE if _tem_vento(snap, c) else 1.0), c.nome)
              for c in combs] if admissivel else []
    pior = max(piores, key=lambda z: z[0] / z[1], default=None)
    taxa = None if pior is None else pior[0] / pior[1]
    distorcao, par = _distorcao(nos, combs, pilares)
    w = [v for n in nos for v in n.recalque.values()]
    return Solo(nos, admissivel, origem, maxima, comb, min(v for n in nos for v in n.tensao.values()), taxa,
                {c.nome: sum(n.tensao[c.nome] * n.area for n in nos) / total for c in combs}, max(w), min(w), distorcao, par,
                max(sum(n.area for n in nos if n.tensao[c.nome] < -1e-6) for c in combs) / total,
                *((pior[2], pior[0], pior[1]) if pior else ()))


def _distorcao(nos, combs, pilares) -> tuple[float, tuple[str, str]]:
    """A maior diferença de recalque entre dois pilares ÷ a distância entre eles. O recalque do pilar é o do nó mais perto."""
    perto = [(nome, p, min(nos, key=lambda n: math.dist(p, (n.x, n.y)))) for nome, p in pilares]
    pior = (0.0, ("", ""))
    for i, (a, pa, na) in enumerate(perto):
        for b, pb, nb in perto[i + 1:]:
            vao = math.dist(pa, pb)
            if vao > pg.TOL:
                pior = max(pior, (max(abs(na.recalque[c.nome] - nb.recalque[c.nome]) for c in combs) / vao, (a, b)))
    return pior


# --- 3 e 4: esforços ---------------------------------------------------------------------------------------------------
def _fora_dos_pilares(p, q, poligonos) -> tuple[float, float] | None:
    """(u0, u1) do trecho p-q fora das seções dos pilares, 0 a 1; None se está todo dentro. O pilar corta só uma ponta: a malha tem nó
    no centro dele; atravessando sem nó, fica o trecho inteiro."""
    u0, u1 = 0.0, 1.0
    for poli in poligonos:
        dentro_p, dentro_q = (pg.ponto_no_poligono(z, poli) == pg.DENTRO for z in (p, q))
        if dentro_p and dentro_q:
            return None
        if dentro_p or dentro_q:
            a, b = 0.0, 1.0
            for _ in range(40):                    # a face, por bissecção
                m = (a + b) / 2.0
                z = (p[0] + m * (q[0] - p[0]), p[1] + m * (q[1] - p[1]))
                a, b = (m, b) if (pg.ponto_no_poligono(z, poli) == pg.DENTRO) == dentro_p else (a, m)
            u0, u1 = (max(u0, b), u1) if dentro_p else (u0, min(u1, a))
    return (u0, u1) if u1 - u0 > 1e-6 else None


def ler_esforcos(proc, laje, poligonos, movel=None):
    """(trechos com o momento das duas faces, [(x, y, v)] da cortante nos nós), envoltória de ELU. A cortante é a
    resultante das duas direções, com o máximo de cada uma (a favor da segurança). `movel`: a `carga_concentrada_piso.Movel` dos casos que `proc` traz; cada
    combinação vale sem a força e com ela em cada posição."""
    from estructo.analitico import combinacoes as cm
    from estructo.lajes.esforcos import _direcao, larguras_das_secoes
    from estructo.lajes.wood_armer import TorcaoDaGrelha
    snap = proc.snapshot
    combs = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    if not combs:
        raise ValueError("Sem combinação de ELU.")
    freq = [c for c in proc.combinacoes if c.finalidade == cb.FREQUENTE]
    torcao, bases = TorcaoDaGrelha(proc), larguras_das_secoes(snap)
    casos = sorted({caso for c in (*combs, *freq) for caso, _f in c.parcelas})
    sozinhas = [cm.CombinacaoAnalise(k, cb.ELU, ((k, 1.0),)) for k in movel.nomes] if movel else []
    trechos, cortantes = [], defaultdict(lambda: {"x": 0.0, "y": 0.0})
    for b in _barras_da_laje(snap, laje.id):
        ests = cm.estacoes(snap, b.id)
        ests = [ests[0], ests[-1]]
        p, q = (cm.ponto_da_estacao(snap, e)[:2] for e in ests)
        fora = _fora_dos_pilares(p, q, poligonos)
        if fora is None:
            continue
        base = bases.get(b.id, float(b.largura_tributaria))
        por_caso = {caso: cm.esforcos_nas_estacoes(snap, proc.resultados[caso], b.id, ests) for caso in casos}
        m, v = {f: 0.0 for f in FACES}, [0.0, 0.0]
        m_freq = {f: 0.0 for f in FACES} if freq else {}
        # [momento, torção e cortante; sem a força e com ela em cada posição; ponta]
        da_forca = np.zeros((3, 1 + len(sozinhas), 2))
        for n, k in enumerate(sozinhas, 1):
            es = cm.esforcos_nas_estacoes(snap, proc.resultados[k.nome], b.id, ests)
            da_forca[:, n] = [-e[4] for e in es], torcao.com_sinal(b.id, k), [e[2] for e in es]
        for c in (*combs, *freq):
            alvo = m if c.finalidade == cb.ELU else m_freq
            my = [-sum(f * float(por_caso[caso][k][4]) for caso, f in c.parcelas) for k in (0, 1)]
            f_movel = movel.fatores.get(c.nome, 0.0) if movel else 0.0
            if f_movel:
                my, mt = (np.array(q) + f_movel * d for q, d in zip((my, torcao.com_sinal(b.id, c)), da_forca))
                my, mt = my.T, np.abs(mt).T
            else:
                mt = torcao.nas_estacoes(b.id, c, ests)
            for u in fora:                         # na face do pilar, linear entre os nós: a favor da segurança no pico
                mu, tu = my[0] + u * (my[1] - my[0]), mt[0] + u * (mt[1] - mt[0])
                alvo[INFERIOR], alvo[SUPERIOR] = max(alvo[INFERIOR], float(np.max(tu + mu)) / base), max(alvo[SUPERIOR], float(np.max(tu - mu)) / base)
            for k in (0, 1) if alvo is m else ():
                vz = sum(f * float(por_caso[caso][k][2]) for caso, f in c.parcelas)
                v[k] = max(v[k], float(np.max(np.abs(vz + f_movel * da_forca[2, :, k]))) / base)
        d = _direcao(b)
        s = [(z[0] if d == "x" else z[1]) for z in (p, q)]
        s0, s1 = (s[0] + u * (s[1] - s[0]) for u in fora)
        trechos.append(Trecho(d, round(p[1] if d == "x" else p[0], 4), min(s0, s1), max(s0, s1), base, m, m_freq))
        for no, vz in zip((b.no_i, b.no_j), v):
            cortantes[no][d] = max(cortantes[no][d], vz)
    if not trechos:
        raise ValueError(f"{laje.nome}: sem barras da laje no modelo.")
    nos = {n.id: (n.x, n.y) for n in snap.nos}
    return trechos, [(*nos[n], math.hypot(v["x"], v["y"])) for n, v in cortantes.items()]


def _distancia(p, poli) -> float:
    if pg.ponto_no_poligono(p, poli) != pg.FORA:
        return 0.0
    return min(pg.distancia_ponto_segmento(p, a, b) for a, b in zip(poli, poli[1:] + poli[:1]))


# --- 6: armadura -------------------------------------------------------------------------------------------------------
def _altura_util(par, h: float, direcao: str, bitola: float, externa: float) -> float:
    """x na camada de fora, y por dentro dela (`externa`: a bitola da camada de fora, mm)."""
    return h - par.cobrimento - (externa / 1000.0 if direcao == "y" else 0.0) - bitola / 2000.0


def _malha(face: str, direcao: str, h: float, par, externa: float) -> Malha:
    """A menor malha que cobre a armadura mínima (Md,mín e ρmín, 17.3.5.2.1), s ≤ 20 cm e ≤ 2h (20.1)."""
    from estructo.lajes import dimensionamento as dm
    s_max = min(0.20, 2.0 * h)
    for phi in par.bitolas:
        d = _altura_util(par, h, direcao, phi, externa or phi)
        minima = max(dm.rho_min_tabela(par.fck) * h * 1e4, dm.as_flexao(dm.md_minimo(h, par), h, d, par.fck_flexao, par.fyk_flexao))
        s = min(math.floor(_area(phi) / minima * 100.0 + 1e-9) / 100.0, s_max)
        if s >= 0.15 or (phi == par.bitolas[-1] and s >= par.espacamento_minimo):      # sobra espaço para o reforço no meio
            m = Malha(face, direcao, d, minima, phi, s)
            m.m_resistente = _momento_resistente(m.as_efetiva, d, par)
            return m
    raise ValueError(f"A armadura mínima não cabe em uma camada de ø{par.bitolas[-1]:g}: laje espessa demais para esta verificação.")


def _momento_resistente(as_: float, d: float, par) -> float:
    """kN·m/m: MRd = As·fyd·(d − 0,4x), 0,8x·0,85·fcd = As·fyd por metro, fck até 50 MPa e aço escoando (17.2.2)."""
    f = as_ * 1e-4 * par.fyk_flexao / 1.15 * 1000.0
    x = f / (0.8 * 0.85 * par.fck_flexao / 1.4 * 1000.0)
    return f * (d - 0.4 * x)


def ancoragem(bitola: float, par, face: str, h: float) -> float:
    """m: lb = φ/4 · fyd/fbd, reta (9.4.2.4). Aderência má em cima (η2 = 0,7) quando h passa de 30 cm (9.3.1)."""
    from estructo.lajes.cortante_rpu import fctd
    fbd = 2.25 * (0.7 if face == SUPERIOR and h > 0.30 else 1.0) * fctd(par.fck)
    return max(bitola / 4000.0 * (par.fyk / 1.15) / fbd, 25.0 * bitola / 1000.0)


def fissuracao(m: float, h: float, d: float, par, bitolas, espacamentos, alfa_e: float) -> float:
    """mm: wk (17.3.3.2) por metro com o momento frequente `m` (kN·m/m) e as camadas de `bitolas` (mm) a `espacamentos` (m), intercaladas.
    Abaixo do momento de fissuração (17.3.1, α = 1,5 e fctk,inf) não há fissura. Vale a barra com a maior abertura; a largura de
    concreto em volta de cada uma é a distância média entre as barras."""
    from estructo.concreto import ancoragem as anc
    from estructo.fundacoes.blocos import fissuracao as fs
    if m <= 1.5 * 0.7 * anc.fctm(par.fck) * 1000.0 * h * h / 6.0:
        return 0.0
    as_ = sum(_area(p) / s for p, s in zip(bitolas, espacamentos))
    s_medio = 1.0 / sum(1.0 / s for s in espacamentos)
    _x, _i, sigma = fs.sigma_estadio2(m, 100.0, d * 100.0, as_, alfa_e)
    return max(min(fs._wk(sigma, p, s_medio * 100.0, par.cobrimento * 100.0, par.fck, anc.eta1(par.fyk))[2:]) for p in bitolas)


def _m_da_faixa(zona, face: str, pm1: float, md: float) -> float:
    """O momento frequente da faixa, na mesma proporção do pico que o Md dela (D-2464 e D-2818)."""
    pico = max(z.m[face] for z in zona)
    return max(z.m_freq.get(face, 0.0) for z in zona) * (md / pico if pico > 0.0 else 1.0)


def _grupos(trechos: list[Trecho], face: str, limite: float, folga: float) -> list[list[Trecho]]:
    """Os trechos com momento acima do que a malha resiste, juntos os da mesma linha ou de linhas vizinhas a menos de `folga` ao longo
    das barras (os reforços deles se sobreporiam)."""
    resto = [z for z in trechos if z.m[face] > limite + 1e-9]
    grupos = []
    while resto:
        grupo, fila = [], [resto.pop()]
        while fila:
            a = fila.pop()
            grupo.append(a)
            perto = [b for b in resto if abs(a.t - b.t) <= max(a.largura, b.largura) + 0.01
                     and min(a.s1, b.s1) >= max(a.s0, b.s0) - folga]
            resto = [b for b in resto if b not in perto]
            fila += perto
        grupos.append(grupo)
    return grupos


def _faixas(grupo: list[Trecho], face: str, largura_minima: float) -> list[list[Trecho]]:
    """O grupo repartido em faixas de linhas: a do pico (critério 0,90 e 0,05 de `lajes.faixas.agrupar`) e as dos dois lados. A lateral
    mais estreita que `largura_minima` fica na do pico."""
    from estructo.lajes import faixas as fx
    linhas = defaultdict(list)
    for z in grupo:
        linhas[z.t].append(z)
    fs = [fx.Faixa(zs[0].direcao, t, zs[0].largura, max(z.m[face] for z in zs)) for t, zs in sorted(linhas.items())]
    pico = [f.coord for f in fx.agrupar(fs).zona_max]
    lados = [[f for f in fs if f.coord < min(pico)], [f for f in fs if f.coord > max(pico)]]
    lados = [z for z in lados if sum(f.largura for f in z) >= largura_minima]
    proprias = {f.coord for z in lados for f in z}
    return [[z for t in linhas if t not in proprias for z in linhas[t]], *([z for f in lado for z in linhas[f.coord]] for lado in lados)]


def _no_concreto(contornos, direcao: str, s_meio: float, t: tuple[float, float]) -> tuple[float, float] | None:
    """(s0, s1) livre em torno de `s_meio` em toda a faixa `t`: até o contorno da laje ou um furo. `contornos`: [laje, furos...]. None
    quando a faixa sai do concreto ali."""
    i, j = (0, 1) if direcao == "x" else (1, 0)
    a, b = -math.inf, math.inf
    n = max(2, math.ceil((t[1] - t[0]) / 0.10))
    for k in range(n + 1):
        tk = t[0] + 1e-6 + (t[1] - t[0] - 2e-6) * k / n
        cortes = [p[i] + (tk - p[j]) / (q[j] - p[j]) * (q[i] - p[i]) for c in contornos for p, q in zip(c, c[1:] + c[:1])
                  if (p[j] - tk) * (q[j] - tk) < 0.0]
        if sum(z < s_meio for z in cortes) % 2 == 0:
            return None
        a, b = max([a, *(z for z in cortes if z <= s_meio)]), min([b, *(z for z in cortes if z > s_meio)])
    return a, b


def _media_das_linhas(linhas: list[Trecho], face: str, piso: float) -> float:
    """kN·m/m: a média dos picos das linhas da direção, com piso no momento mínimo, ponderada pela largura, a média da homogeneização das
    lajes (D-2464)."""
    pico, largura = {}, {}
    for z in linhas:
        pico[z.t], largura[z.t] = max(z.m[face], pico.get(z.t, piso)), z.largura
    return sum(m * largura[t] for t, m in pico.items()) / sum(largura.values()) if pico else 0.0


def _reforco(zona: list[Trecho], face: str, malha: Malha, h: float, par, contornos, externa: float, pm1: float, media: float,
             alfa_e: float = 0.0, wk_lim: float = math.inf) -> Reforco | None:
    """Barras entre as da malha (ou duas por vão dela; os furos que cortam a zona ficam em `Reforco.furos`) que completam a As da zona; None se a malha basta. O momento é o das faixas das
    lajes e do TQS (D-2464): o maior entre `pm1` × o pico e a `media` das linhas, até o pico. Também limita a fissura a `wk_lim`, mm
    (`alfa_e` = 0: sem essa conta)."""
    from estructo.fundacoes import radier_furos as rf
    from estructo.lajes import dimensionamento as dm
    pico = max(z.m[face] for z in zona)
    md = min(pico, max(pm1 * pico, media))
    if md <= malha.m_resistente + 1e-9:
        return None
    s0, s1 = min(z.s0 for z in zona), max(z.s1 for z in zona)
    t0, t1 = min(z.t - z.largura / 2.0 for z in zona), max(z.t + z.largura / 2.0 for z in zona)
    ts = [q[1 if malha.direcao == "x" else 0] for q in contornos[0]]
    t0, t1 = max(t0, min(ts) + par.cobrimento), min(t1, max(ts) - par.cobrimento)
    avisos, achado = [], None
    m_freq = _m_da_faixa(zona, face, pm1, md)
    for esp in (malha.espacamento, malha.espacamento / 2.0):
        livre = malha.espacamento * (0.5 if esp == malha.espacamento else 1.0 / 3.0)
        for phi in par.bitolas:
            if phi / 1000.0 > h / 8.0 or livre - (phi + malha.bitola) / 2000.0 < ESPACO_LIVRE:
                continue
            d = min(malha.d, _altura_util(par, h, malha.direcao, phi, externa))
            try:
                total = dm.as_flexao(md, h, d, par.fck_flexao, par.fyk_flexao)
            except ValueError as exc:
                return Reforco(face, malha.direcao, (s0, s1), (t0, t1), md, math.inf, phi, esp, 0, avisos=[f"{exc}: aumente a espessura"])
            wk = fissuracao(m_freq, h, d, par, (malha.bitola, phi), (malha.espacamento, esp), alfa_e) if alfa_e else 0.0
            achado = (phi, esp, total, wk)
            if _area(phi) / esp + malha.as_efetiva >= total - 1e-9 and wk <= wk_lim + 1e-9:
                break
        else:
            continue
        break
    else:
        avisos.append("o reforço não cabe entre as barras da malha, em uma camada: aumente a espessura ou arme em duas camadas")
    phi, esp, total, wk = achado or (par.bitolas[0], malha.espacamento, math.inf, 0.0)
    extra = malha.d + ancoragem(phi, par, face, h)            # al = d (17.4.2.2) e a ancoragem reta
    maior = max(zona, key=lambda z: z.m[face])
    cortam = [f for f in contornos[1:] if rf.na_zona(f, malha.direcao, (s0, s1), (t0, t1))]
    livre = _no_concreto([f for f in contornos if f not in cortam], malha.direcao, (maior.s0 + maior.s1) / 2.0, (t0, t1))
    if livre is None:
        livre = (s0, s1)
        avisos.append("faixa de reforço em borda recortada: detalhe à parte")
    a, b = livre[0] + par.cobrimento, livre[1] - par.cobrimento
    s = max(a, s0 - extra), min(b, s1 + extra)
    if s0 < livre[0] - 1e-6 or s1 > livre[1] + 1e-6:
        avisos.append("faixa de reforço cortada por recorte: detalhe à parte")
    ganchos = (s[0] > s0 - extra + 1e-9, s[1] < s1 + extra - 1e-9)
    return Reforco(face, malha.direcao, s, (t0, t1), md, total, phi, esp, max(1, math.ceil((t1 - t0) / esp - 1e-9)), ganchos, avisos, wk,
                   zona=(s0, s1), furos=tuple(rf.caixa(f) for f in cortam))


def _cobre(r: Reforco, z: Trecho, cobrimento: float) -> bool:
    """O reforço passa pelo trecho. Na borda, a faixa e as barras acabam a um cobrimento dela, e o trecho pode estar em cima dela."""
    return r.t[0] - cobrimento - 1e-9 <= z.t <= r.t[1] + cobrimento + 1e-9 and min(r.s[0], r.zona[0]) <= z.s0 + 1e-9 and z.s1 <= max(r.s[1], r.zona[1]) + 1e-9


def _aco(reforcos) -> float:
    """kg dos reforços."""
    return sum(r.quantidade * r.comprimento * _massa(r.bitola) for r in reforcos)


def _massa(bitola: float) -> float:
    """kg/m."""
    return _area(bitola) * 1e-4 * DENSIDADE_ACO


def _regiao(laje):
    """O concreto em planta (shapely): a laje menos a união dos furos, que podem se sobrepor ou passar da borda."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    regiao = Polygon([q[:2] for q in laje.contorno])
    furos = [Polygon([q[:2] for q in f]) for f in getattr(laje, "furos", None) or () if len(f) > 2]
    return regiao.difference(unary_union(furos)) if furos else regiao


def area_livre(laje) -> float:
    return float(_regiao(laje).area)


def contornos_livres(laje) -> list[list[tuple[float, float]]]:
    """[a borda de fora, os furos...], m."""
    if not getattr(laje, "furos", None):
        return [[tuple(map(float, q[:2])) for q in laje.contorno]]
    return aneis(_regiao(laje))


def aneis(regiao) -> list[list[tuple[float, float]]]:
    """As bordas de fora e depois os furos de uma região do shapely, m."""
    partes = sorted(getattr(regiao, "geoms", [regiao]), key=lambda z: -z.area)
    aneis = [z.exterior for z in partes] + [a for z in partes for a in z.interiors]
    return [[(round(x, 6), round(y, 6)) for x, y in a.coords[:-1]] for a in aneis]


def armar(trechos: list[Trecho], laje, par, pm1: float = 1.0, alfa_e: float = 0.0, wk_lim: float = math.inf) -> tuple[list[Malha], list[Reforco]]:
    """As quatro malhas (face e direção) e os reforços. `alfa_e` = Es/Ecs e `wk_lim` (mm): a abertura de fissuras (D-2818)."""
    from estructo.fundacoes import radier_furos as rf
    from estructo.fundacoes import radier_recorte as rc
    from estructo.lajes import dimensionamento as dm
    h = float(laje.espessura)
    contornos = [[tuple(map(float, q[:2])) for q in laje.contorno], *rf.furos_da_laje(laje)]
    malhas, reforcos = [], []
    for face in FACES:
        externa = 0.0                                # a maior bitola da camada de fora, conhecida depois da direção x
        for direcao in ("x", "y"):
            malha = _malha(face, direcao, h, par, externa)
            linhas = [z for z in trechos if z.direcao == direcao]
            media = _media_das_linhas(linhas, face, dm.md_minimo(h, par))
            novos = []
            folga = 2.0 * (malha.d + ancoragem(malha.bitola, par, face, h))
            for grupo in _grupos(linhas, face, malha.m_resistente, folga):
                junto, separado = ([r for inteira in zonas for zona in rc.repartir(inteira, contornos[0], direcao, par.cobrimento)
                                    if (r := _reforco(zona, face, malha, h, par, contornos, externa, pm1, media, alfa_e, wk_lim))]
                                   for zonas in ([grupo], _faixas(grupo, face, par.faixas_largura_minima)))
                novos += separado if _aco(separado) < (1.0 - par.faixas_economia_minima) * _aco(junto) else junto
            externa = max([malha.bitola, *(r.bitola for r in novos)])
            so_malha = [z for z in linhas if not any(_cobre(r, z, par.cobrimento) for r in novos)]
            malha.md = max((min(z.m[face], max(pm1 * z.m[face], media)) for z in so_malha), default=0.0)
            if alfa_e:
                malha.wk = fissuracao(max((_m_da_faixa([z], face, pm1, min(z.m[face], malha.m_resistente)) for z in so_malha), default=0.0),
                                      h, malha.d, par, (malha.bitola,), (malha.espacamento,), alfa_e)
            malhas.append(malha)
            reforcos += sorted(novos, key=lambda r: (r.t, r.s))
    return malhas, reforcos


# --- 5: punção ---------------------------------------------------------------------------------------------------------
def _taxa(malhas, reforcos, direcao: str, caixa, d: float, face: str = INFERIOR) -> float:
    """% da armadura da `face` tracionada que cruza o pilar mais 3d de cada lado (19.5.3.2), com os reforços que passam do contorno C′ (2d) ou
    acabam em gancho na borda antes dele."""
    x0, x1, y0, y1 = caixa
    (a, b), (sa, sb) = ((y0, y1), (x0, x1)) if direcao == "x" else ((x0, x1), (y0, y1))
    a, b = a - 3.0 * d, b + 3.0 * d
    malha = next(m for m in malhas if (m.face, m.direcao) == (face, direcao))
    as_ = malha.as_efetiva
    for r in reforcos:
        if (r.face, r.direcao) == (face, direcao) and (r.ganchos[0] or r.s[0] <= sa - 2.0 * d) and (r.ganchos[1] or r.s[1] >= sb + 2.0 * d):
            as_ += r.as_efetiva * max(0.0, min(b, r.t[1]) - max(a, r.t[0])) / (b - a)
    return min(2.0, as_ / (100.0 * 100.0 * d) * 100.0)


def verificar_puncao(projeto, edificio, pav, laje, pilares, esforcos: dict, malhas, reforcos, par, face: str = INFERIOR) -> tuple[list, list[str]]:
    """([PuncaoPilar], o que não foi verificado). `esforcos`: pilar → [(combinação de ELU, N, Mx, My)], a ação do pilar no radier (kN, kN·m, eixos globais).
    `face`: a tracionada, de baixo no pilar e de cima na estaca (SE.5)."""
    from estructo.puncao import do_modelo as dm
    from estructo.puncao.calcpunc import calculo as calc
    from estructo.puncao.calcpunc import detalhamento as dt
    from estructo.puncao.calcpunc import parametros as pp
    armadura = str(dm._crit(projeto, edificio, "puncao_armadura", pav.id))
    tipo, estilo = dm.ARMADURAS[armadura]
    phi = float(dm._crit(projeto, edificio, "puncao_bitola", pav.id))
    minima = str(dm._crit(projeto, edificio, "puncao_armadura_minima", pav.id))
    crit = pp.Criterios(kn_por_tf=dm.KN_POR_TF, gama_f=1.0, fyk=par.fyk, rho_das_barras=False, detalhe_estribo=estilo,
                        momento_em_C=dm._sim(dm._crit(projeto, edificio, "puncao_momento_no_contorno_c", pav.id)),
                        armadura_obrigatoria=minima in dm.ARMADURA_MINIMA,
                        obrigatoria_modo=dm.ARMADURA_MINIMA.get(minima, pp.OBRIGATORIA_CONTORNO))
    aberto = dm._sim(dm._crit(projeto, edificio, "puncao_radier_contorno_aberto", pav.id))
    saida, faltam = [], []
    for pilar, lance, poli in pilares:
        try:
            cp, centro, ang = dm.pilar_calcpunc(pilar, poli, lance)
            # a tração arranca o pilar: fora desta verificação
            es = [dm.EsforcoPilar(nome, n, my, -mx) for nome, n, mx, my in esforcos.get(pilar.id, ()) if n > 0.0]
            if not es:
                raise dm.ErroPuncao(f"{pilar.nome}: sem compressão nas combinações de ELU: arrancamento não verificado")
            if face == INFERIOR and any(n < 0.0 for _c, n, _mx, _my in esforcos.get(pilar.id, ())):   # a estaca avisa em _puncao_das_estacas
                faltam.append(f"{pilar.nome}: pilar tracionado em combinação de ELU: arrancamento não verificado")
            es = dm.girar_esforcos(es, ang)
            caixa_g = dm._caixa(poli)
            local = [dm._girar(q, -ang, centro) for q in poli] if ang else poli
            caixa = dm._caixa(local)
            maior = max(r.bitola for r in (*malhas, *(r for r in reforcos if r.face == face)))
            dx, dy = dm.alturas_uteis(laje.espessura * 100.0, par.cobrimento * 100.0, maior, phi if tipo == pp.ESTRIBO else None)
            d = (dx + dy) / 200.0
            rho = [_taxa(malhas, reforcos, z, caixa_g, d, face) for z in ("x", "y")]
            if ang:
                rho = [min(rho)] * 2                 # barras globais num pilar girado (D-506)
            cp.posicao = dm.posicao(pav, caixa, d, ang, centro)
            borda = None
            if aberto:
                pontos = [dm._girar(q, -ang, centro) if ang else q for q in ((float(z[0]), float(z[1])) for z in laje.contorno)]
                borda = tuple(((x - centro[0]) * 100.0, (y - centro[1]) * 100.0) for x, y in pontos)
            if cp.circular and cp.posicao != "interno":
                dm.conferir_circular_no_bordo(pilar.nome, cp.diametro, borda)
            entrada = calc.Entrada(cp, calc.Laje(h=laje.espessura * 100.0, dx=dx, dy=dy, fck=par.fck, rho_x=rho[0], rho_y=rho[1],
                                                 cobrimento=par.cobrimento * 100.0),
                                   dm.carregamentos(es, frozenset() if borda is not None else cp.livres), calc.ArmaduraPuncao(tipo, phi),
                                   dm.furos_perto(laje, centro, caixa, d, ang), crit, contorno_laje=borda)
            p = dm.PuncaoPilar(pilar.id, pilar.nome, pav.id, laje.id, cp.posicao, centro, entrada, es, angulo=ang)
            p.resultado = calc.calcular(entrada)
            p.detalhamento = dt.detalhar(p.resultado)
            saida.append(p)
        except ValueError as exc:                    # ErroPuncao é ValueError
            faltam.append(str(exc))
    return saida, faltam


def _puncao_das_estacas(projeto, edificio, pav, laje, estacas, pilares, malhas, reforcos, par) -> list[str]:
    """SE.5: a punção de cada estaca, com a face de cima tracionada; preenche `EstacaResultado.puncao` e devolve o que não foi verificado. A estaca
    circular entra como o quadrado de mesmo perímetro, que tem os mesmos contornos e vale também perto do bordo; a altura útil conta da cabeça
    dela. A carga da estaca sob o pilar vai direto a ele, sem punção. O solo e o peso dentro do contorno não descontam (a favor da segurança)."""
    faltam = []
    for e in estacas:
        m = e.mola
        if any(pg.ponto_no_poligono((m.x, m.y), poli) != pg.FORA for *_r, poli in pilares):
            continue
        if max((n for _c, n, _mx, _my in e.elu), default=0.0) <= 0.0:
            faltam.append(f"{e.nome}: estaca sem compressão nas combinações de ELU: arrancamento não verificado")
            continue
        a = res.lado_equivalente(m.diametro) / 2.0
        poli = [(m.x - a, m.y - a), (m.x + a, m.y - a), (m.x + a, m.y + a), (m.x - a, m.y + a)]
        apoio = SimpleNamespace(id=m.id, nome=e.nome, forma="Retangular"), SimpleNamespace(poligono=None), poli
        if any(n < 0.0 for _c, n, _mxz, _myz in e.elu):
            faltam.append(f"{e.nome}: estaca tracionada em combinação de ELU: arrancamento não verificado")
        # engastada: o momento da cabeça com os dois sentidos; o do plano yz gira em torno de X e o do plano xz, em torno de Y
        acoes = []
        for c, n, mxz, myz in e.elu:
            sentidos = ((1, 1), (1, -1), (-1, 1), (-1, -1)) if abs(mxz) + abs(myz) > 1e-6 else ((1, 1),)
            acoes += [(c, n, sx * myz, sy * mxz) for sx, sy in sentidos]
        embutida = replace(laje, espessura=laje.espessura - (laje.espessura / 2.0 - m.braco))
        feitas, erros = verificar_puncao(projeto, edificio, pav, embutida, [apoio], {m.id: acoes}, malhas, reforcos, par, SUPERIOR)
        e.puncao = feitas[0] if feitas else None
        faltam += [t if t.startswith(e.nome) else f"{e.nome}: {t}" for t in erros]
    return faltam


def _alcance_da_puncao(p) -> float:
    """m da face do pilar ao último contorno verificado à punção (C″, quando há armadura)."""
    arm = p.resultado.armadura
    return max((c.r for c in arm.contornos), default=0.0) / 100.0 if arm is not None else 0.0


def cobrimento(edificio) -> float:
    """m, nas duas faces: o maior entre o de laje e o de elemento em contato com o solo (Tabela 7.2) ou os do usuário para eles."""
    from estructo.lajes.processamento import cobrimento_da_laje
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    solo = (getattr(edificio, "cobrimentos_usuario", None) or {}).get("em contato com o solo")
    if solo is None:
        solo = cobrimento_nominal(edificio.caa, "em contato com o solo", edificio.norma, controle_rigoroso=edificio.controle_rigoroso).valor
    return max(cobrimento_da_laje(edificio), float(solo) / 1000.0)


def _posicoes_que_pedem(proc, laje, movel, estacas) -> list[str]:
    """Os casos da carga concentrada que dão o maior ou o menor recalque de algum nó da laje ou esforço na cabeça de alguma estaca."""
    snap, casos = proc.snapshot, list(movel.nomes)
    nos = [v.no for v in snap.vinculos if any(o.elemento_id == laje.id for o in v.origem)]
    no_da = {i: v.no for v in snap.vinculos for i in res.ids_no_vinculo(v, laje.id)}
    xyz = {n.id: (n.x, n.y, n.z) for n in snap.nos}
    linhas = []
    for k in casos:
        u = proc.resultados[k].deslocamentos
        linhas.append([*(float(u[n][2]) / RECALQUE_DESPREZIVEL for n in nos),
                       *(float(x) / ESFORCO_DESPREZIVEL for e in estacas if e.id in no_da for x in e.na_cabeca(xyz[no_da[e.id]], u[no_da[e.id]]))])
    a = np.array(linhas)
    return [casos[i] for i in sorted({int(i) for x in (a, -a) for i, maior in zip(x.argmax(axis=0), x.max(axis=0)) if maior > 1.0})]


# --- o radier inteiro --------------------------------------------------------------------------------------------------
@dataclass
class Leitura:
    """O que o dimensionamento tira de uma análise: a da estrutura acabada ou a de uma etapa de montagem (`radier_etapas`)."""
    solo: Solo
    estacas: list
    trechos: list[Trecho]
    cortantes: list[tuple[float, float, float]]
    esforcos: dict                                # pilar → [(combinação de ELU, N, Mx, My)]


def pilares_no_radier(edificio, pav, laje) -> list[tuple]:
    """[(pilar, lance, contorno na base)] dos que nascem na `laje`."""
    from estructo.geometria.solidos import caixa_do_pilar
    contorno = [tuple(map(float, q[:2])) for q in laje.contorno]
    pilares = []
    for p in edificio.pilares:
        trecho = _primeiro_trecho(edificio, p)
        if trecho is None or trecho.base.pavimento_id != pav.id:
            continue
        lance = p.lance(trecho.topo.pavimento_id)
        poli = [tuple(q[:2]) for q in caixa_do_pilar(p, lance)]
        if pg.ponto_no_poligono(pg.centroide(poli), contorno) != pg.FORA:
            pilares.append((p, lance, poli))
    return pilares


def com_os_shafts(pav, laje):
    """O shaft hospedado na laje conta como furo dela em todo o cálculo (a grelha também o abre)."""
    return replace(laje, furos=[*laje.furos, *(a.contorno for a in pav.aberturas if a.laje_id == laje.id and len(a.contorno) > 2)])


def ler(projeto, edificio, pav, laje, proc, esforcos: dict, kv: float, admissivel: float | None = None, origem: str = "",
        movel=None) -> Leitura:
    """`proc`: snapshot, resultados e combinações com ELU e característica. `kv`: ver `ler_solo`; `movel`: ver `ler_esforcos`."""
    from estructo.modelo import desnivel_do_nivel
    laje = com_os_shafts(pav, laje)
    pilares = pilares_no_radier(edificio, pav, laje)
    molas = res.do_radier(projeto, edificio, pav, laje, float(pav.cota) - desnivel_do_nivel(pav, laje.nivel_auxiliar),
                          res.cargas_usadas(proc.snapshot))
    trechos, cortantes = ler_esforcos(proc, laje, [poli for *_r, poli in pilares], movel)
    if movel:
        combs = [c for c in proc.combinacoes if c.finalidade in (cb.ELU, cb.CARACTERISTICA)]
        proc = SimpleNamespace(snapshot=proc.snapshot, resultados=proc.resultados,
                               combinacoes=[*proc.combinacoes, *movel.repetidas(combs, _posicoes_que_pedem(proc, laje, movel, molas))])
    solo = ler_solo(proc, laje, kv, admissivel, origem, [(p.nome, pg.centroide(poli)) for p, _l, poli in pilares], molas)
    return Leitura(solo, res.ler(proc, laje, molas) if molas else [], trechos, cortantes,
                   {p.id: list(esforcos.get(p.id, ())) for p, *_r in pilares})


def dimensionar(projeto, edificio, pav, laje, leitura: Leitura, kv: float) -> Radier:
    """O radier com os esforços de `leitura`."""
    from estructo.lajes import processamento as lp
    from estructo.lajes.cortante_rpu import vrd1
    from estructo.puncao.do_modelo import _crit
    par = replace(lp.parametros(projeto, edificio, pav), bitolas=BITOLAS, cobrimento=cobrimento(edificio))
    h = float(laje.espessura)
    laje = com_os_shafts(pav, laje)
    pilares = pilares_no_radier(edificio, pav, laje)
    solo, estacas, trechos, cortantes, esforcos = leitura.solo, leitura.estacas, leitura.trechos, leitura.cortantes, leitura.esforcos
    from estructo.fundacoes import radier_armacao as rar
    from estructo.fundacoes import radier_furos as rf
    from estructo.fundacoes.blocos import fissuracao as fs
    wk_lim = fs.wk_limite(edificio.caa)
    malhas, reforcos = armar(trechos, laje, par, float(_crit(projeto, edificio, "lajes_faixas_pm1", pav.id)),
                             fs.alfa_e(par.fck), wk_lim)
    puncao, faltam = verificar_puncao(projeto, edificio, pav, laje, pilares, esforcos, malhas, reforcos, par)
    faltam += _puncao_das_estacas(projeto, edificio, pav, laje, estacas, pilares, malhas, reforcos, par)
    # cortante: a menor d e a menor taxa das malhas de baixo; k = 1,6 − d, no mínimo 1 (toda a malha chega ao apoio)
    dv = min(m.d for m in malhas)
    resistente = vrd1(dv, par.fck, 0.0, min(m.as_efetiva for m in malhas) / (1e4 * dv), max(1.0, 1.6 - dv))
    alcance = {p.pilar_id: _alcance_da_puncao(p) for p in puncao}
    regioes = [(poli, max(2.0 * dv, alcance.get(p.id, 0.0))) for p, _l, poli in pilares]
    for e in estacas:
        a, m = res.lado_equivalente(e.mola.diametro) / 2.0, e.mola
        regioes.append(([(m.x - a, m.y - a), (m.x + a, m.y - a), (m.x + a, m.y + a), (m.x - a, m.y + a)],
                        max(2.0 * dv, _alcance_da_puncao(e.puncao) if e.puncao is not None else 0.0)))
    pontos = [PontoCortante(x, y, v, resistente) for x, y, v in cortantes if all(_distancia((x, y), poli) >= r - 1e-9 for poli, r in regioes)]
    avisos = []
    if solo.admissivel is None:
        avisos.append("tensão admissível não informada e sem sondagem: a tensão no solo não foi verificada")
    if solo.descolada > 1e-9:
        avisos.append(f"o radier levanta em {solo.descolada * 100:.0f}% da área; a análise é linear e as tensões do resto aumentam".replace(".", ","))
    for e in estacas:
        if e.taxa is None:
            faltam.append(f"{e.nome}: {'tração' if e.carga_minima < 0.0 else 'carga'} na estaca sem capacidade admissível para comparar")
    avisos += dict.fromkeys(a for e in estacas for a in e.mola.avisos)
    if (longe := max(estacas, key=lambda e: abs(e.fora_da_mola), default=None)) and abs(longe.fora_da_mola) > 0.10:
        avisos.append(f"a carga da {longe.nome} difere {abs(longe.fora_da_mola) * 100:.0f}% da que deu a mola dela pela sondagem: aumente as voltas das "
                      "molas com as reações do pórtico")
    if any(e.mola.kh > 0.0 for e in estacas) and max((*(getattr(laje, "base_elastica_horizontal", None) or ()), 0.0)) <= 0.0:
        avisos.append("o solo sem kx e ky prende o radier no plano: a força horizontal fica nele; informe kx e ky para reparti-la com as estacas")
    if any(max(e.horizontais.values()) > 1.0 for e in estacas):
        avisos.append(f"força horizontal de até {max(max(e.horizontais.values()) for e in estacas):.1f} kN na cabeça das estacas: a armadura do fuste "
                      "para ela não é calculada aqui".replace(".", ",", 1))
    contornos = contornos_livres(laje)
    area = area_livre(laje)
    if any(m.wk > wk_lim + 1e-9 for m in malhas):
        avisos.append("abertura de fissuras acima do limite fora dos reforços: reduza o espaçamento da malha ou aumente a espessura")
    dos_furos = rf.reforcar(laje, malhas, reforcos, par, float(_crit(projeto, edificio, "lajes_furo_reforco_alem_da_face", pav.id)))
    posicoes, av = rar.posicoes(malhas, reforcos, contornos, h, par, [poli for *_r, poli in pilares], rf.furos_da_laje(laje), dos_furos)
    return Radier(laje.id, laje.nome, solo, trechos, malhas, reforcos, max(pontos, key=lambda p: p.taxa, default=None), puncao,
                  rar.peso(posicoes), area * h, avisos + av, faltam, pav.id, h, par.cobrimento, par.fck, kv, wk_lim, contornos,
                  [(p.id, p.nome, poli) for p, _l, poli in pilares], posicoes, estacas, res.parcela_das_estacas(estacas, solo) if estacas else {},
                  dos_furos, res.inercias(projeto, edificio, pav.id, 1).get(laje.id))


def _primeiro_trecho(edificio, pilar):
    from estructo.modelo.elementos import trechos_do_pilar
    trechos = trechos_do_pilar(edificio, pilar)
    return trechos[0] if trechos else None


def _kv(projeto, edificio, pav, laje):
    """(`kv_nspt.KvLaje`, SEM_SONDAGEM ou None; regra da tensão), pelos critérios da grelha."""
    from estructo.puncao.do_modelo import _crit
    c = {k: _crit(projeto, edificio, f"grelha_base_elastica_{k}", pav.id) for k in ("correlacao_kv", "faixa_nspt", "prof_nspt", "tensao_nspt")}
    return kv_nspt.kv_da_laje(edificio, laje, float(pav.cota), c["correlacao_kv"], c["faixa_nspt"], float(c["prof_nspt"]), c["tensao_nspt"]), c["tensao_nspt"]


def _kv_do_radier(projeto, edificio, pav, laje) -> float:
    """kN/m³. No «BEL», que traz a mola por nó, k ÷ s², a conta inversa da que leva o kv ao TQS (D-2093)."""
    from estructo.puncao.do_modelo import _crit
    kv, _regra = _kv(projeto, edificio, pav, laje)
    if isinstance(kv, kv_nspt.KvLaje):
        return kv.kv
    return float(laje.base_elastica) / float(_crit(projeto, edificio, "grelha_espacamento_macica", pav.id)) ** 2


def tensao_admissivel(projeto, edificio, pav, laje) -> tuple[float | None, str]:
    """(kPa, origem): a digitada na laje ou a do NSPT, pela mesma regra que dá o coeficiente do solo (D-2092)."""
    digitada = float(laje.base_elastica_tensao_admissivel or 0.0)
    if digitada > 0.0:
        return digitada, "digitada"
    r, regra = _kv(projeto, edificio, pav, replace(laje, base_elastica_kv=0.0, base_elastica_nspt=True))
    if r is None or r == kv_nspt.SEM_SONDAGEM:
        return None, ""
    return r.sigma, f"{regra}, N médio {r.sondagem.n_medio:.1f} da sondagem {r.sondagem.sondagem}"


@dataclass
class ProcessamentoRadiers:
    """O resultado do processamento global: os radiers e os que o cálculo não fechou, por id da laje."""
    radiers: dict = field(default_factory=dict)
    erros: dict = field(default_factory=dict)     # id da laje → (nome, id do pavimento, motivo)


def lajes_radier(edificio) -> list[tuple]:
    """[(pavimento, laje)]: as lajes sobre base elástica em que nasce pilar."""
    from estructo.lajes.processamento import _e_radier
    return [(pav, laje) for pav in edificio.pavimentos for laje in getattr(pav, "lajes", None) or ()
            if kv_nspt.no_solo(laje) and _e_radier(edificio, pav, laje, 1)]


def processar(projeto, edificio, portico=None) -> ProcessamentoRadiers:
    """O passo «Radier» do processamento global: um radier que não fecha não derruba os outros."""
    proc = ProcessamentoRadiers()
    alvos = lajes_radier(edificio)
    if alvos:
        proc.radiers = {r.laje_id: r for r in do_edificio(projeto, edificio, portico, alvos, proc.erros)}
    return proc


def do_edificio(projeto, edificio, portico=None, alvos=None, erros: dict | None = None) -> list[Radier]:
    """Os radiers do edifício. Modelo VI: a laje dentro do pórtico, com o vento e a 2ª ordem global; Modelo IV: a grelha da planta, só
    com as cargas verticais (aviso). `alvos`: [(pavimento, laje)], sem ele todas as lajes sobre base elástica; `erros`: recebe os
    motivos dos que não fecham, no lugar da exceção."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes import radier_etapas as ret
    if alvos is None:
        alvos = [(pav, laje) for pav in edificio.pavimentos for laje in pav.lajes if kv_nspt.no_solo(laje)]
    if not alvos:
        return []
    portico = portico if portico is not None else pm.portico_resolvido(projeto, edificio, "radier")
    leituras, avisos2 = ler_do_portico(projeto, edificio, portico, alvos)
    saida = []
    for pav, laje in alvos:
        leitura = leituras[laje.id]
        try:
            if isinstance(leitura, ValueError):
                raise leitura
            r = dimensionar(projeto, edificio, pav, laje, ret.envoltoria(leitura, ret.das_etapas(portico, laje.id)), _kv_do_radier(projeto, edificio, pav, laje))
        except ValueError as erro:
            if erros is None:
                raise
            erros[laje.id] = (laje.nome, pav.id, str(erro))
            continue
        r.avisos += avisos2
        if edificio.modelo_estrutural != "VI" and any(c.tipo in cb.HORIZONTAIS for c in portico[0].casos):
            r.nao_verificado.append("Modelo IV: o vento não entra na flexão nem na tensão do solo do radier; use o Modelo VI")
        saida.append(r)
    return saida


def ler_do_portico(projeto, edificio, portico, alvos, grelha=None, fracao: float = 1.0) -> tuple[dict, list[str]]:
    """({id da laje: `Leitura` ou o ValueError dela}, avisos da 2ª ordem) dos `alvos`. `grelha(pavimento)`: a da planta no Modelo IV, no lugar da
    grelha do modelo (as etapas de montagem); `fracao`: a da carga variável que as combinações dela já trazem."""
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.aco import tirantes_na_fundacao as tn                                         # MET.39d
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.vigas import processamento as vp
    snap, resultados, combs = portico[:3]
    mapa, resultados, avisos2 = pm.segunda_ordem_do_projeto(projeto, edificio, snap, resultados, combs, portico=portico)
    resultados, combs, mapa = tn.no_portico(edificio, snap, resultados, combs, mapa)
    esforcos = defaultdict(list)
    elu = [c for c in combs if c.finalidade == cb.ELU]
    base: dict = {}
    for e in cm.esforcos_de_pilares(snap, resultados, elu, mapa):
        if e.estacao == "base" and e.cota <= base.get((e.pilar, e.combinacao), (math.inf,))[0]:
            base[(e.pilar, e.combinacao)] = (e.cota, e)
    nas_bases = [e for _cota, e in base.values()]
    nas_bases += ccp.nos_pilares(edificio, snap, combs, nas_bases, cm.coeficientes_do_projeto(projeto, edificio)[0].gama_q)      # D-4222
    for e in nas_bases:
        esforcos[e.pilar].append((e.combinacao, e.N, e.Mx, e.My))
    com_ela, nas = ccp.com_os_casos(edificio, portico)
    movel = nas and ccp.movel(projeto, edificio, combs, snap, nas)
    saida = {}
    for pav, laje in alvos:
        try:
            if edificio.modelo_estrutural == "VI":
                proc = SimpleNamespace(snapshot=com_ela[0], resultados={**com_ela[1], **resultados},
                                       combinacoes=[mapa[c.nome][0] if c.nome in mapa else c for c in combs])
            else:
                proc = grelha(pav.id) if grelha is not None else vp.resolver_grelha(projeto, edificio, pav.id, portico=portico)
                if nas:
                    # na etapa de montagem a fração da variável já está na força; o fator da combinação da grelha também a traz
                    combs_g = [replace(c, parcelas=tuple((k, f / fracao) for k, f in c.parcelas)) for c in proc.combinacoes]
                    movel = ccp.movel(projeto, edificio, combs_g, proc.snapshot, nas)
                    s, da_forca = ccp.na_grelha(projeto, edificio, pav.id, proc.snapshot, ccp.nas_da_transicao(edificio, com_ela))
                    proc = SimpleNamespace(snapshot=s, resultados={**proc.resultados, **da_forca}, combinacoes=proc.combinacoes)
            saida[laje.id] = ler(projeto, edificio, pav, laje, proc, esforcos, _kv_do_radier(projeto, edificio, pav, laje),
                                 *tensao_admissivel(projeto, edificio, pav, laje), movel=movel)
        except ValueError as erro:
            saida[laje.id] = erro
    return saida, avisos2


__all__ = ["BITOLAS", "Leitura", "Malha", "NoSolo", "PontoCortante", "ProcessamentoRadiers", "Radier", "Reforco", "Solo", "Trecho", "ancoragem", "armar", "dimensionar",
           "do_edificio", "lajes_radier", "ler_esforcos", "ler_solo", "processar", "tensao_admissivel", "verificar_puncao"]
