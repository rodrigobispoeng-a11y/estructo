"""V.1: contrato de esforços da viga (`EsforcoViga`, D-282). Sem Qt.

Convenções (as do VigaCalc, `docs/inventario/FNSvigas.md` seção 3, em kN e m pelo ADR-0001):
- x em m ao longo do eixo da viga, a partir do primeiro ponto (o mesmo `s` de `entrada.py`);
- M (kN·m) positivo quando traciona a face inferior; V (kN) = dM/dx; T (kN·m) momento torçor.

Origens (D-282, D-401): DIGITADO, IMPORTADO_TQS e SOLVER servem ao dimensionamento. Até 17/11/2026 o SOLVER só
entrava nos diagramas (D-282, à espera das combinações do G06); com as combinações do S.4a e a ordem do Eng. Rodrigo
de 17/11/2026 (fatia da viga biapoiada: esforços da grelha, sem valores fictícios), ele passa a dimensionar (D-401).

Fator tf → kN na borda: 9,80665 no núcleo (ADR-0001, D-17); o VigaCalc usa 10 (`kn_por_tf`), que fica como parâmetro
de quem lê o arquivo.
"""
from __future__ import annotations

import bisect
from array import array
from dataclasses import dataclass, field

from estructo.unidades import KN_POR_TF

DIGITADO, IMPORTADO_TQS, SOLVER = "digitado", "importado_tqs", "solver"
ORIGENS = (DIGITADO, IMPORTADO_TQS, SOLVER)
ELU, ELS_QP, ELS_FREQ, ELS_RARA, CASO = "ELU", "ELS-QP", "ELS-FREQ", "ELS-RARA", "caso"
TIPOS = (ELU, ELS_QP, ELS_FREQ, ELS_RARA, CASO)
TOL = 1e-9


# VI.10b7 (C1b, D-1227): só os saltos de pelo menos esta fração do maior salto dentro do apoio somam na reação; os
# menores são a carga distribuída da viga (ou da barra de laje) no trecho dentro do pilar
FRACAO_SALTO_APOIO = 0.25
FOLGA_DO_NO = 2e-3            # m, D-4085: estação no eixo da viga de apoio (`grelha_precisao_nos`, a precisão para igualar nós)


def reacao_dentro_do_apoio(x, v, s0: float, s1: float, tol: float = 1e-6, cargas=(), no_eixo: bool = False) -> float | None:
    """Reação do apoio [s0, s1] (para cima positiva) pela soma dos saltos do cortante DENTRO dele, ou None quando o
    diagrama tem menos de duas estações dentro do apoio (quem chama segue a leitura no eixo).

    Equilíbrio do trecho da viga sobre o apoio (resistência dos materiais: ΔV = R − carga no trecho): a reação é o
    salto do cortante. No pórtico, a viga transversal alinhada pela face do pilar cai dentro dele, fora do centro, e as
    duas barras da viga terminam a parte deformável em pontos diferentes (uma no encontro, a outra no centro; trecho
    rígido nulo quando a meia dimensão do pilar ≤ 0,3·h): o salto fica entre estações diferentes, nunca no eixo, e a
    leitura V(c⁺) − V(c⁻) interpolava através dele e dava zero (achado C1b das obras reais). Aqui, com V = 0 do lado
    de fora das pontas da viga, somam-se os ΔV dos pares de estações consecutivas com as duas dentro de [s0, s1]
    que tenham |ΔV| ≥ `FRACAO_SALTO_APOIO` do maior deles (os menores são carga distribuída no trecho); com dois
    saltos (nó intermediário e ponta da viga dentro do pilar) a soma dá o salto líquido. O trecho reto do cortante (carga
    distribuída) fica de fora também quando o salto é pequeno (`_trechos_de_carga`, D-2625). `cargas` (`DiagramaViga.cargas`, D-3125): os saltos das
    cargas concentradas aplicadas na barra, que são ação sobre a viga e não força do apoio, também ficam de fora.

    `no_eixo` (D-4085): o apoio é outra viga e o eixo dela está no meio de [s0, s1]. Uma viga entrega a força à outra no nó do cruzamento; os
    demais saltos dentro da largura são da laje, que chega ali às duas. Vale só o salto do nó, se há estação nele."""
    xs, vs = list(x), list(v)
    if not xs or not vs:
        return None
    if no_eixo:
        c, pts = 0.5 * (s0 + s1), [(xs[0], 0.0), *zip(xs, vs), (xs[-1], 0.0)]
        no_no = [b[1] - a[1] for k, (a, b) in enumerate(zip(pts, pts[1:]))
                 if abs(a[0] - c) <= FOLGA_DO_NO and abs(b[0] - c) <= FOLGA_DO_NO and k - 1 not in cargas]
        if no_no:
            return sum(no_no)
    dentro = [i for i, s in enumerate(xs) if s0 - tol <= s <= s1 + tol]
    if len(dentro) < 2:
        return None
    pts = [(xs[0], 0.0), *zip(xs, vs), (xs[-1], 0.0)]
    pares = list(zip(pts, pts[1:]))
    retos = _trechos_de_carga(pares, s0 - tol, s1 + tol, tol)
    saltos = [b[1] - a[1] for k, (a, b) in enumerate(pares)
              if s0 - tol <= a[0] <= s1 + tol and s0 - tol <= b[0] <= s1 + tol and k not in retos and k - 1 not in cargas]
    maior = max((abs(d) for d in saltos), default=0.0)
    if maior <= 0.0:
        return 0.0
    return sum(d for d in saltos if abs(d) >= FRACAO_SALTO_APOIO * maior)


