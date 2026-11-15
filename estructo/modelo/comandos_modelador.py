"""Comandos de domínio dos comandos do modelador ligados na thread «Interface e funções» (15/11/2026). Sem Qt.

Cada função devolve uma `Diferenca` (o Ctrl+Z desfaz, o MCP chama pelo mesmo nome) ou recusa com `ComandoRecusado`.
As hipóteses de comportamento sem referência explícita do Eng. Rodrigo estão na D-392 (docs/duvidas/D-392.md).
"""
from __future__ import annotations

import math
from typing import Iterable

from estructo.geometria import poligonos as pg
from estructo.modelo.comandos import (ComandoRecusado, Diferenca, _lados_da_viga, _soltar_cotas_das_vigas, alterar,
                                      localizar)

Ponto = tuple[float, float]


# --- utilitários de geometria ----------------------------------------------------------------------------------------
def _unitario(a: Ponto, b: Ponto) -> Ponto:
    c = math.dist(a, b)
    return ((b[0] - a[0]) / c, (b[1] - a[1]) / c)


def projetar_na_reta(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    """Pé da perpendicular de `p` à reta AB (reta inteira, não o segmento)."""
    ux, uy = _unitario(a, b)
    t = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
    return (a[0] + t * ux, a[1] + t * uy)


def intersecao_de_retas(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> Ponto | None:
    """Cruzamento das retas AB e CD; None se paralelas (até 1e-12 no produto vetorial dos unitários)."""
    ux, uy = _unitario(a, b)
    vx, vy = _unitario(c, d)
    den = ux * vy - uy * vx
    if abs(den) <= 1e-12:
        return None
    t = ((c[0] - a[0]) * vy - (c[1] - a[1]) * vx) / den
    return (a[0] + t * ux, a[1] + t * uy)


def _trecho_mais_perto(pontos: list[Ponto], p: Ponto) -> tuple[int, Ponto, Ponto]:
    trechos = [(k, a, b) for k, (a, b) in enumerate(zip(pontos, pontos[1:])) if math.dist(a, b) > pg.TOL]
    if not trechos:
        raise ComandoRecusado("viga sem eixo")
    return min(trechos, key=lambda t: pg.distancia_ponto_segmento(p, t[1], t[2]))


def _viga(edificio, ident: str):
    tipo, pav_id, _i, viga = localizar(edificio, ident)
    if tipo != "Viga":
        raise ComandoRecusado(f"{getattr(viga, 'nome', ident)} não é uma viga")
    return pav_id, viga


# --- Vigas › Geometria ------------------------------------------------------------------------------------------------
def retificar_vigas(edificio, ids: Iterable[str], tolerancia: float) -> Diferenca:
    """Retificar pelos eixos (D-392, item 1): cada vértice do eixo da viga a até `tolerancia` (m) da reta de um eixo
    de locação vai para essa reta, pelo pé da perpendicular; perto de duas retas não paralelas, vai para o cruzamento
    delas. Vigas sem vértice perto de eixo ficam como estão; nenhuma mudando, recusa."""
    eixos = [(tuple(map(float, x.pontos[0])), tuple(map(float, x.pontos[1]))) for x in edificio.eixos
             if len(x.pontos) >= 2 and math.dist(x.pontos[0], x.pontos[1]) > pg.TOL]
    if not eixos:
        raise ComandoRecusado("o edifício não tem eixos de locação")
    alterados, nomes = [], []
    for ident in ids:
        try:
            pav_id, viga = _viga(edificio, ident)
        except ComandoRecusado:
            continue
        novos = []
        for p in (tuple(map(float, q)) for q in viga.pontos):
            perto = sorted((math.dist(p, projetar_na_reta(p, a, b)), (a, b)) for a, b in eixos)
            perto = [r for d, r in perto if d <= tolerancia + 1e-12]
            q = p
            if len(perto) >= 2:
                cruz = next((c for c in (intersecao_de_retas(*perto[0], *outro) for outro in perto[1:]) if c), None)
                q = cruz if cruz is not None and math.dist(cruz, p) <= tolerancia * math.sqrt(2) + 1e-12 \
                    else projetar_na_reta(p, *perto[0])
            elif perto:
                q = projetar_na_reta(p, *perto[0])
            novos.append((round(q[0], 9), round(q[1], 9)))
        if any(math.dist(a, b) > 1e-9 for a, b in zip(novos, viga.pontos)):
            alterados.extend(alterar(edificio, ident, pontos=novos).alterados)
            alterados.extend(_soltar_cotas_das_vigas(edificio, pav_id, (ident,)))
            nomes.append(viga.nome)
    if not nomes:
        raise ComandoRecusado(f"nenhum vértice das vigas escolhidas a até {tolerancia * 100:.0f} cm de um eixo")
    return Diferenca(f"Retificar pelos eixos: {', '.join(nomes)}", edificio.id, alterados=tuple(alterados))


def mover_face(edificio, ident: str, ponto_face: Ponto, ponto_destino: Ponto) -> Diferenca:
    """Mover face (D-392, item 2): a face da viga mais perto do primeiro clique vai até a paralela que passa pelo
    segundo; a outra face fica parada. Mudam a largura b e a excentricidade (o alinhamento e o eixo ficam), na
    convenção de `comandos._lados_da_viga` (normal à esquerda do sentido do trecho clicado)."""
    pav_id, viga = _viga(edificio, ident)
    pontos = [tuple(map(float, q)) for q in viga.pontos]
    _k, a, b = _trecho_mais_perto(pontos, ponto_face)
    ux, uy = _unitario(a, b)
    nx, ny = -uy, ux

    def normal(p):
        return (p[0] - a[0]) * nx + (p[1] - a[1]) * ny
    direita, esquerda = _lados_da_viga(viga)
    t_clique, t_alvo = normal(ponto_face), normal(ponto_destino)
    move_esquerda = abs(esquerda - t_clique) <= abs(direita - t_clique)
    if move_esquerda:
        esquerda = t_alvo
    else:
        direita = t_alvo
    largura = esquerda - direita
    if largura <= 0.01 - 1e-12:
        raise ComandoRecusado("a face passaria da outra face (largura menor que 1 cm)")
    if viga.alinhamento == "Face superior":
        exc = esquerda
    elif viga.alinhamento == "Face inferior":
        exc = direita
    else:
        exc = (esquerda + direita) / 2.0
    largura, exc = round(largura, 9), round(exc, 9)
    if abs(largura - viga.b) <= 1e-9 and abs(exc - viga.excentricidade) <= 1e-9:
        raise ComandoRecusado("a face já está nessa posição")
    alterados = list(alterar(edificio, ident, b=largura, excentricidade=exc).alterados)
    return Diferenca(f"Mover face de {viga.nome} (b = {largura * 100:.1f} cm)", edificio.id,
                     alterados=tuple(alterados))


# --- Vigas › Ligações -------------------------------------------------------------------------------------------------
def ponta_mais_perto(viga, ponto: Ponto) -> str:
    """"inicio" ou "fim": a ponta do eixo da viga mais perto do ponto."""
    return "inicio" if math.dist(viga.pontos[0], ponto) <= math.dist(viga.pontos[-1], ponto) else "fim"


def pilar_na_ponta(edificio, pavimento_id: str, viga, ponta: str):
    """O pilar cujo contorno na planta contém a ponta da viga (ou None)."""
    from estructo import planta as pl
    p = tuple(map(float, viga.pontos[0 if ponta == "inicio" else -1]))
    for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum"):
        if f.tipo == "Pilar" and f.camada == "ativo" and any(
                len(c) >= 3 and pg.ponto_no_poligono(p, c) != pg.FORA for c in f.contornos):
            return f
    return None


def alternar_articulacao(edificio, ident: str, ponto: Ponto) -> Diferenca:
    """Articular extremos (D-392, item 3): a ponta da viga mais perto do clique alterna entre articulada (o padrão da
    viga apoiada em viga, D-30) e engastada (`engaste_inicio`/`engaste_fim`, que o pórtico e a grelha já leem). Ponta
    dentro de pilar recusa: a ligação viga-pilar é rígida e a articulação nela ainda não existe no modelo de análise."""
    pav_id, viga = _viga(edificio, ident)
    if len(viga.pontos) < 2:
        raise ComandoRecusado("viga sem eixo")
    ponta = ponta_mais_perto(viga, ponto)
    pilar = pilar_na_ponta(edificio, pav_id, viga, ponta)
    if pilar is not None:
        raise ComandoRecusado(f"a ponta de {viga.nome} está no pilar {pilar.titulo}: a articulação viga-pilar ainda "
                              "não existe no modelo de análise (D-392)")
    campo = f"engaste_{ponta}"
    engastada = not getattr(viga, campo)
    texto = "engastada" if engastada else "articulada"
    lado = "inicial" if ponta == "inicio" else "final"
    return Diferenca(f"{viga.nome}: ponta {lado} {texto}", edificio.id,
                     alterados=alterar(edificio, ident, **{campo: engastada}).alterados)


def ligacao_forcada_com_pilar(edificio, viga_id: str, pilar_id: str, ponto_viga: Ponto) -> Diferenca:
    """Ligação forçada com pilar (D-392, item 4): a ponta da viga mais perto do primeiro clique vai, ao longo do
    trecho da ponta, até o pé da perpendicular do ponto de inserção do pilar na reta desse trecho. O pé tem de cair
    dentro do contorno do pilar (senão a reta da viga não passa pelo pilar e o comando recusa). Assim a viga passa a
    apoiar no pilar pela geometria, que é o que o pórtico e a grelha reconhecem."""
    from estructo import planta as pl
    pav_id, viga = _viga(edificio, viga_id)
    tipo, _p, _i, pilar = localizar(edificio, pilar_id)
    if tipo != "Pilar":
        raise ComandoRecusado("o segundo clique precisa ser num pilar")
    pontos = [tuple(map(float, q)) for q in viga.pontos]
    if len(pontos) < 2:
        raise ComandoRecusado("viga sem eixo")
    ponta = ponta_mais_perto(viga, ponto_viga)
    a, b = (pontos[1], pontos[0]) if ponta == "inicio" else (pontos[-2], pontos[-1])
    alvo = projetar_na_reta((float(pilar.x), float(pilar.y)), a, b)
    figura = next((f for f in pl.figuras_da_planta(edificio, pav_id, "Nenhum")
                   if f.elemento_id == pilar_id and f.camada == "ativo"), None)
    if figura is None:
        raise ComandoRecusado(f"{pilar.nome} não aparece nesta planta")
    if not any(len(c) >= 3 and pg.ponto_no_poligono(alvo, c) != pg.FORA for c in figura.contornos):
        raise ComandoRecusado(f"a reta de {viga.nome} não passa pelo pilar {pilar.nome}")
    if ((alvo[0] - a[0]) * (b[0] - a[0]) + (alvo[1] - a[1]) * (b[1] - a[1])) <= 0:
        raise ComandoRecusado(f"o pilar {pilar.nome} fica atrás do trecho da ponta de {viga.nome}")
    alvo = (round(alvo[0], 9), round(alvo[1], 9))
    if ponta == "inicio":
        pontos[0] = alvo
    else:
        pontos[-1] = alvo
    alterados = list(alterar(edificio, viga_id, pontos=pontos).alterados)
    alterados.extend(_soltar_cotas_das_vigas(edificio, pav_id, (viga_id,)))
    return Diferenca(f"Ligação forçada de {viga.nome} com {pilar.nome}", edificio.id, alterados=tuple(alterados))
