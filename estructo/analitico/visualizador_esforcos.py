"""Visualizador de esforços e deslocamentos em 3D, pórtico e grelha (dado puro, sem Qt). kN, m, rad internos.

Pedido do Eng. Rodrigo (27/11/2026, thread «TQS vs ESTRUCTO»): o visualizador do pórtico espacial e da grelha com a
aparência e a fluidez do TQS. Referência: docs.tqs.com.br, «Visualizador de Esforços e Deslocamentos» (id 396712721,
reformulado na V24), consultado em 27/11/2026 e parafraseado: uma janela só para pórtico e grelha; barra de seleção
com caso ou combinação, pavimento inicial e final e o resultado (esforço, deslocamento, reação); diagramas sobre as
barras com gradiente de cores e legenda, zoom e discretização; por padrão só máximos, mínimos e pontos especiais com
valor, e «mostrar todos» liga o resto.

Daqui saem, para uma combinação (ou um caso como combinação de fator 1, ou uma envoltória do `visualizador_grelha`):
- o diagrama de uma grandeza em cada barra, em 3D: a estação sobre o eixo da barra (`combinacoes.ponto_da_estacao`), o
  valor e a direção em que o diagrama se desenha (um eixo local da barra);
- a deformada: o ponto deslocado de cada estação, com o deslocamento global (translações) do S.4b;
- os extremos e a escala de cores (azul no mínimo, vermelho no máximo, como a legenda do TQS).

Grandezas nos eixos locais da barra (convenção do solver, `ResultadoSnapshot.eixos`): esforços na estação
(N, Vy, Vz, T, My, Mz) de `combinacoes.esforcos_na_estacao`. O diagrama de My e de Vz se desenha na direção do eixo
local z e o de Mz e de Vy na do eixo local y, ou seja, no plano em que o esforço flete a barra; N e T, que não têm
plano próprio, na direção de z. Esta convenção de desenho é hipótese do Estructo (o docs.tqs não fixa a direção):
registrada na D-695. Nenhum valor aqui foi comparado com o TQS: a tela mostra o aviso até o caso comparativo (K.7).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import visualizador_grelha as vg

# chave → (rótulo como no TQS, índice em (N, Vy, Vz, T, My, Mz), eixo local do desenho 1 = y, 2 = z, grandeza física)
GRANDEZAS: dict[str, tuple[str, int, int, str]] = {
    "N": ("Força normal (Fx)", 0, 2, "forca"),
    "Vy": ("Força cortante (Fy)", 1, 1, "forca"),
    "Vz": ("Força cortante (Fz)", 2, 2, "forca"),
    "T": ("Momento torçor (Mx)", 3, 2, "momento"),
    "My": ("Momento fletor (My)", 4, 2, "momento"),
    "Mz": ("Momento fletor (Mz)", 5, 1, "momento"),
    "D": ("Deslocamentos", -1, 0, "comprimento"),
}
AVISO = "Resultados do solver do Estructo: ainda não comparados com o TQS (K.7, CT-D4)."


@dataclass(frozen=True)
class PontoDiagrama:
    t: float                                  # m, do início do trecho deformável
    base: tuple[float, float, float]          # ponto da estação sobre o eixo da barra (global)
    valor: float                              # kN, kN·m ou m (no deslocamento, o módulo da translação)
    direcao: tuple[float, float, float]       # unitário: para onde o diagrama cresce (no deslocamento, a translação/|u|)


@dataclass(frozen=True)
class Diagrama3D:
    barra_id: str
    tipo: str                                 # "pilar", "viga", "laje" (o tipo da barra no visualizador)
    elemento_id: str
    pontos: tuple[PontoDiagrama, ...]

    def desenho(self, escala: float) -> list[tuple[float, float, float]]:
        """A linha do diagrama: base + valor·escala·direção em cada estação (no deslocamento, a deformada)."""
        return [tuple(p.base[k] + p.valor * escala * p.direcao[k] for k in range(3)) for p in self.pontos]


@dataclass
class Cena3D:
    combinacao: str
    grandeza: str
    diagramas: dict[str, Diagrama3D] = field(default_factory=dict)
    maximo: float = 0.0
    minimo: float = 0.0

    def extremos(self) -> tuple[tuple[str, PontoDiagrama] | None, tuple[str, PontoDiagrama] | None]:
        todos = [(b, p) for b, d in self.diagramas.items() for p in d.pontos]
        if not todos:
            return None, None
        return max(todos, key=lambda x: x[1].valor), min(todos, key=lambda x: x[1].valor)

    def escala_automatica(self, diagonal: float, fracao: float = 0.06) -> float:
        """Escala em que o maior valor absoluto vira `fracao` da diagonal do modelo (o «zoom dos diagramas» 1×)."""
        m = max(abs(self.maximo), abs(self.minimo))
        return 0.0 if m <= 0.0 else fracao * diagonal / m


def tipo_da_barra(b: ct.BarraAnalitica, nos: dict[str, ct.NoAnalitico]) -> str:
    """Grelha: o tipo do snapshot; pórtico: pilar se a barra for vertical (mais de 45° com o plano), senão viga."""
    if b.tipo in vg.TIPO_DA_BARRA:
        return vg.TIPO_DA_BARRA[b.tipo]
    ni, nj = nos[b.no_i], nos[b.no_j]
    dz = abs(nj.z - ni.z)
    dh = math.hypot(nj.x - ni.x, nj.y - ni.y)
    return "pilar" if dz > dh else "viga"


class _Avaliador(vg._Avaliador):
    """O do visualizador de grelha, com as seis componentes locais e as três translações globais."""

    def componente(self, c, est, k: int) -> float:
        if isinstance(c, vg.Envoltoria):
            vals = [self.componente(x, est, k) for x in c.combinacoes]
            return (max if c.modo == vg.MAXIMOS else min)(vals) if vals else 0.0
        self._valida(c)
        return sum(f * float(self._caso(caso, est, False)[k]) for caso, f in c.parcelas)

    def translacao(self, c, est) -> tuple[float, float, float]:
        """Translação global (m). Na envoltória, a da combinação de maior módulo na estação."""
        if isinstance(c, vg.Envoltoria):
            vs = [self.translacao(x, est) for x in c.combinacoes] or [(0.0, 0.0, 0.0)]
            return (max if c.modo == vg.MAXIMOS else min)(vs, key=lambda u: math.hypot(*u))
        self._valida(c)
        tot = [0.0, 0.0, 0.0]
        for caso, f in c.parcelas:
            u = self._global(caso, est)
            for k in range(3):
                tot[k] += f * u[k]
        return tuple(tot)

    def _global(self, caso: str, est) -> tuple[float, float, float]:
        """A translação do caso na estação, dos eixos locais (`deslocamento_na_estacao`) para os globais. Barra que o
        cálculo na estação recusa (trecho P1, girada aos eixos principais): interpolação linear dos nós."""
        chave = ("g", caso, est)
        if chave not in self._desl:
            r = self.resultados[caso]
            try:
                ul = self._caso(caso, est, True)
                e = r.eixos[est.barra]
                self._desl[chave] = tuple(sum(float(ul[i]) * e[i][k] for i in range(3)) for k in range(3))
            except ValueError:
                b = next(x for x in self.snap.barras if x.id == est.barra)
                ui = r.deslocamentos.get(b.no_i, (0.0,) * 6)
                uj = r.deslocamentos.get(b.no_j, (0.0,) * 6)
                L = cm._comprimento(self.snap, b) or 1.0
                s = min(1.0, max(0.0, est.x / L))
                self._desl[chave] = tuple(ui[k] + s * (uj[k] - ui[k]) for k in range(3))
        return self._desl[chave]


# filtro «barras numa direção» (pedido de 27/11/2026 18h58): X, Y global, vertical (Z) ou as outras. Uma barra é da
# direção se o ângulo entre ela e o eixo global for de até TOLERANCIA_DIRECAO graus (hipótese do Estructo, D-695 item 6).
DIRECOES: dict[str, str] = {"X": "Direção X", "Y": "Direção Y", "Z": "Verticais", "outras": "Inclinadas e outras"}
TOLERANCIA_DIRECAO = 5.0


def direcao(a, b, tolerancia: float = TOLERANCIA_DIRECAO) -> str:
    """A direção da barra de `a` a `b` (pontos globais): "X", "Y", "Z" ou "outras" (o cosseno diretor com o eixo
    global, em módulo, de pelo menos cos(tolerância))."""
    d = [float(b[k]) - float(a[k]) for k in range(3)]
    n = math.sqrt(sum(x * x for x in d))
    if n == 0.0:
        return "outras"
    limite = math.cos(math.radians(tolerancia))
    for k, nome in ((2, "Z"), (0, "X"), (1, "Y")):
        if abs(d[k]) / n >= limite:
            return nome
    return "outras"


def _unitario(v) -> tuple[float, float, float]:
    n = math.sqrt(sum(x * x for x in v))
    return (0.0, 0.0, 1.0) if n == 0.0 else tuple(x / n for x in v)


def cena(snap: ct.AnalysisSnapshot, resultados, c, grandeza: str, divisoes: int = 4,
         tipos=("pilar", "viga", "laje"), barras: set[str] | None = None, direcoes=None) -> Cena3D:
    """Os diagramas 3D de `grandeza` nas barras dos `tipos` pedidos (e, se dado, só nas `barras`: o filtro do
    pavimento inicial e final e a cerca) e, se dadas, só nas `direcoes` (chaves de DIRECOES). `c`: combinação, caso
    (`vg.combinacao_do_caso`) ou `vg.Envoltoria`."""
    if grandeza not in GRANDEZAS:
        raise ValueError(f"grandeza desconhecida: {grandeza} (use {', '.join(GRANDEZAS)})")
    _rot, k, eixo, _fis = GRANDEZAS[grandeza]
    nos = {n.id: n for n in snap.nos}
    sc = Cena3D(c.nome, grandeza)
    av = _Avaliador(snap, resultados)
    algum = next(iter(resultados.values()), None)
    for b in snap.barras:
        if b.tipo == "elo_rigido" or (barras is not None and b.id not in barras):
            continue
        tipo = tipo_da_barra(b, nos)
        if tipo not in tipos:
            continue
        if direcoes is not None:
            ni, nj = nos[b.no_i], nos[b.no_j]
            if direcao((ni.x, ni.y, ni.z), (nj.x, nj.y, nj.z)) not in direcoes:
                continue
        eixos = algum.eixos.get(b.id) if algum is not None else None
        if eixos is None:
            continue
        el = next((o.elemento_id for o in b.origem if o.papel == "barra"), b.origem[0].elemento_id if b.origem else "")
        pts = []
        for est in cm.estacoes(snap, b.id, divisoes):
            base = tuple(float(x) for x in cm.ponto_da_estacao(snap, est))
            if k < 0:
                u = av.translacao(c, est)
                pts.append(PontoDiagrama(est.x, base, math.sqrt(sum(x * x for x in u)), _unitario(u)))
            else:
                pts.append(PontoDiagrama(est.x, base, av.componente(c, est, k), _unitario(eixos[eixo])))
        sc.diagramas[b.id] = Diagrama3D(b.id, tipo, el, tuple(pts))
    vals = [p.valor for d in sc.diagramas.values() for p in d.pontos]
    sc.maximo, sc.minimo = (max(vals), min(vals)) if vals else (0.0, 0.0)
    return sc


def barras_entre_pavimentos(snap: ct.AnalysisSnapshot, z_inicial: float, z_final: float,
                            tolerancia: float = 0.01) -> set[str]:
    """As barras com as duas pontas entre as cotas (m) do pavimento inicial e do final, inclusive: o filtro «Piso
    inicial / Piso final» do TQS. Um lance de pilar entra se estiver entre os dois pisos."""
    z0, z1 = min(z_inicial, z_final) - tolerancia, max(z_inicial, z_final) + tolerancia
    nos = {n.id: n for n in snap.nos}
    return {b.id for b in snap.barras if z0 <= nos[b.no_i].z <= z1 and z0 <= nos[b.no_j].z <= z1}


# escala de cores da legenda do TQS (do mínimo ao máximo): azul, ciano, verde, amarelo, vermelho
PARADAS = ((0.0, (0.0, 0.0, 1.0)), (0.25, (0.0, 1.0, 1.0)), (0.5, (0.0, 1.0, 0.0)), (0.75, (1.0, 1.0, 0.0)),
           (1.0, (1.0, 0.0, 0.0)))


def cor(valor: float, minimo: float, maximo: float) -> tuple[float, float, float]:
    """Cor RGB (0–1) do valor na escala min→max; faixa nula dá a cor do meio."""
    if maximo <= minimo:
        return PARADAS[2][1]
    s = min(1.0, max(0.0, (valor - minimo) / (maximo - minimo)))
    for (s0, c0), (s1, c1) in zip(PARADAS, PARADAS[1:]):
        if s <= s1:
            f = 0.0 if s1 == s0 else (s - s0) / (s1 - s0)
            return tuple(a + f * (b - a) for a, b in zip(c0, c1))
    return PARADAS[-1][1]
