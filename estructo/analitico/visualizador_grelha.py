"""Fatia 1 (17/11/2026): dados do visualizador de grelha do pavimento (dado puro, sem Qt). kN, m, rad internos.

A grelha é vista e analisada POR PAVIMENTO, como no TQS (Eng. Rodrigo, 17/11/2026). Pelo manual do visualizador de
grelhas do TQS (docs.tqs.com.br, «Visualizador de Esforços e Deslocamentos», id 396712721, e «Grelha», id 3149,
consultados em 17/11/2026 e parafraseados): área gráfica com o modelo (barras, nós e restrições), barra de seleção do
caso ou combinação e do tipo de resultado (esforço, deslocamento, reação, carregamento), árvore dos elementos e painel
com os dados do elemento escolhido; diagramas com os máximos, mínimos e pontos especiais; modo «Piso» (planta) e
espacial. Esta tela começa pelo modo Piso, na planta do pavimento.

Daqui saem, para uma combinação (ou um caso, como combinação de fator 1):
- as barras em planta (tipo, elemento e nome) e os apoios (nós com vínculo) com a reação vertical e os giros;
- o diagrama de uma grandeza em cada barra, nas estações do S.4b (`combinacoes.estacoes`), com o valor em cada estação:
  «M» momento fletor, «V» cortante, «T» momento torçor, «w» deslocamento vertical (para baixo positivo);
- a consulta de uma barra ou de um elemento (a viga inteira): a tabela de estações com M, V, T e w.

Pedidos do Eng. Rodrigo (22/11/2026, no editor de armaduras): os esforços das barras de laje por barra da grelha ou
por metro de seção (M/b, V/b e T/b, b = largura tributária da barra, como em `lajes.esforcos`; w não muda) e as
envoltórias de máximos e de mínimos sobre as combinações de uma finalidade (estação a estação), para filtrar os
esforços extremos.

Convenção dos sinais (a das vigas, `vigas/leitura.py`, combinada com a frente Análise): com eixos[2] = z na grelha,
M = −My (positivo traciona embaixo), V = −Vz, T = Mx; w = −uz (flecha para baixo positiva). Nada aqui é resultado
comparado com o TQS: a tela mostra o aviso até o caso comparativo (K.7, CT-D4).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct

GRANDEZAS = {"M": ("Momento fletor", "momento"), "V": ("Força cortante", "forca"),
             "T": ("Momento torçor", "momento"), "w": ("Deslocamento vertical", "comprimento")}
TIPO_DA_BARRA = {"grelha_viga": "viga", "grelha_laje": "laje"}
AVISO = "Resultados da grelha própria (solver do Estructo): ainda não validados (K.7, CT-D4)."


@dataclass(frozen=True)
class BarraPlanta:
    id: str
    tipo: str                    # "viga", "laje" ou o tipo do snapshot
    elemento_id: str
    nome: str
    a: tuple[float, float]
    b: tuple[float, float]

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)


@dataclass(frozen=True)
class ApoioPlanta:
    no: str
    p: tuple[float, float]
    tipo: str                    # "mola" (G7/G11) ou "rigido"
    fz: float = 0.0              # kN, reação vertical (para cima positiva)
    mx: float = 0.0              # kN·m
    my: float = 0.0


@dataclass(frozen=True)
class Ponto:
    t: float                     # m, do nó i da barra
    valor: float


@dataclass(frozen=True)
class DiagramaBarra:
    barra_id: str
    pontos: tuple[Ponto, ...]


@dataclass(frozen=True)
class CargaPlanta:
    """Carga vertical da combinação (para baixo positiva): «barra» (kN/m, na barra inteira), «linha» (kN/m, de `a` a `b`)
    ou «ponto» (kN, em `a`)."""
    tipo: str
    barra_id: str
    valor: float
    a: tuple[float, float]
    b: tuple[float, float]


@dataclass
class CenaGrelha:
    pavimento_id: str
    combinacao: str
    grandeza: str
    barras: list[BarraPlanta]
    apoios: list[ApoioPlanta]
    diagramas: dict[str, DiagramaBarra] = field(default_factory=dict)
    maximo: float = 0.0
    minimo: float = 0.0

    def extremos(self) -> tuple[tuple[str, Ponto] | None, tuple[str, Ponto] | None]:
        """(barra, ponto) do maior e do menor valor do diagrama."""
        todos = [(b, p) for b, d in self.diagramas.items() for p in d.pontos]
        if not todos:
            return None, None
        return max(todos, key=lambda x: x[1].valor), min(todos, key=lambda x: x[1].valor)


@dataclass(frozen=True)
class LinhaConsulta:
    barra_id: str
    s: float                     # m, ao longo do elemento (ou da barra)
    m: float
    v: float
    t: float
    w: float


def combinacao_do_caso(caso: str) -> cm.CombinacaoAnalise:
    """Um caso isolado como combinação de fator 1 (a lista do visualizador mostra casos e combinações)."""
    from estructo.fundacoes.blocos import cargas as cb
    return cm.CombinacaoAnalise(caso, cb.CARACTERISTICA, ((caso, 1.0),), "caso isolado (visualizador)")


def _nome(snap: ct.AnalysisSnapshot, b: ct.BarraAnalitica, nomes: dict[str, str]) -> tuple[str, str]:
    o = next((o for o in b.origem if o.papel == "barra"), b.origem[0] if b.origem else None)
    if o is None:
        return "", ""
    return o.elemento_id, nomes.get(o.elemento_id, "")


def barras_em_planta(snap: ct.AnalysisSnapshot, nomes: dict[str, str] | None = None) -> list[BarraPlanta]:
    nomes = nomes or {}
    saida = []
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            continue
        ni, nj = snap.no(b.no_i), snap.no(b.no_j)
        el, nome = _nome(snap, b, nomes)
        saida.append(BarraPlanta(b.id, TIPO_DA_BARRA.get(b.tipo, b.tipo), el, nome, (ni.x, ni.y), (nj.x, nj.y)))
    return saida


def apoios(snap: ct.AnalysisSnapshot, resultados, c) -> list[ApoioPlanta]:
    """Os nós com vínculo e, com a combinação, a reação nos eixos globais (Fz para cima positiva). Na `Envoltoria`, a maior
    (ou a menor) Fz e o maior (ou o menor) momento resultante entre as combinações dela, cada um na sua combinação."""
    if isinstance(c, Envoltoria):
        escolher = max if c.modo == MAXIMOS else min
        reac = {}
        for r in [cm.combinar(resultados, x).reacoes for x in c.combinacoes]:
            for no, v in r.items():
                reac.setdefault(no, []).append(v)
        reac = {no: (0.0, 0.0, escolher(float(v[2]) for v in vs),
                     *(float(x) for x in escolher(vs, key=lambda v: math.hypot(v[3], v[4]))[3:5]), 0.0) for no, vs in reac.items()}
    else:
        reac = cm.combinar(resultados, c).reacoes if c is not None else {}
    saida = []
    for v in snap.vinculos:
        n = snap.no(v.no)
        r = reac.get(v.no, (0.0,) * 6)
        saida.append(ApoioPlanta(v.no, (n.x, n.y), "mola" if v.mola_regra is not None else "rigido",
                                 float(r[2]), float(r[3]), float(r[4])))
    return saida


def cargas_em_planta(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise) -> list[CargaPlanta]:
    """As cargas verticais dos casos da combinação, com os fatores: somadas na barra inteira, no trecho (`CargaBarra.trecho`,
    parede em parte da laje, por exemplo) e no ponto (concentradas nas barras e nos nós)."""
    fatores = dict(c.parcelas)
    soma: dict[tuple, float] = {}

    def no_eixo(barra_id: str, x: float) -> tuple[float, float]:
        return tuple(cm.ponto_da_estacao(snap, cm.Estacao(barra_id, x, "dir"))[:2])
    barras = {b.id: b for b in snap.barras}
    for cg in (*snap.cargas, *snap.cargas_concentradas, *snap.cargas_nodais):
        f = fatores.get(cg.caso)
        if not f:
            continue
        if isinstance(cg, ct.CargaBarra):
            b = barras[cg.barra_id]
            if cg.trecho is None:
                ni, nj = snap.no(b.no_i), snap.no(b.no_j)
                chave, valor = ("barra", b.id, (ni.x, ni.y), (nj.x, nj.y)), cg.q[2]
            else:
                chave, valor = ("linha", b.id, *(no_eixo(b.id, x) for x in cg.trecho)), cg.q[2]
        elif isinstance(cg, ct.CargaConcentrada):
            p = no_eixo(cg.barra_id, cg.posicao)
            chave, valor = ("ponto", cg.barra_id, p, p), cg.forca[2]
        elif isinstance(cg, ct.CargaNodal):
            n = snap.no(cg.no)
            chave, valor = ("ponto", "", (n.x, n.y), (n.x, n.y)), cg.forca[2]
        else:
            continue
        soma[chave] = soma.get(chave, 0.0) - f * valor
    return [CargaPlanta(tipo, barra, v, a, b) for (tipo, barra, a, b), v in soma.items() if v]


MAXIMOS, MINIMOS = "máximos", "mínimos"


@dataclass(frozen=True)
class Envoltoria:
    """As combinações de uma finalidade, tomadas estação a estação pelo maior (`modo` = MAXIMOS) ou pelo menor valor."""
    nome: str
    combinacoes: tuple
    modo: str = MAXIMOS


def envoltorias(combinacoes) -> list[Envoltoria]:
    """Máximos e mínimos de cada finalidade presente (ELU, características, frequentes...), na ordem da lista."""
    saida = []
    for fin in dict.fromkeys(c.finalidade for c in combinacoes):
        cs = tuple(c for c in combinacoes if c.finalidade == fin)
        saida += [Envoltoria(f"Envoltória {fin}: máximos", cs, MAXIMOS),
                  Envoltoria(f"Envoltória {fin}: mínimos", cs, MINIMOS)]
    return saida


class _Avaliador:
    """Valores das combinações e envoltórias nas estações, somando os casos (cada caso calculado uma vez por estação).
    `cm.esforcos_combinados` refaz a superposição inteira (`combinar`) a cada estação: na grelha de um pavimento
    (milhares de barras) isso levava minutos; aqui `combinar` roda uma vez por combinação, só para as recusas."""

    def __init__(self, snap, resultados):
        self.snap, self.resultados = snap, resultados
        self._validas: set[str] = set()
        self._esf: dict = {}
        self._desl: dict = {}
        self._larguras = {b.id: (float(b.largura_tributaria) if b.tipo == "grelha_laje" and
                                 getattr(b, "largura_tributaria", None) else 1.0) for b in snap.barras}

    def divisor(self, barra_id: str, grandeza: str, por_metro: bool) -> float:
        """b da barra de laje quando os esforços são por metro de seção (1 nos demais casos e no deslocamento)."""
        return self._larguras.get(barra_id, 1.0) if por_metro and grandeza != "w" else 1.0

    def _valida(self, c) -> None:
        if c.nome not in self._validas:
            cm.conferir(self.resultados, c)              # mesmas recusas da superposição (PG.2: sem somar)
            self._validas.add(c.nome)

    def _caso(self, caso: str, est, w: bool):
        cache = self._desl if w else self._esf
        chave = (caso, est)
        if chave not in cache:
            r = self.resultados[caso]
            cache[chave] = cm.deslocamento_na_estacao(self.snap, r, est) if w else \
                cm.esforcos_na_estacao(self.snap, r, est)
        return cache[chave]

    def valor(self, c, est, grandeza: str) -> float:
        if isinstance(c, Envoltoria):
            vals = [self.valor(x, est, grandeza) for x in c.combinacoes]
            return (max if c.modo == MAXIMOS else min)(vals) if vals else 0.0
        self._valida(c)
        if grandeza == "w":
            return -sum(f * float(self._caso(caso, est, True)[2]) for caso, f in c.parcelas)
        k = {"M": 4, "V": 2, "T": 3}[grandeza]                # (N, Vy, Vz, T, My, Mz)
        v = sum(f * float(self._caso(caso, est, False)[k]) for caso, f in c.parcelas)
        return -v if grandeza in ("M", "V") else v


def _valores(snap, resultados, c, est, grandeza: str) -> float:
    return _Avaliador(snap, resultados).valor(c, est, grandeza)


def cena(snap: ct.AnalysisSnapshot, resultados, c, grandeza: str, pavimento_id: str = "",
         nomes: dict[str, str] | None = None, divisoes: int = 4, tipos=("viga", "laje"),
         por_metro: bool = False) -> CenaGrelha:
    """A planta com o diagrama de `grandeza` em cada barra dos `tipos` pedidos (o filtro vigas / lajes do TQS).
    `c`: combinação ou `Envoltoria`; `por_metro`: esforços das barras de laje por metro de seção."""
    if grandeza not in GRANDEZAS:
        raise ValueError(f"grandeza desconhecida: {grandeza} (use {', '.join(GRANDEZAS)})")
    barras = barras_em_planta(snap, nomes)
    sc = CenaGrelha(pavimento_id, c.nome, grandeza, barras, apoios(snap, resultados, c))
    av = _Avaliador(snap, resultados)
    for bp in barras:
        if bp.tipo not in tipos:
            continue
        pts = []
        div = av.divisor(bp.id, grandeza, por_metro)
        for est in cm.estacoes(snap, bp.id, divisoes):
            pts.append(Ponto(est.x, av.valor(c, est, grandeza) / div))
        sc.diagramas[bp.id] = DiagramaBarra(bp.id, tuple(pts))
    vals = [p.valor for d in sc.diagramas.values() for p in d.pontos]
    sc.maximo, sc.minimo = (max(vals), min(vals)) if vals else (0.0, 0.0)
    return sc


def consulta(snap: ct.AnalysisSnapshot, resultados, c, barra_ids: list[str],
             divisoes: int = 4, por_metro: bool = False) -> list[LinhaConsulta]:
    """Tabela de estações das barras (em ordem, s acumulado de uma barra para a seguinte): M, V, T e w."""
    saida, s0, av = [], 0.0, _Avaliador(snap, resultados)
    for bid in barra_ids:
        L = 0.0
        div = av.divisor(bid, "M", por_metro)
        for est in cm.estacoes(snap, bid, divisoes):
            m, v, t = (av.valor(c, est, g) / div for g in ("M", "V", "T"))
            w = av.valor(c, est, "w")
            saida.append(LinhaConsulta(bid, s0 + est.x, m, v, t, w))
            L = max(L, est.x)
        s0 += L
    return saida


def barras_do_elemento(snap: ct.AnalysisSnapshot, elemento_id: str) -> list[str]:
    """As barras do elemento (a viga inteira) em ordem ao longo do eixo (pela origem «barra» e o intervalo dela)."""
    pares = []
    for b in snap.barras:
        o = next((o for o in b.origem if o.elemento_id == elemento_id and o.papel == "barra"), None)
        if o is not None:
            pares.append(((o.intervalo or (0.0, 0.0))[0], b.id))
    return [b for _, b in sorted(pares)]
