"""Recalques da fundação, bacia de recalques e distorção angular entre pilares (pedidos do Eng. Rodrigo, 28/11/2026,
thread «TQS vs ESTRUCTO»: «Tambem os de distorção angular em blocos com múltiplos pilares» e «uma bacia de recalques,
mostrando os recalques na fundação, distorção angular entre pilares»). Sem Qt; kN, m (recalques em m).

Os motores são os da família, sem cálculo novo de recalque (regra «reusar os programas da família»):
- sapata: o recalque médio da base rígida do SapataCalc (Steinbrenner em meio estratificado, `settlement.recalque_sapata`)
  com a pressão líquida do SapataCalc, q = (N + W_reaterro)/A − γ·Df (`analysis._settlement_rigid`), as camadas pela
  sondagem (`admissivel.perfil_sondagem`, E = α·K·N de Teixeira & Godoy) e o recalque induzido pelas outras sapatas
  (`settlement.recalques_induzidos`, superposição de Steinbrenner);
- estaca: Aoki & Lopes (1975) do FundaCalc com as estacas reais do bloco e o efeito de grupo
  (`estacas.fundacalc.recalque.recalques_do_bloco`), mais o encurtamento elástico do fuste; o bloco é rígido: o
  recalque do pilar é o do plano que melhor ajusta os recalques das estacas (mínimos quadrados) no ponto do pilar.

Hipóteses (D-725, conservadoras até o Eng. Rodrigo decidir):
- combinação: a primeira quase permanente da análise (a mesma das flechas), recalque de serviço;
- solo: a sondagem mais próxima em planta de cada sapata ou bloco; Df e o topo das estacas medidos da boca do furo;
- estaca sem comprimento: o critério `estacas_comprimento` (D-255, 12 m); tipo hélice contínua (D-255); o bloco usa a
  capacidade (transferência) da primeira estaca para todas;
- interação: entre sapatas (Steinbrenner) e entre as estacas do mesmo bloco (Mindlin); sem interação entre blocos nem
  entre bloco e sapata; base de sapata girada entra alinhada aos eixos da planta na interação;
- viga alavanca (28/11 14h34): divisa com N + ΔN (Bastos, 1.10), equilíbrio com N − ΔN/2 (NBR 6122:2022, 5.7);
- fora: sapatas corridas (aviso);
- bacia: o recalque do terreno numa malha além da projeção (`campo_do_terreno`, superposição de Steinbrenner; bloco
  como a sapata equivalente de Terzaghi & Peck a 2/3 das estacas).
Distorção angular β = |wi − wj| / dij entre pilares vizinhos (arestas da triangulação de Delaunay das bases) e entre
os pilares do mesmo bloco ou sapata, contra 1/500 (Skempton & MacDonald, 1956, e Bjerrum, 1963, limite de segurança
para fissuras em paredes; o mesmo de `blocos.campo.LIMITE_DISTORCAO` e o padrão do SapataCalc, `distortion_limit`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

LIMITE_DISTORCAO = 1 / 500        # Skempton & MacDonald (1956); Bjerrum (1963)
TOL = 1e-9


@dataclass(frozen=True)
class RecalquePilar:
    pilar_id: str
    nome: str
    x: float                      # m, planta
    y: float
    z: float                      # m, cota do fundo da fundação
    w: float                      # m, para baixo positivo
    elemento_id: str              # sapata ou bloco
    elemento: str                 # nome
    tipo: str                     # "sapata" | "bloco"


@dataclass(frozen=True)
class Distorcao:
    a: str                        # ids dos pilares
    b: str
    distancia: float              # m
    dw: float                     # m, |wa − wb|
    mesmo_elemento: bool
    limite: float = LIMITE_DISTORCAO   # β admissível (critério `fundacoes_distorcao_limite`, 1/n)

    @property
    def beta(self) -> float:
        return self.dw / self.distancia if self.distancia > TOL else 0.0

    @property
    def um_sobre(self) -> float | None:
        """n de β = 1/n (None: sem diferença de recalque)."""
        return None if self.beta <= TOL else 1.0 / self.beta

    @property
    def ok(self) -> bool:
        return self.beta <= self.limite + TOL


@dataclass
class RecalqueEstaca:
    bloco_id: str
    x: float
    y: float
    carga: float                  # kN
    ws: float                     # m, recalque do solo (Aoki & Lopes)
    wp: float                     # m, encurtamento do fuste

    @property
    def w(self) -> float:
        return self.ws + self.wp


@dataclass
class BaciaRecalques:
    combinacao: str
    limite: float = LIMITE_DISTORCAO
    pilares: list[RecalquePilar] = field(default_factory=list)
    distorcoes: list[Distorcao] = field(default_factory=list)
    estacas: list[RecalqueEstaca] = field(default_factory=list)
    detalhes: dict = field(default_factory=dict)     # elemento → {"q": kPa, "w_proprio": m, "w_induzido": m, ...}
    avisos: list[str] = field(default_factory=list)
    # o terreno: retângulos carregados (cx, cy, B, L, q kPa, camadas, cota de apoio, limite) e o campo numa malha
    fontes: list = field(default_factory=list)
    campo: tuple | None = None                       # (xs, ys, W[i, j] em m, z da malha)
    folga: float = 0.0                               # m, do campo além das fundações

    def refazer_campo(self, folga: float | None) -> None:
        _campo(self, folga)

    @property
    def maximo(self) -> float:
        return max((p.w for p in self.pilares), default=0.0)

    def pilar(self, pid: str) -> RecalquePilar:
        return next(p for p in self.pilares if p.pilar_id == pid)

    def triangulos(self) -> list[tuple[int, int, int]]:
        """Triângulos de Delaunay das bases (índices em `pilares`), a bacia interpolada linearmente."""
        return triangulacao([(p.x, p.y) for p in self.pilares])

    def distorcao_maxima(self) -> Distorcao | None:
        return max(self.distorcoes, key=lambda d: d.beta, default=None)


# ------------------------------------------------------------------------------------------------- funções puras


def plano_rigido(pontos: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """(a, b, c) de w = a + b·x + c·y que melhor ajusta os recalques (x, y, w) das estacas (mínimos quadrados; o bloco
    rígido gira e translada). Estacas alinhadas: a solução de menor norma (sem giro em torno da linha)."""
    if not pontos:
        raise ValueError("sem estacas")
    p = np.asarray(pontos, dtype=float)
    cx, cy = p[:, 0].mean(), p[:, 1].mean()
    A = np.column_stack([np.ones(len(p)), p[:, 0] - cx, p[:, 1] - cy])
    (a, b, c), *_ = np.linalg.lstsq(A, p[:, 2], rcond=None)
    return float(a - b * cx - c * cy), float(b), float(c)


def pressao_liquida(N: float, reaterro: float, area: float, gama_alivio: float, Df: float) -> float:
    """q = (N + W_reaterro)/A − γ·Df, kPa (SapataCalc, `analysis._settlement_rigid`; N já com o peso da sapata)."""
    return (N + reaterro) / area - gama_alivio * Df


def triangulacao(pontos: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Delaunay (scipy); menos de 3 pontos ou todos alinhados: nenhum triângulo."""
    if len(pontos) < 3:
        return []
    from scipy.spatial import Delaunay, QhullError
    try:
        return [tuple(int(i) for i in s) for s in Delaunay(np.asarray(pontos, dtype=float)).simplices]
    except QhullError:
        return []


