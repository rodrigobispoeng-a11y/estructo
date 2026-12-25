"""Desenhos de fabricação e montagem do edifício metálico (MET.22). Sem Qt.

No padrão dos projetos de estrutura metálica do escritório (pedido do Eng. Rodrigo de 25/12/2026). Montagem: locação dos pilares com as
bases, planta de cada pavimento e elevação de cada eixo, com as marcas e as chamadas dos detalhes. Bases e ligações, em planta e em vista.
Conjuntos: a vista de cima, a elevação e os cortes de cada peça, com as cotas acumuladas. Chapas uma a uma e a lista de material. As peças
vêm de `aco.fabricacao`; documento «estrutura_metalica», pasta «Estrutura metálica» do edifício.

Medidas escritas em mm e níveis em m. As coordenadas do documento são em m de peça; o que sai noutra escala é multiplicado por `k`.
"""
from __future__ import annotations

import math
from collections import Counter
from itertools import pairwise

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    BARRA_MM,
    CHAPAS,
    CONJUNTOS,
    COTA_1,
    COTA_2,
    ESCALA_DA_CHAPA,
    ESCALA_DA_LISTA,
    ESCALA_DO_CORTE,
    ESCALAS_DE_PECA,
    LINHA_MM,
    MESMO_GRUPO,
    N_CHAPA,
    N_CORTE,
    N_EIXO,
    N_FURO,
    N_MARCA,
    N_PERFIL,
    N_QUADRO,
    N_SUBTITULO,
    PECA_ALTA_MM,
    PECA_MM,
    SUBTITULO_MM,
    TRACO_PONTO,
    _de_cima,
    _de_lado,
    _dec,
    _documento,
    _escala,
    _Folha,
    _largura,
    _mm,
    _Obra,
    _tracejar,
    _unicos,
    _vista,
)
from estructo.aplicacoes.metalica_montagem import (
    _bases,
    _eixos,
    _letra,
    _ligacoes,
    _montagem,
)
from estructo.aplicacoes.sapata_desenho import N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import KN_POR_TF


def documentos(edificio, criterios=()) -> tuple[list[dd.DocumentoDesenho], list[str]]:
    """(os desenhos da estrutura metálica, na ordem das folhas, avisos)."""
    f = fb.fabricacao(edificio, criterios)
    if not f.marcas:
        return [], f.avisos
    marcas: dict[str, list] = {}
    for m in (*f.pilares, *f.vigas, *f.barras):
        for x in m.pecas:
            marcas.setdefault(x.elemento_id, []).append((m, x))
    for m in f.trelicas:
        for x in m.pecas:
            for _k, b in x.barras:
                marcas.setdefault(b.id, []).append((m, x))
    o = _Obra(edificio, f, fb.regras(edificio, criterios), marcas, _eixos(edificio, f), criterios)
    docs = [*_montagem(o), *_bases(o), *_ligacoes(o)]
    docs += [_conjunto(o, m, k) for k, m in enumerate((*f.pilares, *f.vigas, *f.barras))]
    docs += [_trelica(o, m, 500 + k) for k, m in enumerate(f.trelicas)]
    docs += [_chapa(o, c, marca, k) for k, (c, marca) in enumerate(f.chapas.items())]
    docs.append(_lista(o))
    return docs, f.avisos


