"""PS.3: tradutor do modelo do pavimento (paredes, lajes, escadas, enchimentos) para o cálculo da piscina. Sem Qt.

- Parede: cada trecho da linha média vira uma `analise.ParedeCalc`, do topo (cota − dfs) até a superfície média da
  laje de apoio (a laje da piscina em cuja espessura cai a base da parede, junto da linha); parede sem laje de apoio é
  recusada com mensagem.
- Laje: o contorno, o topo na cota − rebaixo (o desnível) e a espessura; laje com furo é recusada (D-810).
- Região da água: lajes − projeção das paredes (Clipper); ficam as partes que não tocam o contorno externo das lajes
  (as abas, fora das paredes, tocam).
- Nível d'água interno: topo da parede mais baixa − `folga_agua` (extravasor, NBR 6118:2023, 11.4.1.3).
- Enchimentos (volumetria com `peso_especifico` > 0, caixa ou extrusão): carga γ·altura na projeção; escadas: carga
  γc·(Δh/2 + espelho/2) na projeção do lance (degraus maciços sobre o fundo, D-819).
- Solo: o empuxo do edifício (`Edificio.empuxo`) com a sobreposição da piscina; terreno na cota − desnivel_terreno; kv
  de Bowles (`muro_casca.kv_de_bowles`, D-816) se a piscina não der o kv.
"""
from __future__ import annotations

import itertools
import math

import pyclipper

from estructo.analitico.muro_casca import kv_de_bowles
from estructo.piscinas import analise as an

ESCALA = 1e4          # m → inteiro do Clipper (0,1 mm)
TOL_COTA = 0.01       # m: base da parede dentro da espessura da laje


def _para(p):
    return [(round(x * ESCALA), round(y * ESCALA)) for x, y in p]


def _de(p):
    return tuple((x / ESCALA, y / ESCALA) for x, y in p)