def pares_vizinhos(pontos: list[tuple[float, float]]) -> set[tuple[int, int]]:
    """Arestas da triangulação de Delaunay; sem triângulos (até 2 pontos ou alinhados), os vizinhos em sequência ao
    longo da linha."""
    tri = triangulacao(pontos)
    if tri:
        return {tuple(sorted((t[i], t[(i + 1) % 3]))) for t in tri for i in range(3)}
    if len(pontos) < 2:
        return set()
    p = np.asarray(pontos, dtype=float)
    d = p[-1] - p[0] if np.linalg.norm(p[-1] - p[0]) > TOL else np.array([1.0, 0.0])
    ordem = list(np.argsort(p @ d))
    return {tuple(sorted((int(i), int(j)))) for i, j in zip(ordem, ordem[1:])}


def distorcoes(pilares: list[RecalquePilar], limite: float = LIMITE_DISTORCAO) -> list[Distorcao]:
    """β entre vizinhos (Delaunay) e entre os pilares do mesmo elemento de fundação, sem repetir pares."""
    pares = pares_vizinhos([(p.x, p.y) for p in pilares])
    for i, a in enumerate(pilares):
        for j in range(i + 1, len(pilares)):
            if pilares[j].elemento_id == a.elemento_id:
                pares.add((i, j))
    saida = []
    for i, j in sorted(pares):
        a, b = pilares[i], pilares[j]
        saida.append(Distorcao(a.pilar_id, b.pilar_id, math.dist((a.x, a.y), (b.x, b.y)), abs(a.w - b.w),
                               a.elemento_id == b.elemento_id, limite))
    return saida


