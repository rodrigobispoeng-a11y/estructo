"""Montagem da estrutura metálica (MET.22): locação dos pilares, plantas, elevações dos eixos, bases e ligações. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    ESCALA_DA_LIGACAO,
    ESCALAS_DE_PLANTA,
    LIGACOES,
    MONTAGEM,
    N_CHAPA,
    N_CHUMBADOR,
    N_CONCRETO,
    N_CORTE,
    N_EIXO,
    N_FURO,
    N_MARCA,
    N_PERFIL,
    N_QUADRO,
    N_SUBTITULO,
    PERTO_DO_EIXO,
    PLANTA_MM,
    QUEBRA,
    TRACO_PONTO,
    _arestas,
    _caixa_da_parte,
    _documento,
    _escala,
    _Folha,
    _largura,
    _mm,
    _nivel,
    _Obra,
    _sem_repetir,
    _tracejar,
    _unicos,
)
from estructo.aplicacoes.sapata_desenho import N_COTA, N_TITULO
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf


# --- montagem ---------------------------------------------------------------------------------------------------------
def _eixos(edificio, f: fb.Fabricacao) -> list[tuple]:
    """Os eixos retos do edifício; sem eles, os alinhamentos dos pilares: números na direção de x, letras na de y."""
    saida = []
    for e in edificio.eixos:
        if len(e.pontos) == 2 and math.dist(*e.pontos) > 0.1:
            (x0, y0), (x1, y1) = e.pontos
            n = math.dist(*e.pontos)
            saida.append((e.nome, (x0, y0), ((x1 - x0) / n, (y1 - y0) / n)))
    if saida:
        return saida
    centros = [x.origem[0] for m in f.pilares for x in m.pecas] or \
        [p for m in f.vigas for x in m.pecas for p in (x.ponto(x.s0, 0, 0), x.ponto(x.s1, 0, 0))]
    for k, direcao in ((0, (0.0, 1.0)), (1, (1.0, 0.0))):
        for n, v in enumerate(_unicos((c[k] / 1000 for c in centros), 0.10)):
            nome = str(n + 1) if k == 0 else _letra(n)
            saida.append((nome, (v, 0.0) if k == 0 else (0.0, v), direcao))
    return saida


def _letra(n: int) -> str:
    return (_letra(n // 26 - 1) if n >= 26 else "") + chr(65 + n % 26)


def _desenhar_eixos(f: _Folha, eixos, caixa) -> tuple:
    """As linhas traço-ponto com a bolha nas pontas e as cotas entre os paralelos. Devolve a caixa ocupada."""
    x0, y0, x1, y1 = caixa
    folga, r = 7.2 * f.t, 1.7 * f.t
    por_direcao: dict[str, list] = {}
    for nome, (px, py), (dx, dy) in eixos:
        # o trecho do eixo dentro da caixa folgada
        ts = [((q - o) / d) for o, d, lados in ((px, dx, (x0 - folga, x1 + folga)), (py, dy, (y0 - folga, y1 + folga))) if abs(d) > 1e-6 for q in lados]
        ts.sort()
        a, b = (ts[0], ts[-1]) if len(ts) == 2 else (ts[1], ts[2])
        p, q = (px + dx * a, py + dy * a), (px + dx * b, py + dy * b)
        _tracejar(f, N_EIXO, p, q, TRACO_PONTO)
        for w, s in ((p, -1.0), (q, 1.0)):
            c = (w[0] + s * dx * r, w[1] + s * dy * r)
            f.prim(N_EIXO, "Círculo", [c], raio=r)
            f.texto(N_EIXO, nome, c, altura_mm=2.5)
        if abs(dx) < 1e-6:
            por_direcao.setdefault("v", []).append(px)
        elif abs(dy) < 1e-6:
            por_direcao.setdefault("h", []).append(py)
    for chave, valores in por_direcao.items():
        vs = _unicos(valores, 0.01)
        if chave == "v":
            ponto, lado = (lambda v: (v, y1)), (0.0, 1.0)
        else:
            ponto, lado = (lambda v: (x0, v)), (-1.0, 0.0)
        for a, b in pairwise(vs):
            f.cota(ponto(a), ponto(b), lado, 3.2 * f.t, 0.0, texto=_mm(1000 * (b - a)))
        if len(vs) > 2:
            f.cota(ponto(vs[0]), ponto(vs[-1]), lado, 5.6 * f.t, 0.0, texto=" ")
            q = ponto(_no_vao((vs[0] + vs[-1]) / 2, vs))
            f.texto(N_COTA, _mm(1000 * (vs[-1] - vs[0])), (q[0] + lado[0] * 6.5 * f.t, q[1] + lado[1] * 6.5 * f.t), angulo=math.pi / 2 if lado[0] else 0.0)
    return x0 - folga - 2 * r, y0 - folga - 2 * r, x1 + folga + 2 * r, y1 + folga + 2 * r


def _no_vao(x: float, linhas) -> float:
    """`x`, ou o meio do vão ao lado quando ele cai em cima de uma das linhas."""
    vs = sorted(linhas)
    perto = min(range(len(vs)), key=lambda k: abs(vs[k] - x))
    if abs(vs[perto] - x) > 0.25 * min(b - a for a, b in pairwise(vs)):
        return x
    return (vs[perto - 1] + vs[perto]) / 2 if perto else (vs[0] + vs[1]) / 2


def _montagem(o: _Obra) -> list:
    docs = []
    if o.f.pilares:
        docs.append(_locacao(o))
    for k, pav in enumerate(sorted(o.edificio.pavimentos, key=lambda p: p.cota)):
        docs += _plantas(o, pav, 10 + 2 * k)
    docs += _elevacoes(o)
    return docs


def _caixa_em_planta(pontos) -> tuple:
    xs, ys = zip(*pontos)
    return min(xs), min(ys), max(xs), max(ys)


def _titulo_da_montagem(f: _Folha, texto: str, caixa, notas=()) -> None:
    x0, y0, *_ = f.caixa()
    y = y0 - 4.0 * f.t
    f.sublinhado(texto, (x0, y), f"1:{f.escala}", TITULO_DETALHE_MM, N_TITULO)
    for n, nota in enumerate(notas):
        f.texto(N_QUADRO, nota, (x0, y - (5.4 + 1.7 * n) * f.t), alinhar="esquerda")


def _secao_em_planta(f: _Folha, c: fb.Conjunto, ampliar: float = 1.0) -> None:
    p = pf.perfil(c.perfil)
    f.prim(N_PERFIL, "Polilinha", [tuple(q / 1000 for q in c.ponto(c.s0, 1000 * ampliar * u, 1000 * ampliar * v)[:2]) for u, v in pf.contorno(p)],
           fechada=True)


def _primeiro(o: _Obra) -> list[tuple]:
    """(marca, peça) do trecho de baixo de cada pilar."""
    saida = {}
    for m in o.f.pilares:
        for x in m.pecas:
            if any(p.prefixo == fb.BASE for p in x.partes):
                saida[x.elemento_id] = (m, x)
    return list(saida.values())


def _numero_da_base(o: _Obra, x: fb.Conjunto) -> str:
    base = next(p for p in x.partes if p.prefixo == fb.BASE)
    return f"BASE {o.f.bases[(x.perfil, base.chapa.forma)]:02d}"


def _locacao(o: _Obra):
    pilares = _primeiro(o)
    centros = [(x.origem[0][0] / 1000, x.origem[0][1] / 1000) for _m, x in pilares]
    caixa = _caixa_em_planta(centros)
    f = _Folha(_escala(ESCALAS_DE_PLANTA, (1000 * (caixa[2] - caixa[0]), PLANTA_MM[0]), (1000 * (caixa[3] - caixa[1]), PLANTA_MM[1])))
    folga = 2.6 * f.t
    caixa = (caixa[0] - folga, caixa[1] - folga, caixa[2] + folga, caixa[3] + folga)
    _desenhar_eixos(f, o.eixos, caixa)
    for (m, x), (cx, cy) in zip(pilares, centros):
        base = next(p for p in x.partes if p.prefixo == fb.BASE)
        s0, _s1, u0, u1, v0, v1 = base.caixa
        f.prim(N_CHAPA, "Polilinha", [tuple(q / 1000 for q in x.ponto(s0, u, v)[:2]) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], fechada=True)
        _secao_em_planta(f, x)
        meia = max(abs(q) for q in base.caixa[2:]) / 1000
        f.texto(N_MARCA, m.marca, (cx + meia + 0.6 * f.t, cy + meia + 1.5 * f.t), altura_mm=2.5, alinhar="esquerda")
        f.texto(N_QUADRO, _numero_da_base(o, x), (cx + meia + 0.6 * f.t, cy - meia - 1.2 * f.t), alinhar="esquerda")
    _titulo_da_montagem(f, "PLANTA DE LOCAÇÃO DOS PILARES", caixa, ("Medidas em mm.", "PL: marca do pilar na lista de material. BASE: ver o detalhe das bases."))
    return _documento(f, "Locação dos pilares", MONTAGEM, 0)


def _texto_ao_longo(f: _Folha, nivel: int, texto: str, a, b, acima: float = 1.0, altura: float = sd.TEXTO_MM, em_que: float = 0.5) -> None:
    """No meio da linha a–b, do lado de cima, no sentido de leitura."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx < -1e-9 or abs(dx) <= 1e-9 and dy < 0:
        a, b, dx, dy, em_que = b, a, -dx, -dy, 1.0 - em_que
    n = math.hypot(dx, dy) or 1.0
    m = (a[0] + dx * em_que - dy / n * acima, a[1] + dy * em_que + dx / n * acima)
    f.texto(nivel, texto, m, altura_mm=altura, angulo=math.atan2(dy, dx))


