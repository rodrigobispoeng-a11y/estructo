"""Flechas da grelha do pavimento: vigas e lajes numa só grelha não linear (pedido do Eng. Rodrigo, 28/11/2026: «Na
grelha do pavimento, adicione um botão para verificação das flechas em lajes e vigas», «vista em planta ou
perspectiva, com isolinhas e escala de cor», «deformada nas lajes»). Sem Qt; kN, m.

- Uma grelha não linear (S.4c, `els_grelha.resolver`, rigidez de Branson por barra, NBR 6118:2023 17.3.2.1.1) na
  combinação quase permanente, com a armadura real das vigas dimensionadas (`servico.armaduras_da_grelha`) e a taxa
  mínima do critério nas lajes e nas vigas sem armação (hipótese conservadora da D-189).
- Vigas: a flecha de cada vão pelo motor das vigas (`servico.flechas`, D-287/D-290), a mesma da Central das vigas.
- Verificações da Tabela 13.3 (pedido de 28/11 17h07: «flechas de acordo com combinações típicas para verificação de
  flechas»), cada uma uma resolução linear com a rigidez de Branson da quase permanente fixa (D-724):
  * aceitabilidade visual, ℓ/250: (1 + αf)·QP (flecha total);
  * vibrações sentidas no piso, ℓ/350: só as cargas acidentais, com ψ1 (combinação frequente), imediata;
  * alvenarias (efeitos em elementos não estruturais), ℓ/500 e 10 mm: o que acontece após a construção da parede,
    (1 + αf)·QP − a imediata do peso próprio (caso PP), que já agiu na desforma.
  Nas vigas, a visual é a do motor das vigas (`servico.flechas`, D-287/D-290, com ρ′); as outras são a maior flecha
  do campo no vão (absoluta ou relativa à corda dos apoios), contra o limite da tabela.
- Lajes (D-724, hipóteses conservadoras até o Eng. Rodrigo confirmar):
  * flecha imediata ai = o maior deslocamento vertical (para baixo) dos nós da grelha da laje, absoluto: inclui a
    flecha das vigas do contorno, como o deslocamento que o usuário vê na laje;
  * flecha total at = ai·(1 + αf), αf = (ξ(t∞) − ξ(t0))/(1 + 50ρ′) (17.3.2.1.2), sem t0 (ξ(t0) = 0) e sem armadura de
    compressão (ρ′ = 0): αf = 2;
  * limite ℓ/250 (Tabela 13.3, aceitabilidade sensorial), com ℓ o menor vão da laje = a menor largura do contorno
    (largura mínima do polígono, pelas direções dos lados);
  * laje em balanço (nota da Tabela 13.3: ℓ = 2 × o comprimento do balanço): a laje cujos lados apoiados em viga não
    formam nenhum par de lados opostos (apoiada num lado só, ou em dois lados vizinhos); lado apoiado = metade ou mais
    dele com uma barra de viga da grelha paralela (até 5°) a até `TOL_APOIO` do lado. Com apoio em muro ou pilar a
    mais de meia largura desses lados, a laje vence o vão e não é balanço. ℓ = 2 × a largura mínima.
- Campo para a vista: os nós da grelha com w (m, para baixo positivo) e, por laje, a malha de triângulos que cobre o
  contorno com w interpolado linearmente dos nós da laje (`campo_da_laje`), para a escala de cor e as isolinhas.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from estructo.analitico import steel_deck_por_ocorrencia as sdo
from estructo.fundacoes.blocos import cargas as cb
from estructo.geometria import poligonos as pg
from estructo.modelo import pavimento_tipo as pt
from estructo.vigas import els
from estructo.geometria.basicas import ponto_no_poligono as dentro

LIMITE_LAJE = 250                      # ℓ/250, NBR 6118:2023 Tabela 13.3 (aceitabilidade sensorial, visual)
PASSO_CAMPO = 0.10                     # m, malha do campo de cores dentro da laje
TOL = 1e-9
TOL_APOIO = 0.30                       # m, do eixo da viga ao lado da laje (meia largura de viga e folga)
XI_INFINITO = 2.0                      # ξ(t) = 2 para t ≥ 70 meses (NBR 6118:2023 17.3.2.1.2)


@dataclass(frozen=True)
class FlechaLaje:
    laje_id: str
    nome: str
    vao: float                         # m, menor vão (largura mínima do contorno)
    ai: float                          # m, maior w do campo da verificação nos nós da laje
    ponto: tuple[float, float]         # m, onde está
    alpha_f: float                     # fluência ainda a somar (0 quando o campo já a inclui)
    lim: float                         # m
    lim_den: int = LIMITE_LAJE
    balanco: bool = False

    @property
    def at(self) -> float:
        return self.ai * (1.0 + self.alpha_f)

    @property
    def ok(self) -> bool:
        return self.at <= self.lim + TOL


@dataclass(frozen=True)
class FlechaVigaVao:
    viga_id: str
    nome: str
    vao: int
    flecha: object                     # `servico.FlechaVao` do campo da verificação
    valor: float | None = None         # m, o que se compara (None: a flecha total `flecha.a_verif`)

    @property
    def at(self) -> float:
        return self.flecha.a_verif if self.valor is None else self.valor

    @property
    def lim(self) -> float:
        return self.flecha.lim

    @property
    def ok(self) -> bool:
        return self.at <= self.lim + TOL


# Tabela 13.3 da NBR 6118:2023 (deslocamentos-limite) — as verificações do botão «Flechas» (D-724):
# chave → (título, limite ℓ/n, o que entra no campo)
VERIFICACOES = {
    "visual": ("Aceitabilidade visual", 250, "flecha total: quase permanente com a fluência, (1 + αf)·QP"),
    "vibracao": ("Vibrações no piso", 350, "imediata das cargas acidentais da combinação frequente, ψ1·Q"),
    "alvenaria": ("Alvenarias", 500, "após a construção da parede: (1 + αf)·QP − imediata do peso próprio; ≤ 10 mm"),
}


@dataclass
class Verificacao:
    chave: str
    titulo: str
    lim_den: int
    descricao: str
    combinacao: str
    w: dict[str, float]
    lajes: list[FlechaLaje] = field(default_factory=list)
    vigas: list[FlechaVigaVao] = field(default_factory=list)
    campos: dict[str, tuple] = field(default_factory=dict)


@dataclass
class FlechasGrelha:
    """As flechas do pavimento nas verificações da Tabela 13.3; `atual` escolhe a mostrada (`w`, `lajes`, `vigas`,
    `campos` e o máximo são os dela)."""
    pavimento_id: str
    nos: dict[str, tuple[float, float, float]]           # nó → (x, y, z)
    barras: list[tuple[str, str, str, str]]              # (tipo, elemento, nó i, nó j)
    verificacoes: dict[str, Verificacao] = field(default_factory=dict)
    atual: str = "visual"
    avisos: list[str] = field(default_factory=list)
    # D-729: o processamento da grelha usado (para a curva carga × flecha do painel, sem refazer as vigas)
    processamento: object = field(default=None, repr=False, compare=False)

    @property
    def verificacao(self) -> Verificacao:
        return self.verificacoes[self.atual]

    @property
    def combinacao(self) -> str:
        return self.verificacao.combinacao

    @property
    def w(self) -> dict[str, float]:
        return self.verificacao.w

    @property
    def lajes(self) -> list[FlechaLaje]:
        return self.verificacao.lajes

    @property
    def vigas(self) -> list[FlechaVigaVao]:
        return self.verificacao.vigas

    @property
    def campos(self) -> dict:
        return self.verificacao.campos

    @property
    def maximo(self) -> float:
        return max(self.w.values(), default=0.0)

    @property
    def minimo(self) -> float:
        return min(self.w.values(), default=0.0)

    def ponto_maximo(self) -> tuple[str, float] | None:
        """(nó, w) do maior deslocamento da verificação mostrada."""
        if not self.w:
            return None
        n = max(self.w, key=self.w.get)
        return n, self.w[n]


def alpha_f(t0: float | None = None, rho_c: float = 0.0) -> float:
    """αf = Δξ/(1 + 50ρ′), NBR 6118:2023 17.3.2.1.2; sem t0, ξ(t0) = 0 (conservador, D-290)."""
    x0 = 0.0 if t0 is None else els.xi(t0)
    return (XI_INFINITO - x0) / (1.0 + 50.0 * rho_c)


def largura_minima(contorno) -> float:
    """m: a menor largura do polígono convexo que o envolve (calibre giratório pelas direções dos lados): o menor vão
    da laje retangular, também girada."""
    pts = [tuple(map(float, p)) for p in contorno]
    if len(pts) < 3:
        return 0.0
    melhor = math.inf
    n = len(pts)
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        lado = math.hypot(dx, dy)
        if lado < TOL:
            continue
        nx, ny = -dy / lado, dx / lado
        proj = [(x - x0) * nx + (y - y0) * ny for x, y in pts]
        melhor = min(melhor, max(proj) - min(proj))
    return 0.0 if melhor is math.inf else melhor


def campo_da_laje(contorno, nos_w: list[tuple[float, float, float]], passo: float = PASSO_CAMPO) -> tuple:
    """(pontos [(x, y, w)], triângulos) cobrindo o contorno: malha regular de passo `passo` (dois triângulos por
    célula com o centro dentro do contorno), w interpolado linearmente dos nós da laje (Delaunay dos nós; fora do
    fecho, o nó mais próximo)."""
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    cont = [tuple(map(float, p)) for p in contorno]
    if len(cont) < 3 or not nos_w:
        return [], []
    xy = np.array([(x, y) for x, y, _w in nos_w])
    w = np.array([v for _x, _y, v in nos_w])
    perto = NearestNDInterpolator(xy, w)
    linear = LinearNDInterpolator(xy, w) if len(nos_w) >= 3 else None
    xs0, xs1 = min(p[0] for p in cont), max(p[0] for p in cont)
    ys0, ys1 = min(p[1] for p in cont), max(p[1] for p in cont)
    nx = max(math.ceil((xs1 - xs0) / passo - 1e-9), 1)
    ny = max(math.ceil((ys1 - ys0) / passo - 1e-9), 1)
    gx = np.linspace(xs0, xs1, nx + 1)
    gy = np.linspace(ys0, ys1, ny + 1)
    indice: dict[tuple[int, int], int] = {}
    pontos: list[tuple[float, float]] = []
    tri: list[tuple[int, int, int]] = []

    def no(i, j):
        if (i, j) not in indice:
            indice[(i, j)] = len(pontos)
            pontos.append((float(gx[i]), float(gy[j])))
        return indice[(i, j)]
    for i in range(nx):
        for j in range(ny):
            centro = ((gx[i] + gx[i + 1]) / 2, (gy[j] + gy[j + 1]) / 2)
            if not dentro(centro, cont):
                continue
            a, b, c, d = no(i, j), no(i + 1, j), no(i + 1, j + 1), no(i, j + 1)
            tri += [(a, b, c), (a, c, d)]
    if not pontos:
        return [], []
    p = np.array(pontos)
    v = linear(p) if linear is not None else np.full(len(p), np.nan)
    v = np.where(np.isnan(v), perto(p), v)
    return [(float(x), float(y), float(z)) for (x, y), z in zip(pontos, v)], tri


def _coberto(a, b, segmentos) -> float:
    """Fração do lado a–b com barra de viga paralela (até 5°) a até TOL_APOIO dele."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    lado = math.hypot(dx, dy)
    if lado < TOL:
        return 0.0
    ux, uy = dx / lado, dy / lado
    trechos = []
    for (px, py), (qx, qy) in segmentos:
        sx, sy = qx - px, qy - py
        comp = math.hypot(sx, sy)
        if comp < TOL or abs(ux * sy - uy * sx) / comp > math.sin(math.radians(5)):
            continue
        if max(abs((px - ax) * uy - (py - ay) * ux), abs((qx - ax) * uy - (qy - ay) * ux)) > TOL_APOIO:
            continue
        t0, t1 = sorted(((px - ax) * ux + (py - ay) * uy, (qx - ax) * ux + (qy - ay) * uy))
        t0, t1 = max(t0, 0.0), min(t1, lado)
        if t1 > t0:
            trechos.append((t0, t1))
    total, fim = 0.0, 0.0
    for t0, t1 in sorted(trechos):
        t0 = max(t0, fim)
        if t1 > t0:
            total, fim = total + t1 - t0, t1
    return total / lado


