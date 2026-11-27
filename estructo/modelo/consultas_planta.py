"""Consultas sobre a planta de um pavimento (Ver › Consultar, thread «Interface e funções», 15/11/2026). Sem Qt.

«Área e CG»: a área em planta e o centro de gravidade de cada elemento escolhido, pela mesma geometria que a planta
desenha (`planta.figuras_da_planta`: o contorno de cada figura, menos os furos dela), e o conjunto somado. A conta é
a de `geometria.propriedades_planas` (Green e Steiner). Elementos sem área em planta (eixos, textos, cotas) ficam de
fora e são listados à parte.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from estructo.geometria import propriedades_planas as pp
from estructo.unidades import formatar_numero


@dataclass(frozen=True)
class AreaDoElemento:
    elemento_id: str
    tipo: str
    nome: str
    propriedades: pp.PropriedadesPlanas


def area_e_cg(edificio, pavimento_id: str, ids: Iterable[str]) -> tuple[list[AreaDoElemento], list[str]]:
    """(elementos com área, ids escolhidos sem área em planta). Só a camada ativa do pavimento."""
    from estructo import planta as pl
    ids = list(dict.fromkeys(ids))
    figuras = {f.elemento_id: f for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum")
               if f.camada == "ativo" and f.contornos}
    achados, sem_area = [], []
    for ident in ids:
        f = figuras.get(ident)
        if f is None:
            sem_area.append(ident)
            continue
        try:
            achados.append(AreaDoElemento(ident, f.tipo, f.titulo or f.nome, pp.de_regiao(f.contornos, f.furos)))
        except ValueError:
            sem_area.append(ident)
    return achados, sem_area


def _n(valor: float, casas: int) -> str:
    return formatar_numero(valor, casas)


def linhas_area_e_cg(achados: list[AreaDoElemento]) -> list[tuple[str, str]]:
    """Linhas (rótulo, valor) da janela de resultado: uma por elemento e o total com o CG do conjunto."""
    linhas = [(f"{a.nome} ({a.tipo.lower()})", f"A = {_n(a.propriedades.area, 4)} m²; CG = "
               f"({_n(a.propriedades.xg, 3)}; {_n(a.propriedades.yg, 3)}) m") for a in achados]
    if len(achados) > 1:
        total = pp.combinar(a.propriedades for a in achados)
        linhas.append(("Total", f"A = {_n(total.area, 4)} m²; CG = ({_n(total.xg, 3)}; {_n(total.yg, 3)}) m"))
    return linhas


def linhas_inercia(p: pp.PropriedadesPlanas) -> list[tuple[str, str]]:
    """Linhas (grandeza, valor) da «Inércia por pontos»: área, CG, inércias no CG e principais."""
    i1, i2, alfa = p.principais
    return [("Área", f"{_n(p.area, 4)} m²"),
            ("CG (x; y)", f"({_n(p.xg, 3)}; {_n(p.yg, 3)}) m"),
            ("Ix (eixo paralelo a x pelo CG)", f"{_n(p.ix, 6)} m⁴"),
            ("Iy (eixo paralelo a y pelo CG)", f"{_n(p.iy, 6)} m⁴"),
            ("Ixy (produto de inércia no CG)", f"{_n(p.ixy, 6)} m⁴"),
            ("I1 (principal maior)", f"{_n(i1, 6)} m⁴"),
            ("I2 (principal menor)", f"{_n(i2, 6)} m⁴"),
            ("α (de x ao eixo de I1, anti-horário)", f"{_n(alfa, 2)}°")]


# --- interferências (Pilares › Interferências e Modelo › Instalações › Interferências) ----------------------------------
AREA_MINIMA_INTERFERENCIA = 1e-6          # m² (1 mm²): abaixo disso é encosto, não interferência


def area_comum(p1, p2) -> float:
    """Área (m²) da interseção de dois polígonos simples, pelo Clipper (`geometria.encontros`); encostar dá zero."""
    import pyclipper
    from estructo.geometria.encontros import ESCALA, _int
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int(p1), pyclipper.PT_SUBJECT, True)
    pc.AddPath(_int(p2), pyclipper.PT_CLIP, True)
    partes = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    return sum(abs(pyclipper.Area(p)) for p in partes) / ESCALA ** 2


@dataclass(frozen=True)
class Interferencia:
    pavimento: str
    a_id: str
    a_nome: str
    b_id: str
    b_nome: str
    area: float                # m²


def _interferencias(edificio, tipos_a, tipos_b, filtro_a=None) -> list[Interferencia]:
    from estructo import planta as pl
    from estructo.modelo.pilar_inclinado import apoiado_em_pilar
    pilares = {p.id: p for p in edificio.pilares}
    achadas = []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        figs = [f for f in pl.figuras_da_planta(edificio, pav.id, "Nenhum") if f.camada == "ativo" and f.contornos]
        lado_a = [f for f in figs if f.tipo in tipos_a and (filtro_a is None or filtro_a(f))]
        lado_b = [f for f in figs if f.tipo in tipos_b]
        vistos = set()
        for fa in lado_a:
            for fb in lado_b:
                par = frozenset((fa.elemento_id, fb.elemento_id))
                if fa.elemento_id == fb.elemento_id or par in vistos:
                    continue
                vistos.add(par)
                if (fa.elemento_id in pilares and fb.elemento_id in pilares
                        and apoiado_em_pilar(edificio, pilares[fa.elemento_id], pilares[fb.elemento_id], pav.id)):
                    continue                           # D-576: o inclinado que nasce em outro pilar
                area = sum(area_comum(ca, cb) for ca in fa.contornos if len(ca) >= 3
                           for cb in fb.contornos if len(cb) >= 3)
                if area > AREA_MINIMA_INTERFERENCIA:
                    achadas.append(Interferencia(pav.nome, fa.elemento_id, fa.titulo or fa.nome, fb.elemento_id,
                                                 fb.titulo or fb.nome, area))
    return achadas


def interferencias_de_pilares(edificio) -> list[Interferencia]:
    """Pilares › Interferências: em cada planta, pilar sobre pilar e pilar dentro de abertura (shaft, furo), com área
    comum maior que 1 mm². Só os pilares com «Verificar interferências» ligado (campo do pilar)."""
    marcados = {p.id for p in edificio.pilares if getattr(p, "verificar_interferencias", True)}
    return _interferencias(edificio, ("Pilar",), ("Pilar", "Abertura"), lambda f: f.elemento_id in marcados)


def interferencias_de_instalacoes(edificio) -> list[Interferencia]:
    """Modelo › Instalações › Interferências: aberturas (shafts e furos de laje) sobre pilares e vigas."""
    return _interferencias(edificio, ("Abertura",), ("Pilar", "Viga"))


def linhas_interferencias(achadas: list[Interferencia]) -> list[tuple[str, str]]:
    if not achadas:
        return [("Resultado", "Nenhuma interferência")]
    return [(f"{i.pavimento}: {i.a_nome} × {i.b_nome}", f"área comum {_n(i.area * 1e4, 1)} cm²") for i in achadas]


# --- vinculações das lajes (Lajes › Vinculações) ----------------------------------------------------------------------
TOLERANCIA_VINCULO = 0.01        # m: o ponto do lado afastado 1 cm para fora procura a laje vizinha


@dataclass(frozen=True)
class VinculoDeBordo:
    lado: int                  # 1, 2, ... na ordem do contorno
    comprimento: float         # m
    condicao: str              # "Engastada", "Apoiada" ou "Livre"
    apoio: str                 # o que está sob o lado (viga, fechamento de bordo) e a laje vizinha


def _distancia_polilinha(p, pontos) -> float:
    from estructo.geometria import poligonos as pg
    return min((pg.distancia_ponto_segmento(p, a, b) for a, b in zip(pontos, pontos[1:])), default=math.inf)


def vinculacoes_da_laje(edificio, laje_id: str) -> list[VinculoDeBordo]:
    """Condição de cada lado da laje para o cálculo por placas isoladas (tabelas de Czerny e de Bares; Pinheiro,
    «Fundamentos do concreto e projeto de edifícios», EESC-USP, 2007, capítulo de lajes maciças, vinculação): lado com laje vizinha no mesmo nível, contínua sobre o apoio,
    é engastado; lado sobre viga ou parede sem vizinha (ou com vizinha em outro nível, rebaixo diferente) é apoiado;
    lado sem viga e sem vizinha é livre (fechamento de bordo ou nada). Hipótese D-392, item 9: a grelha do Estructo
    trata a continuidade sozinha; esta consulta é só a leitura clássica das bordas."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import comandos as cm
    _tipo, pav_id, _, laje = cm.localizar(edificio, laje_id)
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    contorno = list(laje.contorno)
    if len(contorno) < 3:
        return []
    horario = pg.area_assinada(contorno) < 0
    vinculos = []
    for k, (a, b) in enumerate(zip(contorno, contorno[1:] + contorno[:1]), 1):
        comp = math.dist(a, b)
        if comp < 1e-9:
            continue
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
        nx, ny = (uy, -ux) if not horario else (-uy, ux)          # normal para fora
        fora = (meio[0] + nx * TOLERANCIA_VINCULO, meio[1] + ny * TOLERANCIA_VINCULO)
        vizinha = next((o for o in pav.lajes if o.id != laje.id and len(o.contorno) >= 3
                        and pg.ponto_no_poligono(fora, o.contorno) == pg.DENTRO), None)
        viga = next((v for v in pav.vigas if _distancia_polilinha(meio, v.pontos) <= v.b / 2 + TOLERANCIA_VINCULO),
                    None)
        bordo = next((f for f in pav.bordos if _distancia_polilinha(meio, f.pontos) <= TOLERANCIA_VINCULO), None)
        apoio = viga.nome if viga is not None else (f"fechamento {bordo.nome}" if bordo is not None else "")
        if vizinha is not None and abs(vizinha.rebaixo - laje.rebaixo) <= 1e-6:
            condicao, texto = "Engastada", f"contínua com {vizinha.nome}" + (f" sobre {apoio}" if apoio else "")
        elif vizinha is not None:
            condicao, texto = ("Apoiada" if viga is not None else "Livre",
                               f"{apoio or 'sem viga'}; {vizinha.nome} em outro nível")
        elif viga is not None:
            condicao, texto = "Apoiada", apoio
        else:
            condicao, texto = "Livre", apoio or "sem viga nem fechamento"
        vinculos.append(VinculoDeBordo(k, comp, condicao, texto))
    return vinculos


