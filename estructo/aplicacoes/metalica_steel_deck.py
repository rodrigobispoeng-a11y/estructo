"""A prancha da laje de steel deck (AS.9j): a planta de cada área, com a paginação das chapas, os apoios, os pinos e as barras, e os cortes nos apoios e
nas bordas. A planta sai em m do edifício; os cortes, em mm, com o zero na face de cima da mesa. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, replace

import numpy as np
from shapely.geometry import LineString, Point

from estructo.aco import armadura_laje_mista as al
from estructo.aco import carga_concentrada_deck as cc
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    ESCALAS_DE_PLANTA,
    MONTAGEM,
    N_CHAPA,
    N_FURO,
    N_MARCA,
    N_OCULTA,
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
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import aberturas_piso as ap
from estructo.modelo import fechamentos as fc
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import vigas_mistas as mistas

PLANTA, PINOS = "Laje de steel deck", "Pinos da laje de steel deck"
CORTES, TIPICOS = "Cortes da laje de steel deck", "Detalhes típicos da laje de steel deck"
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
            tuple(x.barras), round(x.borda, 2), tuple((v.classe, *(round(k, 3) for k in (v.t0, v.t1, v.s0, v.s1))) for v in x.face.domos), tuple(bv.notas_do_piso(edificio, x.face)),
            tuple(a.peca(edificio)[0].perfil for a in (*x.face.travessas, *x.face.barrotes)))


def nome_da_planta(x: al.DaArea, todas) -> str:
    irmas = [y for y in todas if y.macro.id == x.macro.id]
    return f"{PLANTA} - {x.macro.nome}" + (f" ({irmas.index(x) + 1})" if len(irmas) > 1 else "")


def nome_dos_pinos(x: al.DaArea, todas) -> str:
    return nome_da_planta(x, todas).replace(PLANTA, PINOS, 1)


GIRADA = "Planta girada {}° para as chapas saírem na horizontal."


# --- planta ---------------------------------------------------------------------------------------------------------
@dataclass
class _Base:
    """O que a planta das chapas e a dos pinos têm em comum, já desenhado."""
    f: _Folha
    q: object                    # o ponto (t, s) da face na folha
    oc: mv.Ocupado
    giro: float
    caixa: tuple
    em_x: bool                   # as chapas correm em x
    chapas: list
    juntas: list
    vigas: list                  # (o apoio, meia mesa em m, o perfil, de, até) de cada viga
    dos_vaos: list               # AS.9s: (nome e medidas, onde a chamada chega) dos vãos em que o texto não coube


def _base(o, x: al.DaArea, nome: str, com_chapas: bool) -> _Base:
    """As chapas (ou só o contorno da laje), as vigas encobertas, as cotas e os eixos."""
    face = x.face
    q, eixos, giro = _na_folha(face, o.eixos)
    lt, ls = face.regiao.bounds[2], float(face.s[-1])
    cantos = [q(t, s) for t in (0.0, lt) for s in (0.0, ls)]
    caixa = (min(p[0] for p in cantos), min(p[1] for p in cantos), max(p[0] for p in cantos), max(p[1] for p in cantos))
    f = _Folha(o.escala(nome, _escala(ESCALAS_DE_PLANTA, (1000 * (caixa[2] - caixa[0]), PLANTA_MM[0] - 160), (1000 * (caixa[3] - caixa[1]), PLANTA_MM[1]))))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    laje = caixa
    pontas = [_da_barra(q, a)(a.t0, a.s + d) for a in x.barras for d in (-a.antes, a.depois)] if com_chapas else []
    if pontas:                                                               # as barras que entram na laje vizinha
        caixa = (*(min(caixa[k], *(p[k] for p in pontas)) for k in (0, 1)), *(max(caixa[2 + k], *(p[k] for p in pontas)) for k in (0, 1)))
    chapas = [c for c in fc.paginar(o.edificio, x.macro).chapas if c.face == x.numero]
    aneis = [a for c in chapas for a in (c.contorno, *c.furos)] if com_chapas else [list(r.coords)[:-1] for r in (face.regiao.exterior, *face.regiao.interiors)]
    for anel in aneis:
        na_folha = [q(*p) for p in anel]
        f.prim(N_CHAPA, "Polilinha", na_folha, fechada=True)
        if not com_chapas:
            for p0, p1 in zip(na_folha, na_folha[1:] + na_folha[:1]):
                oc.reta(p0, p1)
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
    em_x = abs(q(0.0, 1.0)[0] - q(0.0, 0.0)[0]) > 0.5
    fundo, topo = (caixa[1], caixa[3]) if em_x else (caixa[0], caixa[2])
    direcao_s = [q(0.0, s)[0 if em_x else 1] for s in sorted({0.0, *(round(a.s, 4) for a in face.donos), ls})]
    juntas = sorted({round(k, 4) for c in chapas for k in (min(p[0] for p in c.contorno), max(p[0] for p in c.contorno))})
    direcao_t = [q(t, 0.0)[1 if em_x else 0] for t in juntas]
    mv.corrente(f, direcao_s, topo + 9.0 * f.mm if em_x else fundo - 9.0 * f.mm, not em_x, oc=oc)
    mv.corrente(f, [direcao_s[0], direcao_s[-1]], topo + 16.0 * f.mm if em_x else fundo - 16.0 * f.mm, not em_x, oc=oc)
    lado = caixa[0] if em_x else caixa[3]
    fora = -1.0 if em_x else 1.0
    if com_chapas:
        mv.corrente(f, direcao_t, lado + fora * 9.0 * f.mm, em_x, oc=oc)
    mv.corrente(f, [direcao_t[0], direcao_t[-1]], lado + fora * 16.0 * f.mm, em_x, oc=oc)
    _cotas_dos_vaos(f, oc, face, q, em_x, caixa, lt, ls)
    dos_vaos = _vaos(f, oc, face, q)
    if com_chapas:
        _barras_dos_vaos(f, oc, x, q)
    dela = [(n, p, d) for n, p, d in eixos if _toca(p, d, laje)]             # os eixos que passam na área
    if dela:
        mv.eixos(f, dela, caixa, (24.0 * f.mm,) * 4, oc)
    return _Base(f, q, oc, giro, caixa, em_x, chapas, juntas, list(da_viga.values()), dos_vaos)


def _em_grupos(chapas, marcas: dict) -> list[list]:
    """As chapas de mesma marca, encostadas uma na outra e do mesmo ponto ao mesmo ponto."""
    saida: list[list] = []
    ultimo: dict[tuple, list] = {}
    for c in sorted(chapas, key=lambda c: (c.fiada, c.t0)):
        ss = [k[1] for k in c.contorno]
        chave = (marcas[c], round(min(ss), 3), round(max(ss), 3))
        grupo = ultimo.get(chave)
        if grupo and abs(max(k[0] for k in grupo[-1].contorno) - min(k[0] for k in c.contorno)) < 1e-3 and len(c.contorno) == 4:
            grupo.append(c)
        else:
            ultimo[chave] = [c]
            saida.append(ultimo[chave])
    return saida


def _textos_das_chapas(b: _Base, x: al.DaArea, marcas: dict) -> list[tuple]:
    """Cada grupo de chapas iguais com a linha de ponta a ponta, a quantidade, a marca da lista e o código. Devolve [(a chapa, os textos, t)] das que pedem
    uma chamada, no fim."""
    f, q, oc, face, em_x, finas = b.f, b.q, b.oc, x.face, b.em_x, []

    def peso(p, w: float, h: float) -> float:
        rx, ry = (w, h) if em_x else (h, w)
        return oc.peso((p[0] - rx, p[1] - ry, p[0] + rx, p[1] + ry))
    for grupo in _em_grupos(b.chapas, marcas):
        c, n, s = grupo[0], len(grupo), _s_da_marca(face, grupo[0])
        ts, ss = [k[0] for g in grupo for k in g.contorno], [k[1] for k in c.contorno]
        textos, meio = [f"{n}x {marcas[c]}", codigo_da(c, x.produto)], (min(ts) + max(ts)) / 2
        if max(ts) - min(ts) <= 8.0 * f.mm:
            finas.append((c, textos, meio))
            continue
        if n > 1:
            p0, p1 = q(min(ts), s), q(max(ts), s)
            f.prim(N_QUADRO, "Linha", [p0, p1])
            for p in (p0, p1):                                               # o traço de cota, para não parecer a linha das barras
                f.prim(N_QUADRO, "Linha", [(p[0] - 0.9 * f.mm, p[1] - 0.9 * f.mm), (p[0] + 0.9 * f.mm, p[1] + 0.9 * f.mm)])
            oc.reta(p0, p1)
        # o texto corre ao longo das chapas, ao lado da linha, dentro de uma delas; junto de um vão, sem a linha, foge dele (AS.9s) e, sem lugar, fica só com a marca
        solta = bool(face.domos) and n == 1
        for linhas in (textos, textos[:1]) if solta else (textos,):
            w, h = max(_largura(k, sd.TEXTO_MM) for k in linhas) * f.mm / 2 + 0.8 * f.mm, (0.2 + 1.7 * len(linhas)) * f.mm
            centros = [s + lado * (w + 0.4 * f.mm) for lado in (1.0, -1.0)]
            if solta and max(ss) - min(ss) > 2 * w:
                centros += list(np.linspace(min(ss) + w, max(ss) - w, 90))
            em_t = [min(ts) + (k + 0.5) * (max(ts) - min(ts)) / n + d for k in range(n) for d in ((0.0, -1.6 * f.mm, 1.6 * f.mm, -3.2 * f.mm, 3.2 * f.mm) if solta else (0.0,))]
            _t, onde = min(((t, q(t, k)) for k in centros for t in em_t), key=lambda v: (peso(v[1], w, h), abs(v[0] - meio)))  # noqa: B023
            if not solta or peso(onde, w, h) < 1.0:
                break
        else:
            finas.append((c, textos, meio))
            continue
        for k, texto in enumerate(linhas):
            d = (1.7 * (len(linhas) - 1) - 3.4 * k) * f.mm
            f.texto(N_MARCA, texto, (onde[0], onde[1] + d) if em_x else (onde[0] - d, onde[1]), angulo=0.0 if em_x else math.pi / 2)
        h += 1.2 * f.mm if face.domos else 0.0                                # as barras mudam de lugar com folga
        rx, ry = (w, h) if em_x else (h, w)
        oc.caixa(onde[0] - rx, onde[1] - ry, onde[0] + rx, onde[1] + ry)
    return finas


def codigo_da(c, produto) -> str:
    """O código da chapa na obra: o produto e o comprimento em mm."""
    return f"{produto.nome.replace('-', '')}-{c.comprimento * 1000 + 1e-6:.0f}"


def planta(o, x: al.DaArea, nome: str, itens, tabela, ordem: int):
    """`itens`: a lista de chapas do edifício; `tabela`: a que desenha os quadros da lista de material."""
    from estructo.aplicacoes import metalica_deck_detalhes as dt
    face = x.face
    b = _base(o, x, nome, True)
    f, q, oc, giro, caixa, em_x, chapas, juntas = b.f, b.q, b.oc, b.giro, b.caixa, b.em_x, b.chapas, b.juntas
    lt, ls = face.regiao.bounds[2], float(face.s[-1])
    marcas = fc.marcas(x.macro.nome, fc.paginar(o.edificio, x.macro))[0]
    pinos = sum(t.quantos for t in mistas.trechos(o.edificio)[0] if t.macro_id == x.macro.id and t.face == x.numero)
    paralelas = {id(a) for a in (*face.paralelas, *face.barrotes)}
    # o sentido das nervuras
    das_bordas = [y.barra.t1 for y in x.nas_vigas if y.barra.paralela and y.barra.t0 < ls * 0.04]
    comeco = max([ls * 0.04, *(k + 7.0 * f.mm for k in das_bordas)])
    c0, c1 = q(lt * 0.93, comeco), q(lt * 0.93, min(comeco + 25.0 * f.mm, max(ls * 0.4, comeco + 8.0 * f.mm)))
    f.prim(N_QUADRO, "Linha", [c0, c1])
    mv.seta_cheia(f, N_QUADRO, c1, c0)
    mv.seta_cheia(f, N_QUADRO, c0, c1)
    oc.caixa(*(np.minimum(c0, c1) - 1.5 * f.mm), *(np.maximum(c0, c1) + 1.5 * f.mm))
    # as barras sobre os apoios: uma de cada grupo, com o trecho em que se repetem
    evitar = [0.04 * ls + 12.5 * f.mm, *(a.s for a in face.donos), *(s for v in face.domos for s in np.linspace(v.s0, v.s1, 9))] + [_s_da_marca(face, c) for c in chapas]
    _marcas_dos_cortes(f, oc, x, q, lt, ls, evitar, (dt.emenda(o, x) or [None])[0])
    mesas = {(a.nome, round(a.s, 3)): meia for a, meia, *_r in b.vigas}
    barras = []
    for a in x.barras:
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
        p0, p1 = qa(a.t0, em), qa(a.t1, em)
        f.prim(N_QUADRO, "Linha", [p0, p1])
        oc.reta(p0, p1)
        mv.seta_cheia(f, N_QUADRO, p1, p0)
        mv.seta_cheia(f, N_QUADRO, p0, p1)
        outro = a.s - mesa - 4.5 * f.mm - w
        dois = face.domos and not a.paralela and not a.balanco and outro > 0 and comeca + w < ls                        # AS.9s: o texto foge do vão
        barras.append((a, qa, texto, w, (comeca, outro) if dois else (comeca,)))
    # ao longo da viga mista, a barra da ponta da faixa, longe do nome e da mesa dela; todas antes dos textos, porque nos cantos elas se cruzam
    das_vigas, fora = [], 4.0 * f.mm
    for a, qa, texto, w, (comeca, *_outro) in barras[len(x.apoios):]:
        t, para = min(((a.t0, -fora), (a.t1, fora)), key=lambda c: (not _na_laje(face, a, c[0] + c[1]),
                                                                    _ocupacao(f, oc, qa, w, c[0], comeca, _por_fora(f, qa, w, *c, comeca))))
        _linha_da_barra(f, oc, a, qa, t)
        das_vigas.append((a, qa, texto, w, comeca, t, _por_fora(f, qa, w, t, para, comeca)))
    for a, qa, texto, w, comeca, t, lado in das_vigas:
        _texto_da_barra(f, oc, qa, texto, w, t, _comeco(f, oc, a, qa, w, t, comeca, lado), lado)
    if face.domos:                                           # com vãos, o que tem mais lugares possíveis é que desvia da marca da viga
        _nomes_das_vigas(b, face, paralelas, True)
        finas = _textos_das_chapas(b, x, marcas)
        _textos_dos_vaos(f, oc, x, q)
        _nomes_dos_vaos(b)
    else:
        finas = _textos_das_chapas(b, x, marcas)
    for k, (a, qa, texto, w, comecos) in enumerate(barras[:len(x.apoios)]):
        # entre as posições possíveis, a do texto mais livre; nas que atravessam as chapas, logo depois de uma junta
        prefere = a.t0 + (a.t1 - a.t0) * (0.30 if k % 2 else 0.42)
        possiveis = np.linspace(0.05, 0.95, 37) * (a.t1 - a.t0) + a.t0 if a.paralela else [j + 2.5 * f.mm for j in juntas if a.t0 < j + 2.5 * f.mm < a.t1] or [prefere]
        if a.paralela and a.antes and a.depois and not face.domos:
            comecos = (*comecos, 2 * a.s - comecos[0] - w)                   # do outro lado da viga
        elif len(comecos) > 1:
            possiveis = [*possiveis, *(t for t in np.linspace(0.05, 0.95, 37) * (a.t1 - a.t0) + a.t0 if min(abs(t - j) for j in juntas) > 2.0 * f.mm)]

        def custo(onde) -> float:
            t, comeca = onde
            livre, longe = round(_ocupacao(f, oc, qa, w, t, comeca), 2), abs(t - prefere) / (a.t1 - a.t0)  # noqa: B023
            if not face.domos:
                return 4 * livre + longe + 0.05 * comecos.index(comeca)  # noqa: B023
            return 3.0 * livre + oc.cruza(qa(t, a.s - a.antes), qa(t, a.s + a.depois)) + longe + 0.5 * comecos.index(comeca)  # noqa: B023
        meio, comeca = min(((t, c) for t in possiveis for c in comecos), key=custo)
        _linha_da_barra(f, oc, a, qa, meio)
        _texto_da_barra(f, oc, qa, texto, w, meio, comeca)
    if not face.domos:
        _nomes_das_vigas(b, face, paralelas)
    for c, textos, t in finas:
        mv.chamada_livre(f, oc, textos, q(t, _s_da_marca(face, c)))
    bx0, by0, bx1, _by1 = f.caixa()
    vezes = f" ({x.vezes}×)" if x.vezes > 1 else ""
    mv.titulo(f, f"LAJE DE STEEL DECK - {nome.partition(' - ')[2]}{vezes}", (bx0, by0 - 6.0 * f.mm))
    _quadros(f, o.edificio, x, _da_planta(x, itens, chapas, marcas, pinos), giro, tabela, bx1 + 14.0 * f.mm, dt.secao_da_chapa(f, x, bx1 + 14.0 * f.mm, caixa[3] + 24.0 * f.mm) - 4.0 * f.mm)
    return _documento(f, nome, MONTAGEM, ordem)


def _linha_da_barra(f: _Folha, oc: mv.Ocupado, a: al.NoApoio, q, t: float) -> None:
    p0, p1 = q(t, a.s - a.antes), q(t, a.s + a.depois)
    f.prim(N_FURO, "Linha", [p0, p1])
    oc.reta(p0, p1)


def _texto_da_barra(f: _Folha, oc: mv.Ocupado, q, texto: str, w: float, t: float, comeca: float, lado: float = 1.0) -> None:
    onde, angulo, ponta = _ao_lado_da_barra(f, q, w, t, comeca, lado)
    f.texto(N_MARCA, texto, onde, angulo=angulo)
    outra = 2 * np.array(onde) - ponta
    oc.caixa(*np.minimum(outra, ponta) - 2.5 * f.mm, *np.maximum(outra, ponta) + 2.5 * f.mm)


def _comeco(f: _Folha, oc: mv.Ocupado, a: al.NoApoio, q, w: float, t: float, comeca: float, lado: float) -> float:
    """Onde começa, ao longo da barra, o texto mais livre."""
    de, ate = a.s - a.antes, a.s + a.depois - w
    lugares = [comeca, *(np.linspace(de, ate, 24) if ate > de else ())]
    return float(min(lugares, key=lambda s: 4 * round(_ocupacao(f, oc, q, w, t, s, lado), 2) + abs(s - comeca) / max(a.comprimento, w)))


def _nomes_das_vigas(b: _Base, face, paralelas, inteira: bool = False, quais=lambda a: True) -> None:
    borda = [b.q(*p) for p in face.regiao.exterior.coords]                # o nome da viga da borda não fica em cima dela
    for p0, p1 in () if face.domos else zip(borda, borda[1:]):
        b.oc.reta(p0, p1)
    for a, meia, perfil, t0, t1 in (v for v in b.vigas if quais(v[0])):
        qa = _da_barra(b.q, a, id(a) in paralelas)
        mp.marca_ao_longo(b.f, b.oc, f"{a.nome}  {perfil}", qa(t0, a.s), qa(t1, a.s), meia, inteira=inteira)


def _nomes_dos_vaos(b: _Base) -> None:
    for texto, alvo in b.dos_vaos:
        mv.chamada_livre(b.f, b.oc, [texto], alvo, nivel=N_QUADRO)


def pinos_a_verificar(o, x: al.DaArea, trechos) -> list[str]:
    """Os pinos que não cabem na mesa da viga ou que saem do concreto na ponta das chapas."""
    fora, sem_laje, ls, lt = {}, {}, float(x.face.s[-1]), x.face.regiao.bounds[2]
    for t in trechos:
        if not mistas.cabe_na_mesa(o.edificio, t):
            fora[t.apoio.nome] = t.linha
        # ao longo das chapas, a onda já põe o pino dentro da laje; só falta concreto do outro lado da viga
        if not t.ao_longo and min(t.apoio.s, ls - t.apoio.s) < t.alcance - 1e-6 or t.ao_longo and any(b and k < t.alcance - 1e-6 for b, k in zip(t.bordas, t.lados)) \
                and not _segue(x, t):
            sem_laje[t.apoio.nome] = None
    return [*([f"VERIFICAR: {max(fora.values())} pinos por nervura não cabem na mesa de {', '.join(fora)}."] if fora else []),
            *([f"VERIFICAR: a laje acaba antes da face do pino em {', '.join(sem_laje)}; levar a borda para fora do eixo da viga."] if sem_laje else [])]


def _segue(x: al.DaArea, t) -> bool:
    """Há laje vizinha do lado de fora da viga que corre ao longo da borda da área."""
    borda = 0.0 if t.apoio.s < x.face.regiao.bounds[2] / 2 else x.face.regiao.bounds[2]
    return not _livre(x, borda, (t.apoio.t0 + t.apoio.t1) / 2)


def pinos(o, x: al.DaArea, nome: str, tabela, ordem: int):
    """A locação dos pinos: em cada viga, o trecho, o espaçamento e a quantidade. None: a área não tem pinos."""
    deles = [t for t in mistas.trechos(o.edificio)[0] if t.macro_id == x.macro.id and t.face == x.numero and t.linhas]
    if not deles:
        return None
    b = _base(o, x, nome, False)
    f, oc = b.f, b.oc
    longas, dos_vaos = {id(a) for a in (*x.face.paralelas, *x.face.barrotes)}, {id(a) for a in (*x.face.travessas, *x.face.barrotes)}
    _nomes_das_vigas(b, x.face, longas, True, lambda a: id(a) in dos_vaos)           # AS.9s: junto do vão há pouco lugar
    for t in deles:
        lugares = [b.q(*p) for p in t.pontos(x.face)]
        for p in lugares:
            f.prim(mv.N_CHUMBADOR, "Círculo", [p], raio=0.55 * f.mm)
        a, qa = t.apoio, _da_barra(b.q, t.apoio, t.ao_longo)
        ts = [p[1 if t.ao_longo else 0] for p in t.pontos(x.face)]
        meia = next((m for v, m, *_r in b.vigas if v.id == a.id and abs(v.s - a.s) < 1e-3), 0.1)
        textos = [f"{t.linha}x A CADA {_mm(t.passo * 1000)}", f"({t.quantos}x)"]
        largo = _largura(textos[0], sd.TEXTO_MM) * f.mm / 2 + 0.8 * f.mm

        def caixa(lado, k, fora, a=a, meia=meia, ts=ts, largo=largo, qa=qa):
            """Onde sairiam a linha e o texto, de um lado da viga e a `k` do comprimento."""
            s, m = a.s + lado * (meia + fora * f.mm), min(ts) + k * (max(ts) - min(ts))
            cantos = np.array([qa(m - largo, s), qa(m + largo, s + lado * 7.0 * f.mm)])
            return *cantos.min(0), *cantos.max(0)

        fim = x.face.regiao.bounds[2] if t.ao_longo else float(x.face.s[-1])      # junto da borda, a seta por fora e o nome da viga por dentro
        dentro = 1.0 if a.s < meia + 8.0 * f.mm else -1.0 if fim - a.s < meia + 8.0 * f.mm else 0.0

        def custo(v, qa=qa, a=a, meia=meia, caixa=caixa, dentro=dentro):
            x0, y0, x1, y1 = caixa(*v)
            linha = np.array([qa(0.0, a.s + v[0] * (meia + (v[2] + d) * f.mm)) for d in (-0.6, 0.6)])
            em_x = abs(linha[0][0] - linha[1][0]) > abs(linha[0][1] - linha[1][1])
            u, w = sorted(linha[:, 0 if em_x else 1])                        # a seta também não sai em cima da borda da laje
            return oc.peso((x0, y0, x1, y1)) + oc.peso((u, y0, w, y1) if em_x else (x0, u, x1, w)) + 0.1 * (v[2] < 4.0) + 0.3 * (v[0] == dentro)
        lado, k, fora = min(((lado, k, fora) for k in (0.5, 0.375, 0.625, 0.25, 0.75, 0.125, 0.875) for fora in (4.6, 3.0) for lado in (-1.0, 1.0)), key=custo)
        s = a.s + lado * (meia + fora * f.mm)
        p0, p1 = qa(min(ts), s), qa(max(ts), s)
        f.prim(N_QUADRO, "Linha", [p0, p1])
        oc.caixa(*np.minimum(p0, p1) - 0.9 * f.mm, *np.maximum(p0, p1) + 0.9 * f.mm)
        mv.seta_cheia(f, N_QUADRO, p1, p0)
        mv.seta_cheia(f, N_QUADRO, p0, p1)
        d = np.array(qa(0.0, s + lado)) - np.array(qa(0.0, s))
        meio = np.array(qa(min(ts) + k * (max(ts) - min(ts)), s))
        primeiro = d[0] - d[1] > 0                                           # a quantidade embaixo do espaçamento, no sentido da leitura
        for j, texto in enumerate(textos):
            f.texto(N_MARCA, texto, tuple(meio + d * (1.9 + 3.4 * (j if primeiro else 1 - j)) * f.mm), angulo=math.pi / 2 if b.em_x != t.ao_longo else 0.0)
        oc.caixa(*caixa(lado, k, fora))
    for a, _m, _p, t0, t1 in b.vigas:                                        # o nome de uma viga não cai em cima de outra
        qa = _da_barra(b.q, a, id(a) in longas)
        oc.reta(qa(t0, a.s), qa(t1, a.s))
    dentro_da_laje = x.face.regiao.buffer(-0.6 * f.mm)                       # nem encosta na borda da laje
    for r in getattr(dentro_da_laje, "geoms", [dentro_da_laje]):
        na_folha = [b.q(*p) for p in r.exterior.coords]
        for p0, p1 in zip(na_folha, na_folha[1:]):
            oc.reta(p0, p1)
    _nomes_das_vigas(b, x.face, longas, bool(x.face.domos), lambda a: id(a) not in dos_vaos)
    _nomes_dos_vaos(b)
    bx0, by0, bx1, _by1 = f.caixa()
    vezes = f" ({x.vezes}×)" if x.vezes > 1 else ""
    mv.titulo(f, f"PINOS DA LAJE DE STEEL DECK - {nome.partition(' - ')[2]}{vezes}", (bx0, by0 - 6.0 * f.mm))
    de_traves, longos = [k for k in deles if not k.ao_longo], [k for k in deles if k.ao_longo]
    xq, t, quantos = bx1 + 14.0 * f.mm, deles[0], sum(k.quantos for k in deles) * x.vezes
    massa = sum(k.quantos * mistas.massa_do_pino(k.d, k.hcs) for k in deles) * x.vezes
    linhas = [["Pino com cabeça", f"ø{x.valores['conector_d']} × {_mm(t.hcs * 1000)} mm"], ["Proteção da solda", "Anel cerâmico, um por pino"],
              ["Quantidade", f"{quantos} pinos"], ["Massa", f"{_dec(massa, 1)} kg"]]
    _d, y = tabela(f, xq, b.caixa[3] + 16.0 * f.mm, "LEGENDA DOS PINOS", (("ITEM", 40), ("VALOR", 56)), linhas)
    irmaos = [t.apoio for t in mistas.trechos(o.edificio)[0] if t.macro_id != x.macro.id and t.linhas]
    vizinhas = dict.fromkeys(a.nome for a in [*x.face.donos, *x.face.paralelas] if any(a.id == k.id for k in irmaos) and all(a.id != t.apoio.id for t in deles))
    notas = (*([("Pinos de uma nervura a 4 diâmetros um do outro, em volta do eixo da viga." if de_traves[0].linha > 1 else "Pino no centro da nervura e no eixo da viga."),
                "Onde a nervura tem vinco no centro, soldar ao lado dele, o mais perto possível do eixo da viga."] if de_traves else []),
             *([f"Vigas ao longo das chapas: pinos na onda baixa, ao lado da costura ou do vinco. Do eixo da viga, nesta folha: {'; '.join(_desvios(longos, b.q))}."] if longos else []),
             *([f"Pinos de {', '.join(vizinhas)}: na planta da laje vizinha."] if vizinhas else []), *([GIRADA.format(_dec(b.giro, 1))] if b.giro else []),
             *pinos_a_verificar(o, x, deles))
    for k, texto in enumerate(q for nota in notas for q in sd.quebrar(nota, 46)):
        f.texto(N_QUADRO, texto, (xq, y - (5.0 + 3.8 * k) * f.mm), alinhar="esquerda")
    return _documento(f, nome, MONTAGEM, ordem)


def _desvios(trechos, q) -> list[str]:
    """«28 mm para cima em V3, V4», do eixo da viga ao pino, na folha."""
    dx, dy = np.subtract(q(1.0, 0.0), q(0.0, 0.0))
    lados = ("para a direita", "para a esquerda") if abs(dx) > abs(dy) else ("para cima", "para baixo")
    if (dx if abs(dx) > abs(dy) else dy) < 0:
        lados = lados[::-1]
    por: dict[str, dict] = {}
    for t in trechos:
        por.setdefault(" e ".join(f"{_mm(abs(u) * 1000)} mm {lados[u < 0]}" if abs(u) > 5e-4 else "no eixo" for u in t.desvios), {})[t.apoio.nome] = None
    return [f"{onde} em {', '.join(nomes)}" for onde, nomes in por.items()]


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


def _ocupacao(f: _Folha, oc: mv.Ocupado, q, w: float, t: float, s: float, lado: float = 1.0) -> float:
    """O que já há embaixo do texto de `w` metros."""
    centro, angulo, _p = _ao_lado_da_barra(f, q, w, t, s, lado)
    d, r = np.array([math.cos(angulo), math.sin(angulo)]), 0.6 * sd.TEXTO_MM * f.mm
    return sum(oc.peso((*(m - r), *(m + r))) for k in np.linspace(-0.5, 0.5, 13) for m in [np.array(centro) + d * w * k])


def _por_fora(f: _Folha, q, w: float, t: float, para: float, s: float) -> float:
    """O lado da barra em `t` que põe o texto para o lado de `para`."""
    centro, _angulo, ponta = _ao_lado_da_barra(f, q, w, t, s)
    return 1.0 if float(np.dot(np.array(centro) - ponta, np.array(q(t + para, s)) - ponta)) > 0 else -1.0


def _na_laje(face, a: al.NoApoio, t: float) -> bool:
    fim = face.regiao.bounds[2 if a.paralela else 3]
    s = (max(a.s - a.antes, 0.0) + min(a.s + a.depois, fim)) / 2             # o meio do que fica nesta área
    return face.regiao.contains(Point(*((s, t) if a.paralela else (t, s))))


def _ao_lado_da_barra(f: _Folha, q, w: float, t: float, s: float, lado: float = 1.0):
    """O centro do texto de `w` metros que começa em `s`, por cima da barra ou, com `lado` −1, por baixo, o ângulo e a ponta de cá."""
    a, d = np.array(q(t, s)), np.array(q(t, s + 1.0)) - np.array(q(t, s))
    angulo = math.atan2(d[1], d[0])
    if angulo > math.pi / 2 + 1e-6 or angulo <= -math.pi / 2 + 1e-6:
        angulo += math.pi if angulo < 0 else -math.pi
    acima = np.array([-math.sin(angulo), math.cos(angulo)]) * lado * 1.8 * f.mm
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
    ja = len(dict.fromkeys(_barra(a) for a in x.barras))
    return [(f"N{ja + k}", chave) for k, chave in enumerate(dict.fromkeys(_barra_do_vao(r, longa) for r in x.reforcos for longa in (True, False) if longa or r.curtas), 1)]


def texto_da_barra(x: al.DaArea, a: al.NoApoio) -> str:
    return f"{posicao(x, a)} ø{_bitola(a.phi)} c/{_dec(a.passo * 100, 1).removesuffix(',0')} C={_mm(a.comprimento * 100)}"


def posicao(x: al.DaArea, a: al.NoApoio) -> str:
    return f"N{list(dict.fromkeys(_barra(b) for b in x.barras)).index(_barra(a)) + 1}"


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
    livres = [k for k, t in (("fim", lt), ("inicio", 0.0)) if _livre(x, t, 0.9 * ls)]
    return next((k for k in livres if _na_onda_baixa(x, k)), livres[0] if livres else None)


def _na_onda_baixa(x: al.DaArea, lado: str) -> bool:
    """A borda ao longo das chapas cai na parte plana da onda baixa; no início da área, sempre."""
    p = mistas.passo_da_nervura(x.produto)
    return lado == "inicio" or abs((x.face.regiao.bounds[2] + p / 2) % p - p / 2) <= mistas.baixa(x.produto) / 2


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
        if abs(v.dfs - nivel) > 1e-3:
            continue
        for a, b in zip(v.pontos, v.pontos[1:]):
            d = np.subtract(b, a)
            if abs(d @ normal) < 0.02 * np.hypot(*d) and LineString([a, b]).distance(Point(*ponto)) < 0.35:
                return v, float((np.array(a) - ponto) @ normal) * 1000
    return None


def _marcas_dos_cortes(f: _Folha, oc: mv.Ocupado, x: al.DaArea, q, lt: float, ls: float, evitar: list[float], junta=None) -> None:
    """A no apoio de dentro, B na ponta das chapas, C na borda ao longo delas e D na viga ao longo delas; em B e C a borda sai à direita, como no desenho do corte."""
    def corte(letra: str, a, b) -> None:
        mv.marca_do_corte(f, oc, q(*a), q(*b), letra)
    meio, fora = 0.35, 0.25
    if (a := _apoio_de_dentro(x)) is not None:
        t = a.t0 + 0.78 * (a.t1 - a.t0)
        corte("A", (t, a.s - meio), (t, a.s + meio))
    if junta is not None:
        t = junta.t0 + 0.60 * (junta.t1 - junta.t0)
        corte("E", (t, junta.s - meio), (t, junta.s + meio))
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
    for a in x.barras:
        k = (posicao(x, a), a.phi, a.comprimento)
        por[k] = por.get(k, 0) + a.quantos * x.vezes
    linhas = [[n, f"ø{_bitola(phi)} CA-50", str(k), _mm(c * 100), _dec(k * c, 1), _dec(k * c * math.pi / 4e6 * phi ** 2 * al.ACO, 1)] for (n, phi, c), k in por.items()]
    if (b := x.distribuicao) is not None:                                      # AS.9i
        linhas.append(["DISTRIBUIÇÃO", f"ø{_bitola(b.phi)} CA-50", "-", "-", _dec(x.area / b.passo * x.vezes, 1), _dec(x.massa_distribuicao * x.vezes, 1)])
    for n, chave in _posicoes_dos_vaos(x):
        longa, phi, c = chave
        k = x.vezes * sum(len(r.longas if longa else r.curtas) for r in x.reforcos if (longa or r.curtas) and _barra_do_vao(r, longa) == chave)
        linhas.append([n, f"ø{_bitola(phi)} CA-50", str(k), _mm(c * 100), _dec(k * c, 1), _dec(k * c * math.pi / 4e6 * phi ** 2 * al.ACO, 1)])
    linhas.append([f"TELA {x.tela}", "CA-60", "-", "-", f"{_dec(x.area * x.vezes, 1)} m²", _dec(x.massa_tela * x.vezes, 1)])
    _d, y = tabela(f, x0, y - 9.0 * mm, "ARMADURA DA LAJE", (("POSIÇÃO", 24), ("AÇO", 24), ("QUANT.", 16), ("C (cm)", 16), ("TOTAL (m)", 22), ("kg", 18)), linhas,
                   f"TOTAL {_dec((x.massa_tela + x.massa_barras) * x.vezes, 1)} kg")
    v = x.valores
    linhas = [["Área", f"{_dec(x.area * x.vezes, 1)} m²"], ["Altura da laje", f"{_mm(v['laje'] * 100)} cm"], ["Concreto", f"C{v['fck']:g}"],
              ["Volume de concreto", f"{_dec(x.concreto * x.vezes, 2)} m³"], ["Contenção do concreto", f"{_dec(x.borda * x.vezes, 1)} m"],
              ["Escoras por vão", str(v["escoras"]) if v["escoras"] else "sem escora"], ["Cobrimento da tela", f"{_mm(x.cobrimento * 100)} cm"]]
    _d, y = tabela(f, x0, y - 9.0 * mm, "LAJE", (("ITEM", 44), ("VALOR", 30)), linhas)
    y -= 8.0 * mm
    f.texto(N_QUADRO, "NOTAS", (x0, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    fissura = list(dict.fromkeys(posicao(x, a) for a in x.apoios if not a.balanco))
    notas = [f"TELA {x.tela} em toda a laje, em cima, com traspasse de duas malhas ou mais; o peso não conta os traspasses.",
             *([f"DISTRIBUIÇÃO: {cc.texto_das_barras(x.distribuicao)}, em toda a laje, para a carga concentrada de {_dec(v['carga_concentrada'], 1)} kN; o peso não "
                "conta os traspasses."] if x.distribuicao is not None else []),
             *(["Barras N em cima, junto da tela, atravessando as vigas."] if x.apoios else []),
             *([f"{', '.join(dict.fromkeys(posicao(x, b.barra) for b in x.nas_vigas))}: em cima, ao longo das vigas mistas, sobre os pilares; afaste as que batem no pilar "
                "para os lados dele, sem cortar."] if x.nas_vigas else []),
             *([f"{', '.join(fissura)}: controle da fissura, sem contar na resistência."] if fissura else []),
             *(["A armadura do balanço é resistente e conta a carga por área" + (" e a concentrada" if v["carga_concentrada"] else "") + "; parede ou guarda-corpo na ponta não entra."] if any(a.balanco for a in x.apoios) else []),
             *_notas_dos_vaos(x, edificio),
             *([GIRADA.format(_dec(giro, 1))] if giro else []),
             *(f"VERIFICAR: {a}." for a in x.avisos),
             "Fixar as chapas em todos os apoios antes da concretagem e não acumular concreto.",
             "Os cortes marcados e as fixações estão no desenho dos cortes da laje de steel deck."]
    linhas = [("    " if j else f"{k}. ") + t for k, nota in enumerate(notas, 1) for j, t in enumerate(sd.quebrar(nota, 74))]
    for k, t in enumerate(linhas):
        f.texto(N_QUADRO, t, (x0, y - (5.0 + 3.8 * k) * mm), alinhar="esquerda")