def em_balanco(contorno, segmentos, apoios=()) -> bool:
    """A laje em balanço (D-724): sem nenhum par de lados opostos (paralelos e distintos) apoiados em viga, nem apoio em
    muro ou pilar (`apoios`, pontos em planta) a mais de meia largura da laje dos lados apoiados."""
    pts = [tuple(map(float, p)) for p in contorno]
    n = len(pts)
    apoiados = [(pts[k], pts[(k + 1) % n]) for k in range(n) if _coberto(pts[k], pts[(k + 1) % n], segmentos) >= 0.5]
    if not apoiados:
        return False                        # sem viga nenhuma (laje lisa, sobre pilares): não é balanço
    for i, (a, b) in enumerate(apoiados):
        for c, d in apoiados[i + 1:]:
            u = (b[0] - a[0], b[1] - a[1])
            v = (d[0] - c[0], d[1] - c[1])
            if abs(u[0] * v[1] - u[1] * v[0]) <= math.sin(math.radians(5)) * math.hypot(*u) * math.hypot(*v):
                return False
    longe = largura_minima(contorno) / 2.0
    return not any(min(pg.distancia_ponto_segmento(p, a, b) for a, b in apoiados) > longe for p in apoios)


def flechas_das_lajes(pavimento, w: dict[str, float], nos: dict, nos_da_laje: dict[str, set],
                      t0: float | None = None, segmentos_vigas=(), lim_den: int = LIMITE_LAJE,
                      com_fluencia: bool = True, nos_apoiados=frozenset()) -> tuple[list[FlechaLaje], dict]:
    """(flechas das lajes, campos para a vista) pelas regras do cabeçalho (D-724). `segmentos_vigas`: as barras de
    viga da grelha em planta ((x, y), (x, y)), para reconhecer a laje em balanço, com `nos_apoiados`, os nós com apoio
    em muro ou pilar. `lim_den`: ℓ/n da Tabela 13.3 (500 com o teto de 10 mm); `com_fluencia`: o campo é o imediato
    da quase permanente e a fluência se soma aqui.
    """
    af = alpha_f(t0) if com_fluencia else 0.0
    lajes, campos = [], {}
    for laje in getattr(pavimento, "lajes", []):
        ids = [n for n in nos_da_laje.get(laje.id, ()) if n in w]
        if not ids or len(laje.contorno) < 3:
            continue
        mais = max(ids, key=lambda n: w[n])
        vao = largura_minima(laje.contorno)
        balanco = em_balanco(laje.contorno, segmentos_vigas, [nos[n][:2] for n in ids if n in nos_apoiados])
        lim = els.limite_flecha((2.0 if balanco else 1.0) * vao * 100.0, lim_den) / 100.0   # a função é em cm
        lajes.append(FlechaLaje(laje.id, laje.nome, vao, max(w[mais], 0.0), (nos[mais][0], nos[mais][1]), af, lim,
                                lim_den, balanco))
        campos[laje.id] = campo_da_laje(laje.contorno, [(nos[n][0], nos[n][1], w[n]) for n in ids])
    return lajes, campos


