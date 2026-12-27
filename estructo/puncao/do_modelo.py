"""Punção do pilar sob laje lisa do modelo pelo motor do CalcPunc (P.6d1, fatia 1 de punção, 22/11/2026). Sem Qt.

Só traduz (ordem de 15/11/2026: reusar o motor da família; pedido de 22/11/2026: «utilize o punçãoCalc e
detalhamentos que ele já gera»): monta a `calcpunc.calculo.Entrada` a partir do modelo e das reações da grelha do
pavimento, roda `calculo.calcular` e `detalhamento.detalhar` sem mudar nada do app.

Tradução (hipóteses na D-490, adotadas pela regra de não parar):
- pilares: os que apoiam a planta (lance da planta de baixo), retangular alinhado aos eixos (ângulo múltiplo de 90°)
  ou circular, sob uma laje maciça e sem viga chegando a ele (laje lisa). O sistema do CalcPunc é o do pilar: origem
  no centroide da seção, x e y globais, b em x e h em y;
- posição (seletor 3 × 3 do CalcPunc): uma face é borda livre quando o ponto a 2d dela, no meio da face, não está em
  laje maciça da planta (o CalcPunc trata o pilar faceado com a borda; laje que passa menos de 2d além da face fica
  como borda, a hipótese conservadora: o contorno C′ a 2d seria cortado de qualquer jeito). Desde a D-2736, sem viga e com o critério
  `puncao_laje_contorno_aberto`, a posição só diz de que faces sai a armadura: o contorno passa em volta do pilar e abre perto do bordo;
- esforços (19.5.2): por combinação de ELU da grelha, FSd = Σ RZ dos apoios do pilar (nó comum no centroide com o G11
  desligado, ou um apoio por barra de laje com o G11 ligado) e o momento desbalanceado pela resultante das reações em
  relação ao centroide do pilar, com os momentos das molas: Mx,tot = Σ (y − yc)·RZ + RX e My,tot = Σ −(x − xc)·RZ + RY.
  Na convenção do CalcPunc, o momento «na direção x» (Myk, desloca a reação ao longo de x) é F·ex = −My,tot e o «na
  direção y» (Mxk) é F·ey = Mx,tot; na borda, positivo quando a resultante vai para dentro da laje (calculo.py,
  19.5.2.3), por isso o sinal troca quando a borda livre é a direita ou a superior
  (com o contorno aberto da D-2736 não troca: o motor usa os sinais globais). Os valores já são de cálculo: entram
  como carregamentos com γf = 1,0 e kN → tf pelo fator 10 do próprio app (ida e volta exatas);
- colapso progressivo (19.5.4): o CalcPunc aplica γf = 1,2 ao F do carregamento, aqui o FSd do ELU: As,ccp sai maior
  (conservador). A armadura positiva da laje lisa ainda não é dimensionada: o resultado dá a As,ccp necessária e fica
  «não verificado» até a fatia do positivo;
- laje: h e cobrimento do edifício (os da fatia de lajes), fck da planta, d pela regra do CalcPunc (`projeto.alturas_
  uteis`, camada externa em x, estribo entre a face e as barras) com a bitola do negativo dos critérios; ρ da armadura
  de flexão: a dos critérios, ou a mínima da Tabela 17.3 (a menor que a laje pode ter: τRd1 por baixo, conservador);
- aberturas da laje a menos de 10d do pilar entram como furos do CalcPunc pelo retângulo envolvente (a abertura
  maior, conservador);
- critérios do CalcPunc: os padrões do app (`parametros.Criterios`, as decisões aprovadas dele), com a armadura e a
  bitola dos critérios do Estructo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo import criterios as cr
from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA
from estructo.geometria import poligonos as pg
from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm

KN_POR_TF = 10.0
ARMADURAS = {"Estribos fechados": (pm.ESTRIBO, pm.FECHADO), "Pente": (pm.ESTRIBO, pm.PENTE),
             "Conectores tipo stud": (pm.STUD, pm.FECHADO)}
# FR.7a (D-1066, D-1242): opção do critério `puncao_armadura_minima` → forma de contar os 50 % de FSd (19.5.3.5)
ARMADURA_MINIMA = {"Sim, nas barras de um contorno (19.5.3.5)": pm.OBRIGATORIA_CONTORNO,
                   "Sim, pela parcela da armadura no τRd3 (França 9552)": pm.OBRIGATORIA_TRD3}
FUROS_ATE_D = 10.0
FOLGA_DIVISA = 0.001                                                            # m, entre lajes vizinhas desenhadas sem encostar
AVISO_COLAPSO = "colapso progressivo (19.5.4)"
COLAPSO_NAO_VERIFICADO = "Colapso progressivo (19.5.4) não verificado"          # aberturas a menos de 10d do pilar entram no cálculo


class ErroPuncao(ValueError):
    """O pilar não entra na punção desta fatia (o texto diz o motivo)."""


@dataclass
class EsforcoPilar:
    combinacao: str
    f: float                 # kN, FSd (positivo = compressão no pilar)
    m_dir_x: float           # kN·m, momento desbalanceado na direção x (F·ex); global, ou do pilar girado (D-492)
    m_dir_y: float           # kN·m, na direção y (F·ey)


@dataclass
class PuncaoPilar:
    pilar_id: str
    nome: str
    pavimento_id: str
    laje_id: str
    posicao: str
    centro: tuple[float, float]          # m, centroide da seção (origem do sistema do CalcPunc)
    entrada: calc.Entrada
    esforcos: list[EsforcoPilar]
    resultado: calc.Resultado | None = None
    detalhamento: dt.Detalhamento | None = None
    avisos: list[str] = field(default_factory=list)
    erros_capitel: list[str] = field(default_factory=list)     # L.10n4: C″ fora do capitel da nervurada
    angulo: float = 0.0                  # rad, giro do sistema do pilar em relação ao global (P.6d7, D-492)
    taxas: tuple | None = None           # L.10n7 (D-506): (ρx, ρy) TaxaFlexao pelas barras do capitel
    origem_taxas: str = ""               # L.7c2 (D-495): "capitel" ou "negativo sobre o pilar" (laje lisa maciça)
    aci: object | None = None            # FR.7b (D-1242): conferencia_aci.ConferenciaACI, com o critério ligado
    protensao: object | None = None      # LP.7a (D-1236): puncao.protensao.ProtensaoNoPilar, laje protendida
    as_ativa: float | None = None        # cm², cabos dentro do pilar como armadura contra o colapso (20.3.2.6)
    esforcos_de: str = "grelha do pavimento"      # VI.11e6c (D-2739): "pórtico espacial" no Modelo VI

    @property
    def erros(self) -> list[str]:
        """Os erros do CalcPunc sem o do colapso progressivo não verificado (vai para os avisos, D-490), mais o do
        capitel que não cobre o último contorno (L.10n4)."""
        r = self.resultado
        return ([] if r is None else [e for e in r.erros if not e.startswith(COLAPSO_NAO_VERIFICADO)]) + \
            list(self.erros_capitel)

    @property
    def ok(self) -> bool:
        """Punção atendida (contornos C, C′, C″ e armadura). O colapso progressivo sem a armadura positiva informada
        não reprova aqui: fica «a verificar» com a As,ccp necessária nos avisos (D-490)."""
        r = self.resultado
        if r is None:
            return False
        if r.nao_armado:                 # D54 do CalcPunc: vigas nas duas direções, verificação só informativa
            return True
        colapso_ok = r.colapso is None or not r.colapso.verificado or r.colapso.ok
        return (not self.erros and r.c.ok and (not r.precisa_armadura or (r.armadura is not None and r.armadura.ok))
                and colapso_ok)


def _sim(valor) -> bool:
    return valor is True or str(valor).strip().lower() in ("sim", "1", "1.0", "true")


def _crit(projeto, edificio, chave, pavimento_id=None):
    return cr.valor_efetivo(chave, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                            pavimento=pavimento_id).valor


# --- geometria -------------------------------------------------------------------------------------------------------
def secao_do_pilar(edificio, pavimento, pilar):
    """(polígono em planta, lance) do lance que chega à planta por baixo; None se o pilar não apoia a planta."""
    from estructo.geometria.solidos import caixa_do_pilar
    from estructo.modelo.elementos import lances_no_nivel
    if lances_no_nivel(edificio, pilar, pavimento.id)[0] is None:       # D-590: o lance da planta é o que chega
        return None
    lance = pilar.lance(pavimento.id)
    if lance is None:
        return None
    return list(caixa_do_pilar(pilar, lance)), lance


def _caixa(poli):
    xs, ys = [p[0] for p in poli], [p[1] for p in poli]
    return min(xs), max(xs), min(ys), max(ys)


def _girar(p, ang: float, c):
    co, si = math.cos(ang), math.sin(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * co - y * si, c[1] + x * si + y * co)


def angulo_do_pilar(poli) -> float | None:
    """Giro (rad, em (−45°, 45°]) que leva as faces do pilar retangular ou em L aos eixos x e y; 0 se já alinhado;
    None se as faces não são duas a duas ortogonais (poligonal qualquer)."""
    pts = list(poli)
    lados = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:] + pts[:1])]
    lados = [v for v in lados if math.hypot(*v) > 1e-9]
    if not lados:
        return None
    ang = math.atan2(lados[0][1], lados[0][0]) % (math.pi / 2.0)
    if ang > math.pi / 4.0 + 1e-12:
        ang -= math.pi / 2.0
    for v in lados:
        r = (math.atan2(v[1], v[0]) - ang) % (math.pi / 2.0)
        if min(r, math.pi / 2.0 - r) > 1e-6:
            return None
    return 0.0 if abs(ang) < 1e-9 else ang


def secao_em_l(poli) -> tuple[float, float, float, float, str] | None:
    """(bx, hy, tx, ty, orientação) em cm do L do CalcPunc (D29) para o polígono em planta alinhado a x e y com seis
    vértices e uma quina reentrante; None se não é esse L. A orientação é o canto da caixa vazio (a reentrância); tx é
    a espessura da aba vertical, medida em x a partir do lado da caixa oposto à reentrância; ty, idem em y."""
    pts = list(poli)
    if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    if len(pts) != 6:
        return None
    for i in range(6):
        a, b = pts[i], pts[(i + 1) % 6]
        if abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6:
            return None                                  # aresta inclinada: girado ou não é L
    x0, x1, y0, y1 = _caixa(pts)
    internos = [p for p in pts if min(abs(p[0] - x0), abs(p[0] - x1)) > 1e-6
                and min(abs(p[1] - y0), abs(p[1] - y1)) > 1e-6]
    if len(internos) != 1:
        return None
    cx, cy = internos[0]
    canto_vazio = [(x, y) for x in (x0, x1) for y in (y0, y1)
                   if not any(math.dist((x, y), p) < 1e-6 for p in pts)]
    if len(canto_vazio) != 1:
        return None
    vx, vy = canto_vazio[0]
    leste, norte = vx == x1, vy == y1
    orient = ("N" if norte else "S") + ("E" if leste else "O")
    tx = (cx - x0) if leste else (x1 - cx)
    ty = (cy - y0) if norte else (y1 - cy)
    cm = lambda v: round(v * 100.0, 6)
    return cm(x1 - x0), cm(y1 - y0), cm(tx), cm(ty), orient


def secao_ortogonal(poli) -> list | None:
    """Os vértices (m) de uma seção de 8 vértices com as faces nos eixos x e y e duas quinas reentrantes (U ou T, P.6d8);
    None se não é essa seção."""
    pts = list(poli)
    if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    if len(pts) != 8:
        return None
    if any(abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6 for a, b in zip(pts, pts[1:] + pts[:1])):
        return None
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    reflexos = 0
    for i in range(8):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % 8]
        cruz = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        reflexos += cruz * area < 0.0
    return pts if reflexos == 2 else None


def _forma_de(pts) -> str:
    """U se as duas quinas reentrantes ficam na mesma reentrância (boca entre elas), T se em reentrâncias separadas."""
    s = geo.SecaoPoligonal(tuple(pts))
    return "U" if len(s.arestas_reentrancia) == 1 else "T"


def pilar_calcpunc(pilar, poli, lance) -> tuple[calc.Pilar, tuple[float, float], float]:
    """(pilar do CalcPunc sem a posição, centroide em m, giro do sistema do pilar em rad). ErroPuncao fora do escopo.
    Pilar retangular ou em L girado (P.6d7, D-492): a seção vai ao sistema do pilar girando −ângulo em torno do CG."""
    if pilar.forma == "Circular":
        x0, x1, y0, y1 = _caixa(poli)
        c = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
        d = round(lance.b * 100.0, 6)
        return calc.Pilar(pilar.nome, d, d, d, "interno"), c, 0.0
    ang = angulo_do_pilar(poli) or 0.0
    if ang:                                              # P.6d7 (D-492): no sistema do pilar, em torno do CG
        c0 = pg.centroide(poli)
        poli = [_girar(q, -ang, c0) for q in poli]
    l = secao_em_l(poli)
    if l is not None:
        c = pg.centroide(poli)                           # o sistema do CalcPunc tem origem no CG da seção (D29)
        bx, hy, tx, ty, orient = l
        return calc.Pilar(pilar.nome, bx, hy, None, "interno", tx, ty, orient), c, ang
    u_t = secao_ortogonal(poli)
    if u_t is not None and pilar.forma in ("Em U", "Em T", "Poligonal"):
        # P.6d8 (D-493): U e T pelo polígono circunscrito; a seção vai ao CalcPunc em cm, no sistema do pilar, com a
        # origem no CG (a SecaoPoligonal confere)
        c = pg.centroide(poli)
        x0, x1, y0, y1 = _caixa(poli)
        cm = [(round((x - c[0]) * 100.0, 6), round((y - c[1]) * 100.0, 6)) for x, y in u_t]
        forma = pilar.forma[-1] if pilar.forma in ("Em U", "Em T") else _forma_de(u_t)
        return (calc.Pilar(pilar.nome, round((x1 - x0) * 100.0, 6), round((y1 - y0) * 100.0, 6), None, "interno",
                           secao=tuple(cm), forma=forma), c, ang)
    if pilar.forma not in ("Retangular", "Poligonal") or (lance.poligono and len(lance.poligono) != 4):
        raise ErroPuncao(f"{pilar.nome}: seção {pilar.forma.lower()} fica para a fatia seguinte da punção")
    x0, x1, y0, y1 = _caixa(poli)
    alinhado = len(poli) == 4 and all(min(abs(x - x0), abs(x - x1)) < 1e-6 and min(abs(y - y0), abs(y - y1)) < 1e-6
                                      for x, y in poli)
    if not alinhado:
        raise ErroPuncao(f"{pilar.nome}: seção poligonal que não é retângulo nem L fica para a fatia seguinte da punção")
    c = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
    return (calc.Pilar(pilar.nome, round((x1 - x0) * 100.0, 6), round((y1 - y0) * 100.0, 6), None, "interno"), c,
            ang)


def capiteis(laje) -> list:
    """Contornos dos capitéis (regiões maciças) da laje nervurada; [] nas demais (L.10n4, D-503; L.10n6: o capitel
    pode ser não retangular, D-505)."""
    if getattr(laje, "nervura", None) is None:
        return []
    return [[(float(q[0]), float(q[1])) for q in c] for c in (getattr(laje.nervura, "capiteis", None) or ())
            if len(c) >= 3]


def _no_capitel(pavimento, ponto) -> bool:
    for laje in pavimento.lajes:
        if laje.nervura is None or len(laje.contorno) < 3:
            continue
        if any(pg.ponto_no_poligono(tuple(ponto), c) != pg.FORA for c in capiteis(laje)):
            return True
    return False


def alcance_no_poligono(poligono, origem, direcao) -> float:
    """L.10n6 (D-505): distância (m) da `origem` (dentro ou na borda do polígono) até a borda dele, andando na
    `direcao` unitária: o menor t > 0 em que a semirreta cruza um lado e sai. Fora do polígono: 0."""
    ox, oy = origem
    dx, dy = direcao
    ts = []
    for (ax, ay), (bx, by) in zip(poligono, list(poligono[1:]) + list(poligono[:1])):
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) <= 1e-12:
            continue
        t = ((ax - ox) * ey - (ay - oy) * ex) / den
        w = ((ax - ox) * dy - (ay - oy) * dx) / den
        if t > 1e-9 and -1e-9 <= w <= 1 + 1e-9:
            ts.append(t)
    for t in sorted(ts):
        # sai do polígono logo depois do cruzamento (e não só encosta num vértice ou volta a entrar)
        if pg.ponto_no_poligono((ox + dx * (t + 1e-4), oy + dy * (t + 1e-4)), poligono) == pg.FORA:
            return t
    return 0.0


def _em_nervurada(pavimento, ponto) -> bool:
    return any(laje.nervura is not None and len(laje.contorno) >= 3
               and pg.ponto_no_poligono(ponto, laje.contorno) != pg.FORA for laje in pavimento.lajes)


def _em_laje_macica(pavimento, ponto, furos_contam: bool = True) -> bool:
    """`furos_contam` False (seletor da posição): ponto num furo da laje conta como laje. O furo não é borda livre: a
    NBR 6118:2023, 19.5.2 (abertura a menos de 8d do contorno C), tira do C′ o trecho entre as tangentes ao furo pelo
    centro do pilar, o que o CalcPunc faz com os `furos_perto`. Fechamento do CT-D4 (05/12/2026): o furo de 0,20 a 0,30
    da face do P8 virava borda livre (u de borda, τSd 2,4×) em vez de pilar interno com o trecho descontado."""
    if _no_capitel(pavimento, ponto):                     # L.10n4: o capitel da nervurada é maciço
        return True
    for laje in pavimento.lajes:
        if laje.tipo != "Maciça" or laje.nervura is not None or len(laje.contorno) < 3:
            continue
        if pg.ponto_no_poligono(ponto, laje.contorno) == pg.FORA:
            continue
        if furos_contam and any(pg.ponto_no_poligono(ponto, f) == pg.DENTRO for f in laje.furos):
            continue
        return True
    return False


def laje_do_pilar(pavimento, poli):
    """A laje maciça que envolve o pilar (centroide ou um vértice no contorno dela), ou a nervurada com o centroide do
    pilar num capitel (L.10n4, D-503); None se não há.

    Duas ou mais lajes chegando ao pilar: a de MENOR espessura (menor d, τSd maior; hipótese conservadora da revisão
    da D-490, NBR 6118:2023 19.5.2 com d médio da laje mais fina). Empate: a primeira pelo nome."""
    c = pg.centroide(poli)
    tocam = []
    for laje in sorted(pavimento.lajes, key=lambda x: x.nome):
        if any(pg.ponto_no_poligono(c, cap) != pg.FORA for cap in capiteis(laje)):
            return laje
        if laje.tipo != "Maciça" or laje.nervura is not None or len(laje.contorno) < 3:
            continue
        if pg.ponto_no_poligono(c, laje.contorno) != pg.FORA or \
                any(pg.ponto_no_poligono(p, laje.contorno) != pg.FORA for p in poli):
            tocam.append(laje)
    return min(tocam, key=lambda x: x.espessura) if tocam else None


def vigas_no_pilar(pavimento, poli) -> list:
    """Vigas da planta que chegam ao pilar (algum trecho do eixo toca o polígono)."""
    saida = []
    for v in pavimento.vigas:
        pts = list(getattr(v, "pontos", []) or [])
        if any(_toca(a, b, poli) for a, b in zip(pts, pts[1:])):
            saida.append(v)
    return saida


def _toca(a, b, poli) -> bool:
    if pg.ponto_no_poligono(a, poli) != pg.FORA or pg.ponto_no_poligono(b, poli) != pg.FORA:
        return True
    n = 20
    return any(pg.ponto_no_poligono((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n), poli) != pg.FORA
               for k in range(1, n))


def contorno_da_laje(pavimento, laje, centro, angulo: float = 0.0) -> tuple[tuple, tuple] | None:
    """VI.11e6 (D-2736): o contorno da laje lisa no sistema do pilar (cm), para abrir a punção perto do bordo. As maciças vizinhas contam como
    uma laje só (a divisa entre elas não é bordo); com o pilar num capitel, as nervuradas também. Devolve (contorno, vazios cercados pelas lajes vizinhas); None se o centro do pilar cai fora."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    partes = [Polygon(x.contorno).buffer(FOLGA_DIVISA, join_style="mitre") for x in pavimento.lajes if len(x.contorno) >= 3
              and (x is laje or (x.tipo == "Maciça" and x.nervura is None) or (laje.nervura is not None and x.nervura is not None))]
    regiao = unary_union(partes).buffer(-FOLGA_DIVISA, join_style="mitre")
    ponto = Point(centro)
    parte = next((g for g in getattr(regiao, "geoms", [regiao]) if g.distance(ponto) < 1e-6), None)
    if parte is None:
        return None

    def anel(linha) -> tuple:
        pontos = list(linha.simplify(1e-6).coords)[:-1]
        return tuple(((x - centro[0]) * 100.0, (y - centro[1]) * 100.0)
                     for x, y in (_girar(q, -angulo, centro) if angulo else q for q in pontos))
    return anel(parte.exterior), tuple(anel(v) for v in parte.interiors)