def linhas_vinculacoes(nome: str, vinculos: list[VinculoDeBordo]) -> list[tuple[str, str]]:
    return [(f"{nome}, lado {v.lado} ({_n(v.comprimento, 2)} m)", f"{v.condicao}: {v.apoio}") for v in vinculos]


# --- conectividade (Modelo › Consistência › Conectividade) -------------------------------------------------------------
@dataclass(frozen=True)
class Desconexao:
    elemento_id: str
    nome: str
    problema: str


def conectividade(edificio, pavimento_id: str) -> list[Desconexao]:
    """Ligações da planta, como o modelo de grelha e de pórtico vai enxergar: cada ponta de viga tem de cair num pilar
    (contorno), noutra viga (até meia largura dela + 1 cm do eixo) ou num muro; a ponta solta é balanço (avisada para
    conferir). Pilar que passa na planta sem viga nenhuma chegando nele também é avisado (pilar sem travamento)."""
    from estructo import planta as pl
    from estructo.geometria import poligonos as pg
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    figs = [f for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum") if f.camada == "ativo" and f.contornos]
    pilares = [f for f in figs if f.tipo == "Pilar"]
    muros = [c for f in figs if f.tipo == "Muro" for c in f.contornos if len(c) >= 3]

    def no_pilar(p):
        return next((f for f in pilares for c in f.contornos if len(c) >= 3 and pg.ponto_no_poligono(p, c) != pg.FORA),
                    None)

    achadas, com_viga = [], set()
    for v in pav.vigas:
        if len(v.pontos) < 2:
            continue
        for ponta, p in (("inicial", v.pontos[0]), ("final", v.pontos[-1])):
            pilar = no_pilar(p)
            if pilar is not None:
                com_viga.add(pilar.elemento_id)
                continue
            if any(o.id != v.id and _distancia_polilinha(p, o.pontos) <= o.b / 2 + TOLERANCIA_VINCULO
                   for o in pav.vigas) or any(pg.ponto_no_poligono(p, c) != pg.FORA for c in muros):
                continue
            achadas.append(Desconexao(v.id, v.nome, f"ponta {ponta} solta (balanço): confira o apoio"))
        for f in pilares:                           # viga cujo eixo atravessa o pilar (sem ponta nele) também liga
            if f.elemento_id not in com_viga and any(len(c) >= 3 and _cruza(v.pontos, c) for c in f.contornos):
                com_viga.add(f.elemento_id)
    for f in pilares:
        if f.elemento_id not in com_viga:
            achadas.append(Desconexao(f.elemento_id, f.titulo or f.nome, "nenhuma viga chega no pilar nesta planta"))
    return achadas


def _cruza(pontos, contorno) -> bool:
    """A polilinha toca o polígono (um vértice dentro ou um trecho cortando uma aresta)."""
    from estructo.geometria import poligonos as pg
    if any(pg.ponto_no_poligono(p, contorno) != pg.FORA for p in pontos):
        return True
    arestas = list(zip(contorno, contorno[1:] + contorno[:1]))
    return any(pg.segmentos_se_tocam(a, b, c, d) for a, b in zip(pontos, pontos[1:]) for c, d in arestas)


def linhas_conectividade(achadas: list[Desconexao]) -> list[tuple[str, str]]:
    if not achadas:
        return [("Resultado", "Todas as pontas de viga apoiadas e todos os pilares com viga")]
    return [(d.nome, d.problema) for d in achadas]