def _combinacao(nome: str, finalidade: str, parcelas) -> object:
    from estructo.analitico import combinacoes as cm
    return cm.CombinacaoAnalise(nome, finalidade, tuple((c, f) for c, f in parcelas if abs(f) > TOL),
                                "flechas da grelha (D-724)")


def combinacoes_das_verificacoes(combinacoes, tipos: dict, t0: float | None = None, projeto=None, edificio=None) -> dict:
    """{chave: combinação} das verificações (D-724), pelas combinações de serviço da grelha (`tipos`: caso → tipo):
    visual = (1 + αf)·QP; vibração = só as parcelas variáveis da frequente (ψ1·Q); alvenaria = (1 + αf)·QP menos o
    peso próprio (caso «PP»), que já agiu quando a parede foi feita. Todas as cargas × `hp.fator_modulo_servico` (D-2603)."""
    from estructo.lajes import hiperestatico as hp   # LP.4c: flecha com as forças de alívio
    qp = hp.qp_de_flecha(combinacoes, projeto, edificio)
    fe = 1.0 if projeto is None else hp.fator_modulo_servico(projeto, edificio)
    if qp is None:
        raise ValueError("a grelha não tem combinação quase permanente para a flecha")
    freq = sdo.na_ocorrencia_de(next((c for c in combinacoes if c.finalidade == cb.FREQUENTE), qp), qp)           # D-4228
    k = 1.0 + alpha_f(t0)
    saida = {"visual": _combinacao(f"(1+αf)·{qp.nome}", cb.QUASE_PERMANENTE, [(c, k * f) for c, f in qp.parcelas]),
             "vibracao": _combinacao(f"ψ1·Q de {freq.nome}", cb.QUASE_PERMANENTE,
                                     [(c, fe * f) for c, f in freq.parcelas if tipos.get(c) == cb.VARIAVEL]),
             "alvenaria": _combinacao(f"(1+αf)·{qp.nome} − PP", cb.QUASE_PERMANENTE,
                                      [(c, k * f - (fe if c == "PP" else 0.0)) for c, f in qp.parcelas])}
    return saida


