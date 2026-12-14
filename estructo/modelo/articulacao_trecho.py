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


def apoios_da_viga(edificio, pavimento_id: str, viga) -> list[float]:
    """Abscissas dos nós em que a viga pode ser articulada, como os nós do trecho no TQS: os pilares que o eixo atravessa
    (no centro do pilar projetado no eixo), os cruzamentos com o eixo das outras vigas da planta e as pontas."""
    from estructo import planta as pl
    pontos = [tuple(map(float, p)) for p in viga.pontos]
    total = pg.comprimento(pontos)
    saida = {0.0, round(total, 6)}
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
                    saida.add(round(abscissa(pontos, (cx, cy)), 6))
                    break
    _t, pav_i, _k, _v = localizar(edificio, viga.id)
    pav = next(p for p in edificio.pavimentos if p.id == pav_i)
    for outra in pav.vigas:
        if outra.id == viga.id or len(outra.pontos) < 2:
            continue
        op = [tuple(map(float, p)) for p in outra.pontos]
        for a, b in zip(pontos, pontos[1:]):
            for c, d in zip(op, op[1:]):
                x = _cruzamento(a, b, c, d)
                if x is not None:
                    saida.add(round(abscissa(pontos, x), 6))
    return sorted(s for s in saida if -1e-6 <= s <= total + 1e-6)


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
    lista = sorted(outras + [nova], key=lambda a: (float(a.get("s", 0.0)), a.get("lado") != "fim"))
    return Diferenca(f"{viga.nome}: articulação no {texto_lado} do trecho em s = {s:.2f} m", edificio.id,
                     alterados=alterar(edificio, viga.id, articulacoes=lista).alterados)


def retirar_articulacao(edificio, viga_id: str, s: float, lado: str) -> Diferenca:
    """Retira a articulação da ponta (s, lado)."""
    return articular_trecho(edificio, viga_id, s, lado, 1.0, 1.0, 1.0, 1.0)