def sondagem_mais_proxima(edificio, x: float, y: float):
    """(sondagem, cota da boca) mais próxima em planta; (None, None) sem sondagem."""
    from estructo.modelo.sondagens import cota_da_boca
    melhor = None
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sondagens", []) or []:
            d = math.dist((x, y), (s.x, s.y))
            if melhor is None or d < melhor[0]:
                melhor = (d, s, cota_da_boca(s, pav.cota))
    return (None, None) if melhor is None else (melhor[1], melhor[2])


# ------------------------------------------------------------------------------------------------- do modelo


def _qp(combs):
    from estructo.fundacoes.blocos import cargas as cb
    return next((c for c in combs if c.finalidade == cb.QUASE_PERMANENTE), None)


def _centro_pilar(edificio, pilar, pav_id):
    from estructo.geometria.poligonos import centroide
    from estructo.modelo import sapatas as sm
    try:
        return centroide(sm.secao_do_pilar(edificio, pilar, pav_id))
    except (ValueError, KeyError, ZeroDivisionError):
        return float(pilar.x), float(pilar.y)


@dataclass
class _Sapata:
    s: object
    pav_id: str
    cx: float
    cy: float
    B: float
    L: float
    z: float                      # cota do fundo
    boca: float
    q: float
    camadas: list
    Df: float
    limite: float                 # m de profundidade (frame da sondagem desta sapata)
    w_proprio: float
    sondagem: str


def _sapatas(projeto, edificio, acoes, qp, tipos, saida: BaciaRecalques) -> list[_Sapata]:
    from estructo.fundacoes.sapatas import cargas as sc
    from estructo.fundacoes.sapatas import processamento as sp
    from estructo.fundacoes.sapatas.sapatacalc import admissivel as adm
    from estructo.fundacoes.sapatas.sapatacalc import settlement as st
    from estructo.modelo import sapatas as sm
    from estructo.modelo.sondagens import para_dicionario
    lista = []
    for pav in edificio.pavimentos:
        alavanca = _alavancas(edificio, pav, acoes, saida)
        for s in getattr(pav, "sapatas", []) or []:
            if s.tipo == "Corrida":
                saida.avisos.append(f"{s.nome}: sapata corrida, fora da bacia")
                continue
            esf = {p: e for p, e in acoes.items() if p in set(s.pilares)}
            if not esf:
                continue
            uc, vc, B, L = sc._centro_da_base(s)
            cx, cy = sm.para_planta(s, (uc, vc)) if hasattr(sm, "para_planta") else (
                s.origem[0] + uc * math.cos(s.angulo) - vc * math.sin(s.angulo),
                s.origem[1] + uc * math.sin(s.angulo) + vc * math.cos(s.angulo))
            z = pav.cota - s.desnivel_topo - s.altura
            sond, boca = sondagem_mais_proxima(edificio, cx, cy)
            if sond is None:
                saida.avisos.append(f"{s.nome}: sem sondagem, recalque não calculado")
                continue
            Df = boca - z
            if Df < -TOL:
                saida.avisos.append(f"{s.nome}: fundo da base acima da boca da {sond.nome}")
                continue
            Df = max(Df, 0.0)
            perfil, motivo, av = adm.perfil_sondagem({"footing": {"depth": Df}, "boring": para_dicionario(sond),
                                                       "settlement": None})
            if perfil is None:
                saida.avisos.append(f"{s.nome}: {motivo}")
                continue
            gc, gr = sp.gamas(projeto, edificio, s)
            comb = sc.combinacoes_da_analise([qp], {qp.nome: esf}, tipos)[0]
            com_df = s
            if getattr(s, "profundidade", None) is None:      # o reaterro pela Df medida da boca do furo (D-725)
                from dataclasses import replace
                com_df = replace(s, profundidade=Df)
                saida.avisos.append(f"{s.nome}: Df não informada; reaterro com a Df da boca da {sond.nome} "
                                    f"({Df:.2f} m)")
            r = sc.verificar_sapata(edificio, pav.id, com_df, [comb], gc, gr)[0].resultante
            reaterro = r.reaterro or 0.0
            gama = float(perfil.get("relief_unit_weight") or 0.0) or gr     # o γ do solo escavado; sem ele, o do reaterro
            n = r.N
            if s.id in alavanca:          # a resultante da alavanca é centrada na base (Bastos, 1.10): só o N muda
                n += alavanca[s.id]
                saida.detalhes.setdefault(s.id, {})["dN_alavanca"] = alavanca[s.id]
            q = float(pressao_liquida(n, reaterro, B * L, gama, Df))
            camadas = st.layers_of(perfil)
            res = st.recalque_sapata(B, L, max(q, 0.0), camadas, Df, perfil["max_depth_factor"])
            if abs(math.sin(2 * s.angulo)) > 1e-6:
                saida.avisos.append(f"{s.nome}: base girada, alinhada aos eixos na interação com as vizinhas")
            Bx, Ly = (L, B) if abs(math.sin(s.angulo)) > math.sqrt(0.5) else (B, L)
            lista.append(_Sapata(s, pav.id, cx, cy, Bx, Ly, z, boca, q, camadas, Df, res.limite, res.medio / 1000.0,
                                 sond.nome))
    return lista


