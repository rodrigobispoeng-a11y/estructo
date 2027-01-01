"""Os conjuntos soldados e as chapas do modelo (`modelo.pecas_soldadas`) na fabricação: marca, peso, chapas e furos (MET.25). Sem Qt.

Recebe a montagem de `aco.fabricacao` com as peças pelos critérios e as já detalhadas, junta as que as soldas de fábrica unem e devolve cada
conjunto como uma peça já detalhada (`aco.pecas_exatas.Exata`), que as listas e as pranchas já sabem ler. Tudo em mm.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import gabarito_tubo as gt
from estructo.aco import pecas_exatas as px
from estructo.geometria import abertura_na_alma as aa
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import chapa_dobrada as cd
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.guardados import Guardados
from estructo.modelo import esticadores
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

PREFIXO_DA_CHAPA = "CH"          # a chapa do modelo
PREFIXO_DA_BARRA_CHATA = "BC"                               # AS.10: a barra chata da gaiola, que se compra em barra e se curva
PREFIXO_DA_MADEIRA = "MD"                                   # AS.11c: a prancha do degrau de madeira
PREFIXO_DA_GRADE = "GR"                                     # AS.5: o painel de grade de piso, que se compra pronto
MEIO_DO_ARREDONDAMENTO = 0.137   # mm: tira do limite do arredondamento as medidas terminadas em meio milímetro
MESMO_ENCONTRO = 50.0            # mm a mais que o par mais perto: os dois trechos da viga que passa pelo pilar
MEIA_ALMA = 25.0                 # mm, do eixo da peça

AVISO_DAS_SOLDAS = "soldas dos conjuntos: verifique a resistência em «Peças e conjuntos», aba «Soldas», antes de fabricar."


# --- faces das peças pelos critérios ------------------------------------------------------------------------------------
def faces_do_perfil(c) -> list[np.ndarray]:
    """As faces do perfil de um `fabricacao.Conjunto`, nos eixos dele, com os recortes das mesas: um prisma por trecho."""
    return corpo_do_perfil(c)[0]


def corpo_do_perfil(c) -> tuple[list[np.ndarray], list[tuple[int, np.ndarray]]]:
    """(faces, [(índice da face, contorno vazado nela)]): as pontas dos tubos e dos caixões são abertas."""
    faces, vazios = [], []
    for q in pf.contornos(pf.perfil(c.perfil)):
        novas, aneis = _faces_do_contorno(c, q.contorno, q.vazio)
        vazios += [(len(faces) + k, a) for k, a in aneis]
        faces += novas
    return faces, vazios


def faces_dos_componentes(c) -> list[tuple[str, list[np.ndarray], float]]:
    """[(perfil, faces, sinal de u do lado dele)] dos dois perfis soltos que formam o composto; vazio nos outros."""
    p = pf.perfil(c.perfil)
    return [(pf.componente(p).nome, _faces_do_contorno(c, q)[0], sum(u for u, _v in q)) for q in pf.pecas_do_composto(p)]


def _faces_do_contorno(c, contorno_m, vazio_m=()) -> tuple[list[np.ndarray], list[tuple[int, np.ndarray]]]:
    p = pf.perfil(c.perfil)
    secao, vazio = ([(u * 1000, v * 1000) for u, v in (bl.adensada(q, p.forma) if c.bocas and q else q)] for q in (contorno_m, vazio_m))
    if c.curva is not None:                                  # AS.4c
        return c.curva.faces(secao, vazio)
    inteira = [(u * 1000, v * 1000) for u, v in pf.contorno(p)]          # a ponta inclinada passa por ela, também no perfil solto do composto
    ss = sorted({c.s0, c.s1, *(x for r in c.recortes for x in r[:2] if c.s0 < x < c.s1)})
    faces, vazios = [], []
    for a, b in zip(ss, ss[1:]):
        baixo, alto = -p.h / 2, p.h / 2
        for r0, r1, v0, v1, _raio in c.recortes:
            if r0 <= a + 0.1 and r1 >= b - 0.1:
                baixo, alto = (max(baixo, v1), alto) if v0 <= -p.h / 2 + 0.1 else (baixo, min(alto, v0))
        novas, aneis = [], []
        for contorno, furos in _entre(secao, vazio, baixo, alto):
            k = len(novas)
            fundo, topo, *lados = vs.prisma(contorno, a, b).faces
            if p.forma not in bl.DE_TUBO:                    # MET.25s: a ponta na curva não é plana
                fundo, topo = (_em_faixas(f) if any(c.bocas) and c.bocas[q] and x == s else [f] for q, (f, x, s) in enumerate(((fundo, a, c.s0), (topo, b, c.s1))))
            else:
                fundo, topo = [fundo], [topo]
            retas = [np.array([(z, x, y) for x, y, z in f]) for f in (*fundo, *topo, *lados)]
            if c.aberturas and not furos:                    # MET.42d
                retas, dentro = _com_as_aberturas(c, retas)
                aneis += [(k + i, anel) for i, anel in dentro]
            novas += retas
            for furo in furos:
                fundo, topo, *lados = (np.array([(z, x, y) for x, y, z in f]) for f in vs.prisma(furo, a, b).faces)
                aneis += [(k, fundo), (k + 1, topo)]
                novas += lados
        vazios += [(len(faces) + k, no_lugar(c, inteira, r)) for k, r in aneis]
        faces += [no_lugar(c, inteira, f) for f in novas]
    for canto, us in () if vazio else cantos_do_recorte(c, secao):            # a alma que o arco deixa no canto de dentro
        contorno = [(canto[-1][0], canto[0][1]), *canto]
        faces += [no_lugar(c, inteira, np.array([(s, u, v) for s, v, u in f])) for f in vs.prisma(contorno, *us).faces]
    if c.aberturas and not vazio:
        us = paredes_da_alma(secao)
        for r in c.aberturas:                                # as paredes do vazio, com a face para dentro dele
            faces += [no_lugar(c, inteira, np.array([(s, u, v) for s, v, u in f[::-1]])) for f in vs.prisma(aa.contorno(*r), *us).faces[2:]]
    return faces, vazios


def paredes_da_alma(secao) -> tuple[float, float]:
    """Os u das duas faces da alma: os lados da seção que passam no meio da altura."""
    us = [u for (u, a), (_u, b) in zip(secao, (*secao[1:], secao[0])) if a * b < 0]
    return min(us), max(us)


def _com_as_aberturas(c, faces) -> tuple[list, list]:
    """(faces, [(índice, contorno vazado)]): as duas da alma sem o que as aberturas tiram delas."""
    from shapely.geometry import Polygon, box
    saida, vazios = [], []
    for f in faces:
        s0, u0, v0 = f.min(0)
        s1, u1, v1 = f.max(0)
        na_alma = u1 - u0 < 1e-6 and v0 < 0.0 < v1
        fora = [Polygon(aa.contorno(*r)) for r in c.aberturas if r[0] < s1 and r[1] > s0] if na_alma else []
        if not fora:
            saida.append(f)
            continue
        g = box(s0, v0, s1, v1)
        for q in fora:
            g = g.difference(q)
        no_plano = lambda anel, u=u0: np.array([(s, u, v) for s, v in list(anel.coords)[:-1]])  # noqa: E731
        for q in getattr(g, "geoms", [g]):
            vazios += [(len(saida), no_plano(anel)) for anel in q.interiors]
            saida.append(no_plano(q.exterior))
    return saida, vazios


def _em_faixas(face) -> list[np.ndarray]:
    """A ponta do perfil aberto, ainda plana, dividida nas larguras em que o contorno tem pontos: na curva do tubo, cada faixa fica plana."""
    from shapely.geometry import Polygon, box
    face = np.asarray(face, float)
    x, y, z = face[:, 0], face[:, 1], face[0][2]
    inteira, us = Polygon(face[:, :2]), bl.larguras(face[:, :2].tolist())
    direto, saida = float(x @ np.roll(y, -1) - y @ np.roll(x, -1)) > 0, []
    for a, b in zip(us, us[1:]):
        g = inteira.intersection(box(a, y.min() - 1.0, b, y.max() + 1.0))
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 1e-6:
                p = np.array(q.exterior.coords)[:-1]
                saida.append(np.column_stack([p if q.exterior.is_ccw == direto else p[::-1], np.full(len(p), z)]))
    return saida


def cantos_do_recorte(c, secao) -> list[tuple[list, tuple[float, float]]]:
    """[([(s, v)] do arco, (u, u) da alma)] de cada recorte com raio."""
    from estructo.geometria.canto_do_recorte import arco
    saida, h = [], max(v for _u, v in secao)
    for a, b, v0, v1, raio in c.recortes:
        if raio:
            em_cima = v1 >= h - 0.1
            nivel = v0 if em_cima else v1
            us = [u for contorno, _furos in _entre(secao, (), *((-h, nivel) if em_cima else (nivel, h))) for u, v in contorno if abs(v - nivel) < 0.01]
            dentro, para = (b, 1) if a <= c.s0 + 0.1 else (a, -1)
            saida.append((arco(dentro, nivel, para, 1 if em_cima else -1, raio), (min(us), max(us))))
    return saida


def no_lugar(c, secao, pontos):
    """Os pontos (s, u, v) da peça reta, no esquadro e com a maior altura, levados à altura de cada seção (AS.4b) e aos cortes das pontas (MET.28), planos ou em boca de lobo (MET.34b)."""
    if any(c.bocas):
        pontos = np.array(pontos, float)
        for k, s in enumerate((c.s0, c.s1)):
            na_ponta = np.abs(pontos[:, 0] - s) < 1e-6
            if c.bocas[k] and na_ponta.any():
                pontos[na_ponta, 0] = [c.s_na_ponta(k, u, v) for _s, u, v in pontos[na_ponta]]
    if not any(c.pontas):
        return c.afunilado(pontos)
    retos = np.array(pontos, float)
    p, eixos = np.array(c.afunilado(retos), float), c.eixos_dos_cortes(secao)
    for _ in range(6 if c.variacao else 1):                  # o corte inclinado muda a abscissa, e com ela a altura
        s = [no_corte(c, eixos, r[0], q[1], q[2]) for r, q in zip(retos, p)]
        p = np.array(c.afunilado(np.column_stack([s, retos[:, 1:]]), retos), float)
    return p


def no_corte(c, eixos, s: float, u: float, v: float) -> float:
    """O s do ponto, trazido para o plano do corte quando passa dele. `eixos`: onde o plano de cada ponta corta o eixo (MET.28)."""
    for n, eixo, limite in zip(c.pontas, eixos, (max, min)):
        if n:
            s = limite(s, eixo - (n[1] * u + n[2] * (v - (c.em(eixo)[1] if c.variacao else 0.0))) / n[0])
    return s


def _entre(secao, vazio, baixo: float, alto: float) -> list[tuple[list, list]]:
    """[(contorno, vazios)] da seção entre as duas alturas: a do perfil fechado sem uma das mesas é aberta, e sem as duas, duas chapas."""
    if baixo <= min(v for _u, v in secao) + 0.01 and alto >= max(v for _u, v in secao) - 0.01:
        return [(secao, [vazio] if vazio else [])]
    from shapely.geometry import Polygon, box
    q = Polygon(secao, [vazio] if vazio else []).intersection(box(-1e4, baixo, 1e4, alto))
    partes = [g for g in getattr(q, "geoms", [q]) if g.geom_type == "Polygon" and g.area > 1.0]
    if not vazio:
        partes = [max(partes, key=lambda g: g.area)]
    return [(list(g.exterior.coords)[:-1], [list(r.coords)[:-1] for r in g.interiors]) for g in partes]


def faces_da_parte(q) -> list[np.ndarray]:
    """As faces de uma chapa dos critérios (`fabricacao.Parte`), nos eixos da peça."""
    k, c = q.normal, q.chapa
    a, b = q.caixa[2 * k], q.caixa[2 * k + 1]
    (x0, x1), (y0, y1) = [q.caixa[2 * j:2 * j + 2] for j in range(3) if j != k]
    contorno = [(x0 + x, y0 + y) for x, y in c.contorno] if c.chanfros else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    ordem = [j for j in range(3) if j != k] + [k]
    faces = []
    for f in vs.prisma(contorno, a, b).faces:
        g = np.zeros_like(f)
        for col, j in enumerate(ordem):
            g[:, j] = f[:, col]
        faces.append(g)
    return faces


_EXATAS = Guardados(1 << 13)                      # MT.1


# --- a chapa do modelo --------------------------------------------------------------------------------------------------
def chapa_exata(edificio, c: ps.ChapaMetalica) -> px.ChapaExata:
    """A chapa como sai do corte, no retângulo menor. Aquele em que todos os cantos ficam em múltiplos de 5 mm passa na
    frente se tiver até o dobro da área: é nele que a chapa se cota (MET.22b11). Duas chapas iguais,
    viradas, giradas ou espelhadas pela outra face, dão a mesma. A recortada em volta do chumbador (D-3559)
    fica de esquadro com as bordas. A xadrez tem um lado só (AS.6): a espelhada é outra, e o
    contorno é o de quem olha a face de cima."""
    if c.aba:
        return _em_l(edificio, c)
    if c.calandrada:
        return _calandrada(c)
    c = pa.com_os_oblongos(edificio, c)
    avanco = {k: c.espessura / 2 * math.tan(math.radians(abs(g))) for k, g in c.biseis}                     # MET.25m: o contorno de fora das duas faces
    pontos = ps.deslocado([(1000 * x, 1000 * y) for x, y in c.contorno], avanco)
    em_bisel = [(*pontos[k], *pontos[(k + 1) % len(pontos)], g) for k, g in c.biseis]
    if ps._area(pontos) < 0:
        pontos.reverse()
    furos = [(1000 * x, 1000 * y, d) for x, y, d in pa.furos_da_chapa(edificio, c)]
    escareados = pa.escareados_da_chapa(edificio, c)
    forma = {k: x for k, x in vars(c).items() if k not in ("id", "nome", "origem", "u", "v")}               # iguais noutro lugar, a mesma
    return _EXATAS(repr((forma, furos, escareados)), lambda: _exata(c, pontos, furos, em_bisel, escareados))


def _exata(c: ps.ChapaMetalica, pontos: list, furos: list, em_bisel: list, escareados: list) -> px.ChapaExata:
    trabalho = _trabalho(c, len(pontos), ps._area(c.contorno) < 0, escareados)
    achadas = []
    for espelho in (1.0,) if c.xadrez else (1.0, -1.0):
        ps_, fs = [(espelho * x, y) for x, y in pontos], [(espelho * x, y, d) for x, y, d in furos]
        ps_ = ps_ if espelho > 0 else ps_[::-1]
        for p, q in zip(ps_, (*ps_[1:], ps_[0])):
            n = math.dist(p, q)
            if n < 1.0:
                continue
            cx, sx = (q[0] - p[0]) / n, (q[1] - p[1]) / n

            def girar(x, y, cx=cx, sx=sx):
                return cx * x + sx * y, cx * y - sx * x
            ks = [girar(*z) for z in ps_]
            x0, y0 = min(z[0] for z in ks), min(z[1] for z in ks)
            a, b = max(z[0] for z in ks) - x0, max(z[1] for z in ks) - y0
            contorno = [_dec(x - x0, y - y0) for x, y in ks]
            k = contorno.index(min(contorno))
            os_furos = tuple(sorted((*_dec(gx - x0, gy - y0), d) for x, y, d in fs for gx, gy in [girar(x, y)]))
            os_biseis = []
            for x1, y1, x2, y2, g in em_bisel:              # pela outra face, o bisel é o contrário
                pontas = [_dec(gx - x0, gy - y0) for gx, gy in (girar(espelho * x1, y1), girar(espelho * x2, y2))]
                os_biseis.append((*(v for q in sorted(pontas) for v in q), round(espelho * g, 1) + 0.0))
            feito = _trabalho_girado(trabalho, espelho, k, len(contorno), lambda x, y, f=girar: _dec(*(u - w for u, w in zip(f(x, y), (x0, y0)))),
                                     math.degrees(math.atan2(sx, cx))) if trabalho else ()
            # na trabalhada, de preferência a face para a qual ela dobra e em que o chanfro aparece
            de_tras = sum(d[4] < 0 for d in feito[0]) + sum(b[3] == ps.CHANFRO_ATRAS for b in feito[1]) + sum(e[4] == ps.CHANFRO_ATRAS for e in feito[3]) \
                if feito else 0
            chave = (round(a * b / 100.0), a < b - 0.05, de_tras, tuple(contorno[k:] + contorno[:k]), os_furos, tuple(sorted(os_biseis)), *feito)
            achadas.append((chave, a, b, espelho, girar))
    menor = min(x[0][0] for x in achadas)
    melhor = min(achadas, key=lambda x: (x[0][0] > 2.0 * menor or any(abs(w - 5 * round(w / 5)) > 0.11 for q in x[0][3] for w in q), -_de_esquadro(x[0], menor), x[0]))
    (_area, _deitada, _de_tras, contorno, os_furos, os_biseis, *resto), a, b, espelho, girar = melhor
    exata = px.ChapaExata("", round(a, 1), round(b, 1), float(c.espessura), c.aco, contorno, os_furos, biseis=os_biseis,
                           **({"prefixo": PREFIXO_DA_GRADE, "cheio": c.cheio, "grade": f"{c.grade}, portantes de {1000 * _ao_longo(c):.0f}"} if c.grade else
                              {"prefixo": PREFIXO_DA_BARRA_CHATA, "barra": c.barra} if c.barra else
                              {"prefixo": esticadores.prefixo(c.esticador), "cheio": c.cheio, "esticador": c.esticador} if c.esticador else
                               {"prefixo": PREFIXO_DA_MADEIRA, "cheio": c.cheio} if c.madeira else
                               {"prefixo": PREFIXO_DA_CHAPA, "xadrez": c.xadrez, "cheio": c.cheio}))
    if not resto:
        return exata
    dobras, bordas, oblongos, escareados, aberturas = resto
    vazios = tuple(tuple((round(1000 * x, 2), round(1000 * y, 2)) for x, y in cd.oblongo(o[0] / 1000, o[1] / 1000, *o[2:])) for o in oblongos) + aberturas
    return replace(exata, dobras=dobras, linhas_de_dobra=dobras, bordas=bordas, oblongos=oblongos, escareados=escareados, aberturas=aberturas, vazios=vazios,
                   dobra=(secao := _secao_da_dobra(c, pontos, trabalho[0], espelho, girar)),
                   secoes=() if secao or not dobras else _secoes_das_dobras(c, pontos, trabalho[0], espelho, girar))


def _em_l(edificio, c: ps.ChapaMetalica) -> px.ChapaExata:
    """AS.9u4: a chapa dobrada em L sai aberta, vista por dentro da dobra, e a espelhada é outra peça. O comprimento aberto é o do meio da espessura, com a
    dobra em canto vivo."""
    k, t = c.lado, c.espessura
    pontos = [(1000 * k * x, 1000 * y) for x, y in c.aberta]
    if ps._area(pontos) < 0:
        pontos.reverse()
    furos = [(1000 * k * x, 1000 * y, d) for x, y, d in pa.furos_da_chapa(edificio, c)]
    furos += [(k * (t - 1000 * x), 1000 * y, d) for x, y, d in pa.furos_da_chapa(edificio, c.outra_aba)]
    meio, ys = k * t / 2, [y for _x, y in pontos]            # a dobra fica no meio do canto
    linha = [(meio, min(ys)), (meio, max(ys))]
    melhor = None
    for giro in range(4):
        co, sn = ((1, 0), (0, 1), (-1, 0), (0, -1))[giro]

        def girar(x, y, co=co, sn=sn):
            return co * x - sn * y, sn * x + co * y
        q = [girar(*p) for p in pontos]
        x0, y0 = min(x for x, _y in q), min(y for _x, y in q)
        a, b = max(x for x, _y in q) - x0, max(y for _x, y in q) - y0
        contorno = [_dec(x - x0, y - y0) for x, y in q]
        i = contorno.index(min(contorno))
        os_furos = tuple(sorted((*_dec(gx - x0, gy - y0), d) for x, y, d in furos for gx, gy in [girar(x, y)]))
        a_dobra = tuple(sorted(_dec(gx - x0, gy - y0) for x, y in linha for gx, gy in [girar(x, y)]))
        chave = (round(a * b / 100.0), a < b - 0.05, tuple(contorno[i:] + contorno[:i]), os_furos, a_dobra)
        if melhor is None or chave < melhor[0]:
            melhor = chave, a, b
    (_area, _deitada, contorno, os_furos, (p, q)), a, b = melhor
    dobras = ((*p, *q, 90.0, 0.0),)
    lados = sorted((1000 * max(x for x, _y in c.contorno), 1000 * c.aba), reverse=True)
    secao = tuple(_dec(*p) for p in ((0.0, 0.0), (lados[0], 0.0), (lados[0], t), (t, t), (t, lados[1]), (0.0, lados[1])))
    return px.ChapaExata("", round(a, 1), round(b, 1), float(t), c.aco, contorno, os_furos, dobra=secao, prefixo=PREFIXO_DA_CHAPA, dobras=dobras, linhas_de_dobra=dobras)


def _abas(c: ps.ChapaMetalica) -> tuple:
    return (c, c.outra_aba) if c.aba else (c,)


def _de_esquadro(chave, menor: float) -> int:
    """mm de bordas na horizontal ou na vertical na chapa com recorte, por onde ele se mede, se o retângulo não passa do menor em mais de 10 %; 0 nas outras."""
    q = np.array(chave[3], float)
    d = np.roll(q, -1, 0) - q
    vira = d[:, 0] * np.roll(d[:, 1], -1) - d[:, 1] * np.roll(d[:, 0], -1)
    if chave[0] > 1.1 * menor or not vira.min() < -1.0 or not vira.max() > 1.0:
        return 0
    n = np.linalg.norm(d, axis=1)
    return round(float(n[np.abs(d).min(1) < 0.11].sum()))


def _trabalho(c: ps.ChapaMetalica, n: int, virado: bool, escareados=()) -> tuple:
    """AS.7: (dobras, chanfros, oblongos, escareados, aberturas) em mm, com os lados na ordem do contorno já no sentido anti-horário; vazio na chapa simples."""
    if not (c.dobras or c.bordas or c.oblongos or escareados or c.aberturas):
        return ()
    faixas = cd.aberta(c).faixas if c.dobras else []
    return ([(*(1000 * float(x) for p in f.corda for x in p), float(d[4]), float(d[5])) for f, d in zip(faixas, c.dobras)],
            [((n - 2 - int(k)) % n if virado else int(k), *r) for k, *r in c.bordas],
            [(1000 * x, 1000 * y, *r) for x, y, *r in c.oblongos], [(1000 * x, 1000 * y, *r) for x, y, _furo, *r in escareados],
            [[(1000 * x, 1000 * y) for x, y in a] for a in c.aberturas])


def _trabalho_girado(trabalho, espelho: float, k: int, n: int, levar, giro: float) -> tuple:
    """O mesmo na posição escolhida para a chapa. Vista pela outra face, a dobra muda de sentido e o chanfro, de lado. `k`: o vértice que passou
    a ser o primeiro."""
    dobras, bordas, oblongos, escareados, aberturas = trabalho
    virada = espelho < 0

    def no_novo_sentido(i: int) -> int:
        return (n - 2 - i) % n if virada else i
    outra = {ps.CHANFRO_NA_FRENTE: ps.CHANFRO_ATRAS, ps.CHANFRO_ATRAS: ps.CHANFRO_NA_FRENTE}

    def anel(pontos) -> tuple:                               # anti-horário, do menor vértice em diante
        q = [levar(espelho * x, y) for x, y in pontos]
        q = q if ps._area(q) > 0 else q[::-1]
        i = q.index(min(q))
        return tuple(q[i:] + q[:i])
    return (tuple(sorted((*(x for p in sorted((levar(espelho * x1, y1), levar(espelho * x2, y2))) for x in p), espelho * g, r) for x1, y1, x2, y2, g, r in dobras)),
            tuple(sorted(((no_novo_sentido(i) - k) % n, g, nariz, outra.get(f, f) if virada else f) for i, g, nariz, f in bordas)),
            tuple(sorted((*levar(espelho * x, y), d, comp, round((espelho * g - giro) % 180.0, 1) % 180.0) for x, y, d, comp, g in oblongos)),
            tuple(sorted((*levar(espelho * x, y), boca, g, outra[f] if virada else f) for x, y, boca, g, f in escareados)),
            tuple(sorted(map(anel, aberturas))))


def _secao_da_dobra(c, pontos, dobras, espelho: float, girar) -> tuple:
    """mm, com a parte maior deitada, a face que se olha para cima e o canto da caixa na origem; vazia quando as dobras não são paralelas. Sai das
    medidas exatas, na posição escolhida para a chapa."""
    rumos = [np.array(d[2:4]) - np.array(d[:2]) for d in dobras]
    if not dobras or any(abs(u[0] * v[1] - u[1] * v[0]) > 1e-6 * np.linalg.norm(u) * np.linalg.norm(v) for u, v in zip(rumos, rumos[1:])):
        return ()

    def levar(x, y) -> tuple:
        return tuple(v / 1000 for v in girar(espelho * x, y))
    t, contorno = c.espessura / 1000, [levar(*p) for p in pontos]
    linhas = sorted(((*(sorted((levar(*d[:2]), levar(*d[2:4])), key=lambda p: _dec(*(1000 * v for v in p)))), espelho * d[4], d[5]) for d in dobras),
                    key=lambda d: _dec(*(1000 * v for v in (*d[0], *d[1]))))
    a = cd.ChapaAberta(contorno, [(*p, *q, *r) for p, q, *r in linhas], -t / 2, t / 2)
    maior = max(a.planas, key=lambda g: (round(1e6 * g.area), _dec(*(1000 * v for v in g.bounds)))).representative_point()
    # a região parada é a da direita das linhas
    linhas = [(*q, *p, *r) if f.distancia(np.array(maior.coords[0])) > 0 else (*p, *q, *r)
              for (p, q, *r), f in zip(linhas, a.faixas)]
    q = cd.ChapaAberta(contorno, linhas, -t / 2, t / 2).secao()
    if q is None:
        return ()
    x0, y0 = (min(p[j] for p in q) for j in (0, 1))
    return tuple(_dec(1000 * (x - x0), 1000 * (y - y0)) for x, y in q)


def _calandrada(c: ps.ChapaMetalica) -> px.ChapaExata:
    """AS.6e: a tira curvada sai do corte aberta, com o comprimento da linha do meio dela; a seção é o arco com a corda deitada."""
    q = 1000 * np.array(c.contorno, float)
    fora = q[:len(q) // 2]
    corda = fora[-1] - fora[0]
    ex = corda / np.linalg.norm(corda) if np.linalg.norm(corda) > 1.0 else np.array([1.0, 0.0])
    ey = np.array([-ex[1], ex[0]])
    if (fora.mean(0) - fora[0]) @ ey < 0:                            # a barriga para cima
        ey = -ey
    secao = q @ np.column_stack([ex, ey])
    secao = secao - secao.min(0)
    L, h = round(1000 * c.desenvolvida, 1), round(float(c.espessura), 1)
    a, b = max(L, h), min(L, h)
    return px.ChapaExata("", a, b, float(c.calandrada), c.aco, ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b)), prefixo=PREFIXO_DA_CHAPA,
                         dobra=tuple((round(float(p), 1) + 0.0, round(float(r), 1) + 0.0) for p, r in secao), calandrada=round(1000 * c.arco[0], 1))


def _secoes_das_dobras(c, pontos, dobras, espelho: float, girar) -> tuple:
    """AS.7b: as seções da chapa com dobras em mais de uma direção (`ChapaAberta.secoes`), em mm, na posição escolhida para ela."""
    contorno, t = [girar(espelho * x, y) for x, y in pontos], c.espessura / 1000
    x0, y0 = (min(p[j] for p in contorno) for j in (0, 1))

    def levar(x, y) -> tuple:
        a, b = girar(espelho * x, y)
        return (a - x0) / 1000, (b - y0) / 1000
    linhas = []
    for x1, y1, x2, y2, g, r in dobras:
        p, q = levar(x1, y1), levar(x2, y2)
        linhas.append((*(p if espelho > 0 else q), *(q if espelho > 0 else p), espelho * g, r))          # o lado que dobra é o esquerdo
    linhas.sort(key=lambda d: _dec(*(1000 * v for v in d[:4])))
    saida = []
    for (p, q), secao in cd.ChapaAberta([((x - x0) / 1000, (y - y0) / 1000) for x, y in contorno], linhas, -t / 2, t / 2).secoes():
        if p > q:                                            # a seção se lê da esquerda para a direita, ou de baixo para cima
            p, q, secao = q, p, [(-x, y) for x, y in secao]
        xs, ys = min(x for x, _y in secao), min(y for _x, y in secao)
        saida.append((_dec(*(1000 * v for v in (*p, *q))), tuple(_dec(1000 * (x - xs), 1000 * (y - ys)) for x, y in secao)))
    return tuple(saida)


def _ao_longo(c: ps.ChapaMetalica) -> float:
    xs = [x for x, _y in c.contorno]
    return max(xs) - min(xs)


def _dec(*v) -> tuple:
    return tuple(round(x + 0.001, 1) + 0.0 for x in v)               # a medida terminada em 0,05 arredonda igual na chapa girada


# --- as partes, no edifício ---------------------------------------------------------------------------------------------
@dataclass
class _Parte:
    """Um corpo do conjunto, nos eixos do edifício."""
    tipo: str
    nome: str
    aco: str
    faces: list
    furos: list = field(default_factory=list)        # [(ponto, direção, ø)]
    chapa: object = None                             # a `ChapaExata`, ou a `fabricacao.Chapa` dos critérios
    espessura: float = 0.0
    dono: str = ""                                   # id da peça do modelo
    vazios: list = field(default_factory=list)       # [(índice da face, contorno)], da peça lida
    rasgos: list = field(default_factory=list)       # [(A, B, normal da chapa, largura)] do tubo
    marca: str = ""                                  # da cantoneira de ligação soldada no conjunto (MET.28d)
    solta: object = None                             # o `fabricacao.Conjunto` dela: a forma é a mesma na solta e na soldada
    na_curva: list = field(default_factory=list)     # MET.25s: os `Conjunto.recortes_na_curva`
    tubo: object = None                              # MET.34d: o `fabricacao.Conjunto` do tubo com ponta fora do esquadro
    curva: object = None                             # AS.4c: (`peca_curva.CurvaDaPeca`, a origem e os eixos dela no edifício)
    recortes: tuple = ()                             # os do `fabricacao.Conjunto` de onde o perfil veio, nos eixos dele


def _da_chapa(edificio, c: ps.ChapaMetalica) -> _Parte:
    c = pa.com_os_oblongos(edificio, c)
    exata, n = chapa_exata(edificio, c), np.array(c.normal, float)
    meio = sum(c.faixa) / 2
    furos = [(1000 * np.array(c.ponto(x, y, meio)), np.array(c.normal_em(x, y)) if c.dobras else n, d) for x, y, d in pa.furos_da_chapa(edificio, c)]
    if c.aba:
        q = c.outra_aba
        furos += [(1000 * np.array(q.ponto(x, y, sum(q.faixa) / 2)), np.array(q.normal, float), d) for x, y, d in pa.furos_da_chapa(edificio, q)]
    elif exata.dobras or exata.bordas or exata.vazios or exata.escareados:                   # AS.7
        # o furo da boca em cone fica aberto no corpo: de lado se vê o cone
        faces = cd.corpo(c, [*pa.contornos_dos_oblongos(c), *pa.aneis_dos_escareados(c, pa.escareados_da_chapa(edificio, c), 32)]).faces
        return _Parte(pd.CHAPA, c.descricao, c.aco, [1000 * f for f, _v in faces], furos, exata, c.parede, c.id,
                      [(k, 1000 * v) for k, (_f, vazios) in enumerate(faces) for v in vazios])
    return _Parte(pd.CHAPA, c.descricao, c.aco, [1000 * f for f in pa.da_chapa(c).faces], furos, exata, c.parede, c.id)


def detalhada(p: _Parte, marca: str) -> pd.ParteDetalhada:
    """A chapa do modelo como a de um detalhe lido."""
    return pd.ParteDetalhada(pd.CHAPA, p.nome, marca, p.aco, [[tuple(v) for v in f.tolist()] for f in p.faces],
                             [(*a.tolist(), *d.tolist(), n) for a, d, n in p.furos], [], p.espessura,
                             vazios=[(k, [tuple(x) for x in v.tolist()]) for k, v in p.vazios])


def _do_conjunto(c) -> list[_Parte]:
    """O perfil e as chapas de uma peça pelos critérios."""
    from estructo.aco.fabricacao import CANTONEIRA
    o, es, eu, ev = c.origem
    R, T = np.column_stack([es, eu, ev]).astype(float), np.array(o, float)

    def furo(f):
        return R @ np.array([f.s, f.u, f.v]) + T, R @ np.array(c.direcao_do_furo(f)), f.d
    faces, vazios = corpo_do_perfil(c)
    saida = [_Parte(pd.PERFIL, c.perfil, c.aco, [f @ R.T + T for f in faces], [furo(f) for f in c.furos], dono=c.elemento_id,
                    vazios=[(k, a @ R.T + T) for k, a in vazios],
                    rasgos=[(R @ np.array(a) + T, R @ np.array(b) + T, R @ np.array(n), w) for a, b, n, w in c.rasgos],
                    solta=c if c.funcao == CANTONEIRA else None, tubo=c if gt.do_conjunto(c) else None,
                    na_curva=[(R @ np.array(q) + T, R @ np.array(d), *n) for q, d, *n in c.recortes_na_curva()],
                    curva=None if c.curva is None else (c.curva, T, R), recortes=c.recortes)]
    for q in c.partes:
        chapa = q.chapa
        saida.append(_Parte(pd.CHAPA, "", q.aco, [f @ R.T + T for f in faces_da_parte(q)], [furo(f) for f in q.furos], chapa.forma, chapa.t, c.elemento_id))
    return saida


def so_o_perfil(c) -> _Parte:
    """O perfil do `fabricacao.Conjunto`, sem as chapas."""
    return _do_conjunto(replace(c, partes=()))[0]


def perfil_sozinho(x, parte: _Parte) -> Soldado:
    """AS.2w: o perfil principal `parte` da peça `x`. A `chave` é a menor das oito posições em que uma barra se vira sem mudar de mão: a do pilar, a da viga e a da
    cantoneira com uma aba no lugar da outra dão a mesma."""
    o, R = _quadro(x)
    girado = np.column_stack([R[:, 0], R[:, 2], -R[:, 1]])
    return min((Soldado("", x.elemento_id, x.nome, "", [parte], o, q) for q in (R, girado)), key=lambda s: s.chave)


def _da_exata(x: px.Exata) -> list[_Parte]:
    o, es, eu, ev = x.origem
    R, T = np.column_stack([es, eu, ev]).astype(float), np.array(o, float)
    chapas = {id(p): c for p, c in x.geometria.chapas}
    return [_Parte(p.tipo, p.nome, p.aco, [np.asarray(f, float) @ R.T + T for f in p.faces],
                   [(R @ np.array(f[:3]) + T, R @ np.array(f[3:6]), *f[6:]) for f in p.furos], chapas.get(id(p)), p.espessura, x.elemento_id,
                   [(k, np.asarray(v, float) @ R.T + T) for k, v in p.vazios],
                   [(R @ np.array(a) + T, R @ np.array(b) + T, R @ np.array(n), w) for a, b, n, w in p.rasgos])
            for p in x.geometria.peca.partes if p.faces]


@dataclass(frozen=True)
class SoldaNoDetalhe:
    """A solda de uma das peças do conjunto, para a nota do desenho."""
    peca: object                                     # a forma da chapa ou o nome do perfil
    perna: float = 0.0                               # mm, só do filete
    tipo: str = ps.FILETE
    lados: str = ps.CONTORNO
    eletrodo: str = ps.ELETRODOS[0]
    trecho: float = 0.0                              # mm, do filete intermitente (AS.6b)
    passo: float = 0.0


# --- a montagem ---------------------------------------------------------------------------------------------------------
@dataclass
class Soldado:
    """Um conjunto do modelo na fabricação."""
    elemento: str                                    # pilar, viga, barra ou chapa: o da peça principal
    elemento_id: str
    nome: str
    funcao: str
    partes: list                                     # [_Parte]; a principal na frente
    origem: np.ndarray                               # no começo da principal
    R: np.ndarray
    ids: tuple[str, ...] = ()                        # todas as peças do modelo que ele leva
    composta: bool = False
    eixo_a_eixo: bool = False
    soldas: tuple[SoldaNoDetalhe, ...] = ()
    onde: str = ""                                   # AS.2: o da peça principal
    rosca: str = ""                                  # MET.39b: a da ponta que entra no esticador; a esquerda e a direita não se trocam

    def __post_init__(self) -> None:
        """Escolhe, das posições em que a peça se vira sem mudar de mão, a que dá a menor chave: peças iguais ficam nos mesmos eixos."""
        giros = {pd.PILAR: ((1, 1, 1), (1, -1, -1)), pd.VIGA: ((1, 1, 1), (-1, -1, 1))}.get(
            pd.VIGA if self.funcao == "Viga de cobertura" else self.elemento,          # com os suportes das terças para cima (MET.9m)
            ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)))
        # AS.4f: o perfil curvo se desenha com a curva para cima
        self.chave, self.origem, self.R = min((self._em(g) for g in giros), key=lambda x: (self._para_baixo(x[2]), x[0]))

    def _para_baixo(self, R) -> bool:
        if self.partes[0].curva is None:
            return False
        c, _T, eixos = self.partes[0].curva
        n = np.asarray(eixos) @ np.array([0.0, *c.n]) @ R
        return bool(n[1 + int(np.argmax(np.abs(n[1:])))] < 0)

    def _em(self, giro) -> tuple:
        R = self.R * np.array(giro, float)
        # a origem na ponta em que a principal começa, para o giro não deslocar as cotas
        s = np.concatenate([(f - self.origem) @ R[:, 0] for f in self.partes[0].faces])
        o = self.origem + float(s.min()) * R[:, 0]

        def r(p) -> tuple:
            return tuple(np.round((p - o) @ R + MEIO_DO_ARREDONDAMENTO).astype(int).tolist())

        def furo(p, d, n) -> tuple:
            """No sentido do furo conta só a parede (de um lado, no meio ou do outro): a mesma alma se fura por qualquer das faces."""
            q, k = np.array(r(p)), int(np.argmax(np.abs(d @ R)))
            q[k] = 0 if abs(q[k]) <= MEIA_ALMA else math.copysign(1, q[k])
            return *q.tolist(), k, float(n), *(n.medidas[1:] if isinstance(n, ps.FuroAlongado) else ())
        chave = []
        for x in self.partes:
            pontos = np.concatenate(x.faces) if len(x.faces) else np.empty((0, 3))
            vertices = tuple(sorted(set(map(tuple, np.round((pontos - o) @ R + MEIO_DO_ARREDONDAMENTO).astype(int).tolist()))))
            furos = tuple(sorted(furo(*y[:3]) for y in x.furos))
            rasgos = tuple(sorted((*sorted((r(a), r(b))), w) for a, b, _n, w in x.rasgos))
            chave.append((x.tipo, x.nome if x.tipo == pd.PERFIL else "", x.aco, vertices, furos, *((rasgos,) if rasgos else ())))
        soldas = tuple(sorted((repr(s.peca) + getattr(s.peca, "a_mais", ""), s.perna, s.tipo, s.lados, s.eletrodo, *((s.trecho, s.passo) if s.passo else ())) for s in self.soldas))      # solda diferente, marca diferente
        return (self.elemento, self.funcao, chave[0], tuple(sorted(chave[1:])), soldas, *((self.rosca,) if self.rosca else ())), o, R

    def lugar(self) -> pd.LugarDaPeca:
        return pd.LugarDaPeca(tuple(self.origem.tolist()), tuple(self.R[:, 0].tolist()), tuple(self.R[:, 1].tolist()), self.elemento_id)

    def geometria(self) -> px.Geometria:
        """Nos eixos da peça. As chapas são as que a fabricação já conta, sem as medir de novo pelas faces."""
        partes, chapas = [], []
        for x in self.partes:
            q = pd.ParteDetalhada(x.tipo, x.nome, x.marca, x.aco, [[tuple(p) for p in ((f - self.origem) @ self.R).tolist()] for f in x.faces],
                                  [(*((p - self.origem) @ self.R).tolist(), *(d @ self.R).tolist(), *n) for p, d, *n in x.furos], [], x.espessura,
                                  vazios=[(k, [tuple(p) for p in ((v - self.origem) @ self.R).tolist()]) for k, v in x.vazios],
                                  rasgos=[(*(tuple(((p - self.origem) @ self.R).tolist()) for p in (a, b)), tuple((n @ self.R).tolist()), w)
                                          for a, b, n, w in x.rasgos])
            partes.append(q)
            if x.chapa is not None:
                chapas.append((q, x.chapa))
        g = px.Geometria(pd.PecaDetalhada("", self.elemento, partes, []), medir=False)
        g.chapas = chapas
        perfis = [(q, x) for q, x in zip(partes, self.partes) if q.tipo == pd.PERFIL]
        g.perfis = [(q, px.perfil(q) if x.curva is None else replace(px.perfil(q), comprimento=x.curva[0].desenvolvimento)) for q, x in perfis]
        if self.partes[0].curva is not None:
            curva, T, R = self.partes[0].curva
            g.curva = curva.noutros_eixos(T, R, self.origem, self.R)
        for q, x in zip(partes, self.partes):
            g.na_curva += [(tuple(((p - self.origem) @ self.R).tolist()), tuple((d @ self.R).tolist()), *n) for p, d, *n in x.na_curva]
            if x.curva is not None:
                curva, T, R = x.curva
                g.curvas[id(q)] = (curva, R.T @ self.R, R.T @ (self.origem - T))
            if x.tubo is not None:
                g.gabaritos[id(q)] = gt.do_conjunto(x.tubo, self.R)
        return g


class Montagem:
    """O que as chapas, os parafusos e as soldas do modelo mudam na fabricação."""

    def __init__(self, montador) -> None:
        self.m, self.e = montador, montador.e
        self.ativa = bool(self.e.chapas_metalicas or self.e.parafusos_metalicos or self.e.soldas_metalicas)
        self.conjuntos = ps.conjuntos(self.e) if self.ativa else []
        self.unidas = {frozenset((s.principal, i)) for s in self.e.soldas_metalicas if s.uniao != ps.OBRA for i in s.secundarias}
        self.todas = ps.pecas(self.e) if self.ativa else {}
        # MT.2f: principal → [(posição no modelo, solda)], só as de fábrica; percorrer todas a cada conjunto cresce com o quadrado do galpão
        self.de_fabrica: dict[str, list] = {}
        for k, s in enumerate(self.e.soldas_metalicas):
            if s.uniao != ps.OBRA:
                self.de_fabrica.setdefault(s.principal, []).append((k, s))
        self.cabecas = set(self.de_fabrica) - {i for xs in self.de_fabrica.values() for _k, s in xs for i in s.secundarias}
        self.soldados: list[Soldado] = []
        self.absorvidos: list = []                   # as peças pelos critérios que viraram parte de um conjunto
        self.soltas: Counter = Counter()             # ChapaExata → quantidade, das chapas sem solda de fábrica
        self.lugares_soltos: list[_Parte] = []
        self.parafusos: list[pd.ParafusoDetalhado] = []
        self.formas: dict = {}                       # id da chapa do modelo → a forma dela
        self.substituidos: set[int] = set()          # id() dos lugares de um detalhamento lido que passaram a um conjunto daqui

    def juntas(self, a: str, b: str) -> bool:
        """Uma solda de fábrica une as duas."""
        return frozenset((a, b)) in self.unidas

    # -- parafusos
    def furar(self) -> None:
        """Conta os parafusos e abre os furos-padrão nos perfis que eles atravessam; nas chapas, `chapa_exata` já os vê."""
        from estructo.aco import fabricacao as fb
        f, soltos, inclinados = self.m.f, [], []
        trechos = Counter(c.elemento_id for c in self.m.prontos)
        self.furos: dict[str, list] = {}             # peça → [(ponto, direção, ø)] em mm
        for g in self.e.parafusos_metalicos:
            por_comprimento: dict[tuple, list] = {}
            presas: dict[tuple, list] = {}               # AS.8b: (comprimento, classe, peças, lugar) → [quantos, [(peça, ponto)]]
            for p in pa.pegas(self.e, g):
                if not p.trechos:
                    soltos.append(g.nome)
                nome = pa.comprimento(g, p.espessura)
                cone = pa.cabeca_escareada(self.e, g, p)
                por_comprimento.setdefault((nome, tuple(round(x, 2) for x in cone or ())), []).append(tuple(1000 * float(x) for x in p.cabeca) + tuple(map(float, g.direcao)))
                classe = f"{g.classe}, {pa.ESCAREADA}" if cone else g.classe
                quais = presas.setdefault((nome, classe, p.ids, p.cabeca if any(trechos[i] > 1 for i in p.ids) else None), [0, []])      # o grupo pode passar de um vão a outro
                quais[0] += 1
                for i, a, b in p.trechos:
                    meio, largura = 1000 * (np.array(p.cabeca) + np.array(g.direcao) * (a + b) / 2), g.largura_do_furo
                    forma = g.oblongo_em(i)                                                   # AS.7c
                    self.furos.setdefault(i, []).append((meio, np.array(g.direcao, float), ps.FuroAlongado(largura, *forma) if forma else largura))
                    if quais[0] == 1:
                        quais[1].append((i, tuple(meio.tolist())))
            if g.so_furo:                                # AS.7d
                continue
            f.fixacoes += [fb.Fixacao((g.diametro, nome, classe), n, tuple(onde)) for (nome, classe, _ids, _lugar), (n, onde) in presas.items()]
            for (nome, cone), lugares in por_comprimento.items():
                classe = f"{g.classe}, {pa.ESCAREADA}" if cone else g.classe
                f.parafusos[(g.diametro, nome, classe)] += len(lugares)
                self.parafusos.append(pd.ParafusoDetalhado(g.diametro, nome, classe, lugares, escareado=cone))
        com_transpasse = {b.id for b in self.e.barras_metalicas if b.transpasses}
        for k, c in enumerate(self.m.prontos):
            meus = [x for x in self.furos.get(c.elemento_id, ()) if self._no_trecho(c, x[0])]
            if c.elemento_id in com_transpasse:                  # MET.9m: o parafuso fura os dois perfis, um furo em cada um
                meus = [x for x in meus if self._na_parede(c, x[0])]
            novos = [y for x in meus if (y := _furo_local(c, x)) is not None]
            inclinados += [c.nome] if len(novos) < len(meus) else []
            if novos:
                self.m.prontos[k] = replace(c, furos=(*c.furos, *novos))
        da_trelica = {b.id: t.nome for t in self.m.trelicas for _k, b in t.barras}
        na_trelica = [da_trelica[i] for i in self.furos if i in da_trelica]
        if na_trelica:
            f.avisos.append("parafusos ou furos em barras de treliça, sem o furo no desenho: " + ", ".join(dict.fromkeys(na_trelica)) + ".")
        chapas = [c for c in self.e.chapas_metalicas if not c.perfil]
        na_borda = [c.nome for c in chapas if any(pa.furos_na_borda(self.e, x) for x in _abas(c))]
        if na_borda:
            f.avisos.append("chapas com furo cortando a borda ou outro furo: " + ", ".join(na_borda) + ".")
        inclinados += [c.nome for c in chapas if len(self.furos.get(c.id, ())) > sum(len(pa.furos_dos_parafusos(self.e, x)) for x in _abas(c))]
        if soltos:
            f.avisos.append("parafusos ou furos que não atravessam peça nenhuma: " + ", ".join(dict.fromkeys(soltos)) + ".")
        if inclinados:
            f.avisos.append("peças com parafuso fora do esquadro, sem o furo no desenho: " + ", ".join(dict.fromkeys(inclinados)) + ".")

    @staticmethod
    def _no_trecho(c, ponto) -> bool:
        s = float((ponto - np.array(c.origem[0], float)) @ np.array(c.origem[1], float))
        return c.s0 - 1.0 <= s <= c.s1 + 1.0

    @staticmethod
    def _na_parede(c, ponto) -> bool:
        from shapely.geometry import Point, Polygon

        from estructo.modelo import perfis_metalicos as pf
        o, _es, eu, ev = (np.array(x, float) for x in c.origem)
        return Polygon([(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(c.perfil))]).distance(Point((ponto - o) @ eu, (ponto - o) @ ev)) < 0.1

    # -- os conjuntos
    def montar(self) -> None:
        chapas = {c.id: c for c in self.e.chapas_metalicas if not c.perfil}              # o pedaço de perfil já está entre as peças prontas
        partes = {i: _da_chapa(self.e, c) for i, c in chapas.items()}
        self.formas = {i: p.chapa for i, p in partes.items()}
        da_trelica = {b.id: t for t in self.m.trelicas for _k, b in t.barras}
        usadas: set[str] = set()
        for c in self.conjuntos:
            trelica = next((da_trelica[i] for i in c.ids if i in da_trelica), None)
            if trelica is not None:
                usadas |= self._na_trelica(trelica, c, partes, da_trelica)
            else:
                usadas |= self._montar(c, chapas, partes)
        for i, p in partes.items():
            if i not in usadas:
                self.soltas[p.chapa] += 1
                self.lugares_soltos.append(p)
        self._conferir()

    def _na_trelica(self, t, c: ps.ConjuntoSoldado, partes, da_trelica) -> set[str]:
        """As chapas de nó da tesoura e do pilar treliçado entram no peso e nas listas do conjunto dela."""
        minhas = [i for i in c.ids if i in partes]
        t.chapas += [partes[i] for i in minhas]
        fora = [i for i in c.ids if i not in partes and da_trelica.get(i) is not t]
        if fora:
            todas = self.todas
            self.m.f.avisos.append(f"{t.nome}: peças soldadas na treliça que saem com marca própria: " + ", ".join(todas[i][1].nome for i in fora) + ".")
        return set(minhas)

    def _candidatas(self, ident: str, chapas) -> list:
        """As peças de fabricação de um elemento: os trechos do pilar, as barras da viga entre apoios, a já detalhada."""
        prontas = [x for x in self.m.prontos if x.elemento_id == ident]
        if prontas or ident in chapas:
            return prontas or [chapas[ident]]
        return [x for g in self.m.grupos for x in g[3] if x.elemento_id == ident]

    def _montar(self, c: ps.ConjuntoSoldado, chapas, partes) -> set[str]:
        """Uma solda do modelo pode dar mais de um conjunto (a viga soldada nas duas pontas, com emenda no meio) ou juntar dois trechos da mesma
        viga (soldada no pilar em que ela passa): quem se junta são as peças de fabricação que chegam ao mesmo lugar."""
        nos = [(i, x) for i in c.ids for x in self._candidatas(i, chapas)]
        if not any(i == c.principal for i, _x in nos):           # sem detalhe de fabricação: o aviso dela já diz por quê
            return set()
        grupo = list(range(len(nos)))
        for a, b in self._encontros(nos, chapas):
            novo, velho = sorted((grupo[a], grupo[b]))
            grupo = [novo if g == velho else g for g in grupo]
        usadas: set[str] = set()
        for g in dict.fromkeys(grupo):
            todas = [n for k, n in enumerate(nos) if grupo[k] == g]
            if len(todas) < 2:
                continue
            # sem a principal do conjunto neste pedaço, manda a principal de uma das soldas dele, de preferência um perfil
            todas.sort(key=lambda n: (n[0] != c.principal, n[0] not in self.cabecas, n[0] in chapas))
            i, x = todas[0]
            corpos = [p for j, q in todas for p in self._partes(j, q, partes)]
            soldas = self._soldas(todas, partes)
            for _j, q in todas:
                self._tirar(q)
            usadas |= {j for j, _q in todas if j in chapas}
            o, R = _quadro(x)
            self.soldados.append(Soldado(getattr(x, "elemento", ps.CHAPA), i, x.nome, getattr(x, "funcao", ""), corpos, o, R,
                                         tuple(dict.fromkeys(j for j, _q in todas)), c.composta, getattr(x, "eixo_a_eixo", False), soldas,
                                         getattr(x, "onde", "") or i, self._rosca(i, corpos[0])))
        return usadas

    def _rosca(self, ident: str, parte: _Parte) -> str:
        esticada = self.m.tipicos.esticadas.get(ident) if self.m.tipicos is not None else None
        if esticada is None:
            return ""
        pontos = np.vstack(parte.faces)
        return esticadores.rosca((pontos.min(0) + pontos.max(0)) / 2, *esticada[:2])

    def _soldas_de(self, ids) -> list:
        """As de fábrica em que uma destas peças é a principal, na ordem do modelo."""
        return [s for _k, s in sorted((x for i in dict.fromkeys(ids) for x in self.de_fabrica.get(i, ())), key=lambda x: x[0])]

    def _encontros(self, nos, chapas) -> list[tuple[int, int]]:
        """Os pares de peças de fabricação que as soldas unem. A chapa e a cantoneira de ligação vão só na peça mais perto delas; o perfil, em
        cada trecho que chega ali."""
        saida, lugares = [], {}
        de_uma = {*chapas, *(c.id for c in self.e.chapas_metalicas if c.perfil)}
        for k, (j, _x) in enumerate(nos):
            lugares.setdefault(j, []).append(k)
        for s in self._soldas_de(lugares):
            for i in s.secundarias:
                a, b = lugares[s.principal], lugares.get(i, ())
                pares = sorted((_entre_eixos(_eixo(nos[p][1]), _eixo(nos[q][1])), p, q) for p in a for q in b)
                if not pares:
                    continue
                perto = pares[:1] if s.principal in de_uma or i in de_uma else [x for x in pares if x[0] <= pares[0][0] + MESMO_ENCONTRO]
                saida += [(p, q) for _d, p, q in perto]
        return saida

    def _soldas(self, todas, partes) -> tuple[SoldaNoDetalhe, ...]:
        """As do modelo entre as peças deste conjunto e as das chapas que os critérios já tinham posto nelas."""
        from estructo.aco import fabricacao as fb
        aqui = dict(todas)
        saida = [SoldaNoDetalhe(forma, perna) for x in aqui.values() if isinstance(x, fb.Conjunto) for forma, perna in fb.pernas_dos_criterios(x)]
        for s in self._soldas_de(aqui):
            for i in s.secundarias:
                if i in aqui:
                    perna = (s.perna or perna_minima(self.e, s.principal, [i], self.todas)) if s.tipo == ps.FILETE else 0.0
                    saida.append(SoldaNoDetalhe(partes[i].chapa if i in partes else aqui[i].perfil, perna, s.tipo, s.lados, s.eletrodo, s.trecho, s.passo))
        return tuple(saida)

    def _partes(self, ident: str, x, partes) -> list[_Parte]:
        if ident in partes:
            return [partes[ident]]
        if isinstance(x, px.Exata):
            saida = _da_exata(x)
            for p, d, n in self.furos.get(ident, ()):          # os parafusos do modelo de fabricação já têm os furos deles
                if not any(np.linalg.norm(np.cross(p - q, d)) < 2.0 for y in saida for q, _e, *_n in y.furos):
                    saida[0].furos.append((p, d, n))
            return saida
        return _do_conjunto(x)

    def _tirar(self, x) -> None:
        """Sai da lista das peças com marca própria."""
        if isinstance(x, px.Exata):
            self.substituidos.add(id(x.lugar))
            for g in self.m.grupos:
                g[3][:] = [y for y in g[3] if y.lugar is not x.lugar]
            self.m.grupos[:] = [g for g in self.m.grupos if g[3]]
        elif not isinstance(x, ps.ChapaMetalica):
            self.m.prontos[:] = [y for y in self.m.prontos if y is not x]
            self.absorvidos.append(x)

    def _conferir(self) -> None:
        for a, b in sem_contato(self.e):
            self.m.f.avisos.append(f"{a} e {b} estão soldadas, mas não se encostam; confira a posição.")
        tipicas = self.m.tipicos.ids if self.m.tipicos is not None else ()               # as das chapas de nó típicas já têm o aviso das ligações
        if any(s.uniao != ps.OBRA and s.id not in tipicas for s in self.e.soldas_metalicas):
            self.m.f.avisos.append(AVISO_DAS_SOLDAS)

    # -- as marcas
    def cantoneiras(self) -> list[_Parte]:
        """As de ligação soldadas nos conjuntos, que têm a marca da solta igual (MET.28d)."""
        return [p for x in self.soldados for p in x.partes if p.solta is not None]

    def marcar(self, marca) -> list[tuple[str, px.Geometria, list[Soldado], list[px.Exata]]]:
        """[(marca, geometria, conjuntos iguais, peças)]. `marca`: a de um conjunto (AS.2)."""
        grupos: dict[tuple, list[Soldado]] = {}
        for x in self.soldados:
            grupos.setdefault(x.chave, []).append(x)
        saida = []
        for xs in grupos.values():
            x = xs[0]
            g = x.geometria()
            g.peca.marca, g.peca.lugares = marca(x), [y.lugar() for y in xs]
            saida.append((g.peca.marca, g, xs, [px.Exata(g, lugar, y.nome, y.elemento, y.funcao or y.elemento, y.eixo_a_eixo, y.soldas, y.onde)
                                                for y, lugar in zip(xs, g.peca.lugares)]))
        return saida

    def detalhamento(self, conjuntos, marcas: dict) -> pd.DetalhamentoMetalico:
        """O mesmo, como peças já detalhadas, para a cena das vistas e o 3D das pranchas."""
        soltas: dict = {}
        for p in self.lugares_soltos:
            q = detalhada(p, marcas[p.chapa])
            soltas[p.dono] = pd.PecaDetalhada(q.marca, ps.CHAPA, [q], [pd.LugarDaPeca(elemento_id=p.dono)])
        return pd.DetalhamentoMetalico("Peças do modelo", "", [*(g.peca for _m, g, _s, _p in conjuntos), *soltas.values()], self.parafusos)


def _furo_local(c, furo):
    """O furo de um parafuso nos eixos da peça; None se ele não é paralelo a nenhum deles."""
    from estructo.aco.fabricacao import Furo
    ponto, d, n = furo
    o, *eixos = (np.array(x, float) for x in c.origem)
    cos = [abs(float(d @ e)) for e in eixos]
    k = int(np.argmax(cos))
    direto = cos[k] > pa.DIRETO
    if not direto and k == 2 and c.variacao:                 # na altura variável, o parafuso é perpendicular à mesa, que se inclina (AS.4h)
        direto = any(abs(float(d @ (a * eixos[0] + b * eixos[2]))) > pa.DIRETO for a, _u, b in c.normais_das_mesas())
    return Furo("suv"[k], *(float((ponto - o) @ e) for e in eixos), n) if direto else None


def _quadro(x) -> tuple[np.ndarray, np.ndarray]:
    if isinstance(x, ps.ChapaMetalica):
        return 1000 * np.array(x.ponto(0.0, 0.0, sum(x.faixa) / 2)), np.column_stack([x.u, x.v, x.normal]).astype(float)
    o, es, eu, ev = x.origem
    return np.array(o, float), np.column_stack([es, eu, ev]).astype(float)


def _eixo(x) -> tuple[np.ndarray, np.ndarray]:
    """As pontas da peça, em mm; da chapa, o centro da caixa duas vezes."""
    if isinstance(x, ps.ChapaMetalica):
        xs, ys = zip(*x.contorno)
        c = 1000 * np.array(x.ponto((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
        return c, c
    o, es = np.array(x.origem[0], float), np.array(x.origem[1], float)
    return o + x.s0 * es, o + x.s1 * es


def _entre_eixos(a, b) -> float:
    """A distância entre os dois segmentos, medida nas pontas e no meio de um contra o outro."""
    def ate(p, s) -> float:
        d = s[1] - s[0]
        t = min(1.0, max(0.0, float((p - s[0]) @ d) / max(float(d @ d), 1e-9)))
        return float(np.linalg.norm(p - s[0] - t * d))
    return min(*(ate(p, b) for p in (a[0], (a[0] + a[1]) / 2, a[1])), *(ate(p, a) for p in b))


# --- conferências que a tela também usa ---------------------------------------------------------------------------------
def sem_contato(edificio, soldas=None) -> list[tuple[str, str]]:
    """[(nome, nome)] das peças soldadas que não se encostam (D-3202)."""
    soldas = edificio.soldas_metalicas if soldas is None else soldas
    ids = {i for s in soldas for i in s.ids}
    if not ids:
        return []
    todas = ps.pecas(edificio)
    por: dict[str, list] = {}
    for x in pa.prismas(edificio, ids):
        por.setdefault(x.id, []).append(x)
    saida = []
    for s in soldas:
        for i in s.secundarias:
            if s.principal in por and i in por and not pa.encostam(por[s.principal], por[i]):
                saida.append((todas[s.principal][1].nome, todas[i][1].nome))
    return saida


def espessuras(tipo: str, obj) -> list[float]:
    """mm, das paredes em que se pode soldar."""
    if tipo == ps.CHAPA:
        return [obj.parede] if obj.perfil not in pf.catalogo() else [pf.perfil(obj.perfil).tw]
    return [t for n in ps.perfis_da_peca(tipo, obj) if n in pf.catalogo() for t in (pf.perfil(n).tw, pf.perfil(n).tf)]


def perna_minima(edificio, principal: str, secundarias, todas: dict | None = None) -> float:
    """mm, a da NBR 8800:2024, 6.2.6.2.1 (Tabela 10), pela menor espessura das peças unidas. No perfil, que tem alma e mesa, conta a parede
    mais grossa, o que nunca dá perna menor que a exigida."""
    from estructo.aco import ligacoes as lg
    todas = ps.pecas(edificio) if todas is None else todas
    ts = {i: espessuras(*todas[i]) for i in (principal, *secundarias) if i in todas}
    if not ts.get(principal):
        return lg.perna_minima(0.0)
    return max((lg.perna_minima(min(max(ts[principal]), max(ts[i]))) for i in secundarias if ts.get(i)), default=lg.perna_minima(0.0))