def diferenca_de_resultados(a, b):
    """O resultado `a` − `b` campo a campo (deslocamentos, reações, esforços e GL locais), para a alvenaria com a
    fluência na grelha (D-729): o longo prazo menos o peso próprio imediato, que já agiu quando a parede foi feita."""
    from dataclasses import replace

    def menos(da, db):
        return {k: tuple(x - y for x, y in zip(v, db[k])) if k in db else v for k, v in da.items()}
    return replace(a, caso=f"{a.caso} − {b.caso}", deslocamentos=menos(a.deslocamentos, b.deslocamentos),
                   reacoes=menos(a.reacoes, b.reacoes), esforcos=menos(a.esforcos, b.esforcos),
                   locais=menos(a.locais, b.locais))


def diferenca_de_deformadas(a, b, combinacao: str):
    """A deformada `a` − `b` da mesma viga, estação a estação. Cada uma já vem com a parcela da carga no vão do seu caso
    (`servico.deformada_da_viga`), que os deslocamentos dos nós de `diferenca_de_resultados` não trazem."""
    from dataclasses import replace
    if a.s != b.s:
        raise ValueError(f"{a.viga_id}: estações diferentes entre o longo prazo e o peso próprio")
    return replace(a, combinacao=combinacao, w=tuple(x - y for x, y in zip(a.w, b.w)))