def _plantas(o: _Obra, pav, ordem: int) -> list:
    """A planta das vigas do pavimento e, com barras em cima dele, a da cobertura."""
    ids = {v.id for v in pav.vigas}
    vigas = [(m, x) for m in o.f.vigas for x in m.pecas if x.elemento_id in ids]
    cotas = _unicos((x.origem[0][2] for _m, x in vigas), 500.0)
    if len(cotas) > 1:                             # o pavimento repetido: uma repetição
        vigas = [(m, x) for m, x in vigas if x.origem[0][2] - cotas[0] < 500.0]
    barras = [b for b in o.edificio.barras_metalicas if b.id in o.marcas and bm.pavimento_da_barra(o.edificio, b) == pav.id
              and math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) > 0.5]
    # os contraventamentos verticais saem nas elevações
    barras = [b for b in barras if o.marcas[b.id][0][0].peca.elemento == fb.TRELICA or not _em_plano_vertical(b)]
    return [_planta(o, pav, *x) for x in ((vigas, [], "PLANTA DE MONTAGEM", ordem), ([], barras, "PLANTA DA COBERTURA", ordem + 1)) if x[0] or x[1]]


def _planta(o: _Obra, pav, vigas, barras, titulo: str, ordem: int):
    """Vigas, pilares e barras do pavimento, com as marcas e as chamadas das ligações."""
    nivel = pav.cota * 1000
    cortados = [(m, x) for m in o.f.pilares for x in m.pecas if x.origem[0][2] + x.acabado[0] - 100 < nivel <= x.origem[0][2] + x.acabado[1] + 100]
    pontos = [tuple(c / 1000 for c in x.ponto(s, 0, 0)[:2]) for _m, x in vigas for s in (x.s0, x.s1)] + \
             [p[:2] for b in barras for p in (b.inicio, b.fim)] + [(x.origem[0][0] / 1000, x.origem[0][1] / 1000) for _m, x in cortados]
    caixa = _caixa_em_planta(pontos)
    f = _Folha(_escala(ESCALAS_DE_PLANTA, (1000 * (caixa[2] - caixa[0]), PLANTA_MM[0]), (1000 * (caixa[3] - caixa[1]), PLANTA_MM[1])))
    folga = 2.6 * f.t
    caixa = (caixa[0] - folga, caixa[1] - folga, caixa[2] + folga, caixa[3] + folga)
    _desenhar_eixos(f, o.eixos, caixa)
    vistos = set()
    for _m, x in cortados:
        if x.elemento_id not in vistos:
            vistos.add(x.elemento_id)
            _secao_em_planta(f, x)
    for m, x in vigas:
        p = pf.perfil(x.perfil)
        a, b = x.acabado
        for u in (-p.b / 2, p.b / 2):
            f.prim(N_PERFIL, "Linha", [tuple(c / 1000 for c in x.ponto(s, u, 0)[:2]) for s in (a, b)])
        for s in (a, b):
            f.prim(N_PERFIL, "Linha", [tuple(c / 1000 for c in x.ponto(s, u, 0)[:2]) for u in (-p.b / 2, p.b / 2)])
        q0, q1 = (tuple(c / 1000 for c in x.ponto(s, 0, 0)[:2]) for s in (a, b))
        texto = f"{m.marca}  {x.perfil}"
        if _largura(texto, sd.TEXTO_MM) * f.mm > 0.9 * math.dist(q0, q1):
            texto = m.marca
        n = math.dist(q0, q1)
        chegam = [s for _m, y in vigas if y is not x for q in y.acabado for s, u in [_na_reta(q0, q1, [c / 1000 for c in y.ponto(q, 0, 0)[:2]])]
                  if abs(u) < 0.3 and 0.0 < s < n]
        _texto_ao_longo(f, N_MARCA, texto, q0, q1, p.b / 2000 + 1.0 * f.t,
                        em_que=_livre(f, chegam, n, 0.5, _largura(texto, sd.TEXTO_MM) / 2 * f.mm + f.t))
    _barras_em_planta(f, o, barras)
    ids_das_pecas = {x.elemento_id for _m, x in vigas}
    zs = [x.origem[0][2] for _m, x in vigas]
    chamadas = set()
    for lig in o.f.ligacoes:
        if lig.viga_id not in ids_das_pecas or not zs or not min(zs) - 1500 < lig.ponto[2] < max(zs) + 1500:
            continue
        n, (dx, dy) = o.f.detalhes[lig.forma], lig.direcao
        c = (lig.ponto[0] / 1000 + dx * 5.0 * f.t + dy * 2.6 * f.t, lig.ponto[1] / 1000 + dy * 5.0 * f.t - dx * 2.6 * f.t)
        chave = tuple(round(v, 2) for v in c)
        if chave in chamadas:
            continue
        chamadas.add(chave)
        f.prim(N_CORTE, "Círculo", [c], raio=1.6 * f.t)
        f.texto(N_CORTE, str(n), c)
    topos = Counter(round(x.origem[0][2] + pf.perfil(x.perfil).h / 2, 0) for _m, x in vigas)
    comum = topos.most_common(1)[0][0] if topos else 0.0
    rebaixadas = {m.marca: round(z) for m, x in vigas if abs(z := x.origem[0][2] + pf.perfil(x.perfil).h / 2 - comum) > 1}
    notas = ["Medidas em mm.", f"Topo das vigas no nível {_nivel(comum)}, salvo indicação." if vigas else "Ver as elevações e os níveis de cada eixo."]
    if rebaixadas:
        notas.append("Topo fora desse nível: " + ", ".join(f"{k} ({v:+d} mm)" for k, v in rebaixadas.items()) + ".")
    if chamadas:
        notas.append("O número no círculo é o do detalhe da ligação.")
    _titulo_da_montagem(f, titulo if titulo.endswith(pav.nome.upper()) else f"{titulo} - {pav.nome.upper()}", caixa, [n for n in notas if n])
    return _documento(f, f"{titulo.capitalize()} - {pav.nome}" if not titulo.endswith(pav.nome.upper()) else titulo.capitalize(), MONTAGEM, ordem, pavimento_nome=pav.nome)