def reacao_alavanca(N1: float, ell: float, e: float) -> float:
    """ΔN = R1 − N1 da viga alavanca, R1 = N1·ℓ/(ℓ − e) (Bastos, 2019, 1.10; equilíbrio de momentos no apoio do P2):
    ℓ entre os eixos dos pilares, e do eixo do P1 ao centro da sapata de divisa."""
    if ell - e <= TOL:
        raise ValueError("viga alavanca: excentricidade maior que o vão")
    return N1 * ell / (ell - e) - N1


def _alavancas(edificio, pav, acoes, saida) -> dict[str, float]:
    """{id da sapata: ΔN em kN}: + ΔN na de divisa, − ΔN/2 na sapata do equilíbrio (NBR 6122:2022, 5.7: só metade do
    alívio), com o N do P1 na quase permanente."""
    from estructo.fundacoes.sapatas import cargas as sc
    sapatas = {s.id: s for s in getattr(pav, "sapatas", []) or []}
    pilares = {p.id: p for p in edificio.pilares}
    saida_ = {}
    for va in getattr(pav, "vigas_alavanca", []) or []:
        s1 = sapatas.get(va.sapata_divisa)
        s2 = sapatas.get(va.equilibrio)
        p2_id = s2.pilares[0] if s2 is not None and s2.pilares else va.equilibrio
        if s1 is None or not s1.pilares or s1.pilares[0] not in acoes or p2_id not in pilares:
            saida.avisos.append(f"{va.nome}: alavanca sem o pilar da divisa ou do equilíbrio; sem o ΔN")
            continue
        p1 = _centro_pilar(edificio, pilares[s1.pilares[0]], pav.id)
        p2 = _centro_pilar(edificio, pilares[p2_id], pav.id)
        uc, vc, _B, _L = sc._centro_da_base(s1)
        c1 = (s1.origem[0] + uc * math.cos(s1.angulo) - vc * math.sin(s1.angulo),
              s1.origem[1] + uc * math.sin(s1.angulo) + vc * math.cos(s1.angulo))
        ell = math.dist(p1, p2)
        if ell <= TOL:
            continue
        u = ((p2[0] - p1[0]) / ell, (p2[1] - p1[1]) / ell)
        e = max(0.0, (c1[0] - p1[0]) * u[0] + (c1[1] - p1[1]) * u[1])
        try:
            dn = reacao_alavanca(float(acoes[s1.pilares[0]].N), ell, e)
        except ValueError as erro:
            saida.avisos.append(f"{va.nome}: {erro}")
            continue
        saida_[s1.id] = saida_.get(s1.id, 0.0) + dn
        if s2 is not None:
            saida_[s2.id] = saida_.get(s2.id, 0.0) - dn / 2
    return saida_