def conferir_circular_no_bordo(nome: str, diametro: float, borda, vazios=(), com_viga: bool = False) -> None:
    """D-2738: o pilar circular perto do bordo só se verifica com o contorno da laje e com o círculo inteiro dentro dela
    (cm, no sistema do pilar). Com parte do pilar fora da laje, o contorno C na face e as pernas do leque cairiam fora
    do concreto: recusado, porque o contorno inteiro ficaria contra a segurança."""
    if com_viga:
        raise ErroPuncao(f"{nome}: pilar circular perto do bordo com viga chegando não está implementado (D-2738)")
    if borda is None:
        raise ErroPuncao(f"{nome}: pilar circular perto do bordo só com o critério do contorno aberto "
                         "ligado e o centro sobre a laje (D-2738)")
    from shapely.geometry import LinearRing, Point, Polygon
    centro = Point(0.0, 0.0)
    if not Polygon(borda).covers(centro) or any(LinearRing(a).distance(centro) < diametro / 2.0 - 0.01
                                                for a in (borda, *vazios)):
        raise ErroPuncao(f"{nome}: pilar circular com parte da seção fora da laje; aumente a laje até a face do pilar ou "
                         "verifique à parte (D-2738)")


def furos_dos_vazios(vazios: tuple, b: float, h: float, d: float) -> list[geo.Furo]:
    """D-2736: o vazio cercado por lajes vizinhas, a menos de 10d do pilar b × h (cm), também sombreia o contorno como a abertura (19.5.2.6), pelo
    retângulo envolvente. O que envolve parte do pilar fica só com o corte no bordo."""
    saida = []
    for v in vazios:
        x0, x1, y0, y1 = _caixa(v)
        furo = geo.Furo(round((x0 + x1) / 2.0, 6), round((y0 + y1) / 2.0, 6), round(x1 - x0, 6), round(y1 - y0, 6))
        dist = math.hypot(max(0.0, x0 - b / 2.0, -b / 2.0 - x1), max(0.0, y0 - h / 2.0, -h / 2.0 - y1))
        if dist <= FUROS_ATE_D * d and not furo.sobrepoe_pilar(b, h):
            saida.append(furo)
    return saida


