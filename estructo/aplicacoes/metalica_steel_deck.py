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
            tuple(x.apoios), round(x.borda, 2))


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
    chapas = [c for c in fc.paginar(o.edificio, x.macro).chapas if c.face == x.numero]
    marcas = {(i.comprimento, i.largura, i.corte): i.marca for i in itens if i.macro == x.macro.nome}
    for c in chapas:
        for anel in (c.contorno, *c.furos):
            f.prim(N_CHAPA, "Polilinha", [q(*p) for p in anel], fechada=True)
    # as vigas, encobertas pela laje
    pinos = {}
    for t in mistas.trechos(o.edificio)[0]:
        if t.macro_id == x.macro.id and t.face == x.numero:
            pinos[t.apoio.id] = pinos.get(t.apoio.id, 0) + t.quantos
    da_viga = {}
    paralelas = {id(a) for a in face.paralelas}
    for a in [*face.donos, *face.paralelas]:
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
        marca = marca_da(c, marcas)
        w, h = _largura(marca, sd.TEXTO_MM) * f.mm / 2 + 0.6 * f.mm, 1.5 * f.mm
        w, h = (w, h) if em_x else (h, w)
        lugares = [q(min(ts) + k * (max(ts) - min(ts)), _s_da_marca(face, c)) for k in (0.5, 0.3, 0.7)]
        onde = min(lugares, key=lambda p: oc.peso((p[0] - w, p[1] - h, p[0] + w, p[1] + h)))
        f.texto(N_MARCA, marca, onde, angulo=0.0 if em_x else math.pi / 2)
        oc.caixa(onde[0] - w, onde[1] - h, onde[0] + w, onde[1] + h)
    # as barras sobre os apoios: uma de cada grupo, com o trecho em que se repetem
    evitar = [0.04 * ls + 12.5 * f.mm, *(a.s for a in face.donos)] + [_s_da_marca(face, c) for c in chapas]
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
        barras.append((a, qa, texto, w, comeca))
    for k, (a, qa, texto, w, comeca) in enumerate(barras):
        # entre as posições possíveis, a do texto mais livre; nas que atravessam as chapas, logo depois de uma junta
        prefere = a.t0 + (a.t1 - a.t0) * (0.30 if k % 2 else 0.42)
        possiveis = np.linspace(0.05, 0.95, 37) * (a.t1 - a.t0) + a.t0 if a.paralela else [j + 2.5 * f.mm for j in juntas if a.t0 < j + 2.5 * f.mm < a.t1] or [prefere]
        meio = min(possiveis, key=lambda t: (round(_ocupacao(f, oc, qa, w, t, comeca), 2) + abs(t - prefere) / (a.t1 - a.t0)))
        p0, p1 = qa(meio, a.s - a.antes), qa(meio, a.s + a.depois)
        f.prim(N_FURO, "Linha", [p0, p1])
        oc.reta(p0, p1)
        onde, angulo, fim = _ao_lado_da_barra(f, qa, w, meio, comeca)
        f.texto(N_MARCA, texto, onde, angulo=angulo)
        oc.caixa(*np.minimum(onde, fim) - 6.0 * f.mm, *np.maximum(onde, fim) + 6.0 * f.mm)
    for a, meia, perfil, t0, t1 in da_viga.values():
        qa = _da_barra(q, a, id(a) in paralelas)
        n = pinos.get(a.id, 0)
        mp.marca_ao_longo(f, oc, f"{a.nome}  {perfil}" + (f"  {n} PINOS" if n else ""), qa(t0, a.s), qa(t1, a.s), meia)
    for c in finas:
        ts = [k[0] for k in c.contorno]
        mv.chamada_livre(f, oc, [marca_da(c, marcas)], q((min(ts) + max(ts)) / 2, _s_da_marca(face, c)))
    # o sentido das nervuras
    c0, c1 = q(lt * 0.93, ls * 0.04), q(lt * 0.93, min(ls * 0.04 + 25.0 * f.mm, ls * 0.4))
    f.prim(N_QUADRO, "Linha", [c0, c1])
    mv.seta_cheia(f, N_QUADRO, c1, c0)
    mv.seta_cheia(f, N_QUADRO, c0, c1)
    bx0, by0, bx1, _by1 = f.caixa()
    vezes = f" ({x.vezes}×)" if x.vezes > 1 else ""
    mv.titulo(f, f"LAJE DE STEEL DECK - {nome.partition(' - ')[2]}{vezes}", (bx0, by0 - 6.0 * f.mm))
    _quadros(f, x, _da_planta(x, itens, chapas, marcas, sum(pinos.values())), giro, tabela, bx1 + 14.0 * f.mm, caixa[3] + 16.0 * f.mm)
    return _documento(f, nome, MONTAGEM, ordem)


def marca_da(c, marcas: dict) -> str:
    cheia = c.area > c.largura * c.comprimento - 1e-6
    return marcas.get((round(c.comprimento, 2), round(c.largura, 2), "Inteira" if c.inteira else "Cortada" if cheia else "Recortada"), "")


def _da_planta(x: al.DaArea, itens, chapas, marcas: dict, pinos: int) -> list:
    """Os itens da lista de material com o que é desta planta: a macro pode ter outras áreas."""
    quantas = Counter(marca_da(c, marcas) for c in chapas)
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
    ss = [k[1] for k in c.contorno]
    livres = sorted({min(ss), max(ss), *(a.s for a in face.donos if min(ss) < a.s < max(ss))})
    s0, s1 = max(zip(livres, livres[1:]), key=lambda k: round(k[1] - k[0], 3))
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
        a, b = np.array(q(*a)), np.array(q(*b))
        d = (b - a) / np.linalg.norm(b - a)
        olha = np.array([-d[1], d[0]])
        for p, s in ((a, 1.0), (b, -1.0)):
            f.prim(mv.N_CORTE, "Linha", [tuple(p), tuple(p + s * d * 4.0 * f.mm)])
            mv.marca_de_vista(f, tuple(p + olha * 4.2 * f.t), tuple(olha), letra)
            c = p + olha * 3.0 * f.mm
            oc.caixa(*c - 5.0 * f.mm, *c + 5.0 * f.mm)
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


def _quadros(f: _Folha, x: al.DaArea, itens, giro: float, tabela, x0: float, y: float) -> None:
    mm = f.mm
    linhas = [[i.marca, str(i.quantidade), i.produto, _mm(i.largura * 1000), _mm(i.comprimento * 1000), i.corte if i.corte != fc.CONECTOR else "-", _dec(i.massa, 1)] for i in itens]
    _d, y = tabela(f, x0, y, "CHAPAS E PINOS", (("MARCA", 16), ("QUANT.", 14), ("PRODUTO", 44), ("LARGURA (mm)", 24), ("COMPRIMENTO (mm)", 32), ("CORTE", 20), ("kg", 18)),
                   linhas, f"TOTAL {_dec(sum(i.massa for i in itens), 1)} kg")
    por: dict[tuple, int] = {}
    for a in x.apoios:
        k = (posicao(x, a), a.phi, a.comprimento)
        por[k] = por.get(k, 0) + a.quantos * x.vezes
    linhas = [[n, f"ø{_bitola(phi)} CA-50", str(k), _mm(c * 100), _dec(k * c, 1), _dec(k * c * math.pi / 4e6 * phi ** 2 * al.ACO, 1)] for (n, phi, c), k in por.items()]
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