def _interacao(sapatas: list[_Sapata]) -> dict[str, float]:
    """Recalque induzido (m) em cada sapata pelas outras (`settlement.recalques_induzidos`), nas camadas da alvo."""
    from estructo.fundacoes.sapatas.sapatacalc import settlement as st
    saida = {}
    for a in sapatas:
        fontes = [(b.cx, b.cy, b.B, b.L, b.q, b.Df + (a.boca - b.boca), b.limite + (a.boca - b.boca))
                  for b in sapatas if b is not a and b.q > 0]
        saida[a.s.id] = float(st.recalques_induzidos((a.cx, a.cy, a.B, a.L), fontes, a.camadas).sum()) if fontes else 0.0
    return saida


def _blocos(projeto, edificio, acoes, qp, tipos, saida: BaciaRecalques) -> None:
    from estructo.fundacoes.blocos import processamento as bp
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.fundacoes.estacas.fundacalc import calculo as calc
    from estructo.fundacoes.estacas.fundacalc import parametros as pm
    from estructo.fundacoes.estacas.fundacalc import recalque as rc
    from estructo.modelo import blocos as mb
    crit_proj = getattr(projeto, "criterios", ()) or ()
    nomes = {p.id: p.nome for p in edificio.pilares}
    par = pm.Parametros()
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", []) or []:
            combs = bp.combinacoes_do_bloco(b, [qp], {qp.nome: acoes}, tipos, (qp.finalidade,))
            if not combs:
                continue
            try:
                contrato = mb.para_contrato(edificio, pav.id, b)
            except (ValueError, KeyError) as erro:
                saida.avisos.append(f"{b.nome}: {erro}")
                continue
            crit = parametros(crit_proj, getattr(edificio, "norma", "NBR 6118:2023"), edificio=edificio.id,
                              elemento=b.id)
            try:
                reac = crit.reacoes()(contrato, combs[0].carregamento)
            except ValueError as erro:
                saida.avisos.append(f"{b.nome}: reações não calculadas ({erro})")
                continue
            ox, oy = mb.para_planta(b, (0.0, 0.0))
            sond, boca = sondagem_mais_proxima(edificio, ox, oy)
            if sond is None:
                saida.avisos.append(f"{b.nome}: sem sondagem, recalque não calculado")
                continue
            z_fundo = pav.cota - b.desnivel_topo - b.altura
            e0 = contrato.estacas[0]
            topo = boca - (z_fundo + float(b.embutimento))
            if topo < -TOL:
                saida.avisos.append(f"{b.nome}: cabeça das estacas acima da boca da {sond.nome}; topo na boca")
            topo = max(topo, 0.0)
            comp = float(e0.comprimento or crit.estacas_comprimento)
            if len({(round(e.diametro, 4), e.comprimento) for e in contrato.estacas}) > 1:
                saida.avisos.append(f"{b.nome}: estacas diferentes; transferência da primeira para todas")
            camadas = [calc.Camada(c.topo, c.base, c.tipo) for c in sond.camadas if c.tipo]
            leituras = [calc.LeituraSPT(float(z), float(n)) for z, n in sond.nspt if n is not None]
            try:
                res = calc.calcular(calc.Estaca(pm.HELICE, round(e0.diametro * 100, 6), topo + comp, topo), camadas,
                                    leituras, par, nivel_agua=sond.nivel_agua)
                cargas = {r.id: r.normal for r in reac.estacas}
                est = [(e.x, e.y, cargas.get(e.id, 0.0)) for e in contrato.estacas]
                ws = rc.recalques_do_bloco(res, camadas, par, est)
            except (calc.ErroEntrada, ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                saida.avisos.append(f"{b.nome}: recalque das estacas não calculado ({erro})")
                continue
            pts = []
            for (x, y, carga), (s_, p_) in zip(est, ws):
                X, Y = mb.para_planta(b, (x, y))
                saida.estacas.append(RecalqueEstaca(b.id, X, Y, carga, s_, p_))
                pts.append((x, y, s_ + p_))
            a, bx, cy = plano_rigido(pts)
            for pc in contrato.pilares:
                X, Y = mb.para_planta(b, (pc.x, pc.y))
                w = a + bx * pc.x + cy * pc.y
                saida.pilares.append(RecalquePilar(pc.id, nomes.get(pc.id, pc.id), X, Y, z_fundo, max(w, 0.0), b.id,
                                                   b.nome, "bloco"))
            _fonte_do_bloco(saida, b, est, mb, sond, boca, topo, comp, e0.diametro)
            saida.detalhes[b.id] = {"nome": b.nome, "tipo": "bloco", "sondagem": sond.nome,
                                    "estacas": len(est), "comprimento": comp, "w_max_estaca": max(p[2] for p in pts)}


FRACAO_SAPATA_EQUIVALENTE = 2 / 3     # Terzaghi & Peck (1967): estacas de atrito, sapata equivalente a 2/3 do fuste


def _fonte_do_bloco(saida, b, est, mb, sond, boca, topo, comp, d) -> None:
    """O bloco no campo do terreno: a sapata equivalente de Terzaghi & Peck (1967) a 2/3 do comprimento das estacas,
    do tamanho do envelope das estacas (+ d), com a soma das cargas; Steinbrenner a partir dela (D-725)."""
    from estructo.fundacoes.sapatas.sapatacalc import admissivel as adm
    from estructo.fundacoes.sapatas.sapatacalc import settlement as st
    from estructo.modelo.sondagens import para_dicionario
    xy = [mb.para_planta(b, (x, y)) for x, y, _c in est]
    total = sum(max(c, 0.0) for _x, _y, c in est)
    if total <= 0:
        return
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    B, L = max(xs) - min(xs) + d, max(ys) - min(ys) + d
    Df = topo + FRACAO_SAPATA_EQUIVALENTE * comp
    perfil, motivo, _av = adm.perfil_sondagem({"footing": {"depth": Df}, "boring": para_dicionario(sond),
                                               "settlement": None})
    if perfil is None:
        saida.avisos.append(f"{b.nome}: sem o bloco no campo do terreno ({motivo})")
        return
    camadas = st.layers_of(perfil)
    q = total / (B * L)
    limite = st.recalque_sapata(B, L, q, camadas, Df, perfil["max_depth_factor"]).limite
    saida.fontes.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, B, L, q, camadas, Df, limite, boca))


