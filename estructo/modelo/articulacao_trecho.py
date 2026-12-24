"""AT.1 (14/12/2026, D-2290..2293): comando «Articular um trecho» do Modelador do TQS (docs.tqs.com.br, doc. 3778). Sem Qt.

No TQS, o comando define, na janela «Vinculação de trecho de viga», as restrições da ponta (flexão, flexão lateral,
torção e translação, de 0 articulado a 1 engastado) e pede o clique no início ou no fim do trecho; a ponta é escolhida
pela posição do cursor perto do apoio. Repetir o comando sobre uma articulação existente a retira.

Aqui a ponta é (s, lado): s a abscissa do apoio ao longo do eixo da viga (pilar que o eixo atravessa, cruzamento com
outra viga ou ponta da viga) e lado «inicio» (o trecho que começa no apoio) ou «fim» (o que termina nele). A vinculação
fica em `Viga.articulacoes` e vai ao pórtico e à grelha (`estructo.analitico.articulacao`).
"""
from __future__ import annotations

import math

from estructo.analitico import articulacao as art
from estructo.geometria import poligonos as pg
from estructo.modelo.comandos import ComandoRecusado, Diferenca, alterar, localizar

Ponto = tuple[float, float]
TOL_S = 0.01          # m: duas articulações na mesma ponta (mesmo apoio e lado)
SENO_QUE_CRUZA = 0.17 # abaixo disso (10°) a outra viga corre junto do eixo, e a largura dela não é a de um apoio


def _viga(edificio, ident: str):
    tipo, pav_id, _i, viga = localizar(edificio, ident)
    if tipo != "Viga":
        raise ComandoRecusado(f"{getattr(viga, 'nome', ident)} não é uma viga")
    if len(viga.pontos) < 2:
        raise ComandoRecusado("viga sem eixo")
    return pav_id, viga


def abscissa(pontos, p: Ponto) -> float:
    """Abscissa (m, ao longo da polilinha) do pé da perpendicular de `p` ao trecho mais perto."""
    melhor, s_melhor, acum = math.inf, 0.0, 0.0
    for a, b in zip(pontos, pontos[1:]):
        a, b = tuple(map(float, a)), tuple(map(float, b))
        c = math.dist(a, b)
        if c <= pg.TOL:
            continue
        t = min(max(((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (c * c), 0.0), 1.0)
        q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        d = math.dist(p, q)
        if d < melhor - 1e-12:
            melhor, s_melhor = d, acum + t * c
        acum += c
    return s_melhor


def _cruzamento(a, b, c, d):
    """Ponto em que os segmentos AB e CD se cruzam (ou se tocam), ou None."""
    rx, ry = b[0] - a[0], b[1] - a[1]
    sx, sy = d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) <= 1e-12:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (a[0] + t * rx, a[1] + t * ry)
    return None


def _dentro_do_contorno(pontos, contorno, s: float) -> tuple[float, float]:
    """O pedaço (s0, s1) da polilinha dentro do contorno, o que contém a abscissa `s` ou o mais perto dela. O eixo que cruza
    o contorno duas vezes tem dois pedaços; os de trechos seguidos, que se tocam no vértice, são um só."""
    pedacos: list[list[float]] = []
    acum = 0.0
    for a, b in zip(pontos, pontos[1:]):
        c = math.dist(a, b)
        if c <= pg.TOL:
            continue
        dentro = [t for t, p in ((0.0, a), (c, b)) if pg.ponto_no_poligono(p, contorno) != pg.FORA]
        dentro += [math.dist(a, x) for e, f in zip(contorno, [*contorno[1:], contorno[0]])
                   if (x := _cruzamento(a, b, e, f)) is not None]
        if dentro:
            s0, s1 = acum + min(dentro), acum + max(dentro)
            if pedacos and s0 - pedacos[-1][1] <= pg.TOL:
                pedacos[-1][1] = s1
            else:
                pedacos.append([s0, s1])
        acum += c
    s0, s1 = min(pedacos, key=lambda q: max(q[0] - s, s - q[1], 0.0), default=(s, s))
    return min(s0, s), max(s1, s)


def apoios_no_eixo(edificio, pavimento_id: str, pontos, fora=()) -> list[tuple[float, float, float]]:
    """[(s, s0, s1)] dos nós em que uma viga com este eixo pode ser articulada: a abscissa do nó e o pedaço do eixo dentro
    do apoio. São os pilares que o eixo atravessa (no centro do pilar projetado no eixo) e os cruzamentos com o eixo das
    outras vigas da planta, menos as de id em `fora`."""
    from estructo import planta as pl
    from estructo.geometria.solidos import faixa_viga
    pontos = [tuple(map(float, p)) for p in pontos]
    saida = []
    for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum"):
        if f.camada != "ativo":
            continue
        if f.tipo == "Pilar":
            for c in f.contornos:
                if len(c) >= 3 and any(pg.ponto_no_poligono(p, c) != pg.FORA for p in pontos) or any(
                        len(c) >= 3 and pg.segmentos_se_tocam(a, b, c[i], c[(i + 1) % len(c)])
                        for a, b in zip(pontos, pontos[1:]) for i in range(len(c))):
                    cx = sum(p[0] for p in c) / len(c)
                    cy = sum(p[1] for p in c) / len(c)
                    s = round(abscissa(pontos, (cx, cy)), 6)
                    saida.append((s, *_dentro_do_contorno(pontos, c, s)))
                    break
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    for outra in pav.vigas:
        if outra.id in fora or len(outra.pontos) < 2:
            continue
        op = [tuple(map(float, p)) for p in outra.pontos]
        for a, b in zip(pontos, pontos[1:]):
            for c, d in zip(op, op[1:]):
                x = _cruzamento(a, b, c, d)
                if x is None:
                    continue
                s = round(abscissa(pontos, x), 6)
                seno = abs((b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])) / (math.dist(a, b) * math.dist(c, d))
                largura = _dentro_do_contorno(pontos, faixa_viga(c, d, float(outra.b), outra.alinhamento, float(outra.excentricidade)),
                                              s) if seno >= SENO_QUE_CRUZA else (s, s)
                saida.append((s, *largura))
    return sorted(saida)