def _em_plano_vertical(b) -> bool:
    """O contraventamento de parede: sobe mais do que uma cobertura."""
    plano = math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1])
    return b.funcao in bm.PASSAM and abs(b.fim[2] - b.inicio[2]) > 0.25 * plano


def _na_reta(a, b, q) -> tuple[float, float]:
    """(distância ao longo, afastamento) do ponto à reta a–b."""
    n = math.dist(a, b) or 1.0
    dx, dy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    return (q[0] - a[0]) * dx + (q[1] - a[1]) * dy, (q[1] - a[1]) * dx - (q[0] - a[0]) * dy


def _eixos_na_reta(o: _Obra, a, b) -> list[float]:
    """Onde os eixos do edifício cruzam a reta, em m a partir de `a`."""
    n = math.dist(a, b) or 1.0
    d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    return [s for e in o.eixos if (s := _cruzamento(a, d, e)) is not None]


def _livre(f: _Folha, cruzam, n: float, em_que: float = 0.42, folga: float | None = None) -> float:
    """Onde a marca não cai em cima do que cruza a peça de comprimento `n`: `em_que`, ou o primeiro lugar livre."""
    folga = 3.5 * f.t if folga is None else folga
    livres = (q for q in (em_que, 0.4, 0.33, 0.25, 0.2, 0.12, 0.6, 0.67, 0.75) if all(abs(q * n - s) > folga for s in cruzam))
    return next(livres, em_que)


def _barras_em_planta(f: _Folha, o: _Obra, barras) -> None:
    trelicas: dict[int, tuple] = {}
    for b in barras:
        m, x = o.marcas[b.id][0]
        if x.elemento == fb.TRELICA:
            trelicas.setdefault(id(x), (m, x, []))[2].append(b)
            continue
        meia = pf.perfil(b.perfil).b / 2000
        dx, dy = b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]
        n = math.hypot(dx, dy)
        for lado in (-meia, meia):
            f.prim(N_PERFIL, "Linha", [(q[0] - dy / n * lado, q[1] + dx / n * lado) for q in (b.inicio, b.fim)])
        _texto_ao_longo(f, N_MARCA, m.marca, b.inicio[:2], b.fim[:2], meia + 1.0 * f.t, em_que=_livre(f, _eixos_na_reta(o, b.inicio[:2], b.fim[:2]), n))
    for m, _x, bs in trelicas.values():
        a, b = max(((p[:2], q[:2]) for x in bs for y in bs for p in (x.inicio, x.fim) for q in (y.inicio, y.fim)), key=lambda c: math.dist(*c))
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.0
        for lado in (-0.05, 0.05):
            f.prim(N_PERFIL, "Linha", [(q[0] - dy / n * lado, q[1] + dx / n * lado) for q in (a, b)])
        _texto_ao_longo(f, N_MARCA, m.marca, a, b, 0.05 + 1.4 * f.t, altura=2.5, em_que=0.44)