def calcular(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, proc=None) -> FlechasGrelha:
    """As flechas do pavimento (ver o cabeçalho). `proc`: o `vigas.processamento.ProcessamentoGrelha` com as vigas já
    dimensionadas (o do processamento global); sem ele, a grelha é dimensionada aqui, sem a flecha viga a viga.
    A rigidez (Branson) é a da quase permanente (S.4c); com ela fixa, cada verificação é uma resolução linear da sua
    combinação (`combinacoes_das_verificacoes`)."""
    from dataclasses import replace

    from estructo.analitico import els_grelha as eg
    from estructo.analitico.solver import snapshot as ss
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    from estructo.lajes import flecha_diferida as fd
    from estructo.vigas import processamento as pr
    from estructo.vigas import servico as sv
    if proc is None:
        proc = pr.processar_pavimento(projeto, edificio, pavimento_id, ocorrencia, servico=False)
    from estructo.lajes import hiperestatico as hp   # LP.4c: flecha com as forças de alívio
    from estructo.analitico import carga_concentrada_piso as ccp
    proc = ccp.na_flecha(projeto, edificio, proc, [(v.viga_id, v.armacao, v.dimensionamento, v.entrada) for v in proc.vigas.values() if v.entrada], ocorrencia)
    variantes = hp.variantes_de_flecha(proc.combinacoes)                  # TR.2 (D-2742)
    if len(variantes) > 1:
        partes = []
        for v in variantes:
            p = copy.copy(proc)
            p.combinacoes = v
            partes.append(calcular(projeto, edificio, pavimento_id, ocorrencia, p))
        return _envoltoria(partes, proc)
    qp = hp.qp_de_flecha(proc.combinacoes, projeto, edificio)
    if qp is None:
        raise ValueError("a grelha não tem combinação quase permanente para a flecha")
    armaduras, avisos = {}, []
    fe = hp.fator_modulo_servico(projeto, edificio)
    if fe != 1.0:
        avisos.append("flechas com o módulo do concreto em tf/m² a 10 kN por tf, 1,9 % menor que o da 8.2.8 (critério "
                      "«servico_modulo_tf_tqs», D-2603)")
    for vp in proc.vigas.values():
        if vp.ok and vp.armacao is not None:
            try:
                armaduras.update(sv.armaduras_da_grelha(proc.snapshot, vp.viga_id, vp.armacao, vp.dimensionamento,
                                                        ocorrencia=ocorrencia))
            except (ValueError, KeyError) as erro:
                avisos.append(f"{vp.nome}: sem a armadura real na grelha ({erro}); taxa mínima")
        else:
            avisos.append(f"{vp.nome}: não dimensionada; flecha com a taxa mínima da grelha")
    # D-729: o motor do #728 (L.6c/L.6j): o aço real das lajes ao lado do das vigas e o método do critério
    # `grelha_nl_metodo` (o do TQS, D-2605); laje que não processa fica na taxa mínima (aviso no proc)
    armaduras = {**pr.armaduras_das_lajes(proc, projeto, edificio, ocorrencia), **armaduras}
    dif = fd.diferida_pelos_criterios(projeto, edificio)
    longo, texto_phi = pr._longo_prazo(proc.snapshot, qp, projeto, edificio, armaduras)
    # AT.2 (D-2241): no método do TQS, a grelha das parcelas em ordem já dá a imediata (a última etapa)
    nl = longo.final if isinstance(longo, pr.LongoPorParcelas) else \
        eg.resolver_pelo_criterio(proc.snapshot, qp, projeto, edificio, armaduras)
    if isinstance(longo, pr.LongoPorParcelas):
        avisos.append(f"flecha diferida com {texto_phi}: visual = imediata + parte diferida; alvenaria = visual − "
                      "peso próprio imediato")
    elif longo is not None:
        avisos.append(f"flecha diferida pela fluência na grelha (módulo efetivo, {texto_phi.replace('.', ',')}, "
                      "D-823): visual = grelha do longo prazo; alvenaria = visual − peso próprio imediato")
    snap = nl.snapshot
    tipos_barra = {"grelha_viga": "viga", "grelha_laje": "laje"}
    barras = [(tipos_barra[b.tipo], b.origem[0].elemento_id if b.origem else "", b.no_i, b.no_j)
              for b in snap.barras if b.tipo in tipos_barra]
    usados = {n for _t, _e, i, j in barras for n in (i, j)}
    nos = {n.id: (n.x, n.y, n.z) for n in snap.nos if n.id in usados}
    nos_da_laje: dict[str, set] = {}
    for t, e, i, j in barras:
        if t == "laje":
            nos_da_laje.setdefault(e, set()).update((i, j))
    segmentos = [((nos[i][0], nos[i][1]), (nos[j][0], nos[j][1])) for t, _e, i, j in barras if t == "viga"]
    pav = copy.copy(next(p for p in edificio.pavimentos if p.id == pavimento_id))
    pav.lajes = [pt.ler(laje, pavimento_id, ocorrencia) for laje in pav.lajes]      # o contorno desta ocorrência
    apoiados = frozenset(v.no for v in snap.vinculos)
    tipos = tipos_dos_casos(proc.snapshot)
    if not any(c == "PP" for c, _f in qp.parcelas):
        avisos.append("sem o caso PP: a flecha das alvenarias não desconta o peso próprio (a favor da segurança)")
    deformadas_qp, longas = {}, {}
    for vp in proc.vigas.values():
        if vp.entrada is not None:
            try:
                f = sv.flechas(sv.deformada_da_viga(nl, vp.viga_id, ocorrencia=ocorrencia), vp.entrada,
                               t0=dif.t0_meses)
                if longo is not None:
                    longas[vp.viga_id] = pr.deformada_longa(longo, vp.viga_id, ocorrencia=ocorrencia)
                    f = pr._diferida_da_grelha(f, sv.flechas(longas[vp.viga_id], vp.entrada), texto_phi)
                deformadas_qp[vp.viga_id] = f
            except (ValueError, KeyError, RuntimeError) as erro:
                avisos.append(f"{vp.nome}: flecha não calculada ({erro})")
    fl = FlechasGrelha(pavimento_id, nos, barras, avisos=avisos + list(nl.avisos), processamento=proc)
    combs = combinacoes_das_verificacoes(proc.combinacoes, tipos, t0=dif.t0_meses, projeto=projeto, edificio=edificio)
    if longo is not None:                         # D-729: sem o (1 + αf); a visual é a grelha do longo prazo
        combs["visual"] = replace(qp, nome=f"{qp.nome} (fluência)")
        combs["alvenaria"] = _combinacao(f"{qp.nome} (fluência) − PP", cb.QUASE_PERMANENTE,
                                         [("PP", fe)] if any(c == "PP" for c, _f in qp.parcelas) else [])
    for chave, comb in combs.items():
        titulo, den, descricao = VERIFICACOES[chave]
        sk = eg._caso_da_combinacao(proc.snapshot, comb)
        sk = replace(sk, barras=snap.barras)          # a rigidez de Branson da quase permanente, fixa
        if longo is not None and chave == "visual":
            sk, res = longo.snapshot, longo.resultado
        elif longo is not None and chave == "alvenaria" and comb.parcelas and eg.como_o_tqs(projeto, edificio):
            # D-2605: o peso próprio só, pelos incrementos dele. Com a rigidez do fim da quase permanente ele sairia maior do
            # que a flecha que havia quando a parede foi feita, e a das alvenarias menor
            proprio = eg.resolver_incrementos_tqs(proc.snapshot, comb, projeto, edificio, armaduras)[-1]
            sk, res = proprio.snapshot, proprio.resultado
        else:
            res = ss.resolver_snapshot(sk, comb.nome)
        nl_k = replace(nl, combinacao=comb, snapshot=sk, resultado=res)     # na alvenaria com longo prazo, o peso próprio
        menos_proprio = longo is not None and chave == "alvenaria"
        if menos_proprio:                             # o peso próprio já agiu quando a parede foi feita
            res = diferenca_de_resultados(longo.resultado, res)
        w = {n: -float(res.deslocamentos[n][2]) for n in nos if n in res.deslocamentos}
        lajes, campos = flechas_das_lajes(pav, w, nos, nos_da_laje, segmentos_vigas=segmentos, lim_den=den,
                                          com_fluencia=False, nos_apoiados=apoiados)
        vigas = []
        for vp in proc.vigas.values():
            if vp.viga_id not in deformadas_qp:
                continue
            if chave == "visual":                     # o motor das vigas (D-287), com a ρ′ e a contraflecha dele
                vigas += [FlechaVigaVao(vp.viga_id, vp.nome, f.indice, f) for f in deformadas_qp[vp.viga_id]]
                continue
            try:
                deformada = sv.deformada_da_viga(nl_k, vp.viga_id, ocorrencia=ocorrencia,
                                                 estacoes_de=longo.snapshot if menos_proprio else None)
                if menos_proprio:
                    deformada = diferenca_de_deformadas(longas[vp.viga_id], deformada, comb.nome)
                for f in sv.flechas(deformada, vp.entrada, lim_den=den):
                    vigas.append(FlechaVigaVao(vp.viga_id, vp.nome, f.indice, f, f.ai))
            except (ValueError, KeyError, RuntimeError) as erro:
                fl.avisos.append(f"{vp.nome} ({titulo}): flecha não calculada ({erro})")
        fl.verificacoes[chave] = Verificacao(chave, titulo, den, descricao, comb.nome, w, lajes, vigas, campos)
    return fl