def posicao(pavimento, caixa_m, d_m: float, angulo: float = 0.0, centro=(0.0, 0.0)) -> str:
    """Seletor 3 × 3 do CalcPunc pelas faces livres (ponto a 2d do meio da face fora de laje maciça). Pilar girado:
    `caixa_m` no sistema do pilar (girado de −`angulo` em torno de `centro`) e os pontos voltam ao global."""
    x0, x1, y0, y1 = caixa_m
    xm, ym, a = (x0 + x1) / 2.0, (y0 + y1) / 2.0, 2.0 * d_m
    pontos = ((pm.ESQUERDA, (x0 - a, ym)), (pm.DIREITA, (x1 + a, ym)), (pm.INFERIOR, (xm, y0 - a)),
              (pm.SUPERIOR, (xm, y1 + a)))
    pontos = tuple((nome, _girar(p, angulo, centro) if angulo else p) for nome, p in pontos)
    livres = {nome for nome, p in pontos if not _em_laje_macica(pavimento, p, furos_contam=False)}
    # L.10n4 (D-503): o C′ a 2d da face cortaria as nervuras (cubetas): o capitel tem de cobri-lo
    curtas = [nome for nome, p in pontos if nome in livres and _em_nervurada(pavimento, p)]
    if curtas:
        raise ErroPuncao(f"capitel não cobre o contorno C′ a 2d = {a * 100:.0f} cm da face do pilar (lado "
                         f"{', '.join(curtas)}): aumente o capitel (19.5.1, D-503)")
    nome = _posicao_das_faces(livres)
    if nome is not None:
        return nome
    raise ErroPuncao("faces livres opostas (laje estreita) não têm posição no CalcPunc: " + ", ".join(sorted(livres)))


def _posicao_das_faces(livres) -> str | None:
    for nome, faces in pm.POSICOES.items():
        if faces == frozenset(livres):
            return nome
    return None


def faces_com_viga(pavimento, poli, centro, angulo: float = 0.0) -> frozenset[str]:
    """Faces do pilar (no sistema dele, girado de `angulo`) a que as vigas chegam: cada trecho do eixo que toca o pilar entra pela face da direção dominante
    do trecho (|Δx| ≥ |Δy| → faces esquerda/direita), do lado de cada extremidade fora do pilar (CalcPunc D43)."""
    faces = set()
    vigas = vigas_no_pilar(pavimento, poli)
    if angulo:                                           # pilar girado: as faces no sistema do pilar (D-492)
        poli = [_girar(q, -angulo, centro) for q in poli]
    for v in vigas:
        pts = [_girar(q, -angulo, centro) for q in v.pontos] if angulo else list(v.pontos)
        for a, b in zip(pts, pts[1:]):
            if not _toca(a, b, poli):
                continue
            em_x = abs(b[0] - a[0]) >= abs(b[1] - a[1])
            for q in (a, b):
                if pg.ponto_no_poligono(q, poli) != pg.FORA:
                    continue
                if em_x:
                    faces.add(pm.DIREITA if q[0] > centro[0] else pm.ESQUERDA)
                else:
                    faces.add(pm.SUPERIOR if q[1] > centro[1] else pm.INFERIOR)
    return frozenset(faces)


QUASE_QUADRADO = 1.2          # CalcPunc montagem.QUASE_QUADRADO: C1/C2 abaixo disso a viga numa direção é desconsiderada


@dataclass
class TratamentoVigas:
    """Como as vigas entram (CalcPunc `montagem.tratamento_vigas`, D43/D54/D55 aprovadas em 18/10/2026)."""
    direcao: str = "xy"                  # "xy", "x" ou "y" (linhas de armadura, D55)
    sem_puncao: bool = False             # D54
    faces_viga: frozenset[str] = frozenset()
    vigas_na_posicao: bool = False       # D43: as faces com viga viram borda livre enquanto couberem
    regra: str = ""


def tratamento_vigas(faces: frozenset[str], b_cm: float, h_cm: float, retangular: bool) -> TratamentoVigas:
    """Regra automática do CalcPunc (montagem.tratamento_vigas), sem a escolha manual:
    - nenhuma viga: normal;
    - vigas nas duas direções: sem armadura de punção (D54);
    - seção não retangular: armar normalmente, faces com viga na posição;
    - pilar quase quadrado (C1/C2 < 1,2) ou viga chegando à face longa: vigas desconsideradas;
    - viga chegando à face curta: armar só na outra direção (D55), linhas saindo das faces paralelas à viga."""
    v = faces & {pm.ESQUERDA, pm.DIREITA}
    hz = faces & {pm.INFERIOR, pm.SUPERIOR}
    if not faces:
        return TratamentoVigas(regra="sem viga")
    if v and hz:
        return TratamentoVigas(sem_puncao=True, faces_viga=faces, vigas_na_posicao=True,
                               regra="vigas nas duas direções: sem armadura de punção (CalcPunc D54)")
    if not retangular:
        return TratamentoVigas(faces_viga=faces, vigas_na_posicao=True,
                               regra="viga numa direção em seção não retangular: armar normalmente")
    face_viga, face_outra = (h_cm, b_cm) if v else (b_cm, h_cm)
    razao = max(b_cm, h_cm) / min(b_cm, h_cm)
    if razao < QUASE_QUADRADO:
        return TratamentoVigas(regra=f"viga numa direção, pilar quase quadrado (C1/C2 = {razao:.2f} < 1,2): vigas "
                                     "desconsideradas; confira a regra")
    if face_viga > face_outra:
        return TratamentoVigas(regra="viga chega à face longa: vigas desconsideradas (CalcPunc D55)")
    outra = "y" if v else "x"
    return TratamentoVigas(direcao=outra, faces_viga=faces, vigas_na_posicao=True,
                           regra=f"viga chega à face curta: armar só em {outra} (CalcPunc D55)")


def posicao_com_vigas(livres_laje: frozenset[str], faces_viga: frozenset[str]) -> tuple[frozenset[str], list[str]]:
    """D43 do CalcPunc: as faces com viga entram como bordas livres uma a uma (ordem de LADOS) enquanto a posição
    couber no seletor 3 × 3; as que não cabem ficam com o C′ passando por elas, com aviso."""
    livres, fora = set(livres_laje), []
    for f in pm.LADOS:
        if f not in faces_viga or f in livres:
            continue
        if _posicao_das_faces(livres | {f}) is not None:
            livres.add(f)
        else:
            fora.append(f)
    return frozenset(livres), fora