def _trechos_de_carga(pares, s0: float, s1: float, tol: float) -> set[int]:
    """D-2625: os índices dos pares de estações que estão num trecho reto do cortante (a mesma inclinação, a carga por metro),
    com três pares ou mais ou que continua fora do apoio [s0, s1]: é carga distribuída, não salto. Sem isto, com a reação quase
    nula (vento contra o peso), a carga do trecho dentro do pilar passava de `FRACAO_SALTO_APOIO` do salto da ponta e entrava na
    soma (EST-OP-TRANS-16, Tipo 1, V4 no P15: −0,30 em vez de +0,59). Dois saltos iguais seguidos dentro do apoio contam."""
    q = [(b[1] - a[1]) / (b[0] - a[0]) if b[0] - a[0] > tol else None for a, b in pares]
    saida: set[int] = set()
    i = 0
    while i < len(q):
        j = i
        while q[i] is not None and j + 1 < len(q) and q[j + 1] is not None and abs(q[j + 1] - q[i]) <= 1e-3 * abs(q[i]):
            j += 1
        if j > i and (j - i >= 2 or pares[i][0][0] < s0 or pares[j][1][0] > s1):
            saida.update(range(i, j + 1))
        i = j + 1
    return saida


_SERIES = ("x", "m", "v", "t")


