"""PS.3: paredes de concreto e piscinas no modelo do pavimento. Sem Qt e sem cálculo (o cálculo é `estructo.piscinas`).

Pedido do Eng. Rodrigo (28/11/2026 14h11 Cuiabá): «o detalhamento de piscinas é lançado no modelador como paredes e
lajes, com desnível, escadas, enchimentos (volumes sem função estrutural, como alvenarias, para representar bancos)».

- `Parede`: parede de concreto armado lançada por uma linha (a linha média, como o eixo do muro). Topo na cota da
  planta menos `dfs` (positivo para baixo, a convenção do DFS da viga) e `altura` do topo para baixo, até a face
  inferior da laje de fundo (a parede inclui a espessura da laje, como a viga inclui a da laje no TQS).
- `Piscina`: o conjunto que se calcula junto: as paredes e as lajes de fundo (lajes comuns do modelador; desnível =
  rebaixo da laje), as escadas e os enchimentos (objetos de volumetria com `peso_especifico` > 0, que viram carga
  na laje), o nível d'água interno e o solo em volta.
- O solo herda o empuxo do edifício (`Edificio.empuxo`, os padrões do MuroCalc); a piscina sobrepõe campo a campo.

Comandos: os genéricos (`comandos.criar`, `alterar`, `apagar`) pelos tipos "Parede" e "Piscina" (`LISTAS`).
Unidades: m, kN, kPa, kN/m³; ângulos em rad (ADR-0001).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Any


def _novo_id() -> str:
    from estructo.modelo.ids import novo_id
    return novo_id()


@dataclass
class Parede:
    nome: str = "PA1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)   # linha média (m, planta)
    espessura: float = 0.20            # m
    altura: float = 1.65               # m, do topo à face inferior da laje de apoio
    dfs: float = 0.0                   # m, desnível do topo, positivo para baixo da cota da planta
    fck: float | None = None           # MPa; None = o do edifício
    # borda infinita (vertedouro): a água passa por cima para a calha; separa o nível do tanque do da calha (D-832)
    borda_infinita: bool = False
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


@dataclass
class Piscina:
    nome: str = "PIS1"
    id: str = field(default_factory=_novo_id)
    paredes: list[str] = field(default_factory=list)        # ids das paredes
    lajes: list[str] = field(default_factory=list)          # ids das lajes de fundo (desnível pelo rebaixo)
    escadas: list[str] = field(default_factory=list)        # ids das escadas (carga no fundo, D-819)
    enchimentos: list[str] = field(default_factory=list)    # ids dos objetos de volumetria com peso (bancos)
    folga_agua: float = 0.10           # m: nível d'água interno abaixo do topo da parede mais baixa (extravasor)
    desnivel_terreno: float = 0.0      # m: topo do aterro abaixo da cota da planta (positivo para baixo)
    nivel_agua_externo: float | None = None   # m, cota absoluta do lençol; None = o do edifício
    gama: float | None = None          # kN/m³ do aterro; None = o do edifício
    gama_sat: float | None = None      # kN/m³; None = o do edifício (ou o critério muros_gama_sat)
    phi: float | None = None           # rad; None = o do edifício
    sobrecarga: float | None = None    # kPa no terreno; None = o do edifício
    tensao_admissivel: float = 150.0   # kPa: para o kv de Bowles (D-816) e a conferência das tensões no solo
    kv: float | None = None            # kN/m³; None = Bowles com a tensão admissível
    fck: float | None = None           # MPa; None = o do edifício
    # cortes do detalhamento nas posições escolhidas em planta (pedido do Eng. Rodrigo, 28/11/2026 17h17 Cuiabá):
    # {"nome": "A", "p0": [x, y], "p1": [x, y]}, linha paralela a x ou a y; vazio = A-A e B-B pelo meio do fundo
    cortes: list[dict] = field(default_factory=list)
    # piscina elevada (pedido do Eng. Rodrigo, 28/11/2026 17h19, «Cascas sobre as vigas e pilares»; D-834): o fundo
    # apoiado nas vigas e nos pilares do pavimento embaixo dele, sem solo; as reações vão ao edifício como cargas
    elevada: bool = False
    # RS.1 (pedido do Eng. Rodrigo, 23/12/2026: reservatórios enterrados, semienterrados, apoiados e suspensos): o mesmo
    # conjunto de paredes e fundo, com tampa, células e sobrecargas de utilização. A situação sai das cotas (`situacao`)
    uso: str = "Piscina"               # "Piscina" ou "Reservatório"
    tampa_espessura: float = 0.0       # m; 0 = sem tampa
    tampa_defasagem: float = 0.0       # m: topo da tampa abaixo do topo das paredes do contorno (borda saliente)
    aberturas: list[dict] = field(default_factory=list)   # inspeção: {"x", "y", "lx", "ly"}, centro e lados (m, planta)
    sobrecarga_tampa: float = 5.0      # kPa
    sobrecarga_fundo: float = 10.0     # kPa
    misula: float = 0.0                # m: cateto das mísulas nos encontros das paredes e do fundo
    # barras escolhidas pelo usuário na calculadora ou no editor de armaduras: {"PAR.1|a|interna": [ø mm, espaçamento m]}
    barras_adotadas: dict[str, list[float]] = field(default_factory=dict)
    revisao: int = 0


USOS = ("Piscina", "Reservatório")
SITUACOES = ("Enterrado", "Semienterrado", "Apoiado", "Suspenso")


def eh_reservatorio(piscina) -> bool:
    return getattr(piscina, "uso", "Piscina") == "Reservatório"


def situacao(piscina, pavimento) -> str:
    """A situação pelas cotas: suspenso (sobre vigas e pilares); enterrado, com o terreno no topo das paredes ou acima;
    apoiado, com o terreno no fundo ou abaixo; semienterrado, entre os dois."""
    if getattr(piscina, "elevada", False):
        return "Suspenso"
    cota = float(pavimento.cota)
    topos = [cota - float(p.dfs) for p in pavimento.paredes if p.id in piscina.paredes]
    fundos = [cota - float(lj.rebaixo) for lj in pavimento.lajes if lj.id in piscina.lajes]
    if not topos or not fundos:
        return "Apoiado"
    terreno = cota - float(piscina.desnivel_terreno)
    if terreno >= max(topos) - 0.10:
        return "Enterrado"
    return "Apoiado" if terreno <= min(fundos) + 0.01 else "Semienterrado"


def eixo_do_corte(c: dict) -> tuple[str, float] | None:
    """("x", y) para o corte ao longo de x (linha horizontal em planta), ("y", x) ao longo de y; None se inclinado."""
    try:
        (x0, y0), (x1, y1) = c["p0"], c["p1"]
        x0, y0, x1, y1 = float(x0), float(y0), float(x1), float(y1)
    except (KeyError, TypeError, ValueError):
        return None
    if math.hypot(x1 - x0, y1 - y0) < 1e-6:
        return None
    if abs(y1 - y0) < 1e-6:
        return "x", y0
    if abs(x1 - x0) < 1e-6:
        return "y", x0
    return None


def corte_na_planta(pavimento, p0, p1) -> tuple[Piscina, dict]:
    """O corte traçado em planta (dois pontos): a linha vira paralela a x ou a y (pela maior diferença) e vai para a
    piscina cujas lajes de fundo ela cruza, com a próxima letra livre (A, B, C...). ValueError se não cruza nenhuma."""
    (x0, y0), (x1, y1) = (float(p0[0]), float(p0[1])), (float(p1[0]), float(p1[1]))
    if math.hypot(x1 - x0, y1 - y0) < 1e-6:
        raise ValueError("Corte da piscina: os dois pontos coincidem")
    if abs(x1 - x0) >= abs(y1 - y0):
        y1 = y0
    else:
        x1 = x0
    lajes = {lj.id: lj for lj in pavimento.lajes}
    for pis in getattr(pavimento, "piscinas", []):
        for i in pis.lajes:
            lj = lajes.get(i)
            if lj is None or len(lj.contorno) < 3:
                continue
            xs, ys = [q[0] for q in lj.contorno], [q[1] for q in lj.contorno]
            if y0 == y1 and min(ys) < y0 < max(ys) and min(x0, x1) < max(xs) and max(x0, x1) > min(xs) or \
                    x0 == x1 and min(xs) < x0 < max(xs) and min(y0, y1) < max(ys) and max(y0, y1) > min(ys):
                usadas = {str(c.get("nome", "")) for c in pis.cortes if isinstance(c, dict)}
                nome = next(chr(k) for k in range(ord("A"), ord("Z") + 1) if chr(k) not in usadas)
                return pis, {"nome": nome, "p0": [x0, y0], "p1": [x1, y1]}
    raise ValueError("Corte da piscina: a linha não cruza o fundo de nenhuma piscina")


def construir_parede(dados: dict[str, Any], construir) -> Parede:
    from estructo.modelo.elementos import _geometria_do_arquivo
    return construir(Parede, _geometria_do_arquivo(dados), "parede")


def construir_piscina(dados: dict[str, Any], construir) -> Piscina:
    return construir(Piscina, dados, "piscina")


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validar_parede(p: Parede, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    erros = []
    pts = p.pontos if isinstance(p.pontos, list) else []
    ok = len(pts) >= 2 and all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(v) for v in q) for q in pts)
    if not ok or any(math.dist(a, b) < 1e-6 for a, b in itertools.pairwise(pts)):
        erros.append(Problema(ERRO, f"{base}.pontos", f"{p.nome}: a linha da parede precisa de dois pontos distintos ou "
                                                       "mais."))
    if not (_finito(p.espessura) and p.espessura > 0):
        erros.append(Problema(ERRO, f"{base}.espessura", f"{p.nome}: espessura deve ser positiva."))
    if not (_finito(p.altura) and p.altura > 0):
        erros.append(Problema(ERRO, f"{base}.altura", f"{p.nome}: altura deve ser positiva."))
    if not _finito(p.dfs):
        erros.append(Problema(ERRO, f"{base}.dfs", f"{p.nome}: desnível inválido."))
    return erros


def validar_piscina(pis: Piscina, pavimento, base: str) -> list:
    """Referências e faixas. A geometria que o cálculo não trata (D-810) sai na hora de calcular, na Central."""
    from estructo.modelo import AVISO, ERRO, Problema
    erros = []
    ids = {"paredes": {x.id for x in getattr(pavimento, "paredes", [])},
           "lajes": {x.id for x in pavimento.lajes},
           "escadas": {x.id for x in pavimento.escadas},
           "enchimentos": {x.id for x in pavimento.volumetria}}
    for campo, existentes in ids.items():
        faltam = [i for i in getattr(pis, campo) if i not in existentes]
        if faltam:
            erros.append(Problema(ERRO, f"{base}.{campo}", f"{pis.nome}: {campo} que não existem na planta ({len(faltam)})."))
    if not pis.lajes:
        erros.append(Problema(ERRO, f"{base}.lajes", f"{pis.nome}: a piscina precisa de ao menos uma laje de fundo."))
    if not pis.paredes:
        erros.append(Problema(AVISO, f"{base}.paredes", f"{pis.nome}: piscina sem paredes."))
    for campo, minimo in (("folga_agua", 0.0), ("tensao_admissivel", 1e-9)):
        v = getattr(pis, campo)
        if not (_finito(v) and v >= minimo):
            erros.append(Problema(ERRO, f"{base}.{campo}", f"{pis.nome}: {campo} inválido."))
    if pis.uso not in USOS:
        erros.append(Problema(ERRO, f"{base}.uso", f"{pis.nome}: uso desconhecido ({pis.uso})."))
    for campo, nome in (("tampa_espessura", "espessura da tampa"), ("tampa_defasagem", "defasagem da tampa"),
                        ("sobrecarga_tampa", "sobrecarga da tampa"), ("sobrecarga_fundo", "sobrecarga do fundo"),
                        ("misula", "mísula")):
        v = getattr(pis, campo)
        if not (_finito(v) and v >= 0):
            erros.append(Problema(ERRO, f"{base}.{campo}", f"{pis.nome}: {nome} inválida."))
    for k, a in enumerate(pis.aberturas or []):
        if not (isinstance(a, dict) and all(_finito(a.get(c)) for c in ("x", "y", "lx", "ly"))
                and a["lx"] > 0 and a["ly"] > 0):
            erros.append(Problema(ERRO, f"{base}.aberturas", f"{pis.nome}: a abertura {k + 1} precisa de centro e lados."))
    for chave, b in (pis.barras_adotadas or {}).items():
        if not (isinstance(b, (list, tuple)) and len(b) == 2 and all(_finito(v) and v > 0 for v in b)):
            erros.append(Problema(ERRO, f"{base}.barras_adotadas", f"{pis.nome}: barra adotada inválida em {chave}."))
    if pis.kv is not None and not (_finito(pis.kv) and pis.kv > 0):
        erros.append(Problema(ERRO, f"{base}.kv", f"{pis.nome}: kv deve ser positivo."))
    for k, c in enumerate(getattr(pis, "cortes", []) or []):
        if not isinstance(c, dict) or eixo_do_corte(c) is None or not str(c.get("nome", "")).strip():
            erros.append(Problema(ERRO, f"{base}.cortes", f"{pis.nome}: o corte {k + 1} precisa de nome e de uma linha "
                                                          "paralela a x ou a y."))
    for v in getattr(pavimento, "volumetria", []):
        if v.id in pis.enchimentos and not (getattr(v, "peso_especifico", 0.0) or 0.0) > 0:
            erros.append(Problema(AVISO, f"{base}.enchimentos", f"{pis.nome}: o enchimento {v.nome} não tem peso "
                                                                "específico (não vira carga)."))
    return erros


ESCALA_CLIPPER = 1e4     # m → inteiro do Clipper (0,1 mm)


def retangulo_do_trecho(a, b, t: float) -> list[tuple[float, float]]:
    """Projeção do trecho da parede: ± t/2 da linha média e ± t/2 além das pontas (fecha o canto em esquadria quando
    a parede vizinha chega no mesmo ponto; na ponta livre a parede passa t/2 do ponto, como o pilar-parede)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    h = t / 2
    a2 = (a[0] - ux * h, a[1] - uy * h)
    b2 = (b[0] + ux * h, b[1] + uy * h)
    return [(a2[0] + nx * h, a2[1] + ny * h), (b2[0] + nx * h, b2[1] + ny * h),
            (b2[0] - nx * h, b2[1] - ny * h), (a2[0] - nx * h, a2[1] - ny * h)]


