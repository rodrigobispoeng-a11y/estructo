"""A prancha da laje de steel deck (AS.9j): a planta de cada área, com a paginação das chapas, os apoios, os pinos e as barras, e os cortes nos apoios e
nas bordas. A planta sai em m do edifício; os cortes, em mm, com o zero na face de cima da mesa. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import replace

import numpy as np
from shapely.geometry import LineString, Point, Polygon

from estructo.aco import armadura_laje_mista as al
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_viga_mista as vm
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    ESCALAS_DE_PLANTA,
    LIGACOES,
    MONTAGEM,
    N_CHAPA,
    N_FURO,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    PLANTA_MM,
    SUBTITULO_MM,
    _dec,
    _documento,
    _escala,
    _Folha,
    _largura,
    _mm,
    _tracejar,
)
from estructo.modelo import aberturas_piso as ap
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import fechamentos as fc
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import vigas_mistas as mistas

PLANTA, CORTES = "Laje de steel deck", "Cortes da laje de steel deck"
ESCALA_DOS_CORTES = 10
MEIO_CORTE = 500.0           # mm de laje mostrados de cada lado do apoio
DENTRO = 0.30                # m: um eixo a menos disto da área ainda é dela


def areas(edificio, gama: float = 25.0) -> list[al.DaArea]:
    """Uma por área diferente: as repetidas para cima ou para baixo, iguais, saem numa planta só."""
    saida: list[al.DaArea] = []
    for x in al.do_edificio(edificio, gama):
        igual = next((y for y in saida if y.macro.id == x.macro.id and _forma(edificio, x) == _forma(edificio, y)), None)
        if igual is None:
            saida.append(x)
        else:
            igual.vezes += 1
    return saida


def _forma(edificio, x: al.DaArea) -> tuple:
    return (tuple(np.round(x.face.regiao.exterior.coords, 3).ravel()), tuple((a.nome, a.peca(edificio)[0].perfil, round(a.s, 3), round(a.t0, 3), round(a.t1, 3)) for a in [*x.face.donos, *x.face.paralelas]),
            tuple(x.apoios), round(x.borda, 2), tuple((v.classe, *(round(k, 3) for k in (v.t0, v.t1, v.s0, v.s1))) for v in x.face.domos), tuple(bv.notas_do_piso(edificio, x.face)),
            tuple(a.peca(edificio)[0].perfil for a in (*x.face.travessas, *x.face.barrotes)))


def nome_da_planta(x: al.DaArea, todas) -> str:
    irmas = [y for y in todas if y.macro.id == x.macro.id]
    return f"{PLANTA} - {x.macro.nome}" + (f" ({irmas.index(x) + 1})" if len(irmas) > 1 else "")


# --- planta ---------------------------------------------------------------------------------------------------------
def planta(o, x: al.DaArea, nome: str, itens, tabela, ordem: int):
    """`itens`: a lista de chapas do edifício; `tabela`: a que desenha os quadros da lista de material."""
    face = x.face
    q, eixos, giro = _na_folha(face, o.eixos)
    lt, ls = face.regiao.bounds[2], float(face.s[-1])
    cantos = [q(t, s) for t in (0.0, lt) for s in (0.0, ls)]
    caixa = (min(p[0] for p in cantos), min(p[1] for p in cantos), max(p[0] for p in cantos), max(p[1] for p in cantos))
    f = _Folha(o.escala(nome, _escala(ESCALAS_DE_PLANTA, (1000 * (caixa[2] - caixa[0]), PLANTA_MM[0] - 160), (1000 * (caixa[3] - caixa[1]), PLANTA_MM[1]))))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    laje = caixa
    pontas = [_da_barra(q, a)(a.t0, a.s + d) for a in x.apoios for d in (-a.antes, a.depois)]
    if pontas:                                                               # as barras que entram na laje vizinha
        caixa = (*(min(caixa[k], *(p[k] for p in pontas)) for k in (0, 1)), *(max(caixa[2 + k], *(p[k] for p in pontas)) for k in (0, 1)))
    # as chapas, com a marca da lista
    p = fc.paginar(o.edificio, x.macro)
    chapas = [c for c in p.chapas if c.face == x.numero]
    marcas = fc.marcas(x.macro.nome, p)[0]
    for c in chapas:
        for anel in (c.contorno, *c.furos):
            f.prim(N_CHAPA, "Polilinha", [q(*p) for p in anel], fechada=True)
    # as vigas, encobertas pela laje
    pinos = {}
    for t in mistas.trechos(o.edificio)[0]:
        if t.macro_id == x.macro.id and t.face == x.numero:
            pinos[t.apoio.id] = pinos.get(t.apoio.id, 0) + t.quantos
    da_viga = {}
    paralelas = {id(a) for a in (*face.paralelas, *face.barrotes)}
    for a in [*face.donos, *face.paralelas, *face.travessas, *face.barrotes]:
        qa = _da_barra(q, a, id(a) in paralelas)
        perfil = a.peca(o.edificio)[0].perfil
        meia = pf.perfil(perfil).b / 2000 if perfil else 0.10
        for d in (-meia, meia):
            _tracejar(f, N_OCULTA, qa(a.t0, a.s + d), qa(a.t1, a.s + d), (2.5, 1.2))
            oc.reta(qa(a.t0, a.s + d), qa(a.t1, a.s + d))
        antes = da_viga.get((a.id, round(a.s, 3)))
        da_viga[a.id, round(a.s, 3)] = (a, meia, perfil, min(a.t0, antes[3]) if antes else a.t0, max(a.t1, antes[4]) if antes else a.t1)
    # cotas: os apoios de um lado, as larguras das chapas do outro, e o total
    em_x = abs(q(0.0, 1.0)[0] - q(0.0, 0.0)[0]) > 0.5                                              # as chapas correm em x
    fundo, topo = (caixa[1], caixa[3]) if em_x else (caixa[0], caixa[2])
    direcao_s = [q(0.0, s)[0 if em_x else 1] for s in sorted({0.0, *(round(a.s, 4) for a in face.donos), ls})]
    juntas = sorted({round(k, 4) for c in chapas for k in (min(p[0] for p in c.contorno), max(p[0] for p in c.contorno))})
    direcao_t = [q(t, 0.0)[1 if em_x else 0] for t in juntas]
    mv.corrente(f, direcao_s, topo + 9.0 * f.mm if em_x else fundo - 9.0 * f.mm, not em_x, oc=oc)
    mv.corrente(f, [direcao_s[0], direcao_s[-1]], topo + 16.0 * f.mm if em_x else fundo - 16.0 * f.mm, not em_x, oc=oc)
    lado = caixa[0] if em_x else caixa[3]
    fora = -1.0 if em_x else 1.0
    mv.corrente(f, direcao_t, lado + fora * 9.0 * f.mm, em_x, oc=oc)
    mv.corrente(f, [direcao_t[0], direcao_t[-1]], lado + fora * 16.0 * f.mm, em_x, oc=oc)
    _cotas_dos_vaos(f, oc, face, q, em_x, caixa, lt, ls)
    dos_vaos = _vaos(f, oc, face, q)
    _barras_dos_vaos(f, oc, x, q)

    def marcas_das_vigas() -> None:
        for a, meia, perfil, t0, t1 in da_viga.values():
            qa = _da_barra(q, a, id(a) in paralelas)
            n = pinos.get(a.id, 0)
            mp.marca_ao_longo(f, oc, f"{a.nome}  {perfil}" + (f"  {n} PINOS" if n else ""), qa(t0, a.s), qa(t1, a.s), meia, inteira=bool(face.domos))
    # os eixos que passam na área
    dela = [(n, p, d) for n, p, d in eixos if _toca(p, d, laje)]
    if dela:
        mv.eixos(f, dela, caixa, (24.0 * f.mm,) * 4, oc)
    # a marca da chapa no vão mais largo entre os apoios que ela atravessa, fora das vigas ao longo dela; a chapa fina ganha uma chamada, no fim
    finas = []
    for c in chapas:
        ts = [k[0] for k in c.contorno]
        if max(ts) - min(ts) <= 1.3 * sd.TEXTO_MM * f.mm:
            finas.append(c)
            continue
        marca = marcas[c]
        w, h = _largura(marca, sd.TEXTO_MM) * f.mm / 2 + 0.6 * f.mm, 1.5 * f.mm
        w, h = (w, h) if em_x else (h, w)
        ao_lado = (0.0, -1.5 * f.mm, 1.5 * f.mm, -3.0 * f.mm, 3.0 * f.mm) if face.domos else (0.0,)
        lugares = [q(min(ts) + k * (max(ts) - min(ts)), _s_da_marca(face, c) + d) for d in ao_lado for k in (0.5, 0.3, 0.7)]
        onde = min(lugares, key=lambda p: oc.peso((p[0] - w, p[1] - h, p[0] + w, p[1] + h)))
        f.texto(N_MARCA, marca, onde, angulo=0.0 if em_x else math.pi / 2)
        oc.caixa(onde[0] - w, onde[1] - h, onde[0] + w, onde[1] + h)
    if face.domos:                                           # com vãos, o que tem mais lugares possíveis é que desvia da marca da viga
        marcas_das_vigas()
        _textos_dos_vaos(f, oc, x, q)
        for texto, alvo in dos_vaos:
            mv.chamada_livre(f, oc, [texto], alvo, nivel=N_QUADRO)
    # as barras sobre os apoios: uma de cada grupo, com o trecho em que se repetem
    evitar = [0.04 * ls + 12.5 * f.mm, *(a.s for a in face.donos), *(s for v in face.domos for s in np.linspace(v.s0, v.s1, 9))] + [_s_da_marca(face, c) for c in chapas]
    _marcas_dos_cortes(f, oc, x, q, lt, ls, evitar)
    mesas = {(a.nome, round(a.s, 3)): meia for a, meia, *_r in da_viga.values()}
    barras = []
    for a in x.apoios:
        qa = _da_barra(q, a)
        texto = texto_da_barra(x, a)
        w, mesa = _largura(texto, sd.TEXTO_MM) * f.mm, mesas.get((a.nome, round(a.s, 3)), 0.1)
        # onde passa a linha do espaçamento e onde começa o texto, os dois dentro da laje
        if a.paralela:
            sinal = 1.0 if a.s < lt / 2 else -1.0
            em = a.s + sinal * min(6.0 * f.mm, 0.8 * min(a.antes, a.depois))
            comeca = em + 1.5 * f.mm if sinal > 0 else em - 1.5 * f.mm - w
        elif a.balanco and a.s > ls / 2:
            em, comeca = a.s + 0.6 * a.depois, a.s - mesa - 4.5 * f.mm - w
        else:
            fora = a.s - 0.6 * a.antes < 0
            em = a.s + 0.6 * a.depois if fora else a.s - 0.6 * a.antes
            comeca = em + f.mm if fora else a.s + mesa + 4.5 * f.mm
        b0, b1 = qa(a.t0, em), qa(a.t1, em)
        f.prim(N_QUADRO, "Linha", [b0, b1])
        oc.reta(b0, b1)
        mv.seta_cheia(f, N_QUADRO, b1, b0)
        mv.seta_cheia(f, N_QUADRO, b0, b1)
        outro = a.s - mesa - 4.5 * f.mm - w
        dois = face.domos and not a.paralela and not a.balanco and outro > 0 and comeca + w < ls                        # AS.9s: o texto foge do vão
        barras.append((a, qa, texto, w, (comeca, outro) if dois else (comeca,)))
    for k, (a, qa, texto, w, comecos) in enumerate(barras):
        # entre as posições possíveis, a do texto mais livre; nas que atravessam as chapas, logo depois de uma junta
        prefere = a.t0 + (a.t1 - a.t0) * (0.30 if k % 2 else 0.42)
        possiveis = np.linspace(0.05, 0.95, 37) * (a.t1 - a.t0) + a.t0 if a.paralela else [j + 2.5 * f.mm for j in juntas if a.t0 < j + 2.5 * f.mm < a.t1] or [prefere]
        if len(comecos) > 1:
            possiveis = [*possiveis, *(t for t in np.linspace(0.05, 0.95, 37) * (a.t1 - a.t0) + a.t0 if min(abs(t - j) for j in juntas) > 2.0 * f.mm)]

        def custo(onde) -> float:
            t, comeca = onde
            passa = oc.cruza(qa(t, a.s - a.antes), qa(t, a.s + a.depois)) if face.domos else 0
            return round(_ocupacao(f, oc, qa, w, t, comeca), 2) + passa + abs(t - prefere) / (a.t1 - a.t0) + 0.5 * comecos.index(comeca)
        meio, comeca = min(((t, c) for t in possiveis for c in comecos), key=custo)
        p0, p1 = qa(meio, a.s - a.antes), qa(meio, a.s + a.depois)
        f.prim(N_FURO, "Linha", [p0, p1])
        oc.reta(p0, p1)
        onde, angulo, fim = _ao_lado_da_barra(f, qa, w, meio, comeca)
        f.texto(N_MARCA, texto, onde, angulo=angulo)
        oc.caixa(*np.minimum(onde, fim) - 6.0 * f.mm, *np.maximum(onde, fim) + 6.0 * f.mm)
    if not face.domos:
        marcas_das_vigas()
    for c in finas:
        ts = [k[0] for k in c.contorno]
        mv.chamada_livre(f, oc, [marcas[c]], q((min(ts) + max(ts)) / 2, _s_da_marca(face, c)))
    # o sentido das nervuras
    c0, c1 = q(lt * 0.93, ls * 0.04), q(lt * 0.93, min(ls * 0.04 + 25.0 * f.mm, ls * 0.4))
    f.prim(N_QUADRO, "Linha", [c0, c1])
    mv.seta_cheia(f, N_QUADRO, c1, c0)
    mv.seta_cheia(f, N_QUADRO, c0, c1)
    bx0, by0, bx1, _by1 = f.caixa()
    vezes = f" ({x.vezes}×)" if x.vezes > 1 else ""
    mv.titulo(f, f"LAJE DE STEEL DECK - {nome.partition(' - ')[2]}{vezes}", (bx0, by0 - 6.0 * f.mm))
    _quadros(f, o.edificio, x, _da_planta(x, itens, chapas, marcas, sum(pinos.values())), giro, tabela, bx1 + 14.0 * f.mm, caixa[3] + 16.0 * f.mm)
    return _documento(f, nome, MONTAGEM, ordem)


def _da_planta(x: al.DaArea, itens, chapas, marcas: dict, pinos: int) -> list:
    """Os itens da lista de material com o que é desta planta: a macro pode ter outras áreas."""
    quantas = Counter(marcas[c] for c in chapas)
    saida = []
    for i in itens:
        n = (pinos if i.corte == fc.CONECTOR else quantas[i.marca]) * x.vezes
        if i.macro == x.macro.nome and n:
            saida.append(replace(i, quantidade=n, massa=i.massa * n / i.quantidade))
    return saida


def _na_folha(face, eixos):
    """(o ponto (t, s) da face na folha, os eixos nela, o giro em graus). A planta sai como no edifício; a área inclinada em relação a x e y sai girada,
    com as chapas na horizontal, para as cotas serem as medidas de verdade."""
    origem = face.no_espaco(0.0, 0.0, 0.0)[:2]
    us = face.no_espaco(0.0, 1.0, 0.0)[:2] - origem
    if min(abs(us)) < 1e-3:
        return lambda t, s: tuple(float(k) for k in face.no_espaco(t, s, 0.0)[:2]), eixos, 0.0
    if us[0] < 0:
        us = -us
    giro = np.array([us, [-us[1], us[0]]])
    na_folha = [(n, giro @ np.asarray(p, float)[:2], giro @ np.asarray(d, float)[:2]) for n, p, d in eixos]
    na_folha = [(n, p, d) for n, p, d in na_folha if min(abs(d)) < 1e-6]
    return (lambda t, s: tuple(float(k) for k in giro @ face.no_espaco(t, s, 0.0)[:2])), na_folha, math.degrees(math.atan2(us[1], us[0]))


def _toca(p, d, caixa) -> bool:
    n = 1e4
    from shapely.geometry import box
    return LineString([(p[0] - n * d[0], p[1] - n * d[1]), (p[0] + n * d[0], p[1] + n * d[1])]).distance(box(*caixa)) < DENTRO


def _da_barra(q, a, paralela: bool | None = None):
    """`q` com a posição ao longo da viga primeiro: nas paralelas às nervuras, ela corre em s."""
    return (lambda t, s: q(s, t)) if (a.paralela if paralela is None else paralela) else q


def _mais_livre(candidatos, evitar, basta: float) -> float:
    """O mais longe das posições de `evitar`, até `basta`; no empate, o maior."""
    return max(candidatos, key=lambda s: (round(min(min((abs(s - k) for k in evitar), default=basta), basta), 3), s))


def _s_da_marca(face, c) -> float:
    """A marca da chapa fica no vão mais largo entre os apoios que ela atravessa."""
    ts, ss = ([k[i] for k in c.contorno] for i in (0, 1))
    vaos = [v for v in face.domos if min(v.t1, max(ts)) - max(v.t0, min(ts)) > 0.01]                      # AS.9s: nem dentro do vão
    livres = sorted({min(ss), max(ss), *(s for s in (*(a.s for a in face.donos), *(s for v in vaos for s in (v.s0, v.s1))) if min(ss) < s < max(ss))})
    s0, s1 = max(zip(livres, livres[1:]), key=lambda k: (not any(v.s0 <= sum(k) / 2 <= v.s1 for v in vaos), round(k[1] - k[0], 3)))
    if vaos and s1 - s0 < 1.0:                               # ao lado do vão, longe da marca da travessa
        return s0 + (0.42 if any(abs(s1 - v.s0) < 1e-6 for v in vaos) else 0.58) * (s1 - s0)
    return s0 + 0.62 * (s1 - s0)


def _ocupacao(f: _Folha, oc: mv.Ocupado, q, w: float, t: float, s: float) -> float:
    """O que já há embaixo do texto de `w` metros."""
    centro, angulo, _p = _ao_lado_da_barra(f, q, w, t, s)
    d, r = np.array([math.cos(angulo), math.sin(angulo)]), 0.6 * sd.TEXTO_MM * f.mm
    return sum(oc.peso((*(m - r), *(m + r))) for k in np.linspace(-0.5, 0.5, 13) for m in [np.array(centro) + d * w * k])


def _ao_lado_da_barra(f: _Folha, q, w: float, t: float, s: float):
    """O centro do texto de `w` metros que começa em `s`, o ângulo e a ponta de cá."""
    a, d = np.array(q(t, s)), np.array(q(t, s + 1.0)) - np.array(q(t, s))
    angulo = math.atan2(d[1], d[0])
    if angulo > math.pi / 2 + 1e-6 or angulo <= -math.pi / 2 + 1e-6:
        angulo += math.pi if angulo < 0 else -math.pi
    acima = np.array([-math.sin(angulo), math.cos(angulo)]) * 1.8 * f.mm
    return tuple(a + d * w / 2 + acima), angulo, a


def _cotas_dos_vaos(f: _Folha, oc: mv.Ocupado, face, q, em_x: bool, caixa, lt: float, ls: float) -> None:
    """AS.9s: as bordas dos vãos, nos dois lados em que não há outra cota: ao longo das chapas e de través."""
    if not face.domos:
        return
    def sem_repetir(xs):
        saida = []
        for k in sorted(xs):
            if not saida or k - saida[-1] > 1e-3:
                saida.append(k)
        return saida
    eixo, outro = (0, 1) if em_x else (1, 0)
    ao_longo = sem_repetir(q(0.0, s)[eixo] for s in (0.0, ls, *(s for v in face.domos for s in (v.s0, v.s1))))
    de_traves = sem_repetir(q(t, 0.0)[outro] for t in (0.0, lt, *(t for v in face.domos for t in (v.t0, v.t1))))
    mv.corrente(f, ao_longo, caixa[1] - 9.0 * f.mm if em_x else caixa[2] + 13.0 * f.mm, not em_x, oc=oc)
    mv.corrente(f, de_traves, caixa[2] + 13.0 * f.mm if em_x else caixa[1] - 9.0 * f.mm, em_x, oc=oc)


def _vaos(f: _Folha, oc: mv.Ocupado, face, q) -> list[tuple]:
    """Desenha os vãos. Devolve [(nome e medidas, onde a chamada chega)] daqueles em que o texto não coube."""
    soltas = []
    for v in face.domos:
        pontas = [np.array(q(t, s)) for t, s in ((v.t0, v.s0), (v.t1, v.s1), (v.t0, v.s1), (v.t1, v.s0))]
        if texto := mv.vao_na_planta(f, oc, N_OCULTA, N_QUADRO, v.nome, pontas):
            soltas.append((texto, tuple((pontas[0] + pontas[1]) / 2)))
    return soltas


def _barras_dos_vaos(f: _Folha, oc: mv.Ocupado, x: al.DaArea, q) -> None:
    """AS.9s: a armadura em volta dos vãos médios."""
    for r in x.reforcos:
        for qa, todas in ((q, r.longas), (lambda s, t: q(t, s), r.curtas)):
            for k, a, b in todas:
                f.prim(N_FURO, "Linha", [qa(k, a), qa(k, b)])
                oc.reta(qa(k, a), qa(k, b))


def _textos_dos_vaos(f: _Folha, oc: mv.Ocupado, x: al.DaArea, q) -> None:
    """A posição ao longo de uma barra de cada lado do vão ou, sem lugar, numa chamada."""
    for r in x.reforcos:
        t0, t1, s0, s1 = r.vao
        for longa, todas, phi, dentro in ((True, r.longas, r.phi, (t0 + t1) / 2), (False, r.curtas, r.phi_traves, (s0 + s1) / 2)):
            qa = q if longa else (lambda s, t: q(t, s))
            for lado in (min, max):
                deste = [k for k in todas if (k[0] < dentro) == (lado is min)]
                if not deste:
                    continue
                k, a, b = lado(deste)
                texto = f"{len(deste)} {_do_vao(x, r, longa)} ø{_bitola(phi)} C={_mm((b - a) * 100)}"
                w, sinal = _largura(texto, sd.TEXTO_MM) * f.mm / 2, -1.0 if lado is min else 1.0
                p, d = np.array(qa(k, a)), np.array(qa(k, b)) - np.array(qa(k, a))
                para_fora = np.array(qa(k + sinal, a)) - p
                angulo = 0.0 if abs(d[0]) > abs(d[1]) else math.pi / 2
                d = d / np.linalg.norm(d)
                lugares = [p + d * u * (b - a) + para_fora * 1.8 * f.mm for u in np.linspace(0.5, 0.86, 13) for u in (u, 1 - u) if w < min(u, 1 - u) * (b - a)]

                def caixa(m, w=w, d=d):
                    meia = np.abs(d) * w + (1 - np.abs(d)) * 1.4 * f.mm
                    return (*(m - meia), *(m + meia))
                onde = min(lugares, key=lambda m: oc.peso(caixa(m)), default=None)
                if onde is None or oc.peso(caixa(onde)) >= 1.0:
                    pontos = [tuple(p + d * u * (b - a)) for u in ((0.1, 0.25, 0.75, 0.9) if longa else (0.08, 0.92))]
                    mv.chamada_livre(f, oc, [texto], min(pontos, key=lambda m, texto=texto: mv.peso_da_chamada(f, oc, [texto], m)))
                    continue
                f.texto(N_MARCA, texto, tuple(onde), angulo=angulo)
                oc.caixa(*caixa(onde))


def _do_vao(x: al.DaArea, r, longa: bool) -> str:
    """A posição da barra de um vão, depois das que ficam sobre as vigas."""
    return next(n for n, chave in _posicoes_dos_vaos(x) if chave == _barra_do_vao(r, longa))


def _barra_do_vao(r, longa: bool) -> tuple:
    phi, todas = (r.phi, r.longas) if longa else (r.phi_traves, r.curtas)
    return longa, phi, round(todas[0][2] - todas[0][1], 3)


def _posicoes_dos_vaos(x: al.DaArea) -> list[tuple]:
    ja = len(dict.fromkeys(_barra(a) for a in x.apoios))
    return [(f"N{ja + k}", chave) for k, chave in enumerate(dict.fromkeys(_barra_do_vao(r, longa) for r in x.reforcos for longa in (True, False) if longa or r.curtas), 1)]


def texto_da_barra(x: al.DaArea, a: al.NoApoio) -> str:
    return f"{posicao(x, a)} ø{_bitola(a.phi)} c/{_dec(a.passo * 100, 1).removesuffix(',0')} C={_mm(a.comprimento * 100)}"


def posicao(x: al.DaArea, a: al.NoApoio) -> str:
    return f"N{list(dict.fromkeys(_barra(b) for b in x.apoios)).index(_barra(a)) + 1}"


def _barra(a: al.NoApoio) -> tuple:
    return a.phi, a.passo, round(a.comprimento, 3)


def _bitola(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


def _apoio_de_dentro(x: al.DaArea):
    dentro = [a for a in x.face.donos if 0.35 < a.s < float(x.face.s[-1]) - 0.35]
    return dentro[len(dentro) // 2] if dentro else None


def _livre(x: al.DaArea, t: float, s: float) -> bool:
    return x.livres is not None and x.livres.distance(Point(*x.face.no_espaco(t, s, 0.0)[:2])) < 0.03


def ponta_livre(x: al.DaArea) -> str | None:
    """A ponta das chapas sem laje vizinha, "fim" ou "inicio"."""
    lt, ls = x.face.regiao.bounds[2], float(x.face.s[-1])
    livres = [n for n, s in (("fim", ls), ("inicio", 0.0)) if _livre(x, 0.16 * lt, s)]
    return max(livres, key=lambda n: round(_balanco(x, n), 3)) if livres else None


def _balanco(x: al.DaArea, ponta: str) -> float:
    """m além do último apoio."""
    s = [a.s for a in x.face.donos] or [0.0]
    return float(x.face.s[-1]) - max(s) if ponta == "fim" else min(s)


def lado_livre(x: al.DaArea) -> str | None:
    """A borda ao longo das chapas sem laje vizinha."""
    lt, ls = x.face.regiao.bounds[2], float(x.face.s[-1])
    return "fim" if _livre(x, lt, 0.9 * ls) else "inicio" if _livre(x, 0.0, 0.9 * ls) else None


def _viga_da_borda(o, x: al.DaArea):
    """(a viga paralela às chapas junto da borda livre, a distância do eixo dela à borda em mm, + para dentro da laje)."""
    lado, donos = lado_livre(x), x.face.donos
    pavimento = next((p for p in o.edificio.pavimentos if p.id == x.face.pavimento_id), None)
    if lado is None or pavimento is None or not donos:
        return None
    lt, ls = x.face.regiao.bounds[2], float(x.face.s[-1])
    t, dentro = (lt, -1.0) if lado == "fim" else (0.0, 1.0)
    ponto = np.array(x.face.no_espaco(t, 0.9 * ls, 0.0)[:2])
    normal = np.array(x.face.no_espaco(t + dentro, 0.9 * ls, 0.0)[:2]) - ponto
    nivel = getattr(donos[0].peca(o.edificio)[0], "dfs", 0.0)
    for v in pavimento.vigas:
        if not v.perfil or abs(v.dfs - nivel) > 1e-3:
            continue
        for a, b in zip(v.pontos, v.pontos[1:]):
            d = np.subtract(b, a)
            if abs(d @ normal) < 0.02 * np.hypot(*d) and LineString([a, b]).distance(Point(*ponto)) < 0.35:
                return v, float((np.array(a) - ponto) @ normal) * 1000
    return None


def _marcas_dos_cortes(f: _Folha, oc: mv.Ocupado, x: al.DaArea, q, lt: float, ls: float, evitar: list[float]) -> None:
    """A no apoio de dentro, B na ponta das chapas, C na borda ao longo delas e D na viga ao longo delas; em B e C a borda sai à direita, como no desenho do corte."""
    def corte(letra: str, a, b) -> None:
        mv.marca_do_corte(f, oc, q(*a), q(*b), letra)
    meio, fora = 0.35, 0.25
    if (a := _apoio_de_dentro(x)) is not None:
        t = a.t0 + 0.78 * (a.t1 - a.t0)
        corte("A", (t, a.s - meio), (t, a.s + meio))
    if ponta := ponta_livre(x):
        corte("B", *(((lt * 0.16, ls - meio), (lt * 0.16, ls + fora)) if ponta == "fim" else ((lt * 0.16, meio), (lt * 0.16, -fora))))
    if (b := next((b for b in x.apoios if b.paralela), None)) is not None:
        s = _mais_livre(np.linspace(0.05, 0.95, 37) * (b.t1 - b.t0) + b.t0, evitar, 14.0 * f.mm)
        evitar.append(s)
        corte("D", (b.s - meio, s), (b.s + meio, s))
    if lado := lado_livre(x):
        t = lt if lado == "fim" else 0.0
        s = _mais_livre([s for s in np.linspace(0.05, 0.95, 37) * ls if _livre(x, t, s)] or [0.9 * ls], evitar, 14.0 * f.mm)
        evitar.append(s)
        corte("C", *(((lt - meio, s), (lt + fora, s)) if lado == "fim" else ((meio, s), (-fora, s))))


def _notas_dos_vaos(x: al.DaArea, edificio) -> list[str]:
    por = {c: ", ".join(v.nome for v in x.face.domos if v.classe == c) for c in (ap.SEM_REFORCO, ap.REFORCO, ap.REQUADRO, ap.SEM_REQUADRO)}
    ns = [[n for n, chave in _posicoes_dos_vaos(x) if chave[0] == longa] for longa in (True, False)]
    saida = []
    if antes := ", ".join(v.nome for v in x.face.domos if v.classe in (ap.SEM_REFORCO, ap.REFORCO)):
        saida.append(f"{antes}: deixar a caixa do vão na concretagem e cortar a fôrma só depois da cura do concreto.")
    if por[ap.REFORCO]:
        saida.append(f"{por[ap.REFORCO]}: {', '.join(ns[0])} dentro das nervuras ao lado do vão, a {_mm(x.cobrimento * 100)} cm do fundo, de viga a viga"
                     + (f"; {', '.join(ns[1])} apoiada na fôrma com espaçador de 2 cm." if ns[1] else "."))
    if por[ap.REQUADRO]:
        dos_vaos = {v.id for v in x.face.domos if v.classe == ap.REQUADRO}
        ids = [i for c in edificio.conjuntos_metalicos if c.id in dos_vaos for i in c.barras.values()]
        saida.append(f"{por[ap.REQUADRO]}: requadro de aço montado antes da fôrma, que se fixa nele. {ap.da_ligacao(edificio, ids)}")
    saida += bv.notas_do_piso(edificio, x.face)
    if x.face.domos and x.apoios:
        saida.append("A barra sobre a viga e a tela que o vão cortar repõem-se dos dois lados dele, com a mesma seção.")
    return saida


def _quadros(f: _Folha, edificio, x: al.DaArea, itens, giro: float, tabela, x0: float, y: float) -> None:
    mm = f.mm
    linhas = [[i.marca, str(i.quantidade), i.produto, _mm(i.largura * 1000), _mm(i.comprimento * 1000), i.corte if i.corte != fc.CONECTOR else "-", _dec(i.massa, 1)] for i in itens]
    _d, y = tabela(f, x0, y, "CHAPAS E PINOS", (("MARCA", 16), ("QUANT.", 14), ("PRODUTO", 44), ("LARGURA (mm)", 24), ("COMPRIMENTO (mm)", 32), ("CORTE", 20), ("kg", 18)),
                   linhas, f"TOTAL {_dec(sum(i.massa for i in itens), 1)} kg")
    por: dict[tuple, int] = {}
    for a in x.apoios:
        k = (posicao(x, a), a.phi, a.comprimento)
        por[k] = por.get(k, 0) + a.quantos * x.vezes
    linhas = [[n, f"ø{_bitola(phi)} CA-50", str(k), _mm(c * 100), _dec(k * c, 1), _dec(k * c * math.pi / 4e6 * phi ** 2 * al.ACO, 1)] for (n, phi, c), k in por.items()]
    for n, chave in _posicoes_dos_vaos(x):
        longa, phi, c = chave
        k = x.vezes * sum(len(r.longas if longa else r.curtas) for r in x.reforcos if (longa or r.curtas) and _barra_do_vao(r, longa) == chave)
        linhas.append([n, f"ø{_bitola(phi)} CA-50", str(k), _mm(c * 100), _dec(k * c, 1), _dec(k * c * math.pi / 4e6 * phi ** 2 * al.ACO, 1)])
    linhas.append([f"TELA {x.tela}", "CA-60", "-", "-", f"{_dec(x.area * x.vezes, 1)} m²", _dec(x.massa_tela * x.vezes, 1)])
    _d, y = tabela(f, x0, y - 9.0 * mm, "ARMADURA DA LAJE", (("POSIÇÃO", 24), ("AÇO", 24), ("QUANT.", 16), ("C (cm)", 16), ("TOTAL (m)", 22), ("kg", 18)), linhas,
                   f"TOTAL {_dec((x.massa_tela + x.massa_barras) * x.vezes, 1)} kg")
    v = x.valores
    linhas = [["Área", f"{_dec(x.area * x.vezes, 1)} m²"], ["Altura da laje", f"{_mm(v['laje'] * 100)} cm"], ["Concreto", f"C{v['fck']:g}"],
              ["Volume de concreto", f"{_dec(x.concreto * x.vezes, 2)} m³"], ["Arremate de borda", f"{_dec(x.borda * x.vezes, 1)} m"],
              ["Escoras por vão", str(v["escoras"]) if v["escoras"] else "sem escora"], ["Cobrimento da tela", f"{_mm(x.cobrimento * 100)} cm"]]
    _d, y = tabela(f, x0, y - 9.0 * mm, "LAJE", (("ITEM", 44), ("VALOR", 30)), linhas)
    y -= 8.0 * mm
    f.texto(N_QUADRO, "NOTAS", (x0, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    fissura = list(dict.fromkeys(posicao(x, a) for a in x.apoios if not a.balanco))
    notas = [f"TELA {x.tela} em toda a laje, em cima, com traspasse de duas malhas ou mais; o peso não conta os traspasses.",
             *(["Barras N em cima, junto da tela, atravessando as vigas."] if x.apoios else []),
             *([f"{', '.join(fissura)}: controle da fissura, sem contar na resistência."] if fissura else []),
             *(["A armadura do balanço é resistente e conta só a carga por área; parede ou guarda-corpo na ponta não entra."] if any(a.balanco for a in x.apoios) else []),
             *_notas_dos_vaos(x, edificio),
             *([f"Planta girada {_dec(giro, 1)}° para as chapas saírem na horizontal."] if giro else []),
             *(f"VERIFICAR: {a}." for a in x.avisos),
             "Fixar as chapas em todos os apoios antes da concretagem e não acumular concreto.",
             "Os cortes marcados estão no desenho dos cortes da laje de steel deck."]
    linhas = [("    " if j else f"{k}. ") + t for k, nota in enumerate(notas, 1) for j, t in enumerate(sd.quebrar(nota, 74))]
    for k, t in enumerate(linhas):
        f.texto(N_QUADRO, t, (x0, y - (5.0 + 3.8 * k) * mm), alinhar="esquerda")


# --- cortes ---------------------------------------------------------------------------------------------------------
def cortes(o, todas):
    """Os cortes A, B e C de cada tipo de laje."""
    f = _Folha(ESCALA_DOS_CORTES)
    tipos: dict[tuple, list[al.DaArea]] = {}
    for x in todas:
        tipos.setdefault((x.produto.nome, x.valores["laje"], x.tela, x.phi, x.passo, x.valores["viga_mista"], x.valores["conector_d"], x.valores["conector_h"],
                          x.valores["conector_linha"], tuple(sorted({(a.phi, a.passo) for a in x.apoios if a.balanco}))), []).append(x)
    y = 0.0
    for k, xs in enumerate(tipos.values()):
        x = xs[0]
        nomes = ", ".join(dict.fromkeys(a.macro.nome for a in xs))
        f.sublinhado(f"CORTES DA LAJE DE STEEL DECK - {nomes}", (0.0, y), "", vm.TITULO_DETALHE_MM, vm.N_TITULO)
        y = _os_tres(f, o, xs, y - 14.0 * f.mm) - 20.0 * f.mm
    return _documento(f, CORTES, LIGACOES, 997)


def _os_tres(f: _Folha, o, xs: list[al.DaArea], y: float) -> float:
    """Cada corte sai da primeira área do tipo que o tem."""
    mm, ht = f.mm, xs[0].valores["laje"] * 1000
    topo = y - 28.0 * mm - ht / 1000
    fundo, x0 = y, 0.0

    def comeca(titulo: str, esquerda: float) -> None:
        f.em(x0 + esquerda / 1000 + 12.0 * mm, topo)
        f.sublinhado(titulo, (x0, y), f"1:{ESCALA_DOS_CORTES}")
    x = next((x for x in xs if _apoio_de_dentro(x) is not None), None)
    if x is not None:
        a = _apoio_de_dentro(x)
        comeca("CORTE A - APOIO INTERNO", MEIO_CORTE + 10)
        _ao_longo(f, o, x, a, -MEIO_CORTE, MEIO_CORTE, next((b for b in x.apoios if b.nome == a.nome), None))
        fundo, x0 = min(fundo, f.caixa()[1]), f.x0 + MEIO_CORTE / 1000 + 34.0 * mm
    x = max((x for x in xs if ponta_livre(x) and x.face.donos), key=lambda x: round(_balanco(x, ponta_livre(x)), 3), default=None)
    if x is not None:
        fim, ls = ponta_livre(x) == "fim", float(x.face.s[-1])
        a = (max if fim else min)(x.face.donos, key=lambda a: a.s)
        alem = (ls - a.s if fim else a.s) * 1000
        comeca("CORTE B - BORDA NA PONTA DAS CHAPAS", MEIO_CORTE)
        _ao_longo(f, o, x, a, -MEIO_CORTE, alem, next((b for b in x.apoios if b.nome == a.nome and b.balanco), None), not fim)
        _arremate(f, alem, ht)
        if alem > 1:
            f.medida((0.0, ht), (alem, ht), (0.0, 1.0), COTA_1)
        fundo, x0 = min(fundo, f.caixa()[1]), f.x0 + max(alem, 100.0) / 1000 + 44.0 * mm
    x = next((x for x in xs if lado_livre(x)), None)
    if x is not None:
        comeca("CORTE C - BORDA AO LONGO DAS CHAPAS", 700.0)
        v = _viga_da_borda(o, x)
        _de_traves(f, x, -700.0, 0.0)
        _arremate(f, 0.0, ht)
        if v is not None:
            _viga_de_frente(f, v[0], v[0].nome, -v[1], -1.0)
        fundo, x0 = min(fundo, f.caixa()[1]), f.x0 + 44.0 * mm
    x = next((x for x in xs if any(a.paralela for a in x.apoios)), None)
    if x is not None:
        barra = next(a for a in x.apoios if a.paralela)
        viga = next(a for a in x.face.paralelas if a.nome == barra.nome)
        esq, direita = (MEIO_CORTE if d < 0.05 else min(MEIO_CORTE, d * 1000) for d in (barra.s, x.face.regiao.bounds[2] - barra.s))
        comeca("CORTE D - VIGA AO LONGO DAS CHAPAS", esq)
        z = _de_traves(f, x, -esq, direita)
        _barra_no_corte(f, x, barra, -esq, direita, z)
        _viga_de_frente(f, viga.peca(o.edificio)[0], viga.nome, 0.0)
        fundo = min(fundo, f.caixa()[1])
    return fundo


def _tela(f: _Folha, x: al.DaArea, a: float, b: float) -> float:
    """A tela a cobrimento da face de cima: o fio no plano e os de frente. Devolve a altura."""
    y = x.valores["laje"] * 1000 - x.cobrimento * 1000 - 4.0
    malha = al.TELAS_Q[x.tela][1] * 10
    f.prim(N_FURO, "Linha", [f.p((a, y)), f.p((b, y))])
    n = int((b - a - 40) / malha)
    for k in range(n + 1):
        f.prim(N_FURO, "Círculo", [f.p((a + 20 + k * malha, y - 5.0))], raio=0.35 * f.mm)
    return y


def _ao_longo(f: _Folha, o, x: al.DaArea, a, esq: float, direita: float, barra, espelhada: bool = False) -> None:
    """A laje cortada ao longo das nervuras, com a viga de frente em x = 0."""
    ht, hf = x.valores["laje"] * 1000, x.produto.altura * 1000
    peca = a.peca(o.edificio)[0]
    mv.hachura(f, [(esq, 0.0), (direita, 0.0), (direita, ht), (esq, ht)], "Concreto", 0.6)
    f.reta(N_CHAPA, (esq, hf), (direita, hf), False)
    _viga_de_frente(f, peca, a.nome, 0.0)
    y = _tela(f, x, esq + 20, direita - 20)
    rotulos = [(f"TELA {x.tela}", (esq + 90, y))]
    trecho = next((t for t in mistas.trechos(o.edificio)[0] if t.macro_id == x.macro.id and t.apoio.id == a.id and t.linhas), None)
    if trecho is not None:
        xs = [d * 1000 for d in mistas.na_linha(trecho.d, trecho.linha)]
        for d in xs:
            vm._pino(f, d, trecho)
        rotulos.append((f"PINO ø{x.valores['conector_d']} × {_mm(trecho.hcs * 1000)}", (xs[0], trecho.hcs * 1000)))
    if barra is not None:
        z, (antes, depois) = y - 12.0, (barra.depois, barra.antes) if espelhada else (barra.antes, barra.depois)
        p, q = max(esq + 20, -antes * 1000), min(direita - 20, depois * 1000)
        f.prim(mv.N_CHUMBADOR, "Linha", [f.p((p, z)), f.p((q, z))])
        rotulos.append((texto_da_barra(x, barra), (max(direita - 160, 60.0), z)))
    f.rotulos(rotulos, ht, COTA_2)
    f.cadeia([0.0, hf, ht], lambda v: (esq, v), (-1.0, 0.0), COTA_1)
    f.medida((esq, 0.0), (esq, ht), (-1.0, 0.0), COTA_2)


def _viga_de_frente(f: _Folha, peca, marca: str, x: float, lado: float = 1.0) -> None:
    """A seção da viga com o eixo em `x`, a face de cima no zero e a marca de um lado."""
    if peca.perfil:
        perfil = pf.perfil(peca.perfil)
        b, h, nome = perfil.b, perfil.h, perfil.nome
        f.anel(N_PERFIL, [(x + u * 1000, v * 1000 - h / 2) for u, v in pf.contorno(perfil)])
    else:                                                                    # viga de concreto
        b, h, nome = peca.b * 1000, peca.h * 1000, f"{_mm(peca.b * 100)}×{_mm(peca.h * 100)}"
        mv.hachura(f, [(x - b / 2, -h), (x + b / 2, -h), (x + b / 2, 0.0), (x - b / 2, 0.0)], "Concreto", 0.6)
    f.texto(N_MARCA, f"{marca}  {nome}", f.p((x + lado * (b / 2 + 30), -h / 2)), alinhar="esquerda" if lado > 0 else "direita")


def _barra_no_corte(f: _Folha, x: al.DaArea, barra: al.NoApoio, esq: float, direita: float, y: float) -> None:
    z = y - 12.0
    p, q = max(esq + 20, -barra.antes * 1000), min(direita - 20, barra.depois * 1000)
    f.prim(mv.N_CHUMBADOR, "Linha", [f.p((p, z)), f.p((q, z))])
    f.rotulos([(f"TELA {x.tela}", (esq + 90, y)), (texto_da_barra(x, barra), (direita - 160, z))], x.valores["laje"] * 1000, COTA_2)


def _arremate(f: _Folha, x: float, ht: float) -> None:
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((x - 60.0, 0.0), (x + 1.0, 0.0), (x + 1.0, ht), (x - 12.0, ht), (x - 12.0, ht - 10.0))])
    f.seta(N_MARCA, (f.p((x, 0))[0] + 5.0 * f.mm, f.p((0, ht * 0.35))[1]), f.p((x + 1.0, ht * 0.35)))
    for k, t in enumerate(("ARREMATE", f"H={_mm(ht)}")):
        f.texto(N_MARCA, t, (f.p((x, 0))[0] + 5.8 * f.mm, f.p((0, ht * 0.35))[1] - (k * 3.6 - 1.8) * f.mm), alinhar="esquerda")


def _de_traves(f: _Folha, x: al.DaArea, esq: float, direita: float) -> float:
    """A laje cortada de través, com as nervuras. Devolve a altura da tela."""
    produto, ht = x.produto, x.valores["laje"] * 1000
    passo = mistas.passo_da_nervura(produto) * 1000
    pontos = [(u * 1000, v * 1000) for u, v, _w in produto.secao(produto.variantes[0])]
    largura, chapas = produto.util * 1000, range(2, -2, -1)
    onda = LineString([(u - largura * k, v) for k in chapas for u, v in (pontos if k == 2 else pontos[1:])])
    onda = onda.intersection(Polygon([(esq, -1), (direita, -1), (direita, ht), (esq, ht)]))
    linha = list(onda.coords)
    mv.hachura(f, [*linha, (direita, ht), (esq, ht)], "Concreto", 0.6)
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
    y = _tela(f, x, esq + 20, direita - 20)
    f.texto(N_MARCA, f"FÔRMA {produto.nome.upper()}, {x.valores['espessura']}", (f.p((esq, 0))[0], f.p((0, 0))[1] - 14.0 * f.mm), alinhar="esquerda")
    f.cadeia([passo * k for k in range(math.ceil(esq / passo), int(direita // passo) + 1)], lambda v: (v, 0.0), (0.0, -1.0), COTA_1)
    return y