def _envoltoria(partes: list, proc) -> FlechasGrelha:
    """TR.2 (D-2742): as flechas de cada quase permanente (uma por caso de temperatura) numa só: em cada verificação, a
    pior de cada laje e de cada vão de viga; o campo desenhado (`w`) é o da combinação com a maior relação flecha/limite
    entre as lajes, e o de cada laje (`campos`) é o da combinação que a governa."""
    from dataclasses import replace
    saida = replace(partes[0], verificacoes={}, processamento=proc,
                    avisos=list(dict.fromkeys(a for p in partes for a in p.avisos)))
    for chave in partes[0].verificacoes:
        vs = [p.verificacoes[chave] for p in partes]
        uso = [max((f.at / f.lim for f in v.lajes if f.lim), default=max(v.w.values(), default=0.0)) for v in vs]
        rege = vs[uso.index(max(uso))]
        lajes, campos = [], {}
        for iguais in zip(*(v.lajes for v in vs)):
            k = max(range(len(vs)), key=lambda i: iguais[i].at)
            lajes.append(iguais[k])
            campos[iguais[k].laje_id] = vs[k].campos[iguais[k].laje_id]
        vigas = [max(iguais, key=lambda f: f.at) for iguais in zip(*(v.vigas for v in vs))]
        saida.verificacoes[chave] = replace(rege, lajes=lajes, vigas=vigas, campos=campos)
    saida.avisos.append(f"flecha: a pior de {len(partes)} combinações quase permanentes, uma por caso de temperatura, posição da carga concentrada ou ocorrência do piso")
    return saida