def planta_da_parede(p: Parede) -> tuple[tuple[tuple[tuple[float, float], ...], ...],
                                          tuple[tuple[tuple[float, float], ...], ...]]:
    """Projeção em planta: a união dos retângulos dos trechos (Clipper). Devolve (contornos anti-horários, furos
    horários); a parede fechada em anel dá um contorno e um furo (o vazio da piscina)."""
    import pyclipper
    pc = pyclipper.Pyclipper()
    t = float(p.espessura)
    for a, b in itertools.pairwise([tuple(q) for q in p.pontos]):
        r = retangulo_do_trecho(a, b, t)
        pc.AddPath([(round(x * ESCALA_CLIPPER), round(y * ESCALA_CLIPPER)) for x, y in r], pyclipper.PT_SUBJECT, True)
    uniao = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    contornos, furos = [], []
    for q in uniao:
        pts = tuple((x / ESCALA_CLIPPER, y / ESCALA_CLIPPER) for x, y in q)
        (contornos if pyclipper.Orientation(q) else furos).append(pts)
    return tuple(contornos), tuple(furos)


def cotas_da_parede(p: Parede, cota: float) -> tuple[float, float]:
    """(fundo, topo) em cota absoluta (m): topo na cota da planta − dfs; fundo = topo − altura."""
    topo = float(cota) - float(p.dfs)
    return topo - float(p.altura), topo


