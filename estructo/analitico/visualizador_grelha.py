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
AVISO = "Resultados da grelha própria (solver do Estructo): ainda não comparados com o TQS (K.7, CT-D4)."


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


def apoios(snap: ct.AnalysisSnapshot, resultados, c: cm.CombinacaoAnalise | None) -> list[ApoioPlanta]:
    """Os nós com vínculo e, com a combinação, a reação nos eixos globais (Fz para cima positiva)."""
    reac = cm.combinar(resultados, c).reacoes if c is not None else {}
    saida = []
    for v in snap.vinculos:
        n = snap.no(v.no)
        r = reac.get(v.no, (0.0,) * 6)
        saida.append(ApoioPlanta(v.no, (n.x, n.y), "mola" if v.mola_regra is not None else "rigido",
                                 float(r[2]), float(r[3]), float(r[4])))
    return saida


def _valores(snap, resultados, c, est, grandeza: str) -> float:
    if grandeza == "w":
        return -cm.deslocamento_combinado(snap, resultados, c, est)[2]
    _n, _vy, vz, tx, my, _mz = cm.esforcos_combinados(snap, resultados, c, est)
    return {"M": -my, "V": -vz, "T": tx}[grandeza]


def cena(snap: ct.AnalysisSnapshot, resultados, c: cm.CombinacaoAnalise, grandeza: str, pavimento_id: str = "",
         nomes: dict[str, str] | None = None, divisoes: int = 4, tipos=("viga", "laje")) -> CenaGrelha:
    """A planta com o diagrama de `grandeza` em cada barra dos `tipos` pedidos (o filtro vigas / lajes do TQS)."""
    if grandeza not in GRANDEZAS:
        raise ValueError(f"grandeza desconhecida: {grandeza} (use {', '.join(GRANDEZAS)})")
    barras = barras_em_planta(snap, nomes)
    sc = CenaGrelha(pavimento_id, c.nome, grandeza, barras, apoios(snap, resultados, c))
    for bp in barras:
        if bp.tipo not in tipos:
            continue
        pts = []
        for est in cm.estacoes(snap, bp.id, divisoes):
            pts.append(Ponto(est.x, _valores(snap, resultados, c, est, grandeza)))
        sc.diagramas[bp.id] = DiagramaBarra(bp.id, tuple(pts))
    vals = [p.valor for d in sc.diagramas.values() for p in d.pontos]
    sc.maximo, sc.minimo = (max(vals), min(vals)) if vals else (0.0, 0.0)
    return sc


def consulta(snap: ct.AnalysisSnapshot, resultados, c: cm.CombinacaoAnalise, barra_ids: list[str],
             divisoes: int = 4) -> list[LinhaConsulta]:
    """Tabela de estações das barras (em ordem, s acumulado de uma barra para a seguinte): M, V, T e w."""
    saida, s0 = [], 0.0
    for bid in barra_ids:
        L = 0.0
        for est in cm.estacoes(snap, bid, divisoes):
            m, v, t = (_valores(snap, resultados, c, est, g) for g in ("M", "V", "T"))
            w = _valores(snap, resultados, c, est, "w")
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
