"""Faixas de laje maciça como no TQS (fatia 4 de lajes, 22/11/2026; escolha do Eng. Rodrigo). Sem Qt; kN·m/m, m.

A grelha põe uma linha de barras de laje em cada alinhamento da malha. Cada alinhamento é uma FAIXA de largura igual
à largura tributária das barras dele (o TQS faz o mesmo: docs.tqs.com.br, Grelha-TQS, «faixas de distribuição de
esforços»). O momento da faixa é o pico, por metro, entre as estações das barras dela e as combinações de ELU, com a
origem guardada (combinação, barra, estação, M da barra e b) para a memória de cálculo.

Agrupamento dos positivos (critérios %M1 e %M2 do TQS, docs.tqs.com.br id 3598, leitura da D-444):
- M̄ = o maior entre %M1 × Mmáx e a média das faixas ponderada pela largura (com `piso`, cada faixa entra na média com
  pelo menos o Md,mín, como o TQS; D-2464);
- Mlim = M̄ × (1 + %M2);
- zona do máximo: do primeiro ao último alinhamento com m > Mlim (os do meio entram junto), com Md = Mmáx;
- demais faixas: igualadas por M̄, como o TQS (padrão; Eng. Rodrigo, 22/11: igualar pelo maior das demais «não
  como regra geral, pois pode ficar muito oneroso»). O critério `lajes_faixas_demais` troca para o maior momento
  entre elas (≤ Mlim), o lado seguro.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NEGATIVO_LADO = "negativo, lado"       # D-2468: o lado do negativo de continuidade com armadura própria
DEMAIS_MEDIA, DEMAIS_MAIOR = "M̄ (como o TQS)", "maior das demais"


@dataclass(frozen=True)
class Faixa:
    """Um alinhamento da malha da laje. `direcao`: direção das barras ("x" ou "y"); `coord`: a outra coordenada (m)."""
    direcao: str
    coord: float
    largura: float               # m, largura tributária das barras do alinhamento
    m: float                     # kN·m/m, pico (positivo: tração embaixo; negativo: módulo)
    combinacao: str = ""
    barra_id: str = ""
    ponto: tuple = (0.0, 0.0)    # onde está o pico
    m_barra: float = 0.0         # kN·m da barra (m·b)
    comprimento: float = 0.0     # m, soma das barras do alinhamento na laje (D-2465; 0: não informado); nos negativos,
                                 # do eixo do apoio até onde há tração em cima (D-2468)
    torcao: float = 0.0          # kN·m, |Mxy| da grelha somado ao |M| da barra (Wood–Armer, D-2466); m = (|M| + |Mxy|)/b
    base: float = 0.0            # m, o b que divide o momento quando não é a `largura` (o da seção da barra, D-2467)
    m_barra_max: float = 0.0     # kN·m, nos negativos de face, o maior das barras do alinhamento (CT.9)
    m_linha: float = 0.0         # kN·m, nos positivos, o maior das barras do alinhamento (D-2644): onde a largura da linha muda, o
                                 # maior por metro pode estar num trecho estreito, com momento menor


@dataclass
class Agrupamento:
    """Resultado do agrupamento de uma direção de positivos (ou de um lado de negativos, sem agrupar)."""
    faixas: list                         # em ordem de coord
    pm1: float = 0.90
    pm2: float = 0.05
    m_max: float = 0.0
    media: float = 0.0
    m_barra_media: float = 0.0           # M̄
    m_lim: float = 0.0
    zona_max: list = field(default_factory=list)
    demais: list = field(default_factory=list)
    regra_demais: str = DEMAIS_MEDIA
    unica: bool = False                  # nenhuma faixa acima de Mlim: a laje inteira é uma faixa só (D-2463)
    piso: float = 0.0                    # kN·m/m, Md,mín que cada faixa tem na média (D-2464; 0: sem piso)
    media_na_zona_unica: bool = False    # D-2463 (`lajes_faixa_unica_media_tqs`): a faixa única com M̄, como o TQS
    divisoes: list = field(default_factory=list)   # D-2465: (t0, t1, M̄) de cada faixa entre bordas de furos e capitéis

    @property
    def md_zona_max(self) -> float:
        """Md da zona do máximo: Mmáx; com `media_na_zona_unica` e a laje numa faixa só, M̄ (D-2463)."""
        if self.media_na_zona_unica and self.unica:
            m = max((md for _t0, _t1, md in self.divisoes), default=self.m_barra_media)
            return min(m, self.m_max)
        return self.m_max

    def media_na_unica(self, trechos: tuple = ()) -> None:
        """D-2463 (VI.11e3c): como o TQS, com todas as faixas até Mlim a direção vira UMA faixa da laje inteira com
        Md = M̄ = maior(%M1·Mmáx; média ponderada) (faixas FAP do TQS nas lajes de canto da Cobertura da EST-OP-LAJES:
        uma faixa de 485 cm com Mk = %M1·Mmáx, sem o pico).

        D-2465: `trechos` são os (t0, t1) transversais dos furos e dos capitéis. O TQS corta a laje em faixas nas bordas
        deles e tira a média só dentro de cada uma; a armadura única da laje fica com o maior M̄ entre elas (senão a
        média da laje inteira deixa a faixa dos pilares da laje lisa abaixo do necessário). As linhas curtas da malha
        dividida, que só existem dentro do capitel, ficam fora da média (o momento positivo delas é nulo)."""
        self.media_na_zona_unica = True
        if not self.unica:
            return
        self.zona_max, self.demais = list(self.faixas), []
        grupos: list = []
        for f in self.faixas:
            chave = tuple(a - 1e-6 <= f.coord <= b + 1e-6 for a, b in trechos)
            if grupos and grupos[-1][0] == chave:
                grupos[-1][1].append(f)
            else:
                grupos.append((chave, [f]))
        self.divisoes = []
        if len(grupos) > 1:
            for _c, fs in grupos:
                maior = max(f.comprimento for f in fs)
                longas = [f for f in fs if f.comprimento >= 0.5 * maior or f.m >= max(v.m for v in fs) - 1e-12]
                g = agrupar(longas, self.pm1, self.pm2, self.regra_demais, self.piso)
                self.divisoes.append((fs[0].coord - fs[0].largura / 2, fs[-1].coord + fs[-1].largura / 2,
                                      g.m_barra_media if g.unica else g.m_max))

    @property
    def md_demais(self) -> float:
        """Md das demais faixas: M̄ (TQS) ou o maior entre elas, pela `regra_demais`; nunca acima do Mmáx."""
        if not self.demais:
            return 0.0
        if self.regra_demais == DEMAIS_MAIOR:
            return max(f.m for f in self.demais)
        return min(self.m_barra_media, self.m_max)

    @property
    def pico(self) -> Faixa | None:
        return max(self.faixas, key=lambda f: f.m, default=None)

    def faixa_zona(self) -> tuple[float, float]:
        """(início, fim) da zona do máximo na coordenada transversal, pelas bordas das faixas (m)."""
        if not self.zona_max:
            return (0.0, 0.0)
        a, b = self.zona_max[0], self.zona_max[-1]
        return (a.coord - a.largura / 2, b.coord + b.largura / 2)


def agrupar(faixas: list[Faixa], pm1: float = 0.90, pm2: float = 0.05,
            regra_demais: str = DEMAIS_MEDIA, piso: float = 0.0) -> Agrupamento:
    """Agrupamento dos positivos de uma direção (ver o cabeçalho; D-444). `piso`: Md,mín na média (D-2464)."""
    fs = sorted(faixas, key=lambda f: f.coord)
    g = Agrupamento(fs, pm1, pm2, regra_demais=regra_demais, piso=piso)
    if not fs:
        return g
    g.m_max = max(f.m for f in fs)
    soma_b = sum(f.largura for f in fs)
    g.media = sum(max(f.m, piso) * f.largura for f in fs) / soma_b if soma_b > 0 else 0.0
    g.m_barra_media = max(pm1 * g.m_max, g.media)
    g.m_lim = g.m_barra_media * (1 + pm2)
    acima = [i for i, f in enumerate(fs) if f.m > g.m_lim + 1e-12]
    g.unica = not acima
    if not acima:                      # todas dentro da faixa de tolerância: uma zona só, com o máximo
        acima = [i for i, f in enumerate(fs) if f.m >= g.m_max - 1e-12]
    i0, i1 = min(acima), max(acima)
    g.zona_max = fs[i0:i1 + 1]
    g.demais = fs[:i0] + fs[i1 + 1:]
    return g


@dataclass(frozen=True)
class FaixaDesenho:
    """Uma faixa de esforços para a planta e para a janela de propriedades, como no editor de lajes do TQS: o rótulo
    «M tf·m/m  A cm²/m  B100  d  ø c/s», o retângulo da faixa e, nos negativos, até onde o momento é negativo de cada
    lado da viga (cotas em cm)."""
    chave: str                  # "x"/"y" (positivos) ou o lado (negativos)
    zona: str                   # "máximo", "demais", "negativo" ou NEGATIVO_LADO
    retangulo: tuple            # (x0, y0, x1, y1)
    direcao: str                # direção das barras
    md: float                   # kN·m/m
    as_: float                  # cm²/m necessária (cálculo ou mínima)
    b: float                    # m, largura da região (transversal às barras)
    d: float                    # m
    alinhamentos: tuple = ()    # coordenadas transversais das faixas da região
    lajes: tuple = ()           # nomes: a laje; nos negativos de continuidade, (esquerda/baixo, direita/cima)
    h: float = 0.0              # m
    cobrimento: float = 0.0     # m
    as_calc: float = 0.0
    as_min: float = 0.0
    regra_min: str = ""
    bitola: float = 0.0         # mm adotada
    espacamento: float = 0.0    # m adotado
    combinacao: str = ""
    pico: object = None         # Faixa do pico
    cotas: tuple = ()           # ((a, b), cm) ao longo das barras: alcance do negativo de cada lado do eixo
    s_max: float = 0.20
    laje_id: str = ""           # a laje que guarda a faixa (a dona do negativo de continuidade)
    editada: bool = False       # veio de Laje.faixas_editadas
    armadura_fixa: bool = False  # bitola e espaçamento escolhidos na tabela de esforços resistentes («Usar»)

    @property
    def intervalos(self) -> tuple[tuple, tuple]:
        """((a0, a1) ao longo das barras, (t0, t1) transversal), m."""
        x0, y0, x1, y1 = self.retangulo
        return ((x0, x1), (y0, y1)) if self.direcao == "x" else ((y0, y1), (x0, x1))

    @property
    def as_efetiva(self) -> float:
        from estructo.lajes.dimensionamento import area_barra
        return area_barra(self.bitola) / self.espacamento if self.espacamento > 0 else 0.0

    @property
    def negativo(self) -> bool:
        return self.zona in ("negativo", NEGATIVO_LADO)

    @property
    def separada(self) -> bool:
        """A faixa fora da central, com armadura própria: a chave arma pelas faixas de esforços."""
        return self.zona in ("demais", NEGATIVO_LADO)


def rotulo(r: FaixaDesenho, conv=lambda m: m, unidade: str = "kN·m", casas: int = 2) -> str:
    """O texto do TQS: «0,35tf·m/m A1,50cm²/m B100 d7,7 ø6.3c/20» (momento negativo com sinal)."""
    def n(v, c=casas):
        return f"{v:.{c}f}".replace(".", ",")
    m = conv(r.md) * (-1 if r.negativo else 1)
    s_cm = r.espacamento * 100
    s_txt = f"{s_cm:g}".replace(".", ",") if abs(s_cm - round(s_cm)) > 1e-6 else f"{round(s_cm)}"
    return f"{n(m)}{unidade}/m A{n(r.as_)}cm²/m B100 d{n(r.d * 100, 1)} ø{r.bitola:g}c/{s_txt}"


def esforcos_resistentes(h: float, d: float, fck: float, fyk: float, bitolas, positivo: bool = True,
                         espacamentos=(0.20, 0.175, 0.15, 0.125, 0.10)) -> list[tuple]:
    """(bitola mm, s m, As cm²/m, MRd kN·m/m) de cada bitola × espaçamento, em ordem de As (a lista da janela de
    propriedades do TQS). MRd pelo motor de flexão de vigas (NBR 6118:2023 17.2) numa faixa de 1 m."""
    from estructo.lajes.dimensionamento import area_barra
    from estructo.vigas import flexao as fl
    saida = []
    for b in bitolas:
        for s in espacamentos:
            a = area_barra(b) / s
            r = fl.verificar_m(1.0, h, [(a, d)], fck, fyk, positivo=positivo)
            saida.append((float(b), s, a, float(r.mrd_knm)))
    return sorted(saida, key=lambda t: t[2])


@dataclass
class Homogeneizacao:
    """Se as demais faixas positivas de uma direção ganham armadura própria ou entram na faixa do máximo (uma faixa
    só na laje). Pedido do Eng. Rodrigo (22/11/2026): «as faixas sempre que possível devem ser homogeneizadas»."""
    separar: tuple = ()          # lados ("antes", "depois") das demais faixas que ficam com armadura própria
    md: float = 0.0              # Md das demais (M̄ ou o maior)
    as_calc: float = 0.0
    as_: float = 0.0             # necessária
    bitola: float = 0.0
    espacamento: float = 0.0
    economia: float = 0.0        # fração do aço da direção economizada separando
    motivo: str = ""


def homogeneizar(g: Agrupamento, cam, painel, par) -> Homogeneizacao:
    """Decide a separação das demais faixas: só separa o lado com largura ≥ `par.faixas_largura_minima`, armadura
    adotada diferente da do máximo e economia de aço ≥ `par.faixas_economia_minima` (aço por metro × largura, contra
    a direção inteira com a armadura do máximo). Senão, uma faixa só com o Md do máximo."""
    from estructo.lajes import dimensionamento as dm
    h = Homogeneizacao()
    if not g.demais:
        h.motivo = "todas as faixas na zona do máximo"
        return h
    h.md = g.md_demais
    h.as_calc = dm.as_flexao(h.md, painel.h, cam.d, par.fck_flexao, par.fyk_flexao)
    h.as_ = max(cam.as_min, h.as_calc)
    h.bitola, h.espacamento, _av = dm.escolher(h.as_, cam.s_max, painel.h * 1000 / 8, par, cam.face)
    if (h.bitola, h.espacamento) == (cam.bitola, cam.espacamento):
        h.motivo = f"as demais faixas dariam a mesma armadura (ø{cam.bitola:g} c/{round(cam.espacamento * 100)})"
        return h
    z0, z1 = g.faixa_zona()
    lados = {"antes": [f for f in g.demais if f.coord < z0], "depois": [f for f in g.demais if f.coord > z1]}
    largos = {k: sum(f.largura for f in fs) for k, fs in lados.items() if fs}
    total = sum(f.largura for f in g.faixas)
    as_z = cam.as_efetiva
    as_d = dm.area_barra(h.bitola) / h.espacamento
    candidatos = [k for k, b in largos.items() if b >= par.faixas_largura_minima - 1e-9]
    h.economia = sum(largos[k] for k in candidatos) * (as_z - as_d) / (total * as_z) if total and as_z else 0.0
    if not candidatos:
        h.motivo = (f"demais faixas mais estreitas que {par.faixas_largura_minima:g} m "
                    f"({' e '.join(f'{b:.2f} m' for b in largos.values())})").replace(".", ",")
    elif h.economia < par.faixas_economia_minima - 1e-12:
        h.motivo = (f"separar economizaria {h.economia * 100:.1f} % do aço da direção, menos que "
                    f"{par.faixas_economia_minima * 100:g} %").replace(".", ",")
    else:
        h.separar = tuple(candidatos)
        h.motivo = f"separadas: economia de {h.economia * 100:.1f} % do aço da direção".replace(".", ",")
    return h


def _sem_vao(limites: list, faces: tuple) -> list:
    """Os (t0, t1) das faixas positivas separadas de uma direção, na ordem dada, sem trecho da laje sem barra de baixo: as das
    pontas vão até a face da viga e as vizinhas se encontram no meio do que sobra entre elas. As linhas da malha sem tração
    embaixo não vêm no agrupamento e abriam esses vãos. Uma faixa só cobre a laje inteira e fica como está."""
    if len(limites) < 2:
        return limites
    ordem = sorted(range(len(limites)), key=lambda i: limites[i][0])
    novos = [list(q) for q in limites]
    novos[ordem[0]][0], novos[ordem[-1]][1] = min(faces[0], novos[ordem[0]][0]), max(faces[1], novos[ordem[-1]][1])
    for i, j in zip(ordem, ordem[1:]):
        if novos[j][0] > novos[i][1]:
            novos[i][1] = novos[j][0] = (novos[i][1] + novos[j][0]) / 2
    return [tuple(q) for q in novos]


def _ret(d: str, ao_longo: tuple, transversal: tuple) -> tuple:
    (a0, a1), (t0, t1) = ao_longo, transversal
    return (a0, t0, a1, t1) if d == "x" else (t0, a0, t1, a1)


def desenho_da_laje(lp, malha: float = 0.0, vizinhas: dict | None = None, emprestar: bool = True) -> list[FaixaDesenho]:
    """As faixas da laje (`_automaticas`), com as chaves editadas pelo usuário (`Laje.faixas_editadas`) no lugar.
    `emprestar`: traz o negativo de continuidade feito pela vizinha (falso na chamada que vai buscá-lo, senão duas
    lajes vizinhas sem o negativo no lado comum se chamam sem fim; recursão na cobertura do edifício-modelo, 29/11)."""
    import dataclasses
    if getattr(lp, "trelicada", None) is not None or getattr(lp, "passiva_rpus", None) is not None:
        return []                                       # treliçada (fatia 5) e protendida (VI.10e9): barras próprias
    regs = [dataclasses.replace(r, laje_id=r.laje_id or lp.laje_id) for r in _automaticas(lp, malha, vizinhas, emprestar)]
    edicoes = getattr(lp, "faixas_editadas", None) or []
    if not edicoes or lp.dimensionamento is None or getattr(lp, "partes", None):      # D-2914: a edição não vale na recortada
        return regs
    chaves = {e["chave"] for e in edicoes}
    saida = [r for r in regs if not (r.chave in chaves and r.laje_id == lp.laje_id)]
    for e in edicoes:
        r = _editada(lp, e, vizinhas, regs)
        if r is not None:
            saida.append(r)
    return saida


def _editada(lp, e: dict, vizinhas, automaticas) -> FaixaDesenho | None:
    """A faixa editada `e`: Md = o maior momento entre os alinhamentos da grelha dentro da largura dela (os dois
    lados da viga no negativo de continuidade); As, bitola e espaçamento refeitos com os parâmetros da camada."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes.painel import oposto
    pa, mom, dim = lp.painel, lp.momentos, lp.dimensionamento
    par = dim.parametros
    chave = e["chave"]
    negativo = chave not in ("x", "y")
    if negativo:
        cam = next((c for c in dim.camadas if c.face == dm.SUPERIOR and c.lado == chave), None)
    else:
        cam = next((c for c in dim.camadas if c.face == dm.INFERIOR and c.direcao == chave), None)
    if cam is None:
        return None
    t0, t1 = sorted((float(e["t0"]), float(e["t1"])))
    a0, a1 = sorted((float(e["a0"]), float(e["a1"])))
    fonte = list(mom.faixas.get(chave, [])) if negativo else list(mom.agrupamentos[chave].faixas)
    if negativo and cam.papel == dm.NEGATIVA_CONTINUIDADE and not cam.na_viga_de_desnivel:
        outra = (vizinhas or {}).get(pa.apoios[chave].vizinha_id)
        if outra is not None and outra.momentos is not None:
            fonte += outra.momentos.faixas.get(oposto(chave), [])
    dentro = [f for f in fonte if t0 - 1e-6 <= f.coord <= t1 + 1e-6]
    pk = max(dentro, key=lambda f: f.m, default=None)
    md = pk.m if pk is not None else 0.0
    as_c = dm.as_flexao(md, pa.h, cam.d, par.fck_flexao, par.fyk_flexao)
    as_n = max(cam.as_min, as_c)
    fixa = e.get("bitola") is not None and e.get("s") is not None
    if fixa and (dm.area_barra(float(e["bitola"])) / float(e["s"]) < as_n - 1e-6 or float(e["s"]) > cam.s_max + 1e-6):
        fixa = False                               # a faixa mudou e a escolhida não cobre mais: volta à automática
    if fixa:                                       # escolhida pelo engenheiro na tabela de esforços resistentes
        bit, s = float(e["bitola"]), float(e["s"])
    else:
        bit, s, _av = dm.escolher(as_n, cam.s_max, pa.h * 1000 / 8, par, cam.face)
    d = cam.direcao
    base = next((r for r in automaticas if r.chave == chave), None)
    lajes = base.lajes if base is not None else (pa.nome,)
    cotas = ()
    if negativo:
        eixo = {"x0": pa.x0, "x1": pa.x1, "y0": pa.y0, "y1": pa.y1}[chave]
        cotas = tuple(((lo, hi), round((hi - lo) * 100, 1)) for lo, hi in ((a0, eixo), (eixo, a1)) if hi > lo)
    return FaixaDesenho(chave, "negativo" if negativo else "editada", _ret(d, (a0, a1), (t0, t1)), d, md, as_n,
                        t1 - t0, cam.d, tuple(sorted({f.coord for f in dentro})), lajes, h=pa.h,
                        cobrimento=par.cobrimento, as_calc=as_c, as_min=cam.as_min, regra_min=cam.regra_min,
                        bitola=bit, espacamento=s, combinacao=pk.combinacao if pk else "", pico=pk, cotas=cotas,
                        s_max=cam.s_max, laje_id=lp.laje_id, editada=True, armadura_fixa=fixa)