# --- conjuntos --------------------------------------------------------------------------------------------------------
def _cabecalho(f: _Folha, marca: fb.Marca, descricao: str, segunda: str, x0: float, y: float) -> None:
    """«4X (VG1) W 310 × 38,7», com a marca na moldura, e embaixo o aço, a escala e o peso."""
    alto, texto = TITULO_DETALHE_MM, f"{marca.quantidade}X"
    f.texto(N_TITULO, texto, (x0, y), altura_mm=alto, alinhar="esquerda")
    x = x0 + (_largura(texto, alto) + 4.0) * f.mm
    w = _largura(marca.marca, alto) * f.mm
    f.texto(N_TITULO, marca.marca, (x, y), altura_mm=alto, alinhar="esquerda")
    a, b, c = 1.6 * f.mm, (alto / 2 + 1.4) * f.mm, 1.0 * f.mm
    f.prim(N_TITULO, "Polilinha", [(x - a + c, y - b), (x + w + a - c, y - b), (x + w + a, y - b + c), (x + w + a, y + b - c), (x + w + a - c, y + b),
                                   (x - a + c, y + b), (x - a, y + b - c), (x - a, y - b + c)], fechada=True)
    f.texto(N_SUBTITULO, descricao, (x + w + a + 2.0 * f.mm, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    f.texto(N_QUADRO, segunda, (x0, y - 3.6 * f.t), alinhar="esquerda")


def _posicoes(marca: fb.Marca) -> str:
    nomes = Counter(x.nome for x in marca.pecas)
    lista = [f"{k} ({n}X)" if n > 1 else k for k, n in nomes.items()]
    return ", ".join(lista[:12]) + (f" e mais {len(lista) - 12}" if len(lista) > 12 else "")


def _grupos_de_corte(c: fb.Conjunto) -> list[tuple]:
    """[(letra, [posições do corte], partes, furos)]: um corte por grupo diferente de chapas e furos; sem nenhum, um no meio."""
    itens = sorted([((p.caixa[0] + p.caixa[1]) / 2, p, None) for p in c.partes] + [(q.s, None, q) for q in c.furos], key=lambda i: i[0])
    grupos: list[list] = []
    for i in itens:
        if grupos and i[0] - grupos[-1][-1][0] <= MESMO_GRUPO:
            grupos[-1].append(i)
        else:
            grupos.append([i])
    if not grupos:
        return [("A", [c.s0 + 0.62 * (c.s1 - c.s0)], [], [])]
    vistos: dict[tuple, tuple] = {}
    for g in grupos:
        partes, furos = [i[1] for i in g if i[1] is not None], [i[2] for i in g if i[2] is not None]
        chave = (tuple(sorted({(p.prefixo, p.normal, *(round(x) + 0.0 for x in p.caixa[2:])) for p in partes})),
                 tuple(sorted({(q.eixo, round(q.u) + 0.0 if q.eixo == "v" else 0.0, round(q.v) + 0.0 if q.eixo == "u" else 0.0) for q in furos})))
        if chave not in vistos:
            vistos[chave] = (_letra(len(vistos)), [], partes, furos)
        a, b = g[0][0], g[-1][0]
        # a marca do corte por fora do grupo, do lado de dentro da peça
        vistos[chave][1].append(b + 90.0 if (a + b) / 2 < (c.s0 + c.s1) / 2 else a - 90.0)
    return list(vistos.values())


def _conjunto(o: _Obra, marca: fb.Marca, ordem: int):
    c: fb.Conjunto = marca.peca
    p = pf.perfil(c.perfil)
    a, b = c.acabado
    us = [p.b / 2, *(abs(x) for q in c.partes for x in q.caixa[2:4])]
    vs = [p.h / 2, *(abs(x) for q in c.partes for x in q.caixa[4:6])]
    f = _Folha(_escala(ESCALAS_DE_PECA, (b - a, BARRA_MM if c.eixo_a_eixo else PECA_MM), (2 * max(us) + 2 * max(vs), PECA_ALTA_MM)))
    t, esc = f.t, f.escala
    simples = c.eixo_a_eixo
    # a elevação com a origem no centro da ponta; a vista de cima, por cima dela
    f.em(-a / 1000, 0.0)
    _vista(f, c, _de_lado)
    rotulos = {}
    for q in c.partes:
        m = o.f.marca_da_chapa(q)
        rotulos.setdefault((m, round((q.caixa[0] + q.caixa[1]) / 2)), (m, ((q.caixa[0] + q.caixa[1]) / 2, max(q.caixa[4], q.caixa[5]) - 2.0)))
    topo = max(vs)
    alto = f.rotulos(list(rotulos.values()), topo, 2.6, entre=(c.s0, c.s1)) if rotulos else f.p((0, topo))[1]
    cota = (alto - f.p((0, topo))[1]) / t + (3.4 if simples else 1.6)
    if abs(b - a - c.comprimento) > 0.5:
        f.medida((c.s0, topo), (c.s1, topo), (0.0, 1.0), cota)
        cota += 3.4
    f.medida((a, topo), (b, topo), (0.0, 1.0), cota, f"{_mm(b - a)}  {'DE EIXO A EIXO' if simples else 'COMPRIMENTO ACABADO'}")
    cortes = _grupos_de_corte(c)
    fundo = min(-max(vs), -p.h / 2)
    marcas_y = f.p((0, fundo))[1] - 1.2 * t
    for letra, posicoes, _ps, _fs in cortes:
        for s in posicoes:
            _marca_do_corte(f, f.p((s, 0))[0], f.p((0, topo))[1] + 0.4 * t, marcas_y, letra)
    acumuladas = [a, b, c.s0, c.s1, *(x.caixa[0] for x in c.partes if x.prefixo != fb.ENRIJECEDOR),
                  *((x.caixa[0] + x.caixa[1]) / 2 for x in c.partes if x.prefixo == fb.ENRIJECEDOR), *(q.s for q in c.furos if q.eixo == "u"),
                  *(x for r in c.recortes for x in r[:2])]
    baixo = f.acumuladas(acumuladas, fundo, 4.2, a) if not simples else f.p((0, fundo))[1] - 2.0 * t
    # a vista de cima
    if not simples:
        meia = max(us)
        acima = f.p((0, topo))[1] + (cota + 4.0) * t
        dos_furos = [q.s for q in c.furos if q.eixo == "v"]
        y = acima + ((9.0 if dos_furos else 2.0) * t) + meia / 1000
        f.em(-a / 1000, y)
        _vista(f, c, _de_cima)
        if dos_furos:
            f.acumuladas([a, b, *dos_furos], -meia, 0.8, a)
        teto = f.p((0, meia))[1]
        f.texto(N_SUBTITULO, "VISTA DA MESA" if c.elemento == fb.PILAR else "VISTA DE CIMA", (0.0, teto + 1.8 * t), altura_mm=2.4, alinhar="esquerda")
        teto += 3.6 * t
    else:
        teto = f.p((0, topo))[1] + (cota + 3.0) * t
    # os cortes
    ks = esc / ESCALA_DO_CORTE
    x, y1 = 0.0, baixo - 5.0 * t
    for letra, _posicoes_, partes, furos in cortes:
        x = _corte(f, o, c, letra, partes, furos, x, y1, ks) + 9.0 * t
    f.em(0.0, 0.0)
    escala = f"1:{esc}" if esc == ESCALA_DO_CORTE else f"1:{esc}, CORTES 1:{ESCALA_DO_CORTE}"
    peso = f"{_dec(c.peso)} kg/{'conj' if c.partes else 'pç'}"
    funcao = {fb.PILAR: "PILAR", fb.VIGA: "VIGA"}.get(c.elemento, c.funcao.upper())
    _cabecalho(f, marca, c.perfil, f"{funcao}   {c.aco}   ESCALA {escala}   {peso}   TOTAL {_dec(marca.quantidade * c.peso)} kg", 0.0, teto + 6.4 * t)
    notas = [f"PEÇAS: {_posicoes(marca)}"]
    soldas = _soldas(o, c)
    if soldas:
        notas.append("SOLDA DE FILETE EM TODO O CONTORNO: " + "; ".join(soldas))
    if simples:
        notas.append("Comprimento de eixo a eixo; pontas e chapas de nó a definir com a ligação.")
    y0 = f.caixa()[1]
    n = 0
    for nota in notas:
        for linha in sd.quebrar(nota, 90):
            f.texto(N_QUADRO, linha, (0.0, y0 - (2.0 + 1.8 * n) * t), alinhar="esquerda")
            n += 1
    return _documento(f, marca.marca, CONJUNTOS, 1000 + ordem, marca=marca.marca, elemento_id=c.elemento_id, pecas=[x.nome for x in marca.pecas],
                      quantidade=marca.quantidade, peso=round(c.peso, 3))


def _soldas(o: _Obra, c: fb.Conjunto) -> list[str]:
    p, pernas = pf.perfil(c.perfil), {}
    for q in c.partes:
        outra = {fb.BASE: p.tf, fb.DE_TOPO: p.tf, fb.ENRIJECEDOR: p.tf}.get(q.prefixo, p.tw)
        pernas[o.f.marca_da_chapa(q)] = fb.lg.perna_minima(min(q.chapa.t, outra))
    return [f"{m} {_mm(v)} mm" for m, v in sorted(pernas.items())]


def _marca_do_corte(f: _Folha, x: float, y1: float, y0: float, letra: str) -> None:
    t = f.t
    for y, s in ((y1, 1.0), (y0, -1.0)):
        f.prim(N_CORTE, "Linha", [(x, y), (x, y + s * 1.6 * t)])
    f.prim(N_CORTE, "Polilinha", [(x, y0 - 1.6 * t), (x - 1.2 * t, y0 - 1.1 * t), (x - 1.2 * t, y0 - 2.1 * t)], fechada=True)
    f.texto(N_CORTE, letra, (x + 1.2 * t, y0 - 1.2 * t), altura_mm=sd.LETRA_CORTE_MM)


def _corte(f: _Folha, o: _Obra, c: fb.Conjunto, letra: str, partes, furos, x: float, y1: float, k: float) -> float:
    """O corte com as chapas e os furos do grupo; devolve a borda direita (m)."""
    t = f.t
    p = pf.perfil(c.perfil)
    f.texto(N_SUBTITULO, f"CORTE {letra}-{letra}", (x, y1), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    u0, u1 = min([-p.b / 2, *(q.caixa[2] for q in partes)]), max([p.b / 2, *(q.caixa[3] for q in partes)])
    v0, v1 = min([-p.h / 2, *(q.caixa[4] for q in partes)]), max([p.h / 2, *(q.caixa[5] for q in partes)])
    de_frente = [q for q in partes if q.normal == 0 and q.furos]
    marcas = {}
    for q in partes:
        m = o.f.marca_da_chapa(q)
        marcas.setdefault(m, (m, (min(max((q.caixa[2] + q.caixa[3]) / 2, u0), u1), q.caixa[4] + 0.2 * (q.caixa[5] - q.caixa[4]))))
    esquerda = x + (COTA_2 + 4.6) * t
    frente = de_frente[0] if de_frente else None
    da_frente = frente.furos if frente is not None else ()
    us, vs = [y.u for y in (*da_frente, *furos) if y.eixo in "sv"], [y.v for y in (*da_frente, *furos) if y.eixo in "su"]
    f.em(esquerda - u0 * k / 1000, y1 - (COTA_2 + 3.0 if us else COTA_1 + 2.6) * t - v1 * k / 1000, k)
    f.anel(N_PERFIL, [(1000 * u, 1000 * v) for u, v in pf.contorno(p)])
    if pf.vazio(p):
        f.anel(N_PERFIL, [(1000 * u, 1000 * v) for u, v in pf.vazio(p)])
    feitas = set()
    for q in partes:
        forma = tuple(round(v) for v in q.caixa[2:])
        if forma in feitas:
            continue
        feitas.add(forma)
        chapa = q.chapa
        if q.normal == 0:
            f.anel(N_CHAPA, [(q.caixa[2] + a, q.caixa[4] + b) for a, b in chapa.contorno])
        else:
            a0, a1, b0, b1 = q.caixa[2:]
            f.anel(N_CHAPA, [(a0, b0), (a1, b0), (a1, b1), (a0, b1)])
        for y in q.furos:
            if y.eixo == "s":
                f.furo((y.u, y.v), y.d)
    for y in furos:
        if y.eixo == "v":
            lado = math.copysign(p.h / 2 - p.tf / 2, y.v)
            f.reta(N_FURO, (y.u, lado - 1.8 * p.tf), (y.u, lado + 1.8 * p.tf))
        elif y.eixo == "u":
            f.reta(N_FURO, (-2.5 * p.tw, y.v), (2.5 * p.tw, y.v))
    alto, baixo = v1, v0
    fora_u = (frente.caixa[2], frente.caixa[3]) if frente is not None else (-p.b / 2, p.b / 2)
    fora_v = (frente.caixa[4], frente.caixa[5]) if frente is not None else (-p.h / 2, p.h / 2)
    longe = 2.6 if us and f.cadeia([*fora_u, *us], lambda v: (v, alto), (0.0, 1.0), COTA_1 - 1) else 0.0
    f.medida((fora_u[0], alto), (fora_u[1], alto), (0.0, 1.0), COTA_2 - 0.6 if us else COTA_1 - 1)
    if vs:
        f.cadeia([*fora_v, *vs], lambda v: (u0, v), (-1.0, 0.0), COTA_1 - 1 + longe)
    f.medida((u0, fora_v[0]), (u0, fora_v[1]), (-1.0, 0.0), (COTA_2 - 0.6 if vs else COTA_1 - 1) + longe)
    if marcas:
        f.rotulos(list(marcas.values()), baixo, 3.0, -1.0)
        for q in partes:                                     # a chapa simples fora do eixo da peça
            if q.prefixo == fb.DE_LIGACAO and q.normal in (1, 2):
                j = 2 if q.normal == 1 else 4
                face = min(q.caixa[j:j + 2], key=abs)
                f.texto(N_QUADRO, f"{o.f.marca_da_chapa(q)}: face a {_mm(abs(face))} mm do eixo", (esquerda, f.p((0, baixo))[1] - 6.6 * t), alinhar="esquerda")
                break
    direita = f.p((u1, 0))[0]
    f.k = 1.0
    return max(direita, x + _largura(f"CORTE {letra}-{letra}", SUBTITULO_MM) * f.mm)


# --- treliças ---------------------------------------------------------------------------------------------------------
def _trelica(o: _Obra, marca: fb.Marca, ordem: int):
    """A tesoura ou o pilar treliçado no plano dele: as barras com o número da posição e o quadro ao lado."""
    x: fb.Trelica = marca.peca
    pontos = [p for _k, b in x.barras for p in (b.inicio, b.fim)]
    a, b = max(((p, q) for p in pontos for q in pontos), key=lambda c: math.dist(c[0][:2], c[1][:2]))
    n = math.dist(a[:2], b[:2])
    d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n) if n > 0.05 else (1.0, 0.0)
    if d[0] < -1e-9 or abs(d[0]) < 1e-9 and d[1] < 0:
        d = (-d[0], -d[1])
    ref = min(p[0] * d[0] + p[1] * d[1] for p in pontos)
    z0 = min(p[2] for p in pontos)

    def plano(p):
        return p[0] * d[0] + p[1] * d[1] - ref, p[2] - z0
    qs = [plano(p) for p in pontos]
    L, H = max(q[0] for q in qs), max(q[1] for q in qs)
    f = _Folha(_escala(ESCALAS_DE_PECA, (1000 * L, PECA_MM), (1000 * H, 300.0)))
    t = f.t
    grupos: dict[tuple, list] = {}
    for chave, barra in sorted(x.barras, key=lambda i: _ordem_da_barra(i[0])):
        grupos.setdefault((barra.funcao, barra.perfil, round(barra.comprimento, 3)), []).append((chave, barra))
    numero = {id(q[1]): i for i, (_c, lista) in enumerate(grupos.items(), 1) for q in lista}
    ja = set()
    for _chave, barra in x.barras:
        p = pf.perfil(barra.perfil)
        largura, altura = (p.b, p.h)
        (x0, y0), (x1, y1) = plano(barra.inicio), plano(barra.fim)
        c = math.dist((x0, y0), (x1, y1))
        chapa = tuple(sorted(tuple(round(v, 2) for v in q) for q in ((x0, y0), (x1, y1))))
        if c < 0.05 or chapa in ja:                          # a do banzo de trás do pilar de quatro banzos
            continue
        ja.add(chapa)
        _s, eu, ev = bm.eixos_locais(barra.inicio, barra.fim, barra.angulo)
        nx, ny = -(y1 - y0) / c, (x1 - x0) / c
        meia = (abs((eu[0] * d[0] + eu[1] * d[1]) * nx + eu[2] * ny) * largura + abs((ev[0] * d[0] + ev[1] * d[1]) * nx + ev[2] * ny) * altura) / 2000
        for w in (-meia, meia):
            f.prim(N_PERFIL, "Linha", [(x0 + nx * w, y0 + ny * w), (x1 + nx * w, y1 + ny * w)])
        _tracejar(f, N_EIXO, (x0, y0), (x1, y1), TRACO_PONTO)
        m = ((x0 + x1) / 2, (y0 + y1) / 2)
        fora = (meia + 1.9 * t) * (1 if ny >= 0 else -1) * (-1 if barra.funcao == "Banzo inferior" else 1)
        centro = (m[0] + nx * fora, m[1] + ny * fora)
        f.prim(N_MARCA, "Círculo", [centro], raio=1.3 * t)
        f.texto(N_MARCA, str(numero[id(barra)]), centro)
    baixo, alto = min(q[1] for q in qs), H
    nos = _unicos((plano(p)[0] for _k, b in x.barras if b.funcao in ("Montante", "Diagonal") for p in (b.inicio, b.fim)), 0.02) or [0.0, L]
    y = baixo - 5.0 * t
    if L > 1.0:
        for p, q in pairwise(nos):
            f.cota((p, y), (q, y), (0.0, -1.0), 2.0 * t, 0.0, texto=_mm(1000 * (q - p)))
        f.cota((0.0, y), (L, y), (0.0, -1.0), 5.2 * t, 0.0, texto=_mm(1000 * L))
    else:
        f.cota((0.0, y), (L, y), (0.0, -1.0), 2.0 * t, 0.0, texto=_mm(1000 * L))
        alturas = _unicos((plano(p)[1] for _k, b in x.barras if b.funcao == "Montante" for p in (b.inicio, b.fim)), 0.02)
        for p, q in zip([0.0, *alturas], alturas):
            if q - p > 0.02:
                f.cota((L + 4 * t, p), (L + 4 * t, q), (1.0, 0.0), 2.0 * t, 0.0, texto=_mm(1000 * (q - p)))
    f.cota((-3.0 * t, baixo), (-3.0 * t, alto), (-1.0, 0.0), 3.0 * t, 0.0, texto=_mm(1000 * (alto - baixo)))
    _x, yc, *_ = f.caixa()
    linhas = []
    for i, ((funcao, perfil, comprimento), lista) in enumerate(grupos.items(), 1):
        peso = pf.perfil(perfil).massa * comprimento
        linhas.append([str(i), str(len(lista)), funcao, perfil, _mm(1000 * comprimento), _dec(peso), _dec(peso * len(lista))])
    x0 = f.caixa()[0]
    _tabela(f, x0, yc - 5.0 * t, f"POSIÇÕES DE UMA {marca.marca}", (("POS.", 12), ("QUANT.", 16), ("BARRA", 34), ("PERFIL", 52), ("EIXO A EIXO (mm)", 34),
                                                              ("kg/un.", 20), ("kg", 20)), linhas)
    y0 = f.caixa()[1]
    f.texto(N_QUADRO, "Comprimentos de eixo a eixo, sem o desconto dos encontros e sem as chapas de nó. Solda de filete em todo o contorno dos encontros.",
            (x0, y0 - 2.0 * t), alinhar="esquerda")
    topo = f.caixa()[3]
    _cabecalho(f, marca, x.tipo, f"ESCALA 1:{f.escala}   {_dec(x.peso)} kg/conj   TOTAL {_dec(marca.quantidade * x.peso)} kg", x0, topo + 7.0 * t)
    return _documento(f, marca.marca, CONJUNTOS, 1000 + ordem, marca=marca.marca, pecas=[y.nome for y in marca.pecas], quantidade=marca.quantidade,
                      peso=round(x.peso, 3))


def _ordem_da_barra(chave: str) -> tuple:
    letras = chave.rstrip("0123456789.")
    ordem = ("BS", "BI", "BZ", "M", "T", "D")
    resto = chave[len(letras):].split(".")[0]
    return next((k for k, o in enumerate(ordem) if letras.startswith(o)), 9), letras, int(resto or 0)


# --- chapas e lista ---------------------------------------------------------------------------------------------------
def _chapa(o: _Obra, c: fb.Chapa, marca: str, ordem: int):
    f = _Folha(ESCALA_DA_CHAPA if max(c.largura, c.altura) > 250 else 5)
    t, n = f.t, o.f.quantas[c]
    f.em(0.0, 0.0)
    f.anel(N_CHAPA, c.contorno)
    for x, y, d in c.furos:
        f.furo((x, y), d)
    xs, ys = _unicos(x for x, _y, _d in c.furos), _unicos(y for _x, y, _d in c.furos)
    longe = 0.0
    if xs:
        longe = 2.6 * f.cadeia([0.0, *xs, c.largura], lambda v: (v, 0.0), (0.0, -1.0), COTA_1 - 1)
        f.cadeia([0.0, *ys, c.altura], lambda v: (0.0, v), (-1.0, 0.0), COTA_1 - 1 + longe)
    f.medida((0.0, 0.0), (c.largura, 0.0), (0.0, -1.0), COTA_2 if xs else COTA_1 - 1)
    f.medida((0.0, 0.0), (0.0, c.altura), (-1.0, 0.0), COTA_2 + longe if xs else COTA_1 - 1)
    furos = "; ".join(f"{q}ø{_mm(d)}" for d, q in Counter(d for *_p, d in c.furos).items())
    if c.chanfros:
        furos = "; ".join(x for x in (furos, f"chanfro {_mm(fb.CHANFRO)} × {_mm(fb.CHANFRO)}") if x)
    x0 = f.caixa()[0]
    y = f.p((0, c.altura))[1]
    if furos:
        f.texto(N_FURO, furos, (x0, y + 1.8 * t), alinhar="esquerda")
        y += 2.4 * t
    m = fb.Marca(marca, c, [None] * n)
    _cabecalho(f, m, f"Ch {_mm(c.largura)} × {_mm(c.altura)} × {_mm(c.t)}", f"{c.aco}   ESCALA 1:{f.escala}   {_dec(c.peso)} kg/pç", x0, y + 6.4 * t)
    return _documento(f, f"Chapa {marca}", CHAPAS, 2000 + ordem, marca=marca, quantidade=n, peso=round(c.peso, 3))


def _tabela(f: _Folha, x0: float, y0: float, titulo: str, colunas, linhas, total: str = "") -> tuple[float, float]:
    """Quadro com título; a primeira coluna e as de texto à esquerda, os números no meio. Devolve (direita, fundo)."""
    mm = f.mm
    larguras = [max(w, 4.0 + max(_largura(str(x), sd.TEXTO_MM) for x in (nome, *(linha[i] for linha in linhas)))) * mm for i, (nome, w) in enumerate(colunas)]
    f.texto(N_SUBTITULO, titulo, (x0, y0), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    topo = y0 - 3.5 * mm
    xs = [x0]
    for w in larguras:
        xs.append(xs[-1] + w)
    ys = [topo - LINHA_MM * mm * k for k in range(len(linhas) + 2)]
    for y in ys:
        f.prim(N_QUADRO, "Linha", [(x0, y), (xs[-1], y)])
    for x in xs:
        f.prim(N_QUADRO, "Linha", [(x, topo), (x, ys[-1])])
    for k, linha in enumerate([[nome for nome, _w in colunas], *linhas]):
        meio = (ys[k] + ys[k + 1]) / 2
        for i, texto in enumerate(linha):
            if texto:
                f.texto(N_QUADRO, str(texto), ((xs[i] + xs[i + 1]) / 2, meio))
    fundo = ys[-1]
    if total:
        f.texto(N_QUADRO, total, (xs[-1], fundo - 3.0 * mm), alinhar="direita")
        fundo -= 5.0 * mm
    return xs[-1], fundo


def _lista(o: _Obra):
    f = _Folha(ESCALA_DA_LISTA)
    fab, mm = o.f, f.mm
    entre = 12.0 * mm
    # peças
    linhas, total = [], 0.0
    for m in fab.marcas:
        x = m.peca
        total += x.peso * m.quantidade
        if x.elemento == fb.TRELICA:
            linhas.append([m.marca, str(m.quantidade), x.tipo, "ver o conjunto", "", _dec(x.peso), _dec(x.peso * m.quantidade)])
            continue
        a, b = x.acabado
        funcao = x.elemento if x.elemento != fb.BARRA else x.funcao
        linhas.append([m.marca, str(m.quantidade), funcao, x.perfil, _mm(b - a) + ("*" if x.eixo_a_eixo else ""), _dec(x.peso), _dec(x.peso * m.quantidade)])
    d1, y1 = _tabela(f, 0.0, 0.0, "LISTA DE PEÇAS", (("MARCA", 16), ("QUANT.", 16), ("PEÇA", 32), ("PERFIL", 48), ("COMPRIMENTO (mm)", 34), ("kg/un.", 20), ("kg", 22)),
                    linhas, f"PESO DAS PEÇAS {_dec(total)} kg")
    if any(x[4].endswith("*") for x in linhas) or fab.trelicas:
        f.texto(N_QUADRO, "* comprimento de eixo a eixo", (0.0, y1 + 2.0 * mm), alinhar="esquerda")
    # perfis
    por: dict[tuple, list[float]] = {}

    def somar(perfil: str, aco: str, metros: float) -> None:
        v = por.setdefault((aco, perfil), [0.0])
        v[0] += metros
    for m in fab.marcas:
        for x in m.pecas:
            if x.elemento == fb.TRELICA:
                for _k, b in x.barras:
                    somar(b.perfil, fb._aco_do_perfil(o.edificio, o.criterios, b.perfil), b.comprimento)
            else:
                somar(x.perfil, x.aco, x.comprimento / 1000)
    linhas, soma, area = [], 0.0, 0.0
    for (aco, perfil), (metros,) in sorted(por.items(), key=lambda i: (i[0][0], pf.perfil(i[0][1]).familia, i[0][1])):
        massa, pele = pf.perfil(perfil).massa, fb.perimetro(perfil)
        soma, area = soma + massa * metros, area + pele * metros
        linhas.append([aco, perfil, _dec(metros), _dec(massa, 1), _dec(massa * metros), _dec(pele * metros)])
    x2 = d1 + entre
    d2, y2 = _tabela(f, x2, 0.0, "RESUMO DOS PERFIS", (("AÇO", 40), ("PERFIL", 48), ("TOTAL (m)", 22), ("kg/m", 16), ("kg", 22), ("PINTURA (m²)", 26)), linhas,
                    f"PERFIS {_dec(soma)} kg; PINTURA {_dec(area)} m²")
    # chapas
    linhas, das_chapas, das_faces = [], 0.0, 0.0
    for c, marca in fab.chapas.items():
        n = fab.quantas[c]
        das_chapas, das_faces = das_chapas + n * c.peso, das_faces + n * c.pintura
        linhas.append([marca, str(n), f"Ch {_mm(c.largura)} × {_mm(c.altura)} × {_mm(c.t)}", c.aco, _dec(c.peso), _dec(n * c.peso)])
    if linhas:
        _d, y2 = _tabela(f, x2, y2 - 9.0 * mm, "LISTA DE CHAPAS", (("MARCA", 16), ("QUANT.", 16), ("CHAPA", 52), ("AÇO", 34), ("kg/un.", 20), ("kg", 22)), linhas,
                         f"CHAPAS {_dec(das_chapas)} kg; PINTURA {_dec(das_faces)} m²")
    # parafusos e furos
    x3 = max(d2, f.caixa()[2]) + entre
    linhas = [["Chumbador" if aco == fb.CHUMBADOR and "mm" in l else "Parafuso com porca e arruela", f"ø{d}", l, aco, str(n)]
              for (d, l, aco), n in sorted(fab.parafusos.items(), key=lambda i: ("mm" in i[0][1], i[0])) if n > 0]
    y3 = 0.0
    if linhas:
        _d, y3 = _tabela(f, x3, 0.0, "PARAFUSOS E CHUMBADORES", (("ITEM", 48), ("DIÂMETRO", 20), ("COMPRIMENTO", 26), ("AÇO", 30), ("QUANT.", 16)), linhas)
        usados = [k for k in fb.PARAFUSOS if any(k == d for d, _l, _a in fab.parafusos)]
        _d, y3 = _tabela(f, x3, y3 - 9.0 * mm, "FUROS", (("PARAFUSO", 24), ("FURO (mm)", 22)), [[f"ø{k}", f"ø{_mm(fb.PARAFUSOS[k][1])}"] for k in usados])
        if any("mm" in l for _d1, l, _a in fab.parafusos):
            y3 -= 3.0 * mm
            f.texto(N_QUADRO, f"Chumbador: comprimento de corte, com o gancho; embutimento de {_mm(o.r.embutimento)} mm.", (x3, y3), alinhar="esquerda")
    y3 -= 9.0 * mm
    f.texto(N_SUBTITULO, "NOTAS", (x3, y3), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    r = o.r
    notas = ("Medidas em mm e níveis em m; conferir medidas, níveis e locação na obra antes de fabricar.",
             f"Perfis no aço de cada quadro; chapas {r.aco_chapas}; parafusos {r.classe}; chumbadores {fb.CHUMBADOR}.",
             "Solda com eletrodo E70XX; filete com a perna indicada em cada peça, em todo o contorno do encontro.",
             "Espaçamentos e distâncias dos furos às bordas pela NBR 8800:2024, 6.3.9 e 6.3.11.",
             "Ligações e bases típicas, montadas pelos critérios, sem verificação da resistência.",
             "O peso é o do material líquido, sem perdas, parafusos e solda.")
    n = 0
    for k, nota in enumerate(notas, 1):
        for j, linha in enumerate(sd.quebrar(nota, 74)):
            f.texto(N_QUADRO, (f"{k}. " if j == 0 else "    ") + linha, (x3, y3 - (5.0 + 3.8 * n) * mm), alinhar="esquerda")
            n += 1
    f.sublinhado("LISTA DE MATERIAL", (0.0, 12.0 * mm), "", TITULO_DETALHE_MM, N_TITULO)
    f.texto(N_SUBTITULO, f"PESO TOTAL {_dec(fab.peso)} kg ({_dec(fab.peso * 9.80665 / 1000 / KN_POR_TF, 2)} tf)", (75.0 * mm, 12.0 * mm), altura_mm=SUBTITULO_MM,
            alinhar="esquerda")
    return _documento(f, "Lista de material", CHAPAS, 1999)