@dataclass(frozen=True)
class DiagramaViga:
    """Esforços de uma combinação (ou de um caso) em pontos x crescentes; entre os pontos, interpolação linear (um
    salto, como o de V sob carga concentrada, é dado por dois pontos com o mesmo x)."""
    nome: str
    tipo: str
    x: tuple[float, ...]
    m: tuple[float, ...]
    v: tuple[float, ...] = field(default_factory=tuple)      # `= ()` ficaria na classe e taparia o `__getattr__`
    t: tuple[float, ...] = field(default_factory=tuple)
    # D-3125: índices i em que a passagem do ponto i ao i + 1 é o salto de uma carga concentrada aplicada na barra (não de apoio)
    cargas: tuple[int, ...] = ()
    etapa: str = ""                                          # PRE.10: a etapa de montagem de que veio; "" = estrutura acabada
    sem_a_capa: bool = False                                 # PRE.10: a viga ainda não estava solidarizada: resiste só a peça

    def compactar(self) -> None:
        """PG.58 (23/12/2026): x, m, v e t numa matriz (8 bytes por número; em tuplas, 32 ou mais) até a próxima
        leitura de qualquer um deles, que traz as tuplas de volta com os mesmos números e tipo. Só com séries do
        tamanho de x (ou vazias) e todos os números `float`; senão fica como está."""
        d = self.__dict__
        if "x" not in d:
            return
        series = [d[c] for c in _SERIES]
        n = len(series[0])
        if n and all(type(s) is tuple and len(s) in (0, n) for s in series) \
                and all(type(a) is float for s in series for a in s):
            numeros = array("d")
            for s in series:
                numeros.extend(s)
            d["_compacto"] = (numeros, tuple(len(s) for s in series))
            for c in _SERIES:
                del d[c]

    def __getattr__(self, nome: str):
        # só chega aqui o atributo que falta: a série guardada em `_compacto`
        compacto = self.__dict__.get("_compacto") if nome in _SERIES else None
        if compacto is None:
            raise AttributeError(nome)
        numeros, tamanhos = compacto
        a = 0
        for c, n in zip(_SERIES, tamanhos):
            self.__dict__[c] = tuple(numeros[a:a + n])
            a += n
        self.__dict__.pop("_compacto", None)
        return self.__dict__[nome]

    def _serie(self, nome: str) -> tuple[float, ...]:
        serie = getattr(self, nome)
        return serie if serie else (0.0,) * len(self.x)

    def valor(self, nome: str, x: float, lado: str = "esq") -> float:
        """Valor de 'm', 'v' ou 't' em x (linear entre pontos; num salto, o lado pedido: 'esq' ou 'dir')."""
        serie = self._serie(nome)
        xs = self.x
        if x < xs[0] - TOL:
            return serie[0]
        if x > xs[-1] + TOL:
            return serie[-1]
        esq, dir_ = bisect.bisect_left(xs, x - TOL), bisect.bisect_right(xs, x + TOL) - 1
        if esq <= dir_:                                   # x é um dos pontos (talvez repetido: salto)
            return serie[esq] if lado == "esq" else serie[dir_]
        i = dir_                                          # xs[i] < x < xs[i + 1] (as pontas caem acima)
        x0, x1 = xs[i], xs[i + 1]
        return serie[i] + (serie[i + 1] - serie[i]) * (x - x0) / (x1 - x0)

    def momento(self, x: float, lado: str = "esq") -> float:
        """VI.11z28 (D-2356): M em x pela cúbica de Hermite entre os pontos vizinhos, com V = dM/dx nas duas pontas do
        trecho, como o momento no ponto que o TQS lista (VGESFS/TEV). A interpolação linear de `valor` fica na corda:
        entre estações a ~L/10, sob carga distribuída q, ela erra q·a·b/2 (obra-padrão, Piso 2, V1 vão 1: 0,25 de 0,81
        kN·m no ponto 3/12). Só onde o trecho é coerente com carga distribuída (ΔM = h·(V₀ + V₁)/2, regra do trapézio,
        exata com carga uniforme, quando a cúbica dá a parábola exata); num trecho rígido dentro do pilar ou sem V, a corda."""
        xs, ms, vs = self.x, self.m, self.v
        if not vs or len(vs) != len(xs) or x <= xs[0] + TOL or x >= xs[-1] - TOL:
            return self.valor("m", x, lado)
        esq, dir_ = bisect.bisect_left(xs, x - TOL), bisect.bisect_right(xs, x + TOL) - 1
        if esq <= dir_:                                   # x é um dos pontos
            return self.valor("m", x, lado)
        i = dir_
        h = xs[i + 1] - xs[i]
        m0, m1, v0, v1 = ms[i], ms[i + 1], vs[i], vs[i + 1]
        dm = m1 - m0
        if abs(dm - h * (v0 + v1) / 2.0) > 1e-3 * max(1.0, abs(dm), h * max(abs(v0), abs(v1))):
            return self.valor("m", x, lado)
        t = (x - xs[i]) / h
        h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * m0 + h10 * h * v0 + h01 * m1 + h11 * h * v1

    def problemas(self, comprimento: float) -> list[str]:
        p = []
        n = len(self.x)
        if self.tipo not in TIPOS:
            p.append(f"{self.nome}: tipo «{self.tipo}» desconhecido.")
        if n < 2:
            p.append(f"{self.nome}: pelo menos dois pontos.")
        for serie, rot in ((self.m, "M"), (self.v, "V"), (self.t, "T")):
            if serie and len(serie) != n:
                p.append(f"{self.nome}: {rot} com {len(serie)} valores para {n} pontos.")
        if any(b < a - TOL for a, b in zip(self.x, self.x[1:])):
            p.append(f"{self.nome}: x fora de ordem.")
        if n and (self.x[0] < -TOL or self.x[-1] > comprimento + TOL):
            p.append(f"{self.nome}: x fora da viga (0 a {comprimento:.3f} m).")
        return p


