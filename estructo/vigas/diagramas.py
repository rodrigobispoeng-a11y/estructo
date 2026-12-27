"""Diagramas de esforços e deslocamentos de uma viga, por combinação (tela «Diagramas da viga», 18/11/2026). Sem Qt.

Pedido do Eng. Rodrigo (18/11/2026), sobre a proposta visual 06:
- a barra da viga e o esquema dos apoios ficam alinhados com os diagramas;
- M, V, T e w podem ser ligados e desligados;
- cada curva mostra a combinação que a originou;
- escala vertical automática, com opção de escala fixa;
- o valor aparece no ponteiro do mouse.

Este módulo monta os dados; a tela só desenha.

Fontes:
- N é zero: a grelha não tem esforço normal; virá do pórtico espacial.
- M, V e T são os diagramas por combinação do `EsforcoViga` da grelha do pavimento (`vigas.leitura.esforco_do_solver`,
  convenção das vigas: M positivo traciona embaixo).
- w é o deslocamento vertical elástico da mesma grelha, na mesma estação, pela superposição dos casos
  (`analitico.combinacoes.deslocamento_combinado`), para baixo positivo.
- A flecha verificada (não linear, D-287) é a de `vigas.servico`; ela aparece na aba Deslocamentos ao lado, não
  substitui este w elástico.

Unidades internas: kN, kN·m e m.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.vigas.esforcos import reacao_dentro_do_apoio

GRANDEZAS = {"M": ("Momento fletor", "momento"), "V": ("Esforço cortante", "forca"), "N": ("Esforço normal", "forca"),
             "T": ("Momento torçor", "momento"), "w": ("Deslocamento vertical", "comprimento")}
ORDEM = ("M", "V", "N", "T", "w")
TOL = 1e-9


@dataclass(frozen=True)
class Curva:
    combinacao: str
    tipo: str                         # ELU, ELS-QP, ELS-FREQ, ELS-RARA (vigas.esforcos)
    s: tuple[float, ...]              # m, ao longo do eixo (pontos repetidos marcam um salto)
    valores: tuple[float, ...]
    cargas: tuple[int, ...] = ()      # `DiagramaViga.cargas` (D-3125)

    def valor(self, s: float) -> float:
        """Interpolação linear; num salto, o valor da esquerda."""
        xs = self.s
        if not xs:
            return 0.0
        if s <= xs[0]:
            return self.valores[0]
        if s >= xs[-1]:
            return self.valores[-1]
        i = bisect.bisect_left(xs, s - TOL)
        if abs(xs[i] - s) <= TOL:
            return self.valores[i]
        x0, x1 = xs[i - 1], xs[i]
        v0, v1 = self.valores[i - 1], self.valores[i]
        return v0 + (v1 - v0) * (s - x0) / (x1 - x0)


@dataclass(frozen=True)
class Extremo:
    valor: float
    s: float
    combinacao: str


@dataclass
class Grandeza:
    chave: str                        # M, V, T, w
    curvas: list[Curva] = field(default_factory=list)

    @property
    def nome(self) -> str:
        return GRANDEZAS[self.chave][0]

    def curva(self, combinacao: str) -> Curva | None:
        return next((c for c in self.curvas if c.combinacao == combinacao), None)

    def extremos(self, combinacoes=None) -> tuple[Extremo | None, Extremo | None]:
        """Maior e menor valor entre as curvas pedidas (todas sem filtro), com a estação e a combinação."""
        pts = [(v, s, c.combinacao) for c in self.curvas if combinacoes is None or c.combinacao in combinacoes
               for s, v in zip(c.s, c.valores)]
        if not pts:
            return None, None
        mx, mn = max(pts, key=lambda p: p[0]), min(pts, key=lambda p: p[0])
        return Extremo(*mx), Extremo(*mn)

    def envoltoria(self, combinacoes=None) -> tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
        """(s, máximo, mínimo) das curvas pedidas nos s de todas elas."""
        cs = [c for c in self.curvas if combinacoes is None or c.combinacao in combinacoes]
        if not cs:
            return (), (), ()
        xs = sorted({x for c in cs for x in c.s})
        return (tuple(xs), tuple(max(c.valor(x) for c in cs) for x in xs),
                tuple(min(c.valor(x) for c in cs) for x in xs))


@dataclass(frozen=True)
class Apoio:
    nome: str
    tipo: str                         # PILAR ou VIGA
    s0: float
    s1: float

    @property
    def centro(self) -> float:
        return 0.5 * (self.s0 + self.s1)


@dataclass
class DiagramasViga:
    viga_id: str
    nome: str
    comprimento: float                # m
    b: float
    h: float
    apoios: list[Apoio]
    combinacoes: list[tuple[str, str]]          # (nome, tipo) na ordem do projeto
    grandezas: dict[str, Grandeza]
    flechas: list = field(default_factory=list)  # vigas.servico.FlechaVao (verificação, aba Deslocamentos)
    avisos: list[str] = field(default_factory=list)
    # viga protendida (W.8, 23/11/2026): `protensao.diagramas.ProtensaoNosDiagramas` (cabo médio, Mp e tensões)
    protensao: object = None

    def tipo_da(self, combinacao: str) -> str:
        return next((t for n, t in self.combinacoes if n == combinacao), "")

    def trechos(self) -> list[tuple[float, float]]:
        """Trechos da viga (s0, s1): entre eixos de apoios consecutivos e os balanços antes do primeiro e depois do
        último apoio, quando existem."""
        cs = sorted(min(max(a.centro, 0.0), self.comprimento) for a in self.apoios)
        marcos = sorted({0.0, self.comprimento, *cs})
        return [(a, b) for a, b in zip(marcos, marcos[1:]) if b - a > 1e-6]

    def pontos_divisao(self, n: int = 12, internos: bool = True) -> list[float]:
        """Os pontos que dividem cada trecho em n partes iguais (pedido de 18/11/2026: 12 por trecho; 24 nas linhas
        auxiliares). `internos`: sem as pontas dos trechos."""
        pts = []
        for a, b in self.trechos():
            ini, fim = (1, n) if internos else (0, n + 1)
            pts += [a + (b - a) * i / n for i in range(ini, fim)]
        return sorted(set(round(p, 9) for p in pts))

    def reacoes(self, combinacoes=None, eps: float = 1e-6) -> list[tuple[Apoio, Extremo | None, Extremo | None]]:
        """Reação vertical de cada apoio (para cima positiva), máxima e mínima entre as combinações pedidas.
        Equilíbrio do trecho da viga sobre o apoio: a soma dos saltos do cortante dentro dele (VI.10b7,
        `esforcos.reacao_dentro_do_apoio`); com menos de duas estações no apoio, R = V(c⁺) − V(c⁻), V = 0 fora da viga."""
        g = self.grandezas.get("V")
        saida = []
        for a in self.apoios:
            vals = []
            for c in (g.curvas if g else []):
                if combinacoes is not None and c.combinacao not in combinacoes:
                    continue
                # VI.10b7 (C1b): a soma dos saltos dentro do apoio (pórtico com a transversal pela face do pilar)
                r = reacao_dentro_do_apoio(c.s, c.valores, a.s0, a.s1, cargas=c.cargas, no_eixo=a.tipo.lower() == "viga")
                if r is None:
                    dir_ = c.valor(a.centro + eps) if a.centro + eps <= self.comprimento else 0.0
                    esq = c.valor(a.centro - eps) if a.centro - eps >= 0.0 else 0.0
                    r = dir_ - esq
                vals.append(Extremo(r, a.centro, c.combinacao))
            saida.append((a, max(vals, key=lambda e: e.valor) if vals else None,
                          min(vals, key=lambda e: e.valor) if vals else None))
        return saida

    def governantes(self, combinacoes=None) -> list[tuple[str, Extremo | None, Extremo | None]]:
        """Por grandeza: (chave, máximo, mínimo) com a combinação que os origina."""
        return [(k, *self.grandezas[k].extremos(combinacoes)) for k in ORDEM if k in self.grandezas]


def montar(proc, viga_id: str, divisoes: int = 10) -> DiagramasViga:
    """Os diagramas da viga `viga_id` do `vigas.processamento.ProcessamentoGrelha` `proc` (a viga processada)."""
    from estructo.vigas import leitura as lt
    vp = proc.vigas[viga_id]
    if vp.esforco is None or vp.entrada is None:
        raise ValueError(f"{vp.nome}: sem esforços da grelha ({vp.erro or 'viga não processada'}).")
    ent = vp.entrada
    tipos = {d.nome: d.tipo for d in vp.esforco.diagramas}
    combs = [(c.nome, tipos.get(c.nome, "")) for c in proc.combinacoes if c.nome in tipos]
    g = {k: Grandeza(k) for k in ORDEM}
    for d in vp.esforco.diagramas:
        for k, serie in (("M", d.m), ("V", d.v), ("T", d.t)):
            g[k].curvas.append(Curva(d.nome, d.tipo, tuple(d.x), tuple(serie) if serie else (0.0,) * len(d.x), d.cargas))
        # N: a grelha do pavimento não tem esforço normal (barras só com flexão e torção); zero até a viga vir do pórtico
        g["N"].curvas.append(Curva(d.nome, d.tipo, tuple(d.x), (0.0,) * len(d.x)))
    # w: o deslocamento elástico da grelha nas mesmas estações (para baixo positivo)
    barras = lt.barras_da_viga(proc.snapshot, viga_id)
    exemplo = next(iter(proc.resultados.values()))
    pontos, _geo = lt.estacoes_da_viga(proc.snapshot, exemplo.eixos, barras, viga_id, divisoes, ent.eixo)
    for c in proc.combinacoes:
        if c.nome not in tipos:
            continue
        ss_, ws = [], []
        for s, _b, e in pontos:
            ss_.append(float(s))
            ws.append(-float(cm.deslocamento_combinado(proc.snapshot, proc.resultados, c, e)[2]))
        g["w"].curvas.append(Curva(c.nome, tipos[c.nome], tuple(ss_), tuple(ws)))
    apoios = [Apoio(a.nome, a.tipo, a.s0, a.s1) for a in ent.apoios]
    return DiagramasViga(viga_id, vp.nome, ent.comprimento, ent.b, ent.h, apoios, combs, g, list(vp.flechas or []),
                         list(vp.esforco.avisos))


def trechos_do_esquema(d: DiagramasViga) -> list[tuple[float, float, float]]:
    """(face inicial, face final, vão eixo a eixo) de cada trecho do esquema, com os balanços: do bordo livre à face do
    primeiro apoio e da face do último apoio ao bordo livre (vão do balanço medido até o eixo do apoio)."""
    apoios = sorted(d.apoios, key=lambda a: a.centro)
    L, tol = d.comprimento, 0.01                          # m: menos que isso não é balanço
    if not apoios:
        return [(0.0, L, L)]
    out = []
    if apoios[0].s0 > tol:
        out.append((0.0, apoios[0].s0, apoios[0].centro))
    if len(apoios) == 1 and apoios[0].s0 <= tol and apoios[0].s1 >= L - tol:
        return [(0.0, L, L)]
    for a, b in zip(apoios, apoios[1:]):
        out.append((max(a.s1, 0.0), min(b.s0, L), b.centro - a.centro))
    if apoios[-1].s1 < L - tol:
        out.append((apoios[-1].s1, L, L - apoios[-1].centro))
    return out