def furos_perto(laje, centro, caixa_m, d_m: float, angulo: float = 0.0) -> list[geo.Furo]:
    """Aberturas a menos de 10d, pelo retângulo envolvente (no sistema do pilar girado: o envolvente do furo girado,
    maior que o real, conservador)."""
    x0, x1, y0, y1 = caixa_m
    saida = []
    for f in laje.furos:
        fx0, fx1, fy0, fy1 = _caixa([_girar(q, -angulo, centro) for q in f] if angulo else f)
        dist = math.hypot(max(0.0, fx0 - x1, x0 - fx1), max(0.0, fy0 - y1, y0 - fy1))
        if dist <= FUROS_ATE_D * d_m:
            saida.append(geo.Furo(round(((fx0 + fx1) / 2.0 - centro[0]) * 100.0, 6),
                                  round(((fy0 + fy1) / 2.0 - centro[1]) * 100.0, 6),
                                  round((fx1 - fx0) * 100.0, 6), round((fy1 - fy0) * 100.0, 6)))
    return saida


# --- esforços --------------------------------------------------------------------------------------------------------
def nos_do_pilar(snap, pilar_id: str) -> list[str]:
    return sorted({v.no for v in snap.vinculos if any(o.elemento_id == pilar_id for o in v.origem)})


def _barras_de_viga_no_pilar(snap, nos: set[str], vigas: frozenset[str]) -> list[tuple[str, int]]:
    """(barra, deslocamento da ponta nas 12 forças: 0 = i, 6 = j) das barras de grelha das vigas dadas que nascem num
    nó do pilar."""
    saida = []
    # K.3d5k2 (D-1078): com o trecho rígido da viga dentro do pilar (`grelha_trecho_rigido_vigas`), a barra da viga
    # nasce na ponta do elo rígido que sai do nó do pilar; o elo não leva carga, então a força que a barra entrega
    # nessa ponta é a que chega ao nó do pilar (equilíbrio do corpo rígido)
    nos = set(nos) | {o for b in snap.barras if b.tipo == "elo_rigido"
                      and any(x.motivo == "trecho_rigido_viga" for x in b.origem)
                      for n, o in ((b.no_i, b.no_j), (b.no_j, b.no_i)) if n in nos}
    for b in snap.barras:
        # PRE.6b: a peça pré-moldada chega ao pilar pela barra rígida, que tem o esforço dela
        assentada = b.tipo == "elo_rigido" and any(o.motivo == MOTIVO_APOIO_DA_PECA for o in b.origem)
        if not (b.tipo == "grelha_viga" or assentada) or not any(o.elemento_id in vigas for o in b.origem):
            continue
        saida += [(b.id, k) for k, no in ((0, b.no_i), (6, b.no_j)) if no in nos]
    return saida