def _elevacoes(o: _Obra) -> list:
    """Uma por eixo com dois pilares ou mais; as iguais saem numa só, com os nomes dos eixos."""
    feitas: list[list] = []
    for nome, p0, d in o.eixos:
        n = (-d[1], d[0])

        def fora(q, p0=p0, n=n):
            return abs((q[0] - p0[0]) * n[0] + (q[1] - p0[1]) * n[1])

        def ao_longo(q, p0=p0, d=d):
            return (q[0] - p0[0]) * d[0] + (q[1] - p0[1]) * d[1]
        pilares = [(m, x) for m in o.f.pilares for x in m.pecas if fora([c / 1000 for c in x.origem[0][:2]]) <= PERTO_DO_EIXO]
        if len({x.elemento_id for _m, x in pilares}) < 2:
            continue
        vigas = [(m, x) for m in o.f.vigas for x in m.pecas
                 if all(fora([c / 1000 for c in x.ponto(s, 0, 0)[:2]]) <= PERTO_DO_EIXO for s in (x.s0, x.s1))]
        barras = [b for b in o.edificio.barras_metalicas if b.id in o.marcas and all(fora(q) <= PERTO_DO_EIXO for q in (b.inicio, b.fim))]
        itens = [("P", m.marca, _retangulo(x, ao_longo), None) for m, x in pilares] + \
                [("V", m.marca, _retangulo(x, ao_longo), None) for m, x in vigas] + \
                [("B", o.marcas[b.id][0][0].marca, _faixa(b, ao_longo), b.id) for b in barras]
        esquerda = min(q[0] for _t, _m, r, _i in itens for q in r)
        forma = tuple(sorted((t, m, tuple((round(x - esquerda, 2), round(y, 2)) for x, y in r)) for t, m, r, _i in itens))
        igual = next((g for g in feitas if g[0] == forma), None)
        if igual is not None:
            igual[1].append(nome)
            continue
        outros = [(e[0], x) for e in o.eixos if (x := _cruzamento(p0, d, e)) is not None]
        feitas.append([forma, [nome], itens, outros])
    return [_elevacao(o, nomes, itens, outros, 100 + k) for k, (_f, nomes, itens, outros) in enumerate(feitas)]


def _cruzamento(p0, d, eixo):
    _nome, q, e = eixo
    det = d[0] * e[1] - d[1] * e[0]
    if abs(det) < 0.17:
        return None
    return ((q[0] - p0[0]) * e[1] - (q[1] - p0[1]) * e[0]) / det


def _retangulo(x: fb.Conjunto, ao_longo) -> list:
    """O contorno da peça na elevação: (m ao longo do eixo, cota em m)."""
    p = pf.perfil(x.perfil)
    if x.elemento == fb.PILAR:
        qs = [ao_longo([c / 1000 for c in x.ponto(0, u, v)[:2]]) for u in (-p.b / 2, p.b / 2) for v in (-p.h / 2, p.h / 2)]
        z0, z1 = ((x.origem[0][2] + s) / 1000 for s in x.acabado)
        return [(min(qs), z0), (max(qs), z0), (max(qs), z1), (min(qs), z1)]
    a, b = sorted(ao_longo([c / 1000 for c in x.ponto(s, 0, 0)[:2]]) for s in x.acabado)
    z = x.origem[0][2] / 1000
    return [(a, z - p.h / 2000), (b, z - p.h / 2000), (b, z + p.h / 2000), (a, z + p.h / 2000)]


def _faixa(b, ao_longo) -> list:
    p = pf.perfil(b.perfil)
    (x0, z0), (x1, z1) = ((ao_longo(q), q[2]) for q in (b.inicio, b.fim))
    n = math.hypot(x1 - x0, z1 - z0) or 1.0
    w = p.h / 2000
    dx, dz = -(z1 - z0) / n * w, (x1 - x0) / n * w
    return [(x0 - dx, z0 - dz), (x1 - dx, z1 - dz), (x1 + dx, z1 + dz), (x0 + dx, z0 + dz)]


def _elevacao(o: _Obra, nomes, itens, outros, ordem: int):
    pontos = [q for _t, _m, r, _i in itens for q in r]
    x0, z0, x1, z1 = _caixa_em_planta(pontos)
    f = _Folha(_escala(ESCALAS_DE_PLANTA, (1000 * (x1 - x0), PLANTA_MM[0]), (1000 * (z1 - z0), PLANTA_MM[1])))
    r = 1.9 * f.t
    for nome, x in outros:
        if x0 - 1.0 <= x <= x1 + 1.0:
            _tracejar(f, N_EIXO, (x, z0 - 6.0 * f.t), (x, z1 + 11.0 * f.t), TRACO_PONTO)
            f.prim(N_EIXO, "Círculo", [(x, z1 + 11.0 * f.t + r)], raio=r)
            f.texto(N_EIXO, nome, (x, z1 + 11.0 * f.t + r), altura_mm=2.5)
    xs = _unicos((x for _n, x in outros if x0 - 1.0 <= x <= x1 + 1.0), 0.01)
    for a, b in pairwise(xs):
        f.cota((a, z1 + 3.5 * f.t), (b, z1 + 3.5 * f.t), (0.0, 1.0), 4.0 * f.t, 0.0, texto=_mm(1000 * (b - a)))
    trelicas: dict[str, list] = {}
    for tipo, marca, c, ident in itens:
        if tipo == "B" and o.marcas[ident][0][1].elemento == fb.TRELICA:
            trelicas.setdefault(f"{marca}|{id(o.marcas[ident][0][1])}", []).append(c)
        for a, b in zip(c, [*c[1:], c[0]]):
            f.prim(N_PERFIL, "Linha", [a, b])
        if tipo == "P":
            _texto_ao_longo(f, N_MARCA, marca, (c[0][0], c[0][1]), (c[3][0], c[3][1]), 1.0 * f.t, 2.5, em_que=0.3 if c[3][1] - c[0][1] > 20 * f.t else 0.5)
        elif tipo == "V":
            _texto_ao_longo(f, N_MARCA, marca, c[3], c[2], 1.0 * f.t)
        elif o.marcas[ident][0][1].elemento != fb.TRELICA and math.dist(c[0], c[1]) > 6 * f.t:
            _texto_ao_longo(f, N_MARCA, marca, c[3] if c[1][0] >= c[0][0] else c[0], c[2] if c[1][0] >= c[0][0] else c[1], 0.9 * f.t, em_que=0.3)
    for chave, cs in trelicas.items():
        qs = [q for c in cs for q in c]
        if max(q[0] for q in qs) - min(q[0] for q in qs) < 1.0:
            continue                                         # vista de ponta: a marca sai na elevação dela
        f.texto(N_MARCA, chave.split("|")[0], ((min(q[0] for q in qs) + max(q[0] for q in qs)) / 2, max(q[1] for q in qs) + 1.6 * f.t), altura_mm=2.5)
    # os níveis, à direita
    niveis = _unicos([p.cota for p in o.edificio.pavimentos if z0 - 0.5 <= p.cota <= z1 + 0.5], 0.01)
    nomes_dos = {round(p.cota, 2): p.nome for p in o.edificio.pavimentos}
    for z in niveis:
        a = x1 + 4.0 * f.t
        f.prim(N_COTA, "Linha", [(a, z), (a + 16.0 * f.t, z)])
        f.prim(N_COTA, "Polilinha", [(a + 1.0 * f.t, z + 1.1 * f.t), (a + 2.4 * f.t, z + 1.1 * f.t), (a + 1.7 * f.t, z)], fechada=True)
        f.texto(N_COTA, f"EL. {_nivel(1000 * z)}", (a + 3.2 * f.t, z + 1.0 * f.t), alinhar="esquerda")
        f.texto(N_QUADRO, nomes_dos.get(round(z, 2), ""), (a + 3.2 * f.t, z - 1.1 * f.t), alinhar="esquerda")
    nome = " = ".join(nomes)
    _titulo_da_montagem(f, f"ELEVAÇÃO DO EIXO {nome}" if len(nomes) == 1 else f"ELEVAÇÃO DOS EIXOS {nome}", None, ("Medidas em mm, níveis em m.",))
    return _documento(f, f"Elevação {nome}", MONTAGEM, ordem)