def _dentro(p, poligono) -> bool:
    x, y = p
    c = False
    n = len(poligono)
    for i in range(n):
        (x1, y1), (x2, y2) = poligono[i], poligono[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x1 + (y - y1) * (x2 - x1) / (y2 - y1) > x:
            c = not c
    return c


def piscina_da_parede(pavimento, parede_id: str):
    return next((pis for pis in getattr(pavimento, "piscinas", []) if parede_id in pis.paredes), None)


def trechos_no_fundo(p: Parede, pavimento, cota: float) -> list | None:
    """As paredes acompanham a laje de fundo (pedido do Eng. Rodrigo, 28/11/2026 16h40 Cuiabá: «primeiro o perímetro
    da piscina, paredes divisórias; nas lajes de fundo é definido o nível de fundo e as paredes acompanham a laje de
    fundo»). Cada trecho da linha média é dividido onde muda a laje de fundo embaixo dele; cada parte desce até a face
    inferior da laje dela (a mais baixa, se duas se encontram ali). O corte cai na linha média de uma parede
    transversal da mesma piscina quando ela cobre a divisa das lajes (a parede do degrau).
    Devolve [(índice do trecho, a, b, cota do fundo, laje)], ou None se a parede não é de uma piscina com fundo."""
    pis = piscina_da_parede(pavimento, p.id)
    if pis is None:
        return None
    lajes = [lj for lj in pavimento.lajes if lj.id in pis.lajes and len(lj.contorno) >= 3]
    if not lajes:
        return None
    outras = [w for w in getattr(pavimento, "paredes", []) if w.id in pis.paredes and w.id != p.id]
    t = float(p.espessura)
    saida = []
    for k, (a, b) in enumerate(itertools.pairwise([tuple(q) for q in p.pontos])):
        L = math.dist(a, b)
        if L < 1e-9:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        # divisas: os vértices e as arestas das lajes que a linha média cruza
        cortes = {0.0, L}
        for lj in lajes:
            c = [tuple(q) for q in lj.contorno]
            for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]):
                dx, dy = x2 - x1, y2 - y1
                den = ux * dy - uy * dx
                if abs(den) < 1e-12:
                    continue
                s_ = ((x1 - a[0]) * dy - (y1 - a[1]) * dx) / den
                r = ((x1 - a[0]) * uy - (y1 - a[1]) * ux) / den
                if 1e-6 < s_ < L - 1e-6 and -1e-9 <= r <= 1 + 1e-9:
                    # a parede transversal que cobre a divisa: o corte vai para a linha média dela
                    for w in outras:
                        for (wa, wb) in itertools.pairwise([tuple(q) for q in w.pontos]):
                            wl = math.dist(wa, wb)
                            if wl < 1e-9 or abs(((wb[0] - wa[0]) * ux + (wb[1] - wa[1]) * uy) / wl) > 1e-6:
                                continue
                            sw = (wa[0] - a[0]) * ux + (wa[1] - a[1]) * uy
                            dist_lin = [abs(-(q[0] - a[0]) * uy + (q[1] - a[1]) * ux) for q in (wa, wb)]
                            if abs(sw - s_) <= float(w.espessura) / 2 + 1e-6 and min(dist_lin) <= t / 2 + 1e-6:
                                s_ = sw
                    cortes.add(round(s_, 9))
        cortes = sorted(cortes)
        partes = []
        for s0, s1 in itertools.pairwise(cortes):
            if s1 - s0 < 1e-6:
                continue
            m = (a[0] + ux * (s0 + s1) / 2, a[1] + uy * (s0 + s1) / 2)
            off = t / 2 + 0.01
            amostras = [m, (m[0] - uy * off, m[1] + ux * off), (m[0] + uy * off, m[1] - ux * off)]
            sob = [lj for lj in lajes if any(_dentro(q, [tuple(v) for v in lj.contorno]) for q in amostras)]
            if not sob:
                partes.append([s0, s1, None, None])
                continue
            lj = min(sob, key=lambda q: float(cota) - float(q.rebaixo) - float(q.espessura))
            fundo = float(cota) - float(lj.rebaixo) - float(lj.espessura)
            if partes and partes[-1][3] is lj:
                partes[-1][1] = s1
            else:
                partes.append([s0, s1, fundo, lj])
        for s0, s1, fundo, lj in partes:
            saida.append((k, (a[0] + ux * s0, a[1] + uy * s0), (a[0] + ux * s1, a[1] + uy * s1), fundo, lj))
    return saida