def esforcos_do_pilar(proc, pilar_id: str, centro, vigas: frozenset[str] | set[str] = frozenset()
                      ) -> list[EsforcoPilar]:
    """Por combinação de ELU da grelha resolvida (`vigas.processamento.resolver_grelha`).

    Com `vigas` (D-491 item 5): FSd da laje = reação do pilar − força vertical que as barras dessas vigas entregam aos
    nós do pilar (equilíbrio do nó, Σ Fz = 0: a reação vertical é a soma das forças do nó nas barras, componente z
    global das 12 forças locais das pontas pelos eixos da barra). Os momentos desbalanceados continuam os da reação
    total (inclui o que a viga leva ao pilar; a favor da segurança)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    snap = proc.snapshot
    nos = nos_do_pilar(snap, pilar_id)
    if not nos:
        raise ErroPuncao("o pilar não apoia a grelha da planta")
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    pontas = _barras_de_viga_no_pilar(snap, set(nos), frozenset(vigas)) if vigas else []
    eixos = next(iter(proc.resultados.values())).eixos if pontas else {}
    saida = []
    for c in proc.combinacoes:
        if c.finalidade != cb.ELU:
            continue
        comb = cm.combinar(proc.resultados, c)
        r = comb.reacoes
        f = mx = my = 0.0
        for no in nos:
            rr = r.get(no)
            if rr is None:
                continue
            x, y = xy[no][0] - centro[0], xy[no][1] - centro[1]
            f += rr[2]
            mx += y * rr[2] + rr[3]
            my += -x * rr[2] + rr[4]
        if pontas:
            for barra, k in pontas:
                fb, ez = comb.esforcos.get(barra), eixos.get(barra)
                if fb is not None and ez is not None:
                    f -= sum(fb[k + i] * ez[i][2] for i in range(3))
        saida.append(EsforcoPilar(c.nome, f, -my, mx))
    return saida


def do_portico_ao_pilar(lidos) -> list[EsforcoPilar]:
    """Os (combinação, F, Mx, My) de `do_portico.calcular` como `EsforcoPilar`."""
    return [EsforcoPilar(nome, f, -my, mx) for nome, f, mx, my in lidos]


SEM_ETAPAS = "punção sem as etapas de montagem, porque o pórtico delas não resolveu"


def esforcos_da_puncao(projeto, edificio, pavimento_id: str, proc, pilar, centro, vigas=frozenset(), avisos=None,
                       do_portico=None, das_etapas=None) -> tuple[list[EsforcoPilar], str]:
    """`_da_acabada` com os das etapas de montagem do pré-moldado (PRE.10b, D-3616). `das_etapas`: os da planta
    já lidos (`do_portico.das_etapas_na_planta`)."""
    from estructo.puncao import do_portico as dp
    es, origem = _da_acabada(projeto, edificio, pavimento_id, proc, pilar, centro, vigas, avisos, do_portico)
    if das_etapas is None:
        das_etapas = dp.das_etapas_na_planta(projeto, edificio, pavimento_id)
        if das_etapas is None and avisos is not None:
            avisos.append(f"{pilar.nome}: {SEM_ETAPAS}")
    return es + list((das_etapas or {}).get(pilar.id, ())), origem


def _da_acabada(projeto, edificio, pavimento_id: str, proc, pilar, centro, vigas=frozenset(), avisos=None,
                do_portico=None) -> tuple[list[EsforcoPilar], str]:
    """(esforços, de onde vêm). VI.11e6c (D-2739): no Modelo VI, o pilar sem viga toma os esforços do pórtico espacial, como o TQS
    (`puncao.do_portico`); nos outros casos, os da grelha do pavimento (`esforcos_do_pilar`). `do_portico`: os da planta
    já lidos por quem calcula a planta inteira."""
    from estructo.puncao import do_portico as dp
    if not vigas and dp.vale(projeto, edificio, pavimento_id):
        if do_portico is None:
            do_portico = dp.da_planta(projeto, edificio, pavimento_id)
        lidos = (do_portico or {}).get(pilar.id)
        if lidos:
            return do_portico_ao_pilar(lidos), "pórtico espacial"
        if avisos is not None:
            avisos.append(f"{pilar.nome}: {dp.SEM_PORTICO}")
    return esforcos_do_pilar(proc, pilar.id, centro, vigas), "grelha do pavimento"


def esforcos_do_portico(projeto, edificio, pavimento, pilares) -> dict | None:
    """Os esforços da planta pelo pórtico para `esforcos_da_puncao`, lidos uma vez ({}: o pórtico não resolveu); None
    quando a planta não os usa (Modelo IV, critério desligado ou nenhum dos `pilares` sem viga)."""
    from estructo.puncao import do_portico as dp
    if not dp.vale(projeto, edificio, pavimento.id):
        return None
    secoes = [secao_do_pilar(edificio, pavimento, p) for p in pilares]
    if not any(s is not None and not vigas_no_pilar(pavimento, s[0]) for s in secoes):
        return None
    return dp.da_planta(projeto, edificio, pavimento.id) or {}


def girar_esforcos(esforcos: list[EsforcoPilar], angulo: float) -> list[EsforcoPilar]:
    """Os momentos (F·ex, F·ey) no sistema do pilar girado de `angulo`: a excentricidade é um vetor no plano, então
    ex′ = ex·cos θ + ey·sen θ e ey′ = −ex·sen θ + ey·cos θ (rotação de eixos)."""
    if not angulo:
        return esforcos
    co, si = math.cos(angulo), math.sin(angulo)
    return [replace(e, m_dir_x=e.m_dir_x * co + e.m_dir_y * si, m_dir_y=-e.m_dir_x * si + e.m_dir_y * co)
            for e in esforcos]


def carregamentos(esforcos: list[EsforcoPilar], livres: frozenset[str]) -> list[calc.Carregamento]:
    """Em tf e tf·m, convenção do CalcPunc (m["x"] = Myk, m["y"] = Mxk; na borda, positivo para dentro da laje)."""
    sx = -1.0 if pm.DIREITA in livres else 1.0
    sy = -1.0 if pm.SUPERIOR in livres else 1.0
    return [calc.Carregamento(e.combinacao, e.f / KN_POR_TF, sy * e.m_dir_y / KN_POR_TF, sx * e.m_dir_x / KN_POR_TF)
            for e in esforcos]


# --- entrada ---------------------------------------------------------------------------------------------------------
def alturas_uteis(h_cm: float, c_cm: float, phi_flexao_mm: float, phi_t_mm: float | None) -> tuple[float, float]:
    """(dx, dy) em cm pela regra do CalcPunc (`projeto.alturas_uteis`, camada externa em x)."""
    if phi_t_mm:
        c_cm += phi_t_mm / 10.0
    f = phi_flexao_mm / 10.0
    return h_cm - c_cm - f / 2.0, h_cm - c_cm - f - f / 2.0


ATE_O_CG_CM = 1.0                # do cobrimento ao centro da armadura negativa na punção do TQS (D-3020)


def altura_util_tqs(h_cm: float, c_cm: float) -> float:
    """D-3020: a altura útil única da punção do TQS, cm: h − (cobrimento + 1,0 cm), sem descontar o estribo de punção nem
    separar as camadas."""
    return h_cm - c_cm - ATE_O_CG_CM


FOLGA_BORDO = 0.05               # m: a barra que chega a até isto do bordo livre conta como ancorada nele (D-3021)


# --- L.10n7 (D-506): ρ pelas barras do capitel ------------------------------------------------------------------------
@dataclass
class TaxaFlexao:
    """A taxa de uma direção das barras de cima (19.5.3.2) contada nas barras do capitel (L.10n7, D-506)."""
    direcao: str
    bitola: float            # mm, a maior das barras contadas (0 = sem barras: ρ mínima)
    barras: int              # barras dentro da faixa de referência
    area: float              # cm², das barras contadas
    largura: float           # m, da faixa de referência (pilar + 3d de cada lado, até a borda da laje)
    d: float                 # cm
    rho: float               # adimensional
    necessaria: bool = False # D-3945: a área é a do aço necessário das barras contadas, não a delas

    @property
    def texto(self) -> str:
        if self.necessaria and self.area > 0.0:
            return (f"ρ{self.direcao} = {_br(self.area, 2)} cm² necessários / ({_br(self.largura * 100.0, 1)} × {_br(self.d, 2)}) = "
                    f"{_br(self.rho * 100.0, 3)} %")
        if not self.barras:
            return f"ρ{self.direcao} = mínima da Tabela 17.3 = {_br(self.rho * 100.0, 3)} % (sem barra de cima sobre o pilar)"
        return (f"ρ{self.direcao} = {self.barras} ø {_br(self.bitola, 1).replace(',0', '')} "
                f"({_br(self.area, 2)} cm²) / ({_br(self.largura * 100.0, 1)} × {_br(self.d, 2)}) = "
                f"{_br(self.rho * 100.0, 3)} %")


def faixa_de_referencia(p0: float, p1: float, d_m: float, lim0: float, lim1: float) -> tuple[float, float]:
    """19.5.3.2: a largura das taxas é a dimensão do pilar mais 3d de cada lado; junto da borda vale a distância até
    ela, quando menor que 3d. Coordenadas em m, na direção transversal às barras."""
    return max(lim0, p0 - 3.0 * d_m), min(lim1, p1 + 3.0 * d_m)


def barras_da_faixa_dentro(faixa, direcao: str, b0: float, b1: float, fora=()) -> int:
    """Quantas barras da `faixa` (armacao.Faixa: 1ª e última barra em `inicio` e `fim`, `quantidade` igualmente
    espaçadas) ficam em [b0, b1], na coordenada transversal às barras da `direcao`; as que caem nos intervalos `fora` não contam."""
    i = 1 if direcao == "x" else 0
    c0, c1, n = float(faixa.inicio[i]), float(faixa.fim[i]), int(faixa.quantidade)
    if n <= 0:
        return 0
    pos = [c0] if n == 1 else [c0 + k * (c1 - c0) / (n - 1) for k in range(n)]
    return sum(1 for t in pos if b0 - 1e-6 <= t <= b1 + 1e-6 and not any(a - 1e-6 <= t <= b + 1e-6 for a, b in fora))


def barras_de_cima_sobre(posicoes, direcao: str, u0: float, u1: float) -> list:
    """(PosicaoLaje, Faixa) das barras de cima distribuídas por espaçamento, na `direcao`, com o trecho reto cobrindo
    [u0, u1] (ao longo delas). Ficam de fora as barras por nervura e as 2 barras dos cantos do U da borda livre (barras
    construtivas da figura 20.1): conservador (D-506)."""
    from estructo.lajes import dimensionamento as ldm
    from estructo.lajes import nervurada as nv
    j = 0 if direcao == "x" else 1
    saida = []
    for p in posicoes or ():
        if (p.face != ldm.SUPERIOR or p.por_nervura or p.papel == nv.PAPEL_BORDA_LIVRE
                or p.espacamento <= 0.0):
            continue
        for f in p.faixas:
            if _direcao_da_faixa(p, f) != direcao:
                continue
            a, b = sorted((float(f.eixo[0][j]), float(f.eixo[-1][j])))
            if a <= u0 + 1e-6 and b >= u1 - 1e-6:
                saida.append((p, f))
    return saida


def _largura_livre(a: float, b: float, cobertos) -> float:
    """m de [a, b] fora dos trechos `cobertos` (que podem se sobrepor)."""
    livre, t = 0.0, a
    for c0, c1 in sorted(cobertos):
        if c0 >= b:
            break
        livre += max(0.0, c0 - t)
        t = max(t, c1)
    return livre + max(0.0, b - t)


def taxa_na_direcao(posicoes, direcao: str, caixa_pilar, d_m: float, limites, d_de_phi, rho_min: float,
                    bordos=(False,) * 4, necessaria: dict | None = None) -> TaxaFlexao:
    """L.10n7 (D-506): ρ da `direcao` pelas barras de cima que passam sobre o pilar (trecho reto cobrindo a face do
    pilar mais 3d dos dois lados) e caem na faixa de referência (19.5.3.2); ρ = ΣAs/(largura·d), a largura inteira
    mesmo onde a faixa sai do capitel (lá as barras das nervuras não contam: conservador). `caixa_pilar` = (x0, x1,
    y0, y1) m; `limites` = (x0, x1, y0, y1) m da laje; `d_de_phi(φ) -> d` (cm) da direção; sem barra: `rho_min`. `bordos`:
    quais dos `limites` são bordo livre; neles a barra que chega ao bordo conta, com menos de 3d além do pilar (D-3021). `necessaria`: a chave de cada faixa ->
    (As necessária em cm²/m, t0, t1), para ρ com o aço necessário na largura da faixa, sem contar barras (D-3945)."""
    x0, x1, y0, y1 = caixa_pilar
    lx0, lx1, ly0, ly1 = limites
    (u0, u1), (p0, p1), (l0, l1) = ((x0, x1), (y0, y1), (ly0, ly1)) if direcao == "x" else \
        ((y0, y1), (x0, x1), (lx0, lx1))
    b0, b1 = faixa_de_referencia(p0, p1, d_m, l0, l1)
    (e0, e1), (livre0, livre1) = (limites[:2], bordos[:2]) if direcao == "x" else (limites[2:], bordos[2:])
    ate0, ate1 = u0 - 3.0 * d_m, u1 + 3.0 * d_m
    if livre0:
        ate0 = max(ate0, e0 + FOLGA_BORDO)
    if livre1:
        ate1 = min(ate1, e1 - FOLGA_BORDO)
    sobre = barras_de_cima_sobre(posicoes, direcao, ate0, ate1)
    n, area, phi = 0, 0.0, 0.0
    # D-3021: faixas de pilares desalinhados se sobrepõem na mesma camada; no trecho comum conta só a de mais aço por metro
    from estructo.lajes import dimensionamento as ldm
    i, cobertos = (1 if direcao == "x" else 0), []
    pedida = necessaria or {}

    def por_metro(p, f):
        return pedida[f.chave][0] if f.chave in pedida else pm.area_barra(p.bitola) / p.espacamento

    for p, f in sorted(sobre, key=lambda pf: -por_metro(*pf)):
        negativo = p.papel == ldm.NEGATIVA_PILAR
        k = barras_da_faixa_dentro(f, direcao, b0, b1, cobertos if negativo else ())
        if f.chave in pedida:
            as_m, t0, t1 = pedida[f.chave]
            aco = as_m * _largura_livre(max(t0, b0), min(t1, b1), cobertos)
        else:
            t0, t1 = sorted((float(f.inicio[i]), float(f.fim[i])))
            aco = k * pm.area_barra(p.bitola)
        if negativo:
            cobertos.append([t0, t1])
        if aco > 0.0:
            n += k
            area += aco
            phi = max(phi, float(p.bitola))
    if area <= 0.0:
        return TaxaFlexao(direcao, 0.0, 0, 0.0, b1 - b0, d_de_phi(None), rho_min)
    d = d_de_phi(phi)
    return TaxaFlexao(direcao, phi, n, area, b1 - b0, d, area / ((b1 - b0) * 100.0 * d), necessaria is not None)


def taxas_do_capitel(posicoes, caixa_pilar, limites, h_cm: float, c_cm: float, phi_t_mm: float | None,
                     phi_padrao_mm: float, rho_min: float, d_unico: float | None = None, bordos=(False,) * 4,
                     necessaria: dict | None = None) -> tuple[TaxaFlexao, TaxaFlexao]:
    """(ρx, ρy) pelas barras do capitel (L.10n7, D-506). Alturas úteis pela regra do CalcPunc (`alturas_uteis`: estribo
    entre a face e as barras, camada externa em x) com a bitola REAL de cada direção (revisão da D-490):
    dx = h − c − φt − φx/2, dy = h − c − φt − φx − φy/2; sem barra numa direção, a bitola dos critérios. A faixa de
    referência usa o d médio; duas passadas (a 1ª com a bitola dos critérios). `d_unico` (cm): a altura útil das duas direções,
    no lugar dessa regra (`altura_util_tqs`, D-3020)."""
    ct = c_cm + (phi_t_mm / 10.0 if phi_t_mm else 0.0)
    phis = {"x": phi_padrao_mm, "y": phi_padrao_mm}

    def ds(px, py):
        if d_unico is not None:
            return d_unico, d_unico
        return h_cm - ct - px / 20.0, h_cm - ct - px / 10.0 - py / 20.0

    taxas = {}
    for _ in range(2):
        dx, dy = ds(phis["x"], phis["y"])
        d_m = (dx + dy) / 200.0
        taxas = {"x": taxa_na_direcao(posicoes, "x", caixa_pilar, d_m, limites,
                                      lambda f, ph=phis: ds(f or ph["x"], ph["y"])[0], rho_min, bordos, necessaria),
                 "y": taxa_na_direcao(posicoes, "y", caixa_pilar, d_m, limites,
                                      lambda f, ph=phis: ds(ph["x"], f or ph["y"])[1], rho_min, bordos, necessaria)}
        novas = {k: (t.bitola or phi_padrao_mm) for k, t in taxas.items()}
        if novas == phis:
            break
        phis = novas
    # a bitola de y entra no dx só pela camada de cima; refaz o d de cada direção com as bitolas finais
    dx, dy = ds(phis["x"], phis["y"])
    tx, ty = taxas["x"], taxas["y"]
    if tx.area > 0.0:
        tx.rho, tx.d = tx.area / (tx.largura * 100.0 * dx), dx
    else:
        tx.d = dx
    if ty.area > 0.0:
        ty.rho, ty.d = ty.area / (ty.largura * 100.0 * dy), dy
    else:
        ty.d = dy
    return tx, ty


def positivo_sobre(posicoes, direcao: str, caixa_pilar):
    """L.7c2 (D-495 item 3): a camada de baixo (`calc.Barras`, φ mm e s cm) da `direcao` que atravessa o pilar, para o
    colapso progressivo (19.5.4: As,ccp = barras de baixo que cruzam as faces do pilar). Conta a barra distribuída por
    espaçamento com o trecho reto cobrindo o pilar na direção dela e a distribuição cobrindo a face transversal;
    com mais de uma, a de menor As/m (conservador). None se nenhuma atravessa (o colapso fica «a conferir»)."""
    from estructo.lajes import dimensionamento as ldm
    x0, x1, y0, y1 = caixa_pilar
    (u0, u1), (p0, p1) = ((x0, x1), (y0, y1)) if direcao == "x" else ((y0, y1), (x0, x1))
    j, i = (0, 1) if direcao == "x" else (1, 0)
    melhor = None
    for p in posicoes or ():
        if p.face != ldm.INFERIOR or p.por_nervura or p.espacamento <= 0.0 \
                or p.papel == PAPEL_COLAPSO:          # L.7c3: as adicionais contam à parte (`adicionais_sobre`)
            continue
        for f in p.faixas:
            if _direcao_da_faixa(p, f) != direcao:
                continue
            a, b = sorted((float(f.eixo[0][j]), float(f.eixo[-1][j])))
            c0, c1 = sorted((float(f.inicio[i]), float(f.fim[i])))
            if a <= u0 + 1e-6 and b >= u1 - 1e-6 and c0 <= p0 + 1e-6 and c1 >= p1 - 1e-6:
                cam = calc.Barras(float(p.bitola), round(float(p.espacamento) * 100.0, 6))
                if melhor is None or cam.as_por_m < melhor.as_por_m:
                    melhor = cam
    return melhor


PAPEL_COLAPSO = "contra colapso progressivo"      # = lajes.colapso.PAPEL (L.7c3, D-496)


def _direcao_da_faixa(p, f) -> str:
    """A direção das barras da faixa `f` da posição `p`: posições iguais em direções diferentes dividem a marca
    (`armacao.Faixa.direcao`; fatia 4 junta as faixas numa posição só), então vale a da faixa, e a da posição só
    quando a faixa não diz (D-1083: o negativo da laje lisa sobre o P7 em y foi juntado ao de x)."""
    return f.direcao or p.direcao


def chave_colapso(pilar_nome: str, direcao: str) -> str:
    """A chave da faixa das barras adicionais contra colapso de um pilar (L.7c3)."""
    return f"ccp:{pilar_nome}:{direcao}"


def adicionais_sobre(posicoes, pilar_nome: str) -> tuple:
    """L.7c3 (D-496): (n, φ mm) das barras de baixo adicionais contra colapso sobre o pilar, em x e em y (None onde
    não há)."""
    saida = []
    for d in ("x", "y"):
        achou = None
        for p in posicoes or ():
            if p.papel == PAPEL_COLAPSO:
                n = sum(f.quantidade for f in p.faixas
                        if f.chave == chave_colapso(pilar_nome, d) and _direcao_da_faixa(p, f) == d)
                if n:
                    achou = (n, float(p.bitola))
        saida.append(achou)
    return tuple(saida)


def _laje_processada(projeto, edificio, pav, laje, lajes, proc):
    if lajes is None or laje.id not in lajes.lajes:
        from estructo.lajes import processamento as lpr
        lajes = lpr.processar_pavimento(projeto, edificio, pav.id, proc=proc, lajes=[laje.id])
    lp = lajes.lajes.get(laje.id)
    if lp is None or lp.erro is not None or lp.armacao is None:
        return None
    return lp


def _bordos_livres(pavimento, limites, centro) -> tuple[bool, bool, bool, bool]:
    """D-3021: quais dos `limites` (x0, x1, y0, y1) da laje são bordo livre na linha do pilar (sem outra laje logo além)."""
    x0, x1, y0, y1 = limites
    cx, cy = centro
    alem = ((x0 - FOLGA_BORDO, cy), (x1 + FOLGA_BORDO, cy), (cx, y0 - FOLGA_BORDO), (cx, y1 + FOLGA_BORDO))
    return tuple(not any(pg.ponto_no_poligono(p, x.contorno) != pg.FORA for x in pavimento.lajes if len(x.contorno) >= 3)
                 for p in alem)


def _taxas_pelas_barras(projeto, edificio, pav, laje, poli, lajes, proc, h, c, phi_t, phi_f, rho_min, pilar_nome, d_unico=None,
                        aco_necessario=False) -> tuple[tuple[TaxaFlexao, TaxaFlexao], str, object] | None:
    """As taxas do pilar pelas barras dimensionadas: num capitel da nervurada (L.10n7, D-506) ou num pilar interno da
    laje lisa maciça com o negativo sobre ele (L.7c1, D-1031; L.7c2, D-495). (taxas, origem, laje processada); None
    nos outros casos ou se a laje não se armou (aí valem os critérios, D-490)."""
    cx, cy = pg.centroide(poli)
    if any(pg.ponto_no_poligono((cx, cy), cap) != pg.FORA for cap in capiteis(laje)):
        origem = "capitel"
    elif getattr(laje, "nervura", None) is None and laje.tipo == "Maciça":
        origem = "negativo sobre o pilar"
    else:
        return None
    lp = _laje_processada(projeto, edificio, pav, laje, lajes, proc)
    if lp is None:
        return None
    necessaria = None
    if origem != "capitel":
        from estructo.lajes import dimensionamento as ldm
        # só o pilar interno que recebeu o negativo da L.7c1; os outros seguem os critérios (sem mudança)
        if not any(f.pilar == pilar_nome and f.camada.papel == ldm.NEGATIVA_PILAR for f in lp.faixas_pilar):
            return None
        if aco_necessario:
            # a faixa de borda leva na planta a chave «lado:t0», sem o nome da faixa de esforços
            necessaria = {(f"{f.pilar.removeprefix('borda ')}:{f.t0:.3f}" if f.zona == "borda" else f.chave):
                          (min(f.camada.as_necessaria, f.camada.as_efetiva), f.t0, f.t1) for f in lp.faixas_pilar}
    xs, ys = [q[0] for q in laje.contorno], [q[1] for q in laje.contorno]
    limites = (min(xs), max(xs), min(ys), max(ys))
    return (taxas_do_capitel(lp.armacao.posicoes, _caixa(poli), limites, h, c, phi_t, phi_f, rho_min, d_unico,
                             _bordos_livres(pav, limites, (cx, cy)), necessaria), origem, lp)


def puncao_do_pilar(projeto, edificio, pavimento_id: str, pilar, proc, lajes=None, do_portico=None, das_etapas=None,
                    gamas_n=None) -> PuncaoPilar:
    """Monta a entrada, calcula e detalha. ErroPuncao quando o pilar não entra nesta fatia. `do_portico` e `das_etapas`: os
    esforços da planta já lidos (`esforcos_da_puncao`); `gamas_n`: o γn das lajes em balanço dela (`balanco.gamas_do_pavimento`)."""
    from estructo.lajes import balanco as bl
    from estructo.lajes.processamento import cobrimento_da_laje
    from estructo.vigas.parametros import rho_min_tabela
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    secao = secao_do_pilar(edificio, pav, pilar)
    if secao is None:
        raise ErroPuncao(f"{pilar.nome}: não apoia a planta")
    poli, lance = secao
    laje = laje_do_pilar(pav, poli)
    if laje is None:
        raise ErroPuncao(f"{pilar.nome}: sem laje maciça sobre o pilar")
    cp_pilar, centro, ang = pilar_calcpunc(pilar, poli, lance)
    poli_l = [_girar(q, -ang, centro) for q in poli] if ang else poli        # no sistema do pilar (D-492)
    trat = tratamento_vigas(faces_com_viga(pav, poli, centro, ang), cp_pilar.b, cp_pilar.h,
                            retangular=not cp_pilar.circular)
    armadura = str(_crit(projeto, edificio, "puncao_armadura", pav.id))
    tipo, estilo = ARMADURAS[armadura]
    phi = float(_crit(projeto, edificio, "puncao_bitola", pav.id))
    if phi not in pm.BITOLAS_MM:
        raise ErroPuncao(f"bitola de punção {phi:g} mm fora da lista do CalcPunc")
    phi_f = float(_crit(projeto, edificio, "puncao_bitola_flexao", pav.id))
    rho = float(_crit(projeto, edificio, "puncao_rho_flexao", pav.id))
    fck = float(edificio.fck_do_pavimento(pav))
    h = round(laje.espessura * 100.0, 6)
    c = round(cobrimento_da_laje(edificio) * 100.0, 6)
    d_unico = altura_util_tqs(h, c) if _sim(_crit(projeto, edificio, "puncao_altura_util_tqs", pav.id)) else None
    dx, dy = (d_unico, d_unico) if d_unico is not None else alturas_uteis(h, c, phi_f, phi if tipo == pm.ESTRIBO else None)
    avisos = []
    if d_unico is not None:
        avisos.append(f"{pilar.nome}: altura útil d = h − (cobrimento + 1,0 cm) = {_br(d_unico, 1)} cm nas duas direções, como o TQS, "
                      "sem descontar o estribo de punção (D-3020)")
    rho_x = rho_y = None
    taxas = None
    origem, lp_barras, pos_x, pos_y = "", None, None, None
    adic_x = adic_y = None
    if bool(_crit(projeto, edificio, "puncao_rho_pelas_barras", pav.id)):
        achado = _taxas_pelas_barras(projeto, edificio, pav, laje, poli, lajes, proc, h, c,
                                     phi if tipo == pm.ESTRIBO else None, phi_f, rho_min_tabela(fck), pilar.nome, d_unico,
                                     _sim(_crit(projeto, edificio, "puncao_rho_aco_necessario", pav.id)))
        if achado is not None:
            taxas, origem, lp_barras = achado
    if taxas is not None:
        # L.10n7 (D-506) e L.7c2 (D-495): ρ e d pelas barras de cima sobre o pilar, como foram armadas
        tx, ty = taxas
        dx, dy = round(tx.d, 6), round(ty.d, 6)
        rho_x, rho_y = tx.rho * 100.0, ty.rho * 100.0
        if ang:
            # pilar girado: as barras são globais; nas duas direções do pilar, a menor (conservador, D-506 item 5)
            rho_x = rho_y = min(rho_x, rho_y)
        if origem == "capitel":
            avisos.append(f"{pilar.nome}: taxas pelas barras do capitel (19.5.3.2, D-506): {tx.texto}; {ty.texto}")
        else:
            avisos.append(f"{pilar.nome}: taxas pel{'o aço necessário' if tx.necessaria or ty.necessaria else 'as barras'} do negativo sobre o pilar "
                          f"(19.5.3.2, D-495{', D-3945' if tx.necessaria or ty.necessaria else ''}): "
                          f"{tx.texto}; {ty.texto}")
            if not ang:
                # L.7c2 (D-495 item 3): colapso progressivo (19.5.4) pelas barras de baixo que atravessam o pilar
                caixa_g = _caixa(poli)
                pos_x = positivo_sobre(lp_barras.armacao.posicoes, "x", caixa_g)
                pos_y = positivo_sobre(lp_barras.armacao.posicoes, "y", caixa_g)
                adic_x, adic_y = adicionais_sobre(lp_barras.armacao.posicoes, pilar.nome)
    elif rho <= 0.0:
        rho = rho_min_tabela(fck) * 100.0
        avisos.append(f"ρ da armadura de flexão = mínima da Tabela 17.3 ({_br(rho, 3)} %), hipótese conservadora (D-490)")
    rho_x = rho if rho_x is None else rho_x
    rho_y = rho if rho_y is None else rho_y
    caixa = _caixa(poli_l)
    pos = posicao(pav, caixa, (dx + dy) / 200.0, ang, centro)
    if ang:
        avisos.append(f"{pilar.nome}: pilar girado {_br(math.degrees(ang), 1)}°: verificação e detalhe no sistema do "
                      "pilar (x e y nas faces dele), esforços e aberturas girados para ele (D-492)")
    if trat.faces_viga or trat.regra != "sem viga":
        avisos.append(f"{pilar.nome}: {trat.regra}; FSd da laje = reação do pilar menos o cortante das vigas no nó, "
                      "momentos da reação total (D-491)")
    if trat.vigas_na_posicao:
        livres, fora = posicao_com_vigas(pm.POSICOES[pos], trat.faces_viga)
        pos = _posicao_das_faces(livres)
        for f in fora:
            avisos.append(f"{pilar.nome}: face {f} com viga não cabe como borda livre na posição; o C′ passa por ela "
                          "(CalcPunc D43)")
    aberto = trat.regra == "sem viga" and _sim(_crit(projeto, edificio, "puncao_laje_contorno_aberto", pav.id))
    cp_pilar.posicao = pos
    ids_vigas = frozenset(v.id for v in vigas_no_pilar(pav, poli))
    esf, esforcos_de = esforcos_da_puncao(projeto, edificio, pav.id, proc, pilar, centro, ids_vigas, avisos, do_portico, das_etapas)
    esf = girar_esforcos(esf, ang)
    if not esf:
        raise ErroPuncao("o processamento não tem combinação de ELU")
    if gamas_n is None:
        gamas_n = bl.gamas_do_pavimento(edificio, pav, bl.fracao_do_criterio(projeto, edificio, pav))
    gama_n = bl.gama_n_no_pilar(laje, pav, poli, gamas_n)
    if gama_n > 1.0:                     # D-4173
        esf = [replace(e, f=e.f * gama_n, m_dir_x=e.m_dir_x * gama_n, m_dir_y=e.m_dir_y * gama_n) for e in esf]
        avisos.append(f"{pilar.nome}: laje em balanço com h = {h:g} cm: FSd e os momentos × γn = {_br(gama_n)} (NBR 6118, 13.2.4.1)")
    minima = str(_crit(projeto, edificio, "puncao_armadura_minima", pav.id))
    crit = pm.Criterios(kn_por_tf=KN_POR_TF, gama_f=1.0, fyk=500.0, rho_das_barras=False, detalhe_estribo=estilo,
                        momento_em_C=_sim(_crit(projeto, edificio, "puncao_momento_no_contorno_c", pav.id)),
                        armadura_obrigatoria=minima in ARMADURA_MINIMA,
                        obrigatoria_modo=ARMADURA_MINIMA.get(minima, pm.OBRIGATORIA_CONTORNO))
    lj = calc.Laje(h=h, dx=dx, dy=dy, fck=fck, rho_x=rho_x, rho_y=rho_y, cobrimento=c, pos_x=pos_x, pos_y=pos_y,
                  adic_x=adic_x, adic_y=adic_y)
    # LP.7a (D-1236): laje protendida, σcp e Σ Pk,inf·sen α pelos cabos em planta do pavimento
    from estructo.puncao import protensao as pt
    perdas = tuple(float(_crit(projeto, edificio, f"lajes_prot_{k}", pav.id)) for k in ("mu", "k", "acomodacao", "ep"))
    prot = pt.protensao_no_pilar(pav, poli, (dx + dy) / 2.0, h, cp_pilar.livres, ang, centro, perdas)
    if prot is not None and not _sim(_crit(projeto, edificio, "puncao_protensao", pav.id)):
        # D-2240 (Eng. Rodrigo, 13/12/2026, «como o TQS»): a punção automática do TQS não usa a protensão (D-1236);
        # sem o critério, σcp e Σ Pk,inf·sen α ficam nulos (a favor da segurança). Os cabos dentro do pilar continuam
        # contando contra o colapso progressivo (20.3.2.6).
        prot.sigma_cp = {k: 0.0 for k in prot.sigma_cp}
        prot.p_sen = 0.0
        prot.avisos.append("punção sem a protensão (σcp = 0 e Σ Pk,inf·sen α = 0), como o TQS (critério "
                           "«Punção: protensão reduz a punção», D-2240)")
    if prot is not None:
        lj = replace(lj, sigma_cp_x=prot.sigma_cp["x"], sigma_cp_y=prot.sigma_cp["y"], p_sen=prot.p_sen,
                     cabos=prot.cabos_motor(h))
        avisos.append(pt.texto(prot, pilar.nome))
        avisos.extend(f"{pilar.nome}: {a}" for a in prot.avisos)
    borda, vazios = None, ()
    if aberto:
        borda, vazios = contorno_da_laje(pav, laje, centro, ang) or (None, ())
    if cp_pilar.circular and pos != "interno":
        conferir_circular_no_bordo(pilar.nome, cp_pilar.diametro, borda, vazios, trat.regra != "sem viga")
    if borda is not None:
        avisos.append(f"{pilar.nome}: contorno em volta do pilar, aberto perto do bordo da laje a meia dimensão do pilar e no máximo a 1,5d (hipótese "
                      "lida nos desenhos do TQS), com o momento M − FSd·e* no centro do contorno aberto (D-2736)")
    entrada = calc.Entrada(cp_pilar, lj, carregamentos(esf, frozenset() if borda is not None else cp_pilar.livres), calc.ArmaduraPuncao(tipo, phi),
                           furos_perto(laje, centro, caixa, (dx + dy) / 200.0, ang)
                           + furos_dos_vazios(vazios, cp_pilar.b, cp_pilar.h, (dx + dy) / 2.0), crit,
                           sem_puncao=trat.sem_puncao, direcao_armadura=trat.direcao, faces_viga=trat.faces_viga,
                           contorno_laje=borda, vazios_laje=vazios)
    res = PuncaoPilar(pilar.id, pilar.nome, pav.id, laje.id, pos, centro, entrada, esf, avisos=avisos, angulo=ang,
                      taxas=taxas, origem_taxas=origem, protensao=prot, esforcos_de=esforcos_de)
    res.resultado = calc.calcular(entrada)
    col = res.resultado.colapso
    if prot is not None and col is not None and not col.dispensada:
        # LP.7a (20.3.2.6, D-1236): os cabos dentro do pilar como armadura contra o colapso progressivo
        res.as_ativa = prot.as_equivalente(calc.fyd(crit), prot.faces)
        if res.as_ativa is None:
            res.avisos.append(f"{pilar.nome}: colapso progressivo pelas barras: menos de {pt.CABOS_MIN_COLAPSO} cabos "
                              "em cada direção passam dentro do pilar (20.3.2.6)")
        elif res.as_ativa + 1e-9 >= col.as_nec:
            entrada = replace(entrada, laje=replace(entrada.laje, armadura_ativa=True))
            res.entrada = entrada
            res.resultado = calc.calcular(entrada)
            res.avisos.append(f"{pilar.nome}: colapso progressivo atendido pelos cabos dentro do pilar: Ap·fpyd/fyd = "
                              f"{_br(res.as_ativa)} cm² ≥ As,ccp = {_br(col.as_nec)} cm² (19.5.4 e 20.3.2.6, D-1236)")
        else:
            res.avisos.append(f"{pilar.nome}: cabos dentro do pilar equivalem a {_br(res.as_ativa)} cm² < As,ccp = "
                              f"{_br(col.as_nec)} cm²: colapso progressivo pelas barras (20.3.2.6, D-1236)")
    if crit.armadura_obrigatoria and not res.resultado.nao_armado:
        res.avisos.append(f"{pilar.nome}: armadura mínima de punção ligada ({minima}): 50 % de FSd e no mínimo "
                          f"{pm.LINHAS_OBRIGATORIA} linhas mesmo com τSd ≤ τRd1 (19.5.3.5; França 9552, D-1242)")
    if bool(_crit(projeto, edificio, "puncao_conferencia_aci", pav.id)) and not res.resultado.nao_armado:
        # FR.7b (D-1242): conferência paralela pelo ACI 318-19; só aviso, a NBR governa
        from estructo.puncao import conferencia_aci as aci
        res.aci = aci.conferir(res.resultado)
        texto = aci.aviso(res.aci)
        if texto:
            res.avisos.append(texto)
    res.detalhamento = dt.detalhar(res.resultado)
    res.erros_capitel = contorno_fora_do_capitel(laje, caixa, res.resultado)
    if res.resultado.colapso is not None and not res.resultado.colapso.verificado:
        res.avisos.append(f"{AVISO_COLAPSO}: As,ccp ≥ {_br(res.resultado.colapso.as_nec)} cm² "
                          "na armadura positiva que cruza as faces do pilar; a conferir quando o positivo da laje "
                          "lisa for dimensionado (D-490)")
    return res


def contorno_fora_do_capitel(laje, caixa_pilar, resultado) -> list[str]:
    """L.10n4 (D-503): com armadura de punção, o contorno C″ (2d além da última linha, 19.5.3.2) fica dentro do
    capitel; fora dele o concreto entre as cubetas não é a laje maciça do cálculo. Sem armadura, o C′ (já exigido na
    posição). Erros por face (só as faces com laje do lado)."""
    caps = capiteis(laje)
    if not caps or resultado is None:
        return []
    x0, x1, y0, y1 = caixa_pilar
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    cap = next((c for c in caps if pg.ponto_no_poligono((cx, cy), c) != pg.FORA), None)
    if cap is None:
        return []
    a = resultado.armadura
    if not resultado.precisa_armadura or a is None:
        return []
    r = (a.distancia_linha(a.n_linhas) + 2.0 * resultado.d) / 100.0           # m, da face do pilar
    livres = resultado.entrada.pilar.livres
    # L.10n6 (D-505): a folga de cada face é medida do meio dela, para fora, até a borda do capitel (que pode não ser
    # retangular); no capitel retangular dá a distância entre os lados
    folgas = {pm.ESQUERDA: alcance_no_poligono(cap, (x0, cy), (-1.0, 0.0)),
              pm.DIREITA: alcance_no_poligono(cap, (x1, cy), (1.0, 0.0)),
              pm.INFERIOR: alcance_no_poligono(cap, (cx, y0), (0.0, -1.0)),
              pm.SUPERIOR: alcance_no_poligono(cap, (cx, y1), (0.0, 1.0))}
    curtas = [f"{nome} ({folga * 100:.0f} cm)" for nome, folga in folgas.items()
              if nome not in livres and folga < r - 1e-6]
    if not curtas:
        return []
    return [f"contorno C″ a {r * 100:.0f} cm da face sai do capitel: {', '.join(curtas)}; aumente o capitel "
            "(19.5.3.2, D-503)"]


def pilares_candidatos(edificio, pavimento) -> list:
    """Pilares que apoiam a planta sob laje maciça e sem viga chegando (ou com a punção obrigatória marcada)."""
    saida = []
    for p in sorted(edificio.pilares, key=lambda x: x.nome):
        secao = secao_do_pilar(edificio, pavimento, p)
        if secao is None or laje_do_pilar(pavimento, secao[0]) is None:
            continue
        if vigas_no_pilar(pavimento, secao[0]) and not p.puncao_obrigatoria:
            continue
        saida.append(p)
    return saida


def processar_pavimento(projeto, edificio, pavimento_id: str, proc=None) -> tuple[list[PuncaoPilar], list[str]]:
    """Punção de todos os pilares candidatos da planta: (resultados, avisos dos que não entraram)."""
    from estructo.vigas import processamento as vp
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    candidatos = pilares_candidatos(edificio, pav)
    if not candidatos:
        return [], []
    if proc is None:
        proc = vp.resolver_grelha(projeto, edificio, pavimento_id)
    saida, avisos = [], []
    # L.10n7 (D-506): as lajes nervuradas com capitel armadas uma vez só, para o ρ pelas barras do capitel
    # L.7c2 (D-495): e as maciças com pilar candidato sem viga (laje lisa), para o ρ pelo negativo sobre o pilar
    lajes = None
    if bool(_crit(projeto, edificio, "puncao_rho_pelas_barras", pav.id)):
        ids = [laje.id for laje in pav.lajes if capiteis(laje)]
        for p in candidatos:
            secao = secao_do_pilar(edificio, pav, p)
            laje = laje_do_pilar(pav, secao[0]) if secao is not None else None
            if laje is not None and laje.id not in ids and not vigas_no_pilar(pav, secao[0]) \
                    and getattr(laje, "nervura", None) is None:
                ids.append(laje.id)
        if ids:
            from estructo.lajes import processamento as lpr
            lajes = lpr.processar_pavimento(projeto, edificio, pavimento_id, proc=proc, lajes=ids)
    do_portico = esforcos_do_portico(projeto, edificio, pav, candidatos)
    from estructo.puncao import do_portico as dp
    das_etapas = dp.das_etapas_na_planta(projeto, edificio, pavimento_id)
    from estructo.lajes import balanco as bl
    gamas_n = bl.gamas_do_pavimento(edificio, pav, bl.fracao_do_criterio(projeto, edificio, pav))
    for p in candidatos:
        try:
            saida.append(puncao_do_pilar(projeto, edificio, pavimento_id, p, proc, lajes, do_portico, das_etapas, gamas_n))
        except ErroPuncao as erro:
            avisos.append(f"{pav.nome}: {erro}")
    return saida, avisos


# --- P.6d3: abrir pelo pilar (editor de armaduras de lajes) ----------------------------------------------------------
def pilar_no_ponto(edificio, pavimento, ponto, tolerancia: float = 0.05):
    """O pilar que apoia a planta com a seção sob o ponto (m), aceitando `tolerancia` (m) além da caixa; None se não há.
    Dois na tolerância: o de centroide mais próximo."""
    melhor, dist = None, math.inf
    for p in edificio.pilares:
        secao = secao_do_pilar(edificio, pavimento, p)
        if secao is None:
            continue
        poli = secao[0]
        x0, x1, y0, y1 = _caixa(poli)
        dentro = pg.ponto_no_poligono(ponto, poli) != pg.FORA
        perto = (x0 - tolerancia <= ponto[0] <= x1 + tolerancia and y0 - tolerancia <= ponto[1] <= y1 + tolerancia)
        if not (dentro or (tolerancia > 0.0 and perto)):
            continue
        c = pg.centroide(poli)
        d = math.hypot(ponto[0] - c[0], ponto[1] - c[1])
        if d < dist:
            melhor, dist = p, d
    return melhor


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _situacao_aci(c, r) -> str:
    """Rótulo curto da conferência ACI no resumo: com a NBR armando e vu > φ·vc, o ACI só aceita a seção (22.6.6.3)."""
    if c.situacao == "ok" and c.vu > c.phi_vc + 1e-9:
        return "o ACI também pede armadura; seção dentro do limite"
    return c.situacao


def resumo(pp: PuncaoPilar, forca=lambda v: v, unidade: str = "kN") -> list[tuple[str, str]]:
    """Linhas (rótulo, valor) da janela de punção do pilar, lidas do resultado do CalcPunc, sem recalcular. `forca`
    converte kN para a `unidade` da tela (só na borda)."""
    r = pp.resultado
    linhas = [("Pilar", pp.nome), ("Posição", pm.NOME_POSICAO.get(pp.posicao, pp.posicao))]
    if r is None:
        return linhas + [("Situação", "Não calculado")]
    fmax = max((e.f for e in pp.esforcos), default=0.0)
    linhas.append(("FSd (maior combinação)", f"{_br(forca(fmax), 2)} {unidade}"))
    linhas.append(("Altura útil d", f"{_br(r.d, 1)} cm"))
    linhas.append(("Contorno C", f"τSd = {_br(r.c.tau_sd)} MPa ≤ τRd2 = {_br(r.tau_rd2)} MPa"
                   if r.c.tau_sd <= r.tau_rd2 else f"τSd = {_br(r.c.tau_sd)} MPa > τRd2 = {_br(r.tau_rd2)} MPa"))
    linhas.append(("Contorno C′", f"τSd = {_br(r.c1.tau_sd)} MPa; τRd1 = {_br(r.tau_rd1)} MPa"))
    if r.nao_armado:
        arm = "Sem armadura de punção (vigas nas duas direções)"
    elif not r.precisa_armadura:
        arm = "Dispensada (τSd ≤ τRd1 em C′)"
    elif r.armadura is None or not r.armadura.ok:
        arm = "Sem solução com a bitola e o tipo escolhidos"
    else:
        a = r.armadura
        arm = f"{a.n} × ø{a.phi:g} por contorno, {a.n_linhas} linhas, s0 = {_br(a.so, 1)} cm, sr = {_br(a.sr, 1)} cm"
    linhas.append(("Armadura", arm))
    if pp.aci is not None:
        from estructo.puncao import conferencia_aci as aci
        c = pp.aci
        linhas.append(("Conferência ACI 318-19", f"não verificável ({c.motivo})" if c.situacao == aci.NAO_VERIFICAVEL
                       else f"vu = {_br(c.vu)} MPa; φ·vc = {_br(c.phi_vc)} MPa ({_situacao_aci(c, r)})"))
    linhas.append(("Situação", "Atende" if pp.ok else "Não atende"))
    return linhas