def apoios_da_viga(edificio, pavimento_id: str, viga) -> list[float]:
    """Abscissas dos nós em que a viga pode ser articulada, como os nós do trecho no TQS: os apoios do eixo e as pontas."""
    total = pg.comprimento([tuple(map(float, p)) for p in viga.pontos])
    apoios = {s for s, _s0, _s1 in apoios_no_eixo(edificio, pavimento_id, viga.pontos, (viga.id,))}
    return sorted(s for s in {0.0, round(total, 6)} | apoios if -1e-6 <= s <= total + 1e-6)


def _no_mesmo_apoio(apoios, a: float, b: float) -> bool:
    """As duas abscissas são o mesmo ponto ou estão dentro do mesmo apoio."""
    return abs(a - b) <= TOL_S or any(s0 - TOL_S <= min(a, b) and max(a, b) <= s1 + TOL_S for _s, s0, s1 in apoios)


def _em_ordem(articulacoes) -> list[dict]:
    return sorted(articulacoes, key=lambda a: (float(a.get("s", 0.0)), a.get("lado", "inicio") != "fim"))


def ao_contrario(articulacoes, total: float) -> list[dict]:
    """As articulações da viga de comprimento `total` com o eixo percorrido da outra ponta."""
    return [dict(a, s=round(total - float(a.get("s", 0.0)), 6), lado="inicio" if a.get("lado") == "fim" else "fim")
            for a in articulacoes or []]


def ao_dividir(edificio, pavimento_id: str, viga, corte: float) -> tuple[dict, dict]:
    """PRE.6e (D-2836): as articulações e os engastes parciais de cada parte da viga cortada na abscissa `corte`. No apoio
    em que cai o corte, também fora do centro dele, a do trecho que termina ali fica com a primeira parte e a do que
    começa, com a segunda; as outras, com a parte em que estão, na abscissa dela."""
    if not (viga.articulacoes or viga.fixidez_inicio or viga.fixidez_fim):
        return {}, {}
    total = pg.comprimento([tuple(map(float, p)) for p in viga.pontos])
    apoios = apoios_no_eixo(edificio, pavimento_id, viga.pontos, (viga.id,))
    antes, depois = [], []
    for a in viga.articulacoes or []:
        s = float(a.get("s", 0.0))
        if a.get("lado") == "fim" if _no_mesmo_apoio(apoios, s, corte) else s < corte:
            antes.append(dict(a, s=round(min(s, corte), 6)))
        else:
            depois.append(dict(a, s=round(max(s - corte, 0.0), 6)))
    no_inicio, no_fim = _no_mesmo_apoio(apoios, 0.0, corte), _no_mesmo_apoio(apoios, total, corte)
    f0, f1 = viga.fixidez_inicio, viga.fixidez_fim
    return ({"articulacoes": antes, "fixidez_inicio": 0.0 if no_inicio else f0, "fixidez_fim": f1 if no_fim else 0.0},
            {"articulacoes": depois, "fixidez_inicio": f0 if no_inicio else 0.0, "fixidez_fim": 0.0 if no_fim else f1})