@dataclass(frozen=True)
class Envoltoria:
    x: tuple[float, ...]
    m_max: tuple[float, ...]
    m_min: tuple[float, ...]
    v_max: tuple[float, ...]
    v_min: tuple[float, ...]
    t_abs: tuple[float, ...]


@dataclass(frozen=True)
class EsforcoViga:
    viga_id: str
    origem: str
    diagramas: tuple[DiagramaViga, ...]
    identificacao: str = ""              # de onde veio (arquivo do TQS, rodada do solver, «digitado por …»)
    avisos: tuple[str, ...] = field(default_factory=tuple)

    @property
    def dimensiona(self) -> bool:
        """D-401 (17/11/2026): as três origens dimensionam; a D-282 segurava o SOLVER até as combinações (S.4a)."""
        return self.origem in (DIGITADO, IMPORTADO_TQS, SOLVER)

    def problemas(self, comprimento: float) -> list[str]:
        p = [] if self.origem in ORIGENS else [f"Origem «{self.origem}» desconhecida."]
        if not self.diagramas:
            p.append("Sem diagramas.")
        nomes = [d.nome for d in self.diagramas]
        if len(set(nomes)) != len(nomes):
            p.append("Diagramas com o mesmo nome.")
        for d in self.diagramas:
            p += d.problemas(comprimento)
        return p

    def do_tipo(self, tipo: str) -> list[DiagramaViga]:
        return [d for d in self.diagramas if d.tipo == tipo]

    def envoltoria(self, tipo: str = ELU) -> Envoltoria:
        """Máximos e mínimos de M e V e |T| máximo entre os diagramas do tipo, nos x de todos eles (os dois lados de
        cada salto)."""
        diags = self.do_tipo(tipo)
        if not diags:
            raise ValueError(f"Sem diagramas {tipo}.")
        xs = sorted({x for d in diags for x in d.x})
        pontos: list[tuple[float, str]] = []
        for x in xs:
            pontos += [(x, "esq"), (x, "dir")]
        sx, mmax, mmin, vmax, vmin, tabs = [], [], [], [], [], []
        for x, lado in pontos:
            ms = [d.valor("m", x, lado) for d in diags]
            vs = [d.valor("v", x, lado) for d in diags]
            ts = [abs(d.valor("t", x, lado)) for d in diags]
            linha = (max(ms), min(ms), max(vs), min(vs), max(ts))
            if sx and abs(sx[-1] - x) <= TOL and (mmax[-1], mmin[-1], vmax[-1], vmin[-1], tabs[-1]) == linha:
                continue                                       # sem salto: um ponto só
            sx.append(x)
            for lista, val in zip((mmax, mmin, vmax, vmin, tabs), linha):
                lista.append(val)
        return Envoltoria(tuple(sx), tuple(mmax), tuple(mmin), tuple(vmax), tuple(vmin), tuple(tabs))


def de_tf(diagrama: DiagramaViga, kn_por_tf: float = KN_POR_TF) -> DiagramaViga:
    """Diagrama lido em tf e tf·m (x em m) passado a kN e kN·m na borda (D-17)."""
    f = kn_por_tf
    return DiagramaViga(diagrama.nome, diagrama.tipo, diagrama.x, tuple(f * m for m in diagrama.m),
                        tuple(f * v for v in diagrama.v), tuple(f * t for t in diagrama.t))


def em_verdadeira_grandeza(esforco: EsforcoViga, k: float) -> EsforcoViga:
    """Viga inclinada (D-417): as abscissas dos diagramas da projeção horizontal multiplicadas por k = 1/cos α; os
    valores ficam (o momento num ponto é o mesmo; a cortante vertical ≥ a perpendicular ao eixo, a favor da
    segurança)."""
    from dataclasses import replace
    return replace(esforco, diagramas=tuple(replace(d, x=tuple(x * k for x in d.x)) for d in esforco.diagramas))
