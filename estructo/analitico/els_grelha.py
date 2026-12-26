"""S.4c: ELS da grelha com a rigidez fissurada (não linearidade física aproximada, como a grelha não linear do TQS;
decisão do Eng. Rodrigo de 13/11/2026: o ELS das vigas é verificado na grelha do pavimento). Sem Qt; kN, m.

- A combinação de serviço (S.4a) vira um caso único do snapshot, porque com a rigidez dependendo do momento não se
  superpõem casos (PLANEJAMENTO 6.4).
- Rigidez de cada barra de viga e de laje pela fórmula de Branson (NBR 6118:2023, 17.3.2.1.1), com o motor das vigas
  (`vigas.els`, V.4):
  (EI)eq = Ecs·{(Mr/Ma)³·Ic + [1 − (Mr/Ma)³]·III} ≤ Ecs·Ic,
  Mr = α·fct,m·Ic/yt (17.3.1; fct,m de 8.2.5, α de 17.3.1), III no estádio II com αe = Es/Ecs (Es de 8.3.5).
  Ma é o maior |My| da barra nas pontas e no meio, na combinação; a face tracionada sai do sinal desse momento (z local
  para cima: My < 0 traciona embaixo). A fórmula é aplicada por barra, como a grelha não linear faz por elemento
  (hipótese, D-189).
- Iteração secante: resolve, recalcula o fator de Iy de cada barra (EIeq/EIc), repete até a maior mudança de fator
  ficar abaixo de `TOL_FATOR`. Se a iteração entra num ciclo de período 2 (barras alternando entre fissurada e íntegra),
  a fissuração passa a ser irreversível: o fator só diminui dali em diante (D-404, hipótese conservadora; a fissura não
  fecha quando a redistribuição alivia a barra). Sem ciclo, o resultado é o da secante pura.
- Armadura: a informada por barra; sem ela, a taxa mínima do critério (`grelha_nl_taxa_minima` nas vigas,
  `grelha_nl_taxa_minima_lajes` nas lajes, 0,67·0,15 % de 19.3.3.2) só na face tracionada, sem As′, com o CG a
  `grelha_nl_distancia_armadura` da face (hipótese conservadora: menos aço, menos rigidez, mais flecha; D-189).
- Só combinações de serviço (a rigidez de Branson é de ELS).
- D-2605 (23/12/2026): o padrão é o método do TQS (`resolver_incrementos_tqs`: incrementos iguais sem iterar, seção
  homogeneizada, expoente 4); a secante e o incremental com relaxação acima continuam como opções de `grelha_nl_metodo`.
- Fluência (flecha diferida, 17.3.2.1.2) fica com quem verifica a flecha (vigas e lajes), sobre a flecha imediata daqui.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field, replace
from collections.abc import Mapping

import numpy as np

from estructo import criterios as cr
from estructo.analitico import articulacao
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import secao_peca
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.analitico.solver import tabela as tb
from estructo.fundacoes.blocos import cargas as cb
from estructo.geometria import secoes
from estructo.normas import materiais_6118 as m6118
from estructo.vigas import els
from estructo.vigas import flexao as fx

TOL_FATOR = 1e-4            # tolerância numérica da iteração (mudança do fator de Iy)
MAX_ITERACOES = 60
TIPOS = ("grelha_viga", "grelha_laje")


@dataclass(frozen=True)
class ArmaduraBarra:
    """Armadura longitudinal da barra: áreas (m²) embaixo e em cima e distâncias (m) do CG de cada uma à sua face."""
    as_inf: float
    as_sup: float
    c_inf: float
    c_sup: float


@dataclass(frozen=True)
class ResultadoNaoLinear:
    combinacao: cm.CombinacaoAnalise
    snapshot: ct.AnalysisSnapshot            # o caso da combinação, com os fatores de Iy finais
    resultado: ss.ResultadoSnapshot
    fatores: dict[str, float]                # barra → EIeq/EIc
    iteracoes: int
    avisos: tuple[str, ...]
    etapas: tuple["EtapaCarga", ...] = ()     # NL.2: a história do carregamento incremental (vazia na secante)


@dataclass(frozen=True)
class EtapaCarga:
    """NL.2: uma etapa do carregamento incremental: fração da combinação, iterações e o maior deslocamento vertical
    (m, para baixo positivo) da grelha no fim da etapa (curva carga × flecha)."""
    fracao: float
    iteracoes: int
    flecha_maxima: float
    no: str
    w: dict = field(default_factory=dict, compare=False, repr=False)   # nó → deslocamento vertical (m, para baixo +)


@dataclass(frozen=True)
class SecaoDaPeca(fx.Secao):
    """PRE.6d (D-2923): a peça pré-moldada. O estádio II usa a T equivalente (alma e mesa de cima); a área, a inércia e o
    momento de fissuração, a seção bruta de verdade, também com a mesa de baixo."""
    area_bruta: float = 0.0         # cm²
    w_inf: float = 0.0              # cm³
    w_sup: float = 0.0
    alfa: float = 1.5               # 17.3.1: 1,5 na retangular, 1,2 com mesa em cima ou embaixo
    fct_topo: float = 1.0           # fctm da capa sobre o da peça, no negativo

    @property
    def area(self) -> float:
        return self.area_bruta

    @property
    def y_cg(self) -> float:
        return self.h * self.w_inf / (self.w_inf + self.w_sup)

    @property
    def inercia(self) -> float:
        return self.w_sup * self.y_cg


def _secao_fx(s: ct.SecaoAnalitica) -> tuple[fx.Secao, float] | None:
    """Seção do motor das vigas (cm) e o fator de escala (largura tributária / intereixo, na nervura)."""
    d = dict(s.dimensoes)
    if s.forma == "Retangular":
        return fx.Secao(d["b"] * 100, d["h"] * 100, d["b"] * 100, 0.0), 1.0
    if s.forma in ("T", secao_peca.FORMA):                 # PRE.6d: a alma da peça e a mesa de cima
        abas = d["b_esq"] + d["b_dir"]
        hf = (d["b_esq"] * d["hf_esq"] + d["b_dir"] * d["hf_dir"]) / abas if abas > 0 else 0.0   # média ponderada
        medidas = d["bw"] * 100, d["h"] * 100, (d["bw"] + abas) * 100, hf * 100
        if s.forma == "T" and "hf_inf" in d:               # D-3151: o estádio I e a fissuração com a mesa de baixo; o II sem ela
            zc = secoes.viga_com_mesas(d["bw"], d["h"], d["b_esq"], d["hf_esq"], d["b_dir"], d["hf_dir"], d["b_esq_inf"], d["b_dir_inf"],
                                       d["hf_inf"]).zc
            return SecaoDaPeca(*medidas, s.area * 1.0e4, s.iy / (d["h"] - zc) * 1.0e6, s.iy / zc * 1.0e6, 1.2), 1.0
        if s.forma == "T":
            return fx.Secao(*medidas), 1.0
        retangular = abas <= 0.0 and max(d["b_fundo"], d["b_topo"]) <= d["bw"] + 1e-6
        return SecaoDaPeca(*medidas, s.area * 1.0e4, d["w_inf"] * 1.0e6, d["w_sup"] * 1.0e6, 1.5 if retangular else 1.2, d["fct_topo"]), 1.0
    if s.forma == "T_nervura":
        bw = (d["bw_inferior"] + d["bw_superior"]) / 2
        return fx.Secao(bw * 100, d["h"] * 100, d["intereixo"] * 100, d["capa"] * 100), d["largura"] / d["intereixo"]
    if s.forma == "T_justaposta":                          # VI.11e5 (D-2632): a T da própria vigota, já na largura dela
        return fx.Secao(d["bw"] * 100, d["h"] * 100, d["mesa"] * 100, d["capa"] * 100), 1.0
    return None


def _mr(sec: fx.Secao, positivo: bool, fct_mpa: float) -> float:
    if isinstance(sec, SecaoDaPeca):
        return sec.alfa * fct_mpa / 10.0 * (sec.w_inf if positivo else sec.w_sup * sec.fct_topo)
    return els.momento_fissuracao(sec, positivo, fct_mpa)


def fator_branson(sec_cm: fx.Secao, escala: float, my: float, z_para_cima: bool, fck: float, norma: str,
                  ecs_kn_m2: float, armadura: ArmaduraBarra | None, taxa: float, dist: float,
                  cache: dict | None = None, cache_mr: dict | None = None) -> tuple[float, str]:
    """EIeq/EIc da barra (17.3.2.1.1) para o momento My (kN·m, eixos locais) e o aviso, se houver. A seção é a do
    intereixo na nervura: o momento e a armadura da barra (largura tributária) são divididos por `escala`.

    L.6m (desempenho): o estádio II não depende do momento (só da seção, da armadura e de αe), e a bisseção dele era
    ~1/5 do tempo da grelha não linear. Com `cache` (um dicionário que vive enquanto as seções vivem), a inércia III
    de cada (seção, sentido, αe, armaduras) sai uma vez só; o valor é o mesmo, bit a bit."""
    ma = abs(my) / escala * 100.0                                   # kN·cm
    positivo = (my < 0.0) == z_para_cima                             # traciona embaixo
    if cache_mr is None:
        mr = _mr(sec_cm, positivo, m6118.resistencia_tracao_media(fck, norma))
    else:
        # RR.35: Mr também só depende da seção, do sentido e do concreto: uma vez por (seção, sentido, fck, norma),
        # com `cache_mr` vivendo enquanto as seções vivem (como o `cache`)
        chave_mr = (id(sec_cm), positivo, fck, norma)
        mr = cache_mr.get(chave_mr)
        if mr is None:
            mr = cache_mr[chave_mr] = _mr(sec_cm, positivo, m6118.resistencia_tracao_media(fck, norma))
    if ma <= mr:
        return 1.0, ""
    ecs = ecs_kn_m2 / 1.0e4                                          # kN/m² → kN/cm²
    ae = m6118.ES_ACO_PASSIVO / 10.0 / ecs                           # MPa → kN/cm²
    aviso = ""
    if armadura is None:
        a_t, a_c, c_t, c_c = taxa * sec_cm.area, 0.0, dist * 100.0, 0.0
    else:
        a_inf, a_sup = armadura.as_inf / escala * 1.0e4, armadura.as_sup / escala * 1.0e4
        c_inf, c_sup = armadura.c_inf * 100.0, armadura.c_sup * 100.0
        a_t, a_c, c_t, c_c = (a_inf, a_sup, c_inf, c_sup) if positivo else (a_sup, a_inf, c_sup, c_inf)
        if a_t <= 0.0:
            aviso = "S4C-SEM-ARMADURA-TRACIONADA"
    args = (positivo, ae, a_t, sec_cm.h - c_t, a_c, c_c)
    if cache is None:
        i2 = els.estadio2(sec_cm, *args).i
    else:
        chave = (id(sec_cm),) + args
        i2 = cache.get(chave)
        if i2 is None:
            i2 = cache[chave] = els.estadio2(sec_cm, *args).i
    return els.rigidez_equivalente(ecs, sec_cm.inercia, i2, mr, ma) / (ecs * sec_cm.inercia), aviso


def _caso_da_combinacao(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, hash_: bool = True,
                        protensao: bool = True) -> ct.AnalysisSnapshot:
    """O snapshot com um caso só, a combinação `c` (cargas ponderadas). LP.4c: com `protensao`, também as cargas nodais
    (forças de alívio) e os engastamentos (hiperestático) dos casos da combinação; antes ficavam de fora e a flecha da
    laje protendida saía sem o cabo. A modal passa False (massa só das cargas)."""
    fatores = dict(c.parcelas)
    if any(k.articulado for k in snap.casos if k.id in fatores):
        # PRE.6a (D-2836): numa resolução só, a combinação com o peso próprio fica toda com as pontas articuladas: mais
        # positivo e mais flecha que somar os casos (hipótese conservadora; exata com o engaste 0 do padrão). A viga que se
        # solidariza com o pilar vai até o eixo dele também no peso próprio: o vão maior dos dois (D-2975)
        snap = articulacao.no_caso_articulado(snap, ate_o_pilar=True)
    conjuntos = {k.conjunto_id for k in snap.casos if k.id in fatores}
    if len(conjuntos) != 1:
        raise ValueError(f"{c.nome}: casos sem conjunto único de rigidez")
    cargas = tuple(replace(x, id=f"{x.id}@{c.nome}", caso=c.nome, q=tuple(fatores[x.caso] * v for v in x.q))
                   for x in snap.cargas if x.caso in fatores)
    conc = tuple(replace(x, id=f"{x.id}@{c.nome}", caso=c.nome, forca=tuple(fatores[x.caso] * v for v in x.forca),
                         momento=tuple(fatores[x.caso] * v for v in x.momento))
                 for x in snap.cargas_concentradas if x.caso in fatores)
    caso = ct.CasoAnalise(c.nome, conjuntos.pop(), f"S.4c: {cm.explicar(c)}")
    extra = {}
    if protensao:
        extra["cargas_nodais"] = tuple(replace(x, id=f"{x.id}@{c.nome}", caso=c.nome,
                                               forca=tuple(fatores[x.caso] * v for v in x.forca),
                                               momento=tuple(fatores[x.caso] * v for v in x.momento))
                                       for x in snap.cargas_nodais if x.caso in fatores)
        extra["engastamentos"] = tuple(replace(x, id=f"{x.id}@{c.nome}", caso=c.nome,
                                               momento=tuple(fatores[x.caso] * v for v in x.momento),
                                               momento_j=None if x.momento_j is None else
                                               tuple(fatores[x.caso] * v for v in x.momento_j))
                                       for x in snap.engastamentos if x.caso in fatores)
        extra["deformacoes_impostas"] = tuple(          # TR.1
            replace(x, id=f"{x.id}@{c.nome}", caso=c.nome, eps=fatores[x.caso] * x.eps,
                    curvatura=tuple(fatores[x.caso] * v for v in x.curvatura))
            for x in snap.deformacoes_impostas if x.caso in fatores)
    s = replace(snap, casos=(caso,), cargas=cargas, cargas_concentradas=conc, **extra)
    return ct.com_hash(s) if hash_ else replace(s, hash="")


_N_CAMPOS: dict = {}


def _copia_simples(cls) -> bool:
    """A classe sem cópia, estado ou slots próprios: `copy.copy` é o objeto novo com o mesmo __dict__."""
    return not any(hasattr(cls, a) for a in ("__copy__", "__setstate__", "__slots__")) \
        and cls.__reduce_ex__ is object.__reduce_ex__ and cls.__reduce__ is object.__reduce__


def _barra_com_fator(b, base: dict, conjunto: str, fator: float):
    mods = tuple((k, (v[0], base[b.id] * fator, v[2], v[3]) if k == conjunto else v) for k, v in b.modificadores)
    # RR.35: a cópia rasa com os modificadores trocados é o `replace` (a barra não tem __post_init__), sem o custo de
    # montar o dataclass campo a campo a cada iteração
    n = _N_CAMPOS.get(type(b))
    if n is None:
        n = _N_CAMPOS[type(b)] = len(dataclasses.fields(b)) if _copia_simples(type(b)) else -1
    if len(b.__dict__) != n:                                # algo guardado na barra além dos campos: o `replace`
        return replace(b, modificadores=mods)
    # RR.38: a cópia rasa como a de `copy.copy` (objeto novo da classe com o mesmo __dict__), sem o __reduce_ex__
    nova = object.__new__(type(b))
    nova.__dict__.update(b.__dict__)
    object.__setattr__(nova, "modificadores", mods)
    return nova


def _com_fatores(snap, base: dict, conjunto: str, fatores: dict[str, float], hash_: bool = True) -> ct.AnalysisSnapshot:
    barras = [_barra_com_fator(b, base, conjunto, fatores[b.id]) if b.id in fatores else b for b in snap.barras]
    # a iteração não precisa do hash (o texto canônico da grelha inteira custava ~1/4 do tempo da flecha, desempenho
    # do processamento global, 22/11/2026): só o snapshot final, que volta no resultado, leva o hash
    return ct.com_hash(replace(snap, barras=tuple(barras))) if hash_ else replace(snap, barras=tuple(barras), hash="")


def _termos_my(x: float, unif, pont, lado: str) -> tuple:
    """FL.1: as parcelas das cargas no My do ponto x de `cm._no_ponto` [(d, f_z, m_y)], na mesma ordem e com as mesmas
    contas (a carga uniforme como a resultante no meio do trecho carregado até x; a concentrada antes de x, ou em x pela
    direita). Não mudam entre as iterações da grelha não linear (só os esforços da ponta mudam)."""
    termos = []
    for a, b, q in unif:
        fim = min(b, x)
        if fim > a:
            comp = fim - a
            termos.append((a + comp / 2 - x, q[2] * comp, 0.0))
    for p, f, m in pont:
        if p < x - cm.TOL_X or (lado == "dir" and p <= x + cm.TOL_X):
            termos.append((p - x, f[2], m[1]))
    return tuple(termos)


def _my_no_ponto(my_i: float, fz_i: float, x: float, termos) -> float:
    """FL.1: `cm._no_ponto(F, M, x, …)[4]` (o My no ponto x) com as parcelas de `_termos_my`: as mesmas operações na
    mesma ordem, o mesmo número bit a bit, sem as outras cinco componentes."""
    my = my_i + x * fz_i
    for d, fz, m in termos:
        my = my - d * fz + m
    return -my


class _Calculo:
    """O fator de Branson de cada barra a partir de uma resolução (o corpo da iteração, comum à secante do `resolver` e
    ao incremental da NL.2). O comprimento, os eixos e as cargas locais de cada barra não mudam entre as iterações (só
    a inércia muda): saem da primeira e as estações usam as mesmas contas de `cm.esforcos_na_estacao` (ES.5)."""

    def __init__(self, s0, alvo, materiais, armaduras, taxa, taxa_laje, dist, norma):
        self.alvo, self.materiais, self.armaduras = alvo, materiais, armaduras
        self.taxa, self.taxa_laje, self.dist, self.norma = taxa, taxa_laje, dist, norma
        self.cargas_da_barra: dict = {}
        self.sem_tracao: set[str] = set()
        self.ma: dict[str, float] = {}           # barra → My (kN·m) que deu o fator, da última chamada
        self.estadio2: dict = {}                 # L.6m: inércia III por seção e armadura (`fator_branson`)
        self.fissuracao: dict = {}               # RR.35: Mr por seção e sentido (`fator_branson`)
        self._ids: list[str] = []                # RR.37: as barras fissuráveis, na ordem do snapshot
        self._fixo: dict | None = None           # RR.37: o que não muda entre as iterações (`_preparar_vetores`)

    def novos(self, sk, res) -> dict[str, float]:
        """RR.37 (16/12/2026, flechas do processamento global): as contas de antes (`_my_no_ponto` nos três pontos, o
        maior em módulo, `fator_branson`) em vetores sobre as barras, nas mesmas operações e na mesma ordem (os
        mesmos números, bit a bit): o My dos pontos com as parcelas somadas uma a uma, o Mr de cada barra lido uma vez
        e `fator_branson` chamada só nas barras fissuradas (Ma > Mr); as outras ficam com 1,0, como antes."""
        if self._fixo is None:
            self._preparar_vetores(sk, res)
        ids, fixo = self._ids, self._fixo
        if hasattr(res, "ponta_i"):
            fz_i, my_i = res.ponta_i(ids)
        else:
            f = res.esforcos
            fz_i = np.array([f[b][2] for b in ids], dtype=float)
            my_i = np.array([f[b][4] for b in ids], dtype=float)
        # `_my_no_ponto`: my = my_i + x·fz_i; depois, parcela a parcela, my = my − d·fz + m; o ponto dá −my
        my = my_i[fixo["barra"]] + fixo["x"] * fz_i[fixo["barra"]]
        for linhas, d, fz, m in fixo["parcelas"]:
            my[linhas] = my[linhas] - d * fz + m
        my = -my
        m0, m1, m2 = my[0::3], my[1::3], my[2::3]
        ma = m0.copy()                                   # `max(mys, key=abs)`: o primeiro de maior módulo
        troca = np.abs(m1) > np.abs(ma)
        ma[troca] = m1[troca]
        troca = np.abs(m2) > np.abs(ma)
        ma[troca] = m2[troca]
        self.ma.update(zip(ids, ma.tolist()))
        # `fator_branson`: Ma em kN·cm, positivo = traciona embaixo; Ma ≤ Mr dá 1,0 sem aviso
        ma_cm = np.abs(ma) / fixo["escala"] * 100.0
        positivo = (ma < 0.0) == fixo["z_cima"]
        mr = np.where(positivo, fixo["mr_pos"], fixo["mr_neg"])
        fissuradas = np.flatnonzero(~(ma_cm <= mr)).tolist()
        fatores = [1.0] * len(ids)
        self.sem_tracao.clear()                                      # o aviso vale para a iteração final
        args = fixo["args"]
        for i in fissuradas:
            sec_cm, escala, z_cima, fck, ecs, arm, taxa = args[i]
            fatores[i], aviso = fator_branson(sec_cm, escala, ma[i], z_cima, fck, self.norma, ecs, arm, taxa, self.dist,
                                              self.estadio2, self.fissuracao)
            if aviso:
                self.sem_tracao.add(ids[i])
        return dict(zip(ids, fatores))

    def _preparar_vetores(self, sk, res) -> None:
        """O que não muda entre as iterações da etapa: as barras, a seção, o sentido do z, o concreto, o Mr nos dois
        sentidos (o mesmo de `fator_branson`, pelo mesmo `fissuracao`) e as parcelas de `_termos_my` dos três pontos."""
        ids, args, mr_pos, mr_neg, barra_ponto, xs = [], [], [], [], [], []
        parcelas: list[list] = []
        for b in sk.barras:
            if b.id not in self.alvo:
                continue
            sec_cm, escala = self.alvo[b.id]
            if b.id not in self.cargas_da_barra:
                L = cm._comprimento(sk, b)
                unif, pont = cm._cargas_locais(sk, b.id, res.caso, res.eixos[b.id], L)
                self.cargas_da_barra[b.id] = tuple((x, _termos_my(x, unif, pont, lado))
                                                   for x, lado in ((0.0, "esq"), (L / 2, "esq"), (L, "dir")))
            mat = self.materiais[b.material_id]
            z_cima = res.eixos[b.id][2][2] > 0.0
            fct = None
            mrs = []
            for positivo in (True, False):
                chave_mr = (id(sec_cm), positivo, mat.fck, self.norma)
                v = self.fissuracao.get(chave_mr)
                if v is None:
                    if fct is None:
                        fct = m6118.resistencia_tracao_media(mat.fck, self.norma)
                    v = self.fissuracao[chave_mr] = _mr(sec_cm, positivo, fct)
                mrs.append(v)
            i = len(ids)
            ids.append(b.id)
            mr_pos.append(mrs[0])
            mr_neg.append(mrs[1])
            args.append((sec_cm, escala, z_cima, mat.fck, res.modulos[b.material_id][0], self.armaduras.get(b.id),
                         self.taxa_laje if b.tipo == "grelha_laje" else self.taxa))
            for x, termos in self.cargas_da_barra[b.id]:
                linha = len(xs)
                barra_ponto.append(i)
                xs.append(x)
                for j, termo in enumerate(termos):
                    if j == len(parcelas):
                        parcelas.append([])
                    parcelas[j].append((linha,) + termo)
        self._ids = ids
        self._fixo = {
            "barra": np.array(barra_ponto, dtype=np.intp), "x": np.array(xs, dtype=float),
            "parcelas": [(np.array([p[0] for p in ps], dtype=np.intp), np.array([p[1] for p in ps], dtype=float),
                          np.array([p[2] for p in ps], dtype=float), np.array([p[3] for p in ps], dtype=float))
                         for ps in parcelas],
            "escala": np.array([a[1] for a in args], dtype=float), "z_cima": np.array([a[2] for a in args]),
            "mr_pos": np.array(mr_pos, dtype=float), "mr_neg": np.array(mr_neg, dtype=float), "args": args}

    def avisos_finais(self) -> list[str]:
        if not self.sem_tracao:
            return []
        return [_aviso_sem_tracao(self.sem_tracao)]


def _aviso_sem_tracao(barras) -> str:
    return (f"S4C-SEM-ARMADURA-TRACIONADA: {len(barras)} barra(s) fissurada(s) com a armadura informada "
            "nula na face tracionada")


@dataclass
class _Preparo:
    s0: ct.AnalysisSnapshot
    conjunto: str
    alvo: dict
    base: dict
    calc_args: tuple
    avisos: list


def _preparar(snap, c, projeto, edificio, armaduras, hash_: bool = True) -> _Preparo:
    """`hash_` (RR.38): False quando ninguém lê o hash de `s0` (o caminho incremental faz o do snapshot final)."""
    armaduras = armaduras or {}

    def crit(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    if c.finalidade == cb.ELU:
        raise ValueError(f"{c.nome}: a rigidez de Branson é de serviço; use uma combinação de ELS")
    taxa, dist = crit("grelha_nl_taxa_minima"), crit("grelha_nl_distancia_armadura")
    taxa_laje = crit("grelha_nl_taxa_minima_lajes")
    s0 = _caso_da_combinacao(snap, c, hash_=hash_)
    conjunto = s0.casos[0].conjunto_id
    secoes = {s.id: s for s in s0.secoes}
    materiais = {m.id: m for m in s0.materiais}
    avisos: list[str] = []
    alvo, base = {}, {}
    for b in s0.barras:
        if b.tipo not in TIPOS:
            continue
        geo = _secao_fx(secoes[b.secao_id])
        if geo is None:
            avisos.append(f"S4C-SECAO: barra {b.id} de seção {secoes[b.secao_id].forma} fica com a rigidez integral")
            continue
        alvo[b.id] = geo
        base[b.id] = dict(b.modificadores)[conjunto][1]
    sem_armadura = [bid for bid in alvo if bid not in armaduras]
    if sem_armadura:
        avisos.append(f"S4C-ARMADURA-MINIMA: {len(sem_armadura)} barra(s) sem armadura informada, com a taxa mínima "
                      f"{taxa:g} (vigas) e {taxa_laje:g} (lajes) na face tracionada, sem As′ (hipótese conservadora, D-189)")
    calc_args = (alvo, materiais, armaduras, taxa, taxa_laje, dist, edificio.norma)
    return _Preparo(s0, conjunto, alvo, base, calc_args, avisos)


def resolver(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
             armaduras: dict[str, ArmaduraBarra] | None = None) -> ResultadoNaoLinear:
    """Grelha da combinação de serviço `c` com a rigidez de Branson por barra (ver o cabeçalho)."""
    pr = _preparar(snap, c, projeto, edificio, armaduras or {})
    s0, conjunto, alvo, base, avisos = pr.s0, pr.conjunto, pr.alvo, pr.base, pr.avisos
    fatores = {bid: 1.0 for bid in alvo}
    anterior, irreversivel = None, False
    calc = _Calculo(s0, *pr.calc_args)
    for it in range(1, MAX_ITERACOES + 1):
        sk = _com_fatores(s0, base, conjunto, fatores, hash_=False)
        res = ss.resolver_snapshot(sk, c.nome)
        novos = calc.novos(sk, res)
        # ciclo de período 2 (D-404): a redistribuição na grelha faz barras alternarem entre fissurada e íntegra a cada
        # iteração (viga contínua apoiada em viga) e a secante não converge. Detectado o ciclo, a fissuração passa a ser
        # irreversível (hipótese conservadora): o fator de cada barra só diminui daí em diante
        if not irreversivel and anterior is not None and max(
                (abs(novos[k] - anterior[k]) for k in novos), default=1.0) < TOL_FATOR:
            irreversivel = True
            avisos.append("S4C-CICLO: a rigidez alternava entre fissurada e íntegra; adotada a fissuração irreversível "
                          "(hipótese conservadora, D-404)")
        if irreversivel:
            novos = {k: min(v, fatores[k]) for k, v in novos.items()}
        anterior = fatores
        mudanca = max((abs(novos[k] - fatores[k]) for k in novos), default=0.0)
        fatores = novos
        if mudanca < TOL_FATOR:
            sk = _com_fatores(s0, base, conjunto, fatores)
            avisos += calc.avisos_finais()
            return ResultadoNaoLinear(c, sk, ss.resolver_snapshot(sk, c.nome), fatores, it, tuple(avisos))
    raise RuntimeError(f"S4C-CONVERGENCIA: {c.nome} sem convergência em {MAX_ITERACOES} iterações")



def com_fluencia(snap: ct.AnalysisSnapshot, fluencia: float | Mapping[str, float]) -> ct.AnalysisSnapshot:
    """A grelha com o módulo efetivo Ec,ef = Ecs/(1 + φ) (D-823): φ único (float, todos os materiais) ou um φ por barra
    (dicionário barra ou vínculo → φ, L.6l, D-828). No dicionário, cada par (material, φ) vira um material novo de id
    «<material>|φ=<φ>», e a barra (com as molas das pontas) ou a mola do vínculo passa a ele; o resto não muda."""
    if not isinstance(fluencia, Mapping):
        if fluencia < 0.0:
            raise ValueError("o coeficiente de fluência não pode ser negativo")
        if fluencia == 0.0:
            return snap
        return replace(snap, materiais=tuple(replace(m, fator_e=m.fator_e / (1.0 + fluencia)) for m in snap.materiais))
    if any(v < 0.0 for v in fluencia.values()):
        raise ValueError("o coeficiente de fluência não pode ser negativo")
    mats = {m.id: m for m in snap.materiais}
    novos: dict[str, ct.MaterialAnalitico] = {}

    def efetivo(mid: str, phi: float) -> str:
        if not mid or phi <= 0.0 or mid not in mats:
            return mid
        ident = f"{mid}|φ={phi:.6g}"
        if ident not in novos:
            m = mats[mid]
            novos[ident] = replace(m, id=ident, fator_e=m.fator_e / (1.0 + phi))
        return ident

    barras = []
    for b in snap.barras:
        phi = float(fluencia.get(b.id, 0.0))
        if phi <= 0.0:
            barras.append(b)
            continue
        molas = {k: (replace(mo, material_id=efetivo(mo.material_id, phi)) if mo is not None else None)
                 for k, mo in (("mola_i", b.mola_i), ("mola_j", b.mola_j))}
        barras.append(replace(b, material_id=efetivo(b.material_id, phi), **molas))
    vinculos = []
    for v in snap.vinculos:           # a mola do vínculo (o pilar sob a grelha) pelo id do vínculo no dicionário
        phi = float(fluencia.get(v.id, 0.0))
        if phi > 0.0 and v.mola_regra is not None:
            v = replace(v, mola_regra=replace(v.mola_regra, material_id=efetivo(v.mola_regra.material_id, phi)))
        vinculos.append(v)
    if not novos:
        return snap
    return replace(snap, barras=tuple(barras), vinculos=tuple(vinculos),
                   materiais=snap.materiais + tuple(novos.values()))


ETAPAS_PADRAO = 10
RELAXACAO_PADRAO = 0.5
OMEGA_MIN = 0.05


def resolver_incremental(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
                         armaduras: dict[str, ArmaduraBarra] | None = None, etapas: int = ETAPAS_PADRAO,
                         relaxacao: float = RELAXACAO_PADRAO,
                         fluencia: float | Mapping[str, float] = 0.0) -> ResultadoNaoLinear:
    """NL.2 (frente «Flechas por grelha não linear», 28/11/2026; continuação da D-404, D-821): a grelha não linear por
    incrementos de carga, como a grelha não linear do TQS (a fissura acumula com a carga).

    - A combinação `c` entra em `etapas` frações iguais (λ = k/n). Em cada etapa, a rigidez de Branson de cada barra
      (a mesma `fator_branson` da secante, 17.3.2.1.1) é iterada até ficar coerente com os esforços da etapa.
    - Fissuração irreversível entre as etapas: o fator de uma barra nunca passa do que ela tinha no fim da etapa anterior
      (a fissura aberta numa carga menor não fecha quando a redistribuição alivia a barra), sem depender de ciclo.
    - Dentro da etapa, a iteração é a secante com relaxação: f ← f + ω·r, r = f_novo − f, com ω inicial `relaxacao`
      e ajustado a cada iteração pela aceleração de Aitken na forma de Irons e Tuck (1969; Küttler e Wall, «Fixed-point
      fluid–structure interaction solvers with dynamic relaxation», Comput. Mech. 43, 2008, eq. 44):
      ω ← −ω·(r_ant·Δr)/|Δr|², Δr = r − r_ant, limitado a [0,05; 1]. A relaxação amortece o vaivém de período 2 entre
      faixas vizinhas (D-404): o ponto de convergência é o mesmo da secante (fator coerente com o momento), só o
      caminho muda.
    - Converge quando o maior |f_novo − f| fica abaixo de `TOL_FATOR`.
    Sem fissuração (todas as barras com Ma ≤ Mr), o resultado é o linear, em qualquer número de etapas.

    L.6e (NL.5, D-823): `fluencia` = φ(t∞, t0) > 0 resolve a grelha no longo prazo pelo módulo efetivo
    Ec,ef = Ecs/(1 + φ) (método do módulo efetivo; Ghali, Favre e Elbadry, «Concrete Structures: Stresses and
    Deformations», 3ª ed., 2002, cap. 2; NBR 6118:2023, 8.2.11 e Anexo A para φ): o E (e o G) de todos os materiais
    da grelha cai a 1/(1 + φ), o estádio II usa αe = Es/Ec,ef (o aço não flui) e o Mr continua com fct,m (a fissuração
    não muda com a fluência). Os deslocamentos já são os totais (imediato + diferido) da combinação.

    L.6l (D-828): `fluencia` também pode ser um dicionário barra ou vínculo → φ, um φ por elemento (o 2Ac/u de cada
    peça, 8.2.11): cada barra (e a mola das pontas dela) e cada mola de vínculo passa a um material próprio com o E
    dividido por (1 + φ); o que fica fora do dicionário fica com o E do curto prazo."""
    if etapas < 1:
        raise ValueError("o carregamento incremental precisa de ao menos uma etapa")
    caminho = [(k / etapas, replace(c, parcelas=tuple((caso, f * k / etapas) for caso, f in c.parcelas)))
               for k in range(1, etapas + 1)]
    return _resolver_caminho(snap, c, projeto, edificio, armaduras, caminho, relaxacao, fluencia)[0]


def _resolver_caminho(snap, c, projeto, edificio, armaduras, caminho: list, relaxacao: float,
                      fluencia: float | Mapping[str, float] = 0.0, marcas: frozenset = frozenset()):
    """O corpo do incremental: o carregamento segue `caminho` [(fração, combinação da etapa)], a última igual a `c`.
    Devolve (o resultado final, {índice da etapa marcada: ResultadoNaoLinear dessa etapa}). AT.2 (D-2241): as etapas
    marcadas são o fim de cada parcela de carga (peso próprio, demais permanentes), para a flecha diferida do TQS."""
    if not 0.0 < relaxacao <= 1.0:
        raise ValueError("a relaxação deve ficar entre 0 e 1")
    snap = com_fluencia(snap, fluencia)
    # RR.38: o hash do caso não entra em conta nenhuma (o texto canônico não leva o hash; o snapshot final faz o dele)
    pr = _preparar(snap, c, projeto, edificio, armaduras or {}, hash_=False)
    conjunto, alvo, base, avisos = pr.conjunto, pr.alvo, pr.base, pr.avisos
    fatores = {bid: 1.0 for bid in alvo}
    teto = dict(fatores)
    historia, total, calc, marcados = [], 0, None, {}
    etapas = len(caminho)
    guardadas = (nu.MontagemGuardada(), nu.MontagemGuardada())     # RR.34: a mesma estrutura em todas as etapas
    for k, (lam, ck) in enumerate(caminho, start=1):
        # L.6m: o caso de cada etapa não precisa do hash (só o snapshot final, que volta no resultado, o leva), e a
        # inércia III das barras é a mesma em todas as etapas
        s0 = pr.s0 if k == etapas else _caso_da_combinacao(snap, ck, hash_=False)
        e2, mr = (calc.estadio2, calc.fissuracao) if calc is not None else ({}, {})
        calc = _Calculo(s0, *pr.calc_args)
        calc.estadio2, calc.fissuracao = e2, mr
        omega, r_ant = relaxacao, None
        # FL.1: o problema da etapa montado uma vez; a cada iteração só as barras com o fator mudado se refazem (o
        # resultado é o do `resolver_snapshot` do snapshot com os fatores, bit a bit). `novos` só lê das barras o id,
        # o material, o tipo e as cargas, iguais em `s0`
        rc = ss.ResolucaoComTrocas(s0, c.nome, guardadas=guardadas)
        trocadas, usados = {}, {}
        for it in range(1, MAX_ITERACOES + 1):
            por_id = None
            for bid, f in fatores.items():
                if usados.get(bid) != f:
                    if por_id is None:
                        por_id = {b.id: b for b in s0.barras}
                    trocadas[bid] = _barra_com_fator(por_id[bid], base, conjunto, f)
                    usados[bid] = f
            # RR.33: a iteração só lê os esforços das barras; o resultado inteiro sai só na que fecha a etapa
            res = rc.resolver(trocadas, parcial=True)
            novos = {b: min(v, teto[b]) for b, v in calc.novos(s0, res).items()}
            r = {b: novos[b] - fatores[b] for b in novos}
            if max((abs(v) for v in r.values()), default=0.0) < TOL_FATOR:
                res = res.completo()
                break
            if r_ant is not None:                                    # Aitken (Irons e Tuck), ver a docstring
                dr = {b: r[b] - r_ant[b] for b in r}
                den = sum(v * v for v in dr.values())
                if den > 0.0:
                    omega = min(max(-omega * sum(r_ant[b] * dr[b] for b in r) / den, OMEGA_MIN), 1.0)
            r_ant = r
            fatores = {b: fatores[b] + omega * r.get(b, 0.0) for b in fatores}
        else:
            raise RuntimeError(f"S4C-CONVERGENCIA: {c.nome}, etapa {k}/{etapas}, sem convergência em "
                               f"{MAX_ITERACOES} iterações")
        total += it
        teto = dict(fatores)
        no, w = max(((n, -d[2]) for n, d in res.deslocamentos.items()), key=lambda t: t[1], default=("", 0.0))
        historia.append(EtapaCarga(lam, it, float(w), no, {n: float(-d[2]) for n, d in res.deslocamentos.items()}))
        if k in marcas and k != etapas:
            # a etapa com a rigidez do fim dela (a parada não mexe nos fatores): snapshot e resultado coerentes
            sk = _com_fatores(s0, base, conjunto, fatores, hash_=False)
            marcados[k] = ResultadoNaoLinear(ck, sk, res, dict(fatores), total, tuple(avisos), tuple(historia))
    sk = _com_fatores(pr.s0, base, conjunto, fatores)
    avisos += calc.avisos_finais()
    # L.6m: a última etapa (λ = 1, o mesmo caso `pr.s0`) parou com `res` resolvido com estes mesmos fatores (a parada não
    # mexe neles): o resultado final é esse, só com o hash do snapshot final (o solver não usa o hash nas contas)
    final = ResultadoNaoLinear(c, sk, replace(res, hash_snapshot=sk.hash), fatores, total, tuple(avisos),
                               tuple(historia))
    if etapas in marcas:
        marcados[etapas] = final
    return final, marcados


def grupos_da_flecha(c: cm.CombinacaoAnalise, tipos: Mapping[str, str]) -> tuple[tuple[str, ...], ...]:
    """AT.2 (D-2241): as parcelas de carga da grelha não linear do TQS (GRELHANL, «Parcelas de cargas»): a permanente
    imediata (o peso próprio, caso «PP», e as forças de alívio da protensão, que agem na desforma), as demais
    permanentes e as variáveis (o resto). Grupo vazio sai da lista."""
    from estructo.lajes import hiperestatico as hp
    imediata = tuple(k for k, _f in c.parcelas if k == "PP" or k == hp.CASO_ALIVIO)
    permanentes = tuple(k for k, _f in c.parcelas if k not in imediata and tipos.get(k) in (cb.PERMANENTE, cb.MISTO))
    resto = tuple(k for k, _f in c.parcelas if k not in imediata and k not in permanentes)
    return imediata, permanentes, resto


def resolver_por_parcelas(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
                          armaduras: dict[str, ArmaduraBarra] | None, grupos, etapas: int = ETAPAS_PADRAO,
                          relaxacao: float = RELAXACAO_PADRAO) -> tuple[ResultadoNaoLinear | None, ...]:
    """AT.2 (D-2241): a grelha não linear com as parcelas aplicadas EM ORDEM, como a do TQS (GRELHANL: peso próprio,
    depois as demais permanentes, depois as variáveis; docs.tqs.com.br, «Grelha Não-linear»): cada grupo de `grupos`
    (casos de `c`) entra inteiro, em max(1, round(etapas/n)) etapas iguais, sobre os anteriores; a fissura acumula
    (a mesma regra do incremental). Devolve, para cada grupo, o resultado ACUMULADO no fim dele (None no grupo vazio);
    o último é a combinação `c` inteira."""
    fatores = dict(c.parcelas)
    cheios = [g for g in grupos if g]
    if not cheios:
        raise ValueError(f"{c.nome}: sem parcelas de carga")
    n = max(1, round(etapas / len(cheios)))
    caminho, aplicado, marcas = [], {}, []
    for g in cheios:
        for k in range(1, n + 1):
            for caso in g:
                aplicado[caso] = fatores[caso] * k / n
            lam = len(caminho) + 1
            caminho.append((lam, replace(c, parcelas=tuple((caso, aplicado.get(caso, 0.0)) for caso, _f in c.parcelas))))
        marcas.append(len(caminho))
    total = len(caminho)
    caminho = [(k / total, ck) for k, (_l, ck) in enumerate(caminho, start=1)]
    _final, marcados = _resolver_caminho(snap, c, projeto, edificio, armaduras, caminho, relaxacao,
                                         marcas=frozenset(marcas))
    saida, i = [], 0
    for g in grupos:
        if g:
            saida.append(marcados[marcas[i]])
            i += 1
        else:
            saida.append(None)
    return tuple(saida)


def combinar_resultados(pares) -> ss.ResultadoSnapshot:
    """Σ coef·resultado campo a campo (deslocamentos, reações, esforços e GL locais) de resultados da mesma grelha
    [(coef, ResultadoSnapshot)]; o primeiro dá o resto (eixos, módulos, caso). AT.2: o longo prazo do TQS."""
    (c0, r0), *resto = pares

    def soma(campo):
        em_matriz = tb.combinar([(c0, getattr(r0, campo))] + [(c, getattr(r, campo)) for c, r in resto])     # PG.73
        if em_matriz is not None:
            return em_matriz
        saida = {k: tuple(c0 * x for x in v) for k, v in getattr(r0, campo).items()}
        for c, r in resto:
            outro = getattr(r, campo)
            for k, v in saida.items():
                if k in outro:
                    saida[k] = tuple(x + c * y for x, y in zip(v, outro[k]))
        return saida
    return replace(r0, deslocamentos=soma("deslocamentos"), reacoes=soma("reacoes"), esforcos=soma("esforcos"),
                   locais=soma("locais"))


# --- D-2605 (VI.11d3c14, 23/12/2026): a grelha não linear como a do TQS --------------------------------------------
# Lido no FOR<n>N.R<c> do TQS V26 (EST-OP-CARGAS-16B, Tipo 1, GRELHANL.DAT de fábrica: NINC 12, NINC1 5, NINC2 5, CEB90 1,
# NDIV2 0): a rigidez de 200 barras × incrementos fissurados sai igual à destas fórmulas a menos de 0,0005.


@dataclass(frozen=True)
class IncrementosTQS:
    """Critérios do GRELHANL: incrementos de carga (total, os da permanente imediata e os das demais permanentes) e o d′
    das vigas (DLVIGA) e das lajes (DLLAJE), em m."""
    total: int = 12
    imediata: int = 5
    permanentes: int = 5
    d_viga: float = 0.04
    d_laje: float = 0.025


def propriedades_tqs(sec: fx.Secao, positivo: bool, ae: float, as_t: float, as_c: float, dl: float,
                     fct_mpa: float) -> tuple[float, float, float]:
    """(I homogeneizada no estádio I, Mr, III) da seção (cm⁴, kN·cm, cm⁴), com As e As′ (cm²) a `dl` cm das faces:
    estádio I com a seção de concreto cheia mais (αe − 1)·As e (αe − 1)·As′; Mr = α·fct·I/yt dela (17.3.1), α = 1,5 na
    retangular e 1,2 na T, com a mesa em cima ou embaixo (KFTL e KFTVT; a T_nervura também); III com αe·As e
    (αe − 1)·As′."""
    ac, y0 = sec.area, sec.y_cg                                      # y a partir da face de cima
    yt_, yc_ = (sec.h - dl, dl) if positivo else (dl, sec.h - dl)
    at, ap = (ae - 1.0) * as_t, (ae - 1.0) * as_c
    area = ac + at + ap
    y = (ac * y0 + at * yt_ + ap * yc_) / area
    i1 = sec.inercia + ac * (y0 - y) ** 2 + at * (yt_ - y) ** 2 + ap * (yc_ - y) ** 2
    alfa = 1.2 if sec.hf > 0 and sec.bf > sec.bw else 1.5
    if isinstance(sec, SecaoDaPeca):
        alfa = sec.alfa * (1.0 if positivo else sec.fct_topo)
    mr = alfa * fct_mpa / 10.0 * i1 / (sec.h - y if positivo else y)
    i2 = els.estadio2(sec, positivo, ae, as_t, sec.h - dl, as_c * (ae - 1.0) / ae, dl).i if as_t > 0.0 else 0.0
    return i1, mr, i2


def rigidez_tqs(i1: float, mr: float, i2: float, ma: float) -> float:
    """A inércia da barra (17.3.2.1.1) com o expoente 4, o da fórmula de Branson na seção (o 3 é o da média do vão;
    Branson, «Instantaneous and time-dependent deflections of simple and continuous reinforced concrete beams», HPR 7,
    1965): cada barra curta da grelha é uma seção."""
    if ma <= mr or i2 >= i1:
        return i1
    r4 = (mr / ma) ** 4
    return r4 * i1 + (1.0 - r4) * i2


def _secao_da_rigidez(sec: fx.Secao, escala: float, analitica: ct.SecaoAnalitica) -> tuple[fx.Secao, float]:
    """D-2630: a seção que a grelha usou na rigidez. A viga ao lado da treliçada ou da unidirecional tem a T nas medidas (para
    a flexão no ELU) e a inércia só da alma bw × h: sem a mesa também em Mr, no estádio I e no II, como no .GRE do TQS."""
    alma = sec.bw * sec.h ** 3 / 12.0
    if sec.hf > 0.0 and abs(analitica.iy / escala * 1.0e8 - alma) < 1.0e-3 * alma:
        return fx.Secao(sec.bw, sec.h, sec.bw, 0.0), escala
    return sec, escala


INTEGRA, FISSURA = "Sem fissurar, como o TQS", "Fissurar com a armadura passiva"


def _lajes_protendidas_integras(projeto, edificio) -> frozenset[str]:
    """D-2630: as lajes atravessadas por uma RPU. O TQS não passa a armadura delas à grelha não linear (as barras saem sem As
    no FOR<n>N.GRE) e elas ficam com a inércia bruta em todos os incrementos, também acima do Mr."""
    if cr.valor_efetivo("grelha_nl_laje_protendida", projeto.criterios, edificio.norma, edificio=edificio.id).valor != INTEGRA:
        return frozenset()
    from estructo.lajes.pavplus import lajes_sob_a_rpu
    return frozenset(la.id for p in edificio.pavimentos for r in p.rpus for la in lajes_sob_a_rpu(p, r, p.lajes))


def resolver_incrementos_tqs(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
                             armaduras: dict[str, ArmaduraBarra] | None = None,
                             inc: IncrementosTQS | None = None,
                             hash_: bool = True) -> tuple[ResultadoNaoLinear | None, ...]:
    """D-2605: a grelha não linear do TQS. A combinação entra em `inc.total` incrementos IGUAIS da carga toda (não por caso);
    cada um é uma resolução linear com a rigidez de `rigidez_tqs` nos momentos acumulados até o anterior (o maior das
    duas pontas da barra), sem iterar, e os deslocamentos e esforços se somam. A barra sem armadura informada fica com
    a taxa mínima na face tracionada, só no estádio II.

    Devolve os acumulados no fim dos incrementos da permanente imediata, das demais permanentes e do último (None na
    parcela sem incrementos), como `resolver_por_parcelas`: o α de cada parcela multiplica os incrementos dela.
    `hash_` falso (PG.73): também o último sem o hash do snapshot, para quem só lê os deslocamentos (as flechas)."""
    inc = inc or incrementos_do_criterio(projeto, edificio)
    if inc.total < 1 or inc.imediata < 0 or inc.permanentes < 0 or inc.imediata + inc.permanentes > inc.total:
        raise ValueError(f"incrementos da grelha não linear: {inc.imediata} (grelha_nl_incrementos_imediata) + {inc.permanentes} "
                         f"(grelha_nl_incrementos_permanentes) passam do total, {inc.total} (grelha_nl_incrementos)")
    armaduras = armaduras or {}
    pr = _preparar(snap, replace(c, parcelas=tuple((k, f / inc.total) for k, f in c.parcelas)), projeto, edificio, armaduras,
                   hash_=False)
    taxa, taxa_laje = pr.calc_args[3], pr.calc_args[4]
    materiais = pr.calc_args[1]
    barras = {b.id: b for b in pr.s0.barras if b.id in pr.alvo}
    # D-2605/D-2630: as reduções da grelha elástica nas barras de laje (borda plastificada, capitel, treliçada: CRITGRE e
    # LAJEPLAN) não valem aqui: a grelha não linear do TQS recalcula a rigidez pela geometria e pelo aço
    base = {bid: 1.0 if barras[bid].tipo == "grelha_laje" else v for bid, v in pr.base.items()}
    secoes = {x.id: x for x in pr.s0.secoes}
    alvo = {bid: _secao_da_rigidez(sec, escala, secoes[barras[bid].secao_id]) for bid, (sec, escala) in pr.alvo.items()}
    rc = ss.ResolucaoComTrocas(pr.s0, c.nome, guardadas=(nu.MontagemGuardada(), nu.MontagemGuardada()))
    guardado: dict = {}
    sem_tracao: set[str] = set()
    protendidas = _lajes_protendidas_integras(projeto, edificio)
    integras = {bid for bid, b in barras.items() if b.tipo == "grelha_laje" and b.origem and b.origem[0].elemento_id in protendidas}
    acima_do_mr: set[str] = set()

    def fator(bid: str, my: float, res) -> float:
        sec, escala = alvo[bid]
        b, mat = barras[bid], materiais[barras[bid].material_id]
        positivo = (my < 0.0) == (res.eixos[bid][2][2] > 0.0)
        p = guardado.get((bid, positivo))
        if p is None:
            laje = b.tipo == "grelha_laje"
            dl = (inc.d_laje if laje else inc.d_viga) * 100.0
            ae = m6118.ES_ACO_PASSIVO / (res.modulos[b.material_id][0] / 1.0e3)
            fct = m6118.resistencia_tracao_media(mat.fck, edificio.norma)
            a = armaduras.get(bid)
            if bid in integras:
                i1 = i2 = sec.inercia
                mr = propriedades_tqs(sec, positivo, ae, 0.0, 0.0, dl, fct)[1]
            elif a is None:
                i1, mr, _i2 = propriedades_tqs(sec, positivo, ae, 0.0, 0.0, dl, fct)
                i2 = propriedades_tqs(sec, positivo, ae, (taxa_laje if laje else taxa) * sec.area, 0.0, dl, fct)[2]
            else:
                inf, sup = a.as_inf / escala * 1.0e4, a.as_sup / escala * 1.0e4
                i1, mr, i2 = propriedades_tqs(sec, positivo, ae, *((inf, sup) if positivo else (sup, inf)), dl, fct)
            p = guardado[(bid, positivo)] = (i1, mr, i2, secoes[b.secao_id].iy / escala * 1.0e8)
        ma = abs(my) / escala * 100.0
        if p[2] <= 0.0 and ma > p[1]:
            sem_tracao.add(bid)
        if bid in integras and ma > p[1]:
            acima_do_mr.add(bid)
        return rigidez_tqs(p[0], p[1], p[2], ma) / p[3]

    res = rc.resolver({}).completo()                                  # só os eixos e os módulos: a rigidez é a da bruta
    fatores = {bid: fator(bid, 0.0, res) for bid in pr.alvo}
    marcas = (inc.imediata, inc.imediata + inc.permanentes, inc.total)
    usados, trocadas, soma, historia, marcados = {}, {}, None, [], {}
    for k in range(1, inc.total + 1):
        mudou = [bid for bid, f in fatores.items() if usados.get(bid) != f]
        if mudou:
            for bid in mudou:
                trocadas[bid] = _barra_com_fator(barras[bid], base, pr.conjunto, fatores[bid])
                usados[bid] = fatores[bid]
            res = rc.resolver(trocadas).completo()
        soma = res if soma is None else combinar_resultados([(1.0, soma), (1.0, res)])
        desce = [float(-uz) for uz in tb.coluna(soma.deslocamentos, 2)]
        no, w = max(zip(soma.deslocamentos, desce), key=lambda t: t[1], default=("", 0.0))
        historia.append(EtapaCarga(k / inc.total, 1, float(w), no, dict(zip(soma.deslocamentos, desce))))
        if k in marcas:
            ck = replace(c, parcelas=tuple((caso, f * k / inc.total) for caso, f in c.parcelas))
            sk = _com_fatores(_caso_da_combinacao(snap, ck, hash_=False), base, pr.conjunto, fatores, hash_=hash_ and k == inc.total)
            avisos = pr.avisos + ([_aviso_sem_tracao(sem_tracao)] if sem_tracao else [])
            if acima_do_mr:
                avisos.append(f"S4C-PROTENDIDA-INTEGRA: {len(acima_do_mr)} barra(s) de laje protendida passam do momento de "
                              "fissuração e seguem com a inércia bruta, como no TQS (critério grelha_nl_laje_protendida, D-2630)")
            marcados[k] = ResultadoNaoLinear(c if k == inc.total else ck, sk, replace(soma, hash_snapshot=sk.hash),
                                             dict(fatores), k, tuple(avisos), tuple(historia))
        if k < inc.total:
            for bid, my_i, my_j in zip(fatores, *tb.colunas_de(soma.esforcos, list(fatores), (4, 10))):
                fatores[bid] = fator(bid, max(-my_i, my_j, key=abs), res)     # My interno nas pontas i e j
    # o último é sempre a combinação inteira, também quando não sobra incremento sem α (imediata + permanentes = total)
    return tuple(marcados[k] if k > a else None for a, k in zip((0,) + marcas[:2], marcas[:2])) + (marcados[inc.total],)


def incrementos_do_criterio(projeto, edificio) -> IncrementosTQS:
    def crit(chave):
        return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    return IncrementosTQS(*(int(round(crit(k))) for k in ("grelha_nl_incrementos", "grelha_nl_incrementos_imediata",
                                                         "grelha_nl_incrementos_permanentes")),
                          crit("grelha_nl_distancia_armadura"), crit("grelha_nl_distancia_armadura_lajes"))


def como_o_tqs(projeto, edificio) -> bool:
    return cr.valor_efetivo("grelha_nl_metodo", projeto.criterios, edificio.norma, edificio=edificio.id).valor == TQS


INCREMENTAL, SECANTE = "Incremental com relaxação", "Secante (D-404)"
TQS = "Incrementos como o TQS"


def resolver_pelo_criterio(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
                           armaduras: dict[str, ArmaduraBarra] | None = None) -> ResultadoNaoLinear:
    """L.6c: a grelha não linear pelo método da Central de critérios (`grelha_nl_metodo`, padrão a do TQS, D-2605; a
    incremental com relaxação da D-821 usa `grelha_nl_etapas`). É a entrada que as flechas e a vibração usam."""
    def crit(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    if crit("grelha_nl_metodo") == TQS:
        return resolver_incrementos_tqs(snap, c, projeto, edificio, armaduras)[-1]
    if crit("grelha_nl_metodo") == SECANTE:
        return resolver(snap, c, projeto, edificio, armaduras)
    return resolver_incremental(snap, c, projeto, edificio, armaduras, etapas=int(round(float(crit("grelha_nl_etapas")))))


__all__ = ["IncrementosTQS", "TQS", "como_o_tqs", "propriedades_tqs", "rigidez_tqs", "resolver_incrementos_tqs", "grupos_da_flecha", "resolver_por_parcelas", "combinar_resultados", "ArmaduraBarra", "resolver_pelo_criterio", "INCREMENTAL", "SECANTE", "ResultadoNaoLinear", "EtapaCarga", "resolver", "resolver_incremental", "fator_branson", "TOL_FATOR", "MAX_ITERACOES"]