MARGEM_MIN = 5.0          # m, o campo vai além da projeção do edifício (pedido de 28/11 14h34)
FRACAO_MARGEM = 0.5       # da maior dimensão em planta
CELULAS = 60              # ao longo da maior dimensão do campo


def campo_do_terreno(fontes, pontos_planta, boca_ref: float) -> np.ndarray:
    """Recalque (m) nos pontos (n × 2) do terreno pela superposição de Steinbrenner de todos os retângulos carregados
    (`settlement.recalque_retangulo`, método do canto com sinais, vale fora da área), cada um nas camadas da sua
    sondagem; ≥ 0 (o levantamento longe da carga é artefato da camada finita, como no SapataCalc)."""
    from estructo.fundacoes.sapatas.sapatacalc import settlement as st
    pts = np.asarray(pontos_planta, dtype=float)
    w = np.zeros(len(pts))
    for cx, cy, B, L, q, camadas, Df, limite, _boca in fontes:
        w += st.recalque_retangulo(pts, cx - B / 2, cx + B / 2, cy - L / 2, cy + L / 2, q, camadas, Df, limite)
    return np.maximum(w, 0.0)


def folga_padrao(saida: BaciaRecalques) -> float:
    """m: máx(5 m; metade da maior dimensão em planta das bases e das fundações)."""
    xs = [p.x for p in saida.pilares] + [f[0] + k * f[2] / 2 for f in saida.fontes for k in (-1, 1)]
    ys = [p.y for p in saida.pilares] + [f[1] + k * f[3] / 2 for f in saida.fontes for k in (-1, 1)]
    return max(MARGEM_MIN, FRACAO_MARGEM * max(max(xs) - min(xs), max(ys) - min(ys)))