def linha_entre_pontos(fl: FlechasGrelha, a, b, n: int = 200, chave: str | None = None) -> dict:
    """Reta entre dois pontos da planta (pedido do Eng. Rodrigo, 28/11/2026): o campo da verificação mostrada ao longo
    dela (interpolação linear dos nós da grelha e da malha das lajes), a distorção |wb − wa|/L e a flecha relativa à
    corda, a maior |w(s) − (wa + (wb − wa)·s/L)|, com a posição. Fora da grelha, o nó mais próximo. `chave`: a
    verificação (None = a mostrada)."""
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    vf = fl.verificacoes[chave] if chave else fl.verificacao
    pts = [(x, y, vf.w[k]) for k, (x, y, _z) in fl.nos.items() if k in vf.w]
    for p, _t in vf.campos.values():
        pts += p
    xy = np.array([(x, y) for x, y, _w in pts])
    w = np.array([v for _x, _y, v in pts])
    perto = NearestNDInterpolator(xy, w)
    linear = LinearNDInterpolator(xy, w)
    L = math.dist(a, b)
    ts = np.linspace(0.0, 1.0, n + 1)
    q = np.array([(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])) for t in ts])
    v = linear(q)
    v = np.where(np.isnan(v), perto(q), v)
    wa, wb = float(v[0]), float(v[-1])
    rel = v - (wa + (wb - wa) * ts)
    k = int(np.argmax(np.abs(rel)))
    return {"a": tuple(a), "b": tuple(b), "L": L, "wa": wa, "wb": wb,
            "distorcao": abs(wb - wa) / L if L > TOL else 0.0, "flecha_relativa": float(abs(rel[k])),
            "s_max": float(ts[k] * L), "s": [float(t * L) for t in ts], "w": [float(x) for x in v]}


# ---------------------------------------------------------------------------------------------------------------------
# Alinhamentos de alvenaria (pedido do Eng. Rodrigo, 28/11/2026: «Habilite a opção de indicar os alinhamentos de
# alvenaria»). A verificação «Alvenarias» da Tabela 13.3 vale onde há parede: a flecha relativa ao longo da parede, não
# o máximo da laje. Hipóteses (D-724, item 5): cada trecho reto da parede é um vão de ℓ = o comprimento do trecho; a
# flecha relativa à corda dos extremos ≤ min(ℓ/500, 10 mm) e a distorção |wb − wa|/ℓ ≤ θ = 0,0017 rad (a rotação-limite
# da mesma linha da tabela), as duas no campo da verificação das alvenarias.
LIMITE_ALVENARIA = 500                  # ℓ/500 (NBR 6118:2023, Tabela 13.3, paredes de alvenaria)
LIMITE_ALVENARIA_ABS = 0.010            # m, 10 mm (mesma linha)
ROTACAO_ALVENARIA = 0.0017              # rad (mesma linha)
MODELO, INDICADO = "modelo", "indicado"