def ao_unir(edificio, pavimento_id: str, primeira, segunda, pontos, fora) -> dict:
    """PRE.6e (D-2836): as articulações e os engastes parciais da viga unida de eixo `pontos`. `primeira` e `segunda`, as
    vigas na ordem e no sentido dele: (comprimento, articulações, engaste parcial do início, do fim). No apoio do
    encontro ficam a ponta em que a primeira termina e a em que a segunda começa, na abscissa do apoio; o engaste
    parcial de lá vira articulação de trecho com o mesmo fator, e a articulação dada na ponta vence, como na análise.
    Sem apoio no encontro, o engaste parcial, que ali não age, sai."""
    (encontro, arts_1, inicio, fim_1), (_l2, arts_2, inicio_2, fim) = primeira, segunda
    if not (arts_1 or arts_2 or fim_1 or inicio_2):
        return {"articulacoes": [], "fixidez_inicio": inicio, "fixidez_fim": fim}
    no_encontro = [a for a in apoios_no_eixo(edificio, pavimento_id, pontos, fora) if a[1] - TOL_S <= encontro <= a[2] + TOL_S]
    apoio = min(no_encontro, key=lambda a: abs(a[0] - encontro), default=None)
    juntas = []
    for arts, soma, lado, f in ((arts_1, 0.0, "fim", fim_1), (arts_2, encontro, "inicio", inicio_2)):
        na_ponta = []
        for a in arts or []:
            s = round(float(a.get("s", 0.0)) + soma, 6)
            if not _no_mesmo_apoio(no_encontro, s, encontro):
                juntas.append(dict(a, s=s))
            elif a.get("lado", "inicio") == lado:
                na_ponta.append((abs(s - (apoio[0] if apoio else encontro)), dict(a, s=apoio[0] if apoio else encontro)))
        da_ponta = min(na_ponta, key=lambda x: x[0])[1] if na_ponta else {}
        if apoio and 0.0 < (f or 0.0) < 1.0:
            da_ponta = {"s": apoio[0], "lado": lado, "flexao": f, **da_ponta}
        if da_ponta:
            juntas.append({**da_ponta, "s": round(da_ponta["s"], 6)})
    return {"articulacoes": _em_ordem(juntas), "fixidez_inicio": inicio, "fixidez_fim": fim}


def ponta_do_trecho(edificio, viga_id: str, ponto: Ponto) -> tuple[float, str]:
    """(s, lado) da ponta de trecho mais perto do ponto: o apoio mais perto e o lado do apoio em que o ponto caiu (é a
    mesma escolha do brilho perto do apoio, combinada com a thread da troca de pavimento)."""
    pav_id, viga = _viga(edificio, viga_id)
    pontos = [tuple(map(float, p)) for p in viga.pontos]
    return art.ponta_do_trecho(apoios_da_viga(edificio, pav_id, viga), pg.comprimento(pontos),
                               abscissa(pontos, tuple(map(float, ponto))))


def articulacao_na_ponta(viga, s: float, lado: str) -> dict | None:
    return next((a for a in (viga.articulacoes or []) if isinstance(a, dict) and a.get("lado") == lado
                 and abs(float(a.get("s", -1e9)) - s) <= TOL_S), None)


def articular_trecho(edificio, viga_id: str, s: float, lado: str, flexao: float = 0.0, flexao_lateral: float = 1.0,
                     torcao: float = 1.0, translacao: float = 1.0, alternar: bool = False) -> Diferenca:
    """Grava a vinculação da ponta (s, lado) do trecho da viga. Com `alternar` (o clique do comando, como no TQS), uma
    articulação que já existe nessa ponta é retirada. Fatores fora de [0, 1] recusam; todos iguais a 1 retiram."""
    _pav, viga = _viga(edificio, viga_id)
    if lado not in art.LADOS:
        raise ComandoRecusado(f"lado {lado!r}: use «inicio» ou «fim»")
    total = pg.comprimento([tuple(map(float, p)) for p in viga.pontos])
    s = float(s)
    if not -TOL_S <= s <= total + TOL_S:
        raise ComandoRecusado(f"{viga.nome}: s = {s:.2f} m fora do eixo (0 a {total:.2f} m)")
    if (lado == "fim" and s <= TOL_S) or (lado == "inicio" and s >= total - TOL_S):
        raise ComandoRecusado(f"{viga.nome}: não há trecho do lado «{lado}» nessa ponta da viga")
    valores = {"flexao": flexao, "flexao_lateral": flexao_lateral, "torcao": torcao, "translacao": translacao}
    for nome, f in valores.items():
        if not isinstance(f, (int, float)) or math.isnan(f) or not 0.0 <= f <= 1.0:
            raise ComandoRecusado(f"{art.NOMES[nome]}: o fator vai de 0 (articulado) a 1 (engastado)")
    for nome in art.SO_LIGA_DESLIGA:           # AT.2 (D-2291): a translação (força normal) só liga e desliga
        valores[nome] = 0.0 if valores[nome] < 0.5 else 1.0
    existente = articulacao_na_ponta(viga, s, lado)
    outras = [dict(a) for a in (viga.articulacoes or []) if a is not existente]
    texto_lado = "início" if lado == "inicio" else "fim"
    if (alternar and existente is not None) or all(f >= 1.0 for f in valores.values()):
        if existente is None:
            raise ComandoRecusado(f"{viga.nome}: não há articulação nessa ponta para retirar")
        return Diferenca(f"{viga.nome}: articulação retirada ({texto_lado} do trecho em s = {s:.2f} m)", edificio.id,
                         alterados=alterar(edificio, viga.id, articulacoes=outras).alterados)
    nova = {"s": round(s, 6), "lado": lado, **{k: round(float(v), 4) for k, v in valores.items()}}
    lista = _em_ordem([*outras, nova])
    return Diferenca(f"{viga.nome}: articulação no {texto_lado} do trecho em s = {s:.2f} m", edificio.id,
                     alterados=alterar(edificio, viga.id, articulacoes=lista).alterados)