def _campo(saida: BaciaRecalques, folga: float | None = None) -> None:
    """O campo do terreno na malha das fundações + `folga` (m) em volta (pedido de 28/11 14h48: «permita diminuir a
    extensão dessa superfície»); None = `folga_padrao`; 0 = só a projeção das bases e das fundações."""
    if not saida.pilares or not saida.fontes:
        return
    xs = [p.x for p in saida.pilares] + [f[0] + k * f[2] / 2 for f in saida.fontes for k in (-1, 1)]
    ys = [p.y for p in saida.pilares] + [f[1] + k * f[3] / 2 for f in saida.fontes for k in (-1, 1)]
    m = folga_padrao(saida) if folga is None else max(0.0, float(folga))
    saida.folga = m
    x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    passo = max(x1 - x0, y1 - y0) / CELULAS
    gx = np.linspace(x0, x1, max(2, int(round((x1 - x0) / passo)) + 1))
    gy = np.linspace(y0, y1, max(2, int(round((y1 - y0) / passo)) + 1))
    X, Y = np.meshgrid(gx, gy, indexing="ij")
    W = campo_do_terreno(saida.fontes, np.column_stack([X.ravel(), Y.ravel()]), 0.0).reshape(X.shape)
    z = float(np.mean([p.z for p in saida.pilares]))
    saida.campo = (gx, gy, W, z)


def recalques_da_fundacao(projeto, edificio, portico=None) -> BaciaRecalques:
    """A bacia do edifício na quase permanente. `portico`: (snapshot, resultados, combinações, avisos) já resolvido."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    if portico is None:
        from estructo.aplicacoes import pilares_do_modelo as pm
        portico = pm.portico_resolvido(projeto, edificio, "sapatas")
    snap, resultados, combs, _av = portico
    qps = [c for c in combs if c.finalidade == cb.QUASE_PERMANENTE]
    if len(qps) > 1:                                    # TR.2 (D-2742): uma por caso de temperatura; fica a de maior recalque
        outras = [c for c in combs if c.finalidade != cb.QUASE_PERMANENTE]
        bacias = [recalques_da_fundacao(projeto, edificio, (snap, resultados, [*outras, q], _av)) for q in qps]
        return max(bacias, key=lambda b: b.maximo)
    qp = _qp(combs)
    if qp is None:
        raise ValueError("a análise não tem combinação quase permanente para o recalque")
    acoes = cm.acoes_na_fundacao(snap, resultados, [qp])[qp.nome]
    tipos = tipos_dos_casos(snap)
    saida = BaciaRecalques(qp.nome)
    if not any(getattr(p, "sondagens", None) for p in edificio.pavimentos):
        saida.avisos.append("o edifício não tem sondagem: lance uma em Geotecnia › Sondagem")
        return saida
    sapatas = _sapatas(projeto, edificio, acoes, qp, tipos, saida)
    induzido = _interacao(sapatas)
    por_id = {p.id: p for p in edificio.pilares}
    for sp_ in sapatas:
        w = sp_.w_proprio + induzido[sp_.s.id]
        saida.fontes.append((sp_.cx, sp_.cy, sp_.B, sp_.L, sp_.q, sp_.camadas, sp_.Df, sp_.limite, sp_.boca))
        saida.detalhes.setdefault(sp_.s.id, {}).update({"nome": sp_.s.nome, "tipo": "sapata", "sondagem": sp_.sondagem, "q": sp_.q,
                                    "Df": sp_.Df, "w_proprio": sp_.w_proprio, "w_induzido": induzido[sp_.s.id]})
        for pid in sp_.s.pilares:
            if pid in por_id and pid in acoes:
                x, y = _centro_pilar(edificio, por_id[pid], sp_.pav_id)
                saida.pilares.append(RecalquePilar(pid, por_id[pid].nome, x, y, sp_.z, w, sp_.s.id, sp_.s.nome,
                                                   "sapata"))
    _blocos(projeto, edificio, acoes, qp, tipos, saida)
    from estructo.criterios import valor_efetivo
    n = float(valor_efetivo("fundacoes_distorcao_limite", getattr(projeto, "criterios", ()) or (),
                            getattr(edificio, "norma", "NBR 6118:2023"), edificio=edificio.id).valor)
    saida.limite = 1.0 / n
    saida.distorcoes = distorcoes(saida.pilares, saida.limite)
    _campo(saida)
    return saida