@dataclass(frozen=True)
class Alinhamento:
    nome: str
    pontos: tuple[tuple[float, float], ...]          # m, planta
    origem: str = INDICADO                           # MODELO (carga de parede lançada) | INDICADO (na vista)
    elemento_id: str = ""


@dataclass(frozen=True)
class TrechoAlvenaria:
    alinhamento: Alinhamento
    indice: int                                      # trecho i: pontos[i] → pontos[i + 1]
    L: float                                         # m
    flecha_relativa: float                           # m
    distorcao: float                                 # rad
    ponto: tuple[float, float]                       # m, onde está a flecha relativa máxima
    s: tuple[float, ...] = field(default=(), compare=False, repr=False)      # m, posições ao longo do trecho
    w: tuple[float, ...] = field(default=(), compare=False, repr=False)      # m, campo nelas (para a vista)

    @property
    def a(self) -> tuple[float, float]:
        return self.alinhamento.pontos[self.indice]

    @property
    def b(self) -> tuple[float, float]:
        return self.alinhamento.pontos[self.indice + 1]

    @property
    def lim(self) -> float:
        return min(self.L / LIMITE_ALVENARIA, LIMITE_ALVENARIA_ABS)

    @property
    def ok_flecha(self) -> bool:
        return self.flecha_relativa <= self.lim + TOL

    @property
    def ok_distorcao(self) -> bool:
        return self.distorcao <= ROTACAO_ALVENARIA + TOL

    @property
    def ok(self) -> bool:
        return self.ok_flecha and self.ok_distorcao


def _recorte(pontos, t0: float, t1: float) -> list[tuple[float, float]]:
    """A polilinha entre os comprimentos t0 e t1 (m) a partir do primeiro ponto."""
    out, acum = [], 0.0
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if L <= TOL:
            continue
        s0, s1 = max(t0, acum), min(t1, acum + L)
        if s1 > s0 + TOL:
            pa = (a[0] + (b[0] - a[0]) * (s0 - acum) / L, a[1] + (b[1] - a[1]) * (s0 - acum) / L)
            pb = (a[0] + (b[0] - a[0]) * (s1 - acum) / L, a[1] + (b[1] - a[1]) * (s1 - acum) / L)
            if not out or math.dist(out[-1], pa) > TOL:
                out.append(pa)
            out.append(pb)
        acum += L
    return out


def alinhamentos_do_pavimento(pavimento) -> list[Alinhamento]:
    """As paredes já lançadas como carga (janela de paredes pré-definidas, D-463, `alvenarias.da_origem`): as cargas
    lineares sobre as lajes e as das vigas (no trecho carregado). Cargas lineares digitadas sem parede não entram (o
    usuário as indica na vista)."""
    from estructo.cargas import alvenarias as av
    out: list[Alinhamento] = []
    for laje in getattr(pavimento, "lajes", []):
        for k, c in enumerate(getattr(laje, "cargas_lineares", [])):
            par = av.da_origem(c.origem)
            if par and len(c.pontos) >= 2:
                out.append(Alinhamento(f"{laje.nome} · {c.descricao or par[0]}", tuple(map(tuple, c.pontos)),
                                       MODELO, laje.id))
    for viga in getattr(pavimento, "vigas", []):
        for c in getattr(viga, "cargas", []):
            par = av.da_origem(c.origem)
            if not par or len(viga.pontos) < 2:
                continue
            pts = list(map(tuple, viga.pontos))
            if c.trecho is not None:
                pts = _recorte(pts, *c.trecho)
            if len(pts) >= 2:
                out.append(Alinhamento(f"{viga.nome} · {c.descricao or par[0]}", tuple(pts), MODELO, viga.id))
    for a in getattr(pavimento, "alinhamentos_alvenaria", []):      # indicadas na vista e gravadas no projeto
        if len(a.pontos) >= 2:
            out.append(Alinhamento(a.nome, tuple(tuple(p) for p in a.pontos), INDICADO, a.id))
    return out


def verificar_alinhamentos(fl: FlechasGrelha, alinhamentos, chave: str = "alvenaria") -> list[TrechoAlvenaria]:
    """Cada trecho reto de cada alinhamento contra a linha das paredes da Tabela 13.3 (ver acima), no campo `chave`."""
    out = []
    if chave not in fl.verificacoes:
        return out
    for al in alinhamentos:
        for i, (a, b) in enumerate(zip(al.pontos, al.pontos[1:])):
            if math.dist(a, b) <= TOL:
                continue
            r = linha_entre_pontos(fl, a, b, chave=chave)
            t = r["s_max"] / r["L"]
            out.append(TrechoAlvenaria(al, i, r["L"], r["flecha_relativa"], r["distorcao"],
                                       (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])),
                                       tuple(r["s"]), tuple(r["w"])))
    return out