def _retangulo_do_trecho(a, b, t: float):
    """Projeção do trecho da parede: ± t/2 da linha média e ± t/2 além das pontas (fecha o canto)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    h = t / 2
    a2 = (a[0] - ux * h, a[1] - uy * h)
    b2 = (b[0] + ux * h, b[1] + uy * h)
    return [(a2[0] + nx * h, a2[1] + ny * h), (b2[0] + nx * h, b2[1] + ny * h),
            (b2[0] - nx * h, b2[1] - ny * h), (a2[0] - nx * h, a2[1] - ny * h)]


def regioes_de_agua(lajes, paredes) -> tuple:
    """Lajes − paredes, sem as partes que tocam o contorno externo das lajes (abas)."""
    pc = pyclipper.Pyclipper()
    for lj in lajes:
        pc.AddPath(_para(lj.contorno), pyclipper.PT_SUBJECT, True)
    for p in paredes:
        pc.AddPath(_para(_retangulo_do_trecho(p.p0, p.p1, p.espessura)), pyclipper.PT_CLIP, True)
    resto = pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    un = pyclipper.Pyclipper()
    for lj in lajes:
        un.AddPath(_para(lj.contorno), pyclipper.PT_SUBJECT, True)
    uniao = un.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    of = pyclipper.PyclipperOffset()
    of.AddPaths(uniao, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    dentro = of.Execute(-0.001 * ESCALA)              # contorno das lajes recuado 1 mm
    out = []
    for p in resto:
        if pyclipper.Orientation(p) is False:          # furo (anel da aba)
            continue
        ic = pyclipper.Pyclipper()
        ic.AddPath(p, pyclipper.PT_SUBJECT, True)
        ic.AddPaths(dentro, pyclipper.PT_CLIP, True)
        inter = ic.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        if abs(sum(pyclipper.Area(q) for q in inter) - abs(pyclipper.Area(p))) <= 1e-6 * abs(pyclipper.Area(p)) + 1:
            out.append(_de(p))
    return tuple(out)


def _por_id(lista):
    return {x.id: x for x in lista}


def _caixa(v):
    """Projeção em planta da caixa ou da extrusão de volumetria (sistema local girado em volta da origem)."""
    c, s = math.cos(v.angulo), math.sin(v.angulo)
    if v.tipo == "Caixa":
        w, d = v.largura / 2, v.profundidade / 2
        local = [(-w, -d), (w, -d), (w, d), (-w, d)]
    elif v.tipo == "Extrusão":
        local = list(v.contorno)
    else:
        return None
    return tuple((v.origem[0] + c * x - s * y, v.origem[1] + s * x + c * y) for x, y in local)


def _projecao_escada(esc):
    (x0, y0), (x1, y1) = esc.pontos[0], esc.pontos[-1]
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L * esc.largura / 2, (x1 - x0) / L * esc.largura / 2
    return ((x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny))


def entrada_da_piscina(edificio, pavimento, piscina, *, malha: float = 0.25, fatores: an.FatoresPiscina | None = None
                       ) -> an.EntradaPiscina:
    cota = float(pavimento.cota)
    lajes_m = _por_id(pavimento.lajes)
    paredes_m = _por_id(pavimento.paredes)
    lajes = []
    for i in piscina.lajes:
        lj = lajes_m.get(i)
        if lj is None:
            raise an.PiscinaInvalida(f"{piscina.nome}: laje {i} não está na planta")
        if lj.furos:
            raise an.PiscinaInvalida(f"{piscina.nome}: laje {lj.nome} com furo (D-810)")
        lajes.append(an.LajeCalc(lj.nome, tuple(tuple(p) for p in lj.contorno), cota - float(lj.rebaixo),
                                 float(lj.espessura)))
    paredes = []
    for i in piscina.paredes:
        par = paredes_m.get(i)
        if par is None:
            raise an.PiscinaInvalida(f"{piscina.nome}: parede {i} não está na planta")
        topo = cota - float(par.dfs)
        fundo = topo - float(par.altura)
        pts = [tuple(p) for p in par.pontos]
        for k, (a, b) in enumerate(itertools.pairwise(pts)):
            nome = par.nome if len(pts) == 2 else f"{par.nome}.{k + 1}"
            meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            off = par.espessura / 2 + an.AFASTAMENTO_LADO
            amostras = [meio, (meio[0] - dy / L * off, meio[1] + dx / L * off),
                        (meio[0] + dy / L * off, meio[1] - dx / L * off)]
            apoio = [lj for lj in lajes if lj.z_fundo - TOL_COTA <= fundo <= lj.z_topo + TOL_COTA
                     and any(an.dentro(q, lj.contorno) for q in amostras)]
            if not apoio:
                raise an.PiscinaInvalida(f"{piscina.nome}: parede {nome} sem laje de fundo da piscina na base")
            z_base = min(lj.z_media for lj in apoio)
            paredes.append(an.ParedeCalc(nome, a, b, z_base, topo, float(par.espessura)))
    if not lajes:
        raise an.PiscinaInvalida(f"{piscina.nome}: sem laje de fundo")
    regioes = regioes_de_agua(lajes, paredes)
    if not regioes:
        raise an.PiscinaInvalida(f"{piscina.nome}: as paredes não fecham a região da água")
    topo_min = min((p.z_topo for p in paredes), default=max(lj.z_topo for lj in lajes))
    nivel = topo_min - float(piscina.folga_agua)
    cargas = []
    vol = _por_id(pavimento.volumetria)
    for i in piscina.enchimentos:
        v = vol.get(i)
        if v is None or not v.peso_especifico:
            continue
        proj = _caixa(v)
        if proj is None:
            raise an.PiscinaInvalida(f"{piscina.nome}: enchimento {v.nome} ({v.tipo}): só caixa ou extrusão")
        cargas.append((proj, float(v.peso_especifico) * float(v.altura)))
    esc_m = _por_id(pavimento.escadas)
    for i in piscina.escadas:
        esc = esc_m.get(i)
        if esc is None or len(esc.pontos) < 2:
            continue
        dh = abs(float(esc.desnivel_inicio) - float(esc.desnivel_fim))
        cargas.append((_projecao_escada(esc), an.GAMA_CONCRETO * (dh / 2 + float(esc.espelho) / 2)))
    emp = edificio.empuxo
    def herda(campo):
        v = getattr(piscina, campo)
        return getattr(emp, campo) if v is None else v
    gama_sat = herda("gama_sat")
    if gama_sat is None:
        from estructo.modelo.empuxo import gama_sat_do_criterio
        gama_sat = gama_sat_do_criterio(edificio, piscina) if _aceita_dois(gama_sat_do_criterio) else 20.0
    na = piscina.nivel_agua_externo if piscina.nivel_agua_externo is not None else emp.nivel_agua
    kv = piscina.kv if piscina.kv is not None else kv_de_bowles(piscina.tensao_admissivel)
    solo = an.SoloCalc(cota_terreno=cota - float(piscina.desnivel_terreno), kv=kv, gama=float(herda("gama")),
                       gama_sat=float(gama_sat), phi=float(herda("phi")), sobrecarga=float(herda("sobrecarga")),
                       nivel_agua=na)
    fck = piscina.fck or getattr(pavimento, "fck", None) or edificio.fck
    return an.EntradaPiscina(tuple(paredes), tuple(lajes), regioes, nivel, solo, fck=float(fck), malha=malha,
                             fatores=fatores or an.FatoresPiscina(), cargas_area=tuple(cargas))


def _aceita_dois(f) -> bool:
    import inspect
    try:
        return len(inspect.signature(f).parameters) >= 2
    except (TypeError, ValueError):
        return False