def _no_lado(r: FaixaDesenho, painel, lado: str) -> bool:
    """A faixa negativa `r` cruza a linha do `lado` do `painel` (a vizinha recortada tem mais de um trecho por lado)."""
    (a0, a1), (t0, t1) = r.intervalos
    s0, s1 = painel.eixos("y" if r.direcao == "x" else "x")
    return a0 - 1e-6 <= getattr(painel, lado) <= a1 + 1e-6 and min(t1, s1) - max(t0, s0) > 0.05


def _automaticas(lp, malha: float = 0.0, vizinhas: dict | None = None, emprestar: bool = True) -> list[FaixaDesenho]:
    """As faixas da laje processada (`lajes.processamento.LajeProcessada`): zona do máximo e demais faixas dos
    positivos de cada direção e a faixa dos negativos sobre cada viga. `vizinhas`: laje_id → LajeProcessada, para o
    negativo de continuidade entrar também na laje do outro lado (o TQS desenha a faixa sobre as duas)."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes.painel import oposto
    if lp.dimensionamento is None:
        return []
    if getattr(lp, "partes", None):                    # D-2914: recortada, as faixas de cada tira e de cada trecho de lado
        return [r for q in lp.partes for r in _automaticas(q, malha, vizinhas, emprestar)]
    pa, mom, dim = lp.painel, lp.momentos, lp.dimensionamento
    par = dim.parametros
    saida = []

    def comum(cam):
        return dict(h=pa.h, cobrimento=par.cobrimento, as_min=cam.as_min, regra_min=cam.regra_min, s_max=cam.s_max)

    for cam in dim.camadas:
        d = cam.direcao
        if cam.face == dm.INFERIOR:
            g = mom.agrupamentos.get(d)
            if g is None or not g.faixas:
                continue
            ao_longo = pa.faces(d)
            hom = homogeneizar(g, cam, pa, par)
            z0, z1 = g.faixa_zona()
            lados = {"antes": tuple(f for f in g.demais if f.coord < z0),
                     "depois": tuple(f for f in g.demais if f.coord > z1)}
            juntas = list(g.zona_max)
            for k, fs in lados.items():
                if k not in hom.separar:
                    juntas += list(fs)                  # homogeneizada: entra na faixa do máximo
            juntas.sort(key=lambda f: f.coord)
            grupos = [(None, juntas), *((k, lados[k]) for k in hom.separar)]
            limites = _sem_vao([(fs[0].coord - fs[0].largura / 2, fs[-1].coord + fs[-1].largura / 2) for _k, fs in grupos],
                               pa.faces("y" if d == "x" else "x"))
            for (k, fs), (t0, t1) in zip(grupos, limites):
                if k is None:
                    saida.append(FaixaDesenho(d, "máximo", _ret(d, ao_longo, (t0, t1)), d, g.md_zona_max, cam.as_necessaria,
                                              t1 - t0, cam.d, tuple(f.coord for f in fs), (pa.nome,),
                                              as_calc=cam.as_calc, bitola=cam.bitola, espacamento=cam.espacamento,
                                              combinacao=g.pico.combinacao, pico=g.pico, **comum(cam)))
                    continue
                pk = max(fs, key=lambda f: f.m)
                saida.append(FaixaDesenho(d, "demais", _ret(d, ao_longo, (t0, t1)), d, hom.md, hom.as_,
                                          t1 - t0, cam.d, tuple(f.coord for f in fs), (pa.nome,),
                                          as_calc=hom.as_calc, bitola=hom.bitola, espacamento=hom.espacamento,
                                          combinacao=pk.combinacao, pico=pk, **comum(cam)))
        else:
            fs = sorted(mom.faixas.get(cam.lado, []), key=lambda f: f.coord)
            if not fs:
                continue
            ap = pa.apoios[cam.lado]
            eixo = {"x0": pa.x0, "x1": pa.x1, "y0": pa.y0, "y1": pa.y1}[cam.lado]
            para_dentro = 1 if cam.lado.endswith("0") else -1
            minimo = ap.b / 2 + (malha or 0.0)
            dentro = max(mom.alcance_negativo.get(cam.lado, 0.0), minimo)
            fora, lajes = ap.b / 2, (pa.nome,)
            outra = (vizinhas or {}).get(ap.vizinha_id) if cam.papel == dm.NEGATIVA_CONTINUIDADE and not cam.na_viga_de_desnivel else None
            if outra is not None and outra.momentos is not None:
                fora = max(outra.momentos.alcance_negativo.get(oposto(cam.lado), 0.0), minimo)
                lajes = (pa.nome, outra.nome) if para_dentro < 0 else (outra.nome, pa.nome)
            a, b = sorted((eixo + para_dentro * dentro, eixo - para_dentro * fora))
            cotas = tuple(sorted((((min(eixo, eixo + para_dentro * dentro), max(eixo, eixo + para_dentro * dentro)),
                                   round(dentro * 100, 1)),
                                  ((min(eixo, eixo - para_dentro * fora), max(eixo, eixo - para_dentro * fora)),
                                   round(fora * 100, 1)))))
            if cam.regioes:                                # D-2643: a nervurada bidirecional, só nas larguras da camada
                for t0, t1, _n in cam.regioes:
                    dentro_ = [f for f in fs if t0 - 1e-6 <= f.coord <= t1 + 1e-6]
                    pk = max(dentro_, key=lambda f: f.m, default=None)
                    saida.append(FaixaDesenho(cam.lado, "negativo", _ret(d, (a, b), (t0, t1)), d, cam.md, cam.as_necessaria, t1 - t0,
                                              cam.d, tuple(f.coord for f in dentro_), lajes, as_calc=cam.as_calc, bitola=cam.bitola,
                                              espacamento=cam.espacamento, combinacao=pk.combinacao if pk else "", pico=pk, cotas=cotas,
                                              **comum(cam)))
                continue
            agrupado = mom.apoios.get(cam.lado) if cam.papel == dm.NEGATIVA_CONTINUIDADE else None
            if agrupado is not None:                       # D-2468: a faixa central e os lados separados
                trechos = agrupado.trechos()
                face0, face1 = pa.faces("y" if d == "x" else "x")
                for k, (lado, ls, t0, t1) in enumerate(trechos):
                    if len(trechos) > 1:
                        # as faixas das pontas vão até a face da viga: a grelha começa na face do pilar, e as linhas sem
                        # tração em cima não vêm na lista (a barra vai de face a face, como sem os lados separados)
                        t0 = face0 if k == 0 else t0
                        t1 = face1 if k == len(trechos) - 1 else t1
                    c = agrupado.lados.get(lado, cam)
                    pk = max(ls, key=lambda f: f.m)
                    saida.append(FaixaDesenho(cam.lado, NEGATIVO_LADO if lado else "negativo", _ret(d, (a, b), (t0, t1)), d,
                                              c.md, c.as_necessaria, t1 - t0, c.d, tuple(f.coord for f in ls), lajes,
                                              as_calc=c.as_calc, bitola=c.bitola, espacamento=c.espacamento,
                                              combinacao=pk.combinacao, pico=pk, cotas=cotas, **comum(c)))
                continue
            t0, t1 = fs[0].coord - fs[0].largura / 2, fs[-1].coord + fs[-1].largura / 2
            pk = max(fs, key=lambda f: f.m)
            saida.append(FaixaDesenho(cam.lado, "negativo", _ret(d, (a, b), (t0, t1)), d, cam.md, cam.as_necessaria,
                                      t1 - t0, cam.d, tuple(f.coord for f in fs), lajes, as_calc=cam.as_calc,
                                      bitola=cam.bitola, espacamento=cam.espacamento, combinacao=pk.combinacao,
                                      pico=pk, cotas=cotas, **comum(cam)))
    # o negativo de continuidade feito pela vizinha (a de nome menor) aparece também nesta laje
    for lado, ap in pa.apoios.items():
        outra = (vizinhas or {}).get(ap.vizinha_id)
        if not emprestar or not ap.vizinha_id or outra is None or any(r.chave == lado and r.negativo for r in saida):
            continue
        saida += [r for r in desenho_da_laje(outra, malha, {lp.laje_id: lp}, emprestar=False)
                  if r.negativo and r.chave == oposto(lado) and r.laje_id == outra.laje_id
                  and (not getattr(outra, "partes", None) or _no_lado(r, pa, lado))]
    return saida