def altura_na_piscina(p: Parede, pavimento) -> float:
    """A altura da parede (m) para o título «t/H» da planta: na piscina, do topo à face inferior da laje de fundo mais
    baixa embaixo dela (a parede acompanha o fundo); fora da piscina, a altura lançada."""
    cota = float(getattr(pavimento, "cota", 0.0))
    try:
        trechos = trechos_no_fundo(p, pavimento, cota)
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        trechos = None
    fundos = [f for *_x, f, lj in (trechos or []) if lj is not None]
    return (cota - float(p.dfs) - min(fundos)) if fundos else float(p.altura)


def proximo_nome(lista, prefixo: str) -> str:
    usados = {x.nome for x in lista}
    k = 1
    while f"{prefixo}{k}" in usados:
        k += 1
    return f"{prefixo}{k}"


def piscina_da_selecao(pavimento, ids, nome: str | None = None) -> Piscina:
    """PS.3b, comando «Criar piscina»: a piscina com as paredes, as lajes, as escadas e os objetos de volumetria
    selecionados (`ids`), na ordem do pavimento. Recusa (ValueError) sem parede ou sem laje, e o elemento que já é de
    outra piscina do pavimento (cada parede e laje calcula numa piscina só)."""
    ids = set(ids)
    pis = Piscina(nome=nome or proximo_nome(getattr(pavimento, "piscinas", []), "PIS"))
    pis.paredes = [x.id for x in getattr(pavimento, "paredes", []) if x.id in ids]
    pis.lajes = [x.id for x in pavimento.lajes if x.id in ids]
    pis.escadas = [x.id for x in pavimento.escadas if x.id in ids]
    pis.enchimentos = [x.id for x in pavimento.volumetria if x.id in ids]
    if not pis.paredes or not pis.lajes:
        raise ValueError("Selecione as paredes e as lajes de fundo da piscina (ao menos uma de cada).")
    usados = {i for o in getattr(pavimento, "piscinas", []) for i in (*o.paredes, *o.lajes)}
    repetidos = usados & {*pis.paredes, *pis.lajes}
    if repetidos:
        raise ValueError(f"{len(repetidos)} elemento(s) da seleção já fazem parte de outra piscina.")
    return pis


def piscina_da_selecao_ou_unica(pavimento, ids):
    """PS.4, «Calcular piscina»: a piscina selecionada (pela árvore ou por um elemento dela na planta); sem seleção,
    a única do pavimento. None quando não dá para saber qual."""
    ids = set(ids)
    lista = list(getattr(pavimento, "piscinas", []))
    achadas = [p for p in lista if p.id in ids or ids & {*p.paredes, *p.lajes, *p.escadas, *p.enchimentos}]
    if len(achadas) == 1:
        return achadas[0]
    return lista[0] if not achadas and len(lista) == 1 else None