# --- bases ------------------------------------------------------------------------------------------------------------
def _bases(o: _Obra) -> list:
    por_base: dict[str, list] = {}
    for m, x in _primeiro(o):
        por_base.setdefault(_numero_da_base(o, x), []).append((m, x))
    return [_base(o, nome, xs, 200 + k) for k, (nome, xs) in enumerate(sorted(por_base.items()))]


def _base(o: _Obra, nome: str, xs, ordem: int):
    x, r = xs[0][1], o.r
    b = next(p for p in x.partes if p.prefixo == fb.BASE)
    p = pf.perfil(x.perfil)
    f = _Folha(ESCALA_DA_LIGACAO)
    t = f.t
    _s0, tb, u0, u1, v0, v1 = b.caixa
    us, vs = _unicos(q.u for q in b.furos), _unicos(q.v for q in b.furos)
    d, _furo, _p = fb.PARAFUSOS[r.chumbador]
    ar = o.f.chapas[next(c for c in o.f.quantas if c.prefixo == fb.ARRUELA)]
    lado = next(c for c in o.f.quantas if c.prefixo == fb.ARRUELA).largura
    margem, g = 130.0, r.grout
    # planta
    f.em(0.0, 0.0)
    _concreto(f, u0 - margem, v0 - margem, u1 + margem, v1 + margem)
    f.anel(N_CONCRETO, [(u0 - g, v0 - g), (u1 + g, v0 - g), (u1 + g, v1 + g), (u0 - g, v1 + g)])
    f.anel(N_CHAPA, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    f.anel(N_PERFIL, [(1000 * u, 1000 * v) for u, v in pf.contorno(p)])
    for q in b.furos:
        f.anel(N_CHAPA, [(q.u - lado / 2, q.v - lado / 2), (q.u + lado / 2, q.v - lado / 2), (q.u + lado / 2, q.v + lado / 2), (q.u - lado / 2, q.v + lado / 2)])
        f.furo((q.u, q.v), d, N_CHUMBADOR)
    alto, esquerda = v1 + margem, u0 - margem
    f.cadeia([u0, *us, u1], lambda v: (v, alto), (0.0, 1.0), COTA_1 - 1)
    f.medida((u0, alto), (u1, alto), (0.0, 1.0), COTA_2 - 1)
    f.cadeia([v0, *vs, v1], lambda v: (esquerda, v), (-1.0, 0.0), COTA_1 - 1)
    f.medida((esquerda, v0), (esquerda, v1), (-1.0, 0.0), COTA_2 - 1)
    perna = fb.lg.perna_minima(min(r.t_base, p.tf))
    baixo = f.p((0, v0 - margem))[1]
    f.sublinhado(f"DETALHE {nome}", (f.p((u0 - margem, 0))[0], baixo - 5.5 * t), f"1:{f.escala}")
    # a vista A, na mesma linha de base
    largura = (u1 - u0 + 2 * margem) / 1000
    dx = largura / 2 + (u1 + margem) / 1000 + 38.0 * t
    # a seta da vista
    sx, sy = f.p((u1 + margem, 0))
    f.prim(N_CORTE, "Polilinha", [(sx + 1.5 * t, sy), (sx + 3.6 * t, sy + 1.6 * t), (sx + 3.6 * t, sy - 1.6 * t)], fechada=True)
    f.texto(N_CORTE, "A", (sx + 4.9 * t, sy), altura_mm=sd.LETRA_CORTE_MM)
    rosca = r.rosca_do_chumbador
    ponta = rosca - g
    fundo = -(g + r.embutimento)
    # a origem na face de baixo da chapa; a vista mostra v na horizontal
    f.em(dx, baixo + (g + r.embutimento + 60) / 1000)
    bloco = (v0 - margem, fundo - 60.0, v1 + margem, -g)
    _concreto(f, *bloco)
    f.anel(N_CONCRETO, [(v0 - g, -g), (v0, 0.0), (v1, 0.0), (v1 + g, -g)])
    f.anel(N_CHAPA, [(v0, 0.0), (v1, 0.0), (v1, tb), (v0, tb)])
    corte = tb + 260.0
    for v in sorted({p.h / 2, p.h / 2 - p.tf, -p.h / 2, -p.h / 2 + p.tf}):
        f.reta(N_PERFIL, (v, tb), (v, corte))
    f.reta(N_PERFIL, (-p.h / 2 - 25, corte), (p.h / 2 + 25, corte), False)
    for k, v in enumerate(vs):
        sinal = -1.0 if v < 0 or v == 0 and k % 2 else 1.0           # os ganchos para fora, sem se cruzarem
        raio = 2.0 * d
        for e in (-d / 2, d / 2):
            f.reta(N_CHUMBADOR, (v + e, ponta), (v + e, fundo + raio + d / 2))
        for ra in (raio - d / 2, raio + d / 2):
            f.prim(N_CHUMBADOR, "Polilinha", [f.p((v + sinal * (raio - ra * math.cos(a)), fundo + raio + d / 2 - ra * math.sin(a)))
                                              for a in (math.pi * j / 12 for j in range(13))])
        for ra in (raio - d / 2, raio + d / 2):
            fim = v + sinal * (raio + ra)
            f.reta(N_CHUMBADOR, (fim, fundo + raio + d / 2), (fim, fundo + raio + d / 2 + 2 * d))
        f.anel(N_CHAPA, [(v - lado / 2, tb), (v + lado / 2, tb), (v + lado / 2, tb + 9.5), (v - lado / 2, tb + 9.5)])
        for z in (tb + 9.5, tb + 9.5 + 1.1 * d, -0.9 * d):
            f.anel(N_CHUMBADOR, [(v - 0.9 * d, z), (v + 0.9 * d, z), (v + 0.9 * d, z + 0.9 * d), (v - 0.9 * d, z + 0.9 * d)])
    direita, esq = bloco[2], bloco[0]
    f.solda(f.p((p.h / 2, tb)), perna, 1.0, subir=9.0)
    f.medida((direita, ponta - rosca), (direita, ponta), (1.0, 0.0), COTA_1 - 1)
    _lateral(f, "ROSCA", (direita, ponta - rosca / 2), COTA_1 + 2.4)
    f.medida((direita, fundo), (direita, -g), (1.0, 0.0), COTA_2 + 1)
    _lateral(f, "EMBUTIMENTO", (direita, (fundo - g) / 2), COTA_2 + 4.4)
    f.medida((direita, fundo), (direita, ponta), (1.0, 0.0), COTA_2 + 8)
    f.medida((esq, -g), (esq, 0.0), (-1.0, 0.0), COTA_1 - 1, _mm(g))
    _lateral(f, "GROUT", (esq, -g / 2), -(COTA_1 + 2.4))
    f.cadeia([v0, *vs, v1], lambda v: (v, corte), (0.0, 1.0), COTA_1 - 1)
    nx, ny = f.p((direita, -g))
    nx += (COTA_2 + 12) * t
    f.prim(N_COTA, "Linha", [(nx, ny), (nx + 17.0 * t, ny)])
    f.prim(N_COTA, "Polilinha", [(nx + 0.6 * t, ny + 1.2 * t), (nx + 2.2 * t, ny + 1.2 * t), (nx + 1.4 * t, ny)], fechada=True)
    f.texto(N_COTA, f"EL. {_nivel(x.origem[0][2] - g)}", (nx + 3.0 * t, ny + 1.1 * t), alinhar="esquerda")
    f.texto(N_COTA, "(TOPO DO BLOCO)", (nx + 3.0 * t, ny - 1.2 * t), alinhar="esquerda")
    alvo = f.p((vs[0], ponta - 0.4 * d))
    notas = ("PORCA + CONTRAPORCA", f"+ {ar} + PORCA DE NIVELAMENTO", f"CHUMBADOR ø{r.chumbador}")
    tx, ty = f.p((esq, corte))
    f.seta(N_MARCA, (tx - 1.0 * t, ty - 0.4 * t), alvo)
    for n, linha in enumerate(notas):
        f.texto(N_MARCA, linha, (tx - 1.4 * t, ty + (3.0 - 1.7 * n) * t), alinhar="direita")
    f.sublinhado("VISTA A", (f.p((bloco[0], 0))[0], baixo - 5.5 * t), f"1:{f.escala}")
    marcas = Counter(m.marca for m, _x in xs)
    x0, y0, *_ = f.caixa()
    linhas = [f"PILARES: {', '.join(f'{n}X {k}' for k, n in marcas.items())}",
              f"{len(xs)}X {o.f.marca_da_chapa(b)} Ch {_mm(b.chapa.largura)} × {_mm(b.chapa.altura)} × {_mm(b.chapa.t)}",
              f"{len(xs) * len(b.furos)}X CHUMBADOR ø{r.chumbador}, {_mm(ponta - fundo)} mm até a dobra, corte de {_mm(r.corte_do_chumbador)} mm, {fb.CHUMBADOR}",
              "Dimensões do bloco: ver o projeto das fundações. Base típica, sem verificação da resistência."]
    for n, linha in enumerate(linhas):
        f.texto(N_QUADRO, linha, (x0, y0 - (2.0 + 1.8 * n) * t), alinhar="esquerda")
    return _documento(f, nome.capitalize(), LIGACOES, ordem, pecas=sorted(marcas))


def _lateral(f: _Folha, texto: str, ponto, afastamento: float) -> None:
    x, y = f.p(ponto)
    f.texto(N_COTA, texto, (x + afastamento * f.t, y), angulo=math.pi / 2)


def _concreto(f: _Folha, x0: float, y0: float, x1: float, y1: float) -> None:
    f.anel(N_CONCRETO, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


# --- ligações ---------------------------------------------------------------------------------------------------------
@dataclass
class _Quadro:
    """O referencial da ligação: x do apoio para a viga, y à esquerda, z para cima, com a origem na face do apoio, no topo da viga."""
    o: tuple
    ex: tuple
    ey: tuple

    def __call__(self, c: fb.Conjunto):
        def local(q):
            d = [a - b for a, b in zip(c.ponto(*q), self.o)]
            return d[0] * self.ex[0] + d[1] * self.ex[1], d[0] * self.ey[0] + d[1] * self.ey[1], d[2]
        return local


def _ligacoes(o: _Obra) -> list:
    exemplos: dict[tuple, list] = {}
    for x in o.f.ligacoes:
        exemplos.setdefault(x.forma, []).append(x)
    return [_ligacao(o, n, exemplos[forma], 300 + n) for forma, n in o.f.detalhes.items() if forma in exemplos]


def _peca_no_ponto(o: _Obra, ident: str, ponto) -> tuple:
    """(marca, peça) do elemento mais perto do ponto."""
    def longe(x: fb.Conjunto) -> float:
        d = [a - b for a, b in zip(ponto, x.origem[0])]
        s = sum(a * b for a, b in zip(d, x.origem[1]))
        return max(x.acabado[0] - s, 0.0, s - x.acabado[1])
    return min(o.marcas[ident], key=lambda mx: longe(mx[1]))


def _ligacao(o: _Obra, numero: int, exemplos, ordem: int):
    x = exemplos[0]
    f = _Folha(ESCALA_DA_LIGACAO)
    t = f.t
    mv, viga = _peca_no_ponto(o, x.viga_id, tuple(p + 200 * d for p, d in zip(x.ponto, (*x.direcao, 0.0))))
    ma, apoio = _peca_no_ponto(o, x.apoio_id, tuple(p - q for p, q in zip(x.ponto, (0, 0, 20))))
    dx, dy = x.direcao
    quadro = _Quadro(x.ponto, (dx, dy, 0.0), (-dy, dx, 0.0))
    p, w = pf.perfil(x.perfil), pf.perfil(x.perfil_do_apoio)
    # a viga que os mesmos parafusos prendem do outro lado da alma
    do_outro_lado = [_peca_no_ponto(o, y.viga_id, tuple(a + 200 * b for a, b in zip(y.ponto, (*y.direcao, 0.0))))[1] for y in o.f.ligacoes
                     if x.onde != "mesa" and y.apoio_id == x.apoio_id and math.dist(y.ponto, x.ponto) < 60
                     and y.direcao[0] * x.direcao[0] + y.direcao[1] * x.direcao[1] < -0.9]
    alcance = max(420.0, (w.b if x.onde != "mesa" else 0.0) / 2 + QUEBRA * p.h + 200.0)
    atras = {"mesa": w.h, "alma": w.b / 2 + w.tw / 2, "viga": w.b / 2 + w.tw / 2}[x.onde] + 60.0
    cima, fundo = 200.0, p.h + 200.0
    if x.onde == "viga":
        cima, fundo = 60.0, max(p.h, w.h) + 60.0
    topo = apoio.origem[0][2] + apoio.acabado[1] - x.ponto[2] if x.onde != "viga" else 0.0
    if x.onde != "viga":
        cima = max(60.0, min(cima, topo + 40.0))
    janela_z = (-atras, -fundo, alcance, cima)
    meia = max(p.b, w.b if x.onde == "mesa" else w.h if x.onde == "alma" else 0.0) / 2 + (60.0 if x.onde != "viga" else 180.0)
    janela_y = (-atras, -meia, alcance, meia)
    f.em(0.0, 0.0)
    for k, janela in ((2, janela_z), (1, janela_y)):
        if k == 1:
            f.em(0.0, -(fundo / 1000 + 13.0 * t + meia / 1000 + 6.0 * t))
        for c in (apoio, viga, *do_outro_lado):
            _recortado(f, c, quadro(c), k, janela, p.h, meia, c is apoio)
        _interrupcao(f, x, janela, p, w, k, topo)
    f.em(0.0, 0.0)
    # cotas dos parafusos, à direita da vista
    local = quadro(viga)
    furos = [q for q in [*viga.furos, *(y for parte in viga.partes for y in parte.furos)] if abs(local((q.s, q.u, q.v))[0]) < 400]
    zs = _unicos(local((q.s, q.u, q.v))[2] for q in furos)
    if zs:
        f.cadeia([-p.h, *zs, 0.0], lambda z: (alcance, z), (1.0, 0.0), COTA_1 - 1)
        xs = _unicos(local((q.s, q.u, q.v))[0] for q in furos if q.eixo == "u")
        f.medida((alcance, -p.h), (alcance, 0.0), (1.0, 0.0), COTA_2)
        if xs:
            f.cadeia([0.0, *xs], lambda v: (v, -fundo), (0.0, -1.0), COTA_1 - 1)
    ys = _unicos(local((q.s, q.u, q.v))[1] for q in furos if q.eixo == "s")
    # chamadas em cima
    rotulos = [(f"VIGA {mv.marca}", (0.8 * alcance, -0.02 * p.h))]
    q = furos[0] if furos else None
    if q is not None:
        alto = max(furos, key=lambda y: y.v)
        a = local((alto.s, alto.u, alto.v))
        rotulos.append((f"{x.parafusos:02d}X PARAFUSOS ø{x.diametro} × {x.comprimento}", (a[0], a[2])))
    rotulos.append((("PILAR " if x.onde != "viga" else "VIGA ") + ma.marca, (-atras + 70.0, min(cima, topo) - 25.0) if x.onde != "viga" else (-0.3 * w.b, -4.0)))
    f.rotulos(rotulos, cima, 3.0)
    chapas = _chapas_da_ligacao(o, x, viga, apoio, quadro)
    if chapas:
        f.rotulos([(m, (c[0], c[2])) for m, c in chapas], -fundo, 6.5, -1.0)
    # solda: na chapa que ela prende
    if chapas:
        c = chapas[0][1]
        # a chapa simples se solda no apoio, na origem do desenho
        f.solda(f.p((c[0], -p.h * 0.6) if x.tipo == fb.TOPO else (0.0, max(m[2] for _n, m in chapas))), max(x.pernas), 1.0, sinal=-1.0, subir=3.0 if x.tipo == fb.TOPO else 5.5)
    f.em(0.0, -(fundo / 1000 + 13.0 * t + meia / 1000 + 6.0 * t))
    if ys:
        f.cadeia(ys, lambda v: (alcance, v), (1.0, 0.0), COTA_1 - 1)
    x0, y0, *_ = f.caixa()
    f.texto(N_SUBTITULO, "VISTA DE CIMA", (f.p((-atras, 0))[0], f.p((0, meia))[1] + 1.6 * t), altura_mm=2.4, alinhar="esquerda")
    f.sublinhado(f"DETALHE {numero:02d}", (x0, y0 - 3.5 * t), f"1:{f.escala}", TITULO_DETALHE_MM, N_TITULO)
    onde = Counter(f"{_peca_no_ponto(o, y.viga_id, tuple(a + 200 * b for a, b in zip(y.ponto, (*y.direcao, 0.0))))[0].marca} em "
                   f"{_peca_no_ponto(o, y.apoio_id, tuple(a - b for a, b in zip(y.ponto, (0, 0, 20))))[0].marca}" for y in exemplos)
    texto = f"{len(exemplos)}X: " + ", ".join(f"{n}X {k}" for k, n in onde.items())
    linhas = [*sd.quebrar(texto, 46), x.tipo.upper(), f"Parafusos {o.r.classe}, chapas {o.r.aco_chapas}.", "Ligação típica, sem verificação da resistência."]
    for n, linha in enumerate(linhas):
        f.texto(N_QUADRO, linha, (x0, y0 - (8.6 + 1.8 * n) * t), alinhar="esquerda")
    return _documento(f, f"Detalhe {numero:02d}", LIGACOES, ordem)


def _chapas_da_ligacao(o: _Obra, x: fb.Ligacao, viga, apoio, quadro) -> list:
    """[(marca, ponto no referencial da ligação)] das chapas perto do encontro, uma por marca."""
    saida: dict[str, tuple] = {}
    h = pf.perfil(x.perfil).h
    for c in (viga, apoio):
        local = quadro(c)
        for q in c.partes:
            m = local(tuple((q.caixa[2 * k] + q.caixa[2 * k + 1]) / 2 for k in range(3)))
            if abs(m[0]) < 450 and abs(m[1]) < 200 and -h - 60 < m[2] < 60:
                marca = o.f.marca_da_chapa(q)
                if marca not in saida or m[2] < saida[marca][2]:
                    saida[marca] = m
                    if q.prefixo == fb.DE_LIGACAO:               # a seta no canto da chapa, longe das cotas dos parafusos
                        cantos = [local((s, u, v)) for s in q.caixa[:2] for u in q.caixa[2:4] for v in q.caixa[4:]]
                        saida[marca] = (max(k[0] for k in cantos) - 6.0, m[1], min(k[2] for k in cantos) + 6.0)
    return list(saida.items())


def _recortado(f: _Folha, c: fb.Conjunto, local, k: int, janela, altura: float, meia: float, e_apoio: bool) -> None:
    """A peça no referencial da ligação, vista de lado (k = 2: x, z) ou de cima (k = 1: x, y), dentro da janela (mm)."""
    from shapely.geometry import LineString, box
    x0, y0, x1, y1 = janela
    quadro = box(x0, y0, x1, y1)
    eixo_s = [abs(a - b) > 0.5 for a, b in zip(local((1, 0, 0)), local((0, 0, 0)))].index(True)      # para onde a peça corre
    retas = []
    for a, b, _l, de_cima in _arestas(c):
        oculta = de_cima and k == 1 and c.elemento == fb.VIGA
        if eixo_s == {2: 1, 1: 2}[k] and a[0] != b[0]:
            continue                                         # a peça vista de topo: só a seção
        retas.append((_plano(local(a), k), _plano(local(b), k), oculta, N_PERFIL))
    centros = [(q, local(tuple((q.caixa[2 * j] + q.caixa[2 * j + 1]) / 2 for j in range(3)))) for q in c.partes]
    partes = [q for q, m in centros if -altura - 80 < m[2] < 60 and abs(m[1]) < meia]
    for q in partes:
        retas += [(_plano(local(a), k), _plano(local(b), k), False, N_CHAPA) for a, b in _caixa_da_parte(q)]
    retas.sort(key=lambda r: r[2])
    for a, b, oculta, nivel in _sem_repetir(retas):
        corte = LineString([a, b]).intersection(quadro)
        if corte.geom_type == "LineString" and corte.length > 0.5:
            (ax, ay), (bx, by) = corte.coords[0], corte.coords[-1]
            f.reta(nivel, (ax, ay), (bx, by), not oculta)
    vistos = set()
    for q in [*c.furos, *(y for parte in partes for y in parte.furos)]:
        p = local((q.s, q.u, q.v))
        d = [abs(u - v) for u, v in zip(local((q.s + (q.eixo == "s"), q.u + (q.eixo == "u"), q.v + (q.eixo == "v"))), p)]
        frente = d[{2: 1, 1: 2}[k]] > 0.5
        if not -altura - 60 < p[2] < 60 or abs(p[1]) > meia or e_apoio and q in c.furos and d[0] < 0.5:
            continue                                         # furo de outra ligação do apoio
        a = _plano(p, k)
        chave = (frente, round(a[0]), round(a[1]))
        if not (x0 < a[0] < x1 and y0 < a[1] < y1) or chave in vistos:
            continue
        vistos.add(chave)
        if frente:
            f.furo(a, q.d)
        elif d[0] > 0.5:                                      # o parafuso deitado, com a cabeça e a porca
            _parafuso(f, a)


def _parafuso(f: _Folha, a) -> None:
    d = 19.0
    f.reta(N_FURO, (a[0] - 45, a[1]), (a[0] + 45, a[1]))
    for x in (-32.0, 20.0):
        f.anel(N_FURO, [(a[0] + x, a[1] - 0.8 * d), (a[0] + x + 12, a[1] - 0.8 * d), (a[0] + x + 12, a[1] + 0.8 * d), (a[0] + x, a[1] + 0.8 * d)])


def _plano(q, k: int):
    return q[0], q[k]


def _interrupcao(f: _Folha, x: fb.Ligacao, janela, p, w, k: int, topo: float) -> None:
    """As linhas de interrupção: na ponta da viga e, na vista, em cima e embaixo do pilar."""
    x0, y0, x1, y1 = janela
    b = (-p.h - 30, 30.0) if k == 2 else (-p.b / 2 - 30, p.b / 2 + 30)
    f.reta(N_PERFIL, (x1, b[0]), (x1, b[1]), False)
    if k == 2 and x.onde != "viga":
        direita = 30.0 if x.onde == "mesa" else w.b / 2 + 30
        for y in (y0, y1) if topo > y1 else (y0,):
            f.reta(N_PERFIL, (x0 + 30, y), (direita, y), False)
    elif k == 1 and x.onde == "viga":
        for y in (y0, y1):
            f.reta(N_PERFIL, (x0 + 30, y), (w.b / 2 + 30, y), False)


