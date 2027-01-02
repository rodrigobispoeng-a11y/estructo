"""A prancha de telhamento (AS.9b): a planta das telhas da cobertura, a vista de cada parede por fora com a paginação das chapas, as chapas
recortadas uma a uma, os cortes nos arremates e a lista de compra. As plantas e as vistas saem em m do edifício; os cortes, em mm, e são cortes de
verdade nas telhas, nos arremates e nas barras montadas. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import groupby, pairwise

import numpy as np

from estructo.aplicacoes import metalica_cortes_do_painel as mcp
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    ESCALA_DA_LISTA,
    ESCALAS_DE_PLANTA,
    LIGACOES,
    MONTAGEM,
    N_CHAPA,
    N_COTA,
    N_FURO,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    PLANTA_MM,
    SUBTITULO_MM,
    TRACO_PONTO,
    _dec,
    _documento,
    _escala,
    _Folha,
    _largura,
    _mm,
    _tracejar,
    letra,
)
from estructo.desenho import documento as dd
from estructo.desenho.dxf_documento import PERSPECTIVA
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import aberturas_piso as ap
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import calhas
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo.elementos import DesenhoPlanta

COBERTURA, PAREDE, PAINEIS = "Planta de telhamento", "Fechamento da parede", "Paginação dos painéis"
CORTES, DAS_CALHAS, RECORTADAS, LISTA = "Detalhes do telhamento", "Detalhes das calhas", "Chapas recortadas", "Lista de telhas e painéis"
ESCALA_DOS_CORTES = 5
DISTANCIAS = (3.5, 5.0, 7.0, 9.5, 12.0, 15.0, 19.0, 24.0)               # mm de papel, da seta ao texto
FICA, EMENDA_DO_CORTE = 260.0, 30.0       # mm: o que se vê da ponta da chapa antes da interrupção, e o vão dela
ESCALAS_DAS_RECORTADAS = (20, 25, 30, 40, 50, 75, 100)
RECORTADA_MM, LINHA_DE_RECORTADAS_MM, ALTURA_DAS_RECORTADAS_MM = 150.0, 620.0, 440.0       # no papel
DENTRO = 0.30                # m: um eixo a menos disto da parede ainda é dela
NOTAS_MM = 145.0             # no papel, a largura das notas
NO_VALE = 0.012              # m, da borda da chapa: o corte ao longo dela passa pelo vale da onda
COM_CALHA = "BEIRAL COM CALHA"
ENTRE_AGUAS, NO_CONDUTOR = "CALHA ENTRE ÁGUAS", "CALHA ENTRE ÁGUAS NO CONDUTOR"                    # AS.9o
LONGE_DO_OITAO = 1.5         # m
ATRAS = 95.0                 # mm do que se vê atrás do plano do corte


@dataclass
class DaMacro:
    """As chapas e os arremates de uma macro, com as marcas da lista."""
    macro: object
    p: fc.Paginacao
    marcas: dict
    arremates: list                           # [(arremate, marca)]
    valores: dict
    cortes: list = field(default_factory=list)
    pontas: dict = field(default_factory=dict)               # {face: t das pontas das terças}

    @property
    def nome(self) -> str:
        return self.macro.nome


@dataclass
class Vista:
    """Um desenho de paginação: as faces que ele mostra e como elas vão para a folha."""
    d: DaMacro
    faces: list[int]
    nome: str                                 # do documento
    titulo: str
    q: object                                 # (face, t, s, h) → (x, y) em m da folha
    eixos: list
    em_pe: bool                               # a vista de uma parede
    giro: float = 0.0

    @property
    def area(self) -> float:
        return sum(self.d.p.faces[k].regiao.area for k in self.faces)


@dataclass
class Corte:
    letra: str
    titulo: str
    centro: np.ndarray                        # mm no edifício
    direita: np.ndarray
    cima: np.ndarray
    meia: tuple                               # ((x0, x1), (y0, y1)) em mm
    face: int
    pontas: tuple                             # as duas pontas da marca na vista, em (t, s)
    olha: tuple | None = None                 # na folha; sem ele, à esquerda de quem vai da primeira para a segunda
    medidas: list = field(default_factory=list)             # [(ponto, ponto, lado)] em mm no edifício; lado ±0,5: na linha de dentro
    salto: tuple | None = None                # (y0, y1) que não se desenha, em mm do centro: a longarina longe da ponta da parede

    def mapa(self, q) -> np.ndarray:
        """De mm do centro para mm da folha, com o trecho do salto encolhido."""
        q = np.array(q, float)[:2]
        if self.salto is not None:
            y0, y1 = self.salto
            encolhe = y1 - y0 - EMENDA_DO_CORTE
            meio = (y0 + y1) / 2
            if y0 > 0 and q[1] > meio:
                q[1] -= encolhe
            elif y1 < 0 and q[1] < meio:
                q[1] += encolhe
        return q

    @property
    def da_calha(self) -> bool:
        """AS.2z5: os cortes das calhas saem num desenho só deles."""
        return "CALHA" in self.titulo

    @property
    def partes(self) -> list[tuple]:
        """As janelas que se desenham, em mm do centro."""
        x, (a, b) = self.meia
        return [(x, (a, b))] if self.salto is None else [(x, (a, self.salto[0])), (x, (self.salto[1], b))]


# --- o que há para desenhar -----------------------------------------------------------------------------------------------
def das_macros(edificio, fora=()) -> list[DaMacro]:
    """As de telha e de painel que se montam. As áreas de steel deck que já têm a planta da laje (`fora`: ids) ficam com ela."""
    saida = []
    for c in edificio.conjuntos_metalicos:
        if c.tipo not in cj.SEM_BARRAS or c.id in fora:
            continue
        try:
            p = fc.paginar(edificio, c)
        except cj.ConjuntoInvalido:
            continue                                         # a lista de chapas diz por quê
        d = DaMacro(c, p, *fc.marcas(c.nome, p), cj.conferir(c.tipo, c.parametros))
        if c.tipo == cj.COBRIR:
            ids = {i for m in fc.macros_de_apoio(edificio, c) for i in m.barras.values()}
            d.pontas = {k: [_na_face(face, q)[0] for b in edificio.barras_metalicas if b.id in ids for q in (b.inicio, b.fim)] for k, face in enumerate(p.faces)}
        d.cortes = _cortes_da_macro(d)
        saida.append(d)
    return saida


def vistas(eixos, macros: list[DaMacro]) -> list[Vista]:
    saida = []
    for d in macros:
        deitadas = [k for k, f in enumerate(d.p.faces) if abs(f.normais[0][2]) > 0.1]
        if d.macro.tipo == cj.AREA:
            saida += [_planta(d, [k], eixos, f"{PAINEIS} - {_da_face(d, k)}", f"PAGINAÇÃO DOS PAINÉIS - {_da_face(d, k)}") for k in deitadas]
        elif deitadas:
            saida.append(_planta(d, deitadas, eixos, f"{COBERTURA} - {d.nome}", f"PLANTA DE TELHAMENTO - {d.nome}"))
        saida += [_elevacao(d, k, eixos) for k in range(len(d.p.faces)) if k not in deitadas]
    return saida


def _da_face(d: DaMacro, k: int) -> str:
    return d.nome if len(d.p.faces) == 1 else f"{d.nome}.{k + 1}"


def _planta(d: DaMacro, faces: list[int], eixos, nome: str, titulo: str) -> Vista:
    """Como no edifício; a cobertura inclinada em relação a x e y sai girada, com as terças na horizontal."""
    t = np.array(d.p.faces[faces[0]].t[:2])
    giro, graus = np.eye(2), 0.0
    if min(abs(t)) > 1e-3:
        t = t / np.linalg.norm(t) * (1.0 if t[0] > 0 else -1.0)
        giro, graus = np.array([t, [-t[1], t[0]]]), math.degrees(math.atan2(t[1], t[0]))
        eixos = [(n, tuple(giro @ np.asarray(p, float)[:2]), tuple(giro @ np.asarray(v, float)[:2])) for n, p, v in eixos]
        eixos = [(n, p, v) for n, p, v in eixos if min(abs(v[0]), abs(v[1])) < 1e-6]

    def q(k: int, t, s, h=0.0) -> tuple[float, float]:
        return tuple(float(x) for x in giro @ d.p.faces[k].no_espaco(t, s, h)[:2])
    return Vista(d, faces, nome, titulo, q, eixos, False, graus)


def _elevacao(d: DaMacro, k: int, eixos) -> Vista:
    """De frente para a face de fora da telha, com os níveis do edifício na altura."""
    n, direita = _da_parede(d.p.faces[k])
    face = d.p.faces[k]

    def q(k: int, t, s, h=0.0) -> tuple[float, float]:
        p = d.p.faces[k].no_espaco(t, s, h)
        return float(p @ direita), float(p[2])
    xs = [q(k, t, 0.0)[0] for t in (face.regiao.bounds[0], face.regiao.bounds[2])]
    cruzam = [(nome, (float(np.dot(p, direita[:2])), 0.0), (0.0, 1.0)) for nome, p, v in eixos if abs(np.dot(v, direita[:2])) < 1e-3]
    cruzam = [e for e in cruzam if min(xs) - DENTRO < e[1][0] < max(xs) + DENTRO]
    onde = _da_face(d, k)
    dela = np.array(face.pontos[0][:2]) @ n[:2]
    no_eixo = next((nome for nome, p, v in eixos if abs(np.dot(v, n[:2])) < 1e-3 and abs(np.dot(p, n[:2]) - dela) < 0.6), "")
    return Vista(d, [k], f"{PAREDE} - {onde}", f"FECHAMENTO DA PAREDE {onde}{f' - EIXO {no_eixo}' if no_eixo else ''} - VISTA {_lado(d)}", q, cruzam, True)


def _lado(d: DaMacro) -> str:
    return "POR DENTRO" if d.valores.get("lado") == cj.POR_DENTRO else "POR FORA"


def _da_parede(face) -> tuple[np.ndarray, np.ndarray]:
    """(para fora, para a direita de quem olha de fora)."""
    n = np.array(face.normais[0], float)
    n = n / np.linalg.norm(n)
    return n, np.cross(mv.Z, n)


# --- planta e elevação ----------------------------------------------------------------------------------------------------
def paginacao(o, v: Vista, tabela, ordem: int):
    d, faces = v.d, [(k, v.d.p.faces[k]) for k in v.faces]
    chapas = {k: [c for c in d.p.chapas if c.face == k] for k in v.faces}
    pontos = [v.q(k, *p) for k in v.faces for c in chapas[k] for p in c.contorno]
    caixa = (*(min(p[i] for p in pontos) for i in (0, 1)), *(max(p[i] for p in pontos) for i in (0, 1)))
    f = _Folha(o.escala(v.nome, _escala(ESCALAS_DE_PLANTA, (1000 * (caixa[2] - caixa[0]), PLANTA_MM[0] - 170), (1000 * (caixa[3] - caixa[1]), PLANTA_MM[1]))))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    for k, _face in faces:
        for c in chapas[k]:
            for anel in (c.contorno, *c.furos):
                pts = [v.q(k, *p) for p in anel]
                f.prim(N_CHAPA, "Polilinha", pts, fechada=True)
                for a, b in zip(pts, [*pts[1:], pts[0]]):
                    oc.reta(a, b)
    _apoios(f, oc, o.edificio, v)
    _eixos_e_cotas(f, oc, v, faces, caixa)
    dos_arremates = _contornos_dos_arremates(f, oc, v)
    for x in d.cortes:
        if x.face in v.faces:
            _marcar(f, oc, v, x)
    dos_vaos = [t for k, face in faces for t in _vaos(f, oc, v, k, face)]
    for k, face in faces:
        if not v.em_pe and face.inclinacao < 1.0:
            _caimento(f, oc, v, k, face)
    soltas = [s for k, face in faces for s in _marcas_das_chapas(f, oc, v, k, face, chapas[k])]
    requadros, ids = set(), set()
    for k, face in faces:                                    # AS.9s: o requadro dos vãos da área; o perfil vai nas notas
        for a in (*face.travessas, *face.barrotes) if d.macro.tipo == cj.AREA else ():
            de_pe = a in face.barrotes
            peca, qa = a.peca(o.edificio)[0], (lambda t, s, k=k, de_pe=de_pe: v.q(k, s, t) if de_pe else v.q(k, t, s))
            requadros.add(peca.perfil)
            ids.add(peca.id)
            mp.marca_ao_longo(f, oc, a.nome, qa(a.t0, a.s), qa(a.t1, a.s), pf.perfil(peca.perfil).b / 2000)
    for marca, alvo in soltas:
        mv.chamada_livre(f, oc, [marca], alvo)
    for marca, alvo, fora in dos_arremates:
        mv.chamada_livre(f, oc, [marca], alvo, preferir=fora)
    for texto, alvo in dos_vaos:
        mv.chamada_livre(f, oc, [texto], alvo, nivel=N_QUADRO)
    _hachurar_translucidas(f, oc, v, chapas)
    if v.em_pe:
        _ondas(f, oc, v, chapas)
    bx0, by0, bx1, _by1 = f.caixa()
    mv.titulo(f, v.titulo, (bx0, by0 - 6.0 * f.mm))
    _quadros(f, v, [c for k in v.faces for c in chapas[k]], tabela, bx1 + 12.0 * f.mm, caixa[3] + 16.0 * f.mm, sorted(requadros), ap.da_ligacao(o.edificio, ids) if ids else "", _nas_bordas(o.edificio, v))
    doc = _documento(f, v.nome, MONTAGEM, ordem)
    for n in doc.niveis:                                     # as ondas na pena fina, para a chapa e as marcas continuarem à frente
        if n.numero == N_PERFIL:
            n.nome = f"Ondas das telhas {PERSPECTIVA}"
    return doc


def _nas_bordas(edificio, v: Vista) -> list[str]:
    """AS.9u5: a parede e o guarda-corpo na borda dos vãos."""
    if v.d.macro.tipo == cj.AREA:
        return [t for k in v.faces for t in bv.notas_do_piso(edificio, v.d.p.faces[k])]
    if v.d.macro.tipo != cj.COBRIR or not any(c.tipo == cj.ABRIR and bv.tem(c.parametros) for c in edificio.conjuntos_metalicos):
        return []
    deles = {m.id for m in fc.macros_com_peso(edificio, v.d.macro)}
    return bv.notas_da_cobertura(edificio, [x for x in ac.do_edificio(edificio) if x.tercas in deles])


ENTRE_ONDAS_MM = 0.5                     # no papel: duas linhas da onda mais juntas do que isto viram uma
RAMPA_MM = 1.0                           # no papel: rampa mais estreita do que isto sai só com a borda da onda alta


def _no_vale(produto) -> float:
    """m da borda da telha a um ponto do vale; na que começa no meio da onda alta, depois da rampa."""
    return NO_VALE + (produto.crista / 2 + produto.rampa if produto.borda_na_crista else 0.0)


def dobras_da_onda(produto, escala: int) -> list[float]:
    """Onde a telha vista de frente muda de plano, em m da largura útil: o pé e o alto de cada rampa; na ondulada, o alto e o baixo de cada onda. O que
    fica junto demais no papel se reduz às bordas da onda alta e, menor ainda, ao meio dela. Vazio nas chapas lisas."""
    if not produto.altura:
        return []
    ondas = max(1, round(produto.util / produto.passo))
    p, menor = produto.util / ondas, ENTRE_ONDAS_MM * escala / 1000
    if not produto.crista:
        return [(k + y) * p for k in range(ondas) for y in ((0.0, 0.5) if p / 2 >= menor else (0.5,)) if k or y]
    alta, rampa = produto.crista, produto.rampa
    meia = [alta / 2] if alta >= menor else [0.0]
    if rampa >= RAMPA_MM * escala / 1000 and alta >= menor and p - alta - 2 * rampa >= menor:
        meia.append(alta / 2 + rampa)
    if produto.borda_na_crista:
        return sorted({x for k in range(ondas + 1) for m in meia for lado in (-1, 1) if 1e-6 < (x := round(k * p + lado * m, 6)) < produto.util - 1e-6})
    return sorted({round((k + 0.5) * p + lado * m, 6) for k in range(ondas) for m in meia for lado in (-1, 1)})


def _ondas(f: _Folha, oc: mv.Ocupado, v: Vista, chapas) -> None:
    """Pedido do Eng. Rodrigo de 01/01/2027: «Nas vistas de elevações com fechamentos, represente as ondas altas e baixas das telhas». Interrompidas nos
    vãos, nos recortes e em volta dos textos."""
    from shapely.geometry import LineString, Polygon, box
    from shapely.ops import unary_union
    dobras = dobras_da_onda(v.d.p.produto, f.escala)
    if not dobras:
        return
    textos = unary_union([box(*c) for c in oc.caixas])
    for k in v.faces:
        for c in chapas[k]:
            chapa = Polygon([v.q(k, *p) for p in c.contorno], [[v.q(k, *p) for p in anel] for anel in c.furos])
            s0, s1 = min(q[1] for q in c.contorno) - 1.0, max(q[1] for q in c.contorno) + 1.0
            for x in dobras:
                livre = LineString([v.q(k, c.t0 + x, s0), v.q(k, c.t0 + x, s1)]).intersection(chapa).difference(textos)
                for g in getattr(livre, "geoms", [livre]):
                    if g.geom_type == "LineString" and g.length > f.mm:
                        f.prim(N_PERFIL, "Linha", list(g.coords))


def _hachurar_translucidas(f: _Folha, oc: mv.Ocupado, v: Vista, chapas) -> None:
    """AS.9d: por último, interrompida em volta dos textos. O pedaço que cerca um texto se parte ao meio, porque a hachura não tem furo."""
    from shapely.geometry import LineString, Polygon, box
    from shapely.ops import split, unary_union
    textos = unary_union([box(*c) for c in oc.caixas])
    for k in v.faces:
        for c in chapas[k]:
            if not c.translucida:
                continue
            resta = [Polygon([v.q(k, *p) for p in c.contorno], [[v.q(k, *p) for p in anel] for anel in c.furos]).difference(textos)]
            while resta:
                g = resta.pop()
                if hasattr(g, "geoms"):
                    resta += [x for x in g.geoms if x.geom_type == "Polygon"]
                elif g.interiors:
                    x, (_x0, y0, _x1, y1) = g.interiors[0].centroid.x, g.bounds
                    resta.append(split(g, LineString([(x, y0 - 1.0), (x, y1 + 1.0)])))
                elif not g.is_empty:
                    f.objetos.append(dd.ObjetoDesenho(nivel=N_CHAPA, anotacao=DesenhoPlanta(
                        tipo="Hachura", pontos=list(g.exterior.coords)[:-1], padrao_hachura="Diagonal", escala_hachura=1.2, borda_hachura="Sem borda")))


def _apoios(f: _Folha, oc: mv.Ocupado, edificio, v: Vista) -> None:
    """As linhas de centro das terças, longarinas e montantes em que as chapas se apoiam; na área, os apoios dela."""
    d = v.d
    retas = []
    if d.macro.tipo == cj.AREA:
        for k in v.faces:
            face = d.p.faces[k]
            retas += [(v.q(k, a.t0, a.s), v.q(k, a.t1, a.s)) for a in (*face.donos, *face.travessas)] + [(v.q(k, a.s, a.t0), v.q(k, a.s, a.t1)) for a in face.barrotes]
    else:
        macros = fc.macros_com_peso(edificio, d.macro)
        deles = {m.id for m in macros}
        macros += [c for c in edificio.conjuntos_metalicos if c.id in {x.id for x in ac.do_edificio(edificio) if x.tercas in deles}]                    # AS.9d
        ids = {i for m in macros for i in m.barras.values()}
        for b in edificio.barras_metalicas:
            if b.id not in ids or b.funcao == bm.CORRENTE:
                continue
            for k in v.faces:
                face = d.p.faces[k]
                locais = [_na_face(face, p) for p in (b.inicio, b.fim)]
                if v.em_pe and any(abs(h) > DENTRO + face.afastamento for _t, _s, h in locais):
                    continue                                 # da outra parede
                if v.em_pe or k == v.faces[0]:
                    retas.append(tuple(v.q(k, t, s) for t, s, _h in locais) if v.em_pe else _em_planta(v, b))
    for a, b in dict.fromkeys(retas):
        _tracejar(f, N_OCULTA, a, b, TRACO_PONTO)
        oc.reta(a, b)


def _na_face(face, p) -> tuple[float, float, float]:
    """(t, s, distância) do ponto na primeira faixa da face."""
    w = np.asarray(p, float) - face.pontos[0]
    s = np.subtract(face.pontos[1], face.pontos[0])
    n = np.array(face.normais[0])
    return float(w @ np.array(face.t)), float(w @ s / np.linalg.norm(s)), float(w @ n / np.linalg.norm(n))


def _em_planta(v: Vista, b) -> tuple:
    g = math.radians(v.giro)
    return tuple((p[0] * math.cos(g) + p[1] * math.sin(g), p[1] * math.cos(g) - p[0] * math.sin(g)) for p in (b.inicio, b.fim))


def _eixos_e_cotas(f: _Folha, oc: mv.Ocupado, v: Vista, faces, caixa) -> None:
    """Os eixos e a corrente entre eles; os apoios ao longo da chapa, na medida dela, e do outro lado as bordas; na parede, os vãos e os níveis."""
    mm, (x0, y0, x1, y1) = f.mm, caixa
    eixos = [e for e in v.eixos if v.em_pe or x0 - DENTRO < e[1][0] < x1 + DENTRO and abs(e[2][0]) < 1e-6 or y0 - DENTRO < e[1][1] < y1 + DENTRO and abs(e[2][1]) < 1e-6]
    em_x, em_y = mv.ortogonais(eixos)
    if eixos:
        mv.eixos(f, eixos, caixa, (33.0 * mm,) * 4, oc)
    if len(em_x) > 1:
        mv.corrente(f, [x for x, _n in em_x], y1 + 14.0 * mm, oc=oc)
        if len(em_x) > 2:
            mv.corrente(f, [em_x[0][0], em_x[-1][0]], y1 + 22.0 * mm, oc=oc)
    if len(em_y) > 1:
        mv.corrente(f, [y for y, _n in em_y], x0 - 14.0 * mm, True, oc=oc)
        if len(em_y) > 2:
            mv.corrente(f, [em_y[0][0], em_y[-1][0]], x0 - 22.0 * mm, True, oc=oc)
    if v.em_pe:
        (k, face), = faces
        vaos = [(sorted((v.q(k, a, 0.0)[0], v.q(k, b, 0.0)[0])), p, q) for a, b, p, q, _pe in face.vaos]
        if vaos:
            mv.corrente(f, [x0, *(x for xs, _p, _q in vaos for x in xs), x1], y0 - 14.0 * mm, oc=oc)
        mv.corrente(f, [x0, x1], y0 - 22.0 * mm, oc=oc)
        dos_apoios = [np.array([v.q(k, t, s) for t in (0.0, 1.0)]) for s in face.apoios]        # na folha, duas pontas da linha
        deitados = [a[0][1] for a in dos_apoios if abs(a[1][1] - a[0][1]) < 1e-6]
        if len(deitados) < len(dos_apoios):                  # a área com as chapas na horizontal: apoios de pé
            mv.corrente(f, [x0, *(a[0][0] for a in dos_apoios if x0 < a[0][0] < x1), x1], y0 - 14.0 * mm, oc=oc)
        mv.corrente(f, [y0, *(y for y in deitados if y0 < y < y1), y1], x0 - 14.0 * mm, True, oc=oc)
        mv.corrente(f, [y0, y1], x0 - 22.0 * mm, True, oc=oc)
        if vaos:
            mv.corrente(f, [y0, *(y for _xs, *zs in vaos for y in zs), y1], x1 + 14.0 * mm, True, oc=oc)
        for y in (y0, y1):
            mv.nivel_el(f, (x0 - 27.0 * mm, y), 1000 * y, "", -1.0)
        return
    corre_em_x = abs(np.subtract(v.q(faces[0][0], 0.0, 1.0), v.q(faces[0][0], 0.0, 0.0))[0]) > 1e-3
    onde = y0 - 14.0 * mm if corre_em_x else x1 + 14.0 * mm
    for k, face in faces:                                    # ao longo de cada água, na medida da chapa
        s0, s1 = face.regiao.bounds[1], face.regiao.bounds[3]
        lugar = {v.q(k, 0.0, s)[0 if corre_em_x else 1]: 1000 * s for s in [s0, *(s for s in face.apoios if s0 < s < s1), s1]}
        cresce = lugar[max(lugar)] > lugar[min(lugar)]
        mv.corrente(f, lugar, onde, not corre_em_x, oc=oc, medidas=lugar if cresce else {a: -b for a, b in lugar.items()}, para_dentro=True)
    fora = x1 + 14.0 * mm if corre_em_x else y0 - 14.0 * mm
    bordas = (y0, y1) if corre_em_x else (x0, x1)
    juntas = {round(v.q(k, t, 0.0)[1 if corre_em_x else 0], 4): 1000 * t for k, _f in faces for t in _bordas_das_series(v.d, k)}
    na_chapa = None                                          # a área que sobe com as chapas na horizontal: na medida dela, não em planta
    if len(faces) == 1 and abs(faces[0][1].t[2]) > 1e-6:
        na_chapa = juntas if juntas[max(juntas)] > juntas[min(juntas)] else {a: -b for a, b in juntas.items()}
        bordas = (min(juntas), max(juntas))
    mv.corrente(f, juntas, fora, corre_em_x, oc=oc, medidas=na_chapa)
    if len(juntas) > 2:
        mv.corrente(f, bordas, x1 + 22.0 * mm if corre_em_x else y0 - 22.0 * mm, corre_em_x, oc=oc, medidas=na_chapa)
    # AS.9d: os vãos, por fora das outras: ao longo de cada água na medida da chapa, e de través
    mais = 30.0 * mm if len(juntas) > 2 else 22.0 * mm
    de_traves: dict[float, float] = {}
    for k, face in faces:
        t0, s0, t1, s1 = face.regiao.bounds
        if not face.vaos:
            continue
        lugar = {v.q(k, 0.0, s)[0 if corre_em_x else 1]: 1000 * s for s in _sem_repetir((s0, *(s for x in face.vaos for s in x[2:4]), s1))}
        cresce = lugar[max(lugar)] > lugar[min(lugar)]
        mv.corrente(f, lugar, y0 - 22.0 * mm if corre_em_x else x1 + 22.0 * mm, not corre_em_x, oc=oc, medidas=lugar if cresce else {a: -b for a, b in lugar.items()}, para_dentro=True)
        de_traves |= {round(v.q(k, t, 0.0)[1 if corre_em_x else 0], 4): 1000 * t for t in (t0, *(t for x in face.vaos for t in x[:2]), t1)}
    if de_traves:
        if na_chapa is not None and de_traves[max(de_traves)] < de_traves[min(de_traves)]:
            de_traves = {a: -b for a, b in de_traves.items()}
        mv.corrente(f, _sem_repetir(de_traves), x1 + mais if corre_em_x else y0 - mais, corre_em_x, oc=oc, medidas=de_traves if na_chapa is not None else None)


def _sem_repetir(xs) -> list[float]:
    saida: list[float] = []
    for x in sorted(xs):
        if not saida or x - saida[-1] > 1e-3:
            saida.append(x)
    return saida


def series(d: DaMacro, k: int) -> list[list]:
    """As chapas iguais, uma ao lado da outra na mesma fiada."""
    def chave(c):
        return c.fiada, round(min(q[1] for q in c.contorno), 3), c.t0
    saida: list[list] = []
    for c in sorted((c for c in d.p.chapas if c.face == k), key=chave):
        antes = saida[-1][-1] if saida else None
        if antes is not None and d.marcas[antes] == d.marcas[c] and chave(antes)[:2] == chave(c)[:2] and abs(c.t0 - antes.t0 - d.p.produto.util) < 1e-3:
            saida[-1].append(c)
        else:
            saida.append([c])
    return saida


def _bordas_das_series(d: DaMacro, k: int) -> set[float]:
    return {e for xs in series(d, k) for c in (xs[0], xs[-1]) for e in (min(q[0] for q in c.contorno), max(q[0] for q in c.contorno))
            if e in (min(q[0] for q in xs[0].contorno), max(q[0] for q in xs[-1].contorno))}


def _marcas_das_chapas(f: _Folha, oc: mv.Ocupado, v: Vista, k: int, face, chapas) -> list[tuple]:
    """A marca ao longo da chapa; nas iguais, uma vez só, com a quantidade e a seta de ponta a ponta. Devolve as que não couberam."""
    soltas = []
    for xs in series(v.d, k):
        c = xs[len(xs) // 2]
        marca = v.d.marcas[c]
        texto = f"{len(xs)}× {marca}" if len(xs) > 1 else marca
        ts, w = [q[0] for q in c.contorno], (_largura(texto, sd.TEXTO_MM) + 1.0) * f.mm
        seta = 2.5 * f.mm if len(xs) > 1 else 0.0
        r, sobra = 0.6 * sd.TEXTO_MM * f.mm, (max(ts) - min(ts)) / 2 - 0.65 * sd.TEXTO_MM * f.mm

        def trecho(t, c=c):
            a, b = (np.array(v.q(k, t, s)) for s in _livre_na_chapa(c, t))
            n = float(np.linalg.norm(b - a))
            return a, b, n, (b - a) / max(n, 1e-9)
        meio = (min(ts) + max(ts)) / 2
        a, b, n, ao_longo = trecho(meio)
        if sobra < 0 or n < w + 2 * seta:
            soltas.append((texto, tuple((a + b) / 2)))
            continue

        def peso(p, w=w, d=ao_longo, r=r, meio=meio, seta=seta) -> float:
            em = _s_de(v, k, meio, p - d * (w / 2 + 1.2 * f.mm)) if seta else math.inf
            no_apoio = 9.0 * any(abs(em - a) < 1.5 * f.mm for a in face.apoios)                 # a seta em cima da linha do apoio
            return no_apoio + sum(oc.peso((*(m - r), *(m + r))) for z in np.linspace(-0.5, 0.5, 9) for m in [p + d * w * z])
        lugares = []                                         # do meio para fora; as iguais ficam na linha do meio, com a seta
        for lado in (0.0, 0.4, -0.4, 0.8, -0.8) if len(xs) == 1 else (0.0,):
            a, b, n, _d = trecho(meio + lado * sobra)
            folga = (n - w) / 2 - seta
            lugares += [(a + b) / 2 + ao_longo * folga * u for u in (0.0, 0.25, -0.25, 0.5, -0.5, 0.75, -0.75, 1.0, -1.0) if folga >= 0]
        onde = min(lugares, key=peso)
        angulo = math.atan2(ao_longo[1], ao_longo[0])
        angulo = (angulo + math.pi / 2 - 1e-6) % math.pi - math.pi / 2 + 1e-6
        f.texto(N_MARCA, texto, tuple(onde), angulo=angulo)
        for z in np.linspace(-0.5, 0.5, 9):
            m = onde + ao_longo * w * z
            oc.caixa(*(m - r), *(m + r))
        if len(xs) > 1:
            em = _s_de(v, k, meio, onde - ao_longo * (w / 2 + 1.2 * f.mm))
            p, q = (v.q(k, t, em) for t in (min(x[0] for x in xs[0].contorno), max(x[0] for x in xs[-1].contorno)))
            f.prim(N_QUADRO, "Linha", [p, q])
            mv.seta_cheia(f, N_QUADRO, q, p)
            mv.seta_cheia(f, N_QUADRO, p, q)
            oc.reta(p, q)
    return soltas


def _s_de(v: Vista, k: int, t: float, ponto) -> float:
    """O s do ponto da folha, no caminho das chapas."""
    s0, s1 = v.d.p.faces[k].regiao.bounds[1::2]
    ss = np.linspace(s0, s1, 400)
    qs = np.array([v.q(k, t, s) for s in ss])
    return float(ss[np.argmin(np.linalg.norm(qs - ponto, axis=1))])


def _livre_na_chapa(c, t: float) -> tuple[float, float]:
    """O trecho mais comprido da chapa na linha `t`."""
    from shapely.geometry import LineString, Polygon
    y = [q[1] for q in c.contorno]
    g = Polygon(c.contorno, c.furos).intersection(LineString([(t, min(y) - 1), (t, max(y) + 1)]))
    trechos = [x for x in getattr(g, "geoms", [g]) if x.geom_type == "LineString" and x.length > 0]
    if not trechos:
        return min(y), max(y)
    _x0, s0, _x1, s1 = max(trechos, key=lambda x: x.length).bounds
    return s0, s1


def _vaos(f: _Folha, oc: mv.Ocupado, v: Vista, k: int, face) -> list[tuple]:
    """As portas e janelas: as diagonais e a medida no meio. Devolve [(medida, onde a chamada chega)] das que não couberam ali."""
    soltas = []
    nomes = [x.nome for x in face.domos] if v.d.macro.tipo == cj.AREA else []
    for i, (x0, x1, z0, z1, *_no_pe) in enumerate(face.vaos):
        a, b, c, d = (v.q(k, x, z) for x, z in ((x0, z0), (x1, z1), (x0, z1), (x1, z0)))
        if nomes:                                            # AS.9s: a planta da área é a da laje, com as medidas como estão na folha
            if texto := mv.vao_na_planta(f, oc, N_OCULTA, N_QUADRO, nomes[i], (a, b, c, d)):
                soltas.append((texto, tuple(np.add(a, b) / 2)))
            continue
        texto = f"VÃO {_mm(1000 * (x1 - x0))} × {_mm(1000 * (z1 - z0))}"
        w, alto = _largura(texto, sd.TEXTO_MM) * f.mm, abs(b[1] - a[1])
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        do_texto = (m[0] - w / 2, m[1] - 1.5 * f.mm, m[0] + w / 2, m[1] + 1.5 * f.mm)
        no_meio = mv.Ocupado()                               # as marcas dos cortes; as linhas das chapas não entram no vão
        no_meio.caixas = oc.caixas
        cabe = w < abs(b[0] - a[0]) and alto > 8.0 * f.mm and not no_meio.peso(do_texto)
        for p, q in ((a, b), (c, d)) if i not in face.contornos else ():     # interrompidas em volta do texto
            meia = np.subtract(q, p) / 2
            u = min((w / 2 + 1.5 * f.mm) / abs(meia[0]), 2.8 * f.mm / abs(meia[1])) if cabe else 0.0
            for ponta, s in ((p, -1.0), (q, 1.0)):
                fim = tuple(m + s * u * meia)
                f.prim(N_OCULTA, "Linha", [ponta, fim])
                oc.reta(ponta, fim)
        if cabe:
            f.texto(N_QUADRO, texto, m)
            oc.caixa(*do_texto)
        else:
            soltas.append((texto, (m[0], m[1] + 0.2 * alto)))
    return soltas


def _contornos_dos_arremates(f: _Folha, oc: mv.Ocupado, v: Vista) -> list[tuple]:
    """As abas que se veem na vista. Devolve [(marca, onde a chamada chega, para que lado ela sai)]."""
    saida, d = [], v.d
    centro = np.mean([v.q(k, *p) for k in v.faces for c in d.p.chapas if c.face == k for p in c.contorno], axis=0)
    g = math.radians(v.giro)
    direita = np.array([math.cos(g), math.sin(g), 0.0]) if not v.em_pe else _da_parede(d.p.faces[v.faces[0]])[1]
    cima = mv.Z if v.em_pe else np.array([-math.sin(g), math.cos(g), 0.0])
    for x, marca in d.arremates:
        if x.face not in v.faces or x.tipo in (*ar.DE_BARRA, ar.PINGADEIRA):               # AS.9m: embaixo da telha
            continue
        if x.tipo == ar.CONDUTOR:
            volta = [(float(np.dot(p, direita)), float(np.dot(p, cima))) for p in (aba[0] for aba in x.abas)]
            f.prim(N_FURO, "Polilinha", volta, fechada=True)
            alvo = volta[int(np.argmax([math.dist(q, centro) for q in volta]))]
            saida.append((f"{marca} Ø{1000 * _valores_da_calha(d, x)['condutor_d']:.0f}", alvo, tuple(float(z) or 1.0 for z in np.sign(np.subtract(alvo, centro)))))
            continue
        abas = []
        for aba in x.abas:
            pts = [(float(np.dot(p, direita)), float(np.dot(p, cima))) for p in aba]
            area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, [*pts[1:], pts[0]]))) / 2
            if area > 0.25 * math.dist(aba[0], aba[1]) * math.dist(aba[1], aba[2]):               # a aba de perfil é só uma linha
                abas.append((round(aba[0][2], 3), pts))
        if x.tipo == ar.CALHA:                               # o fundo vem em faixas entre os condutores, e a telha cobre um pedaço
            from shapely.geometry import Polygon
            from shapely.ops import unary_union
            telha = unary_union([Polygon([v.q(k, *p) for p in c.contorno]) for k in v.faces for c in d.p.chapas if c.face == k]).buffer(1e-4)
            livres = [unary_union([Polygon(g.exterior) for u in (unary_union([Polygon(pts).buffer(1e-4, join_style=2) for y, pts in abas if y == z]),)
                                   for g in getattr(u, "geoms", [u])]).difference(telha) for z in sorted({z for z, _ in abas})]
            abas = []
            for g in (g for r in livres for g in getattr(r, "geoms", [r]) if g.area > 1e-3):
                q = list(g.minimum_rotated_rectangle.exterior.coords)[:-1]               # como as outras: do começo ao fim da peça, e de volta
                k = max(range(4), key=lambda k: (round(math.dist(q[k], q[(k + 1) % 4]), 3), -q[k][1], -q[k][0]))
                abas.append((0.0, q[k:] + q[:k]))
        abas = [pts for _z, pts in abas]
        for pts in abas:
            f.prim(N_FURO, "Polilinha", pts, fechada=True)
            for a, b in zip(pts, [*pts[1:], pts[0]]):
                oc.reta(a, b)
        if not abas:
            continue
        maior = max(abas, key=lambda pts: max(math.dist(pts[0], q) for q in pts))
        a, b = np.mean(maior[:1] + maior[-1:], axis=0), np.mean(maior[1:3], axis=0)
        alvo = a + (b - a) * 0.3 if np.linalg.norm(b - a) > np.linalg.norm(np.subtract(maior[0], maior[-1])) else np.mean(maior, axis=0)
        fora = alvo - centro
        saida.append((marca, tuple(map(float, alvo)), tuple(float(z) or 1.0 for z in np.sign(fora))))
    return saida


def _caimento(f: _Folha, oc: mv.Ocupado, v: Vista, k: int, face) -> None:
    """A seta para onde a água corre, com a inclinação."""
    t0, s0, t1, s1 = face.regiao.bounds
    alto = face.no_espaco(0.0, s1, 0.0)[2] > face.no_espaco(0.0, s0, 0.0)[2]
    de, ate = (0.80, 0.55) if alto else (0.20, 0.45)
    t = t0 + 0.12 * (t1 - t0)
    a, b = (np.array(v.q(k, t, s0 + u * (s1 - s0))) for u in (de, ate))
    f.prim(N_QUADRO, "Linha", [tuple(a), tuple(b)])
    mv.seta_cheia(f, N_QUADRO, tuple(a), tuple(b))
    oc.reta(a, b)
    d = (b - a) / np.linalg.norm(b - a)
    angulo = (math.atan2(d[1], d[0]) + math.pi / 2 - 1e-6) % math.pi - math.pi / 2 + 1e-6
    lado = np.array([-math.sin(angulo), math.cos(angulo)]) * 1.9 * f.mm
    f.texto(N_QUADRO, f"i = {inclinacao(face)}", tuple((a + b) / 2 + lado), angulo=angulo)
    w = _largura("i = 10,0 %", sd.TEXTO_MM) * f.mm / 2
    c = (a + b) / 2 + lado
    r = np.abs(d) * w + 1.5 * f.mm
    oc.caixa(*(c - r), *(c + r))


def inclinacao(face) -> str:
    """«10,0 %»; no arco, da menor à maior."""
    ds = [np.subtract(b, a) for a, b in pairwise(face.pontos)]
    vs_ = [100 * abs(d[2]) / max(1e-9, math.hypot(d[0], d[1])) for d in ds]
    return f"{_dec(min(vs_), 1)} %" if max(vs_) - min(vs_) < 0.05 else f"{_dec(min(vs_), 1)} a {_dec(max(vs_), 1)} %"


def _marcar(f: _Folha, oc: mv.Ocupado, v: Vista, x: Corte) -> None:
    """A marca do corte, com pelo menos 14 mm entre as pontas."""
    a, b = (np.array(v.q(x.face, *p)) for p in x.pontas)
    m, n = (a + b) / 2, float(np.linalg.norm(b - a))
    d = (b - a) / n
    meia = max(n / 2, 7.0 * f.mm)
    mv.marca_do_corte(f, oc, m - d * meia, m + d * meia, x.letra, x.olha)


# --- quadros --------------------------------------------------------------------------------------------------------------
COLUNAS = (("MARCA", 18), ("QUANT.", 14), ("LARGURA (mm)", 24), ("COMPRIMENTO (mm)", 32), ("CORTE", 20), ("kg", 18))


def _int(m: float) -> str:
    """O comprimento em mm, sem casas."""
    return f"{1000 * m:.0f}"


def _linhas_das_chapas(d: DaMacro, chapas, translucidas: bool = False) -> tuple[list, float]:
    chapas = [c for c in chapas if c.translucida == translucidas]
    quantas, linhas, total = Counter(d.marcas[c] for c in chapas), [], 0.0
    for comprimento, largura, corte, xs in fc.grupos(d.p):
        n = quantas[d.marcas[xs[0]]]
        if n:
            massa = n * sum(c.area for c in xs) / len(xs) * d.p.da_chapa(xs[0]).peso
            total += massa
            linhas.append([d.marcas[xs[0]], str(n), _int(largura), _int(comprimento), corte, _dec(massa, 1)])
    return linhas, total


def _quadros(f: _Folha, v: Vista, chapas, tabela, x0: float, y: float, requadros=(), ligacao: str = "", nas_bordas=()) -> None:
    d, mm = v.d, f.mm
    linhas, total = _linhas_das_chapas(d, chapas)
    _d, y = tabela(f, x0, y, f"{'PAINÉIS' if d.p.produto.linha not in pr.TELHAS else 'TELHAS'} - {mt.caixa_alta(d)}", COLUNAS, linhas,
                   f"TOTAL {len(chapas) - sum(c.translucida for c in chapas)} CHAPAS, {_dec(total, 1)} kg")
    if n := sum(c.translucida for c in chapas):
        linhas, total = _linhas_das_chapas(d, chapas, True)
        _d, y = tabela(f, x0, y - 9.0 * mm, f"TELHAS TRANSLÚCIDAS (HACHURADAS) - PRFV {d.p.prfv.nome}", COLUNAS, linhas, f"TOTAL {n} CHAPAS, {_dec(total, 1)} kg")
    dela = [(x, marca) for x, marca in d.arremates if x.face in v.faces]
    linhas, com_calha = [], any(x.tipo in ar.DA_CALHA for x, _m in dela)
    for marca, xs in groupby(sorted(dela, key=lambda i: int(i[1].rpartition("-A")[2])), key=lambda i: i[1]):
        xs = [x for x, _m in xs]
        linhas.append([marca, str(len(xs)), xs[0].peca + (f", {_dec(1000 * xs[0].espessura)} mm" if com_calha and xs[0].tipo not in ar.DE_BARRA else ""), _int(xs[0].desenvolvimento), _int(xs[0].comprimento), _dec(sum(x.massa for x in xs), 1)])
    if linhas:
        _d, y = tabela(f, x0, y - 9.0 * mm, "ARREMATES" + (f" - {ar.NOME.upper().replace(' MM', ' mm')}" if not com_calha else ""),
                       (("MARCA", 18), ("QUANT.", 14), ("PEÇA", 54 if com_calha or any(x.vao for x, _m in dela) else 34), ("DESENV. (mm)", 24), ("COMPRIMENTO (mm)", 32), ("kg", 18)), linhas,
                       f"TOTAL {_dec(sum(x.massa for x, _m in dela), 1)} kg")
    faces = [d.p.faces[k] for k in v.faces]
    vao = max((b - a for face in faces for a, b in pairwise(face.apoios)), default=0.0)
    linhas = [["Área coberta" if not v.em_pe else "Área fechada", f"{_dec(v.area, 1)} m²"], ["Largura útil", f"{_mm(1000 * d.p.produto.util)} mm"]]
    if vao:
        linhas.append(["Maior distância entre apoios", f"{_int(vao)} mm"])
    if not d.p.produto.em_placas and _fiadas(d, v.faces) > 1:
        linhas.append(["Recobrimento na emenda", f"{_mm(1000 * d.valores['recobrimento'])} mm"])
    linhas.append(["Peso do produto", f"{_dec(d.p.variante.peso)} kg/m²"])
    if n:
        linhas.append(["Telha translúcida", f"{_dec(100 * sum(c.area for c in chapas if c.translucida) / sum(c.area for c in chapas), 0)} % da área"])
    _d, y = tabela(f, x0, y - 9.0 * mm, "RESUMO", (("ITEM", 52), ("VALOR", 30)), linhas)
    escrever_notas(f, _notas(v, requadros, ligacao, nas_bordas), x0, y - 8.0 * mm)


def _fiadas(d: DaMacro, faces) -> int:
    return max((c.fiada for c in d.p.chapas if c.face in faces), default=0) + 1


def _notas(v: Vista, requadros=(), ligacao: str = "", nas_bordas=()) -> list[str]:
    d = v.d
    recortadas = any(fc.corte_da(c) == "Recortada" for c in d.p.chapas if c.face in v.faces)
    return ["Conferir na obra os apoios e os vãos antes de cortar as chapas.",
            "Largura das chapas: a útil. O recobrimento lateral é o do fabricante." if not d.p.produto.em_placas else "Medidas das placas de eixo a eixo das juntas; descontar a folga do fabricante.",
            *(["Medidas ao longo das telhas na inclinação da água, não em planta."] if not v.em_pe and (d.macro.tipo == cj.COBRIR or any(abs(d.p.faces[k].t[2]) > 1e-6 for k in v.faces)) else []),
            *(["Telha translúcida: não pisar nela, trabalhar sobre passarela apoiada nas terças; furo 2 mm maior que o parafuso e a 5 cm ou mais da borda."]
              if any(c.translucida for c in d.p.chapas if c.face in v.faces) else []),
            *([f"Requadro dos vãos: {', '.join(requadros)}. O painel apoia-se e fixa-se nele. {ligacao}".rstrip()] if requadros else []), *nas_bordas,
            *([f"As chapas recortadas estão no desenho {RECORTADAS} - {d.nome}."] if recortadas else []),
            *([f"Os cortes marcados estão {' e '.join(onde)}."] if (onde := [t for t, calha in (("nos detalhes do telhamento", False), ("nos detalhes das calhas", True))
                                                                   if any(x.face in v.faces and x.da_calha == calha for x in d.cortes)]) else []),
            *([d.p.faces[k].calha.nota() for k in v.faces if d.p.faces[k].calha][:1]),
            *([d.p.faces[k].rincao.nota() for k in v.faces if d.p.faces[k].rincao][:1]),
            *(["Arremates com o comprimento total; dividir em barras com transpasse."] if any(x.face in v.faces for x, _m in d.arremates) else []),
            "Fixadores: os típicos estão nos detalhes do telhamento; confirmar com o fabricante e com a sucção do vento do projeto. Não estão nos quadros.",
            *([f"Planta girada {_dec(v.giro, 1)}° para as terças saírem na horizontal."] if v.giro else []),
            *(f"VERIFICAR: {a}" for a in d.p.avisos)]


def escrever_notas(f: _Folha, notas, x0: float, y: float) -> None:
    f.texto(N_QUADRO, "NOTAS", (x0, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    linhas = [("    " if j else f"{k}. ") + t for k, nota in enumerate(notas, 1) for j, t in enumerate(sd.quebrar(nota, 74))]
    for k, t in enumerate(linhas):
        f.texto(N_QUADRO, t, (x0, y - (5.0 + 3.8 * k) * f.mm), alinhar="esquerda")


# --- chapas recortadas ----------------------------------------------------------------------------------------------------
def tem_recortadas(d: DaMacro) -> bool:
    return any(fc.corte_da(c) == "Recortada" for c in d.p.chapas)


def recortadas(o, d: DaMacro, ordem: int) -> list:
    """Cada forma uma vez, como se vê de fora, com as medidas para cortar. Passando da altura da folha, continua noutro desenho."""
    formas = [(d.marcas[xs[0]], len(xs), fc.forma(d.p.faces[c.face], c, d.p.produto.util), comprimento)
              for comprimento, _l, corte, xs in fc.grupos(d.p) if corte == "Recortada" for c in [max(xs, key=lambda c: c.area)]]
    if not formas:
        return []
    nome = f"{RECORTADAS} - {d.nome}"
    escala = o.escala(nome, _escala(ESCALAS_DAS_RECORTADAS, (1000 * max(x[3] for x in formas), RECORTADA_MM)))
    folhas: list[_Folha] = []
    x = y = baixo = 0.0
    for marca, n, aneis, comprimento in formas:
        mm = escala / 1000
        largura = (max(q[0] for q in aneis[0]) - min(q[0] for q in aneis[0])) + 34.0 * mm
        alto = comprimento + 29.0 * mm
        if folhas and x + largura > LINHA_DE_RECORTADAS_MM * mm:
            x, y = 0.0, baixo
        if not folhas or alto - y > ALTURA_DAS_RECORTADAS_MM * mm and y < 0:
            folhas.append(_Folha(escala).em(0.0, 0.0))
            x = y = baixo = 0.0
        _uma_recortada(folhas[-1], marca, n, aneis, (x + 17.0 * mm, y - comprimento))
        x += largura
        baixo = min(baixo, y - alto)
    saida = []
    for k, f in enumerate(folhas):
        bx0, _y0, _x1, by1 = f.caixa()
        f.sublinhado(f"CHAPAS RECORTADAS - {d.nome}" + (" (CONT.)" if k else ""), (bx0, by1 + 17.0 * f.mm), f"1:{escala}", TITULO_DETALHE_MM, sd.N_TITULO)
        f.texto(N_QUADRO, f"{d.p.produto.nome}, {d.p.variante.nome}. Vistas {_lado(d).lower()} do edifício; medidas em mm.", (bx0, by1 + 7.0 * f.mm), alinhar="esquerda")
        saida.append(_documento(f, nome + (f" ({k + 1})" if k else ""), LIGACOES, ordem + k))
    return saida


def _uma_recortada(f: _Folha, marca: str, n: int, aneis, canto) -> None:
    x0, y0 = canto
    menor = min(q[0] for q in aneis[0])
    aneis = [[(x0 + a - menor, y0 + b) for a, b in anel] for anel in aneis]
    for anel in aneis:
        f.prim(N_CHAPA, "Polilinha", anel, fechada=True)
    todos = [q for anel in aneis for q in anel]
    xs, ys = sorted({round(q[0], 4) for q in todos}), sorted({round(q[1], 4) for q in todos})
    meio = (xs[0] + xs[-1]) / 2
    mv.corrente(f, xs, ys[0] - 9.0 * f.mm)
    if len(xs) > 2:
        mv.corrente(f, [xs[0], xs[-1]], ys[0] - 16.0 * f.mm)
    dos_lados = [sorted({round(q[1], 4) for q in todos if (q[0] <= meio) == esquerda} | {ys[0]}) for esquerda in (True, False)]
    mv.corrente(f, dos_lados[0], xs[0] - 5.0 * f.mm, True)
    if dos_lados[1] != dos_lados[0]:
        mv.corrente(f, dos_lados[1], xs[-1] + 7.0 * f.mm, True)
    f.texto(N_MARCA, f"{marca} ({n}×)", (meio, ys[-1] + 3.5 * f.mm), altura_mm=SUBTITULO_MM)


# --- cortes ---------------------------------------------------------------------------------------------------------------
def _cortes_da_macro(d: DaMacro) -> list[Corte]:
    """Um de cada situação que a macro tem, na primeira face em que ela aparece."""
    if d.macro.tipo == cj.AREA:
        return []
    feitos: dict[str, Corte] = {}
    for k, face in enumerate(d.p.faces):
        for x in (_do_telhado if d.macro.tipo == cj.COBRIR else _da_parede_em_corte)(d, k, face):
            feitos.setdefault(x.titulo, x)
    saida = list(feitos.values())
    for i, x in enumerate(saida):
        x.letra = letra(i)
    return saida


def _vale(d: DaMacro, k: int, s0: float, s1: float, perto: float) -> float | None:
    """t no vale de uma chapa que vai de s0 a s1, a mais perto de `perto`."""
    from shapely.geometry import LineString
    regiao = d.p.faces[k].regiao.buffer(1e-6)
    ts = [c.t0 + _no_vale(d.p.produto) for c in d.p.chapas if c.face == k]
    ts = [t for t in ts if regiao.contains(LineString([(t, s0), (t, s1)]))]
    return min(ts, key=lambda t: abs(t - perto), default=None)


def _mm_em(face, t, s, h=0.0) -> np.ndarray:
    return 1000 * face.no_espaco(t, s, h)


def _do_telhado(d: DaMacro, k: int, face) -> list[Corte]:
    t0, _s0, t1, _s1 = face.regiao.bounds
    alto = d.p.produto.alto(d.p.variante)
    saida = []

    def ao_longo(titulo: str, s: float, dentro: float, para_fora: float, meia, medidas=(), perto: float | None = None) -> None:
        """Em pé, ao longo da chapa, com a direita para `para_fora` em s; `dentro` (m): quanto da chapa tem de haver ali."""
        t = _vale(d, k, *sorted((s - para_fora * dentro, s - para_fora * 1e-3)), t0 + 0.37 * (t1 - t0)) if perto is None else perto
        if t is None:
            return
        rumo = _mm_em(face, t, s) - _mm_em(face, t, s - para_fora * 0.1)
        rumo[2] = 0.0
        direita = rumo / np.linalg.norm(rumo)
        saida.append(Corte("", titulo, _mm_em(face, t, s), direita, mv.Z, meia, k, ((t, s - para_fora * 0.35), (t, s + para_fora * 0.35)),
                           medidas=[(_mm_em(face, t, a, h), _mm_em(face, t, b, h), fora) for a, b, h, fora in medidas]))
    ap = face.apoios
    baixo = next((b for b in face.bordas if b[0] == ar.LATERAIS), None)
    s_baixo, s_alto = baixo[3] if baixo else face.regiao.bounds[1], face.regiao.bounds[3]
    if face.calha is not None:                               # AS.9m
        x, z = _da_calha(face)
        escora = _na_longarina(face)
        ate = min(z) if escora is None else min(*z, escora[1] - 50.0)                # AS.9q: até embaixo da longarina
        ao_longo(COM_CALHA, s_baixo, 0.40, -1.0, ((-1000 * face.calha.beiral.fim_da_telha - 160.0, max(q[0] for q in x) + 60.0), (ate - 60.0, 160.0)),
                 [(ap[0], s_baixo, alto, 1.0)], _junto_de_um_suporte(d, k, face.calha))
        if (t := next((t for ts in face.calha.condutores for t in ts), None)) is not None:
            ref = saida[-1] if saida else None
            if ref is not None:
                saida.append(replace(ref, titulo="CALHA NO CONDUTOR", centro=ref.centro + 1000 * (t - ref.pontas[0][0]) * np.array(face.t), medidas=[],
                                     meia=((min(q[0] for q in x) - 90.0, max(q[0] for q in x) + 60.0), (min(z) - 260.0, 60.0)), pontas=tuple((t, q[1]) for q in ref.pontas)))
    elif "Beiral" in face.arremates:
        ao_longo("BEIRAL", s_baixo, 0.40, -1.0, ((-(max(0.0, ap[0] - s_baixo) * 1000 + 180.0), 120.0), (-260.0, 120.0)), [(ap[0], s_baixo, alto, 1.0)] if ap[0] - s_baixo > 0.03 else ())
    elif face.rincao is not None:                            # AS.9o: a origem é a ponta da telha desta água
        r = face.rincao
        meio = _meio_da_calha(r)
        baixo_z = 1000 * (r.perfil[2][1] - r.barra[2] - r.da_telha(0, r.v["calha_b"] / 2 - calhas.ENTRA))
        ao_longo(ENTRE_AGUAS, s_baixo, 0.40, -1.0, ((meio - 1000 * r.distancias[0] - 160.0, meio + 1000 * r.distancias[1] + 160.0), (baixo_z - 170.0, 160.0)), (),
                 _junto_de_um_suporte(d, k, r))
        if saida and (t := next((t for ts in r.condutores for t in ts), None)) is not None:
            ref = saida[-1]
            saida.append(replace(ref, titulo=NO_CONDUTOR, centro=ref.centro + 1000 * (t - ref.pontas[0][0]) * np.array(face.t),
                                 meia=(ref.meia[0], (baixo_z - 200.0, ref.meia[1][1])), pontas=tuple((t, q[1]) for q in ref.pontas)))
    elif "Calha" in face.arremates:
        ao_longo("CALHA", s_baixo, 0.40, -1.0, ((-480.0, 480.0), (-260.0, 260.0)))
    if any(b[0] == ar.CUMEEIRA for b in face.bordas):
        ao_longo("CUMEEIRA", s_alto, 0.40, 1.0, ((-480.0, 480.0), (-330.0, 120.0)), [(ap[-1], s_alto, 0.0, -1.0)] if s_alto - ap[-1] > 0.03 else ())
    elif any(b[0] == ar.ALTO for b in face.bordas):
        ao_longo("TOPO DA ÁGUA", s_alto, 0.40, 1.0, ((-480.0, 200.0), (-330.0, 200.0)), [(ap[-1], s_alto, alto, 1.0)] if s_alto - ap[-1] > 0.03 else ())
    com_gola = next(((q, x.v["gola"]) for q, x in zip(face.vaos, face.domos) if x.v["gola"] > 0 and x.v["aba"] > 0), None)
    if com_gola is not None:                                 # AS.9d: a gola, embaixo e em cima do vão
        (x0, x1, z0, z1, _no_pe), gola = com_gola
        meia = (-340.0, 220.0), (-300.0, 60.0 + 1000 * (d.p.produto.altura + gola))
        ao_longo("ABERTURA, LADO DE BAIXO", z0, min(0.30, z0 - s_baixo), 1.0, meia, (), x0 + 0.2 * (x1 - x0))
        ao_longo("ABERTURA, LADO DE CIMA", z1, min(0.30, s_alto - z1), -1.0, meia, (), x0 + 0.8 * (x1 - x0))
    if (e := _emenda(d, k)) is not None:
        ao_longo("EMENDA DAS TELHAS", sum(e) / 2, 0.40, 1.0, ((-300.0, 300.0), (-260.0, 120.0)), [(*e, alto, 1.0), *_ao_apoio(ap, e, alto)])
    if baixo is not None and ap:                             # de través, rente à terça
        _tipo, t, sinal, s0, s1 = baixo
        s = min((a for a in ap if s0 < a < s1), key=lambda a: abs(a - (s0 + s1) / 2), default=None)
        if s is not None:
            fim = _fim_das_tercas(d, k, t, sinal)
            n = np.array(face.no_espaco(t, s, 1.0) - face.no_espaco(t, s, 0.0))
            olha = np.cross(n, sinal * np.array(face.t))
            s -= 0.05 * float(np.sign(olha @ (face.no_espaco(t, s + 0.1, 0.0) - face.no_espaco(t, s, 0.0))))              # a terça fica atrás do plano
            saida.append(Corte("", "LATERAL", _mm_em(face, t, s), sinal * np.array(face.t), n / np.linalg.norm(n), ((-min(700.0, 1000 * fim + 350.0), 180.0), (-330.0, 200.0)), k,
                               ((t - sinal * 0.35, s), (t + sinal * 0.35, s))))
    return saida


def _meio_da_calha(r) -> float:
    """AS.9o: em mm, da ponta da telha ao meio da calha entre águas."""
    return 500 * r.v["calha_b"] - 1000 * calhas.ENTRA


def _cotas_entre_aguas(f: _Folha, oc: mv.Ocupado, r, alto_da_telha: float) -> tuple[float, float, float, float]:
    """AS.9o: a largura e a altura da calha, quanto cada telha entra e de terça a terça, na origem da ponta da telha. Devolve o vão de dentro da calha."""
    meio, x, z0 = _meio_da_calha(r), 500 * r.v["calha_b"], r.da_telha(0, r.v["calha_b"] / 2 - calhas.ENTRA)
    fundo, alto = (1000 * (z - z0) for z in (r.perfil[2][1], r.no_lado))
    entra = calhas.ENTRA

    def em_cima(k: int, de: float) -> tuple[float, float]:
        """O alto da telha do lado k a `de` (m) do meio da calha."""
        return meio + (2 * k - 1) * 1000 * de, 1000 * (r.da_telha(k, de) - z0 + alto_da_telha * math.hypot(1.0, r.lados[k].tangente))
    lados = [[em_cima(k, de) for de in (r.v["calha_b"] / 2, r.v["calha_b"] / 2 - entra, r.distancias[k])] for k in (0, 1)]
    topo = max(p[1] for lado in lados for p in lado[:2])
    for p, q, lado, onde in (((meio - x, fundo), (meio + x, fundo), (0.0, 1.0), COTA_1),
                             (*((x, topo) for x, _z in lados[0][:2]), (0.0, 1.0), COTA_1), (*((x, topo) for x, _z in lados[1][1::-1]), (0.0, 1.0), COTA_1),
                             (*((lado[2][0], max(p[2][1] for p in lados)) for lado in lados), (0.0, 1.0), COTA_2)):
        _cotar(f, oc, np.array(p), np.array(q), np.array(lado), onde, f"{math.dist(p, q):.0f}")
    f.medida((meio + x, fundo), (meio + x, alto), (1.0, 0.0), COTA_1, " ")                       # o número entre a linha e a calha: do outro lado passa a terça
    m = f.p((meio + x, (fundo + alto) / 2))
    f.texto(N_COTA, f"{alto - fundo:.0f}", (m[0] + (COTA_1 - 1.7) * f.t, m[1]), alinhar="centro", angulo=math.pi / 2)
    return meio - x, fundo, meio + x, alto


def _junto_de_um_suporte(d: DaMacro, k: int, calha) -> float:
    """O vale da telha com um suporte da calha logo atrás do corte, longe dos oitões."""
    face = d.p.faces[k]
    b = calha.beiral
    atras = -float(np.sign(np.dot(np.cross(b.fora, mv.Z), b.t))) or 1.0
    t0, _s0, t1, _s1 = face.regiao.bounds
    ts = [t for f in b.faixas for t in calha.posicoes_dos_suportes(*f)]
    onda = [(a[0] + b[0]) / 2 for a, b in pairwise(d.p.produto.secao(d.p.variante)) if a[2] == b[2] == min(q[2] for q in d.p.produto.secao(d.p.variante))]
    vales = sorted(c.t0 + x for c in d.p.chapas if c.face == k and c.inteira for x in (_no_vale(d.p.produto), *(x for x in onda if 0.03 < x < d.p.produto.util - 0.03)))
    dentro = [t for t in vales if t0 + LONGE_DO_OITAO < t < t1 - LONGE_DO_OITAO] or vales
    return min(dentro, key=lambda t: min(abs((s - t) * atras - ATRAS / 2000) for s in ts))


def _da_calha(face) -> tuple[list, list]:
    """O corte da calha em mm, com a origem na ponta da telha, na face de baixo dela: os pontos e as cotas."""
    b = face.calha.beiral
    pontos = [(1000 * (x - b.fim_da_telha), 1000 * (z - b.telha(b.fim_da_telha))) for x, z in face.calha.perfil]
    return pontos, [q[1] for q in pontos]


def _na_longarina(face) -> tuple[float, float] | None:
    """AS.9q: em mm, na origem de `_da_calha`, onde o suporte escora na longarina."""
    c, b = face.calha, face.calha.beiral
    return None if c.z_da_longarina is None else (1000 * (b.dentro - c.barra[2] / 2 - b.fim_da_telha), 1000 * (c.z_da_longarina - b.telha(b.fim_da_telha)))


def _fim_das_tercas(d: DaMacro, k: int, t: float, sinal: float) -> float:
    """m da borda lateral à ponta das terças: o que a telha passa delas."""
    return max(0.0, sinal * t - max(sinal * x for x in d.pontas[k])) if d.pontas.get(k) else 0.0


def _emenda(d: DaMacro, k: int) -> tuple[float, float] | None:
    """(começo da chapa de cima, fim da de baixo) na primeira emenda."""
    if d.p.produto.em_placas:
        return None
    de_cima = [c for c in d.p.chapas if c.face == k and c.fiada == 1]
    for c in de_cima:
        s = min(q[1] for q in c.contorno)
        ate = max((max(q[1] for q in x.contorno) for x in d.p.chapas if x.face == k and x.fiada == 0 and x.t0 == c.t0), default=s)
        if ate > s + 1e-3:
            return s, ate
    return None


def _ao_apoio(apoios, e, alto: float) -> list[tuple]:
    """Do apoio às pontas das duas chapas da emenda: as cotas (s, s, altura, lado), na linha de dentro."""
    a = next((a for a in apoios if e[0] + 0.01 < a < e[1] - 0.01), None)
    return [] if a is None else [(e[0], a, alto, 0.5), (a, e[1], alto, 0.5)]


def _da_parede_em_corte(d: DaMacro, k: int, face) -> list[Corte]:
    n, direita = _da_parede(face)
    t0, s0, t1, s1 = face.regiao.bounds
    saida = []

    def em_pe(titulo: str, s: float, dentro: tuple[float, float], perto: float, meia, medidas=(), salto=None) -> None:
        """O de fora à direita; olha para a direita da vista."""
        t = _vale(d, k, *dentro, perto)
        if t is not None:
            saida.append(Corte("", titulo, _mm_em(face, t, s), n, mv.Z, meia, k, ((t, s - 0.3), (t, s + 0.3)), (1.0, 0.0),
                               [(_mm_em(face, t, a, h), _mm_em(face, t, b, h), fora) for a, b, h, fora in medidas], salto))

    def ate_a_longarina(s: float, para_dentro: float, curta: float):
        """A janela, as cotas e a interrupção do corte que vai da ponta da chapa em s à primeira longarina."""
        a = next((a for a in (face.apoios if para_dentro > 0 else face.apoios[::-1]) if 0.03 < para_dentro * (a - s)), None)
        if a is None:
            return (-150.0, curta), (), None
        v = 1000 * abs(a - s)
        salto = (FICA, v - 160.0) if v - 160.0 - FICA > 4 * EMENDA_DO_CORTE else None
        medidas = [(*sorted((a, s)), alto, 1.0)]
        return (-150.0, v + 160.0), medidas, salto
    alto = d.p.produto.alto(d.p.variante)

    def deitado(titulo: str, t: float, s: float, meia) -> None:
        """Visto do alto, com o de fora embaixo."""
        saida.append(Corte("", titulo, _mm_em(face, t, s), direita, -n, meia, k, tuple((t + u * float(np.dot(face.t, direita)), s) for u in (-0.3, 0.3)), (0.0, -1.0)))
    ao_meio = t0 + 0.37 * (t1 - t0)
    altura, medidas, salto = ate_a_longarina(s0, 1.0, 380.0)
    em_pe("PÉ DA PAREDE", s0, (s0 + 1e-3, s0 + 0.3), ao_meio, ((-300.0, 160.0), altura), medidas, salto)
    t = _vale(d, k, s0 + 1e-3, s0 + 0.3, ao_meio)
    if t is not None:
        topo = _livre_na_chapa(max((c for c in d.p.chapas if c.face == k and c.t0 <= t < c.t0 + d.p.produto.util), key=lambda c: max(q[1] for q in c.contorno)), t)[1]
        (_y0, y1), medidas, salto = ate_a_longarina(topo, -1.0, 380.0)
        em_pe("TOPO DA PAREDE", topo, (topo - 0.3, topo - 1e-3), t, ((-480.0, 300.0), (-y1, 260.0)), medidas, (-salto[1], -salto[0]) if salto else None)
    # os arremates da outra parede saem nos cortes dela; o desta vai até a face da outra, perto do fim das chapas
    proprios = [[_na_face(face, p)[:2] for p in x.abas[0][:2]] for x, _m in d.arremates if x.face == k and x.tipo == ar.CANTOS]
    canto = next(((c, p, q) for c in face.cantos for p, q in proprios if abs(c[0] - p[0]) < ar.MESMO_CANTO), None)
    if canto is not None:
        (t, sinal, *_c), (_t0, z0), (_t1, z1) = canto
        s = next((a + 0.06 for a in face.apoios if z0 < a + 0.06 < z1), (z0 + z1) / 2)
        lado = sinal * float(np.dot(face.t, direita))
        meia = (-180.0, 620.0) if lado < 0 else (-620.0, 180.0)
        # com a telha por dentro, a outra aba atravessa a onda para o lado dela: a janela vai até a ponta
        ate = max((float(np.dot(1000 * np.array(p) - _mm_em(face, t, s), n)) for x, _m in d.arremates if x.face == k and x.tipo == ar.CANTOS
                   for aba in x.abas for p in aba), default=0.0)
        deitado("CANTO", t, s, (meia, (-max(160.0, ate + 40.0), 560.0)))
    for x0, x1, z0, z1, no_pe in [x for i, x in enumerate(face.vaos) if i not in face.contornos][:1] if d.valores["rufo"] else ():
        meio = (x0 + x1) / 2
        em_pe("VERGA", z1, (z1 + 1e-3, min(z1 + 0.25, s1)), meio, ((-380.0, 220.0), (-150.0, 350.0)))
        if not no_pe:
            em_pe("PEITORIL", z0, (max(z0 - 0.25, s0), z0 - 1e-3), meio, ((-380.0, 220.0), (-350.0, 150.0)))
        no_lado = float(np.dot(face.t, direita)) > 0
        deitado("OMBREIRA", x1, (z0 + z1) / 2, (((-150.0, 420.0) if no_lado else (-420.0, 150.0)), (-160.0, 380.0)))
    if (e := _emenda(d, k)) is not None:
        em_pe("EMENDA DAS CHAPAS", sum(e) / 2, (e[0] - 0.2, e[1] + 0.2), ao_meio, ((-300.0, 160.0), (-260.0, 260.0)), [(*e, alto, 1.0), *_ao_apoio(face.apoios, e, alto)])
    return saida


def corpos(edificio, macros: list[DaMacro]) -> list:
    """As telhas e os arremates de todas as macros em corpos das vistas, em mm; `dados`: o que se escreve na chamada."""
    from estructo.geometria.solidos_fechamento import de_fechamentos
    saida = []
    solidos = de_fechamentos(edificio, {d.macro.id for d in macros})
    for d in macros:
        textos = [mt.caixa_alta(d)] * len(d.p.chapas) + [_do_arremate(d, x, marca) for x, marca in d.arremates]
        dobras = [_dobras(d, c) for c in d.p.chapas]
        for k, (s, texto) in enumerate(zip(solidos[d.macro.id], textos)):
            p = 1000 * np.array(s.vertices)
            c = vs.Corpo([p[list(t)] for t in s.triangulos], np.concatenate([p[np.array(s.arestas)], *dobras[k:k + 1]]), pd.CHAPA, None, texto)
            c.dono = c
            saida.append(c)
    return saida


def _valores_da_calha(d: DaMacro, x) -> dict:
    """Os valores da calha de que a peça sai: os da macro dela, se foi lançada à mão (AS.9z4)."""
    face = d.p.faces[x.face]
    calha = face.calha or face.rincao                        # no ponto baixo há o beiral ou o encontro, nunca os dois
    return calha.v if calha else d.valores


def _do_arremate(d: DaMacro, x, marca: str) -> str:
    texto = f"{marca}  {ar.NOMES[x.tipo].upper()}{x.medida}"
    if x.tipo in ar.DE_BARRA:
        texto += f" A CADA {_int(_valores_da_calha(d, x)['suportes'])} mm"
    return texto


def _dobras(d: DaMacro, c) -> np.ndarray:
    """As quinas da onda ao longo da chapa, na face de cima, em mm: no corte ao longo dela, a crista aparece atrás do vale."""
    face, retas = d.p.faces[c.face], []
    for x, _baixo, h in d.p.produto.secao(d.p.variante)[1:-1]:
        s0, s1 = _livre_na_chapa(c, c.t0 + x)
        if min(q[0] for q in c.contorno) < c.t0 + x < max(q[0] for q in c.contorno):
            cotas = [s0, *(float(s) for s in face.s[1:-1] if s0 < s < s1), s1]
            retas += [(_mm_em(face, c.t0 + x, a, h), _mm_em(face, c.t0 + x, b, h)) for a, b in pairwise(cotas)]
    return np.array(retas).reshape(-1, 2, 3)


def detalhes(o, d: DaMacro, das_telhas: list, ordem: int, das_calhas: bool = False):
    """Os detalhes típicos da telha e os cortes da macro, na escala 1:5, e a disposição das telhas na escala em que cabe; ou só os cortes das calhas dela."""
    cortes, nome = [c for c in d.cortes if c.da_calha == das_calhas], DAS_CALHAS if das_calhas else CORTES
    if not (cortes if das_calhas else d.cortes):
        return None
    f = _Folha(ESCALA_DOS_CORTES)
    tudo = das_telhas + [c for p in o.cena.pecas for c in p.corpos] + list(o.cena.blocos) + list(o.cena.lajes)
    f.sublinhado(f"{nome.upper()} - {d.nome}", (0.0, 0.0), "", TITULO_DETALHE_MM, sd.N_TITULO)
    x, y, apoio = 0.0, -12.0 * f.mm, "TERÇA" if d.macro.tipo == cj.COBRIR else "LONGARINA"
    if not das_calhas and (inteira := mt.disposicao(d)) is not None:
        x = mt.desenhar_disposicao(f, d, inteira, tudo, x, y, inclinacao)
    coluna = x if d.macro.tipo == cj.REVESTIR else 0.0       # o corte da parede inteira fica em pé, à esquerda dos outros
    desde = len(f.objetos)
    solta = False
    if not das_calhas and mt.tem_onda(d):
        antes = len(f.objetos)
        direita = mt.secao(f, d, x, y, apoio)
        if x > coluna and direita > PLANTA_MM[0] * f.mm:     # não cabe ao lado da disposição: vai para baixo dela
            del f.objetos[antes:]
            x, y = coluna, f.caixa()[1] - 14.0 * f.mm
            direita = mt.secao(f, d, x, y, apoio)
        x = direita
        solta = x + mt.LARGURA_DA_COSTURA * f.mm > PLANTA_MM[0] * f.mm                # não cabe ao lado: abre a fila dos cortes
        if not solta:
            x = mt.costura(f, d, x, y)
    if x > coluna:
        y = (f.caixa(f.objetos[desde:]) if coluna else f.caixa())[1] - 14.0 * f.mm
    x = coluna
    fundo = y
    if solta:
        antes = len(f.objetos)
        x = mt.costura(f, d, x, y)
        fundo = f.caixa(f.objetos[antes:])[1]
    if any(mcp.e_deste(o.edificio, d, c) for c in cortes):               # AS.2z7
        from estructo.aplicacoes import metalica_fixacoes_tipicas as tipicas
        do_painel = tipicas.do_apoio(o, d), tipicas.no_piso(o, [d])
    for c in cortes:
        titulo, q = f"CORTE {c.letra} - {c.titulo}", c.mapa((0.0, c.meia[1][1]))[1]
        antes = len(f.objetos)

        def desenhar(x, y, desce=0.0, c=c, titulo=titulo, q=q, antes=antes) -> tuple:
            """Com a origem do corte em x, o título em y e o corte `desce` mais para baixo (negativo, para cima: sem o vão da janela vazia). Devolve a caixa."""
            del f.objetos[antes:]
            f.em(x, y - desce - 14.0 * f.mm - q / 1000)
            fim = mcp.corte(f, o, d, c, tudo, *do_painel) if mcp.e_deste(o.edificio, d, c) else _um_corte(f, o, d, c, tudo, apoio)
            meio = len(f.objetos)
            f.sublinhado(titulo, (fim[0], y), f"1:{ESCALA_DOS_CORTES}")
            f.objetos[antes:] = f.objetos[meio:] + f.objetos[antes:meio]                 # o título antes das peças
            return fim[0], fim[1], max(fim[2], fim[0] + _largura(titulo, SUBTITULO_MM) * f.mm), fim[3]
        x0, y0, x1, y1 = desenhar(0.0, 0.0)                  # primeiro para medir, com as chamadas
        if x > coluna and x + x1 - x0 > PLANTA_MM[0] * f.mm:
            x, y = coluna, fundo - 14.0 * f.mm
        x0, y0, x1, y1 = desenhar(x - x0, y, y1 + 10.0 * f.mm)
        fundo = min(fundo, y0)
        x = x1 + 14.0 * f.mm
    f.em(0.0, 0.0)
    if not das_calhas and (notas := mt.notas(d)):
        ao_lado = x + NOTAS_MM * f.mm <= PLANTA_MM[0] * f.mm                          # na fila do último corte, quando sobra lugar
        escrever_notas(f, notas, *((x, y) if ao_lado else (0.0, f.caixa()[1] - 10.0 * f.mm)))
    return _documento(f, f"{nome} - {d.nome}", LIGACOES, ordem)


def _um_corte(f: _Folha, o, d: DaMacro, c: Corte, tudo, apoio: str) -> tuple:
    """O corte em volta da origem da folha. Devolve a caixa dele (m)."""
    desde, ls, oc = len(f.objetos), [], mv.Ocupado()
    B = np.column_stack([c.direita, c.cima, np.cross(c.direita, c.cima)])

    def no_corte(p) -> np.ndarray:
        return (np.asarray(p, float) - c.centro) @ B
    for meia in c.partes:
        planos = mv.janela(c.centro, c.direita, c.cima, meia, 0.0, ATRAS)
        dela = mv.na_caixa(tudo, *mv.caixa_da_janela(c.centro, c.direita, c.cima, meia, 0.0, ATRAS))
        borda = [v for m in meia for v in m]
        nela = [x for x in mv.linhas(f, dela, c.centro, c.direita, c.cima, planos) if not mt.na_janela(x, borda)]          # o contorno da janela não é peça
        nela += [vs.Linha(tuple(a), tuple(b), False, False, corpo) for corpo, a, b in mt.crista(d, c, nela, [meia], no_corte)]
        for a, b in mt.quebras(f, nela, meia, c.mapa):
            oc.reta(a, b)
        ls += [vs.Linha(tuple(c.mapa(x.a)), tuple(c.mapa(x.b)), x.oculta, x.cortada, x.corpo) for x in nela]
    mv.desenhar(f, ls)
    for x in ls:
        oc.reta(f.p(x.a), f.p(x.b))

    def visivel(q) -> bool:
        return any(x0 <= q[0] <= x1 and min(c.mapa((0, y0))[1], c.mapa((0, y1))[1]) <= q[1] <= max(c.mapa((0, y0))[1], c.mapa((0, y1))[1])
                   for (x0, x1), (y0, y1) in c.partes)
    for a, b, fora in c.medidas:
        v = np.linalg.norm(no_corte(a) - no_corte(b))
        a, b = c.mapa(no_corte(a)), c.mapa(no_corte(b))
        _cotar(f, oc, a, b, math.copysign(1.0, fora) * _para_cima(b - a), COTA_2 if abs(fora) == 1.0 else COTA_1, f"{v:.0f}")
    if c.titulo == COM_CALHA:                                # o fundo, o lado de fora e quanto a telha entra
        pontos, _z = _da_calha(d.p.faces[c.face])
        (x0, _a), (_b, fundo), (x1, _c), (x2, fora), _borda = pontos
        escora = _na_longarina(d.p.faces[c.face])
        com_escora = escora is not None and escora[1] < fundo - 20.0                 # AS.9q: a cota dela desce do fundo, e a largura vai para dentro da calha
        for a, b, lado in (((x0, fundo), (x1, fundo), (0.0, 1.0 if com_escora else -1.0)), ((x2, fundo), (x2, fora), (1.0, 0.0)), ((x0, 0.0), (0.0, 0.0), (0.0, -1.0))):
            _cotar(f, oc, np.array(a), np.array(b), np.array(lado), COTA_1, f"{math.dist(a, b):.0f}")
        if com_escora:
            alto = fundo - 1000 * d.p.faces[c.face].calha.barra[2]                   # de baixo do suporte ao eixo da longarina
            _cotar(f, oc, np.array((escora[0], alto)), np.array(escora), np.array((1.0, 0.0)), COTA_1, f"{alto - escora[1]:.0f}")
    if c.titulo == ENTRE_AGUAS:
        x0, fundo, x1, fora = _cotas_entre_aguas(f, oc, d.p.faces[c.face].rincao, d.p.produto.alto(d.p.variante))
    abas = []
    for x, _marca in d.arremates:
        trechos = [tuple(map(c.mapa, t)) for aba in x.abas if (t := _no_plano([no_corte(1000 * np.array(p)) for p in aba], c.meia)) is not None]
        if x.tipo in ar.DA_CALHA:
            continue
        if len(trechos) > 1:
            m = np.mean([p for t in trechos for p in t], axis=0)
            dobra = min((p for p in trechos[0]), key=lambda p: min(math.dist(p, q) for q in trechos[1]))
            for a, b in trechos[:2]:
                abas.append((a, b) if math.dist(b, dobra) < math.dist(a, dobra) else (b, a))
                n = _para_cima(b - a)
                _cotar(f, oc, a, b, n if n @ ((a + b) / 2 - m) >= 0 else -n, COTA_1, f"{1000 * x.aba:.0f}")
    fixacoes = mt.fixar(f, oc, d, c, ls, lambda p: c.mapa(no_corte(p)), visivel, abas, mt.caixa_alta(d), apoio, lambda face, s: _barras_em(o.edificio, face, s)) if mt.tem_onda(d) or fx.com_detalhe(d.p.produto, d.p.variante) else []
    for textos, p in fixacoes:
        _chamar(f, oc, textos, [p], c.meia)
    # uma chamada por peça que o plano corta ou que se vê bem
    alvos: dict[str, list] = {}
    for x in ls:
        texto = x.corpo.dados if x.corpo.tipo == pd.CHAPA and isinstance(x.corpo.dados, str) else _nome_da_barra(o, x.corpo)
        n = math.dist(x.a, x.b)
        if texto and not x.oculta and (x.cortada or n > 60.0):
            alvos.setdefault(texto, []).append((n, x.a, x.b))
    for texto, trechos in alvos.items():                     # do trecho mais comprido; não havendo lugar livre, de outro ponto da peça
        trechos.sort(key=lambda t: (-t[0], t[1], t[2]))
        alvos[texto] = [tuple(np.add(a, np.subtract(b, a) * u)) for u in (0.5, 0.25, 0.75) for n, a, b in trechos[:3] if n >= 0.5 * trechos[0][0]]
    if c.titulo == COM_CALHA and escora is not None:         # AS.9q: no pé dela, embaixo da cota, com o que a prende
        quem = ar.ESCORA if d.p.faces[c.face].calha.caminho_da_escora() else ar.SUPORTE
        texto = next((t for t in alvos if f"  {ar.NOMES[quem].upper()}" in t), None)
        if texto:
            del alvos[texto]
            _chamar(f, oc, [texto, "PARAFUSO EM FURO OBLONGO NA VERTICAL", "COM CALÇO ATÉ A LONGARINA"], [(escora[0] + 500 * d.p.faces[c.face].calha.barra[2], escora[1] - 25.0)], c.meia)
    da_calha = f"  {ar.NOMES[ar.CALHA].upper()}" if c.titulo in (COM_CALHA, ENTRE_AGUAS) else None
    for texto, pontos in sorted(alvos.items(), key=lambda i: (da_calha is not None and not i[0].endswith(da_calha), i[1][0])):
        preso = c.titulo == ENTRE_AGUAS and f"  {ar.NOMES[ar.SUPORTE].upper()}" in texto
        _chamar(f, oc, [texto, "01 PARAFUSO EM CADA TERÇA, O DE UM LADO", "EM FURO OBLONGO NA HORIZONTAL"] if preso else [texto], pontos, c.meia)
        if da_calha and texto.endswith(da_calha):            # dentro da calha só a chamada dela
            oc.caixa(*f.p((x0 + 1.0, fundo + 1.0)), *f.p((x1, fora)))
    return f.caixa(f.objetos[desde:])


def _barras_em(edificio, face, s: float) -> list[tuple[float, float]]:
    """De que t a que t vai cada barra de apoio que passa em s, na face."""
    saida = []
    for b in edificio.barras_metalicas:
        ts, perto = [], True
        for p in (b.inicio, b.fim):                          # do ponto da face em s, na água reta ou curva
            ts.append(float(np.subtract(p, face.no_espaco(0.0, s, 0.0)) @ np.array(face.t)))
            o = face.no_espaco(ts[-1], s, 0.0)
            u, w = face.no_espaco(ts[-1], s + 0.001, 0.0) - o, np.subtract(p, o)
            perto = perto and abs(w @ u) / np.linalg.norm(u) < 0.16 and np.linalg.norm(w) < 0.40
        if perto and abs(ts[1] - ts[0]) > 0.05:
            saida.append((min(ts), max(ts)))
    return saida


def _chamar(f: _Folha, oc: mv.Ocupado, textos, pontos, meia) -> None:
    """A chamada no lugar livre mais perto de um dos pontos (mm), de preferência para fora do corte."""
    opcoes = []
    for dist in DISTANCIAS:
        for p in pontos:
            lado, alto = 1.0 if p[0] >= sum(meia[0]) / 2 else -1.0, 1.0 if p[1] >= sum(meia[1]) / 2 else -1.0
            opcoes += [(mv.peso_da_chamada(f, oc, textos, f.p(p), (lado, v), (dist,)), dist, p, (lado, v)) for v in (alto, -alto)]
        if min(opcoes, key=lambda x: x[0])[0] < 1.0:
            break
    _v, dist, p, prefere = min(opcoes, key=lambda x: x[0])
    mv.chamada_livre(f, oc, textos, f.p(p), preferir=prefere, distancias=(dist,))


def _nome_da_barra(o, corpo) -> str:
    peca = corpo.dono
    return f"{o.cena.nome(peca.marca)}  {peca.perfil}" if getattr(peca, "perfil", "") and corpo.tipo == pd.PERFIL else ""


def _para_cima(d) -> np.ndarray:
    n = np.array([-d[1], d[0]]) / max(float(np.linalg.norm(d)), 1e-9)
    return n if n[1] > 1e-6 or abs(n[1]) <= 1e-6 and n[0] > 0 else -n


def _no_plano(q, meia) -> tuple | None:
    """O trecho do quadro no plano do corte, se cabe inteiro na janela."""
    ps = []
    for a, b in zip(q, [*q[1:], q[0]]):
        if (a[2] <= 0) != (b[2] <= 0):
            ps.append(a[:2] + (b[:2] - a[:2]) * a[2] / (a[2] - b[2]))
    if len(ps) != 2 or np.linalg.norm(ps[0] - ps[1]) < 5.0:
        return None
    (x0, x1), (y0, y1) = meia
    return tuple(ps) if all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in ps) else None


def _cotar(f: _Folha, oc: mv.Ocupado, a, b, lado, afastamento: float, texto: str | None = None) -> None:
    f.medida(tuple(a), tuple(b), tuple(lado), afastamento, texto)
    p, q = (np.array(f.p(x)) + np.array(lado) * afastamento * f.t for x in (a, b))
    alem = 1.5 * f.mm                                        # com os traços das pontas
    ao_longo, fora = (q - p) / np.linalg.norm(q - p) * alem, np.array(lado) / np.linalg.norm(lado) * alem
    oc.reta(p - ao_longo, q + ao_longo)
    oc.reta(f.p(a), p + fora)
    oc.reta(f.p(b), q + fora)
    m, r = (p + q) / 2, 3.0 * f.mm
    oc.caixa(*(m - r), *(m + r))


# --- lista de compra --------------------------------------------------------------------------------------------------------
def lista(edificio, em_colunas, ordem: int):
    """Todas as chapas, os arremates e os pinos do edifício, o total de cada produto e os avisos."""
    itens, _arremates, avisos = fc.lista(edificio)
    if not itens:
        return None
    f = _Folha(ESCALA_DA_LISTA)
    mm = f.mm
    f.sublinhado("LISTA DE TELHAS E PAINÉIS", (0.0, 12.0 * mm), "", TITULO_DETALHE_MM, sd.N_TITULO)
    chapas = [i for i in itens if i.corte not in (fc.ARREMATE, fc.CONECTOR)]
    outros = [i for i in itens if i.corte in (fc.ARREMATE, fc.CONECTOR)]

    def linha(i) -> list[str]:
        return [i.marca, str(i.quantidade), i.produto, _int(i.largura), _int(i.comprimento), _dec(i.area), _dec(i.massa, 1)]
    colunas = (("MARCA", 20), ("QUANT.", 14), ("PRODUTO", 52), ("LARGURA (mm)", 24), ("COMPRIMENTO (mm)", 32), ("ÁREA (m²)", 20), ("kg", 20))
    d1, _y = em_colunas(f, 0.0, 0.0, "CHAPAS", colunas, [linha(i) for i in chapas], f"TOTAL {sum(i.quantidade for i in chapas)} CHAPAS, {_dec(sum(i.massa for i in chapas), 1)} kg")
    x, y = d1 + 12.0 * mm, 0.0
    if outros:
        _d, y = em_colunas(f, x, 0.0, "ARREMATES E PINOS" if any(i.corte == fc.CONECTOR for i in outros) else "ARREMATES", colunas[:3] + (("DESENV. (mm)", 24),) + colunas[4:],
                           [linha(i)[:5] + ([_dec(i.area)] if i.area else ["-"]) + [_dec(i.massa, 1)] for i in outros], f"TOTAL {_dec(sum(i.massa for i in outros), 1)} kg")
        y -= 9.0 * mm
    por: dict[str, list[float]] = {}
    for i in chapas:
        v = por.setdefault(i.produto, [0, 0.0, 0.0])
        v[0], v[1], v[2] = v[0] + i.quantidade, v[1] + i.area, v[2] + i.massa
    _d, y = em_colunas(f, x, y, "RESUMO POR PRODUTO", (("PRODUTO", 60), ("CHAPAS", 16), ("ÁREA (m²)", 22), ("kg", 22)),
                       [[k, str(n), _dec(a, 1), _dec(m, 1)] for k, (n, a, m) in por.items()], "")
    escrever_notas(f, ["Áreas e pesos com os recobrimentos no comprimento, sem perdas de corte e sem o recobrimento lateral.",
                       "Fixadores, fitas, vedações e perfis de acabamento do fabricante não estão na lista.", *(f"VERIFICAR: {a}" for a in avisos)], x, y - 8.0 * mm)
    return _documento(f, LISTA, LIGACOES, ordem)
